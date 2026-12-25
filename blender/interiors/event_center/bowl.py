"""The arena: two long stands and one at the west end, their stairs, the corner entrances, the floor. `H` is one half (half.py)."""
import math

from ..kit.mesh import rect, unit
from . import facts as F
from .half import disc, turn
from .look import *

CUT = F.CUT


# ------------------------------------------------------------------------------------------------------------ stands
class Stand:
    """x runs back from the front edge, s along the stand."""

    def __init__(self, front, pitch, west):
        self.front, self.pitch, self.west = front, pitch, west

    def at(self, s, x, h=None):
        p = (self.front - x, s) if self.west else (s, self.front - x)
        return p if h is None else (*p, h)

    @property
    def face(self):
        return (1, 0, 0) if self.west else (0, 1, 0)

    def height(self, x):
        """What you walk on: a slope through the middle of the steps."""
        return F.COURT + F.RISE * (1 + (x - self.pitch / 4) / self.pitch)


SOUTH, WEST = Stand(F.S_FRONT, F.S_PITCH, False), Stand(F.W_FRONT, F.W_PITCH, True)
END = {False: F.S_U0, True: F.W_V}


def edge(st, x, seats=True):
    """Where the stand begins beside the corner entrance: along the stairs, the landing, the wall. seats=False: with stairs and landing."""
    line, (inner_foot, inner_head) = (F.WALL_A, (F.FOOT1[1], F.HEAD1[1])) if st.west else (F.WALL_B, (F.FOOT2[1], F.HEAD2[1]))
    c = st.front - x
    k = dict(u=c) if st.west else dict(v=c)
    wall = max(END[st.west], F.on_line(*line, **k))
    if not seats:
        return wall
    ax = 0 if st.west else 1
    if x <= st.front - inner_head[ax]:
        return F.on_line(inner_foot, inner_head, **k)
    if x < 7 * st.pitch - 1e-6:
        return inner_head[1 - ax]
    return wall


def breaks(st):
    ax = 0 if st.west else 1
    head = (F.HEAD1 if st.west else F.HEAD2)[1][ax]
    corner = (F.WALL_A if st.west else F.WALL_B)[0][ax]
    return [st.front - head, 7 * st.pitch, st.front - corner]


def side(st, x0, x1, seats=True):
    """The stand's edge from x0 to x1 as points (s, x)."""
    xs = [x0] + [b for b in breaks(st) if x0 + 1e-6 < b < x1 - 1e-6] + [x1]
    out = []
    for i, x in enumerate(xs):
        for e in ((1e-6,) if i == 0 else (-1e-6,) if i == len(xs) - 1 else (-1e-6, 1e-6)):
            p = (edge(st, x + e, seats), x)
            if not out or math.dist(p, out[-1]) > 1e-3:
                out.append(p)
    return out


def aisles(st):
    """[(from, to, first row)]"""
    if st.west:
        return [(*F.W_AISLES[0], 0), (*F.W_AISLES[1], 7)]
    return [(c - F.AISLE / 2, c + F.AISLE / 2, 7 if i == 0 else 0) for i, c in enumerate(F.S_AISLES)]


def rows(H, st, s0, s1):
    """The steps between s0 and s1 (None: the stand's own edge beside the entrance)."""
    m, p = H.m, st.pitch
    fr = st.face
    for k in range(F.ROWS):
        x0, x1, z = k * p, (k + 1) * p, F.tread(k)
        top, front = (PULL, PULL_R) if k < F.PULL_OUT else (STEP, STEP_D)
        left = side(st, x0, x1) if s0 is None else [(s0, x0), (s0, x1)]
        ring = [st.at(s, x, z) for s, x in left] + [st.at(s1, x1, z), st.at(s1, x0, z)]
        turn(m, ring, (0, 0, 1), top, grain=(0, 1, 0) if st.west else (1, 0, 0))
        a = left[0][0]
        turn(m, [st.at(a, x0, z - F.RISE), st.at(s1, x0, z - F.RISE), st.at(s1, x0, z), st.at(a, x0, z)], fr, front)
        if s0 is None:
            to = (0, -1, 0) if st.west else (-1, 0, 0)
            for (sa, xa), (sb, xb) in zip(left, left[1:]):
                if abs(xa - xb) > 1e-3 and k < 7:        # further up the parapet closes the side
                    turn(m, [st.at(sa, xa, max(F.COURT, z - 0.62)), st.at(sb, xb, max(F.COURT, z - 0.62)), st.at(sb, xb, z), st.at(sa, xa, z)], to, front)


