"""Joe West Hall (OSM w25774755): two stepped towers under one roof slab. Grid frame of its footprint, world heights, symmetric about
v = 0. Plan, heights and window boxes are measured from lidar; items marked (guess) were only seen in photographs or not at all."""
from kit import FE, FW, Fr, _offset, lin, rect, text_width, tone

BASE = -0.93
LOW = -2.4
WALL, BOX, PINK, SOFFIT, ROOF = "#e2d4cc", "#ece1d3", "#b5968a", "#cdb9ac", "#c9c8c3"
FRAME, WHITE, YELLOW, BLUE, PAVE = "#6b625d", "#e9e8e3", "#e3bf55", "#2c4a78", "#bcb4a9"
GLASS, GLASS_W = "#4b5661", "#5d7d96"
TOP, PITCH, FLOORS = 33.4, 2.6, 10                     # top of the highest window box = underside of the slab
YT, YR = 35.4, 34.3                                    # slab parapet, slab roof
MAIN = 3.45                                            # main floor: terraces, stair head
OPEN = 6.5                                             # the towers are open below this next to the middle
HOLES = [(7.6, 10.0), (-9.2, -7.0)]                    # light wells in the slab, 5.1 < |v| < 7.1
HV = (5.1, 7.1)
STAIR_V = (-1.2, 3.6)
STAIR = [(9.3, 3.45), (12.5, 1.85), (14.0, 1.85), (16.2, 1.08)]
FLOOR_Z = [TOP - 2.45 - PITCH * i for i in range(FLOORS)]

# top outline of the northern half, from the middle of the east side to the middle of the west side
T = [(11.2, 0), (11.2, 16.85), (12.4, 16.85), (12.4, 21.5), (11.85, 21.5), (11.85, 25.75), (10.35, 25.75), (10.35, 30.2), (5.75, 30.2), (5.75, 26.1), (1.55, 26.1), (1.55, 23.7),
     (-8.15, 23.7), (-8.15, 26.05), (-12.75, 26.05), (-12.75, 21.5), (-14.1, 21.5), (-14.1, 16.85), (-13.5, 16.85), (-13.5, 11.85), (-10.9, 11.85), (-10.9, 0)]


def E(u, s):
    """Faces east; a = distance from the middle, in the half s = +1 (north) or -1 (south)."""
    return Fr((u, 0.0), (0.0, float(s)), (1.0, 0.0))


def W(u, s):
    return Fr((u, 0.0), (0.0, float(s)), (-1.0, 0.0))


def OUT(v, s):
    """Faces away from the middle; a = u."""
    return Fr((0.0, s * v), (1.0, 0.0), (0.0, float(s)))


def IN(v, s):
    return Fr((0.0, s * v), (1.0, 0.0), (0.0, float(-s)))


def ring(q, s):
    return q if s > 0 else [(u, -v) for u, v in q][::-1]


def shell(k, s):
    """Walls from the ground to the slab. (plane, a0, a1, lower end, colour)"""
    lo = LOW
    walls = [(E(10.25, s), 8.35, 16.85, OPEN, WALL), (E(12.4, s), 16.85, 21.5, lo, WALL), (E(11.85, s), 21.5, 25.75, lo, WALL), (E(10.35, s), 25.75, 30.2, lo, WALL),
             (OUT(30.2, s), 5.75, 10.35, lo, WALL), (OUT(26.1, s), 1.55, 5.75, lo, WALL), (OUT(26.05, s), -12.75, -8.15, lo, WALL), (OUT(25.75, s), 10.35, 11.85, lo, WALL),
             (OUT(21.5, s), 11.85, 12.4, lo, WALL), (OUT(21.5, s), -14.1, -12.75, lo, WALL), (OUT(21.55, s), -8.15, 1.55, lo, PINK),
             (IN(16.85, s), 10.25, 12.4, lo, WALL), (IN(16.85, s), -14.1, -13.5, lo, WALL), (IN(11.85, s), -13.5, -9.75, lo, WALL),
             (IN(8.35, s), 5.9, 10.25, OPEN, WALL), (IN(8.0, s), -9.75, -4.8, OPEN, WALL),
             (W(-12.75, s), 21.5, 26.05, lo, WALL), (W(-14.1, s), 16.85, 21.5, lo, WALL), (W(-13.5, s), 11.85, 16.85, lo, WALL), (W(-9.75, s), 8.0, 11.85, OPEN, WALL),
             (E(-8.15, s), 21.55, 26.05, lo, WALL), (W(1.55, s), 21.55, 26.1, lo, WALL), (W(5.75, s), 26.1, 30.2, lo, WALL),
             (E(5.9, s), 4.35, 8.35, OPEN, PINK), (E(7.25, s), 0.0, 4.35, OPEN, PINK), (OUT(4.35, s), 5.9, 7.25, OPEN, PINK), (W(-4.8, s), 4.15, 8.0, OPEN, PINK)]
    marks = [z - 0.35 for z in FLOOR_Z]
    for fr, a0, a1, z0, col in walls:
        foot = z0 == lo
        shade = lambda p, c=lin(col), f=foot: tone(c, (0.84 + 0.16 * min(1.0, max(0.0, (p[2] + 0.9) / 1.6))) if f else 1.0)
        with k.c(shade):
            if foot:
                k.quad(fr, a0, a1, z0, 0.7, "conc")
            k.joints(fr, a0, a1, 0.7 if foot else z0, TOP, "conc", at=marks, w=0.02, k=0.86)


