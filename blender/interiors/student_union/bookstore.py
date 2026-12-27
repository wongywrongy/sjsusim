"""The bookstore on the ground floor, rebuilt from a public tour video (looked at only, never copied) and the floor plan: a cream
front with raised letters and sliding doors, one long room under a tile ceiling, a dark soffit with ring lamps along the columns, slat
walls under a blue band, clothes on tables and racks, a stair down to the textbooks. The columns stand on the building's 32 ft
grid. Names, patterns and prints are our own; docs/INTERIORS.md says what is real, estimated or invented."""
import math

import numpy as np

from ..kit.mesh import rect
from ..kit.parts import Gap, along, downlight, flight, frame_bar, glazing, railing, wall
from . import facts as F
from .common import *
from .letters import word

G, LO, V0 = F.GROUND, F.LOWER, F.A_V0
W, E, N = 45.25, 63.26, 26.50                                # inner faces of the plan's room 22, before the pairs of concrete columns outside
BAY = (45.75, 53.35, 30.60)                                  # its bay in the north: the help desk
CEIL, SOFFIT, FRONT = 3.76, 3.36, V0 + 0.15                  # tile ceiling 3.40 m over the floor, dark soffit 3.00 m
S0, S1 = 53.95, 57.45                                        # the soffit
GLASS = (51.60, 59.90)                                       # glass in the front, on the plan
OPEN = (53.30, 55.50)                                        # the sliding doors, standing open
HEAD = 2.62
STAIR = (46.75, 53.75, 13.70, 15.50)                         # the opening: 26 risers of 172 mm, 7 m long
TEXT = (41.90, 53.85, 8.60, 20.60)                           # the room below: invented, the plan leaves it blank
C_BLUE, C_NIGHT, C_GOLD = "#2462c4", "#14284f", "#e3a72c"
CREAM_ = ("paint", "#ece2c4")
DARK_ = ("paint", "#3b3532")
SLAT = ("satin", "#d8bd8b")
CARPET = ("carpet", "#777a7d")
TILE = ("acoustic", "#e3dfd4")
NAVY_ = ("paint", "#26304c")


def build(B):
    B.zone("store", sees=["east", "corridor"])
    B.on("ground")
    shell(B)
    soffit(B)
    lights(B)
    stair(B)
    fit(B)


def front(B):
    """Seen from the corridor, so it belongs to its zone."""
    m = B.m
    cut = 63.40
    s = lambda u: u - 45.10
    wall(B, (45.10, V0), (cut, V0), G, 4.40, CREAM_, gaps=[Gap(s(GLASS[0]), s(GLASS[1]), G, G + HEAD)], base=BASE, back=CREAM_, t=0.15)
    mid = V0 + 0.07
    g = lambda u: u - GLASS[0]
    alu = ("alu", "#a9adaa")
    posts = (0.0, g(OPEN[0]), g(OPEN[1]), g(56.62), g(57.72), g(58.82), GLASS[1] - GLASS[0])
    glazing(B, (GLASS[0], mid), (GLASS[1], mid), G, G + HEAD, step=posts, transoms=(), frame=alu, w=0.06, d=0.12, gaps=[(g(OPEN[0]), g(OPEN[1]), G + 2.30)])
    P = lambda x, o=0.0: (OPEN[0] + x, mid + o)
    w = OPEN[1] - OPEN[0]
    frame_bar(m, P, -1.10, w + 1.12, G + 2.30, G + HEAD, -0.10, 0.10, alu)          # the box with the motor
    frame_bar(m, P, w / 2 - 0.16, w / 2 + 0.16, G + 2.33, G + 2.41, -0.15, -0.10, ("satin", "#141516"))
    for x0 in (-1.06, w + 0.02):                             # both leaves pushed back over the fixed panes
        x1 = x0 + 1.06
        for a, b, z0, z1 in ((x0, x0 + 0.07, 0.02, 2.30), (x1 - 0.07, x1, 0.02, 2.30), (x0 + 0.07, x1 - 0.07, 0.02, 0.17), (x0 + 0.07, x1 - 0.07, 0.86, 0.98), (x0 + 0.07, x1 - 0.07, 2.20, 2.30)):
            frame_bar(m, P, a, b, G + z0, G + z1, -0.115, -0.07, alu)
        m.upright(P(x0 + 0.07, -0.092), P(x1 - 0.07, -0.092), G + 0.98, G + 2.20, "glass")
        word(m, P(x0, -0.094), P(x1, -0.094), G + 1.04, 0.032, "STAND CLEAR", ("satin", "#f4f3ec"), "sans", off=0.0)
        m.cyl((*P((x0 + x1) / 2, -0.096), G + 1.42), (*P((x0 + x1) / 2, -0.094), G + 1.42), 0.10, ("satin", "#2f7a4c"), 18, caps=True)
        c = P((x0 + x1) / 2, -0.097)
        m.face([(c[0] - 0.055, c[1], G + 1.42), (c[0] + 0.055, c[1], G + 1.42), (c[0], c[1], G + 1.50)], ("satin", "#f4f3ec"))
        m.box(c[0] - 0.02, c[1], G + 1.35, c[0] + 0.02, c[1] + 0.001, G + 1.42, ("satin", "#f4f3ec"), skip="N")
    m.flat(rect(OPEN[0], V0, OPEN[1], FRONT), G + 0.002, "alu")
    m.flat(rect(GLASS[0], V0, OPEN[0], FRONT), G + 0.002, "alu")
    m.flat(rect(OPEN[1], V0, GLASS[1], FRONT), G + 0.002, "alu")
    B.walk("bookstore.front", rect(OPEN[0], V0 - 0.05, OPEN[1], FRONT + 0.05), G)
    B.door("bookstore.front", "open", (OPEN[0], V0), (OPEN[1], V0), G, 2.30, (0, 1), "bookstore", "east", name="Bookstork")
    # the name: raised dark blue letters with pale edges
    word(m, (GLASS[0], V0), (GLASS[1], V0), G + 2.97, 0.44, "THE BOOKSTORK", ("satin", "#153f86"), "serif", gap=0.045, off=0.02, depth=0.055, edge=("satin", "#e6eaf0"))
    stork(m, 50.75, V0 - 0.03, G + 2.86, 0.70)
    word(m, (57.76, mid - 0.002), (58.78, mid - 0.002), G + 0.98, 0.052, "THE BOOKSTORK", ("satin", "#e9edf0"), "serif", off=0.0)
    m.upright((57.85, mid - 0.004), (58.08, mid - 0.004), G + 1.42, G + 1.74, ("satin", "#f3f1ea"))
    for i in range(6):
        m.upright((57.88, mid - 0.006), (57.99 + 0.012 * (i % 3), mid - 0.006), G + 1.68 - 0.038 * i, G + 1.688 - 0.038 * i, ("satin", "#5a5f66"))
    B.prop("list_stand", 52.75, V0 - 0.42, G, 262)
    exit_sign(B, 54.4, V0 + 0.9, SOFFIT, 90)


