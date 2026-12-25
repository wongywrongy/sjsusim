"""LAZ tiles -> flat binary point caches in data/cache/lidar/ (world frame, meters).

Reads the coordinate system and the units from each file header. Nothing is assumed:
the horizontal and the vertical unit are taken separately from the CRS axes.

Horizontal: header CRS (projected) -> its own geographic CRS with pyproj (an exact
map-projection inverse, no datum shift) -> shared/coords.to_local. NAD83(2011) latitude and
longitude are used as if they were WGS84; the leftover datum and imagery offset against
OpenStreetMap is measured afterwards (align.py) and removed there if it is consistent.

Vertical: Z times the vertical unit in meters. Heights stay NAVD88 (Geoid18).

Per tile the cache holds x, z (float32, local meters), y (float32, NAVD88 meters),
c (uint8 classification), r (uint8: return number in the low nibble, number of returns in
the high nibble). Withheld points are dropped. Points outside the world box plus a margin
are dropped.
"""
import sys

import laspy
import numpy as np
from pyproj import CRS, Transformer

from . import common
from .common import CACHE, CLIP_MARGIN, LIDAR_DIR, coords

CHUNK = 2_000_000


def tile_paths():
    return sorted(LIDAR_DIR.glob("*.laz"))


def expected_tiles():
    listing = common.ROOT / "data" / "lidar_tiles.txt"
    return [u.strip().rsplit("/", 1)[1] for u in listing.read_text(encoding="utf-8").splitlines() if u.strip()]


def header_crs(header, name):
    crs = header.parse_crs()
    if crs is None:
        raise SystemExit("%s: no coordinate system in the header; refusing to guess" % name)
    crs = CRS.from_user_input(crs)
    if crs.is_compound:
        subs = crs.sub_crs_list
        horiz = next(s for s in subs if s.is_projected or s.is_geographic)
        vert = next((s for s in subs if s.is_vertical), None)
    else:
        horiz, vert = crs, None
    if not horiz.is_projected:
        raise SystemExit("%s: horizontal CRS %s is not projected" % (name, horiz.name))
    h_units = {a.unit_name for a in horiz.axis_info}
    h_factor = {a.unit_conversion_factor for a in horiz.axis_info}
    if len(h_factor) != 1:
        raise SystemExit("%s: mixed horizontal units %s" % (name, h_units))
    if vert is None:
        raise SystemExit("%s: no vertical CRS in the header; the Z unit is unknown" % name)
    v_axis = vert.axis_info[0]
    return {
        "name": crs.name,
        "horizontal": horiz, "horizontalName": horiz.name, "horizontalEpsg": horiz.to_epsg(),
        "horizontalUnit": sorted(h_units)[0], "horizontalUnitMeters": sorted(h_factor)[0],
        "verticalName": vert.name, "verticalEpsg": vert.to_epsg(),
        "verticalUnit": v_axis.unit_name, "verticalUnitMeters": v_axis.unit_conversion_factor,
        "geographicName": horiz.geodetic_crs.name, "geographicEpsg": horiz.geodetic_crs.to_epsg(),
    }


