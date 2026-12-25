"""Checks the four halls against the source data and the budgets. About a minute, no Blender needed.

    PYTHONUTF8=1 .venv/Scripts/python.exe blender/landmarks/campus_village/check.py

Roofs    top surface of the full model against data/derived/dsm_height.npy (0.5 m cells, one metre in from the outline)
Outline  what you see from above, eaves and slabs included, against the lidar's building cells and the OSM footprint;
         the walls themselves against OSM for information (OSM is drawn round the eaves)
Base     lowest wall foot against the lowest ground along the outline
Faces    zero-area and doubled faces, both levels of detail
Budget   triangles, draw calls and size of the shipped GLBs, and whether override.json matches params.py
"""
import collections
import importlib
import json
import os
import struct
import sys

import numpy as np
from shapely import contains_xy
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, "..", ".."))]
from lib import footprint, paths  # noqa: E402

import kit  # noqa: E402
import override  # noqa: E402
import params  # noqa: E402

LIMIT = {0: (120000, 4.0), 1: (8000, 1.0)}
RING = {"a": params.A, "b": params.B, "c": params.C, "2": params.CV2}


def grid(name):
    d = os.path.join(paths.REPO, "data", "derived")
    with open(os.path.join(d, name + ".json"), encoding="utf-8") as f:
        return np.load(os.path.join(d, name + ".npy"), mmap_mode="r"), json.load(f)


def tops(k, frame, side):
    """Highest face over every lidar cell: {(ix, iz): height}. Faces may be concave, so cells are tested against the outline."""
    top = {}
    c, o = side["cell"], np.array([side["minX"], side["minZ"]])
    for faces in k.faces.values():
        for f in faces:
            p = np.array(f[0], float)
            xz = np.array([frame.grid_to_game(u, v) for u, v in p[:, :2]])
            q = np.column_stack([xz, p[:, 2]])
            n = sum(np.cross(q[i] - q[0], q[i + 1] - q[0]) for i in range(1, len(q) - 1))
            if abs(n[2]) < 1e-3 * np.linalg.norm(n) or abs(n[2]) < 1e-6:
                continue
            lo, hi = np.ceil((xz.min(0) - o) / c).astype(int), np.floor((xz.max(0) - o) / c).astype(int)
            if (hi < lo).any():
                continue
            ix, iz = (g.ravel() for g in np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)))
            x, z = o[0] + ix * c, o[1] + iz * c
            hit = contains_xy(Polygon(xz), x, z)
            for a, b, y in zip(ix[hit], iz[hit], (q[0, 2] - (n[0] * (x - q[0, 0]) + n[1] * (z - q[0, 1])) / n[2])[hit]):
                if y > top.get((a, b), -99):
                    top[a, b] = y
    return top


def bad_faces(k):
    bad, seen = 0, collections.Counter()
    for faces in k.faces.values():
        for f in faces:
            p = np.array(f[0], float)
            a = sum(np.cross(p[i], p[(i + 1) % len(p)]) for i in range(len(p)))
            q = [tuple(np.rint(x * 1024).astype(int)) for x in p]
            bad += np.linalg.norm(a) / 2 < 1e-5 or len(set(q)) < len(q)
            seen[tuple(sorted(set(q)))] += 1
    return bad + sum(c - 1 for c in seen.values())