def stork(m, u, v, z, k):
    """Our own badge: a stork reading, in a few flat shapes, facing the corridor."""
    P = lambda pts, c, o: m.face([(u + x * k, v - o, z + y * k) for x, y in pts], ("satin", c))
    disc = lambda x, y, r, c, o, n=18: P([(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)], c, o)
    disc(0, 0.5, 0.56, "#1c3a86", 0.000, 28)
    disc(0, 0.5, 0.52, "#f2efe4", 0.002, 28)
    P([(-0.30, 0.42), (-0.06, 0.28), (0.12, 0.40), (0.10, 0.56), (-0.10, 0.60)], "#1c3a86", 0.004)     # body and tail
    P([(0.02, 0.50), (0.10, 0.46), (0.13, 0.76), (0.07, 0.80)], "#1c3a86", 0.005)                       # neck
    disc(0.12, 0.80, 0.07, "#1c3a86", 0.006)
    P([(0.17, 0.82), (0.17, 0.76), (0.45, 0.70)], C_GOLD, 0.005)                                        # bill
    for x in (-0.05, 0.03):
        P([(x, 0.06), (x + 0.025, 0.06), (x + 0.025, 0.34), (x, 0.34)], C_GOLD, 0.0035)
    P([(0.20, 0.44), (0.34, 0.50), (0.34, 0.66), (0.20, 0.60)], "#c2453a", 0.006)                       # the book
    P([(0.34, 0.50), (0.47, 0.44), (0.47, 0.60), (0.34, 0.66)], "#d9604f", 0.006)


# ------------------------------------------------------------------------------------------------------------ walls
def slats(B, a, b, lo, hi):
    """Pale boards with dark grooves for the hooks."""
    m = B.m
    d, n, L = along(a, b)
    m.upright(a, b, lo, hi, SLAT, grain=(d[0], d[1], 0))
    o = lambda p: (p[0] - n[0] * 0.003, p[1] - n[1] * 0.003)
    z = lo + 0.15
    while z < hi - 0.05:
        m.upright(o(a), o(b), z, z + 0.014, ("satin", "#8d7448"), grain=(d[0], d[1], 0))
        z += 0.15


