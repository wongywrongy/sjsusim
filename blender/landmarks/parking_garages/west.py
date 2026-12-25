"""SJSU West Garage (w25774765): 161 x 40 m on 4th Street.

Measured (lidar, footprint, 2026 aerial): roof 12.62, storey 3.155, west half level, east half dipping 2.02 m to the middle, where a
crossover ramp leads down to the west half of the level below; stepped north-west and notched south-west corner, three stair
towers to 16.0, stall rows, arrows, lamp posts. From photos: bands, slots, posts, entrance block, white zigzag flights.
Guessed: the 59 side (same bays as 4th Street), lower levels' stalls, rooms at the foot, fence.
"""
from garage import SEE, Garage, lerp
from lib.geo import WF
import kit

OSM, NAME = "w25774765", "garage_west"
F = 3.155
U0, U1, V0, V1 = -18.7, 18.75, -79.2, 78.3
DIP, FLAT, MID = 2.02, 42.5, 3.5
C1, C2, C3 = (U0, -13.4, 74.5, V1), (-13.4, -8.0, 74.5, V1), (U0, -13.4, 69.2, 74.5)     # north-west steps
C4 = (U0, -13.4, V0, -75.2)                                                              # south-west notch
WS = (-21.0, -16.1, -14.85, -9.8)                                                       # stair towers
NE = (9.0, 16.6, V1, 81.3)
SE = (13.5, U1, V0, -75.6)
CANOPY = (-21.3, U0, -9.6, 6.2)
TOP = 16.0
BAYS = [V1 - 6.3 * i for i in range(26)]
COLORS = {"wall": "#d2cfc4", "column": "#c6c3b8", "ceiling": "#b9b6ac", "deck": "#a3a29a", "stair": "#dfddd6", "rail": "#e4e2dc", "line": "#eceae2", "beam": "#c2bfb4"}
L = lambda k: k * F                                                        # noqa: E731
L0 = lambda v: -0.30 - 0.0085 * v                                          # noqa: E731
drop = lambda v: DIP * min(1.0, max(0.0, (FLAT - abs(v)) / (FLAT - MID)))  # noqa: E731
HOLES = {1: (WS,), 2: (WS,), 3: (WS, C1, C4), 4: (WS, C1, C2, C3, C4)}


def inside(u, v, r):
    return r[0] <= u <= r[1] and r[2] <= v <= r[3]


def cut(rects, hole):
    """Rectangles minus a rectangle."""
    out = []
    h0, h1, k0, k1 = hole
    for a, b, c, d in rects:
        if h0 >= b or h1 <= a or k0 >= d or k1 <= c:
            out.append((a, b, c, d))
            continue
        x0, x1 = max(a, h0), min(b, h1)
        if k0 > c:
            out.append((a, b, c, k0))
        if k1 < d:
            out.append((a, b, k1, d))
        if x0 > a:
            out.append((a, x0, max(c, k0), min(d, k1)))
        if x1 < b:
            out.append((x1, b, max(c, k0), min(d, k1)))
    return out


def band(g, k, p, q, posts=True):
    """One storey of street front on the edge p -> q of deck k: sloped parapet, slot, thin beam, double posts."""
    z, wf = L(k), WF(p, q)
    m = g.col("wall")
    n = max(1, round(wf.L / 12.6)) if not g.lod else 1
    for i in range(n):
        a, b = wf.L * i / n, wf.L * (i + 1) / n
        P = wf.P
        for (o0, z0), (o1, z1) in (((0, z - .24), (0, z + .34)), ((0, z + .34), (-.3, z + .92)), ((-.3, z + .92), (-.46, z + .92)), ((-.46, z + .92), (-.46, z)), ((-.46, z - .24), (0, z - .24))):
            nrm = wf.n3() if o0 == o1 == 0 else (0, 0, -1) if z0 == z1 < z else (-wf.n[0], -wf.n[1], 0) if o0 == o1 else (wf.n[0], wf.n[1], 1)
            g.col("wall").poly([P(a, z0, o0), P(b, z0, o0), P(b, z1, o1), P(a, z1, o1)], "conc", nrm)
    g.bar(p, q, -0.3, 0.0, z - 0.72, z - 0.5, seg=12.6, skip="LR")
    low = L(k - 1) + 0.3 if k > 1 else z - 0.72
    m = g.col("wall")
    lines = [0.31, wf.L - 0.31]
    if abs(wf.d[1]) > 0.5:
        lines += [s for s in (wf.s_of((p[0], b)) for b in BAYS) if 2.2 < s < wf.L - 2.2]
    elif wf.L > 9:
        lines += [wf.L * i / round(wf.L / 5) for i in range(1, round(wf.L / 5))]
    for s in lines if posts else ():
        for a, b in (((s - 0.31, s - 0.03), (s + 0.03, s + 0.31)) if not g.lod else ((s - 0.31, s + 0.31),)):
            m.wbox(wf, a, b, -0.5, 0.02, low, z + 0.92, "conc", skip="B" + ("K" if g.lod else ""), top="conc")
    g.guard(p, q, z)


