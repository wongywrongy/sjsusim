"""The Arch of Dignity, Equality and Justice, its plaza paving, and the second leg's footing.

The arch is a work by Judith F. Baca (2008). Shape, materials and overall colours follow the original; the murals and
portraits are not reproduced: the niches and the inner jamb carry calm fields of mosaic colour instead.

Seen from the front, s runs along the face from the viewer's left to the right and z is up. Both faces are the same
design, each as its own viewer sees it, so the arch is symmetric under a half turn. In the campus grid the arch stands
along v; its west face looks down the plaza (-u).
"""
import math

import kit
import surfaces
from dims import ARCH, ARCH_POS, ARCH_RECESS, COURT, PANEL, PANEL_C, PLAZA_R

A = ARCH
H = A["height"]
Z_BELOW = -0.7
NOTCH = (-0.55, 0.55, H - 0.08)
JAMB = (A["jamb_r"] - A["jamb_l"]) / 2.0
HEAD = (A["head_r"] - A["head_l"]) / 2.0

# stepped recess: (z bottom, z top, left edge, right edge) of each row
ROWS = [(4.18, 4.54, -1.40, 1.36), (4.54, 4.91, -1.78, 1.71), (4.91, 5.27, -2.16, 2.07), (5.27, 5.63, -2.54, 2.44),
        (5.63, 5.97, -2.97, 2.86)]


def flare(z):
    t = max(0.0, (z - A["flare_from"]) / (H - A["flare_from"]))
    return t                    # a straight slant that starts with a kink (measured row by row on a photo)


def half_w(z):
    return A["shaft_half_w"] + (A["top_half_w"] - A["shaft_half_w"]) * flare(z)


def half_t(z):
    return A["shaft_half_t"] + (A["top_half_t"] - A["shaft_half_t"]) * flare(z)


T_TILE = half_t(4.18) - 0.12
T_NICHE = A["shaft_half_t"] - A["niche_depth"]


class Slab:
    """A void between two straight edges: at height z it covers s from lo(z) to hi(z)."""

    def __init__(self, z0, z1, lo0, lo1, hi0, hi1, back, kind):
        self.z0, self.z1, self.back, self.kind = z0, z1, back, kind
        self.lo, self.hi = (lo0, lo1), (hi0, hi1)

    def at(self, z):
        t = (z - self.z0) / (self.z1 - self.z0)
        return (self.lo[0] + (self.lo[1] - self.lo[0]) * t, self.hi[0] + (self.hi[1] - self.hi[0]) * t)


def voids(lod):
    out = [Slab(Z_BELOW, A["spring"], -JAMB, -JAMB, JAMB, JAMB, None, "open"),
           Slab(A["spring"], A["head_z"], -JAMB, -HEAD, JAMB, HEAD, None, "open")]
    n = 8 if lod == 0 else 3
    for a, b in (A["niche_l"], A["niche_r"]):
        c, r = (a + b) / 2, (b - a) / 2
        zs = A["niche_z"][1] - r
        out.append(Slab(A["niche_z"][0], zs, a, a, b, b, T_NICHE, "niche"))
        for k in range(n):
            t0, t1 = math.pi / 2 * k / n, math.pi / 2 * (k + 1) / n
            out.append(Slab(zs + r * math.sin(t0), zs + r * math.sin(t1), c - r * math.cos(t0), c - r * math.cos(t1),
                            c + r * math.cos(t0), c + r * math.cos(t1), T_NICHE, "niche"))
    if ARCH_RECESS != "plain":
        for z0, z1, lo, hi in ROWS:
            out.append(Slab(z0, z1, lo, lo, hi, hi, T_TILE, "tile"))
    if ARCH_RECESS == "full":
        out.append(Slab(5.97, 6.14, -0.31, -0.31, 0.35, 0.35, T_TILE, "tile"))
    return out


def teeth():
    """Plaster that hangs into the recess beside the middle: (z0, z1, lo0, lo1, hi0, hi1)."""
    if ARCH_RECESS != "full":
        return []
    return [(5.50, 5.97, -0.80, -0.80, -0.43, -0.31), (5.55, 5.95, 0.27, 0.15, 0.70, 0.70), (5.95, 5.97, 0.35, 0.35, 0.70, 0.70)]


