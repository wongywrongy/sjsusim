"""SJSU North Parking Garage (r13509190): 78 x 137 m between San Fernando, Elizabeth, 9th and 10th Street.

Measured (lidar, footprint, 2026 aerial): flat decks at 16.45, 13.35, 10.25, 7.15 and 4.05 over a ground slab that follows the
street, the double spiral ramp in the round bay (hole 10 m, outside 24 m), two stair and elevator towers with bridges on 9th Street
(23.5), two stair towers on 10th Street (19.1), stall rows, arrows, lamp posts, units on the roof. From a photo: brown fins every
0.42 m in bays of 7.36 m, pale blocks in the gaps, blue strip, painted ground floor. Guessed: the bay at eye level, 9th, 10th and
Elizabeth Street fronts (same fins), lower levels' stalls, column rows, how cars get from the ground to the first deck.
"""
import math

from garage import Garage, lerp
from lib.geo import WF
import kit

OSM, NAME = "r13509190", "garage_north"
U0, U1, UN, V0, V1, VS, VN = -38.6, 39.8, 35.05, -68.8, 68.2, -63.6, 63.0           # UN: front of the two notched corners
L = [None, 4.05, 7.15, 10.25, 13.35, 16.45]
G = lambda v: -0.07 - 0.0048 * v                                                    # noqa: E731
CX, RI, RO, CU, CV, A = -33.2, 5.0, 12.0, -20.8, 12.0, 76.0                         # the round bay, its cut-out, end angle of a ramp
WED = 12
ROWS = (-25.2, -12.2, 0.5, 13.5, 26.5)
LANES = (-32.2, -18.7, -5.7, 6.8, 19.8, 32.5)
VCOL = [9.8 * i for i in range(-6, 7)]
BAY = 7.37
BR = {1: (37.75, 40.6), -1: (-40.7, -37.8)}                                         # bridges to the 9th Street towers
EL = {1: (34.6, 36.6), -1: (-36.6, -34.6)}                                          # landings of the 10th Street towers
CARS = {"S": (-37.8, -31.4), "N": (-24.4, -18.0)}
BLUE, GOLD, NAVY = "#0d4f97", "#d9a12c", "#14305c"
COLORS = {"wall": "#c9c5b6", "column": "#c4c0b1", "ceiling": "#b4b0a2", "deck": "#9d9d91", "stair": "#cfccbf", "rail": "#5b5f60", "line": "#eceae0", "beam": "#b9b5a7",
          "fin": "#332824", "block": "#b5c9c6", "back": "#7f7b71", "blue": BLUE, "gold": GOLD, "navy": NAVY}


def at(r, a):
    return (CX + r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))


