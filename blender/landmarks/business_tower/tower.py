"""The Business Tower (OSM w25774833): deck, lobby storey, shaft with its fins, broad west stair, north ramp, bridge to Boccardo.
Grid frame of its own footprint, world heights. Measured from lidar unless marked (guess)."""
from kit import FE, FN, FS, FW, lin, rect, tone

BASE = -1.81
LOW = -3.0                                         # foot of every wall: the ground is at -1.9 at its lowest
WALL, TRIM, DARK = "#e2d7c7", "#ece6da", "#4a4642"
DECK, PAVE, ROOF, TEAL, RAIL = "#dfd6c8", "#bdb4a6", "#ccc9c2", "#437d79", "#6f7f7a"
GLASS, GLASS_L = "#56656f", "#4b5a62"
YD, YP = 2.5, 3.45                                 # deck, top of its parapet
YS, YB = 6.5, 8.4                                  # soffit of the band over the lobby, its top ledge
YR, YT = 36.8, 40.05                               # roof, parapet
PLAN = (-13.5, 12.9, -8.0, 9.7)                    # shaft walls u0 u1 v0 v1
BAND = (-14.4, 13.9, -8.9, 10.6)                   # outer plane of band and columns
LOBBY = (-11.8, 11.3, -6.3, 8.0)                   # glass of the lobby (guess)
OUT = (-16.5, 15.85, -11.0, 12.6)                  # deck, outside of the parapet
PAIRS_U, PAIRS_V, SINGLE_V = (-9.5, -3.4, 2.75, 8.85), (-4.15, 5.85), 0.85
SILLS = [10.3 + 3.672 * i for i in range(8)]
STAIR = (-2.95, 4.95)                              # broad west stair, clear width in v
BRIDGE = (3.2, 3.75, 7.9, 8.4, -18.72)             # parapet, walk, parapet in u; far end in v
RAMP_GAP = (-8.65, -6.6)


def sides(r):
    """(plane, a0, a1) of the four sides of a rectangle, outside = away from it."""
    u0, u1, v0, v1 = r
    return ((FN(v1), u0, u1, "N"), (FS(v0), u0, u1, "S"), (FW(u0), v0, v1, "W"), (FE(u1), v0, v1, "E"))


def shaft(k):
    top = 37.95
    joints = [s - 0.12 for s in SILLS] + [YB + 0.02]
    for fr, a0, a1, side in sides(PLAN):
        groups = [(c - 1.87, c + 1.87, c) for c in (PAIRS_U if side in "NS" else PAIRS_V)]
        if side in "WE":
            groups.append((SINGLE_V - 0.75, SINGLE_V + 0.75, None))
        groups.sort()
        x = a0
        for g0, g1, c in groups + [(a1, a1, None)]:
            with k.c(WALL):
                k.joints(fr, x, g0, YB, top, "rib", at=joints, k=0.62)
            x = g1
        with k.c(TRIM):
            for g0, g1, c in groups:
                recs = [(g0 + 0.22, c - 0.62), (c + 0.62, g1 - 0.22)] if c is not None else [(g0 + 0.22, g1 - 0.22)]
                for f0, f1 in ((g0, g0 + 0.22), (g1 - 0.22, g1)):
                    k.bar(fr, f0, f1, YB - 0.05, top, -0.22, 0.80, "conc", skip="KB")
                if c is not None:                                                     # centre pier with splayed corners
                    ring = [(c - 0.62, -0.22), (c - 0.62, 0.55), (c - 0.45, 0.90), (c + 0.45, 0.90), (c + 0.62, 0.55), (c + 0.62, -0.22)]
                    z1 = 38.85
                    for (p, o), (q, r) in zip(ring, ring[1:]):
                        n = fr.d3() if p == q and p > c else tuple(-x for x in fr.d3()) if p == q else fr.n3()
                        k.poly([fr.P(p, YB - 0.05, o), fr.P(q, YB - 0.05, r), fr.P(q, z1, r), fr.P(p, z1, o)], "conc", n)
                    k.poly([fr.P(p, z1, o) for p, o in ring], "conc", (0, 0, 1))
                for r0, r1 in recs:
                    recess(k, fr, r0, r1, top)
            # smooth band under the coping
            k.joints(fr, a0, a1, top, YT, "conc", vert=[(a0 + a1) / 2], k=0.75)
    u0, u1, v0, v1 = PLAN
    t = 0.35
    with k.c(TRIM):
        for r in (rect(u0, u1, v0, v0 + t), rect(u0, u1, v1 - t, v1), rect(u0, u0 + t, v0 + t, v1 - t), rect(u1 - t, u1, v0 + t, v1 - t)):
            k.flat(r, YT)
    with k.c(ROOF):
        i = (u0 + t, u1 - t, v0 + t, v1 - t)
        k.flat(rect(*i), YR)
        for fr, a0, a1 in ((FS(i[3]), i[0], i[1]), (FN(i[2]), i[0], i[1]), (FE(i[0]), i[2], i[3]), (FW(i[1]), i[2], i[3])):
            k.quad(fr, a0, a1, YR, YT, "conc")
    with k.c(WALL, 0.92):                                                              # lift machine room
        k.box(-6.0, 4.3, -2.35, 4.1, YR, 40.7, "conc", skip="B")
    if not k.lod:
        with k.c("#9aa0a2"):
            for q in ((6.2, 9.4, -4.6, -1.6, 1.7), (6.4, 9.0, 1.2, 4.4, 1.5), (-10.4, -8.0, 0.5, 3.0, 1.3)):
                k.box(q[0], q[1], q[2], q[3], YR, YR + q[4], "fit", skip="B")