def spans(z0, z1, vs, solid):
    """Voids in the band z0..z1 as trapezoids [(lo at z0, lo at z1, hi at z0, hi at z1, slab)], left to right, with
    the opening cut out of the recess and the teeth cut out of both."""
    out = []
    for v in vs:
        if v.z0 <= z0 + 1e-6 and v.z1 >= z1 - 1e-6:
            a, b = v.at(z0), v.at(z1)
            out.append([a[0], b[0], a[1], b[1], v])
    cut = [s for s in out if s[4].kind == "open"]
    cut += [[p[2] + (p[3] - p[2]) * (z0 - p[0]) / (p[1] - p[0]), p[2] + (p[3] - p[2]) * (z1 - p[0]) / (p[1] - p[0]),
             p[4] + (p[5] - p[4]) * (z0 - p[0]) / (p[1] - p[0]), p[4] + (p[5] - p[4]) * (z1 - p[0]) / (p[1] - p[0]), None]
            for p in solid if p[0] <= z0 + 1e-6 and p[1] >= z1 - 1e-6]
    res = [s for s in out if s[4].kind == "open"]
    for s in out:
        if s[4].kind == "open":
            continue
        pieces = [s]
        for c in cut:
            nxt = []
            for p in pieces:
                if c[2] <= p[0] + 1e-6 and c[3] <= p[1] + 1e-6 or c[0] >= p[2] - 1e-6 and c[1] >= p[3] - 1e-6:
                    nxt.append(p)
                    continue
                if c[0] > p[0] + 1e-6 or c[1] > p[1] + 1e-6:
                    nxt.append([p[0], p[1], c[0], c[1], p[4]])
                if c[2] < p[2] - 1e-6 or c[3] < p[3] - 1e-6:
                    nxt.append([c[2], c[3], p[2], p[3], p[4]])
            pieces = nxt
        res += pieces
    return sorted(res, key=lambda s: s[0] + s[1])


def minus(a, b):
    """Interval list a minus interval list b."""
    out = []
    for lo, hi in a:
        cur = [(lo, hi)]
        for x, y in b:
            cur = [q for p in cur for q in ((p[0], min(p[1], x)), (max(p[0], y), p[1])) if q[1] - q[0] > 1e-5]
        out += cur
    return out


