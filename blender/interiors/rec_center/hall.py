"""The north-west: entrance lobby, access gates, grand stair, climbing hall, and the fitness floor under the running track, with the
cardio deck, the track's west end and the balconies above."""
import math
import random

from ..kit.mesh import ccw, rect, unit
from ..kit.parts import Gap, along, door_shut, flight, frame_bar, plate, wall
from . import common as C, facts as F

G, S, CEIL, TOP, HIGH = F.G, F.S, F.CEIL, F.TOP, F.HIGH
D1, D0 = F.MAIN
CURVE_END = (-23.5, 33.5)


def curve(n=9):
    """The white wall of the lobby, from beside the doors to the north wall [P 22]."""
    a, c, b = (-30.0, 30.05), (-26.6, 31.1), CURVE_END
    return [tuple((1 - t) ** 2 * a[i] + 2 * t * (1 - t) * c[i] + t * t * b[i] for i in (0, 1)) for t in (k / n for k in range(n + 1))]


# ---- plans
OVAL = (-22.0, 23.1, 6.2, 7.0)                                      # west end of the opening in the second floor [P 22: an oval with a turquoise edge]
TOPSTEP = -14.0                                                     # where the stair reaches the second floor
SWEEP = C.arc(TOPSTEP, 8.0, 11.0, 11.2, 0, 90, 12)                  # the yellow curved balcony [P 24], from (-3, 8) to (-14, 19.2)
OV = C.arc(OVAL[0], OVAL[1], OVAL[2], OVAL[3], 270, 90, 14)         # from (-22, 16.1) west round to (-22, 30.1)
VOID = [(-3.0, 2.6), (F.SPLIT, 2.6), (F.SPLIT, 30.1)] + OV[::-1] + [(TOPSTEP, 16.1)] + SWEEP[::-1]

GROUND = [(-50.07, 2.05), (-36.9, 8.45), (-36.9, -1.2), (-28.0, -1.2), (-28.0, -0.7), (F.SPLIT, -0.7), (F.SPLIT, 33.5)] + curve()[::-1] + [D1, D0, (-34.5, 25.1), (-36.55, 25.1),
          (-36.55, 22.85), (-36.55, 20.05), (-50.07, 20.05)]             # north of v 20.05 stands the exterior's solid leaning wall
LOBBY = [(-26.6, 31.55), *[p for p in curve()[::-1] if p[0] < -26.7], D1, D0, (-34.5, 25.1), (-36.55, 25.1), (-36.55, 22.85), (-33.0, 21.4), (-26.6, 21.4)]
CLIMB_AIR = [(-50.55, 1.85), (-36.6, 8.6), (-36.6, 13.3), (-50.55, 13.3)]


def deck():
    """The second floor inside the running track, west of the gym."""
    inner = C.west(C.track(F.TR["w"]))
    ring = [(-22.0, 30.1)] + [p for p in inner if p[0] < -22.05] + [p for p in [(-22.0, 2.6), (-3.0, 2.6)]]
    return ring + SWEEP + [(TOPSTEP, 16.1)] + OV[:-1]


def outer(north=34.4):
    """The second floor outside the track: the strip along the glass, over the entrance, and the balcony of the climbing hall."""
    w0 = C.west(C.track())[::-1][1:]
    return [(F.SPLIT, north), (-36.3, north), (-36.3, 15.5), (-50.3, 15.5), (-50.3, 13.3), (-36.6, 13.3), (-36.6, -1.2), (-28.0, -1.2), (-28.0, -0.7)] + w0


def build(B):
    B.zone("hall", ["gym", "south", "cardio", "court"], first=True)
    ground(B)
    lobby(B)
    climbing(B)
    strength(B)
    ledges(B)
    stair(B)
    upper(B)
    roofs(B)
    rooms(B)