def recess(k, fr, r0, r1, top):
    """One vertical strip of windows between two fins: dark glass 0.2 m behind the wall, a sloped ledge at every floor."""
    o = -0.22
    zs = [YB] + SILLS + [top]
    for i, (z0, z1) in enumerate(zip(zs, zs[1:])):
        head = 0.16 if i < len(zs) - 2 else 0.30
        g0, g1 = z0 + (0.0 if i else 0.35), z1 - head
        with k.c(GLASS):
            k.quad(fr, r0, r1, g0, g1, "glass", o)
        k.quad(fr, r0, r1, g1, z1, "conc", o + 0.03)
        if not k.lod:
            k.poly([fr.P(r0, g1, o), fr.P(r1, g1, o), fr.P(r1, g1, o + 0.03), fr.P(r0, g1, o + 0.03)], "conc", (0, 0, -1))
            with k.c(DARK):
                for a, b in ((r0, r0 + 0.05), (r1 - 0.05, r1)):
                    k.bar(fr, a, b, g0, g1, o, o + 0.05, "fit", skip="KTB")
                if g1 - g0 > 1.6:
                    z = g0 + 0.95
                    k.bar(fr, r0, r1, z, z + 0.06, o, o + 0.055, "fit", skip="KLR")
        if i == 0:
            k.quad(fr, r0, r1, z0, g0, "conc", o + 0.03)
        if i < len(zs) - 2:                                                            # ledge
            k.bar(fr, r0, r1, z1 - 0.13, z1, o, 0.66, "conc", skip="KLR", slope=0.045)
    k.bar(fr, r0, r1, top - 0.14, top, o, 0.74, "conc", skip="KLR")


