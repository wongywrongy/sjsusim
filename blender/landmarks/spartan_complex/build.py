"""Spartan Complex (r7974256): the 2014 glass wing and curved entrance pavilion in front of the old gyms with their clay roofs.

    node tools/blender.mjs blender/landmarks/spartan_complex/build.py [-- --lod1 | --views a,b | --no-preview]

Writes spartan_complex.blend, override.json, structure.json, budgets.json, public/models/landmarks/spartan_complex{,_lod1}.glb.
Grid frame: u = toward 10th Street (59 deg), v = toward the student union (329 deg), z above baseY 0.29.
Measured (outline, lidar, 2026 aerial): every wall line, roof height, ridge, solar field, skylight, the south stairs.
From photos: glass wing, pavilion, slab with the letters, stair box, porch on the north side.
Guessed: windows and doors of the west block, north and west walls of the big gym, courtyard walls, east side.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from kit import barge, block, curtain, doors, facade, flat, pane, quad, rect, ridge, spread, tiles  # noqa: E402
from lib import geo, texgen as T  # noqa: E402
from lib.geo import WF, Op  # noqa: E402
import flat_tiles  # noqa: E402

flat_tiles.install(geo.Mesh)

NAME, BID, BASE = "spartan_complex", "r7974256", 0.29
LOW = -1.2
CLAY = ("#7f5644", "#865d4b", "#774e3d", "#724b3e", "#8c6552", "#7c5546")
WHITE = "white"


def specs():
    tile = dict(colors=CLAY, weather=0.18)
    return {
        "white": dict(tex=T.stucco(1024, 4.0, "#dad4c8", 11, dash=0.0, grain=0.5, mottle=0.03, relief=0.0015), rough=0.92, normal=0.6),
        "pink": dict(tex=T.stucco(1024, 4.0, "#c9b6a6", 12, dash=0.35, grain=0.8, mottle=0.05, relief=0.003), rough=0.94, normal=0.8, far="white"),
        "terra": dict(tex=T.tiles(1024, 4, 6, (1.392, 0.592), 0.008, colors=("#865149", "#7f4c45", "#8b574d", "#824f48"), grout="#a89689", seed=5, relief=0.004, tone=0.03),
                      rough=0.8, normal=0.7),
        "frame": dict(color="#d3d4cf", rough=0.45, metal=0.15, far="white"),
        "glass": dict(tex=kit.glass_atlas(panel="#1f3a33", tint="#1a2625"), rough=0.08, metal=0.35),
        "tile": dict(tex=T.barrel_tile(512, profile=1.0, **tile), rough=0.88, far="tile_flat"),
        "tile_flat": dict(tex=T.barrel_tile(512, profile=1.0, **tile), rough=0.88),
        "brick": dict(tex=T.brick(512, 8, 24, colors=("#7d4437", "#8a4d3e", "#74402f", "#92584a"), seed=8), rough=0.9, normal=0.8, far="terra"),
        "wood": dict(tex=T.wood(512, (1.2, 1.2), 8, "#5c3b2b", 6), rough=0.7, far="terra"),
        "step": dict(tex=T.concrete(1024, 3.0, "#aba79c", 9, mottle=0.08, pits=0.4, joints=(1.5, 1.5)), rough=0.9, normal=0.8, far="white"),
        "roof": dict(tex=T.concrete(512, 6.0, "#d9d8d2", 14, mottle=0.08, pits=0.0), rough=0.9, far="white"),
        "dark": dict(color="#2b3036", rough=0.35, metal=0.3, far="terra"),
        "gold": dict(tex=T.concrete(512, 1.2, "#a8977a", 31, mottle=0.22, pits=1.0, relief=0.006), rough=0.95, normal=1.6, far="terra"),
    }


def wf_s(u0, u1, v):
    return WF((u0, v), (u1, v))


def wf_n(u0, u1, v):
    return WF((u1, v), (u0, v))


def wf_e(u, v0, v1):
    return WF((u, v0), (u, v1))


def wf_w(u, v0, v1):
    return WF((u, v1), (u, v0))


# ------------------------------------------------------------------------------------------- west: 1963 blocks and glass wing
def west(m):
    rng = np.random.default_rng(4)
    block(m, -89.5, -86.5, -10.9, 1.0, 6.7, 6.82, WHITE, LOW, skip="E")
    w2 = lambda L: [(1.0, 2.6, spread(L, 4.4, 1.7, rng)), (5.0, 6.7, spread(L, 4.4, 1.7, rng))]  # noqa: E731
    block(m, -86.5, -69.0, -8.3, 5.8, 8.55, 8.74, WHITE, LOW, skip="SE", rows={"N": w2(17.5), "W": [(1.0, 2.6, [(2.4, 1.7, 0)]), (5.0, 6.7, [(2.4, 1.7, 5)])]})
    # south-west block: three tall mullioned bays under a thin canopy
    big = [(s, 4.7, v) for s, v in ((3.2, 0), (9.0, 1), (14.8, 0))]
    block(m, -86.5, -68.5, -23.85, -8.3, 10.6, 10.74, WHITE, LOW,
          rows={"S": [(0.75, 3.35, big, dict(bars=(3, 1), d=0.3)), (4.2, 8.2, big, dict(bars=(3, 2), d=0.3))],
                "W": [(1.0, 2.6, [(3.5, 1.7, 0), (8.0, 1.7, 7)]), (5.0, 6.7, [(3.5, 1.7, 0), (8.0, 1.7, 5)])]})
    m.box(-86.2, -68.9, -25.1, -23.85, 8.42, 8.75, "frame", skip="N")
    # white link block with the side entrance
    block(m, -69.0, -62.8, -23.87, -13.0, 8.62, 8.75, WHITE, LOW, skip="SN")
    s = wf_s(-69.0, -62.8, -23.87)
    m.wall(s, LOW, 8.75, WHITE, [Op(3.1, 2.5, 0.12, 2.95, fill="none", depth=1.4)])
    if not m.lod:
        r = s.shifted(-1.4)
        doors(m, r, 3.1, 1.9, 0.12, 2.15, 2, transom=0.55, v=0)
        quad(m, r, 1.8, 4.4, 0.12, 2.95, "dark", -0.02)
        flat(m, rect(-69.0 + 1.85, -69.0 + 4.35, -23.87, -22.4), 0.12, "step")
    block(m, -69.0, -59.5, -13.0, 4.4, 12.1, 12.24, WHITE, 8.0, skip="")
    quad(m, wf_n(-69.0, -59.5, 4.4), 0, 9.5, LOW, 8.0, WHITE)
    wing(m)
    block(m, -59.9, -10.8, -13.5, 27.0, 9.67, 10.3, WHITE, LOW, skip="N")
    gym_north(m, rng)
    block(m, -36.2, -34.4, 27.0, 28.5, 9.4, 9.5, WHITE, LOW, skip="S")


def gym_north(m, rng):
    n = wf_n(-59.9, -10.8, 27.0)
    L = n.L
    wins = [(s, 1.6, v) for s, v, k in spreadv(L, 9, rng) if k not in (4,)]
    facade(m, n, LOW, 10.3, WHITE, [(7.2, 8.4, [(s, w, v) for s, w, v in wins if abs(s - 24.6) > 2.0])])
    for i in range(10):
        s = min(max(L * i / 9, 0.45), L - 0.45)
        m.wbox(n, s - 0.45, s + 0.45, 0.0, 0.25, LOW, 9.9, WHITE, skip="KB")
    w = wf_w(-59.9, 5.8, 27.0)
    for i in range(1, 5):
        m.wbox(w, 21.2 * i / 5 - 0.45, 21.2 * i / 5 + 0.45, 0.0, 0.25, LOW, 9.9, WHITE, skip="KB")
    for s in (8.2, 41.0):                                        # emergency doors
        doors(m, n, s, 1.8, 0.1, 2.15, 2, mat="wood", solid=True)
        if not m.lod:
            m.wbox(n, s - 1.3, s + 1.3, 0.0, 1.4, -0.4, 0.08, "step", skip="KB")


def spreadv(L, n, rng):
    return [(L * (i + 0.5) / n, int(rng.choice((0, 7, 5))), i) for i in range(n)]


def wing(m):
    """Two glass floors, dark green bands, a white metal fascia, round columns behind the upper glass line."""
    u0, u1 = -62.8, -13.84
    rng = np.random.default_rng(21)
    lo, hi = wf_s(u0, u1, -21.9), wf_s(u0, u1, -21.2)
    L = lo.L
    mains = 16
    n = mains if m.lod else mains * 4
    cols = [L * i / n for i in range(n + 1)]
    thin = () if m.lod else tuple(i for i in range(n + 1) if i % 4)
    k = 1 if m.lod else 4
    room = [int(rng.choice((0, 1, 1, 0, 5))) for _ in range(mains * 2)]

    def low(i, j):
        return 3 if j in (0, 2) else room[i // k]

    def high(i, j):
        return 3 if j else room[mains + i // k]

    m.wbox(lo, 0, L, -0.6, 0.12, LOW, 0.12, "step", skip="KB")
    curtain(m, lo, cols, (0.12, 0.8, 2.75, 4.2), low, thin=thin)
    curtain(m, hi, cols, (4.2, 6.55, 7.75), high, thin=thin)
    m.poly([lo.P(0, 4.2, 0.09), lo.P(L, 4.2, 0.09), hi.P(L, 4.2), hi.P(0, 4.2)], "frame", (0, 0, 1))
    if not m.lod:
        for i in range(9):
            s = min(max(L * i / 8, 0.4), L - 0.6)
            c = lo.P(s, 0, -0.25)
            m.cyl((c[0], c[1], 4.2), (c[0], c[1], 7.75), 0.24, "wood", n=10)
    m.box(u0, u1, -22.45, -21.0, 7.75, 9.05, "frame", skip="E")
    flat(m, rect(u0, u1, -21.0, -13.5), 8.6, "roof")
    quad(m, wf_n(u0, u1, -21.0), 0, L, 8.6, 9.05, "frame")
    quad(m, wf_w(u0, -21.9, -13.5), 0, 8.4, LOW, 8.75, WHITE)
    # the white blade wall beside the pavilion leans out toward the walk
    m.poly([(-14.0, -21.0, LOW), (-14.0, -22.1, LOW), (-14.0, -23.3, 8.6), (-14.0, -21.0, 8.6)], WHITE, (-1, 0, 0))
    m.poly([(-13.5, -21.0, LOW), (-13.5, -22.1, LOW), (-13.5, -23.3, 8.6), (-13.5, -21.0, 8.6)], WHITE, (1, 0, 0))
    m.poly([(-14.0, -22.1, LOW), (-13.5, -22.1, LOW), (-13.5, -23.3, 8.6), (-14.0, -23.3, 8.6)], WHITE, (0, -1, 0))
    # low stone planters along the wing
    if not m.lod:
        for a, b, c, d in ((-62.0, -21.3, -25.4, -25.1), (-21.3, -21.0, -29.4, -25.1), (-21.3, -14.0, -29.4, -29.1), (-14.3, -14.0, -29.1, -24.6)):
            m.box(a, b, c, d, -0.6, 0.62, "step", skip="B")


# ------------------------------------------------------------------------------------------------------- entrance pavilion
R0, R1, RV0, RV1 = -13.84, -0.7, -28.6, -19.5


def zroof(u):
    return 10.3 if u <= -9.0 else 10.3 - 1.6 * ((u + 9.0) / 8.3) ** 2


def pavilion(m):
    us = [R0, -9.0] + [-9.0 + 8.3 * i / (3 if m.lod else 10) for i in range(1, (3 if m.lod else 10) + 1)]
    t = 0.62
    for a, b in zip(us, us[1:]):
        za, zb = zroof(a), zroof(b)
        back = RV1 if a < -8.5 else -22.7
        m.poly([(a, RV0, za), (b, RV0, zb), (b, back, zb), (a, back, za)], "roof", (0, 0, 1))
        m.poly([(a, RV0, za - t), (b, RV0, zb - t), (b, back, zb - t), (a, back, za - t)], WHITE, (0, 0, -1))
        m.poly([(a, RV0, za - t), (b, RV0, zb - t), (b, RV0, zb), (a, RV0, za)], "frame", (0, -1, 0))
        m.poly([(a, back, za - t), (b, back, zb - t), (b, back, zb), (a, back, za)], "frame", (0, 1, 0))
        if not m.lod:
            v = RV0 + 0.3
            while v < back:
                m.poly([(a, v, za), (b, v, zb), (b, v, zb + 0.06), (a, v, za + 0.06)], "roof", (0, -1, 0))
                m.poly([(a, v + 0.05, za), (b, v + 0.05, zb), (b, v + 0.05, zb + 0.06), (a, v + 0.05, za + 0.06)], "roof", (0, 1, 0))
                m.poly([(a, v, za + 0.06), (b, v, zb + 0.06), (b, v + 0.05, zb + 0.06), (a, v + 0.05, za + 0.06)], "roof", (0, 0, 1))
                v += 0.46
    quad(m, wf_w(R0, RV0, RV1), 0, RV1 - RV0, zroof(R0) - t, zroof(R0), "frame")
    quad(m, wf_e(R1, RV0, -22.7), 0, 5.9, zroof(R1) - t, zroof(R1), "frame")

    f, w = wf_s(-12.6, -2.85, -27.23), wf_w(-12.6, -27.23, -21.0)
    under = lambda u: zroof(u) - t  # noqa: E731
    # lower floor: glass corner, then terracotta with the doors
    glasslow = lambda i, j: (1, 2, 0)[(i + j) % 3] if j else 7  # noqa: E731
    curtain(m, f, (0.0, 1.65), (0.12, 1.0, 2.9, 3.85), glasslow)
    curtain(m, w, [6.23 * i / 4 for i in range(5)], (0.12, 1.0, 2.9, 3.85), glasslow)
    for wf, a, b in ((f, 0.0, 1.65), (w, 0.0, 6.23)):
        m.wbox(wf, a, b, -0.3, 0.1, LOW, 0.12, "step", skip="KB")
    dc = 6.6                                                     # doors at u -6.0
    m.wall(f, LOW, 3.85, "terra", [Op(dc, 4.4, 0.1, 2.95, fill="none", depth=0.55)], s0=1.65)
    r = f.shifted(-0.55)
    doors(m, r, dc, 4.24, 0.1, 2.15, 4, transom=0.6, v=1)
    if not m.lod:
        flat(m, rect(-12.6 + dc - 2.2, -12.6 + dc + 2.2, -27.23, -26.6), 0.1, "step")
        m.wbox(f, 1.65, 9.75, 0.0, 0.05, 3.80, 3.98, "frame", skip="KLR")
    # upper floor: glass follows the arched roof
    n = 7 if not m.lod else 4
    ss = [9.75 * i / n for i in range(n + 1)]
    zs = (3.98, 5.45, 6.92, 8.4)
    shade = (0, 1, 0, 2, 0, 1, 0)
    for i, (a, b) in enumerate(zip(ss, ss[1:])):
        ta, tb = under(-12.6 + a), under(-12.6 + b)
        for j in range(4):
            z0, z1a, z1b = zs[j], zs[j + 1] if j < 3 else ta, zs[j + 1] if j < 3 else tb
            z1a, z1b = min(z1a, ta), min(z1b, tb)
            if z1b <= z0 + 0.02:
                continue
            uv = kit.pane_uv(4 if j == 3 else (shade[i] if j else (1 if i % 2 else 0)))
            m.poly([f.P(a, z0), f.P(b, z0), f.P(b, z1b), f.P(a, z1a)], "glass", f.n3(), uv=uv)
    curtain(m, w, [6.23 * i / 4 for i in range(5)], zs + (9.68,), lambda i, j: 4 if j == 3 else (0, 1, 2, 0)[(i + j) % 4])
    if not m.lod:
        for i, s in enumerate(ss):
            m.wbox(f, max(0, s - 0.04), min(9.75, s + 0.04), 0.0, 0.1, 3.98, under(-12.6 + s) + 0.02, "frame", skip="KTB")
        for z in zs[1:]:
            m.wbox(f, 0, 9.75 if z < 8 else 9.75, 0.0, 0.09, z - 0.04, z + 0.04, "frame", skip="K")
        m.wbox(w, 0, 6.23, 0.0, 0.05, 3.80, 3.98, "frame", skip="K")
    # terracotta slab with the name
    m.box(-2.85, 2.4, -27.6, -26.5, LOW, 10.6, "terra", skip="B", top="terra")
    sl = wf_s(-2.85, 2.4, -27.6)
    for z, h in ((4.82, 0.26), (0.78, 0.28)):
        m.wbox(sl, 0.0, sl.L, 0.0, 0.05, z, z + h, "gold", skip="K")
    kit.letters(m, "SPARTAN COMPLEX", sl, 2.45, 5.68, 0.6, "frame", depth=0.06, width=4.1)
    # glass stair box
    g, e = wf_s(2.4, 3.84, -27.3), wf_e(3.84, -27.3, -22.7)
    zz = (0.3, 2.6, 3.9, 6.2, 7.3)
    curtain(m, g, (0.0, 1.44), zz, lambda i, j: 4 if j == 3 else (0 if j != 1 else 7))
    curtain(m, e, (0.0, 1.53, 3.06, 4.6), zz, lambda i, j: 4 if j == 3 else (1, 0, 0)[i] if j != 1 else 7)
    for wf in (g, e):
        m.wbox(wf, 0, wf.L, -0.3, 0.08, LOW, 0.3, "step", skip="KB")
        m.wbox(wf, -0.06, wf.L + 0.06, -0.3, 0.12, 7.25, 7.42, "frame", skip="B")
    flat(m, rect(-0.7, 3.84, -26.5, -22.7), 7.25, "roof")
    quad(m, wf_e(-0.7, -26.5, -22.7), 0, 3.8, 7.25, 8.4, WHITE)
    quad(m, wf_n(-0.7, 2.4, -26.5), 0, 3.1, 7.25, 10.6, "terra", 0.0)
    # long low terracotta wall in front of the doors, grey stone at its end
    m.box(-12.9, 1.7, -30.6, -29.95, -0.6, 0.56, "terra", skip="BE")
    m.box(1.7, 2.7, -30.68, -29.87, -0.6, 0.64, "step", skip="B")


# ----------------------------------------------------------------------------------------------------- flat roofs in the middle
def middle(m):
    rng = np.random.default_rng(8)
    block(m, -8.0, 23.5, -22.7, -3.3, 12.26, 12.6, WHITE, LOW)
    s = wf_s(3.84, 23.5, -22.7)
    for c in (0.6, 5.1, 9.8, 14.5, 19.2):
        m.wbox(s, c - 0.45, c + 0.45, 0.0, 0.28, LOW, 12.2, WHITE, skip="KB")
    e = wf_e(23.5, -22.7, -3.3)
    for c in (0.45, 6.6, 12.8, 18.9):
        m.wbox(e, c - 0.45, c + 0.45, 0.0, 0.28, 3.9, 12.2, WHITE, skip="KB")
    flat(m, rect(-10.8, -8.0, -21.0, -1.0), 8.6, "roof")
    flat(m, rect(-8.0, -0.3, -3.3, -1.0), 8.6, "roof")
    block(m, -10.8, -0.3, -1.0, 22.0, 10.4, 10.52, WHITE, LOW, skip="N")
    n = wf_n(-10.8, -0.3, 22.0)
    facade(m, n, LOW, 10.52, WHITE, [(1.1, 2.7, spread(10.5, 3.5, 1.5, rng)), (5.6, 7.2, spread(10.5, 3.5, 1.5, rng))])
    block(m, -0.3, 23.5, -3.3, 12.5, 10.4, 10.55, WHITE, 3.8)
    # low north part with a door
    block(m, -0.3, 26.0, 12.5, 22.0, 3.85, 3.95, WHITE, LOW, skip="SN")
    nl = wf_n(-0.3, 26.0, 22.0)
    facade(m, nl, LOW, 3.95, WHITE, [(1.2, 2.6, [(s, 1.5, 5) for s in (12.4, 15.0, 20.4, 23.6)])])
    doors(m, nl, 17.7, 1.8, 0.1, 2.15, 2, mat="wood", solid=True)
    block(m, 16.65, 26.0, 22.0, 26.87, 3.85, 3.95, WHITE, LOW, skip="S", rows={"N": [(1.2, 2.6, [(2.6, 1.5, 0), (6.8, 1.5, 5)])]})
    # link between the gyms with its little tiled porch
    flat(m, rect(23.5, 30.5, -18.8, 15.77), 3.9, "roof")
    ln = wf_n(23.5, 30.5, 15.77)
    facade(m, ln, LOW, 4.0, WHITE, [(1.2, 2.6, [(3.5, 1.5, 0)])])
    f = wf_s(23.5, 30.5, -20.6)
    m.wall(f, LOW, 3.9, "pink")
    doors(m, f, 2.2, 1.9, 0.12, 2.15, 2, mat="wood", solid=True)
    quad(m, f, 4.4, 6.0, 1.1, 2.6, "glass", 0.02, kit.pane_uv(5))
    tiles(m, (23.6, -22.0), (30.5, -22.0), 3.5, 0.40, 3.2, hi=[(0, 0.0), (3.2, 3.2), (6.9, 3.2)])
    m.poly([(23.6, -22.0, 3.5), (26.8, -18.8, 4.78), (23.6, -18.8, 3.9)], "tile" if not m.lod else "tile_flat", (-1, 0, 1))
    if not m.lod:
        for u in (23.8, 27.0, 30.2):
            m.box(u - 0.1, u + 0.1, -21.75, -21.55, LOW, 3.45, "wood", skip="B")
        m.box(23.6, 30.5, -21.78, -21.52, 3.22, 3.45, "wood")
        flat(m, rect(23.5, 30.5, -21.9, -20.6), 0.12, "step")
        quad(m, wf_s(23.5, 30.5, -21.9), 0, 7.0, LOW, 0.12, "step")


# ------------------------------------------------------------------------------------------------------- old gyms with clay roofs
def gable(m, u0, u1, v0, v1, ur, zr, zw, ze, mat="pink", low=LOW, over=0.35, ends="SN", lip=0.45, vent=True, side=True):
    """Gable roof along v between walls u0 and u1. zw, ze: roof height over the two long walls."""
    kw, ke = (zr - zw) / (ur - u0), (zr - ze) / (u1 - ur)
    a, b = v0 - lip, v1 + lip
    tiles(m, (u0 - over, b), (u0 - over, a), zw - kw * over, kw, ur - u0 + over)
    tiles(m, (u1 + over, a), (u1 + over, b), ze - ke * over, ke, u1 - ur + over)
    ridge(m, (ur, a, zr), (ur, (a + b) / 2, zr))
    ridge(m, (ur, b, zr), (ur, (a + b) / 2, zr))
    for c, wf, h in (("S", wf_s(u0, u1, v0), -1), ("N", wf_n(u0, u1, v1), 1)):
        if c not in ends:
            continue
        L = u1 - u0
        top = [(0, zw - 0.1), (ur - u0, zr - 0.1), (L, ze - 0.1)] if h < 0 else [(0, ze - 0.1), (u1 - ur, zr - 0.1), (L, zw - 0.1)]
        m.wall(wf, low, zr, mat, top=top)
        for p, q in (((u0 - over, zw - kw * over), (ur, zr)), ((ur, zr), (u1 + over, ze - ke * over))):
            y = v0 - lip if h < 0 else v1 + lip
            barge(m, (p[0], y, p[1] - 0.03), (q[0], y, q[1] - 0.03), side=(0, h))
        if vent and not m.lod:
            s, z = (ur - u0) if h < 0 else (u1 - ur), zr - 2.1
            pts = [(s - 0.55, z), (s + 0.55, z), (s + 0.55, z + 0.55)] + [(s + 0.55 * math.cos(x), z + 0.55 + 0.55 * math.sin(x)) for x in np.linspace(0.3, 2.84, 7)] + [(s - 0.55, z + 0.55)]
            m.poly([wf.P(x, y, 0.03) for x, y in pts], "wood", wf.n3())
    if side:
        quad(m, wf_w(u0, v0, v1), 0, v1 - v0, low, zw - 0.02, mat)
        quad(m, wf_e(u1, v0, v1), 0, v1 - v0, low, ze - 0.02, mat)


def old(m, st):
    rng = np.random.default_rng(15)
    dh = dict(bars=(0, 1), d=0.12, surround="wood", mat="pink")
    # gym 1 (1950): low white-roofed strip in front of the gable
    gable(m, 30.5, 49.6, -19.0, 13.0, 40.2, 10.76, 6.38, 6.05, ends="SN")
    ss = wf_s(30.5, 50.0, -22.85)
    narrow = [(s, 0.6, 7) for s in (1.2, 9.6, 10.9, 12.2, 13.4, 18.3)]
    facade(m, ss, LOW, 4.7, "pink", [(1.9, 3.5, narrow, dh)])
    for wf in (wf_w(30.5, -22.85, -19.0), wf_e(50.0, -22.85, -19.0)):
        quad(m, wf, 0, 3.85, LOW, 4.7, "pink")
    flat(m, rect(30.5, 50.0, -22.85, -19.0), 4.55, "roof")
    m.wbox(ss, -0.05, ss.L + 0.05, -0.24, 0.06, 4.7, 4.8, "frame", skip="B")
    doors(m, ss, 5.6, 1.9, 1.25, 2.2, 2, mat="wood", solid=True)
    doors(m, ss, 15.8, 1.0, 1.25, 2.1, 1, mat="wood", solid=True)
    south_stairs(m, st)
    # flat part between the gyms
    fs = wf_s(50.0, 63.5, -22.9)
    facade(m, fs, LOW, 3.75, "pink", [(1.5, 2.95, spread(13.5, 2.25, 1.1, rng), dh)])
    m.wbox(fs, 0, 13.5, -0.24, 0.06, 3.75, 3.85, "frame", skip="B")
    flat(m, rect(49.6, 63.5, -22.9, 7.2), 3.67, "roof")
    # east hall
    gable(m, 63.5, 79.7, -22.9, 3.5, 71.8, 8.61, 5.05, 5.05, ends="SN", side=False)
    facade(m, wf_w(63.5, -22.9, 3.5), LOW, 5.03, "pink", [(3.9, 4.7, spread(26.4, 3.3, 1.4, rng), dict(bars=(1, 0), d=0.1, mat="pink"))])
    facade(m, wf_e(79.7, -22.9, 3.5), LOW, 5.03, "pink", [(2.9, 4.3, spread(26.4, 3.3, 1.4, rng), dict(bars=(1, 1), d=0.12, mat="pink", surround="wood"))])
    es = wf_s(63.5, 79.7, -22.9)
    if not m.lod:
        for s in (3.4, 8.3, 13.0):
            quad(m, es, s - 0.45, s + 0.45, 1.6, 3.4, "glass", 0.02, kit.pane_uv(7))
            for r in ((s - 0.53, s - 0.45, 1.52, 3.48), (s + 0.45, s + 0.53, 1.52, 3.48), (s - 0.45, s + 0.45, 1.52, 1.6), (s - 0.45, s + 0.45, 3.4, 3.48), (s - 0.02, s + 0.02, 1.6, 3.4)):
                m.wbox(es, r[0], r[1], 0.0, 0.05, r[2], r[3], "wood", skip="K")
    flat(m, rect(63.5, 79.7, 3.5, 7.2), 3.67, "roof")
    quad(m, wf_e(79.7, 3.5, 7.2), 0, 3.7, LOW, 3.8, "pink")
    # north gable wing
    gable(m, 30.45, 44.5, 13.0, 29.35, 37.6, 7.9, 5.0, 5.0, ends="N", side=False)
    facade(m, wf_w(30.45, 13.0, 29.35), LOW, 4.98, "pink", [(1.5, 3.0, spread(16.35, 3.2, 1.4, rng), dh)])
    quad(m, wf_e(44.5, 13.0, 29.35), 0, 16.35, LOW, 4.98, "pink")
    nw = wf_n(30.45, 44.5, 29.35)
    if not m.lod:
        for s in (2.6, 7.0, 11.4):
            quad(m, nw, s - 0.7, s + 0.7, 1.4, 2.9, "glass", 0.02, kit.pane_uv(int(rng.choice((0, 5, 7)))))
            for r in ((s - 0.78, s - 0.7, 1.32, 2.98), (s + 0.7, s + 0.78, 1.32, 2.98), (s - 0.7, s + 0.7, 1.32, 1.4), (s - 0.7, s + 0.7, 2.9, 2.98), (s - 0.03, s + 0.03, 1.4, 2.9), (s - 0.7, s + 0.7, 2.12, 2.18)):
                m.wbox(nw, r[0], r[1], 0.0, 0.05, r[2], r[3], "wood" if r[0] < s - 0.6 and r[1] > s + 0.6 and r[2] != 2.12 else "frame", skip="K")
        m.box(35.0, 36.2, 20.0, 21.4, 7.0, 8.1, "frame", skip="B")
        m.box(39.2, 40.2, 23.0, 24.0, 6.6, 7.6, "frame", skip="B")
    block(m, 44.5, 57.5, 7.2, 21.1, 4.6, 4.7, "pink", 3.0, coping=None, skip="N")
    court(m, rng)
    north_wing(m, st, rng, dh)


def south_stairs(m, st):
    """Two concrete flights up to the 1950 gym, white cheek walls."""
    zl = 1.25
    m.box(33.0, 38.6, -24.9, -22.85, LOW, zl, "step", skip="NB")
    a = wf_s(34.4, 37.7, -24.9)
    m.stairs(a, 0, a.L, -0.2, zl, 9, 0.29, "step", down_to=LOW)
    m.box(45.3, 47.3, -23.9, -22.85, LOW, zl, "step", skip="NB")
    b = wf_s(45.3, 47.3, -23.9)
    m.stairs(b, 0, b.L, -0.2, zl, 9, 0.29, "step", down_to=LOW)
    st.floor("south landing", (33.0, 38.6, -24.9, -22.85), zl)
    st.floor("south stairs", (34.4, 37.7, -27.5, -24.9), slope=((36, -24.9), zl, (36, -27.5), -0.2), riser=0.161)
    st.floor("south landing 2", (45.3, 47.3, -23.9, -22.85), zl)
    st.floor("south stairs 2", (45.3, 47.3, -26.5, -23.9), slope=((46, -23.9), zl, (46, -26.5), -0.2), riser=0.161)

    def cheek(u0, u1, va, vb, za, zb):
        """Sloping wall beside a flight, from the landing (va, za) down to its foot (vb, zb)."""
        for u, n in ((u0, -1), (u1, 1)):
            m.poly([(u, va, LOW), (u, vb, LOW), (u, vb, zb), (u, va, za)], WHITE, (n, 0, 0))
        m.poly([(u0, vb, zb), (u1, vb, zb), (u1, va, za), (u0, va, za)], WHITE, (0, 0, 1))
        m.poly([(u0, vb, LOW), (u1, vb, LOW), (u1, vb, zb), (u0, vb, zb)], WHITE, (0, -1, 0))
        st.block((u0, u1, vb, va), LOW, (za + zb) / 2)

    cheek(34.15, 34.4, -24.9, -27.6, 2.1, 0.7)
    cheek(37.7, 37.95, -24.9, -27.6, 2.1, 0.7)
    cheek(45.05, 45.3, -22.85, -26.6, 2.1, 0.7)
    cheek(47.3, 47.55, -22.85, -26.6, 2.1, 0.7)
    for u0, u1, v0, v1 in ((32.8, 33.0, -25.1, -22.85), (38.6, 38.8, -25.1, -22.85), (33.0, 34.4, -25.1, -24.9), (37.7, 38.6, -25.1, -24.9)):
        m.box(u0, u1, v0, v1, LOW, 2.1, WHITE, skip="B")
        st.block((u0, u1, v0, v1), LOW, 2.1)
    if not m.lod:
        rail = [(36.05, -24.9, zl), (36.05, -27.4, -0.1)]
        for p, q in zip(rail, rail[1:]):
            m.cyl((p[0], p[1], p[2] + 0.9), (q[0], q[1], q[2] + 0.9), 0.025, "frame", n=6)
        for v, z in ((-25.0, zl - 0.1), (-27.4, -0.3)):
            m.cyl((36.05, v, z), (36.05, v, z + 1.0 + 0.05), 0.025, "frame", n=6)


CO = (57.5, 82.3, 7.2, 21.1)          # outer edges of the four roofs round the court
CI = (60.7, 79.0, 10.4, 17.5)         # their eaves toward the court


def court(m, rng):
    ze, zo = 2.9, 5.2
    (a0, a1, b0, b1), (c0, c1, d0, d1) = CO, CI
    e0, e1, e2, e3 = c0 - a0, a1 - c1, d0 - b0, b1 - d1
    tiles(m, (a0, d1), (a1, d1), ze, (zo - ze) / e3, e3, lo=[(0, e3), (e0, 0), (a1 - a0 - e1, 0), (a1 - a0, e3)])
    tiles(m, (a1, d0), (a0, d0), ze, (zo - ze) / e2, e2, lo=[(0, e2), (e1, 0), (a1 - a0 - e0, 0), (a1 - a0, e2)])
    tiles(m, (c1, b1), (c1, b0), ze, (zo - ze) / e1, e1, lo=[(0, e1), (e3, 0), (b1 - b0 - e2, 0), (b1 - b0, e1)])
    tiles(m, (c0, b0), (c0, b1), ze, (zo - ze) / e0, e0, lo=[(0, e0), (e2, 0), (b1 - b0 - e3, 0), (b1 - b0, e0)])
    if not m.lod:
        for wf in (wf_n(60.2, 79.45, 9.95), wf_s(60.2, 79.45, 18.0), wf_e(60.2, 9.95, 18.0), wf_w(79.45, 9.95, 18.0)):
            n = max(2, round(wf.L / 2.6))
            m.wall(wf, LOW, 3.05, "pink", [Op(wf.L * (i + 0.5) / n, 1.2, 0.9, 2.45, kind="arch", bars=(1, 2), depth=0.12) for i in range(n)])
    # outer walls with a white coping
    e = wf_e(82.3, 7.2, 26.0)
    m.wall(e, LOW, 5.3, "pink", top=[(0, 5.32), (13.9, 5.32), (18.8, 2.85)])
    s = wf_s(57.5, 82.3, 7.2)
    m.wall(s, LOW, 5.32, "pink")
    quad(m, wf_w(57.5, 7.2, 21.1), 0, 13.9, 4.5, 5.32, "pink")
    for wf, L in ((e, 13.9), (s, s.L), (wf_w(57.5, 7.2, 21.1), 13.9)):
        m.wbox(wf, 0, L, -0.3, 0.06, 5.32, 5.42, "frame", skip="B")
    facade_e = [(s_, 1.1, 0) for s_ in (3.0, 6.4, 9.8, 13.2)]
    if not m.lod:
        for c, w, v in facade_e:
            quad(m, e, c - w / 2, c + w / 2, 1.3, 2.8, "glass", 0.02, kit.pane_uv(5))
            for r in ((c - w / 2 - .08, c - w / 2, 1.22, 2.88), (c + w / 2, c + w / 2 + .08, 1.22, 2.88), (c - w / 2, c + w / 2, 1.22, 1.3), (c - w / 2, c + w / 2, 2.8, 2.88)):
                m.wbox(e, r[0], r[1], 0.0, 0.05, r[2], r[3], "wood", skip="K")


PU, PF = 70.0, 0.30                   # centre and floor of the north porch


def north_wing(m, st, rng, dh):
    k = 0.48
    z0 = 5.2 - k * 5.0                                           # eave at v 26.1
    a, b = 82.5 - PU - 3.65, 82.5 - PU + 3.65                     # the eave stops at the porch
    tiles(m, (82.5, 26.1), (44.5, 26.1), z0, k, 5.0, lo=[(0, 0), (a, 0), (a + 0.001, 0.85), (b, 0.85), (b + 0.001, 0), (38.0, 0)])
    ridge(m, (44.5, 21.1, 5.2), (82.4, 21.1, 5.2))
    n = wf_n(44.5, 82.3, 25.35)
    c = 82.3 - PU
    pairs = []
    for s in (2.0, 5.0, 19.2, 22.2, 25.2, 28.2, 31.2, 34.2, 36.6):
        pairs += [(s - 0.42, 0.72, 0), (s + 0.42, 0.72, 5 if int(s) % 3 else 0)]
    if m.lod:
        pairs = [(s, 1.5, v) for s, w, v in pairs[::2]]
    top = 3.45
    facade(m, WF(n.P(0, 0)[:2], n.P(c - 3.65, 0)[:2]), LOW, top, "pink", [(1.35, 2.85, [p for p in pairs if p[0] < c - 3.8], dh)])
    r = WF(n.P(c + 3.65, 0)[:2], n.p1)
    facade(m, r, LOW, top, "pink", [(1.35, 2.85, [(p[0] - c - 3.65, p[1], p[2]) for p in pairs if p[0] > c + 3.8], dh)])
    porch(m, st)


def porch(m, st):
    """Gabled porch: two round arches on one white column, brown doors set back, brick steps between tan blocks."""
    u0, u1, vf = PU - 3.65, PU + 3.65, 26.1
    f = wf_n(u0, u1, vf)
    c = f.L / 2
    top = [(0, PF + 3.05), (c, PF + 4.85), (f.L, PF + 3.05)]
    ops = [Op(c + d, 1.9, PF, PF + 3.31, kind="arch", fill="none", depth=0.8) for d in (-1.17, 1.17)]
    m.wall(f, LOW, 5.1, "pink", ops, top=top)
    b = f.shifted(-0.8)
    for d in (-1.17, 1.17):
        s = c + d
        doors(m, b, s, 1.7, PF, 2.2, 2, mat="wood", solid=True)
        if m.lod:
            continue
        fan = [(s + 0.86 * math.cos(x), PF + 2.36 + 0.86 * math.sin(x)) for x in np.linspace(0, math.pi, 13)]
        m.poly([b.P(x, z, 0.01) for x, z in fan], "glass", b.n3(), uv=[kit.pane_uv(0)[2]] * len(fan))
        for x in np.linspace(0, math.pi, 7):
            p = b.P(s, PF + 2.36, 0.03)
            q = b.P(s + 0.86 * math.cos(x), PF + 2.36 + 0.86 * math.sin(x), 0.03)
            m.cyl(p, q, 0.022, "wood", n=4, smooth=False)
        m.arch_ring(f, s, PF + 2.36, 0.95, 1.15, WHITE, out=0.04)
        m.wbox(b, s - 0.95, s + 0.95, 0.0, 0.06, PF + 2.2, PF + 2.36, "wood", skip="K")
        flat(m, [f.P(s - 0.95, 0, -0.8)[:2], f.P(s + 0.95, 0, -0.8)[:2], f.P(s + 0.95, 0)[:2], f.P(s - 0.95, 0)[:2]], PF, "step")
    if not m.lod:
        p = f.P(c, 0, 0.06)
        m.cyl((p[0], p[1], PF), (p[0], p[1], PF + 2.2), 0.13, WHITE, n=12)
        m.wbox(f, c - 0.2, c + 0.2, -0.1, 0.24, PF + 2.2, PF + 2.38, WHITE)
        v = [(c + 0.3 * math.cos(x), PF + 4.2 + 0.3 * math.sin(x)) for x in np.linspace(0, math.tau, 17)[:-1]]
        m.poly([f.P(x, z, 0.03) for x, z in v], "wood", f.n3())
    kit.letters(m, "SPARTAN COMPLEX", f, c, PF + 3.58, 0.27, "dark", depth=0.03, width=2.5)
    # gable roof over the porch, running back into the main slope
    zr, k = PF + 4.95, 0.5
    for side in (-1, 1):
        run = 4.0
        ue, ze = PU + side * run, zr - k * run
        # the valley: where the porch roof meets the wing's roof (z = 5.2 - 0.48 (v - 21.1))
        ve = 21.1 + (5.2 - ze) / 0.48
        vr = 21.1 + max(0.0, (5.2 - zr) / 0.48)
        vo = vf + 0.3
        L0 = vo - min(ve, vo - 0.05)
        if side < 0:
            tiles(m, (ue, vo), (ue, vr), ze, k, run, lo=[(0, 0), (L0, 0), (vo - vr, run)], t=0.1)
        else:
            tiles(m, (ue, vr), (ue, vo), ze, k, run, lo=[(0, run), (vo - vr - L0, 0), (vo - vr, 0)], t=0.1)
        barge(m, (ue, vo, ze - 0.02), (PU, vo, zr - 0.02), side=(0, 1), h=0.18)
    ridge(m, (PU, vf + 0.3, zr), (PU, 21.4, zr))
    # porch sides
    for wf in (wf_w(u0, 25.35, vf), wf_e(u1, 25.35, vf)):
        quad(m, wf, 0, wf.L, LOW, PF + 3.05, "pink")
    # landing and steps
    ub0, ub1 = 67.1, 72.75
    m.box(ub0, ub1, vf, 27.0, LOW, PF, "brick", skip="SB")
    w = wf_n(ub0, ub1, 27.0)
    m.stairs(w, 0, w.L, -0.12, PF, 3, 0.36, "brick", down_to=LOW)
    for a, b in ((65.95, 67.1), (72.75, 73.95)):
        m.box(a, b, vf, 28.3, LOW, 0.95, "pink", skip="SB")
        m.box(a - 0.05, b + 0.05, vf, 28.35, 0.95, 1.06, WHITE, skip="SB")
        st.block((a, b, vf, 28.3), LOW, 1.06)
    st.floor("north porch", (ub0, ub1, 25.3, 27.0), PF)
    st.floor("north steps", (ub0, ub1, 27.0, 27.95), slope=((70, 27.0), PF, (70, 27.95), -0.12), riser=0.14)
    for d in (-3.65, -0.22, 2.12):                               # piers of the arcade
        a = {-3.65: (-3.65, -2.12), -0.22: (-0.22, 0.22), 2.12: (2.12, 3.65)}[d]
        st.block((PU + a[0], PU + a[1], 25.3, vf), LOW, 3.4)


# ----------------------------------------------------------------------------------------------------------------- roof gear
def roof_gear(m):
    """Solar fields and skylights, read from the 2026 aerial."""
    fields = [  # u0, u1, v0, v1, roof height
        (-84.0, -70.0, -21.0, -12.6, 10.6), (-84.0, -70.0, -3.9, 1.4, 8.55), (-80.0, -73.9, 1.4, 2.7, 8.55),
        (-58.0, -36.0, -20.0, -15.0, 8.6), (-34.0, -17.0, -20.0, -15.0, 8.6),
        (-53.5, -43.5, 15.0, 21.0, 9.67), (-40.5, -34.0, 12.2, 23.2, 9.67), (-32.0, -12.8, 14.8, 21.0, 9.67), (-26.0, -12.8, 21.0, 23.3, 9.67),
        (-53.5, -34.0, 2.0, 9.8, 9.67), (-30.0, -12.8, 3.6, 10.0, 9.67), (-53.5, -34.0, -9.8, -2.2, 9.67), (-28.0, -12.8, -7.0, 0.8, 9.67),
        (-7.8, -4.2, 9.5, 17.8, 10.4), (-6.0, 8.3, 0.4, 8.9, 10.4), (9.0, 22.6, 0.4, 9.2, 10.4),
        (-5.2, 8.6, -20.6, -6.0, 12.26), (9.2, 21.4, -20.6, -6.0, 12.26)]
    for u0, u1, v0, v1, z in fields:
        if m.lod:                                                # far: one dark pane of the glass picture per field
            m.poly([(u0, v0, z + 0.2), (u1, v0, z + 0.2), (u1, v1, z + 0.2), (u0, v1, z + 0.2)], "glass", (0, 0, 1), uv=kit.pane_uv(7))
            continue
        n = max(1, round((v1 - v0) / 1.25))
        d = (v1 - v0) / n
        for i in range(n):
            a = v0 + d * i
            m.box(u0, u1, a, a + d - 0.16, z - 0.02, z + 0.22, "dark", skip="B")
    if m.lod:
        return
    for i, u in enumerate((-55.0, -48.0, -38.5, -29.0, -20.3, -14.2)):
        for j, v in enumerate((24.6, 12.0, -0.2, -11.6)):
            if (i, j) in ((1, 0), (3, 3)):
                continue
            m.box(u - 1.35, u + 1.35, v - 0.7, v + 0.7, 9.6, 10.15, "frame", skip="B", top="dark")
    for u0, u1, v0, v1, z, h in ((-62.5, -60.7, -9.5, -7.6, 12.1, 1.0), (-2.5, -0.9, -2.6, -1.4, 8.6, 1.1), (-9.4, -8.6, -12, -8, 8.6, 0.8), (54.5, 55.7, -9.5, 6.5, 3.67, 0.9), (52.5, 54.0, -13.0, -11.5, 3.67, 1.0),
                                 (57.5, 59.0, -13.0, -11.5, 3.67, 1.0), (52.5, 54.0, -17.3, -15.8, 3.67, 1.0), (57.5, 59.0, -17.3, -15.8, 3.67, 1.0), (24.6, 25.4, -14, -4, 3.9, 0.6)):
        m.box(u0, u1, v0, v1, z - 0.05, z + h, "frame", skip="B")


def model(m, st):
    west(m)
    pavilion(m)
    middle(m)
    old(m, st)
    roof_gear(m)


SOLID = [(-89.5, -86.5, -10.9, 1.0), (-86.5, -69.0, -23.85, 5.8), (-69.0, -59.5, -23.87, 4.4), (-59.9, -13.84, -22.0, 27.0), (-36.2, -34.4, 27.0, 28.5),
         (-13.84, -2.85, -27.23, -19.0), (-2.85, 3.84, -27.6, -22.7), (-13.84, 23.5, -22.7, 22.0), (16.65, 26.0, 12.5, 26.87), (23.5, 30.5, -20.6, 15.77),
         (30.5, 50.0, -22.85, 13.0), (50.0, 79.7, -22.9, 7.2), (30.45, 44.5, 13.0, 29.35), (44.5, 82.3, 7.2, 25.3),
         (-12.9, 2.7, -30.65, -29.9, 0.6), (-62.0, -21.0, -25.4, -25.1, 0.62), (-21.3, -21.0, -29.4, -25.1, 0.62), (-21.3, -14.0, -29.4, -29.1, 0.62), (-14.3, -14.0, -29.1, -24.6, 0.62),
         (44.5, 66.35, 25.3, 25.4), (73.65, 82.3, 25.3, 25.4)]
VIEWS = {   # eye u, v, height; look at u, v, height; lens; sun azimuth, elevation
    "a_pavilion_sw": (-34, -44, 1.9, -8, -24, 4.6, 26, 200, 45),
    "b_pavilion_se": (9, -37, 1.9, -7, -25, 4.6, 24, 170, 45),
    "c_wing": (-66, -46, 1.9, -36, -21, 3.5, 26, 180, 45),
    "d_south_old": (36, -48, 1.9, 46, -20, 4.0, 24, 170, 45),
    "e_north_porch": (70, 41, 1.6, 70, 26, 2.6, 28, 330, 45),
    "f_north_west": (-60, 58, 1.9, -30, 20, 4.0, 24, 300, 40),
    "g_west": (-104, -46, 1.9, -78, -14, 4.5, 24, 230, 40),
    "h_east": (100, -44, 6, 66, -8, 3.0, 24, 130, 45),
    "i_above_s": (10, -115, 80, -2, -4, 0, 28, 160, 50),
    "j_above_n": (60, 95, 60, 45, 8, 0, 28, 60, 50),
}

if __name__ == "__main__":
    kit.finish(HERE, NAME, BID, BASE, specs(), model, SOLID, VIEWS, height=3.6)