class LocalPoly:
    """Projected coordinates (file units) -> world (x, z) meters.

    The exact chain is pyproj (projection inverse) + coords.to_local. Over one small tile that
    chain is smooth, so a second-order polynomial reproduces it to well under a millimeter
    (a plain affine fit is off by about 2 cm, because coords.to_local is not conformal). The
    polynomial is fitted on a control grid, checked on a denser grid, and applied to all points.
    """

    def __init__(self, horiz_crs, mins, maxs):
        self.tf = Transformer.from_crs(horiz_crs, horiz_crs.geodetic_crs, always_xy=True)
        self.x0 = 0.5 * (float(mins[0]) + float(maxs[0]))
        self.y0 = 0.5 * (float(mins[1]) + float(maxs[1]))
        self.sx = max(0.5 * (float(maxs[0]) - float(mins[0])), 1.0)
        self.sy = max(0.5 * (float(maxs[1]) - float(mins[1])), 1.0)
        gx = np.linspace(mins[0], maxs[0], 9)
        gy = np.linspace(mins[1], maxs[1], 9)
        X, Y = np.meshgrid(gx, gy)
        X, Y = X.ravel(), Y.ravel()
        lx, lz = self.exact(X, Y)
        A = self._design(X, Y)
        self.cx = np.linalg.lstsq(A, lx, rcond=None)[0]
        self.cz = np.linalg.lstsq(A, lz, rcond=None)[0]
        # check on a denser, offset grid
        tx = np.linspace(mins[0], maxs[0], 23)
        ty = np.linspace(mins[1], maxs[1], 23)
        TX, TY = np.meshgrid(tx, ty)
        ex, ez = self.exact(TX.ravel(), TY.ravel())
        ax, az = self(TX.ravel(), TY.ravel())
        self.max_error = float(np.max(np.hypot(ex - ax, ez - az)))

    def _design(self, X, Y):
        u = (X - self.x0) / self.sx
        v = (Y - self.y0) / self.sy
        return np.column_stack([np.ones_like(u), u, v, u * u, u * v, v * v])

    def exact(self, X, Y):
        lon, lat = self.tf.transform(X, Y)
        x, z = coords.to_local(np.asarray(lat), np.asarray(lon))
        return np.asarray(x, dtype=np.float64), np.asarray(z, dtype=np.float64)

    def __call__(self, X, Y):
        u = (X - self.x0) / self.sx
        v = (Y - self.y0) / self.sy
        cx, cz = self.cx, self.cz
        uu, uv, vv = u * u, u * v, v * v
        return (cx[0] + cx[1] * u + cx[2] * v + cx[3] * uu + cx[4] * uv + cx[5] * vv,
                cz[0] + cz[1] * u + cz[2] * v + cz[3] * uu + cz[4] * uv + cz[5] * vv)


def cache_files(stem):
    return {k: CACHE / ("%s.%s" % (stem, ext)) for k, ext in
            (("x", "x.f32"), ("z", "z.f32"), ("y", "y.f32"), ("c", "c.u1"), ("r", "r.u1"))}


def ingest_tile(path, grid, log=print):
    stem = path.stem
    files = cache_files(stem)
    box = (grid.min_x - CLIP_MARGIN, grid.min_z - CLIP_MARGIN, grid.max_x + CLIP_MARGIN, grid.max_z + CLIP_MARGIN)
    class_hist = np.zeros(256, dtype=np.int64)
    returns_hist = np.zeros(16, dtype=np.int64)
    kept = 0
    withheld = 0
    z_lo, z_hi = np.inf, -np.inf
    with laspy.open(str(path)) as reader:
        h = reader.header
        crs = header_crs(h, path.name)
        aff = LocalPoly(crs["horizontal"], h.mins, h.maxs)
        if aff.max_error > 0.002:
            raise SystemExit("%s: polynomial approximation of the projection is off by %.4f m" % (path.name, aff.max_error))
        vz = crs["verticalUnitMeters"]
        corners_x, corners_z = aff(np.array([h.mins[0], h.maxs[0], h.maxs[0], h.mins[0]]),
                                   np.array([h.mins[1], h.mins[1], h.maxs[1], h.maxs[1]]))
        handles = {k: open(p, "wb") for k, p in files.items()}
        try:
            for pts in reader.chunk_iterator(CHUNK):
                cls = np.asarray(pts.classification, dtype=np.uint8)
                class_hist += np.bincount(cls, minlength=256)
                keep = ~np.asarray(pts.withheld, dtype=bool)
                withheld += int((~keep).sum())
                X = np.asarray(pts.x, dtype=np.float64)
                Y = np.asarray(pts.y, dtype=np.float64)
                x, z = aff(X, Y)
                keep &= (x >= box[0]) & (x <= box[2]) & (z >= box[1]) & (z <= box[3])
                if not keep.any():
                    continue
                x = x[keep].astype(np.float32)
                z = z[keep].astype(np.float32)
                y = (np.asarray(pts.z, dtype=np.float64)[keep] * vz).astype(np.float32)
                rn = np.asarray(pts.return_number, dtype=np.uint8)[keep]
                nr = np.asarray(pts.number_of_returns, dtype=np.uint8)[keep]
                returns_hist += np.bincount(np.minimum(nr, 15), minlength=16)
                c = cls[keep]
                handles["x"].write(x.tobytes())
                handles["z"].write(z.tobytes())
                handles["y"].write(y.tobytes())
                handles["c"].write(c.tobytes())
                handles["r"].write(((np.minimum(nr, 15) << 4) | np.minimum(rn, 15)).astype(np.uint8).tobytes())
                kept += int(x.size)
                z_lo = min(z_lo, float(y.min()))
                z_hi = max(z_hi, float(y.max()))
        finally:
            for f in handles.values():
                f.close()
        meta = {
            "file": path.name, "bytes": path.stat().st_size, "points": int(h.point_count), "kept": kept,
            "withheld": withheld, "pointFormat": int(h.point_format.id), "lasVersion": str(h.version),
            "crs": {k: v for k, v in crs.items() if k != "horizontal"},
            "nativeMins": [float(v) for v in h.mins], "nativeMaxs": [float(v) for v in h.maxs],
            "localCorners": [[round(float(a), 2), round(float(b), 2)] for a, b in zip(corners_x, corners_z)],
            "projectionFitMaxErrorM": aff.max_error,
            "classHistogram": {str(i): int(n) for i, n in enumerate(class_hist) if n},
            "numberOfReturnsHistogram": {str(i): int(n) for i, n in enumerate(returns_hist) if n},
            "keptElevationRangeM": [z_lo, z_hi] if kept else None,
            "systemIdentifier": str(h.system_identifier).strip("\x00 "),
            "creationDate": str(h.creation_date),
        }
    log("  %s: %d points, kept %d, CRS %s, horizontal %s, vertical %s, projection fit error %.6f m"
        % (path.name, meta["points"], kept, crs["name"], crs["horizontalUnit"], crs["verticalUnit"], aff.max_error))
    return meta


