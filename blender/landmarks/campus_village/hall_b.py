"""Building B: a fifteen-storey tower with a clock gable, two nine-storey wings of hipped bays, seven-storey ends, the
Resident Activity Center pavilion on the campus court, and the garage court on 10th Street."""
import math

import params
import parts
import roofs
import tex
from kit import C, Wall, Win, bands, flat_band, mould, mul, outline, runs, tag_ring

P = params.B
GROUND, LOW = -0.5, -1.9                      # walls run below the lowest ground beside them; LOW next to the garage ramps
S, SW, SE = P["tower_sill"], P["wing_sill"], P["end_sill"]
PINK, CREAM, STONE, T = C["pink"], C["cream"], C["stone"], C["trim"]
BRICK = (1.0, 1.0, 1.0)
F0 = params.BASE_Y["b"]
COURSE, CORNICE = 43.70, 49.85                # deep string course under floor 14, main cornice
HI, PAR = P["tower"]["parapet_w"], P["tower"]["parapet"]

# ---- windows (photo: single-hung, dark green frames, cream sills; pink aprons on the cream fields)
SILL = (0.12, 0.07, 0.05)
RAIL = ("h", .44, 0, 1)
APRON = (0.0, -0.95, -0.22, PINK)
HEAD = (0.05, 1.80, 2.05, CREAM)
TF = Win("b_tf", 1.22, 1.80, 0.17, 0.06, bars=(RAIL,), sill=SILL, inner=False, trims=(APRON,))
TP = Win("b_tp", 1.22, 1.80, 0.17, 0.06, bars=(RAIL,), sill=SILL, inner=False, trims=(HEAD,))
TC = Win("b_tc", 1.22, 1.80, 0.17, 0.06, bars=(RAIL,), sill=SILL, inner=False)
TA = Win("b_ta", 1.22, 2.10, 0.17, 0.06, arch=0.52, bars=(("h", .38, 0, 1),), sill=SILL, inner=False)
TD = Win("b_td", 1.70, 1.80, 0.17, 0.06, bars=(("v", .5, 0, 1), RAIL), sill=SILL, units=2, inner=False, bar=0.06)
TDA = Win("b_tda", 1.70, 2.10, 0.17, 0.06, arch=0.55, bars=(("v", .5, 0, 1), ("h", .38, 0, 1)), sill=SILL, inner=False, bar=0.06)
L2 = Win("b_l2", 1.12, 2.15, 0.17, 0.06, bars=(("h", .44, 0, 1),), sill=SILL, inner=False, trims=((0.05, 2.15, 2.42, CREAM),))
WP = Win("b_wp", 1.10, 1.70, 0.17, 0.055, bars=(RAIL,), sill=SILL, inner=False)
B2 = Win("b_b2", 1.30, 2.00, 0.18, 0.06, arch=0.30, ring=0.22, bars=(("h", .42, 0, 1),), sill=(0.10, 0.07, 0.08))
B1 = Win("b_b1", 1.20, 2.15, 0.18, 0.06, arch=0.30, ring=0.22, bars=(("h", .40, 0, 1),), room="T", sill=(0.12, 0.08, 0.08))
SF = Win("b_sf", 1.75, 2.95, 0.20, 0.07, bars=(("v", .5, 0, 1), ("h", .78, 0, 1)), room="T", units=2, bar=0.07)
WS = Win("b_ws", 1.05, 6.45, 0.18, 0.06, arch=0.28, ring=0.22, bars=(("v", .5, 0, 1), ("h", .20, 0, 1), ("h", .415, 0, 1), ("h", .545, 0, 1), ("h", .76, 0, 1)), room="T", stack=2,
         panels=((.415, .545, "spandrel"),))
WS1 = Win("b_ws1", 1.05, 2.65, 0.18, 0.06, bars=(("v", .5, 0, 1), ("h", .48, 0, 1)), room="T")          # the tall strips as two cells, lod1 only
WS2 = Win("b_ws2", 1.05, 2.95, 0.18, 0.06, arch=0.28, bars=(("v", .5, 0, 1), ("h", .48, 0, 1)), room="T")

FLANK = {"fw1", "fw2", "fn2", "fn3", "fs2", "fs3", "te1", "te3", "cn3", "cs3"}          # cream field between pink piers
COURT = {"te1", "te2", "te3", "cn3", "cs3", "cn2", "cs2", "gn1", "gs1", "gi1", "gi2", "gi3", "gi4", "gi5", "gi6"}
SLOTS = {"gw1", "gw2", "gi1", "gi2", "gi3", "gi4", "gi5", "gi6", "gn1", "gs1", "te2"}
TOWER = FLANK | COURT | SLOTS | {"tw", "dn", "ds", "fn1", "fs1", "un", "us"}
ENDS = {"xs1", "xs2", "xs3", "xs4", "xe1", "xw1", "ne1", "nn1", "nn2", "nw1"}
JUNC = {"cn1", "cs1", "jn", "js", "cn2j", "cs2j", "fk1", "fk2", "fk3", "fk4"}
TALL = {"fw1", "fw2", "tw", "fn3", "fs3"}                                                # flanks with the higher parapet
SUNK = {"cn1", "cs1", "cn2", "cs2", "cn2j", "cs2j", "gn1", "gs1", "cn3", "cs3"}          # these stand beside the ramps
CLOCK_V = (P["clock"]["v"] - 3.32, P["clock"]["v"] + 3.32)


def b_(t):
    return t.strip("'")


def build(k):
    segs = outline(tag_ring(P["ring"]))
    for p, q, tag in segs:
        w = Wall(k, p, q, tag + "%.0f" % (p[0] + 7 * p[1]))
        t, ret = b_(tag), tag.endswith("'")
        cs = [] if ret else [w.s(c) for c in P["win"].get(t, [])]
        if t in SLOTS:
            slot(w, t, ret)
        elif t in TOWER:
            tower(w, t, ret, cs)
        elif t in ENDS:
            end(w, t, ret, cs)
        elif t in JUNC:
            junction(w, t, ret, cs)
        else:
            wing(w, t, ret, cs)
    upper = tower_top_outline(segs)
    for p, q, tag in upper:
        if tag in ("un", "us"):
            w = Wall(k, p, q, tag + "%.0f" % p[0])
            pv = w.panel_uv(3.3, 0.2, 3.05, S[3] - 0.58)
            w.zone(31.75, 40.70, "panel", PINK, pv)
            w.zone(40.70, PAR - 0.12, "panel", CREAM, pv)
    courses(k, segs, upper)
    tower_roof(k, upper)
    crown(k)
    wing_roofs(k, segs)
    end_roofs(k)
    pavilion(k)
    flank_fronts(k, segs)
    street_court(k)


# ---------------------------------------------------------------------------------------------------- walls
def brick_base(w, t, ret, cs, top, low):
    """Brick storeys below the first stone band."""
    b = w.brick_uv()
    z0 = LOW if t in SUNK else GROUND
    rows = []
    if t in FLANK and not low:
        rows = [(SF, F0 + 0.10, cs if t != "fw2" else [], 0), (B2, S[1], cs, 1)]
    elif t in ("dn", "ds") and not ret:
        rows = [(SF, F0 + 0.10, [w.L * .27, w.L * .73], 0), (B2, S[1], [w.L * .27, w.L * .73], 1)]
    elif t in ("fn1", "fs1"):
        rows = [(B2, S[1], cs, 1)]
    elif t in ENDS:
        rows = [(B1, 3.05, cs, 0)]
    elif t in ("jn", "js", "cn1", "cs1"):
        rows = [(B1, 3.05, cs, 0)]
    elif t[:2] in ("be", "bw"):
        rows = [(WS, 2.95, cs, 0)] if not w.k.lod else [(WS1, 2.95, cs, 0), (WS2, 6.45, cs, 1)]
    elif t in ("fk2", "fk3") and not ret:
        rows = [(SF, F0 + 0.02, [w.L / 2], 0)]
    w.zone(z0, top, "brick", BRICK, b, [r for r in rows if r[2]])


def tower(w, t, ret, cs):
    """Full-height tower wall: brick base, one pink storey, nine storeys of pink and cream fields, three cream storeys, parapet."""
    par = (HI if t in TALL else PAR) - 0.12
    L = w.L
    pitch = abs(cs[1] - cs[0]) if len(cs) > 1 else 2.6
    sj = (cs[0] + pitch / 2) if cs else (0.0 if ret else L / 2)
    pv = w.panel_uv(pitch if not ret else 3.2, sj, 3.05, S[3] - 0.58)
    low = t in COURT
    if t == "tw":
        return tower_front(w, ret, cs, pv, par)
    brick_base(w, t, ret, cs, 6.72 if low else 10.15, low)
    if t in ("dn", "ds") and not ret:
        return diagonal(w, pv, par)
    z = 10.15
    if low:                                                              # court side: one brick storey, two pink ones
        w.zone(6.72, 13.20, "panel", PINK, pv, [(TP, S[1], cs, 1), (TP, S[2], cs, 2)] if cs else [])
        z = 13.20
    else:
        w.zone(10.15, 13.20, "panel", PINK, pv, [(TP, S[2], cs, 2)] if cs else [])
    field = t in FLANK and not ret and len(cs) > 1
    if field:                                                            # cream field from outside the first window to outside the last
        a, b = min(cs) - 1.16, max(cs) + 1.16
        w.zone(13.20, 40.70, "panel", PINK, pv, [(TF, S[i], cs, i) for i in range(3, 12)], fields=[(a, b, 13.20, 40.70, CREAM)])
    else:
        w.zone(13.20, 40.70, "panel", PINK, pv, [(TP, S[i], cs, i) for i in range(3, 12)] if cs else [])
    w.zone(40.70, par, "panel", CREAM, pv, ([(TC, S[12], cs, 12), (TC, S[13], cs, 13), (TA, S[14], cs, 14)] if cs else []))
    if t in ("fw1", "fw2") and not ret:
        for i in range(4):
            diamond(w, 1.05 + (L - 2.1) * i / 3, 50.85)


