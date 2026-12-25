"""Upper level, west: the long foyer behind the curved glass, the ballroom, and Meeting Room 3. Outlines from the floor plan, the
look from public photos: red hardwood, teal walls, a yellow band over the ways in, high windows on both long sides, white ceiling
fields with dark slots full of lights between them. The three parts of the ballroom are shown opened up into one."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, door_shut, downlight, slot_light, strip_light, wall
from . import facts as F
from .common import *
from .link import glass_line

UP = F.UPPER
WOOD = ("plank", "#ffd6c6")
SEA = ("paint", "#4b6e69")                                  # the teal green of walls and piers
AMBER = ("paint", "#dba63c")
PANEL = ("satin", "#6d675d")
SKIRT = (MAHOG, 0.25, 0.012)
BU0, BU1, BV0, BV1 = -72.60, -28.20, -4.25, 24.30
FV = -4.55                                                  # foyer side of the ballroom's south wall
MID, WEST, LIFTS = -60.0, -97.15, (-83.0, -79.2, 4.60)
WV = 0.40                                                   # north wall of the west end
FCEIL, BCEIL = 8.45, 12.35
WAYS = [(-67.9, -62.5), (-53.2, -47.8), (-39.0, -33.6)]
HEAD = UP + 2.75
BAY = (BU1 - BU0) / 6


def build(B):
    foyer(B)
    ballroom(B)
    meeting(B)


# ------------------------------------------------------------------------------------------------------------ foyer
def foyer(B):
    for zone, u0, u1, n in (("foyer", MID, -20.0, 12), ("foyer_w", WEST, MID, 10)):
        B.zone(zone, sees=["link", "ballroom", "foyer_w" if zone == "foyer" else "foyer"])
        B.on("upper")
        m = B.m
        east = zone == "foyer"
        far = [(u1, FV), (u0, FV)] if east else [(MID, FV), (LIFTS[1], FV), (LIFTS[1], LIFTS[2]), (LIFTS[0], LIFTS[2]), (LIFTS[0], WV), (WEST, WV)]
        edge = lambda o: glass_line(u0, u1, n, o)
        ring = edge(0.22) + far
        m.flat(edge(1.70) + far, UP, WOOD, grain=(1, 0, 0))
        m.flat(edge(0.22) + edge(1.70)[::-1], UP, T_LIGHT)
        ceiling(B, edge(0.05) + far, FCEIL)
        lap = 0.05
        walk = glass_line(u0 - (lap if east else 0), u1 + lap, n, 0.2) + ([(u1 + lap, FV), (u0 - lap, FV)] if east else [(MID + lap, FV), *far[1:]])
        B.walk(zone, walk, UP, feel="wood")
        B.stops(edge(0.2), UP - 0.3, FCEIL, clear=True)
        e = edge(0.06)                                      # edge of the floor behind the glass, seen from outside
        for a, b in zip(e, e[1:]):
            m.upright(a, b, 3.55, UP + 0.03, ("satin", "#4d5d68"))
        m.flat(edge(0.06) + edge(0.22)[::-1], UP + 0.03, ("alu", "#8d9294"))
        ways = [w for w in WAYS if u0 < w[0] < u1]
        w0 = u0 if east else LIFTS[1]
        gaps = [Gap(a - w0, b - w0, UP, HEAD) for a, b in ways]
        if east:
            wc = (-25.0, -24.0)
            gaps.append(Gap(wc[0] - w0, wc[1] - w0, UP, UP + 2.14))
        wall(B, (w0, FV), (u1, FV), UP, FCEIL, WHITE, gaps=gaps, base=BASE)
        for i, (a, b) in enumerate(ways):
            r = rect(a, FV, b, BV0)
            m.flat(r, UP, WOOD, grain=(1, 0, 0))
            B.walk("ballroom.way.%s%d" % (zone, i), rect(a, FV - 0.05, b, BV0 + 0.05), UP, feel="wood")
            B.room("ballroom.way.%s%d" % (zone, i), "corridor", r, UP, HEAD, level="upper")
            m.box(a - 0.10, FV - 0.03, HEAD, b + 0.10, FV - 0.001, HEAD + 0.42, ("satin", "#2f3d47"), skip="N")
        slot = [(w0 + 0.4, FV - 0.45, FCEIL), (u1 - 0.4, FV - 0.45, FCEIL)]
        slot_light(B, *slot, 0.07, 1500, 3400)
        k = round((u1 - u0) / 5.0)
        for i in range(k):
            u = u0 + (u1 - u0) * (i + 0.5) / k
            v = F.arc_w(u)
            depth = (FV if u > LIFTS[1] else WV) - v
            for j in range(max(1, round(depth / 4.6))):
                downlight(B, u, v + depth * (j + 0.5) / max(1, round(depth / 4.6)), FCEIL, 0.17, 2300, 3400, square=False)
        w = round((u1 - u0) / 8.0)
        for i in range(w):
            u = u0 + (u1 - u0) * (i + 0.5) / w
            v = F.arc_w(u)
            n_ = (u - F.W_C[0], v - F.W_C[1])
            q = math.hypot(*n_)
            B.window((u, v + 0.12, 6.6), (n_[0] / q, n_[1] / q, 0), (u1 - u0) / w - 0.3, 3.6, 0.5)
        B.room(zone, "lobby", ring, UP, FCEIL, "Ballroom foyer", level="upper", seats=14 if east else 10)
        (foyer_east if east else foyer_west)(B)


def foyer_east(B):
    m = B.m
    door_shut(B, "wc.f1", (-25.0, FV), (-24.0, FV), UP, 2.14, "wc.link", "foyer", "Restroom")
    B.prop("plate_wc", -25.45, FV - 0.01, UP + 1.6, 270)
    m.picture("ballroom", (-53.4, FV - 0.035), (-47.6, FV - 0.035), HEAD + 0.02, HEAD + 0.40)
    for u in (-31.2, -44.0, -56.6):
        B.prop("sofa_low", u, FV - 0.5, UP, 270, 0)
        B.prop("planter", u + 1.6, FV - 0.4, UP, 0)
    for i, u in enumerate((-30.0, -42.0, -54.0)):
        v = F.arc_w(u) + 1.5
        B.prop("table_low", u, v, UP, 0)
        B.prop("lounge_round", u - 1.05, v, UP, 20, i % 3)
        B.prop("lounge_round", u + 1.05, v, UP, 160, i % 3)
    for i, u in enumerate((-46.4, -58.4)):
        B.prop("poster_stand", u, FV - 0.8, UP, 262)
    for i, u in enumerate((-41.2, -42.4, -45.6)):
        m.box(u - 0.45, FV - 0.03, UP + 1.2, u + 0.45, FV, UP + 2.4, ("alu", "#aeb3b5"), skip="N")
        m.picture("poster%d" % (i + 1), (u - 0.42, FV - 0.031), (u + 0.42, FV - 0.031), UP + 1.23, UP + 2.37)
    B.prop("bin_grey", -29.6, FV - 0.28, UP, 270)
    exit_sign(B, -22.5, -11.5, FCEIL, 0)


def foyer_west(B):
    m = B.m
    u0, u1, v1 = LIFTS
    wall(B, (WEST, WV), (u0, WV), UP, FCEIL, WHITE, gaps=[Gap(3.0, 4.9, UP, UP + 2.14)], base=BASE)
    door_shut(B, "foyer.stairs", (WEST + 3.0, WV), (WEST + 4.9, WV), UP, 2.14, "stair.w", "foyer_w", "Stairs", vision=(0.14, 0.9, 1.9))
    B.prop("plate_stairs", WEST + 5.4, WV - 0.01, UP + 1.6, 270)
    wall(B, (u0, WV), (u0, v1), UP, FCEIL, WHITE, base=BASE)
    wall(B, (u0, v1), (u1, v1), UP, FCEIL, ("steel", "#c9cbc9"), gaps=[Gap(0.45, 1.65, UP, UP + 2.15), Gap(2.15, 3.35, UP, UP + 2.15)])
    for i, s in enumerate((0.45, 2.15)):
        for a, b in ((s, s + 0.595), (s + 0.605, s + 1.2)):
            m.upright((u0 + a, v1 + 0.08), (u0 + b, v1 + 0.08), UP, UP + 2.15, "steel")
        B.stop((u0 + s, v1), (u0 + s + 1.2, v1), UP - 0.3, UP + 2.2)
        B.doors.append(dict(id="lift.foyer.%d" % (i + 1), kind="shut", a=[u0 + s, v1], b=[u0 + s + 1.2, v1], h=UP, height=2.15, level="upper", outside=None, out=[0, 1], room="lift.w", name="Lift"))
    B.prop("plate_lift", u0 + 1.9, v1 - 0.01, UP + 1.6, 270)
    wall(B, (u1, v1), (u1, FV), UP, FCEIL, WHITE, gaps=[Gap(1.6, 2.6, UP, UP + 2.14), Gap(4.6, 5.6, UP, UP + 2.14)], base=BASE)
    for i, s in enumerate((1.6, 4.6)):
        door_shut(B, "wc.f%d" % (i + 2), (u1, v1 - s), (u1, v1 - s - 1.0), UP, 2.14, "wc.west", "foyer_w", "Restroom")
        B.prop("plate_wc", u1 - 0.01, v1 - s - 1.3, UP + 1.6, 180)
    B.stop((WEST, F.arc_w(WEST)), (WEST, WV), UP - 0.3, FCEIL, clear=True)
    B.window((WEST - 0.05, -3.8, 6.6), (1, 0, 0), 7.8, 3.6, 0.5)
    downlight(B, (u0 + u1) / 2, 2.4, FCEIL, 0.17, 2000, 3400, square=False)
    for i, u in enumerate((-93.0, -87.0, -76.0, -70.5)):
        v = F.arc_w(u) + 1.4
        B.prop("table_low", u, v, UP, 0)
        B.prop("lounge_round", u - 1.05, v, UP, 20, i % 3)
        B.prop("lounge_round", u + 1.05, v, UP, 160, i % 3)
    B.prop("sofa_low", -89.0, WV - 0.5, UP, 270, 0)
    B.prop("sofa_low", -73.6, FV - 0.5, UP, 270, 0)
    B.prop("planter", -96.6, WV - 0.4, UP, 0)
    B.prop("planter", -86.8, WV - 0.4, UP, 0)
    B.prop("bin_grey", -78.6, FV - 0.28, UP, 270)
    exit_sign(B, -88.0, -3.0, FCEIL, 180)


# --------------------------------------------------------------------------------------------------------- ballroom
def ballroom(B):
    B.zone("ballroom", sees=["foyer", "foyer_w", "link"])
    B.on("upper")
    m = B.m
    h, mid = UP, 9.00
    r = rect(BU0, BV0, BU1, BV1)
    m.flat(r, h, WOOD, grain=(1, 0, 0))
    B.walk("ballroom", r, h, feel="wood")
    # south side: three ways to the foyer, the yellow band, windows above
    s = lambda u: BU1 - u
    wall(B, (BU1, BV0), (BU0, BV0), h, mid, SEA, gaps=[Gap(s(b), s(a), h, HEAD) for a, b in WAYS], base=SKIRT)
    m.box(BU0, BV0, HEAD, BU1, BV0 + 1.10, HEAD + 0.45, AMBER, skip="SEW")
    m.box(BU0, BV0, h, BU0 + 0.70, BV0 + 1.10, HEAD, AMBER, skip="SWT")
    B.block(rect(BU0, BV0, BU0 + 0.70, BV0 + 1.10), h, HEAD)
    for a, b in WAYS:
        for i in range(3):
            downlight(B, a + (b - a) * (i + 0.5) / 3, BV0 + 0.6, HEAD, 0.12, 700, 3000, square=False)
    clerestory(B, (BU1, BV0), (BU0, BV0), mid, 9.65, 12.15)
    # north side: doors and deep niches under a line of light, windows above
    n = lambda u: u - BU0
    gaps, doors, niches = [], [], []
    for k in range(3):
        a = BU0 + 2 * BAY * k
        doors += [(a + 1.1, a + 3.0), (a + 11.8, a + 13.7)]
        niches.append((a + 3.8, a + 11.0))
    gaps = [Gap(n(a), n(b), h, h + 2.3) for a, b in doors] + [Gap(n(a), n(b), h, h + 3.0) for a, b in niches]
    wall(B, (BU0, BV1), (BU1, BV1), h, mid, SEA, gaps=gaps, base=SKIRT, reveal=False)
    for i, (a, b) in enumerate(doors):
        door_shut(B, "ballroom.n%d" % (i + 1), (a, BV1), (b, BV1), h, 2.3, "service", "ballroom", "Service", surf=("satin", "#3b5652"), frame=("satin", "#33494a"))
        if i % 2:
            exit_sign(B, (a + b) / 2, BV1 - 0.25, h + 3.05, 90)
    for i, (a, b) in enumerate(niches):
        B.room("ballroom.niche.%d" % i, "ballroom", rect(a, BV1, b, BV1 + 0.9), h, h + 3.0, level="upper")
        q = [(a, BV1), (a, BV1 + 0.9), (b, BV1 + 0.9), (b, BV1)]
        wall(B, q[0], q[1], h, h + 3.0, SEA, base=SKIRT)
        wall(B, q[1], q[2], h, h + 3.0, ("fabric", "#7b776d"), base=SKIRT)
        wall(B, q[2], q[3], h, h + 3.0, SEA, base=SKIRT)
        m.flat(rect(a, BV1, b, BV1 + 0.9), h, WOOD, grain=(1, 0, 0))
        m.flat(rect(a, BV1, b, BV1 + 0.9), h + 3.0, SEA, up=False)
        slot_light(B, (a + 0.2, BV1 + 0.7, h + 3.0), (b - 0.2, BV1 + 0.7, h + 3.0), 0.08, 1500, 3000)
        B.walk("ballroom.niche.%d" % i, rect(a, BV1 - 0.05, b, BV1 + 0.9), h, feel="wood")
        strip_light(B, (a - 2.0, BV1 - 0.10, h + 3.62), (b + 2.0, BV1 - 0.10, h + 3.62), r=0.035, lm=1700, k=4000)
        for x, y in ((b - 0.7, 0), (b - 1.35, 0)):
            B.prop("bin_grey", x, BV1 + 0.62, h, 270)
    m.box(BU0, BV1 - 0.16, h + 3.68, BU1, BV1, h + 3.98, SEA, skip="NEW")
    clerestory(B, (BU0, BV1), (BU1, BV1), mid, 9.45, 12.15)
    m.box(-47.56, 22.44, 9.04, -38.54, BV1, BCEIL, SEA, skip="NT")                       # the lift house on the roof reaches in here
    # piers: full height in the north, above the yellow band in the south
    for k in range(7):
        u = min(max(BU0 + BAY * k, BU0 + 0.35), BU1 - 0.35)
        m.box(u - 0.35, BV0, HEAD + 0.45, u + 0.35, BV0 + 0.28, BCEIL, SEA, skip="SBT")
        m.box(u - 0.35, BV1 - 0.28, h + 3.98 if k % 2 else h, u + 0.35, BV1, BCEIL, SEA, skip="NBT")
        if k % 2 == 0:
            B.block(rect(u - 0.35, BV1 - 0.28, u + 0.35, BV1), h, BCEIL)
    # ends: upright boards
    for a, b in (((BU0, BV0), (BU0, BV1)), ((BU1, BV1), (BU1, BV0))):
        wall(B, a, b, h, BCEIL, ("satin", "#47433d"), base=SKIRT)
        d = 1 if b[1] > a[1] else -1
        x = a[0] + 0.012 * d
        k = 24
        for i in range(k):
            p, q = a[1] + (b[1] - a[1]) * i / k + 0.012 * d, a[1] + (b[1] - a[1]) * (i + 1) / k - 0.012 * d
            m.upright((x, p), (x, q), h + 0.25, BCEIL - 0.05, PANEL)
    roof(B)
    stage(B)
    # audience in the west half, the floor free in the east
    for i in range(10):
        u = -63.4 + 1.22 * i
        for j in range(18):
            v = 3.9 + 0.58 * j + (1.7 if j > 8 else 0.0)
            B.prop("chair_sled", u, v, h, 180, 0)
    for u, v in ((-57.0, -1.0), (-44.0, -0.6), (-44.0, 10.0), (-35.0, 10.0), (-35.0, -0.2), (-35.0, 20.0), (-46.0, 20.0)):
        m.flat(rect(u - 0.17, v - 0.11, u + 0.17, v + 0.11), h + 0.002, ("alu", "#c9cbca"))        # sockets in the floor
        m.flat(rect(u - 0.13, v - 0.07, u + 0.13, v + 0.07), h + 0.003, ("satin", "#2b2e2f"))
    for u, v in ((-31.0, 2.2), (-31.0, 17.2), (-40.5, 22.4)):
        B.prop("table_high", u, v, h, 0)
        for a in (30, 150, 270):
            B.prop("stool_high", u + 0.74 * math.cos(math.radians(a)), v + 0.74 * math.sin(math.radians(a)), h, a + 180)
    B.room("ballroom", "ballroom", rect(BU0, BV0, BU1, BV1), h, BCEIL, "Ballroom", level="upper", seats=180)
    B.spot("speaker", "serve", -70.4, 13.0, 0, "ballroom", h + 0.6)


def clerestory(B, a, b, lo, z0, z1):
    """High windows between the piers, seen from the right-hand side of a -> b."""
    m = B.m
    L = math.dist(a, b)
    d = (b[0] - a[0]) / L                                    # +1 or -1: both walls run along u
    gaps = [Gap(BAY * k + 0.42, BAY * (k + 1) - 0.42, z0, z1) for k in range(6)]
    wall(B, a, b, lo, BCEIL, SEA, gaps=gaps, stop=False)
    n = d                                                    # the wall's back lies at +v when it runs along +u
    for g in gaps:
        p, q = a[0] + d * g.s0, a[0] + d * g.s1
        v = a[1] + n * 0.14
        m.upright((p, v), (q, v), z0, z1, ("skywell", "#dbe8f3"))
        k = 5
        for i in range(1, k):
            u = p + (q - p) * i / k
            m.box(u - 0.03, v - 0.05, z0, u + 0.03, v + 0.05, z1, ("alu", "#8d9896"), skip="TB")
        B.window(((p + q) / 2, a[1] + n * 0.02, (z0 + z1) / 2), (0, -n, 0), abs(q - p), z1 - z0, 0.42)
    B.stop(a, b, lo, BCEIL)


def roof(B):
    """White fields across the room, dark slots between them with green beams, black pipes, spotlights; two trusses along it."""
    m = B.m
    slot, n = 1.0, 7
    w = (BU1 - BU0 - slot * (n - 1)) / n
    hi = BCEIL + 0.50
    black = ("powder", "#1c1e1f")
    for i in range(n):
        u0 = BU0 + (w + slot) * i
        u1 = u0 + w
        m.flat(rect(u0, BV0, u1, BV1), BCEIL, "gypsum", up=False)
        for k in range(4):                                  # air outlets and round loudspeakers
            v = BV0 + (BV1 - BV0) * (k + 0.5) / 4
            m.box(u0 + w * 0.36 - 0.3, v - 0.2, BCEIL - 0.012, u0 + w * 0.36 + 0.3, v + 0.2, BCEIL, ("satin", "#b9bcba"), skip="T")
            m.cyl((u0 + w * 0.68, v + 1.4, BCEIL), (u0 + w * 0.68, v + 1.4, BCEIL - 0.012), 0.17, ("satin", "#a9acaa"), 14, caps=True)
        if i == n - 1:
            continue
        a, b, c = u1, u1 + slot, u1 + slot / 2
        m.upright((a, BV0), (a, BV1), BCEIL, hi, "gypsum")                 # seen from the slot
        m.upright((b, BV1), (b, BV0), BCEIL, hi, "gypsum")
        m.upright((b, BV0), (a, BV0), BCEIL, hi, "gypsum")
        m.upright((a, BV1), (b, BV1), BCEIL, hi, "gypsum")
        m.flat(rect(a, BV0, b, BV1), hi, ("satin", "#141b1b"), up=False)
        m.box(c - 0.12, BV0, BCEIL + 0.02, c + 0.12, BV1, BCEIL + 0.34, ("satin", "#3f7a68"), skip="SN")
        m.tube([(c + 0.30, BV0, BCEIL - 0.16), (c + 0.30, BV1, BCEIL - 0.16)], 0.024, black, 6)
        k = 8
        for j in range(k):
            v = BV0 + (BV1 - BV0) * (j + 0.5) / k
            m.cyl((c - 0.30, v, BCEIL + 0.30), (c - 0.30, v, BCEIL + 0.04), 0.13, ("satin", "#e7e6e0"), 12)
            m.cyl((c - 0.30, v, BCEIL + 0.06), (c - 0.30, v, BCEIL + 0.055), 0.125, "lamp", 12, caps=True)
            B.light("down", (c - 0.30, v, BCEIL - 0.05), 6200, 3300)
            if (i + j) % 3 != 1:                             # a spotlight on the pipe, turned somewhere
                t = 0.7 * math.sin(i * 2.1 + j * 1.3)
                p = (c + 0.30, v + 0.9, BCEIL - 0.30)
                q = (p[0] + 0.10 * t, p[1] + 0.16 * math.cos(3 * t + j), p[2] - 0.20)
                m.cyl(p, q, 0.075, black, 8, r2=0.095, caps=True)
                m.box(p[0] - 0.012, p[1] - 0.012, p[2], p[0] + 0.012, p[1] + 0.012, BCEIL - 0.16, black, skip="TB")
    alu = ("alu", "#c3c7c9")
    for v in (4.6, 15.4):
        z, r = BCEIL - 0.62, 0.16
        for y, dz in ((-r, r), (r, r), (0.0, -r)):
            m.tube([(BU0 + 3.0, v + y, z + dz), (BU1 - 3.0, v + y, z + dz)], 0.025, alu, 6)
        step, u, side = 0.62, BU0 + 3.0, 0
        while u < BU1 - 3.0 - step:
            for y in (-r, r):
                p, q = (u, v + y, z + r), (u + step, v, z - r)
                if side: p, q = (u, v, z - r), (u + step, v + y, z + r)
                m.bar(p, q, 0.016, 0.016, alu, caps=False)
            u, side = u + step, 1 - side
        for k in range(6):                                  # hangers
            u = BU0 + 4.5 + (BU1 - BU0 - 9.0) * k / 5
            m.box(u - 0.008, v - 0.008, z + r, u + 0.008, v + 0.008, BCEIL, black, skip="TB")


def stage(B):
    m, h, top = B.m, UP, UP + 0.60
    u0, u1, v0, v1 = BU0 + 0.03, -67.4, 5.0, 15.0
    m.box(u0, v0, h, u1, v1, top, ("fabric", "#17181a"), skip="BWT")
    m.flat(rect(u0, v0, u1, v1), top, ("carpet", "#43464a"))
    m.box(u1 - 0.03, v0, top - 0.04, u1 + 0.01, v1, top + 0.004, ("alu", "#8d9294"), skip="BW")
    B.walk("stage", rect(u0, v0, u1, v1), top, feel="wood")
    B.block(rect(u0, v0, u1, v1), h, top - 0.05)
    for v in (v0 + 1.1, v1 - 1.1):                           # two steps up at the front
        for i in range(2):
            m.box(u1, v - 0.7, h, u1 + 0.32 * (2 - i), v + 0.7, h + 0.2 * (i + 1), ("carpet", "#43464a"), skip="BW")
            B.walk("stage.step.%d.%d" % (v, i), rect(u1 + (0.32 if i == 0 else 0.0) - 0.02, v - 0.7, u1 + 0.32 * (2 - i), v + 0.7), h + 0.2 * (i + 1), feel="wood")
    B.prop("lectern", -69.0, 13.0, top, 0)
    for i in range(4):
        B.prop("chair_sled", -70.9, 6.6 + 0.75 * i, top, 0, 1)
    a, b, z0, z1 = 7.2, 12.8, h + 1.9, h + 5.05                             # projection screen
    x = BU0 + 0.05
    m.box(BU0, a - 0.08, z0 - 0.08, x, b + 0.08, z1 + 0.35, ("satin", "#1b1d1e"), skip="W")
    m.upright((x + 0.004, a), (x + 0.004, b), z0, z1, ("satin", "#f1f2f0"))


# ----------------------------------------------------------------------------------------------------- meeting room
def meeting(B):
    B.zone("meeting3", sees=["link", "upper"])
    B.on("upper")
    m = B.m
    h, top = UP, UP + 2.95
    u0, v0, u1, v1 = 6.05, -7.10, 16.0, 2.65
    r = rect(u0, v0, u1, v1)
    m.flat(r, h, ("carpet", "#8a8f86"))
    for i in range(9):                                      # woven bands in the carpet
        a = v0 + (v1 - v0) * (i + 0.2) / 9
        m.flat(rect(u0, a, u1, a + 0.28 + 0.1 * (i % 3)), h + 0.0015, ("carpet", ("#6b7885", "#a39a7c", "#59636c")[i % 3]), grain=(1, 0, 0))
    B.walk("meeting3", r, h, feel="carpet")
    B.walk("meeting3.door", rect(5.85, -3.10, u0 + 0.05, -1.20), h)
    m.flat(rect(5.90, -3.10, u0, -1.20), h, "steel")
    m.flat(r, top, "acoustic", up=False)
    beige = ("paint", "#d8cfb8")
    wall(B, (u0, v0), (u0, v1), h, top, ("paint", "#c9c8bd"), gaps=[Gap(-3.10 - v0, -1.20 - v0, h, h + 2.14)], base=BASE, reveal=False)
    exit_sign(B, u0 + 0.15, -2.15, h + 2.72, 0)
    for a, b in (((u0, v1), (u1, v1)), ((u1, v0), (u0, v0))):              # movable walls in panels
        wall(B, a, b, h, top, ("satin", "#8f8771"), base=BASE)
        d, y = (1, -0.012) if b[0] > a[0] else (-1, 0.012)
        for i in range(8):
            w = (u1 - u0) / 8
            m.upright((a[0] + d * (w * i + 0.006), a[1] + y), (a[0] + d * (w * (i + 1) - 0.006), a[1] + y), h + 0.1, top - 0.04, beige)
    wall(B, (u1, v1), (u1, v0), h, top, ("paint", "#4c4f50"), base=BASE)
    m.box(u1 - 0.55, v0 + 1.0, h, u1, v1 - 1.0, h + 0.84, ("laminate", "#5a5d60"), skip="BE", top=("solidstone", "#eeeeea"))
    B.block(rect(u1 - 0.55, v0 + 1.0, u1, v1 - 1.0), h, h + 0.86)
    c = (v0 + v1) / 2
    m.box(u1 - 0.05, c - 1.42, h + 1.08, u1, c + 1.42, h + 2.78, ("satin", "#1b1d1e"), skip="E")
    m.upright((u1 - 0.052, c + 1.36), (u1 - 0.052, c - 1.36), h + 1.14, h + 2.70, ("satin", "#f1f2f0"))
    m.box(10.6, c - 0.18, top - 0.30, 10.95, c + 0.18, top - 0.16, ("plastic", "#e4e4e0"))                  # projector
    m.box(10.76, c - 0.015, top - 0.16, 10.79, c + 0.015, top, ("powder", "#d9d8d2"), skip="TB")
    for i in range(5):
        for j in range(9):
            B.prop("chair_shell", 7.9 + 1.24 * i, v0 + 1.25 + 0.60 * j + (0.9 if j > 4 else 0.0), h, 0, 5)
    B.prop("table_study", 14.6, c, h, 90)
    for u in (8.0, 11.0, 14.0):
        for v in (v0 + 1.9, c, v1 - 1.9):
            strip_light(B, (u - 0.6, v, top - 0.01), (u + 0.6, v, top - 0.01), r=0.05, lm=2700, k=3700)
    B.room("meeting3", "meeting", r, h, top, "Meeting Room 3", level="upper", seats=45)