# ------------------------------------------------------------------------------------------------------ ground floor
def ground(B):
    m = B.m
    B.on("ground")
    B.walk("hall.ground", GROUND, G, feel="stone")
    m.flat(rect(-50.44, 10.1, -50.07, 11.6), G + 0.002, C.STONE)
    # floors: stone-look boards in the lobby and along the way in, oak in the lounge, black rubber at the climbing wall, grey rubber fields
    corner = (-24.9, on_curve(-24.9))
    hard = [corner] + [p for p in curve()[::-1] if p[0] < -25.0] + [D1, D0, (-34.5, 25.1), (-36.55, 25.1), (-36.55, 22.85), (-36.55, 20.05), (-44.0, 20.05), (-44.0, 19.0),
                                                                    (-28.2, 19.0), (-28.2, -0.7), (-24.9, -0.7)]
    m.flat(hard, G, C.STONE)
    C.stone(m, hard)
    pad = [(-50.07, 2.05), (-36.9, 8.45), (-36.9, 3.2), (-35.0, 3.2), (-34.4, 13.6), (-50.07, 6.0)]      # rubber round the corner of the rock too [2024 tour]
    m.flat(pad, G, C.BLACKRUB)
    lounge = [(-50.07, 6.0), (-34.4, 13.6), (-35.0, 3.2), (-36.9, 3.2), (-36.9, -1.2), (-28.2, -1.2), (-28.2, 19.0), (-44.0, 19.0), (-44.0, 20.05), (-50.07, 20.05)]
    C.boards(m, lounge, G, C.WOOD, C.WOODS)
    m.flat([(-28.2, -1.2), (-28.0, -1.2), (-28.0, -0.7), (-28.2, -0.7)], G, C.WOOD)
    fit = [(-24.9, -0.7), (F.SPLIT, -0.7), (F.SPLIT, 33.5), (-23.5, 33.5), corner]
    C.patches(m, fit, G, [C.RUB, C.RUB2, C.RUB3], 3.3)
    # ceilings under the second floor, with lines of light that follow the curves [P 22, 24]
    m.flat(deck(), CEIL, C.CEILING, up=False)
    o = outer(33.6)
    m.flat(o[:2] + [(-36.3, 15.8), (-50.1, 15.8), (-50.1, 13.3), (-36.6, 13.3)] + o[o.index((-36.6, 13.3)) + 1:], CEIL, C.CEILING, up=False)
    m.flat([(-50.1, 15.8), (-36.3, 15.8), (-36.3, 25.3), (-36.7, 25.3), (-36.7, 20.15), (-50.1, 20.15)], CEIL, C.CEILING, up=False)
    C.between(m, C.west(C.track()), C.west(C.track(F.TR["w"])), CEIL, C.CEILING, up=False)
    m.flat([(-36.95, -1.2), (-36.55, -1.2), (-36.55, 8.62), (-36.95, 8.43)], CEIL, C.CEILING, up=False)       # the wall downstairs stands 0.3 m further out than the one upstairs
    far = C.arc(OVAL[0], OVAL[1], OVAL[2] + 3.4, OVAL[3] + 0.6, 270, 90, 14)                 # a turquoise field on the ceiling along the oval, in flat facets [P 22, 24]
    far = [(p[0] - (1.5 if i % 4 == 2 else 0.0), p[1]) for i, p in enumerate(far)]
    for i in range(14):
        q = [(*OV[i], CEIL - 0.006), (*OV[i + 1], CEIL - 0.006), (*far[i + 1], CEIL - 0.006), (*far[i], CEIL - 0.006)]
        m.face(q[::-1], ("paint", ("#2a8cab", "#2a8cab", "#4aaec4", "#2f97b6", "#86c7d3")[i % 5]))
    for d, lm in ((1.1, 1300), (2.2, 1300)):
        C.line_light(B, C.west(C.track(d), F.SPLIT), CEIL, lm=lm)
    big = C.arc(TOPSTEP, 8.0, 9.4, 9.6, 0, 90, 10)
    C.line_light(B, [(-4.6, 3.2)] + big, CEIL, lm=1500)
    C.line_light(B, C.arc(TOPSTEP, 8.0, 5.4, 5.6, 0, 90, 8) + [(-26.0, 13.6)], CEIL, lm=1500)
    C.line_light(B, [(-46.0, 17.6), (-38.2, 17.6), (-34.0, 14.0), (-34.0, 1.0)], CEIL, lm=1300, k=3500)
    C.line_light(B, [(-31.6, 1.0), (-31.6, 18.0)], CEIL, lm=1100, k=3500)
    C.bounce(B, [(-28.0, -0.6), (F.SPLIT, -0.6), (F.SPLIT, 15.5), (-28.0, 15.5)], G + 2.3)
    C.bounce(B, [(-36.5, -0.6), (-28.0, -0.6), (-28.0, 20.0), (-36.5, 20.0)], G + 2.3, 1900)
    # columns on a 6.1 m rhythm
    for u, v in ((-26.0, 2.6), (-19.8, 2.6), (-13.6, 2.6), (-7.4, 2.6), (-7.4, 30.1), (-13.6, 30.1), (-19.8, 30.1), (-30.3, 14.0), (-30.3, 7.8), (-14.0, 9.8), (-7.6, 9.6), (-22.0, 9.8)):
        C.column(B, u, v, G, CEIL)
    walls(B)


def on_curve(u):
    for a, b in zip(curve(), curve()[1:]):
        if a[0] <= u <= b[0]:
            return a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0])


def crossings(ring, v):
    out = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        if (a[1] - v) * (b[1] - v) < 0:
            out.append(a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]))
    return sorted(out)


