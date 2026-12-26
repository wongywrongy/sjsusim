"""Union Square at final quality. Outline, columns, doors, stairs and floor heights are the base file's (../square.py); the ten
stalls, the ceiling, the walls' small things and the seats are new. `west()` stays in the base file."""
import math

from .. import facts as F
from ..common import *
from ..link import CEIL as LINK_CEIL, DROP, glass_line
from ..square import BACK, CEIL, FRONT, LIME, NORTH, SHAFT, SPLIT, WC
from ...kit.furniture import BLACK, CHROME
from ...kit.mesh import rect
from ...kit.parts import Gap, cable_tray, door_shut, downlight, pipe_run, slot_light, wall
from . import art, layout, stalls  # noqa: F401
from .shops import SHOPS

H = F.SQUARE
DECK = 4.42                                                 # underside of the floor above, seen where the ceiling is open
RECESS_N = 9.45
BAND = ("satin", "#4d6b80")
DUCT = ("steel", "#c2c6c8")
STEEL, STEEL_D = stalls.STEEL, stalls.STEEL_D


def recess():
    return glass_line(-70.4, -28.4, 12, 2.3) + [(-28.4, RECESS_N), (-70.4, RECESS_N)]


def square(B):
    B.zone("square", sees=["link", "west"], first=True)
    B.on("ground")
    m = B.m
    south = glass_line(SPLIT, DROP, 16, 0.22)
    ring = south + [(DROP, SHAFT[1]), SHAFT, (SHAFT[0], FRONT), (-65.70, FRONT), (-65.70, 12.30), (SPLIT + 0.2, 12.30), (SPLIT + 0.2, -2.10), (SPLIT, -2.10)]
    wing_floor(B, ring, H)
    B.walk("square", south + [(DROP, SHAFT[1]), SHAFT, (SHAFT[0], FRONT + 0.2), (-65.70, FRONT + 0.2), (-65.70, 12.30), (SPLIT + 0.2, 12.30), (SPLIT + 0.2, -2.10), (SPLIT - 0.05, -2.10), (SPLIT - 0.05, south[0][1])], H)
    ring_c = glass_line(SPLIT, -20.0, 16, 0.05) + [(-20.0, SHAFT[1]), SHAFT, (SHAFT[0], FRONT), (-65.72, FRONT), (-65.72, NORTH), (-73.8, NORTH), (-73.8, 12.45), (SPLIT + 0.2, 12.45), (SPLIT + 0.2, -2.10), (SPLIT, -2.10)]
    ceiling(B, ring_c, CEIL, holes=[recess()], surf="ceil_tile")
    m.upright((-20.0, F.arc_w(-20.0)), (-20.0, SHAFT[1]), CEIL, LINK_CEIL + 0.02, WHITE)     # step up to the ceiling of the link
    overhead(B)
    # east end, north side
    wall(B, (-21.95, SHAFT[1]), (DROP, SHAFT[1]), H, CEIL, WHITE, gaps=[Gap(0.35, 1.95, H, H + 2.3)], base=BASE)
    door_shut(B, "square.stairs", (-21.60, SHAFT[1]), (-20.0, SHAFT[1]), H, 2.3, "stair.e", "square", "Stairs", surf=("laminate", "#e8e6de"), vision=(0.14, 0.9, 1.9))
    for a, b, z0, z1 in ((-21.95, -21.60, H, H + 2.65), (-20.0, -19.66, H, H + 2.65), (-21.95, -19.66, H + 2.3, H + 2.65)):       # lime-green frame
        m.box(a, SHAFT[1] - 0.16, z0, b, SHAFT[1] - 0.002, z1, LIME, skip="N")
    wall(B, SHAFT, (-21.95, SHAFT[1]), H, CEIL, WHITE, base=BASE)
    wall(B, (SHAFT[0], NORTH), SHAFT, H, CEIL, WHITE, base=BASE)
    m.picture("w.square", (-26.2, SHAFT[1] - 0.02), (-22.3, SHAFT[1] - 0.02), H + 2.45, H + 3.15)
    # the stalls and their rooms (listed before the hall, so that somebody behind a counter is in the kitchen)
    S = B.stalls = stalls.build(B, H)
    for id, L in S.items():
        if id != "coffee":
            shop_room(B, id, L)
    fronts(B, S)
    wall(B, (WC[1][0], -2.10), (WC[1][0], 12.30), H, CEIL, ("satin", "#4d6b80"), base=BASE)
    for a, b in ((-1.9, 4.3), (9.5, 12.1)):
        slot_light(B, (WC[1][0] + 0.5, a, CEIL), (WC[1][0] + 0.5, b, CEIL), 0.08, 1900 * (b - a) / 14, 3500)
    nook(B, S["coffee"])
    for u, v in layout.COLS:
        open_ = v < RECESS_N and -70 < u < -28.6
        column(B, u, v, H, DECK if open_ else CEIL, 0.60)
        q = rect(u - 0.3, v - 0.3, u + 0.3, v + 0.3)
        for k in range(4):
            dado(B, q[k], q[(k + 1) % 4])
    # floor
    hall = layout.Hall(B, H)
    layout.clearances(hall, S)
    layout.lines(hall, S)
    services(B, hall)
    T = layout.seating(hall)
    layout.clutter(hall, T)
    layout.floor_marks(hall)
    walls(B, hall)
    exit_sign(B, -24.0, -1.6, CEIL - 0.02, 0)
    exit_sign(B, -70.6, -4.6, CEIL - 0.02, 0)
    for u in (-64.65, -45.85):
        exit_sign(B, u, F.arc_w(u) + 1.6, CEIL - 0.02, 90)
    for i in range(6):
        u = -67.5 + 8.6 * i
        n_ = (u - F.W_C[0], F.arc_w(u) - F.W_C[1])
        k = math.hypot(*n_)
        B.window((u, F.arc_w(u) + 0.12, 1.5), (n_[0] / k, n_[1] / k, 0), 8.2, 3.7, 0.55)
    B.room("square", "dining", ring, H, DECK + 0.05, "Union Square", level="ground", seats=hall.seats)
    lost = hall.lost((-55.0, 11.0))
    if lost:
        print("  can't be reached:", len(lost), lost[:14])
    print("  seats %d, tables %d, in line %s" % (hall.seats, len(hall.tables), hall.lines))
    B.corner = dict(hall=hall, stalls=S)


