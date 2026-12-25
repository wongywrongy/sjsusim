"""The south front, facing the statue lawn: three bands of solar collectors, clerestory windows and leaning mirror
glass, the open top floor behind concrete fins, and the plain ground floor east of the entrance pavilion."""
import math

import params as P
from kit import Face, Hole, concrete_ring, cuts, hash01, lerp, lin, mullions, norm, reflect

Z = P.Z
M = P.M
C = P.COLS
HALF = P.COL_W / 2
REPEATS = 3.0                       # how often the painted reflection repeats along the front


def window_spans():
    """[(u0, u1, column center the mullions count from)] for floors 2 to 4."""
    out = [(*P.S_WIN_WEST_END, C[0])]
    for k in range(3):
        out.append((C[k] + HALF, C[k + 1] - HALF, C[k]))
    out.append((C[3] + HALF, P.S_WIN_LAST_WEST[1], C[3]))
    out.append((*P.S_WIN_SMALL, None))
    out.append((*P.S_SLOT, None))
    for k in (5, 6):
        out.append((C[k] + HALF, C[k + 1] - HALF, C[k]))
    out.append((*P.S_WIN_EAST_END, C[7]))
    return out


def beam_wall(part, dy):
    """Concrete wall with the window band cut out, one floor. dy = 0, -4.1, -8.2."""
    v = P.S4["win_v"]
    g0, g1 = P.S4["glass"][0] + dy, P.S4["head"] + dy
    hs = []
    for a, b, _ in window_spans():
        o = Hole(a, b, g0, g1, 0.10, k=0.62, sill_k=0.7)
        o.axis, o.plane = 0, v
        hs.append(o)
    concrete_ring(part, [(P.S_U0, v), (P.S_U1, v)], 13.0 + dy, P.S4["beam_top"] + dy + 0.02, holes=hs, k=0.93)


def windows(part, dy, floor):
    """Dark metal frames, see-through glass, a few blinds behind it."""
    F = Face(0, P.S4["win_v"], -1)
    g0, g1, head = P.S4["glass"][0] + dy, P.S4["glass"][1] + dy, P.S4["head"] + dy
    for si, (a, b, c0) in enumerate(window_spans()):
        room = not (-2.2 < a < 12.0)
        if part.lod:
            F.pane(part, a, b, g0, g1, -0.08, "darkglass")
            F.pane(part, a, b, g1, head, -0.07, "paint", col="frame")
            for x in mullions(c0, a, b) if c0 is not None else []:
                F.pane(part, x - 0.028, x + 0.028, g0, g1, -0.06, "paint", col="frame")
            continue
        F.bar(part, a, b, g1, head, -0.12, -0.03, hide="blrt")
        F.bar(part, a, b, g0 - 0.02, g0 + 0.045, -0.12, -0.03, hide="blrd")
        ms = mullions(c0, a, b) if c0 is not None else []
        for x in ms:
            F.bar(part, x - 0.028, x + 0.028, g0 + 0.04, g1, -0.115, -0.035, hide="btd")
        e = [a + 0.03] + ms + [b - 0.03]
        for i, (x0, x1) in enumerate(zip(e, e[1:])):    # upright glass mirrors the sky, a treetop or a roof here and there
            sky = lin("#8fb2cb", [0.50, 0.42, 0.34][4 - floor] * (0.85 + 0.3 * hash01(si, i, floor, 73)))
            low = lin("glass", 1.2)
            r = hash01(si, i, floor, 72)
            top, bot = (sky, sky) if r < [0.62, 0.45, 0.35][4 - floor] else (sky, low) if r < 0.80 else (low, low)
            if not room:
                F.pane(part, x0, x1, g0 + 0.03, g1, -0.085, "darkglass")
                continue
            m = g0 + 0.03 + (g1 - g0) * (0.25 + 0.4 * hash01(si, i, floor, 74))
            if top is bot:
                F.pane(part, x0, x1, g0 + 0.03, g1, -0.085, "glass", col=top)
            else:
                F.pane(part, x0, x1, g0 + 0.03, m, -0.085, "glass", col=bot)
                F.pane(part, x0, x1, m, g1, -0.085, "glass", col=[bot, bot, top, top])
        for x, h in ((a, "r"), (b - 0.045, "l")):
            F.bar(part, x, x + 0.045, g0 + 0.04, g1, -0.115, -0.04, hide="btd")
        if room:                                    # blinds at different heights
            e = [a] + ms + [b]
            for i, (x0, x1) in enumerate(zip(e, e[1:])):
                r = hash01(si, i, floor, 71)
                if r < 0.42:
                    drop = [0.25, 0.45, 0.62][int(r / 0.14)]
                    F.pane(part, x0 + 0.04, x1 - 0.04, g1 - drop, g1 + 0.02, -0.16, "matte", col=lin("#cfc6ae", 0.42))