def blank(g, k, p, q, z0=None):
    z0 = (L(k - 1) + 0.92 if k > 1 else -1.6) if z0 is None else z0
    g.panel(p, q, z0, L(k) + 0.92, 0.26)


def outline(k):
    """Edges of deck k, counter-clockwise: (p, q, what)."""
    top = {1: [(-2.0, V1), (U0, V1)], 2: [(-2.0, V1), (U0, V1)], 3: [(-2.0, V1), (-13.4, V1), (-13.4, 74.5), (U0, 74.5)],
           4: [(-2.0, V1), (-8.0, V1), (-8.0, 74.5), (-13.4, 74.5), (-13.4, 69.2), (U0, 69.2)]}[k]
    low = [(U0, V0)] if k < 3 else [(U0, -75.2), (-13.4, -75.2), (-13.4, V0)]
    e = [((U1, SE[3]), (U1, V1), "bays"), ((U1, V1), (NE[1], V1), "blank"), ((NE[1] - 1.35, V1), (NE[0], V1), "blank"), ((NE[0], V1), top[0], "blank")]
    e += [(a, b, "bays") for a, b in zip(top, top[1:])]
    e += [(top[-1], (U0, WS[3]), "bays"), ((U0, WS[2]), low[0], "bays")]
    e += [(a, b, "bays") for a, b in zip(low, low[1:])]
    e += [(low[-1], (-4.0, V0), "bays"), ((-4.0, V0), (SE[0], V0), "blank")]
    return e