def walls(B):
    m = B.m
    # west wall: glass on both sides of the 7th Street doors [X]
    a, b = (-50.07, 2.05), (-50.07, 20.05)
    s = lambda v: v - 2.05
    wall(B, a, b, G, 5.62, C.WHITE, [Gap(s(7.1), s(14.7), G, 3.03)], base=C.BASE, stop=False, t=0.2)
    B.stop(a, (-50.07, 7.1), G - 1, 5.6)
    B.stop((-50.07, 14.7), b, G - 1, 5.6)
    C.window_bars(B, (-50.07, 7.1), (-50.07, 10.1), G, 3.03, posts=(1.5,), rows=(2.5,))
    C.window_bars(B, (-50.07, 11.6), (-50.07, 14.7), G, 3.03, posts=(1.55,), rows=(2.5,))
    B.stop((-50.07, 10.1), (-50.07, 11.6), 2.6, 5.6, clear=True)
    B.window((-49.7, 10.9, 1.6), (1, 0, 0), 3.0, 2.4, 1.5)
    # north side of the climbing hall, with the square window [X]
    a, b = (-50.07, 20.05), (-36.55, 20.05)
    wall(B, a, b, G, CEIL, C.WHITE, [Gap(0.77, 3.72, 0.40, 3.05)], base=C.BASE, t=0.2, stop=False)
    B.stop(a, b, G - 1, CEIL)
    C.window_bars(B, (-49.30, 20.05), (-46.35, 20.05), 0.40, 3.05, posts=(1.47,), stop=False)
    B.window((-47.8, 19.6, 1.7), (0, -1, 0), 2.9, 2.6, 0.8)
    for a, b in (((-36.55, 20.05), (-36.55, 22.85)), ((-36.55, 25.1), (-34.5, 25.1)), ((-34.5, 25.1), D0)):
        wall(B, a, b, G, CEIL, C.WHITE, base=C.BASE)
    wall(B, (-36.55, 22.85), (-36.55, 25.1), G, CEIL, C.WHITE, [Gap(0.05, 1.0, 0.35, 4.5)], base=C.BASE, t=0.3, stop=False)
    B.stop((-36.55, 22.85), (-36.55, 25.1), G - 1, CEIL)
    # the main doors [X]: glass doors in a slanted line, white above
    d, n, L = along(D0, D1)
    P = lambda x, o=0.0: (D0[0] + d[0] * x + n[0] * o, D0[1] + d[1] * x + n[1] * o)
    s0, s1 = (L - F.MAIN_W) / 2, (L + F.MAIN_W) / 2
    m.upright(P(0, -0.1), P(L, -0.1), F.MAIN_HEAD + 0.02, CEIL, C.WHITE)
    m.face([(*P(0, -0.1), F.MAIN_HEAD + 0.02), (*P(0, 0.05), F.MAIN_HEAD + 0.02), (*P(L, 0.05), F.MAIN_HEAD + 0.02), (*P(L, -0.1), F.MAIN_HEAD + 0.02)], C.WHITE)
    for x0, x1 in ((0, s0), (s1, L)):
        m.upright(P(x0, -0.1), P(x1, -0.1), G, F.MAIN_HEAD + 0.02, C.WHITE)
        B.stop(P(x0), P(x1), G - 1, CEIL)
    for i in range(4):
        x = s0 + F.MAIN_W * i / 3
        frame_bar(m, P, x - 0.05, x + 0.05, G, F.MAIN_HEAD, -0.09, 0.03, C.FRAME)
        B.stop(P(x - 0.05), P(x + 0.05), G - 1, F.MAIN_HEAD)
    frame_bar(m, P, s0, s1, 2.56, 2.64, -0.09, 0.03, C.FRAME)
    B.stop(P(s0), P(s1), 2.6, CEIL, clear=True)
    B.window((*P(L / 2, -0.4), 1.7), (-n[0], -n[1], 0), 5.6, 2.7, 1.3)
    B.main = [(P(s0 + F.MAIN_W * i / 3 + 0.05), P(s0 + F.MAIN_W * (i + 1) / 3 - 0.05)) for i in range(3)]
    m.flat([(*P(s0 + 0.2, -0.4),), (*P(s1 - 0.2, -0.4),), (*P(s1 - 0.2, -2.6),), (*P(s0 + 0.2, -2.6),)][::-1], G + 0.006, ("carpet", "#4b5052"))
    # north wall of the fitness floor: emergency door and the long window [X]
    a, b = CURVE_END, (F.SPLIT, 33.5)
    s = lambda u: u - a[0]
    wall(B, a, b, G, CEIL, C.WHITE, [Gap(s(-23.05), s(-22.05), G, 2.4), Gap(s(-21.85), s(F.SPLIT), 0.52, 3.0)], base=C.BASE, t=0.2, stop=False)
    B.stop(a, b, G - 1, CEIL)
    door_shut(B, "n_exit", (-23.05, 33.5), (-22.05, 33.5), G, 2.23, "closed", "fitness", "Emergency exit", C.DOOR)
    C.window_bars(B, (-21.85, 33.5), (F.SPLIT, 33.5), 0.52, 3.0, posts=[2.06 * k for k in range(1, 10)], stop=False)
    C.daylight(B, [(F.SPLIT, 33.5), (-21.85, 33.5)], 0.52, 3.0, 0.75)
    # the back of the climbing wall, and the wall to the activity court with a door and a window
    wall(B, (-36.9, -1.2), (-36.9, 8.45), G, CEIL, ("paint", "#ece4cf"), [Gap(7.1, 8.1, G, 2.23)], base=C.BASE)
    a, b = (-28.0, -1.2), (-36.9, -1.2)
    s = lambda u: -28.0 - u
    wall(B, a, b, G, CEIL, ("paint", "#3a6ea9"), [Gap(s(-28.8), s(-32.2), 1.1, 3.0), Gap(s(-33.4), s(-35.4), G, 2.5)], base=C.BASE, t=0.35)
    m.upright((-28.0, -0.7), (-28.0, -1.2), G, CEIL, C.WHITE)
    B.stop((-28.0, -0.7), (-28.0, -1.2), G - 0.5, CEIL)
    m.upright((-28.8, -1.35), (-32.2, -1.35), 1.1, 3.0, "glass")
    B.stop((-28.8, -1.35), (-32.2, -1.35), 1.0, 3.0, clear=True)
    B.door("court_door", "swing", (-35.4, -1.37), (-33.4, -1.37), G, 2.33, (0, -1), "court", "lounge", name="Multi-activity court", leaf="leaf_glass", zone="court", level="ground")


def strength(B):
    """Racks back to back on the open floor by the gym, benches and dumbbells behind them, machines towards the stair [P 24, 30]."""
    B.on("ground")
    for i in range(9):
        v = 5.4 + 2.62 * i
        B.prop("rc_rack", -6.5, v, yaw=0)
        if abs(v - 9.6) > 1.4:
            B.prop("rc_rack", -8.75, v, yaw=180)
    for i in range(8):
        B.prop("rc_bench", -3.85, 6.0 + 2.6 * i, yaw=90)
    kinds = ("rc_press", "rc_cable", "rc_select", "rc_press", "rc_select")
    k = 0
    for u in (-12.9, -16.9, -20.9):
        for v in (5.6, 12.9, 22.2, 26.6):
            B.prop(kinds[k % 5], u, v, yaw=180 if k % 2 else 0)
            k += 1


def ledges(B):
    """Low white walls with an oak cap between the stone walk and the machines [2024 tour]."""
    m = B.m
    B.on("ground")
    for a, b in ((0.2, 4.4), (8.2, 11.6)):
        r = rect(-25.05, a, -24.75, b)
        for i in range(4):
            m.upright(r[i], r[(i + 1) % 4], G, G + 0.70, C.WHITE)
        m.box(-25.09, a - 0.04, G + 0.70, -24.71, b + 0.04, G + 0.77, C.WOOD, skip="B", grain=(0, 1, 0))
        B.block(r, G - 0.3, G + 0.77)
    for v in (5.0, 7.6):
        B.prop("bin_grey", -24.9, v, yaw=180)