def aisle(H, st, a0, a1, first):
    """Half steps, black edges, handrails."""
    m, p = H.m, st.pitch
    for k in range(first, F.ROWS + 1):
        z = F.COURT + F.RISE * k
        x = k * p
        top, front = (PULL, PULL_R) if k <= F.PULL_OUT - 1 else (STEP, STEP_D)
        turn(m, [st.at(a0, x - p / 2, z + 0.155), st.at(a1, x - p / 2, z + 0.155), st.at(a1, x, z + 0.155), st.at(a0, x, z + 0.155)], (0, 0, 1), top)
        turn(m, [st.at(a0, x - p / 2, z), st.at(a1, x - p / 2, z), st.at(a1, x - p / 2, z + 0.155), st.at(a0, x - p / 2, z + 0.155)], st.face, front)
        for a, sg in ((a0, -1), (a1, 1)):
            turn(m, [st.at(a, x - p / 2, z), st.at(a, x, z), st.at(a, x, z + 0.155), st.at(a, x - p / 2, z + 0.155)], (0, sg, 0) if st.west else (sg, 0, 0), front)
        for y, h in ((x - p / 2, z + 0.155), (x, z + F.RISE)):              # nosings
            if k == F.ROWS and h > F.UP - 0.01:
                continue
            col = NOSE if k > F.PULL_OUT - 1 else ("powder", "#9a8f63")
            turn(m, [st.at(a0, y - 0.004, h + 0.004), st.at(a1, y - 0.004, h + 0.004), st.at(a1, y + 0.05, h + 0.004), st.at(a0, y + 0.05, h + 0.004)], (0, 0, 1), col)
            turn(m, [st.at(a0, y - 0.004, h - 0.035), st.at(a1, y - 0.004, h - 0.035), st.at(a1, y - 0.004, h + 0.004), st.at(a0, y - 0.004, h + 0.004)], st.face, col)
    x, z = F.ROWS * p, F.COURT + F.RISE * F.ROWS + 0.155                      # the last step up to the doorway
    turn(m, [st.at(a0, x, z), st.at(a1, x, z), st.at(a1, x, F.UP), st.at(a0, x, F.UP)], st.face, STEP_D)
    # black loops at the side of the aisle: at its head and lower down
    for k in (18.1, 14.1, 10.1):
        x0, x1 = k * p, (k + 1.35) * p
        z = lambda x: st.height(x)
        s = a1 - 0.07
        m.tube([st.at(s, x0, z(x0) - 0.1), st.at(s, x0, z(x0) + 0.82), st.at(s, x0 + 0.08, z(x0) + 0.92), st.at(s, x1 - 0.08, z(x1) + 0.92), st.at(s, x1, z(x1) + 0.82), st.at(s, x1, z(x1) - 0.1)], 0.02, RAIL, 5)


def sections(st):
    """[(number, first s, last s, seats per row, spacing)] on the south half."""
    if st.west:
        return [(8, F.W_V, F.W_AISLES[1][0], 6, 0.52), (9, F.W_AISLES[1][1], F.W_AISLES[0][0], 12, None), (10, F.W_AISLES[0][1], F.AXIS, 7, None)]
    a = [(c - F.AISLE / 2, c + F.AISLE / 2) for c in F.S_AISLES]
    out = [(7, F.S_U0 + 0.1, a[0][0], 6, 0.52)]
    for i in range(6):
        out.append((6 - i, a[i][1], a[i + 1][0], 14, None))
    return out


def seats(H, st):
    """Seats as data, as many per section as the published plan has, and one line per row that stops a body."""
    p = st.pitch
    half = 0.25
    total = 0
    for no, s0, s1, n, gap in sections(st):
        number = no if not H.north else 20 - no
        want = F.SEATS[number] // (2 if no == 10 else 1)
        gap = gap or (s1 - s0) / n
        mid = s1 - gap * n / 2 - 0.04 if no in (7, 8) else (s0 + s1) / 2          # the short sections keep to their aisle
        place = []
        for k in range(F.ROWS):
            for i in range(n):
                s = mid + (i - (n - 1) / 2) * gap
                room = min(s - half - edge(st, x) for x in ((k + 0.45) * p, (k + 1) * p - 0.02))
                if room > -0.1:                             # an arm may stand over the edge
                    place.append((room, k, i, s))
        if no == 1:                                         # room for wheelchairs in the last row
            place = [q for q in place if not (q[1] == F.ROWS - 1 and q[2] < 9)]
        extra = len(place) - want
        if extra < 0:
            raise ValueError("section %d: only %d of %d seats fit" % (number, len(place), want))
        place = sorted(place)[extra:]
        total += len(place)
        for k in range(F.ROWS):
            row = sorted(q[3] for q in place if q[1] == k)
            if not row:
                continue
            z = F.tread(k)
            for s in row:
                H.prop("ec_seat", *st.at(s, (k + 1) * p - 0.24), z, 0 if st.west else 90)
            H.stop(st.at(row[0] - half, (k + 1) * p - 0.05), st.at(row[-1] + half, (k + 1) * p - 0.05), z - 0.1, z + 0.9, clear=True)
            if k == F.PULL_OUT:                             # rail along the front of the concrete rows
                x = k * p + 0.03
                a, b = row[0] - half, row[-1] + half
                H.m.tube([st.at(a, x, z - 0.05), st.at(a, x, z + 0.72), st.at(a + 0.08, x, z + 0.80), st.at(b - 0.08, x, z + 0.80), st.at(b, x, z + 0.72), st.at(b, x, z - 0.05)], 0.021, SILVER, 5)
                for i in range(1, 4):
                    s = a + (b - a) * i / 4
                    H.m.cyl(st.at(s, x, z - 0.02), st.at(s, x, z + 0.79), 0.016, SILVER, 5)
    return total