def band(B, a, b, lo, hi, base, ink, text=None, seed=0, out=0.10):
    """The blue board over a wall: circles of dashes, our own pattern. It stands out from the wall."""
    m = B.m
    d, n, L = along(a, b)
    q = lambda s, o=0.0: (a[0] + d[0] * s - n[0] * (out + o), a[1] + d[1] * s - n[1] * (out + o))
    m.upright(q(0), q(L), lo, hi, ("satin", base))
    m.face([(*a, lo), (*b, lo), (*q(L), lo), (*q(0), lo)], ("satin", base))
    m.upright(a, q(0), lo, hi, ("satin", base))
    m.upright(q(L), b, lo, hi, ("satin", base))
    h = hi - lo
    s, i = 0.42 * h, seed
    while s < L - 0.42 * h:
        r = h * (0.38, 0.30, 0.34)[i % 3]
        z = lo + h * (0.50, 0.36, 0.62)[i % 3]
        r = min(r, z - lo - 0.02, hi - z - 0.02)
        k = 18
        for j in range(k):
            t = 2 * math.pi * j / k
            c, e = math.cos(t), math.sin(t)
            r0, r1, w = r * 0.70, r, r * 0.050
            m.face([(*q(s + x, 0.003), z + y) for x, y in ((c * r0 + e * w, e * r0 - c * w), (c * r1 + e * w, e * r1 - c * w), (c * r1 - e * w, e * r1 + c * w), (c * r0 - e * w, e * r0 + c * w))], ("satin", ink))
            t2 = t + 2 * math.pi / k
            if i % 2:
                m.face([(*q(s + math.cos(x) * y, 0.003), z + math.sin(x) * y) for x, y in ((t, r * 0.56), (t, r * 0.61), (t2, r * 0.61), (t2, r * 0.56))][::-1], ("satin", ink))
        s += h * (0.98, 0.86, 0.92)[i % 3]
        i += 1
    if text:
        word(m, q(0), q(L), (lo + hi) / 2 - 0.15, 0.30, text, ("satin", "#f1efe6"), "serif", gap=0.02, off=0.022, depth=0.0)


def spots(B, a, b, z, every=1.25):
    """A rail with small spots before a band."""
    m = B.m
    d, n, L = along(a, b)
    q = lambda s, o: (a[0] + d[0] * s - n[0] * o, a[1] + d[1] * s - n[1] * o)
    m.bar((*q(0.1, 0.62), z), (*q(L - 0.1, 0.62), z), 0.035, 0.03, ("satin", "#eceae2"))
    k = max(1, round(L / every))
    for i in range(k):
        s = L * (i + 0.5) / k
        m.cyl((*q(s, 0.60), z - 0.05), (*q(s, 0.50), z - 0.15), 0.035, ("satin", "#eceae2"), 7, r2=0.042)
        m.cyl((*q(s, 0.499), z - 0.151), (*q(s, 0.498), z - 0.152), 0.036, "lamp_soft", 7, caps=True)


def column_(B, u, v, lo, hi, w=0.52):
    B.m.box(u - w / 2, v - w / 2, lo, u + w / 2, v + w / 2, hi, DARK_, skip="TB")
    B.block(rect(u - w / 2, v - w / 2, u + w / 2, v + w / 2), lo - 0.2, hi)


def planks(m, ring, h, w=0.19):
    """Pale wood-look boards along v, each a little different."""
    rng = np.random.default_rng(4)
    u, end = min(p[0] for p in ring), max(p[0] for p in ring)
    n = round((end - u) / w)
    for i in range(n):
        a, b = u + (end - u) * i / n, u + (end - u) * (i + 1) / n
        for lo, hi in spans(ring, (a + b) / 2):
            m.flat(rect(a, lo, b, hi), h, ("satin", ["#b48f63", "#ad885c", "#ba966b", "#a78156", "#b18c62"][int(rng.integers(5))]))


def spans(ring, u):
    """Where the line at u runs inside an outline of right angles."""
    vs = sorted(p[1] for p, q in zip(ring, ring[1:] + ring[:1]) if abs(p[1] - q[1]) < 1e-6 and min(p[0], q[0]) < u < max(p[0], q[0]))
    return list(zip(vs[::2], vs[1::2]))


