"""The light under the decks of one garage: data, bake and preview pictures.

    node tools/blender.mjs --gpu blender/landmarks/parking_garages/light.py -- south [--samples 256] [--level 2] [--views] [--no-bake]

Normally started by light.mjs, which packs the results for the game. Writes .tmp/garage/bake/<name>/:
    plan.json      what stands where (plan.py), goes to public/data/garage/
    maps.npz       flat pictures of light, one for every floor and one for every ceiling, seen from above:
                   lamps, flicker (the part from lamps that are on their way out), lens (what shines), day (sky light from four sides)
    volume.npz     the same light on a grid of points in the air, for walls, columns, beams, cars and people
    heights.npz    deck heights over every spot of the plan; seen.npz: which levels can be seen from where

Light is kept in two parts that never mix: the lamps, and the sky through the open sides by the direction it comes from. The
sun is in neither. Numbers are irradiance / pi: 1 = what an open roof gets from a white sky of radiance 1, or from the lamps
in units of the brightest lens.
"""
import json
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..", "..", "bake")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import kit  # noqa: E402
import plan as P  # noqa: E402
import trace as T  # noqa: E402
from lib import paths, render as R  # noqa: E402

FINE, COARSE = 0.15, 0.30             # meters per dot: lamps, daylight
CELL, LAYERS = 1.1, 4                 # grid of points in the air: meters, points per storey
HIGH = 0.55                           # meters per dot of the deck heights
SLAB = 0.22
STATE = {"on": 1.0, "dim": 0.4, "out": 0.0, "flicker": 1.0}
SECTORS = np.array([[1, 0], [0, -1], [-1, 0], [0, 1]], float)       # u, v: the four sectors of src/light (bearings 59, 149, 239, 329)
BELOW = 0.6                           # the ground and roofs outside, against the sky above them
GREY = 0.6                            # how much of the concrete's cream is gone inside: src/garage/levels.ts
MARGIN = 2.2                          # the grid of points reaches past the towers


def log(*a):
    print("[light]", *a, flush=True)


# ------------------------------------------------------------------------------------------------ the plan as arrays
class Decks:
    def __init__(self, decks, bounds):
        self.d, self.b = decks, bounds

    def table(self, u, v, n=8):
        """Heights over many points, lowest first, 1000 where there is none: (points, n)."""
        u0, u1, v0, v1 = self.b
        z = np.full((len(u), len(self.d)), 1000.0)
        # In the joint between two halves there is no deck: such a point counts to the side it is closest to (as in src/garage/files.ts).
        for du, dv in ((0, 0), (0, 0.13), (0, -0.13), (0.13, 0), (-0.13, 0)):
            left = z.min(1) > 999
            p = np.where((u > u0 - 0.01) & (u < u1 + 0.01), np.clip(u + du, u0, u1 - 1e-6), u)
            q = np.where((v > v0 - 0.01) & (v < v1 + 0.01), np.clip(v + dv, v0, v1 - 1e-6), v)
            for i, d in enumerate(self.d):
                a, x = (d["u"], p) if d["axis"] == "u" else (d["v"], q)
                on = left & (p >= d["u"][0]) & (p < d["u"][1]) & (q >= d["v"][0]) & (q < d["v"][1])
                z[on, i] = (d["z"][0] + (d["z"][1] - d["z"][0]) * (x - a[0]) / (a[1] - a[0]))[on]
        z.sort(1)
        return z[:, :n]


def triangles(g):
    """The model as triangles in the grid, with colour and material."""
    V = np.array(g.m.verts, float)
    tri, tint, mat = [], [], []
    for f, c, m in zip(g.m.faces, g.m.fcol, g.m.fmat):
        for i in range(1, len(f) - 1):
            tri.append((f[0], f[i], f[i + 1]))
            tint.append(c[0])
            mat.append(m)
    return V, np.array(tri), np.array(tint), np.array(mat), list(g.m.mats)


# Across a lamp: the base, then a lens that is widest halfway down, so it throws light out to the sides and a little up.
SECTION = [(-0.045, 0.0), (0.045, 0.0), (0.062, -0.02), (0.095, -0.07), (0.05, -0.125), (-0.05, -0.125), (-0.095, -0.07), (-0.062, -0.02)]
FACES = [0.8, 1.7, 0.45, 1.7, 0.8]     # how bright each side of the lens is: up, out, down, out, up