def air(H, st, id, zone, s1, lefty=True, s0=None):
    """Rooms in strips of three rows, so that the space under the steps does not count as air."""
    p = st.pitch
    for j in range(0, F.ROWS, 3):
        x0, x1 = j * p, min(F.ROWS, j + 3) * p
        left = side(st, x0, x1, False) if lefty else [(s0, x0), (s0, x1)]
        v = F.S_FRONT - (x0 + x1) / 2
        hi = F.DECK - 0.1 if st.west else min(F.DECK - 0.1, F.slope_h(v))
        H.room("%s.%d" % (id, j), "arena", [st.at(s, x) for s, x in left] + [st.at(s1, x1), st.at(s1, x0)], F.tread(j) - 0.15, hi, name="Seats", zone=zone)


# ------------------------------------------------------------------------------------------------- corner entrances
def diagonal(H, id, foot, head, to_inner):
    """The wide stair between a stand and the corner entrance."""
    m = H.m
    n, r = F.STEPS, (F.LANDING - F.COURT) / F.STEPS
    P = lambda e, t, z: (*F.lerp(foot[e], head[e], t), z)
    d = unit((head[0][0] + head[1][0] - foot[0][0] - foot[1][0], head[0][1] + head[1][1] - foot[0][1] - foot[1][1], 0))
    for i in range(n):
        t0, t1, z = i / (n - 1), (i + 1) / (n - 1), F.COURT + (i + 1) * r
        turn(m, [P(0, t0, z - r), P(1, t0, z - r), P(1, t0, z), P(0, t0, z)], (-d[0], -d[1], 0), STEP_D)
        if i < n - 1:
            turn(m, [P(0, t0, z), P(1, t0, z), P(1, t1, z), P(0, t1, z)], (0, 0, 1), STEP)
            turn(m, [P(1, t0, z - 0.3), P(1, t1, z - 0.3), P(1, t1, z), P(1, t0, z)], (*to_inner, 0), STEP_D)
        e = 0.05 / 8.1
        turn(m, [P(0, t0, z + 0.004), P(1, t0, z + 0.004), P(1, t0 + e, z + 0.004), P(0, t0 + e, z + 0.004)], (0, 0, 1), NOSE)
    a, b = F.lerp(foot[0], foot[1], 0.5), F.lerp(head[0], head[1], 0.5)
    H.walk(id, [foot[0], foot[1], head[1], head[0]], slope=(*a, F.COURT + r / 2, *b, F.LANDING), riser=round(r, 3))


def parapet(H, a, b, tops, back):
    """Sloping wall between the entrance and the stairs. tops: [(t, height)]. back: towards the stairs."""
    m, t = H.m, 0.18
    P = lambda s, z, o=0.0: (*(x + y * o for x, y in zip(F.lerp(a, b, s), back)), z)
    n = (back[0], back[1], 0)
    away = (-back[0], -back[1], 0)
    foot = [P(0, F.COURT), P(1, F.COURT)]
    turn(m, foot + [P(s, h) for s, h in tops[::-1]], away, CREAM_L)
    turn(m, [P(0, F.COURT, t), P(1, F.COURT, t)] + [P(s, h, t) for s, h in tops[::-1]], n, CREAM)
    turn(m, [P(1, F.COURT), P(1, F.COURT, t), P(1, tops[-1][1], t), P(1, tops[-1][1])], (b[0] - a[0], b[1] - a[1], 0), CREAM)
    for (s0, h0), (s1, h1) in zip(tops, tops[1:]):
        turn(m, [P(s0, h0), P(s1, h1), P(s1, h1, t), P(s0, h0, t)], (0, 0, 1), CREAM_L)
        turn(m, [P(s0, h0 - 0.42, -0.012), P(s1, h1 - 0.42, -0.012), P(s1, h1 - 0.30, -0.012), P(s0, h0 - 0.30, -0.012)], away, BLUE)
    m.tube([P(s, h + 0.10, t / 2) for s, h in tops], 0.022, RAIL, 6, caps=True)
    top = lambda s: next(h0 + (h1 - h0) * (s - s0) / (s1 - s0) for (s0, h0), (s1, h1) in zip(tops, tops[1:]) if s <= s1 + 1e-9)
    for i in range(9):
        s = i / 8
        q = P(s, top(s) - 0.02, t / 2)
        m.cyl(q, (*q[:2], q[2] + 0.12), 0.012, RAIL, 5)
    for i in range(8):
        for o in (0.0, t):
            H.stop(P(i / 8, 0, o)[:2], P((i + 1) / 8, 0, o)[:2], F.COURT - 0.3, top(i / 8) + 0.12)
    H.stop(P(1, 0)[:2], P(1, 0, t)[:2], F.COURT - 0.3, tops[-1][1])


