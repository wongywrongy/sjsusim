"""Sweeney Hall (r22496): four storeys around a court, open galleries on the west, window bands under thin sage-green eyebrows.

    node tools/blender.mjs blender/landmarks/sweeney_hall/build.py [-- --lod1 | --views a,b | --no-preview]

Writes sweeney_hall.blend, override.json, structure.json, budgets.json, public/models/landmarks/sweeney_hall{,_lod1}.glb.
Grid frame: u = toward 7th Street / 10th Street (59 deg), v = toward Paseo de San Carlos (329 deg), z above baseY 0.57.
Measured (outline + lidar): outline, court, roof 15.95, overhang edges, stair head 19.6, low annex 4.1, house in the court 4.0.
From photos: north, east, south-east and gallery sides, window heights and rhythm, posts, colours, corner entrance, letters.
Guessed: court walls, west half of the south side, the wing's west end and annex, the north-east entrance.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from lib import footprint, geo, paths, scene, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

BID = "r22496"
BASE = 0.57
ROOF = 15.95
LOW = -1.0
FL = 0.05                                        # ground floor and walks
P = 3.85                                         # floor pitch
ROWS = [(5.5 + P * k, 6.88 + P * k) for k in range(3)]     # window bands of the three upper floors
SLABS = [3.85, 7.7, 11.55]                       # underside of the gallery floors
NW, NE, NV, NP = -25.77, 18.95, 32.39, 31.22     # north side: ends, edge of the roof slab, wall plane
GU, GV0, GV1 = -28.55, -8.46, 25.67              # gallery: outer edge, ends
EU, EP, EV0, EV1 = 33.43, 32.24, -14.35, 19.06   # 7th Street side: eyebrow edge, wall plane, ends
SV, SP, SU0, SU1 = -28.13, -26.75, -28.3, 24.18  # garage side
COURT = (-19.1, 23.97, -7.4, 14.58)
VARIANTS = 8


# ------------------------------------------------------------------------------------------------ materials
def glass_atlas():
    w, h = 1024, 256
    img = np.zeros((h, w, 3))
    k = w // VARIANTS
    for i, blind in enumerate((0, 0.45, 0, 1.0, 0.12, 0, 1.0, 0.6)):
        tone = np.array(T.rgb(("#26313a", "#2b363d", "#222c33", "#2a343a")[i % 4]))
        pane = np.repeat(np.repeat(tone[None, None, :], h, 0), k, 1) * (1.0 + 0.12 * np.linspace(1, -1, h)[:, None, None])
        n = int(h * blind)
        if n:
            col = np.array(T.rgb(("#a7a698", "#9b9c92", "#b0ad9c")[i % 3]))
            fold = 0.93 + 0.07 * np.sin(np.arange(k) * 0.35)[None, :, None]
            pane[:n] = col[None, None, :] * fold
        img[:, i * k:(i + 1) * k] = pane
    return T.TexSet(img, np.zeros((h, w)), 0.1, (1.0, 1.0))


def specs():
    white = T.concrete(1024, 6.0, "#e2dccf", 21, mottle=0.035, pits=0.0, relief=0.0006)
    step = T.concrete(1024, 3.0, "#aca89d", 9, mottle=0.09, pits=0.4, joints=(1.5, 1.5), joint_width=0.012)
    return {
        "white": dict(tex=white, rough=0.9, normal=1.0),
        "sage": dict(color="#9fb3a0", rough=0.6),
        "panel": dict(color="#b3c1b2", rough=0.35, far="sage"),
        "glass": dict(tex=glass_atlas(), rough=0.1, metal=0.35),
        "frame": dict(color="#cfd1ca", rough=0.5, metal=0.1, far="white"),
        "dark": dict(color="#3a3833", rough=0.6, far="glass"),
        "step": dict(tex=step, rough=0.9, normal=0.8),
        "roof": dict(tex=T.gravel(512, 4.0, "#dddbd4", 8), rough=0.95, far="step"),
        "rail": dict(color="#2a2d2e", rough=0.5, metal=0.4, far="glass"),
        "soil": dict(color="#4b3d2f", rough=1.0, far="step"),
        "leaf": dict(color="#55702f", rough=0.6, far="sage"),
    }


# ---------------------------------------------------------------------------------------------------- pieces
def quad(m, wf, s0, s1, z0, z1, mat, out=0.0, uv=None):
    m.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3(), uv=uv)


def pane_uv(i):
    e = 0.004
    return [(i / VARIANTS + e, 0.004), ((i + 1) / VARIANTS - e, 0.004), ((i + 1) / VARIANTS - e, 0.996), (i / VARIANTS + e, 0.996)]


def band(m, wf, s0, s1, z0, z1, rng, module=0.96, d=0.10):
    """A strip window: panes in groups with the same blinds, thin light mullions."""
    n = max(1, round((s1 - s0) / module))
    w = (s1 - s0) / n
    i, v = 0, 0
    for i in range(n):
        if i % 3 == 0 or rng.random() < 0.35:
            v = int(rng.integers(0, VARIANTS))
        a = s0 + w * i
        if m.lod and i % 3:
            continue
        b = min(s1, a + w * (3 if m.lod else 1))
        quad(m, wf, a, b, z0, z1, "glass", -d, pane_uv(v))
        if not m.lod:
            m.wbox(wf, a - 0.025, a + 0.025, -d, 0.0, z0, z1, "frame", skip="KTB")
    if m.lod:
        return
    m.wbox(wf, s1 - 0.025, s1 + 0.025, -d, 0.0, z0, z1, "frame", skip="KTB")
    m.wbox(wf, s0, s1, -d, 0.03, z0 - 0.05, z0 + 0.03, "frame", skip="K")
    m.wbox(wf, s0, s1, -d, 0.005, z1 - 0.05, z1 + 0.01, "frame", skip="K")


def banded_wall(m, wf, z0, z1, rows, seed, span=None, spans=None):
    """Smooth wall with strip windows; span = (s0, s1) of the glass, spans = one per row."""
    rng = np.random.default_rng(seed)
    z = z0
    for i, (a, b) in enumerate(rows):
        s0, s1 = (spans[i] if spans else span) or (0.0, wf.L)
        quad(m, wf, 0, wf.L, z, a, "white")
        if s0 > 0.01:
            quad(m, wf, 0, s0, a, b, "white")
        if s1 < wf.L - 0.01:
            quad(m, wf, s1, wf.L, a, b, "white")
        band(m, wf, s0, s1, a, b, rng)
        z = b
    quad(m, wf, 0, wf.L, z, z1, "white")


def eyebrow(m, wf, s0, s1, depth, z, h=0.17):
    """Thin slab that sticks out: sage-green edge, cream underside."""
    m.wbox(wf, s0, s1, -0.05, depth, z, z + h, "sage", skip="KB")
    m.poly([wf.P(s0, z, -0.05), wf.P(s1, z, -0.05), wf.P(s1, z, depth), wf.P(s0, z, depth)], "white", (0, 0, -1))


def slab(m, u0, u1, v0, v1, z0, z1, skip=""):
    """Floor plate with a green edge and white faces above and below."""
    m.box(u0, u1, v0, v1, z0, z1, "sage", skip=skip + "TB")
    m.poly([(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], "step", (0, 0, 1))
    m.poly([(u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0)], "white", (0, 0, -1))


def blank(m, u0, u1, v0, v1, z0, z1, edge="", mat="white", skip=""):
    """A plain wall slab; edge = letters of its narrow faces painted sage."""
    m.box(u0, u1, v0, v1, z0, z1, mat, skip=skip + edge)
    if edge:
        m.box(u0, u1, v0, v1, z0, z1, "sage", skip="".join(c for c in "WESNTB" if c not in edge))


def door(m, wf, s, z, w=1.9, h=2.35, d=0.0):
    """Glazed double door with a light frame, set on a wall."""
    quad(m, wf, s - w / 2, s + w / 2, z, z + h, "glass", d + 0.02, pane_uv(2))
    if m.lod:
        return
    for a, b in ((s - w / 2, s - w / 2 + .08), (s - .05, s + .05), (s + w / 2 - .08, s + w / 2)):
        m.wbox(wf, a, b, d, d + 0.08, z, z + h, "frame", skip="KB")
    for a, b in ((z, z + .22), (z + 1.0, z + 1.07), (z + h - .08, z + h)):
        m.wbox(wf, s - w / 2, s + w / 2, d, d + 0.07, a, b, "frame", skip="KB")


def storefront(m, wf, s0, s1, z0, z1, seed, doors=(), sill=0.75):
    """Ground-floor glazing: pale panel at the foot, tall panes, light frames."""
    rng = np.random.default_rng(seed)
    n = max(1, round((s1 - s0) / 1.35))
    w = (s1 - s0) / n
    quad(m, wf, s0, s1, LOW, z0, "white")                 # footing, the ground is lower outside
    for i in range(n):
        a, b = s0 + w * i, s0 + w * (i + 1)
        quad(m, wf, a, b, z0, z0 + sill, "white")
        quad(m, wf, a, b, z0 + sill, z1, "glass", 0.0, pane_uv(int(rng.choice([0, 2, 5, 4, 1]))))
    if m.lod:
        return
    for i in range(n + 1):
        s = min(max(s0 + w * i, s0 + 0.04), s1 - 0.04)
        m.wbox(wf, s - 0.04, s + 0.04, 0.0, 0.09, z0, z1, "frame", skip="KTB")
    for z in (z0 + sill, z0 + 2.3):
        m.wbox(wf, s0, s1, 0.0, 0.07, z - 0.035, z + 0.035, "frame", skip="K")
    for s in doors:
        door(m, wf, s, z0, d=0.09)


def clump(m, u, v, z, h, n, rng):
    """Flax-like plant: long arching blades."""
    if m.lod:
        return
    for i in range(n):
        a = math.tau * (i + rng.random()) / n
        lean, hh, w = rng.uniform(0.25, 0.75) * h, h * rng.uniform(0.7, 1.1), rng.uniform(0.03, 0.05)
        c, s = math.cos(a), math.sin(a)
        B = lambda t, zz, ww: ((u + c * t - s * ww, v + s * t + c * ww, zz), (u + c * t + s * ww, v + s * t - c * ww, zz))  # noqa: E731
        p, q, r = B(0.05, z, w), B(lean * 0.45, z + hh * 0.72, w * 0.9), B(lean, z + hh * 0.95, 0.004)
        for x, y in ((p, q), (q, r)):
            m.poly([x[0], x[1], y[1], y[0]], "leaf")
            m.poly([y[0], y[1], x[1], x[0]], "leaf")


def bed(m, u0, u1, v0, v1, top, soil, rng, plants=0, h=0.8, wall=0.22, foot=LOW):
    """Concrete planter."""
    for r in ((u0, u1, v0, v0 + wall), (u0, u1, v1 - wall, v1), (u0, u0 + wall, v0 + wall, v1 - wall), (u1 - wall, u1, v0 + wall, v1 - wall)):
        m.box(*r, foot, top, "step", skip="B")
    m.poly([(u0 + wall, v0 + wall, soil), (u1 - wall, v0 + wall, soil), (u1 - wall, v1 - wall, soil), (u0 + wall, v1 - wall, soil)], "soil", (0, 0, 1))
    for _ in range(plants):
        clump(m, rng.uniform(u0 + .5, u1 - .5), rng.uniform(v0 + .4, v1 - .4), soil - 0.02, h * rng.uniform(0.7, 1.2), 15, rng)


# ----------------------------------------------------------------------------------------------------- sides
def north(m):
    wf = WF((NE - 0.3, NP), (NW + 0.3, NP))
    banded_wall(m, wf, 3.8, 15.45, ROWS, 1)
    eyebrow(m, wf, 0, wf.L, NV - NP, 15.45, 0.22)
    m.box(NW - 0.05, NE + 0.05, 27.0, NV + 0.12, 3.78, 4.03, "sage", skip="SB")
    m.poly([(NW - .05, 27.0, 3.78), (NE + .05, 27.0, 3.78), (NE + .05, NV + .12, 3.78), (NW - .05, NV + .12, 3.78)], "white", (0, 0, -1))
    blank(m, NW, NW + 0.3, GV1, NV, 3.86, 16.05, edge="NT")                    # tall blank slab at the corner
    blank(m, NE - 0.3, NE, 30.9, NV, LOW, 15.9, edge="NT")                # fin at the other end
    # ground floor, set back behind square green posts
    back = 28.2
    f = WF((NE - 0.3, back), (-19.5, back))
    quad(m, f, 0, 9.0, LOW, 3.8, "white")
    storefront(m, f, 9.0, f.L, FL, 3.8, 3, doors=(12.0,))
    nm = WF((-19.5, 29.6), (-23.6, 29.6))
    quad(m, nm, 0, nm.L, LOW, 3.8, "white")
    m.box(-23.6, -19.5, back, 29.6, LOW, 3.8, "white", skip="SNWTB")
    kit.letters(m, "Connie L. Lurie", nm, nm.L / 2, 2.32, 0.30, "rail")
    kit.letters(m, "College of Education", nm, nm.L / 2, 1.92, 0.30, "rail")
    for u in np.linspace(NW + 0.32, NE - 6.0, 6):
        m.box(u - 0.3, u + 0.3, NP - 0.35, NP + 0.25, LOW, 3.8, "sage", skip="TB")
    # corner passage under the blank slab, with the entrance at the back
    e = WF((-23.6, 29.6), (-23.6, 26.0))
    storefront(m, e, 0, e.L, FL, 3.8, 8, doors=(1.05,), sill=0.3)
    m.box(NW, -23.6, GV1 - 0.6, 26.0, LOW, 3.86, "white", skip="SEB")


def gallery(m):
    """Three open galleries on the walk to Duncan Hall."""
    # the wall behind them
    wf = WF((NW, GV1), (NW, GV0))
    for k, z in enumerate(SLABS):
        zt = z + 0.25
        top = (SLABS + [15.35])[k + 1]
        quad(m, wf, 0, wf.L, zt, zt + 2.35, "white")
        quad(m, wf, 0, wf.L, zt + 3.2, top, "white")
        rng = np.random.default_rng(70 + k)
        band(m, wf, 0.0, wf.L, zt + 2.35, zt + 3.2, rng, module=1.55, d=0.06)
        for s in np.arange(2.2, wf.L - 1, 4.65):
            m.wbox(wf, s - 0.5, s + 0.5, 0.0, 0.05, zt, zt + 2.15, "dark", skip="KB")
            if not m.lod:
                m.wbox(wf, s + 1.0, s + 1.35, 0.0, 0.03, zt + 1.35, zt + 1.6, "rail", skip="K")
    slab(m, GU, NW + 0.02, GV0, GV1, 15.35, 15.62, skip="E")
    m.poly([(GU, GV0, 15.63), (NW, GV0, 15.63), (NW, GV1, 15.63), (GU, GV1, 15.63)], "roof", (0, 0, 1))
    out = WF((GU + 0.1, GV1 - 0.06), (GU + 0.1, GV0 + 0.06))
    end = WF((NW, GV1 - 0.1), (GU + 0.1, GV1 - 0.1))
    n = 22
    for z in SLABS:
        slab(m, GU, NW + 0.02, GV0, GV1, z, z + 0.25, skip="E")
    for f, k in ((out, n), (end, 1)):
        for i in range(k + 1):
            s = min(max(f.L * i / k, 0.05), f.L - 0.05)
            if m.lod and i % 2:
                continue
            m.wbox(f, s - 0.04, s + 0.04, -0.06, 0.06, SLABS[0] + 0.2, 15.4, "frame", skip="TB" + ("K" if m.lod else ""))
        for j, z in enumerate(SLABS):
            zt, top = z + 0.25, (SLABS + [15.35])[j + 1]
            m.wbox(f, 0, f.L, -0.02, 0.02, zt + 0.13, zt + 0.98, "panel", skip="LR")
            m.wbox(f, 0, f.L, -0.05, 0.05, zt + 1.02, zt + 1.08, "frame", skip="LR")
            for q in range(5):                            # louver screen under the next floor
                a = top - 0.16 - 0.17 * q
                m.wbox(f, 0, f.L, -0.055, 0.075, a - 0.025, a + 0.025, "frame", skip="LR" + ("KB" if m.lod else ""))
    # ground floor: plain wall at the north end, then set back behind posts and planting
    g = WF((NW, GV1), (NW, 17.5))
    quad(m, g, 0, g.L, LOW, SLABS[0], "white")
    if not m.lod:
        for a in (5.2, 5.55):
            for z in (2.35, 2.75):
                quad(m, g, a, a + 0.22, z, z + 0.28, "dark", 0.006)
    m.box(NW, -23.5, 17.4, 17.5, LOW, SLABS[0], "white", skip="NTB")
    r = WF((-23.5, 17.5), (-23.5, GV0 + 0.02))
    storefront(m, r, 0, r.L, FL, SLABS[0], 14, doors=(9.0, 20.0))
    m.poly([(NW, GV0, SLABS[0] - .004), (-23.4, GV0, SLABS[0] - .004), (-23.4, 17.5, SLABS[0] - .004), (NW, 17.5, SLABS[0] - .004)], "white", (0, 0, -1))
    for v in np.arange(15.0, GV0 + 0.5, -4.65):
        m.box(NW - 0.05, NW + 0.35, v - 0.2, v + 0.2, LOW, SLABS[0] + 0.02, "sage", skip="TB")


def street(m):
    """7th Street side and the blank south-east corner."""
    wf = WF((EP, EV0 + 0.1), (EP, EV1 - 0.1))
    rows = [(1.55, 3.0)] + [(a - 0.05, b - 0.05) for a, b in ROWS]
    banded_wall(m, wf, LOW, 14.72, rows, 5, spans=[(6.2, wf.L - 1.0)] + [(0.0, wf.L)] * 3)
    for z in [3.12] + [b + 0.05 for a, b in ROWS]:
        eyebrow(m, wf, 0, wf.L, EU - EP, z)
    m.box(EP - 0.5, EU - 0.05, EV0 + .1, EV1 - .1, ROWS[2][1] + 0.2, ROOF, "white", skip="WSNB")      # deep fascia
    m.box(EP - 0.5, EU, EV0 + .1, EV1 - .1, ROOF - 0.03, ROOF + 0.06, "sage", skip="WSN")
    if not m.lod:
        m.box(EP, EU - 0.03, EV0 + .1, EV1 - .1, ROOF - 0.42, ROOF - 0.39, "frame", skip="WSN")
    blank(m, 31.9, EU + 0.1, EV0 - 0.1, EV0 + 0.1, LOW, 16.2, edge="ET")
    blank(m, 31.9, EU + 0.02, EV1 - 0.2, EV1, LOW, 16.0, edge="ET", skip="W")
    # blank corner, 12.5 m on 7th Street and 8 m toward the garage
    c = WF((32.18, -26.89), (32.18, EV0))
    d = WF((SU1, -26.89), (32.18, -26.89))
    for w in (c, d):
        quad(m, w, 0, w.L, LOW, ROOF, "white")
        m.wbox(w, 0, w.L, -0.02, 0.04, ROOF - 0.04, ROOF + 0.07, "sage")
        if not m.lod:
            m.wbox(w, 0, w.L, 0.0, 0.02, ROOF - 0.42, ROOF - 0.39, "frame", skip="K")
    if not m.lod:
        for a in (1.1, 1.45):
            for z in (2.55, 2.95):
                quad(m, d, d.L - a, d.L - a + 0.2, z, z + 0.28, "dark", 0.006)


def garage_side(m):
    wf = WF((SU0 + 0.2, SP), (SU1 - 0.2, SP))
    rows = [(a - 0.1, b - 0.1) for a, b in ROWS]
    banded_wall(m, wf, 3.8, 15.0, rows, 9, spans=[(0.0, wf.L - 3.6), (0.0, wf.L), (0.0, wf.L)])
    for z in (7.55, 11.4):
        eyebrow(m, wf, 0, wf.L, SP - SV, z)
    eyebrow(m, wf, 0, wf.L, SP - SV, 15.02, 0.2)
    m.box(SU0, SU1, SV - 0.02, -23.0, 3.6, 3.85, "sage", skip="NTB")
    m.poly([(SU0, SV - .02, 3.6), (SU1, SV - .02, 3.6), (SU1, -23, 3.6), (SU0, -23, 3.6)], "white", (0, 0, -1))
    m.poly([(SU0, SV - .02, 3.85), (SU1, SV - .02, 3.85), (SU1, SP, 3.85), (SU0, SP, 3.85)], "step", (0, 0, 1))
    blank(m, SU1 - 0.2, SU1 + 0.05, SV - 0.05, SP + 0.4, LOW, 15.4, edge="ST")
    blank(m, SU0 - 0.05, SU0 + 0.2, SV - 0.05, SP + 0.4, LOW, 15.4, edge="ST")
    # white louver screen on the first floor, beside the fin
    f = wf.shifted(0.9)
    m.wbox(f, wf.L - 3.5, wf.L, -0.02, 0.02, 3.85, 7.5, "white")
    if not m.lod:
        for z in np.arange(4.05, 7.5, 0.2):
            m.wbox(f, wf.L - 3.45, wf.L - 0.05, 0.02, 0.14, z - 0.03, z + 0.03, "frame", skip="K")
    g = WF((SU0 + 0.2, -24.5), (SU1 - 0.2, -24.5))
    storefront(m, g, 0, g.L, FL - 0.1, 3.6, 19, doors=(14.0, 38.0), sill=1.0)
    for u in np.arange(SU0 + 6.5, SU1 - 2, 6.5):
        m.box(u - 0.25, u + 0.25, SP - 0.1, SP + 0.4, LOW, 3.62, "sage", skip="TB")


def west_wing(m):
    """End of the south wing and the low annex in front of it."""
    f = WF((-32.35, EV0), (-32.35, -26.9))
    quad(m, f, 0, f.L, LOW, ROOF, "white")
    quad(m, WF((-32.35, -26.9), (SU0, -26.9)), 0, 32.35 + SU0, LOW, ROOF, "white")
    a = WF((-28.9, GV0), (-28.9, EV0))
    quad(m, a, 0, a.L, LOW, ROOF, "white")
    quad(m, WF((NW, GV0), (-28.9, GV0)), 0, 3.13, LOW, ROOF, "white")
    b = WF((-28.9, EV0), (-32.35, EV0))              # the gallery turns the corner here
    quad(m, b, 0, b.L, LOW, ROOF, "white")
    for z in SLABS:
        m.wbox(b, 0.3, b.L - 0.3, 0.0, 0.03, z + 0.25, z + 3.3, "dark", skip="K")
        m.wbox(b, 0.0, b.L, 0.0, 0.5, z, z + 0.25, "sage", skip="K")
        m.wbox(b, 0.02, b.L - 0.02, 0.4, 0.44, z + 0.38, z + 1.23, "panel")
        m.wbox(b, 0.0, b.L, 0.37, 0.47, z + 1.27, z + 1.33, "frame")
        for q in range(5):
            m.wbox(b, 0.0, b.L, 0.0, 0.45, z + 3.6 - 0.17 * q, z + 3.65 - 0.17 * q, "frame", skip="K" + ("B" if m.lod else ""))
    if not m.lod:
        for w in (f, a, b):
            m.wbox(w, 0, w.L, -0.02, 0.04, ROOF - 0.04, ROOF + 0.07, "sage")
    m.box(-34.44, -28.85, -22.52, GV0, 3.85, 4.1, "sage", skip="B", top="roof")
    m.poly([(-34.44, -22.52, 3.85), (-28.85, -22.52, 3.85), (-28.85, GV0, 3.85), (-34.44, GV0, 3.85)], "white", (0, 0, -1))
    storefront(m, WF((-33.6, GV0 - 0.8), (-33.6, -21.8)), 0, 12.54, FL, 3.85, 33, doors=(4.0,))
    quad(m, WF((-28.9, GV0 - .8), (-33.6, GV0 - .8)), 0, 4.7, LOW, 3.85, "white")
    quad(m, WF((-33.6, -21.8), (-32.35, -21.8)), 0, 33.6 - 32.35, LOW, 3.85, "white")


def north_east(m):
    """Stepped back corner with the second entrance and the stair head."""
    zt = ROOF
    runs = [((27.11, EV1), (27.11, 25.81)), ((27.11, 25.81), (24.41, 25.81)), ((24.41, 25.81), (24.41, 30.99)), ((24.41, 30.99), (NE, 30.99))]
    for i, (p, q) in enumerate(runs):
        wf = WF(p, q)
        quad(m, wf, 0, wf.L, LOW, zt, "white")
        m.wbox(wf, 0, wf.L, -0.02, 0.04, zt - 0.04, zt + 0.07, "sage")
        if i in (2, 3):                                  # stair windows
            rng = np.random.default_rng(i)
            for a, b in ROWS:
                quad(m, wf, 1.2, wf.L - 1.2, a, b, "glass", 0.02, pane_uv(int(rng.integers(0, 8))))
                if not m.lod:
                    for s in np.linspace(1.2, wf.L - 1.2, 5):
                        m.wbox(wf, s - 0.03, s + 0.03, 0.0, 0.07, a, b, "frame", skip="K")
                    for z in (a, b):
                        m.wbox(wf, 1.17, wf.L - 1.17, 0.0, 0.08, z - 0.03, z + 0.03, "frame", skip="K")
    wf = WF(*runs[0])
    door(m, wf, 3.4, FL)
    quad(m, wf, 2.2, 4.6, FL + 2.5, 3.6, "glass", 0.02, pane_uv(0))
    m.wbox(wf, 0.6, 6.2, 0.0, 2.2, 3.7, 3.92, "sage", skip="K")
    for s in (0.9, 5.9):
        m.wbox(wf, s - 0.15, s + 0.15, 1.7, 2.0, LOW, 3.72, "sage", skip="TB")
    m.box(27.0, EP, EV1 - 0.1, EV1, LOW, zt, "white", skip="SWB")
    m.box(27.11, 30.2, EV1 + 0.02, 25.0, LOW, FL, "step", skip="WB")
    m.box(13.9, 25.2, 15.1, 22.7, zt - 0.1, 19.6, "white", skip="B", top="roof")
    m.box(13.8, 25.3, 15.0, 22.8, 19.5, 19.68, "sage", skip="B", top="roof")
    m.box(17.7, 21.3, 22.0, 26.8, zt - 0.1, 16.95, "white", skip="B", top="roof")


def court(m):
    u0, u1, v0, v1 = COURT
    rows = [(1.3, 2.9)] + ROWS
    for i, (p, q) in enumerate((((u0, v1), (u1, v1)), ((u1, v0), (u0, v0)), ((u0, v0), (u0, v1)), ((u1, v1), (u1, v0)))):
        wf = WF(p, q)
        banded_wall(m, wf, LOW, ROOF - 0.05, rows, 50 + i, span=(1.0, wf.L - 1.0))
        if not m.lod:
            for z in (3.85, 7.7, 11.55, 15.2):
                eyebrow(m, wf, 0.5, wf.L - 0.5, 0.5, z)
        door(m, wf, wf.L * 0.3, FL - 0.1)
    # one-storey house in the court and the covered walk beside it (2026 city aerial)
    m.prism([(-8.1, 7.9), (1.2, 7.9), (1.8, v1), (-8.6, v1)], LOW, 3.85, "white", skip=(2,))
    m.prism([(-8.3, 7.7), (1.4, 7.7), (2.0, v1), (-8.8, v1)], 3.85, 4.05, "sage", top="roof", bottom="white", skip=(2,))
    m.box(u0, -8.7, 13.0, v1, 3.7, 3.9, "sage", skip="WEN", top="roof", bottom="white")
    for u in np.arange(u0 + 2.4, -9.0, 2.7):
        m.box(u - .08, u + .08, 13.15, 13.31, LOW, 3.72, "sage", skip="TB")
    f = WF((-8.1, 7.9), (1.2, 7.9))
    door(m, f, 6.0, FL - 0.1)
    if not m.lod:
        band(m, f.shifted(0.02) if hasattr(f, "shifted") else f, 0.8, 4.6, 1.2, 2.9, np.random.default_rng(3))


def roof(m):
    u0, u1, v0, v1 = COURT
    z = ROOF
    # rectangles meet edge to edge: two faces in one plane render black in Cycles
    for r in ((NW, NE, v1, NP + .1), (NE, u1, v1, 30.99), (u1, 24.41, EV1, 30.99), (24.41, 27.11, EV1, 25.81), (NW, u0, v0, v1), (u1, EU - .05, EV0, EV1),
              (-28.9, u1, EV0, v0), (-32.35, u1, -26.89, EV0), (u1, 32.18, -26.89, EV0)):
        m.poly([(r[0], r[2], z), (r[1], r[2], z), (r[1], r[3], z), (r[0], r[3], z)], "roof", (0, 0, 1))
    for wf in (WF((NE, NP), (NW, NP)), WF((NW, NP), (NW, GV0))):         # low upstand above the slab edges
        quad(m, wf, 0, wf.L, 15.4, z, "white", 0.0)
    quad(m, WF((SU0, SP), (SU1, SP)), 0, SU1 - SU0, 15.0, z, "white")
    # solar arrays, panel by panel: (west end, north edge, rows of (first panel, how many))
    pu, pv = 2.06, 1.31
    for a0, b0, rows in ((-23.8, 29.7, [(0, 8), (0, 8), (0, 7), (0, 7), (0, 6)]),
                         (-6.8, 29.7, [(0, 10), (0, 9)] + [(0, 10)] * 4 + [(-1, 6), (6, 4), (-1, 6), (6, 4), (-1, 11)]),
                         (-16.5, -10.9, [(0, 8)] * 4 + [(0, 7)] * 7), (0.6, -10.9, [(0, 11)] * 6 + [(6, 5)] * 3)):
        k, split = 0, False
        for i, n in rows:
            y1 = b0 - pv * k
            a, b = a0 + pu * i, a0 + pu * (i + n)
            if m.lod:
                m.poly([(a, y1 - pv, z + .3), (b, y1 - pv, z + .3), (b, y1, z + .3), (a, y1, z + .3)], "glass", (0, 0, 1), uv=pane_uv(2))
            else:
                m.box(a, b, y1 - pv + .06, y1 - .06, z - .02, z + .25, "frame", skip="B")
                for j in range(n):
                    c = a + pu * j
                    m.poly([(c + .05, y1 - pv + .1, z + .262), (c + pu - .05, y1 - pv + .1, z + .262), (c + pu - .05, y1 - .12, z + .262), (c + .05, y1 - .12, z + .262)], "glass", (0, 0, 1), uv=pane_uv(2))
            split = i == -1 and n == 6                    # the row goes on after a gap
            k += 0 if split else 1
    if not m.lod:
        for a, b, q in ((-21.2, 20.6, .6), (-15.4, 19.3, .7), (-10.8, 18.9, .7), (29.0, -17.0, 1.1), (26.6, -14.4, .6), (26.5, -22.4, .6), (30.9, 17.9, .8), (-25.0, 29.6, .6)):
            m.box(a - q, a + q, b - q * .7, b + q * .7, z - .02, z + .55 + q * .4, "frame", skip="B")


# ----------------------------------------------------------------------------------------------- the ground around
def site(m, st):
    rng = np.random.default_rng(12)
    v_edge, walk0, w_edge, cv, r_top, r_low = 32.6, 26.2, -31.1, 31.2, 9.2, 19.4      # from the 2026 city aerial
    # colonnade and corner walk
    ring = [(w_edge, walk0), (-19.5, walk0), (-19.5, 28.2), (NE, 28.2), (NE, v_edge), (r_top, v_edge), (r_top, 34.2), (7.8, 34.2), (7.8, v_edge), (-27.2, v_edge), (-27.2, cv), (w_edge, cv)]
    for q in ((w_edge, -19.5, walk0, 28.2), (w_edge, NE, 28.2, cv), (-27.2, NE, cv, v_edge), (7.8, r_top, v_edge, 34.2)):
        m.poly([(q[0], q[2], FL), (q[1], q[2], FL), (q[1], q[3], FL), (q[0], q[3], FL)], "step", (0, 0, 1))
    for i in (0, 4, 6, 7, 8, 9, 10, 11):
        wf = WF(ring[i], ring[(i + 1) % 12])
        quad(m, wf, 0, wf.L, LOW, FL, "step")
    st.floor("colonnade", ring, FL)

    def flight(name, p, q, n, z1, tread=0.36):
        wf = WF(p, q)
        h = (FL - z1) / n
        for i in range(1, n):
            m.wbox(wf, 0, wf.L, tread * (i - 1), tread * i, LOW, FL - h * i, "step", skip="KB")
        run = tread * (n - 1)
        a, b, c, d = wf.P(0, 0), wf.P(wf.L, 0), wf.P(wf.L, 0, run), wf.P(0, 0, run)
        st.floor(name, [a[:2], b[:2], c[:2], d[:2]], slope=(a[:2], FL, d[:2], z1), riser=round(h, 3))
        for s in (0.1, wf.L - 0.1):
            kit.railing(m, wf.P(s, 0, -0.35)[:2], wf.P(s, 0, run + 0.3)[:2], FL, "rail", h=0.9, rails=(0.92,), picket=0, post=9, t=0.05, z1=z1)
            st.wall(wf.P(s, 0, -0.35)[:2], wf.P(s, 0, run + 0.3)[:2], z1 - 0.1, FL + 0.9)

    flight("corner steps", (w_edge, cv - 0.1), (w_edge, walk0 + 0.1), 3, -0.32)
    flight("paseo steps", (-21.2, v_edge), (-24.4, v_edge), 3, -0.36)
    # narrow slope from the corner toward the lawn, railing on its open side
    m.poly([(-28.6, cv, FL), (-27.2, cv, FL), (-27.2, 33.9, -.32), (-28.6, 33.9, -.32)], "step", (0, 0, 1))
    m.poly([(-28.6, cv, LOW), (-28.6, 33.9, LOW), (-28.6, 33.9, -.32), (-28.6, cv, FL)], "step", (-1, 0, 0))
    st.floor("corner slope", (-28.6, -27.2, cv, 33.9), slope=((0, cv), FL, (0, 33.9), -0.32))
    kit.railing(m, (-28.5, cv), (-28.5, 33.8), FL, "rail", picket=0, rails=(1.0, 0.55), z1=-0.32)
    kit.railing(m, (w_edge + .1, cv - .1), (-28.6, cv - .1), FL, "rail", picket=0, rails=(1.0, 0.55))
    st.wall((w_edge + .1, cv - .1), (-28.6, cv - .1), FL - .3, FL + 1.0)
    st.wall((-28.5, cv), (-28.5, 33.8), -.6, FL + 1.0)
    # planters along the lawn: a square one at the corner, two with a curved front
    bed(m, -27.2, -24.5, v_edge + 0.02, 34.2, 0.2, 0.1, rng, plants=6, h=0.55)
    st.block((-27.2, -24.5, v_edge + 0.02, 34.2), LOW, 0.2)
    for a, b in ((-20.9, -6.6), (-6.6, 7.7)):
        n = 4 if m.lod else 12
        us = [b + (a - b) * i / n for i in range(n + 1)]
        front = lambda u, d=0.0: v_edge + 0.35 + (1.1 * math.sin(math.pi * (u - a) / (b - a))) - d      # noqa: E731,B023
        outer = [(a, v_edge + .02), (b, v_edge + .02)] + [(u, front(u)) for u in us]
        m.prism(outer, LOW, 0.2, "step", skip=(0,))
        for u, w in zip(us, us[1:]):                      # rim and soil
            m.poly([(w, front(w, .22), .2), (u, front(u, .22), .2), (u, front(u), .2), (w, front(w), .2)], "step", (0, 0, 1))
            m.poly([(w, v_edge + .02, .12), (u, v_edge + .02, .12), (u, front(u, .22), .12), (w, front(w, .22), .12)], "soil", (0, 0, 1))
        for _ in range(26):
            u = rng.uniform(a + .8, b - .8)
            clump(m, u, rng.uniform(v_edge + .15, front(u, .4)), 0.1, 0.55 * rng.uniform(.7, 1.2), 15, rng)
        st.block(outer, LOW, 0.2)
    # ramp in front of the east half of the colonnade, low end toward 7th Street
    z1 = -0.6
    m.poly([(r_top, v_edge, FL), (r_top, 34.2, FL), (r_low, 34.2, z1), (r_low, v_edge, z1)], "step", (0, 0, 1))
    for v, n in ((v_edge + .001, -1), (34.2, 1)):
        m.poly([(r_top, v, LOW), (r_low, v, LOW), (r_low, v, z1), (r_top, v, FL)], "step", (0, n, 0))
        w = v + (0.1 if n < 0 else -0.1)
        kit.railing(m, (r_top + .1, w), (r_low, w), FL, "rail", picket=0, rails=(1.0, 0.55), z1=z1)
        st.wall((r_top + .1, w), (r_low, w), z1 - .3, FL + 1.0)
    kit.railing(m, (7.85, 34.1), (r_top + .1, 34.1), FL, "rail", picket=0, rails=(1.0, 0.55))
    st.wall((7.85, 34.1), (r_top + .1, 34.1), FL - .3, FL + 1.0)
    st.floor("ramp", (r_top, r_low, v_edge, 34.2), slope=((r_top, 33), FL, (r_low, 33), z1))
    st.floor("east landing", (27.11, 30.2, EV1 + 0.02, 25.0), FL)
    # planting under the galleries
    p0, p1 = 6.2, 11.9                                  # path from the walk to the door under the galleries
    for a, b, k in ((p1, 25.4, 58), (GV0 + 0.9, p0, 58)):
        bed(m, -31.2, NW - 0.3, a, b, 0.25, 0.15, rng, plants=k, h=1.15)
        st.block((-31.2, NW - 0.3, a, b), LOW, 0.25)
    m.poly([(NW - .3, GV0, FL), (-23.5, GV0, FL), (-23.5, 17.5, FL), (NW - .3, 17.5, FL)], "step", (0, 0, 1))
    m.poly([(-31.2, p0, FL), (NW - .3, p0, FL), (NW - .3, p1, FL), (-31.2, p1, FL)], "step", (0, 0, 1))
    m.poly([(-33.4, p0, -.12), (-31.2, p0, FL), (-31.2, p1, FL), (-33.4, p1, -.12)], "step", (0, 0, 1))
    for v, n in ((p0, -1), (p1, 1)):                    # sides of the path
        m.poly([(-33.4, v, LOW), (-31.2, v, LOW), (-31.2, v, FL), (-33.4, v, -.12)], "step", (0, n, 0))
    m.poly([(-33.4, p0, LOW), (-33.4, p1, LOW), (-33.4, p1, -.12), (-33.4, p0, -.12)], "step", (-1, 0, 0))
    st.floor("gallery walk", (NW - 0.3, -23.5, GV0, 17.5), FL)
    st.floor("gallery path", (-31.2, NW - 0.3, p0, p1), FL)
    st.floor("gallery path, slope", (-33.4, -31.2, p0, p1), slope=((-31.2, 0), FL, (-33.4, 0), -0.12))
    # ground
    st.ground("under the walks", (w_edge + 0.4, NE - 0.4, 14.6, v_edge - 0.4), -0.45)
    st.ground("under the gallery walk", (-31.0, -23.6, GV0, 25.8), -0.3)
    st.ground("in front of the planters", (-31.5, 27.5, v_edge - 0.4, 36.2), slope=((-24, 0), -0.34, (18, 0), -0.6))
    st.ground("foot of the corner steps", (w_edge - 3.0, w_edge + 0.4, 25.8, 36.2), -0.32)
    st.ground("gallery path", (-36.0, -31.0, p0 - 1.0, p1 + 1.0), -0.16)
    st.ground("east landing", (27.2, 31.6, EV1 + 0.1, 25.8), -0.15)
    st.ground("ramp", (NE - 0.4, 27.6, 31.0, 34.6), -0.6)


def model(lod, st):
    m = geo.Mesh("sweeney_hall" + ("_lod1" if lod else ""), lod=lod)
    for part in (north, gallery, street, garage_side, west_wing, north_east, court, roof):
        part(m)
    site(m, st)
    return m


def views(fr):
    g = fr.grid_to_game

    def v(eu, ev, h, tu, tv, th, lens, az=225, el=40):
        return (*g(eu, ev), h, *g(tu, tv), th, lens, az, el)
    return {
        "photo_NW_lawn": v(-62, 71, 1.3, -21, 22, 6.2, 34, 250, 45),
        "photo_7th_St": v(55, -45, 1.1, 24, -13, 6.5, 27, 200, 35),
        "corner_entrance_eye": v(-41, 39, 1.3, -22, 24, 3.6, 24, 280, 45),
        "gallery_eye": v(-42, -6, 1.3, -27, 14, 6.5, 22, 270, 45),
        "colonnade_eye": v(-14, 45, 1.2, -16, 28, 3.0, 24, 300, 50),
        "north_east": v(48, 46, 1.1, 20, 22, 8, 24, 60, 40),
        "garage_gap": v(40, -32, 1.4, 0, -26, 7, 20, 150, 60),
        "south_west": v(-60, -24, 1.4, -24, -10, 6.5, 24, 250, 45),
        "above": v(-70, 80, 75, 0, 0, 5, 36, 250, 50),
        "plan": v(-1, 4.5, 150, -1, 5, 0, 38, 225, 45),
    }


def main():
    args = paths.script_args()
    scene.reset()
    entry = footprint.manifest_entry(BID)
    fr = kit.frame_of(entry)
    sp = specs()
    objs, budgets = {}, {}
    for lod in (0, 1):
        st = kit.Structure(BID, fr, BASE)
        m = model(lod, st)
        if lod:
            kit.merge_far(m, sp)
        lib, size = kit.library("sweeney", sp, os.path.join(HERE, "textures"), far=lod == 1)
        size.pop("glass", None)
        file = "sweeney_hall" + ("_lod1" if lod else "")
        m.to_object(fr, lib, scene.collection(file), tex_scale=size)
        objs[lod] = m.objects
        budgets[file] = kit.export("sweeney_hall/build.py", file, m.objects)
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod == 1
    scene.save_blend(paths.landmark("sweeney_hall", "sweeney_hall.blend"))

    u0, u1, v0, v1 = COURT
    solid = [(-23.6, NE, v1, 28.2), (-23.6, -19.5, 28.2, 29.6), (NW, u0, 17.5, 26.0), (-23.5, u0, v0, 17.5), (-32.35, 32.18, -24.5, v0), (-32.35, SU0, -26.89, -24.5), (SU1, 32.18, -26.89, -24.5),
             (-33.6, -28.9, -21.8, GV0 - 0.8), (u1, EP, EV0, EV1), (NE - .1, 27.11, v1, 25.81), (NE - .1, 24.41, 25.81, 30.99), (NE - .3, NE, 28.2, NV), (-8.1, 1.2, 7.9, v1),
             (SU0 - .05, SU0 + .2, SV, -24.5), (SU1 - .2, SU1 + .05, SV, -24.5), (31.9, EU + .1, EV0 - .1, EV0 + .1), (31.9, EU, EV1 - .2, EV1), (-28.9, -23.5, EV0, GV0)]
    solid += [(u - .3, u + .3, NP - .35, NP + .25) for u in np.linspace(NW + 0.32, NE - 6.0, 6)]
    solid += [(NW - .05, NW + .35, v - .2, v + .2) for v in np.arange(15.0, GV0 + 0.5, -4.65)]
    solid += [(u - .25, u + .25, SP - .1, SP + .4) for u in np.arange(SU0 + 6.5, SU1 - 2, 6.5)]
    solid += [(28.81, 29.11, EV1 + s - .15, EV1 + s + .15) for s in (0.9, 5.9)]
    solid = [tuple(float(c) for c in r) for r in solid]
    for r in solid:
        st.block(r, LOW, 3.85)
    st.block([tuple(fr.game_to_grid(*p)) for p in entry["footprint"][0]["outer"]], 3.85, ROOF)
    rings = [kit.game(fr, [(r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3])]) for r in solid]
    kit.write_json(HERE, "override.json", {BID: kit.override(BASE, "sweeney_hall", rings)})
    with open(os.path.join(HERE, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(st.d, separators=(",", ":")).replace('"walls"', '\n"walls"').replace('"blocks"', '\n"blocks"').replace('"terrain"', '\n"terrain"') + "\n")
    kit.write_json(HERE, "budgets.json", budgets)
    doors = {"corner entrance": (-23.6, 28.55), "colonnade": (NE - 0.3 - 12.0, 28.2), "north-east": (27.11, EV1 + 3.4), "gallery walk 1": (-23.5, 8.5), "gallery walk 2": (-23.5, -2.5),
             "garage side 1": (SU0 + 14.2, -24.5), "garage side 2": (SU0 + 38.2, -24.5), "annex": (-33.6, GV0 - 4.8)}
    print("[doors]", {k: [round(c, 1) for c in fr.grid_to_game(*p)] for k, p in doors.items()})
    if "--no-preview" in args:
        return
    far = "--lod1" in args
    for lod, oo in objs.items():
        for o in oo:
            o.hide_render = lod != (1 if far else 0)
    vv = views(fr)
    pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(vv)
    kit.shoot("sweeney_hall", entry["anchor"][0], entry["anchor"][2], BASE, {k: v for k, v in vv.items() if any(k.startswith(p) for p in pick)},
              {BID}, tag="_far" if far else "", samples=14, patches=st.d["terrain"])


if __name__ == "__main__":
    main()