def dado(B, a, b, guard=True):
    """What a white wall gets in a place like this: a painted band against chair backs with a pale line on it, steel corner
    guards, and the dark smear of mops and shoes at its foot. All flat: a few sheets millimetres in front of the wall."""
    m = B.m
    L = math.dist(a, b)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    P = lambda s, o: (a[0] + d[0] * s + d[1] * o, a[1] + d[1] * s - d[0] * o)
    m.upright(P(0, 0.003), P(L, 0.003), H + 0.1, H + 1.02, BAND)
    m.upright(P(0, 0.003), P(L, 0.003), H + 1.05, H + 1.075, BAND)
    if guard:
        for s in (0, L - 0.05):
            m.upright(P(s, 0.006), P(s + 0.05, 0.006), H + 0.1, H + 1.35, ("steel", "#b9bcbd"))
    n = max(1, round(L / 1.8))
    for i in range(n):
        m.picture("m.grime", P(L * i / n, 0.013), P(L * (i + 1) / n, 0.013), H + 0.1, H + 0.62, fit=False)


def shop_room(B, id, L):
    ring = [L.p(*q) for q in rect(0, 0, L.w, L.d)]
    B.room("stall." + id, "service", ring, H, CEIL, SHOPS[id]["name"], level="ground")
    if id in ("taco", "wok", "halal", "chicken", "burger", "bento"):
        B.walk("stall." + id, [L.p(*q) for q in rect(-0.0, -0.05, L.w, L.d)], H)


def fronts(B, S):
    """White piers between the stalls, and the outsides of the three that stand free."""
    m = B.m
    x = -65.70
    row = [S[s] for s in ("taco", "wok", "halal", "chicken", "burger", "bento")]
    for k, L in enumerate(row + [None]):
        a = L.at[0] if L else SHAFT[0]
        if a - x > 0.02:
            wall(B, (x, FRONT - 0.06), (a, FRONT - 0.06), H, CEIL, WHITE, base=BASE)
            if L is None or k:                               # the pier stands as far out as the signs
                m.box(x, FRONT - 0.32, H + 3.12, a, FRONT - 0.06, CEIL, WHITE, skip="TN")
            dado(B, (x, FRONT - 0.06), (a, FRONT - 0.06))
        x = a + L.w if L else a
    def ends(L, a, b, lo=0.0):
        """Outside of a stall's side wall: a box from the front edge to the back, seen from the hall."""
        for x0, x1 in (a, b):
            q = [L.p(x0, lo), L.p(x1, lo), L.p(x1, L.d), L.p(x0, L.d)]
            for i in range(4):
                p, r = q[i], q[(i + 1) % 4]
                if math.dist(p, r) > 0.01:
                    m.upright(p, r, H, CEIL, WHITE)
            B.block(q, H - 0.2, CEIL)
            for i in (0, 1, 3):
                p, r = q[i], q[(i + 1) % 4]
                d = ((r[0] - p[0]), (r[1] - p[1]))
                k = math.hypot(*d) or 1
                o = (d[1] / k * 0.008, -d[0] / k * 0.008)
                m.upright((p[0] + o[0], p[1] + o[1]), (r[0] + o[0], r[1] + o[1]), H, H + 0.1, BASE[0])
                if k > 0.3:
                    dado(B, p, r)
    ends(S["subs"], (-0.12, 0.0), (S["subs"].w, S["subs"].w + 0.75), -0.0)
    ends(S["boba"], (-0.12, 0.0), (S["boba"].w, S["boba"].w + 0.12))
    ends(S["poke"], (-0.12, 0.0), (S["poke"].w, S["poke"].w + 0.12))