CORNER = (F.S_U0, F.W_V)
CORBELS = [(2.95, 3.40, 0.10), (3.40, 3.95, 0.36), (3.95, 4.50, 0.60)]


def corner(H):
    """The walls over the entrance meet in a blue column on three blue steps."""
    m = H.m
    a, b = F.WALL_A[0], F.WALL_B[0]
    L = lambda t: (F.lerp(a, CORNER, t), F.lerp(b, CORNER, t))
    to = unit((CORNER[0] - (a[0] + b[0]) / 2, CORNER[1] - (a[1] + b[1]) / 2, 0))
    last = 0.0
    for z0, z1, t in [*CORBELS, (4.50, 14.6, 0.80)]:
        p, q = L(t)
        turn(m, [(*p, z0), (*q, z0), (*q, z1), (*p, z1)], to, BLUE)
        p0, q0 = L(last)
        turn(m, [(*p0, z0), (*q0, z0), (*q, z0), (*p, z0)], (0, 0, -1), BLUE_D)
        H.stop(p, q, z0, z1)
        turn(m, [(*a, z0), (*p, z0), (*p, z1), (*a, z1)], (0, 1, 0), CREAM)
        turn(m, [(*b, z0), (*q, z0), (*q, z1), (*b, z1)], (1, 0, 0), CREAM)
        last = t
    p, q = L(0.80)
    turn(m, [(*p, 14.6), (*q, 14.6), (*q, F.DECK), (*p, F.DECK)], to, CREAM)
    turn(m, [(*a, 14.6), (*p, 14.6), (*p, F.DECK), (*a, F.DECK)], (0, 1, 0), CREAM)
    turn(m, [(*b, 14.6), (*q, 14.6), (*q, F.DECK), (*b, F.DECK)], (1, 0, 0), CREAM)
    # end walls of the two stands
    lo = F.HALL_TOP                                         # below it are the hall and, in the north, the passage into it
    turn(m, [(F.W_BACK, F.W_V, lo), (*a, lo), (*a, F.DECK), (F.W_BACK, F.W_V, F.DECK)], (0, 1, 0), CREAM)
    turn(m, [(F.S_U0, F.S_BACK, F.COURT), (*b, F.COURT), (*b, F.DECK), (F.S_U0, F.SLOPE[1][0], F.DECK), (F.S_U0, F.S_BACK, F.slope_h(F.S_BACK))], (1, 0, 0), CREAM)
    H.stop((F.W_BACK, F.W_V), a, lo, F.DECK)
    H.stop((F.S_U0, F.S_BACK), b, F.COURT - 0.3, F.DECK)
    H.stop(a, L(0.8)[0], 4.5, F.DECK)
    H.stop(b, L(0.8)[1], 4.5, F.DECK)
    # white fields that climb with the rows
    for i in range(4):
        u = -14.0 - 2.05 * i
        z = 4.6 + 0.72 * i
        turn(m, [(u, F.W_V + 0.02, z), (u - 2.05, F.W_V + 0.02, z), (u - 2.05, F.W_V + 0.02, z + 2.6), (u, F.W_V + 0.02, z + 2.6)], (0, 1, 0), PANEL)
        v = -18.3 - 2.0 * i
        turn(m, [(F.S_U0 + 0.02, v, z), (F.S_U0 + 0.02, v - 2.0, z), (F.S_U0 + 0.02, v - 2.0, z + 2.6), (F.S_U0 + 0.02, v, z + 2.6)], (1, 0, 0), PANEL)


def entrance(H):
    """Floor-level way in between the stands: parapets, stairs, landings."""
    a, b = F.WALL_A, F.WALL_B
    out = lambda w, sg: (lambda d: (-d[1] * sg, d[0] * sg))(unit((w[1][0] - w[0][0], w[1][1] - w[0][1], 0)))
    parapet(H, *a, [(0, 3.95), (0.36, F.LANDING + 1.0), (1, 1.12)], out(a, 1))
    parapet(H, *b, [(0, 3.95), (0.35, F.LANDING + 1.0), (1, 1.12)], out(b, -1))
    diagonal(H, "@.stair.w", F.FOOT1, F.HEAD1, (-1, 1))
    diagonal(H, "@.stair.s", F.FOOT2, F.HEAD2, (1, -1))
    m = H.m
    u7, v7 = F.W_FRONT - 7 * F.W_PITCH, F.S_FRONT - 7 * F.S_PITCH
    ring = [(u7, F.HEAD1[1][1]), F.HEAD1[1], F.HEAD1[0], F.lerp(*a, 0.36), (u7, F.on_line(*a, u=u7))]
    m.flat(ring, F.LANDING, STEP)
    H.walk("@.landing.w", ring, F.LANDING)
    ring = [(F.HEAD2[1][0], v7), F.HEAD2[1], F.HEAD2[0], F.lerp(*b, 0.35), (F.on_line(*b, v=v7), v7)]
    m.flat(ring, F.LANDING, STEP)
    H.walk("@.landing.s", ring, F.LANDING)
    H.room("@.way", "corridor", [a[0], a[1], b[1], b[0]], F.COURT, F.DECK - 0.1, name="Corner entrance", level="ground", zone="bowl_w")


