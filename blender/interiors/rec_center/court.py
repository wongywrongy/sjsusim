"""The multi-activity court in the high west wing [P 36]: white boards, taupe floor with the lines of several games, a goal in a recess, glowing gridded panels."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, along, door_shut, wall
from . import common as C, facts as F

G, S, HIGH = F.G, F.S, F.HIGH
U0, V0, U1, V1 = F.COURT
SEA = ("satin", "#8fd0ea")
GOAL = (-41.2, -37.2)


def build(B):
    m = B.zone("court", ["south", "hall"])
    B.on("ground")
    r = rect(U0, V0, U1, V1)
    B.walk("court.floor", r, G, feel="wood")
    m.flat(r, G, C.TAUPE)
    m.flat(r, HIGH, C.CEILING, up=False)
    for id, q in (("n", rect(-35.4, V1 - 0.05, -33.4, -1.1)), ("e", rect(U1 - 0.05, -17.2, -27.9, -15.2))):       # the two doorways, as deep as their walls
        B.walk("court.sill_" + id, q, G)
        m.flat(q, G + 0.002, C.STONE)
    walls(B)
    boards(B)
    lines(B)
    for i in range(6):                                              # white trusses across the wing
        v = V0 + 2.6 + 5.0 * i
        C.truss(m, (U0, v), (U1, v), 10.7, 12.2, 8)
    for v in (-28.0, -21.6, -15.2, -8.8, -3.8):
        for u in (-46.0, -39.2, -32.4):
            C.bay(B, u, v, 9.6, 21000, size=(1.3, 0.6), up=0.5)
    B.room("court", "gym", r, G - 0.2, HIGH + 0.1, "Multi-activity court")
    for i, (u, v) in enumerate(((-39.2, -9.0), (-44.0, -14.0), (-34.0, -20.0), (-39.0, -26.0))):
        B.spot("activity.%d" % (i + 1), "stand", u, v, 270 if v > -16 else 90, "court")


def walls(B):
    m = B.m
    W_ = C.WHITE
    s = lambda u: u - U0
    wall(B, (U0, V1), (U1, V1), G, HIGH, W_, [Gap(s(-35.4), s(-33.4), G, 2.5), Gap(s(-32.2), s(U1), 1.1, 3.0), Gap(s(-35.4), s(-29.4), 6.5, 8.6)], base=C.BASE, t=0.17)
    s = lambda v: V1 - v
    wall(B, (U1, V1), (U1, V0), G, HIGH, W_, [Gap(s(-6.2), s(-13.2), 1.1, 3.2), Gap(s(-15.2), s(-17.2), G, 2.5), Gap(s(-19.4), s(-26.4), 1.1, 3.2),
                                             Gap(s(-6.0), s(-14.0), 6.4, 8.9), Gap(s(-17.4), s(-28.6), 6.4, 8.9)], base=C.BASE, t=0.17)
    s = lambda u: U1 - u
    wall(B, (U1, V0), (U0, V0), G, HIGH, W_, [Gap(s(GOAL[1]), s(GOAL[0]), G, 2.6), Gap(s(-30.6), s(-34.6), 6.4, 8.9), Gap(s(-37.0), s(-41.0), 6.4, 8.9)], base=C.BASE, t=0.35)
    s = lambda v: v - V0
    wall(B, (U0, V0), (U0, V1), G, HIGH, W_, [Gap(s(-10.6), s(-9.6), G, 2.4)], base=C.BASE, t=0.17)
    door_shut(B, "court_exit", (U0, -10.6), (U0, -9.6), G, 2.23, "closed", "court", "Emergency exit", C.DOOR)
    # goal recess
    a, b = GOAL
    d = V0 - 1.2
    dark = ("paint", "#c9ccca")
    m.upright((b, d), (a, d), G, 2.6, dark)
    m.upright((a, d), (a, V0), G, 2.6, dark)
    m.upright((b, V0), (b, d), G, 2.6, dark)
    m.flat(rect(a, d, b, V0), 2.6, dark, up=False)
    m.flat(rect(a, d, b, V0), G, C.TAUPE)
    B.walk("court.goal", rect(a, d, b, V0 + 0.05), G)
    B.stops([(a, V0), (a, d), (b, d), (b, V0)], G - 0.5, 2.7)
    for u in (a + 0.06, b - 0.06):
        m.box(u - 0.05, V0 + 0.38, G, u + 0.05, V0 + 0.48, 2.3, ("satin", "#f7f7f5"), skip="B")
    m.box(a + 0.01, V0 + 0.38, 2.2, b - 0.01, V0 + 0.48, 2.3, ("satin", "#f7f7f5"))
    # glowing gridded panels on the street side, over the boards [P 36]
    x = U0 + 0.03
    v0, v1, z0, z1 = V0 + 1.0, V1 - 1.0, 4.4, 9.6
    m.upright((x, v0), (x, v1), z0, z1, ("skywell", "#d7e6e6"))
    n = 15
    for i in range(n + 1):
        v = v0 + (v1 - v0) * i / n
        m.box(x, v - 0.03, z0, x + 0.06, v + 0.03, z1, C.BAR, skip="WTB")
    for k in range(6):
        z = z0 + (z1 - z0) * k / 5
        m.box(x, v0, z - 0.03, x + 0.06, v1, z + 0.03, C.BAR, skip="WNS")
    for v in (v0 + 5, (v0 + v1) / 2, v1 - 5):
        B.window((x + 0.4, v, 7.0), (1, 0, 0), 8.0, 4.8, 0.45)
    # high windows at the far end
    m.upright((U1 - 1.0, V0 + 0.03), (U0 + 1.0, V0 + 0.03), 10.2, 11.9, ("skywell", "#e2ecee"))
    for i in range(11):
        u = U0 + 1.0 + (U1 - U0 - 2.0) * i / 10
        m.box(u - 0.04, V0 + 0.03, 10.2, u + 0.04, V0 + 0.10, 11.9, C.BAR, skip="STB")
    B.window(((U0 + U1) / 2, V0 + 0.5, 11.0), (0, 1, 0), 18.0, 1.6, 0.8)
    # slanted blue band above the boards [P 36]
    y, x, x2 = V0 + 0.012, U1 - 0.012, U0 + 0.012
    band(m, lambda t: (U1 - (U1 - U0) * t, y), lambda t: 3.2, lambda t: 4.7, 14)
    band(m, lambda t: (x, V1 - (V1 - V0) * t), lambda t: 3.9 - 0.7 * t, lambda t: 5.9 - 1.2 * t, 20)
    band(m, lambda t: (x2, V0 + (V1 - V0) * t), lambda t: 3.2 - 0.3 * t, lambda t: 4.32, 20)


def band(m, at, lo, hi, n, skew=0.05):
    """The band above the boards: slanted stripes in four shades of turquoise [P 36]."""
    c = (C.TURQ3, C.TURQ, C.TURQ2, ("satin", "#b4d6dc"), C.TURQ, C.TURQ2)
    one = lambda t: min(1.0, max(0.0, t))
    for i in range(-1, n):
        t0, t1 = one(i / n), one((i + 1) / n)
        s0, s1 = one(i / n + skew), one((i + 1) / n + skew)
        q = [(*at(t0), lo(t0)), (*at(t1), lo(t1)), (*at(s1), hi(s1)), (*at(s0), hi(s0))]
        q = [p for k, p in enumerate(q) if math.dist(p, q[k - 1]) > 1e-6]
        if len(q) > 2:
            m.face(q, c[i % 6])


def boards(B):
    """White boards round the floor with rounded corners, open at the two doors and at the goal."""
    m = B.m
    d = 0.42
    path = C.loop(U0 + d, V0 + d, U1 - d, V1 - d, 3.0, 6)
    n = len(path)
    top = G + 1.2
    gaps = (("v", V1 - d, -35.6, -33.2), ("u", U1 - d, -17.4, -15.0), ("v", V0 + d, GOAL[0], GOAL[1]))
    for i in range(n):
        a, b = path[i], path[(i + 1) % n]
        pieces = [(a, b)]
        for ax, at, lo, hi in gaps:
            k = 0 if ax == "v" else 1
            if abs(a[1 - k] - at) < 0.01 and abs(b[1 - k] - at) < 0.01:
                p, q = (lo, hi) if a[k] < b[k] else (hi, lo)
                mk = lambda t: (t, at) if k == 0 else (at, t)
                pieces = [(a, mk(p)), (mk(q), b)]
        for p, q in pieces:
            dd, nn, L = along(p, q)
            P = lambda s, o: (p[0] + dd[0] * s + nn[0] * o, p[1] + dd[1] * s + nn[1] * o)
            m.upright(P(L, 0.0), P(0, 0.0), G, top, ("satin", "#f3f4f2"))
            m.upright(P(L, 0.004), P(0, 0.004), G, G + 0.2, C.GOLD)
            m.upright(P(0, -0.08), P(L, -0.08), G, top, ("satin", "#f3f4f2"))
            m.face([(*P(0, -0.08), top), (*P(L, -0.08), top), (*P(L, 0.0), top), (*P(0, 0.0), top)], C.NAVY)
            for e in (0.0, L):
                m.upright(P(e, 0.0 if e else -0.08), P(e, -0.08 if e else 0.0), G, top, ("satin", "#f3f4f2"))
            B.stop(P(0, -0.04), P(L, -0.04), G - 0.3, top)
    # the way from each door through the boards
    for a, b in (((-35.6, V1 - d), (-35.6, V1)), ((-33.2, V1 - d), (-33.2, V1)), ((U1 - d, -17.4), (U1, -17.4)), ((U1 - d, -15.0), (U1, -15.0))):
        B.stop(a, b, G - 0.3, top)
        m.upright(a, b, G, top, ("satin", "#f3f4f2"))
        m.upright(b, a, G, top, ("satin", "#f3f4f2"))


def lines(B):
    m = B.m
    h = G + 0.006
    cu, cv = (U0 + U1) / 2, (V0 + V1) / 2
    L = lambda pts, c, k=0, w=0.06: C.ribbon(m, pts, w, h + 0.003 * k, c)
    box = lambda a, b: [(cu - a, cv - b), (cu + a, cv - b), (cu + a, cv + b), (cu - a, cv + b), (cu - a, cv - b)]
    L(box(9.4, 13.4), C.LINE)
    L([(cu - 9.4, cv), (cu + 9.4, cv)], C.LINE)
    L(C.arc(cu, cv, 2.6, 2.6, 0, 360, 28), C.LINE)
    L(box(7.6, 12.6), C.GOLD, 1)
    for sg in (1, -1):
        b = cv - sg * 12.6
        L([(cu - 6.0, b)] + [(cu - p[0], b + sg * (1.5 + p[1])) for p in C.arc(0, 0, 6.0, 6.0, 0, 180, 18)] + [(cu + 6.0, b)], C.GOLD, 1)
        L([(cu - 1.8, b), (cu - 1.8, b + sg * 5.8), (cu + 1.8, b + sg * 5.8), (cu + 1.8, b)], C.GOLD, 1)
        L([(cu - 4.0, cv - sg * 13.4), (cu - 4.0, cv - sg * 9.6), (cu + 4.0, cv - sg * 9.6), (cu + 4.0, cv - sg * 13.4)], C.LINE)
    for dv in (-6.6, 6.6):
        L([(cu - 6.7, cv + dv - 3.05), (cu + 6.7, cv + dv - 3.05), (cu + 6.7, cv + dv + 3.05), (cu - 6.7, cv + dv + 3.05), (cu - 6.7, cv + dv - 3.05)], SEA, 2)
        L([(cu, cv + dv - 3.05), (cu, cv + dv + 3.05)], SEA, 2)
        for du in (-2.0, 2.0):
            L([(cu + du, cv + dv - 3.05), (cu + du, cv + dv + 3.05)], SEA, 2)
    L([(cu - 9.0, cv - 4.5), (cu + 9.0, cv - 4.5)], C.NAVY, 3)
    L([(cu - 9.0, cv + 4.5), (cu + 9.0, cv + 4.5)], C.NAVY, 3)
    L([(cu - 3.0, cv - 4.5), (cu - 3.0, cv + 4.5)], C.NAVY, 3)
    L([(cu + 3.0, cv - 4.5), (cu + 3.0, cv + 4.5)], C.NAVY, 3)
