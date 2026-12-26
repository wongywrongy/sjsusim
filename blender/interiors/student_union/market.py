"""The market beside Union Square, after a 2024 tour video: black coolers along one wall with our own mark, a grocery bag, over them, an island of tills with
chest freezers before it, and a counter in a curve under a black band with the name in gold. Where it lies in the building is a guess:
the plan shows a nook here and no use. Both builds draw it (build.py, build_corner.py) into a zone of its own, so the baked light of the
food court (zone "square") stays valid. Its stall keeps the id "coffee": the life on campus sells there."""
import math

from ..kit.mesh import rect, triangulate
from ..kit.parts import Gap, door_shut, downlight, wall  # noqa: F401
from . import facts as F
from .common import BASE, WHITE, exit_sign
from .letters import layout, word

NAME = "Paseo Freshish"
H = F.SQUARE
U0, U1, V0, V1 = -73.80, -65.70, 12.45, 24.60
OPEN = 20.25                                                # the side towards the hall is open up to here
CEIL, TALL = 3.55, 4.00                                     # the hall's ceiling, and its height over the floor
TOP = H + 3.20                                              # this room's own ceiling
C, R = (-67.0, 17.9), 4.90                                  # the curve of the counter: its middle and its front
T0, T1 = 174.0, 75.0                                        # from the staff's way in to the east wall
DEEP = 0.70
CREAM_T = ("satin", "#e9dcbd")
INK = ("satin", "#1c1b1c")
BROWN = ("oak", "#8f5a40")
GOLD = ("satin", "#d2a94e")
PIER = ("satin", "#33261f")
ORDER = 124.0                                               # degrees on the curve: where one orders, and picks up
PICKUP = (103.0, 94.0)


def at(t, r):
    a = math.radians(t)
    return C[0] + r * math.cos(a), C[1] + r * math.sin(a)


# the stall's own axes, as the other nine have them (corner/stalls.py): x along the counter, y into the kitchen
YAW, WIDE, DEPTH = 34.0, 5.90, 2.40
_c, _s = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
_m = at(YAW + 90, R)
AT = (_m[0] - _c * WIDE / 2, _m[1] - _s * WIDE / 2)
STAFF = [(ORDER, 5.98), (158.0, 6.05), (97.0, 5.98)]


def local(p):
    """A place in the building -> the stall's axes."""
    x, y = p[0] - AT[0], p[1] - AT[1]
    return x * _c + y * _s, -x * _s + y * _c


def line():
    """Order place (u, v, yaw) and the way the line takes from there."""
    p = at(ORDER, R - 0.52)
    return (*p, ORDER), [(p[0], 19.9), (-66.7, 19.9), (-66.7, 18.95), (-70.4, 18.95), (-70.4, 18.0), (-66.55, 18.0), (-66.55, 12.9)]


def pickups():
    return [(*at(t, R - 0.50), t) for t in PICKUP]


def ring_():
    return rect(U0, V0, U1, V1)


def build(B, spots=True):
    B.zone("market", sees=["square", "link", "west"], first=True)
    B.on("ground")
    shell(B)
    coolers(B)
    band(B)
    counter(B)
    back(B)
    island(B)
    lights(B)
    B.room("stall.coffee", "service", [at(T0 + (T1 - T0) * i / 10, R + 0.3) for i in range(11)][::-1] + [(-72.75, 17.50), (U0, 17.50), (U0, V1), (U1, V1)], H, TOP, NAME, level="ground")
    B.room("market", "shop", ring_(), H, TOP, NAME, level="ground")
    B.spot("market.till.1", "stand", -70.15, 16.75, 270, "market", H)
    B.spot("market.till.2", "stand", -68.5, 17.62, 270, "market", H)
    B.spot("market.till.staff", "serve", -69.95, 15.2, 90, "market", H)
    if spots:                                                # the ordinary file; the corner puts its own longer line (corner/square.py)
        (u, v, yaw), pts = line()
        B.spot("coffee", "order", u, v, yaw, "market", H)
        for i in range(1, 3):
            B.spot("coffee.%d" % i, "queue", u, v - 0.75 * i, 90, "market", H, of="coffee", n=i)