# ----------------------------------------------------------------------------------------------- walls round the bowl
def doorway_wall(H, st, s0, s1, top):
    """The solid parts of the wall behind the last row, as seen from the seats: white fields, doorways at the aisles, section numbers."""
    m = H.m
    x = F.ROWS * st.pitch
    gaps = sorted((a, b) for a, b, _ in aisles(st) if a > s0 - 0.01 and b < s1 + 0.01)
    cuts = [s0] + [q for g in gaps for q in g] + [s1]
    P = lambda s, z, o=0.0: st.at(s, x - o, z)
    for i in range(len(cuts) - 1):
        a, b = cuts[i], cuts[i + 1]
        if b - a < 0.02:
            continue
        lo = F.UP + 2.2 if i % 2 else F.UP - 0.31
        turn(m, [P(a, lo), P(b, lo), P(b, top), P(a, top)], st.face, CREAM)
        if i % 2:
            s = (a + b) / 2
            H.prop("exit_sign", *st.at(s, x - 0.08), F.UP + 2.62, 0 if st.west else 90)
        elif b - a > 1.6:
            n = max(1, round((b - a) / 4))
            w = (b - a) / n
            for j in range(n):
                turn(m, [P(a + w * j + 0.35, F.UP + 0.75, 0.02), P(a + w * (j + 1) - 0.35, F.UP + 0.75, 0.02), P(a + w * (j + 1) - 0.35, F.UP + 2.45, 0.02), P(a + w * j + 0.35, F.UP + 2.45, 0.02)], st.face, PANEL)


def edge_riser(H, s0, s1):
    """The edge of the concourse floor behind the last row, where no wall stands on it."""
    x = F.ROWS * SOUTH.pitch
    turn(H.m, [SOUTH.at(s0, x, F.UP - 0.31), SOUTH.at(s1, x, F.UP - 0.31), SOUTH.at(s1, x, F.UP), SOUTH.at(s0, x, F.UP)], SOUTH.face, STEP_D)


def number(H, a, b, z, no, size=0.6):
    """Blue plate with a section number on the wall a -> b, seen from the right-hand side."""
    L = math.dist(a, b)
    d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (d[1], -d[0])
    c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    q = lambda s, h, o: (c[0] + d[0] * s + n[0] * o, c[1] + d[1] * s + n[1] * o, z + h)
    k = size / 2
    turn(H.m, [q(-k, 0, 0.02), q(k, 0, 0.02), q(k, size, 0.02), q(-k, size, 0.02)], (*n, 0), BLUE)
    H.text(q(-k, 0, 0.02)[:2], q(k, 0, 0.02)[:2], z + size * 0.25, size * 0.5, str(20 - no if H.north and no != 10 else no), WHITE)


def pylon(H, no, u):
    """Carries a roof truss: a shaft with a stepped head, a tile medallion and the section's number."""
    m = H.m
    v0, v1 = F.S_BACK - 1.02, F.S_BACK - 0.02
    m.box(u - 0.62, v0, F.UP - 0.31, u + 0.62, v1, 10.1, CREAM_L, skip="TB")
    for s in (-1, 1):
        m.box(u + s * 0.66, v0 - 0.05, F.UP, u + s * 1.02, v1 - 0.25, F.UP + 1.95, BRICK, skip="B")
    for i, (z0, z1, w) in enumerate(((9.9, 10.15, 0.74), (10.15, 10.45, 0.88), (10.45, 12.35, 1.05), (12.35, 12.62, 0.86))):
        m.box(u - w, v0 - (w - 0.62), z0, u + w, v1 + (w - 0.62), z1, CREAM_L)
    front = v1 + 0.43
    for (c, d, n) in (((u, front, 11.4), (-1, 0), (0, 1)), ((u - 1.05, (v0 + v1) / 2, 11.4), (0, -1), (-1, 0)), ((u + 1.05, (v0 + v1) / 2, 11.4), (0, 1), (1, 0))):
        medallion(m, c, d, n, 0.78)
    number(H, (u + 0.5, v1 + 0.0), (u - 0.5, v1 + 0.0), 9.2, no, 0.56)
    H.block(rect(u - 0.62, v0, u + 0.62, v1), F.UP - 0.4, 12.6)
    H.stop((u - 1.02, v0 - 0.05), (u - 1.02, v1 - 0.25), F.UP - 0.1, F.UP + 1.95)
    H.stop((u + 1.02, v0 - 0.05), (u + 1.02, v1 - 0.25), F.UP - 0.1, F.UP + 1.95)
    H.stop((u - 1.02, v0 - 0.05), (u + 1.02, v0 - 0.05), F.UP - 0.1, F.UP + 1.95)


