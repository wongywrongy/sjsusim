"""Music Building (w25774728), 1953, with its portico on 7th Street.

    node tools/blender.mjs blender/landmarks/music_building/build.py [-- --views all|a,b [--far]]

Writes music_building.blend, override.json, structure.json and public/models/landmarks/music_building{,_lod1}.glb.
Shares kit.py with macquarrie_hall. Grid frame: -u faces 239 (7th Street), +v faces 329, z above baseY -0.5.
Measured (outline, lidar): portico eave 9.3, hall 10.7 to 11.45, wings and aisles 4.9, stage 13.2, back wing 9.2 to 9.8, porch 0.44 above ground.
From the city aerial of 2026: roof colours, solar arrays, ramp, window rows on the west faces of the back wing, places of its doors.
From photos: portico, wing fronts, lattice vents, aisle windows. Guessed: window sizes of the back wing, look of its doors, east canopy height.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..", "macquarrie_hall")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import kit  # noqa: E402
from kit import WF, h01  # noqa: E402
from lib import footprint, texgen as T  # noqa: E402

LOW = -0.75
FRONT, DOOR = -28.79, -27.0                     # planes of the portico front and of its doors
PV, OPEN, BAY_TOP = 7.33, 5.55, 8.26            # half width of the portico, of its opening; ceiling of the bays
PORCH, EDGE = 0.32, -30.4                       # porch floor and its front edge
RISER, TREAD = 0.14, 0.33
RAMP_W, CHEEK, RAMP_U, CHEEK_U, RAMP_Z = 1.58, 2.12, -35.1, -35.5, -0.17
HU, HV = -21.75, 9.4                            # hall: front wall, half width
STAIR_V, END_V = 5.5, 6.0
BAYS = (3.83, 0.0, -3.83)
BLADES = ((1.6, 2.06), (-2.06, -1.6))
WING, HALL, STAGE, BACK = 4.78, 10.56, 13.06, 9.06   # undersides of the eaves

SWATCH = {
    "white": ("#d3d6d4", 0.4, 0.1), "letter": ("#ece9df", 0.6, 0.0), "blind": ("#c9c8b8", 0.8, 0.0), "brown": ("#6f5a4e", 0.7, 0.0),
    "soffit": ("#cfc6b3", 0.9, 0.0), "void": ("#1d1a19", 0.95, 0.0), "black": ("#1b1c1d", 0.45, 0.4), "metal": ("#8e9294", 0.35, 0.8),
    "door": ("#8d8570", 0.6, 0.0), "khaki_s": ("#aaa188", 0.9, 0.0), "cream_s": ("#e6dfcd", 0.9, 0.0), "maroon_s": ("#8c434b", 0.85, 0.0),
    "maroon_far": ("#5f3136", 0.9, 0.0), "khaki_far": ("#75694f", 0.9, 0.0), "brick_s": ("#8a4a3d", 0.9, 0.0), "concrete_s": ("#a8a59b", 0.9, 0.0),
    "roof_s": ("#a1a294", 0.95, 0.0), "roofwhite": ("#dcddd8", 0.8, 0.0), "solar_s": ("#4c5154", 0.4, 0.2),
}
FAR = {"cream": "cream_s", "khaki": "khaki_s", "maroon": "maroon_s", "brick": "brick_s", "concrete": "concrete_s", "roofing": "roof_s", "solar": "solar_s"}


def specs():
    return {
        "plaster": dict(tex=T.stucco(512, 3.0, "#f4f2ee", 2, dash=0.1, mottle=0.03), normal=0.8),
        "cream": dict(like="plaster", tint="#e6dfcd", rough=0.9),
        "khaki": dict(like="plaster", tint="#ada48a", rough=0.9),
        "maroon": dict(like="plaster", tint="#90444d", rough=0.85),
        "glass": dict(color="#2c3a3f", rough=0.08, metal=0.85),
        "brick": dict(tex=T.brick(512, 8, 12, brick=(0.2, 0.095), joint=0.01, colors=("#8c4436", "#7d3b30", "#9a5140", "#74362d"), mortar="#a39a8e"), normal=1.0, rough=0.9),
        "concrete": dict(tex=T.concrete(512, 3.0, "#a9a69c", 4), normal=0.8, rough=0.9),
        "roofing": dict(tex=T.gravel(512, 3.0, "#a1a294", 8, stone=0.03), rough=0.95),
        "solar": dict(tex=T.tiles(256, 2, 2, tile=(2.02, 1.26), joint=0.05, colors=("#3a3f43", "#40454a"), grout="#a4a7a3"), rough=0.35, metal=0.2),
    }


# ------------------------------------------------------------------------------------------------ lattices
_A = [(0, 0, 1, 0), (1, 0, 1, 1), (0, 1, 2, 1), (0, 1, 0, 2), (0, 2, 1, 2), (2, 1, 2, 2), (2, 2, 3, 2), (2, 0, 3, 0), (3, 0, 3, 1), (3, 1, 4, 1), (4, 0, 4, 2)]
_B = [(0, 3, 1, 3), (0, 3, 0, 5), (0, 5, 1, 5), (0, 4, 2, 4), (2, 3, 2, 5), (3, 3, 5, 3), (3, 4, 5, 4), (3, 5, 5, 5)]
_C = [(a, 8 - b, c, 8 - d) for a, b, c, d in _A]
LATTICE = [s for a, b, c, d in _A + _B + _C for s in ((a, b, c, d), (8 - a, b, 8 - c, d))]
VENT = [(0, 0, 1, 0), (2, 0, 3, 0), (4, 0, 5, 0), (0, 0, 0, 1), (2, 0, 2, 1), (4, 0, 4, 1), (5, 0, 5, 1), (0, 1, 2, 1), (3, 1, 4, 1), (1, 1, 1, 2), (0, 2, 1, 2),
        (2, 2, 3, 2), (4, 2, 5, 2), (2, 2, 2, 3), (5, 2, 5, 3), (0, 3, 2, 3), (3, 3, 5, 3), (1, 3, 1, 4), (3, 3, 3, 4), (4, 3, 4, 4), (0, 4, 1, 4), (2, 4, 3, 4), (4, 4, 5, 4)]


# --------------------------------------------------------------------------------------------- shared parts
def lid(m, u0, u1, v0, v1, z, over, ridge, th=0.14, top="roofing"):
    """Low roof with a thin brown edge. z: underside of the eave; over: overhang W, E, S, N; ridge: (ua, va), (ub, vb), height."""
    a, b, c, d = u0 - over[0], u1 + over[1], v0 - over[2], v1 + over[3]
    ring = [(a, c), (b, c), (b, d), (a, d)]
    m.poly([(u, v, z) for u, v in ring], "soffit", (0, 0, -1))
    m.box(a, b, c, d, z, z + th, "brown", skip="TB")
    (ua, va), (ub, vb), h = ridge
    ra, rb = (ua, va, h), (ub, vb, h)
    sw, se, ne, nw = [(u, v, z + th) for u, v in ring]
    for q in ([sw, se, rb, ra], [se, ne, rb], [ne, nw, ra, rb], [nw, sw, ra]):
        k = [p for i, p in enumerate(q) if p != q[i - 1]]
        if len(k) > 2:
            m.poly(k, top, (0, 0, 1))


def solar(m, u0, u1, v0, v1, z):
    """Flat array of panels just above a roof slope; z(u, v): the roof."""
    c = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    m.poly([(u, v, z(u, v) + 0.16) for u, v in c], "solar", (0, 0, 1))
    for (a, b), (d, e) in zip(c, c[1:] + c[:1]):
        m.poly([(a, b, z(a, b) + 0.02), (d, e, z(d, e) + 0.02), (d, e, z(d, e) + 0.16), (a, b, z(a, b) + 0.16)], "black", (e - b, a - d, 0))


def window(m, wf, s, w, z0, z1, rows, seed, depth=0.13):
    """Steel window with horizontal bars; a blind behind some of them."""
    a, b = s - w / 2, s + w / 2
    o = 0.0 if m.lod else -depth
    m.quad(wf, a, b, z0, z1, o, "glass")
    r = h01(s, z0, seed)
    if m.lod == 0 and r < 0.6:
        m.quad(wf, a, b, z0 + (z1 - z0) * max(0.0, r - 0.25), z1, o + 0.012, "blind")
    for x in (a, b - 0.05):
        m.bar(wf, x, x + 0.05, z0, z1, o, o + 0.06, "white", skip="KTB")
    for k in range(rows + 1):
        z, t = z0 + (z1 - 0.05 - z0) * k / rows, 0.05 if k % 2 == 0 else 0.03
        m.bar(wf, a, b, z, z + t, o, o + 0.05, "white", skip="KLR")
    if m.lod == 0:
        m.wbox(wf, a - 0.04, b + 0.04, 0.0, 0.05, z0 - 0.07, z0, "cream", skip="K")


def facade(m, wf, z0, z1, groups=(), wins=(), doors=(), seed=0):
    """Cream wall. groups: (centre, floors, n) n windows between fins, floors = [(sill, head, rows)];
    wins: (centre, width, sill, head, rows); doors: (centre, width, floor)."""
    P, F = 1.35, 0.3
    zones = [(c - n / 2 * P, c + n / 2 * P, z0, z1) for c, _, n in groups]
    holes = zones + [(s - w / 2, s + w / 2, a, b) for s, w, a, b, _ in wins] + [(s - w / 2, s + w / 2, f, f + 2.2) for s, w, f in doors]
    m.wallgrid(wf, z0, z1, "cream", holes)
    for s, w, a, b, rows in wins:
        m.reveal(wf, s - w / 2, s + w / 2, a, b, 0.0, -0.13, "cream")
        window(m, wf, s, w, a, b, rows, seed)
    for (c, floors, n), (a, b, _, _) in zip(groups, zones):
        ws = [(a + P * (k + 0.5), 1.0) for k in range(n)]
        h = [(s - w / 2, s + w / 2, f[0], f[1]) for s, w in ws for f in floors]
        m.wallgrid(wf, z0, z1, "khaki", h, s0=a, s1=b, depth=0.13)
        for s, w in ws:
            for f in floors:
                window(m, wf, s, w, f[0], f[1], f[2], seed + 1)
        for k in range(n + 1):
            x = a + P * k
            m.wbox(wf, x - F / 2, x + F / 2, 0.0, 0.3, z0, z1, "cream", skip="KTB")
    for s, w, f in doors:
        a, b = s - w / 2, s + w / 2
        m.reveal(wf, a, b, f, f + 2.2, 0.0, -0.13, "cream")
        m.quad(wf, a, b, f, f + 2.2, 0.0 if m.lod else -0.13, "door")
        m.bar(wf, s - 0.008, s + 0.008, f, f + 2.2, -0.13, -0.115, "void")
        for x in (s - 0.14, s + 0.1):
            m.bar(wf, x, x + 0.04, f + 0.9, f + 1.15, -0.13, -0.08, "metal")
        m.wbox(wf, a - 0.25, b + 0.25, 0.0, 1.2, LOW, f, "concrete", skip="KB")


# ------------------------------------------------------------------------------------------------- portico
def relief(m, wf, s, z, seed):
    """Carved plaque, 0.5 by 0.67 m: an abstract relief, not a copy of the real one."""
    w, h, n, k = 0.5, 0.67, 8, 10
    m.wbox(wf, s - w / 2, s + w / 2, 0.0, 0.07, z, z + h, "letter", skip="K" + ("" if m.lod else "F"))
    if m.lod:
        return
    import math
    f = lambda i, j: 0.07 if i in (0, n) or j in (0, k) else 0.075 + 0.05 * abs(math.sin(i * 0.9 + seed * 2.1 + 1.3 * math.sin(j * 0.7 + seed))) * (0.6 + 0.4 * h01(i, j, seed))  # noqa: E731
    q = lambda i, j: wf.P(s - w / 2 + w * i / n, z + h * j / k, f(i, j))  # noqa: E731
    for i in range(n):
        for j in range(k):
            m.poly([q(i, j), q(i + 1, j), q(i + 1, j + 1)], "letter", wf.n3())
            m.poly([q(i, j), q(i + 1, j + 1), q(i, j + 1)], "letter", wf.n3())


def entrance(m, wf, c, first):
    """One bay behind the portico: glazed double door, transom, maroon panel with lattice and plaque. c along wf, wf = door plane."""
    a, b, z0, z1 = c - 1.1, c + 1.1, PORCH, 3.9
    g = -0.1
    m.reveal(wf, a, b, z0, z1, 0.0, g, "khaki")
    m.quad(wf, a, b, 2.53, z1, g, "glass")
    m.quad(wf, a, c - 0.8, z0, 2.53, g, "glass")
    m.quad(wf, c + 0.8, b, z0, 2.53, g, "glass")
    for x in (a, c - 0.82, c + 0.76, b - 0.06):
        m.bar(wf, x, x + 0.06, z0, z1, g, g + 0.08, "white", skip="KTB")
    m.bar(wf, c - 0.025, c + 0.025, 2.53, z1, g, g + 0.07, "white", skip="KTB")
    for z, t in ((2.5, 0.1), (2.98, 0.05), (3.42, 0.05), (3.84, 0.06)):
        m.bar(wf, a, b, z, z + t, g, g + 0.075, "white", skip="KLR")
    for x0, x1 in ((a + 0.06, c - 0.82), (c + 0.82, b - 0.06)):
        m.bar(wf, x0, x1, z0, z0 + 0.28, g, g + 0.05, "white", skip="KLRB")
    m.leaf(wf, c - 0.76, c - 0.005, z0 + 0.01, 2.5, g + 0.01, panel="khaki_s", hinge="L")
    m.leaf(wf, c + 0.005, c + 0.76, z0 + 0.01, 2.5, g + 0.01, panel="khaki_s", hinge="R")
    # maroon panel
    o, lw, lh, top = 0.03, 2.105, 2.345, 8.24
    m.wallgrid(wf, z1, BAY_TOP, "maroon", [(c - lw / 2, c + lw / 2, top - lh, top)], s0=a, s1=b, out=o)
    m.fret(wf, c - lw / 2, top, 9, 9, 0.23, 0.26, 0.085, 0.09, LATTICE, o, 0.16, "maroon")
    m.poly([wf.P(a, z1, 0), wf.P(b, z1, 0), wf.P(b, z1, o), wf.P(a, z1, o)], "maroon", (0, 0, -1))
    for x, sg in ((a, -1), (b, 1)):
        m.poly([wf.P(x, z1, 0), wf.P(x, BAY_TOP, 0), wf.P(x, BAY_TOP, o), wf.P(x, z1, o)], "maroon", (sg * wf.d[0], sg * wf.d[1], 0))
    relief(m, wf.shifted(o), c, 4.52, c)
    if first:
        kit.letters(m, wf, c, 4.06, "MUSIC", 0.26, "letter", out=o, thick=0.035, stroke=0.17, gap=0.6)
    # strip light under the ceiling
    m.wbox(wf, c - 0.62, c + 0.62, 0.75, 0.95, BAY_TOP - 0.1, BAY_TOP, "letter", skip="T")


def portico(m):
    top = 9.16
    wf = WF((FRONT, PV), (FRONT, -PV))
    S = lambda v: PV - v  # noqa: E731
    # front wall, then three stepped frames round the opening
    m.wallgrid(wf, LOW, top, "khaki", [(S(OPEN), S(-OPEN), LOW, BAY_TOP)])
    for k, (w0, w1, o) in enumerate(((0.0, 0.3, 0.03), (0.3, 0.58, 0.09), (0.58, 0.86, 0.15))):
        z0, z1 = BAY_TOP + w0 * 0.88, BAY_TOP + w1 * 0.88
        for a, b in ((S(OPEN + w1), S(OPEN + w0)), (S(-OPEN - w0), S(-OPEN - w1))):
            m.wbox(wf, a, b, 0.0, o, LOW, z1, "cream", skip="KB")
        m.wbox(wf, S(OPEN + w0), S(-OPEN - w0), 0.0, o, z0, z1, "cream", skip="KLR")
    # inside of the bays
    d = FRONT - DOOR
    m.poly([wf.P(S(OPEN), LOW, 0), wf.P(S(OPEN), BAY_TOP, 0), wf.P(S(OPEN), BAY_TOP, d), wf.P(S(OPEN), LOW, d)], "cream", wf.d3())
    m.poly([wf.P(S(-OPEN), LOW, 0), wf.P(S(-OPEN), BAY_TOP, 0), wf.P(S(-OPEN), BAY_TOP, d), wf.P(S(-OPEN), LOW, d)], "cream", (-wf.d[0], -wf.d[1], 0))
    m.ledge(wf, S(OPEN), S(-OPEN), d, 0.0, BAY_TOP, "cream", up=False)
    for v0, v1 in BLADES:
        m.wbox(wf, S(v1), S(v0), d, -0.04, LOW, BAY_TOP, "cream", skip="KTB")
    dw = WF((DOOR, OPEN), (DOOR, -OPEN))
    cs = [OPEN - v for v in BAYS]
    m.wallgrid(dw, LOW, BAY_TOP, "khaki", [(c - 1.1, c + 1.1, PORCH, BAY_TOP) for c in cs])
    for i, c in enumerate(cs):
        entrance(m, dw, c, i == 1)
    # sides above the wings, with a louvre
    for w in (WF((FRONT, -PV), (HU, -PV)), WF((HU, PV), (FRONT, PV))):
        c = 2.9 if w.d[0] > 0 else w.L - 2.9
        m.wallgrid(w, LOW, top, "khaki", [(c - 0.65, c + 0.65, 6.0, 7.7)])
        m.quad(w, c - 0.65, c + 0.65, 6.0, 7.7, 0.0 if m.lod else -0.1, "khaki_far" if m.lod else "void")
        m.reveal(w, c - 0.65, c + 0.65, 6.0, 7.7, 0.0, -0.1, "cream")
        for k in range(12):
            z = 6.03 + 0.14 * k
            m.bar(w, c - 0.65, c + 0.65, z, z + 0.08, -0.08, -0.01, "cream_s", skip="KLR")
    lid(m, FRONT, HU, -PV, PV, top, (0.32, 0, 0.3, 0.3), ((-23.0, 0), (HU, 0), 9.8))


def porch(m):
    m.box(EDGE, FRONT, -STAIR_V, STAIR_V, LOW, PORCH, "brick", skip="EBNS")
    m.poly([(FRONT, -OPEN, PORCH), (DOOR, -OPEN, PORCH), (DOOR, OPEN, PORCH), (FRONT, OPEN, PORCH)], "brick", (0, 0, 1))
    for sg in (-1, 1):
        for k in range(2):
            m.box(EDGE - TREAD * (k + 1), EDGE - TREAD * k, sg * CHEEK, sg * STAIR_V, LOW, PORCH - RISER * (k + 1), "brick", skip="EBNS")
        m.box(CHEEK_U, EDGE + 0.2, sg * RAMP_W, sg * CHEEK, LOW, 0.46, "concrete", skip="B")
        m.box(-31.2, FRONT, sg * STAIR_V, sg * END_V, LOW, 0.46, "concrete", skip="BE")
        # pipe rails: along the ramp, and at both ends of the stairs
        rz = lambda u: PORCH + (RAMP_Z - PORCH) * max(0.0, (EDGE - u) / (EDGE - RAMP_U))  # noqa: E731
        us, v = [EDGE + 0.35, EDGE - 0.6, EDGE - 1.7, EDGE - 2.8, EDGE - 3.9, RAMP_U - 0.1], sg * (RAMP_W - 0.1)
        m.rail([(us[0], v, PORCH + 0.9), (EDGE, v, PORCH + 0.9), (us[-1], v, RAMP_Z + 0.85)],
               posts=[((u, v, PORCH + 0.9 if u > EDGE else rz(u) + 0.9 - 0.05 * (EDGE - u) / (EDGE - RAMP_U)), rz(u) - 0.05) for u in us])
        for v in (sg * (CHEEK + 0.12), sg * (STAIR_V - 0.12)):
            a, b = EDGE + 0.25, EDGE - 0.9
            m.rail([(a, v, PORCH + 0.9), (EDGE, v, PORCH + 0.9), (b, v, 0.74)], posts=[((a, v, PORCH + 0.9), PORCH - 0.05), ((b, v, 0.74), -0.3)])
    m.poly([(EDGE, -RAMP_W, PORCH), (EDGE, RAMP_W, PORCH), (RAMP_U, RAMP_W, RAMP_Z), (RAMP_U, -RAMP_W, RAMP_Z)], "brick", (0, 0, 1))


# --------------------------------------------------------------------------------------- the rest, front to back
def wings(m):
    tall = [(1.3, 4.0, 6)]
    n = WF((-28.27, 19.21), (-28.27, PV))
    s = WF((-28.24, -PV), (-28.24, -19.2))
    facade(m, n, LOW, WING, [(n.L - 3.525, tall, 3)], seed=1)
    facade(m, s, LOW, WING, [(3.525, tall, 3)], seed=2)
    n = WF((-12.12, 19.21), (-28.27, 19.21))
    s = WF((-28.24, -19.2), (-12.08, -19.2))
    facade(m, n, LOW, WING, [(4.8, tall, 3)], seed=3)
    facade(m, s, LOW, WING, [(s.L - 4.8, tall, 3)], seed=4)
    m.quad(WF((-12.12, 14.28), (-12.12, 19.21)), 0, 4.93, LOW, WING, 0, "cream")
    m.quad(WF((-12.08, -19.2), (-12.08, -14.12)), 0, 5.08, LOW, WING, 0, "cream")
    lid(m, -28.27, -12.12, PV, 19.21, WING, (0.3, 0.3, 0, 0.3), ((-24.0, HV), (-16.0, HV), 5.25))
    lid(m, -28.24, -12.08, -19.2, -PV, WING, (0.3, 0.3, 0.3, 0), ((-24.0, -HV), (-16.0, -HV), 5.25))
    # aisles beside the hall
    n = WF((2.25, 14.28), (-12.12, 14.28))
    s = WF((-12.08, -14.12), (2.29, -14.12))
    facade(m, n, LOW, WING, wins=[(n.L - x, 1.05, 1.4, 3.2, 4) for x in (1.75, 8.25)], seed=5)
    facade(m, s, LOW, WING, wins=[(x, 1.05, 1.4, 3.2, 4) for x in (1.75, 8.25)], seed=6)
    lid(m, -12.12, 2.25, HV, 14.28, WING, (0, 0, 0, 0.3), ((-12.12, HV), (2.25, HV), 5.15))
    lid(m, -12.08, 2.29, -14.12, -HV, WING, (0, 0, 0.3, 0), ((-12.08, -HV), (2.29, -HV), 5.15))


def hall(m):
    n, s = WF((8.5, HV), (HU, HV)), WF((HU, -HV), (8.5, -HV))
    w, h = 5 * 0.22 + 0.08 + 0.1, 4 * 0.25 + 0.08 + 0.12
    us = [-17.85 + 1.65 * k for k in range(12)]
    for wf, ss in ((n, [8.5 - u for u in us]), (s, [u - HU for u in us])):
        m.wallgrid(wf, 4.6, HALL, "cream", [(c - w / 2, c + w / 2, 9.9 - h, 9.9) for c in ss])
        for k, c in enumerate(ss):                        # three castings in turn: one shape, upside down, mirrored
            seg = [(5 - a, b, 5 - c_, d) if k % 3 == 2 else (a, 4 - b, c_, 4 - d) if k % 3 else (a, b, c_, d) for a, b, c_, d in VENT]
            m.fret(wf, c - w / 2, 9.9, 6, 5, 0.22, 0.25, 0.08, 0.05, seg, 0.0, 0.12, "khaki")
    m.quad(WF((HU, HV), (HU, -HV)), 0, 2 * HV, 4.6, HALL, 0, "cream")
    lid(m, HU, 8.5, -HV, HV, HALL, (0.35, 0, 0.35, 0.35), ((-18.0, 0), (8.5, 0), 11.45), top="roofwhite")
    z = lambda u, v: 10.7 + 0.75 * (HV + 0.35 - abs(v)) / (HV + 0.35)  # noqa: E731
    for q in ((-16.5, 6.5, 0.5, 8.3), (-20.7, -16.5, 6.95, 8.3), (-18.6, -16.5, 5.65, 6.95), (-16.5, 6.5, -7.9, -1.4), (-20.7, -16.5, -7.9, -6.55)):
        solar(m, *q, z)
    m.box(8.5, 15.45, -HV, HV, 9.0, STAGE, "cream", skip="TB")
    lid(m, 8.5, 15.45, -HV, HV, STAGE, (0.3, 0.3, 0.35, 0.35), ((12.0, -8.0), (12.0, 8.0), 13.3))


def back(m):
    two = [(1.1, 3.5, 5), (5.3, 7.7, 5)]
    n = WF((2.22, 32.75), (2.22, 14.28))
    s = WF((2.3, -14.12), (2.3, -32.82))
    for a, b, u in ((14.28, HV, 2.22), (-HV, -14.12, 2.3)):     # over the aisle roofs
        m.quad(WF((u, a), (u, b)), 0, a - b, 4.7, BACK, 0, "cream")
    facade(m, n, LOW, BACK, [(8.85, two, 7)], seed=7)
    facade(m, s, LOW, BACK, [(9.3, two, 7)], seed=8)
    N, S = WF((21.32, 32.75), (2.22, 32.75)), WF((2.3, -32.82), (21.36, -32.82))
    end = lambda d: [(x, 1.05, a, b, r) for x in (1.95, 5.15, d, 13.95, 17.15) for a, b, r in two if not (x == d and a < 2)]  # noqa: E731
    facade(m, N, LOW, BACK, wins=end(8.42), doors=[(8.42, 1.8, 0.05)], seed=9)
    facade(m, S, LOW, BACK, wins=end(10.6), doors=[(10.6, 1.8, 0.34)], seed=10)
    e = WF((21.34, -32.82), (21.34, 32.75))
    cs = [1.6 + 3.2 * k for k in range(20)]
    gap = lambda x: 25.0 < x < 30.2                       # link to the annex  # noqa: E731
    facade(m, e, LOW, BACK, wins=[(x, 1.05, a, b, r) for x in cs if not gap(x) for a, b, r in two], doors=[(44.8, 1.8, 0.16)], seed=11)
    m.wbox(e, 42.7, 46.8, 0.0, 1.65, 2.85, 3.0, "concrete", skip="K")
    R = 12.6                                              # ridge
    lid(m, 2.26, 21.34, -32.8, 32.75, BACK, (0.2, 0.2, 0.2, 0.2), ((R, -26.0), (R, 26.0), 9.85))
    z = lambda u, v: 9.2 + 0.65 * ((u - 2.06) / (R - 2.06) if u < R else (21.54 - u) / (21.54 - R))  # noqa: E731
    for q in ((3.65, 12.05, 20.0, 31.9), (14.25, 20.45, 17.4, 31.8), (3.65, 12.2, -31.3, -11.7), (14.25, 20.45, -31.3, -10.2)):
        solar(m, *q, z)


def model(m):
    portico(m)
    porch(m)
    wings(m)
    hall(m)
    back(m)


# ----------------------------------------------------------------------------------------------- collision
def collision():
    ring = [(FRONT, PV), (FRONT, OPEN), (DOOR, OPEN)]
    for v0, v1 in BLADES:
        ring += [(DOOR, v1), (FRONT + 0.04, v1), (FRONT + 0.04, v0), (DOOR, v0)]
    ring += [(DOOR, -OPEN), (FRONT, -OPEN), (FRONT, -PV), (-28.24, -PV), (-28.24, -19.2), (-12.08, -19.2), (-12.08, -14.12), (2.3, -14.12), (2.3, -32.82),
             (21.36, -32.82), (21.32, 32.75), (2.22, 32.75), (2.22, 14.28), (-12.12, 14.28), (-12.12, 19.21), (-28.27, 19.21), (-28.27, PV)]
    return [ring]


def structure():
    box = lambda a, b, c, d: [(a, c), (b, c), (b, d), (a, d)]  # noqa: E731
    floors = [{"id": "porch", "ring": box(EDGE, DOOR, -STAIR_V, STAIR_V), "y": PORCH}]
    walls = []
    for sg, side in ((1, "north"), (-1, "south")):
        for k in range(2):
            floors.append({"id": "%s-steps-%d" % (side, k + 1), "ring": box(EDGE - TREAD * (k + 1), EDGE - TREAD * k, *sorted((sg * CHEEK, sg * STAIR_V))),
                           "y": PORCH - RISER * (k + 1), "riser": RISER})
        a, b, c = sg * (RAMP_W - 0.1), sg * CHEEK, CHEEK_U
        walls += [(EDGE + 0.35, a, c, a, -0.5, 1.22), (EDGE + 0.2, b, c, b, -0.5, 1.0), (c, a, c, b, -0.5, 1.0), (EDGE + 0.35, a, EDGE + 0.2, b, -0.5, 1.22)]
        a, b = sg * STAIR_V, sg * END_V
        walls += [(FRONT, a, -31.2, a, -0.5, 1.22), (-31.2, a, -31.2, b, -0.5, 1.0), (-31.2, b, FRONT, b, -0.5, 1.0)]
    floors.append({"id": "ramp", "ring": box(RAMP_U, EDGE, -RAMP_W, RAMP_W), "slope": ((EDGE, 0), PORCH, (RAMP_U, 0), RAMP_Z)})
    return {"floors": floors, "walls": walls}


VIEWS = {
    "front": (-46, 0, 1.7, -28, 0, 4.4, 32, 235, 35),
    "from_7th_street": (-62, -34, 1.7, -20, 0, 5.0, 32, 250, 32),
    "doors_eye_height": (-37.5, 1.5, 1.7, -27, 0, 2.9, 22, 250, 30),
    "north_side": (-34, 48, 1.7, -8, 10, 5.0, 28, 270, 35),
    "back_from_east": (62, 45, 1.7, 14, 0, 5.0, 28, 100, 35),
    "roof": (-60, -45, 48, 0, 0, 3, 30, 235, 40),
}


if __name__ == "__main__":
    kit.build("music_building", 25774728, model, specs(), SWATCH, FAR, HERE, collision(), structure(), VIEWS)
    fr = footprint.building(25774728)["frame"]
    for what, u, v, z in [("7th Street door %d" % (i + 1), DOOR, v, PORCH) for i, v in enumerate(BAYS)] + [
            ("north end door", 12.9, 32.75, 0.05), ("south end door", 12.9, -32.82, 0.34), ("east door", 21.34, 11.98, 0.16)]:
        print("[door] %s: (x, z) = (%.1f, %.1f), floor %.2f" % ((what,) + fr.grid_to_game(u, v) + (z - 0.5,)))
