"""Where the real lane lines are: road paint reflects the lidar pulse, so it shows in the 2020 survey's intensity.

    .venv/Scripts/python.exe tools/nav/lidar_paint.py raster   # survey tiles -> .tmp/nav/intensity.npy, 0.25 m, about two minutes
    .venv/Scripts/python.exe tools/nav/lidar_paint.py fit      # each street: painted lines found, against where the lanes put them

Not part of the build. `fit` proposes; a person looks (compare.py) and writes what holds up into overrides.json, "section".
Numbers are meters to the right of the drawn line, along the direction the way was drawn.
"""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "shared"), str(ROOT / "pipeline")]
OUT = ROOT / ".tmp" / "nav" / "intensity.npy"
X0, Z0, X1, Z1, CELL = -400.0, -597.0, 840.0, 480.0, 0.25
W, H = int((X1 - X0) / CELL), int((Z1 - Z0) / CELL)
SHIFT = (-0.64, -0.15)      # survey -> map frame, measured by the lidar pipeline (pipeline/README.md)


def raster():
    import laspy
    from lidar import ingest
    total, count = np.zeros(W * H), np.zeros(W * H)
    for p in ingest.tile_paths():
        with laspy.open(str(p)) as rd:
            h = rd.header
            f = ingest.LocalPoly(ingest.header_crs(h, p.name)["horizontal"], h.mins, h.maxs)
            for pts in rd.chunk_iterator(2_000_000):
                keep = (np.asarray(pts.classification) == 2) & ~np.asarray(pts.withheld, bool)
                x, z = f(np.asarray(pts.x)[keep], np.asarray(pts.y)[keep])
                ix = np.floor((x + SHIFT[0] - X0) / CELL).astype(np.int64)
                iz = np.floor((z + SHIFT[1] - Z0) / CELL).astype(np.int64)
                ok = (ix >= 0) & (ix < W) & (iz >= 0) & (iz < H)
                k = iz[ok] * W + ix[ok]
                total += np.bincount(k, np.asarray(pts.intensity)[keep].astype(np.float64)[ok], W * H)
                count += np.bincount(k, minlength=W * H)
        print(p.name, flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.save(OUT, np.where(count > 0, total / np.maximum(count, 1), np.nan).reshape(H, W).astype(np.float32))


def fit():
    from scipy.ndimage import gaussian_filter1d, map_coordinates
    import control
    import geo
    import osm
    import roads
    import section
    m = osm.Map()
    R = roads.Roads(m, geo.Obstacles(m.solid))
    control.assign(R)
    img = np.load(OUT)
    seen = (~np.isnan(img)).astype(np.float32)
    img = np.nan_to_num(img)
    across = np.arange(-14, 14.01, 0.1)
    busy = [(j["x"], j["z"]) for j in R.junctions.values() if j["control"] in ("signal", "stop")]
    runs = defaultdict(list)
    for run, w, tags in R.runs:
        if tags["highway"] in osm.STREETS:
            runs[w].append([p for _, p in run])
    for w in sorted(runs, key=lambda w: (m.ways[w][1].get("name", ""), w)):
        rows = []
        for pts in runs[w]:
            L = geo.length(pts)
            for s in np.arange(2.0, L - 2.0, 0.4):
                p = geo.at(pts, s)
                if any(geo.dist(p, b) < 15 for b in busy):
                    continue
                d = geo.unit(geo.at(pts, max(0.0, s - 1)), geo.at(pts, min(L, s + 1)))
                at = [(p[1] + d[0] * across - Z0) / CELL - 0.5, (p[0] - d[1] * across - X0) / CELL - 0.5]
                a, b = map_coordinates(img, at, order=1), map_coordinates(seen, at, order=1)
                rows.append(np.where(b > 0.3, a / np.maximum(b, 0.3), np.nan))
        tags = m.ways[w][1]
        sec = section.read(tags, m.overrides["section"].get(str(w)))
        if len(rows) < 12:
            print("%s w%d: too short to tell" % (tags.get("name"), w))
            continue
        a = np.array(rows)
        some = np.isfinite(a).sum(axis=0) > 5
        prof = np.where(some, np.nansum(np.clip(np.nan_to_num(a), 0, 9000), axis=0) / np.maximum(np.isfinite(a).sum(axis=0), 1), 0)
        hp = gaussian_filter1d(prof, 1.2) - gaussian_filter1d(prof, 9)
        found = ["%.1f(%d)" % (across[k], hp[k]) for k in range(1, len(across) - 1)
                 if hp[k] > hp[k - 1] and hp[k] >= hp[k + 1] and hp[k] > 120 and abs(across[k]) < 12]
        placed = sec.placed()
        lines = [o + s.width / 2 for (s, o), (t, _) in zip(placed, placed[1:]) if "park" not in (s.use, t.use)]
        text = "%s w%d n%d %s half %.1f" % (tags.get("name"), w, len(rows), "".join(s.use[0] + {1: ">", -1: "<", 0: "o"}[s.dir] for s, _ in placed), sec.total() / 2)
        if lines:
            tries = np.arange(-3, 3.01, 0.1)
            score = [np.mean([np.interp(q + t, across, hp) for q in lines]) for t in tries]
            k = int(np.argmax(score))
            text += " | lines %s now %.0f, best %+.1f (%.0f)" % (["%.1f" % q for q in lines], np.interp(0, tries, score), tries[k], score[k])
        print(text, "| paint", " ".join(found))


if __name__ == "__main__":
    {"raster": raster, "fit": fit}[sys.argv[1]]()