def slab(k):
    """Roof slab: one deep fascia round both towers, its underside, four light wells, parapets, tower heads and lift core."""
    full = ring(T, -1)[:-1] + T[:-1]                       # (−10.9, 0) … south … (11.2, 0) … north … closed
    full = [p for i, p in enumerate(full) if p not in full[:i]]
    inner = _offset([full[-1]] + full + [full[0]], 0.3)[1:-1]
    n = len(full)
    with k.c(BOX, 0.98):
        for i in range(n):
            a, b, c, d = full[i], full[(i + 1) % n], inner[(i + 1) % n], inner[i]
            m = (b[1] - a[1], -(b[0] - a[0]), 0.0)
            k.poly([(*a, TOP), (*b, TOP), (*b, YT), (*a, YT)], "conc", m)
            k.poly([(*a, YT), (*b, YT), (*c, YT), (*d, YT)], "conc", (0, 0, 1))
            k.poly([(*d, YR), (*c, YR), (*c, YT), (*d, YT)], "conc", (-m[0], -m[1], 0.0))
    with k.c(ROOF):
        i0 = next(i for i, p in enumerate(inner) if p[1] > 8.35)
        seq = [p for p in inner[i0:] + inner[:i0] if p[1] > 8.35]
        for s in (1, -1):
            k.poly([(u, s * v, YR) for u, v in [(10.9, 8.35)] + seq + [(-10.6, 8.35)]], "conc", (0, 0, 1))
    for z, up, col, x0, x1 in ((YR, True, ROOF, -10.6, 10.9), (TOP, False, SOFFIT, -10.9, 11.2)):
        with k.c(col):
            us = [x0, HOLES[1][0], HOLES[1][1], HOLES[0][0], HOLES[0][1], x1]
            for s in (1, -1):
                r = lambda a, b, c, d: k.flat(rect(a, b, min(s * c, s * d), max(s * c, s * d)), z, up=up)
                r(x0, x1, 0.0, HV[0])
                r(x0, x1, HV[1], 8.35)
                for a, b in ((us[0], us[1]), (us[2], us[3]), (us[4], us[5])):
                    r(a, b, HV[0], HV[1])
    with k.c(SOFFIT):
        for s in (1, -1):
            for u0, u1, v0, v1 in ((10.25, 11.2, 8.35, 16.85), (-10.9, -9.75, 8.35, 11.85), (-8.15, 1.55, 21.55, 23.7)):
                k.flat(rect(u0, u1, min(s * v0, s * v1), max(s * v0, s * v1)), TOP, up=False)
    with k.c(BOX, 0.95):
        for s in (1, -1):
            for u0, u1 in HOLES:
                for fr, a0, a1 in ((E(u0, s), *HV), (W(u1, s), *HV), (OUT(HV[0], s), u0, u1), (IN(HV[1], s), u0, u1)):
                    k.quad(fr, a0, a1, TOP, YR + 0.25, "conc")
        for s in (1, -1):                                   # tower heads: outer faces start on the parapet, inner ones on the roof
            for u0, u1, v0, v1, z, outer in ((7.7, 12.4, 16.85, 21.5, 37.55, "EIO"), (-13.5, -9.6, 11.85, 17.0, 37.55, "WI"), (1.65, 4.5, 16.9, 21.3, 36.85, "")):
                for fr, a0, a1, f in ((E(u1, s), v0, v1, "E"), (W(u0, s), v0, v1, "W"), (OUT(v1, s), u0, u1, "O"), (IN(v0, s), u0, u1, "I")):
                    k.quad(fr, a0, a1, YT if f in outer else YR, z, "conc")
                k.flat(rect(u0, u1, min(s * v0, s * v1), max(s * v0, s * v1)), z)
            for u0, u1, v0, v1 in ((-12.75, -8.15, 21.5, 26.05), (5.75, 10.35, 25.75, 30.2)):      # raised parapets of the corners
                t, z = 0.3, 36.3
                for fr, a0, a1 in ((E(u1, s), v0, v1), (W(u0, s), v0, v1), (OUT(v1, s), u0, u1), (IN(v0, s), u0, u1)):
                    k.bar(fr, a0, a1, YT - 0.01, z, -t, 0.0, "conc", skip="LRB")
        k.box(-8.0, 7.2, -3.85, 3.85, YR, 39.1, "conc", skip="B")
    if not k.lod:
        with k.c("#a9adae"):
            for u0, u1, v0, v1, h in ((-3.5, -0.5, 8.5, 11.5, 1.3), (1.0, 3.6, -13.0, -10.2, 1.5), (-5.0, -2.6, -19.0, -16.4, 1.2)):
                k.box(u0, u1, v0, v1, YR, YR + h, "fit", skip="B")