def collectors(part, dy, u0, u1):
    """One band of solar collectors: a sloping deck of panels between raised battens, its lip and its dark underside."""
    (v0, h0), (v1, h1) = P.S4["col_lo"], P.S4["col_hi"]
    h0, h1 = h0 + dy, h1 + dy
    lv, (l0, l1) = P.S4["lip_v"], P.S4["lip"]
    l0, l1 = l0 + dy, l1 + dy
    n = norm((0.0, -(h1 - h0), v1 - v0))
    F = Face(0, lv, -1)
    # lip, underside and the dark strip under the windows
    F.bar(part, u0, u1, l0, l1 + 0.02, -0.12, 0.0, col="#55504a", hide="lrd")
    part.poly([(u0, lv, Z(l0)), (u1, lv, Z(l0)), (u1, P.S4["win_v"], Z(l0)), (u0, P.S4["win_v"], Z(l0))], "matte", (0, 0, -1),
              col=lin("#4a4038", 0.62))
    s0, s1 = (v1, h1), (P.S4["win_v"], P.S4["glass"][0] + dy)
    part.poly([(u0, s0[0], Z(s0[1])), (u1, s0[0], Z(s0[1])), (u1, s1[0], Z(s1[1])), (u0, s1[0], Z(s1[1]))], "paint", (0, -1, 1), col="frame")
    if part.lod:
        w = 3.99
        k = math.floor((u0 - C[0]) / w)
        while C[0] + k * w < u1:
            a, b = max(u0, C[0] + k * w), min(u1, C[0] + (k + 1) * w)
            part.poly([(a, v0, Z(h0)), (b, v0, Z(h0)), (b, v1, Z(h1)), (a, v1, Z(h1))], "collector", n, col="collector",
                      uv=[((a - C[0]) / w - k, 0), ((b - C[0]) / w - k, 0), ((b - C[0]) / w - k, 1), ((a - C[0]) / w - k, 1)])
            k += 1
        k = 0
        while C[0] + k * w < u1:
            a, b = C[0] + k * w - 0.145, C[0] + k * w + 0.145
            if a > u0:
                part.poly([(x, v + n[1] * 0.02, Z(h) + n[2] * 0.02) for x, v, h in ((a, v0, h0), (b, v0, h0), (b, v1, h1), (a, v1, h1))], "paint", n,
                          col=lin("#6d655c", 0.9))
            k += 1
        return
    # u positions: a 0.29 m strip centered on every column line and every mid-bay, four panels between strips
    edges = []
    k = -2
    while C[0] + k * 3.99 < u1 + 4:
        c = C[0] + k * 3.99
        edges.append((c - 0.145, c + 0.145, "strip", k))
        for j in range(4):
            edges.append((c + 0.145 + 0.925 * j, c + 0.145 + 0.925 * (j + 1), "panel", 4 * k + j))
        k += 1

    def on(u, t, y=0.0):
        return (u, lerp(v0, v1, t) + n[1] * y, Z(lerp(h0, h1, t)) + n[2] * y)

    for a, b, kind, i in edges:
        a, b = max(a, u0), min(b, u1)
        if b - a < 0.05:
            continue
        r = hash01(i, round(dy * 10), 17)
        if kind == "strip":
            part.poly([on(a, 0), on(b, 0), on(b, 1), on(a, 1)], "paint", n, col=lin("#6d655c", 0.8 + 0.2 * r))
        else:
            q = int(r * 4) / 4.0
            tint = 0.86 + 0.14 * hash01(i, round(dy * 10), 18)
            part.poly([on(a, 0), on(b, 0), on(b, 1), on(a, 1)], "collector", n, col=lin("collector", tint),
                      uv=[(q + 0.006, 0), (q + 0.244, 0), (q + 0.244, 1), (q + 0.006, 1)])
        for x in (a, b) if kind == "strip" else ((b,) if i % 4 != 3 else ()):
            if u0 + 0.02 < x < u1 - 0.02:           # batten: a low cap over the joint
                w = 0.016
                c = [on(x - w, 0, 0.0), on(x + w, 0, 0.0), on(x + w, 0, 0.022), on(x - w, 0, 0.022)]
                d = [on(x - w, 1, 0.0), on(x + w, 1, 0.0), on(x + w, 1, 0.022), on(x - w, 1, 0.022)]
                for p, q, nn in ((3, 2, n), (0, 3, (-1, 0, 0)), (2, 1, (1, 0, 0))):
                    part.poly([c[p], c[q], d[q], d[p]], "paint", nn, col="collector_seam")


