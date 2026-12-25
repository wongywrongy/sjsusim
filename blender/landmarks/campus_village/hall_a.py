"""Building A: eight storeys, L-shaped, three-window bays with Juliet balconies, hipped roof between two lower flat-roofed ends."""
import math

import params
import parts
import roofs
from kit import C, Wall, Win, bands, flat_band, mould, mul, outline, runs, tag_ring

P = params.A
GROUND = -0.5
F, S = P["floors"], P["sill"]
PINK, CREAM, T = C["pink"], C["cream"], C["trim"]
BRICK = (1.0, 1.0, 1.0)
EAVE = P["roof"]["eave_y"]

SILL, LINT = (0.09, 0.07, 0.06), (0.24, 0.06, 0.07)
RAIL = ("h", .42, 0, 1)
S1 = Win("as", 1.00, 1.65, 0.17, 0.06, bars=(RAIL,), sill=SILL, lintel=LINT, inner=False)
S0 = Win("as0", 1.00, 1.65, 0.17, 0.06, bars=(RAIL,), sill=SILL, inner=False)
D1 = Win("ad", 2.00, 1.65, 0.17, 0.06, bars=(("v", .5, 0, 1), RAIL), sill=SILL, lintel=LINT, units=2, inner=False, bar=0.07)
D0 = Win("ad0", 2.00, 1.65, 0.17, 0.06, bars=(("v", .5, 0, 1), RAIL), sill=SILL, units=2, inner=False, bar=0.07)
J1 = Win("aj", 1.90, 2.40, 0.20, 0.07, bars=(("v", .5, 0, 1),), lintel=LINT, units=2, room="T", inner=False, bar=0.08)
J0 = Win("aj0", 1.90, 2.40, 0.20, 0.07, bars=(("v", .5, 0, 1),), units=2, room="T", inner=False, bar=0.08)
G_ARCH = Win("aga", 1.00, 2.55, 0.18, 0.06, arch=0.50, ring=0.22, bars=(("h", .36, 0, 1), ("h", .78, 0, 1)), room="T", sill=(0.12, 0.08, 0.10))
G_FR = Win("agf", 1.80, 2.95, 0.18, 0.08, bars=(("v", .5, 0, 1), ("h", .76, 0, 1), ("v", .14, 0, .76), ("v", .86, 0, .76)), room="T", units=2, surround=(0.30, 0.52, 0.0, 0.06))
G_DBL = Win("agd", 2.00, 2.30, 0.18, 0.07, bars=(("v", .5, 0, 1), ("h", .42, 0, 1)), room="T", units=2, surround=(0.26, 0.66, 0.16, 0.06))
G_ARCHS = Win("ags", 0.90, 2.35, 0.18, 0.06, arch=0.45, ring=0.22, bars=(("h", .36, 0, 1),), room="T", sill=(0.12, 0.08, 0.10))
PANEL1 = Win("ap1", 1.00, 0.95, 0.045, blank=0.97)
PANEL2 = Win("ap2", 1.90, 0.95, 0.045, blank=0.97)
LOBBY = Win("alob", 3.00, 2.95, 0.30, 0.09, bars=(("v", 1 / 4, 0, 1), ("v", 3 / 4, 0, 1), ("v", .5, 0, .80), ("h", .80, 0, 1)), room="S", units=1, rooms=(1, 3), surround=(0.34, 0.50, 0.0, 0.10))
DOOR2 = Win("adoor", 1.90, 2.75, 0.28, 0.09, bars=(("v", .5, 0, .80), ("h", .80, 0, 1)), room="S", units=1, rooms=(1, 3), surround=(0.30, 0.50, 0.0, 0.08))

BAY = {"w2", "w4", "w6", "w8", "s4", "s6", "s9", "k2", "k4", "c2", "c4", "c6", "h4"}
RECESS = {"w3", "w7", "s5", "k3", "k5", "k6", "c1", "c5", "c7"}       # w5 and c3, the narrow slots, are cream
LOW7 = {"w0", "h1", "h2", "h3", "h4", "h5"}                    # north block, seven storeys; w1 behind it runs up to the eaves
LOW7E = {"s8", "s9", "s10", "e1", "e2", "e3", "k1", "k2"}      # east block, seven storeys