def lobby(k):
    """Band, columns and the glass box behind them."""
    dirt = lambda p: tone(lin(TRIM), 1.0 - 0.10 * max(0.0, min(1.0, (YS + 0.5 - p[2]) / 0.6)))
    for fr, a0, a1, side in sides(BAND):
        with k.c(dirt):
            k.joints(fr, a0, a1, YS, YB, "conc", vert=[c for c in ((-9.5, -3.4, 2.75, 8.85) if side in "NS" else (-4.15, 5.85))], k=0.7, w=0.02)
    u0, u1, v0, v1 = BAND
    s0, s1, t0, t1 = PLAN
    g0, g1, h0, h1 = LOBBY
    with k.c(TRIM, 0.94):
        for r in (rect(u0, u1, v0, t0), rect(u0, u1, t1, v1), rect(u0, s0, t0, t1), rect(s1, u1, t0, t1)):
            k.flat(r, YB)
    with k.c(TRIM, 0.90):
        for r in (rect(u0, u1, v0, h0), rect(u0, u1, h1, v1), rect(u0, g0, h0, h1), rect(g1, u1, h0, h1)):
            k.flat(r, YS, up=False)
    w = 0.55
    cols = [(c, v) for c in PAIRS_U for v in (v0 + w, v1 - w)] + [(u, c) for c in PAIRS_V for u in (u0 + w, u1 - w)]
    foot = lambda p: tone(lin(TRIM), 0.86 + 0.14 * min(1.0, (p[2] - YD) / 1.2))
    for u, v in cols:
        with k.c(foot):
            for za, zb in ((YD, YD + 1.2), (YD + 1.2, YS)):
                k.box(u - w, u + w, v - w, v + w, za, zb, "conc", skip="BT")
    for fr, a0, a1, side in sides(LOBBY):
        n = round((a1 - a0) / 1.54)
        k.glazing(fr, a0, a1, YD, YS, 0.0, n, (YD + 2.35,), GLASS_L, DARK, bar=0.07, deep=0.12)
        with k.c(TRIM, 0.55):
            k.quad(fr, a0, a1, YD, YD + 0.12, "conc", 0.13)
            k.quad(fr, a0, a1, YS - 0.28, YS, "conc", 0.13)
        if not k.lod:                                                                  # corner posts and white blinds behind some lights
            with k.c(TRIM, 0.9):
                for a in (a0, a1):
                    k.bar(fr, a - 0.16, a + 0.16, YD, YS, -0.1, 0.16, "conc", skip="KBT")
    k.door(FW(g0), 0.85, 3.6, YD, 2.32, 0.13, GLASS_L, "#8f8d86", leaves=4, name="tower west (top of the broad stair)")
    k.door(FN(h1), -2.6, 1.9, YD, 2.32, 0.13, GLASS_L, "#8f8d86", name="tower north (top of the ramp)")
    k.door(FS(h0), 5.9, 1.9, YD, 2.32, 0.13, GLASS_L, "#8f8d86", name="tower south (bridge)")
    if not k.lod:                                                                      # soffit lights
        with k.c("#f4efe2"):
            for a in (-12.1, -6.45, -0.3, 5.8, 11.6):
                for v in (v0 + 1.35, v1 - 1.35):
                    k.box(a - 0.3, a + 0.3, v - 0.3, v + 0.3, YS - 0.03, YS, "fit", skip="T")


def deck(k):
    u0, u1, v0, v1 = OUT
    b0, b1, c0, c1 = BAND
    g0, g1, h0, h1 = LOBBY
    t = 0.5
    for r in (rect(u0 + t, u1 - t, v0 + t, h0), rect(u0 + t, u1 - t, h1, v1 - t), rect(u0 + t, g0, h0, h1), rect(g1, u1 - t, h0, h1)):
        k.pavers(r[0][0], r[1][0], r[0][1], r[2][1], YD, PAVE)
    with k.c(DECK, 0.72):
        i = 0.3                                                                       # over the set-back wall as well
        for r in (rect(u0, u1, v0, c0 + i), rect(u0, u1, c1 - i, v1), rect(u0, b0 + i, c0 + i, c1 - i), rect(b1 - i, u1, c0 + i, c1 - i)):
            k.flat(r, 1.8, up=False)
    gaps = {"N": [RAMP_GAP], "S": [(BRIDGE[1], BRIDGE[2])], "W": [STAIR], "E": []}
    stain = lambda p: tone(lin(DECK), 0.90 + 0.10 * min(1.0, abs(p[2] - 1.8) / 0.5))
    for fr, a0, a1, side in sides(OUT):
        inner = side in "WE"
        with k.c(stain):
            k.joints(fr, a0, a1, 1.8, 2.32, "conc", vert=[a0 + (a1 - a0) * i / 5 for i in range(1, 5)], k=0.7)
        x0, x1 = (a0 + t, a1 - t) if inner else (a0, a1)
        x = x0
        with k.c(DECK):
            for p, q in gaps[side] + [(x1, x1)]:
                ends = ("" if x > x0 + 1e-6 else "L") + ("" if q < x1 - 1e-6 else "R")
                k.bar(fr, x, p, YD, YP, -t, 0.0, "conc", skip="BF" + ends)
                x = q
            x = a0
            for p, q in gaps[side] + [(a1, a1)]:
                k.quad(fr, x, p, 2.32, YP, "conc")
                k.quad(fr, p, q, 2.32, YD, "conc")
                if q > p:
                    k.bar(fr, p, q, YD - 0.02, YD, -t, 0.0, "conc", skip="LRKFB")
                x = q
    # low benches in the four corners
    with k.c(DECK, 0.95):
        for su, x0, x1 in ((-1, -13.9, -10.2), (1, 10.4, 13.5)):
            for sv, v in ((-1, -9.6), (1, 10.95)):
                k.box(x0, x1, v - 0.22, v + 0.22, YD, YD + 0.42, "conc", skip="B")
                u = x0 + 0.22 if su < 0 else x1 - 0.22
                a, b = (v + 0.22, v + 3.6) if sv < 0 else (v - 3.6, v - 0.22)
                k.box(u - 0.22, u + 0.22, a, b, YD, YD + 0.42, "conc", skip="B" + ("S" if sv < 0 else "N"))