# ------------------------------------------------------------------------------------------------------------ shell
def shell(B):
    m = B.m
    r = ring_()
    m.flat(r, H, ("tile", "#a39b8f"), grain=(0, 1, 0))       # 30 x 60 cm, half overlapped
    B.walk("nook.market", rect(U0, V0, U1 + 0.05, V1), H, feel="stone")
    m.flat(r, TOP, ("paint", "#dfddd6"), up=False)
    g = ("satin", "#a7a59e")                                # joints of the tiles, 0.6 x 1.2 m
    for i in range(1, 14):
        u = U0 + 0.6 * i
        if u < U1:
            m.flat(rect(u - 0.006, V0, u + 0.006, V1), TOP - 0.002, g, up=False)
    for i in range(1, 11):
        v = V0 + 1.2 * i
        if v < V1:
            m.flat(rect(U0, v - 0.006, U1, v + 0.006), TOP - 0.002, g, up=False)
    wall(B, (U1 + 0.02, V0), (U0, V0), H, TOP, WHITE, base=BASE)
    wall(B, (U0, V0), (U0, 17.25), H, TOP, WHITE)
    wall(B, (U0, 17.25), (U0, V1), H, TOP, CREAM_T)
    wall(B, (U0, V1), (U1, V1), H, TOP, CREAM_T, gaps=[Gap(3.95, 4.85, H, H + 2.14)])
    wall(B, (U1, V1), (U1, OPEN), H, TOP, CREAM_T)
    m.upright((U1, V0), (U1, OPEN), TOP, CEIL, WHITE)        # the hall's ceiling is higher: a board over the opening
    m.upright((U1 - 0.12, OPEN), (U1 - 0.12, V0), TOP - 0.02, TOP, WHITE)
    # the dark pier beside the coolers
    m.box(U0, 16.98, H, -73.0, 17.48, TOP, PIER, skip="WTB")
    B.block(rect(U0, 16.98, -73.0, 17.48), H, TOP)
    for i in range(3):
        m.box(-73.0, 17.10 + 0.10 * i, H + 2.42, -72.985, 17.16 + 0.10 * i, H + 2.50, ("satin", "#dcdad2"), skip="W")
    exit_sign(B, -66.3, 14.4, TOP - 0.02, 0)


def coolers(B):
    m = B.m
    for i, item in enumerate(("cooler_soda", "cooler_mixed", "cooler_juice")):
        B.prop(item, U0 + 0.005, 13.46 + 1.41 * i, H, 0)
    a, b = 12.72, 16.98
    m.box(U0, V0, H, U0 + 0.80, a + 0.03, H + 2.05, ("satin", "#17181a"), skip="WSB")
    B.block(rect(U0, V0, U0 + 0.80, a + 0.03), H, H + 2.05)
    m.face([(U0 + 0.80, V0, H + 2.05), (U0 + 0.80, b, H + 2.05), (U0 + 0.55, b, H + 2.36), (U0 + 0.55, V0, H + 2.36)], ("steel", "#c9ccce"))      # steel strip over them, leaning back
    m.upright((U0 + 0.55, V0), (U0 + 0.55, b), H + 2.36, TOP, WHITE)
    basket(m, 16.05, H + 2.42, U0 + 0.556)


