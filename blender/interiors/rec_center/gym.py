"""The three-court gym with its bench steps, the running track round it, the corridor along its south side and the balcony at the east end."""
import math

from ..kit.mesh import ccw, rect
from ..kit.parts import Gap, along, door_shut, glazing, wall
from . import common as C, facts as F

G, S, CEIL, TOP, HIGH = F.G, F.S, F.CEIL, F.TOP, F.HIGH
W, E, N, CS = F.SPLIT, F.WALL_E, F.WALL_N, F.CORRIDOR
FRONT = 1.93                                                        # glass between the corridor and the gym [P 35]
STEPS = (4.8, 29.2)
CURTAIN = (F.COURTS[0] + F.COURTS[1]) / 2                             # the divider hangs between the first two courts [2024 tour]
HALF, WIDE = 12.8, 7.62                                             # half length and half width of a school court (84 x 50 ft)


def build(B):
    B.zone("gym", ["hall", "south", "cardio"])
    ground(B)
    courts(B)
    gear(B)
    steps(B)
    corridor(B)
    upper(B)
    roofs(B)
    rooms(B)


def ground(B):
    m = B.m
    B.on("ground")
    B.walk("gym.floor", rect(W, FRONT, E, N), G, feel="wood")
    C.boards(m, rect(W, FRONT, E, N), G, C.MAPLE, C.MAPLES)
    m.flat(rect(-0.8, N, 4.2, 33.87), G + 0.002, C.STONE)
    # north wall under the track: pads, low grilles, end of the long window, two pairs of doors to the paseo [P 35, X]
    s = lambda u: u - W
    wall(B, (W, N), (E, N), G, CEIL, C.WHITE, [Gap(0, s(-1.10), 0.52, 3.0), Gap(s(-0.80), s(4.20), G, 3.0)], base=C.BASE, t=0.2, stop=False)
    B.stops([(W, N), (-0.80, N)], G - 1, CEIL)
    B.stop((4.20, N), (E, N), G - 1, CEIL)
    B.stop((-0.80, N), (4.20, N), 2.6, CEIL)
    B.stop((1.64, N), (1.76, N), G, 3.0)
    m.box(1.64, N, G, 1.76, N + 0.12, 3.0, C.FRAME, skip="NTB")
    m.box(-0.80, N, 2.48, 4.20, N + 0.10, 2.58, C.FRAME, skip="N")
    C.daylight(B, [(4.2, N), (-0.8, N)], G, 3.0, 0.8)
    for c in F.COURTS:
        for u in (c,):
            m.box(u - 3.0, N - 0.07, 0.35, u + 3.0, N, 2.25, C.PAD, skip="N")
            for k in range(1, 5):
                m.upright((u - 3.0 + 1.2 * k - 0.01, N - 0.074), (u - 3.0 + 1.2 * k + 0.01, N - 0.074), 0.35, 2.25, ("leather", "#16294f"))
    for i in range(8):                                              # perforated grilles low on the wall
        u = 6.0 + 6.8 * i
        if min(abs(u + 1.0 - c) for c in F.COURTS) > 4.4:
            m.upright((u, N - 0.012), (u + 2.0, N - 0.012), 0.45, 1.25, ("alu", "#8a9092"))
    # east wall
    wall(B, (E, N), (E, CS), G, CEIL, C.WHITE, [Gap(N - 27.0, N - 25.2, G, 2.4), Gap(N - 0.6, N + 0.6, G, 2.4)], base=C.BASE, t=0.2)
    door_shut(B, "gym_store", (E, 27.0), (E, 25.2), G, 2.23, "closed", "gym", "Equipment room", C.DOOR)
    door_shut(B, "east_exit", (E, 0.6), (E, -0.6), G, 2.23, "closed", "corridor", "Exit stair", C.DOOR)
    # glass to the corridor: storefront with three openings and columns with blue pads [P 35]
    gaps = [(10.6 - 4.4 - 0.95, 10.6 - 4.4 + 0.95, 2.5), (28.0 - 4.4 - 0.95, 28.0 - 4.4 + 0.95, 2.5), (45.4 - 4.4 - 0.95, 45.4 - 4.4 + 0.95, 2.5)]
    glazing(B, (4.4, FRONT), (54.0, FRONT), G, 3.1, step=2.067, transoms=(2.5,), frame=C.FRAME, gaps=gaps)
    for i, c in enumerate(F.COURTS):
        B.door("gym_glass_%d" % (i + 1), "open", (c - 0.95, FRONT), (c + 0.95, FRONT), G, 2.33, (0, 1), "gym", "corridor", name="Gym")
    wall(B, (54.0, FRONT + 0.1), (4.4, FRONT + 0.1), 3.1, CEIL, C.WHITE, t=0.2, back=C.WHITE)
    wall(B, (E, FRONT + 0.1), (54.0, FRONT + 0.1), G, CEIL, C.WHITE, t=0.2, back=C.WHITE, base=C.BASE)
    for i in range(9):
        u = 4.4 + 6.2 * i
        if min(abs(u - c) for c in F.COURTS) < 1.3:
            u += 1.4
        C.column(B, u, FRONT + 0.05, G, CEIL, 0.44)
        for a, b in (((u + 0.28, FRONT + 0.34), (u - 0.28, FRONT + 0.34)), ((u - 0.28, FRONT + 0.34), (u - 0.28, FRONT + 0.05)), ((u + 0.28, FRONT + 0.05), (u + 0.28, FRONT + 0.34))):
            m.upright(a, b, 0.3, 2.1, C.PAD)
    for u in range(2, 58, 5):                                       # lamps under the track
        C.bay(B, u + 0.6, 31.8, CEIL - 0.1, 4200, size=(1.2, 0.2))
    C.bounce(B, rect(50.0, 6.0, E, N), G + 2.3, 2600, step=4.6)
    for u, v in ((55.6, 27.0), (55.6, 20.0), (55.6, 13.0), (55.6, 6.0)):
        C.bay(B, u, v, CEIL - 0.1, 4200, size=(0.2, 1.2))


