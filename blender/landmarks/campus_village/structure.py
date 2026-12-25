"""Writes structure.json: every outdoor surface of the four halls that people can stand on, and the solid parts around them.

    PYTHONUTF8=1 .venv/Scripts/python.exe blender/landmarks/campus_village/structure.py

Format: a list of `Structure` (shared/types.ts), one per building, world meters. An entry can also have `terrain`
patches, where the 1 m ground buries something. They are fixed numbers, because the game's terrain already contains them. Floors are noted by the model scripts themselves (kit.Kit.stand), so they are the surfaces you see.
Blocks have heights: the building, railings and low walls (from the model's upright faces), and the solid underside of
every raised floor, in slices that rise with the steps, so nobody walks into a stoop from the side.
Afterwards a walker (radius 0.35 m, 1.8 m tall, steps up 0.4 m) is let loose around each hall: it must reach every floor.
"""
import importlib
import json
import math
import os
import sys
from collections import deque

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, "..", ".."))]
from lib import footprint  # noqa: E402

import kit  # noqa: E402
import override  # noqa: E402
import params  # noqa: E402

R = override.R
LOW = -2.0
RADIUS, TALL, STEP = 0.35, 1.8, 0.4
# name, outline in the grid frame, level. Campus Village 2: the glass of the open south-western bays starts at 1.45, the ground
# there was 1.48 to 1.74.
PATCH = {"2": [("campus_village_2_bays", (-15.45, -11.30, -28.70, -19.60), 1.42)]}


def solids():
    """Closed ground-floor plans, without the raised floors."""
    a, b, c = params.A, params.B, params.C
    A = [override.ring(a), R(-12.7, -7.6, -21.6, -18.3), R(15.10, 17.55, -22.6, -19.4)]
    B = [override.ring(b), R(-31.80, -26.9, -13.2, 17.0), R(-15.2, -0.2, -11.15, 14.84).difference(R(-0.47, 0.0, -0.5, 4.1))]
    C = override.solids()["c"][:2] + [R(-21.44, -13.25, 20.6, 22.4)]
    Q = override.solids()["2"][0]                                    # brick plinths close the bays with a raised floor
    return {"a": A, "b": B, "c": C, "2": [Q]}


def height(f, u, v):
    if f["slope"] is None:
        return f["y"]
    u0, v0, y0, u1, v1, y1 = f["slope"]
    t = ((u - u0) * (u1 - u0) + (v - v0) * (v1 - v0)) / ((u1 - u0) ** 2 + (v1 - v0) ** 2)
    return y0 + (y1 - y0) * min(1.0, max(0.0, t))


def under(f):
    """The body of a raised floor as slices (outline, top), each just below the surface."""
    p = Polygon(f["ring"])
    if f["slope"] is None:
        return [(p, f["y"] - 0.02)]
    u0, v0, y0, u1, v1, y1 = f["slope"]
    n = max(1, math.ceil(abs(y1 - y0) / 0.16))
    d = np.array([u1 - u0, v1 - v0])
    L = np.linalg.norm(d)
    d /= L
    s = np.array([-d[1], d[0]]) * 50
    out = []
    for i in range(n):
        a, b = np.array([u0, v0]) + d * L * i / n, np.array([u0, v0]) + d * L * (i + 1) / n
        q = p.intersection(Polygon([a - s, a + s, b + s, b - s]))
        if q.area > 0.01:
            out.append((q, min(y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n) - 0.02))
    return out