# ------------------------------------------------------------------------------------------------------- overhead
def overhead(B):
    """Open ceiling over the seats: ribbed deck, ducts, sprinkler main, cable trays, lines of cool light. Tiles everywhere else."""
    m = B.m
    R = recess()
    m.flat(R, DECK, ("corrugated", "#9fa2a1"), up=False, grain=(0, 1, 0))
    k = len(R)
    for i in range(k):
        a, b = R[i], R[(i + 1) % k]
        m.upright(b, a, CEIL, DECK, ("paint", "#d5d2c9"))
    for u in (-59.8, -50.0, -40.2, -31.0):                   # beams across
        m.box(u - 0.11, F.arc_w(u) + 2.3, DECK - 0.26, u + 0.11, RECESS_N, DECK, ("satin", "#8b8f90"), skip="TNS")
    y, r = 5.35, 0.27
    z = DECK - 0.26 - r - 0.03
    m.cyl((-70.3, y, z), (-29.0, y, z), r, DUCT, 16)          # main duct with rings, outlets and branches
    m.cyl((-29.0, y, z), (-28.5, y, z), r, DUCT, 16, caps=True)
    for i in range(23):
        u = -69.5 + 1.8 * i
        m.cyl((u - 0.02, y, z), (u + 0.02, y, z), r + 0.012, ("steel", "#a9adaf"), 16)
        if i % 3 == 1:
            m.box(u + 0.6, y - 0.13, z - r - 0.015, u + 1.2, y + 0.13, z - r + 0.03, ("satin", "#d5d7d6"), skip="T")
            for j in range(5):
                m.box(u + 0.62, y - 0.11 + 0.05 * j, z - r - 0.02, u + 1.18, y - 0.095 + 0.05 * j, z - r - 0.012, ("satin", "#4c5052"), skip="T")
        if i % 4 == 2:
            for s in (-1, 1):
                m.cyl((u, y + s * r, z), (u, y + s * r, DECK), 0.006, BLACK, 4)
    for u in (-64.6, -52.4, -42.9, -33.6):
        v1 = F.arc_w(u) + 3.0
        m.cyl((u, y - 0.2, z), (u, v1, z), 0.17, DUCT, 12, caps=True)
        for v in (v1 + 0.6, (v1 + y) / 2):
            m.box(u - 0.12, v - 0.3, z - 0.185, u + 0.12, v + 0.3, z - 0.14, ("satin", "#d5d7d6"), skip="T")
    red, pale = ("satin", "#8a3a33"), ("satin", "#a3a5a3")
    pipe_run(B, [(-70.2, 7.3, DECK - 0.33), (-28.6, 7.3, DECK - 0.33)], 0.038, red)
    for i in range(14):                                      # sprinkler branches
        u = -68.9 + 3.05 * i
        v1 = F.arc_w(u) + 2.7
        m.cyl((u, 7.3, DECK - 0.31), (u, v1, DECK - 0.31), 0.014, pale, 5)
        for j in range(int((7.0 - v1) / 3.4)):
            v = 6.0 - 3.4 * j
            m.cyl((u, v, DECK - 0.31), (u, v, DECK - 0.42), 0.010, pale, 4)
            B.prop("fc_sprinkler", u, v, DECK - 0.42, 0)
    cable_tray(B, (-70.0, 8.5, DECK - 0.36), (-28.8, 8.5, DECK - 0.36), 0.36, rung=0.6)
    for o in (-0.1, 0.0, 0.09):
        m.tube([(-70, 8.5 + o, DECK - 0.38), (-55, 8.5 + o * 0.6, DECK - 0.37), (-41, 8.5 + o, DECK - 0.38), (-28.9, 8.5 + o * 0.5, DECK - 0.38)], 0.014, ("rubber", "#2b3a4a" if o else "#1d1e20"), 5)
    pipe_run(B, [(-70.2, 2.2, DECK - 0.16), (-50, 2.2, DECK - 0.16), (-50, 2.35, DECK - 0.16), (-28.6, 2.35, DECK - 0.16)], 0.025, ("powder", "#b9bcb9"))
    # cool light over the seats
    n = 0
    for i in range(10):
        u = -68.0 + 4.12 * i
        for j in range(6):
            v = 7.55 - 3.5 * j                               # the row by the lower ceiling keeps off its edge
            x = u + (0.6 if j % 2 else 0)
            if v - 1.3 < F.arc_w(u) + 2.6 or any(abs(x - a) < 0.8 and abs(v - b) < 1.9 for a, b in layout.COLS):
                continue
            B.prop("fc_linear", x, v, DECK - 0.36, 0)
            n += 1
    # warm shades over the booths and round tables
    for v in (2.72, 4.74, 6.76, 8.78):
        for u in (-58.84, -60.56):
            B.prop("fc_pendant", u, v, CEIL, 0, 1 if u < -59.7 else 2)
    # tiles: air outlets, speakers, sprinklers, detectors, troffers in front of the stalls
    grid = lambda x: round(x / 0.6) * 0.6
    for i in range(9):
        u = grid(-63.6 + 3.9 * i) + 0.3
        for v in (grid(11.1) + 0.3, grid(15.0) + 0.3):
            m.flat(rect(u - 0.57, v - 0.27, u + 0.57, v + 0.27), CEIL - 0.004, "lamp_soft", up=False)
            m.box(u - 0.6, v - 0.3, CEIL - 0.008, u + 0.6, v + 0.3, CEIL, ("satin", "#f2f1ec"), skip="TB")
            B.light("panel", (u, v, CEIL - 0.06), 2700, 4100)
        B.prop("fc_diffuser", grid(u + 1.8) + 0.3, grid(13.2) + 0.3, CEIL, 0)
        B.prop("fc_sprinkler", u + 1.8, 17.1, CEIL, 0)
        B.prop("fc_sprinkler", u + 1.8, 10.8, CEIL, 0)
        if i % 2:
            B.prop("fc_speaker", u + 0.9, 13.0, CEIL, 0)
            B.prop("fc_smoke", u - 1.0, 17.0, CEIL, 0)
    for i in range(3):                                       # baskets over the round tables by the glass
        B.prop("fc_basket", -31.4 + 2.4 * i, -4.4 - 0.5 * i, DECK - 0.36, 0)
        B.prop("fc_basket", -51.9 + 2.2 * i, -4.6 - 0.4 * i, DECK - 0.36, 0)
    for u, v in ((-49.0, 11.7), (-58.0, 13.6), (-40.0, 11.6)):          # a tile that got wet once, or twice
        m.flat(rect(grid(u), grid(v), grid(u) + 0.6, grid(v) + 0.6), CEIL - 0.001, ("ceil_tile", "#e7e2d6"), up=False)
    z = CEIL - 0.0025
    from ...kit import signs
    for u, v, s in ((-48.9, 11.9, 0.55), (-57.8, 13.7, 0.5)):
        m.face([(u, v + s, z), (u + s, v + s, z), (u + s, v, z), (u, v, z)], signs.surface("m.ceilstain"), uv=signs.uv("m.ceilstain"))
    for i in range(12):                                      # along the glass
        u = -69.5 + 3.7 * i
        downlight(B, u, F.arc_w(u) + 1.15, CEIL, 0.15, 1300, 3400, square=False)
    for u, v in ((-27.2, 6.4), (-23.6, 8.8), (-26.0, -3.0), (-22.0, -1.0), (-23.0, -9.0), (-26.6, -12.6), (-22.6, 3.0), (-26.9, 0.6)):
        downlight(B, u, v, CEIL, 0.16, 1500, 3400, square=False)
    for u, v in ((-24.6, 0.3), (-24.6, -10.6), (-24.2, 7.0)):
        B.prop("fc_diffuser", grid(u) + 0.3, grid(v) + 0.3, CEIL, 0)
        B.prop("fc_speaker", u + 1.9, v + 0.6, CEIL, 0)
    for v in (0.0, 3.2, 11.0):
        B.prop("fc_diffuser", -71.1, grid(v) + 0.3, CEIL, 0)