def shell(B):
    m = B.m
    ring = [(W, FRONT), (E, FRONT), (E, N), (BAY[1], N), (BAY[1], BAY[2]), (BAY[0], BAY[2]), (BAY[0], N), (W, N)]
    u0, u1, v0, v1 = STAIR
    hole = rect(u0, v0, u1, v1)
    # wood by the doors and along the middle, carpet beyond
    wood = [(W, FRONT), (E, FRONT), (E, -3.4), (58.6, -3.4), (58.6, 12.0), (53.2, 12.0), (53.2, -5.6), (W, -5.6)]
    planks(m, wood, G)
    m.flat([(W, -5.6), (53.2, -5.6), (53.2, 12.0), (58.6, 12.0), (58.6, -3.4), (E, -3.4), (E, N), (BAY[1], N), (BAY[1], BAY[2]), (BAY[0], BAY[2]), (BAY[0], N), (W, N)], G, CARPET, holes=[hole])
    B.walk("bookstore", ring, G, holes=[hole], feel="carpet")
    B.room("bookstore", "shop", ring, G, CEIL, "The Bookstork", level="ground")
    # ceiling
    m.flat(rect(W, FRONT, S0, N), CEIL, TILE, up=False)
    m.flat(rect(BAY[0], N, BAY[1], BAY[2]), SOFFIT, TILE, up=False)      # lower: the outside model's roof lies right over it
    m.flat(rect(S1, FRONT, E, N), CEIL, TILE, up=False)
    top = CEIL
    # west wall: two long displays between the columns of the grid
    for a, b, kind in ((FRONT, -12.2, "dark"), (-12.2, -11.0, "pier"), (-11.0, -2.5, "tech"), (-2.5, -1.2, "pier"), (-1.2, 7.3, "blue"), (7.3, 8.5, "pier"), (8.5, 10.0, "grey"), (10.0, 22.6, "blue"), (22.6, N, "grey")):
        side_wall(B, (W, a), (W, b), kind, top, seed=int(a))
    # north wall and its bay
    side_wall(B, (W, N), (BAY[0], N), "grey", top)
    side_wall(B, (BAY[0], N), (BAY[0], BAY[2]), "grey", SOFFIT)
    side_wall(B, (BAY[0], BAY[2]), (BAY[1], BAY[2]), "grey", SOFFIT)
    side_wall(B, (BAY[1], BAY[2]), (BAY[1], N), "grey", SOFFIT)
    band(B, (BAY[0], N), (BAY[1], N), G + 2.45, G + 3.05, C_NIGHT, "#23427c", "HELP DESK", out=0.0)
    m.upright((BAY[0], N), (BAY[1], N), G + 3.05, top, DARK_)
    m.upright((BAY[1], N + 0.02), (BAY[0], N + 0.02), G + 2.45, SOFFIT, ("satin", C_NIGHT))
    side_wall(B, (BAY[1], N), (E, N), "blue", top, seed=2)
    # east wall, north to south: goods, the snacks under frosted windows, the wall behind the tills
    for a, b, kind in ((N, 18.4, "blue"), (18.4, 17.0, "pier"), (17.0, 8.6, "blue"), (8.6, 7.2, "pier"), (7.2, -1.2, "blue"), (-1.2, -2.5, "pier"), (-2.5, -11.0, "snacks"), (-11.0, -12.9, "grey"), (-12.9, FRONT, "cream")):
        side_wall(B, (E, a), (E, b), kind, top, seed=int(a))
    # inner side of the front: cream already, a dark board over the glass
    m.upright((GLASS[1], FRONT + 0.02), (GLASS[0], FRONT + 0.02), G + HEAD, SOFFIT, DARK_)


def side_wall(B, a, b, kind, top, seed=0):
    m = B.m
    d, n, L = along(a, b)
    lo, bl, bh = G, G + 2.28, G + 3.02
    if kind in ("grey", "cream", "dark", "snacks"):
        wall(B, a, b, lo, top, {"grey": ("paint", "#9b978d"), "cream": CREAM_, "dark": ("paint", "#4a4641"), "snacks": ("paint", "#dcd8cc")}[kind], base=BASE)
    if kind == "pier":
        o = 0.12
        q = [(a[0] - n[0] * o, a[1] - n[1] * o), (b[0] - n[0] * o, b[1] - n[1] * o)]
        slats(B, *q, lo, top)
        m.upright(a, q[0], lo, top, SLAT)
        m.upright(q[1], b, lo, top, SLAT)
        B.stop(*q, lo - 0.1, top)
        p = lambda s, oo=0.0: (q[0][0] + d[0] * s - n[0] * oo, q[0][1] + d[1] * s - n[1] * oo)
        c = L / 2
        m.upright(p(c - 0.33, 0.02), p(c + 0.33, 0.02), G + 2.05, G + 3.0, ("fabric", "#23479f"))
        for k, col in ((0.17, "#f1efe6"), (0.13, "#23479f"), (0.09, C_GOLD)):
            m.face([(*p(c + k * math.cos(2 * math.pi * i / 16), 0.022 + (0.17 - k) * 0.03), G + 2.55 + k * math.sin(2 * math.pi * i / 16)) for i in range(16)], ("satin", col))
    if kind in ("blue", "tech"):
        slats(B, a, b, lo, bl)
        m.upright(a, b, bh, top, ("paint", "#e4decd"))
        B.stop(a, b, lo - 0.1, top)
        if kind == "tech":
            band(B, a, b, bl, bh, C_NIGHT, "#1d3a74", None, seed)
        else:
            band(B, a, b, bl, bh, C_BLUE, "#7fb0ea", None, seed)
            spots(B, a, b, bh + 0.16)
    if kind == "snacks":
        P = lambda s, o=0.0: (a[0] + d[0] * s - n[0] * o, a[1] + d[1] * s - n[1] * o)
        band(B, a, b, bl, bh, C_NIGHT, "#1f3c78", "SNACKS AND STUFF", 1)
        for i in range(3):                                   # daylight through frosted panes, high on the wall
            s = 0.55 + 2.65 * i
            m.upright(P(s, 0.012), P(s + 2.3, 0.012), G + 1.55, G + 2.22, "skywell")
            for x, w, z0, z1 in ((s - 0.05, 0.05, 1.5, 2.27), (s + 1.13, 0.04, 1.55, 2.22), (s + 2.3, 0.05, 1.5, 2.27)):
                frame_bar(m, P_neg(P), x, x + w, G + z0, G + z1, -0.05, 0.0, ("alu", "#8f9496"))
            B.window((*P(s + 1.15, 0.02), G + 1.88), (-n[0], -n[1], 0), 2.3, 0.67, 0.4)