def medallion(m, c, d, n, r):
    """Dark tiles: a ring round nested diamonds."""
    dark = ("tile", "#3a2a2c")
    disc(m, c, d, n, r * 0.86, r, dark, 24, 0.012)
    P = lambda x, y: (c[0] + d[0] * x + n[0] * 0.012, c[1] + d[1] * x + n[1] * 0.012, c[2] + y)
    for r0, r1 in ((0.62, 0.40), (0.18, 0.0)):
        a, b = r * r0 * 1.15, r * r1 * 1.15
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            turn(m, [P(sx * a, 0), P(0, sy * a), P(0, sy * b), P(sx * b, 0)] if b else [P(sx * a, 0), P(0, sy * a), P(0, 0)], (*n, 0), dark)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        x, y, k = sx * r * 0.50, sy * r * 0.50, r * 0.11
        turn(m, [P(x - k, y - k), P(x + k, y - k), P(x + k, y + k), P(x - k, y + k)], (*n, 0), dark)


def piers(H, zone):
    """Low brick piers beside the head of each open aisle."""
    for c in F.S_AISLES:
        if F.OPEN[0] < c < F.OPEN[1] and (c < CUT) == (zone == "bowl_w"):
            for s in (-1, 1):
                u = c + s * 1.12
                v = F.S_BACK - 0.02
                H.m.box(u - 0.24, v - 0.55, F.UP, u + 0.24, v, F.UP + 1.12, BRICK, skip="B")
                H.m.box(u - 0.27, v - 0.58, F.UP + 1.12, u + 0.27, v + 0.03, F.UP + 1.18, ("satin", "#3a2320"))
                H.block(rect(u - 0.24, v - 0.55, u + 0.24, v), F.UP - 0.1, F.UP + 1.18)


# ----------------------------------------------------------------------------------------------------- floor, east end
def floor(H, zone):
    m = H.m
    if zone == "bowl_w":
        lo = F.S_FRONT - 0.5
        m.flat([(-6.2, F.on_line(*F.WALL_A, u=-6.2)), F.WALL_A[1], F.WALL_B[1], (F.on_line(*F.WALL_B, v=lo), lo), (CUT, lo), (CUT, F.AXIS), (-6.2, F.AXIS)], F.COURT, FLOOR)
        m.flat([F.WALL_A[0], F.WALL_B[0], F.WALL_B[1], F.WALL_A[1]], F.COURT, BROWN)       # the hall's polished floor runs out to the arena
    else:
        m.flat(rect(CUT, F.S_FRONT - 0.5, F.S_U1, F.AXIS), F.COURT, FLOOR)
        m.flat(rect(47.6, -14.2, F.S_U1, F.S_FRONT - 0.5), F.COURT, FLOOR)