def lens(q):
    """What shines on one lamp, as quads in the grid."""
    u, v, z, L = q["u"], q["v"], q["z"], q["length"]
    if q["kind"] == "round":
        r, n = L / 2, 12
        ring = [(u + r * math.cos(2 * math.pi * i / n), v + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        top, low = z - 0.03, z - 0.09
        out = [[(*ring[i], top), (*ring[(i + 1) % n], top), (*ring[(i + 1) % n], low), (*ring[i], low)] for i in range(n)]
        return out + [[(u, v, low), (*ring[(i + 1) % n], low), (*ring[i], low), (u, v, low)] for i in range(n)]
    out = []
    P3 = (lambda s, x, y: (u + x, v + s, z + y)) if q["along"] == "v" else (lambda s, x, y: (u + s, v + x, z + y))
    for (x0, y0), (x1, y1) in zip(SECTION[2:], SECTION[3:]):               # one for every entry of FACES
        out.append([P3(-L / 2, x0, y0), P3(L / 2, x0, y0), P3(L / 2, x1, y1), P3(-L / 2, x1, y1)])
    return out


# ------------------------------------------------------------------------------------------------ light sources
def sector_sky(s):
    """A sky that is bright toward one side only; the four sides add up to an even sky."""
    w = bpy.context.scene.world or bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    N = lambda kind, op=None: _node(t, kind, op)  # noqa: E731
    out, bg, where, sep = N("ShaderNodeOutputWorld"), N("ShaderNodeBackground"), N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ")
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    t.links.new(where.outputs["Generated"], sep.inputs[0])
    flat, norm, dot = N("ShaderNodeCombineXYZ"), N("ShaderNodeVectorMath", "NORMALIZE"), N("ShaderNodeVectorMath", "DOT_PRODUCT")
    t.links.new(sep.outputs["X"], flat.inputs["X"])
    t.links.new(sep.outputs["Y"], flat.inputs["Y"])
    t.links.new(flat.outputs[0], norm.inputs[0])
    t.links.new(norm.outputs[0], dot.inputs[0])
    dot.inputs[1].default_value = (float(SECTORS[s][0]), float(SECTORS[s][1]), 0.0)
    pos, sq, up, amount, mul = N("ShaderNodeMath", "MAXIMUM"), N("ShaderNodeMath", "POWER"), N("ShaderNodeMath", "GREATER_THAN"), N("ShaderNodeMapRange"), N("ShaderNodeMath", "MULTIPLY")
    pos.inputs[1].default_value, sq.inputs[1].default_value, up.inputs[1].default_value = 0.0, 2.0, 0.0
    amount.inputs["To Min"].default_value, amount.inputs["To Max"].default_value = BELOW, 1.0
    t.links.new(dot.outputs["Value"], pos.inputs[0])
    t.links.new(pos.outputs[0], sq.inputs[0])
    t.links.new(sep.outputs["Z"], up.inputs[0])
    t.links.new(up.outputs[0], amount.inputs["Value"])
    t.links.new(sq.outputs[0], mul.inputs[0])
    t.links.new(amount.outputs[0], mul.inputs[1])
    t.links.new(mul.outputs[0], bg.inputs["Strength"])
    t.links.new(bg.outputs[0], out.inputs[0])


def _node(t, kind, op=None):
    n = t.nodes.new(kind)
    if op:
        n.operation = op
    return n


class Scene:
    """The garage in the grid frame (Blender X = u, Y = v, Z = z), with neighbours, ready for Cycles."""

    def __init__(self, g, data):
        V, tri, tint, mat, names = triangles(g)
        solid = np.array([names[m] != "lamp" for m in mat])
        self.V, self.tri = V, tri[solid]
        y = np.round((tint[solid] @ [0.2126, 0.7152, 0.0722]) * 20) / 20
        key = {v: i for i, v in enumerate(sorted(set(y)))}
        self.looks = [T.Look("albedo %.2f" % v, float(max(0.03, v * 0.93))) for v in key]       # 0.93: the pictures over the colours
        T.mesh("garage", V, self.tri, [l.m for l in self.looks], np.array([key[v] for v in y]))
        self.bvh = BVHTree.FromPolygons([tuple(p) for p in V], [tuple(int(i) for i in t) for t in self.tri], all_triangles=True)
        kit.neighbours(g.fr.ax, g.fr.az, g.base, {g.osm})
        ob = bpy.data.objects["preview_blocks"]
        ob.rotation_euler = (0, 0, -g.fr.theta)
        near = T.Look("around", 0.33)
        ob.data.materials.clear()
        ob.data.materials.append(near.m)
        self.looks.append(near)
        for kind in ("steady", "flicker", "roof"):
            quads, power = [], []
            for q in data["lamps"]:
                p = STATE[q["state"]] * q["power"]
                if p > 0 and kind == ("flicker" if q["state"] == "flicker" else "steady"):
                    quads += lens(q)
                    power += [round(p * 0.7, 3)] * 24 if q["kind"] == "round" else [round(p * f, 3) for f in FACES]
            if kind == "roof":
                for q in data["posts"]:
                    for du, dv in ((0.75, 0), (-0.75, 0), (0, 0.75), (0, -0.75))[:q["heads"]]:
                        u, v, z = q["u"] + du, q["v"] + dv, q["z"] + q["height"] - 0.135
                        quads.append([(u - .2, v - .2, z), (u - .2, v + .2, z), (u + .2, v + .2, z), (u + .2, v - .2, z)])
                        power.append(9.0)
            looks = {}
            co = np.array(quads, float).reshape(-1, 3)
            faces = np.array([f for i in range(len(quads)) for f in ((4 * i, 4 * i + 1, 4 * i + 2), (4 * i, 4 * i + 2, 4 * i + 3))])
            slot = []
            for p in power:
                if p not in looks:
                    l = looks[p] = T.Look("%s %.2f" % (kind, p), 0.7)
                    l.kind, l.glow = kind, (p, None, True)
                    l.index = len(looks) - 1
                slot += [looks[p].index] * 2
            T.mesh(kind, co, faces, [l.m for l in looks.values()], slot)
            self.looks += list(looks.values())
            log(kind, len(quads), "quads")
        for l in self.looks:                            # both sides of a lens shine: which way round a quad lies does not matter
            if getattr(l, "kind", None):
                l.dark()

    def lamps(self, kind):
        def f():
            T.sky(0.0)
            for l in self.looks:
                l.dark()
                if getattr(l, "kind", None) in ((kind, "roof") if kind == "steady" else (kind,)):
                    l.evening()
                    l.m.cycles.emission_sampling = "FRONT_BACK"
        return f

    def day(self, s):
        def f():
            sector_sky(s)
            for l in self.looks:
                l.dark()
        return f

    def backs(self):
        T.sky(0.0)
        for l in self.looks:
            if getattr(l, "kind", None):
                l.dark()
            else:
                l.backs()


def bake(points, normals, passes, samples):
    """T.bake wants the game's axes: y up, -z north."""
    game = lambda a: np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)  # noqa: E731
    return T.bake(game(points), game(normals), passes, [], samples)


def spread(a, ok, steps):
    """Fill what is not ok from its neighbours in the plane (last two axes of `ok`), ring by ring."""
    a, ok = a.copy(), ok.copy()
    for _ in range(steps):
        if ok.all():
            break
        s, n = np.zeros_like(a), np.zeros(ok.shape, np.float32)
        w = a * ok[..., None]
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = np.roll(ok, (dy, dx), (-2, -1)).astype(np.float32)
            v = np.roll(w, (dy, dx), (-3, -2))
            if dy:
                e = [slice(None)] * k.ndim
                e[-2] = 0 if dy > 0 else -1
                k[tuple(e)] = 0
            if dx:
                e = [slice(None)] * k.ndim
                e[-1] = 0 if dx > 0 else -1
                k[tuple(e)] = 0
            s += v * k[..., None]
            n += k
        new = ~ok & (n > 0)
        a[new] = s[new] / n[new][:, None]
        ok |= new
    return a


def smooth(a, ok, sigma):
    """Take the grain out: a small blur in the plane that stops at edges of light."""
    out, weight = np.zeros_like(a), np.zeros(a.shape, np.float32)
    r = int(math.ceil(sigma * 2))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            k = np.roll(ok, (dy, dx), (-2, -1))[..., None]
            v = np.roll(a, (dy, dx), (-3, -2))
            near = np.exp(-((v - a) / (0.10 * np.maximum(a, 1e-4) + 0.004)) ** 2) * k * math.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))
            out += v * near
            weight += near
    return np.where(weight > 1e-6, out / np.maximum(weight, 1e-6), a)