def lobby(B):
    m = B.m
    B.on("ground")
    cu = [D1] + curve()
    rng = random.Random(11)
    for i, (a, b) in enumerate(zip(cu, cu[1:])):
        d, n, L = along(a, b)
        m.upright(a, b, G, CEIL, C.WHITE)
        B.stop(a, b, G - 1, CEIL)
        P = lambda s, o=0.012: (a[0] + d[0] * s - n[0] * o, a[1] + d[1] * s - n[1] * o)
        w = 0.36                                                    # a lattice of triangles, dense beside the doors, thinning out along the wall [P 22]
        n_ = int((L - 0.06) / (w / 2)) - 1
        for row in range(11):
            z = G + 0.35 + 0.345 * row
            for k in range(max(0, n_)):
                t = (i + k / max(1, n_)) / len(cu)
                rise = 0.14 + 0.5 * row / 10                        # it fills the upper corner first
                if rng.random() > max(0.05, min(0.96, 1.35 - 2.4 * t + 0.8 * (rise - 0.4))):
                    continue
                c = 0.03 + w / 2 * (k + 1)
                h, g = 0.31, 0.022
                q = [(c - w / 2 + g, z), (c + w / 2 - g, z), (c, z + h)] if (k + row) % 2 else [(c - w / 2 + g, z + h), (c, z), (c + w / 2 - g, z + h)]
                m.face([(*P(x), y) for x, y in q], ("lamp_soft", "#8fc2f4"))
    mid = cu[4]
    B.light("panel", (mid[0] + 0.6, mid[1] - 1.0, 2.6), 900, 6500)
    # gates: a row of cabinets with open lanes between them [P 22]
    v0, pitch, lanes = 22.6, 1.2, 5
    for i in range(lanes + 1):
        B.prop("rc_gate", F.GATES_U, v0 + pitch * i)
    C.rail(B, [(F.GATES_U, v0 + pitch * lanes + 0.12), (F.GATES_U, 31.5)], G, 1.05)
    C.rail(B, [(F.GATES_U, 21.4), (F.GATES_U, v0 - 0.12)], G, 1.05)
    for i in range(lanes):
        B.spot("gate.%d" % (i + 1), "stand", F.GATES_U - 1.0, v0 + pitch * (i + 0.5), 0, "lobby")
    # welcome desk under a white canopy; it closes the lobby towards the lounge
    C.rail(B, [(-36.5, 22.85), (-33.0, 21.4)], G, 1.05)
    B.prop("rc_desk", -30.2, 21.0, yaw=90)
    B.stop((-33.0, 21.4), (-26.6, 21.4), G - 0.3, G + 1.1, clear=True)
    for u in (-31.6, -29.8, -28.0):
        B.spot("desk.%d" % round(-u * 10), "order", u, 22.2, 270, "lobby")
    m.box(-33.0, 20.1, 2.95, -27.2, 21.9, 3.09, C.WHITE)
    for u in (-32.6, -27.6):
        m.box(u - 0.04, 20.96, 3.09, u + 0.04, 21.04, CEIL, C.TRUSS, skip="TB")
    for i in range(14):                                             # holes of the perforated canopy, seen from below
        for j in range(4):
            m.flat(rect(-32.7 + 0.4 * i, 20.3 + 0.4 * j, -32.55 + 0.4 * i, 20.45 + 0.4 * j), 2.946, ("lamp_soft", "#fff6e6"), up=False)
    B.light("panel", (-30.1, 21.0, 2.9), 2200, 3500)
    for u, v in ((-35.6, 24.3), (-31.2, 27.0), (-29.4, 25.4), (-33.0, 24.2), (-28.3, 28.6), (-28.3, 24.0)):
        m.cyl((u, v, CEIL - 0.012), (u, v, CEIL - 0.011), 0.12, "lamp_soft", 8, caps=True)
        B.light("down", (u, v, CEIL - 0.06), 1600, 3800)


