"""Building C: L-shaped, seven storeys, hipped red roof, cream six-storey block at the south end, lobby in the inner corner."""
import math

import params
import parts
import roofs
from kit import C, Wall, Win, bands, flat_band, mix, mould, mul, outline, runs

P = params.C
GROUND = -0.5                 # walls run below the lowest ground at the outline (0.5)
PINK, CREAM = C["pink"], C["cream"]

SILL = (0.13, 0.10, 0.13)
W1 = Win("c1", 1.45, 1.80, 0.17, 0.07, bars=(("h", .70, 0, 1), ("v", .5, 0, 1)))
W2 = Win("c2", 1.50, 1.93, 0.18, 0.06, arch=0.75, ring=0.24, bars=(("h", .60, 0, 1), ("v", .5, 0, .60)))
W3 = Win("c3", 0.98, 1.62, 0.20, 0.055, bars=(("h", .43, 0, 1),), sill=SILL, inner=False)
W3W = Win("c3w", 1.35, 1.62, 0.20, 0.055, bars=(("v", .5, 0, 1), ("h", .43, 0, 1)), sill=SILL, inner=False)
W7 = (Win("c7l", 1.35, 2.35, 0.22, 0.06, bars=(("h", .26, 0, 1),), room="T", quarter="l"), Win("c7r", 1.35, 2.35, 0.22, 0.06, bars=(("h", .26, 0, 1),), room="T", quarter="r"))
W7S = Win("c7s", 1.90, 2.35, 0.16, 0.06, bars=(("v", 1 / 3, 0, 1), ("v", 2 / 3, 0, 1), ("h", 1 / 3, 0, 1), ("h", 2 / 3, 0, 1)), room="S")
WA = Win("c1a", 1.50, 2.35, 0.18, 0.06, arch=0.75, ring=0.24, bars=(("h", .68, 0, 1), ("v", .5, 0, .68)), room="T")
DOOR = Win("cdoor", 1.90, 2.45, 0.22, 0.09, bars=(("v", .5, 0, 1), ("h", .80, 0, 1)), room="S", units=1)

SOUTH = {"s1", "ss", "ss<", "ss>", "s2", "e1", "e1b", "e2", "b2", "b2b", "b3"}
LOBBY = [(-2.86, -2.20), (0.15, -1.75), (2.35, -0.45), (3.55, 1.45), (3.85, 3.52)]