def courts(B):
    """Navy boundary lines, gold cross lines for volleyball, three-point arcs and keys [P 35]."""
    m = B.m
    h, w = G + 0.006, 0.05
    line = lambda pts, surf=C.NAVY, hh=h: C.ribbon(m, pts, w, hh, surf)
    for c in F.COURTS:
        u0, u1, v0, v1 = c - WIDE, c + WIDE, F.MID_V - HALF, F.MID_V + HALF
        line([(u0, v0), (u1, v0), (u1, v1), (u0, v1), (u0, v0)])
        line([(u0, F.MID_V), (u1, F.MID_V)])
        line(C.arc(c, F.MID_V, 1.8, 1.8, 0, 360, 24))
        for sg, base in ((1, v0), (-1, v1)):
            line([(c - 1.83, base), (c - 1.83, base + sg * 5.8), (c + 1.83, base + sg * 5.8), (c + 1.83, base)])
            line([(c + p[0], base + sg * (5.8 + p[1])) for p in C.arc(0, 0, 1.8, 1.8, 0, 180, 12)])
            r = 6.02
            line([(c - r, base)] + [(c - p[0], base + sg * (1.6 + p[1])) for p in C.arc(0, 0, r, r, 0, 180, 20)] + [(c + r, base)])
            B.prop("rc_hoop", c, base + sg * 1.22, yaw=90 if sg > 0 else -90)
        y0, y1 = F.MID_V - 4.5, F.MID_V + 4.5                       # volleyball across the court
        gold = lambda pts: line(pts, C.GOLD, h + 0.004)
        gold([(c - 7.4, y0), (c + 7.4, y0), (c + 7.4, y1), (c - 7.4, y1), (c - 7.4, y0)])
        gold([(c - 3.0, y0), (c - 3.0, y1)])
        gold([(c + 3.0, y0), (c + 3.0, y1)])
    for i, c in enumerate(F.COURTS):
        for k, (u, v) in enumerate(((c - 3, F.MID_V - 6), (c + 2.5, F.MID_V - 8), (c + 3, F.MID_V + 7), (c - 2, F.MID_V + 8.5))):
            B.spot("court%d.%d" % (i + 1, k + 1), "stand", u, v, 90 if v < F.MID_V else 270, "gym")