def window(k, fr, a, zt, col, out=0.90, h=1.85, w=2.05, louvre=False):
    """A projecting concrete box with two tall panes set deep inside."""
    a0, a1, t, zb = a - w / 2, a + w / 2, 0.11, zt - h
    d, n, P = fr.d3(), fr.n3(), fr.P
    neg = lambda v: tuple(-x for x in v)
    drop = 0.22                                             # the underside falls towards the wall
    with k.c(col):
        for x, m in ((a0, neg(d)), (a1, d)):
            k.poly([P(x, zb - drop, 0), P(x, zb, out), P(x, zt - 0.05, out), P(x, zt, 0)], "conc", m)
        k.poly([P(a0, zt, 0), P(a1, zt, 0), P(a1, zt - 0.05, out), P(a0, zt - 0.05, out)], "conc", (0, 0, 1))
    with k.c(col, 0.92):
        k.poly([P(a0, zb - drop, 0), P(a1, zb - drop, 0), P(a1, zb, out), P(a0, zb, out)], "conc", (0, 0, -1))
    z0, z1 = zb + 0.24, zt - 0.17
    if k.lod:
        with k.c(col):
            k.quad(fr, a0, a1, zb, zt - 0.05, "conc", out)
        with k.c("#3c3f44" if louvre else GLASS):
            k.quad(fr, a0 + t, a1 - t, z0, z1, "glass", out + 0.02)
        return
    gl = out - 0.52
    holes = [(a0 + t, a - 0.07), (a + 0.07, a1 - t)]
    with k.c(col):
        k.quad(fr, a0, a1, zb, z0, "conc", out)
        k.quad(fr, a0, a1, z1, zt - 0.05, "conc", out)
        for p, q in ((a0, a0 + t), (a - 0.07, a + 0.07), (a1 - t, a1)):
            k.quad(fr, p, q, z0, z1, "conc", out)
    for p, q in holes:
        with k.c(col, 0.95):
            k.poly([P(p, z0, gl), P(q, z0, gl), P(q, z0, out), P(p, z0, out)], "conc", (0, 0, 1))
            k.poly([P(p, z1, gl), P(q, z1, gl), P(q, z1, out), P(p, z1, out)], "conc", (0, 0, -1))
            k.poly([P(p, z0, gl), P(p, z0, out), P(p, z1, out), P(p, z1, gl)], "conc", d)
            k.poly([P(q, z0, gl), P(q, z0, out), P(q, z1, out), P(q, z1, gl)], "conc", neg(d))
        if louvre:
            with k.c("#3f4144"):
                k.quad(fr, p, q, z0, z1, "fit", gl)
                for i in range(1, 8):
                    z = z0 + (z1 - z0) * i / 8
                    k.poly([P(p, z - 0.03, gl + 0.07), P(q, z - 0.03, gl + 0.07), P(q, z + 0.05, gl + 0.01), P(p, z + 0.05, gl + 0.01)], "fit", (n[0], n[1], 1.0))
            continue
        with k.c(GLASS):
            k.quad(fr, p, q, z0, z1, "glass", gl)
        with k.c(FRAME):
            for x, y in ((p, p + 0.045), (q - 0.045, q)):
                k.bar(fr, x, y, z0, z1, gl, gl + 0.05, "fit", skip="KTB")
            k.bar(fr, p, q, z1 - 0.045, z1, gl, gl + 0.045, "fit", skip="KLRT")
            k.bar(fr, p, q, z0, z0 + 0.05, gl, gl + 0.045, "fit", skip="KLRB")
        r = (int(zt * 37 + a * 113 + p * 71 + (3 if fr.n[0] > 0 else 11) * 17) * 7919) % 101 / 101.0
        if r < 0.55:                                        # blinds, some half down
            with k.c("#c9c2b2", 0.30 + 0.35 * r):
                k.quad(fr, p + 0.045, q - 0.045, z1 - (z1 - z0) * (0.25 + 1.3 * r if r < 0.5 else 0.97), z1 - 0.045, "fit", gl + 0.012)