def build(k):
    S = P["sill"]
    ring = [(u, v, t) for u, v, t in P["ring"]]
    # name the short untagged returns so each belongs to one of the two blocks
    ring = [(u, v, t or {(-3.57, -36.00): "e1b", (-3.15, -31.80): "link", (-5.60, -29.75): "link2", (-21.44, -29.75): "w5", (-18.80, -31.80): "link3",
                         (-21.17, -36.00): "b2b"}.get((u, v), "main")) for u, v, t in ring]
    strips = {t: (0.60, 0.25) for t in P["strips"]}
    segs = outline(ring, None if k.lod else strips)
    is_strip = lambda t: t in P["strips"]
    south = lambda t: t in SOUTH
    link = lambda t: t in ("link", "link2", "link3", "e3", "b1")
    for p, q, tag in segs:
        w = Wall(k, p, q, tag + "%.0f%.0f" % p)
        base = tag.rstrip("<>")
        cs = [w.s(c) for c in P["win"].get(tag, [])] if not is_strip(tag) else []
        cs = [c for c in cs if 0.6 < c < w.L - 0.6]
        pitch = abs(cs[1] - cs[0]) if len(cs) > 1 else 3.05
        sj = (cs[0] + pitch / 2) if cs else w.L / 2 + pitch / 2
        b = w.brick_uv()
        if south(base):
            south_wall(k, w, tag, cs, b, w.panel_uv(pitch, sj, 3.05, 9.10))
            continue
        if link(base):
            w.zone(GROUND, 5.90, "brick", (1, 1, 1), b)
            w.zone(5.90, 24.80, "panel", CREAM, w.panel_uv(3.0, 0, 3.05, 9.10))
            continue
        # floor 1: brick; the lobby covers part of the inner corner
        c1 = cs if not is_strip(tag) else [w.L / 2]
        if tag in ("c3", "k0", "ks0", "k1") or tag.startswith("ks0"):
            c1 = [c for c in c1 if not in_lobby(w.P(c, 0))]
        w.zone(GROUND, 5.90, "brick", (1, 1, 1), b, [(W1, S[0], c1, 0)])
        if is_strip(tag):
            w.quad("paint", 0, w.L, 5.90, 6.14, 0.0, None, CREAM)
            w.lattice(6.14, 20.96, 5 if tag == "ks0" else 3, 4, C["green"], spandrel=(0, 3), depth=0.0 if k.lod else 0.10, storey=2.96)
            w.zone(20.96, 24.80, "panel", CREAM, w.panel_uv(6.0, -1.7, 6.0, 20.0), [(W7S, S[6], [w.L / 2] if tag != "ks0" else [w.L * .27, w.L * .73], 6)])
            continue
        w.zone(5.90, 8.90, "brick", (1, 1, 1), b, [(W2, S[1], cs, 1)])
        pv = w.panel_uv(pitch, sj, 3.05, 9.10)
        w.zone(8.90, 21.00, "panel", PINK, pv, [(W3, S[i], cs, i) for i in (2, 3, 4, 5)])
        w.zone(21.00, 24.80, "panel", CREAM, w.panel_uv(pitch, sj, 6.0, 20.0), [(W7, S[6], cs, 6)])
    k.tag = "bands"
    whole = runs(segs, lambda t: not south(t.rstrip("<>")) and not link(t))
    bays = runs(segs, lambda t: not south(t.rstrip("<>")) and not link(t) and not is_strip(t))
    T = C["trim"]
    bands(k, whole, mould(5.82, 6.12, 0.15), T)
    bands(k, runs(segs, lambda t: not south(t.rstrip("<>")) and not link(t) and t not in ("c3", "k0", "ks0", "ks0<", "ks0>")), flat_band(2.83, 2.98, 0.05), T, small=True)
    bands(k, bays, flat_band(6.49, 6.62, 0.06), T, small=True)
    bands(k, bays, mould(8.84, 9.14, 0.15), T)
    bands(k, bays, flat_band(9.60, 9.75, 0.07), T, small=True)
    bands(k, whole, mould(20.94, 21.28, 0.17), T)
    bands(k, whole, [(0, 24.12), (0.05, 24.12), (0.05, 24.40), (0.14, 24.48), (0.20, 24.62), (0.20, 24.80), (0, 24.80)], T, small=True)
    so = runs(segs, lambda t: south(t.rstrip("<>")))
    so_bays = runs(segs, lambda t: south(t.rstrip("<>")) and not is_strip(t))
    bands(k, so, mould(5.82, 6.12, 0.15), T)
    bands(k, so, flat_band(2.83, 2.98, 0.05), T, small=True)
    bands(k, so_bays, mould(18.05, 18.38, 0.17), T)
    bands(k, so, mould(21.02, 21.36, 0.19), T)
    south_roof(k, segs)
    roof(k)
    if not k.lod:
        for p, q, t in outline(ring):                      # downspouts stand just right of each glazed strip
            if is_strip(t) and t not in ("ks0", "ss"):
                w = Wall(k, p, q, "ds" + t)
                w.downspout(w.L + 0.20, GROUND + 0.4, 24.70)
        parts.text(Wall(k, (-21.17, -31.80), (-21.17, -36.00), "b2t"), 0.75, 11.20, 0.34, "Building C", C["sign"])
        parts.text(Wall(k, (-21.17, -31.80), (-21.17, -36.00), "b2t"), 0.55, 10.62, 0.34, "Residence Hall", C["sign"])
        Wall(k, (-20.75, -36.00), (-20.75, -40.93), "b3d").downspout(0.22, GROUND + 0.4, 22.0)
    lobby(k)
    porch(k)
    ramp(k)