def mirror_row(part, dy, u0, u1, strip):
    """Mirror glass leaning in toward its lower edge, every pane very slightly out of true."""
    (v1, h1), (v0, h0) = P.S4["mir_hi"], P.S4["mir_lo"]
    h0, h1, hf = h0 + dy, h1 + dy, P.S4["mir_frame"] + dy
    n = norm((0.0, -(h1 - h0), v1 - v0))
    if n[1] > 0:
        n = (0.0, -n[1], -n[2])
    part.box(u0, u1, v1 - 0.03, v1 + 0.10, Z(h1), Z(hf), "paint", col="frame", skip="TWE")
    if part.lod:
        k = math.floor((u0 - C[0]) / M)
        step = 5
        while C[0] + k * M < u1:
            a, b = max(u0, C[0] + k * M), min(u1, C[0] + (k + step) * M)
            x0 = ((a - P.S_U0) / 59.0 * REPEATS + dy * 0.09) % 1.0
            x1 = x0 + (b - a) / 59.0 * REPEATS
            part.poly([(a, v0, Z(h0)), (b, v0, Z(h0)), (b, v1, Z(h1)), (a, v1, Z(h1))], strip(a), n, uv=[(x0, 0), (x1, 0), (x1, 1), (x0, 1)])
            k += step
        for x in mullions(C[0], u0, u1, margin=0.05):
            part.poly([(p, v + n[1] * 0.02, Z(h) + n[2] * 0.02) for p, v, h in ((x - 0.025, v0, h0), (x + 0.025, v0, h0), (x + 0.025, v1, h1), (x - 0.025, v1, h1))],
                      "paint", n, col="frame")
        return
    e = [u0] + mullions(C[0], u0, u1, margin=0.05) + [u1]
    for i, (a, b) in enumerate(zip(e, e[1:])):
        r = [hash01(round((a + 40) * 10), j, round(dy * 10), 23) - 0.5 for j in range(5)]
        dn = [0.010 * r[0] + 0.012 * r[1], 0.010 * r[0] - 0.012 * r[1], -0.010 * r[0] + 0.010 * r[2], -0.010 * r[0] - 0.010 * r[2]]
        q = [(a, v0, h0), (b, v0, h0), (b, v1, h1), (a, v1, h1)]
        pts = [(p[0], p[1] + n[1] * d, Z(p[2]) + n[2] * d) for p, d in zip(q, dn)]
        # where on the painted strip this pane looks: it runs on along the front with a jump at every pane
        w = (b - a) / 59.0 * REPEATS
        x = ((a - P.S_U0) / 59.0 * REPEATS + dy * 0.09) % 1.0 + 0.022 * r[3]
        y = 0.03 + 0.14 * (r[4] + 0.5)
        sk = 0.09 * r[1]
        part.poly(pts, strip((a + b) / 2), n, uv=[(x, y), (x + w, y + sk), (x + w, y + 0.8 + sk), (x, y + 0.8)])
    for x in e[1:-1]:
        part.beam((x, v0 - 0.02, Z(h0) - 0.02), (x, v1 - 0.02, Z(h1) + 0.02), 0.045, 0.05, "paint", col="frame", caps=False, up=(0, -1, 0))
    part.beam((u0, v0, Z(h0)), (u1, v0, Z(h0)), 0.05, 0.05, "paint", col="frame", caps=False, sides="LBR", up=(0, 0, 1))


def arms(part, dy, u0, u1, bracket=True):
    """Steel arms from the beam out to the foot of the glass, one on every mullion."""
    h = P.S4["arm_h"] + dy
    v0, v1 = P.S4["win_v"], P.S4["mir_lo"][0]
    for x in mullions(C[0], u0, u1, margin=0.05):
        part.box(x - 0.025, x + 0.025, v1 - 0.02, v0, Z(h - 0.05), Z(h + 0.05), "paint", col="frame", skip="NST" if part.lod else "NS")
        if bracket and not part.lod:
            part.box(x - 0.09, x + 0.09, v1 - 0.045, v1 + 0.02, Z(h - 0.07), Z(h + 0.07), "paint", col="frame", skip="N")


