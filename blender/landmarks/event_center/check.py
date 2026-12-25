"""Checks the built model against the survey, the ground and its own data file. About 20 s, no GPU.

    node tools/blender.mjs --open blender/landmarks/event_center/event_center.blend blender/landmarks/event_center/check.py
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import court  # noqa: E402
import params as P  # noqa: E402
from kit import in_poly, seg_dist  # noqa: E402
from lib import footprint, lidar  # noqa: E402
from terrain import Terrain  # noqa: E402

FR = footprint.Frame(P.ANCHOR, P.THETA)
bad = []


def say(ok, what):
    print("  %-5s %s" % ("ok" if ok else "FAIL", what))
    if not ok:
        bad.append(what)


def tree(objects):
    vs, fs = [], []
    for o in objects:
        k = len(vs)
        vs += [o.matrix_world @ v.co for v in o.data.vertices]
        fs += [[k + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


def W(u, v, y):
    return Vector((*FR.grid_to_blender(u, v), y))


def D(u, v, y=0.0):
    return Vector((*FR.grid_to_blender(u, v), y))


def main():
    near = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("event_center_lod1")]
    far = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("event_center_lod1")]
    dims = json.load(open(os.path.join(HERE, "dims.json"), encoding="utf-8"))
    all_near, all_far = tree(near), tree(far)
    down = Vector((0, 0, -1))
    ring = [tuple(p) for p in dims["outdoors"]["outline"]]

    print("heights against the lidar raster, one sample per 0.5 m, at least 1 m from every step in height")
    us, vs, h = lidar.sample_grid(FR, -84.0, 72.0, -36.0, 38.0, 0.5)
    h = h + lidar.sample_grid(FR, -84.0, 72.0, -36.0, 38.0, 0.5, name="ground")[2] - 26.33      # the raster holds heights over the ground, the ground NAVD88
    model, model_far = np.full(h.shape, np.nan), np.full(h.shape, np.nan)
    for j, v in enumerate(vs):
        for i, u in enumerate(us):
            if not in_poly(u, v, ring) and not (-19 < u < 59.3 and -34.07 < v < 35.77):
                continue
            hit = all_near.ray_cast(W(u, v, 40.0), down)
            model[j, i] = hit[0].z if hit[0] else np.nan
            hit = all_far.ray_cast(W(u, v, 40.0), down)
            model_far[j, i] = hit[0].z if hit[0] else np.nan
    k = 2

    def spread(a):
        hi, lo = np.full(a.shape, -1e9), np.full(a.shape, 1e9)
        for dj in range(-k, k + 1):
            for di in range(-k, k + 1):
                b = np.roll(np.roll(a, dj, 0), di, 1)
                hi, lo = np.fmax(hi, b), np.fmin(lo, b)
        return hi - lo

    flat = (spread(model) < 2.6) & (spread(h) < 2.6) & np.isfinite(model) & np.isfinite(h)
    U, V = np.meshgrid(us, vs)
    zones = {"all roofs and terraces": np.ones_like(flat), "arena roof": (np.abs(V - .85) < 32) & (U > -18) & (U < 53),
             "flat roof of the arena": (np.abs(V - .85) < 19.5) & (U > -18) & (U < 53), "upper concourse roof": (U > -35.5) & (U < -24.5) & (np.abs(V - .85) < 14),
             "Sport Club roof": (U > -49) & (U < -43.5) & (np.abs(V) < 16.5), "south terrace": (V < -18.5) & (U < -38) & (U > -69), "north plaza": (V > 18) & (U < -50.5),
             "south stair": (V < -18) & (V > -26) & (U < -69.5), "north stair": (V > 7.6) & (V < 15.6) & (U < -72.5), "east ring and annexes": U > 59.8}
    for name, z in zones.items():
        s = flat & z
        d = (model - h)[s]
        if len(d) < 8:
            continue
        e, f = np.abs(d), np.abs((model_far - h)[s])
        f = f[np.isfinite(f)]
        line = "%-24s %6d samples  median %+.2f  half within %.2f  90%% within %.2f  beyond 0.5 m %4.1f%%   far model: 90%% within %.2f" % (
            name, len(d), np.median(d), np.median(e), np.quantile(e, .9), 100 * np.mean(e > .5), np.quantile(f, .9))
        say(abs(np.median(d)) < .15 and np.quantile(e, .9) < .5, line)

    print("wall lines against the mapped outline (which is turned 0.7-0.9 degrees against the walls)")
    b = footprint.building(P.OSM_ID)
    osm = [FR.game_to_grid(*q) for q in b["ring"]]
    gaps = []
    for i in range(len(osm)):
        p, q = osm[i - 1], osm[i]
        n = max(1, int(math.dist(p, q)))
        for t in range(n):
            w = (p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n)
            gaps.append((min(seg_dist(*w, a, c) for a, c in OUTER(ring)), w))
    far_off = max((min(seg_dist(*q, a, c) for a, c in OUTER(ring)), q) for q in osm)
    print("     mapped corner furthest off: %.2f m at (%.1f, %.1f)" % (far_off[0], *far_off[1]))
    worst = max(gaps)
    print("     mapped line furthest off: %.2f m at (%.1f, %.1f)" % (worst[0], *worst[1]))
    gaps = np.array([g[0] for g in gaps])
    say(np.quantile(gaps, .9) < .75, "distance from the mapped outline to the nearest wall line: median %.2f m, 90%% within %.2f m, largest %.2f m" % (np.median(gaps), np.quantile(gaps, .9), gaps.max()))

    print("the court's paving over the ground the game drapes (which its own mesh follows within about 0.03 m here)")
    ground, blurred = Terrain(), Terrain(P.BLUR)
    edge = court.outline(12)
    low = []
    for u in np.arange(-81.7, -45.5, .2):
        for v in np.arange(-16.8, 16.1, .2):
            if not in_poly(u, v, edge) or min(seg_dist(u, v, edge[i - 1], edge[i]) for i in range(len(edge))) < .05:
                continue
            y = blurred.at(*FR.grid_to_game(u, v))
            hit = all_near.ray_cast(W(u, v, 2.2), down)
            if hit[0] is None:
                low.append((-9, u, v))
            else:
                low.append((hit[0].z - y, u, v))
    a = np.array(low)
    say(a[:, 0].min() > .045, "%d samples, paving %.3f to %.3f m over it at the lowest places" % (len(a), a[:, 0].min(), np.quantile(a[:, 0], .5)))

    far_low = min(((all_far.ray_cast(W(u, v, 2.2), down)[0] or Vector((0, 0, -9))).z - blurred.at(*FR.grid_to_game(u, v)), u, v) for _, u, v in low[::5])
    say(far_low[0] > .045, "far model: %.3f m over it at the lowest place, (%.1f, %.1f)" % far_low)

    print("ground around the walls")
    gap = []
    for i in range(len(ring)):
        p, q = ring[i - 1], ring[i]
        for t in range(max(1, int(math.dist(p, q)))):
            gap.append(ground.at(*FR.grid_to_game(p[0] + (q[0] - p[0]) * t / max(1, int(math.dist(p, q))), p[1] + (q[1] - p[1]) * t / max(1, int(math.dist(p, q))))))
    say(min(gap) > P.BASE + .1, "terrain along the walls %.2f to %.2f m; walls start at %.2f" % (min(gap), max(gap), P.BASE))

    print("doors and glass from dims.json: is there something to see, and an opening behind it?")
    shell = tree([o for o in near if not o.name.startswith(("door_", "glass_entry_"))])
    parts = {o.name: tree([o]) for o in near if o.name.startswith(("door_", "glass_entry_"))}
    n = blocked = 0
    for r in dims["doors"] + dims["roofDoors"] + dims["glazedFronts"]:
        if r["object"] not in parts:
            print("     %s is part of %s: no opening behind it" % (r["name"], r["object"]))
            continue
        glass = r["object"].startswith("glass")
        fs, gs = ([(k + .5) / 13 for k in range(13)], [(k + .5) / 7 for k in range(7)]) if glass else ((.331, .731), (.3, .75))
        drawn = clear = 0
        for f in fs:
            for g in gs:
                u, v = (r["a"][c] + (r["b"][c] - r["a"][c]) * f for c in (0, 1))
                o, d = W(u + r["out"][0] * .5, v + r["out"][1] * .5, r["h"] + r["height"] * g + .017), D(-r["out"][0], -r["out"][1])
                drawn += parts[r["object"]].ray_cast(o, d, .95)[0] is not None
                clear += shell.ray_cast(o, d, 1.6)[0] is None           # 1.1 m behind the wall face; window bars belong to the wall
        total = len(fs) * len(gs)
        good = (drawn > .6 * total and clear > .5 * total) if glass else drawn == clear == total
        n += 1
        if not good:
            blocked += 1
            print("     %s (%s): drawn %d, open behind %d of %d" % (r.get("id", r["name"]), r["name"], drawn, clear, total))
    say(blocked == 0, "%d of %d doors and windows are drawn by their own object and open behind it" % (n - blocked, n))

    print("rings: none crosses itself")
    game = json.load(open(os.path.join(HERE, "override.json"), encoding="utf-8"))["w%d" % P.OSM_ID]["collision"]["polygons"]
    rings = [("outline", dims["outdoors"]["outline"])] + [(q["id"], q["ring"]) for q in dims["outdoors"]["surfaces"] + dims["outdoors"]["blocks"]]
    rings += [("override %d" % i, q) for i, q in enumerate(game)] + [("open %d" % i, q) for i, q in enumerate(dims["collisionOpen"]["polygons"])]
    crossed = [name for name, q in rings if crosses(q)]
    say(not crossed, "%d rings, crossed: %s" % (len(rings), crossed or "none"))
    print("[event_center check] %s" % ("all good" if not bad else "%d problems" % len(bad)))


def crosses(q):
    side = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    n = len(q)
    for i in range(n):
        a, b = q[i], q[(i + 1) % n]
        for j in range(i + 2, n):
            if (j + 1) % n == i:
                continue
            c, d = q[j], q[(j + 1) % n]
            if side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0 and max(min(a[0], b[0]), min(c[0], d[0])) <= min(max(a[0], b[0]), max(c[0], d[0])) \
                    and max(min(a[1], b[1]), min(c[1], d[1])) <= min(max(a[1], b[1]), max(c[1], d[1])):
                return True
    return False


def OUTER(ring):
    """Ground outline plus the walls that stand over the bays: the map draws the building from above."""
    segs = [(ring[i - 1], ring[i]) for i in range(len(ring))]
    s, n = P.V_S, 2 * P.V0 - P.V_S
    segs += [((P.U_CORNER_W, s), (P.U_BLOCK_E, s)), ((P.U_BLOCK_E, s), (P.U_BLOCK_E, P.V_RING)), ((P.U_BLOCK_E, 2 * P.V0 - P.V_RING), (P.U_BLOCK_E, n)), ((P.U_BLOCK_E, n), (P.U_CORNER_W, n)),
             ((-69.26, -26.42), (-69.26, -17.6)), ((-72.31, P.PYLON_N[1]), (-72.31, 16.04)),            # the map leaves the outside stairs out
             ((P.U_W, -26.42), (-69.26, -26.42)), ((P.U_W, 16.04), (-72.31, 16.04)),
             (P.CANOPY[0], P.CANOPY[1]), ((P.SPORT[0], P.V_COURT_N), (P.SPORT[0], P.MEDAL[3])), ((P.U_RING, P.DOCK[0]), (P.U_RING, P.DOCK[1]))]
    c = [(P.E_DRUM[0] + P.E_DRUM[2] * math.cos(i * math.pi / 24), P.E_DRUM[1] + P.E_DRUM[2] * math.sin(i * math.pi / 24)) for i in range(48)]
    return segs + [(c[i - 1], c[i]) for i in range(48)]


main()