def P_neg(P):
    """frame_bar counts depth to the back, P here counts to the front."""
    return lambda s, o=0.0: P(s, -o)


# ------------------------------------------------------------------------------------------------- soffit and lights
COLS = [-1.84, 7.91, 17.67]                                  # the video shows none on the line nearest the doors


def soffit(B):
    m = B.m
    m.flat(rect(S0, FRONT, S1, N), SOFFIT, DARK_, up=False)
    m.upright((S0, N), (S0, FRONT), SOFFIT, CEIL, DARK_)
    m.upright((S1, FRONT), (S1, N), SOFFIT, CEIL, DARK_)
    # and across the front, over the doors and the tills
    m.box(W, FRONT, SOFFIT, S0, FRONT + 1.9, CEIL, DARK_, skip="TSEW")
    m.box(S1, FRONT, SOFFIT, E, FRONT + 1.9, CEIL, DARK_, skip="TSEW")
    for v in COLS:
        column_(B, U4, v, G, SOFFIT)
    column_(B, U4, N - 0.05, G, SOFFIT)
    # the braced bay: two slanted struts between the columns of one row, an upside-down V with a flat top
    v = COLS[1]
    for foot, head in ((53.9, 51.2), (46.2, 48.7)):
        m.bar((foot, v, G), (head, v, CEIL), 0.36, 0.30, DARK_, up=(0, 1, 0), caps=False)
        for k in range(4):
            u = foot + (head - foot) * (k + 0.5) / 5
            B.block(rect(u - 0.36, v - 0.20, u + 0.36, v + 0.20), G + 3.4 * k / 5 - 0.1, G + 3.4 * (k + 1) / 5)
    n = 12
    for i in range(n):
        B.prop("ring_lamp", 56.05, -13.55 + 3.25 * i, SOFFIT, 0)
    for u in (47.4, 50.3, 58.9, 61.4):
        downlight(B, u, FRONT + 0.95, SOFFIT, 0.13, 900, 3300, square=False)
    exit_sign(B, 54.6, 5.4, SOFFIT, 90)
    exit_sign(B, 54.6, 19.8, SOFFIT, 90)


U4 = F.U[5]                                                  # 54.44


def lights(B):
    """Square troffers on one grid, flush with the tiles: one real lamp for every two."""
    m = B.m
    s = 0.30
    n = 0
    for u in (46.7, 48.95, 51.2, 53.2, 58.5, 60.6, 62.6):
        for k in range(18):
            v = -13.6 + 2.42 * k
            if v > N - 0.5:
                continue
            m.flat(rect(u - s, v - s, u + s, v + s), CEIL - 0.006, "lamp_soft", up=False)
            m.flat(rect(u - s - 0.03, v - s - 0.03, u + s + 0.03, v + s + 0.03), CEIL - 0.003, ("satin", "#c9c3b4"), up=False)
            n += 1
            if n % 2:
                q = u - 1.1 if u == 53.2 else u + 0.9 if u == 58.5 else u     # the light of the panels beside the soffit comes from further off: no blotches on its side
                B.light("panel", (q, v, CEIL - 0.08), 4300, 3500)
    for i in range(3):
        u = 47.2 + 2.3 * i
        m.flat(rect(u - s, 28.4, u + s, 29.0), SOFFIT - 0.006, "lamp_soft", up=False)
        B.light("panel", (u, 28.7, SOFFIT - 0.08), 2600, 3500)
    for u, v in ((47.8, 5.6), (52.1, -8.9), (59.6, 3.2), (61.6, 14.0), (49.9, 19.7), (60.6, 23.6), (49.9, 1.0)):      # air grilles
        m.flat(rect(u - s, v - s, u + s, v + s), CEIL - 0.004, ("satin", "#7d786c"), up=False)