def ground_floor(k):
    """Set back under the deck: cream piers, teal panels, some glass (guess, after the ground floor of Boccardo next door)."""
    for fr, a0, a1, side in sides(BAND):
        cs = [a0] + list(PAIRS_U if side in "NS" else PAIRS_V) + [a1]
        with k.c(WALL, 0.9):
            for i, c in enumerate(cs):
                p, q = (c, c + 0.8) if i == 0 else (c - 0.8, c) if i == len(cs) - 1 else (c - 0.55, c + 0.55)
                k.bar(fr, p, q, LOW, 1.8, -0.25, 0.0, "conc", skip="KBT")
        for i, (p, q) in enumerate(zip(cs, cs[1:])):
            p, q = p + (0.8 if i == 0 else 0.55), q - (0.8 if i == len(cs) - 2 else 0.55)
            m = (p + q) / 2
            with k.c(TEAL):
                k.joints(fr, p, q, LOW, 1.8, "conc", vert=[m - 1.0, m + 1.0], o=-0.25)
            if i % 2 == 0 or side == "S":
                k.glazing(fr, m - 0.95, m + 0.95, -1.0, 1.2, -0.23, 2, (0.55,), GLASS, DARK, deep=0.07)
    k.door(FS(BAND[2]), -0.33, 1.9, -1.78, 2.3, -0.14, GLASS, TEAL, name="tower ground floor (court)")


def stair(k):
    v0, v1 = STAIR
    fr = FN(0.0)                                                                       # a = u, o = v
    with k.c("#cfc6b7"):
        k.flight(fr, -24.6, 0.20, -22.5, 1.37, v0, v1, 7, LOW)
        k.flight(fr, -19.0, 1.37, -16.5, YD, v0, v1, 7, LOW + 0.0)
        k.pavers(-22.5, -19.0, v0, v1, 1.37, "#cfc6b7", 1.75)
        k.quad(FN(v1), -22.5, -19.0, LOW, 1.37, "conc")
        k.quad(FS(v0), -22.5, -19.0, LOW, 1.37, "conc")
        k.quad(FE(-16.5), v0, v1, LOW, YD, "conc")
    top = [(-24.75, 1.12), (-22.5, 2.32), (-19.15, 2.32), (-16.6, YP), (-16.5, YP), (-16.5, LOW), (-24.75, LOW)]
    with k.c(DECK):
        for a, b in ((v0 - 0.5, v0), (v1, v1 + 0.5)):
            k.plate(fr, top[::-1], a, b, "conc", skip="B")
    for v in (v0 + 0.12, 1.0, v1 - 0.12):
        k.rail([(-24.6, v, 0.20), (-22.5, v, 1.37), (-19.0, v, 1.37), (-16.5, v, YD)], h=0.9, col="#5d6664", mids=(), post=1.9)