def rooms(part, dy):
    """What is behind the window bands: a ceiling with light panels, a back wall, a floor. Tones are set dark because
    the game's ambient light would otherwise reach everywhere."""
    if part.lod:
        return
    top, fl, back = 14.52 + dy, 12.12 + dy, -12.6
    v = P.S4["win_v"] + 0.14
    for a, b in ((P.S_U0 + 0.1, -2.4), (12.3, P.S_U1 - 0.1)):
        part.poly([(a, v, Z(top)), (b, v, Z(top)), (b, back, Z(top)), (a, back, Z(top))], "matte", (0, 0, -1), col=lin("#cfd0c8", 0.30))
        part.poly([(a, v, Z(fl)), (b, v, Z(fl)), (b, back, Z(fl)), (a, back, Z(fl))], "matte", (0, 0, 1), col=lin("#6d675c", 0.20))
        part.poly([(a, back, Z(fl)), (b, back, Z(fl)), (b, back, Z(top)), (a, back, Z(top))], "matte", (0, -1, 0), col=lin("#b9b3a2", 0.24))
        for u, s in ((a, 1), (b, -1)):
            part.poly([(u, v, Z(fl)), (u, back, Z(fl)), (u, back, Z(top)), (u, v, Z(top))], "matte", (s, 0, 0), col=lin("#b9b3a2", 0.22))
        # light panels, 0.3 x 1.2 m, two rows
        n = int((b - a) / 2.66)
        for i in range(n):
            x = a + (i + 0.5) * (b - a) / n
            for w in (-17.35, -15.05):
                part.poly([(x - 0.6, w - 0.15, Z(top) - 0.012), (x + 0.6, w - 0.15, Z(top) - 0.012), (x + 0.6, w + 0.15, Z(top) - 0.012),
                           (x - 0.6, w + 0.15, Z(top) - 0.012)], "matte", (0, 0, -1), col=(0.95, 0.95, 0.88))


def fifth_floor(part):
    """Spandrel with a flared foot, full-depth fins, a deep-set dark window band and the lintel under the eaves."""
    S = P.S5
    F = Face(0, S["face_v"], -1)
    lip = S["face_v"] - S["lip_v"]
    s0, s1 = S["spandrel"]
    joint = 0.017
    ed = []                                          # vertical joints run down from the openings beside every column
    if not part.lod:
        for c in C:
            for x in (c - HALF, c + HALF):
                ed += [x - joint / 2, x + joint / 2]
    A = cuts(P.S_U0, P.S_U1, ed, 2.0 if not part.lod else 30.0)
    cells = {i: 0.016 for i, (a, b) in enumerate(zip(A, A[1:])) if b - a < joint * 1.2}
    B = cuts(P.S_U0, P.S_U1, [], 4.0 if not part.lod else 30.0)
    F.cstrip(part, B, (-0.45, s0 + 0.03), (lip, s0), k=0.55)
    F.cstrip(part, B, (lip, s0), (lip, s0 + 0.07), "plain", k=0.95)
    F.cstrip(part, B, (lip, s0 + 0.07), (0.0, 16.20), "plain", k=0.97)
    F.cstrip(part, A, (0.0, 16.20), (0.0, s1), "plain", inset=cells)
    gv = S["glass_v"]
    depth = S["face_v"] - gv
    F.cstrip(part, B, (0.0, s1), (depth, s1), k=0.98, kq=0.6)
    o0, o1 = S["opening"]
    for c in C:                                      # fins
        F.cbar(part, c - HALF, c + HALF, o0, o1, depth, 0.0, hide="btd")
    # lintel and the brownish soffit behind it
    F.cbar(part, P.S_U0, P.S_U1, S["lintel"][0], S["lintel"][1], -0.36, 0.0, hide="blrt", kb=0.55)
    part.poly([(P.S_U0, S["face_v"] + 0.36, Z(o1 + 0.02)), (P.S_U1, S["face_v"] + 0.36, Z(o1 + 0.02)), (P.S_U1, gv, Z(o1 + 0.02)), (P.S_U0, gv, Z(o1 + 0.02))],
              "matte", (0, 0, -1), col=lin("#7d6a55", 0.42))
    G = Face(0, gv, -1)
    e = [P.S_U0] + [x for c in C for x in (c - HALF, c + HALF)] + [P.S_U1]
    for a, b in zip(e[0::2], e[1::2]):
        ms = [a] + mullions(C[0], a, b) + [b]
        for x0, x1 in zip(ms, ms[1:]) if not part.lod else ((a, b),):
            reflect(part, G, x0, x1, o0, o1 + 0.02, 0.0, 51)
        for x in mullions(C[0], a, b):
            G.bar(part, x - 0.025, x + 0.025, o0, o1 + 0.02, 0.0, 0.06, hide="btd" if not part.lod else "btdlr")
        if part.lod:
            continue
        G.bar(part, a, b, o0, o0 + 0.06, 0.0, 0.05, hide="blrd")
        G.bar(part, a, b, o1 - 0.06, o1 + 0.02, 0.0, 0.05, hide="blrt")