def split_ring():
    """The west wall of the north end is seven storeys high up to v 29.61, then rises to the eaves."""
    out = []
    for u, v, t in tag_ring(P["ring"]):
        out += [(u, v, "w0"), (u, 29.61, t)] if t == "w1" else [(u, v, t)]
    return out


def build(k):
    ring = split_ring()
    segs = outline(ring)
    for p, q, tag in segs:
        wall(k, Wall(k, p, q, tag + "%.0f" % (p[0] + 7 * p[1])), tag)
    k.tag = "bands"
    b = lambda t: t.strip("'")
    whole = [([s[0] for s in segs], True)]
    is_bay = lambda t: b(t) in BAY
    bands(k, whole, mould(5.84, 6.10, 0.12), T)
    bands(k, runs(segs, is_bay), mould(8.93, 9.15, 0.11), T)
    bands(k, runs(segs, lambda t: not is_bay(t)), flat_band(6.86, 7.00, 0.05), T, small=True)
    bands(k, runs(segs, lambda t: not is_bay(t) and b(t) not in RECESS), flat_band(3.42, 3.54, 0.04), T, small=True)
    bands(k, whole, mould(21.08, 21.32, 0.11), T)
    low = lambda t: b(t) in LOW7
    lowe = lambda t: b(t) in LOW7E
    bands(k, runs(segs, low), mould(24.10, 24.45, 0.20), T)
    bands(k, runs(segs, lowe), mould(21.30, 21.50, 0.16), T)
    high = runs(segs, lambda t: not low(t) and not lowe(t))
    cove = [(0, 27.05), (0.05, 27.05), (0.05, 27.22), (0.16, 27.30), (0.42, 27.62), (0.50, 27.70), (0, 27.70)]
    bands(k, high, cove, T, "paint")
    roof(k, segs, high)
    porches(k)
    site(k)


