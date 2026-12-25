"""Interdisciplinary Science Building (w1078071070).

    node tools/blender.mjs blender/landmarks/science_building/build.py [-- --lod1 | --views a,b | --no-preview]

Grid frame: u = toward 10th Street (59 deg), v = toward San Fernando (329 deg), z above baseY -0.28.
Measured (lidar 2020 + aerial 2022): outline, roof 40.2, screen 44.9 on u +-11.2, plant boxes 43.8-46.1.
From photos: floor lines (5.9 + 4.75 per floor), glass top 41.1, 1.7 m fins, stripe pattern (its order is seeded),
columns, stair behind the front, stack rows. Estimated: the side facing Duncan Hall, ground floor plan, column spots.
Left out on purpose: the two shafts the lidar shows outside the walls (42-46 m, north-west and south-east). They were
construction hoists: the drone photos of the finished building show none. The south-east bump in the map outline is one.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..", "city_hall")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import kit  # noqa: E402
from lib import footprint, geo, paths, scene, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

OSM = 1078071070
NAME = "science_building"
TEX = os.path.join(HERE, "textures")
LOW = -0.9
F2, FH = 5.9, 4.75
FL = [F2 + FH * k for k in range(7)]                    # floors 2 to 8
TOP, ROOF = 41.1, 40.2
SOFFIT = 4.4                                            # underside of the overhang
SW, SE = (-15.9, -31.6), (15.8, -31.6)
EB, NEW = (15.8, 0.9), (17.2, 20.2)                     # bend of the lawn side, start of the glass corner
NWW, WB = (-16.65, 20.4), (-15.9, 14.2)
NOTCH = [(2.3, -31.6), (2.3, -27.3), (5.2, -27.3), (5.2, -31.6)]
FRONT = [NEW, (17.42, 24.3), (17.05, 27.1), (15.7, 29.4), (13.3, 30.7), (10.3, 30.95), (7.0, 30.45), (3.0, 29.75), (-1.0, 28.98), (-4.0, 28.75),
         (-7.5, 29.05), (-11.0, 29.5), (-13.5, 29.6), (-15.6, 29.0), (-16.9, 27.3), (-17.15, 24.8), NWW]
STAIR = (0.6, 9.6)                                      # u range of the open stair behind the front
FLOOR = 0.85                                            # ground floor level: the lawn side stands 0.9 above baseY
# ground floor under the overhang
CORE = [SW, NOTCH[0], NOTCH[1], NOTCH[2], NOTCH[3], SE, (15.8, -22.6), (12.7, -22.6), (12.7, 23.6), (10.3, 25.0), (10.3, 29.9), (0.0, 28.2), (0.0, 25.2),
        (-11.6, 25.2), (-13.4, 23.2), (-13.4, 18.0), (-16.3, 18.0), WB]
PIERS = [(14.7, v) for v in (-19.2, -12.5, -5.8, 0.9, 7.6, 14.3, 20.6)] + [(-3.6, 27.1)]
ROUND = [(13.6, 27.4), (-13.6, 26.6), (-8.2, 26.9)]
DOOR = (21.0, 3.0)                                      # v and width of the lobby doors on the lawn side


# ------------------------------------------------------------------------------------------------ materials
def stair_tex():
    """One floor of the yellow stair seen through the front: 9 x 4.75 m, flights rising to the right and back."""
    ts = (9.0, FH)
    U, V = T.grid((512, 256))
    x, y = U * ts[0], V * ts[1]
    img = np.ones((256, 512, 3)) * np.array(T.rgb("#e0a81c"))
    img *= (0.86 + 0.22 * V + 0.05 * T.value_noise((512, 256), (6, 3), 3))[..., None]
    T.paint(img, "#f3cf5a", T.cover(T.sd_box(x - 4.5, y - 3.95, 4.2, 0.05), 0.04))
    for x0, x1, y0, y1 in ((3.4, 6.6, 0.55, 2.5), (6.6, 3.4, 2.5, 4.45)):
        t = np.clip((x - min(x0, x1)) / abs(x1 - x0), 0, 1)
        t = t if x1 > x0 else 1 - t
        line = y0 + (y1 - y0) * t
        inside = (x > min(x0, x1)) & (x < max(x0, x1))
        T.paint(img, "#6f5410", np.where(inside, T.cover(np.abs(y - line) - 0.14, 0.05), 0.0))
        T.paint(img, "#f7e3a0", np.where(inside, T.cover(np.abs(y - line - 0.95) - 0.03, 0.04), 0.0))
    for cx in (3.3, 6.7):
        T.paint(img, "#8a6a14", T.cover(T.sd_box(x - cx - (0.6 if cx > 5 else -0.6), y - (2.5 if cx > 5 else 0.5), 0.75, 0.12), 0.05))
    T.paint(img, "#b98a1a", T.cover(T.sd_box(x - 1.4, y - 2.2, 0.45, 1.6), 0.05))
    return T.TexSet(img, np.zeros((256, 512)), 0.25, ts)


def louver_tex():
    U, V = T.grid(256)
    y = (V * 8) % 1.0
    m = T.smoothstep(0.0, 0.15, y) * (1 - T.smoothstep(0.7, 0.85, y))
    img = np.array(T.rgb("#6d7174"))[None, None] * (1 - m[..., None]) + np.array(T.rgb("#a3a7a9"))[None, None] * m[..., None]
    return T.TexSet(img, np.zeros((256, 256)), 0.5, (3.0, 3.0))


def specs():
    metal = T.tiles(512, 2, 2, (1.66, 2.365), 0.012, ("#a7aeb1", "#a1a8ab", "#abb1b4"), "#71777a", 5, tone=0.015, speckle=0.0)
    dark = T.tiles(512, 4, 3, (1.49, 1.49), 0.012, ("#4b5054", "#474c50", "#4f5458"), "#2b2e31", 6, tone=0.02, speckle=0.0)
    roof = T.gravel(512, 4.0, color="#b9b6ae") if "color" in T.gravel.__code__.co_varnames else T.concrete(512, 4.0, "#b5b2aa", 8)
    return {
        "glass": dict(color="#25424a", rough=0.05, metal=0.88),
        "spandrel": dict(color="#2a423f", rough=0.12, metal=0.6),
        "metal": dict(tex=metal, rough=0.38, metal=0.55),
        "dark": dict(tex=dark, rough=0.5, metal=0.3, far="spandrel"),
        "stair": dict(tex=stair_tex(), rough=0.2, metal=0.0, tint="#474a44", emit="#ffffff", power=1.0, extras={"night": "windows"}),
        "roof": dict(tex=roof, rough=0.95, far="metal"),
        "screen": dict(tex=louver_tex(), rough=0.5, metal=0.4, far="metal"),
    }


def emission_from_base(mat):
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    img = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(img.outputs["Color"], bsdf.inputs["Emission Color"])


# --------------------------------------------------------------------------------------------------- pieces
def spline(P, step=0.05):
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        n = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step))
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return out + [P[-1]]


def panels(path, n):
    """n + 1 points at equal distance along a dense path."""
    acc = [0.0]
    for a, b in zip(path, path[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    out = []
    j = 0
    for i in range(n + 1):
        s = acc[-1] * i / n
        while j < len(path) - 2 and acc[j + 1] < s:
            j += 1
        t = (s - acc[j]) / max(1e-9, acc[j + 1] - acc[j])
        out.append((path[j][0] + (path[j + 1][0] - path[j][0]) * t, path[j][1] + (path[j + 1][1] - path[j][1]) * t))
    return out


def fin(m, wf, s, z0, z1, d=0.36, w=0.11, o=0.0):
    m.wbox(wf, s - w / 2, s + w / 2, o - 0.02, o + d, z0, z1, "metal", skip="K" if m.lod == 0 else "KTB")


def quad(m, wf, s0, s1, z0, z1, o, mat, **kw):
    m.poly([wf.P(s0, z0, o), wf.P(s1, z0, o), wf.P(s1, z1, o), wf.P(s0, z1, o)], mat, wf.n3(), **kw)


def curtain(m):
    """The glass front with both rounded corners. Returns the outline it stands on."""
    dense = spline(FRONT)
    n = 38
    P = panels(dense, n)
    Q = panels(dense, n * 2)
    bot = SOFFIT
    for i in range(n):
        a, b, c = P[i], Q[2 * i + 1], P[i + 1]
        whole = WF(a, c)
        bend = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / whole.L
        parts = [WF(a, b), WF(b, c)] if bend > 0.03 else [whole]
        mid = whole.P(whole.L / 2, 0)
        is_stair = STAIR[0] < mid[0] < STAIR[1] and mid[1] > 20
        for wf in parts:
            quad(m, wf, 0, wf.L, bot, FL[0] + 0.45, 0, "spandrel")
            for k in range(7):
                z0 = FL[k] + 0.45
                z1 = FL[k + 1] - 0.75 if k < 6 else ROOF - 0.9
                if is_stair:
                    u0 = (STAIR[1] - wf.P(0, 0)[0]) / 9.0
                    u1 = (STAIR[1] - wf.P(wf.L, 0)[0]) / 9.0
                    quad(m, wf, 0, wf.L, z0, z1, 0, "stair", uv=[(u0, 0.02), (u1, 0.02), (u1, 0.98), (u0, 0.98)])
                else:
                    quad(m, wf, 0, wf.L, z0, z1, 0, "glass")
                quad(m, wf, 0, wf.L, z1, FL[k + 1] + 0.45 if k < 6 else TOP, 0, "spandrel")
                if m.lod == 0:
                    for z in (z0, z1):
                        m.wbox(wf, 0, wf.L, 0, 0.05, z - 0.03, z + 0.03, "metal", skip="KLR")
            m.wbox(wf, 0, wf.L, -0.35, 0.03, TOP - 0.02, TOP + 0.06, "metal", skip="LRB")
            quad(m, WF((wf.p1[0], wf.p1[1]), (wf.p0[0], wf.p0[1])), 0, wf.L, ROOF - 0.05, TOP, 0.3, "metal")
        fin(m, whole, 0.0, bot - 0.05, TOP + 0.35)
        if i == n - 1:
            fin(m, whole, whole.L, bot - 0.05, TOP + 0.35)
    return P


def stripes(m, wf, bays, rng, deep, base_glass=True):
    """Floors 2 to 7 of a long side: silver panels and glass, then the fin band of the top floor in front of it.
    deep(s) tells whether the top band has deep fins there."""
    w = wf.L / bays
    h = w / 2
    zt = FL[6]
    if m.lod > 0:
        quad(m, wf, 0, wf.L, F2, zt, 0, "glass")
    for r in range(6):
        z0, z1 = FL[r], FL[r + 1]
        shift = (0, 0, 1, 1, 0, 0)[r]
        for b in range(bays):
            full = rng.random() < 0.62
            left = rng.random() < 0.5
            a = b * w + (0.0 if full or left else h / 2)
            if shift and not full:
                a = b * w + (h / 2 if left else 0.0)
            e = a + (h if full else h / 2)
            if m.lod > 0:
                quad(m, wf, a, e, z0 + 0.06, z1 - 0.06, 0.05, "metal")
                quad(m, wf, e, (b + 1) * w, z0, z0 + 0.95, 0.02, "spandrel")
                continue
            m.wbox(wf, a, e, 0.0, 0.1, z0 + 0.07, z1 - 0.07, "metal", skip="KTB")
            for g0, g1 in ((b * w, a), (e, (b + 1) * w)):
                if g1 - g0 < 0.05:
                    continue
                quad(m, wf, g0, g1, z0 + 0.95, z1 - 0.5, 0, "glass")
                quad(m, wf, g0, g1, z0, z0 + 0.95, 0.0, "spandrel")
                quad(m, wf, g0, g1, z1 - 0.5, z1, 0.0, "spandrel")
                if g1 - g0 > 1.9:
                    x = g0 + h
                    m.wbox(wf, x - 0.03, x + 0.03, 0, 0.05, z0, z1, "dark", skip="KTB")
                for z in (z0 + 0.95, z1 - 0.5, z0 + 2.9):
                    m.wbox(wf, g0, g1, 0, 0.035, z - 0.025, z + 0.025, "dark", skip="KLR")
        m.wbox(wf, 0, wf.L, 0.0, 0.13, z0 - 0.07, z0 + 0.07, "dark", skip="KLR")
    # top floor and parapet: one dark band, 0.4 m proud
    o = 0.4
    if m.lod == 0:
        quad(m, wf, 0, wf.L, zt, zt + 1.0, o, "spandrel")
        quad(m, wf, 0, wf.L, zt + 1.0, ROOF - 1.6, o, "glass")
        quad(m, wf, 0, wf.L, ROOF - 1.6, TOP, o, "spandrel")
    else:
        quad(m, wf, 0, wf.L, zt, TOP, o, "glass")
    m.poly([wf.P(0, zt, 0), wf.P(wf.L, zt, 0), wf.P(wf.L, zt, o), wf.P(0, zt, o)], "dark", (0, 0, -1))
    m.wbox(wf, 0, wf.L, -0.35, o + 0.03, TOP - 0.02, TOP + 0.06, "metal", skip="B")
    quad(m, WF(wf.p1, wf.p0), 0, wf.L, ROOF - 0.05, TOP, 0.3, "metal")
    for s, d in ((0, -1), (wf.L, 1)):
        m.poly([wf.P(s, zt, 0), wf.P(s, zt, o), wf.P(s, TOP, o), wf.P(s, TOP, 0)], "spandrel", geo.mul(wf.d3(), d))
    n = bays * 2
    for i in range(n + 1):
        s = wf.L * i / n
        if deep(s):
            fin(m, wf, min(max(s, 0.06), wf.L - 0.06), zt - 0.05, TOP + 0.35, 0.36, 0.11, o)
        elif m.lod == 0:
            m.wbox(wf, s - 0.03, s + 0.03, o, o + 0.06, zt, TOP, "metal", skip="KTB")


def skirt(m, wf, z0=4.2):
    """Low band of dark glass with short fins over the recessed ground floor."""
    quad(m, wf, 0, wf.L, z0, F2 - 0.3, 0.25, "spandrel")
    m.wbox(wf, 0, wf.L, 0.0, 0.32, F2 - 0.3, F2 + 0.02, "dark", skip="KLR")
    m.poly([wf.P(0, z0, -0.4), wf.P(wf.L, z0, -0.4), wf.P(wf.L, z0, 0.25), wf.P(0, z0, 0.25)], "dark", (0, 0, -1))
    n = int(round(wf.L / 1.63))
    for i in range(n + 1):
        fin(m, wf, min(max(wf.L * i / n, 0.05), wf.L - 0.05), z0 - 0.05, F2 - 0.28, 0.28, 0.09, 0.25)


def glazing(m, wf, s0, s1, z0, z1, every=1.6, o=0.05):
    quad(m, wf, s0, s1, z0, z1, o, "glass")
    if m.lod:
        return
    n = max(1, int(round((s1 - s0) / every)))
    for i in range(n + 1):
        x = s0 + (s1 - s0) * i / n
        m.wbox(wf, max(s0, x - 0.04), min(s1, x + 0.04), o, o + 0.08, z0, z1, "dark", skip="KTB")
    for z in (z0 + 0.12, min(z0 + 3.1, z1 - 0.06), z1 - 0.06):
        m.wbox(wf, s0, s1, o, o + 0.07, z - 0.05, z + 0.05, "dark", skip="KLR")


def rounded(u0, u1, v0, v1, r, n):
    """Rectangle, counter-clockwise, with the two far (north) corners rounded."""
    return [(u0, v0), (u1, v0)] + geo.arc((u1 - r, v1 - r), r, 0, math.pi / 2, n) + geo.arc((u0 + r, v1 - r), r, math.pi / 2, math.pi, n)


def build(lod):
    m = geo.Mesh(NAME, lod)
    rng = random.Random(41)
    P = curtain(m)
    E1, E2 = WF(SE, EB), WF(EB, NEW)
    W1, W2 = WF(NWW, WB), WF(WB, SW)
    stripes(m, E1, 10, rng, lambda s: s > 25)
    stripes(m, E2, 6, rng, lambda s: True)
    stripes(m, W1, 2, rng, lambda s: True)
    stripes(m, W2, 14, rng, lambda s: s < 8)
    S1, S2 = WF(SW, NOTCH[0]), WF(NOTCH[3], SE)
    stripes(m, S1, 6, rng, lambda s: False)
    stripes(m, S2, 3, rng, lambda s: False)
    for a, b in zip(NOTCH, NOTCH[1:]):
        wf = WF(a, b)
        quad(m, wf, 0, wf.L, LOW, TOP, 0, "dark")
    # roof, underside of the overhang
    top = [SW] + NOTCH + [SE, EB] + P + [WB]
    m.poly([(u, v, ROOF) for u, v in top], "roof", (0, 0, 1))
    m.poly([(u, v, SOFFIT) for u, v in [EB, *P, (-16.3, 18.0), (12.7, 18.0), (12.7, 0.9)]], "dark", (0, 0, -1))
    m.poly([(15.8, -22.6, SOFFIT), EB + (SOFFIT,), (12.7, 0.9, SOFFIT), (12.7, -22.6, SOFFIT)], "dark", (0, 0, -1))
    # ground floor
    wf = WF(SE, (15.8, -22.6))                          # flush glass at the Duncan Hall end of the lawn side
    glazing(m, wf, 0, wf.L, LOW, 4.25, 1.63, 0.25)
    for s, d in ((0, -1), (wf.L, 1)):
        m.poly([wf.P(s, LOW, -0.1), wf.P(s, LOW, 0.25), wf.P(s, 4.25, 0.25), wf.P(s, 4.25, -0.1)], "dark", geo.mul(wf.d3(), d))
    skirt(m, E1)
    skirt(m, E2)
    n = len(CORE)
    for i in range(n):
        a, b = CORE[i], CORE[(i + 1) % n]
        wf = WF(a, b)
        if a in NOTCH and b in NOTCH or (a, b) == (SE, (15.8, -22.6)):
            continue
        high = F2 if a in (SW, NOTCH[3], WB, (-16.3, 18.0)) or b == SW else SOFFIT + 0.02
        quad(m, wf, 0, wf.L, LOW, high, 0, "dark")
    lawn = WF((12.7, -22.6), (12.7, 23.6))
    d0, d1 = DOOR[0] + 22.6 - DOOR[1] / 2, DOOR[0] + 22.6 + DOOR[1] / 2
    for s0, s1 in ((0.8, 6.0), (7.4, 12.8), (14.2, 19.5), (20.9, 26.2), (27.6, 32.9), (34.3, d0 - 0.15)):
        glazing(m, lawn, s0, s1, FLOOR - 0.75, 4.2)
    glazing(m, lawn, d0 - 0.15, d1 + 0.15, FLOOR + 2.55, 4.2)
    for i in range(2):                                   # the lobby doors
        a = d0 + i * DOOR[1] / 2
        quad(m, lawn, a, a + DOOR[1] / 2, FLOOR - 0.75, FLOOR + 2.5, 0.06, "glass")
        if lod == 0:
            for x in (a + 0.04, a + DOOR[1] / 2 - 0.04):
                m.wbox(lawn, x - 0.04, x + 0.04, 0.02, 0.12, FLOOR - 0.75, FLOOR + 2.55, "metal", skip="KB")
            x = a + (DOOR[1] / 2 - 0.16 if i == 0 else 0.16)
            m.wbox(lawn, x - 0.02, x + 0.02, 0.05, 0.16, FLOOR + 0.6, FLOOR + 1.6, "metal", skip="K")
            m.wbox(lawn, a, a + DOOR[1] / 2, 0.02, 0.12, FLOOR + 2.45, FLOOR + 2.55, "metal", skip="KLR")
    for a, b in (((12.7, 23.6), (10.3, 25.0)), ((0.0, 25.2), (-11.6, 25.2)), ((-11.6, 25.2), (-13.4, 23.2)), ((-13.4, 23.2), (-13.4, 18.0))):
        wf = WF(a, b)
        glazing(m, wf, 0.15, wf.L - 0.15, LOW, 4.2)
    bay = WF((10.3, 29.9), (0.0, 28.2))                 # foot of the stair: glazed between two dark piers
    quad(m, bay, 1.6, bay.L - 1.6, LOW, 0.55, 0.05, "dark")
    quad(m, bay, 1.6, bay.L - 1.6, 0.55, 4.2, 0.05, "stair", uv=[(0.17, 0.02), (0.83, 0.02), (0.83, 0.9), (0.17, 0.9)])
    for i in range(6):
        x = 1.6 + (bay.L - 3.2) * i / 5
        m.wbox(bay, x - 0.05, x + 0.05, 0.0, 0.14, LOW, 4.3, "dark", skip="KTB")
    for u, v in PIERS:
        m.box(u - 0.45, u + 0.45, v - 0.42, v + 0.42, LOW, SOFFIT + 0.05, "dark", skip="TB")
    for u, v in ROUND:
        m.lathe((u, v), [(0.6, LOW), (0.6, SOFFIT + 0.05)], "dark", 20 if lod == 0 else 8)
    # alley side: service doors and wall lights on the dark base
    alley = WF(WB, SW)
    m.wbox(alley, 0, alley.L, 0, 0.12, F2 - 0.35, F2, "dark", skip="KLR")
    if lod == 0:
        for s, w, h in ((4.5, 1.1, 2.3), (12.0, 2.0, 2.4), (21.0, 1.1, 2.3), (29.0, 3.4, 3.4), (38.5, 1.1, 2.3)):
            m.wbox(alley, s - w / 2, s + w / 2, 0.0, 0.05, LOW, 0.1 + h, "metal", skip="KB")
        for s in range(3, 45, 6):
            m.wbox(alley, s - 0.15, s + 0.15, 0.0, 0.16, 3.55, 3.75, "stair", skip="K")
    # roof: louvered screen, plant boxes, stacks
    seg = 8 if lod == 0 else 3
    ring = rounded(-11.2, 11.2, -24.6, 25.4, 5.0, seg)
    m.prism(ring, ROOF - 0.1, 44.9, "screen")
    m.prism([(u * 0.98, v * 0.985) for u, v in ring][::-1], ROOF - 0.1, 44.9, "screen")
    k = len(ring)
    for i in range(k):
        a, b = ring[i], ring[(i + 1) % k]
        m.poly([(a[0], a[1], 44.9), (b[0], b[1], 44.9), (b[0] * 0.98, b[1] * 0.985, 44.9), (a[0] * 0.98, a[1] * 0.985, 44.9)], "metal", (0, 0, 1))
    m.box(-6.2, 0.9, 12.6, 19.3, ROOF - 0.1, 46.1, "metal", skip="B")
    m.box(-6.0, 8.0, -8.0, 11.6, ROOF - 0.1, 45.9, "metal", skip="B")
    m.box(-6.0, 8.0, -22.0, -9.6, ROOF - 0.1, 45.4, "metal", skip="B")
    m.box(-7.0, 3.3, -31.0, -25.2, ROOF - 0.1, 43.8, "metal", skip="B")
    for v, z, c, h in ((3.0, 45.9, 7, 1.9), (-16.0, 45.4, 6, 1.5)):
        for i in range(c):
            u = -5.0 + i * 12.0 / (c - 1)
            m.box(u - 0.45, u + 0.45, v - 0.6, v + 0.6, z - 0.05, z + h, "screen", skip="B")
    return m


VIEWS = {
    "campus_north_east": (92, 178, 32, 38, 236, 17, 32, 250, 25),
    "paseo_north_west": (-12, 178, 34, 30, 230, 18, 30, 150, 35),
    "lawn_side_eye": (92, 214, 2.6, 42, 244, 15, 20, 110, 40),
    "front_eye": (6, 190, 2.2, 24, 226, 14, 20, 90, 50),
    "north_west_corner": (-18, 216, 2.4, 18, 232, 9, 24, 200, 50),
    "entrance": (60, 204, 2.6, 36, 226, 5.5, 26, 80, 40),
    "alley_and_south": (-6, 316, 40, 30, 250, 20, 30, 220, 40),
}


def main():
    args = paths.script_args()
    scene.reset()
    b = footprint.building(OSM)
    fr, man = b["frame"], b["manifest"]
    base, sp, budgets, objs = man["baseY"], specs(), {}, {}
    for lod in (0, 1):
        m = build(lod)
        if lod:
            kit.merge_far(m, sp)
        lib, size = kit.library(NAME, sp, TEX, far=lod == 1)
        emission_from_base(lib["stair"])
        m.to_object(fr, lib, scene.collection(NAME + ("_lod1" if lod else "")), tex_scale=size)
        objs[lod] = m.objects
        file = NAME + ("_lod1" if lod else "")
        budgets[file] = kit.export(NAME + "/build.py", file, m.objects, extras=True)
    for o in objs[1]:
        o.hide_render = True
    scene.save_blend(paths.landmark(NAME, NAME + ".blend"))
    sq = lambda u, v, r: [(u - r, v - r), (u + r, v - r), (u + r, v + r), (u - r, v + r)]  # noqa: E731
    rings = [CORE] + [sq(u, v, 0.45) for u, v in PIERS] + [sq(u, v, 0.55) for u, v in ROUND]
    kit.write_json(HERE, "override.json", {"w%d" % OSM: kit.override(base, NAME, [kit.game(fr, r) for r in rings])})
    # the lidar ground dates from the building site: under and beside the walls it lies up to 0.9 m too low
    y = lambda h: round(base + h, 2)  # noqa: E731
    (x0, z0), (x1, z1) = kit.game(fr, [(19.0, 18.0), (0.0, 36.0)])
    patches = [
        {"name": "science building, lawn side", "ring": kit.game(fr, [(12.0, -31.6), (19.6, -31.6), (19.6, 18.0), (12.0, 18.0)]), "y": y(0.9)},
        {"name": "science building, front", "ring": kit.game(fr, [(-17.5, 18.0), (19.6, 18.0), (19.6, 33.5), (-17.5, 33.5)]), "slope": [x0, z0, y(0.9), x1, z1, y(0.45)]}]
    kit.write_json(HERE, "structure.json", {"building": "w%d" % OSM, "floors": [], "walls": [], "blocks": [], "terrain": patches})
    c, s = fr.c, fr.s
    kit.write_json(HERE, "dims.json", {"budgets": budgets, "doors": [{"name": "lobby, lawn side", "at": kit.game(fr, [(12.76, DOOR[0])])[0], "floorY": y(FLOOR),
                                                                      "bearingDeg": round(math.degrees(math.atan2(c, s)) % 360, 1), "width": DOOR[1]}]})
    if "--no-preview" in args:
        return
    far = "--lod1" in args
    for lod in (0, 1):
        for o in objs[lod]:
            o.hide_render = lod != (1 if far else 0)
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(VIEWS)
    bpy.data.materials[NAME + "_stair" + ("_far" if far else "")].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.0
    kit.shoot(NAME, man["anchor"][0], man["anchor"][2], base, {k: v for k, v in VIEWS.items() if any(k.startswith(p) for p in pick)}, {"w%d" % OSM}, tag="_far" if far else "", patches=patches)


if __name__ == "__main__":
    main()