def climbing(B):
    """Textured grey wall of flat facets with coloured holds, ropes, a free-standing boulder on blue mats, tables and seats [P 38]."""
    m = B.m
    B.on("ground")
    a, b = F.CLIMB[1], F.CLIMB[0]                                   # seen from the north
    d, n, L = along(a, b)                                           # n points into the building behind the wall
    P = lambda s, o, z: (a[0] + d[0] * s - n[0] * o, a[1] + d[1] * s - n[1] * o, z)
    top = 9.7
    rng = random.Random(5)
    # one smooth skin of sprayed concrete: slow swells, a belly over head height, a nose at the east end [2024 tour; P 38]
    cols, rows = 34, 16
    def out(t, z):
        k = (z - G) / (top - G)
        o = 0.40 + 0.26 * math.sin(t * 7.1 + 0.6) * (0.35 + 0.65 * k) + 0.16 * math.sin(t * 17.0 + 2.6 * k) * (0.4 + 0.6 * k) + 0.30 * math.sin(math.pi * min(1.0, k * 1.15)) ** 2 * (0.5 + 0.5 * math.sin(t * 11.0 + 4.0))
        o += 0.55 * math.exp(-((t - 0.07) / 0.09) ** 2) * (0.75 + 0.35 * math.sin(k * 5.0))
        return max(0.12, o) * min(1.0, (1.0 - t) * 14 + 0.12)
    ts = [i / cols for i in range(cols + 1)]
    grid = [[P(min(L - 0.02, max(0.02, L * t)), out(t, G + (top - G) * j / rows), G + (top - G) * j / rows) for j in range(rows + 1)] for t in ts]
    rock = ("cast", "#8b8a85")
    C.sheet(m, grid, rock)
    e = grid[0]                                                     # its side towards the lounge
    for j in range(rows):
        z0, z1 = e[j][2], e[j + 1][2]
        m.face([P(-0.03, 0.0, z0), e[j], e[j + 1], P(-0.03, 0.0, z1)], ("cast", "#807f79"))
    m.upright(P(-0.045, 0.34, 0)[:2], P(-0.02, 0.56, 0)[:2], 1.35, 1.95, ("satin", "#5b5f61"))
    face = lambda t, z: P(L * t, out(t, z) + 0.004, z)
    def at(t, z):
        c, x, y = face(t, z), face(t + 0.004, z), face(t, z + 0.05)
        e1, e2 = [tuple(q[i] - c[i] for i in range(3)) for q in (x, y)]
        return c, unit((e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]))
    for i in range(420):                                            # sockets for the holds
        c, nn = at(0.02 + 0.96 * rng.random(), G + 0.3 + 8.8 * rng.random())
        hold(m, c, nn, 0.016, ("satin", "#4c4b48"), rng, 0.05)
    routes = ["#c8354a", "#2b5f93", "#c8354a", "#2b5f93", "#4b3a68", "#d8a82a", "#c8354a", "#2f7d6a", "#d97a2c", "#4b3a68", "#d8a82a", "#2b5f93", "#c94f8a", "#c8354a"]
    for r_, col in enumerate(routes):                               # each route is one color and wanders upwards
        t = 0.035 + 0.93 * r_ / (len(routes) - 1)
        z = G + 0.7 + 0.5 * rng.random()
        while z < top - 0.5:
            tt = min(0.985, max(0.015, t + 0.022 * math.sin(z * 1.3 + r_) + 0.030 * (rng.random() - 0.5)))
            c, nn = at(tt, z)
            hold(m, c, nn, 0.06 + 0.12 * rng.random() ** 2, ("plastic", col), rng)
            z += 0.24 + 0.34 * rng.random()
    m.flat([(-50.55, 1.8), (-36.6, 8.55), (-36.9, 9.2), (-50.3, 2.8)], top, C.WHITE)
    m.upright((-36.6, 8.55), (-50.55, 1.8), top, 10.16, C.WHITE)
    m.upright((-36.55, 8.53), (-36.96, 8.42), CEIL, top, C.WHITE)      # from the end of the climbing wall to the wall upstairs
    B.stop(a, b, G - 1, 10.2)
    B.stops([P(-0.03, 0, 0)[:2], P(-0.03, 1.0, 0)[:2], P(2.2, 0.95, 0)[:2], P(L - 0.3, 0.75, 0)[:2]], G - 0.2, 3.0, clear=True)
    dots(B)
    for k in range(9):                                              # ropes from drums at the top
        s = 3.0 + (L - 4.2) * k / 8
        m.cyl(P(s, 1.12, top - 0.35), P(s + 0.35, 1.12, top - 0.35), 0.16, C.DARK, 8, caps=True)
        c = ("fabric", ("#a85a34", "#8c4a3a", "#b9793c")[k % 3])
        x, y, _ = P(s + 0.17, 1.18, 0)
        m.box(x - 0.012, y - 0.012, G + 0.25, x + 0.012, y + 0.012, top - 0.3, c, skip="TB")
    # boulder on its mats
    B.prop("rc_boulder", -42.6, 13.0, yaw=20)
    # tables with white shell chairs, benches, yellow and grey seats
    for u, v in ((-47.6, 17.3), (-44.4, 17.0), (-33.6, 16.0), (-33.4, 11.6), (-33.6, 5.0)):
        B.prop("table_round", u, v)
        for k in range(4):
            q = 45 + 90 * k
            B.prop("chair_shell", u + 0.85 * math.cos(math.radians(q)), v + 0.85 * math.sin(math.radians(q)), yaw=q + 180)
    for k, (u, v) in enumerate(((-39.6, 18.6), (-38.7, 18.9), (-39.3, 17.7), (-31.0, 3.4), (-31.8, 2.7), (-30.8, 2.4), (-35.6, 1.4), (-35.0, 0.6))):
        B.prop("rc_hex", u, v, yaw=30 * k, tint="#f2b41b" if k % 3 else "#8b9094")
    for u, v, y in ((-36.2, 16.4, 0), (-36.2, 11.6, 0), (-45.6, 9.2, -64)):
        B.prop("rc_woodbench", u, v, yaw=y)
    for u, v, y in ((-46.5, 18.2, 0), (-43.0, 18.4, 40), (-40.2, 18.2, 15), (-33.6, 13.8, 20), (-32.4, 8.4, 50)):
        B.prop("rc_tripendant", u, v, CEIL, yaw=y)
    for k in range(3):
        u, v, _ = P(3.2 + 4.0 * k, 3.6, 0)
        B.spot("climb.%d" % (k + 1), "stand", u, v, 0, "climbing")


