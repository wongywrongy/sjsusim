"""The entrance pavilion: a low tile roof between two concrete gables, the sign, glazed bays and the main doors."""
import params as P
from kit import Face, Part, cbox, cpoly, cuts, lerp, lin, v_plain, ATLAS_W, tone
from roofs import LIP, tile_slope

Z = P.Z
A = P.PAV

# Sign lettering: strokes on a 1-high grid, my own plain capitals (no font file). width, [polylines]
GLYPHS = {
    "R": (0.62, [[(0, 0), (0, 1)], [(0, 1), (0.40, 1), (0.56, 0.90), (0.58, 0.74), (0.54, 0.58), (0.38, 0.50), (0, 0.50)], [(0.30, 0.50), (0.60, 0)]]),
    "O": (0.74, [[(0.22, 0), (0.06, 0.16), (0, 0.38), (0, 0.62), (0.06, 0.84), (0.22, 1), (0.50, 1), (0.66, 0.84), (0.72, 0.62), (0.72, 0.38), (0.66, 0.16), (0.50, 0), (0.22, 0)]]),
    "B": (0.60, [[(0, 0), (0, 1)], [(0, 1), (0.38, 1), (0.52, 0.90), (0.53, 0.70), (0.40, 0.54), (0, 0.54)], [(0.36, 0.54), (0.54, 0.44), (0.58, 0.24), (0.50, 0.06), (0.34, 0), (0, 0)]]),
    "E": (0.54, [[(0.52, 0), (0, 0), (0, 1), (0.52, 1)], [(0, 0.52), (0.46, 0.52)]]),
    "T": (0.60, [[(0, 1), (0.60, 1)], [(0.30, 1), (0.30, 0)]]),
    "D": (0.66, [[(0, 0), (0, 1), (0.34, 1), (0.54, 0.86), (0.63, 0.62), (0.63, 0.38), (0.54, 0.14), (0.34, 0), (0, 0)]]),
    "C": (0.70, [[(0.68, 0.24), (0.58, 0.07), (0.40, 0), (0.22, 0.03), (0.07, 0.18), (0, 0.40), (0, 0.60), (0.07, 0.82), (0.22, 0.97), (0.40, 1), (0.58, 0.93), (0.67, 0.77)]]),
    "L": (0.50, [[(0, 1), (0, 0), (0.50, 0)]]),
    "A": (0.68, [[(0, 0), (0.34, 1), (0.68, 0)], [(0.13, 0.36), (0.55, 0.36)]]),
    "K": (0.62, [[(0, 0), (0, 1)], [(0.60, 1), (0, 0.36)], [(0.21, 0.58), (0.62, 0)]]),
    "H": (0.64, [[(0, 0), (0, 1)], [(0.64, 0), (0.64, 1)], [(0, 0.52), (0.64, 0.52)]]),
    ".": (0.12, [[(0.05, 0.0), (0.05, 0.07)]]),
    " ": (0.34, [])}


def sign(part):
    part.comp = "sign"
    text, (u0, u1), (h0, h1) = A["sign"], A["sign_u"], A["sign_h"]
    H = h1 - h0
    gap = 0.20
    total = sum(GLYPHS[c][0] for c in text) + gap * (len(text) - 1)
    kx = (u1 - u0) / (total * H)
    t = 0.138 * H
    v = A["fascia_v"] - 0.035
    col = lin("sign")
    if part.lod:
        part.poly([(u0, v, Z(h0 + 0.05)), (u1, v, Z(h0 + 0.05)), (u1, v, Z(h1 - 0.05)), (u0, v, Z(h1 - 0.05))], "paint", (0, -1, 0), col=lin("#6d6b65"))
        return
    x = u0
    for ch in text:
        w, lines = GLYPHS[ch]
        for ln in lines:
            for a, b in zip(ln, ln[1:]):
                p = (x + a[0] * H * kx, v, Z(h0) + t / 2 + a[1] * (H - t))
                q = (x + b[0] * H * kx, v, Z(h0) + t / 2 + b[1] * (H - t))
                part.beam(p, q, t, 0.045, "paint", col=col, up=(0, -1, 0), sides="LRT", caps=True)
        x += (w + gap) * H * kx


