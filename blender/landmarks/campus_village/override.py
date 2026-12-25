"""Writes override.json, the manifest entries for the four halls: model paths, the pinned ground floor and the collision outlines.

    PYTHONUTF8=1 .venv/Scripts/python.exe blender/landmarks/campus_village/override.py

Collision comes from the model itself: every upright face that crosses body height above the game's ground, joined with the
closed ground-floor outline below. So the walls you see are the walls you walk into, and open halls and courts stay open.
Outlines are rings of game [x, z]; none has a hole. Needs shapely (already in the project's .venv).
"""
import importlib
import json
import math
import os
import sys

import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, "..", ".."))]
from lib import footprint, paths  # noqa: E402

import kit  # noqa: E402
import params  # noqa: E402

MODULE = {"a": "hall_a", "b": "hall_b", "c": "hall_c", "2": "hall_cv2"}
STEP, HEAD = 0.45, 1.80             # what you can step over, and how tall you are
R = lambda u0, u1, v0, v1: box(u0, v0, u1, v1)
ring = lambda q: Polygon([p[:2] for p in q["ring"]]).buffer(0)


def solids():
    """Ground-floor plans you can't enter, in each building's grid frame. Landings, stoops and soil stand above the ground
    around them, so without structure.json (whose blocks replace these outlines) they count as solid."""
    A, B, C, Q = params.A, params.B, params.C, params.CV2
    a = [ring(A), R(-13.4, -7.6, -21.6, -18.3)] + [R(c - 0.95, c + 0.95, -25.9, -21.9) for c in (-2.80, 10.50, 22.20, 16.32)] + [R(x0, x1, -24.15, -21.9) for x0, x1 in A["beds"]] + [Polygon([(-17.85, 31.7), (-17.85, -24.9)] + A["terrace"]["corner"] + [(-12.68, -18.31), (-14.0, -18.31), (-14.0, 31.7)])]
    b = [ring(B), R(-31.80, -26.9, -13.2, 17.0), R(-15.2, -0.2, -11.15, 14.84), R(-0.3, 20.6, -2.2, 6.0)]
    c = [ring(C), Polygon([(-2.86, -2.20), (0.15, -1.75), (2.35, -0.45), (3.55, 1.45), (3.85, 3.52), (-2.86, 3.52)]), R(-21.4, -13.2, 20.6, 22.4), R(-19.8, -13.4, 22.4, 24.0),
         R(-23.2, -18.8, -31.8, -29.75), R(-23.2, -21.7, -37.6, -31.8)]
    # Campus Village 2: the glass line behind the piers; on the north, the west and the northern half of the east side brick
    # plinths close the bays, so there the outline runs along the piers
    g = Polygon([(-12.25, -29.60), (13.00, -29.60), (13.00, -29.00), (17.15, -29.00), (17.15, -22.30), (0.35, -22.30), (0.35, -11.50), (8.20, -9.67), (8.20, -7.47), (12.70, -7.47), (12.70, 9.48),
                 (14.90, 9.48), (14.90, 28.70), (16.15, 28.70), (16.15, 35.35), (12.00, 35.35), (12.00, 37.76), (-14.60, 37.76), (-14.60, 31.40), (-15.45, 31.40), (-15.45, 29.85), (-16.65, 29.85),
                 (-16.65, 22.93), (0.09, 22.93), (0.09, 9.66), (-5.15, 10.47), (-14.45, 10.47), (-14.45, -20.0), (-12.25, -20.0)])
    return {"a": a, "b": b, "c": c, "2": [g, R(14.80, 16.90, 7.0, 28.4)]}


def terrain():
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        m = json.load(f)
    z = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), "<f4").reshape(m["depth"], m["width"])

    def at(x, zz):
        i, j = (x - m["minX"]) / m["cell"], (zz - m["minZ"]) / m["cell"]
        a, b = int(i), int(j)
        f, g = i - a, j - b
        return z[b, a] * (1 - f) * (1 - g) + z[b, a + 1] * f * (1 - g) + z[b + 1, a] * (1 - f) * g + z[b + 1, a + 1] * f * g
    return at


def outlines(n, frame, ground):
    k = kit.Kit(params.NAME[n], 0, params.BASE_Y[n])
    importlib.import_module(MODULE[n]).build(k)
    solid = unary_union(solids()[n])
    lines = []
    for faces in k.faces.values():
        for f in faces:
            p = np.array(f[0], float)
            c = p.mean(0)
            g = ground(*frame.grid_to_game(c[0], c[1]))
            if p[:, 2].min() > g + HEAD or p[:, 2].max() < g + STEP:
                continue
            q = p[:, :2]
            d = q - q.mean(0)
            e = np.linalg.svd(d)[2][0]
            t = d @ e
            if np.abs(d - np.outer(t, e)).max() > 0.12:             # a floor or a soffit, not a wall
                continue
            s = LineString([q.mean(0) + e * t.min(), q.mean(0) + e * max(t.max(), t.min() + 0.02)])
            if not solid.buffer(-0.02).contains(s):
                lines.append(s.buffer(0.05, cap_style="square"))
    shape = unary_union([solid] + lines).buffer(0.12, join_style="mitre").buffer(-0.12, join_style="mitre")
    shape = shape.simplify(0.04)
    out = []
    for p in sorted(getattr(shape, "geoms", [shape]), key=lambda p: -p.area):
        if p.area > 0.02:
            holes = [h for h in p.interiors if Polygon(h).area > 6]
            if holes:
                print("   %s: closed-in area of %s m2 filled" % (n, [round(Polygon(h).area) for h in holes]))
            pts = [frame.grid_to_game(u, v) for u, v in list(p.exterior.coords)[:-1]]
            out.append([[round(x, 2), round(z, 2)] for x, z in pts])
    return out


def main():
    ground = terrain()
    res = {}
    for n, way in params.WAY.items():
        b = footprint.building(way)
        m = b["manifest"]
        polys = outlines(n, b["frame"], ground)
        path = "models/landmarks/%s" % params.NAME[n]
        res["w%d" % way] = {
            "baseY": params.BASE_Y[n], "height": params.WALL_TOP[n],
            "model": {"path": path + ".glb", "lod1Path": path + "_lod1.glb"},
            "collision": {"type": "polygons", "polygons": polys}}
        print("%s  baseY %.2f (manifest %.2f)  %d outlines, %d points" % (params.NAME[n], params.BASE_Y[n], m["baseY"], len(polys), sum(map(len, polys))))
    with open(os.path.join(HERE, "override.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n" + ",\n".join(' "%s": %s' % (i, json.dumps(v, separators=(",", ":"), sort_keys=True)) for i, v in sorted(res.items())) + "\n}\n")


if __name__ == "__main__":
    main()
