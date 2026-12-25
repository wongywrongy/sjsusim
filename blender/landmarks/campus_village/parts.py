"""Small site parts shared by the four halls: lettering, railings, awnings, columns, doors, vents."""
import math

import tex
from kit import C, mul, rnd


# ---------------------------------------------------------------------------------------------------- lettering
def _arc(cx, cy, rx, ry, a0, a1, n=7):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


X = 0.66          # x-height
_B = _arc(.26, X / 2, .22, X / 2, 0, 360, 10)          # lower-case bowl
# our own single-stroke letters: (advance, strokes) in cap heights
GLYPH = {
    " ": (.36, []), "/": (.42, [[(0, -.08), (.34, 1.04)]]), ".": (.2, [[(.04, 0), (.04, .1)]]),
    "A": (.78, [[(0, 0), (.34, 1), (.68, 0)], [(.12, .34), (.56, .34)]]),
    "B": (.70, [[(0, 0), (0, 1), (.3, 1)] + _arc(.3, .76, .24, .24, 90, -90, 5) + [(0, .52)], [(.3, .52)] + _arc(.32, .26, .28, .26, 90, -90, 5) + [(0, 0)]]),
    "C": (.80, [_arc(.42, .5, .40, .5, 48, 312, 9)]),
    "F": (.60, [[(0, 0), (0, 1), (.52, 1)], [(0, .54), (.42, .54)]]),
    "H": (.78, [[(0, 0), (0, 1)], [(.64, 0), (.64, 1)], [(0, .52), (.64, .52)]]),
    "J": (.56, [[(.42, 1), (.42, .25)] + _arc(.2, .25, .22, .25, 0, -160, 5)]),
    "R": (.72, [[(0, 0), (0, 1), (.3, 1)] + _arc(.3, .74, .28, .26, 90, -90, 5) + [(0, .48)], [(.3, .48), (.62, 0)]]),
    "S": (.68, [_arc(.3, .75, .27, .25, 40, 270, 6) + _arc(.3, .25, .29, .25, 90, -140, 6)]),
    "U": (.78, [[(0, 1), (0, .3)] + _arc(.32, .3, .32, .3, 180, 360, 6) + [(.64, 1)]]),
    "V": (.74, [[(0, 1), (.33, 0), (.66, 1)]]),
    "2": (.66, [_arc(.29, .71, .27, .29, 165, -30, 6) + [(0, 0), (.58, 0)]]),
    "a": (.62, [_B, [(.48, X), (.48, 0)]]), "b": (.62, [_arc(.26, X / 2, .22, X / 2, 0, 360, 10), [(.04, 0), (.04, 1)]]),
    "c": (.54, [_arc(.26, X / 2, .24, X / 2, 50, 310, 7)]), "d": (.62, [_B, [(.48, 1), (.48, 0)]]),
    "e": (.60, [[(.03, X / 2), (.48, X / 2)] + _arc(.26, X / 2, .22, X / 2, 0, 310, 8)]),
    "f": (.40, [_arc(.28, .8, .16, .2, 80, 180, 3) + [(.12, 0)], [(0, X), (.32, X)]]),
    "g": (.62, [_B, [(.48, X), (.48, -.08)] + _arc(.26, -.08, .22, .2, 0, -150, 4)]),
    "i": (.24, [[(.06, 0), (.06, X)], [(.06, .84), (.06, .95)]]), "l": (.24, [[(.06, 0), (.06, 1)]]),
    "m": (.92, [[(.04, 0), (.04, X)], [(.04, .4)] + _arc(.22, .42, .18, .24, 180, 0, 4) + [(.40, 0)], [(.40, .4)] + _arc(.58, .42, .18, .24, 180, 0, 4) + [(.76, 0)]]),
    "n": (.60, [[(.04, 0), (.04, X)], [(.04, .4)] + _arc(.25, .42, .21, .24, 180, 0, 5) + [(.46, 0)]]),
    "o": (.60, [_B]), "p": (.62, [_B, [(.04, X), (.04, -.28)]]),
    "r": (.40, [[(.04, 0), (.04, X)], [(.04, .4)] + _arc(.24, .42, .20, .24, 180, 70, 3)]),
    "s": (.50, [_arc(.23, X * .75, .19, X * .25, 40, 270, 4) + _arc(.23, X * .25, .20, X * .25, 90, -140, 4)]),
    "t": (.40, [[(.14, .9), (.14, .12), (.32, 0)], [(0, X), (.32, X)]]),
    "u": (.60, [[(.04, X), (.04, .24)] + _arc(.25, .24, .21, .24, 180, 360, 5) + [(.46, X)], [(.46, .3), (.46, 0)]]),
    "v": (.54, [[(0, X), (.23, 0), (.46, X)]]), "y": (.54, [[(0, X), (.23, 0)], [(.46, X), (.12, -.28)]]),
}