def despeck(a, ok):
    """A dot far brighter than everything around it is a stray path: bring it down to its third brightest neighbour."""
    n = np.stack([np.where(np.roll(ok, (dy, dx), (-2, -1))[..., None], np.roll(a, (dy, dx), (-3, -2)), 0) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy])
    top = np.partition(n, 5, 0)[5]
    return np.where(ok[..., None], np.minimum(a, top * 1.05 + 1e-5), a)


# ------------------------------------------------------------------------------------------------ the maps
def tiles(sc, decks, levels, step):
    """Sample points of every floor and ceiling picture: positions, normals, where a point is good. (tiles, rows, columns)"""
    u0, u1, v0, v1 = decks.b
    nu, nv = round((u1 - u0) / step), round((v1 - v0) / step)
    u, v = np.meshgrid(u0 + (np.arange(nu) + 0.5) * (u1 - u0) / nu, v0 + (np.arange(nv) + 0.5) * (v1 - v0) / nv)
    H = decks.table(u.ravel(), v.ravel())
    pos, nrm, ok = [], [], []
    for k in range(levels):
        z = H[:, k]
        good = z < 999
        pos.append(np.stack([u.ravel(), v.ravel(), np.where(good, z, 0) + 0.02], 1))
        nrm.append(np.tile([0.0, 0, 1], (len(z), 1)))
        ok.append(good)
    up, ray = Vector((0, 0, 1)), sc.bvh.ray_cast
    for k in range(levels - 1):
        z, top = H[:, k], H[:, k + 1]
        good = (z < 999) & (top < 999)
        c = np.where(good, top - SLAB, 0)
        for i in np.nonzero(good)[0]:
            hit = ray(Vector((u.flat[i], v.flat[i], top[i] - 0.9)), up, 1.2)
            if hit[0] is not None:
                c[i] = hit[0].z
        pos.append(np.stack([u.ravel(), v.ravel(), c - 0.01], 1))
        nrm.append(np.tile([0.0, 0, -1], (len(z), 1)))
        ok.append(good)
    shape = (2 * levels - 1, nv, nu)
    return np.array(pos).reshape(-1, 3), np.array(nrm).reshape(-1, 3), np.array(ok).reshape(shape)


