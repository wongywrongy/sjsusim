"""Lower level beyond the atrium: the bowling lanes with the billiards room, and the coffee shop with its lounge. Outlines and
doors are on the floor plan. No public photo shows these rooms: twelve lanes is the number that fits the room and its 32 ft
column grid (three pairs per bay), the look follows the rest of the building, the lettering is invented."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, along, door_open, door_shut, downlight, frame_bar, strip_light, wall
from ..kit import signs
from . import facts as F
from .atrium import CEIL_L, E_L, S_L, W_L
from .common import *

LO = F.LOWER
W0, E0, S0, N0 = 2.35, 26.95, -31.90, 0.20                  # the lanes' room; N0 is the wall over the pins
S1, N1, E1 = -29.20, -20.95, 60.90                          # billiards: the strip south of the atrium
PITCH = F.BAY / 3
PAIRS = [2.42 + PITCH * k for k in range(7)]                # sides of the six pairs of lanes
FOUL, APPROACH = -17.80, -22.37
AISLE = PAIRS[-1] + 0.10
DROPPED = F.FOOT                                            # dark ceiling over the lanes
MAPLE = ("oak", "#ffe3bd")
GUTTER = ("satin", "#3a3f43")
CARPET = ("carpet", "#4a5661")
DEEP = ("satin", "#16232c")
GOLD = ("satin", "#c9a227")
SOFFIT = -29.95
COFFEE = (43.95, -20.65, 60.40, -0.20)


def build(B):
    bowling(B)
    coffee(B)


def bowling(B):
    B.zone("bowling", sees=["atrium", "coffee"])
    h = B.on("lower")
    m = B.m
    lanes(B)
    top = CEIL_L
    ring = [(W0, S0), (26.70, S0), (26.70, S1), (E1, S1), (E1, N1), (E0, N1), (E0, N0), (W0, N0)]
    # floors
    B.walk("bowling", ring, h, feel="wood")
    for s0, s1, d in ((W_L + 0.9 + 0.3, W_L + 3.4 - 0.3, "s"), (0, 0, "w")):
        if d == "s":
            B.walk("bowling.door.s", rect(s0, N1 - 0.05, s1, S_L + 0.05), h)
            m.flat(rect(s0, N1, s1, S_L), h, T_GREY)
            B.room("bowling.way.s", "corridor", rect(s0, N1, s1, S_L), h, h + 2.14, level="lower")
        else:
            v = 5.90 - 11.5
            B.walk("bowling.door.w", rect(E0 - 0.05, v - 0.95, W_L + 0.05, v + 0.95), h)
            m.flat(rect(E0, v - 0.95, W_L, v + 0.95), h, T_GREY)
            B.room("bowling.way.w", "corridor", rect(E0, v - 0.95, W_L, v + 0.95), h, h + 2.14, level="lower")
    m.flat(rect(W0, APPROACH, PAIRS[-1], FOUL), h, MAPLE, grain=(0, 1, 0))
    m.flat(rect(PAIRS[-1], APPROACH, E0, N0), h, CARPET)
    m.flat(rect(W0, S0, 26.70, APPROACH), h, CARPET)
    m.flat(rect(26.70, S1, E0, APPROACH), h, CARPET)
    m.flat(rect(E0, S1, E1, N1), h, CARPET)
    m.flat(rect(W0, APPROACH - 0.12, PAIRS[-1], APPROACH), h + 0.002, GOLD)
    # ceilings: concrete ribs over the people, a dark lowered one over the lanes
    ribs(B, W0, S0, E1, APPROACH, top, 0.55, 1.22, "v")
    ribs(B, E0, APPROACH, E1, N1, top, 0.55, 1.22, "v")
    m.flat(rect(W0, APPROACH, E0, N0), DROPPED, ("satin", "#1b252c"), up=False)
    m.upright((W0, APPROACH), (E0, APPROACH), DROPPED, top, DEEP)
    m.upright((E0, APPROACH), (E0, N1), DROPPED, top, DEEP)              # its short edge towards the billiards
    m.picture("bowling", (9.6, APPROACH - 0.004), (15.6, APPROACH - 0.004), DROPPED + 0.22, DROPPED + 0.92)
    # lowered along the south wall and under the open court
    m.box(W0, S0, F.FOOT, 26.70, SOFFIT, top, WHITE, skip="SWET")
    m.box(35.70, S1, F.FOOT, 44.05, N1, top, WHITE, skip="SNT")
    # walls: west, over the pins, east side of the aisle, billiards, south
    wall(B, (W0, S0), (W0, N0), h, top, WHITE, base=BASE)
    m.upright((W0 + 0.01, APPROACH - 4.6), (W0 + 0.01, FOUL), h + 0.12, h + 2.62, TEAL)
    m.upright((W0 + 0.012, FOUL), (W0 + 0.012, N0), h, DROPPED, DEEP)
    wall(B, (PAIRS[-1], N0), (E0, N0), h, DROPPED, WHITE, gaps=[Gap(2.9, 3.92, h, h + 2.14)], base=BASE)
    door_shut(B, "bowling.staff", (PAIRS[-1] + 2.9, N0), (PAIRS[-1] + 3.92, N0), h, 2.14, "pins", "bowling", "Staff")
    v = 5.90 - 11.5
    wall(B, (E0, N0), (E0, N1), h, top, WHITE, gaps=[Gap(N0 - v - 0.95, N0 - v + 0.95, h, h + 2.14)], base=BASE, reveal=False)
    m.upright((E0 - 0.01, v - 1.5), (E0 - 0.01, v - 7.3), h + 0.12, h + 2.62, TEAL)
    m.upright((E0 - 0.011, v - 3.4), (E0 - 0.011, v - 4.1), h + 0.12, h + 2.62, YELLOW)
    door0, door1 = W_L + 0.9 + 0.3, W_L + 3.4 - 0.3
    bay_wall(B, (E1, N1), (door1 + 0.3, N1), h, top, [
        (0, 5.8, "white"), (5.8, 7.1, "column"), (7.1, 15.6, "teal", dict(yellow=(3.4, 4.3))), (15.6, 16.9, "column"), (16.9, 24.0, "white"), (24.0, 25.3, "column"), (25.3, None, "white")], id="bn", left=True)
    wall(B, (E0, N1), (door1 + 0.3, N1), h, top, WHITE, gaps=[Gap(door0 - E0, door1 - E0, h, h + 2.14)], base=BASE, reveal=False)
    m.picture("billiards", (38.4, N1 + 0.094), (43.6, N1 + 0.094), h + 2.95, h + 3.5)
    wall(B, (E1, N1), (E1, S1), h, top, WHITE, gaps=[Gap(N1 - S1 - 5.1, N1 - S1 - 3.2, h, h + 2.14)], base=BASE)
    door_shut(B, "bowling.e", (E1, S1 + 5.1), (E1, S1 + 3.2), h, 2.14, "lower.e", "bowling", "Restrooms", vision=(0.14, 0.9, 1.9))
    B.prop("plate_wc", E1 - 0.01, S1 + 5.6, h + 1.6, 180)
    exit_sign(B, E1 - 0.4, S1 + 4.15, h + 2.85, 180)
    bay_wall(B, (26.70, S1), (E1, S1), h, top, [(0, 7.6, "white"), (7.6, 8.9, "column"), (8.9, 17.3, "white"), (17.3, 18.6, "column"), (18.6, 27.1, "white"), (27.1, 28.4, "column"), (28.4, None, "white")], id="bs", left=True)
    wall(B, (26.70, S1), (26.70, S0), h, top, CONCRETE)
    wall(B, (26.70, S0), (W0, S0), h, top, WHITE, base=BASE)
    counter(B)
    billiards(B)
    # light
    for v in (-24.4, -27.4, -30.2):
        for u in (6.6, 13.2, 19.8):
            strip_light(B, (u - 1.8, v, top - 0.64), (u + 1.8, v, top - 0.64), r=0.05, lm=2600, k=3300)
    for v in (-15.5, -8.0, -1.5):
        downlight(B, 24.5, v, DROPPED, 0.16, 1500, 3200, square=False)
    for k in range(6):                                       # over the approach, one per pair
        downlight(B, PAIRS[k] + PITCH / 2, APPROACH + 1.9, DROPPED, 0.16, 2400, 3300, square=False)
    exit_sign(B, 24.6, v + 0.0, DROPPED, 90)
    B.room("bowling", "bowling", ring, h, top, "Bowling and billiards", level="lower", seats=60)


def lanes(B):
    m, h = B.m, LO
    deck = 1.30
    m.flat(rect(W0, FOUL, PAIRS[-1], deck), h - 0.075, GUTTER)
    n = 0
    for k in range(6):
        c = PAIRS[k] + PITCH / 2
        for sg in (-1, 1):
            a, b = c + sg * 0.80 - 0.527, c + sg * 0.80 + 0.527
            m.flat(rect(a, FOUL, b, deck), h, MAPLE, grain=(0, 1, 0))
            for x, q in ((a, 1), (b, -1)):
                p = [(x, deck), (x, FOUL)]
                m.upright(*(p[::-1] if q < 0 else p), h - 0.075, h, ("satin", "#5a4630"))
            m.flat(rect(a, FOUL, b, FOUL + 0.03), h + 0.0015, ("satin", "#17191b"))
            for i in range(-3, 4):                          # arrows, then dots
                x, y = (a + b) / 2 + i * 0.134, FOUL + 4.75 - 0.14 * abs(i)
                m.face([(x - 0.022, y, h + 0.0015), (x + 0.022, y, h + 0.0015), (x, y + 0.13, h + 0.0015)], ("satin", "#4a2d1a"))
            for i in (-3.4, -2.6, -1.8, 1.8, 2.6, 3.4):
                m.cyl(((a + b) / 2 + i * 0.134, FOUL + 2.1, h), ((a + b) / 2 + i * 0.134, FOUL + 2.1, h + 0.0015), 0.011, ("satin", "#4a2d1a"), 6, caps=True)
            B.prop("pin_set", (a + b) / 2, FOUL + 18.29 - 0.36, h, 270)
            n += 1
            z = DROPPED - 0.36                               # its number on the mask
            m.face([((a + b) / 2 - 0.2, N0 - 0.004, z - 0.16), ((a + b) / 2 + 0.2, N0 - 0.004, z - 0.16), ((a + b) / 2 + 0.2, N0 - 0.004, z + 0.16), ((a + b) / 2 - 0.2, N0 - 0.004, z + 0.16)], "sign",
                   uv=signs.part("lanes", n - 1, 12))
        m.box(c - 0.035, FOUL, h - 0.075, c + 0.035, deck, h + 0.012, ("satin", "#23303a"), skip="B")
        B.prop("ball_return", c, FOUL - 3.05, h, 270)
        # the monitor over the pair
        for i, s in enumerate(("score", "score2")):
            x = c + (0.80 if i else -0.80)
            m.box(x - 0.74, FOUL - 0.35, DROPPED - 0.46, x + 0.74, FOUL - 0.28, DROPPED - 0.06, ("plastic", "#1c1d1e"))
            m.picture(s, (x - 0.71, FOUL - 0.353), (x + 0.71, FOUL - 0.353), DROPPED - 0.44, DROPPED - 0.08, surf="screen")
        # seats round a table
        B.prop("lane_bench", c - 0.62, APPROACH - 2.75, h, 90, k % 3)
        near = abs(c - 1.30 - F.U[1]) < 0.8                  # a column stands there
        B.prop("lane_bench", c - (0.72 if near else 1.30), APPROACH - 1.35, h, 0, k % 3)
        B.prop("table_cafe", c + (0.45 if near else 0.15), APPROACH - 1.30, h, 15 * k)
        B.prop("chair_shell", c + (1.36 if near else 1.12), APPROACH - 1.25, h, 180 + 9 * (k % 3), 3 if k % 2 else 0)
    for x in PAIRS[:-1] + [PAIRS[-1] - 0.04]:
        m.box(max(W0, x - 0.04), FOUL, h - 0.075, x + 0.04, deck, h + 0.012, ("satin", "#23303a"), skip="B")
    # pits: black boxes with a light over the pins, and the mask in front of the machines
    m.upright((W0, deck), (PAIRS[-1], deck), h - 0.08, h + 1.0, ("satin", "#0c0e10"))
    for x in PAIRS:
        m.box(x - 0.03, N0 - 0.35, h, x + 0.03, deck, h + 0.62, ("satin", "#22292f"), skip="B")
    mask = h + 0.62
    m.flat(rect(W0, N0, PAIRS[-1], deck), mask + 0.38, ("satin", "#15191c"), up=False)
    m.box(W0, N0 - 0.02, mask, PAIRS[-1], N0 + 0.05, DROPPED, DEEP, skip="TEW")
    for k in range(6):
        c = PAIRS[k] + PITCH / 2
        strip_light(B, (c - 1.5, N0 + 0.30, mask + 0.30), (c + 1.5, N0 + 0.30, mask + 0.30), r=0.025, lm=1500, k=4300, side=(0, 0.45, -0.89))
    skyline(m, N0 - 0.022, mask, DROPPED)
    B.stop((W0, N0), (PAIRS[-1] + 0.05, N0), h - 0.3, DROPPED)
    for i, y in enumerate((-13.6, -9.4, -5.2, -1.0)):          # lines of light across the lanes
        strip_light(B, (W0 + 0.5, y, DROPPED - 0.02), (PAIRS[-1] - 0.3, y, DROPPED - 0.02), r=0.022, lm=520, k=5200)
    # the columns of the building stand between two pairs; half wall along the aisle
    for u in (F.U[0], F.U[1]):
        for v in (F.V[2], F.V[3]):
            m.box(u - 0.15, v - 0.35, h - 0.07, u + 0.15, v + 0.35, DROPPED, CONCRETE, skip="TB")
            B.block(rect(u - 0.15, v - 0.35, u + 0.15, v + 0.35), h - 0.2, DROPPED)
        column(B, u, F.V[1] - 2.2, h, CEIL_L, 0.55, CONCRETE)
    x = PAIRS[-1]
    m.box(x + 0.04, FOUL, h, x + 0.16, N0, h + 1.05, WHITE, skip="BN")
    m.box(x + 0.02, FOUL - 0.02, h + 1.05, x + 0.18, N0, h + 1.09, MAHOG, skip="N", grain=(0, 1, 0))
    B.stop((x + 0.1, FOUL), (x + 0.1, N0), h - 0.2, h + 1.09)
    column(B, F.U[2], F.V[2], h, DROPPED, 0.5, CONCRETE)
    column(B, F.U[2], F.V[3], h, DROPPED, 0.5, CONCRETE)
    for v in (-15.6, -12.9):
        B.prop("ball_rack", x + 0.42, v, h, 0)
    for v in (-9.4, -6.6):
        B.prop("table_high", x + 0.95, v, h, 0)
        for a in (30, 150):
            B.prop("stool_high", x + 0.95 + 0.7 * math.cos(math.radians(a)), v + 0.7 * math.sin(math.radians(a)), h, a + 180)


def skyline(m, v, lo, hi):
    """The mask over the pins: the hills east of the valley at dusk, in flat colour."""
    n = 60
    for j, (c, base, amp) in enumerate((("#274b6b", 0.72, 0.16), ("#1f6b63", 0.50, 0.14), ("#c9a227", 0.24, 0.07))):
        top = lambda s: lo + (hi - lo) * min(0.97, base + amp * (0.6 * math.sin(2.1 * s + j * 1.7) + 0.4 * math.sin(5.3 * s + j)))
        for i in range(n):
            u0, u1 = W0 + (PAIRS[-1] - W0) * i / n, W0 + (PAIRS[-1] - W0) * (i + 1) / n
            s0, s1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            y = v - 0.002 * (j + 1)
            m.face([(u0, y, lo), (u1, y, lo), (u1, y, top(s1)), (u0, y, top(s0))], ("satin", c))


def counter(B):
    """Shoes and lanes: one long counter on the south side with pigeonholes behind."""
    m, h = B.m, LO
    u0, n = 8.2, 5
    tills = len(B.props.get("counter_plain", []))
    for i in range(n):
        B.prop("counter_plain", u0 + 0.75 + 1.5 * i, -29.70, h, 90, 0)
    a, b = u0, u0 + 1.5 * n
    for u, sg in ((a, 1), (b, -1)):                          # returns to the wall, a flap on the east side
        m.box(u - 0.06, S0, h, u + 0.06, -30.05, h + 1.04, ("laminate", "#e6e9ea"), skip="BS", top=("solidstone", "#e9ebec"))
        B.stop((u, S0), (u, -30.0), h - 0.2, h + 1.04)
    # pigeonholes with rental shoes
    x0, x1, z0, dz = a + 0.4, b - 0.4, h + 0.45, 0.24
    k = int((x1 - x0) / 0.32)
    w = (x1 - x0) / k
    front = S0 + 0.36
    m.box(x0 - 0.03, S0, h, x1 + 0.03, front, z0, ("laminate", "#c2a37a"), skip="BS")
    m.upright((x1, S0 + 0.02), (x0, S0 + 0.02), z0, z0 + 7 * dz, ("satin", "#3a332b"))
    for i in range(k + 1):
        m.box(x0 + w * i - 0.009, S0, z0, x0 + w * i + 0.009, front, z0 + 7 * dz, ("laminate", "#c2a37a"), skip="BST")
    for j in range(1, 8):
        m.box(x0, S0, z0 + dz * j - 0.009, x1, front, z0 + dz * j + 0.009, ("laminate", "#c2a37a"), skip="SEW")
    for i in range(k):
        for j in range(7):
            if (i * 5 + j * 3) % 7 == 2:
                continue
            c = ("#a8322a", "#2c4f86", "#d8cfae")[(i + j) % 3]
            for q in (0.09, 0.19):
                x = x0 + w * i + q
                m.box(x - 0.04, S0 + 0.08, z0 + dz * j + 0.01, x + 0.04, front - 0.05, z0 + dz * j + 0.09, ("leather", c), skip="BS")
    B.block(rect(x0 - 0.03, S0, x1 + 0.03, front), h, z0 + 7 * dz)
    m.picture("shoes", ((a + b) / 2 + 3.2, SOFFIT + 0.004), ((a + b) / 2 - 3.2, SOFFIT + 0.004), F.FOOT + 0.2, F.FOOT + 0.76)
    for i in range(1, 6):
        B.spot("line.shoes.%d" % i, "queue", a + 3.75 + 0.04 * i, -28.75 + 0.8 * i, 270, "bowling", h, of="counter_plain.%d.0" % (tills + 2), n=i)
    for i, u in enumerate((3.4, 5.0, 6.6)):
        B.prop("menu_%d" % (i + 1), u, SOFFIT + 0.03, F.FOOT + 0.60, 90)
    for u in (18.0, 20.6, 23.2):                             # places to eat or wait along the wall
        B.prop("table_high", u, -30.4, h, 0)
        for a_ in (45, 165, 285):
            B.prop("stool_high", u + 0.72 * math.cos(math.radians(a_)), -30.4 + 0.72 * math.sin(math.radians(a_)), h, a_ + 180)
    B.prop("bin_grey", 16.4, S0 + 0.3, h, 90)
    B.prop("bin_grey", 25.9, S0 + 0.3, h, 90)
    B.prop("ball_rack", 25.2, -23.6, h, 270)
    B.prop("poster_stand", 24.6, -27.2, h, 150)


def billiards(B):
    m, h = B.m, LO
    for i in range(6):
        u = 34.6 + 4.15 * i
        B.prop("pool_table", u, -25.0, h, 90)
        B.prop("pool_lamp", u, -25.0, CEIL_L - 0.55, 90)
    for u in (38.7, 47.0, 53.2):
        B.prop("cue_rack", u, S1 + 0.02, h, 90)
    for u in (36.7, 49.1, 57.4):
        B.prop("table_high", u, S1 + 0.75, h, 0)
        for a in (10, 170):
            B.prop("stool_high", u + 0.74 * math.cos(math.radians(a)), S1 + 0.75 + 0.74 * math.sin(math.radians(a)), h, a + 180)
    for u in (33.4, 42.2, 50.8):
        B.prop("sofa_low", u, N1 - 0.5, h, 270, 0)
    for u, z in ((31.4, CEIL_L - 0.64), (39.9, F.FOOT - 0.05), (51.5, CEIL_L - 0.64)):
        strip_light(B, (u - 1.8, N1 - 1.35, z), (u + 1.8, N1 - 1.35, z), r=0.05, lm=2400, k=3300)
    for i, u in enumerate((41.0, 43.0, 45.0)):
        m.box(u - 0.45, S1, h + 1.25, u + 0.45, S1 + 0.03, h + 2.45, ALU_, skip="S")
        m.picture("poster%d" % (i + 1), (u + 0.42, S1 + 0.031), (u - 0.42, S1 + 0.031), h + 1.28, h + 2.42)
    exit_sign(B, 31.2, -24.9, CEIL_L - 0.55, 0)


ALU_ = ("alu", "#aeb3b5")


def coffee(B):
    """Behind the shop window on the east side of the atrium: a counter along the south, armchairs in the north half."""
    B.zone("coffee", sees=["atrium", "bowling"])
    h = B.on("lower")
    m = B.m
    u0, v0, u1, v1 = COFFEE
    top = CEIL_L
    r = rect(u0, v0, u1, v1)
    m.flat(rect(u0, -11.6, u1, v1), h, "plank", grain=(0, 1, 0))
    m.flat(rect(u0, v0, u1, -11.6), h, ("tile", "#8f8a80"))
    m.flat(rect(u0, -11.66, u1, -11.60), h + 0.0015, "steel")
    B.walk("coffee", r, h, feel="wood")
    d0, d1 = S_L + 13.3, S_L + 16.2                          # the way in, see `el` in atrium.py
    B.walk("coffee.door", rect(E_L - 0.05, d0, u0 + 0.05, d1), h)
    m.flat(rect(E_L, d0, u0, d1), h, T_GREY)
    B.room("coffee.way", "corridor", rect(E_L, d0, u0, d1), h, h + 2.75, level="lower")
    for v, sg in ((d0, 1), (d1, -1)):
        q = [(E_L, v), (u0, v)]
        m.upright(*(q[::-1] if sg > 0 else q), h, h + 2.75, FRAME)
    m.face([(E_L, d0, h + 2.75), (E_L, d1, h + 2.75), (u0, d1, h + 2.75), (u0, d0, h + 2.75)], FRAME)
    ribs(B, u0, v0, u1, v1, top, 0.55, 1.22, "u")
    warm = ("paint", "#d9cdb6")
    # west wall: solid at both ends, the shop window between (drawn by the atrium zone, seen through from here)
    g0, g1 = S_L + 10.9 - v0, S_L + 17.4 - v0
    wall(B, (u0, v0), (u0, v1), h, top, warm, gaps=[Gap(g0, g1, h, h + 2.75)], base=BASE, reveal=False)
    wall(B, (u0, v1), (u1, v1), h, top, ("satin", "#3a4a44"), base=BASE)
    wall(B, (u1, v1), (u1, v0), h, top, warm, gaps=[Gap(3.0, 4.9, h, h + 2.14), Gap(17.6, 19.5, h, h + 2.14)], base=BASE)
    door_shut(B, "coffee.stairs", (u1, v1 - 3.0), (u1, v1 - 4.9), h, 2.14, "stair.el", "coffee", "Stairs", vision=(0.14, 0.9, 1.9))
    door_shut(B, "coffee.theater", (u1, v1 - 17.6), (u1, v1 - 19.5), h, 2.14, "theater", "coffee", "Theater", surf="mahogany")
    m.picture("theater", (u1 - 0.02, v1 - 16.9), (u1 - 0.02, v1 - 20.1), h + 2.35, h + 2.9)
    B.prop("plate_stairs", u1 - 0.01, v1 - 5.4, h + 1.6, 180)
    exit_sign(B, u1 - 0.4, v1 - 3.95, h + 2.8, 180)
    wall(B, (u1, v0), (u0, v0), h, top, ("tile", "#e4e0d4"), base=BASE)
    # counter: till, pastry case, pick-up; machines and boards behind
    n0 = len(B.props.get("counter_plain", []))
    B.prop("counter_plain", 47.2, -17.6, h, 90, 3)
    B.prop("counter_plain", 48.7, -17.6, h, 90, 3)
    for i in range(2):
        B.prop("counter_food", 50.2 + 1.5 * i, -17.6, h, 90, 1)
    for i in range(2):
        B.prop("counter_plain", 53.2 + 1.5 * i, -17.6, h, 90, 3)
    m.box(46.3, v0, h, 56.6, v0 + 0.65, h + 0.92, ("laminate", "#5a3a28"), skip="BS", top=("solidstone", "#d9d6cc"))
    B.block(rect(46.3, v0, 56.6, v0 + 0.65), h, h + 1.3)
    for u, w, z, c in ((48.0, 0.75, 0.52, "#c3c6c7"), (49.1, 0.75, 0.52, "#c3c6c7"), (50.6, 0.3, 0.6, "#2b2e31"), (51.1, 0.3, 0.6, "#2b2e31"), (53.2, 0.9, 0.38, "#b9bcbd")):
        m.box(u, v0 + 0.12, h + 0.92, u + w, v0 + 0.56, h + 0.92 + z, ("steel", c), skip="BS")
    m.box(46.4, v0, h + 1.72, 56.5, v0 + 0.28, h + 1.76, MAHOG, grain=(1, 0, 0))
    for i in range(22):                                      # cups and bags on the shelf
        u = 46.7 + 0.44 * i
        if i % 5 != 3:
            m.cyl((u, v0 + 0.15, h + 1.76), (u, v0 + 0.15, h + 1.76 + (0.13 if i % 2 else 0.2)), 0.045, ("satin", ["#f2efe6", "#6b3a28", "#2f5a4c"][i % 3]), 8, r2=0.05, caps=True)
    for i in range(3):
        B.prop("menu_%d" % (i + 1), 48.6 + 2.0 * i, v0 + 0.34, h + 2.5, 90)
    m.box(46.0, -17.75, h + 2.85, 56.6, -17.40, h + 3.35, ("satin", "#3a2a20"))
    m.picture("coffee", (53.0, -17.395), (49.6, -17.395), h + 2.9, h + 3.3)
    for i in range(1, 7):
        B.spot("line.cafe.%d" % i, "queue", 47.2 - 0.05 * i, -16.7 + 0.8 * i, 270, "coffee", h, of="counter_plain.%d.0" % n0, n=i)
    for u in (47.2, 48.7, 50.2, 51.7, 53.2, 54.7):
        B.prop("globe_pendant", u, -17.2, top - 0.55 - 0.9 + 0.55, 0)
    B.prop("shelf_goods", 58.6, -15.2, h, 0)
    B.prop("bin_grey", 45.0, -20.2, h, 90)
    # tables in the middle, armchairs by the north wall
    for i, (u, v) in enumerate(((47.6, -9.6), (51.0, -10.2), (54.4, -9.4), (57.6, -10.4), (51.2, -6.6), (54.8, -6.2))):
        B.prop("table_cafe", u, v, h, 20 * i)
        for a in (20 + 40 * i, 200 + 40 * i):
            a_ = math.radians(a)
            B.prop("chair_shell", u + 0.78 * math.cos(a_), v + 0.78 * math.sin(a_), h, a + 180, 1)
    for u in (49.4, 55.2):
        for du, dv, y in ((-1.25, 0.25, 0), (1.25, 0.25, 180), (0.0, 1.25, 270)):
            B.prop("lounge_round", u + du, -2.9 + dv, h, y, 3 if dv > 1 else 2)
        B.prop("table_low", u, -2.7, h, 0)
        B.prop("globe_pendant", u, -2.7, top - 0.55, 0)
    B.prop("sofa_low", 45.2, -2.0, h, 0, 0)
    for i in range(3):
        B.prop("shelf_low", 58.9 - 1.0 * i + 0.5, v1 - 0.17, h, 270)
    B.prop("planter", 44.5, -0.8, h, 0)
    B.prop("planter", 52.3, -0.7, h, 0)
    for i, u in enumerate((46.8, 50.6, 54.6)):
        m.box(u - 0.45, v1 - 0.03, h + 1.3, u + 0.45, v1, h + 2.5, ALU_, skip="N")
        m.picture("poster%d" % (4 - i), (u - 0.42, v1 - 0.031), (u + 0.42, v1 - 0.031), h + 1.33, h + 2.47)
    for u in (47.0, 51.4, 55.8):
        for v in (-13.6, -8.0, -4.6):
            downlight(B, u, v, top - 0.55, 0.14, 1700, 2900, square=False)
    B.room("coffee", "dining", r, h, top, "Coffee shop", level="lower", seats=20)