# ---------------------------------------------------------------------------------------------------- the nook
def nook(B, L):
    """Midterm Roast, with a few armchairs and what is left of the market."""
    m = B.m
    u0, u1, v0, v1 = -73.80, -65.70, 12.45, NORTH
    r = rect(u0, v0, u1, v1)
    m.flat(r, H, "plank", grain=(1, 0, 0))
    B.walk("nook.market", rect(u0, v0, u1 + 0.05, v1), H, feel="wood")
    wall(B, (WC[1][0], 12.30), (u1 + 0.02, 12.30), H, CEIL, WHITE, base=BASE)
    wall(B, (u1 + 0.02, 12.45), (u0, 12.45), H, CEIL, WHITE, base=BASE)
    m.upright((u1 + 0.02, 12.30), (u1 + 0.02, 12.45), H, CEIL, WHITE)
    wall(B, (u0, 12.45), (u0, v1), H, CEIL, ("satin", "#35454c"))
    wall(B, (u0, v1), (u1, v1), H, CEIL, ("plank", "#b98a60"), base=BASE)
    wall(B, (u1, v1), (u1, FRONT - 0.05), H, CEIL, WHITE, base=BASE)
    for x0, x1 in ((-0.12, 0.0),):
        q = [L.p(x0, 0), L.p(x1, 0), L.p(x1, L.d), L.p(x0, L.d)]
        for i in range(4):
            m.upright(q[i], q[(i + 1) % 4], H, CEIL, ("satin", "#25335a"))
        B.block(q, H - 0.2, CEIL)
    B.room("stall.coffee", "service", [L.p(*q) for q in rect(0, 0, L.w, L.d)], H, CEIL, SHOPS["coffee"]["name"], level="ground")
    for i in range(3):
        B.prop("fc_shelf_wall", -72.6 + 1.25 * i, 12.85, H, 90)
    B.prop("shelf_low", -67.4, v1 - 0.18, H, 270)
    B.room("market", "shop", r, H, CEIL, "Midterm Roast", level="ground")
    # seats: two armchairs and a sofa nobody ever leaves, and a bar along the pier
    H2 = layout.Hall(B, H, "market", 77)
    H2.walls = ~((H2.uu > u0) & (H2.uu < u1 + 3) & (H2.vv > v0) & (H2.vv < v1)) | H2.box(*L.p(L.w / 2, L.d / 2), L.w, L.d, 90)
    v = L.p(L.order, 0)[1]
    H2.line("coffee", (-70.85, v, 180), [(-67.0, v), (-67.0, 13.7), (-71.6, 13.7)], 18)
    for i in range(2):
        B.spot("coffee.pickup.%d" % (i + 1), "stand", -70.7, L.p(L.pickup, 0)[1] - 0.35 + 0.7 * i, 180, "market", H, of="coffee")
    for i, (item, u, w, y, n) in enumerate((("table_round", -68.5, 23.5, 15, 3), ("table_sq", -69.0, 15.8, 0, 2), ("table_sq", -69.0, 17.3, 0, 2))):
        t = H2.table("nook.t%d" % (i + 1), item[6:], u, w, y, "ply", 3, seats=n, top=3)
        if t:
            H2.things(t, ("study", "left", "study")[i])
    for g_ in ((-72.4, 15.4, 0.0), (-72.4, 16.6, 0.0)):
        B.prop("lounge_round", g_[0], g_[1], H, 0, 2)
    B.prop("table_low", -71.35, 16.0, H, 90)
    B.prop("fc_cup_coffee", -71.35, 16.1, H + 0.42, 0)
    B.prop("fc_ficus", -66.4, 23.9, H, 0)
    for u, w in ((-72.3, 14.5), (-69.4, 14.7), (-68.0, 17.4), (-68.6, 21.6), (-70.0, 23.3)):
        downlight(B, u, w, CEIL, 0.15, 1300, 3000, square=False)
    B.prop("fc_diffuser", -69.3, 19.5, CEIL, 0)
    B.prop("fc_speaker", -70.2, 16.4, CEIL, 0)
    B.prop("fc_p_study", u1 - 0.01, 22.0, H + 1.6, 180)
    B.prop("fc_p_mic", u1 - 0.01, 21.3, H + 1.62, 180)
    m.picture("m.staples", (u1 - 0.004, 22.7), (u1 - 0.004, 21.0), H + 1.0, H + 2.2, fit=False)
    H2.mark("m.steps", -69.6, 18.6, 1.1, 1.1, 90)
    lost = H2.lost((-66.5, 16.0))
    if lost:
        print("  nook, can't be reached:", lost)
    B.nook = H2