def basket(m, v, z, u):
    """Our own mark: a paper bag with a crooked smile, a loaf, a leek and an egg looking out of it. 0.75 m high, facing +u."""
    P = lambda pts, c, k: m.face([(u + 0.002 * k, v + x, z + y) for x, y in pts], ("satin", c))
    disc = lambda x, y, r, c, k, ry=None, n=16: P([(x + r * math.cos(2 * math.pi * i / n), y + (ry or r) * math.sin(2 * math.pi * i / n)) for i in range(n)], c, k)
    P([(-0.20, 0.30), (-0.08, 0.30), (-0.20, 0.72), (-0.27, 0.74), (-0.31, 0.68)], "#c98a3f", 0)       # loaf
    for q in (0.42, 0.52, 0.62):
        x = -0.14 - (q - 0.30) * 0.27
        P([(x - 0.05, q - 0.01), (x + 0.05, q + 0.02), (x + 0.045, q + 0.04), (x - 0.055, q + 0.01)], "#f0d9a8", 1)
    P([(0.10, 0.30), (0.17, 0.30), (0.19, 0.56), (0.12, 0.56)], "#e9ecd6", 0)                          # leek
    for a, b in ((-0.02, 0.70), (0.13, 0.76), (0.30, 0.68)):
        P([(0.12, 0.56), (0.19, 0.56), (b * 0 + a + 0.03, b), (a - 0.02, b - 0.03)], "#4d8a3f", 0)
    disc(0.0, 0.46, 0.075, "#f7f0df", 0, 0.10)                                                         # egg
    top = [(-0.27, 0.42)] + [(-0.27 + 0.54 * i / 8, 0.42 - (0.045 if i % 2 else 0.0)) for i in range(1, 8)] + [(0.27, 0.42)]
    P([(-0.23, 0.0), (0.23, 0.0)] + top[::-1], "#8a5a33", 2)
    P([(0.15, 0.0), (0.23, 0.0), (0.27, 0.42), (0.19, 0.40)], "#6f4526", 3)
    for x in (-0.10, 0.05):
        disc(x, 0.25, 0.020, "#2a1a12", 3, 0.030, 10)
    for i in range(6):                                       # the smile
        a, b = -0.13 + 0.035 * i, -0.13 + 0.035 * (i + 1)
        y = lambda x: 0.13 + 5.0 * (x + 0.045) ** 2 + 0.12 * x
        P([(a, y(a) - 0.010), (b, y(b) - 0.010), (b, y(b) + 0.010), (a, y(a) + 0.010)], "#2a1a12", 3)


# ----------------------------------------------------------------------------------------------------- the curve
def arc(m, r0, r1, t0, t1, z0, z1, surf, n=None, top=None, skip="", grain=None):
    """A bent box from t0 down to t1 degrees. skip: I inner, O outer side, T, B, S start, E end."""
    n = n or max(1, round(abs(t0 - t1) / 5.0))
    for i in range(n):
        a, b = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + 1) / n
        p, q, s, t = at(a, r0), at(b, r0), at(b, r1), at(a, r1)
        if "I" not in skip:
            m.upright(p, q, z0, z1, surf, grain)
        if "O" not in skip:
            m.upright(s, t, z0, z1, surf, grain)
        if "T" not in skip:
            m.face([(*p, z1), (*q, z1), (*s, z1), (*t, z1)], top or surf)
        if "B" not in skip:
            m.face([(*t, z0), (*s, z0), (*q, z0), (*p, z0)], surf)
    if "S" not in skip:
        m.upright(at(t0, r1), at(t0, r0), z0, z1, surf)
    if "E" not in skip:
        m.upright(at(t1, r0), at(t1, r1), z0, z1, surf)


def bent(m, text, t, z, size, r, color, font="serif", gap=0.0, off=0.012):
    """Words on the inner side of the curve, every letter on its own chord, the middle at t degrees."""
    parts, w = layout(text, size, font, gap)
    c = color
    for ring, holes in parts:
        x = (min(p[0] for p in ring) + max(p[0] for p in ring)) / 2
        a = t - math.degrees((x - w / 2) / r)
        o, d = at(a, r - off), math.radians(a - 90)
        P = lambda p: (o[0] + math.cos(d) * (p[0] - x), o[1] + math.sin(d) * (p[0] - x), z + p[1])
        q, tri = triangulate(ring, holes)
        n = (math.sin(d), -math.cos(d), 0)
        from ..kit.mesh import tint_of
        m._bucket(c).add([P(p) for p in q], n, q, q, tint_of(c), tri)
    return w