def text(w, s, z, h, string, col, stroke=0.13, out=0.045, center=False, space=0.06, fit=None, shade=True):
    """Raised letters on a wall, baseline z, cap height h, starting at s (or centred there). fit: longest line allowed."""
    k = w.k
    if k.lod:
        return
    t, k.tag = k.tag, "letters"
    W = sum(GLYPH[c][0] + space for c in string) * h
    if fit and W > fit:
        h, W = h * fit / W, fit
    x = s - W / 2 if center else s
    b = stroke * h / 2
    for c in string:
        adv, strokes = GLYPH[c]
        for line in strokes:
            q = [(x + p[0] * h, z + p[1] * h) for p in line]
            for (x0, y0), (x1, y1) in zip(q, q[1:]):
                l = math.dist((x0, y0), (x1, y1))
                if l < 1e-4:
                    continue
                dx, dy = (x1 - x0) / l, (y1 - y0) / l
                e = b * 0.4
                p = [(x0 - dx * e + dy * b, y0 - dy * e - dx * b), (x1 + dx * e + dy * b, y1 + dy * e - dx * b), (x1 + dx * e - dy * b, y1 + dy * e + dx * b), (x0 - dx * e - dy * b, y0 - dy * e + dx * b)]
                k.face("paint", [w.P(a, c2, out) for a, c2 in p], None, col)
                if shade:                                            # the shadowed underside of a raised letter
                    k.face("paint", [w.P(a + 0.016, c2 - 0.028, out * 0.42) for a, c2 in p], None, C["dark"])
        x += (adv + space) * h
    k.tag = t


# ---------------------------------------------------------------------------------------------------- metalwork
def railing(k, pts, h=1.07, pitch=0.13, col=None, post=1.8, small=False):
    """Picket railing along 3D points (walking surface). Thin, dark, no back faces wasted."""
    if k.lod:
        return
    t, k.tag = k.tag, "railing"
    col = col or C["black"]
    first = True
    for a, b in zip(pts, pts[1:]):
        L = math.dist(a[:2], b[:2])
        if L < 1e-3:
            continue
        up = lambda f, z: (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f + z)
        k.tube(up(0, h), up(1, h), 0.028, col, 5)
        k.tube(up(0, 0.10), up(1, 0.10), 0.016, col, 4)
        if not small:
            k.tube(up(0, h - 0.13), up(1, h - 0.13), 0.013, col, 4)
        n = max(1, int(round(L / post)))
        for i in range(0 if first else 1, n + 1):              # a corner post belongs to the segment that ends there
            k.tube(up(i / n, 0), up(i / n, h), 0.024, col, 4)
        first = False
        m = max(1, int(round(L / pitch)))
        for i in range(1, m):
            k.tube(up(i / m, 0.10), up(i / m, h - (0.13 if not small else 0)), 0.008, col, 3)
    k.tag = t


def awning(w, s0, s1, z, d=1.2, rise=0.75, valance=0.22, col=None, out=0.0):
    """Canvas awning: z is the underside of the valance."""
    k = w.k
    t, k.tag = k.tag, "awning"
    c = col or C["awning"]
    P = w.P
    lo, hi = z + valance, z + valance + rise
    k.face("paint", [P(s0, lo, out + d), P(s1, lo, out + d), P(s1, hi, out + 0.02), P(s0, hi, out + 0.02)], None, c)
    k.face("paint", [P(s0, z, out + d), P(s1, z, out + d), P(s1, lo, out + d), P(s0, lo, out + d)], None, mul(c, 0.9))
    if not k.lod:
        k.face("paint", [P(s0, z, out + 0.02), P(s0, z, out + d), P(s0, lo, out + d), P(s0, hi, out + 0.02)], None, mul(c, 0.92))
        k.face("paint", [P(s1, z, out + d), P(s1, z, out + 0.02), P(s1, hi, out + 0.02), P(s1, lo, out + d)], None, mul(c, 0.92))
        k.face("paint", [P(s0, lo - 0.02, out + 0.02), P(s1, lo - 0.02, out + 0.02), P(s1, lo - 0.02, out + d - 0.02), P(s0, lo - 0.02, out + d - 0.02)], None, mul(c, 0.55))
    k.tag = t