# ------------------------------------------------------------------------------------------------------------ stair
def stair(B):
    m = B.m
    u0, u1, v0, v1 = STAIR
    under = 0.0                                              # underside of the floor
    n = 26
    r = (G - LO) / n
    c = (v0 + v1) / 2
    flight(B, "bookstore.stair", (u0, c), (1, 0), v1 - v0 - 0.06, LO, n, r, 0.28, step=("terrazzo_step", "#cfc8b4"), side=NAVY_, under=LO)
    # sides of the opening, from the room above down to its ceiling, then the two walls that go on down
    for a, b in (((u1, v1), (u0, v1)), ((u0, v0), (u1, v0)), ((u0, v1), (u0, v0)), ((u1, v0), (u1, v1))):
        m.upright(b, a, under, G, NAVY_)
    m.upright((u1, v1), (u1, v0), LO, G - 0.02, NAVY_)
    m.upright((u1 + 0.001, v0), (u1 + 0.001, v1), under, G, NAVY_)
    # rails: glass round three sides on the floor, two handrails down the flight
    o = 0.07
    railing(B, [(u1, v0 - o, G), (u0 - o, v0 - o, G), (u0 - o, v1 + o, G), (u1, v1 + o, G)], top=1.07, step=1.2, lo=G - 0.3)
    top = lambda s: LO + r + s * r / 0.28
    for v in (v0 + 0.10, v1 - 0.10):
        for z, rr in ((0.92, 0.021), (0.68, 0.016)):
            m.tube([(u0 - 0.30, v, LO + r + z), (u0, v, top(0) + z), (u1 - 0.28, v, top(6.72) + z), (u1 + 0.02, v, top(6.72) + z)], rr, "steel", 7, caps=True)
        for k in range(6):
            s = 0.2 + 1.25 * k
            m.cyl((u0 + s, v, top(s) - 0.02), (u0 + s, v, top(s) + 0.92), 0.016, "steel", 6)
    # the walls along the flight
    for v, a, b in ((v0, u1, u0), (v1, u0, u1)):
        wall(B, (a, v), (b, v), LO, under, NAVY_)            # seen from the stair
    for v, a, b in ((v0 - 0.12, u0, u1), (v1 + 0.12, u1, u0)):
        wall(B, (a, v), (b, v), LO, under, ("paint", "#d9d4c6"), base=BASE)
    for x, a, b in ((u0, v0 - 0.12, v0), (u0, v1, v1 + 0.12)):
        m.upright((x, b), (x, a), LO, under, NAVY_)
    B.room("bookstore.stair", "stair", rect(*(u0, v0, u1, v1)), LO, CEIL, "Stair to the textbooks", level="ground")
    # hanging sign beside it, read from both sides
    a, b, z0, z1 = 51.4, 54.5, G + 2.38, G + 2.92
    v = v1 + 0.42
    m.box(a, v - 0.02, z0, b, v + 0.02, z1, ("satin", "#1f3a78"))
    for x in (a + 0.3, b - 0.3):
        m.cyl((x, v, z1), (x, v, CEIL), 0.004, ("satin", "#c9c5ba"), 4)
    for p, q, back in (((b, v + 0.02), (a, v + 0.02), False), ((a, v - 0.02), (b, v - 0.02), True)):
        d, nn, L = along(p, q)
        P = lambda s, zz, oo=0.002: (p[0] + d[0] * s - nn[0] * oo, p[1] + d[1] * s - nn[1] * oo, zz)
        t0, t1 = (0.0, L - 0.55) if not back else (0.55, L)
        word(m, P(t0, 0)[:2], P(t1, 0)[:2], z0 + 0.15, 0.25, "TEXTBOOKS", ("satin", "#f1efe6"), "serif", gap=0.01, off=0.002)
        x = L - 0.42 if not back else 0.42                   # the arrow points down the stair
        k = 1 if not back else -1
        for pts in (((-0.13, 0.42), (-0.08, 0.46), (0.10, 0.22), (0.05, 0.18)), ((0.12, 0.13), (0.12, 0.36), (0.06, 0.36), (0.06, 0.13)), ((-0.10, 0.13), (0.12, 0.13), (0.12, 0.19), (-0.10, 0.19))):
            q4 = [P(x + k * xx, z0 + zz) for xx, zz in pts]
            face_to(m, q4, (-nn[0], -nn[1], 0), ("satin", C_GOLD))
    textbooks(B, under)


def face_to(m, pts, n, surf):
    from ..kit.mesh import dot, normal
    m.face(pts if dot(normal(pts), n) > 0 else pts[::-1], surf)