def board(m, u, z, sg=-1):
    """A scoreboard on the north wall: navy, two rows of dark windows with a few lit figures. Words left out."""
    y = N - 0.09
    m.box(u - 1.45, y, z, u + 1.45, N, z + 1.05, ("satin", "#14223f"), skip="N")
    q = y - 0.004
    lit = ("screen", "#ffb35a")
    for x0, x1, z0, z1 in ((-0.42, 0.42, 0.62, 0.95), (-1.30, -0.80, 0.42, 0.80), (0.80, 1.30, 0.42, 0.80), (-1.30, -0.95, 0.10, 0.30), (0.95, 1.30, 0.10, 0.30), (-0.20, 0.20, 0.18, 0.42), (-0.62, -0.34, 0.12, 0.32), (0.34, 0.62, 0.12, 0.32)):
        m.upright((u + x1, q), (u + x0, q), z + z0, z + z1, ("satin", "#070a10"))
        k = 2 if x1 - x0 > 0.45 else 1
        for i in range(k):
            c, h = u + x0 + (x1 - x0) * (i + 0.5) / k, (z1 - z0) * 0.36
            for dz in (-h, 0, h):
                m.upright((c + h * 0.45, q - 0.003), (c - h * 0.45, q - 0.003), z + (z0 + z1) / 2 + dz - 0.012, z + (z0 + z1) / 2 + dz + 0.012, ("satin", "#ff9d3c"))
            for dx in (h * 0.45, -h * 0.45):
                m.upright((c + dx + 0.012, q - 0.003), (c + dx - 0.012, q - 0.003), z + (z0 + z1) / 2 - h, z + (z0 + z1) / 2 + h, ("satin", "#ff9d3c"))
    for x in (-1.05, 1.05):                                     # where the names of the sides would stand
        m.upright((u + x + 0.22, q), (u + x - 0.22, q), z + 0.86, z + 0.93, ("satin", "#e8ebee"))


