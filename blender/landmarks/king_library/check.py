"""Compares the built library with the source data and with its own dims.json and override.json. Changes nothing.

    node tools/blender.mjs blender/landmarks/king_library/check.py

Reads king_library.blend (run build.py first). Prints
  1. roof heights: rays straight down on the lidar grid (0.5 m) against data/derived/dsm_height.npy, zone by zone
  2. outline: distance between the manifest footprint and the model's walls
  3. doors: every leaf object against dims.json, a clear opening behind it, the step from the ground outside
  4. collision: valid outlines, no solid in the way of a walker (radius 0.35 m) from the street to every door
Lines marked FAIL break a promise; the exit code is 1 if there is one."""
import json
import math
import os
import sys
from collections import deque

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)

from lib import footprint, paths  # noqa: E402

import params as P  # noqa: E402
import terrain  # noqa: E402

FAILS = []


def say(ok, text):
    if not ok:
        FAILS.append(text)
    print("[check] %s %s" % ("ok  " if ok else "FAIL", text))


def bvh(objs):
    verts, polys = [], []
    for o in objs:
        n = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        polys += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


def inside(pts, ring):
    """Even-odd test for many points."""
    x, y = pts[:, 0], pts[:, 1]
    hit = np.zeros(len(pts), bool)
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if y0 != y1:
            hit ^= ((y0 > y) != (y1 > y)) & (x < x0 + (x1 - x0) * (y - y0) / (y1 - y0))
    return hit


def edge_distance(pts, ring):
    best = np.full(len(pts), 1e9)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        a, d = np.array(a, float), np.array(b, float) - np.array(a, float)
        t = np.clip(((pts - a) @ d) / max(1e-9, d @ d), 0, 1)
        best = np.minimum(best, np.hypot(*(pts - a - t[:, None] * d).T))
    return best


def lidar(frame, base):
    """Highest return as model z on the lidar grid around the building: grid points (u, v) and z."""
    d = os.path.join(paths.REPO, "data", "derived")
    with open(os.path.join(d, "dsm_height.json"), encoding="utf-8") as f:
        s = json.load(f)
    with open(os.path.join(d, "ground.json"), encoding="utf-8") as f:
        g = json.load(f)
    dsm, gnd = np.load(os.path.join(d, "dsm_height.npy")), np.load(os.path.join(d, "ground.npy"))
    y0 = g.get("y0", 26.33)
    x, z = frame.grid_to_game(0, 0)
    ix, iz = round((x - s["minX"]) / s["cell"]), round((z - s["minZ"]) / s["cell"])
    r = 160
    jj, ii = np.mgrid[iz - r:iz + r + 1, ix - r:ix + r + 1]
    X, Z = s["minX"] + ii * s["cell"], s["minZ"] + jj * s["cell"]
    uv = np.array([frame.game_to_grid(a, b) for a, b in zip(X.ravel(), Z.ravel())])
    top = (dsm[jj, ii] + gnd[jj, ii]).ravel() - y0 - base
    return uv, top, X.shape