def run_maps(sc, decks, levels, samples, only=None):
    out = {}
    for name, step, passes in (("lamps", FINE, [("steady", sc.lamps("steady"), True, True, 1.0), ("flicker", sc.lamps("flicker"), True, True, 0.4), ("back", sc.backs, True, False, 0.06)]),
                               ("day", COARSE, [("s%d" % s, sc.day(s), True, True, 1.0) for s in range(4)] + [("back", sc.backs, True, False, 0.06)])):
        t0 = time.time()
        pos, nrm, ok = tiles(sc, decks, levels, step)
        todo = ok.copy()
        if only is not None:
            todo[[i for i in range(len(ok)) if i not in (only, levels + only)]] = False
        flat = todo.ravel()
        got = bake(pos[flat], nrm[flat], passes, samples)
        full = {n: np.zeros(flat.shape, np.float32) for n in got}
        for n, a in got.items():
            full[n][flat] = a
        good = todo & (full.pop("back").reshape(ok.shape) < 0.3)
        a = np.stack([full[n].reshape(ok.shape) for n in full], -1)
        a = smooth(despeck(a, good), good, 1.0)
        a = spread(a, good, 400 if only is None else 12)
        out[name], out[name + "_ok"] = a.astype(np.float32), good
        log("%s map %s: %d points, %.0f s; floors %s ceilings %s" % (name, a.shape, flat.sum(), time.time() - t0,
            np.round([a[k][good[k]].mean() if good[k].any() else 0 for k in range(levels)], 3), np.round([a[levels + k][good[levels + k]].mean() if good[levels + k].any() else 0 for k in range(levels - 1)], 3)))
    return out


def lens_map(data, bounds, levels, shape):
    """Which part of every dot of the ceiling pictures shines: for reflections in paint and glass."""
    u0, u1, v0, v1 = bounds
    a = np.zeros((*shape, 2), np.float32)
    sub = 4
    for q in data["lamps"]:
        p = STATE[q["state"]] * q["power"]
        if p <= 0:
            continue
        hu, hv = (0.095, q["length"] / 2) if q["along"] == "v" else (q["length"] / 2, 0.095)
        if q["kind"] == "round":
            hu = hv = q["length"] / 2
        su, sv = (u1 - u0) / shape[2], (v1 - v0) / shape[1]
        i0, i1, j0, j1 = (q["u"] - hu - u0) / su, (q["u"] + hu - u0) / su, (q["v"] - hv - v0) / sv, (q["v"] + hv - v0) / sv
        for j in range(max(0, int(j0)), min(shape[1], int(j1) + 1)):
            for i in range(max(0, int(i0)), min(shape[2], int(i1) + 1)):
                c = max(0, min(i1, i + 1) - max(i0, i)) * max(0, min(j1, j + 1) - max(j0, j))
                a[levels + q["level"], j, i, int(q["state"] == "flicker")] += c * p
    return a