def gable(part, u_out, u_in, out):
    """End wall: board-marked concrete under a sloping white coping, resting on the corner pier and the tower side."""
    F = Face(1, u_out, out)
    (v0, h0), (v1, h1) = A["rake_lo"], A["rake_hi"]
    bottom = A["fascia"][0]
    end = P.S4["win_v"]

    def top(v):
        return h1 if v >= v1 else lerp(h0, h1, (v - v0) / (v1 - v0)) if v > v0 else h0

    cop = 0.14                                          # height of the coping
    A_ = cuts(A["fascia_v"], end, [v1, lerp(v0, v1, (3.90 + cop - h0) / (h1 - h0))], 1.7 if not part.lod else 20)
    levels = [bottom, 3.90]                             # the texture draws both joints of the lift
    for a, b in zip(A_, A_[1:]):
        for i, lo in enumerate(levels):
            hi = levels[i + 1] if i + 1 < len(levels) else None
            ta, tb = top(a) - cop, top(b) - cop
            ha, hb = (min(hi, ta), min(hi, tb)) if hi else (ta, tb)
            la, lb = min(lo, ta), min(lo, tb)
            if ha - la < 1e-3 and hb - lb < 1e-3:
                continue
            pts = [F.P(a, la), F.P(b, lb), F.P(b, hb), F.P(a, ha)]
            uv = [(-out * v / ATLAS_W, v_plain(h, 5.0 if i else 3.0)) for v, h in ((a, la), (b, lb), (b, hb), (a, ha))]
            part.poly(pts, "concrete", F.n, uv=uv, col=lambda p: tone(p, 0.95))
    # inner face, seen above the tiles, and the coping
    G = Face(1, u_in, -out)
    lo_h, hi_h = A["roof_lo"], A["roof_hi"]
    part.poly([G.P(lo_h[0], lo_h[1] - 0.05), G.P(hi_h[0], hi_h[1] - 0.05), G.P(hi_h[0], top(hi_h[0])), G.P(lo_h[0], top(lo_h[0]))], "paint", G.n, col=lin("#d8d5ca"))
    ov = 0.035
    uo, ui = u_out + out * ov, u_in - out * ov
    P0, P1, P2 = (v0 - 0.05, h0 - 0.02), (v1, h1), (end, h1)
    for (a, ha), (b, hb) in ((P0, P1), (P1, P2)):
        c = lin("#dedbd0")
        up = (0, -(hb - ha), b - a)
        part.poly([(uo, a, Z(ha)), (ui, a, Z(ha)), (ui, b, Z(hb)), (uo, b, Z(hb))], "paint", up, col=c)
        for u, s in ((uo, out), (ui, -out)):
            part.poly([(u, a, Z(ha - cop)), (u, b, Z(hb - cop)), (u, b, Z(hb)), (u, a, Z(ha))], "paint", (s, 0, 0), col=c)
        part.poly([(uo, a, Z(ha - cop)), (u_out, a, Z(ha - cop)), (u_out, b, Z(hb - cop)), (uo, b, Z(hb - cop))], "paint", (0, 0, -1), col=lin("#8d8a80"))
    a, ha = P0
    part.poly([(uo, a, Z(ha - cop)), (ui, a, Z(ha - cop)), (ui, a, Z(ha)), (uo, a, Z(ha))], "paint", (0, -1, 0), col=lin("#dedbd0"))


