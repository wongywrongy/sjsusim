"""SJSU South Parking Garage (w25774762): 132 x 87 m on San Salvador Street between 6th and 7th.

Measured (lidar, footprint, 2026 aerial): one continuous helix. The two long halves are ramps (3 m over 90 m), joined by level cross
decks at both ends; east cross decks at 12.52, 9.47, 6.42, 3.37 and -0.10, west ones at 11.05, 8.0, 4.95, 1.9 and -0.90, and the
roof's dead end at 14.10. Stall rows, lamp posts, four stair towers, four car openings. From photos: cream concrete, red-brown rails.
Guessed: the campus side (as San Salvador Street), stalls of the lower levels, the ramp outside the west exit, tower details.
"""
from garage import Garage, lerp
from lib.geo import WF
import kit

OSM, NAME = "w25774762", "garage_south"
U0, U1, V0, V1, X = -66.0, 66.0, -43.5, 43.6, 45.0
E = [-0.10, 3.37, 6.42, 9.47, 12.52]
W = [-0.90, 1.90, 4.95, 8.00, 11.05, 14.10]
GAP = 0.12                                                                    # half the joint between the halves
BAY = [-44.0 + 8.8 * i for i in range(11)]
AISLES = (35.0, 20.3, 7.0, -8.7, -22.5, -37.4)
COLS = (28.0, 14.0, -16.3, -30.2)
NW, NE = (-50.75, -44.6, V1, 47.4), (43.9, 50.4, V1, 47.4)
SW, SE = (-50.75, -44.6, -47.8, V0), (43.9, 50.4, -47.8, V0)
LAND = 1.35
COLORS = {"wall": "#ddd0ae", "column": "#d8caa7", "ceiling": "#c2b799", "deck": "#969285", "stair": "#d6cbb0", "rail": "#8f4f40", "line": "#eceae0", "beam": "#cabd9c"}
# openings in the street fronts of the lowest level: side, from, to
CARS = {"N": (56.2, 62.2), "S": (22.4, 28.4), "W": (-29.0, -23.0), "E": (-7.7, -1.7)}


def zf(k):
    def f(u, v):
        t = min(1.0, max(0.0, (u + X) / (2 * X)))
        return lerp(W[k] if v > 0 else W[k + 1], E[k], t)
    return f