def in_lobby(p):
    return p[0] < 4.4 and p[1] > -2.8 and p[0] > -3.0


def south_wall(k, w, tag, cs, b, pv):
    S = P["sill"]
    if tag == "ss":
        w.zone(GROUND, 5.90, "brick", (1, 1, 1), b, [(W1, S[0], [w.L / 2], 0)])
        w.quad("paint", 0, w.L, 5.90, 6.14, 0.0, None, CREAM)
        w.lattice(6.14, 21.04, 4, 4, C["green"], spandrel=(0, 3), depth=0.0 if k.lod else 0.10, storey=2.98)
        w.zone(21.04, 22.41, "panel", CREAM, w.panel_uv(3.0, 0, 3.05, 21.3))
        return
    wide = tag in ("s1", "s2")
    w.zone(GROUND, 5.90, "brick", (1, 1, 1), b, [(WA, 2.98, cs, 0)] if wide else [(W1, S[0], cs, 0)] if tag == "e1" else [(W3, S[0], cs, 0)])
    w.zone(5.90, 22.41, "panel", CREAM, pv, [(W3W if wide else W3, S[i], cs, i) for i in (1, 2, 3, 4, 5)])


def south_roof(k, segs):
    t, k.tag = k.tag, "roof"
    ring = [p for p, q, tg in segs if tg.rstrip("<>") in SOUTH]
    ring = [p for p in ring if p != (-3.15, -31.80)]
    # counter-clockwise from the south-west corner, closed along the upper storey's south wall
    i = ring.index((-20.75, -40.93))
    ring = ring[i:] + ring[:i]
    j = ring.index((-3.15, -36.00))
    ring = ring[:j + 1] + [(-3.15, -31.80), (-5.60, -31.80), (-5.60, -33.00), (-18.80, -33.00), (-18.80, -31.80)] + ring[j + 1:]
    k.flat_roof(ring, P["south_block"]["roof"], P["south_block"]["parapet"], C["trim"], thick=0.32, over=0.10, deck_col=C["deck"])
    # seventh storey above the block
    for p, q in (((-18.80, -31.80), (-18.80, -33.00)), ((-18.80, -33.00), (-5.60, -33.00)), ((-5.60, -33.00), (-5.60, -31.80))):
        w = Wall(k, p, q, "up%.0f" % p[1])
        w.zone(21.50, 24.80, "panel", CREAM, w.panel_uv(3.3, 0, 6.0, 20.0))
        if w.L > 5 and not k.lod:
            for s in (2.2, 5.2, 8.8, 11.6):
                parts.lamp(w, s, 23.6)
            w.boxs(6.5, 7.5, 21.6, 23.75, 0.0, 0.05, mul(CREAM, 0.72), skip="k")
    if not k.lod:
        z = P["south_block"]["roof"]
        parts.duct(k, [(-17.0, -37.2), (-9.0, -37.2)], 0.55, 0.50, z + 0.45, deck=z)
        parts.duct(k, [(-9.0, -37.2), (-9.0, -35.4)], 0.55, 0.50, z + 0.45, deck=z)
        parts.duct(k, [(-14.0, -36.2), (-6.4, -36.2)], 0.40, 0.40, z + 0.40, deck=z)
        for i, (u, v) in enumerate(((-16.4, -36.0), (-12.8, -38.6), (-10.6, -38.6), (-7.4, -37.9), (-6.6, -34.9))):
            parts.hvac(k, u, v, z, 0.9, 0.8, 0.85, i)
        k.tube((-15.2, -38.9, z), (-15.2, -38.9, z + 3.3), 0.05, C["metal"], 5)
        k.tube((-15.2, -38.9, z + 3.2), (-14.1, -38.9, z + 3.2), 0.035, C["metal"], 4)
    k.tag = t


