"""The hall itself: raked floor with its seats, two window walls, the rear wall, the wall around the stage, the ceiling."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, downlight, wall
from . import common as C, facts as F

TOP = F.CEIL - 0.61                         # where the cornice starts
BANDS = []                                  # floor across the hall: (v0, v1, surface under the seats?)


def _bands():
    e, a0, a1, k = F.SIDE_END + 0.16, F.AISLE[0] + 0.10, F.AISLE[1] - 0.10, 0.07
    half = [(a0, a0 + k, C.CARPET_D), (a0 + k, a1 - k, C.CARPET), (a1 - k, a1, C.CARPET_D), (a1, e, C.CONCRETE), (e, e + k, C.CARPET_D)]
    out = [(F.V0, F.AX - e - k, C.CARPET)] + [(F.AX - b, F.AX - a, s) for a, b, s in reversed(half)]
    out += [(F.AX - a0, F.AX + a0, C.CONCRETE)] + [(F.AX + a, F.AX + b, s) for a, b, s in half] + [(F.AX + e + k, F.V1, C.CARPET)]
    return out


BANDS = _bands()


def build(B):
    m = B.zone("hall", sees=["lobby"])
    B.on("main")
    floor(B)
    seats(B)
    for north in (True, False):
        side(B, north)
    rear(B)
    front(B)
    ceiling(B)
    ring = lambda u0, u1: rect(u0, F.V0, u1, F.V1)
    B.room("hall", "theater", ring(F.B_EDGE, F.U1), -0.5, F.CEIL + 0.3, name=F.NAME.split(" and ")[1], level="main", seats=15 * 34)
    for up in (False, True):                                # the passages through the thick rear wall
        z = F.UPPER if up else F.LOBBY
        for k, v in HALL_DOORS:
            if not (up and k == "b"):
                B.room(("balcony.way." if up else "hall.way.") + k, "corridor", rect(F.LOBBY_E, v - DOOR_W / 2, F.U0, v + DOOR_W / 2), z - 0.1, z + DOOR_H, level="upper" if up else "main")
    B.room("hall.rear", "theater", ring(F.U0, F.B_EDGE), 0.3, F.B_UNDER, name="Under the balcony", level="main", seats=3 * 34)
    return m


# ------------------------------------------------------------------------------------------------------------ floor
def floor(B):
    m = B.m
    s0, s1 = F.SPLIT_WALL, F.ROW_1 + 0.46
    cuts = sorted({F.U0, F.APRON, s0, s1, *[u for u, _ in F.RAKE if F.U0 < u < F.APRON]})
    P = lambda u, v: (u, v, F.floor_h(u))
    for u0, u1 in zip(cuts, cuts[1:]):
        inside = s0 - 0.01 < u0 and u1 < s1 + 0.01
        for v0, v1, surf in (BANDS if inside else [(F.V0, F.V1, C.CARPET)]):
            m.face([P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], surf, grain=(1, 0, 0) if surf[0] == "fabric" else None)
    # what a body walks on: one surface per slope
    pts = [(F.APRON, F.FRONT)] + F.RAKE[1:]
    for i, ((ua, ha), (ub, hb)) in enumerate(zip(pts, pts[1:])):
        ring = rect(ub, F.V0, ua, F.V1)
        if abs(ha - hb) < 1e-6:
            B.walk("hall.%d" % i, ring, ha, feel="carpet")
        else:
            B.walk("hall.%d" % i, ring, slope=(ub, F.AX, hb, ua, F.AX, ha), feel="carpet")


def blocks():
    """The three blocks of a row: (first seat's middle, seats, low edge, high edge) in v."""
    w = F.SEAT_W
    return [(F.AX - F.SIDE_END + w / 2, F.N_SIDE, F.AX - F.SIDE_END, F.AX - F.AISLE[1]), (F.AX - F.AISLE[0] + w / 2, F.N_CENTRE, F.AX - F.AISLE[0], F.AX + F.AISLE[0]),
            (F.AX + F.AISLE[1] + w / 2, F.N_SIDE, F.AX + F.AISLE[1], F.AX + F.SIDE_END)]


def row(B, u, h, skip=()):
    """One row of seats across the hall, the ends of its blocks, and what stops a body: only the backs, so that a grown-up fits
    between two rows of folded seats."""
    n = 0
    for b, (v, count, lo, hi) in enumerate(blocks()):
        for i in range(count):
            if (b, i) in skip:
                continue
            B.prop("md_seat", u, v + i * F.SEAT_W, h)
            n += 1
        for e in (lo, hi):
            B.prop("md_seat_end", u, e, h)
        B.stops([(u - 0.29, lo - 0.03), (u - 0.20, lo - 0.03), (u - 0.20, hi + 0.03), (u - 0.29, hi + 0.03)], h - 0.1, h + 1.0, closed=True, clear=True)
    return n


def seats(B):
    n = 0
    for i in range(F.ROWS):
        u = F.ROW_1 - F.PITCH * i
        n += row(B, u, F.floor_h(u))
    # the low screen behind the last row
    u = F.SPLIT_WALL
    h = F.floor_h(u)
    for _, _, lo, hi in blocks():
        top = C.low_wall(B.m, (u, lo - 0.04), (u, hi + 0.04), (h, h), 1.02)
        B.stops([(u - 0.05, lo - 0.04), (u + 0.05, lo - 0.04), (u + 0.05, hi + 0.04), (u - 0.05, hi + 0.04)], h - 0.1, top, closed=True, clear=True)
    return n


# ------------------------------------------------------------------------------------------------------- side walls
def side(B, north):
    m = B.m
    if north:
        w, u_of, s_of = C.W(m, (F.U0, F.V1), (F.U1, F.V1)), (lambda s: F.U0 + s), (lambda u: u - F.U0)
    else:
        w, u_of, s_of = C.W(m, (F.U1, F.V0), (F.U0, F.V0)), (lambda s: F.U1 - s), (lambda u: F.U1 - u)
    lo = lambda s: F.floor_h(u_of(s))
    r = F.WINDOW_W / 2
    spring = F.CROWN - r
    gl = F.T - F.GLASS_IN
    bays = sorted(s_of(u) for u in F.BAYS)
    base = F.CAP - 0.06
    # painted wall, with the round-headed openings
    ends = [0.0] + [(a + b) / 2 for a, b in zip(bays, bays[1:])] + [w.L]
    for c, a, b in zip(bays, ends, ends[1:]):
        C.arched_wall(w, a, b, base, TOP + 0.02, c, r, F.SILL, spring, C.WALL)
        C.arched_reveal(w, c, r, F.SILL, spring, gl, C.PLASTER)
        w.bar(c - r - 0.06, c + r + 0.06, F.SILL - 0.05, F.SILL, -0.07, 0.0, C.WOOD, grain=w.dir(1, 0, 0))
        C.hall_window(w, c, F.SILL, spring, r, gl)
        half = F.RECESS_W / 2
        C.pelmet(w, c, half, F.CROWN + 0.36, spring - 0.62, r - 0.02, spring)
        for k, sg in enumerate((-1, 1)):
            a0, a1 = sorted((c + sg * (half - 0.03), c + sg * (r - 0.08)))
            C.drape(w, a0, a1, F.CAP + 0.05, spring - 0.1, -0.03, C.DRAPE, fold=0.10, depth=0.10, seed=int(c * 10) + k, flare=0.16, rows=3)
        B.window(w.at(c, (F.SILL + F.CROWN) / 2, -0.06), w.dir(0, 0, -1), F.WINDOW_W - 0.25, F.CROWN - F.SILL - 0.4, 1.6)                # more than glass lets through: eyes adapt to the room, the renderer doesn't
        # the exit below it
        f = lo(c)
        C.exit_doors(w, c, F.EXIT_W, f, F.EXIT_HEAD - 0.05)
    # wainscot between the doors; on the forestage it starts at the stage floor
    e = F.EXIT_W / 2 + 0.16
    cut = s_of(F.APRON)
    stage = lambda s: F.STAGE if (u_of(s) > F.APRON - 1e-6 and not north) else lo(s)
    stops = [0.0] + [x for c in bays for x in (c - e, c + e)] + [w.L]
    for a, b in zip(stops[::2], stops[1::2]):
        for x, y in ([(a, cut), (cut, b)] if a < cut < b else [(a, b)]):
            mid = u_of((x + y) / 2)
            f = (lambda s: F.STAGE) if (mid > F.APRON and not north) else lo
            C.panelling(w, x, y, f, F.CAP)
    # frieze between the curtains, up to the front of the balcony
    b0, b1 = sorted((s_of(F.B_EDGE + 0.05), s_of(F.U1)))
    half = F.RECESS_W / 2 + 0.02
    edges = [b0] + [x for c in bays if b0 < c < b1 for x in (c - half, c + half)] + [b1]
    for i, (a, b) in enumerate(zip(edges[::2], edges[1::2])):
        C.frieze(w, a, b, *F.FRIEZE, seed=100 * north + i)
    B.stop(w.p(0), w.p(w.L), -0.5, F.CEIL)


# ------------------------------------------------------------------------------------------------ rear wall, stage wall
HALL_DOORS = [("a", F.AX - F.AISLE_C), ("b", F.AX), ("c", F.AX + F.AISLE_C)]
DOOR_W, DOOR_H = 1.72, 2.25


def rear(B):
    """Three pairs of doors to the lobby, two above to the balcony. No photo shows this wall."""
    m = B.m
    w = C.W(m, (F.U0, F.V0), (F.U0, F.V1))
    S = lambda v: v - F.V0
    h = DOOR_W / 2
    gaps = [Gap(S(v) - h, S(v) + h, F.LOBBY, F.LOBBY + DOOR_H, C.WOOD) for _, v in HALL_DOORS]
    gaps += [Gap(S(v) - h, S(v) + h, F.UPPER, F.UPPER + DOOR_H, C.WOOD) for k, v in HALL_DOORS if k != "b"]
    wall(B, (F.U0, F.V0), (F.U0, F.V1), F.LOBBY - 0.4, TOP + 0.02, C.WALL, gaps, t=F.T)
    e = h + 0.13
    xs = [0.0] + [x for _, v in HALL_DOORS for x in (S(v) - e, S(v) + e)] + [w.L]
    for a, b in zip(xs[::2], xs[1::2]):
        C.panelling(w, a, b, F.LOBBY, F.CAP, small=0.34)
    for k, v in HALL_DOORS:
        for up in ((0, 1) if k != "b" else (0,)):
            z = F.UPPER if up else F.LOBBY
            C.casing(w, S(v) - h, S(v) + h, z, z + DOOR_H, C.WOOD)
            C.exit_sign(w, S(v), z + DOOR_H + 0.30, 0.0)
            B.door(("balcony." if up else "hall.") + k, "swing", (F.U0 - 0.05, v - h), (F.U0 - 0.05, v + h), z, DOOR_H, (1, 0), "balcony" if up else "hall.rear", "foyer" if up else "lobby",
                   name="Balcony" if up else "Auditorium", leaf="md_leaf", level="upper" if up else "main")
    ys = [0.0] + [x for k, v in HALL_DOORS if k != "b" for x in (S(v) - e, S(v) + e)] + [w.L]
    for a, b in zip(ys[::2], ys[1::2]):
        C.panelling(w, a, b, F.UPPER, F.UPPER + 1.05, small=0)


def front(B):
    """The wall around the stage opening: a white plaster surround that slopes back to the curtain."""
    m = B.m
    w = C.W(m, (F.U1, F.V1), (F.U1, F.V0))
    c, a, o = F.V1 - F.AX, F.OPEN_W / 2, F.OPEN_W / 2 + F.FRAME_W
    lo, top = F.STAGE, F.FRAME_TOP
    w.quad(0, c - o, F.CAP - 0.06, TOP + 0.02, C.WALL)
    w.quad(c + o, w.L, F.CAP - 0.06, TOP + 0.02, C.WALL)
    w.quad(c - o, c + o, top, TOP + 0.02, C.WALL)
    d = F.T
    for sg in (-1, 1):
        w.turn([(c + sg * o, lo, 0), (c + sg * a, lo, d), (c + sg * a, F.OPEN_TOP, d), (c + sg * o, top, 0)], (-sg, 0, -1), C.PLASTER)
        b0, b1 = sorted((c + sg * (o - 0.02), c + sg * (o + 0.11)))
        w.bar(b0, b1, lo, top + 0.11, -0.07, 0.0, C.PLASTER, skip="B")
        b0, b1 = sorted((c + sg * (o - 0.05), c + sg * (o + 0.16)))
        w.bar(b0, b1, lo, lo + 0.55, -0.12, 0.0, C.PLASTER, skip="B")
        # foot of the sloping side
        n = 0.05
        w.turn([(c + sg * (o - 0.02), lo, -n), (c + sg * (a + 0.02), lo, d - n), (c + sg * (a + 0.02), lo + 0.55, d - n), (c + sg * (o - 0.02), lo + 0.55, -n)], (-sg, 0, -1), C.PLASTER)
        w.turn([(c + sg * (o - 0.02), lo + 0.55, -n), (c + sg * (a + 0.02), lo + 0.55, d - n), (c + sg * a, lo + 0.55, d), (c + sg * o, lo + 0.55, 0)], (0, 1, 0), C.PLASTER)
        # inner edge, a flat band toward the curtain
        w.turn([(c + sg * a, lo, d), (c + sg * a, F.OPEN_TOP, d), (c + sg * a, F.OPEN_TOP, d + 0.28), (c + sg * a, lo, d + 0.28)], (-sg, 0, 0), C.PLASTER)
        B.stops([w.p(c + sg * o), w.p(c + sg * a, d)], lo - 0.1, F.CEIL)
    w.turn([(c - o, top, 0), (c + o, top, 0), (c + a, F.OPEN_TOP, d), (c - a, F.OPEN_TOP, d)], (0, -1, -1), C.PLASTER)
    w.turn([(c - a, F.OPEN_TOP, d), (c + a, F.OPEN_TOP, d), (c + a, F.OPEN_TOP, d + 0.28), (c - a, F.OPEN_TOP, d + 0.28)], (0, -1, 0), C.PLASTER)
    w.bar(c - o - 0.11, c + o + 0.11, top - 0.02, top + 0.11, -0.07, 0.0, C.PLASTER)
    C.panelling(w, 0, c - o - 0.16, F.FRONT, F.CAP)
    C.panelling(w, c + o + 0.16, w.L, F.STAGE, F.CAP)
    C.frieze(w, 0, c - o - 0.12, *F.FRIEZE, seed=301)
    C.frieze(w, c + o + 0.12, w.L, *F.FRIEZE, seed=302)
    B.stop(w.p(0), w.p(c - o), -0.5, F.CEIL)
    B.stop(w.p(c + o), w.p(w.L), -0.5, F.CEIL)
    B.stop(w.p(c - o), w.p(c + o), F.OPEN_TOP, F.CEIL)


# ---------------------------------------------------------------------------------------------------------- ceiling
CROSS = [13.45, 8.45, 3.45, -1.55, -6.55]   # between the windows
LONG = [F.AX - 7.6, F.AX - 2.55, F.AX + 2.55, F.AX + 7.6]


def ceiling(B):
    m = B.m
    h = F.CEIL
    m.flat(rect(F.U0, F.V0, F.U1, F.V1), h, C.CEILING, up=False)
    C.cornice(m, (F.U0, F.V0, F.U1, F.V1), [(0.0, TOP), (0.05, TOP), (0.05, TOP + 0.10), (0.10, TOP + 0.12), (0.17, TOP + 0.20), (0.17, TOP + 0.27), (0.30, TOP + 0.27), (0.30, TOP + 0.40),
                                            (0.46, TOP + 0.40), (0.46, h - 0.075), (0.62, h - 0.075), (0.62, h)], C.PLASTER)
    for w, d in ((0.62, 0.075), (0.36, 0.17)):              # shallow beams in two steps
        for u in CROSS:
            m.box(u - w / 2, F.V0 + 0.3, h - d, u + w / 2, F.V1 - 0.3, h, C.PLASTER, skip="TSN", grain=(0, 1, 0))
        for v in LONG:
            m.box(F.U0 + 0.3, v - w / 2, h - d - 0.004, F.U1 - 0.3, v + w / 2, h, C.PLASTER, skip="TWE", grain=(1, 0, 0))
    for u in CROSS[:3]:
        for v in (LONG[0], LONG[3]):
            B.prop("md_lantern", u, v, h - 0.17)
    mid = [(a + b) / 2 for a, b in zip([F.U1] + CROSS, CROSS + [F.U0])]
    for u in mid:
        for v in (F.AX - 10.0, F.AX - 5.0, F.AX, F.AX + 5.0, F.AX + 10.0):
            downlight(B, u, v, h, size=0.15, square=False, light=False)
            B.light("down", (u, v, h - 2.4), 3200, 2950)                # in the field it starts lower, or its cell would darken the ceiling