def dots(B):
    """The plain wall beside the rock: a door, and a cloud of small dark darts, dense at the foot and thinning out upwards [2024 tour]."""
    m = B.m
    u, v0, v1 = -36.9 + 0.014, -1.0, 8.3
    rng = random.Random(21)
    face = lambda v, z: (u, v, z)
    step = 0.105
    dark = ("satin", "#1f2122")
    for j in range(int((CEIL - 0.15 - G) / step)):
        z = G + 0.14 + step * j
        for i in range(int(6.0 / step)):
            v = v0 + step * i
            k = (z - G) / 3.7
            reach = 5.6 * (1.0 - 0.62 * k ** 1.5)                   # how far from the corner the cloud goes at this height
            d = (v - v0) / max(0.4, reach)
            if rng.random() > 1.35 - 1.25 * d ** 2 - 0.25 * k:
                continue
            a = (0.6 if (i + j) % 2 else -0.6) + (0.9 * (rng.random() - 0.5) if d > 0.6 else 0.0)
            c, s = math.cos(a) * 0.062, math.sin(a) * 0.062
            o = (-s * 0.38, c * 0.38)
            zz = z + (0.05 * (rng.random() - 0.5) if d > 0.6 else 0.0)
            m.face([face(v - c, zz - s), face(v - o[0], zz - o[1]), face(v + c, zz + s), face(v + o[0], zz + o[1])], dark)
    door_shut(B, "rock_store", (-36.9, 5.9), (-36.9, 6.9), G, 2.23, "closed", "lounge", "Equipment", C.WARM)
    # a stand with this week's notices, our own
    B.prop("poster_stand", -34.6, 0.9, yaw=20)


def hold(m, c, n, r, surf, rng, deep=0.8):
    """One hold: a lump with a rounded top, longer one way; sockets (deep < 0.1) are flat dots."""
    ref = (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0)
    u = unit((ref[1] * n[2] - ref[2] * n[1], ref[2] * n[0] - ref[0] * n[2], ref[0] * n[1] - ref[1] * n[0]))
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    a0, long = rng.random() * 6.28, 0.62 + 0.5 * rng.random()
    if deep < 0.1:
        m.face([tuple(c[x] + (u[x] * math.cos(1.571 * k) + v[x] * math.sin(1.571 * k)) * r for x in range(3)) for k in range(4)], surf)
        return
    k_ = 6
    def ring(q, h):
        out = []
        for k in range(k_):
            w = 2 * math.pi * k / k_
            p, s = math.cos(w) * q, math.sin(w) * q * long
            e, f = p * math.cos(a0) - s * math.sin(a0), p * math.sin(a0) + s * math.cos(a0)
            out.append(tuple(c[x] + (u[x] * e + v[x] * f) * r + n[x] * r * h for x in range(3)))
        return out
    low, high = ring(1.0, 0.0), ring(0.62, deep * 0.62)
    for k in range(k_):
        j = (k + 1) % k_
        m.face([low[k], low[j], high[j]], surf)
        m.face([low[k], high[j], high[k]], surf)
    m.face(high, surf)


def stair(B):
    """The grand stair behind the gates, with the yellow band that climbs along it [P 22]."""
    s = F.STAIR
    m = B.m
    r = (S - G) / (2 * s["n"])
    run = (s["n"] - 1) * s["tread"]
    u0, v0 = s["foot"]
    side = ("satin", "#f2b41b")
    kw = dict(step=("terrazzo_step", "#cfcdc6"), side=side, stripes=("stripe", 1), waist=0.34, curb=0.10)
    f1 = flight(B, "stair.1", (u0, v0), (1, 0), s["w"], G, s["n"], r, s["tread"], under=G, **kw)
    mid = G + s["n"] * r
    u1 = u0 + run
    plate(B, "stair.landing", rect(u1, v0 - s["w"] / 2, u1 + s["landing"], v0 + s["w"] / 2), mid, 0.34, ("terrazzo", "#cfcdc6"), side)
    u2 = u1 + s["landing"]
    f2 = flight(B, "stair.2", (u2, v0), (1, 0), s["w"], mid, s["n"], r, s["tread"], ends=(False, True), **kw)
    assert abs(u2 + run - TOPSTEP) < 0.02, u2 + run
    k = r / s["tread"]                                              # closed in below as far as one can't stand under it
    e = (2.0 + 0.34) / k
    for sg in (1, -1):
        v = v0 + sg * (s["w"] / 2 - 0.02)
        q = [(u0 + 0.6, v, G), (u0 + e, v, G), (u0 + e, v, G + e * k - 0.33), (u0 + 0.6, v, G + 0.6 * k - 0.33 + 0.02)]
        m.face(q if sg < 0 else q[::-1], C.WHITE)
    m.upright((u0 + e, v0 - s["w"] / 2 + 0.02), (u0 + e, v0 + s["w"] / 2 - 0.02), G, G + e * k - 0.33, C.WHITE)
    for o in (-s["w"] / 2 + 0.05, s["w"] / 2 - 0.05):
        for f in (f1, f2):
            a, b = f["line"](o)
            C.slope_rail(B, a, b)
        C.rail(B, [(u1, v0 + o), (u2, v0 + o)], mid + 0.05, 1.02, step=1.6)