def build(lod):
    g = Garage(NAME, OSM, lod, COLORS)
    S = g.S

    def roof(u, v):
        if V0 <= v <= V1 and U0 <= u <= U1:
            return zf(4)(u, v)
        return -9.0

    g.roof = roof
    g.depth = lambda u, v: min(u - U0, U1 - u, v - V0, V1 - v)

    def keep(u, v, k):
        if k == 0:
            if (v > 36 and 54 < u < 64.5) or (v < -36 and 20.5 < u < 30.5) or (u < -60 and -30.5 < v < -21.5) or (u > 59 and -9.5 < v < 0):
                return False
        if abs(v) > 40 and (-52.5 < u < -48 or 47.5 < u < 52):
            return False
        return abs(v) > 1.2 or abs(u) < 44

    g.keep = keep
    cell = 9.0
    # ---- decks
    for k in range(5):
        so = k > 0
        g.deck("east %d" % k, X, U1, V0, V1, E[k], soffit=so, cell=cell)
        g.deck("north ramp %d" % k, -X, X, GAP, V1, W[k], E[k], soffit=so, cell=cell)
        g.deck("south ramp %d" % k, -X, X, V0, -GAP, W[k + 1], E[k], soffit=so, cell=cell)
        g.deck("west n%d" % k, U0, -X, 0.0, V1, W[k], soffit=so, cell=cell)
        g.deck("west s%d" % (k + 1), U0, -X, V0, 0.0, W[k + 1], soffit=so, cell=cell)
        # the joint between the halves: curb and rails on each side, a full parapet on the roof
        for v, p, q in ((GAP, (-X, GAP), (X, GAP)), (-GAP, (X, -GAP), (-X, -GAP))):
            z = tuple(zf(k)(a, v * 9) for a in (p[0], q[0]))
            low = (z[0] - 0.5, z[1] - 0.5) if k else (-2.6, -2.6)
            top = 1.0 if k == 4 and v < 0 else 0.22
            g.bar(p, q, -0.16, 0.0, low, (z[0] + top, z[1] + top), seg=9.0, skip="B")
            if top < 1:
                g.rails(p, q, z, hs=(0.6, 1.02), post=3.0, o=-0.08)
            g.guard(p, q, z)
    g.box(U0, -X, -0.2, 0.0, W[4] - 0.2, W[5] + 1.0, "conc", "wall", "B")
    g.guard((U0, -0.1), (-X, -0.1), W[5])
    g.box(U0, -X, 0.0, 0.2, W[0] - 1.6, W[1] - 0.2, "conc", "wall", "TB", walk=True)                                   # end of the lowest level
    for name, r, sl in (("east", (X, U1 - 1, V0 + 1, V1 - 1), None), ("north", (-X, X, 0.3, V1 - 1), ((-X, 9), W[0] - 0.35, (X, 9), E[0] - 0.35)),
                        ("south", (-X, X, V0 + 1, -0.3), ((-X, -9), W[1] - 0.35, (X, -9), E[0] - 0.35)), ("west n", (U0 + 1, -X, 0.3, V1 - 1), W[0] - 0.35), ("west s", (U0 + 1, -X, V0 + 1, -0.3), W[1] - 0.35)):
        if isinstance(sl, tuple):
            S.ground("south garage floor, " + name, r, slope=sl)
        else:
            S.ground("south garage floor, " + name, r, E[0] - 0.35 if sl is None else sl)
    # the ways out through the north and south walls: the ground stays under the deck right up to the wall, and meets it outside
    (a, b), (c, d) = CARS["N"], CARS["S"]
    south = lambda dz: ((c, -9), zf(0)(c, -9) + dz, (d, -9), zf(0)(d, -9) + dz)      # noqa: E731
    S.ground("south garage way out to 7th Street, inside", (a - 0.8, b + 0.8, V1 - 1, V1 + 0.1), E[0] - 0.35)
    S.ground("south garage way out to 7th Street, outside", (a - 0.8, b + 0.8, V1 + 0.1, V1 + 1.2), E[0] - 0.02)
    S.ground("south garage way out to San Salvador Street, inside", (c - 0.8, d + 0.8, V0 - 0.1, V0 + 1), slope=south(-0.35))
    S.ground("south garage way out to San Salvador Street, outside", (c - 0.8, d + 0.8, V0 - 1.2, V0 - 0.1), slope=south(-0.02))
    # ---- street fronts
    def front(k, side, p, q, z):
        """Parapet with rails along p -> q at deck heights z (pair); left out where cars or stairs pass."""
        ax = 0 if side in "NS" else 1
        a, b = p[ax], q[ax]
        cuts = [(-50.75, -49.4, "stair"), (49.05, 50.4, "stair")] if side in "NS" else []
        if k == 0:
            cuts.append((*CARS[side], "car"))
        lo, hi = min(a, b), max(a, b)
        cuts = sorted((max(lo, c0), min(hi, c1), w) for c0, c1, w in cuts if c1 > lo and c0 < hi)
        spans, at = [], lo
        for c0, c1, w in cuts:
            spans += [(at, c0, "wall"), (c0, c1, w)]
            at = c1
        spans.append((at, hi, "wall"))
        zz = lambda t: lerp(z[0], z[1], (t - a) / (b - a))  # noqa: E731
        for c0, c1, w in spans:
            if c1 - c0 < 0.02:
                continue
            m0, m1 = (c0, c1) if b > a else (c1, c0)
            P, Q = ((m0, p[1]), (m1, p[1])) if ax == 0 else ((p[0], m0), (p[0], m1))
            z2 = (zz(m0), zz(m1))
            base = (z2[0] - 0.62, z2[1] - 0.62) if k else (-2.9, -2.9)
            if w != "wall":
                g.bar(P, Q, -0.24, 0.0, base, (z2[0] - 0.005, z2[1] - 0.005), skip="KB")
                continue
            g.bar(P, Q, -0.2, 0.0, base, (z2[0] + 0.78, z2[1] + 0.78), seg=8.8, skip="B")
            g.rails(P, Q, z2, hs=(1.1,), post=2.2, foot=0.74, o=-0.1)
            g.guard(P, Q, z2)
    for k in range(5):
        front(k, "N", (U1, V1), (X, V1), (E[k], E[k]))
        front(k, "N", (X, V1), (-X, V1), (E[k], W[k]))
        front(k, "N", (-X, V1), (U0, V1), (W[k], W[k]))
        front(k, "W", (U0, V1), (U0, 0), (W[k], W[k]))
        front(k, "W", (U0, 0), (U0, V0), (W[k + 1], W[k + 1]))
        front(k, "S", (U0, V0), (-X, V0), (W[k + 1], W[k + 1]))
        front(k, "S", (-X, V0), (X, V0), (W[k + 1], E[k]))
        front(k, "S", (X, V0), (U1, V0), (E[k], E[k]))
        front(k, "E", (U1, V0), (U1, V1), (E[k], E[k]))
    # posts of the street fronts
    side = [(V1 - 0.36, V1 + 0.14), (V0 - 0.14, V0 + 0.36)]
    for (v0, v1), s in zip(side, (1, -1)):
        for u in [U0 + 0.35, -55.0] + BAY + [55.0, U1 - 0.35]:
            if NW[0] < u < NW[1] or NE[0] < u < NE[1]:
                u += 1.2 if u < 0 else -1.2
            if s < 0 and 22.4 - 0.4 < u < 28.4 + 0.4:
                g.box(u - 0.35, u + 0.35, v0, v1, E[1] - 0.6, zf(4)(u, s) + 0.8, "conc", "column", "B")
            else:
                g.box(u - 0.35, u + 0.35, v0, v1, -2.9, zf(4)(u, s) + 0.8, "conc", "column", "B")
    for (u0, u1), s in (((U0 - 0.14, U0 + 0.36), -1), ((U1 - 0.36, U1 + 0.14), 1)):
        for i in range(1, 10):
            v = lerp(V0, V1, i / 10)
            g.box(u0, u1, v - 0.35, v + 0.35, -2.9, zf(4)(s * 60, v) + 0.8, "conc", "column", "B")
    # ---- columns, beams, lights
    for u in BAY:
        for v in COLS + (0.0,):
            lo = min(zf(0)(u, v), zf(0)(u, -1 if v == 0 else v)) - 0.4
            top = min(zf(4)(u, v), zf(4)(u, 1)) if v == 0 else zf(4)(u, v)
            g.column(u, v, lo, top - 0.2, 0.5, 0.7 if v else 0.5)
            S.block((u - 0.25, u + 0.25, v - 0.35, v + 0.35), lo, top - 0.25)
    for u in (-55.0, 55.0):
        for v in COLS + (0.0,):
            lo, top = zf(0)(u, v if v else 1) - 0.4, zf(4)(u, v if v else 1)
            g.column(u, v, lo, top - 0.2, 0.5, 0.7)
            S.block((u - 0.25, u + 0.25, v - 0.35, v + 0.35), lo, top - 0.25)
    if not lod:
        for k in range(1, 5):
            for u in [-55.0] + BAY + [55.0]:
                for v0, v1 in ((0.2, V1 - 0.3), (V0 + 0.3, -0.2)):
                    z = zf(k)(u, v0 + 1)
                    g.bar((u, v0), (u, v1), -0.2, 0.2, z - 0.68, z - 0.2, c="beam", seg=7.3, skip="LRT")
            for v in AISLES:
                for u in [-59.5] + [b + 4.4 for b in BAY[:-1]] + [50.0]:
                    g.lamp(u, v, zf(k)(u, v) - 0.21 - 0.02, "u" if abs(u) > 46 else "v")
    # ---- stair towers
    def tower(name, r, zs, start, out, door):
        u0, u1, v0, v1 = r
        g.stair(name, r, zs, "u", start, LAND)
        far, near = (u1, u0) if start == 0 else (u0, u1)                       # u of the half landings, u of the landings
        vo, vi = (v1, v0) if out > 0 else (v0, v1)
        top = zs[-1] + 1.0
        S.wall((u0, vo), (u1, vo), zs[0] - 1.0, top)
        S.wall((far, v0), (far, v1), zs[0] - 1.0, top)
        a = near + (LAND if start == 0 else -LAND)
        S.wall((a, vi), (far, vi), zs[0] - 1.0, top)
        S.wall((near, v0), (near, v1), zs[0] + (1.2 if door else -1.0), top)
        for u in (u0 + 0.2, u1 - 0.2):
            g.box(u - 0.2, u + 0.2, vo - 0.2 - 0.2 * out, vo + 0.2 - 0.2 * out, -2.9, top, "conc", "column", "B")
        sg = 1 if far > near else -1
        for z, end in [(z, near) for z in zs[1 if door else 0:]] + [((p + q) / 2, far) for p, q in zip(zs, zs[1:])]:
            p, q = (end, v0), (end, v1)
            g.bar(*((p, q) if (end == u1) else (q, p)), -0.18, 0.02, z - 0.3, z + 1.0, skip="")
            w = LAND if end == near else 1.5
            d = sg if end == near else -sg
            p, q = (end, vo), (end + d * w, vo)
            if (q[0] > p[0]) != (out < 0):
                p, q = q, p
            g.bar(p, q, -0.18, 0.02, z - 0.3, z + 1.0)
        g.box(u0, u1, min(vo, vi), max(vo, vi), -2.9, zs[0] - 0.85, "conc", "wall", "B")
        if door:
            g.openings.append({"name": name, "kind": "opening", "u": near, "v": (v0 + v1) / 2, "n": (-sg, 0), "width": 3.4, "z": zs[0]})

    g.openings += [{"name": "way in from 7th Street (under the police building)", "kind": "garage", "u": U1, "v": -4.7, "n": (1, 0), "width": 6.0, "z": E[0]},
                   {"name": "way out to 7th Street", "kind": "garage", "u": 59.2, "v": V1, "n": (0, 1), "width": 6.0, "z": E[0]},
                   {"name": "way out to San Salvador Street", "kind": "garage", "u": 25.4, "v": V0, "n": (0, -1), "width": 6.0, "z": zf(0)(25.4, -40)},
                   {"name": "way out to 6th Street", "kind": "garage", "u": U0, "v": -26.0, "n": (-1, 0), "width": 6.0, "z": W[1]}]
    g.openings = g.openings[1:] + g.openings[:1]
    tower("north-west stair", NW, W[:5], 0, 1, False)
    tower("north-east stair", NE, E, 1, 1, True)
    tower("south-west stair", SW, W[1:], 0, -1, True)
    tower("south-east stair", SE, E, 1, -1, True)
    g.steps("south-west steps", (SW[0] - 2.7, SW[0], SW[2] + 0.2, SW[3] - 0.2), 0.42, W[1])
    for v in (SW[2] + 0.3, SW[3] - 0.3):
        p, q = (SW[0] - 2.7, v), (SW[0], v)
        g.rails(p, q, (0.42, W[1]), hs=(0.5, 0.95), post=1.3, t=0.05)
        g.guard(p, q, (0.42, W[1]), lo=1.3)
    # ---- the drive outside the west exit
    v0, v1 = CARS["W"]
    g.deck("west drive", U0 - 7.0, U0, v0, v1, 0.66, W[1], soffit=False, cell=7)
    for v, d in ((v0, -1), (v1, 1)):
        p, q = (U0 - 7.0, v), (U0, v)
        z = (0.66, W[1])
        pq, zz = ((p, q), z) if d < 0 else ((q, p), z[::-1])
        g.bar(*pq, -0.2, 0.0, -1.2, (zz[0] + 0.2, zz[1] + 0.2), skip="B")
        g.rails(*pq, zz, hs=(0.6, 1.02), post=2.3, o=-0.1)
        g.guard(*pq, zz, lo=1.3)
    # ---- letters
    g.col("#6b3d32")
    wf = WF((U0, V0), (U1, V0))
    kit.letters(g.m, "SOUTH GARAGE", wf, 88.0, E[1] - 0.18 - 0.03, 0.62, "paint")
    g.col("#6b3d32")
    kit.letters(g.m, "SOUTH GARAGE", WF((U1, V1), (U0, V1)), 6.8, E[1] - 0.1, 0.62, "paint")
    g.box(22.4, 28.4, V0 - 0.02, V0 + 0.1, 2.36, 2.52, "metal", "#e0b32c")
    for u in (22.9, 27.9):                                                                                             # hangers of the clearance bar
        g.box(u - 0.04, u + 0.04, V0 + 0.01, V0 + 0.07, 2.5, zf(1)(u, -40) - 0.55, "metal", "#e0b32c", "TB")
    # ---- paint, lamp posts
    for k in range(5):
        if lod and k < 4:
            continue
        z = zf(k)
        for v, a, b in ((37.8, 2.2, 4.2), (32.0, 2, -4), (24.0, -2, 4), (18.0, -2, -4), (10.0, 2, 4), (4.3, 2, -4),
                        (-6.4, -2.1, 4.2), (-12.3, -2, -4), (-20.3, 2, 4), (-26.2, 2, -4), (-34.2, -2, 4), (-39.7, -2, -3.6)):
            g.row(k, (-43.5 if a > 0 else -42.0, v), (1, 0), 30, (a, b), z, 2.9)
        g.row(k, (-61.5, -41.5), (0, 1), 33, (-4.3, 0), z, 2.5)
        g.row(k, (60.5, -41.5), (0, 1), 33, (4.5, 0), z, 2.5)
        for i, v in enumerate(AISLES):
            for u in (-33.0, 0.0, 33.0):
                g.arrow(u, v, (1 if i % 2 == 0 else -1, 0) if v > 0 else (-1 if i % 2 else 1, 0), z)
        for v in (-30.0, -14.0, 14.0, 28.0):
            g.arrow(-55.5 if v < 0 else -55.5, v + 3, (0, 1), z)
            g.arrow(52.0, v + 3, (0, 1), z)
    for u in (-45.5, -15.5, 14.5, 44.5):
        for v in (24.0, -24.0):
            g.post(u, v, zf(4)(u, v), 8.0, 4)
    for u in (-27.5, 8.0, 42.3):
        g.post(u, -0.35, zf(4)(u, -1), 8.0, 4)
    return g


SUN = 205
VIEWS = {
    "san_salvador": (8, -74, 1.8, 24, -43, 5.0, 24, SUN, 40),
    "south_west_corner": (-92, -72, 1.8, -58, -30, 6.0, 26, SUN, 40),
    "north_west": (-90, 70, 1.8, -50, 38, 6.0, 26, 290, 35),
    "north_east_exit": (70, 72, 1.8, 50, 40, 5.0, 26, 340, 35),
    "inside_first": (20, 7, 1.9, -40, 8, 1.6, 22, SUN, 40),
    "roof": (56, -20, 14.3, -20, -12, 12.5, 22, SUN, 40),
    "air_sw": (-95, -105, 62, 0, 0, 3, 30, SUN, 45),
    "air_ne": (95, 105, 62, 0, 0, 3, 30, 340, 42),
}