def sketch(m, shape, t, z, k, r, color=("satin", "#a9a294")):
    """Small line drawings of food beside the name: outlines of thin quads."""
    lines = dict(
        mushroom=[[(-0.55, 0.02), (-0.42, 0.36), (0.0, 0.52), (0.42, 0.36), (0.55, 0.02), (-0.55, 0.02)], [(-0.14, 0.02), (-0.20, -0.48), (0.20, -0.48), (0.14, 0.02)], [(-0.25, 0.18), (-0.12, 0.30)], [(0.12, 0.16), (0.27, 0.22)]],
        fish=[[(-0.62, 0.0), (-0.30, 0.26), (0.10, 0.24), (0.42, 0.0), (0.10, -0.24), (-0.30, -0.26), (-0.62, 0.0)], [(0.42, 0.0), (0.72, 0.26), (0.64, 0.0), (0.72, -0.26), (0.42, 0.0)], [(-0.24, 0.24), (-0.16, 0.0), (-0.24, -0.24)], [(-0.44, 0.06), (-0.40, 0.09)]],
        cheese=[[(-0.60, -0.30), (0.60, -0.30), (0.60, 0.06), (-0.60, -0.02), (-0.60, -0.30)], [(-0.60, -0.02), (0.30, 0.42), (0.60, 0.06)], [(-0.26, -0.20), (-0.14, -0.12), (-0.02, -0.20), (-0.14, -0.26), (-0.26, -0.20)], [(0.22, -0.10), (0.32, -0.04), (0.42, -0.12), (0.30, -0.18), (0.22, -0.10)]],
        mug=[[(-0.36, 0.16), (-0.30, -0.44), (0.24, -0.44), (0.30, 0.16), (-0.36, 0.16)], [(0.29, 0.06), (0.54, 0.02), (0.50, -0.26), (0.26, -0.28)], [(-0.16, 0.28), (-0.08, 0.40), (-0.18, 0.52), (-0.10, 0.64)], [(0.08, 0.28), (0.16, 0.40), (0.06, 0.52), (0.14, 0.64)]],
        cookie=[[(0.12, 0.44), (-0.20, 0.42), (-0.44, 0.18), (-0.46, -0.16), (-0.24, -0.42), (0.10, -0.46), (0.40, -0.26), (0.47, 0.02), (0.30, 0.06), (0.26, 0.22), (0.10, 0.26), (0.12, 0.44)], [(-0.22, 0.14), (-0.14, 0.18)], [(-0.12, -0.18), (-0.04, -0.14)], [(0.14, -0.08), (0.22, -0.12)]])[shape]
    a = math.radians(t - 90)
    o = at(t, r - 0.010)
    P = lambda x, y: (o[0] + math.cos(a) * x * k, o[1] + math.sin(a) * x * k, z + y * k)
    w = 0.028
    for path in lines:
        for (x0, y0), (x1, y1) in zip(path, path[1:]):
            L = math.hypot(x1 - x0, y1 - y0) or 1
            nx, ny = -(y1 - y0) / L * w, (x1 - x0) / L * w
            m.face([P(x0 - nx, y0 - ny), P(x1 - nx, y1 - ny), P(x1 + nx, y1 + ny), P(x0 + nx, y0 + ny)], color)


def band(B):
    m = B.m
    z0, z1 = H + 2.50, TOP
    arc(m, R, R + 0.14, 187, T1, z0, z1, INK, n=24, skip="TE")
    p, q = at(187, R), (-73.0, 17.22)
    m.upright(q, p, z0, z1, INK)                             # straight on to the pier
    m.upright((p[0], p[1] + 0.14), (q[0], q[1] + 0.14), z0, z1, INK)
    m.face([(*q, z0), (q[0], q[1] + 0.14, z0), (p[0], p[1] + 0.14, z0), (*p, z0)], INK)
    for a, b in ((187, 160), (160, 130), (130, 100), (100, T1)):
        B.stop(at(a, R), at(b, R), z0, z1)
    bent(m, NAME.upper(), 126, z0 + 0.24, 0.235, R, GOLD, "serif", gap=0.022)
    for s, t, k in (("fish", 151, 0.25), ("mug", 101.5, 0.23), ("mushroom", 96, 0.23), ("cheese", 90, 0.23)):
        sketch(m, s, t, z0 + 0.34, k, R)
    # the lower canopy
    y0, y1 = H + 2.24, H + 2.44
    arc(m, R + 0.16, R + 0.95, 168, 84, y0, y1, INK, n=18)
    bent(m, "BAKERY & DELI", 120, y0 + 0.062, 0.085, R + 0.16, GOLD, "serif", gap=0.012)
    for s, t in (("cookie", 131), ("cookie", 109)):
        sketch(m, s, t, y0 + 0.10, 0.12, R + 0.16)
    for t in (165, 145, 125, 105, 87):
        m.cyl((*at(t, R + 0.55), y1), (*at(t, R + 0.55), TOP), 0.012, INK, 5)