def ground_floor(part):
    """East of the entrance pavilion: a plain wall with low windows under the overhang, and a brown service door."""
    S = P.S1
    v = S["wall_v"]
    hs = []
    for a, b in S["windows"]:
        o = Hole(a, b, S["sill"], S["head"], 0.16, k=0.6)
        o.axis, o.plane = 0, v
        hs.append(o)
    a, b, top = S["door"]
    o = Hole(a, b, P.BASE_Y - 0.6, top, 0.22, k=0.6)
    o.axis, o.plane = 0, v
    hs.append(o)
    concrete_ring(part, [(P.PAV["u1"] - 0.3, v), (P.S_U1, v)], P.FOOT, 3.47, holes=hs, k=0.94)
    F = Face(0, v, -1)
    for a, b in S["windows"]:
        h0, h1 = S["sill"], S["head"]
        if part.lod:
            F.pane(part, a, b, h0, h1, -0.14, "darkglass")
            for x in mullions(C[5], a, b):
                F.pane(part, x - 0.025, x + 0.025, h0, h1, -0.12, "paint", col="frame")
            continue
        F.pane(part, a, b, h0, h1, -0.15, "glass", col="glass")
        for x in [a, b - 0.05] + [x - 0.025 for x in mullions(C[5], a, b)]:
            F.bar(part, x, x + 0.05, h0, h1, -0.17, -0.10, hide="btd")
        F.bar(part, a, b, h1 - 0.07, h1, -0.17, -0.10, hide="blrt")
        F.bar(part, a, b, h0, h0 + 0.07, -0.17, -0.10, hide="blrd")
        # shallow room behind: blinds, back wall, ceiling
        part.poly([(a, v + 0.3, Z(2.6)), (b, v + 0.3, Z(2.6)), (b, v + 4.6, Z(2.6)), (a, v + 4.6, Z(2.6))], "matte", (0, 0, -1), col=lin("#cfd0c8", 0.26))
        F.pane(part, a, b, -0.2, 2.6, -4.6, "matte", col=lin("#a89f8b", 0.22))
        for i, (x0, x1) in enumerate(zip([a] + mullions(C[5], a, b), mullions(C[5], a, b) + [b])):
            drop = 0.5 + 1.3 * hash01(i, round(a), 91)
            F.pane(part, x0 + 0.05, x1 - 0.05, h1 - drop, h1, -0.22, "matte", col=lin("#cbbf9f", 0.40))


def build(part):
    part.comp = "south front"
    pav_u1 = P.PAV["u1"]
    for floor, dy in ((4, 0.0), (3, -4.1), (2, -8.2)):
        beam_wall(part, dy)
        windows(part, dy, floor)
        collectors(part, dy, P.S_U0 if floor > 2 else pav_u1, P.S_U1)
        rooms(part, dy)
    # dark canopy, planting bed or open paving, in the order the 1984 photo shows them [P]; pure guess east of u = 12
    mirror_row(part, 0.0, P.S_U0, P.S_U1, lambda u: "mirror2" if u < -13 or 9 < u < 20 else "mirror1" if u < 2 else "mirror0")
    mirror_row(part, -4.1, P.S_U0, P.S_U1, lambda u: "mirror0" if u < -2 else "mirror1" if u < 7 else "mirror2" if u < 17 else "mirror0")
    mirror_row(part, -8.2, P.MIRROR_F2_U0, P.S_U1, lambda u: "mirror1" if u < 16 else "mirror0")
    arms(part, 0.0, P.S_U0, P.S_U1)
    arms(part, -4.1, P.S_U0, P.S_U1)
    arms(part, -8.2, P.S_U0, P.S_U1)
    fifth_floor(part)
    ground_floor(part)