# ------------------------------------------------------------------------------------------------ points in the air
AXES = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)


def run_volume(sc, decks, data, levels, samples):
    t0 = time.time()
    u0, u1, v0, v1 = decks.b
    box = (u0 - MARGIN, u1 + MARGIN, min([v0] + [t[2] for t in data["towers"]]) - 0.6, max([v1] + [t[3] for t in data["towers"]]) + 0.6)
    nu, nv = math.ceil((box[1] - box[0]) / CELL), math.ceil((box[3] - box[2]) / CELL)
    box = (box[0], box[0] + nu * CELL, box[2], box[2] + nv * CELL)
    u, v = np.meshgrid(box[0] + (np.arange(nu) + 0.5) * CELL, box[2] + (np.arange(nv) + 0.5) * CELL)
    H = decks.table(np.clip(u.ravel(), u0 + 0.01, u1 - 0.01), np.clip(v.ravel(), v0 + 0.01, v1 - 0.01))
    pos = np.zeros((levels, LAYERS, nv, nu, 3))
    for k in range(levels):
        z = H[:, k]
        c = np.where((H[:, k + 1] < 999), H[:, k + 1] - SLAB, z + 3.0)
        for l in range(LAYERS):
            pos[k, l, ..., 0], pos[k, l, ..., 1] = u, v
            pos[k, l, ..., 2] = (z + (c - z) * (l + 0.5) / LAYERS).reshape(nv, nu)
    inside = (u > u0) & (u < u1) & (v > v0) & (v < v1)
    for t in data["towers"]:
        inside |= (u > t[0] - 0.8) & (u < t[1] + 0.8) & (v > t[2] - 0.8) & (v < t[3] + 0.8)
    todo = np.broadcast_to(inside, pos.shape[:4]).copy()
    todo &= pos[..., 2] < 900
    p = pos[todo]
    n = len(p)
    # six ways a surface can face for the lamps; for the sky, facing the side it comes from
    P6, N6 = np.repeat(p, 6, 0), np.tile(AXES, (n, 1))
    got = bake(P6, N6, [("steady", sc.lamps("steady"), True, True, 1.0), ("flicker", sc.lamps("flicker"), True, True, 0.3), ("back", sc.backs, True, False, 0.12)], samples)
    buried = got["back"].reshape(n, 6).max(1) > 0.3
    lamps = np.zeros((*pos.shape[:4], 7), np.float32)
    flick = got["flicker"].reshape(n, 6)
    lamps[todo] = np.concatenate([got["steady"].reshape(n, 6), flick.mean(1, keepdims=True)], 1)
    day = np.zeros((*pos.shape[:4], 4), np.float32)
    for s in range(4):
        got = bake(p, np.tile([*SECTORS[s], 0.0], (n, 1)), [("d", sc.day(s), True, True, 1.0)], samples)
        d = np.zeros(pos.shape[:4], np.float32)
        d[todo] = got["d"]
        day[..., s] = d
    ok = todo.copy()
    ok[todo] = ~buried
    lamps, day = smooth(lamps, ok, 0.6), smooth(day, ok, 0.6)
    lamps, day = spread(lamps, ok, 60), spread(day, ok, 60)
    log("volume %s: %d points, %.0f %% in a wall, %.0f s; lamps %.3f day %.3f" % (pos.shape, n, buried.mean() * 100, time.time() - t0, lamps[ok].mean(), day[ok].mean()))
    return {"lamps": lamps, "day": day, "box": np.array(box), "ok": ok}


