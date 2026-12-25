"""Lamp arms, lamp heads and signal arms as the lidar saw them: small isolated groups of returns high above the ground.

A thin pole gives the survey plane almost no returns, but the arm and the lamp on top of it do. The end of the arm that is
further from the road is the pole. Used by register.py and check.py; needs .venv and data/cache/lidar/.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "shared")]
CACHE = ROOT / "data" / "cache" / "city_layers"
CELL = 0.25


def high_points(rebuild=False):
    """(x, z, height above ground) of unclassified returns 2.6 to 13 m up and at least 1 m from any roof. Cached."""
    path = CACHE / "high_points.npy"
    if path.exists() and not rebuild:
        return np.load(path)
    from lidar import common, ingest
    side = json.loads((common.DERIVED / "ground.json").read_text(encoding="utf-8"))
    ground = np.load(common.DERIVED / "ground.npy", mmap_mode="r")
    roof = ndimage.binary_dilation(np.load(common.DERIVED / "dsm_class.npy", mmap_mode="r") == 6, iterations=2)
    s = side["shiftApplied"]
    out = []
    for t in ingest.Points(json.loads((common.CACHE / "ingest.json").read_text(encoding="utf-8"))).tiles:
        keep = np.flatnonzero(np.asarray(t["c"]) == 1)
        x = np.asarray(t["x"][keep]) + np.float32(s["dx"])
        z = np.asarray(t["z"][keep]) + np.float32(s["dz"])
        ix = np.rint((x - side["minX"]) / side["cell"]).astype(np.int32)
        iz = np.rint((z - side["minZ"]) / side["cell"]).astype(np.int32)
        ok = (ix >= 0) & (iz >= 0) & (ix < side["width"]) & (iz < side["depth"])
        keep, x, z, ix, iz = keep[ok], x[ok], z[ok], ix[ok], iz[ok]
        up = np.asarray(t["y"][keep]) - ground[iz, ix]
        ok = (up > 2.6) & (up < 13) & ~roof[iz, ix]
        out.append(np.stack([x[ok], z[ok], up[ok]], 1).astype(np.float32))
    pts = np.concatenate(out)
    pts = pts[np.lexsort((pts[:, 2], pts[:, 1], pts[:, 0]))]
    CACHE.mkdir(parents=True, exist_ok=True)
    np.save(path, pts)
    return pts


def clusters(pts, lo, hi, longest, fewest=4):
    """Isolated groups of returns between two heights: list of dicts with middle, two ends, length, width, height, n."""
    p = pts[(pts[:, 2] > lo) & (pts[:, 2] < hi)]
    x0, z0 = p[:, 0].min() - 2, p[:, 1].min() - 2
    ix = ((p[:, 0] - x0) / CELL).astype(np.int64)
    iz = ((p[:, 1] - z0) / CELL).astype(np.int64)
    grid = np.zeros((iz.max() + 9, ix.max() + 9), bool)
    grid[iz, ix] = True
    lab, n = ndimage.label(ndimage.binary_dilation(grid, np.ones((3, 3), bool)), np.ones((3, 3), int))
    which = lab[iz, ix]
    order = np.argsort(which, kind="stable")
    which, p = which[order], p[order]
    out = []
    for q in np.split(p, np.flatnonzero(np.diff(which)) + 1):
        if len(q) < fewest:
            continue
        mid = np.median(q[:, :2], 0)
        d = q[:, :2] - q[:, :2].mean(0)
        val, vec = np.linalg.eigh(d.T @ d / len(q))
        axis = vec[:, 1]
        t = d @ axis
        w = d @ vec[:, 0]
        a, b = np.percentile(t, [3, 97])
        length, width = b - a, np.percentile(w, 95) - np.percentile(w, 5)
        if length > longest or width > 1.6:
            continue
        m = q[:, :2].mean(0)
        out.append({"mid": mid, "a": m + axis * a, "b": m + axis * b, "length": float(length), "width": float(width),
                    "height": float(np.percentile(q[:, 2], 90)), "n": len(q)})
    return out
