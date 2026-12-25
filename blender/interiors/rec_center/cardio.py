"""The long cardio floor over the changing rooms, with the pool-side glass, the passage behind the track to the east balcony, and the multipurpose room on the
ground floor behind the folding doors at the pool."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, door_shut, wall
from . import common as C, facts as F

G, S, TOP, CEIL = F.G, F.S, F.TOP, F.CEIL
W, E, N, GLASS = 4.1, 43.0, -0.7, -22.22
C_SIDE = F.CORRIDOR


def build(B):
    B.zone("cardio", ["hall", "gym", "south"])
    upper(B)
    multi(B)


def upper(B):
    m = B.m
    B.on("second")
    ring = [(W, GLASS + 0.05), (E, GLASS + 0.05), (E, -2.4), (54.0, -2.4), (54.0, N), (W, N)]
    B.walk("cardio.floor", ring, S)
    C.patches(m, ring, S, [C.RUB2, C.RUB, C.RUB3], 3.3, seed=41)
    m.flat(ring, TOP, C.CEILING, up=False)
    # glass as far as u 29.2, a slanted end, then closed wall [X]
    C.band(B, [(W, GLASS), (29.2, GLASS)], F.ROWS, step=1.83)
    m.upright((36.6, -22.17), (29.2, -22.17), 4.88, 5.60, C.AQUA)
    m.face([(E, -22.0, S), (36.4, -22.0, S), (29.2, -22.0, TOP), (E, -22.0, TOP)], C.WHITE)
    B.stop((W, -22.12), (E, -22.12), S - 0.4, TOP, clear=True)
    s = lambda v: -2.4 - v
    wall(B, (E, -2.4), (E, -22.0), S, TOP, C.WHITE, [Gap(s(-11.0), s(-12.6), S, S + 2.23)], base=C.BASE)
    door_shut(B, "service_upper", (E, -11.0), (E, -12.6), S, 2.23, "closed", "second.cardio", "Service", C.DOOR)
    # behind the track to the balcony at the east end
    wall(B, (F.WALL_E, -2.4), (E, -2.4), S, TOP, C.WHITE, [Gap(5.4, 6.6, S, S + 2.23)], base=C.BASE)
    door_shut(B, "stair_upper", (53.8, -2.4), (52.6, -2.4), S, 2.23, "closed", "second.cardio", "Exit stair", C.DOOR)
    for i, c in enumerate((C.BLUE, C.YELLOW, ("satin", "#9aa3a8"), C.TURQ)):          # slanted bands on the end wall [P 32]
        v = -5.0 - 3.6 * i
        x = E - 0.012
        m.face([(x, v, S + 2.5), (x, v - 1.5, S + 2.5), (x, v - 3.0, TOP), (x, v - 1.5, TOP)], c)
    for i in range(7):
        u = 4.5 + 6.1 * i
        C.column(B, u, -1.05, S, TOP, 0.42)
        if i < 6:
            B.prop("rc_cubby", u + 3.05, -1.05, yaw=270)
    for u in (10.6, 22.8, 35.0):
        C.column(B, u, -11.6, S, TOP, 0.42)
    for v in (-20.2, -17.0, -13.4, -9.4, -5.6, -2.8):
        C.line_light(B, [(5.0, v), (42.2, v)], TOP, lm=1050)
    C.bounce(B, ring, S + 2.0, 2100)
    # two rows of cardio machines at the glass, weight machines behind them [P 32]
    for i in range(18):
        B.prop("rc_treadmill", 6.0 + 1.25 * i, -20.3, yaw=270)
    for i in range(13):
        B.prop("rc_elliptical" if i % 13 < 8 else "rc_stepper", 6.0 + 1.55 * i + (0.9 if i > 6 else 0), -16.6, yaw=270)
    for i in range(6):
        B.prop("rc_bike", 31.0 + 1.4 * i, -18.6, yaw=270)
    kinds = ("rc_select", "rc_press", "rc_select", "rc_cable")
    for i in range(9):
        for j, v in enumerate((-9.6, -5.4)):
            u = 7.6 + 3.9 * i
            if j == 0 and any(abs(u - c) < 1.4 for c in (10.6, 22.8, 35.0)):
                u += 1.3
            B.prop(kinds[(i + 2 * j) % 4], u, v, yaw=90 if j else 270)
    B.room("second.cardio", "gym", ring, S - 0.6, TOP + 0.2, "Cardio and weight machines")


def multi(B):
    """Multipurpose room: rubber floor, mirrors, folding glass doors to the pool deck that stay shut [X for the doors]."""
    m = B.m
    B.on("ground")
    u0, v0, u1, v1 = F.MULTI
    n0, n1 = 49.2, -18.05                                            # the corner the exterior's recess takes [X]
    r = [(u0, v0), (n0, v0), (n0, n1), (u1, n1), (u1, v1), (u0, v1)]
    B.walk("multi.floor", r, G)
    m.flat(r, G, C.TAUPE)
    q = rect(46.8, v1 - 0.05, 48.6, C_SIDE + 0.05)
    B.walk("multi.sill", q, G)
    m.flat(q, G + 0.002, C.STONE)
    m.flat(r, CEIL, C.CEILING, up=False)
    s = lambda u: n0 - u
    wall(B, (u1, n1), (n0, n1), G, CEIL, C.WHITE, base=C.BASE)
    wall(B, (n0, n1), (n0, v0), G, CEIL, C.WHITE, base=C.BASE)
    wall(B, (n0, v0), (u0, v0), G, CEIL, C.WHITE, [Gap(s(48.7), s(44.6), G, 3.4)], base=C.BASE, t=0.2)
    C.window_bars(B, (48.7, v0), (44.6, v0), G, 3.4, posts=(1.03, 2.05, 3.08), rows=(1.1, 2.6))
    C.daylight(B, [(44.6, v0), (48.7, v0)], G, 3.4, 0.8)
    wall(B, (u0, v0), (u0, v1), G, CEIL, C.TURQ3, base=C.BASE)
    wall(B, (u1, v1), (u1, n1), G, CEIL, C.WHITE, base=C.BASE)
    wall(B, (u0, v1), (u1, v1), G, CEIL, C.WHITE, [Gap(46.8 - u0, 48.6 - u0, G, 2.5)], base=C.BASE)
    for i in range(4):
        v = v1 - 2.0 - 3.0 * i
        m.upright((u1 - 0.02, v), (u1 - 0.02, v - 2.94), G + 0.3, G + 2.5, C.MIRROR)
    for v in (-16.2, -12.0, -7.8, -4.4):
        C.line_light(B, [(u0 + 1.0, v), (u1 - 1.0, v)], CEIL, lm=2300)
    C.bounce(B, r, G + 2.2, 4200, step=3.8)
    for i in range(6):
        B.prop("rc_hex", u0 + 0.6, -14.0 + 1.6 * i, yaw=15 * i, tint="#f2b41b" if i % 2 else "#35a9b5")
    B.room("multipurpose", "studio", r, G - 0.2, CEIL + 0.3, "Multipurpose room")