def gear(B):
    """What hangs and stands in the gym in the 2024 tour: the divider between two courts, scoreboards, a volleyball net, wood seats folded against the wall."""
    m = B.m
    u = CURTAIN
    a, b = 2.75, 29.95
    navy, net = ("fabric", "#22366a"), ("paint", "#f2eee2")
    n = 34
    wave = [(u + 0.045 * math.sin(i * 1.9), a + (b - a) * i / n) for i in range(n + 1)]
    for p, q in zip(wave, wave[1:]):
        for lo, hi, c in ((G + 0.02, G + 2.45, navy), (G + 2.45, 10.6, net)):
            m.upright(p, q, lo, hi, c)
            m.upright(q, p, lo, hi, c)
    for i in range(6):                                              # white tapes that pull it up
        v = a + 0.4 + (b - a - 0.8) * i / 5
        for du, k in ((-0.055, -1), (0.055, 1)):
            p, q = (u + du, v - 0.03), (u + du, v + 0.03)
            m.upright(*((p, q) if k > 0 else (q, p)), G + 0.05, 10.6, ("satin", "#f1f1ee"))
    m.cyl((u, a, 10.62), (u, b, 10.62), 0.06, C.TRUSS, 8, caps=True)
    B.stop((u, a), (u, b), G - 0.5, 10.6)
    for c, off in ((F.COURTS[0], 2.2), (F.COURTS[1], 2.2)):
        board(m, c + off, 3.05)
    # volleyball: white lines along the court, a net over the middle line
    c, h = F.COURTS[0], G + 0.012
    white = lambda pts: C.ribbon(m, pts, 0.05, h, C.LINE)
    for c in F.COURTS:
        white([(c - 4.5, F.MID_V - 9), (c + 4.5, F.MID_V - 9), (c + 4.5, F.MID_V + 9), (c - 4.5, F.MID_V + 9), (c - 4.5, F.MID_V - 9)])
        for s in (-3, 3):
            white([(c - 4.5, F.MID_V + s), (c + 4.5, F.MID_V + s)])
    c = F.COURTS[0]
    v, lo, hi = F.MID_V, G + 1.43, G + 2.43
    for s in (-5.3, 5.3):
        m.cyl((c + s, v, G), (c + s, v, G + 2.55), 0.045, ("powder", "#2a2d2f"), 8, caps=True)
        m.cyl((c + s, v, G), (c + s, v, G + 1.85), 0.14, C.PAD, 6, caps=True)
        B.block(rect(c + s - 0.14, v - 0.14, c + s + 0.14, v + 0.14), G - 0.3, G + 2.5)
    for z0, z1 in ((lo, lo + 0.05), (hi - 0.07, hi)):
        for p, q in (((c - 5.3, v), (c + 5.3, v)), ((c + 5.3, v), (c - 5.3, v))):
            m.upright(p, q, z0, z1, ("fabric", "#f4f3ee"))
    for s in (-4.6, 4.6):
        m.box(c + s - 0.03, v - 0.008, lo, c + s + 0.03, v + 0.008, hi, ("fabric", "#f4f3ee"))
    t = ("fabric", "#2c3036")
    for i in range(1, 76):                                          # the net itself: 14 cm squares of thin cord
        x = c - 5.3 + 10.6 * i / 76
        m.upright((x - 0.004, v), (x + 0.004, v), lo, hi, t)
        m.upright((x + 0.004, v), (x - 0.004, v), lo, hi, t)
    for j in range(1, 7):
        z = lo + (hi - lo) * j / 7
        m.upright((c - 5.3, v), (c + 5.3, v), z - 0.004, z + 0.004, t)
        m.upright((c + 5.3, v), (c - 5.3, v), z - 0.004, z + 0.004, t)
    B.stop((c - 5.3, v), (c + 5.3, v), lo - 0.1, hi)
    # seats folded away against the east wall
    v0, v1 = 8.0, 22.5
    for k in range(5):
        x = E - 1.15 + 0.06 * k
        z = G + 0.42 + 0.36 * k
        m.box(x, v0, z - 0.30, E, v1, z, C.WOOD, skip="BE", grain=(0, 1, 0))
        m.upright((x + 0.05, v1), (x + 0.05, v0), z - 0.36, z - 0.30, ("satin", "#5a4a38"))
    m.box(E - 1.10, v0 + 0.05, G, E, v1 - 0.05, G + 0.12, ("satin", "#0e1834"), skip="BE")
    B.block(rect(E - 1.15, v0, E, v1), G - 0.3, G + 1.9)