def textbooks(B, top):
    """The level below, as small as it can be: shelves of textbooks round the foot of the stair."""
    B.on("lower")
    m = B.m
    a0, a1, b0, b1 = TEXT
    u0, u1, v0, v1 = STAIR
    s0, s1 = v0 - 0.12, v1 + 0.12
    ring = [(a0, b0), (a1, b0), (a1, s0), (u0, s0), (u0, s1), (a1, s1), (a1, b1), (a0, b1)]
    m.flat(ring, LO, CARPET)
    B.walk("bookstore.text", [(a0, b0), (a1, b0), (a1, s0), (u0 + 0.14, s0), (u0 + 0.14, s1), (a1, s1), (a1, b1), (a0, b1)], LO, feel="carpet")
    m.flat(ring, top, TILE, up=False)
    for a, b in (((a0, b0), (a0, b1)), ((a0, b1), (a1, b1)), ((a1, b1), (a1, s1)), ((a1, s0), (a1, b0)), ((a1, b0), (a0, b0))):
        wall(B, a, b, LO, top, ("paint", "#dcd6c6"), base=BASE)
    B.room("bookstore.text", "shop", ring, LO, top, "Textbooks", level="lower")
    for i in range(11):
        B.prop("case_books", a0 + 0.02, b0 + 0.95 + 1.01 * i, LO, 0)
    for i in range(10):
        B.prop("case_books", a0 + 1.4 + 1.01 * i, b1 - 0.02, LO, 270)
        B.prop("case_books", a0 + 1.4 + 1.01 * i, b0 + 0.02, LO, 90)
    for u in (47.4, 50.6):
        for v in (11.1, 18.1):
            B.prop("shelf_low", u - 0.17, v, LO, 180)
            B.prop("shelf_low", u + 0.17, v, LO, 0)
            B.prop("shelf_low", u - 0.17, v + 0.92, LO, 180)
            B.prop("shelf_low", u + 0.17, v + 0.92, LO, 0)
    band(B, (a0, 11.4), (a0, 17.8), LO + 2.35, LO + 2.95, C_NIGHT, "#23427c", "TEXTBOOKS", 0, out=0.34)
    s = 0.30
    for u, v in [(43.6, b0 + 1.6 + 2.2 * i) for i in range(5)] + [(u, v) for u in (46.4, 48.9, 51.6) for v in (10.9, 18.6)]:
        m.flat(rect(u - s, v - s, u + s, v + s), top - 0.006, "lamp_soft", up=False)
        B.light("panel", (u, v, top - 0.08), 3600, 3500)
    exit_sign(B, 45.4, 14.6, top, 0)
    B.on("ground")