def heights(frame, base, tree):
    uv, top, shape = lidar(frame, base)
    XY = np.array([frame.grid_to_blender(u, v) for u, v in uv])
    z = np.full(len(uv), np.nan)
    for i, (x, y) in enumerate(XY):
        h = tree.ray_cast(Vector((x, y, 80.0)), Vector((0, 0, -1)))
        if h[0] is not None:
            z[i] = h[0].z
    # cells next to a step of the model or of the lidar: half a meter sideways changes the answer there
    def steps(a):
        g = np.nan_to_num(a.reshape(shape), nan=-5.0)
        lo, hi = g.copy(), g.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                s = np.roll(np.roll(g, dy, 0), dx, 1)
                lo, hi = np.minimum(lo, s), np.maximum(hi, s)
        return (hi - lo > 1.0).ravel()
    calm = ~(steps(z) | steps(top))
    box = lambda u0, u1, v0, v1: [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    roofs = [box(a, c, b, d) for a, b, c, d, _ in P.PENTHOUSES + P.LIFT_ROOMS]
    on_box = np.zeros(len(uv), bool)
    for r in roofs:
        on_box |= inside(uv, r)
    a = P.ATRIUM_SLOPE
    zones = [("4th Street slab roof", P.TALL_SW, ~on_box), ("San Fernando slab roof", P.TALL_NE, ~on_box),
             ("roof boxes", None, on_box), ("sail (sloped roof)", box(-41.0, P.SAIL_U1, P.SAIL_V0, P.SAIL_V1), None),
             ("corner block roof", P.CORNER_BLOCK, None), ("San Fernando block roof", P.SF_BLOCK, None), ("4th Street block roof", P.SOUTH_BLOCK, None),
             ("glass box terrace", box(P.BRIDGE_U1, P.BOX_U, P.INNER_S, P.INNER_N), None), ("bridge roof", box(P.BRIDGE_U0, P.BRIDGE_U1, P.INNER_S, P.INNER_N), None),
             ("atrium, slope", box(a[0], a[2], P.INNER_S, P.INNER_N), None), ("atrium, flat glass", box(P.ATRIUM_MID[0], P.ATRIUM_MID[1], P.INNER_S, P.INNER_N), None),
             ("atrium, low roof", box(P.ATRIUM_LOW[0], P.ATRIUM_LOW[1], P.INNER_S, P.INNER_N), None)]
    ok = np.isfinite(z) & np.isfinite(top)
    print("[check] roof heights, model minus lidar in meters (cells away from steps; 'all' counts the steps too)")
    print("[check]   %-26s %6s %7s %7s %7s %7s   %s" % ("zone", "cells", "median", "p95", "worst", "all p50", "where the worst is (u, v), model, lidar"))
    seen = np.zeros(len(uv), bool)
    for name, ring, extra in zones:
        m = ok & (inside(uv, ring) if ring else True) & (extra if extra is not None else True)
        seen |= m
        q = m & calm
        d = z - top
        if q.sum() < 4:
            print("[check]   %-26s %6d  too few cells away from steps; all cells: median %+.2f" % (name, m.sum(), np.median(d[m]) if m.sum() else 0))
            continue
        w = np.flatnonzero(q)[np.abs(d[q]).argmax()]
        med = float(np.median(d[q]))
        print("[check]   %-26s %6d %+7.2f %7.2f %+7.2f %+7.2f   (%.1f, %.1f) %.2f %.2f"
              % (name, q.sum(), med, np.percentile(np.abs(d[q]), 95), d[w], np.median(d[m]), *uv[w], z[w] + base, top[w] + base))
        say(abs(med) <= 0.5, "%s: median %+.2f m" % (name, med))
    q = seen & calm
    d = np.abs(z - top)[q]
    say(np.percentile(d, 90) < 0.5, "all roofs, %d cells: median %.2f, p90 %.2f, p95 %.2f m; %.1f%% of the cells within 0.5 m" % (len(d), np.median(d), np.percentile(d, 90), np.percentile(d, 95), 100 * (d <= 0.5).mean()))
    print("[check]   highest point: model %.2f, lidar %.2f (local y)" % (np.nanmax(z[ok & seen]) + base, top[ok & seen].max() + base))


def outline(frame, base, entry, tree):
    ring = [frame.game_to_grid(x, z) for x, z in entry["footprint"][0]["outer"]]
    if math.dist(ring[0], ring[-1]) < 1e-6:
        ring.pop()
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) < 0:
        ring.reverse()                                          # counterclockwise: outside is on the right
    print("[check] outline: model wall outside (+) or inside (-) the manifest footprint, edge by edge")
    every = []
    for k, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (d[1], -d[0])
        got = []
        for i in range(int(L / 0.5)):
            s = (i + 0.5) * 0.5
            best = None
            for y in (6.5, 8.2, 11.5, 16.0, 26.0, 30.5, 35.5):
                x0, y0 = frame.grid_to_blender(a[0] + d[0] * s + n[0] * 2.5, a[1] + d[1] * s + n[1] * 2.5)
                x1, y1 = frame.grid_to_blender(a[0] + d[0] * s, a[1] + d[1] * s)
                v = Vector((x1 - x0, y1 - y0, 0)).normalized()
                h = tree.ray_cast(Vector((x0, y0, y - base)), v, 5.0)
                if h[0] is not None and (best is None or abs(2.5 - h[3]) < abs(best)):
                    best = 2.5 - h[3]
            if best is not None:
                got.append(best)
        every += got
        if L >= 3.0:
            print("[check]   edge %2d (%6.1f,%6.1f) to (%6.1f,%6.1f) %5.1f m: %s" % (k, *a, *b, L, "median %+.2f, worst %+.2f, wall found on %d%%" % (
                np.median(got), max(got, key=abs), 100 * len(got) / max(1, int(L / 0.5))) if got else "no wall within 2.5 m"))
    e = np.abs(every)
    say(np.percentile(e, 95) < 0.5, "outline, %d points: median %.2f, p95 %.2f, worst %.2f m" % (len(e), np.median(e), np.percentile(e, 95), e.max()))