def windows(k, s):
    tops = [TOP - PITCH * i for i in range(FLOORS)]
    for fr, a, low in ((E(10.35, s), 28.0, 1), (E(11.85, s), 23.5, 1), (E(12.4, s), 19.2, 1), (E(10.25, s), 14.75, 0), (E(10.25, s), 10.4, 0),
                       (W(-12.75, s), 23.8, 1), (W(-14.1, s), 19.2, 1), (W(-13.5, s), 14.6, 1), (W(-9.75, s), 10.1, 0), (OUT(26.1, s), 3.85, 1)):
        for zt in tops:
            window(k, fr, a, zt, BOX)
        if low:
            window(k, fr, a, 5.8, BOX, h=1.8)
            window(k, fr, a, 1.55, WALL, h=1.35, louvre=True)
    for a in (-6.2, -1.9):
        for zt in tops:
            window(k, OUT(21.55, s), a, zt, PINK, out=0.80)
    if s > 0:
        for zt in tops:
            window(k, FE(7.25), 0.0, zt, PINK, out=0.70)


def middle_upper(k, s):
    """Between the towers: balconies in the corners, the glazed bay on the west side."""
    for fr, back, a0, a1 in ((E(7.1, s), 1.2, 4.35, 8.35), (W(-6.1, s), 1.3, 4.15, 8.0)):
        for i, z in enumerate(FLOOR_Z):
            with k.c(PINK, 0.98):
                k.bar(fr, a0, a1, z - 0.28, z + 1.0, -0.14, 0.0, "conc", skip="LR")
            with k.c(PINK, 0.86):
                k.poly([fr.P(a0, z - 0.28, -0.14), fr.P(a1, z - 0.28, -0.14), fr.P(a1, z - 0.28, -back), fr.P(a0, z - 0.28, -back)], "conc", (0, 0, -1))
            if not k.lod:
                with k.c(PINK, 0.86):
                    k.poly([fr.P(a0, z, -0.14), fr.P(a1, z, -0.14), fr.P(a1, z, -back), fr.P(a0, z, -back)], "conc", (0, 0, 1))
                m = (a0 + a1) / 2
                k.glazing(fr, m - 0.85, m + 0.85, z + 0.02, z + 2.12, -back + 0.02, 2, (), GLASS, FRAME, deep=0.05)
    f = W(-8.2, s)                                          # half of the bay
    z0 = 7.2
    with k.c(PINK):
        k.quad(OUT(3.7, s), -8.2, -8.19, z0, TOP, "conc")
    with k.c(WALL):
        w = W(-9.75, s)
        k.quad(w, 3.7, 4.15, z0, TOP, "conc")
        k.quad(OUT(4.15, s), -9.75, -4.8, z0, TOP, "conc")
        k.quad(IN(3.7, s), -9.75, -8.2, z0, TOP, "conc")
        k.flat(rect(-9.75, -8.2, min(s * 3.7, s * 4.15), max(s * 3.7, s * 4.15)), z0, up=False)
    zs = [z0]
    for i in range(FLOORS):
        a = 8.2 + PITCH * i
        zs += [a, a + 1.52]
    with k.c(PINK):
        for a, b in zip(zs[::2], zs[1::2] + [TOP]):
            k.quad(f, 0.0, 3.7, a, b, "conc")
    for a, b in zip(zs[1::2], zs[2::2]):
        with k.c(GLASS_W):
            k.quad(f, 0.0, 3.7, a, b, "glass", -0.12)
        if not k.lod:
            with k.c(PINK, 0.9):
                k.poly([f.P(0, a, 0), f.P(3.7, a, 0), f.P(3.7, a, -0.12), f.P(0, a, -0.12)], "conc", (0, 0, 1))
                k.poly([f.P(0, b, 0), f.P(3.7, b, 0), f.P(3.7, b, -0.12), f.P(0, b, -0.12)], "conc", (0, 0, -1))
            with k.c("#9aa3a8"):
                for x in (0.03, 1.23, 2.45, 3.64):
                    k.bar(f, x - 0.03, x + 0.03, a, b, -0.12, -0.05, "fit", skip="KTB")
    with k.c(SOFFIT):
        k.flat(rect(-8.2, -4.8, min(0, s * 4.15), max(0, s * 4.15)), z0, up=False)