def face(m, lod, side):
    """One long face. side = -1: the west face, +1: the east face."""
    def P(s, z, t):
        return (side * t, side * s, z)

    n3 = (float(side), 0.0, 0.0)
    vs, solid = voids(lod), teeth()
    zs = {0.0, H - 0.08, A["flare_from"], T_NICHE * 0 + 0.28}
    for v in vs:
        zs |= {v.z0, v.z1}
    for p in solid:
        zs |= {p[0], p[1]}
    zs = sorted(z for z in zs if Z_BELOW <= z <= H - 0.08 + 1e-9)
    zs = [z for i, z in enumerate(zs) if i == 0 or z - zs[i - 1] > 0.004] if lod else zs
    bands = []
    for z0, z1 in zip(zs, zs[1:]):
        if z1 - z0 < 1e-5:
            continue
        sp = spans(z0, z1, vs, solid)
        bands.append((z0, z1, sp))
        t0, t1 = half_t(z0), half_t(z1)
        lo0, lo1 = -half_w(z0), -half_w(z1)
        for s in sp + [[half_w(z0), half_w(z1), 0, 0, None]]:
            m.poly([P(lo0, z0, t0), P(s[0], z0, t0), P(s[1], z1, t1), P(lo1, z1, t1)], "plaster", n3)
            lo0, lo1 = s[2], s[3]
        for a0, a1, b0, b1, v in sp:
            if v.kind == "open":
                continue
            back = v.back
            if v.kind == "tile":
                uv = [(x / 1.0 / 2.0, z / 2.11) for x, z in ((a0, z0), (b0, z0), (b1, z1), (a1, z1))]
                m.poly([P(a0, z0, back), P(b0, z0, back), P(b1, z1, back), P(a1, z1, back)], "green_tile", n3, uv=uv)
            else:
                rng = A["niche_l"] if a0 < 0 else A["niche_r"]
                nm = ("west" if side < 0 else "east") + ("_l" if a0 < 0 else "_r")
                uv = [surfaces.mural_uv(nm, (x - rng[0]) / (rng[1] - rng[0]), (z - A["niche_z"][0]) / (A["niche_z"][1] - A["niche_z"][0]))
                      for x, z in ((a0, z0), (b0, z0), (b1, z1), (a1, z1))]
                m.poly([P(a0, z0, back), P(b0, z0, back), P(b1, z1, back), P(a1, z1, back)], "mosaic", n3, uv=uv)
            open_edges = [(s[0], s[1]) for s in sp if s[4].kind == "open"] + [(s[2], s[3]) for s in sp if s[4].kind == "open"]
            for (e0, e1, sgn) in ((a0, a1, 1.0), (b0, b1, -1.0)):
                if any(abs(e0 - o[0]) < 1e-4 and abs(e1 - o[1]) < 1e-4 for o in open_edges):
                    continue                                    # the recess runs out into the opening
                m.poly([P(e0, z0, back), P(e1, z1, back), P(e1, z1, t1), P(e0, z0, t0)], "plaster", (0.0, side * sgn, 0.0))
    # ledges and soffits where a recess starts or stops
    for (z0, z1, lo), (z2, z3, up) in zip(bands, bands[1:]):
        t = half_t(z1)
        for kind, back in (("tile", T_TILE), ("niche", T_NICHE)):
            below = [(s[1], s[3]) for s in lo if s[4].kind == kind and s[3] - s[1] > 1e-5]
            above = [(s[0], s[2]) for s in up if s[4].kind == kind and s[2] - s[0] > 1e-5]
            openb = [(s[1], s[3]) for s in lo if s[4].kind == "open"]
            for a, b in minus(minus(above, below), openb):
                m.poly([P(a, z1, back), P(b, z1, back), P(b, z1, t), P(a, z1, t)], "plaster", (0, 0, 1))
            for a, b in minus(below, above):
                m.poly([P(a, z1, back), P(b, z1, back), P(b, z1, t), P(a, z1, t)], "plaster", (0, 0, -1))


def opening(m, lod):
    """The passage: two jambs, two slopes, the flat soffit."""
    zs = [Z_BELOW, 0.40, A["spring"]]
    T = half_t(0)
    L = 2 * T
    for sgn in (-1.0, 1.0):                      # +1 = the north jamb (v > 0)
        v = sgn * JAMB
        nrm = (0.0, -sgn, 0.0)
        for z0, z1 in zip(zs, zs[1:]):
            if sgn > 0 and z0 > 0.3:             # calm blue-grey mosaic on the north side
                q = [(-T, z0), (T, z0), (T, z1), (-T, z1)]
                run = 4.60
                uv = [surfaces.mural_uv("jamb", (z - 0.40) / run, (u + T) / L) for u, z in q]
                m.poly([(u, v, z) for u, z in q], "mosaic", nrm, uv=uv)
            else:
                m.poly([(-T, v, z0), (T, v, z0), (T, v, z1), (-T, v, z1)], "plaster", nrm)
        # slope; above z 4.18 the green recess has eaten into its two edges
        def at(z):
            t = (z - A["spring"]) / (A["head_z"] - A["spring"])
            return JAMB + (HEAD - JAMB) * t
        zz = [A["spring"], A["flare_from"], 4.18, A["head_z"]]
        for z0, z1 in zip(zz, zz[1:]):
            d = 0.0 if z0 < 4.17 or ARCH_RECESS == "plain" else 1.0
            t0 = T_TILE if d else half_t(z0)
            t1 = T_TILE if d else half_t(z1)
            q = [(-t0, sgn * at(z0), z0), (t0, sgn * at(z0), z0), (t1, sgn * at(z1), z1), (-t1, sgn * at(z1), z1)]
            l0 = math.hypot(at(z0) - JAMB, z0 - A["spring"])
            l1 = math.hypot(at(z1) - JAMB, z1 - A["spring"])
            hint = (0.0, -sgn, -1.0)
            if sgn > 0:
                uv = [surfaces.mural_uv("jamb", (A["spring"] - 0.40 + l) / 4.60, (p[0] + T) / L) for p, l in zip(q, (l0, l0, l1, l1))]
                m.poly(q, "mosaic", hint, uv=[(min(a, 0.996), max(0.644, min(0.996, b))) for a, b in uv])
            else:
                m.poly(q, "green_tile", hint, uv=[(p[0] / 2.0, l / 2.11) for p, l in zip(q, (l0, l0, l1, l1))])
    t = T_TILE if ARCH_RECESS != "plain" else half_t(A["head_z"])
    m.poly([(-t, -HEAD, A["head_z"]), (t, -HEAD, A["head_z"]), (t, HEAD, A["head_z"]), (-t, HEAD, A["head_z"])], "green_tile", (0, 0, -1),
           uv=[(-t / 2, 0), (t / 2, 0), (t / 2, 0.3), (-t / 2, 0.3)])
    # bronze plaque on the south jamb
    v = -JAMB
    if lod == 0:
        m.box(-0.42, 0.42, v, v + 0.03, 1.05, 2.15, "bronze", skip="S")
        m.box(-0.38, 0.38, v + 0.03, v + 0.034, 1.09, 2.11, "plaque", skip="S")
    else:
        m.box(-0.42, 0.42, v, v + 0.03, 1.05, 2.15, "plaque", skip="S")