def steps(B):
    """Three wood bench steps with navy cubby fronts at the west end, a low white wall behind them [P 35]; mirrors and dumbbells stand on its other side [P 30]."""
    m = B.m
    v0, v1 = STEPS
    for k in range(3):
        u1 = 1.4 - 0.95 * k
        h = G + 0.45 * (k + 1)
        m.flat(rect(u1 - 0.95, v0, u1 + 0.02, v1), h, C.WOOD, grain=(0, 1))
        m.upright((u1 + 0.02, v0), (u1 + 0.02, v1), h - 0.06, h, C.WOOD, grain=(0, 1, 0))
        m.upright((u1, v0), (u1, v1), h - 0.45, h - 0.06, C.NAVY)
        n = 20
        for i in range(n):
            a = v0 + (v1 - v0) * i / n + 0.06
            m.upright((u1 + 0.004, a), (u1 + 0.004, a + (v1 - v0) / n - 0.12), h - 0.40, h - 0.10, ("satin", "#0e1834"))
        for v, a, b in ((v0, u1 - 0.95, u1), (v1, u1, u1 - 0.95)):
            m.upright((a, v), (b, v), G, h, C.WHITE)
        B.block(rect(u1 - 0.95, v0, u1, v1), G - 0.3, h)
        for i in range(10):
            B.spot("bench.%d.%d" % (k + 1, i + 1), "seat", u1 + 0.42, v0 + 1.4 + 2.4 * i, 0, "gym", h=h - 0.45, seat=0.45)
        B.walk("bench.%d" % (k + 1), rect(u1 - 0.95, v0, u1 + 0.02, v1), h, feel="wood")
        for i, v in enumerate((v0 + 7.4, v0 + 17.0)):               # half steps, so that the upper rows can be climbed
            q = rect(u1, v - 0.75, u1 + 0.42, v + 0.75)
            m.box(u1, v - 0.75, h - 0.45, u1 + 0.42, v + 0.75, h - 0.225, C.WOOD, skip="BW")
            m.upright((u1 + 0.423, v - 0.75), (u1 + 0.423, v + 0.75), h - 0.275, h - 0.235, C.GOLD)
            B.walk("bench.%d.half_%d" % (k + 1, i + 1), q, h - 0.225, feel="wood")
            B.block(q, h - 0.8, h - 0.225)
    top = G + 2.75
    m.upright((W + 0.15, v0), (W + 0.15, v1), G, top, C.WHITE)
    m.upright((W, v1), (W, v0), G, top, C.WHITE)
    m.upright((W, v0), (W + 0.15, v0), G, top, C.WHITE)
    m.upright((W + 0.15, v1), (W, v1), G, top, C.WHITE)
    m.flat(rect(W, v0, W + 0.15, v1), top, C.WHITE)
    m.upright((W - 0.02, v1 - 0.6), (W - 0.02, v0 + 0.6), G + 0.35, G + 2.35, C.MIRROR)
    B.block(rect(W - 0.02, v0, W + 0.15, v1), G - 0.3, top)
    for i in range(9):
        B.prop("rc_dumbbells", W - 0.42, v0 + 1.8 + 2.6 * i, yaw=180)
    for v in (v0 - 0.35, v1 + 0.35):
        C.column(B, W + 0.2, v, G, CEIL)


def corridor(B):
    m = B.m
    B.on("ground")
    ring = [(W, -0.7), (4.0, -0.7), (4.0, CS), (E, CS), (E, FRONT), (W, FRONT)]
    B.walk("corridor.floor", ring, G)
    m.flat(ring, G, C.STONE)
    s = lambda u: E - u
    shut = [("change_1", 8.2, 9.8, "Changing rooms"), ("change_2", 14.2, 15.8, "Changing rooms"), ("change_family", 20.0, 21.0, "Family changing room"), ("office_1", 27.0, 28.0, "Offices"),
            ("office_2", 33.0, 34.0, "Offices"), ("service", 39.0, 40.6, "Service"), ("passage", 52.2, 53.4, "Service")]
    gaps = [Gap(s(b), s(a), G, 2.4) for _, a, b, _ in shut] + [Gap(s(48.6), s(46.8), G, 2.5)]
    wall(B, (E, CS), (4.0, CS), G, CEIL, C.WHITE, gaps, base=C.BASE, t=0.15)
    for id, a, b, name in shut:
        door_shut(B, id, (b, CS), (a, CS), G, 2.23, "closed", "corridor", name, C.WOOD)
        B.prop("plate_room" if "office" in id or id in ("service", "passage") else "plate_wc", b + 0.35, CS + 0.01, 1.55, yaw=90)
    B.door("multi_door", "swing", (48.6, CS - 0.07), (46.8, CS - 0.07), G, 2.33, (0, -1), "multipurpose", "corridor", name="Multipurpose room", leaf="leaf_glass", zone="cardio", level="ground")
    m.box(46.8, CS - 0.15, 2.5, 48.6, CS, 2.56, C.FRAME, skip="EW")
    m.flat([(W, -0.7), (4.0, -0.7), (4.0, CS), (E, CS), (E, 2.6), (W, 2.6)], CEIL, C.CEILING, up=False)
    C.line_light(B, [(0.0, 0.2), (58.0, 0.2)], CEIL, lm=1400, k=3800)
    for i in range(5):                                              # a turquoise band along the wall above the doors
        m.upright((E - 11 * i, CS + 0.006), (max(4.0, E - 11 * (i + 1)), CS + 0.006), 3.2, 3.6, (C.TURQ, C.TURQ2, C.TURQ3)[i % 3])
    for u in (12.0, 24.2, 36.6):
        B.prop("rc_woodbench", u, CS + 0.45, yaw=90)