def column(k, u, v, z0, z1, a, col, mat="panel", base=0.0, cap=0.0, rot=None):
    """Square column, optionally with a base block and a cap; rot turns it (radians)."""
    if rot:
        c, s = math.cos(rot), math.sin(rot)
        R = [(u + c * x - s * y, v + s * x + c * y) for x, y in ((-a / 2, -a / 2), (a / 2, -a / 2), (a / 2, a / 2), (-a / 2, a / 2))]
        for i in range(4):
            p, q = R[i], R[(i + 1) % 4]
            f = [(*p, z0), (*q, z0), (*q, z1), (*p, z1)]
            k.face(mat, f, k.tuv(mat, f), col)
        return
    k.box(u - a / 2, u + a / 2, v - a / 2, v + a / 2, z0, z1, col, mat, skip="tb")
    if base and not k.lod:
        b = a / 2 + 0.05
        k.box(u - b, u + b, v - b, v + b, z0, z0 + base, col, mat, skip="b")
    if cap and not k.lod:
        b = a / 2 + 0.05
        k.box(u - b, u + b, v - b, v + b, z1 - cap, z1, col, mat, skip="")


def handles(w, c, z, out, gap=0.09, h=0.30, col=None):
    """Pair of pull handles either side of a door's meeting stile."""
    if w.k.lod:
        return
    col = col or C["metal"]
    for s in (c - gap, c + gap):
        w.boxs(s - 0.012, s + 0.012, z - h / 2, z + h / 2, out + 0.03, out + 0.055, col, skip="k")


def lamp(w, s, z, col=None):
    """Small wall light: a dark housing with a pale lens."""
    if w.k.lod:
        return
    t, w.k.tag = w.k.tag, "lamp"
    col = col or C["black"]
    w.boxs(s - 0.13, s + 0.13, z, z + 0.24, 0.0, 0.17, col, skip="kb")
    w.boxs(s - 0.10, s + 0.10, z - 0.03, z, 0.02, 0.15, (0.85, 0.82, 0.70), skip="kt")
    w.k.tag = t


def louvre(w, s0, s1, z0, z1, n=6, depth=0.08, col=None, out=0.0):
    """Louvred vent set into nothing: a dark back with sloping blades, framed, standing 2 cm proud."""
    k = w.k
    col = col or C["metal"]
    if k.lod:
        w.quad("paint", s0, s1, z0, z1, out + 0.05, None, mul(col, 0.5))
        return
    t, k.tag = k.tag, "louvre"
    w.quad("paint", s0, s1, z0, z1, out + 0.02, None, mul(col, 0.18))
    for i in range(n):
        a = z0 + (z1 - z0) * i / n
        b = a + (z1 - z0) / n * 0.85
        k.face("paint", [w.P(s0, a, out + 0.02 + depth), w.P(s1, a, out + 0.02 + depth), w.P(s1, b, out + 0.03), w.P(s0, b, out + 0.03)], None, col)
    for a, b, c, d in ((s0 - 0.04, s0, z0, z1), (s1, s1 + 0.04, z0, z1), (s0 - 0.04, s1 + 0.04, z0 - 0.04, z0), (s0 - 0.04, s1 + 0.04, z1, z1 + 0.04)):
        w.boxs(a, b, c, d, out, out + 0.03 + depth, col, skip="k")
    k.tag = t


