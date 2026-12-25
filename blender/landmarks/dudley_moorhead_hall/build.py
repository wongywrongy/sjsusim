"""Dudley Moorhead Hall and the Instructional Resources Center (w25774770), 1957:
node tools/blender.mjs blender/landmarks/dudley_moorhead_hall/build.py [-- --keep-tex --preview all]
Writes the .blend, both GLBs, override.json and dims.json. The kit and the textures are shared with ../hugh_gillis_hall.
Grid frame: u toward 59 deg, v toward 329 deg. Three storeys of ribbon windows between projecting slabs; louvres hang from
the slabs on the west and south sides only. Sources: footprint, lidar (slabs, walls behind them, louvres), four photos."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hugh_gillis_hall"))

import fifties as K  # noqa: E402
from fifties import WF, Hole, Kit  # noqa: E402

NAME, OSM_ID = "dudley_moorhead_hall", 25774770
SPEC = {"ochre": ("stucco", "#a58560"), "ochreb": ("block", "#a58560"), "brown": ("block", "#6f5847"), "cream": ("stucco", "#c3b8a6"), "trim": ("smooth", "#d9d0be"),
        "roof": ("smooth", "#a6a8a3"), "concrete": ("smooth", "#a9a396"), "atlas": ("atlas", None)}
FAR = {"ochre": "ochreS", "ochreb": "ochreS", "brown": "signbrown", "cream": "creamS", "trim": "creamS", "roof": "roofS", "concrete": "soffit"}
Z0, FLOOR, TOP, T = -1.0, 0.10, 10.7, 0.22
SLABS = (3.6, 7.1, TOP)                                          # tops of the two slabs and the roof, lidar
FLOORS = (FLOOR, 3.6, 7.1)

# walls behind the slabs, counter-clockwise
CORE = [(-24.45, 19.19), (-24.45, -30.4), (-6.95, -30.4), (-6.95, -23.6), (-3.25, -23.6), (-3.25, -30.1), (26.8, -30.1), (26.8, -29.63), (32.2, -29.63), (32.2, -20.78), (26.8, -20.78), (26.8, -14.0),
        (-3.0, -14.0), (-3.0, -12.6), (-6.55, -12.6), (-6.55, 12.1), (32.6, 12.1), (32.6, 19.5), (36.42, 19.5), (36.42, 28.16), (32.6, 28.16), (32.6, 28.5), (-24.45, 28.5), (-24.45, 27.79), (-27.75, 27.79), (-27.75, 19.19)]
WEST, S_DMH, SLOT_W, SLOT_B, SLOT_E, S_IRC, STEP, ST_S, ST_E, ST_N, E_IRC, N_IRC, LINK_E, LINK_N, COURT_W, COURT_N, E_END, NE_S, NE_E, NE_N, NE_X, NORTH, NW_X, NW_N, NW_W, NW_S = range(26)
SLAB_DMH = [(-25.48, -31.5), (-7.0, -31.5), (-7.0, -12.6), (-5.0, -12.6), (-5.0, 11.17), (32.5, 11.17), (32.5, 29.8), (-23.98, 29.86), (-23.98, 27.79), (-24.45, 27.79), (-24.45, 19.19), (-25.48, 19.19)]
SLAB_IRC = [(-3.2, -31.54), (28.22, -31.54), (28.22, -29.63), (26.8, -29.63), (26.8, -20.78), (28.18, -20.78), (28.16, -12.62), (-7.0, -12.62), (-7.0, -23.54), (-3.2, -23.54)]
STAIRS = {"nw": [(-27.75, 19.19), (-24.45, 19.19), (-24.45, 27.79), (-27.75, 27.79)], "ne": [(32.6, 19.5), (36.42, 19.5), (36.42, 28.16), (32.6, 28.16)], "irc": [(26.8, -29.63), (32.2, -29.63), (32.2, -20.78), (26.8, -20.78)]}
BOX = (13.2, 16.5, -14.0, -11.3, 3.38)                           # brown screen by the drive, under the slab
PILLAR = (3.5, 5.1, -10.4, -8.7, 4.6)

DOORS = [("west stair", (-27.75, 20.75), (-1, 0), 2.0, FLOOR, "photo"), ("IRC stair", (32.2, -21.95), (1, 0), 1.8, FLOOR, "photo"), ("IRC shopfront", (26.8, -16.1), (1, 0), 1.9, FLOOR, "photo"),
         ("slot between the halls", (-5.1, -23.6), (0, -1), 1.8, FLOOR, "campus map"), ("east stair", (36.42, 21.05), (1, 0), 2.0, FLOOR, "guess, mirrors the west stair"),
         ("courtyard", (-6.55, -1.0), (1, 0), 1.9, FLOOR, "guess"), ("IRC drive", (-1.2, -14.0), (0, 1), 1.0, FLOOR, "photo, position about 1 m")]
GUESSED = ["east stair block copies the west one", "courtyard side below the first slab: door and grilles", "San Fernando side: window rhythm copied from the west side (trees hide it in every photo)", "plant room cladding", "inside of the slot between the halls"]
FIN = (32.14, 32.63, 11.13, 12.1)                                # end wall reaches the slab edge on the court side
COLLISION = [CORE, [(FIN[0], FIN[2]), (FIN[1], FIN[2]), (FIN[1], FIN[3]), (FIN[0], FIN[3])], [(PILLAR[0], PILLAR[2]), (PILLAR[1], PILLAR[2]), (PILLAR[1], PILLAR[3]), (PILLAR[0], PILLAR[3])], [(BOX[0], BOX[2] - .2), (BOX[1], BOX[2] - .2), (BOX[1], BOX[3]), (BOX[0], BOX[3])]]
PAVED = [(27, 75, -40, 5), (-7, 75, -14, 8), (-75, 75, 33, 75), (-75, -27.8, 12, 27), (-7, -3, -45, -23), (36, 75, 15, 30), (-75, 75, -75, -40)]
VIEWS = {"west": ((-42, 34, 1.8), (-25, 14, 4.6), 26, (270, 32)), "west_long": ((-42, -42, 1.8), (-25, -14, 4.6), 26, (225, 38)), "west_door": ((-37, 24, 1.7), (-27.5, 19, 4.0), 22, (250, 35)),
         "irc": ((47, -9.5, 1.7), (28, -20, 4.4), 26, (20, 40)), "irc_door": ((41, -16, 1.7), (29, -21, 2.6), 26, (60, 40)), "court": ((28, 3, 1.7), (0, 4, 4.4), 22, (190, 42)), "south": ((34, -52, 1.8), (8, -30, 4.6), 24, (170, 42)),
         "north": ((52, 54, 1.8), (14, 29, 4.4), 26, (330, 40)), "above": ((62, -76, 46), (2, -2, 3), 34, (190, 45)), "louvres": ((-31, 6, 1.7), (-24.5, 13, 4.2), 20, (240, 40)), "slot": ((-5, -46, 1.7), (-5, -24, 3.8), 26, (170, 50))}


def ribbons(m, f, s0, s1, wall, frame, floors=(0, 1, 2), sill=1.0, head=.10, pane=1.2, others=(), s_wall=None, soffit=True):
    """A wall with one ribbon of windows per storey: tall fixed lights over small hoppers."""
    hs = []
    for k in floors:
        h = Hole(s0, s1, FLOORS[k] + sill, SLABS[k] - T - head)
        m.window(f, h, -.08, max(1, round((s1 - s0) / pane)), frame, rows=(.30,), alt=(.30,), reveal=wall, fw=.075, depth=.07)
        hs.append(h)
        if not m.lod:
            m.bar(f, s0 - .03, s1 + .03, h.z0 - .06, h.z0, 0, .05, frame)
    m.wall(f, Z0, TOP - .1, wall, hs + list(others), *(s_wall or ()))
    return hs


def louvres(m, a, b, rows=((3.38, 2.15), (6.88, 5.72), (10.48, 9.12))):
    """Screens under the slab edges, from a to b (outside on the right)."""
    f = WF(a, b)
    for z1, z0 in rows:
        m.louvres(f, .02, f.L - .02, z1, z0, -.05, "trim")


def stair_glass(m, f, s0, s1, door, frame, rows, split=.35, z1=9.85):
    """Full-height glass of a stair, door in the wider right-hand part. Returns the hole."""
    h = Hole(s0, s1, FLOOR, z1)
    sm = s0 + (s1 - s0) * split
    d = Hole(door[0], door[1], FLOOR, FLOOR + 2.2)
    m.reveal(f, h, 0, -.16, "ochreS", sill="soffit")
    zs = [FLOOR + 2.3 + (z1 - FLOOR - 2.3) * q for q in (0, *rows, 1)]
    if m.lod:
        for a, b in zip([FLOOR] + zs[:-1], zs):
            m.pane(f, s0, s1, a, b, -.16, "stair")
        return h
    m.pane(f, s0, d.s0, FLOOR, zs[0], -.16, "dark1")
    for i, (a, b) in enumerate(zip(zs[:-1], zs[1:])):
        m.pane(f, s0, sm, a, b, -.16, "stair" if i % 2 else "dark1", part=(0, 0, .4, 1))
        m.pane(f, sm, s1, a, b, -.16, "stair" if i % 3 else "light1")
        m.bar(f, s0, s1, a - .04, a + .04, -.16, -.07, frame, "KLR")
        if i % 2:                                                # hand rail of the stair behind the glass
            zr = a + (b - a) * .45
            m.bar(f, s0, s1, zr, zr + .035, -.16, -.14, "steel", "KLR")
    for s in (s0, sm - .035, s1 - .07):
        m.bar(f, s, s + .07, (zs[0] if s == sm - .035 else FLOOR), z1, -.16, -.06, frame, "KTB")
    m.bar(f, s0, s1, z1 - .07, z1, -.16, -.06, frame, "KLRT")
    m.bar(f, s0, s1, zs[0] - .10, zs[0] + .02, -.16, .10, frame)
    m.door(f, d, -.16, 2, "greydoor", "greydoor", glazed=(.12, .95), midrail=.50)
    return h


def build(lod):
    m = Kit(NAME, lod)
    W = [WF(CORE[i], CORE[(i + 1) % len(CORE)]) for i in range(len(CORE))]

    # ---- slabs and roofs
    for ring in (SLAB_DMH, SLAB_IRC):
        for z in SLABS[:2]:
            m.prism(ring, z - T, z, "trim", top="trim", bottom="trim")
        m.prism(ring, TOP - T, TOP, "trim", top="roof", bottom="trim")
    if not lod:                                                  # thin metal edge on the roof slab
        m.coping(SLAB_DMH, TOP + .07, "creamS", w=.14, h=.10, over=.03)
        m.coping(SLAB_IRC, TOP + .07, "creamS", w=.14, h=.10, over=.03)
    for k, ring in STAIRS.items():
        m.poly([(*q, TOP + .02) for q in ring], "roof", (0, 0, 1))
        m.coping(ring, TOP + .10, "creamS" if k == "irc" else "ochreS", w=.25, h=.14, over=.03)

    # ---- west side and the south end of Dudley Moorhead Hall
    ribbons(m, W[WEST], .75, W[WEST].L - .45, "ochreb", "redframe")
    louvres(m, (-25.48, 19.15), (-25.48, -31.5))
    ribbons(m, W[S_DMH], .45, W[S_DMH].L - .45, "ochreb", "redframe")
    louvres(m, (-25.48, -31.5), (-6.95, -31.5))
    if not lod:                                                  # condensers on the ground by the west wall
        for v in (14.6, 12.9, -3.0, -20.5):
            m.box(-25.15, -24.5, v - .5, v + .5, -.5, .72, "unit", skip="B")
            m.grille(WF((-25.15, v + .42), (-25.15, v - .42)), 0, .84, .02, .62, "dark", .012)

    # ---- the open slot between the two halls
    m.wall(W[SLOT_W], Z0, TOP - .1, "ochreb")
    d = Hole(.95, 2.75, FLOOR, 2.35)
    f = W[SLOT_B]
    hs = [d] + [Hole(.75, 2.95, FLOORS[k] + 1.0, SLABS[k] - T - .3) for k in (1, 2)]
    m.wall(f, Z0, TOP - .1, "cream", hs)
    m.door(f, d, -.12, 2, "redframe", "reddoor", reveal="creamS")
    for h in hs[1:]:
        m.window(f, h, -.08, 2, "redframe", rows=(.3,), reveal="creamS")
    m.lamp(f, 1.85, 2.6)
    m.wall(W[SLOT_E], Z0, TOP - .1, "brown")

    # ---- Instructional Resources Center: south, drive side, east end
    ribbons(m, W[S_IRC], .45, W[S_IRC].L - .45, "brown", "alu", sill=.95)
    louvres(m, (-3.25, -31.54), (28.22, -31.54))
    m.wall(W[STEP], Z0, TOP, "brown")
    f = W[N_IRC]
    s = lambda u: 26.8 - u                                       # noqa: E731
    hs = ribbons(m, f, .35, f.L - .4, "brown", "alu", floors=(1, 2), sill=.92, head=.32, others=[Hole(s(20.6), s(18.6), 1.5, 3.0), Hole(s(9.5), s(1.4), 1.5, 3.0), Hole(s(-.7), s(-1.7), FLOOR, 2.3)])
    m.window(f, Hole(s(20.6), s(18.6), 1.5, 3.0), -.08, 2, "alu", reveal="brown")
    m.window(f, Hole(s(9.5), s(1.4), 1.5, 3.0), -.08, 7, "alu", reveal="brown")
    m.door(f, Hole(s(-.7), s(-1.7), FLOOR, 2.3), -.1, 1, "redframe", "reddoor", solid=True, reveal="brown")
    m.text(f, .45, 2.42, "RICHARD B. LEWIS", .155, "letter", out=.012, thick=.022)
    m.text(f, .45, 2.16, "INSTRUCTIONAL RESOURCES CENTER", .155, "letter", out=.012, thick=.022)
    a, b, c, e, z = BOX
    m.box(a, b, c, e, Z0, z, "brown", skip="SB")
    f = W[E_IRC]
    up = [Hole(.3, 5.65, FLOORS[k] + .92, SLABS[k] - T - .32) for k in (1, 2)]
    shop, d = Hole(.3, 3.72, FLOOR + .85, 3.15), Hole(3.72, 5.65, FLOOR, 3.15)
    m.wall(f, Z0, TOP - .1, "brown", up + [shop, d])
    for h in up:
        m.window(f, h, -.08, 6, "alu", rows=(.32,), alt=(), reveal="brown", fw=.06)
    m.window(f, shop, -.08, 4, "redframe", rows=(.72,), reveal="brown", fw=.07, pics=(("dark1", .6), ("light1", .4)))
    m.door(f, d, -.10, 2, "redframe", "reddoor", top=2.2, glazed=(.10, .95), midrail=.45, reveal="redframe")

    # ---- IRC stair block: cream, blank to the east, glass to the north
    m.wall(W[ST_S], Z0, TOP, "cream")
    f = W[ST_E]
    d = Hole(6.95, 8.7, FLOOR, 2.4)
    m.wall(f, Z0, TOP, "cream", [d])
    m.door(f, d, -.14, 2, reveal="creamS", glazed=(.12, .95), midrail=.45)
    m.wbox(f, .02, 6.35, 0, .035, .35, 2.35, "terrazzo", skip="K")
    m.wbox(f, .5, 4.6, .035, .07, 1.35, 2.15, "signbrown", skip="K")
    m.text(f, 2.55, 1.88, "RICHARD B. LEWIS", .13, "letter", out=.075, thick=.02, center=True)
    m.text(f, 2.55, 1.55, "INSTRUCTIONAL RESOURCES CENTER", .13, "letter", out=.075, thick=.02, center=True)
    m.wbox(f, 5.1, 5.6, .035, .06, 1.45, 2.05, "bronze", skip="K")
    m.lamp(f, 6.3, 2.95, .42)
    m.wbox(f, 6.45, 6.68, 0, .02, 1.3, 1.55, "blueplate", skip="K")
    m.wbox(f, 6.7, 8.95, -.14, 1.3, Z0, FLOOR, "concrete", skip="K")
    f = W[ST_N]
    h = Hole(.72, 4.65, .42, 9.7)
    m.wall(f, Z0, TOP, "cream", [h])
    m.reveal(f, h, 0, -.14, "creamS")
    if lod:
        for k in range(3):
            m.pane(f, h.s0, h.s1, h.z0 + 3.093 * k, h.z0 + 3.093 * (k + 1), -.14, "stair")
    else:
        sm = h.s0 + (h.s1 - h.s0) * .68
        zs = (.42, 1.45, 2.75, 3.35, 3.75, 5.0, 6.2, 6.85, 7.2, 8.35, 9.7)
        kinds = ("screen", "stair", "light1", None, "screen", "stair", "dark1", None, "screen", "light1")
        for a, b, k in zip(zs[:-1], zs[1:], kinds):
            for s0, s1 in ((h.s0, sm), (sm, h.s1)):
                if k is None:
                    m.quad(f, s0, s1, a, b, -.11, "creamS")
                else:
                    m.pane(f, s0, s1, a, b, -.14, k)
            m.bar(f, h.s0, h.s1, b - .03, b + .03, -.14, -.05, "alu", "KLR")
        for q in (h.s0 + .03, sm, h.s1 - .03):
            m.bar(f, q - .035, q + .035, h.z0, h.z1, -.14, -.045, "alu", "KTB")
        m.bar(f, h.s0, h.s1, h.z0, h.z0 + .06, -.14, -.05, "alu", "KLR")

    # ---- the link and the courtyard sides of Dudley Moorhead Hall
    m.wall(W[LINK_E], Z0, TOP - .1, "cream")
    m.wall(W[LINK_N], Z0, TOP - .1, "cream")
    f = W[COURT_W]
    o = -1.0 + 12.6
    d = Hole(o - .95, o + .95, FLOOR, 2.45)
    ground = [Hole(.5, d.s0 - .8, 1.1, 3.28), Hole(d.s1 + .8, f.L - .5, 1.1, 3.28)]
    ribbons(m, f, .5, f.L - .5, "brown", "redframe", floors=(1, 2), others=[d, *ground])
    for h in ground:
        m.window(f, h, -.08, max(1, round((h.s1 - h.s0) / 1.2)), "redframe", rows=(.30,), reveal="brown", fw=.075, depth=.07)
    m.door(f, d, -.08, 2, "redframe", "reddoor", reveal="redframe")
    m.lamp(f, d.s1 + .5, 2.5)
    for k in (1, 2):
        for s in (3.4, 9.4, 15.4, 21.4):
            m.grille(f, s - .55, s + .55, FLOORS[k] + .30, FLOORS[k] + .78)
    f = W[COURT_N]
    ribbons(m, f, .5, f.L - .6, "brown", "redframe")
    for k in (0, 1, 2):
        for s in (5.6, 12.8, 20.0, 27.2, 34.4):
            m.grille(f, s - .55, s + .55, FLOORS[k] + .30, FLOORS[k] + .78)
    louvres(m, (-5.0, 11.17), (32.14, 11.17), ((3.38, 2.15), (6.88, 5.72)))
    louvres(m, (-5.0, 11.17), (8.8, 11.17), ((10.48, 9.12),))
    m.box(8.8, 32.14, 10.12, 11.2, TOP - T, TOP - .01, "trim", skip="")  # here the roof slab reaches a metre farther out
    louvres(m, (8.8, 10.12), (32.14, 10.12), ((10.48, 9.12),))

    # ---- ends, stair blocks, San Fernando Street side
    m.wall(W[E_END], Z0, TOP, "ochre")
    m.box(*FIN, Z0, TOP + .02, "ochre", skip="B")
    for i in (NE_S, NW_S, NE_N, NW_N, NE_X, NW_X):
        m.wall(W[i], Z0, TOP, "ochre")
    f = W[NW_W]
    h = stair_glass(m, f, 5.0, 8.05, (6.05, 7.98), "redframe", (.10, .30, .43, .60, .80))
    m.wall(f, Z0, TOP, "ochre", [h])
    m.text(f, .45, 2.95, "DUDLEY MOORHEAD HALL", .33, "letter", out=.03, thick=.04, fit=4.2)
    m.lamp(f, 4.55, 2.35)
    m.wbox(f, 8.2, 8.5, 0, .02, 1.25, 1.6, "alu", skip="K")
    m.wbox(f, 5.6, 8.4, -.16, 1.2, Z0, FLOOR, "concrete", skip="K")
    f = W[NE_E]
    h = stair_glass(m, f, .55, 3.6, (.62, 2.55), "redframe", (.10, .30, .43, .60, .80), split=.65)
    m.wall(f, Z0, TOP, "ochre", [h])
    m.lamp(f, 4.1, 2.35)
    m.wbox(f, .2, 3.0, -.16, 1.2, Z0, FLOOR, "concrete", skip="K")
    ribbons(m, W[NORTH], .5, W[NORTH].L - .5, "ochreb", "redframe")

    # ---- roof
    u0, u1, v0, v1, z = -1.2, 12.8, -27.0, -17.6, 14.26
    m.prism([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], TOP, z, "cream", top="roof")
    m.coping([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z + .08, "creamS", h=.12, w=.2)
    for a, b in (((u1, v0), (u1, v1)), ((u0, v1), (u0, v0)), ((u1, v1), (u0, v1))):
        f = WF(a, b)
        for q in (.3, .7):
            m.grille(f, f.L * q - .9, f.L * q + .9, TOP + 1.5, TOP + 2.7)
    if not lod:
        for u, v in ((-11, 18.5), (-12, -17.5)):
            m.box(u - .6, u + .6, v - .6, v + .6, TOP, 12.6, "unit", skip="B")
        for u, v in ((4, 20), (20, 21), (-15, 3), (20, -22)):
            m.box(u - .5, u + .5, v - .5, v + .5, TOP, 11.4, "unit", skip="B")
        for u in (10.0, 24.0):
            m.cyl((u, 24.0, TOP), (u, 24.0, 11.6), .11, "steel", n=8, caps=True)
    a, b, c, e, z = PILLAR
    m.box(a, b, c, e, Z0, z, "brown", skip="B")
    m.box(a - .06, b + .06, c - .06, e + .06, z, z + .1, "trim", skip="")
    return m


def structure(game, base):
    return None


if __name__ == "__main__":
    K.run(sys.modules[__name__])