def doors(frame, base, doc, ter, objs, tree):
    print("[check] doors: ground outside is the higher of the drawn terrain and the model's own paving, 0.6 m in front of the leaf")
    by = {o.name: o for o in objs}
    solid = bvh([o for n, o in by.items() if not n.startswith(("door_", "glass_entry_"))])
    seen = set()
    for d in doc["doors"]:
        out, mid = d["out"], [(d["a"][0] + d["b"][0]) / 2, (d["a"][1] + d["b"][1]) / 2]
        bad = []
        for leaf in d["leaves"]:
            o = by.get(leaf["object"])
            seen.add(leaf["object"])
            if o is None:
                bad.append("no object " + leaf["object"])
                continue
            c = [o.matrix_world @ v.co for v in o.data.vertices]
            g = [frame.game_to_grid(*frame.blender_to_game(p.x, p.y)) for p in c]
            t = (leaf["to"][0] - leaf["from"][0], leaf["to"][1] - leaf["from"][1])
            s = [((p[0] - leaf["from"][0]) * t[0] + (p[1] - leaf["from"][1]) * t[1]) / math.hypot(*t) for p in g]
            off = max(abs(min(s)), abs(max(s) - leaf["width"]), abs(min(p.z for p in c) + base - d["h"]), abs(max(p.z for p in c) + base - d["h"] - d["height"]))
            if off > 0.16:
                bad.append("%s is %.2f m off dims.json" % (leaf["object"], off))
        for t in (0.12, 0.25, 0.4, 0.6, 0.75, 0.88):
            q = [d["a"][i] + (d["b"][i] - d["a"][i]) * t for i in (0, 1)]
            X, Y = frame.grid_to_blender(q[0] + out[0] * 0.8, q[1] + out[1] * 0.8)
            A, B = frame.grid_to_blender(*q)
            way = Vector((A - X, B - Y, 0)).normalized()
            for up in (0.3, 1.0, 1.7):
                h = solid.ray_cast(Vector((X, Y, d["h"] - base + up)), way, 2.3)
                if h[0] is not None:
                    bad.append("blocked at %d%% of the width, %.2f m behind the leaf, height %.1f" % (100 * t, h[3] - 0.8, up))
        u, v = mid[0] + out[0] * 0.6, mid[1] + out[1] * 0.6
        X, Y = frame.grid_to_blender(u, v)
        h = solid.ray_cast(Vector((X, Y, d["h"] - base + 1.2)), Vector((0, 0, -1)), 3.0)
        land = ter.uv(u, v)
        own = h[0].z + base if h[0] is not None else -99.0
        say(not bad, "%s %-34s bearing %5.1f, %.2f x %.2f m, threshold %+.2f, terrain %+.2f, paving %s, step up %+.2f%s"
            % (d["id"], d["name"], d["bearingDeg"], d["width"], d["height"], d["h"], land, "%+.2f" % own if own > -90 else "none", d["h"] - max(own, land), "; " + "; ".join(bad) if bad else ""))
    left = [n for n in by if n.startswith("door_") and n not in seen]
    say(not left, "every door_ object is in dims.json%s" % (": missing " + ", ".join(left) if left else ""))