def ends_and_top(m, lod):
    zs = [Z_BELOW, A["flare_from"], H]
    for sgn in (-1.0, 1.0):
        for z0, z1 in zip(zs, zs[1:]):
            w0, w1, t0, t1 = half_w(z0), half_w(z1), half_t(z0), half_t(z1)
            m.poly([(-t0, sgn * w0, z0), (t0, sgn * w0, z0), (t1, sgn * w1, z1), (-t1, sgn * w1, z1)], "plaster", (0, sgn, 0))
    # the last 8 cm: two flat shoulders with a shallow notch between them (the faces stop at the notch floor)
    zt = H - 0.08
    w0, w1, t0, t1 = half_w(zt), half_w(H), half_t(zt), half_t(H)
    for sgn in (-1.0, 1.0):
        a = NOTCH[1]
        for side in (-1.0, 1.0):
            m.poly([(side * t0, sgn * a, zt), (side * t0, sgn * w0, zt), (side * t1, sgn * w1, H), (side * t1, sgn * a, H)], "plaster", (side, 0, 0))
        m.poly([(-t0, sgn * a, zt), (t0, sgn * a, zt), (t1, sgn * a, H), (-t1, sgn * a, H)], "plaster", (0, -sgn, 0))
        m.poly([(-t1, sgn * a, H), (t1, sgn * a, H), (t1, sgn * w1, H), (-t1, sgn * w1, H)], "plaster", (0, 0, 1))
    m.poly([(-t0, -NOTCH[1], zt), (t0, -NOTCH[1], zt), (t0, NOTCH[1], zt), (-t0, NOTCH[1], zt)], "plaster", (0, 0, 1))


def foot(m, sgn):
    """Flared plinth of one leg (sgn +1 = north)."""
    o, z = A["foot_out"], A["foot_z"]
    w, t = A["shaft_half_w"], A["shaft_half_t"]
    ins = 0.05
    top = [(-t, sgn * JAMB), (t, sgn * JAMB), (t, sgn * w), (-t, sgn * w)]
    bot = [(-t - o, sgn * (JAMB - ins)), (t + o, sgn * (JAMB - ins)), (t + o, sgn * (w + o)), (-t - o, sgn * (w + o))]
    c = (0.0, sgn * (JAMB + w) / 2)
    for i in range(4):
        a, b, p, q = top[i], top[(i + 1) % 4], bot[i], bot[(i + 1) % 4]
        hint = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1], 0.2)
        m.poly([(p[0], p[1], 0.05), (q[0], q[1], 0.05), (b[0], b[1], z), (a[0], a[1], z)], "plaster", hint)
        m.poly([(p[0], p[1], Z_BELOW), (q[0], q[1], Z_BELOW), (q[0], q[1], 0.05), (p[0], p[1], 0.05)], "plaster", hint)


def lights():
    """Small recessed lights in the flat green soffit: (u, v, z)."""
    return {"light_arch_%d" % (i + 1): (u, 0.0, A["head_z"] - 0.02) for i, u in enumerate((-0.55, 0.55))}