def build(lod):
    g = Garage(NAME, OSM, lod, COLORS)
    S, m = g.S, g.m
    step = 1 if not lod else 3

    def ramp_z(kind, k, a):
        """Height of a ramp at angle a. east k: from deck k in the south down to deck k-1 in the north; west k: up to deck k+1."""
        t = (a + A) / (2 * A) if kind == "east" else (180 + A - a) / (2 * A)
        z1 = (L[k - 1] or G(CV)) if kind == "east" else L[k + 1]
        return lerp(L[k], z1, min(1.0, max(0.0, t)))

    def polar(u, v):
        return math.hypot(u - CX, v), math.degrees(math.atan2(v, u - CX))

    def roof(u, v):
        if U0 <= u <= U1 and V0 <= v <= V1 and not (u < CU and abs(v) < CV):
            return L[5] if u < UN or VS < v < VN else -9.0
        r, a = polar(u, v)
        if RI < r < RO + 0.3 and u < CU:
            if abs(a) <= A:
                return ramp_z("east", 5, a)
            if abs(a) >= 180 - A:
                return ramp_z("west", 4, a % 360)
            return L[5]
        if u < -42.6 and 33 < abs(v) < 45:
            return 23.4
        if U1 < u and 34 < abs(v) < 42:
            return 19.0
        return -9.0

    def depth(u, v):
        if u < CU and abs(v) < CV:
            r = polar(u, v)[0]
            return min(RO + 0.6 - r, r - RI + 0.6)
        if u < -42.6 or u > U1:
            return 1.2
        d = min(u - U0, U1 - u, v - V0, V1 - v)
        if u < CU + 12 and abs(v) < CV + 12:
            d = min(d, max(u - CU, abs(v) - CV) + 1.0)
        return d

    g.roof, g.depth = roof, depth

    def keep(u, v, k):
        if u < CU + 0.6 and abs(v) < 19.5:
            return False
        if (u > 33.5 and (abs(v) > 60.5 or 33.0 < abs(v) < 38.5)) or (u < -33.8 and (36 < abs(v) < 42.5 or abs(v) > 60)):
            return False
        if k == 0 and ((v < -60 and u < -29.5) or (v > 60 and -25.8 < u < -16.6) or (u < -36 and abs(v) < 20)):
            return False
        if k == 5 and any(abs(u - a) < 3 and abs(v - b) < 2.8 for a, b in UNITS):
            return False
        return abs(v) < 60 or abs(u) < 34

    UNITS = ((-17.2, 65.4), (-36.2, 31.6), (-36.2, -51.9), (37.4, 32.3 - 5.5), (37.4, 6.3), (37.4, -28.1), (37.4, -53.1))
    g.keep = keep
    cell = 9.8
    # ---- ground and decks
    g.deck("ground", U0, UN, V0, V1, G(V0), G(V1), "v", soffit=False, cell=cell)
    g.deck("ground east", UN, U1, VS, VN, G(VS), G(VN), "v", soffit=False, cell=cell)
    off = lambda d: ((0, V0), G(V0) - d, (0, V1), G(V1) - d)  # noqa: E731
    S.ground("around north garage", (-47.4, 44.9, V0 - 1.6, V1 + 1.4), slope=off(0.05))
    S.ground("north garage floor", (U0 + 1, UN - 1, V0 + 1, V1 - 1), slope=off(0.35))
    S.ground("north garage floor, east", (UN - 1, U1 - 1, VS + 1, VN - 1), slope=off(0.35))
    for k in range(1, 6):
        z = L[k]
        g.deck("deck %d" % k, CU, UN, V0, V1, z, cell=cell)
        g.deck("deck %d east" % k, UN, U1, VS, VN, z, cell=cell)
        g.deck("deck %d nw" % k, U0, CU, CV, V1, z, cell=cell)
        g.deck("deck %d sw" % k, U0, CU, V0, -CV, z, cell=cell)
    # ---- the spiral
    def arc(r0, r1, a0, a1, lo, hi, c="wall", faces="IOTB", n=None):
        """Wall between radii r0 < r1 over the angles a0..a1; lo and hi are functions of the angle."""
        n = n or max(1, round(abs(a1 - a0) / (12.7 * step)))
        for i in range(n):
            a, b = lerp(a0, a1, i / n), lerp(a0, a1, (i + 1) / n)
            mid = math.radians((a + b) / 2)
            out = (math.cos(mid), math.sin(mid), 0)
            p = lambda r, x, f: (*at(r, x), f(x))  # noqa: E731
            g.col(c)
            if "O" in faces:
                m.poly([p(r1, a, lo), p(r1, b, lo), p(r1, b, hi), p(r1, a, hi)], "conc", out)
            if "I" in faces:
                m.poly([p(r0, a, lo), p(r0, b, lo), p(r0, b, hi), p(r0, a, hi)], "conc", (-out[0], -out[1], 0))
            if "T" in faces:
                m.poly([p(r0, a, hi), p(r1, a, hi), p(r1, b, hi), p(r0, b, hi)], "conc", (0, 0, 1))
            if "B" in faces:
                m.poly([p(r0, a, lo), p(r1, a, lo), p(r1, b, lo), p(r0, b, lo)], "conc", (0, 0, -1))

    def arc_guard(r, a0, a1, zf, lo=0.3):
        for i in range(WED):
            a, b = lerp(a0, a1, i / WED), lerp(a0, a1, (i + 1) / WED)
            S.wall(at(r, a), at(r, b), min(zf(a), zf(b)) - lo, max(zf(a), zf(b)) + 1.05)

    for kind, k in [("east", k) for k in range(1, 6)] + [("west", k) for k in range(1, 5)]:
        a0, a1 = (-A, A) if kind == "east" else (180 + A, 180 - A)
        zf = lambda a: ramp_z(kind, k, a)  # noqa: E731,B023
        n = WED // step
        for i in range(n):
            a, b = lerp(a0, a1, i / n), lerp(a0, a1, (i + 1) / n)
            for r0, r1 in (((RI, 8.5), (8.5, RO)) if not lod else ((RI, RO),)):
                ring = [(*at(r0, a), zf(a)), (*at(r1, a), zf(a)), (*at(r1, b), zf(b)), (*at(r0, b), zf(b))]
                g.col("deck").poly(ring, "deck", (0, 0, 1))
                g.col("ceiling").poly([(x, y, z - 0.25) for x, y, z in ring], "conc", (0, 0, -1))
        for i in range(WED):
            a, b = lerp(a0, a1, i / WED), lerp(a0, a1, (i + 1) / WED)
            S.floor("%s ramp %d.%d" % (kind, k, i), [at(RI, a), at(RO, a), at(RO + 0.1, (a + b) / 2), at(RO, b), at(RI, b)], slope=(at(8.5, a), zf(a), at(8.5, b), zf(b)))
        low = (lambda a: zf(a) - 0.5) if not (kind == "east" and k == 1) else (lambda a: zf(a) - 0.5 if zf(a) > 2.4 else -1.2)
        arc(RO, RO + 0.2, a0, a1, low, lambda a: zf(a) + 1.05)
        arc(RI - 0.2, RI, a0, a1, low, lambda a: zf(a) + 1.05)
        foot = 0.3 if not (kind == "east" and k == 1) else 5.5
        arc_guard(RO, a0, a1, zf, foot)
        arc_guard(RI, a0, a1, zf, foot)
    a = next(a for a in range(-70, 76) if ramp_z("east", 1, a) < 2.35)                                               # closed under the lowest ramp
    p, q = at(RI, a), at(RO, a)
    g.bar(p, q, -0.15, 0.0, -1.2, ramp_z("east", 1, a) - 0.1, skip="TB")
    S.wall(p, q, -1.2, ramp_z("east", 1, a) - 0.45)
    w = CV / math.tan(math.radians(A))
    for s, name in ((1, "north"), (-1, "south")):
        for k in range(1, 6):
            z = L[k]
            ang = [lerp(180 - A, A, i / 4) for i in range(5)]
            ring = [at(RI, a) for a in ang] + [(CX + w, CV), (CX - w, CV)]
            ring = [(u, v * s) for u, v in ring]
            g.col("deck").poly([(u, v, z) for u, v in ring], "deck", (0, 0, 1))
            g.col("ceiling").poly([(u, v, z - 0.25) for u, v in ring], "conc", (0, 0, -1))
            S.floor("%s landing %d" % (name, k), ring, z)
            arc(RI - 0.2, RI, A * s, (180 - A) * s, lambda a: z - 0.5, lambda a: z + 1.05, n=3 if not lod else 1)      # noqa: B023
            for i in range(4):
                S.wall(at(RI, ang[i] * s), at(RI, ang[i + 1] * s), z - 0.3, z + 1.05)
            if (s, k) in ((1, 5), (1, 1), (-1, 5)):                                                                   # a side no ramp joins
                a = A if (s, k) == (1, 5) else (180 - A) * s
                p, q = at(RI, a), at(RO + 0.2, a)
                g.bar(p, q, -0.1, 0.1, z - 0.5, z + 1.05)
                g.guard(p, q, z)
    for k in range(1, 6):                                                                                             # deck edges toward the bay
        z = L[k]
        for p, q in (((U0, CV), (CX - w, CV)), ((CX + w, CV), (CU, CV)), ((CU, CV), (CU, -CV)), ((CU, -CV), (CX + w, -CV)), ((CX - w, -CV), (U0, -CV))):
            g.bar(p, q, -0.2, 0.0, z - 0.5, z + 1.05, seg=8)
            g.guard(p, q, z)
    if not lod:
        for a in range(105, 256, 30):
            g.box(*(lambda c: (c[0] - 0.3, c[0] + 0.3, c[1] - 0.3, c[1] + 0.3))(at(RO + 0.25, a)), -1.0, ramp_z("west", 4, a) - 0.3, "conc", "column", "TB")
        for a in range(-75, 256, 55):
            top = ramp_z("east", 5, a) if a < 80 else L[5] if a < 104 else ramp_z("west", 4, a)
            c = at(RI - 0.25, a)
            g.box(c[0] - 0.25, c[0] + 0.25, c[1] - 0.25, c[1] + 0.25, -1.0, top - 0.3, "conc", "column", "TB")
    # ---- Student Services Center in the foot of the bay
    a0, a1, r = 108.0, 252.0, RO - 0.15
    n = 18 if not lod else 6
    pts = [at(r, lerp(a0, a1, i / n)) for i in range(n + 1)]
    S.block(pts, -1.5, L[1] - 0.3)
    door = 8 if not lod else -1
    for i in range(n):
        q, p = pts[i], pts[i + 1]                                                                                     # outside on the right of p -> q
        g.bar(q, p, -0.1, 0.0, -1.5, 0.35 if i != door else -0.05, c="navy", skip="KBLR")
        g.bar(q, p, -0.1, 0.0, 3.1, L[1] - 0.2, c="wall", skip="KTLR")
        wf = WF(q, p)
        lo = 0.35 if i != door else 0.0
        m.c("#ffffff").poly([wf.P(0, lo, -0.08), wf.P(wf.L, lo, -0.08), wf.P(wf.L, 3.1, -0.08), wf.P(0, 3.1, -0.08)], "glass", wf.n3())
        if not lod:
            for s in (0.0, wf.L - 0.05) + ((wf.L / 2 - 0.04,) if i == door else ()):
                m.c("#3b3e40").wbox(wf, s, s + 0.07, -0.1, 0.03, lo, 3.1, "metal", skip="KTB")
    p, q = pts[-1], pts[0]
    g.bar(q, p, 0.0, 0.2, -1.5, L[1] - 0.2, skip="TB") if WF(q, p).n[0] > 0 else g.bar(p, q, 0.0, 0.2, -1.5, L[1] - 0.2, skip="TB")
    for s in (1, -1):
        p, q = (U0, CV * s), (pts[0][0], pts[0][1] * s)
        if s < 0:
            p, q = q, p
        g.bar(q, p, -0.1, 0.1, -1.5, L[1] - 0.2, skip="TB")
        S.wall(p, q, -1.5, L[1] - 0.3)
    dv = at(r, lerp(a0, a1, (door + 0.5) / 18))
    g.openings.append({"name": "Student Services Center (door does not open)", "kind": "lobby", "u": dv[0], "v": dv[1], "n": ((dv[0] - CX) / r, dv[1] / r), "width": 1.6, "z": 0.0})
    wf = WF(at(r, 139.0), at(r, 161.0))
    m.c(NAVY)
    kit.letters(m, "STUDENT SERVICES CENTER", wf, wf.L / 2, 3.32, 0.29, "paint", depth=0.04, back=0.26)
    # ---- fronts: parapets behind the fins, fins, pale blocks, blue strip
    EDGES = [("S", (U0, V0), (UN, V0)), ("e", (UN, V0), (UN, VS)), ("s", (UN, VS), (U1, VS)), ("E", (U1, VS), (U1, VN)), ("n", (U1, VN), (UN, VN)),
             ("e", (UN, VN), (UN, V1)), ("N", (UN, V1), (U0, V1)), ("W", (U0, V1), (U0, CV)), ("W", (U0, -CV), (U0, V0))]
    for side, p, q in EDGES:
        wf = WF(p, q)
        ax = 0 if side in "SNsn" else 1
        P = lambda s: (p[0] + wf.d[0] * s, p[1] + wf.d[1] * s)  # noqa: E731,B023
        cuts = [wf.s_of((U0, t)) for b in BR.values() for t in b] if side == "W" else [wf.s_of((U1, t)) for b in EL.values() for t in b] if side == "E" else []
        cuts = sorted(tuple(sorted(cuts[i:i + 2])) for i in range(0, len(cuts), 2) if 0 < cuts[i] < wf.L)
        cars = sorted(wf.s_of((t, p[1])) for t in CARS[side]) if side in CARS else []

        def spans(holes):
            at_, out = 0.0, []
            for a, b in sorted(holes):
                out.append((at_, a))
                at_ = b
            return [(a, b) for a, b in out + [(at_, wf.L)] if b - a > 0.05]  # noqa: B023
        for k in range(1, 6):
            for a, b in spans(cuts):
                if k < 5:
                    g.bar(P(a), P(b), -0.55, -0.35, L[k] - 0.45, L[k] + 0.95, c="back", seg=BAY, skip="LR" if lod else "")
                g.guard(P(a), P(b), L[k])
            if k < 5:
                for a, b in cuts:
                    g.bar(P(a), P(b), -0.4, 0.0, L[k] - 0.45, L[k], c="back", skip="KLR")
        for a, b in spans(cuts):
            g.bar(P(a), P(b), -0.3, 0.06, 15.3, 17.5, c="blue", seg=BAY * 2)
        for a, b in cuts:
            g.bar(P(a), P(b), -0.3, 0.06, 15.3, L[5] - 0.01, c="blue")
        # ground floor
        gz = lambda s: G(P(s)[1])  # noqa: E731,B023
        for a, b in spans(cuts + ([tuple(cars)] if cars else [])):
            if side == "S":
                g.S.wall(P(a), P(b), -1.0, 3.8)
                for x0, x1, c in ((a, min(b, 9.7), "blue"), (max(a, 9.7), min(b, 24.5), "navy"), (max(a, 24.5), b, "gold")):
                    if x1 - x0 > 0.05:
                        g.bar(P(x0), P(x1), -0.35, 0.0, -1.2, 4.0, c=c, seg=BAY, skip="B")
            else:
                g.bar(P(a), P(b), -0.3, 0.0, (gz(a) - 1.2, gz(b) - 1.2), (gz(a) + 0.95, gz(b) + 0.95), c="wall", seg=BAY, skip="B")
                g.guard(P(a), P(b), (gz(a), gz(b)))
        for a, b in cuts + ([tuple(cars)] if cars else []):
            g.bar(P(a), P(b), -0.3, 0.0, (gz(a) - 1.2, gz(b) - 1.2), (gz(a) - 0.005, gz(b) - 0.005), skip="KB")
        # fins in bays
        n = max(1, round(wf.L / BAY))
        w = wf.L / n
        for i in range(n + 1):
            s = min(max(w * i, 0.38), wf.L - 0.38)
            v = P(s)[1]
            if any(a - 0.4 < s < b + 0.4 for a, b in cuts) or (side == "E" and 34.2 < abs(v) < 41.8):
                continue
            on_car = cars and cars[0] < s < cars[1]
            m.c(g.C["column"]).wbox(wf, s - 0.3, s + 0.3, -0.95, -0.4, gz(s) - 0.8 if not on_car else L[1] - 0.5, 15.3, "conc", skip="TB" + ("K" if lod else ""))
            for k in range(1, 5):
                m.c(g.C["block"]).wbox(wf, s - 0.36, s + 0.36, -0.36, 0.02, L[k] + 0.0, L[k] + 1.02, "conc", skip="K")
        for i in range(n):
            a, b = w * i + 0.4, w * (i + 1) - 0.4
            if lod:
                if not any(a < c1 and b > c0 for c0, c1 in cuts):
                    m.c("#2b221f").wbox(wf, a, b, -0.2, 0.0, 4.45, 15.32, "conc", skip="KTB")
                continue
            c = max(1, round((b - a) / 0.42))
            for j in range(c):
                s = a + (b - a) * (j + 0.5) / c
                v = P(s)[1]
                if any(c0 - 0.15 < s < c1 + 0.15 for c0, c1 in cuts) or (side == "E" and 34.3 < abs(v) < 41.7):
                    continue
                m.c(g.C["fin"]).wbox(wf, s - 0.12, s + 0.12, -0.3, 0.0, 4.45, 15.32, "metal", skip="TK")
        g.bar(P(0), P(wf.L), -0.35, -0.02, 4.0, 4.45, c="back", seg=BAY, skip="KTLR") if not cuts else [g.bar(P(a), P(b), -0.35, -0.02, 4.0, 4.45, c="back", seg=BAY, skip="KTLR") for a, b in spans(cuts)]
    # ---- San Fernando Street: paint, doors, letters, plain banners, the canopy over the way in
    wf = WF((U0, V0), (UN, V0))
    if not lod:
        for i in range(8):
            s = 11.0 + 1.75 * i
            t = 0.35 + 0.14 * i
            m.c(GOLD).poly([wf.P(s, 0.55, 0.012), wf.P(s + t, 0.55, 0.012), wf.P(s + t + 3.3, 3.98, 0.012), wf.P(s + 3.3, 3.98, 0.012)], "paint", wf.n3())
    for u in (0.9, 26.4):
        s = u - U0
        m.c("#e8e8e4").wbox(wf, s - 1.05, s + 1.05, -0.05, 0.05, 0.2, 2.75, "metal", skip="KB")
        for d in (-0.96, 0.04):
            m.c("#cfd4d6").wbox(wf, s + d, s + d + 0.92, 0.0, 0.075, 0.3, 2.62, "metal", skip="KB")
            m.c("#ffffff").poly([wf.P(s + d + 0.18, 1.15, 0.08), wf.P(s + d + 0.74, 1.15, 0.08), wf.P(s + d + 0.74, 2.35, 0.08), wf.P(s + d + 0.18, 2.35, 0.08)], "glass", wf.n3())
    m.c(NAVY)
    kit.letters(m, "SAN JOSE STATE UNIVERSITY", wf, 31.9, 1.75, 0.95, "paint", align="CENTER", depth=0.03)
    kit.letters(m, "NORTH GARAGE", wf, 53.2, 1.75, 1.15, "paint", align="CENTER", depth=0.03)
    for i, c in enumerate(("#e7e9ea", NAVY, "#22262c", NAVY, "#e7e9ea")):
        s = BAY * (2 + i) + 0.45
        m.c(c).wbox(wf, s, s + BAY - 0.9, 0.0, 0.12, 5.2, 8.5, "conc")
    g.box(U0, -28.9, V0 - 2.4, V0, 3.95, 4.4, "metal", "blue")
    m.c("#f0f0ee")
    kit.letters(m, "NORTH GARAGE", WF((U0, V0 - 2.4), (-28.9, V0 - 2.4)), 4.85, 4.05, 0.3, "paint", depth=0.03)
    g.box(-37.8, -31.4, V0 - 2.2, V0 - 2.1, 2.55, 2.75, "metal", "#e0b32c")
    for u in (-37.9, -31.3):
        g.box(u - 0.09, u + 0.09, V0 - 2.3, V0 - 2.1, -0.3, 3.97, "metal", "#c9c5b6", "TB", walk=True)
    g.openings = [{"name": "way in from San Fernando Street", "kind": "garage", "u": -34.6, "v": V0, "n": (0, -1), "width": 6.4, "z": G(V0)},
                  {"name": "way out to Elizabeth Street", "kind": "garage", "u": -21.2, "v": V1, "n": (0, 1), "width": 6.4, "z": G(V1)}] + g.openings
    # ---- 9th Street towers with elevator, stair and bridges
    for s, (b0, b1) in BR.items():
        u0, u1, v0, v1 = -46.5, -42.6, b0 - 2.6, b1 + 4.15
        zs = [G(b0)] + L[1:]
        rect = (u0 + 0.3, u1 - 0.2, b0, v1 - 0.25)
        g.stair("9th street stair %s" % ("north" if s > 0 else "south"), rect, zs, "v", 0, b1 - b0)
        top = 23.4
        g.box(u0, u1, v0, b0, -1.2, top, "conc", "wall", "TB")                                                        # elevator shaft
        S.block((u0, u1, v0, b0), -1.5, top)
        for z in zs:
            g.box((u0 + u1) / 2 - 0.6, (u0 + u1) / 2 + 0.6, b0 - 0.05, b0 + 0.04, z, z + 2.2, "metal", "#9a9e9f", "SB")
        g.panel((u0, v1), (u0, b1), -1.2, top)
        g.panel((u0, b1), (u0, b0), 2.45, top, walk=False)
        S.wall((u0 + 0.1, b1), (u0 + 0.1, b0), 2.45, top)
        g.panel((u1, v1), (u0, v1), -1.2, top)
        g.panel((u1, b1), (u1, v1), -1.2, top)
        g.panel((u1, b0), (u1, b1), L[5] + 2.95, top, walk=False)
        g.box(u0 - 0.1, u1 + 0.1, v0 - 0.1, v1 + 0.1, top - 0.3, top + 0.1, "conc", "wall")
        wf = WF((u0, v0), (u1, v0))
        for a, b in ((0.12, 1.6), (2.3, wf.L - 0.12)):                                                               # gold panels, dark slot
            m.c(GOLD).wbox(wf, a, b, 0.0, 0.08, 3.2, top - 0.9, "metal", skip="K")
        m.c("#26292b").wbox(wf, 1.6, 2.3, 0.0, 0.03, 3.2, top - 0.9, "metal", skip="K")
        wf = WF((u0, v1), (u0, v0))
        for z0, z1 in ((2.6, 8.0), (8.6, 14.0), (14.6, 20.0)):
            a = v1 - b1
            m.c("#ffffff").poly([wf.P(a - 2.3, z0, 0.02), wf.P(a - 1.5, z0, 0.02), wf.P(a - 1.5, z1, 0.02), wf.P(a - 2.3, z1, 0.02)], "glass", wf.n3())
        for k in range(1, 6):
            z = L[k]
            g.deck("bridge %d %s" % (k, "north" if s > 0 else "south"), u1 - 0.2, U0, b0, b1, z, cell=9)
            for p, q in (((u1, b0), (U0, b0)), ((U0, b1), (u1, b1))):
                g.bar(p, q, -0.15, 0.0, z - 0.4, z + 0.35, skip="LR")
                g.rails(p, q, z, hs=(0.6, 0.85, 1.1), post=1.3, t=0.05, o=-0.07)
                g.guard(p, q, z)
        g.box(u1, U0, b0 - 0.1, b1 + 0.1, 19.2, 19.4, "conc", "wall")
        g.box(U0 - 0.35, U0 - 0.05, b0 - 0.1, b0 + 0.2, L[5], 19.25, "conc", "column", "TB")
        g.box(U0 - 0.35, U0 - 0.05, b1 - 0.2, b1 + 0.1, L[5], 19.25, "conc", "column", "TB")
        g.openings.append({"name": "9th Street stair and elevator, %s" % ("north" if s > 0 else "south"), "kind": "opening", "u": u0, "v": (b0 + b1) / 2, "n": (-1, 0), "width": b1 - b0, "z": zs[0]})
    # ---- 10th Street stair towers
    for s, (b0, b1) in EL.items():
        v0, v1 = (34.4, 41.5) if s > 0 else (-41.5, -34.6)
        u0, u1, top = U1, 43.2, 19.05
        zs = [G((b0 + b1) / 2)] + L[1:]
        g.stair("10th street stair %s" % ("north" if s > 0 else "south"), (u0, u1 - 0.22, v0 + 0.2, v1 - 0.2), zs, "v", 0 if s > 0 else 1, 1.9)
        land = (b0, b1)
        rest = (b1, v1) if s > 0 else (v0, b0)
        g.panel((u1, rest[0]), (u1, rest[1]), -1.2, top)
        g.panel((u1, land[0]), (u1, land[1]), 2.5, top, walk=False)
        S.wall((u1 - 0.1, land[0]), (u1 - 0.1, land[1]), 2.5, top)
        g.panel((u0, v0), (u1, v0), -1.2, top)
        g.panel((u1, v1), (u0, v1), -1.2, top)
        g.panel((u0, rest[1]), (u0, rest[0]), -1.2, top, o=0.2)
        g.panel((u0, land[1]), (u0, land[0]), L[5] + 2.3, top, walk=False, o=0.2)
        g.box(u0 - 0.1, u1 + 0.1, v0 - 0.1, v1 + 0.1, top - 0.25, top + 0.05, "conc", "wall")
        wf = WF((u1, v0), (u1, v1))
        x = (rest[0] + rest[1]) / 2 - v0
        m.c("#ffffff").poly([wf.P(x - 0.4, 1.5, 0.02), wf.P(x + 0.4, 1.5, 0.02), wf.P(x + 0.4, 17.6, 0.02), wf.P(x - 0.4, 17.6, 0.02)], "glass", wf.n3())
        g.openings.append({"name": "10th Street stair, %s" % ("north" if s > 0 else "south"), "kind": "opening", "u": u1, "v": (b0 + b1) / 2, "n": (1, 0), "width": 2.0, "z": zs[0]})
    g.box(-42.1, U0, 48.6, 62.1, -1.2, 2.7, "conc", "wall", "EB", walk=True)                                            # low room on 9th Street
    # ---- columns, beams, lights
    inner = lambda u, v: not (u < CU + 0.5 and abs(v) < CV + 0.8)  # noqa: E731
    for v in VCOL:
        for u in ROWS:
            if inner(u, v):
                g.column(u, v, G(v) - 0.3, L[5] - 0.2, 0.55, 0.75)
                S.block((u - 0.28, u + 0.28, v - 0.38, v + 0.38), G(v) - 0.3, L[5] - 0.25)
        if lod:
            continue
        for k in range(1, 6):
            g.bar((U0 + 0.5 if inner(U0 + 1, v) else CU + 0.1, v), (U1 - 0.5, v), -0.22, 0.22, L[k] - 0.72, L[k] - 0.2, c="beam", seg=9.8, skip="LRT")
            for u in LANES:
                if inner(u, v + 4.9) and v < 58:
                    g.lamp(u, v + 4.9, L[k] - 0.21, "v")
    # ---- paint
    for k in range(6):
        if lod and k < 5:
            continue
        z = (lambda u, v: G(v)) if k == 0 else (lambda u, v, z=L[k]: z)
        dbl = k == 5
        for i, u in enumerate(ROWS):
            f = 1 if i % 2 == 0 else -1
            g.row(k, (u - 4.3, -56.0), (0, 1), 33, (4.3, 3.55 * f), z, 3.35, double=dbl)
            g.row(k, (u + 4.3, -56.0 + (3.55 if f > 0 else 0.0)), (0, 1), 33, (-4.3, -3.55 * f), z, 3.35, double=dbl)
        g.row(k, (-34.1, -58.0), (0, 1), 34, (-4.1, 3.4), z, 3.35, double=dbl)
        g.row(k, (35.0, -54.5), (0, 1), 33, (4.4, -3.4), z, 3.35, double=dbl)
        g.row(k, (-37.4, 63.2), (1, 0), 27, (0, 4.6), z, 2.6, double=dbl)
        g.row(k, (-37.4, -63.6), (1, 0), 27, (0, -4.8), z, 2.6, double=dbl)
        for i, u in enumerate(LANES):
            for v in (-44.0, -20.0, 20.0, 44.0):
                g.arrow(u, v, (0, 1 if i % 2 == 0 else -1), z)
        for u in (-12.0, 13.0):
            g.arrow(u, 60.8, (1, 0), z)
            g.arrow(u, -59.8, (-1, 0), z)
    for u in (-20.0, 3.0, 26.3):
        for v in (47.9, 28.4, 8.9, -10.5, -30.5, -50.1):
            g.post(u, v, L[5], 6.8)
    for u, v in UNITS:
        g.box(u - 1.1, u + 1.1, v - 1.0, v + 1.0, L[5] + 0.12, L[5] + 1.55, "metal", "#a9adab", "")
        S.block((u - 1.4, u + 1.4, v - 1.3, v + 1.3), L[5] - 0.2, L[5] + 1.6)
        g.box(u - 1.4, u + 1.4, v - 1.3, v + 1.3, L[5] - 0.02, L[5] + 0.12, "conc", "wall", "B")
    return g


SUN = 205
VIEWS = {
    "san_fernando": (-8, -100, 1.8, -8, -60, 7.0, 20, SUN, 40),
    "way_in": (-42, -84, 1.8, -31, -60, 3.4, 24, SUN, 40),
    "ninth_street": (-72, -22, 1.8, -40, 4, 7.0, 22, 260, 38),
    "student_services": (-58, 14, 1.8, -42, 2, 3.0, 24, 280, 38),
    "tenth_street": (66, 72, 1.8, 40, 34, 7.0, 24, 60, 38),
    "ramp_deck2": (-34, -22, 8.8, -30, -4, 8.0, 18, SUN, 40),
    "roof": (-19, -26, 18.2, -34, 4, 16.4, 20, SUN, 45),
    "air_sw": (-105, -110, 66, -6, 0, 5, 30, SUN, 45),
}