def wall(k, w, tag):
    t = tag.strip("'")
    ret = tag.endswith("'")
    wins = [] if ret else P["win"].get("w1" if t == "w0" else t, [])
    wins = [(q, c) for q, c in wins if t not in ("w0", "w1") or (c > 29.61) == (t == "w0")]
    s = {kd: [w.s(c) for q, c in wins if q == kd] for kd in ("s", "d", "j", "j1", "l")}
    allc = sorted(w.s(c) for _, c in wins)
    pv = w.panel_uv(3.25, w.L / 2 + (3.25 / 2 if len(allc) % 2 else 0), 3.04, F[2])
    if t in ("k2", "k4", "s4", "s6", "s9", "w2", "w4", "w6", "w8", "c2", "c4", "c6", "h4"):
        pv = w.panel_uv(w.L if ret else 2.1, 0 if ret else w.L / 2 + 1.05, 3.04, F[2])
    b = w.brick_uv()
    top = 24.30 if t in LOW7 else 21.45 if t in LOW7E else EAVE - 0.24
    par = P["north_block"]["parapet"] - 0.14 if t in LOW7 else P["east_block"]["parapet"] - 0.14 if t in LOW7E else top
    n = 7 if t in LOW7 else 6 if t in LOW7E else 8
    ds = s["d"]
    js = s["j"] + s["j1"]
    ss = s["s"]
    ls = s["l"]
    # ---- ground floor
    rows, gaps = [], []
    if t == "k5" and not ret:
        rows = [(LOBBY, F[0] + 0.02, ds, 0)]
    elif t == "k3" and not ret:
        rows = [(DOOR2, F[0] + 0.02, js, 0)]
    elif t == "c7" and not ret:
        rows = [(DOOR2, F[0] + 0.02, js, 0)]
    else:
        rows = [(G_FR, F[0] + 0.03, js, 0), (G_DBL, 2.62, ds, 0), (G_ARCH if t in BAY else G_ARCHS, 2.78, ss + ls, 0)]
    for W, z, cs, _ in rows:
        e = W.surround[0] if W.surround else 0
        gaps += [(c - W.w / 2 - e, c + W.w / 2 + e) for c in cs]
    w.zone(GROUND, 5.92, "brick", BRICK, b, rows)
    if t in BAY or t in RECESS:
        w.course(3.42, 3.54, 0.045, gaps)
    if t == "k5" and not ret and not k.lod:
        parts.handles(w, ds[0], F[0] + 1.1, -0.18, 0.08, 0.4)
    # ---- second floor: bays are brick to the third, everything else changes to panels at the sills
    fl = 1
    if t in BAY:
        w.zone(5.92, 9.00, "brick", BRICK, b, [(J0, F[1] + 0.08, js, fl), (S0, S[1], ss, fl)])
        w.course(6.86, 6.98, 0.045, [(c - 0.95, c + 0.95) for c in js] + [(c - 0.5, c + 0.5) for c in ss])
        z = 9.00
        if not k.lod:
            for c in ss + js:                                   # soldier course over the brick openings
                hw = 0.55 if c in ss else 1.0
                zt = S[1] + 1.65 if c in ss else F[1] + 2.48
                w.boxs(c - hw, c + hw, zt, zt + 0.22, 0.0, 0.025, mul(BRICK, 0.80), "brick", "k")
    else:
        col = PINK if t in RECESS else CREAM
        holes = [(D1, S[1], ds, fl), (S1, S[1], ss, fl), (J1, F[1] + 0.08, js, fl)]
        lo = [r for r in holes if r[2]]
        zc = 6.92
        # the colour change runs through the openings, so the wall is cut there
        split_zone(w, 5.92, zc, 9.00, "brick", BRICK, b, "panel", col, pv, lo)
        z = 9.00
    # ---- floors 3 to 6
    col = PINK if (t in BAY or t in RECESS) else CREAM
    rows = []
    for i in (2, 3, 4, 5):
        rows += [(J1, F[i] + 0.08, js, i), (S1, S[i], ss, i), (D1, S[i], ds, i)]
    w.zone(z, 21.10, "panel", col, pv, order(rows))
    # ---- floors 7 and 8
    rows = []
    for i in range(6, n):
        hs = js + ds
        rows += [(D0, S[i], hs, i), (S0, S[i], ss, i)]
        if i == 6 and n == 8 and (t in BAY or t in RECESS):
            rows += [(PANEL2, S[6] + 1.65 + 0.18, hs, 60), (PANEL1, S[6] + 1.65 + 0.18, ss, 61)]
    w.zone(21.10, par, "panel", CREAM, pv, order(rows))
    if n > 6 and not k.lod and (ss or ds or js):
        w.course(S[6] - 0.12, S[6] - 0.02, 0.05, [(c - 1.0, c + 1.0) for c in js + ds] + [(c - 0.5, c + 0.5) for c in ss])
    # ---- balconies and louvres
    for c in js:
        top_j = 6
        for i in range(1, top_j):
            w.balcony(c, 2.36, F[i] + 0.05, 0.52, pick=0.135)
    if t == "w1" and not ret:
        for i in range(1, 8):
            parts.louvre(w, ls[0] - 0.42, ls[0] + 0.42, S[i], S[i] + 1.85, 9, 0.05, (0.42, 0.39, 0.33))
    if t == "w0" and not ret:
        x = ss[0] + 0.95
        for j, line in enumerate(("Building A", "Faculty/Staff", "Apartments")):
            parts.text(w, x + (0.12 if j == 1 else 0.0), F[2] + 1.85 - 0.55 * j, 0.33, line, C["sign"])


def order(rows):
    """Rows share one grid, so their order doesn't matter; empty ones are dropped."""
    return [r for r in rows if r[2]]