def blocks(n, k, frame, ground):
    """(outline, lo, hi) in the grid frame. Walls over head height join the building; railings, planters and low walls stay apart."""
    solid = unary_union(solids()[n])
    top = params.BASE_Y[n] + params.WALL_TOP[n]
    fl = [(Polygon(f["ring"]).buffer(0.02), f) for f in k.floors]
    high, low = [], []
    for faces in k.faces.values():
        for f in faces:
            p = np.array(f[0], float)
            c = p.mean(0)
            g = ground(*frame.grid_to_game(c[0], c[1]))
            z0, z1 = p[:, 2].min(), p[:, 2].max()
            if z0 > g + 4.5 or z1 < g + override.STEP:
                continue
            g = max([g] + [height(q, c[0], c[1]) for r, q in fl if r.contains(Point(c[0], c[1]))])
            if z0 > g + override.HEAD or z1 < g + override.STEP:
                continue
            q = p[:, :2]
            d = q - q.mean(0)
            e = np.linalg.svd(d)[2][0]
            t = d @ e
            if np.abs(d - np.outer(t, e)).max() > 0.12:             # a floor or a soffit, not a wall
                continue
            s = LineString([q.mean(0) + e * t.min(), q.mean(0) + e * max(t.max(), t.min() + 0.02)])
            if not solid.buffer(-0.02).contains(s):
                (high if z1 > g + 3.2 else low).append((s.buffer(0.05, cap_style="square"), z0, z1))
    close = lambda g, r: g.buffer(r, join_style="mitre").buffer(-r, join_style="mitre").simplify(0.04)
    parts = lambda g: [q for q in getattr(g, "geoms", [g]) if q.area > 0.004]
    body = close(unary_union([solid] + [q[0] for q in high]), 0.12)
    out = [(Polygon(q.exterior, [h for h in q.interiors if Polygon(h).area > 6]), LOW, top) for q in parts(body)]
    # low things: group what touches, then cut long sloping ones into lengths so each keeps its own height
    tree = shapely.STRtree([q[0] for q in low]) if low else None
    group = close(unary_union([q[0] for q in low]).difference(body), 0.09) if low else Polygon()
    hug = body.buffer(0.18)                                           # sills, frames and pipes on the walls stop nobody
    for q in parts(group):
        if hug.contains(q):
            continue
        u0, v0, u1, v1 = q.bounds
        m, w = max(1, round((u1 - u0) / 3)), max(1, round((v1 - v0) / 3))
        cells = [q.intersection(box(u0 + (u1 - u0) * i / m, v0 + (v1 - v0) * j / w, u0 + (u1 - u0) * (i + 1) / m, v0 + (v1 - v0) * (j + 1) / w)) for i in range(m) for j in range(w)]
        z = [[low[i] for i in tree.query(c, "intersects") if low[i][0].intersection(c).area > 1e-3] for c in cells]
        z = [(min(h[1] for h in hs), max(h[2] for h in hs)) if hs else None for hs in z]
        if all(h is None or max(abs(h[0] - g[0]), abs(h[1] - g[1])) < 0.15 for h in z for g in z if g):
            hs = [h for h in z if h]
            cells, z = [q], [(min(h[0] for h in hs), max(h[1] for h in hs))]
        for c, h in zip(cells, z):
            out += [(r, h[0], h[1]) for r in parts(c) if h and r.geom_type == "Polygon"]
    for f in k.floors:
        out += [(q, LOW, hi) for q, hi in under(f)]
    return out


def plain(p):
    """A polygon with holes as polygons without: cut through each hole."""
    if not p.interiors:
        return [p]
    c = Polygon(p.interiors[0]).centroid
    u0, v0, u1, v1 = p.bounds
    return [r for half in (box(u0 - 1, v0 - 1, c.x, v1 + 1), box(c.x, v0 - 1, u1 + 1, v1 + 1)) for q in getattr(p.intersection(half), "geoms", [p.intersection(half)]) if q.geom_type == "Polygon" for r in plain(q)]


# ---------------------------------------------------------------------------------------------------- walking test
def edges(s, ground):
    """Where can somebody on a floor walk off an edge higher than a step? Returns {floor id: open length in meters}."""
    F = [(Polygon(f["ring"]), f) for f in s["floors"]]
    B = [(Polygon(b["ring"]).buffer(0), b["lo"], b["hi"]) for b in s["blocks"]]

    def at(f, x, z):
        if "y" in f:
            return f["y"]
        x0, z0, y0, x1, z1, y1 = f["slope"]
        t = ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
        return y0 + (y1 - y0) * min(1.0, max(0.0, t))
    out = {}
    for p, f in F:
        e = p.exterior
        for d in np.arange(0.05, e.length, 0.1):
            a, b = e.interpolate(d - 0.04), e.interpolate(d + 0.04)
            nx, nz = b.y - a.y, a.x - b.x
            m = math.hypot(nx, nz)
            q = Point(e.interpolate(d).x + nx / m * 0.1, e.interpolate(d).y + nz / m * 0.1)
            if p.contains(q):
                q = Point(2 * e.interpolate(d).x - q.x, 2 * e.interpolate(d).y - q.y)
            c = e.interpolate(d)
            y = at(f, c.x, c.y)
            if any(y + 0.01 < at(g, c.x, c.y) <= y + STEP for r, g in F if r.buffer(0.01).contains(c)):
                continue                                               # a higher floor starts here
            low = max([ground(q.x, q.y)] + [h for r, g in F if r.contains(q) for h in [at(g, q.x, q.y)] if h <= y + STEP])
            if y - low > STEP and not any(lo < y + TALL and hi > y + STEP and r.distance(c) < RADIUS for r, lo, hi in B):
                out[f["id"]] = out.get(f["id"], 0) + 0.1
    return out