def build(lod):
    m = kit.Mesh("arch", lod)
    face(m, lod, -1)
    face(m, lod, +1)
    opening(m, lod)
    ends_and_top(m, lod)
    foot(m, +1)
    if lod == 1:
        foot(m, -1)                 # the full model's south footing is a file of its own (see footing())
        return m
    z = A["head_z"]
    for u in (-0.75, -0.25, 0.25, 0.75):
        for v in (-0.14, 0.14):
            m.lathe((u, v), [(0.045, z), (0.045, z - 0.012)][::-1], "steel", n=10)
            m.poly([(u + 0.045 * math.cos(kit.TAU * i / 10), v + 0.045 * math.sin(kit.TAU * i / 10), z - 0.012) for i in range(10)], "lens", (0, 0, -1))
    return m


def footing(lod):
    """The south leg's plinth. It is a prop of its own only because a prop can carry one collision outline."""
    m = kit.Mesh("arch_footing", lod)
    foot(m, -1)
    return m


# ------------------------------------------------------------------------------------------------------- plaza paving
def drape_disc(m, f, r0, r1, seg, rings, mat, lift, uv=None, hole=None):
    """Ring r0..r1 lying on the ground function f."""
    for i in range(rings):
        a, b = r0 + (r1 - r0) * i / rings, r0 + (r1 - r0) * (i + 1) / rings
        for j in range(seg):
            t0, t1 = kit.TAU * j / seg, kit.TAU * (j + 1) / seg
            q = [(a * math.cos(t0), a * math.sin(t0)), (b * math.cos(t0), b * math.sin(t0)),
                 (b * math.cos(t1), b * math.sin(t1)), (a * math.cos(t1), a * math.sin(t1))]
            if hole and all(hole(*p) for p in q):
                continue
            pts = [(x, y, f(x, y) + lift) for x, y in q]
            for tri in ((0, 1, 2), (0, 2, 3)):
                m.poly([pts[k] for k in tri], mat, (0, 0, 1), uv=[uv(*q[k]) for k in tri] if uv else None)


def skirt(m, ring, f, lift, mat, depth=0.35):
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        za, zb = f(*a) + lift, f(*b) + lift
        nrm = (b[1] - a[1], -(b[0] - a[0]), 0.0)
        m.poly([(a[0], a[1], za - depth), (b[0], b[1], zb - depth), (b[0], b[1], zb), (a[0], a[1], za)], mat, nrm)


def grid_patch(m, f, us, ws, mat, lift, scale, skip=None):
    """Draped grid over the lines us x ws. mat(i, j) -> material name; scale: texture repeat in meters."""
    for i in range(len(us) - 1):
        for j in range(len(ws) - 1):
            q = [(us[i], ws[j]), (us[i + 1], ws[j]), (us[i + 1], ws[j + 1]), (us[i], ws[j + 1])]
            if skip and all(skip(*p) for p in q):
                continue
            pts = [(x, y, f(x, y) + lift) for x, y in q]
            for tri in ((0, 1, 2), (0, 2, 3)):
                m.poly([pts[k] for k in tri], mat(i, j), (0, 0, 1), uv=[(q[k][0] / scale, q[k][1] / scale) for k in tri])


def lines(a, b, n, border=None):
    """n equal steps from a to b, with an extra line `border` inside each end."""
    if border is None:
        return [a + (b - a) * i / n for i in range(n + 1)]
    return [a] + [a + border + (b - a - 2 * border) * i / n for i in range(n + 1)] + [b]


def ring_of(us, ws):
    """Outline of a grid patch, counter-clockwise, with every line of the grid as a point."""
    return ([(u, ws[0]) for u in us[:-1]] + [(us[-1], w) for w in ws[:-1]] + [(u, ws[-1]) for u in us[:0:-1]]
            + [(us[0], w) for w in ws[:0:-1]])


LIFTS = (0.052, 0.060, 0.068)      # cream court, ochre circle, turquoise panel over the drawn ground (see kit.Ground.top)