def collision(frame, base, doc, over, objs):
    polys = [[frame.game_to_grid(x, z) for x, z in p] for p in over["w%d" % P.OSM_ID]["collision"]["polygons"]]
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    tangled = 0
    for p in polys:
        E = list(zip(p, p[1:] + p[:1]))
        for i in range(len(E)):
            for j in range(i + 2, len(E)):
                if i == 0 and j == len(E) - 1:
                    continue
                (a, b), (c, d) = E[i], E[j]
                if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
                    tangled += 1
    say(not tangled, "%d collision outlines, %d crossing edges" % (len(polys), tangled))
    # a walker on a 0.2 m grid, from the street corner
    s, R = 0.2, 0.35
    u = np.arange(-72, 66, s)
    v = np.arange(-56, 56, s)
    U, V = np.meshgrid(u, v)
    pts = np.column_stack([U.ravel(), V.ravel()])
    shut = np.zeros(len(pts), bool)
    for p in polys:
        shut |= inside(pts, p) | (edge_distance(pts, p) < R)
    free = ~shut.reshape(U.shape)
    cell = lambda q: (int(round((q[1] - v[0]) / s)), int(round((q[0] - u[0]) / s)))
    reach = np.zeros_like(free)
    start = cell(P.ab(-9.0, -9.0))
    reach[start] = True
    todo = deque([start])
    while todo:
        j, i = todo.popleft()
        for a, b in ((j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)):
            if 0 <= a < free.shape[0] and 0 <= b < free.shape[1] and free[a, b] and not reach[a, b]:
                reach[a, b] = True
                todo.append((a, b))
    for d in doc["doors"]:
        q = [(d["a"][k] + d["b"][k]) / 2 + d["out"][k] * 0.8 for k in (0, 1)]
        say(bool(reach[cell(q)]), "a walker gets from the street corner to %s %s" % (d["id"], d["name"]))
    e = P.ARCADE / 2
    for name, q in (("city arcade, 4th Street side", P.ab(12.0, e)), ("city arcade, San Fernando side", P.ab(e, 12.0))):
        say(bool(reach[cell(q)]), "%s can be walked" % name)
    # solid parts at body height that no outline covers
    worst = (0.0, None)
    far, spots = 0, {}
    for o in objs:
        if o.name.startswith(("interior_hint", "door_", "glass_entry_")):
            continue
        for f in o.data.polygons:
            if abs((o.matrix_world.to_3x3() @ f.normal).z) > 0.5:
                continue
            c = [o.matrix_world @ o.data.vertices[i].co for i in f.vertices]
            z0, z1 = min(p.z for p in c) + base, max(p.z for p in c) + base
            g = np.array([frame.game_to_grid(*frame.blender_to_game(p.x, p.y)) for p in c])
            floor = max(P.podium_z(*g.mean(0)), -1.2)
            if z1 < floor + 0.55 or z0 > floor + 1.7:
                continue
            d = np.min([np.where(inside(g, p), 0.0, edge_distance(g, p)) for p in polys], axis=0)
            if d.max() > 0.3:
                far += 1
                at = tuple(int(round(x)) for x in g[d.argmax()])
                spots[at] = max(spots.get(at, 0.0), round(float(d.max()), 2))
            if d.max() > worst[0]:
                worst = (float(d.max()), (o.name, g[d.argmax()].round(1).tolist(), round(z0, 2), round(z1, 2)))
    print("[check]   parts at body height outside the outlines: %d faces by more than 0.3 m, worst %.2f m %s" % (far, *worst))
    for at, d in sorted(spots.items(), key=lambda x: -x[1])[:12]:
        print("[check]     near (u, v) = %s: %.2f m" % (at, d))


def main():
    bpy.ops.wm.open_mainfile(filepath=paths.landmark("king_library", "king_library.blend"))
    b = footprint.building(P.OSM_ID)
    entry = b["manifest"]
    frame = footprint.Frame(b["anchor"], P.THETA)
    base = P.base_y(entry)
    ter = terrain.Terrain(frame)
    with open(os.path.join(HERE, "dims.json"), encoding="utf-8") as f:
        doc = json.load(f)
    with open(os.path.join(HERE, "override.json"), encoding="utf-8") as f:
        over = json.load(f)
    say(abs(doc["model"]["baseY"] - entry["baseY"]) < 1e-3 and abs(base - entry["baseY"]) < 1e-3, "baseY %.3f here, %.3f in the manifest" % (base, entry["baseY"]))
    objs = [o for o in bpy.data.collections["model"].all_objects if o.type == "MESH"]
    main_objs = [o for o in objs if "canopy" not in o.name]
    shell = bvh([o for o in main_objs if o.name != "interior_hint"])
    heights(frame, base, shell)
    outline(frame, base, entry, shell)
    doors(frame, base, doc, ter, main_objs, shell)
    collision(frame, base, doc, over, main_objs)
    print("[check] %s" % ("%d problems" % len(FAILS) if FAILS else "all checks passed"))
    sys.stdout.flush()
    if FAILS:
        sys.exit(1)


if __name__ == "__main__":
    main()
