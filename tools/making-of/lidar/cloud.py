"""The raw lidar, decoded for pictures: every point of the four USGS tiles, with its return strength.

    making-of/.venv/Scripts/python.exe tools/making-of/lidar/cloud.py          decode (about a minute, once)
    making-of/.venv/Scripts/python.exe tools/making-of/lidar/cloud.py --check  compare with the geodata agent's cache

The geodata cache (data/cache/lidar/) is cut to the project box and has no return strength, so this reads the LAZ files
themselves. Units and coordinate system come from each file header. The frame is the project's own: shared/coords.py, plus
the lidar-to-map shift the geodata agent measured (data/derived/ground.json), so points line up with the game.

Output in .tmp/making-of/lidar/, one set per tile, points sorted into 16 m cells so a camera can skip what it can't see:
    <tile>.xyz.npy    float32 [n, 3]   x east, y NAVD88 meters, z south
    <tile>.hag.npy    float32 [n]      meters above the ground
    <tile>.int.npy    uint16  [n]      return strength as delivered
    <tile>.cls.npy    uint8   [n]      ASPRS class
    <tile>.cells.npy  float32/int64    start, count and bounds of each cell
    ground.npz        1 m ground raster from the ground-class returns, holes filled
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True  # shared/ belongs to the lead: leave no __pycache__ there
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "shared"))
import coords  # noqa: E402

LAZ = ROOT / "data" / "lidar"
OUT = ROOT / ".tmp" / "making-of" / "lidar"
CELL = 16.0
NOISE = (7, 18)
CLASS_NAMES = {1: "unclassified", 2: "ground", 3: "low plants", 4: "medium plants", 5: "tall plants", 6: "building", 17: "bridge"}


def map_shift():
    """Meters to add to lidar x, z so it lands on the OpenStreetMap footprints, as measured by the geodata agent."""
    p = ROOT / "data" / "derived" / "ground.json"
    if p.exists():
        s = json.loads(p.read_text(encoding="utf-8")).get("shiftApplied") or {}
        return float(s.get("dx", 0.0)), float(s.get("dz", 0.0))
    return 0.0, 0.0


def header_frame(header, name):
    """-> (function from file x, y to world x, z in meters; meters per vertical unit; description)."""
    from pyproj import CRS, Transformer
    crs = CRS.from_user_input(header.parse_crs())
    parts = crs.sub_crs_list if crs.is_compound else [crs]
    horiz = next(c for c in parts if c.is_projected)
    vert = next((c for c in parts if c.is_vertical), None)
    if vert is None:
        raise SystemExit(f"{name}: no vertical unit in the header")
    vz = vert.axis_info[0].unit_conversion_factor
    tf = Transformer.from_crs(horiz, horiz.geodetic_crs, always_xy=True)
    lo, hi = np.array(header.mins[:2], float), np.array(header.maxs[:2], float)
    mid, half = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1.0)

    def exact(X, Y):
        lon, lat = tf.transform(X, Y)
        x, z = coords.to_local(np.asarray(lat), np.asarray(lon))
        return np.asarray(x), np.asarray(z)

    def design(X, Y):
        u, v = (X - mid[0]) / half[0], (Y - mid[1]) / half[1]
        return u, v

    # Over one tile the projection is smooth: a second-order polynomial matches it far below a millimeter and is fast.
    gx, gy = np.meshgrid(np.linspace(lo[0], hi[0], 9), np.linspace(lo[1], hi[1], 9))
    u, v = design(gx.ravel(), gy.ravel())
    A = np.column_stack([np.ones_like(u), u, v, u * u, u * v, v * v])
    ex, ez = exact(gx.ravel(), gy.ravel())
    cx, cz = np.linalg.lstsq(A, ex, rcond=None)[0], np.linalg.lstsq(A, ez, rcond=None)[0]
    err = float(np.max(np.hypot(A @ cx - ex, A @ cz - ez)))
    if err > 0.002:
        raise SystemExit(f"{name}: projection fit is off by {err:.4f} m")

    def to_world(X, Y):
        u, v = design(X, Y)
        uu, uv, vv = u * u, u * v, v * v
        return (cx[0] + cx[1] * u + cx[2] * v + cx[3] * uu + cx[4] * uv + cx[5] * vv,
                cz[0] + cz[1] * u + cz[2] * v + cz[3] * uu + cz[4] * uv + cz[5] * vv)

    return to_world, vz, f"{crs.name}; horizontal unit {horiz.axis_info[0].unit_name}, vertical unit {vert.axis_info[0].unit_name}"


def read_tile(path):
    """-> dict of arrays for every point that is not noise and not withheld. x, z are before the map shift."""
    import laspy
    with laspy.open(str(path)) as f:
        to_world, vz, about = header_frame(f.header, path.name)
        n = int(f.header.point_count)
        xyz = np.empty((n, 3), np.float32)
        inten, cls = np.empty(n, np.uint16), np.empty(n, np.uint8)
        k = 0
        for p in f.chunk_iterator(2_000_000):
            c = np.asarray(p.classification, np.uint8)
            keep = ~np.asarray(p.withheld, bool) & (c != NOISE[0]) & (c != NOISE[1])
            x, z = to_world(np.asarray(p.x, np.float64)[keep], np.asarray(p.y, np.float64)[keep])
            m = x.size
            xyz[k:k + m, 0], xyz[k:k + m, 2] = x, z
            xyz[k:k + m, 1] = np.asarray(p.z, np.float64)[keep] * vz
            inten[k:k + m] = np.asarray(p.intensity)[keep]
            cls[k:k + m] = c[keep]
            k += m
    return {"xyz": xyz[:k], "int": inten[:k], "cls": cls[:k], "points": n, "about": about}


def ground_raster(sums, counts):
    """Mean of the ground returns per 1 m cell; holes (under buildings) are bridged smoothly."""
    from scipy import ndimage
    ok = counts > 0
    g = np.where(ok, sums / np.maximum(counts, 1), 0.0)
    idx = ndimage.distance_transform_edt(~ok, return_distances=False, return_indices=True)
    g = g[tuple(idx)]
    med = ndimage.median_filter(g, size=7)
    spikes = ok & (np.abs(g - med) > 0.6)
    ok &= ~spikes
    g = np.where(ok, g, med)
    k = np.array([[0, .25, 0], [.25, 0, .25], [0, .25, 0]])
    for _ in range(300):
        g[~ok] = ndimage.convolve(g, k, mode="nearest")[~ok]
    return ndimage.gaussian_filter(g, 0.8).astype(np.float32), ok


def decode():
    OUT.mkdir(parents=True, exist_ok=True)
    dx, dz = map_shift()
    x0, z0, w, h = -700, -840, 1700, 1700  # ground raster box, a little larger than the tiles
    sums, counts = np.zeros(w * h), np.zeros(w * h, np.int64)
    info = {"shift": [dx, dz], "tiles": [], "groundBox": [x0, z0, w, h]}
    tiles = sorted(LAZ.glob("*.laz"))
    if len(tiles) != 4:
        raise SystemExit(f"expected 4 LAZ tiles in data/lidar, found {len(tiles)}")
    for path in tiles:
        t = time.time()
        d = read_tile(path)
        xyz, inten, cls = d["xyz"], d["int"], d["cls"]
        xyz[:, 0] += dx
        xyz[:, 2] += dz
        lo = xyz.min(0)
        nx = int((xyz[:, 0].max() - lo[0]) // CELL) + 1
        cell = ((xyz[:, 2] - lo[2]) // CELL).astype(np.int32) * nx + ((xyz[:, 0] - lo[0]) // CELL).astype(np.int32)
        order = np.argsort(cell, kind="stable").astype(np.int32)
        cell = cell[order]
        xyz, inten, cls = xyz[order], inten[order], cls[order]
        starts = np.flatnonzero(np.r_[True, cell[1:] != cell[:-1]])
        ends = np.r_[starts[1:], cell.size]
        cells = np.zeros((starts.size, 8), np.float64)  # start, count, min xyz, max xyz
        cells[:, 0], cells[:, 1] = starts, ends - starts
        cells[:, 2:5] = np.minimum.reduceat(xyz, starts, axis=0)
        cells[:, 5:8] = np.maximum.reduceat(xyz, starts, axis=0)
        g = cls == 2
        gi = (np.floor(xyz[g, 2] - z0).astype(np.int64) * w + np.floor(xyz[g, 0] - x0).astype(np.int64))
        sums += np.bincount(gi, xyz[g, 1].astype(np.float64), w * h)
        counts += np.bincount(gi, minlength=w * h)
        for name, arr in (("xyz", xyz), ("int", inten), ("cls", cls), ("cells", cells)):
            np.save(OUT / f"{path.stem}.{name}.npy", arr)
        info["tiles"].append({"stem": path.stem, "points": d["points"], "kept": int(cls.size), "about": d["about"],
                              "strengthPercentiles": [float(v) for v in np.percentile(inten[::7], [1, 5, 25, 50, 75, 95, 99])]})
        print(f"{path.name}: {d['points']:,} points, kept {cls.size:,}, {d['about']}  ({time.time() - t:.0f} s)", flush=True)
    g, ok = ground_raster(sums.reshape(h, w), counts.reshape(h, w))
    np.savez(OUT / "ground.npz", ground=g, seen=ok, box=np.array([x0, z0, w, h]))
    for t in info["tiles"]:
        xyz = np.load(OUT / f"{t['stem']}.xyz.npy", mmap_mode="r")
        hag = np.empty(xyz.shape[0], np.float32)
        for a in range(0, hag.size, 4_000_000):
            p = np.asarray(xyz[a:a + 4_000_000])
            hag[a:a + p.shape[0]] = p[:, 1] - sample(g, p[:, 0] - x0 - 0.5, p[:, 2] - z0 - 0.5)
        np.save(OUT / f"{t['stem']}.hag.npy", hag)
        t["heightRange"] = [float(hag.min()), float(hag.max())]
    info["totalPoints"] = sum(t["points"] for t in info["tiles"])
    info["totalKept"] = sum(t["kept"] for t in info["tiles"])
    (OUT / "cloud.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    print(f"total {info['totalPoints']:,} points, {info['totalKept']:,} kept")


def sample(grid, fx, fz):
    """Bilinear lookup, positions in cells."""
    fx = np.clip(fx, 0, grid.shape[1] - 1.001)
    fz = np.clip(fz, 0, grid.shape[0] - 1.001)
    ix, iz = fx.astype(np.int32), fz.astype(np.int32)
    tx, tz = (fx - ix).astype(np.float32), (fz - iz).astype(np.float32)
    a = grid[iz, ix] * (1 - tx) + grid[iz, ix + 1] * tx
    b = grid[iz + 1, ix] * (1 - tx) + grid[iz + 1, ix + 1] * tx
    return a * (1 - tz) + b * tz


def check():
    """Same points as the geodata agent's cache? Compares count, class bytes and coordinates, tile by tile."""
    meta = json.loads((ROOT / "data" / "cache" / "lidar" / "ingest.json").read_text(encoding="utf-8"))
    bx0, bz0, bx1, bz1 = meta["box"]
    m = meta["clipMargin"]
    import laspy
    for t in meta["tiles"]:
        path = LAZ / t["file"]
        cache = ROOT / "data" / "cache" / "lidar" / path.stem
        # Read whole and closed again at once: a lasting memory map would stop the geodata agent from rewriting its cache.
        theirs = {k: np.fromfile(f"{cache}.{ext}", dt) for k, ext, dt in (("x", "x.f32", "<f4"), ("y", "y.f32", "<f4"), ("z", "z.f32", "<f4"), ("c", "c.u1", "u1"))}
        k, worst, same = 0, 0.0, True
        with laspy.open(str(path)) as f:
            to_world, vz, _ = header_frame(f.header, path.name)
            for p in f.chunk_iterator(2_000_000):
                x, z = to_world(np.asarray(p.x, np.float64), np.asarray(p.y, np.float64))
                keep = ~np.asarray(p.withheld, bool) & (x >= bx0 - m) & (x <= bx1 + m) & (z >= bz0 - m) & (z <= bz1 + m)
                n = int(keep.sum())
                if not n:
                    continue
                y = np.asarray(p.z, np.float64)[keep] * vz
                s = slice(k, k + n)
                same &= bool(np.array_equal(theirs["c"][s], np.asarray(p.classification, np.uint8)[keep]))
                worst = max(worst, float(np.abs(theirs["x"][s] - x[keep]).max()), float(np.abs(theirs["z"][s] - z[keep]).max()), float(np.abs(theirs["y"][s] - y).max()))
                k += n
        print(f"{path.stem[-8:]}: {k:,} points here, {t['kept']:,} in the cache; classes identical: {same}; largest coordinate difference {worst * 1000:.3f} mm", flush=True)


if __name__ == "__main__":
    check() if "--check" in sys.argv else decode()