# ------------------------------------------------------------------------------------------------------ second floor
def upper(B):
    m = B.m
    B.on("second")
    dk, ou = deck(), outer()
    B.walk("hall.deck", dk, S, feel="stone")
    B.walk("hall.outer", outer(33.84), S, feel="stone")
    w0, w3 = C.west(C.track()), C.west(C.track(F.TR["w"]))
    B.walk("hall.track", w0 + w3[::-1], S, feel="stone")
    C.patches(m, dk, S, [C.RUB, C.RUB2, C.RUB3], 3.3, seed=8)
    m.flat(ou, S, C.RUB2)
    lanes(m, w0, w3, west_side=True)
    # edges of the floor along the openings
    lo = CEIL
    C.fascia(m, OV, lo, F.FASCIA, C.TURQ)                                   # the oval
    C.fascia(m, [(-22.0, 16.1), (TOPSTEP, 16.1)][::-1], lo, F.FASCIA, C.TURQ2)
    C.fascia(m, [(TOPSTEP, 16.1), (TOPSTEP, 19.2)][::-1], lo, S, C.YELLOW)
    C.fascia(m, SWEEP, lo, F.FASCIA + 0.08, C.YELLOW)
    C.fascia(m, [(-3.0, 2.6), (-3.0, 8.0)], lo, F.FASCIA + 0.08, C.YELLOW)
    n30 = [(-22.0 + (F.SPLIT + 22.0) * i / 4, 30.1) for i in range(5)]
    for i, (a, b) in enumerate(zip(n30, n30[1:])):
        m.upright(a, b, lo, F.FASCIA, (C.TURQ, C.TURQ2, C.TURQ3)[i % 3])
    m.upright((F.SPLIT, 2.6), (-3.0, 2.6), lo, F.FASCIA, C.TURQ2)
    C.fascia(m, [(-36.6, 13.3), (-36.6, 8.55)], lo, F.FASCIA + 0.08, C.YELLOW)
    C.fascia(m, [(-50.55, 13.3), (-36.6, 13.3)], lo, F.FASCIA + 0.08, C.YELLOW)
    m.flat([(-50.6, 1.8), (-50.05, 1.8), (-50.05, 13.3), (-50.6, 13.3)], 5.62, C.WHITE)      # sill in front of the high glass
    # rails
    C.rail(B, OV, S)
    C.rail(B, [(-22.0, 16.1), (TOPSTEP, 16.1), (TOPSTEP, 16.4)], S)
    C.rail(B, [(TOPSTEP, 18.9), (TOPSTEP, 19.2)], S, posts=False)
    C.rail(B, SWEEP[::-1] + [(-3.0, 2.6), (F.SPLIT, 2.6)], S)
    C.rail(B, n30, S)
    C.rail(B, [(-36.6, 8.5), (-36.6, 13.3), (-50.2, 13.3)], S)
    B.stop((-50.25, 13.3), (-50.25, 15.8), S - 0.4, 9.0, clear=True)
    # white rods from the roof [P 30, 38]
    C.rods(m, C.places(OV, 5.6, 1.2) + C.places([(-22, 30.1), (F.SPLIT, 30.1)], 6.2, 2.2) + C.places(SWEEP, 5.6, 2.0), S, HIGH)
    C.rods(m, C.places([(-36.6, 8.9), (-36.6, 13.3), (-50.2, 13.3)], 4.4, 1.0), CEIL, 10.15)
    # glass: the paseo, over the entrance [X]
    C.band(B, [(F.SPLIT, 34.55), (-36.55, 34.55)], F.ROWS)
    C.band(B, [(-36.55, 34.55), (-36.55, 22.6)], F.ROWS)
    B.stop((-36.2, 33.9), (F.SPLIT, 33.9), S - 0.4, TOP, clear=True)
    B.stop((-36.2, 33.9), (-36.2, 15.5), S - 0.4, TOP, clear=True)
    for i in range(6):                                              # white square columns along the glass [P 30]
        C.column(B, -34.4 + 6.18 * i, 33.95, S, TOP, 0.42)
    # walls: towards the terrace block, over the climbing wall, to the activity court with a window
    wall(B, (-36.3, 15.5), (-36.3, 22.9), S, TOP, C.WHITE, base=C.BASE)
    m.upright((-36.55, 22.9), (-36.3, 22.9), S, TOP, C.WHITE)
    m.upright((-36.6, 15.5), (-36.3, 15.5), S, TOP, C.WHITE)
    wall(B, (-36.6, -1.2), (-36.6, 8.5), S, TOP, C.WHITE, base=C.BASE)
    s = lambda u: -28.0 - u
    wall(B, (-28.0, -1.2), (-36.6, -1.2), S, TOP, C.WHITE, [Gap(s(-29.4), s(-35.4), 6.5, 8.6)], base=C.BASE, t=0.35)
    m.upright((-29.4, -1.35), (-35.4, -1.35), 6.5, 8.6, "glass")
    B.stop((-29.4, -1.35), (-35.4, -1.35), 6.4, 8.7, clear=True)
    for u in (-31.4, -33.4):
        m.box(u - 0.03, -1.40, 6.5, u + 0.03, -1.30, 8.6, C.FRAME, skip="TB")
    m.upright((-28.0, -0.7), (-28.0, -1.2), S, TOP, C.WHITE)
    # the climbing hall's high glass and the door to the north terrace [X]
    rows = (5.65, 6.42, 7.30, 8.18, 9.07, 10.15)
    C.band(B, [(-36.6, 15.8), (-44.8, 15.8)], rows, (False, True), step=2.05)
    C.band(B, [(-45.8, 15.8), (-50.6, 15.8)], rows, (False, True), step=2.4)
    C.band(B, [(-50.6, 15.8), (-50.6, 3.66)], rows, (False, True), step=1.75)
    B.stop((-36.6, 15.62), (-44.8, 15.62), S - 0.4, 10.2, clear=True)
    B.stop((-45.8, 15.62), (-50.6, 15.62), S - 0.4, 10.2, clear=True)
    B.stop((-44.8, 15.62), (-45.8, 15.62), 8.1, 10.2, clear=True)
    m.upright((-45.8, 15.72), (-44.8, 15.72), 9.07, 10.15, C.AQUA)
    for u in (-45.8, -44.8):
        m.box(u - 0.03, 15.70, S, u + 0.03, 15.80, 9.07, C.BAR, skip="TB")
    m.box(-45.8, 15.70, 8.10, -44.8, 15.80, 8.20, C.BAR, skip="EW")
    m.upright((-50.6, 1.8), (-50.6, 3.66), 5.62, 10.16, C.WHITE)
    # the terrace itself is the exterior's; people stand on it here
    t = [(-50.40, 15.45), (-36.6, 15.45), (-36.6, 20.38), (-50.40, 20.38)]
    B.walk("terrace_n", t, S, feel="stone")
    B.stops([(-50.15, 15.85), (-50.15, 20.15), (-36.75, 20.15), (-36.75, 15.85)], S - 0.4, S + 1.1, clear=True)