def build(lod):
    g = Garage(NAME, OSM, lod, COLORS)
    S = g.S

    def roof(u, v):
        if inside(u, v, WS) or inside(u, v, NE) or inside(u, v, SE):
            return TOP
        if not (U0 <= u <= U1 and V0 <= v <= V1):
            return -9.0
        if u > 0:
            return L(4) - drop(v)
        return L(2) if inside(u, v, C1) or inside(u, v, C4) else L(3) if inside(u, v, C2) or inside(u, v, C3) else L(4)

    g.roof = roof
    g.depth = lambda u, v: min(u - U0, U1 - u, v - V0, V1 - v) if u > U0 else 0.3 * (u + 21)

    def keep(u, v, k):
        if any(inside(u, v, h) for h in HOLES.get(k, ())) or (-17.5 < u < -11 and -16 < v < -8.5):
            return False
        if k < 4 and -8.5 < u < 6.8 and abs(v) < 5:                     # the crossover from the level above lands here
            return False
        if k == 4 and 0 < u < 6.8 and abs(v) < 5:
            return False
        if k == 0 and ((u > 0 and abs(v) < 29) or (u < -10 and -10 < v < 8) or (u > 12 and -74 < v < -62)):
            return False
        return not (u > 12 and v < -73.5)

    g.keep = keep
    lod_cell = 9.45
    # ---- ground
    for i, r in enumerate(cut([(U0, 0, V0, V1), (0, U1, V0, -27), (0, U1, 27, V1)], WS)):
        if inside(U1 - 0.1, V0 + 0.1, r):
            for j, q in enumerate(cut([r], SE)):
                g.deck("ground %d.%d" % (i, j), *q, L0(q[2]), L0(q[3]), "v", soffit=False, cell=lod_cell)
        else:
            g.deck("ground %d" % i, *r, L0(r[2]), L0(r[3]), "v", soffit=False, cell=lod_cell)
    S.ground("beside west garage", (U0 - 3.2, U1 + 1.3, V0 - 1.4, V1 + 4.6), slope=((0, V0), L0(V0) - 0.04, (0, V1), L0(V1) - 0.04))
    S.ground("west garage floor", (U0 + 1, U1 - 1, V0 + 1, V1 - 1), slope=((0, V0), L0(V0) - 0.35, (0, V1), L0(V1) - 0.35))
    for p, q in (((U0, V1), (U0, WS[3])), ((U0, WS[2]), (U0, V0)), ((U0, V0), (SE[0], V0)), ((U1, SE[3]), (U1, V1)), ((U1, V1), (U0, V1))):
        g.bar(p, q, -0.3, 0.0, -2.4, (L0(p[1]), L0(q[1])), skip="KB")
    # ---- decks 1 to 4
    for k in range(1, 5):
        z = L(k)
        west = [(U0, 0, V0, V1)]
        for h in HOLES[k]:
            west = cut(west, h)
        for i, r in enumerate(west):
            g.deck("west %d.%d" % (k, i), *r, z, cell=lod_cell)
        g.deck("north %d" % k, 0, U1, FLAT, V1, z, cell=lod_cell)
        for i, r in enumerate(cut([(0, U1, V0, -FLAT)], SE)):
            g.deck("south %d.%d" % (k, i), *r, z, cell=lod_cell)
        g.deck("ramp n%d" % k, 0, U1, MID, FLAT, z - DIP, z, "v", cell=lod_cell)
        g.deck("ramp s%d" % k, 0, U1, -FLAT, -MID, z, z - DIP, "v", cell=lod_cell)
        g.deck("middle %d" % k, 5.0, U1, -MID, MID, z - DIP, cell=lod_cell)
        lo = L(k - 1) if k > 1 else L0(0)
        zc = lambda u: lerp(z - DIP, lo, (5.0 - u) / 12.0)  # noqa: E731,B023
        g.deck("cross %da" % k, 0, 5.0, -MID, MID, zc(0), zc(5.0), cell=lod_cell)
        g.deck("cross %db" % k, -7.0, 0, -MID, MID, zc(-7.0) + 0.01, zc(0), cell=lod_cell, soffit=False)
        for v, e in ((-MID, 1), (MID, -1)):
            p, q = ((-7.0, v), (0, v)) if e > 0 else ((0, v), (-7.0, v))
            g.bar(p, q, 0, 0, lo - 0.1, (zc(p[0]), zc(q[0])), skip="KTBLR")
            p, q = ((0, v), (5.0, v)) if e < 0 else ((5.0, v), (0, v))
            g.bar(p, q, -0.01, 0, (zc(p[0]) - 0.1, zc(q[0]) - 0.1), z - DIP, skip="TBLR")
            g.rails((-6.0, v), (1.8, v), (zc(-6.0), zc(1.8)), hs=(0.5, 0.95))
            g.guard((-6.0, v), (1.8, v), (zc(-6.0), zc(1.8)))
        # the split between the halves: a parapet on the high side, rails on the low side
        for v0, v1 in ((-38.5, -MID), (-MID, MID), (MID, 35.5)):
            g.bar((0, v0), (0, v1), 0.0, 0.24, z - 0.72, z + 1.05, seg=12, skip="LR")
        g.guard((0.1, -38.5), (0.1, 35.5), z)
        for s in (-1, 1):
            p, q = (0.3, s * 40.0), (0.3, s * MID)
            zp, zq = z - drop(p[1]), z - drop(q[1])
            if s > 0:
                p, q, zp, zq = q, p, zq, zp
            g.guard(p, q, (zp, zq))
            g.rails((0.3, s * 30.0), (0.3, s * (MID + 0.2)), (z - drop(30.0), z - drop(MID + 0.2)), hs=(0.5, 0.95))
            a, b = ((U1 - 0.75, -FLAT), (U1 - 0.75, -MID)) if s < 0 else ((U1 - 0.75, MID), (U1 - 0.75, FLAT))
            g.bar(a, b, -0.2, 0.0, (z - drop(a[1]) - 0.3, z - drop(b[1]) - 0.3), (z - drop(a[1]) + 0.8, z - drop(b[1]) + 0.8), seg=9, skip="LRB")
            g.guard(a, b, (z - drop(a[1]), z - drop(b[1])))
        g.bar((U1 - 0.75, -MID), (U1 - 0.75, MID), -0.2, 0.0, z - DIP - 0.3, z - DIP + 0.8, skip="LRB")
        g.guard((U1 - 0.75, -MID), (U1 - 0.75, MID), z - DIP)
        for p, q, what in outline(k):
            band(g, k, p, q) if what == "bays" else blank(g, k, p, q)
        # beams, columns, lights
        for v in BAYS[1:-1]:
            u0 = U0 + 0.4
            if any(h[2] < v < h[3] and h[0] <= U0 + 0.1 for h in HOLES[k]):
                u0 = max(h[1] for h in HOLES[k] if h[2] < v < h[3])
            if lod:
                continue
            g.bar((u0, v), (0, v), -0.2, 0.2, z - 0.7, z - 0.2, c="beam", seg=6.5, skip="LRT")
            if abs(v) > MID + 0.5:
                zz = z - drop(v)
                g.bar((0.2, v), (U1 - 0.3, v), -0.2, 0.2, zz - 0.7, zz - 0.2, c="beam", seg=6.5, skip="LRT")
        for i in range(25):
            v = V1 - 6.3 * (i + 0.5)
            if roof(-8.6, v) >= z:
                g.lamp(-8.6, v, z - 0.22, "v")
            if abs(v) > MID:
                g.lamp(10.0, v, z - drop(v) - 0.22 - 0.04, "v")
    for v in BAYS[1:-1]:
        if abs(v) > MID + 0.5:
            g.column(-0.15, v, L0(v) - 0.2, L(4) - 0.2, 0.6, 0.8)
            S.block((-0.45, 0.15, v - 0.4, v + 0.4), L0(v) - 0.2, L(4) - 0.2)
    # ---- ground storey: set-back columns, fence, the closed space under the ramps
    for side in (U0 + 0.7, U1 - 0.7):
        for v in BAYS[1:-1]:
            if side < 0 and WS[2] - 0.6 < v < WS[3] + 0.6:
                continue
            g.column(side, v, L0(v) - 0.2, L(1) - 0.2, 0.5, 0.7, inner=False)
            S.block((side - 0.25, side + 0.25, v - 0.35, v + 0.35), L0(v) - 0.2, L(1) - 0.2)
    for s in (-1, 1):
        v = 27.0 * s
        p, q = ((0, v), (U1 - 0.3, v)) if s < 0 else ((U1 - 0.3, v), (0, v))
        g.bar(p, q, -0.2, 0.0, L0(v) - 0.3, L(1) - drop(v) - 0.2, seg=6, skip="LRB")
        S.wall((0, v), (U1, v), L0(v) - 0.3, 2.0)
        a, b = (0.02, v), (0.02, MID * s)
        if s < 0:
            a, b = b, a
        lo = lambda w: L0(w) - 0.3  # noqa: E731
        hi = lambda w: L(1) - drop(w) - 0.15  # noqa: E731
        g.bar(a, b, -0.2, 0.0, (lo(a[1]), lo(b[1])), (hi(a[1]), hi(b[1])), seg=6, skip="LRB")
        for i in range(6):
            w0, w1 = lerp(27.0, MID, i / 6) * s, lerp(27.0, MID, (i + 1) / 6) * s
            S.wall((0, w0), (0, w1), -1.2, min(hi(w0), hi(w1)))
    g.bar((U1, -27.0), (U1, 27.0), -0.25, 0.0, -1.6, 1.0, seg=9, skip="LRB")
    S.wall((U1 - 0.1, -27.0), (U1 - 0.1, 27.0), -2.0, 2.0)
    for (p, q) in (((U0 + 0.1, V1), (U0 + 0.1, 6.2)), ((U0 + 0.1, WS[2]), (U0 + 0.1, V0)), ((U0, V0 + 0.1), (-4.0, V0 + 0.1))):
        zz = (L0(p[1]), L0(q[1]))
        g.rails(p, q, zz, hs=(0.12, 0.6, 1.1, 1.6), post=3.15, t=0.05, c="#6d716f")
        g.guard(p, q, zz, 1.6)
    for a, b in ((27.0, V1), (SE[3], -72.0), (-64.5, -27.0)):
        g.bar((U1, a), (U1, b), -0.25, 0.0, (L0(a) - 0.5, L0(b) - 0.5), (L0(a) + 0.9, L0(b) + 0.9), seg=9, skip="B")
        g.guard((U1 - 0.1, a), (U1 - 0.1, b), (L0(a), L0(b)))
    g.box(U1 - 0.1, U1 + 0.05, -72.0, -64.5, 2.15, 2.32, "metal", "#e0b32c")                                        # clearance bar
    for v in (-72.0, -64.5):
        g.box(U1 - 0.12, U1 + 0.07, v - 0.07, v + 0.07, -0.3, 2.5, "metal", "#e0b32c", "B")
    g.openings.append({"name": "way out to San Salvador Street", "kind": "garage", "u": U1, "v": -68.2, "n": (1, 0), "width": 7.5, "z": L0(-68.2)})
    # ---- way in under the block with the letters
    u0, u1, v0, v1 = CANOPY
    g.box(u0, u1 + 0.1, v0, v1, 2.75, 4.35, "conc", "wall", "E")
    g.box(u0, u1 + 0.1, v1 - 0.35, v1, -1.2, 2.75, "conc", "wall", "TB", walk=True)
    g.box(u0, u0 + 0.5, -2.2, -1.6, -1.2, 2.75, "conc", "wall", "TB", walk=True)
    g.box(u0 + 0.6, u0 + 0.72, -1.6, v1 - 0.35, 2.3, 2.46, "metal", "#e0b32c")
    for v in (-1.5, 1.4, v1 - 0.4):
        g.box(u0 + 0.62, u0 + 0.70, v - 0.04, v + 0.04, 2.4, 2.8, "metal", "#e0b32c", "TB")
    g.col("#4c4a45")
    kit.letters(g.m, "ENTRANCE", WF((u0, v1), (u0, v0)), 5.0, 3.35, 0.62, "paint")
    g.openings.append({"name": "way in from 4th Street", "kind": "garage", "u": U0, "v": 2.1, "n": (-1, 0), "width": 7.4, "z": L0(2)})
    # ---- letters on 4th Street
    g.col("#4c4a45")
    wf = WF((U0, V1), (U0, V0))
    kit.letters(g.m, "SAN JOSE STATE UNIVERSITY", wf, 10.0, L(4) - 0.16, 0.56, "paint", align="LEFT")
    kit.letters(g.m, "WEST GARAGE", wf, 10.0, L(3) - 0.16, 0.56, "paint", align="LEFT")
    # ---- stair towers
    zs = [L0(-12.0), L(1), L(2), L(3), L(4)]
    a0, a1, b0, b1 = WS
    g.stair("stair w", WS, zs, "u", 1)
    g.panel((a0, b1), (a0, b0), -1.4, TOP)
    for v, s in ((b1, 1), (b0, -1)):
        e = [(U0 + 0.02, v), (-17.45, v)]
        g.panel(*(e if s < 0 else e[::-1]), -1.0, TOP)
        e = [(a0, v), (a0 + 0.45, v)]
        g.panel(*(e if s < 0 else e[::-1]), -1.4, TOP, walk=False)
        S.wall((a0, v), (U0, v), -1.4, TOP)
    g.box(a0 - 0.15, a1 + 0.1, b0 - 0.12, b1 + 0.12, TOP - 0.28, TOP, "conc", "wall")
    zs = [L0(80.0), L(1), L(2), L(3), L(4)]
    a0, a1, b0, b1 = NE
    g.stair("stair ne", NE, zs, "u", 1)
    g.panel((a0, b1), (a0, b0), -2.0, TOP)
    g.panel((a1, b0), (a1, b1), -2.0, TOP)
    g.panel((a1, b1), (a0, b1), L(4) - 1.4, TOP - 0.1)
    S.wall((a0, b1), (a1 - 1.35, b1), -2.0, TOP)
    S.wall((a1 - 1.35, b1), (a1, b1), L(1) - 0.4, TOP)
    for k in (1, 2, 3):
        g.rails((a1, b1 - 0.1), (a1 - 1.35, b1 - 0.1), L(k), hs=(0.35, 0.65, 1.0), post=1.2, t=0.045)
    g.panel((a0, b0), (a1, b0), L(4) + 0.9, TOP - 0.1, walk=False, o=-0.02)
    g.box(a0 - 0.1, a1 + 0.1, b0 - 0.3, b1 + 0.1, TOP - 0.28, TOP - 0.05, "conc", "wall")
    g.openings.append({"name": "north-east stair", "kind": "opening", "u": a1 - 0.7, "v": b1, "n": (0, 1), "width": 1.3, "z": zs[0]})
    zs = [L0(-77.0), L(1), L(2), L(3), L(4)]
    a0, a1, b0, b1 = SE
    g.stair("stair se", SE, zs, "u", 0)
    g.panel((a1, b0), (a1, b1), -1.4, TOP)
    g.panel((a0, b1), (a0, b0), -1.4, TOP)
    g.panel((a1, b1), (a0 + 1.35, b1), -1.0, TOP)
    S.wall((a0 + 1.35, b0), (a1, b0), -1.4, TOP)
    S.wall((a0, b0), (a0 + 1.35, b0), L(1) - 0.4, TOP)
    for k in (1, 2, 3, 4):
        g.rails((a0, b0 + 0.1), (a0 + 1.35, b0 + 0.1), L(k), hs=(0.35, 0.65, 1.0), post=1.2, t=0.045)
    g.box(a0 - 0.1, a1 + 0.1, b0 - 0.1, b1 + 0.1, TOP - 0.28, TOP, "conc", "wall")
    g.col("#4c4a45")
    kit.letters(g.m, "WEST", WF((a1, b0), (a1, b1)), 1.8, 13.2, 0.9, "paint")
    kit.letters(g.m, "GARAGE", WF((a1, b0), (a1, b1)), 1.8, 12.1, 0.75, "paint")
    g.openings.append({"name": "south-east stair", "kind": "opening", "u": a0 + 0.7, "v": b0, "n": (0, -1), "width": 1.3, "z": zs[0]})
    # ---- paint, lamp posts
    for k in range(5):
        if lod and k < 4:
            continue
        zw = (lambda u, v: L0(v)) if k == 0 else (lambda u, v, z=L(k): z)
        ze = zw if k == 0 else (lambda u, v, z=L(k): z - drop(v))
        g.row(k, (-12.3, 66.0), (0, -1), 53, (-5.0, 0), zw, 2.65)
        g.row(k, (-5.0, 62.5), (0, -1), 47, (4.5, 0), zw, 2.65)
        g.row(k, (5.4, 62.5), (0, -1), 47, (-4.5, 0), ze, 2.65)
        g.row(k, (12.9, 70.5), (0, -1), 54, (4.8, 0), ze, 2.65)
        g.row(k, (13.4, 73.0), (-1, 0), 8, (0, 4.7), zw, 2.62)
        g.row(k, (-13.0, -73.9), (1, 0), 10, (0, -4.7), zw, 2.62)
        for v in (45.0, 23.0, -32.0, -54.0):
            g.arrow(-8.6, v, (0, -1), zw)
            if k or abs(v) > 30:
                g.arrow(9.6, v, (0, 1), ze)
        g.arrow(-3.0, 69.0, (-1, 0), zw)
        g.arrow(-3.0, -70.5, (1, 0), zw)
    for v in (64.0, 43.5, 25.0, 5.2, -5.2, -25.0, -44.5, -64.0):
        g.post(0.0 if abs(v) > 40 else -0.1, v, L(4) + (0.0 if abs(v) > 40 else 0.4), 6.6 if abs(v) > 30 else 10.0)
    return g


SUN = 205
VIEWS = {
    "street_north": (-42, 92, 1.7, -14, 30, 5.5, 26, SUN, 38),
    "street_entrance": (-40, 26, 1.7, -18, -4, 4.5, 26, SUN, 38),
    "south_corner": (-36, -100, 1.7, -8, -60, 5.5, 26, SUN, 38),
    "inside_ground": (-8.6, 40, 1.35, -7, -20, 1.4, 22, SUN, 38),
    "crossover_l2": (-13, 14, 8.0, 6, -4, 7.0, 20, SUN, 38),
    "roof": (-9, -70, 14.3, 2, 20, 11.5, 22, SUN, 38),
    "air_nw": (-75, 125, 50, 0, 10, 4, 30, SUN, 42),
    "air_se": (80, -120, 50, 0, -20, 4, 30, 150, 42),
}