def counter(B):
    m = B.m
    n = 9
    fronts = "bbkkwwbbb"                                     # brown wood, black behind the racks, white
    step = (T0 - T1) / n
    for i, k in enumerate(fronts):
        a, b = T0 - step * i, T0 - step * (i + 1)
        surf = {"b": BROWN, "k": INK, "w": ("satin", "#eceae3")}[k]
        arc(m, R, R + DEEP - 0.05, a, b, H + 0.10, H + 0.91, surf, n=2, skip="TBOSE", grain=(0, 0, 1))
        for t in (a,):
            arc(m, R - 0.003, R, t + 0.05, t - 0.05, H + 0.10, H + 0.91, ("satin", "#2a1c17"), n=1, skip="OTBSE")
        q = [at(a, R - 0.03), at(b, R - 0.03), at(b, R + DEEP), at(a, R + DEEP)]
        B.block(q, H, H + 0.95)
    arc(m, R + 0.05, R + DEEP - 0.08, T0, T1, H, H + 0.10, ("rubber", "#1d1c1b"), n=18, skip="TB")
    arc(m, R + DEEP - 0.05, R + DEEP - 0.04, T0, T1, H + 0.10, H + 0.91, ("steel", "#b5b8ba"), n=18, skip="TBI")
    arc(m, R - 0.03, R + DEEP, T0, T1, H + 0.91, H + 0.95, ("solidstone", "#cfc8ba"), n=18)
    m.upright(at(T0, R + DEEP - 0.05), at(T0, R), H, H + 0.91, BROWN)
    z = H + 0.95
    g = lambda item, t, r=R + 0.34, zz=z, turn=0.0, tint=None: B.prop(item, *at(t, r), zz, t + 180 + turn, tint)
    g("brewer", 167.5)
    g("brewer", 155)
    g("till_touch", ORDER + 4.5, turn=180)
    g("case_pastry", 110.5)
    for t in (147.5, 136.5):
        g("snack_low", t, R - 0.035, H)
    g("snack_tall", 88.5, R - 0.035, H)
    g("snack_low", 81.0, R - 0.035, H)
    for i in range(6):                                       # cups and lids
        m.cyl((*at(148.5 - 1.6 * i, R + 0.30), z), (*at(148.5 - 1.6 * i, R + 0.30), z + 0.30 - 0.05 * (i % 3)), 0.043, ("satin", "#f1efe8" if i % 2 else "#2b2d2e"), 10, caps=True)
    # what the urns pour; the cups in the hall have its name
    p, q = at(161.8, R + 0.12), at(158.2, R + 0.12)
    m.upright(p, q, z, z + 0.17, ("satin", "#25335a"))
    word(m, p, q, z + 0.09, 0.034, "WE BREW", ("satin", "#f5ead2"), "sans")
    word(m, p, q, z + 0.035, 0.036, "STARBUKCS", ("satin", "#e0b070"), "sans")
    # the board over the pick-up
    t = sum(PICKUP) / 2
    a, d = math.radians(t - 90), at(t, R + 0.10)
    P = lambda x, y: (d[0] + math.cos(a) * x, d[1] + math.sin(a) * x, y)
    y = H + 1.80
    for o in (0.0,):
        m.face([P(-0.20, y + 0.20), P(0.20, y + 0.20), P(0.20, y + 0.54), P(-0.20, y + 0.54)], ("satin", "#8f3524"))
        m.face([P(0.20, y + 0.20), P(-0.20, y + 0.20), P(-0.20, y + 0.54), P(0.20, y + 0.54)], ("satin", "#8f3524"))
    for k, (s, w) in enumerate((("ORDERED", 0.036), ("AHEAD", 0.036), ("PICK UP", 0.048))):
        word(m, P(-0.17, 0)[:2], P(0.17, 0)[:2], y + 0.42 - 0.085 * k, w, s, ("satin", "#f1efe6"), "sans", off=0.003)
    m.cyl(P(0, y + 0.54), P(0, H + 2.50), 0.005, INK, 4)