def split_zone(w, z0, zc, z1, m0, c0, uv0, m1, c1, uv1, rows):
    """Two materials meeting at zc, with openings that may cross the joint. The upper material keeps the openings' reveals."""
    k = w.k
    if k.lod:
        w.zone(z0, zc, m0, c0, uv0)
        w.zone(zc, z1, m1, c1, uv1, [(W, max(z, zc + 0.02), cs, f) for W, z, cs, f in rows])
        return
    holes = [(c - W.w / 2, c + W.w / 2, z, z + W.h) for W, z, cs, _ in rows for c in cs]
    t, k.tag = k.tag, "wall"
    low = [(a, b, max(c, z0), min(d, zc)) for a, b, c, d in holes if c < zc - 1e-6]
    ss = [x for h in holes for x in h[:2]]
    w.grid(z0, zc, m0, c0, uv0, low, ss=ss)
    w.grid(zc, z1, m1, c1, uv1, [(a, b, max(c, zc), d) for a, b, c, d in holes], ss=ss)
    k.tag = "window"
    for W, z, cs, f in rows:
        for c in cs:
            w.window(W, c, z, (f, round(c, 1)), m1, c1, uv1)
    k.tag = t


def roof(k, segs, high):
    R = P["roof"]
    y = R["eave_y"]
    rects = [roofs.Rect(*r, y) for r in R["rects"]]
    # eaves step back 0.66 m over the recesses
    notch = {"w": [(-9.87, -4.10), (12.12, 17.67)], "e": [(12.34, 17.76)], "s": [(0.90, 5.37)], "n": [(14.33, 18.56)]}
    dep = 0.62
    ring, cuts, notches = R["ring"], [], {}
    edge = dict(s=(2, lambda c: c + 8.40, lambda a, b: roofs.rect_poly(a, b, -24.2, -23.20 + dep)), n=(6, lambda c: 19.60 - c, lambda a, b: roofs.rect_poly(a, b, -4.15 - dep, -3.0)),
                e=(7, lambda c: c + 4.15, lambda a, b: roofs.rect_poly(2.75 - dep, 3.8, a, b)), w=(9, lambda c: 30.70 - c, lambda a, b: roofs.rect_poly(-17.2, -16.20 + dep, a, b)))
    for sd, L in notch.items():
        i, f, g = edge[sd]
        for a, b in L:
            s0, s1 = sorted((f(a), f(b)))
            notches.setdefault(i, []).append((s0, s1, dep))
            cuts.append(g(a, b))
    H = roofs.Hips(rects, () if k.lod else cuts)
    H.build(k)
    roofs.eaves(k, ring if k.lod else roofs.notch_ring(ring, notches), y, H)
    for sd, c in R["gablets"]:
        roofs.gablet(k, sd, c if sd == "e" else c, 5.6, H, half=1.9, rise=1.15, rect=rects[0])
    k.tag = "roof"
    cream = CREAM
    # seven-storey ends
    nb, eb = P["north_block"], P["east_block"]
    ring_n = [(-2.47, 29.61), (-2.47, 36.21), (-4.95, 36.21), (-4.95, 36.64), (-11.45, 36.64), (-11.45, 35.14), (-15.15, 35.14), (-15.15, 29.61)]
    k.flat_roof(ring_n, nb["roof"], nb["parapet"], T, deck_col=C["deck"])
    ring_e = [(18.45, -21.79), (19.00, -21.79), (19.00, -22.25), (25.40, -22.25), (25.40, -20.70), (29.25, -20.70), (29.25, -14.20), (28.50, -14.20), (28.50, -12.70), (29.25, -12.70),
              (29.25, -6.27), (25.25, -6.27), (25.25, -4.84), (18.45, -4.84)]
    k.flat_roof(ring_e, eb["roof"], eb["parapet"], T, deck_col=C["deck"])
    # walls of the hipped part standing above them
    for p, q, z in (((1.36, 29.61), (-2.47, 29.61), nb["parapet"] - 0.14), ((-2.47, 29.61), (-15.15, 29.61), nb["roof"] - 0.05), ((18.45, -21.0 + 0.75), (18.45, -4.90), eb["roof"] - 0.05), ((17.55, -20.25), (18.45, -20.25), 21.4)):
        w = Wall(k, p, q, "up%.0f%.0f" % p)
        rows = [(S0, S[7], [w.L * .30, w.L * .62], 7), (S0, S[6] + 0.0, [w.L * .30, w.L * .62], 6)] if p[0] == 18.45 else []
        w.zone(z, EAVE - 0.24, "panel", cream, w.panel_uv(3.3, 0, 3.04, F[2]), rows)
    for q, uvm in ((P["lift"], (3.7, 4.0)), (P["boxes"][0], (3.5, 4.0)), (P["boxes"][1], (2.7, 4.0))):
        z0 = 27.6
        k.block(q["u0"], q["u1"], q["v0"], q["v1"], z0, q["roof"], q["parapet"], cream, uvm=uvm, deck_col=C["deck"])
        if not k.lod:
            k.band([(q["u0"], q["v0"]), (q["u1"], q["v0"]), (q["u1"], q["v1"]), (q["u0"], q["v1"])], mould(q["parapet"] - 1.05, q["parapet"] - 0.80, 0.10), T, closed=True)
    if not k.lod:
        w = Wall(k, (-4.2, 27.2), (-9.6, 27.2), "scup")
        for s in (1.4, 4.0):
            w.downspout(s, 28.9, 31.9)
        for i, (u, v) in enumerate(((22.0, -9.0), (24.5, -16.5), (-8.0, 33.0), (-12.5, 32.4))):
            parts.hvac(k, u, v, eb["roof"] if u > 0 else nb["roof"], 1.6, 1.1, 1.0, i)
        # downspouts beside the recesses, with the offset under the eave
        k.tag = "downspout"
        for tag, end, c in (("w3", 0, 0.25), ("w7", 0, 0.25), ("w5", 0, 0.3), ("s5", 0, 0.25), ("s5", 1, 0.25), ("c5", 0, 0.25), ("c5", 1, 0.25), ("c3", 0, 0.3), ("k5", 1, 0.25), ("w1", 1, 0.25),
                            ("s3", 0, 0.75), ("k3", 0, 0.25)):
            for p, q, t in segs:
                if t == tag:
                    w = Wall(k, p, q, "ds" + t)
                    w.downspout(c if not end else w.L - c, GROUND + 0.5, 27.4)
        for tag, c in (("h5", 0.25), ("h3", 0.3)):
            for p, q, t in segs:
                if t == tag:
                    Wall(k, p, q, "ds" + t).downspout(c, GROUND + 0.5, 24.1)
        for u, v in ((-9.0, 10.0), (-3.0, 21.0), (8.0, -19.0), (12.5, -8.2), (-12.0, -12.0)):
            h = H.height(u, v)
            k.tube((u, v, h - 0.1), (u, v, h + 0.45), 0.07, C["metal"], 6, cap=True)