def roof(k):
    R = P["roof"]
    W, N, y = R["west_bar"], R["north_bar"], R["eave_y"]
    a = roofs.Rect(W["u0"], W["u1"], R["south_hip_v"], N["v1"], y)
    b = roofs.Rect(W["u0"], R["east_hip_u"], N["v0"], N["v1"], y)
    c = roofs.Rect(-19.74, -4.90, -33.80, -15.0, y, dict(w=roofs.SLOPE, e=roofs.SLOPE, s=roofs.SLOPE, n=None))
    ring = [(-19.74, -33.80), (-4.90, -33.80), (-4.90, -30.45), (W["u1"], -30.45), (W["u1"], N["v0"]), (R["east_hip_u"], N["v0"]), (R["east_hip_u"], N["v1"]),
            (W["u0"], N["v1"]), (W["u0"], -30.45), (-19.74, -30.45)]
    # eaves step back with the glazed strips
    strips = {t: (p, q) for p, q, t in outline(P["ring"]) if t in P["strips"]}
    side = {"e": (3, 1, -30.45), "s": (4, 0, W["u1"]), "n": (6, 0, R["east_hip_u"]), "w": (7, 1, N["v1"])}
    of = dict(cs1="e", cs2="e", ks1="s", ks2="s", ns1="n", ns2="n", ns3="n", ws1="w", ws2="w", ws3="w")
    notches, cuts, dep, g = {}, [], 0.62, 0.62
    for t, s in of.items():
        i, ax, o = side[s]
        p, q = strips[t]
        s0, s1 = abs(p[ax] - o) + g, abs(q[ax] - o) - g
        notches.setdefault(i, []).append((s0, s1, dep))
        lo, hi = min(p[ax], q[ax]) + g, max(p[ax], q[ax]) - g
        cuts.append({"e": roofs.rect_poly(W["u1"] - dep, W["u1"] + 1, lo, hi), "w": roofs.rect_poly(W["u0"] - 1, W["u0"] + dep, lo, hi),
                     "s": roofs.rect_poly(lo, hi, N["v0"] - 1, N["v0"] + dep), "n": roofs.rect_poly(lo, hi, N["v1"] - dep, N["v1"] + 1)}[s])
    H = roofs.Hips([a, b, c], () if k.lod else cuts)
    H.build(k)
    roofs.eaves(k, ring if k.lod else roofs.notch_ring(ring, notches), y, H)
    for s, rect, cs in (("e", a, (-21.0, -4.75)), ("w", a, (-21.0, -4.75, 11.8)), ("s", b, (1.0, 12.0, 28.4)), ("n", b, (-4.6, 12.0, 28.3))):
        for c0 in cs:
            roofs.gablet(k, s, c0, 5.2, H, rect=rect)
    if not k.lod:                                                       # expansion battens run up from every notch
        k.tag = "roof"
        for t, s in of.items():
            i, ax, o = side[s]
            p, q = strips[t]
            c0 = max(p[ax], q[ax]) - g + 0.15
            f = {"e": lambda d: (W["u1"] - d, c0), "w": lambda d: (W["u0"] + d, c0), "s": lambda d: (c0, N["v0"] + d), "n": lambda d: (c0, N["v1"] - d)}[s]
            d1 = 9.9
            while d1 > 1 and H.height(*f(d1)) > y + roofs.SLOPE * d1 + 0.02:
                d1 -= 0.25
            A, B = f(0.7), f(d1)
            k.tube((*A, H.height(*A) + 0.03), (*B, H.height(*B) + 0.03), 0.075, mul(C["red"], 1.05), 4)
    L = P["lift"]
    k.tag = "roof"
    k.block(L["u0"], L["u1"], L["v0"], L["v1"], 24.8, L["roof"], L["parapet"], CREAM, uvm=(3.4, 3.2), deck_col=C["deck"])
    for q in P["boxes"]:
        k.block(q["u0"], q["u1"], q["v0"], q["v1"], 25.2, q["roof"], q["parapet"], CREAM, uvm=(4.6, 4.0), deck_col=C["deck"])
    if not k.lod:
        k.band([(L["u0"], L["v0"]), (L["u1"], L["v0"]), (L["u1"], L["v1"]), (L["u0"], L["v1"])], mould(30.1, 30.4, 0.12), C["trim"], closed=True)
        for i, (u, v) in enumerate(((-16.9, 2.0), (-7.6, -14.5), (4.8, 15.6), (20.2, 15.0), (20.6, 10.4), (-15.4, -12.6), (33.0, 11.2))):
            h = H.height(u, v)
            k.tube((u, v, h - 0.1), (u, v, h + 0.45), 0.07, C["metal"], 6, cap=True)