def balusters(k, pts, h=0.95, step=0.14):
    """White railing with thin uprights, along [(u, v, floor)]."""
    k.rail(pts, h=h, col=WHITE, mids=(0.10,), post=1.8, t=0.05)
    if k.lod:
        return
    with k.c(WHITE):
        for p, q in zip(pts, pts[1:]):
            l = ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5
            n = max(1, round(l / step))
            for i in range(1, n):
                x = [a + (b - a) * i / n for a, b in zip(p, q)]
                k.box(x[0] - 0.011, x[0] + 0.011, x[1] - 0.011, x[1] + 0.011, x[2] + 0.10, x[2] + h, "fit", skip="BT")


def lower(k, s):
    lo = LOW
    # east: arcade under the tower, wall set back behind piers
    with k.c(PINK, 0.95):
        k.joints(E(8.55, s), 8.35, 16.85, lo, OPEN, "conc", at=(2.9,), k=0.7)
        k.joints(W(-8.6, s), 8.0, 11.85, lo, OPEN, "conc", at=(2.9,), k=0.7)
    with k.c(SOFFIT):
        for u0, u1, v0, v1 in ((8.55, 10.25, 8.35, 16.85), (-9.75, -8.6, 8.0, 11.85)):
            k.flat(rect(u0, u1, min(s * v0, s * v1), max(s * v0, s * v1)), OPEN, up=False)
    with k.c(WALL):
        for u0, u1, v0, v1 in ((8.55, 10.25, 8.35, 8.80), (8.55, 10.25, 12.45, 12.95), (-9.75, -8.6, 8.0, 8.45)):
            k.box(u0, u1, min(s * v0, s * v1), max(s * v0, s * v1), lo, OPEN, "conc", skip="BT" + ("W" if u0 > 0 else "E"))
        k.quad(IN(8.35, s), 5.9, 8.55, lo, OPEN, "conc")
        k.quad(IN(8.0, s), -8.6, -4.8, lo, OPEN, "conc")
        k.quad(IN(16.85, s), 8.55, 10.25, lo, OPEN, "conc")          # ends of the two arcades
        k.quad(IN(11.85, s), -9.75, -8.6, lo, OPEN, "conc")
    for a0, a1 in ((9.3, 12.0), (13.4, 16.4)):
        k.glazing(E(8.55, s), a0, a1, 3.55, 5.95, 0.02, 3, (5.1,), GLASS, FRAME, deep=0.07)
        if not (s < 0 and a0 < 10):
            k.glazing(E(8.55, s), a0 + 0.4, a1 - 0.4, 0.45, 1.9, 0.02, 2, (), GLASS, FRAME, deep=0.07)
    k.glazing(W(-8.6, s), 9.0, 11.3, 3.55, 5.95, 0.02, 3, (5.1,), GLASS, FRAME, deep=0.07)
    # ends: lounge balcony in the recess
    f = OUT(21.55, s)
    e = OUT(23.7, s)
    with k.c(PINK, 1.05):
        for z0, z1 in ((2.62, MAIN), (6.95, 7.6)):
            k.bar(e, -8.15, 1.55, z0, z1, -2.15, 0.0, "conc", skip="KLR")
        k.bar(e, -8.15, 1.55, 7.6, 7.95, -0.16, 0.0, "conc", skip="LRB")
    k.glazing(f, -6.9, 0.3, MAIN, 6.35, 0.03, 6, (5.55,), GLASS, "#4a4643", deep=0.08)
    balusters(k, [(-8.1, s * 23.6, MAIN), (1.5, s * 23.6, MAIN)])
    k.door(f, -5.6, 2.2, -0.88, 2.35, 0.02, "#33373b", "#4c4a47", name="service door in the %s recess (guess)" % ("north" if s > 0 else "south"))
    with k.c(PINK, 0.8):
        k.quad(f, 0.2, 1.3, -0.4, 1.4, "fit", 0.02)
    # middle, west: terrace at the main floor, where the Dining Commons bridge arrives
    with k.c(PINK, 0.95):
        k.quad(W(-6.6, s), 0.0, 8.0, lo, MAIN - 0.45, "conc")
        k.quad(W(-9.2, s), 0.0, 8.0, MAIN - 0.45, MAIN, "conc")
        k.flat(rect(-9.2, -6.6, min(0, s * 8), max(0, s * 8)), MAIN - 0.45, up=False)
        k.quad(IN(8.0, s), -9.75, -9.2, MAIN - 0.45, MAIN, "conc")
    k.pavers(-9.2, -4.8, min(0, s * 8.0), max(0, s * 8.0), MAIN, PAVE, 1.45)
    k.glazing(W(-4.8, s), 1.3, 7.8, MAIN, 6.45, 0.0, 5, (5.75,), GLASS, FRAME, deep=0.10)
    with k.c(PINK):
        k.quad(W(-4.8, s), 7.8, 8.0, MAIN, OPEN, "conc")
        k.quad(W(-4.8, s), 0.0, 8.0, 6.45, 7.25, "conc")
    balusters(k, [(-9.1, s * 3.6, MAIN), (-9.1, s * 7.95, MAIN)])
    with k.c(WALL):
        for v in (3.95, 7.6):                               # posts under the terrace and the bay
            k.box(-9.1, -8.65, s * v - 0.22, s * v + 0.22, lo, MAIN - 0.45, "conc", skip="BT")
        k.box(-8.95, -8.35, s * 3.92 - 0.225, s * 3.92 + 0.225, MAIN, 7.2, "conc", skip="BT")