def hvac(k, u, v, z, a, b, h, seed=0):
    """Rooftop unit: casing, darker louvre bands, a round fan on top."""
    t, k.tag = k.tag, "roof plant"
    c = mul(C["metal"], 0.85 + 0.25 * rnd("hvac", seed, round(u, 1)))
    k.box(u - a / 2, u + a / 2, v - b / 2, v + b / 2, z, z + h, c, skip="b")
    if not k.lod:
        for y in (0.25, 0.5):
            k.box(u - a / 2 - 0.02, u + a / 2 + 0.02, v - b / 2 - 0.02, v + b / 2 + 0.02, z + h * y, z + h * (y + 0.14), mul(c, 0.45), skip="tb")
        r = min(a, b) * 0.32
        n = 10
        ring = [(u + r * math.cos(2 * math.pi * i / n), v + r * math.sin(2 * math.pi * i / n), z + h + 0.12) for i in range(n)]
        k.tube((u, v, z + h - 0.01), (u, v, z + h + 0.12), r, mul(c, 0.7), n)
        k.face("paint", ring, None, mul(c, 0.25))
    k.tag = t


def duct(k, pts, a, h, z, col=None, deck=None):
    """Rectangular duct along plan points, standing on short legs; deck = the roof they stand on."""
    t, k.tag = k.tag, "roof plant"
    col = col or C["metal"]
    if deck is not None:
        for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
            m = max(1, int(round(math.dist((u0, v0), (u1, v1)) / 2.4)))
            for i in range(m + 1):
                f = 0.06 + 0.88 * i / m
                u, v = u0 + (u1 - u0) * f, v0 + (v1 - v0) * f
                k.box(u - 0.05, u + 0.05, v - 0.05, v + 0.05, deck, z, mul(col, 0.6), skip="tb")
    for (u0, v0), (u1, v1) in zip(pts, pts[1:]):
        if abs(u1 - u0) > abs(v1 - v0):
            k.box(min(u0, u1) - a / 2, max(u0, u1) + a / 2, v0 - a / 2, v0 + a / 2, z, z + h, col)
        else:
            k.box(u0 - a / 2, u0 + a / 2, min(v0, v1) - a / 2, max(v0, v1) + a / 2, z, z + h, col)
    k.tag = t


# ---------------------------------------------------------------------------------------------------- entrances
def canopy(w, s0, s1, z, d=1.25, h=0.24, col="awning", top=None, rods=True, out=0.0):
    """Flat steel canopy hung on rods: dark fascia, pale top. z is its underside."""
    k = w.k
    t, k.tag = k.tag, "canopy"
    c = C[col]
    w.boxs(s0, s1, z, z + h, out, out + d, c, skip="kt" if not k.lod else "ktlrb")
    w.quad_top(s0, s1, z + h, out, out + d, top or C["cream"])
    if rods and not k.lod:
        n = max(2, int(round((s1 - s0) / 2.6)) + 1)
        for i in range(n):
            s = s0 + 0.14 + (s1 - s0 - 0.28) * i / (n - 1)
            k.tube(w.P(s, z + h + 0.95, out), w.P(s, z + h, out + d - 0.14), 0.016, C["black"], 4)
    k.tag = t