def ramp(k):
    """Three runs north of the tower, 1 in 12, solid down to the ground, with metal rails."""
    fr = FN(0.0)
    legs = [((-8.7, 12.6), (-6.5, 17.0), 2.5, 2.5), ((-6.5, 14.75), (2.0, 17.0), 2.45, 1.72), ((2.0, 14.75), (3.75, 19.1), 1.72, 1.72),
            ((-7.0, 17.15), (2.0, 19.1), 1.05, 1.72), ((-8.7, 17.15), (-7.0, 21.2), 1.02, 1.02), ((-7.0, 19.25), (3.3, 21.2), 1.02, 0.16)]
    with k.c("#c9c1b3"):
        for (u0, v0), (u1, v1), z0, z1 in legs:
            k.plate(fr, [(u0, LOW), (u1, LOW), (u1, z1), (u0, z0)], v0, v1, "conc", skip="B")
    e = 0.10
    for pts in ([(-8.7 + e, 12.65, 2.5), (-8.7 + e, 17.0 - e, 2.5), (-6.5, 17.0 - e, 2.47), (2.0, 17.0 - e, 1.72)],
                [(-6.5 - e, 12.65, 2.5), (-6.5 - e, 14.75 + e, 2.5), (2.0, 14.75 + e, 1.72), (3.75 - e, 14.75 + e, 1.72), (3.75 - e, 19.1 - e, 1.72), (2.0, 19.1 - e, 1.72), (-7.0, 19.1 - e, 1.05)],
                [(-8.7 + e, 17.15 + e, 1.02), (-8.7 + e, 21.2 - e, 1.02), (-7.0, 21.2 - e, 1.02), (3.3, 21.2 - e, 0.16)],
                [(-7.0, 19.25 + e, 1.02), (3.3, 19.25 + e, 0.16)]):
        k.rail(pts, h=0.92, col=RAIL)


def bridge(k):
    a, b, c, d, v = BRIDGE
    y0 = OUT[2]
    with k.c(DECK):
        for p, q in ((a, b), (c, d)):
            k.box(p, q, v, y0, YD, YP, "conc", skip="BNS")
        k.quad(FW(a), v, y0, 1.8, YD, "conc")
        k.quad(FE(d), v, y0, 1.8, YD, "conc")
    with k.c(DECK, 0.72):
        k.flat(rect(a, d, v, y0), 1.8, up=False)
    k.pavers(b, c, v, y0 + 0.5, YD, PAVE)
    if not k.lod:
        with k.c("#7d7a74"):                                                           # expansion joint at Boccardo
            k.flat(rect(b, c, v, v + 0.06), YD + 0.012)


def build(k):
    ground_floor(k)
    deck(k)
    lobby(k)
    shaft(k)
    stair(k)
    ramp(k)
    bridge(k)