def plaza(ground):
    """Ochre circle under the arch, turquoise panel round the fountain, cream court toward the paseo. Laid over the
    ground a few centimeters up, with skirts, because the ground itself belongs to another track."""
    f = ground.top(ARCH_POS)
    cu, cv = PANEL_C
    hu, hv = PANEL[0] / 2, PANEL[1] / 2
    BIG, SMALL = 7.2, 2.4                # repeat of the slab image: slabs of 0.9 m and of 0.3 m
    LC, LO, LP = LIFTS

    def in_panel(u, v):
        return abs(u - cu) < hu - 0.1 and abs(v - cv) < hv - 0.1

    def in_circle(u, v):
        return math.hypot(u, v) < PLAZA_R - 0.1

    def diag(u, v):                     # the ochre slabs lie diagonally
        return ((u - v) / math.sqrt(2) / SMALL, (u + v) / math.sqrt(2) / SMALL)

    def build_plaza(lod):
        seg, rings = (72, 7) if lod == 0 else (28, 3)
        m = kit.Mesh("paving_arch", lod)
        c0, c1, d0, d1 = COURT
        us, ws = lines(c0, c1, 14 if lod == 0 else 5, 0.2), lines(d0, d1, 18 if lod == 0 else 6, 0.2)
        nu, nw = len(us) - 2, len(ws) - 2
        grid_patch(m, f, us, ws, lambda i, j: "red_line" if i == 0 or j in (0, nw) else "slab_cream", LC, BIG,
                   skip=lambda u, v: in_panel(u, v) or in_circle(u, v))
        skirt(m, ring_of(us, ws), f, LC, "foot")
        drape_disc(m, f, 0.0, PLAZA_R, seg, rings, "slab_ochre", LO, uv=diag, hole=in_panel)
        drape_disc(m, f, PLAZA_R, PLAZA_R + 0.10, seg, 1, "red_line", LO, hole=in_panel)
        drape_disc(m, f, PLAZA_R + 0.10, PLAZA_R + 0.34, seg, 1, "blue_line", LO, hole=in_panel)
        R = PLAZA_R + 0.34
        skirt(m, [(R * math.cos(kit.TAU * j / seg), R * math.sin(kit.TAU * j / seg)) for j in range(seg)], f, LO, "foot")
        us, ws = lines(cu - hu, cu + hu, 6 if lod == 0 else 3, 0.22), lines(cv - hv, cv + hv, 7 if lod == 0 else 3, 0.22)
        nu, nw = len(us) - 2, len(ws) - 2
        grid_patch(m, f, us, ws, lambda i, j: "red_line" if i in (0, nu) or j in (0, nw) else "slab_turquoise", LP, BIG)
        skirt(m, ring_of(us, ws), f, LP, "red_line")
        return m
    return build_plaza


def collision(sgn):
    """Outline of one leg in game (x, z)."""
    o = A["foot_out"]
    t, a, b = A["shaft_half_t"] + o, JAMB, A["shaft_half_w"] + o
    ring = [(-t, sgn * a), (t, sgn * a), (t, sgn * b), (-t, sgn * b)]
    return kit_ring(ARCH_POS, ring)


def kit_ring(pos, ring):
    out = []
    for u, v in ring:
        x, y = kit.FRAME.grid_to_blender(u, v)
        out.append([round(pos[0] + x, 2), round(-(pos[1] + y), 2)])
    return out


def run():
    kit.scene.reset()
    lib = kit.library()
    surfaces.add_arch(lib)
    surfaces.add_paving(lib)
    kit.emit("arch", build, lib, marks=lights(), max_tris=40000, max_bytes=1_500_000, lod1_tris=3000)
    kit.emit("arch_footing", footing, lib, max_tris=100)
    g = kit.Ground()
    kit.emit("arch_plaza", plaza(g), lib, max_tris=4000, lod1_tris=900)
    kit.save("arch")


def shots():
    z = 0.0
    kit.shots("arch", {
        "west": ((-15.5, 0.6, 1.7), (0, 0, 3.0), 35), "west_left": ((-9.5, 8.5, 1.7), (0, 0, 3.0), 30),
        "east": ((14.0, -1.0, 1.7), (0, 0, 3.1), 35), "south": ((-3.0, -14.0, 1.7), (0, 0, 3.0), 35),
        "inside": ((-4.0, -0.4, 1.6), (0.3, 0.5, 2.7), 24)}, sun=(48.0, 235.0), ground_z=z)