def upper(B):
    m = B.m
    B.on("second")
    w0, w3 = C.east(C.track()), C.east(C.track(F.TR["w"]))
    ou = lambda e, n: [(e, -0.7), (e, n), (W, n)] + w0[::-1][:-1]
    B.walk("gym.track", w0 + w3[::-1], S)
    B.walk("gym.outer", ou(E, 33.84), S)
    from .hall import lanes
    lanes(m, w0, w3, west_side=False)
    m.flat(ou(E, 34.4), S, C.RUB2)
    m.flat(ou(E, N), CEIL, C.CEILING, up=False)


    soffit(m, w0, w3)
    # edge: turquoise in three shades; the rail; the rods
    pts = [w3[0]] + [(W + (46.5 - W) * i / 8, 2.6) for i in range(1, 8)] + [p for p in w3[1:-1]] + [(46.5 - (46.5 - W) * i / 8, 30.1) for i in range(1, 8)] + [w3[-1]]
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        m.upright(b, a, CEIL, F.FASCIA, (C.TURQ, C.TURQ2, C.TURQ3, C.TURQ)[i % 4])
    C.rail(B, pts, S)
    C.rods(m, C.places(pts, 6.2, 3.0), S, HIGH)
    # north side: glass as far as u 15, a slanted end, then closed wall [X]
    C.band(B, [(15.0, 34.55), (W, 34.55)], F.ROWS)
    m.face([(15.0, 34.08, TOP), (20.8, 34.08, S), (E, 34.08, S), (E, 34.08, TOP)], C.WHITE)       # the backs of the exterior's fittings reach in to 34.13
    m.face([(15.0, 34.11, TOP), (15.0, 34.11, S), (20.8, 34.11, S)], C.AQUA)
    B.stop((W, 33.9), (E, 33.9), S - 0.4, TOP, clear=True)
    for i in range(10):
        C.column(B, 2.7 + 6.18 * i, 33.95, S, TOP, 0.42)
    # east wall: diagonal stripes in blue, yellow and grey, and the field of frosted panes [P 32, X]
    top = TOP
    m.upright((E, 34.2), (E, -2.4), S, top, C.WHITE)
    B.stop((E, 34.2), (E, -2.4), S - 0.4, top)
    x = E - 0.012
    for a, w, c in ((12.0, 2.0, C.BLUE), (14.6, 0.9, C.YELLOW), (16.0, 1.6, ("satin", "#9aa3a8")), (18.4, 3.0, C.NAVY), (22.2, 0.8, C.TURQ2), (24.0, 1.8, C.BLUE), (27.0, 0.9, C.YELLOW)):
        m.face([(x, a + w, S + 0.1), (x, a, S + 0.1), (x, a + 3.4, top), (x, a + 3.4 + w, top)], c)
    cut = lambda v: 10.8 - 0.635 * (v + 2.3)
    m.face([(x, 5.8, S + 0.02), (x, -2.3, S + 0.02), (x, -2.3, top), (x, (10.8 - top) / 0.635 - 2.3, top)], ("skywell", "#cfe4e6"))
    for k in range(6):
        v = -2.3 + 1.65 * k
        if cut(v) > S:
            m.box(x - 0.05, v - 0.03, S, x, v + 0.03, min(top, cut(v)), C.BAR, skip="ETB")
    for k in range(5):
        z = S + 0.95 * k
        v = min(5.8, (10.8 - z) / 0.635 - 2.3)
        m.box(x - 0.05, -2.3, z, x, v, z + 0.05, C.BAR, skip="ENS")
    B.window((E - 0.5, 0.8, 7.4), (-1, 0, 0), 6.0, 3.0, 0.5)
    m.flat(rect(54.0, -2.4, E, -0.7), S, C.RUB2)
    B.walk("gym.southeast", rect(53.8, -2.4, E, -0.5), S)
    # rowing machines on the balcony [P 32]
    for i in range(6):
        B.prop("rc_rower", 56.9, 8.0 + 1.65 * i, yaw=180)
    for i in range(4):
        B.prop("rc_bike", 57.0, 19.0 + 1.5 * i, yaw=180)


