"""How far the photos sit from the map, measured on the ground.

    .venv/Scripts/python -m pipeline.city_photo align [--area campus]

The map (OSM) and our lidar already agree: the lidar stage moved its points onto the OSM walls. So the photos are
compared with the brightness of the lidar's ground returns (paint, curbs, walks and lawn edges show in both).
Buildings and trees are left out: they lean in a photo. Each block of the map gives one shift; the median is used.
"""
import json
import sys

import numpy as np
from scipy import ndimage

from .photos import CACHE, ROOT, Photos

sys.path.insert(0, str(ROOT / "pipeline"))
CELL = 0.25
BLOCK = 80.0
REACH = 3.0   # meters searched each way


def ground_intensity(log=print):
    """Mean lidar intensity of ground returns on a 0.25 m grid over the world box, cached. NaN where there is none."""
    path = CACHE / "lidar_intensity.npy"
    meta = CACHE / "lidar_intensity.json"
    if path.exists() and meta.exists():
        return np.load(path, mmap_mode="r"), json.loads(meta.read_text(encoding="utf-8"))
    import laspy
    from lidar import common, ingest
    grid = common.world_grid()
    shift = json.loads((common.DERIVED / "ground.json").read_text(encoding="utf-8"))["shiftApplied"]
    w = int((grid.max_x - grid.min_x) / CELL)
    h = int((grid.max_z - grid.min_z) / CELL)
    total = np.zeros(w * h, np.float32)
    count = np.zeros(w * h, np.uint16)
    for tile in ingest.tile_paths():
        log("  " + tile.name)
        with laspy.open(str(tile)) as reader:
            crs = ingest.header_crs(reader.header, tile.name)
            to_world = ingest.LocalPoly(crs["horizontal"], reader.header.mins, reader.header.maxs)
            for pts in reader.chunk_iterator(ingest.CHUNK):
                keep = np.asarray(pts.classification) == 2
                x, z = to_world(np.asarray(pts.x)[keep], np.asarray(pts.y)[keep])
                v = np.asarray(pts.intensity, np.float32)[keep]
                c = np.floor((x + shift["dx"] - grid.min_x) / CELL).astype(np.int64)
                r = np.floor((z + shift["dz"] - grid.min_z) / CELL).astype(np.int64)
                ok = (c >= 0) & (c < w) & (r >= 0) & (r < h)
                i = r[ok] * w + c[ok]
                total += np.bincount(i, v[ok], w * h).astype(np.float32)
                count += np.bincount(i, minlength=w * h).astype(np.uint16)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(count > 0, total / count, np.nan).reshape(h, w)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(path, out.astype(np.float32))
    info = {"minX": grid.min_x, "minZ": grid.min_z, "cell": CELL}
    meta.write_text(json.dumps(info), encoding="utf-8")
    return out, info


def _edges(img, valid):
    """Local contrast, brightness taken out: comparable between a photo and lidar intensity."""
    a = np.where(valid, img, 0.0)
    w = valid.astype(np.float32)
    def blur(q, s):
        return ndimage.gaussian_filter(q, s)
    n1 = np.maximum(blur(w, 1.0), 1e-3)
    n2 = np.maximum(blur(w, 8.0), 1e-3)
    fine = blur(a, 1.0) / n1 - blur(a, 8.0) / n2
    spread = np.sqrt(np.maximum(blur(np.where(valid, fine * fine, 0), 12.0) / np.maximum(blur(w, 12.0), 1e-3), 1e-6))
    return np.where(valid, np.clip(fine / spread, -3, 3), 0.0)


def measure(area="campus", year=2026, log=print):
    inten, info = ground_intensity(log)
    photos = Photos(area, year)
    chm = np.load(ROOT / "data" / "derived" / "dsm_height.npy", mmap_mode="r")
    n = int(BLOCK / CELL)
    reach = int(REACH / CELL)
    rows = []
    for r in range(0, inten.shape[0] - n + 1, n):
        for c in range(0, inten.shape[1] - n + 1, n):
            x0 = info["minX"] + c * CELL
            z0 = info["minZ"] + r * CELL
            lid = inten[r:r + n, c:c + n].astype(np.float32)
            tall = np.asarray(chm[r // 2:(r + n) // 2, c // 2:(c + n) // 2]) > 0.4
            tall = ndimage.binary_dilation(np.kron(tall, np.ones((2, 2), bool)), iterations=4)
            valid = np.isfinite(lid) & ~tall[:n, :n]
            if valid.mean() < 0.25:
                continue
            rgb, have = photos.crop(x0 - REACH, z0 - REACH, x0 + BLOCK + REACH, z0 + BLOCK + REACH, CELL)
            if not have.all():
                continue
            grey = np.log(rgb.astype(np.float32).mean(2) + 8.0)
            a = _edges(np.log(np.where(valid, lid, 1.0) + 50.0), valid)
            b = _edges(grey, np.ones_like(grey, bool))
            best = np.full((2 * reach + 1, 2 * reach + 1), -1.0)
            na = np.sqrt((a * a).sum())
            for i in range(2 * reach + 1):
                for j in range(2 * reach + 1):
                    q = b[i:i + n, j:j + n]
                    best[i, j] = (a * q).sum() / (na * np.sqrt((q * q)[valid].sum()) + 1e-6)
            i, j = np.unravel_index(best.argmax(), best.shape)
            if 0 < i < 2 * reach and 0 < j < 2 * reach:
                def sub(m, o, p):
                    return 0.5 * (m - p) / (m - 2 * o + p)
                di = sub(best[i - 1, j], best[i, j], best[i + 1, j])
                dj = sub(best[i, j - 1], best[i, j], best[i, j + 1])
                # the photo's thing sits (j - reach) cells east of the map's: moving the photo back is the negative
                rows.append((x0 + BLOCK / 2, z0 + BLOCK / 2, -(j + dj - reach) * CELL, -(i + di - reach) * CELL,
                             float(best[i, j]), float(best[i, j] - np.median(best))))
    rows = np.array(rows)
    good = rows[rows[:, 4] > max(0.12, np.median(rows[:, 4]) * 0.8)]
    dx, dz = np.median(good[:, 2]), np.median(good[:, 3])
    off = np.hypot(good[:, 2] - dx, good[:, 3] - dz)
    out = {"area": area, "year": year, "shift": [round(float(dx), 2), round(float(dz), 2)],
           "blocks": int(len(good)), "blocksMeasured": int(len(rows)),
           "scatterMedian": round(float(np.median(off)), 2), "scatter90": round(float(np.percentile(off, 90)), 2),
           "rows": [[round(float(v), 2) for v in q] for q in good]}
    return out


def shift_of(area="campus", year=2026):
    path = CACHE / area / f"align_{year}.json"
    return tuple(json.loads(path.read_text(encoding="utf-8"))["shift"]) if path.exists() else (0.0, 0.0)


def run(area="campus", year=2026, log=print):
    out = measure(area, year, log)
    (CACHE / area / f"align_{year}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    log(f"{area} {year}: move the photos by dx {out['shift'][0]}, dz {out['shift'][1]} m "
        f"({out['blocks']} blocks; half within {out['scatterMedian']} m, 90% within {out['scatter90']} m)")
    return out