# ------------------------------------------------------------------------------------------------ what can be seen
def run_seen(sc, decks, levels, step=4.4, rays=700):
    """For every place on a deck: a bit per level with something in view, from standing height."""
    t0 = time.time()
    u0, u1, v0, v1 = decks.b
    nu, nv = round((u1 - u0) / step), round((v1 - v0) / step)
    rng = np.random.default_rng(7)
    seen = np.zeros((levels, nv, nu), np.uint8)
    i = np.arange(rays) + 0.5
    zz, a = 1 - 2 * i / rays, i * 2.399963
    fan = np.stack([np.sqrt(1 - zz * zz) * np.cos(a), np.sqrt(1 - zz * zz) * np.sin(a), zz], 1)
    fan[:, 2] *= 0.35                                    # most of what matters lies level or along a ramp
    fan /= np.linalg.norm(fan, axis=1)[:, None]
    hits, who = [], []
    for k in range(levels):
        for j in range(nv):
            for q in range(nu):
                seen[k, j, q] |= 1 << k
                for part in range(4):
                    u, v = u0 + (q + rng.random()) * (u1 - u0) / nu, v0 + (j + rng.random()) * (v1 - v0) / nv
                    z = decks.table(np.array([u]), np.array([v]))[0, k]
                    if z > 999:
                        continue
                    eye = Vector((u, v, z + 1.2 + 1.0 * rng.random()))
                    for d in fan[part::4]:
                        h = sc.bvh.ray_cast(eye, Vector(d))
                        if h[0] is not None:
                            hits.append((*(h[0] - 0.25 * Vector(d)),))
                            who.append((k, j, q))
    hits, who = np.array(hits), np.array(who)
    H = decks.table(hits[:, 0], hits[:, 1])
    lv = (H <= hits[:, 2:3] + 0.2).sum(1) - 1
    ok = lv >= 0
    np.bitwise_or.at(seen, (who[ok, 0], who[ok, 1], who[ok, 2]), (1 << lv[ok]).astype(np.uint8))
    wide = seen.copy()                                    # and what the neighbouring places see, so nothing appears late
    for dj in (-1, 0, 1):
        for dq in (-1, 0, 1):
            m = np.zeros_like(seen)
            m[:, max(0, dj):nv + min(0, dj), max(0, dq):nu + min(0, dq)] = seen[:, max(0, -dj):nv + min(0, -dj), max(0, -dq):nu + min(0, -dq)]
            wide |= m
    bits = np.unpackbits(wide[..., None], axis=-1).sum(-1)
    log("seen: %.0f s, levels in view on average %s of %d" % (time.time() - t0, np.round(bits.mean((1, 2)), 2), levels))
    return wide


# ------------------------------------------------------------------------------------------------ pictures
VIEWS = {
    "opening": (-20, 41.4, 1, 12, 40.2, 1.3, 18), "ramp_in": (-52, 8, 1, -20, 20, 1.6, 20),   # 2 m from an opening, looking along it; where a ramp starts
    # eye u, v, over which level's deck, look at u, v, z over the same deck, lens
    "middle": (-38, 7, 1, 10, 9, 1.0, 20), "edge": (30, 33, 1, -4, 43, 1.0, 20), "ramp": (47, -20, 0, 0, -23, 1.6, 20), "ground": (56, 20, 0, 20, 34, 1.2, 20),
}


