"""Union Square, the food court behind the curved glass, and the west lobby. The outline, the restroom block, the lift alcove and
the wall of the nook are on the floor plan. The counters were never photographed: their row along the north wall is known [OSM, plan],
how they look is invented, and so are the names over them. White columns, white chairs, round grey tables, the banded floor and the
lime-green doorway come from the photos of the link that look in here."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, door_shut, downlight, railing, strip_light, wall
from . import facts as F
from .common import *
from .link import CEIL as LINK_CEIL, DROP, glass_line

H, W = F.SQUARE, F.WEST
CEIL = 3.55
SPLIT, FLAT = -72.0, -82.0                                  # the floor slopes 1:21 between these two
NORTH, FRONT, BACK = 24.60, 20.30, 22.70                    # building side, front and rear of the counters
SHAFT = (-30.50, 10.55)
LIME = ("satin", "#a5c33a")
WC = ((-76.40, -2.10), (-71.80, 6.40), (-78.60, 12.30))
STATIONS = [("grill", -59.6, 1, "#7d2f22"), ("pizza", -51.6, 0, "#5d6b3a"), ("noodles", -43.6, 2, "#2f4a5a"), ("salads", -36.9, 0, "#4c6a48")]


def build(B):
    square(B)
    west(B)


def cloth(B, u, v, h, turn, tint=0, n=4, item="table_round"):
    B.prop(item, u, v, h, turn)
    k = int(abs(u) * 7 + abs(v) * 13)
    for i in range(n):
        a = math.radians(turn + 360 * i / n + (8 if (i + k) % 2 else -6))
        r = 0.84 + 0.06 * ((i * 3 + k) % 3) + (0.22 if (k + i) % 11 == 0 else 0)          # one chair in eleven was not pushed back in
        B.prop("chair_shell", u + math.cos(a) * r, v + math.sin(a) * r, h, math.degrees(a) + 180 + (11 if (i + k) % 5 == 0 else -4), tint)


def square(B):
    B.zone("square", sees=["link", "west"], first=True)
    B.on("ground")
    m = B.m
    south = glass_line(SPLIT, DROP, 16, 0.22)
    ring = south + [(DROP, SHAFT[1]), SHAFT, (SHAFT[0], FRONT), (-65.70, FRONT), (-65.70, 12.30), (SPLIT + 0.2, 12.30), (SPLIT + 0.2, -2.10), (SPLIT, -2.10)]
    wing_floor(B, ring, H)
    B.walk("square", south + [(DROP, SHAFT[1]), SHAFT, (SHAFT[0], FRONT + 0.2), (-65.70, FRONT + 0.2), (-65.70, 12.30), (SPLIT + 0.2, 12.30), (SPLIT + 0.2, -2.10), (SPLIT - 0.05, -2.10), (SPLIT - 0.05, south[0][1])], H)
    ceiling(B, glass_line(SPLIT, -20.0, 16, 0.05) + [(-20.0, SHAFT[1]), SHAFT, (SHAFT[0], NORTH), (-73.8, NORTH), (-73.8, 12.45), (SPLIT + 0.2, 12.45), (SPLIT + 0.2, -2.10), (SPLIT, -2.10)], CEIL)
    m.upright((-20.0, F.arc_w(-20.0)), (-20.0, SHAFT[1]), CEIL, LINK_CEIL + 0.02, WHITE)     # step up to the ceiling of the link
    # east end, north side
    wall(B, (-21.95, SHAFT[1]), (DROP, SHAFT[1]), H, CEIL, WHITE, gaps=[Gap(0.35, 1.95, H, H + 2.3)], base=BASE)
    door_shut(B, "square.stairs", (-21.60, SHAFT[1]), (-20.0, SHAFT[1]), H, 2.3, "stair.e", "square", "Stairs", surf=("laminate", "#e8e6de"), vision=(0.14, 0.9, 1.9))
    for a, b, z0, z1 in ((-21.95, -21.60, H, H + 2.65), (-20.0, -19.66, H, H + 2.65), (-21.95, -19.66, H + 2.3, H + 2.65)):       # lime-green frame
        m.box(a, SHAFT[1] - 0.16, z0, b, SHAFT[1] - 0.002, z1, LIME, skip="N")
    wall(B, SHAFT, (-21.95, SHAFT[1]), H, CEIL, WHITE, base=BASE)
    m.picture("square", (-29.6, SHAFT[1] - 0.02), (-24.2, SHAFT[1] - 0.02), 1.75, 2.35)
    wall(B, (SHAFT[0], NORTH), SHAFT, H, CEIL, WHITE, base=BASE)
    counters(B)
    nook(B)
    # restroom block seen from the hall
    wall(B, (WC[1][0], -2.10), (WC[1][0], 12.30), H, CEIL, ("satin", "#4d6b80"), base=BASE)
    slot_light(B, (WC[1][0] + 0.5, -1.9, CEIL), (WC[1][0] + 0.5, 12.1, CEIL), 0.08, 1900, 3500)
    m.picture("map", (WC[1][0] + 0.02, 4.0), (WC[1][0] + 0.02, 5.2), H + 0.85, H + 2.45)
    # columns, pendants, seats
    cols = [(-64.4, -1.5), (-54.65, -2.4), (-44.9, -3.6), (-35.15, -5.4), (-64.4, 8.2), (-54.65, 8.2), (-44.9, 8.2), (-35.15, 8.2), (-25.4, 2.6)]
    for u, v in cols:
        column(B, u, v, H, CEIL, 0.60)
    taken = [(u - 0.5, v - 0.5, u + 0.5, v + 0.5) for u, v in cols]
    n = 0
    for i in range(16):
        u = -68.9 + 2.95 * i
        if u > -23.5:
            break
        for j in range(6):
            v = F.arc_w(u) + 2.9 + 2.95 * j + (0.5 if i % 2 else 0)
            if v > 15.2 or (u > -31.8 and v > 8.6) or any(a - 1.0 < u < c + 1.0 and b - 1.0 < v < d + 1.0 for a, b, c, d in taken):
                continue
            if any(abs(u - d) < 2.6 for d in (-64.65, -55.2, -45.85, -36.65)) and j == 0:   # way in from the terrace
                continue
            if u > -26.5 and -7 < v < 3.6:                   # foot of the steps
                continue
            if (i * 7 + j * 3) % 13 == 4:                    # a gap in the rows now and then
                continue
            n += 1
            if (i + 2 * j) % 7 == 3:
                B.prop("table_high", u, v, H, 12 * i)
                for a in (20, 140, 260):
                    B.prop("stool_high", u + 0.72 * math.cos(math.radians(a + i)), v + 0.72 * math.sin(math.radians(a + i)), H, a + i + 180)
            else:
                cloth(B, u, v, H, (i * 29 + j * 47) % 90, 0)
            if j % 2 == 1 and i % 2 == 0:
                B.prop("globe_pendant", u, v, CEIL, 0)
    for k in range(4):                                       # thin lines of light over the way to the counters
        u = -58.8 + 7.6 * k
        strip_light(B, (u - 2.6, 17.4, CEIL - 0.03), (u + 2.6, 17.4, CEIL - 0.03), r=0.05, lm=2600, k=3500)
    spots_grid(B, -70.5, -4.0, -32.0, 15.8, CEIL, 4.4, 4.4, lm=1500, skip=[(-70.5, -12, -66, -3)])
    spots_grid(B, -30.0, -12.0, -21.0, 9.5, CEIL, 4.2, 4.2, lm=1500)
    for i in range(12):                                      # along the glass
        u = -69.5 + 3.7 * i
        for o in (1.7, 5.4) if F.arc_w(u) < -9.0 else (1.7,):
            downlight(B, u, F.arc_w(u) + o, CEIL, 0.15, 1700, 3400, square=False)
    for u in (-48.3, -61.7, -32.0):
        B.prop("bin_grey", u, 16.0, H, 270)
        B.prop("bin_grey", u + 0.62, 16.0, H, 270)
    B.prop("planter", -31.0, 11.2, H, 0)
    B.prop("planter", -23.2, 9.9, H, 0)
    B.prop("poster_stand", -26.8, 9.6, H, 270)
    exit_sign(B, -24.0, -1.6, CEIL - 0.02, 0)
    for i in range(6):
        u = -67.5 + 8.6 * i
        n_ = (u - F.W_C[0], F.arc_w(u) - F.W_C[1])
        k = math.hypot(*n_)
        B.window((u, F.arc_w(u) + 0.12, 1.5), (n_[0] / k, n_[1] / k, 0), 8.2, 3.7, 0.55)
    B.room("square", "dining", ring, H, CEIL, "Union Square", level="ground", seats=4 * n)


def counters(B):
    """Four kitchens behind one long front along the north side."""
    m = B.m
    left, right = -65.70, SHAFT[0]
    x = left
    for name, u, tint, tile in STATIONS + [(None, right, 0, None)]:
        end = u if name else right
        if end - x > 0.05:                                  # white pier between two openings
            wall(B, (x, FRONT - 0.05), (end, FRONT - 0.05), H, CEIL, WHITE, base=BASE)
        if not name:
            break
        w = 6.0
        a, b = u, u + w
        x = b
        head = H + 2.62
        m.upright((a, FRONT - 0.25), (b, FRONT - 0.25), head, CEIL, ("satin", "#22313f"))
        m.face([(a, FRONT - 0.25, head), (b, FRONT - 0.25, head), (b, FRONT + 0.2, head), (a, FRONT + 0.2, head)][::-1], ("satin", "#22313f"))
        m.upright((b, FRONT + 0.2), (a, FRONT + 0.2), head, CEIL, ("satin", "#22313f"))
        for s, q in ((a, 1), (b, -1)):
            p = [(s, FRONT - 0.25), (s, FRONT + 0.2)]
            m.upright(*(p[::-1] if q > 0 else p), head, CEIL, ("satin", "#22313f"))
        B.stop((a, FRONT - 0.05), (b, FRONT - 0.05), head, CEIL)
        m.picture(name, (a + 1.0, FRONT - 0.27), (b - 1.0, FRONT - 0.27), head + 0.2, CEIL - 0.2)
        # kitchen behind
        m.flat(rect(a, FRONT, b, BACK), H, ("rubber", "#6b6a66"))
        t = ("tile", tile) if has("tile") else ("backglass", tile)
        m.upright((a, BACK), (b, BACK), H, CEIL, t)
        m.upright((a, FRONT), (a, BACK), H, CEIL, WHITE)
        m.upright((b, BACK), (b, FRONT), H, CEIL, WHITE)
        for p, q in (((a, BACK), (b, BACK)), ((a, FRONT), (a, BACK)), ((b, BACK), (b, FRONT))):
            B.stop(p, q, H - 0.3, CEIL)
        m.box(a + 0.1, BACK - 0.70, H, b - 1.7, BACK - 0.02, H + 0.92, ("steel", "#b9bcbd"), skip="BN")
        m.box(a + 0.5, BACK - 1.05, H + 2.05, b - 2.1, BACK - 0.02, H + 2.55, ("steel", "#c3c6c7"), skip="N")
        B.block(rect(a + 0.1, BACK - 0.70, b - 1.7, BACK), H, H + 0.92)
        m.box(b - 1.3, BACK - 0.75, H, b - 0.2, BACK - 0.02, H + 2.0, ("steel", "#aeb2b4"), skip="BN")
        B.block(rect(b - 1.3, BACK - 0.75, b - 0.2, BACK), H, H + 2.0)
        for i in range(3):
            B.prop("counter_food", a + 0.75 + 1.5 * i, FRONT + 0.42, H, 270, tint)
            B.prop("menu_%d" % (i % 3 + 1), a + 1.05 + 1.95 * i, BACK - 1.12, H + 2.62, 270)
        till = len(B.props.get("counter_plain", []))
        B.prop("counter_plain", a + 5.25, FRONT + 0.42, H, 270, (1, 1, 3, 1)[tint])
        for i in range(1, 6):                                # the line for the till bends along the counters
            B.spot("line.%s.%d" % (name, i), "queue", a + 5.25 + 0.05 * i, FRONT - 0.42 - 0.8 * i, 90, "square", H, of="counter_plain.%d.0" % till, n=i)
        B.room("kitchen." + name, "service", rect(a, FRONT, b, BACK), H, CEIL, level="ground")
        B.walk("kitchen." + name, rect(a, FRONT, b, BACK), H)
        for i in range(2):
            B.light("panel", (a + 1.6 + 2.8 * i, FRONT + 1.4, CEIL - 0.06), 3200, 4000)
            m.flat(rect(a + 1.0 + 2.8 * i, FRONT + 1.25, a + 2.2 + 2.8 * i, FRONT + 1.55), CEIL - 0.004, "lamp_soft", up=False)


def has(name):
    from ..kit import surfaces
    return any(s["id"] == name if isinstance(s, dict) else s == name for s in surfaces.table())


def nook(B):
    """Coffee and a small market, west of the kitchens."""
    m = B.m
    u0, u1, v0, v1 = -73.80, -65.70, 12.45, NORTH
    r = rect(u0, v0, u1, v1)
    m.flat(r, H, "plank", grain=(1, 0, 0))
    B.walk("nook.market", rect(u0, v0, u1 + 0.05, v1), H, feel="wood")
    wall(B, (WC[1][0], 12.30), (u1 + 0.02, 12.30), H, CEIL, WHITE, base=BASE)             # south face of the stub
    wall(B, (u1 + 0.02, 12.45), (u0, 12.45), H, CEIL, WHITE, base=BASE)
    m.upright((u1 + 0.02, 12.30), (u1 + 0.02, 12.45), H, CEIL, WHITE)
    wall(B, (u0, 12.45), (u0, v1), H, CEIL, ("backglass", "#35454c"))
    wall(B, (u0, v1), (u1, v1), H, CEIL, WHITE, base=BASE)
    wall(B, (u1, v1), (u1, FRONT - 0.05), H, CEIL, WHITE, base=BASE)
    for i in range(3):
        B.prop("counter_plain", u0 + 1.95, 18.4 + 1.5 * i, H, 0, 3)
        B.prop("menu_%d" % (3 - i), u0 + 0.06, 18.0 + 1.85 * i, H + 2.35, 0)
    m.box(u0 + 0.02, 17.3, H, u0 + 0.65, 23.6, H + 0.95, ("laminate", "#8a4a2c"), skip="BW")
    m.box(u0 + 0.12, 19.3, H + 0.95, u0 + 0.60, 20.6, H + 1.42, ("steel", "#c3c6c7"), skip="B")
    B.block(rect(u0, 17.3, u0 + 0.65, 23.6), H, H + 1.2)
    m.picture("coffee", (u0 + 0.02, 18.6), (u0 + 0.02, 22.2), CEIL - 0.62, CEIL - 0.12)
    m.picture("market", (-72.6, v1 - 0.02), (-68.4, v1 - 0.02), CEIL - 0.78, CEIL - 0.18)
    till = len(B.props["counter_plain"]) - 2
    for i in range(1, 5):
        B.spot("line.coffee.%d" % i, "queue", u0 + 2.75 + 0.8 * i, 19.9, 180, "market", H, of="counter_plain.%d.0" % till, n=i)
    for j, v in enumerate((13.6, 15.3)):
        for i in range(3):
            B.prop("shelf_goods", -71.9 + 1.25 * i, v, H, 90)
    for i in range(4):
        B.prop("shelf_low", -71.6 + 1.0 * i, v1 - 0.18, H, 270)
    spots_grid(B, u0 + 0.4, v0 + 0.4, u1 - 0.4, v1 - 0.4, CEIL, 2.6, 2.8, lm=1500, k=3100)
    B.room("market", "shop", r, H, CEIL, "Coffee and market", level="ground")


def west(B):
    """The west doors on the paseo, the lift alcove and the ramped way up to Union Square."""
    B.zone("west", sees=["square", "foyer_w", "foyer"], first=True)
    B.on("ground")
    m = B.m
    slope = lambda u, v: W if u <= FLAT else H if u >= SPLIT else W + (H - W) * (u - FLAT) / (SPLIT - FLAT)
    south = glass_line(-97.15, SPLIT, 10, 0.22)
    f = 0.70                                                 # north wall of the lobby
    au0, au1, av = -81.60, WC[0][0], 6.20                    # lift alcove
    lob = glass_line(-97.15, FLAT, 6, 0.22) + [(FLAT, f), (-97.15, f)]
    way = glass_line(FLAT, SPLIT, 4, 0.22) + [(SPLIT, -2.10), (au1, -2.10), (au1, f), (FLAT, f)]
    wing_floor(B, lob, W)
    wing_floor(B, way, slope)
    sl = [FLAT, 0, W, SPLIT, 0, H]
    B.walk("west", [(-97.45, south[0][1] - 0.1), (-97.45, 2.2), (-97.15, 2.2), (-97.15, f), (FLAT + 0.05, f), (FLAT + 0.05, F.arc_w(FLAT) + 0.2)] + glass_line(-97.15, FLAT, 6, 0.2)[::-1][1:], W)
    B.walk("west.way", glass_line(FLAT, SPLIT + 0.05, 4, 0.2) + [(SPLIT + 0.05, -2.10), (au1, -2.10), (au1, f), (FLAT, f)], slope=sl)
    level = slope(-79.0, 0)
    m.face([(au0, f, slope(au0, 0)), (au1, f, slope(au1, 0)), (au1, av, level), (au0, av, level)], T_LIGHT)
    B.walk("lifts.w", rect(au0, f - 0.05, au1, av), level)
    ceiling(B, south + [(SPLIT, -2.10), (au1, -2.10), (au1, av), (au0, av), (au0, f), (-97.15, f)], CEIL)
    top = CEIL
    wall(B, (-97.15, f), (au0, f), W - 0.1, top, WHITE, gaps=[Gap(2.2, 4.1, W, W + 2.2)], base=BASE, floor=W)
    door_shut(B, "west.stairs", (-94.95, f), (-93.05, f), W, 2.2, "stair.w", "west.lobby", "Stairs", vision=(0.14, 0.9, 1.9))
    B.prop("plate_stairs", -92.6, f - 0.01, W + 1.6, 270)
    m.box(-91.9, f - 0.06, W + 0.75, -88.9, f - 0.002, W + 2.55, ("satin", "#1f4f86"), skip="N")            # directory
    m.picture("map", (-91.6, f - 0.07), (-90.0, f - 0.07), W + 0.95, W + 2.4)
    m.picture("arrows", (-87.2, f - 0.02), (-84.4, f - 0.02), W + 2.55, W + 3.35)
    wall(B, (au0, f), (au0, av), W - 0.1, top, WHITE, base=BASE, floor=level)
    wall(B, (au0, av), (au1, av), level, top, ("steel", "#c9cbc9"), gaps=[Gap(0.55, 1.75, level, level + 2.15), Gap(3.0, 4.2, level, level + 2.15)])
    for i, s in enumerate((0.55, 3.0)):
        for a, b in ((s, s + 0.595), (s + 0.605, s + 1.2)):
            m.upright((au0 + a, av + 0.08), (au0 + b, av + 0.08), level, level + 2.15, "steel")
        B.stop((au0 + s, av), (au0 + s + 1.2, av), level - 0.3, level + 2.2)
        B.doors.append(dict(id="lift.west.%d" % (i + 1), kind="shut", a=[au0 + s, av], b=[au0 + s + 1.2, av], h=level, height=2.15, level="ground", outside=None, out=[0, 1], room="lift.w", name="Lift"))
    B.prop("plate_lift", au0 + 2.4, av - 0.01, level + 1.6, 270)
    wall(B, (au1, av), (au1, -2.10), W - 0.1, top, WHITE, gaps=[Gap(1.4, 2.4, level, level + 2.14), Gap(4.2, 5.2, level, level + 2.14)], base=BASE, floor=slope(au1, 0))
    for i, s in enumerate((1.4, 4.2)):
        door_shut(B, "wc.w%d" % (i + 1), (au1, av - s), (au1, av - s - 1.0), level, 2.14, "wc.west", "west.lobby", "Restroom")
        B.prop("plate_wc", au1 - 0.01, av - s - 1.3, level + 1.6, 180)
    wall(B, (au1, -2.10), (SPLIT + 0.2, -2.10), W - 0.1, top, WHITE, base=BASE, floor=slope(-74, 0))
    # furniture of the lobby
    for i in range(2):
        B.prop("counter_plain", -85.6 + 1.5 * i, -0.75, W, 270, 3)
    for u, v, y in ((-90.6, -6.7, 80), (-89.2, -6.9, 100), (-86.0, -6.8, 85), (-84.6, -6.8, 95)):
        B.prop("lounge_round", u, v, W, y, 3)
    for u in (-89.9, -85.3):
        B.prop("table_low", u, -7.0, W, 0)
    B.prop("planter", -96.6, -7.3, W, 0)
    B.prop("planter", -82.4, 0.2, W, 0)
    B.prop("bin_grey", -96.0, 0.35, W, 270)
    B.prop("poster_stand", -88.2, -0.1, W, 250)
    B.prop("sofa_low", -74.4, -2.6, slope(-74.4, 0) + 0.02, 270, 0)
    spots_grid(B, -96.4, -7.0, -73.0, -0.4, CEIL, 3.3, 3.2, lm=1700)
    spots_grid(B, au0 + 0.3, f + 0.3, au1 - 0.3, av - 0.3, CEIL, 2.5, 2.6, lm=1100)
    exit_sign(B, -95.8, -4.1, CEIL - 0.02, 0)
    for u in (-93.0, -84.8, -76.6):
        B.window((u, F.arc_w(u) + 0.12, 1.3), (0, 1, 0), 7.8, 4.0, 0.55)
    B.window((-97.2, -2.9, 1.3), (1, 0, 0), 9.6, 4.0, 0.55)
    B.room("west.lobby", "lobby", south + [(SPLIT, -2.10), (au1, -2.10), (au1, av), (au0, av), (au0, f), (-97.15, f)], W, CEIL, "West lobby", level="ground")