def storefront(w, s0, s1, z0, z1, n, doors=(), out=0.0, depth=0.10, col="green", mat="glass", room=(0, 1, 2, 3), transom=2.45, bar=0.06, key="sf", glow=1.0, grid=0):
    """Glazed wall of n panels. doors: indices of the left panel of each pair of doors. mat 'glass' looks into a modelled
    room, 'rooms' puts lounge cards behind the panes."""
    k = w.k
    t, k.tag = k.tag, "storefront"
    c = C[col]
    o0, o1 = out - depth, out
    og = out - depth * 0.55
    p = (s1 - s0) / n
    leaf = {i for d in doors for i in (d, d + 1)}
    if mat == "glass" and not k.lod:
        w.quad("glass", s0, s1, z0 + 0.02, z1, og, None, (0.10, 0.14, 0.14))
    else:
        m = max(1, int(round((s1 - s0) / 2.6)))
        for i in range(m):
            a, b = s0 + (s1 - s0) * i / m, s0 + (s1 - s0) * (i + 1) / m
            u0, v0, u1, v1 = tex.room_uv("S", room[int(rnd(w.key, key, i) * len(room))])
            g = glow * (0.9 + 0.3 * rnd(w.key, key, i, "g"))
            w.quad("rooms", a, b, z0, z1, og, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (g, g, g))
    if k.lod:
        k.tag = t
        return
    zt = min(z0 + transom, z1 - 0.12)
    w.boxs(s0, s1, z1 - 0.10, z1, o0, o1, c, skip="klr")
    w.boxs(s0, s1, zt, zt + 0.07, o0, o1, c, skip="klr")
    for i in range(n + 1):
        s = s0 + p * i
        a, b = max(s0, s - bar / 2), min(s1, s + bar / 2)
        w.boxs(a, b, z0, z1, o0, o1 + 0.012, c, skip="ktb")
    run = [i for i in range(n) if i not in leaf]
    for i in run:
        w.boxs(s0 + p * i, s0 + p * (i + 1), z0, z0 + 0.14, o0, o1, c, skip="kblr")
        for j in range(1, grid):
            y = z0 + 0.14 + (zt - z0 - 0.14) * j / grid
            w.boxs(s0 + p * i, s0 + p * (i + 1), y - 0.02, y + 0.02, og, o1 - 0.01, c, skip="klr")
    for d in doors:
        for j in (0, 1):
            a, b = s0 + p * (d + j) + bar / 2 + 0.01, s0 + p * (d + j + 1) - bar / 2 - 0.01
            for x0, x1, y0, y1 in ((a, a + 0.085, z0 + 0.02, zt), (b - 0.085, b, z0 + 0.02, zt)):
                w.boxs(x0, x1, y0, y1, og, o1 - 0.015, c, skip="ktb")
            for y0, y1 in ((z0 + 0.02, z0 + 0.25), (zt - 0.10, zt)):
                w.boxs(a + 0.085, b - 0.085, y0, y1, og, o1 - 0.015, c, skip="klr")
        handles(w, s0 + p * (d + 1), z0 + 1.05, o1 - 0.02, 0.10, 0.42)
    k.tag = t


def lantern(w, s, z, h=0.95, a=0.30, out=0.0):
    """Tall pier light: pale lens in a dark cage."""
    k = w.k
    if k.lod:
        return
    t, k.tag = k.tag, "lamp"
    w.boxs(s - a / 2 + 0.02, s + a / 2 - 0.02, z, z + h, out + 0.02, out + 0.17, (0.80, 0.78, 0.68), skip="ktb")
    for y, d in ((z - 0.06, 0.08), (z + h * 0.5 - 0.015, 0.03), (z + h - 0.02, 0.08)):
        w.boxs(s - a / 2 - 0.02, s + a / 2 + 0.02, y, y + d, out, out + 0.20, C["black"], skip="k")
    for x in (s - a / 2, s, s + a / 2):
        w.boxs(x - 0.02, x + 0.02, z, z + h, out, out + 0.19, C["black"], skip="ktb")
    k.tag = t


def rosette(w, s, z, r, col, out=0.0, n=8):
    """Round star-like flower of cut metal on a railing: an outer and an inner ring of petals and a button, seen from both sides."""
    k = w.k
    if k.lod:
        return
    t, k.tag = k.tag, "railing"
    Q = lambda a, q, o: w.P(s + q * math.cos(a), z + q * math.sin(a), out + o)
    d = math.pi / n
    for r0, r1, turn, o, c in ((0.50, 1.0, 0.0, 0.0, 1.0), (0.14, 0.58, d, 0.022, 0.92)):
        for i in range(n):
            a = 2 * d * i + turn
            f = [Q(a, r * r0, o), Q(a - 0.46 * d, r * (r0 + 0.70 * (r1 - r0)), o), Q(a, r * r1, o), Q(a + 0.46 * d, r * (r0 + 0.70 * (r1 - r0)), o)]
            k.face("paint", f, None, tuple(x * c for x in col))
            if o == 0.0:
                k.face("paint", [Q(a, r * r0, -0.012), Q(a + 0.46 * d, r * (r0 + 0.70 * (r1 - r0)), -0.012), Q(a, r * r1, -0.012), Q(a - 0.46 * d, r * (r0 + 0.70 * (r1 - r0)), -0.012)], None, tuple(x * c for x in col))
    k.face("paint", [Q(2 * math.pi * i / 6, r * 0.13, 0.034) for i in range(6)], None, tuple(x * 0.7 for x in col))
    k.tag = t