def pictures(g, data, decks, folder, names, samples=160):
    """What Cycles makes of the plan: real materials, our lamps, the sky without a sun."""
    from lib import gpu
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lib, size = kit.library("garage", os.path.join(HERE, "textures"))
    # As the game shows it (src/garage/levels.ts): the cream of the fronts is greyer inside.
    g.m.fcol = [[tuple(x + (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2] - x) * GREY for x in c) for c in f] if g.m.mats[m] in ("conc", "deck") else f for f, m in zip(g.m.fcol, g.m.fmat)]
    g.m.to_object(g.fr, lib, bpy.context.scene.collection, tex_scale=size)
    kit.neighbours(g.fr.ax, g.fr.az, g.base, {g.osm})
    R.ground(1200, "#8d8a80", z=-0.4)
    W = lambda p: (*g.fr.grid_to_blender(p[0], p[1]), p[2])  # noqa: E731

    def add(name, quads, rgb, strength=0.0):
        co = [W(p) for q in quads for p in q]
        me = bpy.data.meshes.new(name)
        me.from_pydata(co, [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(quads))])
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = 0.5
        if strength:
            b.inputs["Emission Color"].default_value = (*(rgb if strength < 5 else LAMP), 1)
            b.inputs["Emission Strength"].default_value = strength
        me.materials.append(m)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))

    LAMP = (1.0, 0.985, 0.95)
    for state in STATE:
        q = [x for l in data["lamps"] if l["state"] == state for x in lens(l)]
        if q:
            add("lens " + state, q, (0.8, 0.8, 0.78), 22.0 * STATE[state])
    boxes = {}
    for s in data["signs"]:
        n, half = s["face"], s["w"] / 2
        t = (-n[1], n[0])
        c = (s["u"], s["v"], s["z"])
        boxes.setdefault((s["color"], s["lit"]), []).append([(c[0] + t[0] * x + n[0] * .02, c[1] + t[1] * x + n[1] * .02, c[2] + y) for x, y in ((-half, -s["h"] / 2), (half, -s["h"] / 2), (half, s["h"] / 2), (-half, s["h"] / 2))])
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y = s["text"], s["h"] * 0.72, "CENTER", "CENTER"
        ob = bpy.data.objects.new("txt", cu)
        e, no = W((c[0] + n[0] * .03, c[1] + n[1] * .03, c[2])), Vector((*g.fr.grid_to_blender(n[0], n[1]), 0))
        ob.location, ob.rotation_euler = e, no.to_track_quat("Z", "Y").to_euler()
        m = bpy.data.materials.get("ink") or bpy.data.materials.new("ink")
        m.use_nodes = True
        b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1, 1, 1, 1), 1.2
        cu.materials.append(m)
        bpy.context.scene.collection.objects.link(ob)
    for q in data["columns"]:
        a, b, z0, z1 = q["a"] / 2 + .006, q["b"] / 2 + .006, q["z"], q["z"] + q["h"]
        v0, v1 = (-b, b) if not q["side"] else (0.13, b) if q["side"] > 0 else (-b, -0.13)
        u, v = q["u"], q["v"]
        ring = [(u - a, v + v0), (u + a, v + v0), (u + a, v + v1), (u - a, v + v1)]
        boxes.setdefault((q["color"], 0.0), []).extend([[(*ring[i], z0), (*ring[(i + 1) % 4], z0), (*ring[(i + 1) % 4], z1), (*ring[i], z1)] for i in range(4)])
    for (c, lit), q in boxes.items():
        add("panel %s %.2f" % (c, lit), q, kit.lin(c), lit)
    files = []
    for hour, strength in (("day", 4.5), ("night", 0.012)):
        w = bpy.data.worlds.new(hour)
        bpy.context.scene.world = w
        w.use_nodes = True
        b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        b.inputs["Color"].default_value, b.inputs["Strength"].default_value = (0.8, 0.9, 1.0, 1), strength
        for n in names:
            u, v, k, tu, tv, tz, f = VIEWS[n]
            z = decks.table(np.array([float(u)]), np.array([float(v)]))[0, k]
            t = decks.table(np.array([float(tu)]), np.array([float(tv)]))[0]
            near = t[np.argmin(np.abs(t - z))]
            cam = R.camera("cam %s %s" % (n, hour), W((u, v, z + 1.65)), W((tu, tv, near + tz)), lens=f)
            files.append(R.still(os.path.join(folder, "render_%s_%s.png" % (n, hour)), cam, mode="gpu", size=(1280, 720), samples=samples, exposure=1.3 if hour == "day" else 1.9, view="AgX", look="AgX - Medium High Contrast"))
    return files


def heat(a, path):
    """A picture of one layer, sqrt so that the dark parts show."""
    from lib import texgen
    x = np.sqrt(np.clip(a / max(1e-6, np.percentile(a, 99.7)), 0, 1))[::-1]
    texgen.write_png(path, np.repeat(x[..., None], 3, -1).astype(np.float32))


GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789^</- "


def font(path):
    """Outlines of the letters on the signs, from Blender's own font, plus an arrow and a stair of ours. Letter height = 1."""
    out = {}
    own = {"1": [[(0.30, 0), (0.46, 0), (0.46, 1.0), (0.32, 1.0), (0.04, 0.8), (0.04, 0.64), (0.30, 0.81)]],          # the font's looks like an I
           "^": [[(0.42, 0), (0.58, 0), (0.58, 0.55), (0.86, 0.55), (0.5, 1.0), (0.14, 0.55), (0.42, 0.55)]],
           "<": [[(1.0, 0.42), (1.0, 0.58), (0.45, 0.58), (0.45, 0.86), (0.0, 0.5), (0.45, 0.14), (0.45, 0.42)]],
           "/": [[(0.0, 0.0), (1.1, 0.0), (1.1, 1.0), (0.85, 1.0), (0.85, 0.75), (0.6, 0.75), (0.6, 0.5), (0.35, 0.5), (0.35, 0.25), (0.0, 0.25)]]}
    for c in GLYPHS.strip():
        if c in own:
            seg = [(*r[i], *r[(i + 1) % len(r)]) for r in own[c] for i in range(len(r))]
            wide = max(p[0] for r in own[c] for p in r)
        else:
            cu = bpy.data.curves.new("g", "FONT")
            cu.body, cu.size, cu.resolution_u, cu.offset = c, 1.0, 4, 0.012          # a touch bolder: read from a car
            ob = bpy.data.objects.new("g", cu)
            bpy.context.scene.collection.objects.link(ob)
            me = ob.to_mesh()
            v = [tuple(p.co)[:2] for p in me.vertices]
            e = [(f.vertices[i], f.vertices[(i + 1) % len(f.vertices)]) for f in me.polygons for i in range(len(f.vertices))]
            have = set(e)
            seg = [(*v[a], *v[b]) for a, b in e if (b, a) not in have]
            wide = max(p[0] for p in v)
            ob.to_mesh_clear()
            bpy.data.objects.remove(ob)
        out[c] = {"wide": round(wide, 4), "seg": [[round(x, 4) for x in q] for q in seg]}
    tall = max(max(q[1], q[3]) for q in out["H"]["seg"])
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"cap": tall, "own": "1^</", "glyphs": out}, f)


