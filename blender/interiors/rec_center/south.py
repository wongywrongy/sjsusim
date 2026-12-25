"""South-west of the gym: the machine floor that runs up to the curved glass at the pool deck, and over it the studios, the cardio floor behind the
high curved glass, the fitness rooms over the south bay and the door to the terrace."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, along, door_shut, glazing, wall
from . import common as C, facts as F

G, S, TOP = F.G, F.S, F.TOP
CEIL = 4.54                                                         # head of the ground-floor glass [X]
W, N = -28.0, -0.7
SOUTH = -31.9
STUDIOS = (("studio_a", -27.0, -17.6), ("studio_b", -16.6, -6.2))
SV = (-14.8, -4.4)


def low_glass():
    return F.LOWER


def ground_ring():
    return [(W, SOUTH), (-19.36, SOUTH)] + low_glass()[1:-1] + [(4.0, -20.42), (4.0, N), (W, N)]


def upper_ring():
    return [(-42.4, -48.15)] + F.UPPER + [(4.1, N), (W, N), (W, -32.1), (-42.4, -32.1)]


def build(B):
    B.zone("south", ["hall", "gym", "cardio", "court"])
    ground(B)
    machines(B)
    upper(B)
    studios(B)
    bay(B)
    rooms(B)


def ground(B):
    m = B.m
    B.on("ground")
    ring = ground_ring()
    B.walk("south.floor", ring, G)
    C.patches(m, ring, G, [C.RUB, C.RUB2, C.RUB3], 3.3, seed=21)
    m.flat(ring, CEIL, C.CEILING, up=False)
    m.upright((W, N), (-1.6, N), CEIL, F.CEIL, C.CEILING)
    m.upright((4.0, N), (W, N), CEIL, F.CEIL, C.CEILING)
    # west: the activity court behind glass, and its door
    s = lambda v: v - SOUTH
    wall(B, (W, SOUTH), (W, N), G, CEIL, ("paint", "#3a6ea9"), [Gap(s(-26.4), s(-19.4), 1.1, 3.2), Gap(s(-17.2), s(-15.2), G, 2.5), Gap(s(-13.2), s(-6.2), 1.1, 3.2)], base=C.BASE, t=0.35)
    for v0, v1 in ((-26.4, -19.4), (-13.2, -6.2)):
        m.upright((W - 0.17, v0), (W - 0.17, v1), 1.1, 3.2, "glass")
        B.stop((W - 0.17, v0), (W - 0.17, v1), 1.0, 3.2, clear=True)
        for k in (1, 2):
            v = v0 + (v1 - v0) * k / 3
            m.box(W - 0.21, v - 0.03, 1.1, W - 0.13, v + 0.03, 3.2, C.FRAME, skip="TB")
    B.door("court_side", "swing", (W - 0.17, -17.2), (W - 0.17, -15.2), G, 2.33, (-1, 0), "court", "south", name="Multi-activity court", leaf="leaf_glass", zone="court")
    wall(B, (-19.3, SOUTH), (W, SOUTH), G, CEIL, C.WHITE, [Gap(5.2, 6.2, G, 2.4)], base=C.BASE)
    door_shut(B, "staff_south", (-24.5, SOUTH), (-25.5, SOUTH), G, 2.23, "closed", "south", "Staff only", C.WOOD)
    s = lambda v: -2.6 - v
    wall(B, (4.0, -2.6), (4.0, -20.3), G, CEIL, C.WHITE, [Gap(s(-8.0), s(-9.6), G, 2.4), Gap(s(-15.0), s(-16.0), G, 2.4)], base=C.BASE)
    door_shut(B, "change_pool", (4.0, -8.0), (4.0, -9.6), G, 2.23, "closed", "south", "Changing rooms", C.WOOD)
    door_shut(B, "aquatics", (4.0, -15.0), (4.0, -16.0), G, 2.23, "closed", "south", "Pool office", C.WOOD)
    B.prop("plate_wc", 3.98, -7.6, 1.55, yaw=180)
    m.upright((4.0, -3.4), (4.0, -7.0), 0.55, 2.4, C.MIRROR)
    # the curved glass [X]: sill, bars, transoms
    line = low_glass()
    doors = [F.door("pool pair 1"), F.door("pool pair 2")]
    is_door = lambda a, b: next((d for d in doors if math.dist(C.mid(a, b), C.mid(d["a"], d["b"])) < 0.35), None)
    for a, b in zip(line, line[1:]):
        d, n, L = along(a, b)
        P = lambda x, o=0.0: (a[0] + d[0] * x + n[0] * o, a[1] + d[1] * x + n[1] * o)
        if is_door(a, b):
            for x0, x1 in ((0, 0.09), (L - 0.09, L)):
                m.upright(P(x1, 0.07), P(x0, 0.07), G, CEIL, C.BAR)
            m.upright(P(L, 0.07), P(0, 0.07), 2.53, 2.63, C.BAR)
            B.stop(P(0), P(L), 2.6, CEIL + 0.3, clear=True)
            C.daylight(B, [a, b], G, CEIL, 0.8)
            continue
        m.upright(P(L, 0.16), P(0, 0.16), G, 0.50, C.WHITE)
        m.face([(*P(0), 0.50), (*P(L), 0.50), (*P(L, 0.16), 0.50), (*P(0, 0.16), 0.50)], C.WHITE)
        C.band(B, [a, b], (0.50, 2.95, CEIL), (False, False), step=9, day=0)
        B.stop(P(0, 0.05), P(L, 0.05), G - 0.6, CEIL + 0.3, clear=True)
    C.daylight(B, [line[0], line[4], line[8], line[12], line[-1]], 0.5, CEIL, 0.75)
    for d in (2.6, 4.6):
        C.line_light(B, C.shift(line[1::2], d), CEIL, lm=1700)
    for v in (-3.2, -8.0, -12.8):
        C.line_light(B, [(-26.6, v), (2.6, v)], CEIL, lm=1100)
    C.bounce(B, ring, G + 2.3, 2300)
    for u, v in COLUMNS:
        C.column(B, u, v, G, CEIL)


COLUMNS = [(-21.8, -5.6), (-15.7, -5.6), (-9.6, -5.6), (-3.5, -5.6), (-21.8, -11.7), (-15.7, -11.7), (-9.6, -11.7), (-3.5, -11.7), (-21.8, -17.8), (-15.7, -17.8), (-9.6, -17.8), (-3.5, -17.8), (-23.4, -25.6)]


def machines(B):
    """Weight machines in rows with clear aisles, racks along the court wall, dumbbells at the south end [P 24: racks near the lobby, machines on towards the pool]."""
    kinds = ("rc_select", "rc_press", "rc_select", "rc_cable", "rc_press", "rc_select")
    k = 0
    for v in (-3.4, -8.6, -14.7):
        for i in range(8):
            u = -24.6 + 3.05 * i
            if any(abs(u - c[0]) < 1.5 and abs(v - c[1]) < 1.4 for c in COLUMNS) or u > 1.0:
                continue
            B.prop(kinds[k % 6], u, v, yaw=90 if k % 2 else 270)
            k += 1
    for i in range(3):
        B.prop("rc_rack", -26.4, -20.6 - 2.9 * i, yaw=0)
    B.prop("rc_dumbbells", -21.4, SOUTH + 0.42, yaw=90)
    for i in range(4):
        B.prop("rc_bench", -23.4 + (i % 2) * 1.9, -27.6 - 1.7 * (i // 2), yaw=90)
    for u, v, y in ((-12.6, -19.2, 290), (-7.2, -18.4, 276), (0.6, -17.4, 270)):
        B.prop("rc_woodbench", u, v, yaw=y)
    B.prop("rc_cable", 2.6, -12.4, yaw=180)


# ------------------------------------------------------------------------------------------------------ second floor
def upper(B):
    m = B.m
    B.on("second")
    ring = upper_ring()
    B.walk("south.upper", ring, S)
    B.walk("south.upper_n", rect(W, N - 0.1, 4.1, N + 0.12), S)
    C.patches(m, ring, S, [C.RUB2, C.RUB, C.RUB3], 3.3, seed=31)
    m.flat(ring, TOP, C.CEILING, up=False)
    m.upright((4.1, N), (W, N), TOP, TOP + 0.02, C.CEILING)
    # wall to the court, with windows down into it
    s = lambda v: v + 32.1
    wall(B, (W, -32.1), (W, N), S, TOP, C.WHITE, [Gap(s(-28.6), s(-17.4), 6.4, 8.9), Gap(s(-14.0), s(-6.0), 6.4, 8.9)], base=C.BASE, t=0.35)
    for v0, v1 in ((-28.6, -17.4), (-14.0, -6.0)):
        m.upright((W - 0.17, v0), (W - 0.17, v1), 6.4, 8.9, "glass")
        B.stop((W - 0.17, v0), (W - 0.17, v1), 6.3, 9.0, clear=True)
        n = round((v1 - v0) / 2.2)
        for k in range(1, n):
            v = v0 + (v1 - v0) * k / n
            m.box(W - 0.21, v - 0.03, 6.4, W - 0.13, v + 0.03, 8.9, C.FRAME, skip="TB")
    # the high curved glass and the door to the terrace [X]
    line = F.UPPER
    t = F.door("south terrace")
    for a, b in zip(line, line[1:]):
        d, n, L = along(a, b)
        P = lambda x, o=0.0: (a[0] + d[0] * x + n[0] * o, a[1] + d[1] * x + n[1] * o)
        rows = F.ROWS if C.mid(a, b)[1] > -32.4 else (5.68,) + F.ROWS[2:]
        if math.dist(C.mid(a, b), C.mid(t["a"], t["b"])) < 0.4:
            q = sorted(((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] for p in (t["a"], t["b"])))
            for x in (0.03, q[0], q[1], L - 0.03):
                m.upright(P(x + 0.03, 0.09), P(x - 0.03, 0.09), S, F.ROWS[-1], C.BAR)
            for z in (8.18, 9.18):
                m.upright(P(L, 0.07), P(0, 0.07), z - 0.03, z + 0.03, C.BAR)
            m.upright(P(L, 0.03), P(0, 0.03), 9.18, 10.05, C.AQUA)
            B.stop(P(0, 0.05), P(q[0], 0.05), S - 0.4, TOP, clear=True)
            B.stop(P(q[1], 0.05), P(L, 0.05), S - 0.4, TOP, clear=True)
            B.stop(P(q[0], 0.05), P(q[1], 0.05), 8.1, TOP, clear=True)
            continue
        C.band(B, [a, b], rows, (C.mid(a, b)[1] > -32.4, True), step=2.2, day=0)
        B.stop(P(0, 0.05), P(L, 0.05), S - 0.4, TOP, clear=True)
    C.daylight(B, [line[i] for i in (0, 5, 10, 14, 18, 23, len(line) - 1)], 5.7, 9.18, 0.8)
    C.band(B, [(-42.6, -48.2), (-20.3, -48.2)], (5.85, 6.52, 7.42, 8.32, 9.18, 10.05), (False, True), step=2.03)
    m.upright((-20.3, -48.1), (-42.6, -48.1), S, 5.85, C.WHITE)
    B.stop((-42.6, -48.1), (-20.3, -48.1), S - 0.4, TOP, clear=True)
    # the terrace: paving and rail are the exterior's, people stand on it here
    out = [p for p in line if p[1] < -31.9]
    B.walk("terrace_s", [(-15.40, -48.7), (-15.40, -32.1), (-18.1, -32.1)] + [(p[0] - 0.35, p[1]) for p in out[::-1]] + [(-20.4, -48.7)], S)
    B.stops([(-20.3, -48.45), (-15.25, -48.45), (-15.25, -32.25), (-17.6, -32.25)], S - 0.4, S + 1.1, clear=True)
    # lights: long lines along the curve, straight ones by the studios [P 32]
    for d in (1.6, 3.4, 5.2):
        C.line_light(B, C.shift(line[8::2], d), TOP, lm=1500)
    C.line_light(B, [(-27.0, -2.5), (4.0, -2.5)], TOP, lm=1300)
    for v in (-17.0, -20.4, -23.8):
        C.line_light(B, [(-26.8, v), (-21.5, v)], TOP, lm=1300)
    C.bounce(B, ring, S + 2.0, 2100)
    # benches with turquoise cubby fronts between the columns, along the track [P 32]
    for i in range(5):
        u = -26.0 + 6.1 * i
        C.column(B, u, -1.05, S, TOP, 0.42)
        B.prop("rc_cubby", u + 3.05, -1.05, yaw=270)
    # machines looking out over the pool
    pts = C.places(C.shift(line, 1.75), 1.32, 26.0)
    for p in pts[:17]:
        q = min(range(len(line) - 1), key=lambda i: math.dist(C.mid(line[i], line[i + 1]), p))
        d, n, _ = along(line[q], line[q + 1])
        B.prop("rc_treadmill" if p[0] < -8 else "rc_elliptical", p[0], p[1], yaw=math.degrees(math.atan2(-n[1], -n[0])))
    for v in (-19.0, -21.2, -23.4, -25.6):
        B.prop("rc_stepper", -26.2, v, yaw=0)


def studios(B):
    """Two of the exercise studios, open to look into: maple floor, mirrors, ceiling fans [P architect 10]; bags on a white frame before a plywood wall [P architect 04]."""
    m = B.m
    B.on("second")
    v0, v1 = SV
    for k, (id, u0, u1) in enumerate(STUDIOS):
        if k == 0:
            C.boards(m, rect(u0, v0, u1, v1), S + 0.008, C.MAPLE, C.MAPLES)
        else:
            m.flat(rect(u0, v0, u1, v1), S + 0.008, C.RUB3)
        back = C.PLY if k else C.WHITE
        wall(B, (u1, v0), (u0, v0), S, TOP, back, t=0.15, back=C.WHITE, base=C.BASE)
        wall(B, (u0, v0), (u0, v1), S, TOP, C.WHITE, t=0.15, back=C.WHITE, base=C.BASE)
        wall(B, (u1, v1), (u1, v0), S, TOP, C.WHITE, t=0.15, back=C.WHITE, base=C.BASE)
        dc = u0 + 1.6 if k == 0 else u1 - 1.6
        glazing(B, (u0, v1), (u1, v1), S, S + 2.9, step=1.6, transoms=(S + 2.35,), frame=C.FRAME, gaps=[(dc - u0 - 0.95, dc - u0 + 0.95, S + 2.35)])
        wall(B, (u0, v1), (u1, v1), S + 2.9, TOP, C.WHITE, t=0.12, back=(C.TURQ if k == 0 else C.YELLOW))
        B.door(id, "swing", (dc - 0.95, v1), (dc + 0.95, v1), S, 2.33, (0, -1), id, "second.south", name="Studio", leaf="leaf_glass", zone="south")
        for u in (u0 + 2.4, (u0 + u1) / 2, u1 - 2.4):
            C.line_light(B, [(u, v0 + 1.2), (u, v1 - 1.2)], TOP, lm=1100, k=3800)
        if k == 0:
            for i in range(5):
                a = u1 - 0.4 - (u1 - u0 - 0.8) * i / 5
                m.upright((a - 0.01, v0 + 0.02), (a - (u1 - u0 - 0.8) / 5 + 0.01, v0 + 0.02), S + 0.3, S + 2.7, C.MIRROR)
            for u in (u0 + 3.5, u1 - 3.5):
                B.prop("rc_fan", u, (v0 + v1) / 2, TOP)
            for i in range(6):
                B.prop("rc_hex", u1 - 0.6, v0 + 2.0 + 0.75 * i, S, yaw=180, tint="#8b9094" if i % 2 else "#35a9b5")
        else:
            for i in range(2):
                B.prop("rc_bags", u0 + 2.7 + 4.6 * i, v0 + 4.4, yaw=0)
            B.prop("rc_cubby", u0 + 0.35, v0 + 3.0, yaw=0)


def bay(B):
    """The fitness rooms over the south bay: windows on two sides and two windows down into the activity court [P 36]."""
    m = B.m
    B.on("second")
    s = lambda u: u + 42.4
    wall(B, (-42.4, -32.1), (W, -32.1), S, TOP, C.WHITE, [Gap(s(-41.0), s(-37.0), 6.4, 8.9), Gap(s(-34.6), s(-30.6), 6.4, 8.9)], base=C.BASE, t=0.35)
    for a, b in ((-41.0, -37.0), (-34.6, -30.6)):
        m.upright((a, -31.9), (b, -31.9), 6.4, 8.9, "glass")
        B.stop((a, -31.9), (b, -31.9), 6.3, 9.0, clear=True)
        m.box((a + b) / 2 - 0.03, -31.95, 6.4, (a + b) / 2 + 0.03, -31.85, 8.9, C.FRAME, skip="TB")
    wall(B, (-42.4, -48.15), (-42.4, -32.1), S, TOP, C.WHITE, [Gap(12.0, 13.0, S, S + 2.23)], base=C.BASE)
    door_shut(B, "staff_upper", (-42.4, -36.15), (-42.4, -35.15), S, 2.23, "closed", "second.bay", "Staff only", C.WOOD)
    m.upright((-42.38, -46.0), (-42.38, -37.6), S + 0.4, S + 2.6, C.MIRROR)
    for v in (-45.4, -42.0, -38.6, -35.2):
        C.line_light(B, [(-41.2, v), (-22.6, v)], TOP, lm=1000)
    for u in (-36.2, -30.0, -24.0):
        C.column(B, u, -39.9, S, TOP, 0.42)
    for i in range(4):
        B.prop("rc_dumbbells", -41.9, -45.2 + 2.5 * i, yaw=0)
    for i in range(6):
        B.prop("rc_bench", -39.4 + 2.2 * (i % 3), -44.0 + 3.0 * (i // 3), yaw=0)
    for i in range(7):
        B.prop("rc_bike", -31.0 + 1.25 * i, -46.3, yaw=270)
    for i in range(3):
        B.prop("rc_rack", -39.0 + 4.0 * i, -33.7, yaw=270)
    B.prop("rc_cable", -27.0, -36.4, yaw=270)
    B.prop("rc_cable", -31.2, -42.6, yaw=90)
    # what one sees through the corner window from the street: a dim room, nothing more [X]
    a, b, c, d = (-50.45, -44.6), (-47.6, -44.6), (-47.6, -48.95), (-50.45, -48.95)
    dim = ("paint", "#a9a59a")
    m.upright(a, b, 5.6, 9.1, dim)
    m.upright(b, c, 5.6, 9.1, dim)
    m.flat([a, b, c, d], 5.6, C.RUB)
    m.flat([a, b, c, d], 9.1, dim, up=False)


def rooms(B):
    R = B.room
    B.on("ground")
    R("south", "gym", ground_ring(), G - 0.2, CEIL + 0.4, "Machine floor")
    B.on("second")
    for id, u0, u1 in STUDIOS:
        R(id, "studio", rect(u0, SV[0], u1, SV[1]), S - 0.6, TOP + 0.2, "Studio")
    R("second.bay", "gym", [(-42.4, -48.2), (-20.3, -48.2)] + [p for p in F.UPPER if -48 < p[1] < -32.2] + [(-17.8, -32.1), (-42.4, -32.1)], S - 0.6, TOP + 0.2, "Fitness rooms over the south bay")
    R("second.south", "gym", [(W, -32.1), (-17.7, -32.1)] + [p for p in F.UPPER if p[1] > -32.0] + [(4.1, N), (W, N)], S - 0.6, TOP + 0.2, "Cardio floor at the pool side")
    R("terrace_s", "terrace", [(-20.2, -50.0), (-14.9, -50.0), (-14.9, -32.0), (-17.6, -32.0)] + [p for p in F.UPPER[::-1] if p[1] < -32.2], S - 0.2, S + 4.0, "South terrace")
