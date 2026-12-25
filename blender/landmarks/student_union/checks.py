"""Checks of the exported GLBs against lidar, the footprint and the data in dims.json.

    node tools/blender.mjs blender/landmarks/student_union/checks.py

Heights: rays straight down onto the model every 0.5 m, against the lidar surface (dsm_height + ground - 26.33), by zone.
Outline: the edge of the model above 2.5 m against the OpenStreetMap ring. Data: collision outlines, floors, doors, terrain.
Error map: .tmp/student_union/su_check_heights.png
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)
from lib import footprint, lidar, paths, scene  # noqa: E402
import outline  # noqa: E402
import params as P  # noqa: E402

DATUM = 26.33
STEP = 0.5
OUT = os.path.join(paths.REPO, ".tmp", "student_union")
ZONES = {                                       # u0, u1, v0, v1
    "west wing roof": (-88.0, -26.0, 0.0, 27.0), "west front": (-96.0, -20.0, -30.0, 0.0), "tower": (-15.0, -11.2, -31.0, -27.4),
    "glass link": (-13.0, 0.0, -21.0, 17.0), "1969 ring": None, "1969 roof": (6.5, 62.5, -29.5, 26.0), "east wing": (74.0, 97.0, -34.0, -11.0),
    "east terrace": (75.0, 93.0, -13.0, -8.4), "court": (77.5, 91.0, -6.5, 5.0), "outside stair": (70.8, 77.0, 0.3, 11.5),
}
fails = []


def check(ok, text):
    print("  %s %s" % ("ok  " if ok else "FAIL", text))
    if not ok:
        fails.append(text)


def load(path):
    scene.reset()
    bpy.ops.import_scene.gltf(filepath=path)
    vs, ts, names = [], [], []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        names.append(o.name)
        n = len(vs)
        mw = o.matrix_world
        vs += [mw @ v.co for v in o.data.vertices]
        o.data.calc_loop_triangles()
        ts += [tuple(n + i for i in t.vertices) for t in o.data.loop_triangles]
    return BVHTree.FromPolygons(vs, ts), np.array(vs), names


def tops(tree, fr, us, vs):
    z = np.full((len(vs), len(us)), np.nan)
    down = Vector((0, 0, -1))
    for j, v in enumerate(vs):
        for i, u in enumerate(us):
            x, y = fr.grid_to_blender(u, v)
            h = tree.ray_cast(Vector((x, y, 60.0)), down)
            if h[0] is not None:
                z[j, i] = h[0].z
    return z


def erode(m, k):
    for _ in range(k):
        m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
    return m


def heights(tree, fr, img=None):
    us, vs = np.arange(-101, 105, STEP), np.arange(-39, 35, STEP)
    U, V = np.meshgrid(us, vs)
    z = tops(tree, fr, us, vs)
    c, s = math.cos(fr.theta), math.sin(fr.theta)
    X, Z = fr.ax + U * c - V * s, fr.az - (U * s + V * c)
    dsm = lidar.Raster("dsm_height").nearest(X, Z) + lidar.Raster("ground").nearest(X, Z) - DATUM
    gz, gx = np.gradient(dsm)
    flat = np.isfinite(z) & np.isfinite(dsm)
    gz, gx = np.gradient(np.where(np.isfinite(z), z, -9.0))
    core = erode((np.hypot(gz, gx) < 0.35) & flat, 1)             # away from edges in the model
    d = z - dsm
    print("heights against lidar, model minus lidar, metres (flat parts, 0.5 m away from edges)")
    g = P.C_GRID
    r0, r1, q0, q1 = P.C_U0 - 3.6, P.C_U0 + 6 * g + 3.6, P.C_V0 - 3.6, P.C_V0 + 6 * g + 3.6
    ring = (U > r0) & (U < r1) & (V > q0) & (V < q1) & (z > 12.6) & ((U < P.C_U0) | (U > P.C_U0 + 6 * g) | (V < P.C_V0) | (V > P.C_V0 + 6 * g))
    rep = {}
    for n, b in ZONES.items():
        m = core & (ring if b is None else (U > b[0]) & (U < b[1]) & (V > b[2]) & (V < b[3]))
        if n == "west front":
            m &= z > 3
        e = d[m]
        rep[n] = dict(median=float(np.median(e)), p95=float(np.percentile(abs(e), 95)), over05=float((abs(e) > 0.5).mean()), n=int(m.sum()))
        print("  %-15s median %+.2f  p95 %.2f  over 0.5 m: %4.1f %%  (%d samples)" % (n, rep[n]["median"], rep[n]["p95"], 100 * rep[n]["over05"], m.sum()))
    e = d[core & (z > 2.5)]
    print("  %-15s median %+.2f  p95 %.2f  over 0.5 m: %4.1f %%  (%d samples)" % ("all roofs", np.median(e), np.percentile(abs(e), 95), 100 * (abs(e) > 0.5).mean(), len(e)))
    check(abs(np.median(e)) < 0.15 and (abs(e) > 0.5).mean() < 0.12, "roofs within 0.5 m of the lidar")
    if img:
        k = np.clip(np.nan_to_num(d) / 2.0, -1, 1)
        rgb = np.stack([np.where(k > 0, 1, 1 + k), 1 - abs(k), np.where(k < 0, 1, 1 - k)], -1)
        rgb[~flat] = 0.15
        a = np.ones((*d.shape, 4))
        a[..., :3] = rgb
        a = a.repeat(4, 0).repeat(4, 1)
        im = bpy.data.images.new("err", a.shape[1], a.shape[0])
        im.pixels = a.ravel()
        im.filepath_raw, im.file_format = img, "PNG"
        im.save()
    return us, vs, z


def seg_dist(p, ring):
    a = np.array(ring)
    b = np.roll(a, -1, 0)
    ab = b - a
    t = np.clip(((p - a) * ab).sum(1) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
    return float(np.hypot(*(a + ab * t[:, None] - p).T).min())


def outline_check(tree, fr, us, vs, z):
    b = footprint.building(P.OSM_WAY)
    ring = [fr.game_to_grid(x, zz) for x, zz in b["ring"]]
    inside = np.array([[outline.inside((u, v), ring) for u in us] for v in vs])
    up = np.isfinite(z) & (z > 2.5)
    # leave out what stands outside the outline on purpose: parasols, outside stair, tower
    U, V = np.meshgrid(us, vs)
    skip = ((U < -30) & (V < -15) & (U > -60)) | ((U > 69.5) & (V > -7)) | ((abs(U + 13.1) < 3.2) & (abs(V + 29.2) < 3.4))
    a, o = up & ~skip, inside & ~skip
    iou = (a & o).sum() / (a | o).sum()
    edge = o & ~erode(o, 1)
    aedge = a & ~erode(a, 1)
    pa = np.stack([U[aedge], V[aedge]], 1)
    dist = [float(np.hypot(*(pa - q).T).min()) for q in np.stack([U[edge], V[edge]], 1)]
    print("outline: IoU %.3f, model edge to OSM edge: mean %.2f m, p95 %.2f m, worst %.2f m" % (iou, np.mean(dist), np.percentile(dist, 95), max(dist)))
    w = int(np.argmax(dist))
    print("  worst at grid", np.stack([U[edge], V[edge]], 1)[w])
    check(iou > 0.95, "outline overlaps the footprint by more than 95 %")


def data_check(tree, fr):
    with open(os.path.join(HERE, "dims.json"), encoding="utf-8") as f:
        d = json.load(f)
    rings = d["outerWallsGroundGrid"]["rings"]
    hit = {}
    us, vs = np.arange(-104, 104, 0.2), np.arange(-39, 35, 0.2)
    for r in rings:
        a = np.array(r["ring"])
        for v in vs[(vs > a[:, 1].min()) & (vs < a[:, 1].max())]:
            for u in us[(us > a[:, 0].min()) & (us < a[:, 0].max())]:
                if outline.inside((u, v), r["ring"]):
                    hit.setdefault((round(u, 1), round(v, 1)), []).append(r["name"])
    both = {}
    for k, n in hit.items():
        if len(n) > 1:
            both[tuple(n)] = both.get(tuple(n), 0) + 1
    print("overlapping outlines (0.2 m cells):", both)
    check(not both, "collision outlines do not overlap")
    # every ground level door: the middle of its sill lies on an outline, a body fits in front of it
    for n, q in d["doors"].items():
        c, o = np.array(q["centreGrid"][:2]), np.array(q["outwardGrid"][:2])
        near = min(seg_dist(c, r["ring"]) for r in rings)
        def clear(rs):
            return all(not outline.inside(tuple(c + o * k), r["ring"]) and seg_dist(c + o * k, r["ring"]) > 0.35 for r in rs for k in (0.75, 1.2, 1.8))
        body = [r for r in rings if r["lo"] < q["sill"] + 1.8 and r["hi"] > q["sill"] + 0.3]
        if q["sill"] < 3:
            check(near < 0.45 and clear(body), "%s: %.2f m from the outline, sill %.2f, %s" % (
                n, near, q["sill"], "free in front" if clear(rings) else "free in front only for a collision with heights" if clear(body) else "BLOCKED"))
    # floors: the model has a surface at that height; the terrain, corrected, stays below it
    terr, raw = terrain(fr, d["terrainPatches"]["patches"]), terrain(fr, [])
    check(not feet(tree, fr, rings, raw, "terrain as it is"), "every wall reaches the ground as it is")
    check(not feet(tree, fr, rings, terr, "terrain with the patches"), "every wall reaches the ground with the patches")
    for f in d["outdoorFloors"]["surfaces"]:
        a = np.array(f["ring"])
        err, poke, poke0 = [], [], []
        for v in np.arange(a[:, 1].min() + 0.13, a[:, 1].max(), 0.31):
            for u in np.arange(a[:, 0].min() + 0.13, a[:, 0].max(), 0.31):
                if not outline.inside((u, v), f["ring"]) or seg_dist(np.array((u, v)), f["ring"]) < 0.12:
                    continue
                h = f.get("h")
                if h is None:
                    u0, v0, h0, u1, v1, h1 = f["slope"]
                    L2 = (u1 - u0) ** 2 + (v1 - v0) ** 2
                    h = h0 + (h1 - h0) * min(1, max(0, ((u - u0) * (u1 - u0) + (v - v0) * (v1 - v0)) / L2))
                x, y = fr.grid_to_blender(u, v)
                t = tree.ray_cast(Vector((x, y, h + 0.40)), Vector((0, 0, -1)), 3.0)
                err.append(t[0].z - h if t[0] is not None else -9.0)
                top = max(t[0].z, h - f.get("riser", 0.0)) if t[0] is not None else h
                poke.append(terr(u, v) - top)
                poke0.append(raw(u, v) - top)
        err, poke, poke0 = np.array(err), np.array(poke), np.array(poke0)
        tol = 0.05 + f.get("riser", 0.0)
        bad = (abs(err) > tol).mean()
        print("  floor %-18s model minus data: median %+.2f, off %4.1f %%   terrain through it %4.1f %% (worst %+.2f), after the patches %4.1f %% (%+.2f), gap %.2f" % (
            f["id"], np.median(err), 100 * bad, 100 * (poke0 > 0.02).mean(), poke0.max(), 100 * (poke > 0.02).mean(), poke.max(), -np.median(poke)))
        check(bad < 0.06, "floor %s matches the model" % f["id"])


def feet(tree, fr, rings, ground, label):
    """Walk round every outline: where there is a wall 0.8 m up, it must still be there at the ground."""
    gaps = []
    for r in rings:
        if r["name"].startswith(("table", "handrail", "terrace edge")):
            continue
        a = r["ring"]
        ccw = sum(a[i - 1][0] * a[i][1] - a[i][0] * a[i - 1][1] for i in range(len(a))) > 0
        for p, q in zip(a, a[1:] + a[:1]):
            L = math.dist(p, q)
            if L < 0.25:
                continue
            n = np.array([q[1] - p[1], p[0] - q[0]]) / L * (1 if ccw else -1)
            for k in range(int(L / 0.5) + 1):
                c = np.array(p) + (np.array(q) - np.array(p)) * min(1 - 0.08 / L, max(0.08 / L, k * 0.5 / L))
                o = c + n * 0.6
                if any(outline.inside(tuple(o), s["ring"]) for s in rings):
                    continue
                g = ground(*(c + n * 0.15))
                xf, yf = fr.grid_to_blender(*(c + n * 0.15))
                paving = tree.ray_cast(Vector((xf, yf, g + 3.0)), Vector((0, 0, -1)), 3.0)          # the model's own floor on top of it
                if paving[0] is not None:
                    g = paving[0].z
                if g > r["hi"] - 0.05:
                    continue
                x, y = fr.grid_to_blender(*o)
                x1, y1 = fr.grid_to_blender(*c)
                d = Vector((x1 - x, y1 - y, 0)).normalized()
                up = min(0.8, (r["hi"] - g) / 2)                       # the wall itself, at mid height; none here: nothing to check
                wall = tree.ray_cast(Vector((x, y, g + up)), d, 1.6)
                if wall[0] is None:
                    continue
                hit = next((h for h in np.arange(0.02, up, 0.04) if tree.ray_cast(Vector((x, y, g + h)), d, wall[3] + 0.25)[0] is not None), up)
                if hit > 0.08:
                    gaps.append((round(float(hit), 2), r["name"], round(float(c[0]), 1), round(float(c[1]), 1), round(float(g), 2)))
    gaps.sort(reverse=True)
    names = sorted({g[1] for g in gaps})
    print("walls that end above the ground, %s: %d points" % (label, len(gaps)))
    for n in names:
        q = [g for g in gaps if g[1] == n]
        print("    %-18s %3d points: %s" % (n, len(q), [(g[0],) + g[2:] for g in q[:14]]))
    return gaps


def terrain(fr, patches):
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        t = json.load(f)
    h = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), dtype="<f4").reshape(t["depth"], t["width"]).copy()
    c, s = math.cos(fr.theta), math.sin(fr.theta)
    for p in patches:
        w = np.array(p["ringWorld"])
        i0, i1 = int(w[:, 0].min() - t["minX"]) - 1, int(w[:, 0].max() - t["minX"]) + 2
        j0, j1 = int(w[:, 1].min() - t["minZ"]) - 1, int(w[:, 1].max() - t["minZ"]) + 2
        for j in range(j0, j1):
            for i in range(i0, i1):
                x, z = t["minX"] + i, t["minZ"] + j
                if outline.inside((x, z), p["ringWorld"]):
                    if "y" in p:
                        h[j, i] = p["y"]
                    else:
                        x0, z0, y0, x1, z1, y1 = p["slopeWorld"]
                        k = ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
                        h[j, i] = y0 + (y1 - y0) * min(1.0, max(0.0, k))

    def at(u, v):
        x, z = fr.ax + u * c - v * s - t["minX"], fr.az - (u * s + v * c) - t["minZ"]
        i, j = int(x), int(z)
        a, b = x - i, z - j
        return (h[j, i] * (1 - a) + h[j, i + 1] * a) * (1 - b) + (h[j + 1, i] * (1 - a) + h[j + 1, i + 1] * a) * b
    return at


def orientation(vs, fr):
    top = vs[vs[:, 2].argmax()]
    c, s = math.cos(fr.theta), math.sin(fr.theta)
    u, v = top[0] * c + top[1] * s, -top[0] * s + top[1] * c
    print("highest point: grid %.1f %.1f, height %.2f" % (u, v, top[2]))
    check(P.T_BOX_U[0] - 3 < u < P.T_BOX_U[1] + 3 and P.T_ROOF_V[0] - 1 < v < P.T_ROOF_V[1] + 1, "the highest point is the tower, so nothing is mirrored")


def main():
    b = footprint.building(P.OSM_WAY)
    fr = footprint.Frame(b["anchor"], math.radians(P.THETA_DEG))
    for f in ("student_union.glb", "student_union_lod1.glb"):
        print("\n== " + f)
        tree, vs, names = load(os.path.join(paths.MODELS_LANDMARKS, f))
        print("objects:", ", ".join(sorted(names)))
        orientation(vs, fr)
        us, ws, z = heights(tree, fr, os.path.join(OUT, "su_check_heights%s.png" % ("_lod1" if "lod1" in f else "")))
        outline_check(tree, fr, us, ws, z)
        if "lod1" not in f:
            data_check(tree, fr)
    print("\n%s" % ("ALL CHECKS PASS" if not fails else "%d FAILED:\n  " % len(fails) + "\n  ".join(fails)))


if __name__ == "__main__":
    main()