# -------------------------------------------------------------------------------------------------------- the goods
def fit(B):
    m, p = B.m, B.prop
    ROYAL, BLACK, GREY, SKY, NIGHT, WHITE_, COAL, GOLD = range(8)
    # at the doors
    p("gate_shop", OPEN[0] - 0.18, FRONT + 0.75, G, 90)
    p("gate_shop", OPEN[1] + 0.18, FRONT + 0.75, G, 90)
    p("table_dark", 55.7, -11.9, G, 270)
    p("planter", 57.1, -11.2, G, 0)
    p("gondola_wood", 58.5, -12.0, G, 90)
    p("gondola_wood", 58.9, -9.6, G, 0)
    p("poster_stand", 57.5, -9.4, G, 270)
    # tills before a cream wall of their own
    u0, u1, v = 58.3, E, -13.05
    for i in range(3):
        p("till_dark", 59.35 + 1.5 * i, -14.55, G, 270)
    wall(B, (u0, v), (u1, v), G, CEIL, CREAM_, base=BASE, back=CREAM_, t=0.12)
    m.box(u0 - 0.02, v, G, u0, v + 0.12, CEIL, CREAM_, skip="TBE")
    B.stop((u0, v), (u0, v + 0.12), G, CEIL)
    stork(m, 60.6, v - 0.03, G + 1.75, 0.78)
    word(m, (59.4, v), (61.8, v), G + 1.42, 0.17, "The Bookstork", ("satin", "#1c3a86"), "serif", off=0.02, depth=0.0)
    band(B, (u0, v), (u1, v), G + 2.72, SOFFIT, C_NIGHT, "#1f3c78", None, 2, out=0.06)
    # tech in the south-west
    p("table_tech", 52.0, -11.0, G, 90)
    p("table_tech", 49.4, -9.0, G, 90)
    p("table_tech", 49.0, -12.4, G, 90)
    for v_ in (-9.7, -8.4, -7.1, -5.8, -4.5, -3.2):
        p("wall_gifts", W + 0.02, v_, G, 0)
    m.box(48.0, -6.32, G + 2.42, 50.2, -6.28, G + 2.94, ("satin", "#1f6fd0"))
    for a, b in (((48.0, -6.321), (50.2, -6.321)), ((50.2, -6.279), (48.0, -6.279))):
        word(m, a, b, G + 2.56, 0.24, "GADGETS", ("satin", "#f4f3ec"), "serif", gap=0.015)
    for x in (48.3, 49.9):
        m.cyl((x, -6.3, G + 2.94), (x, -6.3, CEIL), 0.004, ("satin", "#c9c5ba"), 4)
    p("screen_70", W + 0.10, -14.0, G + 1.75, 0)
    p("shelf_goods", 47.0, -15.9, G, 90)
    p("shelf_goods", 49.4, -15.9, G, 90)
    p("bin_grey", 51.2, FRONT + 0.3, G, 90)
    # snacks in the east
    for i in range(6):
        p("drink_cooler", E - 0.36, -10.3 + 0.70 * i, G, 180)
    for i in range(3):
        p("wall_gifts", E - 0.02, -5.7 + 1.22 * i, G, 180)
    for u, v_ in ((61.2, -9.2), (61.2, -6.9), (61.2, -4.6), (59.0, -6.6)):
        p("gondola_wood", u, v_, G, 0)
    # west side: caps, shirts and gifts on the slats, tables and racks before them
    for i, k in enumerate(("wall_shirts", "wall_shirts", "wall_caps", "wall_caps", "wall_shirts", "wall_gifts")):
        p(k, W + 0.01, -0.5 + 1.32 * i, G, 0, (ROYAL, WHITE_, None, None, GOLD, None)[i])
    for i, k in enumerate(("wall_caps", "wall_caps", "wall_shirts", "wall_gifts", "wall_gifts", "wall_shirts", "wall_shirts", "wall_gifts", "wall_gifts")):
        p(k, W + 0.01, 10.8 + 1.35 * i, G, 0, (None, None, NIGHT, None, None, ROYAL, GREY, None, None)[i])
    p("mannequin", 52.7, -4.4, G, 260)
    p("mannequin", 57.7, 1.5, G, 230)
    p("mannequin", 53.4, 22.2, G, 20)
    p("table_fold", 50.9, -3.6, G, 270, ROYAL)
    p("table_fold", 50.7, 0.6, G, 0, GREY)
    p("table_fold", 56.1, -5.4, G, 270, NIGHT)
    p("table_fold", 56.2, 3.4, G, 90, WHITE_)
    p("table_fold", 56.2, 10.6, G, 270, ROYAL)
    p("table_fold", 56.4, 20.2, G, 90, SKY)
    p("rack_four", 48.2, -3.4, G, 0, WHITE_)
    p("rack_four", 48.4, 1.4, G, 0, ROYAL)
    p("rack_four", 48.4, 4.4, G, 45, BLACK)
    p("rack_four", 51.4, 4.6, G, 0, GOLD)
    p("rack_bar", 49.2, 10.4, G, 90, GREY)
    p("rack_bar", 51.9, 10.4, G, 90, BLACK)
    p("rack_bar", 48.4, 18.4, G, 90, ROYAL)
    p("rack_bar", 51.2, 18.4, G, 90, SKY)
    p("rack_bar", 48.4, 20.8, G, 90, COAL)
    p("rack_four", 51.2, 20.9, G, 0, NIGHT)
    p("rack_cap", 48.4, 23.4, G, 90, BLACK)
    p("rack_cap", 51.4, 23.4, G, 90, ROYAL)
    p("rack_four", 57.5, 6.9, G, 0, NIGHT)
    p("rack_four", 57.3, 14.6, G, 0, WHITE_)
    p("table_fold", 56.0, 16.6, G, 270, COAL)
    p("rack_four", 55.7, 23.6, G, 0, ROYAL)
    p("rack_cap", 58.0, 17.6, G, 0, NIGHT)
    p("rack_cap", 51.4, 7.0, G, 90, SKY)
    p("rack_bar", 48.6, -0.9, G, 90, NIGHT)
    # east side
    order = ("wall_shirts", "wall_gifts", "wall_shirts", "wall_caps", "wall_shirts", "wall_gifts")
    for i in range(6):
        p(order[i], E - 0.01, -0.5 + 1.32 * i, G, 180, (BLACK, None, NIGHT, None, WHITE_, None)[i])
        p(order[(i + 2) % 6], E - 0.01, 9.3 + 1.32 * i, G, 180, (GREY, None, SKY, None, ROYAL, None)[i] if order[(i + 2) % 6] == "wall_shirts" else None)
        p("case_books", E - 0.02, 19.0 + 1.02 * i, G, 180)
    for i in range(5):
        p("case_books", 56.6 + 1.02 * i, N - 0.02, G, 270)
    for v_, a, b in ((0.8, BLACK, ROYAL), (4.6, NIGHT, GREY), (8.6, ROYAL, COAL), (12.6, COAL, BLACK), (16.6, GREY, ROYAL)):
        p("rack_cap", 60.6, v_, G, 90, a)
        p("rack_bar", 60.6, v_ + 2.0, G, 90, b)
    for v_ in (21.4, 24.4):
        for s in (-0.17, 0.17):
            for k in (0, 1):
                p("shelf_low", 59.6 + 0.92 * k, v_ + s, G, 90 if s > 0 else 270)
    # the help desk in the bay
    for i in range(3):
        p("counter_plain", 47.9 + 1.5 * i, 27.5, G, 270, 1)
    p("poster_stand", 52.7, 26.9, G, 270)
    p("bin_grey", 53.4, N - 0.3, G, 270)