def tower_front(w, ret, cs, pv, par):
    """The six-column centre of the west front. Outer pairs of windows sit on cream, the middle pair under the clock on pink."""
    k, L = w.k, w.L
    if ret:
        w.zone(GROUND, 10.40, "panel", STONE, pv)
        w.zone(10.40, COURSE, "panel", PINK, pv)
        w.zone(COURSE, par, "panel", CREAM, pv)
        return
    c = sorted(cs)
    a0, a1, b0, b1 = c[0] - 1.16, (c[1] + c[2]) / 2, (c[3] + c[4]) / 2, c[5] + 1.16
    outer, mid = [c[0], c[1], c[4], c[5]], [c[2], c[3]]
    # floors 1 and 2 belong to the pavilion; behind its terrace the column windows go on, with one more on the axis (photo)
    w.zone(GROUND, 6.30, "panel", STONE, pv)
    w.zone(6.30, 10.40, "panel", PINK, pv, [(L2, S[1], c[:3] + [(c[2] + c[3]) / 2] + c[3:], 1)])
    rows = [(TF, S[i], outer, i) for i in range(2, 13)] + [(TP, S[i], mid, i) for i in range(2, 13)]
    if k.lod:                                                            # strips, so each part keeps its own tile
        for x0, x1, col, W, cc in ((0, a0, PINK, TF, []), (a0, a1, CREAM, TF, c[:2]), (a1, b0, PINK, TP, mid), (b0, b1, CREAM, TF, c[4:]), (b1, L, PINK, TF, [])):
            w.zone(10.40, COURSE, "panel", col, pv, [(W, S[i], cc, i) for i in range(2, 13)], x0, x1)
    else:
        w.zone(10.40, COURSE, "panel", PINK, pv, rows, fields=[(a0, a1, 10.40, COURSE, CREAM), (b0, b1, 10.40, COURSE, CREAM)])
    # floors 14 and 15, with the clock wall standing 0.4 m proud
    s0, s1 = w.s(CLOCK_V[1]), w.s(CLOCK_V[0])
    for x0, x1, cc in ((0.0, s0, c[:2]), (s1, L, c[4:])):
        w.zone(COURSE, par, "panel", CREAM, pv, [(TC, S[13], cc, 13), (TA, S[14], cc, 14)], x0, x1)
        for f in (.30, .74):
            diamond(w, x0 + (x1 - x0) * f, 50.85)
    o = 0.40
    w.zone(COURSE, 49.95, "panel", CREAM, pv, [(TC, S[13], mid, 13), (TC, S[14], mid, 14)], s0, s1, out=o)
    for s in (s0, s1):
        p = [w.P(s, COURSE, 0), w.P(s, COURSE, o), w.P(s, 51.6, o), w.P(s, 51.6, 0)]
        p = p if s == s0 else p[::-1]
        k.face("panel", p, k.tuv("panel", p), CREAM)


def diagonal(w, pv, par):
    """Corner between two flanks: two full-height glazed strips under three storeys of paired windows."""
    k, L = w.k, w.L
    cs = [L * .27, L * .73]
    w.zone(10.15, 13.20, "panel", PINK, pv, [(TD, S[2], cs, 2)])
    strips = [(c - 0.86, c + 0.86) for c in cs]
    glazed_wall(w, 13.20, 40.70, PINK, pv, strips, 13.62, 40.35)
    w.zone(40.70, par, "panel", CREAM, pv, [(TD, S[12], cs, 12), (TD, S[13], cs, 13), (TDA, S[14], cs, 14)])


def glazed_wall(w, z0, z1, col, uv, strips, a, b, cols=2, rows=4, spandrel=(0,)):
    """Wall with tall glazed strips (s0, s1) from height a to b."""
    k = w.k
    if k.lod:
        x = 0.0
        for s0, s1 in strips + [(w.L, w.L)]:
            w.zone(z0, z1, "panel", col, uv, (), x, s0)
            if s1 > s0:
                w.zone(z0, a, "panel", col, uv, (), s0, s1)
                w.zone(b, z1, "panel", col, uv, (), s0, s1)
                w.lattice(a, b, cols, rows, C["green"], depth=0.0, s0=s0, s1=s1, spandrel=spandrel, key="%.1f" % s0)
            x = s1
        return
    t, k.tag = k.tag, "wall"
    w.grid(z0, z1, "panel", col, uv, [(s0, s1, a, b) for s0, s1 in strips])
    k.tag = t
    for s0, s1 in strips:
        reveal(w, s0, s1, a, b, 0.16, col)
        w.lattice(a, b, cols, rows, C["green"], depth=0.13, bar=0.06, s0=s0, s1=s1, spandrel=spandrel, key="%.1f" % s0)


def reveal(w, s0, s1, a, b, d, col):
    """Jambs, sill and head of a plain opening."""
    k, V = w.k, w.P
    for p in ([V(s0, a, -d), V(s0, b, -d), V(s0, b, 0), V(s0, a, 0)], [V(s1, a, 0), V(s1, b, 0), V(s1, b, -d), V(s1, a, -d)],
              [V(s0, a, 0), V(s1, a, 0), V(s1, a, -d), V(s0, a, -d)], [V(s0, b, -d), V(s1, b, -d), V(s1, b, 0), V(s0, b, 0)]):
        k.face("panel", p, k.tuv("panel", p), mul(col, 0.94))