def middle_lower(k):
    """The entrance side: canopy, terrace, yellow stair over the sunken strip."""
    v0, v1 = -8.35, 8.35
    f = FE(7.4)
    with k.c(PINK, 0.95):
        k.quad(f, v0, v1, LOW, MAIN - 0.4, "conc")
        for a, b in ((v0, -5.6), (5.6, v1)):
            k.quad(f, a, b, MAIN, 6.5, "conc")
        k.quad(f, -5.6, 5.6, 6.2, 6.5, "conc")
    k.glazing(f, -5.6, 5.6, MAIN, 6.2, 0.0, 8, (5.75,), GLASS, FRAME, deep=0.10)
    k.door(f, 1.2, 1.9, MAIN, 2.28, 0.12, "#3c5f92", BLUE, name="main entrance (east stair)")
    for a in (-6.6, -3.4, 0.0, 3.4, 6.6):
        k.glazing(f, a - 0.8, a + 0.8, 0.35, 1.75, 0.02, 2, (), GLASS, FRAME, deep=0.06)
    with k.c(BOX):                                          # canopy with its parapet
        k.quad(FE(9.0), v0, v1, 6.5, 7.6, "conc")
        k.quad(FW(8.72), v0, v1, 6.95, 7.6, "conc")
        k.flat(rect(8.72, 9.0, v0, v1), 7.6)
    with k.c(SOFFIT):
        k.flat(rect(7.4, 9.0, v0, v1), 6.5, up=False)
    with k.c(ROOF):
        k.flat(rect(5.9, 8.72, v0, v1), 6.95)
    t = "JOE WEST HALL"
    k.letters(t, FE(9.0), 1.2 - text_width(t, 0.42) / 2, 6.84, 0.42, 0.0, "#4a423e", 0.05)
    k.pavers(7.4, 9.3, v0, v1, MAIN, PAVE, 1.45)
    with k.c(WALL):
        k.quad(FE(9.3), v0, v1, MAIN - 0.4, MAIN, "conc")
        k.quad(Fr((0, v0), (1, 0), (0, -1)), 7.4, 9.3, MAIN - 0.4, MAIN, "conc")
        k.quad(Fr((0, v1), (1, 0), (0, 1)), 7.4, 9.3, MAIN - 0.4, MAIN, "conc")
        k.flat(rect(7.4, 9.3, v0, v1), MAIN - 0.4, up=False)
        for v in (-5.6, -1.45, 3.85, 6.6):
            k.box(8.6, 9.1, v - 0.25, v + 0.25, LOW, MAIN - 0.4, "conc", skip="BT")
    a, b = STAIR_V
    balusters(k, [(9.22, v0 + 0.1, MAIN), (9.22, a, MAIN)])
    balusters(k, [(9.22, b, MAIN), (9.22, v1 - 0.1, MAIN)])
    fr = Fr((0, 0), (1, 0), (0, 1))
    p = STAIR
    with k.c("#b9b2a8"):
        for (u0, z0), (u1, z1), n in ((p[0], p[1], 10), (p[2], p[3], 5)):
            m, run, rise = n, (u1 - u0) / n, (z1 - z0) / n
            if k.lod:
                k.poly([(u0, a, z0), (u1, a, z1), (u1, b, z1), (u0, b, z0)], "conc", (0, 0, 1))
                continue
            for i in range(m):
                x, y, z, zz = u0 + run * i, u0 + run * (i + 1), z0 + rise * i, z0 + rise * (i + 1)
                k.poly([(x, a, z), (x, b, z), (x, b, zz), (x, a, zz)], "conc", (1, 0, 0))
                with k.c("#7f7a72"):
                    k.poly([(y - 0.05, a, zz), (y, a, zz), (y, b, zz), (y - 0.05, b, zz)], "conc", (0, 0, 1))
                k.poly([(x, a, zz), (y - 0.05, a, zz), (y - 0.05, b, zz), (x, b, zz)], "conc", (0, 0, 1))
        k.flat(rect(p[1][0], p[2][0], a, b), p[1][1])
    with k.c(YELLOW):                                       # side plates, deep and plain
        side = [(p[0][0], p[0][1] + 0.12), (p[1][0], p[1][1] + 0.12), (p[2][0], p[2][1] + 0.12), (p[3][0], p[3][1] + 0.12)]
        under = [(p[3][0], p[3][1] - 0.35), (p[2][0], p[2][1] - 0.75), (p[1][0], p[1][1] - 0.62), (p[0][0], p[0][1] - 0.62)]
        for v in (a, b):
            k.plate(fr, (side + under)[::-1], v - 0.09, v + 0.09, "fit")
    with k.c(SOFFIT, 0.9):
        for (u0, z0), (u1, z1) in zip(under, under[1:]):
            k.poly([(u0, a, z0 + 0.06), (u1, a, z1 + 0.06), (u1, b, z1 + 0.06), (u0, b, z0 + 0.06)], "conc", (0, 0, -1))
    with k.c(WALL):
        k.box(12.7, 13.3, a + 0.4, b - 0.4, LOW, 1.2, "conc", skip="BT")
        k.box(15.3, 16.2, a + 0.05, b - 0.05, LOW, 0.80, "conc", skip="BT")
    for v in (a, b):
        balusters(k, [(p[0][0], v, p[0][1] + 0.1), (p[1][0], v, p[1][1] + 0.1), (p[2][0], v, p[2][1] + 0.1), (p[3][0], v, p[3][1] + 0.1)], h=0.88)
    k.door(FE(8.55), -10.0, 1.8, -0.90, 2.3, 0.02, GLASS, BLUE, name="ground floor, arcade south")
    k.door(FW(-4.8), 0.0, 2.6, MAIN, 2.3, 0.02, GLASS, FRAME, leaves=3, name="west (Dining Commons bridge)")
    with k.c(PINK):
        k.quad(FW(-4.8), -1.3, 1.3, MAIN + 2.3, 6.45, "conc")