def back(B):
    """Behind the counter: menu screens, brown cupboards, a kitchen door, steel shelves."""
    m = B.m
    # three screens hanging under the canopy's outer edge
    for i, t in enumerate((172, 162.6, 153.2)):
        o, a = at(t, R + 1.02), math.radians(t - 90)
        P = lambda x, y, f=0.0: (o[0] + math.cos(a) * x + math.sin(a) * f, o[1] + math.sin(a) * x - math.cos(a) * f, y)
        z = H + 1.62
        m.face([P(-0.46, z), P(0.46, z), P(0.46, z + 0.56), P(-0.46, z + 0.56)], INK)
        m.face([P(0.46, z), P(-0.46, z), P(-0.46, z + 0.56), P(0.46, z + 0.56)], INK)
        m.face([P(-0.45, z + 0.01, 0.004), P(0.45, z + 0.01, 0.004), P(0.45, z + 0.55, 0.004), P(-0.45, z + 0.55, 0.004)], ("lamp_soft", ("#7f9fb4", "#7f9fb4", "#4f9c9e")[i]))
        ink = ("satin", "#1b2a36" if i < 2 else "#10383a")
        A, E = P(-0.42, 0, 0.004)[:2], P(0.42, 0, 0.004)[:2]
        if i < 2:
            for c, (title, rows) in enumerate(((("COFFEE", ("Drip  2.95", "Latte  4.95", "Mocha  5.45", "Cold Brew  4.75")), ("TEA", ("Black  2.75", "Green  2.75", "Chai  4.50", "Iced  3.25"))),
                                               (("DELI", ("Turkey  8.95", "Veggie  7.95", "BLT  8.50", "Half Club  5.50")), ("BAKERY", ("Muffin  3.95", "Bagel  3.50", "Scone  3.75", "Cookie  2.95"))))[i]):
                s, e = P(-0.40 + 0.41 * c, 0, 0.004)[:2], P(-0.01 + 0.41 * c, 0, 0.004)[:2]
                word(m, s, e, z + 0.43, 0.045, title, ink, "sans", align="l")
                for k, row in enumerate(rows):
                    word(m, s, e, z + 0.33 - 0.08 * k, 0.027, row, ink, "sans", align="l")
        else:
            word(m, A, E, z + 0.34, 0.085, "NEW!", ink, "sans")
            word(m, A, E, z + 0.20, 0.050, "HALF A SANDWICH", ink, "sans")
            word(m, A, E, z + 0.10, 0.036, "for the price of a whole one", ink, "sans")
        for x in (-0.3, 0.3):
            m.cyl(P(x, z + 0.56, -0.02), P(x, H + 2.24, -0.02), 0.01, INK, 4)
    # worktop along the west wall
    m.box(U0, 20.90, H, U0 + 0.62, 23.50, H + 0.90, BROWN, skip="WB", top=("solidstone", "#d8d3c6"))
    B.block(rect(U0, 20.90, U0 + 0.62, 23.50), H, H + 0.95)
    for v, w, h, c in ((20.98, 0.35, 0.46, "#2a2c2e"), (21.40, 0.40, 0.34, "#c3c6c7"), (21.90, 0.36, 0.62, "#c9ccce"), (22.5, 0.70, 0.30, "#2f3133")):
        m.box(U0 + 0.08, v, H + 0.90, U0 + 0.52, v + w, H + 0.90 + h, ("steel" if c > "#9" else "satin", c), skip="B")
    # cupboards in the corner and beside the door
    for a, b in ((U0, -71.95), (-71.95, -71.05), (-71.05, -70.15)):
        m.box(a, V1 - 0.62, H, b, V1, H + 2.10, BROWN, skip="NBW" if a == U0 else "NB")
        m.box(b - 0.004, V1 - 0.624, H + 0.1, b + 0.004, V1 - 0.62, H + 2.10, ("satin", "#2a1c17"), skip="N")
    B.block(rect(U0, V1 - 0.62, -70.15, V1), H, H + 2.10)
    for u, w, z in ((-71.6, 0.22, 1.35), (-70.85, 0.16, 1.45), (-70.6, 0.16, 1.45)):
        m.upright((u, V1 - 0.626), (u + w, V1 - 0.626), H + z, H + z + 0.27, ("satin", "#ece9df"))
    door_shut(B, "market.kitchen", (-69.85, V1), (-68.95, V1), H, 2.14, "service", "stall.coffee", "Kitchen", surf=("laminate", "#e8e6de"), vision=(0.14, 0.9, 1.9))
    # yellow bread rack against the west wall
    y, v0 = ("powder", "#c08a1c"), 20.10
    for u in (U0 + 0.08, U0 + 0.52):
        for v in (v0 + 0.02, v0 + 0.62):
            m.box(u - 0.015, v - 0.015, H, u + 0.015, v + 0.015, H + 1.60, y, skip="B")
    for k in range(5):
        z = H + 0.20 + 0.32 * k
        m.box(U0 + 0.07, v0, z, U0 + 0.54, v0 + 0.64, z + 0.02, y)
        for i in range(3):
            m.box(U0 + 0.14, v0 + 0.06 + 0.19 * i, z + 0.02, U0 + 0.48, v0 + 0.21 + 0.19 * i, z + 0.12, ("satin", ("#b57a3c", "#c9924e", "#8a5228")[(i + k) % 3]), skip="B")
    B.block(rect(U0, v0, U0 + 0.55, v0 + 0.65), H, H + 1.62)
    # steel shelves on the wall at the right
    for z in (1.30, 1.72):
        m.box(-67.6, V1 - 0.34, H + z - 0.02, U1 - 0.05, V1, H + z, ("steel", "#c6c9ca"), skip="N")
        for i in range(6):
            u = -67.45 + 0.28 * i
            m.box(u, V1 - 0.28, H + z, u + 0.20, V1 - 0.06, H + z + (0.10, 0.16, 0.08)[i % 3], ("satin", ("#d9d6cc", "#b9bcbd", "#2f3133", "#c9a25c")[i % 4]), skip="B")
    m.box(U1 - 0.30, 23.0, H + 1.72, U1 - 0.02, 23.34, H + 2.02, ("satin", "#1b1d20"))      # small screen on an arm
    m.face([(U1 - 0.302, 23.32, H + 1.74), (U1 - 0.302, 23.02, H + 1.74), (U1 - 0.302, 23.02, H + 2.0), (U1 - 0.302, 23.32, H + 2.0)], ("satin", "#27507f"))


