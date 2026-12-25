"""Hugh Gillis Hall (w25774784), 1954: node tools/blender.mjs blender/landmarks/hugh_gillis_hall/build.py [-- --keep-tex --preview all]
Writes textures, .blend, both GLBs, override.json, structure.json, dims.json. Grid frame: u toward 59 deg, v toward 329 deg.
Sources: footprint and lidar (roof boxes, ledges, hoods and sills on every side), street photo 2017, lawn photo about 1960."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.modules.setdefault("build_hgh", sys.modules[__name__])

import fifties as K  # noqa: E402
from fifties import WF, Hole, Kit  # noqa: E402

NAME, OSM_ID = "hugh_gillis_hall", 25774784
SPEC = {"stucco": ("stucco", "#dcdfdf"), "facing": ("smooth", "#d3d8da"), "panel": ("panel", None), "roof": ("smooth", "#c9c9c5"), "concrete": ("smooth", "#b5b0a4"), "atlas": ("atlas", None)}
FAR = {"stucco": "whitewall", "facing": "whitewall", "roof": "roofS", "concrete": "soffit"}
Z0, FLOOR, LEDGE, SILL2, HEAD2, TOP = -1.2, 0.20, 5.95, 7.2, 8.85, 10.1
STEPS_N = (-3.4, 3.0, 32.45, 0.33)            # north door: landing from u to u, out to v, tread

# outside corners, counter-clockwise
S0, S1 = (-23.58, -27.8), (21.85, -27.8)
RING = [(-26.66, -31.23), (-23.58, -31.23), S0, S1, (21.85, -31.2), (30.74, -31.2), (30.74, -27.8), (31.45, -27.8), (31.45, -17.6), (32.63, -17.6), (32.63, 2.7), (31.37, 2.7),
        (31.37, 22.16), (34.88, 22.16), (34.88, 31.4), (31.34, 31.4), (31.34, 30.65), (-22.91, 30.65), (-22.91, 31.46), (-26.64, 31.46), (-26.64, 22.26), (-23.4, 22.26), (-23.4, 0.2)]
RECESS = (-21.6, -17.6, 28.0)                 # open recess beside the north-west block: u, u, back wall v
DOOR_N = (-1.25, 0.95)
SLOT = (0.4, 3.3)                             # glazed slot in the south-east block, along its south face
DOOR_S = (7.0, 8.9)                           # along the south wall
DOOR_E = (42.6, 44.5)                         # along the east wall, counted from v = -27.8

DOORS = [("street front", (sum(DOOR_N) / 2, 30.65), (0, 1), 1.9, FLOOR, "photo"), ("south-east block, lawn side", (21.85 + sum(SLOT) / 2, -31.2), (0, -1), 1.9, FLOOR, "photo"),
         ("lawn side", (-23.58 + sum(DOOR_S) / 2, -27.8), (0, -1), 1.9, FLOOR, "campus map"), ("east side", (31.37, -27.8 + sum(DOOR_E) / 2), (1, 0), 1.9, 0.05, "campus map"),
         ("recess on the street", (-19.6, 28.0), (0, 1), 1.9, -0.42, "guess"), ("stage door, west", (-41.2, -19.9), (-1, 0), 1.8, -0.05, "campus map"), ("stage door, south", (-29.1, -22.28), (0, -1), 1.0, 0.19, "campus map"), ("loading door", (-34.0, -22.28), (0, -1), 3.4, 0.0, "guess")]
GUESSED = ["window layout of the east side (hood, sills and heads are lidar)", "west side: glazing inside the lidar frame", "doors on the east, in the recess and at the loading yard", "red-brown colour of the two southern blocks (white in 1960, the street blocks are red-brown today)", "lettering", "landing at the street door"]
COLLISION = [[(-26.66, -31.23), (-23.58, -31.23), S0, S1, (21.85, -31.2), (30.74, -31.2), (30.74, -27.8), (31.45, -27.8), (31.45, -17.6), (32.63, -17.6), (32.63, 2.7), (31.37, 2.7), (31.37, 22.16), (34.88, 22.16),
              (34.88, 31.4), (31.34, 31.4), (31.34, 30.65), (RECESS[1], 30.65), (RECESS[1], RECESS[2]), (RECESS[0], RECESS[2]), (RECESS[0], 30.65), (-22.91, 30.65), (-22.91, 31.46), (-26.64, 31.46), (-26.64, 22.26), (-23.4, 22.26),
              (-23.4, 3.4), (-36.7, 3.4), (-36.7, 0.2), (-41.7, 0.2), (-41.7, -18.3), (-41.2, -18.3), (-41.2, -22.28), (-26.66, -22.28)]]
PAVED = [(-75, 75, 40, 75), (-5, 5, 30, 40), (33, 45, -60, 40), (-75, 75, -46, -40), (-24, -15, 28, 40), (22, 33, -40, -31), (-18, -14, -42, -27)]
VIEWS = {"lawn": ((-22, -50, 1.9), (8, -28, 4.6), 30, (200, 42)), "lawn_block": ((13, -45, 1.8), (24, -30, 4.4), 28, (215, 40)), "street": ((-44, 58, 1.9), (0, 30, 4.4), 30, (300, 35)),
         "street_door": ((-7, 41, 1.7), (-0.5, 30.6, 2.6), 26, (320, 40)), "east": ((47, 34, 1.8), (32, 2, 4.6), 26, (70, 38)), "west": ((-46, 34, 1.8), (-24, 8, 5), 24, (290, 38)), "above": ((60, -80, 48), (-2, 0, 5), 34, (190, 45)),
         "southwest": ((-46, -48, 1.8), (-24, -26, 5), 24, (215, 40)), "window": ((8, -34, 1.7), (12, -27.8, 2.9), 24, (190, 45))}


def band(m, f, s0, s1, bays, sash=2, zt=TOP):
    """The upper floor: white facing panels between fins, one ribbon of windows, a ledge below."""
    h = Hole(s0 + .05, s1 - .05, SILL2, HEAD2)
    m.wall(f, LEDGE, zt, "facing", [h], s0, s1, out=.03)
    m.wbox(f, s0, s1, -.02, .12, LEDGE - .10, LEDGE + .04, "facing", skip="K")
    m.window(f, h, -.07, bays * sash, "alu", rows=(), reveal="facing", wall=.03, fw=.05)
    if m.lod:
        return
    w = (s1 - s0) / bays
    for i in range(bays + 1):
        s = s0 + w * i
        m.bar(f, max(s0, s - .035), min(s1, s + .035), LEDGE + .04, zt - .16, .03, .12, "white", "KTB")
        if i < bays:
            for z0, z1 in ((LEDGE + .04, SILL2), (HEAD2, zt - .16)):
                m.bar(f, s + w / 2 - .012, s + w / 2 + .012, z0, z1, .03, .042, "alu", "KTB")
    m.wbox(f, s0, s1, .03, .13, zt - .16, zt, "white", skip="K")
    m.wbox(f, s0 + .05, s1 - .05, .03, .07, SILL2 - .05, SILL2, "white", skip="K")


def small(m, f, centers, z0=1.35, z1=3.45, w=1.10, sill=True):
    hs = [Hole(c - w / 2, c + w / 2, z0, z1) for c in centers]
    for h in hs:
        m.window(f, h, -.13, 1, "white", rows=(.25, .5, .75), reveal="stucco", fw=.06, bar=.03)
    if sill and hs:
        m.wbox(f, hs[0].s0 - .15, hs[-1].s1 + .15, 0, .09, z0 - .11, z0, "facing", skip="K")
    return hs


def big(m, f, s0, s1, z0=1.30, z1=4.15, n=5, hood=.46):
    h = Hole(s0, s1, z0, z1)
    m.window(f, h, -.12, n, "white", rows=(.25, .5, .75), sub=2, reveal="stucco", fw=.09, bar=.035)
    m.wbox(f, s0 - .3, s1 + .3, 0, hood, z1 + .03, z1 + .16, "facing", skip="K")
    m.wbox(f, s0 - .08, s1 + .08, 0, .08, z0 - .10, z0, "facing", skip="K")
    return h


def vents(m, f, s0, s1, z=.42, step=4.78):
    s = s0
    while s < s1:
        m.grille(f, s, s + .5, z, z + .2)
        s += step


def build(lod):
    m = Kit(NAME, lod)
    f = lambda a, b: WF(a, b)                                    # noqa: E731
    seg = {i: f(RING[i], RING[(i + 1) % len(RING)]) for i in range(len(RING))}

    def panel(w, holes=(), z0=Z0, z1=TOP, s0=0.0, s1=None):
        L = (w.L if s1 is None else s1) - s0
        m.wall(w, z0, z1, "panel", holes, s0, s1, panel=(max(1, round(L / 1.2)), TOP))

    # ---- red-brown blocks: south-west pier, south-east block, north-east block, north-west block
    for i in (0, 1, 3, 5, 12, 14, 15, 17, 18, 19, 20):
        panel(seg[i])
    w = seg[4]                                                   # lawn face of the south-east block: slot with door and window
    h = Hole(SLOT[0], SLOT[1], Z0, 9.5)
    panel(w, [h])
    m.reveal(w, h, 0, -.55, "facing", skip="B")
    b = w.shifted(-.55)
    d, up = Hole(SLOT[0] + .35, SLOT[1] - .35, FLOOR, 3.05), Hole(SLOT[0] + .35, SLOT[1] - .35, 6.9, 8.95)
    m.wall(b, Z0, 9.5, "facing", [d, up], SLOT[0], SLOT[1])
    m.door(b, d, -.08, reveal="facing")
    m.window(b, up, -.08, 2, "alu", rows=(.3,), reveal="facing")
    m.wbox(w, SLOT[0], SLOT[1], -.55, .9, Z0, FLOOR, "concrete", skip="K")
    m.text(w, 4.05, 3.35, "HUGH GILLIS HALL", .30, "letter", out=.015)
    m.lamp(b, (SLOT[0] + SLOT[1]) / 2, 3.3)
    w = seg[13]                                                  # east face of the north-east block: a tall slot of glass
    h = Hole(.5, 2.4, 1.1, 9.2)
    panel(w, [h])
    m.window(w, h, -.2, 2, "alu", rows=(.17, .34, .51, .68, .85), reveal="facing", pics=(("stair", .5), ("dark1", .5)))

    # ---- lawn side
    w = seg[2]
    hs = [Hole(*DOOR_S, FLOOR, 2.75)]
    hs += small(m, w, [2.2, 3.8, 5.4]) + small(m, w, [11.2, 12.8, 14.4, 15.95, 17.5])
    hs += [big(m, w, 20.5, 26.9), big(m, w, 29.2, 35.5), big(m, w, 38.0, 44.4)]
    m.wall(w, Z0, LEDGE, "stucco", hs)
    m.door(w, hs[0], -.22, reveal="stucco")
    m.wbox(w, DOOR_S[0] - .45, DOOR_S[1] + .45, 0, 1.5, 2.95, 3.1, "facing", skip="K")
    m.wbox(w, DOOR_S[0] - .3, DOOR_S[1] + .3, -.22, 1.2, Z0, FLOOR, "concrete", skip="K")
    m.lamp(w, DOOR_S[1] + .9, 2.5)
    band(m, w, 0, w.L, 19)
    vents(m, w, 10.4, 45)

    # ---- east side, three planes: hoods at 4.15, sills at 1.1 and 6.85 in the lidar
    for i, bays in ((7, 4), (9, 8), (11, 8)):
        w = seg[i]
        band(m, w, 0, w.L, bays)
        if i == 7:
            hs = [big(m, w, .9, 8.9, 1.15, 4.0, 6, .5)]
        elif i == 9:
            hs = [big(m, w, .9, 9.75, 1.15, 4.0, 7, .6), big(m, w, 10.55, 19.4, 1.15, 4.0, 7, .6)]
        else:
            o = DOOR_E[0] - 30.5
            d = Hole(o, o + 1.9, .05, 2.6)
            hs = [big(m, w, 1.4, 9.2, 1.15, 4.0, 6, .5), d] + small(m, w, [15.4, 17.0, 18.4], 1.25)
            m.door(w, d, -.22, reveal="stucco")
            m.wbox(w, o - .4, o + 2.3, 0, 1.3, 2.8, 2.94, "facing", skip="K")
            m.wbox(w, o - .3, o + 2.2, -.22, 1.1, Z0, .05, "concrete", skip="K")
            m.lamp(w, o + 2.8, 2.4)
        m.wall(w, Z0, LEDGE, "stucco", hs)
    for i in (6, 8, 10):
        m.wall(seg[i], Z0, TOP, "stucco")
    m.pipe(seg[11], .25, -.2, 9.9, "white")
    m.pipe(seg[7], .25, -.1, 9.9, "white")

    # ---- street front
    w = seg[16]
    s = lambda u: 31.34 - u                                      # noqa: E731
    band(m, w, 0, w.L, 18)
    rs = (s(2.6), s(-2.6))
    d = Hole(s(DOOR_N[1]), s(DOOR_N[0]), FLOOR, 3.1)
    rec = Hole(s(RECESS[1]), s(RECESS[0]), Z0, 3.2)
    hs = small(m, w, [2.95 + 1.58 * i for i in range(16)], 1.40, 3.45, 1.02) + small(m, w, [36.1 + 1.58 * i for i in range(8)], 1.40, 3.45, 1.02)
    m.wall(w, Z0, LEDGE, "stucco", [q for q in hs if q.s1 < rs[0]], 0, rs[0])
    m.wall(w, Z0, LEDGE, "stucco", [q for q in hs if q.s0 > rs[1]] + [rec], rs[1], w.L)
    m.wall(w, Z0, LEDGE, "panel", [d], rs[0], rs[1], out=.02, panel=(4, TOP))
    m.door(w, d, -.45, frame="redframe", leaf="greydoor", wall=.02, reveal="redwall")
    m.lamp(w, rs[0] + 1.0, 3.3)
    m.reveal(w, rec, 0, RECESS[2] - 30.65, "stucco", skip="B")
    b = WF((RECESS[1], RECESS[2]), (RECESS[0], RECESS[2]))
    d = Hole(1.05, 2.95, -.42, 1.75)
    m.wall(b, Z0, 3.2, "redwall", [d])
    m.door(b, d, -.1, frame="redframe", leaf="redwall", solid=True, reveal="redwall")
    m.wbox(b, 0, b.L, -.1, 2.6, Z0, -.42, "concrete", skip="KLR")
    # landing and steps
    a0, a1, v1, run = STEPS_N
    k = 4
    rise = (FLOOR + .48) / k
    m.box(a0, a1, 30.2, v1, Z0, FLOOR, "concrete", skip="SB")
    for i in range(1, k):
        m.box(a0, a1, v1 + run * (i - 1), v1 + run * i, Z0, FLOOR - rise * i, "concrete", skip="SB")
    if not lod:
        for u in (a0 + .08, a1 - .08):
            p = [(u, 30.75, FLOOR + .92), (u, v1, FLOOR + .92), (u, v1 + run * (k - 1), FLOOR + .92 - rise * (k - 1)), (u, v1 + run * (k - 1) + .3, FLOOR + .92 - rise * (k - 1))]
            for q0, q1 in zip(p[:-1], p[1:]):
                m.cyl(q0, q1, .021, "rail", n=6, caps=True)
            for (q, zb) in ((p[0], FLOOR), (p[1], FLOOR), (p[2], -.9)):
                m.cyl((q[0], q[1], zb), q, .021, "rail", n=6)

    # ---- west side: blank walls, one wide window in a sloping frame (all lidar), the hall behind the stage, two low yards
    w = seg[21]
    zt = 9.85
    h = Hole(7.1, 16.4, 1.35, 6.45)
    m.wall(w, Z0, zt, "stucco", [h])
    m.wall(w, zt, TOP, "stucco", (), 0, 5.4)
    m.window(w, h, -.25, 6, "alu", rows=(.2, .4, .6, .8), reveal="stucco", fw=.08)
    for z0, z1 in ((6.55, .45), (1.05, .28)):
        for sg, dz in ((1, .16), (-1, 0.0)):
            m.poly([w.P(6.7, z0 + dz + z1, 0), w.P(16.8, z0 + dz + z1, 0), w.P(16.8, z0 + dz, 1.2), w.P(6.7, z0 + dz, 1.2)], "facing", (0, 0, sg))
        m.poly([w.P(6.7, z0, 1.2), w.P(16.8, z0, 1.2), w.P(16.8, z0 + .16, 1.2), w.P(6.7, z0 + .16, 1.2)], "facing", w.n3())
        for q, sg in ((6.7, -1), (16.8, 1)):
            m.poly([w.P(q, z0, 1.2), w.P(q, z0 + .16, 1.2), w.P(q, z0 + .16 + z1, 0), w.P(q, z0 + z1, 0)], "facing", K.mul(w.d3(), sg))
    n = f((-16.3, 0.2), (-41.7, 0.2))
    m.wall(n, Z0, 11.2, "stucco", (), 7.1)
    ws = f((-41.7, 0.2), (-41.7, -18.3))
    m.wall(ws, Z0, 11.2, "stucco")
    m.wall(f((-41.7, -18.3), (-26.66, -18.3)), Z0, 11.2, "stucco")
    m.wall(f((-26.66, -18.3), (-26.66, -22.28)), Z0, TOP, "stucco")
    panel(f((-26.66, -22.28), (-26.66, -31.23)))
    a = f((-23.4, 3.4), (-36.7, 3.4))
    m.wall(a, Z0, 4.5, "stucco")
    m.wall(f((-36.7, 3.4), (-36.7, 0.2)), Z0, 4.5, "stucco")
    ws = f((-41.2, -18.3), (-41.2, -22.28))
    d = Hole(.7, 2.5, -.05, 2.15)
    m.wall(ws, Z0, 4.5, "stucco", [d])
    m.door(ws, d, -.12, 2, solid=True, reveal="stucco")
    m.lamp(ws, 1.6, 2.6)
    a = f((-41.2, -22.28), (-26.66, -22.28))
    d1, d2 = Hole(5.5, 8.9, .0, 3.3), Hole(11.6, 12.6, .19, 2.32)
    m.wall(a, Z0, 4.5, "stucco", [d1, d2])
    m.reveal(a, d1, 0, -.2, "stucco")
    m.quad(a, d1.s0, d1.s1, d1.z0, d1.z1, -.2, "unit")
    if not lod:
        for i in range(1, 22):
            m.bar(a, d1.s0, d1.s1, .15 * i - .01, .15 * i + .01, -.2, -.185, "greydoor", "KLR")
    m.door(a, d2, -.12, 1, solid=True, reveal="stucco")
    m.lamp(a, 10.2, 2.7)

    # ---- roofs
    r, st = "roof", "stucco"
    m.roofs([(-23.4, 31.37, -27.8, 30.65, TOP - .06, r, st), (-26.66, -23.4, -31.23, -18.3, TOP - .06, r, st), (-23.58, -23.4, -31.23, -27.8, TOP - .06, r, st), (21.85, 30.74, -31.2, -27.8, TOP - .06, r, st),
             (31.37, 31.45, -27.8, 2.7, TOP - .06, r, st), (31.45, 32.63, -17.6, 2.7, TOP - .06, r, st), (31.34, 34.88, 22.16, 31.4, TOP - .06, r, st), (-26.64, -22.91, 22.26, 31.46, TOP - .06, r, st),
             (-23.4, -15.0, 2.2, 16.86, 9.25, r, st), (-15.0, 12.4, 2.2, 21.6, 9.25, r, st), (-3.55, 8.6, -18.35, -2.25, 8.35, r, st), (13.2, 22.3, -2.3, 12.2, 12.95, r, st),
             (-41.7, -16.2, -18.3, 0.2, 11.2, r, st), (-16.2, -3.55, -18.35, 2.2, 18.8, r, st), (-41.2, -26.66, -22.28, -18.3, 4.5, r, st), (-36.7, -23.4, 0.2, 3.4, 4.5, r, st)])
    ridge = 11.75                                                # the hall behind the stage has a very low gable
    for v0, v1 in ((-18.3, -9.05), (0.2, -9.05)):
        m.poly([(-41.7, v0, 11.2), (-16.2, v0, 11.2), (-16.2, v1, ridge), (-41.7, v1, ridge)], r, (0, 0, 1))
    m.poly([(-41.7, 0.2, 11.2), (-41.7, -18.3, 11.2), (-41.7, -9.05, ridge)], st, (-1, 0, 0))
    m.coping([(-26.66, -18.3)] + RING, TOP + .04, "coping", h=.08, closed=False)
    m.coping([(-41.7, -18.3), (-16.2, -18.3), (-16.2, 0.2), (-41.7, 0.2)], 11.3, "coping", h=.12, w=.2)
    m.coping([(-41.2, -22.28), (-26.66, -22.28), (-26.66, -18.3), (-41.2, -18.3)], 4.56, "coping", h=.08)
    m.coping([(-36.7, 0.2), (-23.4, 0.2), (-23.4, 3.4), (-36.7, 3.4)], 4.56, "coping", h=.08)
    st4 = [(-16.2, -18.35), (-3.55, -18.35), (-3.55, 2.2), (-16.2, 2.2)]
    m.prism(st4, 18.75, 19.22, "stucco")
    inner = [(-15.95, -18.1), (-3.8, -18.1), (-3.8, 1.95), (-15.95, 1.95)]
    for i in range(4):
        q0, q1 = inner[i], inner[(i + 1) % 4]
        m.poly([(*q0, 18.8), (*q1, 18.8), (*q1, 19.22), (*q0, 19.22)], "stucco", (-WF(q0, q1).n[0], -WF(q0, q1).n[1], 0))
    m.coping(st4, 19.3, "coping", w=.3, h=.09)
    m.coping([(13.2, -2.3), (22.3, -2.3), (22.3, 12.2), (13.2, 12.2)], 13.02, "coping", h=.09)
    if not lod:                                                  # rooftop units seen in the lidar and from above
        for u, v, a, b, z, t in ((-9.9, -5.6, 2.0, 2.0, 18.8, 19.65), (-9.9, -10.4, 2.0, 2.0, 18.8, 19.65), (1.2, -10, 3.4, 5.0, 8.35, 9.6), (5.6, -13, 1.2, 1.2, 8.35, 9.9), (-18, 14, 1.0, 1.0, 9.25, 11.1), (6, 0.6, 1.4, 1.2, 9.25, 10.6)):
            m.box(u - a / 2, u + a / 2, v - b / 2, v + b / 2, z, t, "unit", skip="B")
    return m


def structure(game, base):
    a0, a1, v1, run = STEPS_N
    rise = (FLOOR + .48) / 4
    y = lambda z: round(base + z, 2)                             # noqa: E731
    q = lambda u, v: game((u, v))                                # noqa: E731
    e = v1 + 3 * run
    mid = (a0 + a1) / 2
    return {"floors": [{"id": "street_landing", "ring": [q(a0, 30.66), q(a1, 30.66), q(a1, v1), q(a0, v1)], "y": y(FLOOR)},
                       {"id": "street_steps", "ring": [q(a0, v1), q(a1, v1), q(a1, e), q(a0, e)], "riser": round(rise, 3), "slope": [*q(mid, v1), y(FLOOR), *q(mid, e), y(FLOOR - 3 * rise)]},
                       {"id": "recess", "ring": [q(RECESS[0], RECESS[2]), q(RECESS[1], RECESS[2]), q(RECESS[1], 30.6), q(RECESS[0], 30.6)], "y": y(-.42)}],
            "walls": [[*q(u, 30.7), *q(u, e), y(-.5), y(FLOOR + .92)] for u in (a0 + .08, a1 - .08)], "blocks": []}


if __name__ == "__main__":
    K.run(sys.modules[__name__])