def build(k):
    for s in (1, -1):
        shell(k, s)
        windows(k, s)
        middle_upper(k, s)
        lower(k, s)
    slab(k)
    middle_lower(k)


# ------------------------------------------------------------------------------------------------ walking and hitting
def structure(site):
    a, b = STAIR_V
    p = STAIR
    v0, v1 = -8.35, 8.35
    site.floor("east_terrace", rect(7.4, 9.3, v0, v1), MAIN)
    site.floor("stair_high", rect(p[0][0], p[1][0], a, b), slope=((p[0][0], 0), p[0][1], (p[1][0], 0), p[1][1]), riser=0.16)
    site.floor("stair_landing", rect(p[1][0], p[2][0], a, b), p[1][1])
    site.floor("stair_low", rect(p[2][0], p[3][0], a, b), slope=((p[2][0], 0), p[2][1], (p[3][0], 0), p[3][1]), riser=0.154)
    site.floor("west_terrace", rect(-9.2, -4.8, -8.0, 8.0), MAIN)
    h = 0.95
    site.wall([(9.22, v0), (9.22, a)], MAIN - 0.4, MAIN + h)
    site.wall([(9.22, b), (9.22, v1)], MAIN - 0.4, MAIN + h)
    for v in (a, b):
        site.wall([(p[0][0], v), (p[1][0], v)], p[1][1] - 0.6, MAIN + h)
        site.wall([(p[1][0], v), (p[2][0], v)], p[1][1] - 0.7, p[1][1] + h)
        site.wall([(p[2][0], v), (p[3][0], v)], p[3][1] - 0.4, p[2][1] + h)
    for s in (1, -1):
        site.wall([(-9.1, s * 3.6), (-9.1, s * 8.0)], MAIN - 0.45, MAIN + h)
    north = [(8.55, 8.35), (8.55, 16.85)] + [q for q in T[2:11]] + [(1.55, 21.55), (-8.15, 21.55)] + T[13:20] + [(-8.6, 11.85), (-8.6, 8.0)]
    ground = [(7.4, 8.35)] + north + [(-6.6, 8.0)]
    site.block(ring(ground, -1) + ground, LOW, MAIN - 0.45)
    main = [(7.4, 8.35)] + north + [(-4.8, 8.0)]
    site.block(ring(main, -1) + main, MAIN - 0.45, OPEN)
    upper = [(11.2, 0.0)] + T[1:11] + [(1.55, 21.55), (-8.15, 21.55)] + T[13:20] + [(-9.75, 11.85), (-9.75, 0.0)]
    full = ring(upper, -1)[:-1] + upper[:-1]
    site.block([q for i, q in enumerate(full) if q not in full[:i]], OPEN, YT)
    for s in (1, -1):
        for u0, u1, x, y, hi in ((8.55, 10.25, 8.35, 8.80, OPEN), (8.55, 10.25, 12.45, 12.95, OPEN), (-9.75, -8.6, 8.0, 8.45, OPEN), (-9.1, -8.65, 3.73, 4.17, MAIN - 0.45), (-9.1, -8.65, 7.38, 7.82, MAIN - 0.45),
                                (-8.95, -8.35, 3.7, 4.15, OPEN)):
            site.block(rect(u0, u1, min(s * x, s * y), max(s * x, s * y)), LOW if hi != OPEN or u0 != -8.95 else MAIN, hi)
        e = rect(-8.15, 1.55, min(s * 21.55, s * 23.7), max(s * 21.55, s * 23.7))
        site.block(e, 2.62, MAIN + 0.95)
        for u, v, d in ((10.35, 28.0, 1), (11.85, 23.5, 1), (12.4, 19.2, 1), (-12.75, 23.8, -1), (-14.1, 19.2, -1), (-13.5, 14.6, -1)):          # louvre boxes at the foot of the walls
            site.block(rect(min(u, u + d * 0.9), max(u, u + d * 0.9), s * v - 1.03, s * v + 1.03), 0.0, 1.55)
        site.block(rect(3.85 - 1.03, 3.85 + 1.03, min(s * 26.1, s * 27.0), max(s * 26.1, s * 27.0)), 0.0, 1.55)
    for v in (-5.6, -1.45, 3.85, 6.6):
        site.block(rect(8.6, 9.1, v - 0.25, v + 0.25), LOW, MAIN - 0.45)
    site.block(rect(12.7, 13.3, a + 0.4, b - 0.4), LOW, 1.2)
    site.block(rect(15.3, 16.2, a, b), LOW, 0.80)
