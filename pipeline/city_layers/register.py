"""How far each city layer sits from the game's map, measured on real poles.

    .venv/Scripts/python -I -X utf8 pipeline/city_layers/register.py [--rebuild]

The lidar (already moved onto the OSM walls) shows lamp posts, signal poles and trunks as thin upright columns. For every
layer of points this finds the one shift that puts the most of them on such a column. Writes the shifts, which merge.py
adds to every position, to data/raw/city_shift.json, and the columns to data/cache/city_layers/poles.npy.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "shared")]
import coords  # noqa: E402

CELL = 0.25
CACHE = ROOT / "data" / "cache" / "city_layers"
BANDS = (2.2, 3.2, 4.2, 5.2, 6.2, 7.2)      # meters above ground; a pole has returns in most of these


def pole_map(log=print):
    """float32 [iz, ix], 0.25 m cells: how pole-like the lidar is around each cell (0..1)."""
    path = CACHE / "poles.npy"
    if path.exists() and "--rebuild" not in sys.argv:
        return np.load(path)
    from lidar import common, ingest
    side = json.loads((common.DERIVED / "ground.json").read_text(encoding="utf-8"))
    ground = np.load(common.DERIVED / "ground.npy", mmap_mode="r")
    shift = side["shiftApplied"]
    w, h = int((side["width"] - 1) * 0.5 / CELL), int((side["depth"] - 1) * 0.5 / CELL)
    bands = np.zeros((len(BANDS), h, w), np.uint16)
    points = ingest.Points(json.loads((common.CACHE / "ingest.json").read_text(encoding="utf-8")))
    for part in points.slices():
        c = np.asarray(part["c"])
        keep = (c == 1) | (c == 5) | (c == 4)
        x = np.asarray(part["x"])[keep] + shift["dx"]
        z = np.asarray(part["z"])[keep] + shift["dz"]
        y = np.asarray(part["y"])[keep]
        ix = np.floor((x - side["minX"]) / CELL).astype(np.int32)
        iz = np.floor((z - side["minZ"]) / CELL).astype(np.int32)
        ok = (ix >= 0) & (ix < w) & (iz >= 0) & (iz < h)
        ix, iz, y = ix[ok], iz[ok], y[ok]
        up = y - ground[np.minimum(iz // 2, ground.shape[0] - 1), np.minimum(ix // 2, ground.shape[1] - 1)]
        b = np.digitize(up, BANDS) - 1
        ok = (b >= 0) & (b < len(BANDS)) & (up < BANDS[-1] + 1)
        np.add.at(bands, (b[ok], iz[ok], ix[ok]), 1)
    k = np.ones((3, 3), np.float32)
    ring = np.ones((13, 13), np.float32)
    ring[4:9, 4:9] = 0
    filled = np.zeros((h, w), np.float32)
    around = np.zeros((h, w), np.float32)
    for q in bands:
        near = ndimage.convolve((q > 0).astype(np.float32), k, mode="constant")
        filled += near > 0
        around += ndimage.convolve((q > 0).astype(np.float32), ring, mode="constant") > 6
    out = np.where(around <= 1, np.clip((filled - 2) / (len(BANDS) - 2), 0, 1), 0).astype(np.float32)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(path, out)
    log("poles: %d cells" % int((out > 0.5).sum()))
    return out


def best_shift(xz, poles, min_x, min_z, reach=4.0):
    """Shift (dx, dz) in meters that puts the most points on a pole; share hit there, share hit by chance, points used."""
    near = ndimage.maximum_filter(poles, size=3)                        # within 0.4 m
    n = int(reach / CELL)
    ix = np.floor((xz[:, 0] - min_x) / CELL).astype(int)
    iz = np.floor((xz[:, 1] - min_z) / CELL).astype(int)
    ok = (ix > n) & (iz > n) & (ix < poles.shape[1] - n - 1) & (iz < poles.shape[0] - n - 1)
    ix, iz = ix[ok], iz[ok]
    score = np.zeros((2 * n + 1, 2 * n + 1))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            score[i + n, j + n] = (near[iz + i, ix + j] > 0.5).mean()
    smooth = ndimage.uniform_filter(score, 3)
    i, j = np.unravel_index(smooth.argmax(), smooth.shape)
    win = score[max(0, i - 2):i + 3, max(0, j - 2):j + 3]
    gi, gj = np.mgrid[max(0, i - 2):max(0, i - 2) + win.shape[0], max(0, j - 2):max(0, j - 2) + win.shape[1]]
    wgt = np.clip(win - np.median(score), 0, None) ** 2
    dz, dx = ((gi - n) * wgt).sum() / wgt.sum() * CELL, ((gj - n) * wgt).sum() / wgt.sum() * CELL
    return dx, dz, score[i, j], float(np.median(score)), int(ok.sum()), score


def layer_points(name, keep=lambda r: True):
    d = json.loads((ROOT / "data" / "raw" / ("city_%s.json" % name)).read_text(encoding="utf-8"))
    return np.array([coords.to_local(r["at"][1], r["at"][0]) for r in d["records"] if keep(r)])


if __name__ == "__main__":
    poles = pole_map()
    trees = json.loads((ROOT / "data" / "raw" / "sanjose_street_trees.geojson").read_text(encoding="utf-8"))["features"]
    tree_xz = np.array([coords.to_local(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in trees
                        if f.get("geometry")])
    sets = {"light_poles": layer_points("light_poles", lambda r: r.get("POLESTATUS", "").upper() == "EXISTING"),
            "light_poles_removed": layer_points("light_poles", lambda r: r.get("POLESTATUS", "").upper() != "EXISTING"),
            "light_fixtures": layer_points("light_fixtures", lambda r: r.get("LIGHTSTATUS") == "EXISTING"),
            "meters": layer_points("meters"), "bike_racks": layer_points("bike_racks"), "street_trees": tree_xz}
    for name, xz in sets.items():
        dx, dz, hit, chance, used, _ = best_shift(xz, poles, -440.0, -597.0)
        print("%-20s %4d points: dx %+.2f dz %+.2f  on a pole %.0f%%  by chance %.0f%%" % (name, used, dx, dz, hit * 100, chance * 100))