def cache_is_current(grid):
    p = CACHE / "ingest.json"
    if not p.exists():
        return None
    meta = common.read_json(p)
    if meta.get("box") != [grid.min_x, grid.min_z, grid.max_x, grid.max_z] or meta.get("clipMargin") != CLIP_MARGIN:
        return None
    if meta.get("frame") != [coords.LAT0, coords.LON0]:
        return None
    tiles = tile_paths()
    if [t["file"] for t in meta["tiles"]] != [p.name for p in tiles]:
        return None
    for t, p in zip(meta["tiles"], tiles):
        if t["bytes"] != p.stat().st_size:
            return None
        if any(not f.exists() for f in cache_files(p.stem).values()):
            return None
    return meta


def run(grid, force=False, log=print):
    """-> ingest metadata (also written to data/cache/lidar/ingest.json)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    meta = None if force else cache_is_current(grid)
    if meta is not None:
        log("  point cache is current (%d tiles)" % len(meta["tiles"]))
        return meta
    tiles = tile_paths()
    want = expected_tiles()
    missing = [n for n in want if not (LIDAR_DIR / n).exists()]
    if not tiles:
        raise SystemExit("no LAZ tiles in data/lidar/. Run: python pipeline/fetch_lidar.py")
    metas = [ingest_tile(p, grid, log) for p in tiles]
    meta = {"box": [grid.min_x, grid.min_z, grid.max_x, grid.max_z], "clipMargin": CLIP_MARGIN,
            "frame": [coords.LAT0, coords.LON0], "tiles": metas, "missingTiles": missing}
    common.write_json(CACHE / "ingest.json", meta)
    return meta


class Points:
    """Memory-mapped access to the cached points of every tile, in slices."""

    def __init__(self, meta):
        self.tiles = []
        for t in meta["tiles"]:
            stem = t["file"].rsplit(".", 1)[0]
            f = cache_files(stem)
            n = t["kept"]
            if n == 0:
                continue
            self.tiles.append({
                "n": n,
                "x": np.memmap(f["x"], dtype="<f4", mode="r", shape=(n,)),
                "z": np.memmap(f["z"], dtype="<f4", mode="r", shape=(n,)),
                "y": np.memmap(f["y"], dtype="<f4", mode="r", shape=(n,)),
                "c": np.memmap(f["c"], dtype="u1", mode="r", shape=(n,)),
                "r": np.memmap(f["r"], dtype="u1", mode="r", shape=(n,)),
            })

    def slices(self, size=4_000_000):
        """Yields dicts of plain arrays: x, z (float32), y (float32), c, rn, nr (uint8)."""
        for t in self.tiles:
            for a in range(0, t["n"], size):
                b = min(a + size, t["n"])
                rr = np.asarray(t["r"][a:b])
                yield {"x": np.asarray(t["x"][a:b]), "z": np.asarray(t["z"][a:b]), "y": np.asarray(t["y"][a:b]),
                       "c": np.asarray(t["c"][a:b]), "rn": rr & 15, "nr": rr >> 4}


if __name__ == "__main__":
    sys.exit(0)