def porches(k):
    """Two-storey stone porches at the two court doors, the lobby canopy, and the low roof over the San Salvador door."""
    t, k.tag = k.tag, "porch"
    for q in P["porch"]:
        if q["side"] == "n":
            a, b = (q["u1"], q["v"]), (q["u0"], q["v"])
        else:
            a, b = (q["u"], q["v0"]), (q["u"], q["v1"])
        w = Wall(k, a, b, "porch" + q["side"])
        o, L, z0, z1 = q["out"], w.L, F[0], q["top"]
        for s0, s1 in ((0.0, 0.75), (L - 0.75, L)):
            w.boxs(s0, s1, GROUND, 5.70, 0.0, o, T, "panel", "kbt")
        w.boxs(0.0, L, 5.70, 6.30, 0.0, o + 0.06, T, "panel", "k")
        for s0, s1 in ((0.0, 0.75), (L - 0.75, L)):
            w.boxs(s0, s1, 6.30, 7.70, 0.0, o, CREAM, "panel", "kbt")
        w.boxs(-0.08, L + 0.08, 7.70, z1, 0.0, o + 0.10, T, "panel", "k")
        if not k.lod:
            z = 6.30
            p = lambda s: w.P(s, z, o - 0.10)
            parts.railing(k, [p(0.75), p(L - 0.75)], 1.05, small=True)
            parts.lamp(w, 0.38, 4.6)
    # lobby canopy in the inner corner
    w = Wall(k, (6.95, -5.92), (3.20, -5.92), "lobcan")
    w.boxs(0.05, w.L - 0.05, 5.42, 5.74, 0.0, 1.55, T, "panel", "k")
    if not k.lod:
        w.boxs(0.35, w.L - 0.35, 5.36, 5.42, 0.1, 1.45, C["soffit"], skip="kt")
        for s in (0.45, w.L - 0.45):
            w.boxs(s - 0.06, s + 0.06, 5.74, 5.78, 0.0, 1.2, C["green"], skip="kb")
    # San Salvador door: a brick vestibule with a stone cornice
    q = P["low"][1]
    ring = [(q["u0"], q["v0"]), (q["u1"], q["v0"])]
    w = Wall(k, *ring, "sdoor")
    w.zone(GROUND, q["top"] - 0.35, "brick", BRICK, w.brick_uv(), [(DOOR2, F[0] + 0.02, [w.L / 2], 0)])
    k.band([(q["u0"], q["v0"] + 0.81), (q["u0"], q["v0"]), (q["u1"], q["v0"]), (q["u1"], q["v0"] + 0.81)], mould(q["top"] - 0.40, q["top"] + 0.05, 0.14), T, caps=False)
    for a, b in (((q["u0"], q["v0"] + 0.81), (q["u0"], q["v0"])), ((q["u1"], q["v0"]), (q["u1"], q["v0"] + 0.81))):
        w2 = Wall(k, a, b, "sdr")
        w2.zone(GROUND, q["top"] - 0.35, "brick", BRICK, w2.brick_uv())
    k.box(q["u0"], q["u1"], q["v0"], -19.5, q["top"] - 0.3, q["top"], C["deck"], skip="bnsew")
    if not k.lod:
        parts.handles(w, w.L / 2, F[0] + 1.05, -0.20)
    # south-west stair: one-storey brick box with a stone cornice and a steel door
    q = P["low"][0]
    ring = [(q["u0"], q["v1"]), (q["u0"], q["v0"]), (q["u1"], q["v0"])]
    for a, b in zip(ring, ring[1:]):
        w = Wall(k, a, b, "swbox%.0f" % a[1])
        w.zone(GROUND, 5.72, "brick", BRICK, w.brick_uv())
        if a[1] == q["v0"] and not k.lod:
            z = 1.05
            w.boxs(3.35, 4.45, z, z + 2.15, 0.0, 0.04, mul(C["door"], 0.8), skip="kb")
            w.boxs(3.42, 4.38, z, z + 2.08, 0.04, 0.06, mul(C["door"], 0.55), skip="kb")
            w.boxs(3.55, 3.75, z + 1.1, z + 1.75, 0.06, 0.075, C["dark"], skip="k")
            parts.lamp(w, 3.9, z + 2.40)
            w.downspout(2.2, GROUND + 0.6, 4.4)
            parts.louvre(w, 0.7, 1.05, 4.35, 4.65, 3, 0.03, T)
    k.band(ring, mould(5.70, 6.05, 0.10), T, caps=False)
    k.band(ring, flat_band(3.42, 3.54, 0.05), T, caps=False, small=True)
    d0, d1 = (q["u0"] + 3.35, q["v0"]), (q["u0"] + 4.45, q["v0"])             # the lower course stops at the door
    for run in (ring[:2] + [d0], [d1, ring[2]]):
        k.band(run, flat_band(2.08, 2.22, 0.05), T, caps=False, small=True)
    k.poly([(q["u0"], q["v0"]), (q["u1"], q["v0"]), (q["u1"], q["v1"]), (q["u0"], q["v1"])], q["top"], C["deck"])
    if not k.lod:
        w = Wall(k, (q["u1"], q["v0"] + 0.3), (q["u0"], q["v0"] + 0.3), "par")
        w.quad("panel", 0, w.L, q["top"], 6.05, 0, None, T)
    k.tag = t