def roof(part):
    part.comp = "pavilion"
    t = A["rake_t"]
    u0, u1 = A["u0"], A["u1"]
    a, b = u0 + t, u1 - t
    (v0, h0), (v1, h1) = A["roof_lo"], A["roof_hi"]
    f0, f1 = A["fascia"]
    fv = A["fascia_v"]
    part.comp = "tile roofs"
    tile_slope(part, (a, v0, Z(h0 + 0.03)), (b, v0, Z(h0 + 0.03)), (0.0, v1 - v0, h1 - h0), (3, 3, 3, 3) if part.lod else (1,) * 12, lip=LIP)
    part.comp = "pavilion"
    # from the top of the tiles back to the wall
    part.poly([(a, v1, Z(h1 + 0.03)), (b, v1, Z(h1 + 0.03)), (b, P.S4["win_v"], Z(h1 + 0.03)), (a, P.S4["win_v"], Z(h1 + 0.03))], "paint", (0, 0, 1), col="ridge")
    # fascia beam: formwork face, white gutter band, soffit
    F = Face(0, fv, -1)
    S = cuts(u0, u1, [], 4.2 if not part.lod else 40)
    F.cstrip(part, S, (0.0, f0), (0.0, f1 - 0.16), "plain", k=0.98)
    F.bar(part, u0 - 0.01, u1 + 0.01, f1 - 0.16, f1 + 0.03, -(v0 - fv) - 0.02, 0.03, col="#dedbd0", hide="b")
    F.cstrip(part, S, (-0.75, f0), (0.0, f0), "smooth", k=0.6)
    if not part.lod:
        for u, s in ((u0, -1), (u1, 1)):                 # leader head at the ends of the gutter
            part.box(u, u + s * 0.05, fv - 0.02, fv + 0.16, Z(f1 - 0.2), Z(f1 + 0.02), "paint", col="#8d8a80")
    for p0, p1 in A["piers"]:
        cbox(part, p0, p1, A["pier_v"][0], A["pier_v"][1], Z(P.FOOT if part.lod else -0.9), Z(f0), 0.97, skip="TB")
    d0, d1 = A["downspout"]
    if not part.lod:
        c = (d0 + d1) / 2
        part.cyl((c, -24.62, Z(-0.02)), (c, -24.62, Z(f0)), 0.062, "satin", n=10, col="white")
        part.cyl((c, -24.62, Z(-0.30)), (c, -24.62, Z(0.0)), 0.13, "satin", n=10, col="white", r2=0.066)
        part.box(d0 - 0.06, d1 + 0.12, -24.42, -24.36, Z(-0.3), Z(f0), "paint", col=(0.02, 0.02, 0.02), skip="NTB")


FAR_GLASS = "#474537"               # glass and room together, for the far model


def glazing(part):
    """Three bays of tinted glass in dark frames, the glazed west end, and the open entrance recess."""
    f0 = A["fascia"][0]
    gv = A["glass_v"]
    F = Face(0, gv, -1)
    base = P.BASE_Y
    pr = A["piers"]
    r0, r1 = A["recess"]
    bays = [(pr[0][1], pr[1][0], A["mull1"]), (pr[1][1], r0, A["mull2"]), (pr[2][1], pr[3][0], A["mull3"])]
    for a, b, ms in bays:
        if part.lod:
            F.pane(part, a, b, base - 0.3, f0, 0.0, "satin", col=lin(FAR_GLASS))
            for x in [a + 0.03] + [m for m in ms if a + 0.1 < m < b - 0.1] + [b - 0.03]:
                F.pane(part, x - 0.03, x + 0.03, base - 0.3, f0, 0.04, "paint", col="#1d1c1a")
            continue
        F.pane(part, a, b, base + 0.05, f0 - 0.04, -0.02, "glass", col="olive_glass")
        for x in [a + 0.03] + [m for m in ms if a + 0.1 < m < b - 0.1] + [b - 0.03]:
            F.bar(part, x - 0.03, x + 0.03, base - 0.2, f0, -0.06, 0.05, col="#1d1c1a", hide="btd")
        F.bar(part, a, b, f0 - 0.07, f0, -0.06, 0.045, col="#1d1c1a", hide="blrt")
        F.bar(part, a, b, base - 0.2, base + 0.10, -0.06, 0.045, col="#1d1c1a", hide="blrd")
    # west and east ends: glass under the gable, set back 0.12 m
    for u, out, back in ((A["u0"] + 0.14, -1, P.SW["v0"]), (A["u1"] - 0.14, 1, P.S1["wall_v"])):
        G = Face(1, u, out)
        a, b = A["pier_v"][1], back + 0.3
        if part.lod:
            G.pane(part, a, b, base - 0.3, f0, 0.0, "satin", col=lin(FAR_GLASS))
            continue
        G.pane(part, a, b, base + 0.05, f0, -0.02, "glass", col="olive_glass")
        n = max(2, int(round((b - a) / 1.22)))
        for i in range(n + 1):
            x = lerp(a + 0.03, b - 0.03, i / n)
            G.bar(part, x - 0.03, x + 0.03, base - 0.3, f0, -0.06, 0.05, col="#1d1c1a", hide="btd")
        G.bar(part, a, b, f0 - 0.06, f0, -0.06, 0.045, col="#1d1c1a", hide="blrt")
        G.bar(part, a, b, base - 0.3, base + 0.10, -0.06, 0.045, col="#1d1c1a", hide="blrd")
        cpoly(part, [(u, a - 0.6, Z(f0)), (u, b, Z(f0)), (u + out * 0.16, b, Z(f0)), (u + out * 0.16, a - 0.6, Z(f0))], (0, 0, -1), 0.55)