def soffit(m, w0, w3):
    """The underside of the track: north and east only, the south side belongs to the corridor's ceiling."""
    a = [(54.0, 6.8)] + [p for p in w0 if p[1] > 6.9]
    b = [(50.7, 6.8)] + [p for p in w3 if p[1] > 6.9]
    C.between(m, a, b, F.CEIL, C.CEILING, up=False)
    ring = [p for p in w0 if p[0] >= 46.4 and 2.6 <= p[1] < 6.9] + [(50.7, 6.8)] + [p for p in w3[::-1] if p[0] > 46.6 and p[1] < 6.7] + [(46.5, 2.6)]
    m.flat([(54.0, 2.6)] + [(54.0, 6.8)] + ring[ring.index((50.7, 6.8)):], F.CEIL, C.CEILING, up=False)


def roofs(B):
    """Trays of warm light over the track; over the courts the high roof with its white trusses [P 30, 35]."""
    m = B.m
    w3 = C.east(C.track(F.TR["w"]))
    ring = [(W, 34.55), (W, 30.1)] + w3[::-1][1:] + [(W, -0.7), (54.0, -0.7), (54.0, -2.4), (E, -2.4), (E, 34.55)]
    trays = [(u, 30.7, u + 4.4, 32.9) for u in (-0.2, 6.0, 12.2, 18.4, 24.6, 30.8, 37.0, 43.2, 49.4)] + [(u, -0.1, u + 4.4, 2.0) for u in (2.0, 9.0, 16.0, 23.0, 30.0, 37.0)] + [(55.2, v, 58.0, v + 4.4) for v in (6.0, 13.0, 20.0, 27.4)]
    m.flat(ring, TOP, C.CEILING, up=False, holes=[rect(*t) for t in trays])
    for t in trays:
        C.cove(B, *t, TOP, lm=1500)
    C.fascia(m, w3[::-1], TOP, HIGH, C.TRAY)
    m.flat(w3, HIGH, C.CEILING, up=False)
    for i in range(9):
        C.truss(m, (1.4 + 6.0 * i, 2.7), (1.4 + 6.0 * i, 30.0), 10.7, 12.2, 9)
    for v in (9.5, 23.0):
        m.bar((W, v, 10.7), (50.6, v, 10.7), 0.08, 0.08, C.TRUSS, caps=False)
    for i in range(6):
        for v in (6.0, 13.0, 20.2, 27.2):
            C.bay(B, 4.4 + 8.4 * i, v, 9.6, 30000, size=(1.3, 0.6), up=0.5)


def rooms(B):
    R = B.room
    w3 = C.east(C.track(F.TR["w"]))
    B.on("second")
    R("gym.air", "atrium", w3, CEIL + 0.3, HIGH + 0.1, "Over the courts")
    R("second.track", "gym", [(W, -0.7), (54.0, -0.7), (54.0, -2.4), (E, -2.4), (E, 34.1), (20.8, 34.1), (20.8, 34.5), (W, 34.5)], CEIL + 0.3, TOP + 0.4, "Running track")
    B.on("ground")
    R("gym", "gym", rect(W, FRONT, E, N), G - 0.2, CEIL + 0.3, "Gym")
    R("corridor", "corridor", [(W, -0.7), (4.0, -0.7), (4.0, CS), (E, CS), (E, FRONT), (W, FRONT)], G - 0.2, CEIL + 0.3, "Gym corridor")