def main():
    a = paths.script_args()
    val = lambda f, d: a[a.index(f) + 1] if f in a and a.index(f) + 1 < len(a) else d  # noqa: E731
    name, samples = a[0], int(val("--samples", 256))
    only = int(val("--level", 0)) - 1 if "--level" in a else None
    folder = os.path.dirname(paths.scratch("garage", "bake", name, "x"))
    T.setup(True, samples)
    c = bpy.context.scene.cycles
    c.sample_clamp_indirect, c.use_light_tree = 0.6, True              # a path that ends in a lens by chance is a white dot, not light
    g, rec, data = P.make(name)
    with open(os.path.join(folder, "plan.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"))
    b = data["bounds"]
    decks = Decks([d for d in rec.decks if d["u"][0] >= b[0] - 0.01 and d["u"][1] <= b[1] + 0.01], b)
    levels = len(data["levels"])
    count = {}
    for l in data["lamps"]:
        count[l["state"]] = count.get(l["state"], 0) + 1
    log("%s: %d lamps %s, %d signs, %d column marks, %d rows, %d floors, %d levels" % (name, len(data["lamps"]), count, len(data["signs"]), len(data["columns"]), len(data["rows"]), len(data["floors"]), levels))
    font(os.path.join(folder, "font.json"))
    if "--no-bake" not in a:
        sc = Scene(g, data)
        maps = run_maps(sc, decks, levels, samples, only)
        maps["lens"] = lens_map(data, b, levels, maps["lamps"].shape[:3])
        np.savez_compressed(os.path.join(folder, "maps.npz"), **{k: v.astype(np.float16) if v.dtype == np.float32 else v for k, v in maps.items()})
        k = only if only is not None else 1
        heat(maps["lamps"][k, ..., 0], os.path.join(folder, "floor_lamps.png"))
        heat(maps["lamps"][levels + min(k, levels - 2), ..., 0], os.path.join(folder, "ceiling_lamps.png"))
        heat(maps["day"][k].sum(-1), os.path.join(folder, "floor_day.png"))
        if only is None:
            vol = run_volume(sc, decks, data, levels, samples)
            np.savez_compressed(os.path.join(folder, "volume.npz"), **{k: v.astype(np.float16) if v.dtype == np.float32 else v for k, v in vol.items()})
            nu, nv = math.ceil((vol["box"][1] - vol["box"][0]) / HIGH), math.ceil((vol["box"][3] - vol["box"][2]) / HIGH)
            u, v = np.meshgrid(vol["box"][0] + (np.arange(nu) + 0.5) * HIGH, vol["box"][2] + (np.arange(nv) + 0.5) * HIGH)
            H = decks.table(u.ravel(), v.ravel(), 7)
            C = decks.table(np.clip(u.ravel(), b[0] + .01, b[1] - .01), np.clip(v.ravel(), b[2] + .01, b[3] - .01), 7)
            tower = np.zeros(len(H), bool)
            for t in data["towers"]:
                tower |= (u.ravel() > t[0] - 0.6) & (u.ravel() < t[1] + 0.6) & (v.ravel() > t[2] - 0.6) & (v.ravel() < t[3] + 0.6)
            deck = H[:, 0] < 999
            H = np.where((tower & ~deck)[:, None], C, H)
            table = np.concatenate([H, np.where(deck, 1.0, np.where(tower, 0.5, 0.0))[:, None]], 1).reshape(nv, nu, 8).astype(np.float32)
            np.savez_compressed(os.path.join(folder, "heights.npz"), table=table, step=HIGH, seen=run_seen(sc, decks, levels))
    if "--views" in a:
        names = [n for n in val("--views", "").split(",") if n in VIEWS] or list(VIEWS)
        f = pictures(g, data, decks, folder, names)
        R.sheet(f, os.path.join(folder, "render_sheet.jpg"), labels=[os.path.basename(x)[7:-4] for x in f], cols=len(names) if len(names) < 3 else 2, cell=(960, 540))


if __name__ == "__main__":
    main()
