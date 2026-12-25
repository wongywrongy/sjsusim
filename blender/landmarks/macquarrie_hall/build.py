"""MacQuarrie Hall (w25774678), 1965.

    node tools/blender.mjs blender/landmarks/macquarrie_hall/build.py [-- --views all|a,b [--far]]

Writes macquarrie_hall.blend, override.json and public/models/landmarks/macquarrie_hall{,_lod1}.glb.
Grid frame: -u faces 239 (lawn side), +v faces 329 (end wall with the name), z above baseY 0.53.
Measured (outline, lidar): roof 20.2, plant room 24.2 with its well, columns to 20.2, screens at 19.1, both canopies.
From photos (2006 and later): the 239 side, the 329 end, colours. Guessed: 59 side = 239 side turned round, 149 end.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from kit import WF, h01  # noqa: E402
from lib import texgen as T  # noqa: E402

LOW, ROOF, PLANT, SLOT = -0.7, 20.2, 24.2, 19.1
FACE = 15.45                                    # outer face of the columns
STOREY, TOP, SILL = 3.95, 19.15, 4.7            # top of the highest screen, bottom of the lowest glass
BAND = 3.5                                      # underside of the cream band over the ground floor
GLASS, WALL = -1.2, -0.55                       # planes behind the column face
COL, BAYS = 0.7, 7
WEST = WF((-FACE, 25.19), (-FACE, -25.76))
EAST = WF((FACE, -25.83), (FACE, 25.12))
POST = 3.55                                     # canopy posts in front of the column face
CANOPY = (14.0, 44.2, 5.25)                     # along the wall from, to; how far out


def cols(wf):
    p = (wf.L - COL) / BAYS
    return [COL / 2 + p * i for i in range(BAYS + 1)]


# ------------------------------------------------------------------------------------------------ materials
def panel_tex():
    """Cast panels: 0.6 m strips with staggered joints and a line at every floor."""
    n, mw, mh = 1024, 9.6, 2 * STOREY
    ts = T.concrete(n, (mw, mh), "#e6ded0", 4, mottle=0.035, pits=0.2)
    U, V = T.grid(n)
    x, y = U * mw, V * mh
    px = mw / n
    i = np.floor(x / 0.6).astype(int) % 16
    rng = np.random.default_rng(3)
    d = np.abs((x + 0.3) % 0.6 - 0.3)
    for a in (rng.uniform(0.5, 3.4, 16), rng.uniform(4.4, 7.4, 16)):
        d = np.minimum(d, np.abs(y - a[i]))
    line = np.abs((y - 0.3 + STOREY / 2) % STOREY - STOREY / 2)
    m = np.maximum(0.30 * T.cover(d - 0.009, px), 0.5 * T.cover(line - 0.018, px))
    ts.base = ts.base * (1 - m[..., None])
    ts.height = ts.height - 0.004 * m
    return ts


def block_tex():
    """Pierced blocks, 0.3 m, an eight-pointed star in each."""
    n, k = 512, 4
    U, V = T.grid(n)
    x, y = np.abs((U * k) % 1 * 2 - 1), np.abs((V * k) % 1 * 2 - 1)
    px = 2 * k / n
    r = np.hypot(x, y)
    solid = np.maximum.reduce([T.cover(0.86 - np.maximum(x, y), px), T.cover(np.abs(x - y) - 0.12, px), T.cover(np.minimum(x, y) - 0.085, px), T.cover(r - 0.24, px)])
    joint = T.cover(0.975 - np.maximum(x, y), px)
    c = np.array(T.rgb("#5a4a41"))
    img = c * (0.92 + 0.16 * T.fbm(n, 16, 3, 5))[..., None] * (0.16 + 0.84 * solid * (1 - 0.35 * joint))[..., None]
    return T.TexSet(img, 0.02 * solid, 0.9, (1.2, 1.2))


def screen_tex():
    """Sunshade of green expanded metal, one panel 1.2 m wide."""
    n = 512
    U, V = T.grid(n)
    k = 30
    a, b = (U * k + V * k) % 1, (U * k - V * k) % 1
    mesh = np.maximum(T.smoothstep(0.62, 0.8, a), T.smoothstep(0.62, 0.8, b))
    img = np.array(T.rgb("#2f3a35")) * (1 - mesh[..., None]) + np.array(T.rgb("#6b7771")) * mesh[..., None]
    img = img * (0.94 + 0.12 * T.fbm(n, 3, 3, 8))[..., None]
    T.paint(img, "#5f8a79", T.cover(np.minimum(U, 1 - U) * 1.2 - 0.022, 1.2 / n))
    return T.TexSet(img, 0.003 * mesh, 0.6, (1.2, 1.2))


SWATCH = {
    "white": ("#dcdcd6", 0.45, 0.0), "spandrel": ("#64727d", 0.25, 0.1), "spandrel2": ("#5a6873", 0.25, 0.1), "blind": ("#b4b8a8", 0.8, 0.0), "green": ("#5b8d7a", 0.5, 0.1),
    "shelf": ("#59675f", 0.7, 0.1), "red": ("#c2452c", 0.5, 0.0), "shade": ("#a39a8a", 0.95, 0.0), "void": ("#17181a", 0.9, 0.0), "brown": ("#4a3c35", 0.7, 0.0),
    "sign": ("#4c4944", 0.5, 0.3), "metal": ("#8e9294", 0.35, 0.8), "grille": ("#b5afa2", 0.8, 0.0), "soffit": ("#c9c6bc", 0.9, 0.0), "warm": ("#d9c79a", 0.8, 0.0),
    "cream_s": ("#e2dace", 0.88, 0.0), "tan_s": ("#c09d86", 0.88, 0.0), "salmon_s": ("#ceaa9b", 0.88, 0.0), "grey_s": ("#a9aa9b", 0.9, 0.0), "screen_s": ("#526058", 0.7, 0.1), "block_s": ("#3a302a", 0.9, 0.0),
    "canopy_s": ("#b9b9ad", 0.5, 0.2), "roof_s": ("#a4a292", 0.95, 0.0),
}
FAR = {"cream": "cream_s", "tan": "tan_s", "salmon": "salmon_s", "greywall": "grey_s", "screen": "screen_s", "block": "block_s", "canopy": "canopy_s", "roofing": "roof_s"}


def specs():
    return {
        "panel": dict(tex=panel_tex(), normal=1.0, rough=0.88),
        "plaster": dict(tex=T.stucco(512, 3.0, "#f4f2ee", 2, dash=0.1, mottle=0.03), normal=0.8),
        "cream": dict(like="plaster", tint="#e6ddd0", rough=0.9),
        "tan": dict(like="plaster", tint="#c6a48e", rough=0.9),
        "salmon": dict(like="plaster", tint="#d6b1a3", rough=0.9),
        "greywall": dict(like="plaster", tint="#b0b1a2", rough=0.9),
        "glass": dict(color="#2c3a3f", rough=0.08, metal=0.85),
        "screen": dict(tex=screen_tex(), rough=0.6, metal=0.1),
        "block": dict(tex=block_tex(), normal=1.0, rough=0.9),
        "canopy": dict(tex=T.metal(512, (2.4, 2.4), "#bfbfb3", 7, seams=8), normal=1.0, rough=0.45, metal=0.3),
        "roofing": dict(tex=T.gravel(512, 3.0, "#a5a393", 8, stone=0.03), rough=0.95),
    }


# ----------------------------------------------------------------------------------------------- long sides
def upper(m, wf, i, a, b, seed):
    """Four storeys of one bay: glass wall, opaque lower panes, a mesh screen hung across the top of each."""
    m.quad(wf, a, b, SILL, TOP, GLASS, "glass")
    m.wbox(wf, a, b, -1.3, -0.92, TOP, ROOF + 0.02, "cream", skip="KLR")
    n = 5
    for k in range(4):
        t = TOP - STOREY * k
        lo = SILL if k == 3 else t - STOREY
        sp = lo + (0.95 if k == 3 else 1.75)
        for j in range(n):
            x0, x1 = a + (b - a) * j / n, a + (b - a) * (j + 1) / n
            m.quad(wf, x0, x1, lo, sp, GLASS + 0.015, "spandrel" if h01(i, j, k, seed) < 0.75 else "spandrel2")
            r = h01(i, j, k, seed + 5)
            if m.lod == 0 and r < 0.5:
                m.quad(wf, x0, x1, t - 1.0 - (t - 1.0 - sp) * (0.35 + 1.2 * r), t, GLASS + 0.012, "blind")
            if j:
                m.bar(wf, x0 - 0.03, x0 + 0.03, lo, t, GLASS, GLASS + 0.09, "white", skip="KTB")
        for z in (lo, sp) if k == 3 else (lo, (lo + sp) / 2, sp):
            m.bar(wf, a, b, z - 0.03, z + 0.03, GLASS, GLASS + 0.075, "white", skip="KLR")
        # screen, its green frame and the grating that carries it
        m.quad(wf, a, b, t - 1.0, t, -0.1, "screen")
        if m.lod == 0:
            m.poly([wf.P(a, t - 1.0, -0.14), wf.P(b, t - 1.0, -0.14), wf.P(b, t, -0.14), wf.P(a, t, -0.14)], "screen", (-wf.n[0], -wf.n[1], 0))
            m.wbox(wf, a, b, -0.16, -0.05, t - 0.02, t + 0.05, "green", skip="LR")
            m.wbox(wf, a, b, -0.15, -0.07, t - 1.03, t - 0.98, "green", skip="LR")
            for x in (a + 0.02, (a + b) / 2, b - 0.02):
                m.wbox(wf, x - 0.025, x + 0.025, GLASS, -0.15, t - 0.1, t - 0.03, "green", skip="KFT")
        m.ledge(wf, a, b, GLASS, -0.1, t - 0.02, "shelf")
        m.ledge(wf, a, b, GLASS, -0.1, t - 0.035, "shelf", up=False)


def ground(m, wf, i, a, b):
    """Ground floor of bay i, counted from the end with the closed walls."""
    m.wbox(wf, a, b, GLASS - 0.1, WALL, BAND, SILL, "cream", skip="KLR")
    if i < 2:
        m.quad(wf, a, b, LOW, BAND, WALL, "salmon")
        return
    g = "greywall"
    if i == 2:
        m.quad(wf, a, b, LOW, BAND, GLASS, g)
    elif i == 3:                                           # white double door next to the column, windows beside it
        d0, d1, w0 = a + 0.3, a + 2.2, a + 2.55
        holes = [(d0, d1, 0.02, 2.75), (w0, b - 0.3, 1.0, 2.75)]
        m.wallgrid(wf, LOW, BAND, g, holes, s0=a, s1=b, out=GLASS, depth=0.15, side="white")
        o = GLASS - 0.15
        mid = (d0 + d1) / 2
        m.leaf(wf, d0 + 0.06, mid - 0.005, 0.02, 2.12, o, hinge="L")
        m.leaf(wf, mid + 0.005, d1 - 0.06, 0.02, 2.12, o, hinge="R")
        m.quad(wf, d0, d1, 2.12, 2.75, o, "glass")
        m.bar(wf, d0, d1, 2.12, 2.22, o, o + 0.08, "white")
        for x in (d0, d1 - 0.06):
            m.bar(wf, x, x + 0.06, 0.02, 2.75, o, o + 0.08, "white")
        m.quad(wf, w0, b - 0.3, 1.0, 2.75, o, "glass")
        for q in range(5):
            x = w0 + (b - 0.36 - w0) * q / 4
            m.bar(wf, x, x + 0.06, 1.0, 2.75, o, o + 0.07, "white", skip="KTB")
        for z in (1.0, 2.15, 2.69):
            m.bar(wf, w0, b - 0.3, z, z + 0.06, o, o + 0.06, "white", skip="KLR")
    elif i == 4:                                           # dark shop windows
        m.quad(wf, a, b, 2.95, BAND, GLASS, g)
        m.quad(wf, a, b, LOW, 0.12, GLASS, g)
        m.quad(wf, a, b, 0.12, 2.95, GLASS - 0.06, "glass")
        for q in range(6):
            x = a + (b - a - 0.06) * q / 5
            m.bar(wf, x, x + 0.06, 0.12, 2.95, GLASS - 0.06, GLASS + 0.03, "white", skip="KTB")
        for z in (0.12, 2.2, 2.89):
            m.bar(wf, a, b, z, z + 0.06, GLASS - 0.06, GLASS + 0.02, "white", skip="KLR")
    elif i == 5:                                           # high window, then the lit passage
        p0, p1 = b - 2.1, b - 0.1
        m.wallgrid(wf, LOW, BAND, g, [(a + 0.5, a + 2.6, 2.0, 2.8), (p0, p1, 0.0, 2.8)], s0=a, s1=b, out=GLASS)
        m.quad(wf, a + 0.5, a + 2.6, 2.0, 2.8, GLASS - 0.06, "glass")
        m.bar(wf, a + 1.52, a + 1.58, 2.0, 2.8, GLASS - 0.06, GLASS + 0.01, "white", skip="KTB")
        m.reveal(wf, p0, p1, 0.0, 2.8, GLASS, GLASS - 2.5, "warm")
        mid = (p0 + p1) / 2
        m.quad(wf, p0, p1, 2.15, 2.8, GLASS - 2.5, "glass")
        m.leaf(wf, p0, mid, 0.0, 2.15, GLASS - 2.5, hinge="L")
        m.leaf(wf, mid, p1, 0.0, 2.15, GLASS - 2.5, hinge="R")
    else:
        m.quad(wf, a, b, LOW, BAND, GLASS + 0.2, "block")


def canopy(m, wf, z0, z1):
    s0, s1, out = CANOPY
    zi = z0 + (z0 - z1) * (-WALL) / out                    # carried back to the band
    z = lambda o: z0 + (z1 - z0) * o / out  # noqa: E731
    P = lambda s, o, d: wf.P(s, z(o) - d, o)  # noqa: E731
    m.poly([wf.P(s0, zi, WALL), wf.P(s1, zi, WALL), P(s1, out, 0), P(s0, out, 0)], "canopy", (0, 0, 1))
    m.poly([wf.P(s0, zi - 0.1, WALL), wf.P(s1, zi - 0.1, WALL), P(s1, out, 0.1), P(s0, out, 0.1)], "soffit", (0, 0, -1))
    for s, sg in ((s0, -1), (s1, 1)):
        m.poly([wf.P(s, zi, WALL), P(s, out, 0), P(s, out, 0.1), wf.P(s, zi - 0.1, WALL)], "white", (sg * wf.d[0], sg * wf.d[1], 0))
    m.wbox(wf, s0 - 0.03, s1 + 0.03, out - 0.03, out + 0.13, z1 - 0.17, z1 + 0.05, "white")
    m.wbox(wf, s0 + 0.2, s1 - 0.2, POST - 0.08, POST + 0.08, z(POST) - 0.32, z(POST) - 0.06, "white", skip="T")
    for c in cols(wf)[2:7]:
        m.wbox(wf, c - 0.14, c + 0.14, POST - 0.14, POST + 0.14, LOW, 4.8 if z1 < z0 else 5.15, "red", skip="B")


def side(m, wf, z0, z1, seed):
    c = cols(wf)
    for x in c:
        m.wbox(wf, x - COL / 2, x + COL / 2, -1.45, 0.0, LOW, ROOF + 0.03, "tan", skip="KB")
    for i in range(BAYS):
        a, b = c[i] + COL / 2, c[i + 1] - COL / 2
        upper(m, wf, i, a, b, seed)
        ground(m, wf, i, a, b)
    canopy(m, wf, z0, z1)


# ---------------------------------------------------------------------------------------------- end walls
def recess(m, wf, s0, s1, cap=(19.6, ROOF + 0.02)):
    """Open stair landings stacked in a tall slot; cap: under and upper side of its roof."""
    back = -2.4
    m.quad(wf, s0, s1, LOW, cap[1], back, "shade")
    m.wbox(wf, s0, s1, back, 0.0, LOW, 5.6, "cream", skip="KLRB")
    m.wbox(wf, s0, s1, back, 0.0, *cap, "cream", skip="KLR")
    for z in (8.2, 12.15, 16.1):
        m.wbox(wf, s0, s1, back, 0.0, z - 0.36, z, "cream", skip="KLR")
        if m.lod == 0:
            for h in (0.55, 1.05):
                m.wbox(wf, s0, s1, -0.2, -0.15, z + h - 0.025, z + h + 0.025, "sign", skip="LR")
            # half a flight of stairs against the back wall
            q = [(s0, z), (s1, z + 1.95), (s1, z + 1.7), (s0, z - 0.25)]
            m.poly([wf.P(s, h, -1.3) for s, h in q], "cream", wf.n3())
            m.poly([wf.P(s0, z, back), wf.P(s0, z, -1.3), wf.P(s1, z + 1.95, -1.3), wf.P(s1, z + 1.95, back)], "cream", (0, 0, 1))
            m.poly([wf.P(s0, z - 0.25, back), wf.P(s0, z - 0.25, -1.3), wf.P(s1, z + 1.7, -1.3), wf.P(s1, z + 1.7, back)], "shade", (0, 0, -1))


def ends(m):
    pan, top = "panel", ROOF + 0.02
    # 329 end
    m.box(-14.26, -9.59, 24.0, 26.88, LOW, top, pan, skip="BS", top="roofing")
    m.box(5.36, 14.19, 24.0, 26.82, LOW, top, pan, skip="BS", top="roofing")
    m.box(-7.26, 3.03, 17.5, 28.09, LOW, PLANT, pan, skip="B", top="roofing")
    recess(m, WF((-7.26, 26.47), (-9.59, 26.47)), 0.0, 2.33, (18.7, SLOT + 0.15))
    recess(m, WF((5.36, 26.43), (3.03, 26.43)), 0.0, 2.33, (18.7, SLOT + 0.15))
    for u0, u1, side in ((-9.59, -7.26, WF((-9.59, 22.0), (-9.59, 24.1))), (3.03, 5.36, WF((5.36, 24.1), (5.36, 22.0)))):   # their lower roofs
        m.poly([(u0, 22.0, SLOT), (u1, 22.0, SLOT), (u1, 26.45, SLOT), (u0, 26.45, SLOT)], "roofing", (0, 0, 1))
        m.quad(WF((u1, 22.0), (u0, 22.0)), 0, u1 - u0, SLOT, ROOF, 0, pan)
        m.quad(side, 0, side.L, SLOT, ROOF, 0, pan)
    n = WF((-7.26, 26.88), (-14.36, 26.88))
    kit.letters(m, n, 4.67, 4.2, "MAC QUARRIE HALL", 0.3, "sign")
    # pierced block screen at the foot, with a barred gate round the corner
    m.box(-14.36, -7.26, 26.9, 27.06, LOW, 3.45, "block", skip="BE")
    m.box(-14.42, -7.26, 26.86, 27.12, 3.45, 3.63, "brown", skip="E")
    g = WF((-14.36, 26.9), (-14.36, 25.19))
    m.quad(g, 0.0, g.L, LOW, 3.45, -0.06, "void")
    m.wbox(g, 0.0, g.L, -0.12, 0.06, 3.45, 3.63, "brown", skip="K")
    if m.lod == 0:
        for k in range(13):
            s = g.L * (k + 0.5) / 13
            w = 0.03 if k in (0, 6, 12) else 0.012
            m.wbox(g, s - w, s + w, -0.02, 0.02, LOW, 3.45, "brown", skip="TB")
        for z in (0.15, 1.05, 2.1, 3.0):
            m.wbox(g, 0.0, g.L, -0.015, 0.03, z, z + 0.05, "brown", skip="LR")
    # 149 end
    m.box(-14.19, -9.95, -27.33, -24.0, LOW, top, pan, skip="BN", top="roofing")
    m.box(5.41, 14.26, -27.4, -24.0, LOW, top, pan, skip="BN", top="roofing")
    m.box(-7.17, 2.79, -27.36, -20.0, LOW, top, pan, skip="BN", top="roofing")
    recess(m, WF((-9.95, -26.16), (-7.17, -26.16)), 0.0, 2.78)
    recess(m, WF((2.79, -26.83), (5.41, -26.83)), 0.0, 2.62)
    m.box(1.5, 6.5, -30.1, -27.3, LOW, 3.1, "block", skip="BNT")
    m.box(1.42, 6.58, -30.18, -27.3, 3.1, 3.28, "brown", skip="N", top="canopy")


def roof(m):
    for a, b, c, d in ((-14.6, 14.6, -26.0, 22.0), (-14.6, -9.59, 22.0, 26.0), (-7.26, 3.03, 22.0, 26.0), (5.36, 14.6, 22.0, 26.0)):
        m.poly([(a, c, ROOF), (b, c, ROOF), (b, d, ROOF), (a, d, ROOF)], "roofing", (0, 0, 1))
    for v in (20.0, 7.3, 2.0, -6.0, -11.6, -13.2, -18.8):           # vents on the plant room, from the 2026 aerial
        m.box(-2.7, -1.8, v - 0.45, v + 0.45, PLANT, PLANT + 0.9, "canopy_s", skip="B")
    pan = "panel"
    m.box(-7.25, 3.05, -20.6, 11.0, ROOF - 0.1, PLANT, pan, skip="B", top="roofing")
    m.box(-7.25, -6.8, 11.0, 17.5, ROOF - 0.1, PLANT, pan, skip="BNS", top="roofing")
    m.box(2.2, 3.05, 11.0, 17.5, ROOF - 0.1, PLANT, pan, skip="BNS", top="roofing")
    for wf in (WF((-7.25, 28.0), (-7.25, -20.6)), WF((3.05, -20.6), (3.05, 28.0))):
        for s in (5.0, 21.0, 38.0):
            m.quad(wf, s, s + 3.6, 22.3, 23.5, 0.02, "grille")
            if m.lod == 0:
                for k in range(9):
                    m.wbox(wf, s, s + 3.6, 0.02, 0.06, 22.3 + 0.14 * k, 22.36 + 0.14 * k, "cream_s", skip="KLR")


def model(m):
    side(m, WEST, 4.15, 3.35, 1)
    side(m, EAST, 4.0, 4.3, 2)
    ends(m)
    roof(m)


# ----------------------------------------------------------------------------------------------- collision
def side_ring(wf):
    """The ground floor as built: columns stand free, walls lie behind them."""
    c, pts = cols(wf), []
    for i, x in enumerate(c):
        pts += [wf.P(x - COL / 2, 0, 0.0)[:2], wf.P(x + COL / 2, 0, 0.0)[:2]]
        if i < BAYS:
            o = WALL if i < 2 else (GLASS + 0.2 if i == 6 else GLASS)
            pts += [wf.P(x + COL / 2, 0, o)[:2], wf.P(c[i + 1] - COL / 2, 0, o)[:2]]
    return pts


def collision():
    ring = side_ring(WEST) + [(-14.19, -25.76), (-14.19, -27.33), (-9.95, -27.33), (-9.95, -26.16), (-7.17, -26.16), (-7.17, -27.36), (1.42, -27.36), (1.42, -30.18),
                              (6.58, -30.18), (6.58, -27.4), (14.26, -27.4), (14.26, -25.83)]
    ring += side_ring(EAST) + [(14.19, 25.12), (14.19, 26.82), (5.36, 26.82), (5.36, 26.43), (3.03, 26.43), (3.03, 28.09), (-7.26, 28.09), (-7.26, 27.1),
                               (-14.4, 27.1), (-14.4, 25.19)]
    out = [ring]
    for wf in (WEST, EAST):
        for c in cols(wf)[2:7]:
            out.append([wf.P(c + a, 0, POST + b)[:2] for a, b in ((-0.14, -0.14), (0.14, -0.14), (0.14, 0.14), (-0.14, 0.14))])
    return out


VIEWS = {
    "lawn_from_northwest": (-62, 62, 1.7, -8, 6, 9.0, 33, 235, 32),
    "name_and_corner": (-30, 43, 1.7, -14, 25, 7.0, 24, 235, 38),
    "door_under_canopy": (-27, 6, 1.7, -14, -3.5, 2.6, 24, 235, 25),
    "lawn_from_southwest": (-55, -48, 1.7, -8, 0, 9.0, 30, 200, 35),
    "east_from_southeast": (55, -50, 1.7, 8, 0, 9.0, 30, 130, 35),
    "roof": (-55, 50, 55, 0, 0, 12, 32, 235, 40),
}


if __name__ == "__main__":
    kit.build("macquarrie_hall", 25774678, model, specs(), SWATCH, FAR, HERE, collision(), views=VIEWS)
    for n, wf in (("239", WEST), ("59", EAST)):
        from lib import footprint
        fr = footprint.building(25774678)["frame"]
        c = cols(wf)
        for what, s in (("double door", c[3] + COL / 2 + 1.25), ("passage door", c[6] - COL / 2 - 1.1)):
            print("[door] %s side, %s: (x, z) = (%.1f, %.1f), floor %.2f" % ((n, what) + fr.grid_to_game(*wf.P(s, 0, GLASS)[:2]) + (0.53,)))