def lobby(k):
    """Glazed lobby in the inner corner under a two-layer curved canopy."""
    z0 = k.base
    ring = P["canopy"]["ring"]
    t, k.tag = k.tag, "lobby"
    out = ring[:5]
    T = C["trim"]
    # canopy: projecting slab, set-back upper course, soffit
    k.band(out, [(0, 5.58), (0.04, 5.58), (0.04, 5.86), (-0.05, 5.90), (-0.55, 5.93)], T, caps=False)
    k.band(out, [(-0.55, 5.93), (-0.55, 6.40), (-0.50, 6.42), (-0.50, 6.52), (-0.75, 6.54)], T, caps=False)
    k.poly([(-2.86, -2.9), (0.2, -2.5), (2.8, -0.95), (4.2, 1.1), (4.4, 3.52), (-2.86, 3.52)], 6.45, C["deck"])
    if k.lod:
        for a, b in zip(LOBBY, LOBBY[1:]):
            Wall(k, a, b, "lob").quad("paint", 0, math.dist(a, b), z0, 5.6, 0, None, (0.035, 0.045, 0.045))
        k.tag = t
        return
    k.poly(ring, 5.58, mul(T, 0.95), "paint", up=False)
    glass, frame = (0.10, 0.14, 0.14), C["green"]
    zt = 5.30
    for i, (a, b) in enumerate(zip(LOBBY, LOBBY[1:])):
        w = Wall(k, a, b, "lobby%d" % i)
        s0, s1 = (0.0 if i == 0 else 0.24), w.L - (0.24 if i < 3 else 0.0)
        w.boxs(s0, s1, zt, 5.58, -0.16, 0.10, frame)                    # head
        w.boxs(s0, s1, z0, z0 + 0.12, -0.10, 0.02, frame, skip="b")
        for s in (s0, s1 - 0.07):
            w.boxs(s, s + 0.07, z0, zt, -0.10, 0.02, frame, skip="tb")
        w.quad("glass", s0, s1, z0 + 0.12, zt, -0.04, None, glass)
        w.boxs(s0, s1, 4.62, 4.70, -0.10, 0.02, frame)
        if i == 2:                                                       # the entrance: a pair of glazed doors with pull handles
            c = (s0 + s1) / 2
            for s in (c - 1.0, c + 0.94):
                w.boxs(s, s + 0.06, z0, 4.62, -0.12, 0.04, frame, skip="tb")
            for sgn in (-1, 1):
                d0, d1 = sorted((c + sgn * 0.02, c + sgn * 0.94))
                for x0, x1, y0, y1 in ((d0, d0 + 0.09, z0, 4.62), (d1 - 0.09, d1, z0, 4.62), (d0, d1, z0 + 0.02, z0 + 0.26), (d0, d1, 4.52, 4.62)):
                    w.boxs(x0, x1, y0, y1, -0.09, 0.0, frame, skip="k")
            parts.handles(w, c, z0 + 1.05, 0.0, 0.10, 0.38)
            w.boxs(c - 0.5, c + 0.5, 4.78, 5.02, 0.02, 0.06, C["black"], skip="k")
        else:
            n = 2 if w.L < 2.6 else 3
            for j in range(1, n):
                s = s0 + (s1 - s0) * j / n
                w.boxs(s - 0.03, s + 0.03, z0, zt, -0.10, 0.02, frame, skip="tb")
    for (u, v), rot in zip(LOBBY[1:4], (0.31, 0.78, 1.17)):
        parts.column(k, u, v, z0, 5.58, 0.46, T, rot=rot)
    parts.column(k, 3.90, 3.30, z0, 5.58, 0.40, T)
    # room: floor, back walls, ceiling, desk, corridor beyond
    room = [(-2.80, -2.1), (0.1, -1.6), (2.2, -0.35), (3.4, 1.5), (3.7, 3.5), (-2.80, 3.5)]
    k.poly(room, z0 + 0.015, tuple(q * 0.9 for q in C["deck"]), "paint")
    k.poly(room, 5.25, (0.72, 0.70, 0.64), "paint", up=False)
    wood = (0.24, 0.115, 0.05)
    w = Wall(k, (-2.86, -2.2), (-2.86, 3.52), "lw")
    w.quad("paint", 0, w.L, z0, 5.3, 0.03, None, (0.55, 0.50, 0.41))
    w.boxs(0.4, 3.0, z0, z0 + 2.6, 0.03, 0.07, wood, skip="kb")
    w2 = Wall(k, (-2.86, 3.52), (3.9, 3.52), "ln")
    w2.quad("paint", 0, w2.L, z0, 5.3, 0.03, None, (0.60, 0.55, 0.45))
    import tex
    for s0, i in ((0.5, 1), (3.1, 3)):
        u0, v0, u1, v1 = tex.room_uv("S", i)
        w2.quad("rooms", s0, s0 + 2.3, z0, z0 + 2.75, 0.06, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (1.15, 1.15, 1.15))
        w2.boxs(s0 - 0.08, s0 + 2.38, z0 + 2.75, z0 + 2.87, 0.03, 0.10, wood, skip="k")
        for s in (s0 - 0.08, s0 + 2.30):
            w2.boxs(s, s + 0.08, z0, z0 + 2.75, 0.03, 0.10, wood, skip="ktb")
    k.box(-1.9, 0.5, 0.9, 1.6, z0 + 0.015, z0 + 1.08, wood, skip="b")
    k.box(-2.0, 0.6, 0.8, 1.7, z0 + 1.08, z0 + 1.13, C["stone"])
    for u, v in ((1.3, 0.2), (2.0, 1.0), (2.4, 2.4)):
        k.box(u - 0.32, u + 0.32, v - 0.32, v + 0.32, z0 + 0.12, z0 + 0.44, C["blue"], skip="b")
    k.tag = t