def glb(path):
    with open(path, "rb") as f:
        n = struct.unpack("<5I", f.read(20))[3]
        g = json.loads(f.read(n))
    pr = [p for m in g["meshes"] for p in m["primitives"]]
    return sum(g["accessors"][p["indices"]]["count"] // 3 for p in pr), len(pr), os.path.getsize(path) / 1048576


def rings(shape):
    return [g.exterior for g in getattr(shape, "geoms", [shape]) if g.area > 4]


def spread(a, b):
    """Distances from points every 0.25 m along the outlines of a to those of b."""
    line = unary_union(rings(b))
    return np.array([line.distance(e.interpolate(s)) for e in rings(a) for s in np.arange(0, e.length, 0.25)])


def silhouette(k, frame, z):
    """The model seen from above, everything higher than z."""
    q = []
    for faces in k.faces.values():
        for f in faces:
            p = np.array(f[0], float)
            if p[:, 2].min() > z:
                g = Polygon([frame.grid_to_game(u, v) for u, v in p[:, :2]])
                if g.area > 0.004 and g.is_valid:
                    q.append(g)
    return unary_union(q).buffer(0.03).buffer(-0.03)


def main():
    dsm, side = grid("dsm_height")
    gnd, _ = grid("ground")
    cls, _ = grid("dsm_class")
    with open(os.path.join(paths.REPO, "data", "derived", "lidar_meta.json"), encoding="utf-8") as f:
        y0 = json.load(f)["y0"]["navd88Meters"]                       # the lidar grids are heights above sea level
    ground = override.terrain()
    with open(os.path.join(HERE, "override.json"), encoding="utf-8") as f:
        over = json.load(f)
    fails = []

    def test(ok, what):
        if not ok:
            fails.append(what)
        return "" if ok else "  <-- FAIL"
    for n, way in params.WAY.items():
        b = footprint.building(way)
        fr, m, base = b["frame"], b["manifest"], params.BASE_Y[n]
        osm = Polygon(m["footprint"][0]["outer"]).buffer(0)
        ring = Polygon([fr.grid_to_game(*p[:2]) for p in RING[n]["ring"]]).buffer(0)
        print("== " + params.NAME[n])
        ks = []
        for lod in (0, 1):
            k = kit.Kit(params.NAME[n] + ("_lod1" if lod else ""), lod, base)
            importlib.import_module(override.MODULE[n]).build(k)
            ks.append(k)
            tris, draws, mb = glb(os.path.join(paths.MODELS_LANDMARKS, k.name + ".glb"))
            bad = bad_faces(k)
            print("   lod%d  %6d triangles, %d draw calls, %.2f MB, %d faulty faces%s" % (lod, tris, draws, mb, bad, test(tris == k.tris() and tris <= LIMIT[lod][0] and mb <= LIMIT[lod][1] and not bad, k.name + " budget or faces, or GLB older than the scripts")))
        core = prep(ring.buffer(-1.0))
        d = []
        top = tops(ks[0], fr, side)
        for (ix, iz), y in top.items():
            if core.contains(Point(side["minX"] + ix * side["cell"], side["minZ"] + iz * side["cell"])) and dsm[iz, ix] > 3:
                d.append(y - float(dsm[iz, ix] + gnd[iz, ix]) + y0)
        d = np.array(d)
        a = np.abs(d)
        print("   roof   %d cells: median %+.2f m, typical error %.2f m, 90%% within %.2f m, %.1f%% off by more than 2 m%s" % (len(d), np.median(d), np.median(a), np.quantile(a, .9), 100 * (a > 2).mean(), test(np.median(a) < 0.5, n + " roof")))
        sil = silhouette(ks[0], fr, base + 2.6)
        mine = {q for q, y in top.items() if y > base + 2.6}
        x0, z0, x1, z1 = osm.union(sil).buffer(1).bounds
        near = prep(osm.union(sil).buffer(1.0))
        cells = [(ix, iz) for ix in range(int((x0 - side["minX"]) * 2), int((x1 - side["minX"]) * 2) + 2) for iz in range(int((z0 - side["minZ"]) * 2), int((z1 - side["minZ"]) * 2) + 2)]
        lidar = {(ix, iz) for ix, iz in cells if cls[iz, ix] == 6 and dsm[iz, ix] > 2.6 and near.contains(Point(side["minX"] + ix / 2, side["minZ"] + iz / 2))}
        more, less = len(mine - lidar) / 4, len(lidar - mine) / 4
        s, t, w = spread(sil, osm), spread(osm, sil), spread(ring, osm)
        run = sum(e.length for e in rings(sil))
        print("   plan   against lidar: %.0f%% overlap, %.0f m2 too much and %.0f m2 missing, or %.2f m along the outline%s" % (100 * len(mine & lidar) / len(mine | lidar), more, less, (more + less) / run, test((more + less) / run < 0.5, n + " outline")))
        print("          against OSM: mean %.2f m, 90%% within %.2f m, worst %.2f m; back: mean %.2f m, worst %.2f m; area %.0f m2, OSM %.0f m2; walls alone: mean %.2f m" % (s.mean(), np.quantile(s, .9), s.max(), t.mean(), t.max(), sil.area, osm.area, w.mean()))
        foot = min(np.array(f[0], float)[:, 2].min() for F in ks[0].faces.values() for f in F)
        low = min(ground(*ring.exterior.interpolate(q).coords[0]) for q in np.arange(0, ring.exterior.length, 0.5))
        print("   base   ground floor at %.2f, walls go down to %.2f, lowest ground on the outline %.2f%s" % (base, foot, low, test(foot < low, n + " base")))
        o = over["w%d" % way]
        ok = o["baseY"] == base and o["height"] == params.WALL_TOP[n] and all(Polygon(p).is_valid for p in o["collision"]["polygons"])
        print("   entry  baseY %.2f, walls %.2f m, %d collision outlines%s" % (o["baseY"], o["height"], len(o["collision"]["polygons"]), test(ok, n + " override.json is old: run override.py")))
    print("PASS" if not fails else "FAIL: " + "; ".join(fails))
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