# ------------------------------------------------------------------------------------------------ stations, walls
def services(B, hall):
    """Bins with the tray return, the microwaves, the condiment bar, the good outlet, sanitizer: each with an id."""
    S = hall.services
    for i, ((a, b), side) in enumerate(zip(layout.AISLES, (0, 180, 0, 180))):
        u, v = layout.COLS[4 + i][0], 6.6
        f = math.radians(side)
        B.prop("fc_station", u, v, H, side)
        hall.stand(u, v, 0.6, 2.0)
        x = u + 0.78 * math.cos(f)
        S.append(dict(id="sq.trays.%d" % (i + 1), kind="trays", p=[x, v + 0.75 * math.cos(f), H], yawDeg=(side + 180) % 360, room="square"))
        for k, n in enumerate(("landfill", "recycling", "compost")):
            S.append(dict(id="sq.%s.%d" % (n, i + 1), kind=n, p=[x, v + (-0.75 + 0.5 * k) * math.cos(f), H], yawDeg=(side + 180) % 360, room="square"))
        hall.mark("m.drips", x - 0.1 * math.cos(f), v - 0.3, 0.8, 0.8, 40 * i)
        for w in (2.75,):
            B.prop("fc_planter_wall", u, w, H, 0)
            hall.stand(u, w, 0.38, 1.64)
    microwaves(B, hall)
    condiments(B, hall)
    # the good outlet, low on the blue wall between the booths: everybody's cable ends here
    u, v = -71.8, 0.92
    B.prop("fc_outlet", u, v, H + 0.33, 0)
    B.prop("fc_n_outlet", u, v + 0.02, H + 0.52, 0)
    for k, (q, y) in enumerate(((0.80, 183), (0.98, 178))):
        B.prop("fc_cable", u + 1.63, q, H, y)
    S.append(dict(id="sq.outlet.1", kind="outlet", p=[u + 0.6, v, H], yawDeg=180, room="square", good=True))
    B.prop("fc_backpack", u + 0.5, 0.62, H, 40, 0)
    for i, (p, y) in enumerate((((-64.4 + 0.3, 8.2), 0), ((-54.65 - 0.3, 8.2), 180), ((-44.9 + 0.3, 8.2), 0), ((-35.15 - 0.3, 8.2), 180), ((-54.65 + 0.3, -2.4), 0), ((-44.9 - 0.3, -3.6), 180))):
        B.prop("fc_outlet", *p, H + 0.42, y)
        f = math.radians(y)
        S.append(dict(id="sq.outlet.%d" % (i + 2), kind="outlet", p=[p[0] + 0.6 * math.cos(f), p[1], H], yawDeg=(y + 180) % 360, room="square"))
    # wet floor: somebody dropped a cola in front of the chicken
    hall.mark("m.spill", -43.3, 11.1, 1.35, 1.35, 30)
    B.prop("fc_wet_sign", -42.6, 11.75, H, 65)
    hall.stand(-42.6, 11.75, 0.3, 0.3)
    B.prop("fc_cup_soda", -43.6, 10.75, H + 0.045, 0)
    for u, v in ((-27.6, -13.0), (-68.6, -7.4)):
        B.prop("fc_ficus", u, v, H, 40 * u)
        hall.stand(u, v, 0.6, 0.6)
    B.prop("fc_sanitizer", -36.6, 9.0, H, 180)
    hall.stand(-36.6, 9.0, 0.3, 0.3)
    B.prop("fc_sanitizer", -63.3, -5.0, H, 270)
    hall.stand(-63.3, -5.0, 0.3, 0.3)
    S.append(dict(id="sq.sanitizer.1", kind="sanitizer", p=[-37.1, 9.0, H], yawDeg=0, room="square"))
    S.append(dict(id="sq.sanitizer.2", kind="sanitizer", p=[-63.3, -5.6, H], yawDeg=90, room="square"))
    B.prop("fc_sign_food", -27.6, 1.0, CEIL, 0)              # for whoever comes down the steps
    B.prop("fc_sign_line", B.stalls["halal"].p(B.stalls["halal"].order, 0)[0] - 3.0, 13.6, H + 0.98, 270)
    for s, L in B.stalls.items():
        B.prop("fc_sign_order", *L.p(L.order + 0.42, 0.07), H + 0.95, L.yaw - 90)
        B.prop("fc_sign_pickup", *L.p(L.pickup, 0.07), H + 0.95, L.yaw - 90)