def site(k):
    """Terrace on the paseo side, brick beds and stoops on San Salvador Street."""
    t, k.tag = k.tag, "site"
    z = F[0]
    terrace(k, P["terrace"])
    v = -24.15
    for a, b in P["beds"]:
        planter(k, [(a, v), (b, v)], 0.30, z - 0.02, -21.9 if b < 25 else -22.0)
    for c in (-2.80, 10.50, 22.20, 16.32):
        stoop(k, c, -21.9 if c != 16.32 else -22.6, v if c != 16.32 else -24.0, z)
    k.tag = t


def terrace(k, q):
    """Paved terrace between the west wall and the paseo: a brick wall with a stone cap, two flights of steps set into it,
    and two low steps at the north end, where the paseo has risen to the same height."""
    u, z, n, s, th = q["west_u"], q["y"], q["north"], q["south"], 0.35
    ub, pave = -14.0, C["concrete"]                                    # ub: just inside the building's west wall
    corner = q["corner"]
    gaps = sorted(q["stairs"], reverse=True)
    v0 = n
    for a, b, m in gaps + [(None, s, 0)]:                                # wall runs from north to south, broken at the steps
        end = b if a is not None else s
        planter(k, [(u, v0), (u, end)], th, z + 0.30, None)
        cap(k, (u, v0), (u, end), th, z + 0.30)
        v0 = a
    ring = [(u + th, s)] + corner
    for i, (a, b) in enumerate(zip(ring, ring[1:])):
        planter(k, [a, b], th, z + 0.28 - 0.02 * i, None)
        cap(k, a, b, th, z + 0.28 - 0.02 * i)
    run = 0.30
    # paving: strips between the flights, so the steps are cut out of it
    v0, notch = n, []
    for a, b, m in gaps + [(None, None, 0)]:
        lo = b if a is not None else -18.31
        k.poly([(u + 0.1, lo), (ub, lo), (ub, v0), (u + 0.1, v0)], z, pave)
        if a is None:
            break
        ue = u + run * m
        k.poly([(ue, a), (ub, a), (ub, b), (ue, b)], z, pave)
        g = foot(a, b)
        rise = (z - g) / (m + 1)
        for i in range(m):                                              # treads, going up from the paseo
            x, h = u + run * i, g + rise * (i + 1)
            k.poly([(x, a), (x + run, a), (x + run, b), (x, b)], h, pave)
            k.face("panel", [(x, b, h - rise if i else GROUND), (x, a, h - rise if i else GROUND), (x, a, h), (x, b, h)], None, T)
        k.face("panel", [(ue, b, z - rise), (ue, a, z - rise), (ue, a, z), (ue, b, z)], None, T)
        for v, d in ((a, 1), (b, -1)):                                  # brick cheeks beside the steps
            p = [(u + 0.35, v, GROUND), (ue, v, GROUND), (ue, v, z), (u + 0.35, v, z)]
            p = p[::-1] if d > 0 else p
            k.face("brick", p, k.tuv("brick", p), BRICK)
            parts.railing(k, [(u + 0.1, v + d * 0.12, g + rise), (ue, v + d * 0.12, z), (ue + 0.3, v + d * 0.12, z)], 0.92, 0.14, small=True)
        notch += [(u, b), (ue, b), (ue, a), (u, a)]
        k.stand("steps_%d" % round((a + b) / 2), [(u, a), (ue, a), (ue, b), (u, b)], slope=(u, a, g + rise * 0.5, ue, a, z), riser=round(rise, 3))
        v0 = a
    k.poly([(u + 0.1, s + 0.1), corner[0], corner[1], (corner[2][0], -18.31), (u + 0.1, -18.31)], z, pave)
    # north end: one tread between the paving outside and the terrace
    k.box(u, ub, n, n + 0.32, GROUND, z - 0.16, pave, "panel", skip="bs")
    k.box(u + th, ub, n - 0.02, n, GROUND, z, T, "panel", skip="bstew")
    k.stand("terrace", [(u, n)] + notch + [(u, s)] + corner + [(corner[2][0], -18.31), (ub, -18.31), (ub, n)], y=z)
    k.stand("terrace_step", [(u, n + 0.32), (u, n), (ub, n), (ub, n + 0.32)], y=z - 0.16)