def porch(k):
    """One-storey entry on the north-west corner; its door opens on a low landing with steps down to the street walk (lidar)."""
    q = P["porch"]
    t, k.tag = k.tag, "porch"
    z1 = q["top"] - 0.35
    ring = [(q["u1"], q["v0"]), (q["u1"], q["v1"]), (q["u0"], q["v1"]), (q["u0"], q["v0"])]
    segs = list(zip(ring, ring[1:]))
    for i, (a, b) in enumerate(segs):
        w = Wall(k, a, b, "porch%d" % i)
        rows = [(DOOR, q["landing"] + 0.02, [2.4], 0), (W1, P["sill"][0], [5.9], 1)] if i == 1 else []
        w.zone(GROUND, z1, "brick", (1, 1, 1), w.brick_uv(), rows)
        if i == 1 and not k.lod:
            parts.handles(w, 2.4, q["landing"] + 1.05, -0.12)
            parts.lamp(w, 4.1, q["landing"] + 2.6)
    k.band(ring, mould(z1 - 0.15, z1 + 0.35, 0.16), C["trim"], caps=False)
    k.poly([(q["u0"], q["v0"]), (q["u1"], q["v0"]), (q["u1"], q["v1"]), (q["u0"], q["v1"])], q["top"], C["deck"])
    a, b, z, v = -19.80, -13.40, q["landing"], q["v1"]
    v1, run, rise = v + 0.75, 0.28, (z - 0.55) / 4
    k.stand("porch", [(a, v), (b, v), (b, v1), (a, v1)], y=z)
    k.stand("porch_steps", [(a, v1), (b, v1), (b, v1 + 3 * run), (a, v1 + 3 * run)], slope=(a, v1, z, a, v1 + 3 * run, z - 3.5 * rise), riser=round(rise, 3))
    if not k.lod:
        k.box(a, b, v, v1, GROUND, z, C["concrete"], "panel", skip="bs")
        for i in range(3):
            k.box(a, b, v1 + run * i, v1 + run * (i + 1), GROUND, z - rise * (i + 1), C["concrete"], "panel", skip="bs")
        for u in (a + 0.06, (a + b) / 2, b - 0.06):
            parts.railing(k, [(u, v + 0.08, z), (u, v1, z), (u, v1 + 3 * run, z - 3 * rise)], 0.92, 0.16, small=True)
    k.tag = t