def microwaves(B, hall):
    """Three microwaves on a shelf at the end of the blue wall. The middle one has seen things."""
    m = B.m
    y = 12.30
    a, b = -70.9, -67.3
    m.box(a, y - 0.55, H + 0.86, b, y, H + 0.90, ("solidstone", "#d9d5ca"), skip="N")
    m.box(a, y - 0.50, H + 0.10, b, y, H + 0.86, ("laminate", "#7b6a55"), skip="NTB")
    m.box(a + 0.02, y - 0.46, H, b - 0.02, y, H + 0.10, ("rubber", "#1d1c1b"), skip="NTB")
    m.box(a, y - 0.012, H + 0.90, b, y, H + 1.75, ("subway", "#f3f1ea"), skip="NB")
    for i in range(3):
        u = a + 0.62 + 1.18 * i
        z = H + 0.90
        m.box(u - 0.27, y - 0.45, z + 0.015, u + 0.27, y - 0.06, z + 0.33, ("satin", ["#d9dadb", "#2b2d2f", "#d9dadb"][i]), skip="N")
        m.box(u - 0.24, y - 0.456, z + 0.045, u + 0.10, y - 0.45, z + 0.30, ("satin", "#0f1113"), skip="N")
        m.box(u + 0.105, y - 0.475, z + 0.05, u + 0.125, y - 0.45, z + 0.30, CHROME, skip="N")
        m.box(u + 0.15, y - 0.454, z + 0.235, u + 0.25, y - 0.45, z + 0.28, ("neon", "#58f0a0"), skip="N")
        for k in range(9):
            m.box(u + 0.152 + 0.034 * (k % 3), y - 0.454, z + 0.08 + 0.045 * (k // 3), u + 0.178 + 0.034 * (k % 3), y - 0.45, z + 0.11 + 0.045 * (k // 3), ("satin", "#8d9092"), skip="N")
        hall_id = "sq.microwave.%d" % (i + 1)
        hall.services.append(dict(id=hall_id, kind="microwave", p=[u, y - 1.0, H], yawDeg=90, room="square"))
    c = a + 0.62 + 1.18                                      # its crust, archaeology rather than dirt
    z = H + 0.90
    m.picture("m.sauce", (c - 0.24, y - 0.458), (c + 0.10, y - 0.458), z + 0.05, z + 0.30, fit=False)
    m.picture("m.drips", (c - 0.10, y - 0.452), (c + 0.22, y - 0.452), z - 0.02, z + 0.24, fit=False)
    m.picture("m.sauce", (c - 0.35, y - 0.0135), (c + 0.35, y - 0.0135), z + 0.32, z + 0.80, fit=False)
    m.picture("m.drips", (c - 0.32, y - 0.502), (c + 0.34, y - 0.502), H + 0.25, H + 0.86, fit=False)
    for i in range(7):
        x = c - 0.2 + 0.06 * i
        m.lathe((x, y - 0.40 + 0.02 * (i % 3), z + 0.33), [(0.018 - 0.0015 * (i % 4), 0), (0.0005, 0.008)], ("food", ["#8a4a1c", "#c9762a", "#5a2a14"][i % 3]), 6)
    B.block(rect(a, y - 0.55, b, y), H, H + 1.25)
    hall.stand((a + b) / 2, y - 0.28, b - a, 0.56)
    B.prop("fc_n_micro", c, y - 0.013, H + 1.52, 270)
    B.prop("fc_n_cover", c - 1.05, y - 0.013, H + 1.50, 268)
    B.prop("fc_napkins", b - 0.2, y - 0.3, z, 0)
    B.prop("fc_clam", a + 0.14, y - 0.28, z, 100)
    hall.line("microwave", (c, y - 0.98, 90), [(c + 0.2, 10.7), (c - 2.4, 10.3)], 5)


def condiments(B, hall):
    """Napkins, forks, sauce pumps, water: a low bar against the end of the sub shop."""
    m = B.m
    a, b, y = -32.85, -30.75, 10.52
    m.box(a, y - 0.55, H + 0.10, b, y, H + 0.88, ("oak", "#94939a"), skip="NTB")
    m.box(a + 0.02, y - 0.50, H, b - 0.02, y, H + 0.10, ("rubber", "#1d1c1b"), skip="NTB")
    m.box(a - 0.02, y - 0.58, H + 0.88, b + 0.02, y, H + 0.92, ("solidstone", "#e6e2d8"))
    z = H + 0.92
    for i, c in enumerate(("#b3262c", "#e0b13f", "#6b3a1c", "#f4f1e6")):                       # pumps
        u = a + 0.2 + 0.17 * i
        m.cyl((u, y - 0.22, z), (u, y - 0.22, z + 0.21), 0.06, ("steel", "#c4c6c8"), 10, caps=True)
        m.cyl((u, y - 0.22, z + 0.21), (u, y - 0.22, z + 0.30), 0.009, CHROME, 5)
        m.cyl((u, y - 0.22, z + 0.30), (u, y - 0.31, z + 0.285), 0.009, CHROME, 5, caps=True)
        m.lathe((u, y - 0.33, z), [(0.035 + 0.006 * i, 0), (0.0005, 0.004)], ("food", c), 9)
    for i in range(3):                                       # forks, knives, spoons
        u = a + 1.0 + 0.15 * i
        m.box(u - 0.06, y - 0.38, z, u + 0.06, y - 0.14, z + 0.13, ("satin", "#2b2d2f"), skip="B", top=("satin", "#101112"))
        for k in range(8):
            x = u - 0.045 + 0.013 * k
            m.bar((x, y - 0.30 + 0.02 * (k % 4), z + 0.05), (x + 0.01, y - 0.30 + 0.025 * (k % 4), z + 0.20), 0.009, 0.003, ("plastic", "#e9e6dc"))
    m.cyl((b - 0.42, y - 0.26, z), (b - 0.42, y - 0.26, z + 0.36), 0.12, "cup_clear", 16)       # water with a lemon that has been there a while
    m.cyl((b - 0.42, y - 0.26, z + 0.01), (b - 0.42, y - 0.26, z + 0.25), 0.114, "cup_clear", 14, caps=True)
    m.cyl((b - 0.42, y - 0.26, z + 0.36), (b - 0.42, y - 0.26, z + 0.38), 0.125, ("steel", "#c4c6c8"), 16, caps=True)
    for k in range(2):
        m.cyl((b - 0.18, y - 0.2 - 0.14 * k, z), (b - 0.18, y - 0.2 - 0.14 * k, z + 0.26 + 0.05 * k), 0.036, ("paper", "#f4f1ea"), 9, r2=0.044, caps=True)
    B.prop("fc_napkins", a + 1.52, y - 0.30, z, 90)
    B.block(rect(a, y - 0.55, b, y), H, H + 1.3)
    hall.stand((a + b) / 2, y - 0.28, b - a, 0.56)
    m.picture("m.drips", (a + 0.1, y - 0.552), (a + 0.9, y - 0.552), H + 0.2, H + 0.88, fit=False)
    for i in range(2):
        hall.services.append(dict(id="sq.condiments.%d" % (i + 1), kind="condiments", p=[a + 0.6 + 0.9 * i, y - 0.95, H], yawDeg=90, room="square"))
    hall.mark("m.sauce", a + 0.6, y - 0.8, 0.4, 0.4, 0)
    hall.clear(a, y - 1.6, b, y)


def walls(B, hall):
    """What hangs on them."""
    m = B.m
    blue = WC[1][0] + 0.004
    B.prop("fc_map", blue, 10.65, H + 1.55, 0)
    B.prop("fc_guide", blue + 0.0, 11.75, H + 1.55, 0)
    for i, (n, v, z) in enumerate((("couch", -1.55, 1.75), ("airpod", -0.95, 1.95), ("nap", 1.0, 1.72), ("room", 1.62, 1.9), ("mic", 3.9, 1.8))):
        B.prop("fc_p_" + n, blue, v, H + z, 0)
    for v0, v1 in ((-1.95, -0.5), (0.5, 2.1), (3.3, 4.3)):
        m.picture("m.staples", (blue, v0), (blue, v1), H + 1.25, H + 2.4, fit=False)
        m.picture("m.tape", (blue + 0.001, v0 + 0.2), (blue + 0.001, v0 + 0.8), H + 1.3, H + 1.9)
    for v in (-2.0, 9.4, 10.6):
        m.picture("m.grime", (blue + 0.001, v), (blue + 0.001, v + 1.4), H + 0.1, H + 0.6, fit=False)
    B.prop("fc_l_max", blue, 9.75, H + 2.3, 0)
    # the shaft: clock, grade, extinguisher, thermostat, more paper
    s = SHAFT[1] - 0.004
    B.prop("fc_clock", -22.9, s, H + 2.05, 270)
    B.prop("fc_extinguisher", -25.9, s, H + 1.25, 270)
    B.prop("fc_thermostat", -25.3, s, H + 1.5, 270)
    B.prop("fc_outlet", -25.3, s, H + 0.35, 270)
    B.prop("fc_l_grade", -24.75, s, H + 1.62, 270)
    B.prop("fc_p_study", -24.15, s, H + 1.55, 270)
    B.prop("fc_p_couch", -23.6, s, H + 1.60, 268)
    m.picture("m.staples", (-24.6, s), (-23.2, s), H + 1.0, H + 2.1, fit=False)
    dado(B, (SHAFT[0] + 0.02, s), (-22.0, s))
    dado(B, (SHAFT[0], 11.2), (SHAFT[0], SHAFT[1]))
    # the ends of the stalls that stand free
    for n, u, v, y, z in (("study", -32.35, 10.545, 270, 1.78), ("mic", -31.75, 10.545, 268, 1.72), ("room", -31.2, 10.545, 271, 1.8), ("couch", -32.905, 10.93, 180, 1.72), ("airpod", -26.375, 8.85, 0, 1.7), ("nap", -26.375, 9.5, 0, 1.78),
                          ("mic", -70.9, 4.475, 270, 1.72), ("study", -70.2, 4.475, 269, 1.78), ("couch", -70.4, 9.325, 90, 1.7)):
        B.prop("fc_p_" + n, u, v, H + z, y)
    B.prop("fc_ficus", -23.2, 9.9, H, 30)
    hall.stand(-23.2, 9.9, 0.6, 0.6)
    # columns: notes, sanitizer
    for u, v in ((-54.65, 8.2), (-44.9, 8.2)):
        B.prop("fc_n_save", u, v - 0.306, H + 1.55, 270)
    B.prop("fc_n_save", -64.4 + 0.306, -1.5, H + 1.55, 0)
    B.prop("fc_p_nap", -44.9 - 0.306, -3.6, H + 1.6, 180)
    B.prop("fc_p_airpod", -35.15, 8.2 + 0.306, H + 1.62, 90)
    B.prop("fc_p_room", -54.65 + 0.306, -2.4, H + 1.6, 0)
    B.prop("fc_clock", -44.9, 8.2 + 0.306, H + 2.3, 90)
    # south face of the stub wall, beside the microwaves
    y = 12.296
    B.prop("fc_extinguisher", -66.2, y, H + 1.25, 270)
    B.prop("fc_p_mic", -66.75, y, H + 1.6, 270)
    m.picture("m.staples", (-67.2, y), (-65.9, y), H + 1.1, H + 2.2, fit=False)
    dado(B, (-67.25, y), (-65.72, y))
    # mats inside the terrace doors
    for u in (-64.65, -55.2, -45.85, -36.65):
        v = F.arc_w(u) + 1.35
        t = math.degrees(math.atan2(-(u - F.W_C[0]), F.arc_w(u) - F.W_C[1]))
        mat(B, u, v, 2.6, 1.7, t)
        hall.mark("m.steps", u + 0.3, v + 1.5, 1.2, 1.2, 0)
        hall.mark("m.steps", u - 0.4, v + 2.7, 1.1, 1.1, 10)


def mat(B, u, v, w, d, yaw, h=None):
    """Ribbed entrance mat with a rubber edge, 8 mm high."""
    h = H if h is None else h
    a = math.radians(yaw)
    P = lambda x, y, z: (u + x * math.cos(a) - y * math.sin(a), v + x * math.sin(a) + y * math.cos(a), h + z)
    o, i, t = (w / 2, d / 2), (w / 2 - 0.04, d / 2 - 0.04), 0.008
    q = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    B.m.face([P(x * i[0], y * i[1], t) for x, y in q], ("carpet", "#4a4846"), grain=(math.cos(a), math.sin(a), 0))
    for k in range(4):
        (x0, y0), (x1, y1) = q[k], q[(k + 1) % 4]
        B.m.face([P(x0 * o[0], y0 * o[1], 0.001), P(x1 * o[0], y1 * o[1], 0.001), P(x1 * i[0], y1 * i[1], t), P(x0 * i[0], y0 * i[1], t)], ("rubber", "#242322"))


_ = BACK, STEEL, STEEL_D