def court(m, zone):
    """A plain basketball floor in neutral colours, without lettering. Drawn whole, not by halves."""
    w = zone == "bowl_w"
    c = lambda a, b: (max(a, F.APRON[0]) if w else max(a, CUT), min(b, CUT) if w else min(b, F.APRON[2]))
    z = F.COURT + 0.02
    u0, v0, u1, v1 = F.APRON
    (mu, mv), L, W = F.COURT_MID, F.COURT_L, F.COURT_W
    a0, a1 = c(u0, u1)
    wood, dark, line = ("oak", "#f2dcb8"), ("oak", "#8f7f6c"), ("satin", "#f4f2ea")
    e0, e1 = mu - L / 2, mu + L / 2
    f0, f1 = mv - W / 2, mv + W / 2
    m.flat(rect(a0, v0, a1, f0), z, dark, grain=(1, 0, 0))
    m.flat(rect(a0, f1, a1, v1), z, dark, grain=(1, 0, 0))
    m.flat(rect(*((a0, f0, e0, f1) if w else (e1, f0, a1, f1))), z, dark, grain=(1, 0, 0))
    m.flat(rect(*((e0, f0, CUT, f1) if w else (CUT, f0, e1, f1))), z, wood, grain=(1, 0, 0))
    for (x0, y0, x1, y1, n) in ((a0, v0, a1, v0, (0, -1, 0)), (a0, v1, a1, v1, (0, 1, 0)), (*((u0, v0, u0, v1) if w else (u1, v0, u1, v1)), (-1 if w else 1, 0, 0))):
        turn(m, [(x0, y0, F.COURT), (x1, y1, F.COURT), (x1, y1, z), (x0, y0, z)], n, dark)
    h = z + 0.006

    def bar(x0, y0, x1, y1, col=line):
        x0, x1 = c(min(x0, x1), max(x0, x1))
        if x1 > x0:
            m.flat(rect(x0, min(y0, y1), x1, max(y0, y1)), h, col)

    def arc(x, y, r, a, b, n, t=0.05):
        for i in range(n):
            p, q = math.radians(a + (b - a) * i / n), math.radians(a + (b - a) * (i + 1) / n)
            P = [(x + k * math.cos(g), y + k * math.sin(g)) for k, g in ((r, p), (r + t, p), (r + t, q), (r, q))]
            if all((g[0] <= CUT + 0.03) == w for g in P):
                m.flat(P, h, line)
    t = 0.05
    for y in (f0 - t, f1):
        bar(e0 - t, y, e1 + t, y + t)
    for x in (e0 - t, e1):
        bar(x, f0, x + t, f1)
    bar(mu - t / 2, f0, mu + t / 2, f1)
    arc(mu, mv, 1.83, 0, 360, 48)
    for sg, e in ((1, e0), (-1, e1)):
        x = lambda d: e + sg * d
        g0, g1 = mv - 1.83, mv + 1.83
        if (e < CUT) == w:
            m.flat(rect(min(x(0), x(5.79)), g0, max(x(0), x(5.79)), g1), h - 0.002, ("oak", "#7d8791"), grain=(1, 0, 0))
        for y in (g0, g1 - t):
            bar(x(0), y, x(5.79), y + t)
        bar(x(5.79 - t), g0, x(5.79), g1)
        for y in (mv - 6.70, mv + 6.70 - t):
            bar(x(0), y, x(2.4), y + t)
        arc(x(1.575), mv, 6.70, -83 if sg > 0 else 97, 83 if sg > 0 else 263, 40)
        arc(x(5.79), mv, 1.83, -90 if sg > 0 else 90, 90 if sg > 0 else 270, 20)
        arc(x(1.575), mv, 1.22, -90 if sg > 0 else 90, 90 if sg > 0 else 270, 14)


def east(H):
    """The east end as it looks on event days: a black curtain in front of the folded bleachers, a dark screen above."""
    m = H.m
    u = F.S_U1
    v0, v1 = -14.2, F.AXIS
    n = 64
    P = lambda i, z: (u - 0.35 - (0.11 if i % 2 else 0.0), v0 + 0.9 + (v1 - v0 - 0.9) * i / n, z)
    for i in range(n):
        turn(m, [P(i, F.COURT + 0.02), P(i + 1, F.COURT + 0.02), P(i + 1, 6.5), P(i, 6.5)], (-1, 0, 0), CURTAIN)
    turn(m, [(u, v0, 6.4), (u, v1, 6.4), (u, v1, F.DECK), (u, v0, F.DECK)], (-1, 0, 0), NIGHT)
    turn(m, [(u, v0, F.COURT), (u, F.S_BACK, F.COURT), (u, F.S_BACK, F.slope_h(F.S_BACK)), (u, F.SLOPE[1][0], F.DECK), (u, v0, F.DECK)], (-1, 0, 0), CREAM)
    m.box(u - 0.62, -8.2, 6.75, u - 0.30, v1, 10.15, BLACK, skip="EN")
    m.box(u - 0.64, -8.05, 6.9, u - 0.62, v1, 10.0, ("lamp_soft", "#1a2a5c"), skip="EN")
    # blue column on steps
    m.box(u - 0.55, v0 - 0.5, 6.8, u, v0 + 0.5, 14.6, BLUE, skip="EB")
    for i, (z0, z1) in enumerate(((6.2, 6.8), (5.6, 6.2), (5.0, 5.6))):
        m.box(u - 0.7 - 0.25 * i, v0 - 0.8 - 0.4 * i, z0, u, v0 + 0.8 + 0.4 * i, z1, BLUE, skip="E")
    H.stop((u - 0.45, F.AXIS), (u - 0.45, F.S_FRONT), F.COURT - 0.3, 6.5)
    H.stop((u, F.S_FRONT + 0.01), (u, F.S_BACK), F.COURT - 0.3, F.DECK)
    H.stop((u - 0.45, F.S_FRONT), (u, F.S_FRONT), F.COURT - 0.3, 6.5)