def cap(k, a, b, th, y):
    """The top of the terrace wall is low enough to step on, so it is a floor of its own."""
    L = math.dist(a, b)
    n = ((a[1] - b[1]) / L * th, (b[0] - a[0]) / L * th)               # towards the terrace, on the left of the line
    k.stand("terrace_wall_%d" % sum(f["id"].startswith("terrace_wall") for f in k.floors), [a, b, (b[0] + n[0], b[1] + n[1]), (a[0] + n[0], a[1] + n[1])], y=y)


def foot(a, b):
    """Paving level of the paseo at the foot of the steps between v = a and b (the game's terrain at u -18.5)."""
    return 1.355 + ((a + b) / 2 - 3.65) * 0.0215


def planter(k, line, th, top, back):
    """Brick wall with a stone cap along a line (outside on its right); back = where the soil behind it ends."""
    (u0, v0), (u1, v1) = line
    w = Wall(k, line[0], line[1], "pl%.0f%.0f" % line[0])
    b = w.brick_uv()
    w.grid(GROUND, top - 0.10, "brick", BRICK, b)
    for s in (0.0, w.L):
        a, c = w.P(s, 0, 0), w.P(s, 0, -th)
        p = [(*a[:2], GROUND), (*c[:2], GROUND), (*c[:2], top - 0.10), (*a[:2], top - 0.10)]
        p = p if s else [p[1], p[0], p[3], p[2]]
        k.face("brick", p, k.tuv("brick", p), BRICK)
    r = Wall(k, line[1], line[0], "plb")
    p = [r.P(0, GROUND, th), r.P(r.L, GROUND, th), r.P(r.L, top - 0.10, th), r.P(0, top - 0.10, th)]
    k.face("brick", p, [b(r.L, GROUND), b(0, GROUND), b(0, top - .1), b(r.L, top - .1)], BRICK)
    w.boxs(-0.04, w.L + 0.04, top - 0.10, top, -th - 0.05, 0.05, T, "panel")
    if back is not None:
        k.poly([(u0, v0 + th), (u1, v0 + th), (u1, back), (u0, back)], top - 0.22, (0.05, 0.036, 0.024))
        for a, c, q0, q1 in (((u0, back), (u0, v0 + th), 0.0, 0.05), ((u1, v0 + th), (u1, back), 0.05, 0.0)):   # brick ends back to the building
            e = Wall(k, a, c, "ple%.0f" % a[0])
            e.zone(GROUND, top - 0.10, "brick", BRICK, e.brick_uv())
            e.boxs(q0, e.L - q1, top - 0.10, top, -0.25, 0.05, T, "panel")