def lanes(m, outer_line, inner_line, west_side):
    """Blue rubber with white lane lines [P 30]."""
    C.between(m, outer_line, inner_line, S + 0.006, C.TRACK)
    pick = C.west if west_side else C.east
    for d in (0.06, 1.12, 2.18, 3.24):
        C.ribbon(m, pick(C.track(d)), 0.05, S + 0.012, C.LINE)


def roofs(B):
    """Low white ceilings with trays of warm light over the track, lines of light over the deck, and the high roof over the opening."""
    m = B.m
    w3 = C.west(C.track(F.TR["w"]))
    ring = [(F.SPLIT, 34.55), (-36.55, 34.55), (-36.55, 15.8), (-36.6, 15.8), (-36.6, -1.2), (-28.0, -1.2), (-28.0, -0.7), (F.SPLIT, -0.7)] + w3[::-1]
    trays = [(u, 30.7, u + 4.4, 32.9) for u in (-25.2, -19.0, -12.8, -6.6)] + [(-33.0, v, -30.9, v + 4.2) for v in (7.6, 13.6, 19.6)] + [(u, -0.1, u + 4.4, 2.0) for u in (-25.2, -19.0, -12.8, -6.6)]
    m.flat(ring, TOP, C.CEILING, up=False, holes=[rect(*t) for t in trays])
    for t in trays:
        C.cove(B, *t, TOP, lm=1500)
    m.flat(deck(), TOP, C.CEILING, up=False)
    C.line_light(B, [(-34.8, 12.0), (-34.8, 0.4)], TOP, lm=1500)
    C.line_light(B, [(-27.0, 13.6), (-27.0, 4.0)], TOP, lm=1300)
    C.bounce(B, deck(), S + 2.0, 2200)
    for path in (C.arc(TOPSTEP, 8.0, 9.2, 9.4, 0, 90, 10), C.arc(TOPSTEP, 8.0, 6.4, 6.6, 0, 90, 8), C.arc(TOPSTEP, 8.0, 3.4, 3.6, 0, 90, 6)):
        C.line_light(B, path + [(-27.4, path[-1][1])], TOP, lm=1700)
    # up to the high roof
    round_ = [(F.SPLIT, 30.1)] + OV[::-1] + [(TOPSTEP, 16.1)] + SWEEP[::-1] + [(-3.0, 2.6), (F.SPLIT, 2.6)]
    C.fascia(m, round_[::-1], TOP, HIGH, C.TRAY)
    m.flat(ccw(VOID), HIGH, C.CEILING, up=False)
    for u in (-19.6, -13.4, -7.2):
        C.truss(m, (u, 19.4 if u > TOPSTEP else 16.3), (u, 29.9), 10.6, 12.1, 6)
    for u, v in ((-23.6, 26.6), (-23.6, 20.2), (-16.6, 26.8), (-16.6, 20.6), (-10.2, 26.8), (-10.2, 20.6), (-4.4, 26.8), (-4.4, 20.6), (-4.0, 13.6)):
        C.bay(B, u, v, 10.3, 17000, up=0.5)
    C.line_light(B, C.arc(OVAL[0], OVAL[1], 5.2, 6.0, 90, 270, 12), HIGH, lm=1800)
    m.flat([(-50.6, 1.75), (-36.6, 8.5), (-36.6, 15.8), (-50.6, 15.8)], 10.16, C.CEILING, up=False)
    m.upright((-36.6, 15.8), (-36.6, 8.5), TOP, 10.16, C.WHITE)
    for u, v in ((-48.0, 6.6), (-44.2, 8.6), (-40.4, 10.6), (-48.0, 11.4), (-44.2, 12.6), (-40.0, 13.8)):
        C.bay(B, u, v, 9.7, 11000, size=(0.9, 0.4), up=0.3)


def rooms(B):
    R = B.room
    B.on("ground")
    R("fitness.air", "atrium", VOID, CEIL + 0.3, HIGH + 0.1, "Over the fitness floor", "second")
    R("climbing.air", "atrium", CLIMB_AIR, CEIL + 0.3, 10.3, "Climbing hall", "second")
    R("lobby", "lobby", LOBBY, G - 0.2, CEIL + 0.3, "Entrance lobby")
    R("climbing", "climbing", [(-50.4, 1.9), (-36.75, 8.5), (-36.75, 20.05), (-50.4, 20.05)], G - 0.2, CEIL + 0.3, "Climbing hall")
    R("lounge", "lounge", [(-36.9, -1.2), (-28.0, -1.2), (-28.0, -0.7), (-26.6, -0.7), (-26.6, 21.4), (-33.0, 21.4), (-36.55, 22.85), (-36.55, 20.05), (-36.75, 20.05), (-36.75, 8.5), (-36.9, 8.45)], G - 0.2, CEIL + 0.3, "Climbing lounge")
    R("fitness", "gym", [(-26.6, -0.7), (F.SPLIT, -0.7), (F.SPLIT, 33.5), CURVE_END, (-26.6, 31.55)], G - 0.2, CEIL + 0.3, "Fitness floor")
    B.on("second")
    R("second.west", "gym", [(F.SPLIT, -0.7), (F.SPLIT, 34.5), (-36.5, 34.5), (-36.5, 15.7), (-50.5, 15.7), (-50.5, 13.3), (-36.6, 13.3), (-36.6, -1.2), (-28.0, -1.2), (-28.0, -0.7)], CEIL + 0.3, 10.3,
      "Cardio deck and running track")
    R("terrace_n", "terrace", [(-50.4, 15.85), (-36.6, 15.85), (-36.6, 20.4), (-50.4, 20.4)], S - 0.2, S + 3.5, "North terrace")