def slot(w, t, ret):
    """Glazed slot between two parts of the tower, floor to parapet, crossed by cream bands."""
    k, L = w.k, w.L
    pv = w.panel_uv(3.05, 0, 3.05, S[3] - 0.58)
    low = t in COURT
    z = 6.72 if low else 10.15
    if ret:                                                              # only the returns that lead out to a slot, none in practice
        w.zone(GROUND, PAR - 0.12, "panel", PINK, pv)
        return
    w.zone(LOW if t in SUNK else GROUND, z, "brick", BRICK, w.brick_uv())
    n = max(2, int(round(L / 0.55)))
    secs = [(z + 0.35, 13.12), (13.55, 43.35), (44.10, 49.50)]
    w.quad("paint", 0, L, z, secs[0][0], 0.0, None, CREAM)
    for (a, b), top in zip(secs, (13.55, 44.10, PAR - 0.12)):
        w.lattice(a, b, n, 4, C["green"], depth=0.0 if k.lod else 0.10, bar=0.055, spandrel=(0,), key="%.0f" % a, major=(n // 2,))
        if top < 45:
            w.quad("paint", 0, L, b, top, 0.0, None, CREAM)
        else:
            w.zone(b, top, "panel", CREAM, pv)


def wing(w, t, ret, cs):
    """Nine storeys: tall brick base with double-height strips, five pink storeys, two cream ones under the eaves."""
    k, L = w.k, w.L
    top = 32.14 if t != "xe2" else P["wing_ends"]["flat_se"][5] - 0.12
    if t[:2] in ("re", "rw") and not ret and L > 1.4:
        w.zone(GROUND, 2.90, "brick", BRICK, w.brick_uv())
        n = max(3, int(round(L / 0.55)))
        for a, b, c in ((2.90, 9.98, 10.45), (10.45, 25.22, 25.70), (25.70, 31.70, 32.14)):
            w.lattice(a, b, n, 4, C["green"], depth=0.0 if k.lod else 0.10, bar=0.055, spandrel=(0,), key="%.0f" % a)
            w.quad("paint", 0, L, b, c, 0.0, None, CREAM)
        return
    brick_base(w, t, ret, cs, 10.15, False)
    pv = w.panel_uv(abs(cs[1] - cs[0]) if len(cs) > 1 else 3.1, (cs[0] + cs[1]) / 2 if len(cs) > 1 else 0.0, 3.05, SW[2] - 0.55)
    w.zone(10.15, 25.35, "panel", PINK, pv, [(WP, SW[i], cs, i) for i in range(2, 7)] if cs else [])
    w.zone(25.35, top, "panel", CREAM, pv, [(WP, SW[i], cs, i) for i in (7, 8)] if cs else [])


def junction(w, t, ret, cs):
    """Nine-storey flat-roofed piece between tower and wing."""
    k, L = w.k, w.L
    fk = t in ("fk1", "fk2", "fk3", "fk4")
    par = (32.80 if fk else P["junction"]["parapet"]) - 0.12
    pv = w.panel_uv(3.0, L / 2 - 1.5 if not cs else (cs[0] + 1.5), 3.05, SW[2] - 0.55)
    z = 10.15 if fk else 6.72
    brick_base(w, t, ret, cs, z, not fk)
    if t in ("fk2", "fk3") and not ret:
        glazed_wall(w, z, 32.0, PINK, pv, [(L / 2 - 0.86, L / 2 + 0.86)], 10.85, 31.5)
        w.zone(32.0, par, "panel", CREAM, pv)
        return
    kinds = [(TD if c in (13.53, 13.85) else WP, w.s(c)) for c in P["win"].get(t, [])] if not ret else []
    first = 2 if fk else 1
    lo = [(W, SW[i], [c], i) for i in range(first, 7) for W, c in kinds]
    hi = [(W, SW[i], [c], i) for i in (7, 8) for W, c in kinds]
    w.zone(z, 25.35, "panel", PINK, pv, lo)
    w.zone(25.35, par, "panel", CREAM, pv, hi)


def end(w, t, ret, cs):
    """Seven-storey end block: cream above one brick storey."""
    brick_base(w, t, ret, cs, 6.72, True)
    pv = w.panel_uv(abs(cs[1] - cs[0]) if len(cs) > 1 else 3.3, (cs[0] + cs[1]) / 2 if len(cs) > 1 else 0.0, 3.05, SE[2] - 0.55)
    W = TD if t == "xs2" else WP
    w.zone(6.72, P["end"]["parapet"] - 0.12, "panel", CREAM, pv, [(W, SE[i], cs, i) for i in range(1, 7)] if cs else [])


def diamond(w, s, z, r=0.21):
    k = w.k
    if k.lod:
        return
    t, k.tag = k.tag, "ornament"
    k.face("paint", [w.P(s, z - r, 0.025), w.P(s + r, z, 0.025), w.P(s, z + r, 0.025), w.P(s - r, z, 0.025)], None, mul(PINK, 0.92))
    k.tag = t


# ---------------------------------------------------------------------------------------------------- string courses
def tower_top_outline(segs):
    """Closed outline of the tower above the nine-storey roofs, counter-clockwise from the court end of the south arm."""
    i = next(j for j, s in enumerate(segs) if b_(s[2]) == "cs2")
    segs = segs[i:] + segs[:i]
    j = next(n for n, s in enumerate(segs) if b_(s[2]) == "cn2j")
    m = next(n for n, s in enumerate(segs) if b_(s[2]) == "fn1")
    e = next(n for n, s in enumerate(segs) if b_(s[2]) == "fk3")
    U = P["upper"]
    M = [(u, 2 * P["mirror_v"] - v) for u, v in reversed(U)]
    M[0], M[-1] = segs[e][0], segs[0][0]
    north = [(a, b, "un") for a, b in zip(U, U[1:])]
    south = [(a, b, "us") for a, b in zip(M, M[1:])]
    return segs[:j] + north + segs[m:e] + south


def courses(k, segs, upper):
    k.tag = "bands"
    t = lambda s: b_(s)
    out_low = lambda s: t(s) in TOWER and t(s) not in COURT
    # stone band over the brick
    bands(k, runs(segs, lambda s: (out_low(s) and t(s) != "tw") or t(s)[:2] in ("be", "bw", "re", "rw", "fk", "nw") and t(s) != "nw1" or t(s) == "xe2"), mould(10.08, 10.40, 0.15), T)
    bands(k, runs(segs, lambda s: t(s) in COURT or t(s) in ENDS or t(s) in JUNC and t(s)[:2] != "fk"), mould(6.60, 6.92, 0.15), T)
    # wings: base course and the course through the tall strips
    solid = lambda s: t(s)[:2] in ("be", "bw") or t(s) in ("fk1", "fk4", "nw2", "xe2")
    bands(k, runs(segs, solid), flat_band(2.62, 2.92, 0.08), T, small=True)
    for p, q, tag in segs:
        if solid(tag) and not k.lod:
            w = Wall(k, p, q, "mid")
            cs = [] if tag.endswith("'") else [w.s(c) for c in P["win"].get(t(tag), [])] if t(tag)[:2] in ("be", "bw") else []
            w.course(6.02, 6.24, 0.05, [(c - 0.77, c + 0.77) for c in cs])
    out = lambda s: out_low(s) and t(s) not in ("tw", "gw1", "gw2")
    bands(k, runs(segs, out), flat_band(6.86, 7.02, 0.05), T, small=True)
    bands(k, runs(segs, lambda s: t(s) in ENDS or t(s) in JUNC and t(s)[:2] != "fk"), flat_band(2.80, 2.96, 0.05), T, small=True)
    bands(k, runs(segs, lambda s: t(s) in TOWER and t(s) not in SLOTS), mould(13.14, 13.42, 0.13), T, small=True)
    bands(k, runs(segs, lambda s: t(s)[:2] in ("be", "bw", "re", "rw", "fk", "cn", "cs", "jn", "js", "nw", "xe") and t(s) not in TOWER and t(s) not in ENDS), mould(25.28, 25.62, 0.16), T)
    bands(k, runs(segs, lambda s: t(s) in ENDS), mould(22.34, 22.58, 0.12), T, small=True)
    bands(k, runs(segs, lambda s: t(s) in ENDS), mould(25.36, 25.72, 0.24), T)
    # tower: thin course under floor 13, the deep one under 14, the cornice over 15
    cut = lambda s: t(s) not in SLOTS
    bands(k, runs(upper, lambda s: cut(s) and t(s) != "tw"), mould(40.60, 40.86, 0.13), T, small=True)
    deep = [(0, COURSE - 0.42), (0.10, COURSE - 0.36), (0.30, COURSE - 0.10), (0.34, COURSE - 0.08), (0.34, COURSE + 0.10), (0.0, COURSE + 0.14)]
    corn = [(0, CORNICE - 0.42), (0.10, CORNICE - 0.36), (0.32, CORNICE - 0.08), (0.36, CORNICE - 0.06), (0.36, CORNICE + 0.12), (0.0, CORNICE + 0.16)]
    main, clock = clock_paths(upper, cut)
    bands(k, main["deep"], deep, T)
    bands(k, main["corn"], corn, T)
    bands(k, [(clock, False)], deep, T)
    # wings: deep cove under the eaves
    eave = lambda s: t(s)[:2] in ("be", "bw", "re", "rw") or t(s) == "nw2"
    bands(k, runs(segs, eave), [(0, 31.35), (0.06, 31.35), (0.06, 31.52), (0.16, 31.60), (0.46, 32.02), (0.52, 32.14), (0, 32.14)], T, "paint", small=True)
    bands(k, runs(segs, lambda s: t(s) in JUNC or t(s) == "xe2"), mould(31.45, 31.80, 0.22), T)


def clock_paths(upper, cut):
    """The deep course steps out round the clock wall; the cornice stops against it."""
    f = 1 if upper else 0
    paths = {"deep": [], "corn": []}
    for pts, closed in runs(upper, cut):
        i = next((n for n in range(len(pts) - 1) if abs(pts[n][0] + 31.11) < 1e-6 and abs(pts[n + 1][0] + 31.11) < 1e-6), None)
        if i is None:
            paths["deep"].append((pts, closed))
            paths["corn"].append((pts, closed))
            continue
        u = pts[i][0]
        a, b = pts[:i + 1] + [(u, CLOCK_V[1])], [(u, CLOCK_V[0])] + pts[i + 1:]
        for n in ("deep", "corn"):
            paths[n] += [(a, False), (b, False)]
    u = -31.11 - 0.40 * f
    return paths, [(-31.11, CLOCK_V[1]), (u, CLOCK_V[1]), (u, CLOCK_V[0]), (-31.11, CLOCK_V[0])]


def parapet(k, path, deck, top, col=None, thick=0.30, over=0.07, closed=False):
    """Coping and inner face for an open or closed run of outline points."""
    k.band(path, [(over, top - 0.14), (over, top), (-thick, top), (-thick, deck)] if not k.lod else [(0, top - 0.12), (0, top), (-thick, top), (-thick, deck)], col or T, closed=closed)
    if not k.lod:
        k.band(path, [(0.0, top - 0.14), (over, top - 0.14)], mul(col or T, 0.8), closed=closed, caps=False)


# ---------------------------------------------------------------------------------------------------- tower roof
def tower_roof(k, upper):
    k.tag = "roof"
    deck = P["tower"]["roof"]
    k.poly([s[0] for s in upper], deck, C["deck"])
    n = len(upper)
    hi = lambda s: b_(s[2]) in TALL
    # runs of equal parapet height, broken at the clock wall
    i0 = next(i for i in range(n) if hi(upper[i]) != hi(upper[i - 1]))
    order = upper[i0:] + upper[:i0]
    path, state = [order[0][0]], hi(order[0])

    def flush(path, state):
        i = next((q for q in range(len(path) - 1) if abs(path[q][0] + 31.11) < 1e-6 and abs(path[q + 1][0] + 31.11) < 1e-6), None)
        ps = [path] if i is None else [path[:i + 1] + [(-31.11, CLOCK_V[1])], [(-31.11, CLOCK_V[0])] + path[i + 1:]]
        for q in ps:
            parapet(k, q, deck, HI if state else PAR)
    for s in order:
        if hi(s) != state:
            flush(path, state)
            path, state = [s[0]], hi(s)
        path.append(s[1])
    flush(path, state)
    # lift cores and the plant rooms beside them
    M = lambda v: 2 * P["mirror_v"] - v
    for n, q in P["cores"].items():
        if n not in ("n", "s"):
            continue
        north = n == "n"
        f = (lambda v: v) if north else M
        ring = lambda pts: [(u, f(v)) for u, v in (pts if north else pts[::-1])]
        g = 0.04                                                         # they stand just inside the tower wall, never in its plane
        core = ring([(-1.75 + g, 14.95 + g), (8.45 - g, 14.95 + g), (8.45 - g, 22.30 - g), (-1.75 + g, 22.30 - g)])
        room = ring([(-2.25 + g, 22.20), (6.30 - g, 22.20), (6.30 - g, 24.45 - g), (2.25 - g, 24.45 - g), (2.25 - g, 28.58), (0.68, 30.31 - g), (-2.25 + g, 30.31 - g)])
        for pts, z1, joint in ((core, P["cores"]["parapet"], 53.0), (room, P["cores"]["shoulder"], 51.6)):
            for a, b in zip(pts, pts[1:] + pts[:1]):
                w = Wall(k, a, b, "core%s%.0f%.0f" % (n, a[0], a[1]))
                w.zone(deck - 0.05, z1 - 0.12, "panel", CREAM, w.panel_uv(3.4, 0, 3.0, joint))
            k.flat_roof(pts, z1 - 0.45, z1, T, thick=0.25, deck_col=C["deck"])
        if not k.lod:
            k.band(core, mould(55.25, 55.55, 0.12), T, closed=True)
    if k.lod:
        return
    for i, (u, v, a, b, h) in enumerate(((-24.6, 19.6, 1.8, 1.2, 1.1), (-20.5, 20.8, 1.2, 1.2, 0.9), (-10.5, 25.4, 2.4, 1.3, 1.2), (-6.0, 20.2, 1.4, 1.0, 1.0), (-24.4, -17.6, 1.8, 1.2, 1.1), (-10.5, -21.6, 2.4, 1.3, 1.2),
                                         (-17.6, -24.3, 1.2, 1.2, 0.9), (-6.0, -16.4, 1.4, 1.0, 1.0))):
        parts.hvac(k, u, v, deck, a, b, h, i)
    for pts in ([(-19.0, 18.8), (-19.0, 24.6), (-6.0, 24.6)], [(-19.0, -15.0), (-19.0, -20.8), (-6.0, -20.8)]):
        parts.duct(k, pts, 0.55, 0.45, deck + 0.25, deck=deck)
    dish(k, -26.0, -17.4, deck)


def dish(k, u, v, z):
    """Satellite dish seen over the south flank in photos."""
    t, k.tag = k.tag, "roof plant"
    k.tube((u, v, z), (u, v, z + 3.62), 0.07, C["metal"], 6)
    for a, b in ((0.9, 0.5), (-0.9, 0.5), (0.0, -1.0)):                    # braced mast (photo: the dish clears the parapet)
        k.tube((u + a, v + b, z), (u, v, z + 2.2), 0.03, C["metal"], 4)
    d = (0.55, -0.45, 0.70)
    n = 14
    c = (u, v, z + 3.6)
    import numpy as np
    d = np.array(d) / np.linalg.norm(d)
    x = np.cross(d, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(x, d)
    R = [tuple(np.array(c) + d * 0.42 + 1.15 * (math.cos(2 * math.pi * i / n) * x + math.sin(2 * math.pi * i / n) * y)) for i in range(n)]
    for i in range(n):
        a, b = R[i], R[(i + 1) % n]
        k.face("paint", [c, a, b], None, C["white"])
        c2, a2, b2 = (tuple(np.array(x) - d * 0.03) for x in (c, a, b))
        k.face("paint", [c2, b2, a2], None, mul(C["white"], 0.8))
    k.tube(c, tuple(np.array(c) + d * 0.95), 0.03, C["metal"], 4)
    k.tag = t


def crown(k):
    """Hipped roof, barrel hood with the clock, stone box and spire."""
    q = P["clock"]
    deck, y = P["tower"]["roof"], q["eave_y"]
    k.tag = "crown"
    R = roofs.Rect(q["u0"], q["u1"], q["v0"], q["v1"], y, dict(w=q["slope_u"], e=q["slope_u"], s=q["slope_v"], n=q["slope_v"]))
    vc, r = q["v"], q["hood_r"]
    zc = q["hood_top"] - r
    H = roofs.Hips([R])
    H.build(k)
    ring = roofs.rect_poly(q["u0"], q["u1"], q["v0"], q["v1"])
    roofs.eaves(k, ring, y, None, drop=0.30, out=0.12, gutter=T, soffit=C["cream"])
    o = 0.99
    body = roofs.rect_poly(q["u0"] + o, q["u1"] - o, q["v0"] + o, q["v1"] - o)
    for a, b in zip(body, body[1:] + body[:1]):
        w = Wall(k, a, b, "attic%.0f%.0f" % a)
        w.zone(deck - 0.05, y - 0.28, "panel", CREAM, w.panel_uv(3.0, 0, 3.0, 51.6))
    k.tag = "clock"
    # the hood: a thick cream arch, its red back running into the hip
    n = 10 if k.lod else 24
    uf, back, out_front = -31.51, -26.2, q["u_front"]
    A = [math.pi * i / n for i in range(n + 1)]
    ri = r - 0.42
    pt = lambda u, rad, a: (u, vc + rad * math.cos(a), zc + rad * math.sin(a))            # a = 0 is the north foot
    for a, b in zip(A, A[1:]):
        for u0, u1, rad, mat, col in ((out_front, uf - 0.0, r, "paint", T), (uf - 0.0, back, r, "seam", (1.0, 1.0, 1.0))):
            f = [pt(u0, rad, b), pt(u0, rad, a), pt(u1, rad, a), pt(u1, rad, b)]
            m = (a + b) / 2
            nr = [(0.0, math.cos(x), math.sin(x)) for x in (b, a, a, b)]
            k.face(mat, f[::-1], [(x * r / 1.8, z / 1.8) for x, z in ((a, u1), (a, u0), (b, u0), (b, u1))][::1] if mat == "seam" else None, col, nr[::-1])
        k.face("paint", [pt(out_front, ri, b), pt(out_front, r, b), pt(out_front, r, a), pt(out_front, ri, a)], None, T)
        nr = [(0.0, -math.cos(x), -math.sin(x)) for x in (a, b, b, a)]
        k.face("paint", [pt(out_front, ri, a), pt(uf, ri, a), pt(uf, ri, b), pt(out_front, ri, b)], None, mul(T, 0.92), nr)
    if not k.lod:                                                        # inner moulding of the arch
        for a, b in zip(A, A[1:]):
            k.face("paint", [pt(out_front + 0.35, ri - 0.16, b), pt(out_front + 0.35, ri, b), pt(out_front + 0.35, ri, a), pt(out_front + 0.35, ri - 0.16, a)], None, T)
            k.face("paint", [pt(out_front + 0.35, ri - 0.16, a), pt(uf, ri - 0.16, a), pt(uf, ri - 0.16, b), pt(out_front + 0.35, ri - 0.16, b)], None, mul(T, 0.9))
    # clock wall inside the arch, from the cornice line up, and the feet of the hood
    lun = [(uf, vc - ri, 49.95), (uf, vc - ri, zc)] + [pt(uf, ri, a) for a in A[::-1]][1:-1] + [(uf, vc + ri, zc), (uf, vc + ri, 49.95)]
    lun = lun[::-1]
    k.face("panel", lun, k.tuv("panel", lun), CREAM)
    for s in (-1, 1):
        v0, v1 = sorted((vc + s * ri, vc + s * r))
        k.box(out_front, -30.6, v0, v1, zc - 0.42, zc, T, skip="t")
        v0, v1 = sorted((vc + s * (ri - 0.05), vc + s * (r - 0.02)))
        k.box(uf, back, v0, v1, deck, zc, CREAM, "panel", skip="tb")
    clock(k, uf, vc, zc)
    # the same barrel ends in a plain gable on the court side
    ue, bk = q["u_back"], -17.6
    for a, b in zip(A, A[1:]):
        f = [pt(bk, r, b), pt(bk, r, a), pt(ue, r, a), pt(ue, r, b)]
        k.face("seam", f[::-1], [(x * r / 1.8, z / 1.8) for x, z in ((b, ue), (a, ue), (a, bk), (b, bk))], (1.0, 1.0, 1.0), [(0.0, math.cos(x), math.sin(x)) for x in (b, a, a, b)][::-1])
        k.face("paint", [pt(ue, r, b), pt(ue, ri, b), pt(ue, ri, a), pt(ue, r, a)], None, T)
    g = [(ue - 0.12, vc - ri, deck), (ue - 0.12, vc + ri, deck), (ue - 0.12, vc + ri, zc)] + [pt(ue - 0.12, ri, a) for a in A][1:-1] + [(ue - 0.12, vc - ri, zc)]
    k.face("panel", g, k.tuv("panel", g), CREAM)
    for s in (-1, 1):
        v0, v1 = sorted((vc + s * (ri - 0.05), vc + s * r))
        k.box(bk, ue, v0, v1, deck, zc, CREAM, "panel", skip="tbw")
    if not k.lod:
        w = Wall(k, (ue - 0.12, vc - 1.0), (ue - 0.12, vc + 1.0), "vent")
        parts.louvre(w, 0.35, 1.65, zc + 0.2, zc + 1.7, 7, 0.06, T)
    # box and spire
    k.tag = "crown"
    x = q["box"]
    bx = roofs.rect_poly(x["u0"], x["u1"], x["v0"], x["v1"])
    for a, b in zip(bx, bx[1:] + bx[:1]):
        w = Wall(k, a, b, "box%.0f%.0f" % a)
        w.zone(56.6, x["cornice"] + 0.02, "panel", T, w.panel_uv(2.1, 0, 2.4, 58.2))
    k.band(bx, mould(57.80, 58.02, 0.07), T, closed=True, small=True)
    c = x["cornice"]
    k.band(bx, [(0, c - 0.60), (0.10, c - 0.58), (0.14, c - 0.42), (0.58, c - 0.06), (0.66, c - 0.04), (0.66, c + 0.06), (0.0, c + 0.24)], T, "paint", closed=True, closed_face=True)
    for a, b in zip(bx, bx[1:] + bx[:1]):
        w = Wall(k, a, b, "cap%.0f%.0f" % a)
        w.zone(c + 0.20, x["y1"], "panel", T, w.panel_uv(2.1, 0, 2.4, 58.2))
    k.band(bx, [(0, x["y1"] - 0.16), (0.07, x["y1"] - 0.16), (0.07, x["y1"]), (0.0, x["y1"])], T, "paint", closed=True, small=True)
    k.poly(bx, x["y1"], T)
    sp = q["spire"]
    k.tube((sp["u"], sp["v"], x["y1"] - 0.02), (sp["u"], sp["v"], sp["tip"]), 0.30, C["white"], 5 if k.lod else 10, r2=0.0)
    for v in sp["needles"]:
        k.tube((sp["u"], v, x["y1"] - 0.02), (sp["u"], v, sp["needle_y"]), 0.11, C["white"], 3 if k.lod else 6, r2=0.0)


def clock(k, u, vc, zc):
    """White dial, dark rings, four ticks and two hands. Hands stand at ten past ten."""
    w = Wall(k, (u, vc + 2.0), (u, vc - 2.0), "clock")
    c, dark = 2.0, C["black"]
    n = 14 if k.lod else 36
    P2 = lambda r, a, o: w.P(c + r * math.sin(a), zc + r * math.cos(a), o)
    A = [2 * math.pi * i / n for i in range(n + 1)]
    k.face("paint", [P2(1.62, a, 0.06) for a in A[:-1]][::-1], None, (0.80, 0.83, 0.82))

    def ring(r0, r1, o, col):
        for a, b in zip(A, A[1:]):
            k.face("paint", [P2(r0, a, o), P2(r1, a, o), P2(r1, b, o), P2(r0, b, o)][::-1], None, col)
            if not k.lod:
                k.face("paint", [P2(r1, a, 0.0), P2(r1, b, 0.0), P2(r1, b, o), P2(r1, a, o)][::-1], None, mul(col, 0.8))
                k.face("paint", [P2(r0, a, 0.05), P2(r0, a, o), P2(r0, b, o), P2(r0, b, 0.05)][::-1], None, mul(col, 0.8))
    ring(1.54, 1.67, 0.12, dark)
    if k.lod:
        return
    ring(1.17, 1.22, 0.09, dark)

    def hand(a, r0, r1, h0, h1, o):
        d, m = (math.sin(a), math.cos(a)), (math.cos(a), -math.sin(a))
        q = [(r0, -h0), (r1, -h1), (r1, h1), (r0, h0)]
        k.face("paint", [w.P(c + d[0] * r + m[0] * h, zc + d[1] * r + m[1] * h, o) for r, h in q][::-1], None, dark)
    for i in range(4):
        hand(math.pi / 2 * i, 1.10, 1.56, 0.035, 0.035, 0.12)
    hand(math.radians(60), -0.25, 1.28, 0.060, 0.025, 0.17)
    hand(math.radians(305), -0.20, 0.86, 0.085, 0.035, 0.14)
    k.face("paint", [P2(0.13, a, 0.20) for a in A[:-1:3]][::-1], None, dark)


# ---------------------------------------------------------------------------------------------------- wing roofs
def wing_roofs(k, segs):
    q, e = P["wing_roof"], P["wing_ends"]
    y, sl = q["eave_y"], q["slope"]
    n = lambda **kw: dict(dict.fromkeys("wesn", sl), **kw)
    W, E, RW, RE = q["u_bay_w"], q["u_bay_e"], q["u_rec_w"], q["u_rec_e"]
    bay = {t[:3]: (min(p[1], r[1]) + max(p[1], r[1])) / 2 for p, r, t in segs if t[:2] in ("be", "bw") and not t.endswith("'")}
    h = 5.40
    for sg in (-1, 1):
        cut_u, cut_v = e["cut_u"], e["cut_v"][0 if sg < 0 else 1]
        inner = 21.28 if sg > 0 else 2 * P["mirror_v"] - 21.28          # eave line of the hip that faces the junction
        out = e["n_hip"] if sg > 0 else e["s_hip"]
        rects = [roofs.Rect(RW, RE, min(inner, out), max(inner, out), y, sl)]
        for t, v in bay.items():
            if v * sg > 0 and t[1] == "e":
                west = [x for a, x in bay.items() if a[1] == "w" and abs(x - v) < 1.5]
                rects.append(roofs.Rect(W if west else cut_u - 0.4, E, v - h, v + h, y, sl if west else n(w=None)))
        if sg > 0:
            rects.append(roofs.Rect(e["n_wide"][0], RE, e["n_wide"][1], out, y, sl))
        # what the flat junction roof replaces
        lim = 22.40 * sg if sg > 0 else 2 * P["mirror_v"] - 22.40
        a, b = sorted((lim, lim - 30 * sg))
        c, d = sorted((lim, cut_v))
        cuts = [roofs.rect_poly(-5, 25, a, b), roofs.rect_poly(-5, cut_u, c, d)]
        H = roofs.Hips(rects, cuts)
        H.build(k)
        eave_lines(k, sg, bay, y, lim, cut_v, out)
        body = rects[0]
        mids = [46.65, 58.40] if sg > 0 else [2 * P["mirror_v"] - 46.65, 2 * P["mirror_v"] - 58.40]
        for v in mids:
            for sd in ("w", "e"):
                roofs.gablet(k, sd, v, 1.85, H, half=2.35, rise=1.45, slope=sl, rect=body)
        v5 = 34.90 if sg > 0 else 2 * P["mirror_v"] - 34.90
        roofs.gablet(k, "e", v5, 1.85, H, half=2.35, rise=1.45, slope=sl, rect=body)
        cut_walls(k, H, sg, lim, cut_u, cut_v)
        # stair head at the end of the wing
        x = e["boxes"][0 if sg < 0 else 1]
        k.block(x[0], x[1], x[2], x[3], 32.5, e["box_top"] - 0.5, e["box_top"], CREAM, uvm=(3.9, 3.0), deck_col=C["deck"])
        if not k.lod:
            k.band(roofs.rect_poly(*x), mould(35.0, 35.25, 0.10), T, closed=True)
            for u, v in ((7.2, 41.0), (13.6, 53.0), (8.0, 66.0), (13.0, 29.6)):
                v = v if sg > 0 else 2 * P["mirror_v"] - v
                z = H.height(u, v)
                k.tube((u, v, z - 0.1), (u, v, z + 0.45), 0.07, C["metal"], 6, cap=True)


def eave_lines(k, sg, bay, y, lim, cut_v, out):
    """Gutter and soffit follow the bays: a stepped outline round each wing."""
    q, e = P["wing_roof"], P["wing_ends"]
    W, E, RW, RE, h = q["u_bay_w"], q["u_bay_e"], q["u_rec_w"], q["u_rec_e"], 5.40
    east = sorted(v for t, v in bay.items() if t[1] == "e" and v * sg > 0)
    west = sorted((v for t, v in bay.items() if t[1] == "w" and v * sg > 0), reverse=True)
    lo, hi = sorted((lim, out))
    pts = []
    u_end = e["n_wide"][0] if sg > 0 else RW
    if sg > 0:
        pts += [(e["cut_u"], lo)]
    else:
        pts += [(RW, lo)]
    pts += [(RE, lo)]
    for v in east:
        pts += [(RE, max(v - h, lo)), (E, max(v - h, lo)), (E, min(v + h, hi)), (RE, min(v + h, hi))]
    pts += [(RE, hi)]
    if sg > 0:
        pts += [(u_end, hi), (u_end, west[0] + h)]
    else:
        pts += [(e["cut_u"], hi), (e["cut_u"], cut_v), (RW, cut_v)]
    for v in west:
        pts += [(u_end if (sg > 0 and v == west[0]) else RW, v + h), (W, v + h), (W, v - h), (RW, v - h)]
    if sg > 0:
        pts += [(RW, cut_v), (e["cut_u"], cut_v)]
    ring = []
    for p in pts:
        if not ring or math.dist(p, ring[-1]) > 1e-3:
            ring.append(p)
    if math.dist(ring[0], ring[-1]) < 1e-3:
        ring.pop()
    k.tag = "roof"
    k.poly(ring, y - 0.24, C["soffit"], up=False)
    g = C["gutter"]
    edge = [(a, b) for a, b in zip(ring, ring[1:] + ring[:1])]
    skip = lambda a, b: (abs(a[0] - e["cut_u"]) < 1e-6 and abs(b[0] - e["cut_u"]) < 1e-6) or (abs(a[1] - lim) < 1e-6 and abs(b[1] - lim) < 1e-6) or (abs(a[1] - cut_v) < 1e-6 and abs(b[1] - cut_v) < 1e-6)
    seg3 = [(a, b, "x" if skip(a, b) else "g") for a, b in edge]
    for path, closed in runs(seg3, lambda t: t == "g"):
        prof = [(0.0, y - 0.24), (0.0, y)] if k.lod else [(0.0, y - 0.24), (0.10, y - 0.19), (0.10, y + 0.01), (-0.04, y + 0.01)]
        k.band(path, prof, g, "paint", closed=closed)


def cut_walls(k, H, sg, lim, cut_u, cut_v):
    """Cream walls that close the roof where the flat junction roof cuts into it."""
    z0 = P["junction"]["roof"] - 0.10
    e = 1e-3

    def profile(line):
        out = []
        for u, v in line:
            z = H.height(u, v)
            out.append((u, v, z if z is not None else P["wing_roof"]["eave_y"]))
        return out
    lines = []
    n = 24
    vs = [lim + (cut_v - lim) * i / n for i in range(n + 1)]
    line = [(cut_u + e, v) for v in vs]
    lines.append(line if sg < 0 else line[::-1])                         # faces west
    us = [P["wing_roof"]["u_rec_w"] + (cut_u - P["wing_roof"]["u_rec_w"]) * i / 12 for i in range(13)]
    line = [(u, cut_v + e * sg) for u in us]
    lines.append(line if sg > 0 else line[::-1])
    us = [cut_u + (P["wing_roof"]["u_rec_e"] - cut_u) * i / 12 for i in range(13)]
    line = [(u, lim + e * sg) for u in us]
    lines.append(line if sg > 0 else line[::-1])
    k.tag = "roof"
    for line in lines:
        q = profile(line)
        keep = [q[0]] + [b for a, b, c in zip(q, q[1:], q[2:]) if abs((b[2] - a[2]) - (c[2] - b[2])) > 1e-4] + [q[-1]]
        for a, b in zip(keep, keep[1:]):
            f = [(a[0], a[1], z0), (b[0], b[1], z0), b, a]
            k.face("panel", f, k.tuv("panel", f), CREAM)


def end_roofs(k):
    """Flat roofs: seven-storey ends, the nine-storey junctions, and the upper walls that rise from them."""
    k.tag = "roof"
    R = {t: (u, v) for u, v, t in P["ring"] if t}
    E, J = P["end"], P["junction"]
    south = [(0.71, -81.00), (6.25, -81.00), (6.25, -81.49), (10.35, -81.49), (10.35, -81.00), (15.75, -81.00), (15.75, -78.85), (19.06, -78.85), (19.06, -69.80), (5.40, -69.80), (5.40, -67.10), (0.71, -67.10)]
    k.poly(south, E["roof"], C["deck"])
    parapet(k, [(5.40, -67.10), (0.71, -67.10)] + south[:9], E["roof"], E["parapet"])
    north = [(15.25, 72.50), (18.77, 72.50), (18.77, 79.99), (15.40, 79.99), (15.40, 82.09), (4.84, 82.09), (4.84, 73.40), (15.25, 73.40)]
    k.poly(north, E["roof"], C["deck"])
    parapet(k, north[:7], E["roof"], E["parapet"])
    for line in ([(5.40, -67.10), (5.40, -69.80), (19.06, -69.80)], [(15.25, 72.50), (15.25, 73.40), (4.84, 73.40)]):
        for a, b in zip(line, line[1:]):
            w = Wall(k, a, b, "over%.0f%.0f" % a)
            flat = b[0] == 19.06
            pv = w.panel_uv(3.3, 0.2, 3.05, SE[2] - 0.55)
            s1 = w.s(P["wing_ends"]["flat_se"][0]) if flat else w.L
            w.zone(E["roof"] - 0.05, 32.14, "panel", CREAM, pv, (), 0.0, s1)
            if flat:
                w.zone(E["roof"] - 0.05, P["wing_ends"]["flat_se"][5] - 0.12, "panel", CREAM, pv, (), s1, w.L)
            if w.L > 5 and not k.lod:
                w.boxs(w.L * .42, w.L * .42 + 1.0, E["roof"], E["roof"] + 2.15, 0.0, 0.05, mul(CREAM, 0.72), skip="kb")
                for s in (w.L * .2, w.L * .7):
                    parts.lamp(w, s, 29.4)
    u0, u1, v0, v1, z, top = P["wing_ends"]["flat_se"]
    k.poly([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z, C["deck"])
    parapet(k, [(u0, v0), (u1, v0), (u1, v1)], z, top)
    # junction roofs
    U = P["upper"]
    m = lambda v: 2 * P["mirror_v"] - v
    cu, cv = P["wing_ends"]["cut_u"], P["wing_ends"]["cut_v"]
    n1 = [(11.05, 14.90), (11.05, 14.05), (18.70, 14.05), (18.70, 15.00), (20.55, 15.00), (20.55, 22.85), (16.20, 22.85), (16.20, 22.40), (cu, 22.40), (cu, cv[1]), (4.45, cv[1]), (4.45, 34.60), (2.73, 34.60), (2.73, 32.30)] + U[::-1]
    s1 = [(2.96, -28.60), (2.96, -30.90), (4.45, -30.90), (4.45, cv[0]), (cu, cv[0]), (cu, m(22.40)), (16.20, m(22.40)), (16.20, -18.85), (20.67, -18.85), (20.67, -11.10), (18.75, -11.10), (18.75, -10.21), (11.05, -10.21), (11.05, -11.13)]
    s1 += [(u, m(v)) for u, v in U[:-1]] + [(0.70, -26.55)]
    s1[14] = (8.45, -11.13)
    for ring, hi, lo in ((n1, n1[:7], [(4.45, 34.60), (2.73, 34.60), (2.73, 32.30), (0.70, 30.31)]), (s1, s1[7:14], [(0.70, -26.55), (2.96, -28.60), (2.96, -30.90), (4.45, -30.90)])):
        k.poly(ring, J["roof"], C["deck"])
        parapet(k, hi, J["roof"], J["parapet"])
        parapet(k, lo, J["roof"], 32.80)
    if not k.lod:
        for i, (u, v) in enumerate(((13.5, 18.6), (16.8, 17.2), (6.6, 27.6), (13.5, -14.8), (16.8, -13.6), (6.6, -23.8))):
            parts.hvac(k, u, v, J["roof"], 1.5, 1.1, 0.9, i + 20)
        for i, (u, v) in enumerate(((8.0, 77.5), (12.6, 79.0), (4.0, -74.5), (13.0, -76.0))):
            parts.hvac(k, u, v, E["roof"], 1.6, 1.1, 0.9, i + 30)
        parts.duct(k, [(5.0, -74.0), (12.0, -74.0), (12.0, -71.0)], 0.6, 0.5, E["roof"] + 0.3, deck=E["roof"])


# ---------------------------------------------------------------------------------------------------- pavilion on the court
def stone(k, u0, u1, v0, v1, z0, z1, skip="", col=None, course=1.15, uvw=5.0):
    """Block of jointed cream stone; joints run level round all four sides."""
    c = col or STONE
    ring = [((u0, v0), (u1, v0), "s"), ((u1, v0), (u1, v1), "e"), ((u1, v1), (u0, v1), "n"), ((u0, v1), (u0, v0), "w")]
    for a, b, s in ring:
        if s not in skip:
            w = Wall(k, a, b, "st%.1f%.1f%s" % (u0, v0, s))
            w.quad("panel", 0, w.L, z0, z1, 0.0, w.panel_uv(max(uvw, 2.2 * w.L), -0.4 * w.L, course, F0 + 0.55), c)
    for f, z, up in (("t", z1, True), ("b", z0, False)):
        if f not in skip:
            k.poly(roofs.rect_poly(u0, u1, v0, v1), z, c, "paint", up)


def stone_pier(k, u0, u1, v0, v1, z0, z1, joints):
    """Free-standing pier of stone courses with sunk joints on all four sides."""
    ring = roofs.rect_poly(u0, u1, v0, v1)
    h, d, z = 0.045, 0.035, z0
    if not k.lod:
        for j in joints:
            if z0 < j < z1:
                k.band(ring, [(0, z), (0, j - h / 2)], STONE, closed=True)
                k.band(ring, [(0, j - h / 2), (-d, j - h / 2), (-d, j + h / 2), (0, j + h / 2)], mul(STONE, 0.55), closed=True)
                z = j + h / 2
    k.band(ring, [(0, z), (0, z1)], STONE, closed=True)


def pavilion(k):
    """Resident Activity Center: a stone screen with an arched centre bay, an open terrace on floor 2 and the lobby behind."""
    q = P["pavilion"]
    k.tag = "pavilion"
    us, uc, ub, ut = q["side_u"], q["front_u"], q["back_u"], -31.11
    v0, v1 = q["v0"], q["v1"]
    b0, b1 = q["bay"]
    a0, a1 = q["arch"]
    f2 = q["floor2"]
    top = q["side_top"]
    # side bays: outer pier, opening, spandrel beam, lintel, parapet
    for x0, x1, pier in ((b1, v1, "n"), (v0, b0, "s")):
        p0, p1 = (x1 - 1.30, x1) if pier == "n" else (x0, x0 + 1.30)
        o0, o1 = (x0, p0) if pier == "n" else (p1, x1)
        head = q["head"]
        stone_pier(k, us, ub, p0, p1, GROUND, head, q["joints"])
        stone(k, us, ub, o0, o1, q["beam"], f2, skip="ns" if not k.lod else "nse")
        stone(k, us, ub, x0, x1, head, top - 0.14, skip="t", uvw=3.0)
        path = [(ub, x0), (us, x0), (us, x1), (ub, x1)] if pier == "s" else [(ub, x1), (us, x1), (us, x0), (ub, x0)]
        path = [(ub, v1), (us, v1), (us, b1)] if pier == "n" else [(us, b0), (us, v0), (ub, v0)]
        k.band(path, mould(10.02, 10.34, 0.12), T)
        k.band(path, [(0, top - 0.42), (0.10, top - 0.36), (0.16, top - 0.16), (0.16, top)], T)
        k.poly(roofs.rect_poly(us - 0.16, ub + 0.05, x0 - (0.16 if pier == "s" else 0), x1 + (0.16 if pier == "n" else 0)), top, T, "paint")
        k.band(path, mould(f2 - 0.42, f2 - 0.10, 0.10), T, small=True)
        k.band([(ub, v1), (us, v1), (us, p0)] if pier == "n" else [(us, p1), (us, v0), (ub, v0)], flat_band(GROUND, F0 + 0.55, 0.06), T, small=True)
        w = Wall(k, (us + 0.30, o1), (us + 0.30, o0), "rail" + pier)
        rail(w, f2)
        if not k.lod:
            lw = Wall(k, (us, x1), (us, x0), "lamp")
            parts.lantern(lw, lw.s((p0 + p1) / 2), 5.28, 0.88, 0.34)
    # centre bay
    for x0, x1 in ((b0, a0), (a1, b1)):
        stone_pier(k, uc, ub, x0, x1, GROUND, 12.30, q["joints"])
        cap = [(ub, x1), (uc, x1), (uc, x0), (ub, x0)]
        k.band(cap, flat_band(GROUND, F0 + 0.62, 0.07), T, small=True, caps=False)
        k.band(cap, mould(10.62, 10.90, 0.08), T, small=True, caps=False)
        lw = Wall(k, (uc, x1), (uc, x0), "lampc")
        parts.lantern(lw, lw.L / 2, 5.28, 0.88, 0.34)
    stone(k, uc + 0.12, ub, a0, a1, q["beam"], f2, skip="ns")
    k.band([(uc + 0.12, a1), (uc + 0.12, a0)], mould(11.02, 11.24, 0.09), T, small=True, caps=False)
    w = Wall(k, (uc + 0.12, a1), (uc + 0.12, a0), "arch")
    wb = Wall(k, (ub, a0), (ub, a1), "archb")
    zs, zt = q["arch_spring"], q["arch_top"]
    arc = arch_wall(w, zs, zt, 12.30, STONE)
    if not k.lod:
        arch_wall(wb, zs, zt, 12.30, STONE)
        for (s0, z0), (s1, z1) in zip(arc, arc[1:]):                    # soffit of the arch
            k.face("panel", [w.P(s0, z0, 0), w.P(s1, z1, 0), w.P(s1, z1, -(ub - uc - 0.12)), w.P(s0, z0, -(ub - uc - 0.12))][::-1], [(.1, .1), (.3, .1), (.3, .3), (.1, .3)], STONE)
        for (s0, z0), (s1, z1) in zip(arc, arc[1:]):                    # raised archivolt
            g = 0.16
            f = lambda s, z: (w.L / 2 + (s - w.L / 2) * (1 + g / (w.L / 2) * 0.92), z + g)
            c, d = f(s0, z0), f(s1, z1)
            k.face("paint", [w.P(s0, z0, 0.05), w.P(s1, z1, 0.05), w.P(*d, 0.05), w.P(*c, 0.05)], None, T)
            k.face("paint", [w.P(*c, 0.05), w.P(*d, 0.05), w.P(*d, 0.0), w.P(*c, 0.0)], None, T)
            k.face("paint", [w.P(s0, z0, 0.0), w.P(s1, z1, 0.0), w.P(s1, z1, 0.05), w.P(s0, z0, 0.05)], None, T)
    parts.text(w, w.L / 2, 10.44, 0.40, "San Jose State University", C["sign"], center=True, out=0.055, fit=0.88 * w.L)
    parts.text(w, w.L / 2, 9.97, 0.40, "Resident Activity Center", C["sign"], center=True, out=0.055, fit=0.83 * w.L)
    rail(Wall(k, (uc + 0.42, a1), (uc + 0.42, a0), "railc"), f2)
    # cornice and the low red barrel over the centre
    cap = [(ub, b1), (uc, b1), (uc, b0), (ub, b0)]
    k.band(cap, [(0, 12.05), (0.10, 12.10), (0.10, 12.22), (0.34, 12.40), (0.40, 12.42), (0.40, 12.56), (0, 12.56)], T, "paint")
    r0, r1 = q["roof_u"]
    n = 5 if k.lod else 12
    e0, e1 = b0 - 0.42, b1 + 0.42
    rise = 0.62
    uu = [r0 + (r1 - r0) * i / n for i in range(n + 1)]
    hz = lambda u: 12.52 + rise * math.sin(math.pi * (0.10 + 0.80 * (u - r0) / (r1 - r0))) - rise * math.sin(math.pi * 0.10)
    for a, b in zip(uu, uu[1:]):
        na, nb = [(hz(x + 0.01) - hz(x - 0.01)) / 0.02 for x in (a, b)]
        N = lambda s: (-s / math.hypot(1, s), 0.0, 1 / math.hypot(1, s))
        k.face("seam", [(a, e1, hz(a)), (a, e0, hz(a)), (b, e0, hz(b)), (b, e1, hz(b))], [(-e1 / 1.8, a / 1.8), (-e0 / 1.8, a / 1.8), (-e0 / 1.8, b / 1.8), (-e1 / 1.8, b / 1.8)], (1.0, 1.0, 1.0), [N(na), N(na), N(nb), N(nb)])
    for v, rev in ((e0, False), (e1, True)):
        f = [(r1, v, 12.50), (r1, v, hz(r1))] + [(u, v, hz(u)) for u in uu[::-1][1:]] + [(r0, v, 12.50)]
        k.face("paint", f if not rev else f[::-1], None, T)
    k.box(r0, r1, e0, e1, 12.40, 12.52, T, skip="t")
    # terrace floor, soffit, and the ground-floor loggia with the lobby front
    k.poly(roofs.rect_poly(us + 0.02, ut, v0 + 0.02, v1 - 0.02), f2, C["stone"], "paint")
    if k.lod:
        w = Wall(k, (-31.95, v1), (-31.95, v0), "lodlobby")
        w.quad("paint", 0, w.L, F0, 5.6, 0.0, None, (0.05, 0.055, 0.055))
        return
    k.poly(roofs.rect_poly(us + 0.02, ut, v0 + 0.02, v1 - 0.02), 5.80, (0.66, 0.60, 0.50), "paint", up=False)
    for v in (v0 + 1.45, -4.6, -2.0, 1.75, 5.5, 8.4, v1 - 1.45):                        # downlights in the loggia ceiling
        k.box(-33.05, -32.75, v - 0.15, v + 0.15, 5.755, 5.80, (0.95, 0.90, 0.76), skip="t")
    lobby(k, v0, v1)


def arch_wall(w, zs, zt, top, col, n=14):
    """Wall above a segmental arch as wide as the wall itself. Returns the arch line [(s, z)]."""
    k, L = w.k, w.L
    a, r = L / 2, zt - zs
    R = (a * a + r * r) / (2 * r)
    cz = zt - R
    t = math.asin(a / R)
    n = 6 if k.lod else n
    arc = [(a + R * math.sin(-t + 2 * t * i / n), cz + R * math.cos(-t + 2 * t * i / n)) for i in range(n + 1)]
    uv = w.panel_uv(12.0, -3.0, 1.15, F0 + 0.55)
    for (s0, z0), (s1, z1) in zip(arc, arc[1:]):
        k.face("panel", [w.P(s0, z0), w.P(s1, z1), w.P(s1, top), w.P(s0, top)], [uv(s0, z0), uv(s1, z1), uv(s1, top), uv(s0, top)], col)
    return arc


def rail(w, z):
    """Dark picket railing with round openwork medallions."""
    k = w.k
    if k.lod:
        return
    parts.railing(k, [w.P(0.02, z, 0), w.P(w.L - 0.02, z, 0)], 1.08, 0.12, col=C["black"], post=1.6)
    for i in range(3):
        parts.rosette(w, w.L * (i + 0.5) / 3, z + 0.50, 0.33, (0.36, 0.39, 0.42), out=0.05)       # photo: about 0.65 m across, bare metal


def lobby(k, v0, v1):
    """Glazed ground-floor front under the terrace, and a shallow lobby one can look into."""
    k.tag = "lobby"
    z0, zt = F0, 5.80
    uf, ub = -31.75, -27.9
    w = Wall(k, (uf, v1 - 0.02), (uf, v0 + 0.02), "lobby")
    # photo: double doors between gridded panes on the axis, a pair of doors beside a plain wall in each side bay
    head, dep, wall = 5.18, 0.24, mul(PINK, 0.96)
    fronts = [(w.s(v), w.s(v2), n, d, g) for v, v2, n, d, g in ((4.35, -0.75, 6, (2,), 4), (8.95, 5.95, 4, (1,), 0), (-3.00, -6.00, 4, (1,), 0))]
    w.grid(z0 - 0.3, zt, "panel", wall, w.panel_uv(6.0, -1.0, 6.0, 5.75), [(a, b, z0 - 0.02, head) for a, b, *_ in fronts])
    for i, (a, b, n, d, g) in enumerate(fronts):
        reveal(w, a, b, z0 - 0.02, head, dep, wall)
        parts.storefront(w, a, b, z0, head, n, doors=d, out=-0.10, depth=0.12, key="lobby%d" % i, grid=g)
    for v in (5.15, -1.90):                                              # wall lights between the doors
        parts.lantern(w, w.s(v), 4.05, 0.60, 0.26)
    # room
    room = roofs.rect_poly(uf + 0.17, ub, v0 + 0.1, v1 - 0.1)
    k.poly(room, z0 + 0.012, (0.42, 0.37, 0.31), "paint")
    k.poly(room, 5.28, (0.70, 0.67, 0.60), "paint", up=False)
    back = Wall(k, (ub, v1), (ub, v0), "lobback")
    back.quad("paint", 0, back.L, z0, 5.28, 0.0, None, (0.52, 0.44, 0.33))
    wood = (0.24, 0.115, 0.05)
    for s, i in ((1.2, 1), (4.9, 3), (12.4, 1), (16.2, 3)):
        a, b, c, d = tex.room_uv("S", i)
        back.quad("rooms", s, s + 2.8, z0, z0 + 2.7, 0.05, [(a, b), (c, b), (c, d), (a, d)], (1.2, 1.2, 1.2))
        for x0, x1, y0, y1 in ((s - 0.1, s, z0, z0 + 2.8), (s + 2.8, s + 2.9, z0, z0 + 2.8), (s - 0.1, s + 2.9, z0 + 2.7, z0 + 2.8)):
            back.boxs(x0, x1, y0, y1, 0.0, 0.10, wood, skip="kb")
    back.boxs(8.3, 11.9, z0, 5.0, 0.0, 0.06, wood, skip="kb")
    k.box(-29.4, -28.7, 0.0, 3.6, z0, z0 + 1.08, wood, skip="b")
    k.box(-29.5, -28.6, -0.1, 3.7, z0 + 1.08, z0 + 1.13, C["stone"])
    for v, col in ((-6.4, C["blue"]), (-4.9, C["blue"]), (7.6, (0.45, 0.13, 0.05)), (9.3, (0.45, 0.13, 0.05))):
        k.box(-30.4, -29.6, v - 0.45, v + 0.45, z0 + 0.10, z0 + 0.45, col, skip="b")
        k.box(-29.75, -29.6, v - 0.45, v + 0.45, z0 + 0.45, z0 + 0.88, col, skip="b")
    for v in (-6.5, -3.5, 0.2, 3.4, 7.0, 10.2):
        k.box(-30.2, -29.3, v - 0.10, v + 0.10, 5.24, 5.28, (0.98, 0.95, 0.86), skip="t")


def flank_fronts(k, segs):
    """Two-storey stone blocks either side of the pavilion, storefronts and canopies along the tower's ground floor."""
    q = P["pavilion"]
    k.tag = "pavilion"
    u, back = q["wing_u"], -26.95
    # photo: each has a pair of windows over double doors, with a pink panel between window and canopy
    top = q["wing_top"]
    for (v0, v1), roof in ((q["wing_n"], q["deck_n"]), (q["wing_s"], q["deck_s"])):
        ring = [(back, v1), (u, v1), (u, v0), (back, v0)]
        for i, (a, b) in enumerate(zip(ring, ring[1:])):
            w = Wall(k, a, b, "pf%.0f%d" % (v0, i))
            pv = w.panel_uv(9.0, -2.0, 1.15, F0 + 0.55)
            if i == 1:
                w.zone(GROUND, top - 0.12, "panel", STONE, pv, [(PF1W, F0 + 0.02, [w.L / 2], 0), (PF2P, 6.92, [w.L / 2 - 0.68, w.L / 2 + 0.68], 1)])
                parts.canopy(w, w.L / 2 - 1.65, w.L / 2 + 1.65, 5.66, 1.15)
                if not k.lod:
                    parts.handles(w, w.L / 2, F0 + 1.05, -0.10)
            else:
                w.zone(GROUND, top - 0.12, "panel", STONE, pv)
        k.band(ring, mould(top - 1.30, top - 1.02, 0.12), T, caps=False)
        k.band(ring, flat_band(GROUND, F0 + 0.55, 0.05), T, caps=False, small=True)
        k.poly(roofs.rect_poly(u, back, v0, v1), roof, C["deck"])
        parapet(k, ring, roof, top)
    # canopies over the shop fronts
    for p, r, tag in segs:
        t = b_(tag)
        if tag.endswith("'"):
            continue
        w = Wall(k, p, r, "can" + t)
        cs = [w.s(c) for c in P["win"].get(t, [])]
        if t in ("fw1", "fn3", "fs3", "fs2"):
            for c in cs:
                parts.canopy(w, c - 0.95, c + 0.95, 5.72, 1.15)
        elif t in ("dn", "ds"):
            for f in (.27, .73):
                parts.canopy(w, w.L * f - 1.15, w.L * f + 1.15, 5.72, 1.15)
        elif t in ("fk2", "fk3"):
            parts.canopy(w, 0.2, w.L - 0.2, 5.60, 1.15)
        elif t == "fw2":                                                 # one long shop front
            s0, s1 = 0.95, w.L - 0.95
            w.boxs(s0 - 0.12, s1 + 0.12, F0 - 0.4, 5.42, 0.0, 0.03, C["dark"], skip="kb")
            parts.storefront(w, s0, s1, F0 + 0.02, 5.35, 8, doors=(3,), out=0.14, depth=0.10, mat="rooms", key="shop", room=(1, 3, 0), glow=1.15)
            parts.canopy(w, s0 - 0.35, s1 + 0.35, 5.62, 1.35)


PF1W = Win("b_pf1w", 2.60, 3.05, 0.20, 0.08, bars=(("v", .5, 0, 1), ("h", .78, 0, 1), ("v", .25, 0, .78), ("v", .75, 0, .78)), room="T", units=2, bar=0.07)
PF2 = Win("b_pf2", 1.20, 2.35, 0.20, 0.07, bars=(("h", .5, 0, 1),), room="T", sill=(0.14, 0.08, 0.08), surround=(0.14, 0.16, 0.0, 0.03))
PF2P = Win("b_pf2p", 1.08, 1.98, 0.20, 0.07, bars=(("v", .5, 0, 1), ("h", .36, 0, 1)), room="T", sill=(0.10, 0.08, 0.08), trims=((0.0, -0.92, -0.20, mul(PINK, 0.92)),))


# ---------------------------------------------------------------------------------------------------- 10th Street court
LG = Win("b_lg", 1.80, 2.75, 0.18, 0.07, bars=(("v", .5, 0, 1), ("h", .76, 0, 1)), room="S", surround=(0.16, 0.20, 0.14, 0.05))


def street_court(k):
    """One-storey lounge between the arms, its entry, two terraces over the garage mouths, and the gated walkway between the ramps."""
    q = P["ec"]
    k.tag = "court"
    L, E, A, TR = q["lounge"], q["entry"], q["arms"], q["terrace"]
    y, top = q["roof"], L["parapet"]
    # lounge windows look over the terraces
    for v0, v1 in ((A["s"][1], E["v0"]), (E["v1"], A["n"][0])):
        w = Wall(k, (L["u1"], v0), (L["u1"], v1), "lounge%.0f" % v0)
        cs = [w.L * (i + 0.5) / 3 for i in range(3)]
        w.zone(GROUND, top - 0.12, "panel", STONE, w.panel_uv(w.L / 3, 0, 1.15, F0 + 0.55), [(LG, F0 + 0.50, cs, 0)])
        k.band([(L["u1"], v0), (L["u1"], v1)], mould(6.30, 6.62, 0.16), T, caps=False)
        parapet(k, [(L["u1"], v0), (L["u1"], v1)], y, top)
    ring = [(L["u0"], A["s"][0]), (A["u1"], A["s"][0]), (A["u1"], A["s"][1]), (L["u1"], A["s"][1]), (L["u1"], A["n"][0]), (A["u1"], A["n"][0]), (A["u1"], A["n"][1]), (L["u0"], A["n"][1])]
    k.poly(ring, y, C["deck"])
    for path in (ring[1:4], ring[4:7]):                                  # the two short arms against the tower
        for a, b in zip(path, path[1:]):
            w = Wall(k, a, b, "arm%.0f%.0f" % a)
            end_wall = abs(a[0] - b[0]) < 1e-6
            w.zone(LOW if end_wall else GROUND, top - 0.12, "panel", STONE, w.panel_uv(9.0, -2.0, 1.15, F0 + 0.55), [(PF2, F0 + 1.3, [w.L / 2], 0)] if not end_wall else [])
        k.band(path, mould(6.30, 6.62, 0.16), T, caps=False)
        parapet(k, path, y, top)
    if not k.lod:
        for i, v in enumerate((9.5, -5.6)):
            parts.hvac(k, -6.5, v, y, 1.5, 1.6, 1.35, i + 40)
        parts.duct(k, [(-11.4, 9.5), (-7.4, 9.5)], 0.6, 0.5, y + 0.3, deck=y)
    # entry block
    ring = [(E["u0"], E["v0"]), (E["u1"], E["v0"]), (E["u1"], E["v1"]), (E["u0"], E["v1"])]
    c0, c1 = 1.70, E["v1"] - E["v0"] - 1.70
    for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        w = Wall(k, a, b, "entry%d" % i)
        pv = w.panel_uv(12.0, -2.0, 1.15, F0 + 0.55)
        if i == 3:
            w.zone(y, E["parapet"] - 0.12, "panel", STONE, pv)
        elif i != 1:
            w.zone(GROUND, E["parapet"] - 0.12, "panel", STONE, pv, [(PF2, F0 + 1.0, [w.L / 2], 0)])
        elif k.lod:
            w.zone(GROUND, E["parapet"] - 0.12, "panel", STONE, pv)
            w.quad("paint", c0, c1, F0, 5.35, 0.03, None, (0.05, 0.055, 0.055))
        else:
            w.grid(GROUND, E["parapet"] - 0.12, "panel", STONE, pv, [(c0, c1, F0, 5.35)])
            reveal(w, c0, c1, F0, 5.35, 0.85, STONE)
            parts.storefront(w, c0, c1, F0 + 0.02, 5.35, 6, doors=(2,), out=-0.75, depth=0.12, mat="rooms", key="entry", room=(1, 3))
            for s in (0.45, 1.25, w.L - 1.25, w.L - 0.45):               # paired pilasters
                w.boxs(s - 0.26, s + 0.26, F0, 6.10, 0.0, 0.16, STONE, "panel", skip="kb")
            for s in (0.85, w.L - 0.85):
                parts.lantern(w, s, 4.3, a=0.20, out=0.0)
    k.band(ring[:4], mould(6.30, 6.72, 0.24), T, caps=False)
    k.poly(ring, E["parapet"] - 0.70, C["deck"])
    parapet(k, ring, E["parapet"] - 0.70, E["parapet"], closed=True)
    # terraces with the garage mouths below them
    z, u1 = TR["y"], TR["u1"]
    for v0, v1 in ((A["s"][1], E["v0"]), (E["v1"], A["n"][0])):
        k.poly(roofs.rect_poly(L["u1"], u1, v0, v1), z, C["concrete"], "paint")
        w = Wall(k, (u1, v0), (u1, v1), "portal%.0f" % v0)
        uv = w.panel_uv(4.0, 0, 3.0, 0.2)
        a, b = 0.45, w.L - 0.45
        if k.lod:
            w.quad("panel", 0, w.L, 1.45, TR["parapet"], 0.0, uv, CREAM)
            w.quad("paint", 0, w.L, LOW, 1.45, -0.3, None, C["dark"])
            continue
        w.grid(LOW, TR["parapet"] - 0.10, "panel", CREAM, uv, [(a, b, LOW, 1.45)])
        w.boxs(0, w.L, TR["parapet"] - 0.10, TR["parapet"], -0.30, 0.06, T, "panel")
        back = Wall(k, (u1 - 0.25, v1), (u1 - 0.25, v0), "pback")
        back.quad("panel", 0, back.L, z, TR["parapet"] - 0.1, 0.0, None, CREAM)
        garage(k, w, a, b)
    walkway(k, q["walk"], q["gate"])


def garage(k, w, a, b):
    """Mouth of the underground garage: concrete reveal, dark interior with a row of lights, roller-shutter head, height bar."""
    z0, z1 = LOW, 1.45
    c = C["concrete"]
    d = 7.0
    V = w.P
    for p, col in (([V(a, z0, -d), V(a, z1, -d), V(a, z1, 0), V(a, z0, 0)], c), ([V(b, z0, 0), V(b, z1, 0), V(b, z1, -d), V(b, z0, -d)], c), ([V(a, z1, -d), V(b, z1, -d), V(b, z1, 0), V(a, z1, 0)], c),
                   ([V(a, z0, -d), V(b, z0, -d), V(b, z1, -d), V(a, z1, -d)], (0.05, 0.05, 0.05))):
        k.face("paint", p, None, mul(col, 0.45))
    k.face("paint", [V(a, -1.55, 0), V(b, -1.55, 0), V(b, -1.62, -d), V(a, -1.62, -d)], None, mul(C["asphalt"], 0.6))
    for i in (1, 3, 5):
        for s in (a + (b - a) * .3, a + (b - a) * .7):
            w.boxs(s - 0.6, s + 0.6, z1 - 0.10, z1 - 0.04, -i - 0.12, -i, (0.90, 0.92, 0.88), skip="t")
    w.boxs(a, b, z1 - 0.34, z1, -0.55, -0.25, mul(C["metal"], 0.7), skip="lr")
    w.boxs(a + 0.4, b - 0.4, z1 - 0.62, z1 - 0.50, 0.10, 0.22, C["yellow"])


def walkway(k, W, G):
    """Sloping walk from 10th Street to the entry, with low walls, railings and the street gate."""
    u0, u1, v0, v1 = W["u0"], W["u1"], W["v0"], W["v1"]
    mid = (G["v0"] + G["v1"]) / 2
    z = lambda u: W["y0"] + (W["y1"] - W["y0"]) * (u - u0) / (u1 - u0)
    h, t = W["wall"], 0.30
    n = 1 if k.lod else 6
    X = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
    for a, b in zip(X, X[1:]):
        k.face("panel", [(a, v0, z(a)), (b, v0, z(b)), (b, v1, z(b)), (a, v1, z(a))], [(.02, .02), (.48, .02), (.48, .48), (.02, .48)], C["concrete"])
        for vv, s in ((v0, -1), (v1, 1)):
            vi = vv - s * t
            out = [(a, vv, LOW), (b, vv, LOW), (b, vv, z(b) + h), (a, vv, z(a) + h)]
            inn = [(b, vi, z(b)), (a, vi, z(a)), (a, vi, z(a) + h), (b, vi, z(b) + h)]
            top = [(a, vv, z(a) + h), (b, vv, z(b) + h), (b, vi, z(b) + h), (a, vi, z(a) + h)]
            for f in (out, inn, top):
                f = f if s < 0 else f[::-1]
                k.face("panel", f, k.tuv("panel", f), STONE if f is not top else T)
    k.box(u1 - 0.001, u1, v0 + t, v1 - t, LOW, z(u1), C["concrete"], "panel", skip="nswbt")
    for vv in ((v0, v0 + t), (v1 - t, v1)):                              # wall ends at the street
        k.box(u1 - 0.001, u1, vv[0], vv[1], LOW, z(u1) + h, STONE, "panel", skip="nswbt")
    k.stand("entry_recess", [(-0.50, -0.50), (u0, -0.50), (u0, 4.10), (-0.50, 4.10)], y=F0)
    k.stand("walkway", [(u0, v0 + t), (u1, v0 + t), (u1, v1 - t), (u0, v1 - t)], slope=(u0, v0, z(u0), u1, v0, z(u1)))
    if k.lod:
        return
    for vv in (v0 + t / 2, v1 - t / 2):
        parts.railing(k, [(u0 + 0.1, vv, z(u0) + h), (u1 - 0.1, vv, z(u1) + h)], 0.55, 0.16, small=True)
    # gate: two stone posts with caps, fence panels out to the walls, and a pair of iron leaves folded back up the walk
    zg = z(u1)
    for v in (G["v0"], G["v1"]):
        stone(k, u1 - 0.50, u1, v - 0.25, v + 0.25, zg - 0.3, G["top"] - 0.12, skip="tb")
        k.box(u1 - 0.57, u1 + 0.07, v - 0.32, v + 0.32, G["top"] - 0.12, G["top"], T, "panel")
    dark, u = C["black"], u1 - 0.25
    leaf = mid - 0.02 - G["v0"] - 0.25
    for p, q in (((u, v0 + t), (u, G["v0"] - 0.25)), ((u, G["v1"] + 0.25), (u, v1 - t)),
                 ((u - 0.27 - leaf, G["v0"] + 0.12), (u - 0.27, G["v0"] + 0.12)), ((u - 0.27 - leaf, G["v1"] - 0.12), (u - 0.27, G["v1"] - 0.12))):
        zf = z((p[0] + q[0]) / 2)
        for zz in (0.12, 1.0, 1.72):
            k.box(min(p[0], q[0]) - 0.02, max(p[0], q[0]) + 0.02, min(p[1], q[1]) - 0.02, max(p[1], q[1]) + 0.02, zf + zz, zf + zz + 0.045, dark)
        m = int(round(math.dist(p, q) / 0.12))
        for i in range(m + 1):
            a, b = p[0] + (q[0] - p[0]) * i / m, p[1] + (q[1] - p[1]) * i / m
            r = 0.022 if i in (0, m) else 0.009
            k.box(a - r, a + r, b - r, b + r, zf + 0.07, zf + 1.86, dark, skip="b")