def stoop(k, c, v_wall, v_edge, z):
    """Brick landing and steps down to the street, dark railings on both sides."""
    n = 8
    rise, run = (z - 0.93) / n, 0.29
    hw = 0.95
    end = v_edge - run * (n - 1)
    k.stand("stoop_%d" % round(c), [(c - hw, v_edge), (c + hw, v_edge), (c + hw, v_wall), (c - hw, v_wall)], y=z - 0.02)
    k.stand("stoop_steps_%d" % round(c), [(c - hw, end), (c + hw, end), (c + hw, v_edge), (c - hw, v_edge)], slope=(c, end, z - 0.02 - rise * (n - 0.5), c, v_edge, z - 0.02), riser=round(rise, 3))
    if k.lod:
        return
    k.box(c - hw, c + hw, v_edge, v_wall, GROUND, z - 0.02, BRICK, "brick", skip="bn")
    for i in range(1, n):
        a = v_edge - run * i
        k.box(c - hw, c + hw, a, a + run, GROUND, z - 0.02 - rise * i, BRICK, "brick", skip="bn")
    v1 = v_edge - run * (n - 1)
    for s in (-1, 1):
        u = c + s * (hw - 0.05)
        parts.railing(k, [(u, v_wall + 0.1, z - 0.02), (u, v_edge, z - 0.02), (u, v1, 0.93 + rise * 0.4)], 0.98, 0.14, small=True)