# ------------------------------------------------------------------------------------------------- the island
def island(B):
    m = B.m
    top, body = ("solidstone", "#e6e3da"), ("satin", "#c9c5ba")
    runs = [rect(-68.98, V0 + 0.30, -68.30, 16.30), rect(-71.00, 15.62, -68.98, 16.30)]
    for a, b, c, d in ((-68.98, V0 + 0.30, -68.30, 16.30), (-71.00, 15.62, -68.98, 16.30)):
        m.box(a + 0.04, b + 0.04 if a > -70 else b, H + 0.08, c - (0.04 if a > -70 else -0.04), d - 0.04, H + 0.95, body, skip="BT")
        m.box(a + 0.08, b + 0.08, H, c - 0.08, d - 0.08, H + 0.08, ("rubber", "#1d1c1b"), skip="BT")
    m.prism([(-68.98, V0 + 0.30), (-68.30, V0 + 0.30), (-68.30, 16.30), (-71.00, 16.30), (-71.00, 15.62), (-68.98, 15.62)], H + 0.95, H + 0.99, top, top=top)
    for r in runs:
        B.block(r, H, H + 1.0)
    z = H + 0.99
    B.prop("till_touch", -69.95, 15.95, z, 90)
    B.prop("self_check", -68.62, 15.65, z, 90)
    B.prop("self_check", -70.75, 15.98, z, 90)
    B.prop("till_touch", -68.62, 13.75, z, 0)
    m.box(-68.78, 14.75, z, -68.62, 14.90, z + 0.16, ("satin", "#b9bcbd"), skip="B")
    a = ((-68.36, 15.12), (-68.36, 15.36))                   # a small card beside the freezers
    m.box(-68.37, 15.12, z, -68.36, 15.36, z + 0.33, ("satin", "#e0b23a"), skip="B")
    word(m, *a, z + 0.25, 0.028, "EXAM WEEK", ("satin", "#2b2320"), "sans", off=0.004)
    word(m, *a, z + 0.20, 0.028, "SCOOPS", ("satin", "#2b2320"), "sans", off=0.004)
    m.upright((-68.355, 15.18), (-68.355, 15.30), z + 0.06, z + 0.17, ("satin", "#8f3524"))
    for item, v in (("freezer_quiz", 13.20), ("freezer_brain", 14.22), ("freezer_take", 15.24)):
        B.prop(item, -67.95, v, H, 0)
    B.prop("box_sign", -67.95, 15.92, H, 8)
    B.prop("rack_wheels", -68.75, 16.86, H, 90)
    m.box(-66.35, V0 + 0.02, H, -65.95, V0 + 0.30, H + 0.75, ("satin", "#2b2d2f"), skip="B")       # bin by the way in
    B.block(rect(-66.35, V0, -65.95, V0 + 0.30), H, H + 0.8)