# ------------------------------------------------------------------------------------------------------------ all of it
def build(H):
    H.on("ground")
    st, wt = SOUTH, WEST
    x_top = F.ROWS * F.S_PITCH
    n = 0
    # west half: corner entrance, west stand, near part of the long stand
    H.zone("bowl_w")
    rows(H, wt, None, F.AXIS)
    rows(H, st, None, CUT)
    for a, b, k in aisles(wt):
        aisle(H, wt, a, b, k)
    for a, b, k in aisles(st):
        if b < CUT:
            aisle(H, st, a, b, k)
    n += seats(H, wt)
    entrance(H)
    corner(H)
    doorway_wall(H, wt, F.W_V, F.AXIS, F.DECK)
    doorway_wall(H, st, F.S_U0, F.OPEN[0], F.slope_h(F.S_BACK))
    for no, s in ((8, -13.4), (9, -7.1), *(() if H.north else ((10, F.AXIS),))):
        number(H, (F.W_BACK, s - 0.4), (F.W_BACK, s + 0.4), 9.6, no)
    number(H, (-7.4, F.S_BACK), (-8.2, F.S_BACK), 9.6, 7)
    floor(H, "bowl_w")
    air(H, wt, "@.west", "bowl_w", F.AXIS)
    air(H, st, "@.long.w", "bowl_w", CUT)
    H.room("@.court.w", "arena", [(F.W_FRONT, -7.85), F.WALL_A[1], F.WALL_B[1], (-1.5, F.S_FRONT), (CUT, F.S_FRONT), (CUT, F.AXIS), (F.W_FRONT, F.AXIS)], F.COURT, F.DECK - 0.1, name="Arena floor", zone="bowl_w")
    for no, u in F.PYLONS.items():
        if u < CUT:
            pylon(H, no, u)
    piers(H, "bowl_w")
    edge_riser(H, F.OPEN[0], CUT)
    # east half
    H.zone("bowl_e")
    edge_riser(H, CUT, F.OPEN[1])
    rows(H, st, CUT, F.S_U1)
    for a, b, k in aisles(st):
        if b > CUT:
            aisle(H, st, a, b, k)
    n += seats(H, st)
    doorway_wall(H, st, F.OPEN[1], F.S_U1, F.slope_h(F.S_BACK))
    number(H, (43.9, F.S_BACK), (43.1, F.S_BACK), 9.6, 1)
    floor(H, "bowl_e")
    east(H)
    air(H, st, "@.long.e", "bowl_e", F.S_U1, False, CUT)
    H.room("@.court.e", "arena", rect(CUT, F.S_FRONT, F.S_U1, F.AXIS), F.COURT, F.DECK - 0.1, name="Arena floor", zone="bowl_e")
    for no, u in F.PYLONS.items():
        if u > CUT:
            pylon(H, no, u)
    piers(H, "bowl_e")
    # what you walk on
    ring = [st.at(s, x) for s, x in side(st, 0, x_top)] + [(F.S_U1, F.S_BACK), (F.S_U1, F.S_FRONT)]
    H.walk("@.long", ring, slope=(F.S_U1, F.S_FRONT, st.height(0), F.S_U1, F.S_BACK, st.height(x_top)), riser=0.155)
    return n


def west_walk(B):
    """The west stand's slope in one piece across the axis."""
    wt = WEST
    x = F.ROWS * F.W_PITCH
    half = [wt.at(s, q) for s, q in side(wt, 0, x)]
    ring = half + [(u, 2 * F.AXIS - v) for u, v in reversed(half)]
    B.walk("west", ring, slope=(F.W_FRONT, F.AXIS, wt.height(0), F.W_BACK, F.AXIS, wt.height(x)), riser=0.155)
    B.walk("floor", rect(-14, -18.3, F.S_U1, 20.0), F.COURT)


def furnish(B):
    """What stands on the floor for a basketball evening: baskets, the table, chairs for two teams and behind the west end line."""
    B.on("ground")
    (mu, mv), L, W = F.COURT_MID, F.COURT_L, F.COURT_W
    z = F.COURT + 0.02
    B.zone("bowl_w")
    B.prop("ec_hoop", mu - L / 2 + 1.22, mv, z, 0)
    B.zone("bowl_e")
    B.prop("ec_hoop", mu + L / 2 - 1.22, mv, z, 180)
    side = mv - W / 2 - 1.15
    for i in range(4):
        B.prop("ec_scorer", mu + (i - 1.5) * 2.4, side, z, 90)
    for i in range(12):
        B.prop("ec_chair", mu + (i - 5.5) * 0.72, side - 0.85, F.COURT if side - 0.85 < F.APRON[1] else z, 90)
    for sg in (-1, 1):
        for i in range(14):
            B.prop("ec_chair", mu + sg * (5.9 + i * 0.58), side + 0.1, z, 90)
    for r in range(2):
        for i in range(26):
            if abs(i - 12.5) > 1:
                B.prop("ec_chair", 2.6 - 0.95 * r, mv + (i - 12.5) * 0.56, F.COURT, 0)
    for u, v in ((-3.2, -7.2), (0.9, -8.6), (-3.2, 8.9), (0.9, 10.3)):
        B.prop("bin_grey", u + 0.5, v + (0.9 if v < 0 else -0.9), F.COURT, 0)