def entrance(part):
    """The recess with the main doors: paving, glazed cheek, ceiling, transom and side lights. The door leaves
    themselves are separate objects (see doors)."""
    part.comp = "entrance"
    f0 = A["fascia"][0]
    r0, r1 = A["recess"]
    gv, rv = A["glass_v"], A["recess_v"]
    base = P.BASE_Y
    h_fl = base + 0.012
    part.poly([(r0, gv - 0.02, Z(h_fl)), (r1, gv - 0.02, Z(h_fl)), (r1, rv, Z(h_fl)), (r0, rv, Z(h_fl))], "matte", (0, 0, 1), col=lin("#7d7568", 0.8))
    part.poly([(r0, gv - 0.4, Z(f0)), (r1, gv - 0.4, Z(f0)), (r1, rv, Z(f0)), (r0, rv, Z(f0))], "matte", (0, 0, -1), col=lin("#a9a598", 0.62))
    if part.lod:
        part.poly([(r0, rv, Z(base)), (r1, rv, Z(base)), (r1, rv, Z(f0)), (r0, rv, Z(f0))], "darkglass", (0, -1, 0))
        for u, s in ((r0, 1), (r1, -1)):
            part.poly([(u, gv, Z(base)), (u, rv, Z(base)), (u, rv, Z(f0)), (u, gv, Z(f0))], "darkglass", (s, 0, 0))
        return
    # two round lights in the ceiling
    for u in (lerp(r0, r1, 0.3), lerp(r0, r1, 0.7)):
        part.box(u - 0.11, u + 0.11, (gv + rv) / 2 - 0.11, (gv + rv) / 2 + 0.11, Z(f0) - 0.03, Z(f0), "matte", col=(0.9, 0.86, 0.72), skip="T")
    # west cheek: glass; east cheek: the pier and a glazed panel behind it
    for u, s in ((r0, 1), (r1, -1)):
        G = Face(1, u, s)
        a = gv if s > 0 else A["pier_v"][1]
        G.pane(part, a, rv, base + 0.05, f0, 0.0, "glass", col="olive_glass")
        for x in (a + 0.03, rv - 0.03):
            G.bar(part, x - 0.03, x + 0.03, base, f0, -0.03, 0.03, col="#1d1c1a", hide="btd")
        G.bar(part, a, rv, base, base + 0.10, -0.03, 0.03, col="#1d1c1a", hide="blrd")
    F = Face(0, rv, -1)
    D = doors_main()
    a, b, top = D["a"], D["b"], D["top"]
    F.pane(part, r0, r1, top + 0.05, f0, -0.02, "glass", col="olive_glass")
    for x0, x1 in ((r0, a), (b, r1)):
        F.pane(part, x0, x1, base + 0.05, top + 0.02, -0.02, "glass", col="olive_glass")
    for x in (r0 + 0.03, a - 0.03, b + 0.03, r1 - 0.03):
        F.bar(part, x - 0.03, x + 0.03, base, f0, -0.05, 0.05, col="#1d1c1a", hide="btd")
    F.bar(part, r0, r1, top, top + 0.08, -0.05, 0.055, col="#1d1c1a", hide="blr")
    F.bar(part, r0, r1, f0 - 0.06, f0, -0.05, 0.05, col="#1d1c1a", hide="blrt")
    part.box(a, b, rv - 0.06, rv + 0.06, Z(base), Z(base + 0.02), "metal", col=lin("#a8a49b"), skip="B")