def walk(s, ground, start, cell=0.15):
    """Flood fill from the street: which floors can the walker reach? Returns {floor id: cells} and how far it got into blocks."""
    B = [(Polygon(b["ring"]).buffer(0), b["lo"], b["hi"]) for b in s["blocks"]]
    F = [(Polygon(f["ring"]), f) for f in s["floors"]]
    U = unary_union([q for q, _, _ in B]).buffer(4).bounds
    X, Z = np.arange(U[0], U[2], cell), np.arange(U[1], U[3], cell)
    gx, gz = np.meshgrid(X, Z)
    g = np.vectorize(ground)(gx, gz)
    level = []
    for p, f in F:
        h = np.full(g.shape, -99.0)
        m = shapely.contains_xy(p, gx, gz)
        if "y" in f:
            h[m] = f["y"]
        else:
            x0, z0, y0, x1, z1, y1 = f["slope"]
            t = ((gx - x0) * (x1 - x0) + (gz - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
            h[m] = (y0 + (y1 - y0) * np.clip(t, 0, 1))[m]
        level.append(h)
    wall = [(shapely.contains_xy(p.buffer(RADIUS), gx, gz), lo, hi) for p, lo, hi in B]
    hits = [[] for _ in range(g.size)]
    for m, lo, hi in wall:
        for i in np.flatnonzero(m):
            hits[i].append((lo, hi))
    W = g.shape[1]
    G, H = g.ravel(), np.array([h.ravel() for h in level]) if level else np.zeros((0, g.size))

    def stand(i, feet):
        y, who = G[i], None
        for q in range(len(level)):
            if y < H[q, i] <= feet + STEP:
                y, who = H[q, i], q
        if y > feet + STEP or any(lo < y + TALL and hi > y + STEP for lo, hi in hits[i]):
            return None
        return y, who
    i0 = int(round((start[1] - Z[0]) / cell)) * W + int(round((start[0] - X[0]) / cell))
    seen, reach = {}, {}
    todo = deque([(i0, G[i0])])
    while todo:
        i, feet = todo.popleft()
        r = stand(i, feet)
        if r is None or any(abs(y - r[0]) < 0.05 for y in seen.get(i, ())):
            continue
        seen.setdefault(i, []).append(r[0])
        if r[1] is not None:
            reach[s["floors"][r[1]]["id"]] = reach.get(s["floors"][r[1]]["id"], 0) + 1
        x = i % W
        for j in (i - 1 if x else -1, i + 1 if x < W - 1 else -1, i - W, i + W):
            if 0 <= j < g.size:
                todo.append((j, r[0]))
    return reach, len(seen) * cell * cell


START = {"a": (-24.0, 0.0), "b": (24.0, 2.0), "c": (-27.0, 0.0), "2": (20.0, 0.0)}


def main():
    ground = override.terrain()
    out, fails = [], []
    for n, way in params.WAY.items():
        fr = footprint.building(way)["frame"]
        game = lambda pts: [[round(c, 3) for c in fr.grid_to_game(u, v)] for u, v in pts]
        k = kit.Kit(params.NAME[n], 0, params.BASE_Y[n])
        importlib.import_module(override.MODULE[n]).build(k)
        s = {"building": "w%d" % way, "floors": [], "walls": [], "blocks": []}
        for f in k.floors:
            o = {"id": f["id"], "ring": game(f["ring"])}
            if f["slope"] is None:
                o["y"] = round(f["y"], 3)
            else:
                (x0, z0), (x1, z1) = game([f["slope"][:2], f["slope"][3:5]])
                o["slope"] = [x0, z0, round(f["slope"][2], 3), x1, z1, round(f["slope"][5], 3)]
            if f["riser"]:
                o["riser"] = f["riser"]
            s["floors"].append(o)
            P = Polygon(f["ring"])                                     # does the ground poke through the floor?
            u0, v0, u1, v1 = P.bounds
            d = [ground(*fr.grid_to_game(u, v)) - height(f, u, v) for u in np.arange(u0, u1, .25) for v in np.arange(v0, v1, .25) if P.contains(Point(u, v))]
            if max(d) > 0:
                print("   %s: ground up to %.2f m above %s" % (n, max(d), f["id"]))
                fails.append("%s ground over %s" % (n, f["id"]))
        for p, lo, hi in blocks(n, k, fr, ground):
            for q in plain(p):
                s["blocks"].append({"ring": game(list(q.exterior.coords)[:-1]), "lo": round(lo, 2), "hi": round(hi, 2)})
        if n in PATCH:
            s["terrain"] = [{"name": a, "ring": game([(q[0], q[2]), (q[1], q[2]), (q[1], q[3]), (q[0], q[3])]), "y": y} for a, q, y in PATCH[n]]
        drop = edges(s, ground)
        reach, area = walk(s, ground, fr.grid_to_game(*START[n]))
        missed = [f["id"] for f in s["floors"] if f["id"] not in reach]
        fails += ["%s cannot reach %s" % (n, m) for m in missed]
        print("%s  %d floors, %d blocks, %d points; walker covers %.0f m2, reaches %s%s" % (params.NAME[n], len(s["floors"]), len(s["blocks"]), sum(len(b["ring"]) for b in s["blocks"]),
              area, ", ".join("%s %.1f m2" % (a, c * 0.0225) for a, c in reach.items()), "; NOT " + ", ".join(missed) if missed else ""))
        print("   open edges higher than a step: " + (", ".join("%s %.1f m" % q for q in drop.items()) or "none"))
        fails += ["%s open edge at %s" % (n, a) for a, L in drop.items() if L > 0.3 and not a.startswith("terrace_wall")]
        out.append(s)
    with open(os.path.join(HERE, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(s, separators=(",", ":"), sort_keys=True) for s in out) + "\n]\n")
    print("structure.json written" + ("" if not fails else "; FAIL: " + ", ".join(fails)))
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