# ------------------------------------------------------------------------------------------------ walking and hitting
def structure(s):
    u0, u1, v0, v1 = OUT
    t = 0.5
    s.floor("deck", rect(u0, u1, v0, v1), YD)
    s.floor("bridge", rect(BRIDGE[1], BRIDGE[2], BRIDGE[4] - 0.3, v0), YD)
    a, b = STAIR
    s.floor("stair_low", rect(-24.6, -22.5, a, b), slope=((-24.6, 0), 0.20, (-22.5, 0), 1.37), riser=0.167)
    s.floor("stair_landing", rect(-22.5, -19.0, a, b), 1.37)
    s.floor("stair_high", rect(-19.0, -16.5, a, b), slope=((-19.0, 0), 1.37, (-16.5, 0), YD), riser=0.161)
    s.floor("ramp_link", rect(-8.7, -6.5, 12.6, 17.0), YD)
    s.floor("ramp_1", rect(-6.5, 2.0, 14.75, 17.0), slope=((-6.5, 0), 2.5, (2.0, 0), 1.72))
    s.floor("ramp_turn_1", rect(2.0, 3.75, 14.75, 19.1), 1.72)
    s.floor("ramp_2", rect(-7.0, 2.0, 17.15, 19.1), slope=((-7.0, 0), 1.02, (2.0, 0), 1.72))
    s.floor("ramp_turn_2", rect(-8.7, -7.0, 17.15, 21.2), 1.02)
    s.floor("ramp_3", rect(-7.0, 3.3, 19.25, 21.2), slope=((-7.0, 0), 1.02, (3.3, 0), 0.16))
    # parapets of deck and bridge, cheeks of the stair, rails of the ramp
    g = RAMP_GAP
    i = 0.25
    s.wall([(g[0], v1 - i), (u0 + i, v1 - i), (u0 + i, b)], 1.8, YP)
    s.wall([(u0 + i, a), (u0 + i, v0 + i), (BRIDGE[0] + i, v0 + i), (BRIDGE[0] + i, BRIDGE[4])], 1.8, YP)
    s.wall([(BRIDGE[3] - i, BRIDGE[4]), (BRIDGE[3] - i, v0 + i), (u1 - i, v0 + i), (u1 - i, v1 - i), (g[1], v1 - i)], 1.8, YP)
    for v in (a - 0.25, b + 0.25):
        s.wall([(-24.7, v), (-22.5, v)], LOW, 2.0)
        s.wall([(-22.5, v), (-19.1, v)], LOW, 2.32)
        s.wall([(-19.1, v), (-16.5, v)], LOW, YP)
    s.wall([(-8.6, 12.6), (-8.6, 16.9), (-6.5, 16.9)], 1.8, 3.42)
    s.wall([(-6.6, 12.6), (-6.6, 14.85), (-2.2, 14.85)], 1.8, 3.42)
    s.wall([(-6.5, 17.05), (2.0, 17.05)], 1.1, 3.0)
    s.wall([(-2.2, 14.85), (3.65, 14.85), (3.65, 19.0), (2.0, 19.0)], 1.0, 2.65)
    s.wall([(-7.0, 19.17), (2.0, 19.17)], 0.6, 2.2)
    s.wall([(-8.6, 17.25), (-8.6, 21.1), (-7.0, 21.1)], LOW, 1.94)
    s.wall([(-7.0, 21.1), (-1.5, 21.1)], LOW, 1.9)
    s.wall([(-1.5, 21.1), (3.3, 21.1)], LOW, 1.3)
    s.wall([(2.0, 19.35), (3.3, 19.35)], LOW, 1.2)
    # solids
    w = lambda r: rect(*r)
    s.block(w(BAND), LOW, 2.2)
    s.block(w(LOBBY), 2.2, YS)
    s.block(w(BAND), YS, YB)
    s.block(w((-14.4, 13.8, -8.9, 10.6)), YB, YT)
    c0, c1, d0, d1 = BAND
    for u, v in [(c, v) for c in PAIRS_U for v in (d0 + .55, d1 - .55)] + [(u, c) for c in PAIRS_V for u in (c0 + .55, c1 - .55)]:
        s.block(rect(u - .55, u + .55, v - .55, v + .55), 2.2, YS)
    for x0, x1, uu in ((-13.9, -10.2, -13.68), (10.4, 13.5, 13.28)):
        for v, m in ((-9.6, 1), (10.95, -1)):
            s.block(rect(x0, x1, v - .22, v + .22), 2.2, YD + 0.42)
            p, q = sorted((v + m * .22, v + m * 3.6))
            s.block(rect(uu - .22, uu + .22, p, q), 2.2, YD + 0.42)
    # what is solid below the outdoor floors, so nobody walks into it from the court
    s.block(rect(-24.6, -22.5, a - .5, b + .5), LOW, 0.15)
    s.block(rect(-22.5, -16.5, a - .5, b + .5), LOW, 1.30)
    for r, h in ((rect(-8.7, -6.5, 12.6, 17.0), 2.42), (rect(-6.5, 2.0, 14.75, 17.0), 1.6), (rect(2.0, 3.75, 14.75, 19.1), 1.6), (rect(-7.0, 2.0, 17.15, 19.1), 0.95), (rect(-8.7, -7.0, 17.15, 21.2), 0.95)):
        s.block(r, LOW, h)