def doors_main():
    r0, r1 = A["recess"]
    c = (r0 + r1) / 2
    return dict(a=c - 0.93, b=c + 0.93, top=1.90, v=A["recess_v"])


def lobby(part):
    """Behind the glass: floor, ceiling with light panels, back wall with openings, a desk and benches."""
    if part.lod:
        return
    part.comp = "lobby"
    base = P.BASE_Y
    u0, u1 = A["u0"] + 0.2, A["u1"] - 0.2
    v0, v1 = A["glass_v"] + 0.06, -17.2
    top = 2.62
    r0, r1 = A["recess"]
    rv = A["recess_v"]
    floor = lin("#8b8172", 0.34)
    for a, b, w in ((u0, r0, v0), (r1, u1, v0), (r0, r1, rv + 0.06)):
        n = max(1, int((b - a) / 4))
        for i in range(n):
            x0, x1 = lerp(a, b, i / n), lerp(a, b, (i + 1) / n)
            part.poly([(x0, w, Z(base + 0.005)), (x1, w, Z(base + 0.005)), (x1, v1, Z(base + 0.005)), (x0, v1, Z(base + 0.005))], "matte", (0, 0, 1), col=floor)
            part.poly([(x0, w, Z(top)), (x1, w, Z(top)), (x1, v1, Z(top)), (x0, v1, Z(top))], "matte", (0, 0, -1), col=lin("#d4d2c8", 0.30))
    F = Face(0, v1, -1)
    F.pane(part, u0, u1, base, top, 0.0, "matte", col=lin("#c2b8a2", 0.32))
    for i, x in enumerate((-26.4, -22.9, -18.6, -13.6, -9.2, -6.0)):        # darker openings and boards on the back wall
        w = [0.95, 1.5, 0.95, 1.9, 0.95, 1.4][i]
        F.pane(part, x - w / 2, x + w / 2, base if i % 2 == 0 else 0.55, 1.95, 0.02, "matte", col=lin(["#3b3a36", "#8f4e33"][i % 2], 0.5))
    for i in range(10):
        x = lerp(u0 + 1.2, u1 - 1.2, i / 9)
        for v in (-22.4, -19.7):
            if r0 - 0.7 < x < r1 + 0.7 and v < -21:
                continue
            part.poly([(x - 0.6, v - 0.15, Z(top) - 0.012), (x + 0.6, v - 0.15, Z(top) - 0.012), (x + 0.6, v + 0.15, Z(top) - 0.012), (x - 0.6, v + 0.15, Z(top) - 0.012)],
                      "matte", (0, 0, -1), col=(0.98, 0.96, 0.86))
    wood, seat = lin("#7a5334", 0.55), lin("#2f3a52", 0.6)
    part.box(-11.2, -8.2, -20.4, -19.5, Z(base), Z(base + 1.05), "matte", col=wood, skip="B")
    part.box(-11.3, -8.1, -20.5, -19.4, Z(base + 1.05), Z(base + 1.10), "matte", col=lin("#c9c4b6", 0.5), skip="")
    for x, v in ((-25.6, -23.1), (-22.6, -23.1), (-18.4, -23.0), (-6.6, -23.2)):
        part.box(x - 0.9, x + 0.9, v - 0.28, v + 0.28, Z(base + 0.36), Z(base + 0.46), "matte", col=seat)
        for s in (-0.7, 0.7):
            part.box(x + s - 0.04, x + s + 0.04, v - 0.22, v + 0.22, Z(base), Z(base + 0.36), "matte", col=(0.05, 0.05, 0.05), skip="TB")
    for p0, p1 in A["piers"][1:3]:                                            # the pavilion's inner columns
        part.box(p0, p1, -19.4, -18.9, Z(base), Z(top), "matte", col=lin("#c6c4b7", 0.4), skip="TB")


def build(part):
    roof(part)
    gable(part, A["u0"], A["u0"] + A["rake_t"], -1)
    gable(part, A["u1"], A["u1"] - A["rake_t"], 1)
    glazing(part)
    entrance(part)
    lobby(part)
    sign(part)