def lights(B):
    m = B.m
    k = 0
    for i, u in enumerate((-72.2, -69.8, -67.4)):
        for j in range(5):
            v = 13.65 + 1.95 * j + (0.6 if i % 2 else 0.0)
            if math.hypot(u - C[0], v - C[1]) > R - 0.5 and v > C[1]:
                continue
            m.flat(rect(u - 0.075, v - 0.60, u + 0.075, v + 0.60), TOP - 0.006, "lamp_soft", up=False)
            m.flat(rect(u - 0.10, v - 0.63, u + 0.10, v + 0.63), TOP - 0.004, ("satin", "#f0eee8"), up=False)
            B.light("strip", (u, v - 0.55, TOP - 0.08), 3300, 3700, (u, v + 0.55, TOP - 0.08))
            k += 1
    for u, v in ((-71.0, 14.6), (-68.6, 18.2), (-70.9, 19.0), (-66.6, 15.8)):
        m.cyl((u, v, TOP - 0.006), (u, v, TOP), 0.115, ("satin", "#b5b3ac"), 14, caps=True)              # speakers
        m.cyl((u, v, TOP - 0.008), (u, v, TOP - 0.006), 0.095, ("satin", "#8f8d87"), 14, caps=True)
    for u, v in ((-68.0, 16.6), (-72.0, 17.6)):              # air slots
        m.flat(rect(u - 0.05, v - 0.9, u + 0.05, v + 0.9), TOP - 0.005, ("satin", "#4d4c49"), up=False)
    for t in (171, 160, 149):
        B.prop("lamp_amber", *at(t, R + 0.32), TOP, 0)
    for t in (100, 92, 84):
        B.prop("lamp_amber", *at(t, R + 0.32), TOP, 0)
    for u, v in ((-71.3, 23.3), (-69.4, 23.75), (-67.0, 23.75)):
        B.prop("lamp_shade", u, v, TOP, 0)
    for u, v in ((-72.9, 19.4), (-72.4, 21.6), (-70.6, 23.4), (-68.2, 24.0), (-66.4, 23.7)):
        downlight(B, u, v, TOP, 0.13, 1500, 3300, square=False)