def ramp(k):
    """Ramp and landing to the door in the slot between the main bar and the south block."""
    t, k.tag = k.tag, "ramp"
    z = k.base
    u0, u1, v0, v1 = -21.4, -18.8, -31.78, -29.77
    a, b, zl = v0, v0 - 5.75, 1.93                                      # lidar: it meets the paseo here
    k.stand("landing", [(-23.2, v0), (u1, v0), (u1, v1), (-23.2, v1)], y=z)
    k.stand("ramp", [(-23.2, b), (-21.7, b), (-21.7, a), (-23.2, a)], slope=(-23.2, b, zl, -23.2, a, z))
    if not k.lod:
        w = Wall(k, (u1, v1), (u1, v0), "linkdoor")
        w.boxs(0.45, 1.55, z, z + 2.35, 0.0, 0.05, C["trim"], "panel", skip="kb")
        w.boxs(0.55, 1.45, z, z + 2.25, 0.05, 0.08, C["green"], skip="kb")
        w.quad("paint", 0.68, 1.32, z + 1.1, z + 2.05, 0.10, None, (0.03, 0.04, 0.04))
        parts.lamp(w, 1.0, z + 2.65)
        # landing, then a ramp running south along the block's west face
        k.box(-23.2, u1, v0, v1, GROUND, z, C["concrete"], "panel", skip="be")
        P4 = lambda u, v, h: (u, v, h)
        k.face("panel", [P4(-23.2, b, zl), P4(-21.7, b, zl), P4(-21.7, a, z), P4(-23.2, a, z)], [(0.05, .05), (.3, .05), (.3, .45), (.05, .45)], C["concrete"])
        k.face("panel", [P4(-23.2, a, GROUND), P4(-23.2, b, GROUND), P4(-23.2, b, zl), P4(-23.2, a, z)], [(.05, .05), (.45, .05), (.45, .3), (.05, .4)], C["concrete"])
        k.face("panel", [P4(-23.2, b, GROUND), P4(-21.7, b, GROUND), P4(-21.7, b, zl), P4(-23.2, b, zl)], [(.05, .05), (.45, .05), (.45, .3), (.05, .3)], C["concrete"])
        k.face("panel", [P4(-21.7, b, GROUND), P4(-21.7, a, GROUND), P4(-21.7, a, z), P4(-21.7, b, zl)], [(.05, .05), (.45, .05), (.45, .4), (.05, .3)], C["concrete"])
        parts.railing(k, [(-21.75, b, zl), (-21.75, a, z)], small=True)
        parts.railing(k, [(-21.6, v1 - 0.02, z), (-23.15, v1 - 0.02, z), (-23.15, a, z), (-23.15, b, zl)], small=True)
    k.tag = t