# ------------------------------------------------------------------------------------------------ door leaves
def glazed_leaf(name, a, b, v, h0, h1, hinge_low):
    """A metal-framed glass door leaf in a wall along u that faces south; closed position, hinge on its low-u or
    high-u side. Returns (Part, hinge point)."""
    p = Part(name)
    F = Face(0, v, -1)
    st, rail_b, rail_t = 0.075, 0.22, 0.10
    dk = "#23211e"
    for x0, x1 in ((a, a + st), (b - st, b)):
        F.bar(p, x0, x1, h0, h1, -0.022, 0.022, col=dk, hide="")
    F.bar(p, a + st, b - st, h0, h0 + rail_b, -0.022, 0.022, col=dk, hide="lr")
    F.bar(p, a + st, b - st, h1 - rail_t, h1, -0.022, 0.022, col=dk, hide="lr")
    for flip, d in ((1, 0.004), (-1, -0.004)):
        F.pane(p, a + st, b - st, h0 + rail_b, h1 - rail_t, d, "darkglass", col=lin("#a9ab93"), flip=flip)
    # push bar inside, pull handle outside
    F.bar(p, a + 0.10, b - 0.10, h0 + 0.98, h0 + 1.04, -0.075, -0.045, mat="metal", col=lin("#c9c9c6"), hide="")
    x = b - st / 2 if hinge_low else a + st / 2
    F.bar(p, x - 0.014, x + 0.014, h0 + 0.86, h0 + 1.24, 0.045, 0.073, mat="metal", col=lin("#c9c9c6"), hide="")
    for h in (h0 + 0.90, h0 + 1.20):
        F.bar(p, x - 0.012, x + 0.012, h - 0.012, h + 0.012, 0.02, 0.05, mat="metal", col=lin("#c9c9c6"), hide="bf")
    return p, ((a if hinge_low else b), v, Z(h0))


def solid_leaf(name, a, b, v, h0, h1, hinge_low, col):
    p = Part(name)
    F = Face(0, v, -1)
    F.bar(p, a, b, h0, h1, -0.045, 0.0, col=col, hide="")
    x = b - 0.07 if hinge_low else a + 0.07
    F.bar(p, x - 0.012, x + 0.012, h0 + 0.90, h0 + 1.10, 0.03, 0.055, mat="metal", col=lin("#b9b9b4"), hide="")
    F.bar(p, a + 0.03, b - 0.03, h0 + 0.02, h0 + 0.25, 0.0, 0.004, mat="metal", col=lin("#8f8d88"), hide="b")
    return p, ((a if hinge_low else b), v, Z(h0))


def doors():
    """[(Part, hinge)], all doors of the building. Names are what the game looks for."""
    out = []
    D = doors_main()
    m = (D["a"] + D["b"]) / 2
    base = P.BASE_Y + 0.02
    out.append(glazed_leaf("door_main_west", D["a"] + 0.004, m - 0.004, D["v"], base, D["top"], True))
    out.append(glazed_leaf("door_main_east", m + 0.004, D["b"] - 0.004, D["v"], base, D["top"], False))
    a, b, top = P.S1["door"]
    m = (a + b) / 2
    v = P.S1["wall_v"] + 0.10
    out.append(solid_leaf("door_service_west", a + 0.05, m - 0.004, v, P.BASE_Y + 0.0, top - 0.05, True, "brown_door"))
    out.append(solid_leaf("door_service_east", m + 0.004, b - 0.05, v, P.BASE_Y + 0.0, top - 0.05, False, "brown_door"))
    W = P.WING_DOOR
    u0, u1 = W["u"]
    h0, h1 = W["h"]
    for name, x0, x1, v0 in (("door_upper_west", u0, u1, P.WW["v0"]), ("door_upper_east", 2 * P.MIRROR_U - u1, 2 * P.MIRROR_U - u0, P.EW["v0"])):
        out.append(solid_leaf(name, x0 + 0.05, x1 - 0.05, v0 + W["recess"] - 0.03, h0 + 0.01, h1 - 0.05, "west" in name, "#8b8a83"))
    return out
