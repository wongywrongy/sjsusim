"""Boccardo Business Center (OSM w25774691): L-shaped, three floors of cream fins over a pink band and a teal ground floor, brick ends,
the stair bridge at the 9th Street end. Grid frame of its own footprint, world heights; BBC (u, v) = tower (u, v) + (8.73, 48.73)."""
from kit import FE, FN, FS, FW, lin, rect, text_width, tone

BASE = -1.75
LOW = -3.0
CREAM, FIN, BRICK, PINK = "#dfd5c6", "#e9e1d4", "#8f665d", "#a67266"
FOOT, TEAL, BAY, DARK, ROOF, INK = "#8d6c5e", "#437d79", "#35777d", "#3a3a38", "#cfcfca", "#3b3a3c"
GLASS, BLUE = "#4d5c6a", "#4c7492"
Y1, Y2, YF, YR, YT = 1.45, 2.5, 14.3, 15.45, 16.4      # pink band, first upper floor, fascia, roof, parapet
SILLS = (5.7, 9.95)
UW, UC, UE = -35.0, 2.65, 24.17
VS, VN, VSE, VC = -18.3, 30.05, -19.0, 5.04
RING = [(UC, VN), (UC, VC), (UW, VC), (UW, VS), (2.8, VS), (2.8, VSE), (UE, VSE), (UE, VN)]
BAYV = (-7.4, -4.4)                                     # glass bay and door in the west end
STAIR = [(-35.0, 2.5), (-37.3, 2.5), (-40.0, 1.33), (-41.9, 1.33), (-45.0, 0.12)]   # centre line, u and height
STAIR_V = (-7.9, -7.45, -4.35, -3.9)                    # parapet, walk, parapet
DOOR_N = (12.48, 16.63)                                 # where the bridge from the tower arrives


def fins(k, fr, a0, a1, n, end0=0.45, end1=0.45):
    """Precast frame 0.7 m deep in front of dark glass: n bays from a0 to a1, wide members at the ends."""
    og, of = -0.18, 0.70
    p = (a1 - a0) / n
    with k.c(GLASS):
        for z0, z1 in zip((Y2,) + SILLS, SILLS + (YF,)):
            k.quad(fr, a0, a1, z0 + 0.1, z1, "glass", og)
    with k.c(FIN):
        k.bar(fr, a0, a1, Y2, Y2 + 0.22, og, of, "conc", skip="K")
        k.bar(fr, a0, a1, YF - 0.26, YF, og, of, "conc", skip="K")
        for z in SILLS:
            k.bar(fr, a0, a1, z - 0.11, z + 0.11, og, of - 0.10, "conc", skip="KLR")
        k.bar(fr, a0, a0 + end0, Y2, YF, og, of, "conc", skip="KBT")
        k.bar(fr, a1 - end1, a1, Y2, YF, og, of, "conc", skip="KBT")
        for i in range(1, n):
            a = a0 + p * i
            if a0 + end0 + 0.2 < a < a1 - end1 - 0.2:
                k.bar(fr, a - 0.105, a + 0.105, Y2 + 0.2, YF - 0.2, og, of - 0.012, "conc", skip="KBT")
    if k.lod:
        return
    blind = "#c9c3b4"
    for j, (z0, z1) in enumerate(zip((Y2 + 0.22,) + SILLS, SILLS + (YF - 0.26,))):
        z0, z1 = z0 + (0.11 if j else 0.0), z1 - 0.11
        zm = z0 + (z1 - z0) * 0.48
        with k.c(DARK):
            k.bar(fr, a0, a1, zm - 0.035, zm + 0.035, og, og + 0.06, "fit", skip="KLR")
            k.bar(fr, a0, a1, z0, z0 + 0.06, og, og + 0.05, "fit", skip="KLRB")
        for i in range(n):                                       # roller blinds, drawn to different heights
            h = (i * 37 + j * 61 + n * 13 + (i * i * 7) % 29) % 97 / 97.0
            if h < 0.45:
                d = (0.25 + h * 1.5) * (z1 - zm)
                with k.c(blind, 0.42 + 0.25 * h):
                    k.quad(fr, a0 + p * i + 0.10, a0 + p * (i + 1) - 0.10, z1 - d, z1, "fit", og + 0.012)


def fascia(k, fr, a0, a1, out=0.0, first=0.0):
    p = 3.767
    marks = [a0 + first + p * i for i in range(1, int((a1 - a0) / p) + 1)]
    with k.c(CREAM):
        k.joints(fr, a0, a1, YF, YT, "conc", vert=marks, o=out, k=0.62, w=0.03)


def pink(k, fr, a0, a1, out, cols=(), ends=""):
    """The dusty pink band under the fins with cream column heads, and its underside back to the ground-floor wall."""
    with k.c(PINK):
        k.joints(fr, a0, a1, Y1, Y2, "conc", vert=cols, o=out, k=0.8)
        k.bar(fr, a0, a1, Y1, Y2, -0.62, out, "conc", skip="FK" + ends)


def columns(k, fr, cols, out, foot=LOW):
    with k.c(lambda p: tone(lin("#e3d6b9"), 0.80 + 0.20 * min(1.0, max(0.0, (p[2] + 1.8) / 1.0)))):
        for a in cols:
            for za, zb in ((foot, -0.8), (-0.8, Y1)):
                k.bar(fr, a - 0.28, a + 0.28, za, zb, -0.62, out - 0.10, "conc", skip="KBT")


def ground_floor(k, fr, a0, a1, cols, doors=(), glass=()):
    """Teal wall 0.6 m behind the wall line; doors and tall windows by number of the bay between two columns."""
    o = -0.62
    xs = sorted(set([a0] + [c for c in cols if a0 < c < a1] + [a1]))
    for i, (p, q) in enumerate(zip(xs, xs[1:])):
        with k.c(TEAL, 0.94 + 0.03 * (i % 3)):
            k.joints(fr, p, q, LOW, Y1, "conc", vert=[(p + q) / 2], o=o, k=0.6)
        if q - p < 2.2:
            continue
        m = (p + q) / 2
        if i in doors:
            k.door(fr, m + 0.55, 1.05, -1.78, 2.25, o + 0.02, GLASS, "#2f5a58", leaves=1, name="ground floor, court")
            k.glazing(fr, m - 0.95, m - 0.10, -1.1, 0.47, o + 0.02, 1, (), GLASS, "#2f5a58", deep=0.05)
        elif i in glass:
            k.glazing(fr, m - 1.15, m + 1.15, -0.75, 0.95, o + 0.02, 3, (0.35,), GLASS, "#2f5a58", deep=0.05)


def row(a0, step, n):
    return [a0 + step * i for i in range(n)]


def court_sides(k):
    f1, f2 = FN(VC), FW(UC)
    c1 = row(UW + 0.32, 3.767, 11)
    fins(k, f1, UW, UC - 0.62, 30, end1=0.2)
    fascia(k, f1, UW, UC)
    pink(k, f1, UW, UC - 0.62, 0.62, c1, ends="R")
    columns(k, f1, c1[:10], 0.62)
    ground_floor(k, f1, UW, UC + 0.62, c1, doors=(0, 3, 6, 8), glass=(1, 5, 9))
    c2 = row(VC + 3.0, 3.75, 7)
    fins(k, f2, VC + 0.62, VN, 20, end0=0.2)
    fascia(k, f2, VC, VN)
    pink(k, f2, VC + 0.62, VN, 0.62, c2, ends="L")
    columns(k, f2, c2, 0.62)
    ground_floor(k, f2, VC - 0.62, VN, c2, doors=(1, 4), glass=(0, 2, 5))
    k.door(f2, 5.95, 1.0, -1.78, 2.25, -0.60, GLASS, "#2f5a58", leaves=1, name="court, inner corner")


def street_side(k):
    """10th Street: the lawn stands 2.5 m over the court, so only a low pink-brown base shows."""
    f = FE(UE)
    fins(k, f, VSE, VN, 39, end0=0.75)
    fascia(k, f, VSE, VN)
    pink(k, f, VSE, VN, 0.62)
    with k.c(FOOT):
        k.quad(f, VSE, VN, LOW, Y1, "conc", -0.02)
    if not k.lod:
        for i in range(12):
            a = VSE + 3.2 + 3.767 * i
            k.glazing(f, a - 0.9, a + 0.9, 0.98, 1.38, 0.0, 2, (), GLASS, DARK, deep=0.05)
    h = 0.62
    t1 = "JAMES F. BOCCARDO BUSINESS EDUCATION CENTER"
    k.letters(t1, f, VN - 1.2 - text_width(t1, h), 14.95, h, 0.0, INK, 0.06)


def south_side(k):
    f, g = FS(VS), FS(VSE)
    fins(k, f, UW, 2.8 - 0.02, 30)
    fascia(k, f, UW, 2.8)
    c = row(UW + 0.32, 3.767, 11)
    pink(k, f, UW, 2.8, 0.62, c)
    columns(k, f, c[:10], 0.62)
    ground_floor(k, f, UW, 2.8, c, doors=(9,), glass=(1, 3, 4, 6, 8))
    brick(k, g, 2.8, UE)
    fascia(k, g, 2.8, UE, 0.06)
    with k.c(CREAM, 0.7):
        k.poly([g.P(2.8, YF, 0), g.P(UE, YF, 0), g.P(UE, YF, 0.06), g.P(2.8, YF, 0.06)], "conc", (0, 0, -1))
    with k.c(PINK):
        k.quad(g, 2.8, UE, Y1, Y2, "conc", 0.0)
    with k.c(FOOT):
        k.quad(g, 2.8, UE, LOW, Y1, "conc", -0.02)
    with k.c(CREAM):                                                      # the step between the two wall lines, hidden from most sides
        k.quad(FW(2.8), VSE, VS, LOW, YT, "conc")


def brick(k, fr, a0, a1, holes=()):
    """Brick between the pink band and the fascia, with rectangular holes [(a, b, z0, z1)]."""
    zs = sorted({Y2, YF} | {z for h in holes for z in h[2:]})
    with k.c(BRICK):
        for z0, z1 in zip(zs, zs[1:]):
            x = a0
            for p, q, c, d in sorted(h for h in holes if h[2] < z1 - 1e-6 and h[3] > z0 + 1e-6) + [(a1, a1, 0, 0)]:
                k.quad(fr, x, p, z0, z1, "brick")
                x = q


def recess(k, fr, h, depth, col):
    """Sides, head and floor of a hole."""
    p, q, z0, z1 = h
    P = fr.P
    d = fr.d3()
    with k.c(col):
        k.poly([P(p, z0, 0), P(p, z0, -depth), P(p, z1, -depth), P(p, z1, 0)], "conc", d)
        k.poly([P(q, z0, 0), P(q, z0, -depth), P(q, z1, -depth), P(q, z1, 0)], "conc", tuple(-x for x in d))
        k.poly([P(p, z1, 0), P(q, z1, 0), P(q, z1, -depth), P(p, z1, -depth)], "conc", (0, 0, -1))
        k.poly([P(p, z0, 0), P(q, z0, 0), P(q, z0, -depth), P(p, z0, -depth)], "conc", (0, 0, 1))


def west_end(k):
    f = FW(UW)
    a, b = BAYV
    door = (a, b, Y2, 5.1)
    brick(k, f, VS, VC, [door])
    recess(k, f, door, 1.1, "#7d5a51")
    k.door(f, (a + b) / 2, b - a, Y2, 2.6, -1.1, GLASS, "#54605e", leaves=3, name="Boccardo west lobby (stair bridge)")
    fascia(k, f, VS, VC, 0.06, first=0.6)
    with k.c(CREAM, 0.7):
        k.poly([f.P(VS, YF, 0), f.P(VC, YF, 0), f.P(VC, YF, 0.06), f.P(VS, YF, 0.06)], "conc", (0, 0, -1))
    # tall glass bay in a teal frame
    z0, z1, o = 5.1, 12.95, 0.35
    with k.c(BAY):
        k.bar(f, a, a + 0.14, z0, z1, 0.0, o + 0.05, "fit", skip="K")
        k.bar(f, b - 0.14, b, z0, z1, 0.0, o + 0.05, "fit", skip="K")
        k.bar(f, a, b, z1 - 0.14, z1, 0.0, o + 0.05, "fit", skip="K")
        k.bar(f, a, b, z0, z0 + 0.20, 0.0, o + 0.05, "fit", skip="K")
    k.glazing(f, a + 0.14, b - 0.14, z0 + 0.2, z1 - 0.14, o - 0.08, 3, [z0 + 0.2 + (z1 - z0 - 0.34) * i / 8 for i in range(1, 8)], BLUE, BAY, bar=0.07, deep=0.09, edge=False)
    # the name, read from the west: v runs to the viewer's left
    for text, z in (("JAMES F. BOCCARDO", 9.75), ("BUSINESS EDUCATION CENTER", 9.10)):
        h = 0.40
        k.letters(text, f, -12.6 + text_width(text, h) / 2, z, h, 0.0, INK, 0.05, left=True)
    with k.c(PINK):
        k.quad(f, VS, VC, Y1, Y2, "conc", 0.06)
        k.bar(f, VS, VC, Y1, Y2, -0.62, 0.06, "conc", skip="FK")
    cs = [VS + 0.30, VC - 0.30]
    columns(k, f, cs, 0.10)
    ground_floor(k, f, VS, VC, [VS + 0.3, -14.4, -10.8, -8.2, -3.6, 0.3, VC - 0.3], doors=(5,), glass=(1, 2, 4))


def north_end(k):
    f = FN(VN)
    p, q = DOOR_N
    h = (p, q, Y2, 5.3)
    brick(k, f, UC, UE, [h])
    recess(k, f, h, 1.3, "#7d5a51")
    k.door(f, (p + q) / 2, q - p, Y2, 2.8, -1.3, GLASS, "#54605e", leaves=4, name="Boccardo north (bridge from the tower)")
    fascia(k, f, UC, UE, 0.06)
    with k.c(CREAM, 0.7):
        k.poly([f.P(UC, YF, 0), f.P(UE, YF, 0), f.P(UE, YF, 0.06), f.P(UC, YF, 0.06)], "conc", (0, 0, -1))
    with k.c(PINK):
        for a, b in ((UC, 11.9), (17.15, UE)):
            k.quad(f, a, b, Y1, Y2, "conc", 0.06)
        k.quad(f, 11.9, 17.15, Y1, Y2, "conc", 0.0)
        k.bar(f, UC, UE, Y1, Y2, -0.62, 0.06, "conc", skip="FKT")
    cs = [UC + 0.3, 6.6, 10.6, 14.5, 18.4, UE - 0.3]
    columns(k, f, cs, 0.10)
    ground_floor(k, f, UC, UE, cs, doors=(1,), glass=(0, 3))


def roof(k):
    t = 0.35
    inner = [(UC + t, VN - t), (UC + t, VC - t), (UW + t, VC - t), (UW + t, VS + t), (2.8 + t, VS + t), (2.8 + t, VSE + t), (UE - t, VSE + t), (UE - t, VN - t)]
    with k.c(CREAM):
        for i in range(8):
            a, b, c, d = RING[i], RING[(i + 1) % 8], inner[(i + 1) % 8], inner[i]
            k.poly([(*a, YT), (*b, YT), (*c, YT), (*d, YT)], "conc", (0, 0, 1))
            n = (-(b[1] - a[1]), b[0] - a[0], 0.0)
            k.poly([(*d, YR), (*c, YR), (*c, YT), (*d, YT)], "conc", n)
    with k.c(ROOF):
        k.flat([inner[1], inner[2], inner[3], (UC + t, VS + t)], YR)
        k.flat([(UC + t, VSE + t), (UE - t, VSE + t), (UE - t, VN - t), (UC + t, VN - t)], YR)
    with k.c(CREAM, 0.92):
        k.box(4.9, 10.8, -11.7, -8.9, YR, 17.2, "conc", skip="B")
        k.box(7.6, 11.1, -1.2, 2.3, YR, 16.9, "conc", skip="B")
    if k.lod:
        return
    with k.c("#1d2a44"):                                                  # rows of solar panels
        for u0, u1, v0, v1 in ((-32, -2, -15.5, -10.5), (-32, -2, -6.0, -1.0), (13.0, 21.5, -14.0, -4.0), (13.0, 21.5, 2.0, 22.0)):
            n = max(1, round((v1 - v0) / 2.4))
            for i in range(n):
                a, b = v0 + (v1 - v0) * i / n, v0 + (v1 - v0) * (i + 1) / n - 0.7
                k.poly([(u0, a, YR + 0.18), (u1, a, YR + 0.18), (u1, b, YR + 0.48), (u0, b, YR + 0.48)], "fit", (0, 0, 1))
                k.poly([(u0, b, YR), (u1, b, YR), (u1, b, YR + 0.48), (u0, b, YR + 0.48)], "fit", (0, 1, 0))


def west_stair(k):
    """Open stair bridge up to the second floor: cream parapets, pink underside, solid under its low end."""
    f = FN(0.0)
    va, vb, vc, vd = STAIR_V
    pts = STAIR
    th = 0.42
    u = [p[0] for p in pts]
    z = [p[1] for p in pts]
    n1, n2 = 7, 7
    with k.c("#cdbfae"):
        k.pavers(u[1], u[0], vb, vc, z[0], "#cdbfae", 1.2)
        k.pavers(u[3], u[2], vb, vc, z[2], "#cdbfae", 1.2)
        k.flight(f, u[2], z[2], u[1], z[1], vb, vc, n1, z[2] - 0.05)
        k.flight(f, u[4], z[4], u[3], z[3], vb, vc, n2, z[4] - 0.05)
    under = [(u[0], z[0] - th), (u[1], z[1] - th), (u[2], z[2] - th), (u[3], z[3] - th), (u[4] + 0.9, z[4] - 0.12)]
    with k.c(PINK):
        for (a, za), (b, zb) in zip(under, under[1:]):
            k.poly([(a, va, za), (b, va, zb), (b, vd, zb), (a, vd, za)], "conc", (0, 0, -1))
        for v, n in ((va, -1), (vd, 1)):                                   # stringer: from the underside to 5 cm under the walk
            for (a, za), (b, zb), (c, zc), (d, zd) in zip(under, under[1:], pts, pts[1:]):
                k.poly([(a, v, za), (b, v, zb), (d, v, zd + 0.02), (c, v, zc + 0.02)], "conc", (0, n, 0))
    H = 0.98
    with k.c("#e3d6bf"):
        for v0, v1 in ((va, vb), (vc, vd)):
            for i, ((a, za), (b, zb)) in enumerate(zip(pts, pts[1:])):
                k.plate(f, [(b, zb + 0.02), (a, za + 0.02), (a, za + H), (b, zb + H)], v0, v1, "conc")
    with k.c(PINK, 0.95):
        k.plate(f, [(-45.0, LOW), (-40.9, LOW), (-40.9, z[3] - th + 0.02), (u[3], z[3] - th + 0.02), (u[4] + 0.9, z[4] - 0.10), (-45.0, z[4] + 0.03)], va + 0.05, vd - 0.05, "conc", skip="B")
    for v in (vb + 0.09, vc - 0.09):
        k.rail([(u[4], v, z[4]), (u[3], v, z[3]), (u[2], v, z[2]), (u[1], v, z[1])], h=0.88, col="#55605d", mids=(), post=2.6)


def build(k):
    court_sides(k)
    street_side(k)
    south_side(k)
    west_end(k)
    north_end(k)
    roof(k)
    west_stair(k)


def structure(s):
    va, vb, vc, vd = STAIR_V
    p = STAIR
    s.floor("west_bridge", rect(p[1][0], p[0][0] + 1.1, vb, vc), p[0][1])
    s.floor("west_stair_high", rect(p[2][0], p[1][0], vb, vc), slope=((p[2][0], 0), p[2][1], (p[1][0], 0), p[1][1]), riser=0.167)
    s.floor("west_landing", rect(p[3][0], p[2][0], vb, vc), p[2][1])
    s.floor("west_stair_low", rect(p[4][0], p[3][0], vb, vc), slope=((p[4][0], 0), p[4][1], (p[3][0], 0), p[3][1]), riser=0.173)
    s.floor("north_door", rect(*DOOR_N, VN - 1.3, VN + 0.05), Y2)
    for v in ((va + vb) / 2, (vc + vd) / 2):
        for (a, za), (b, zb) in zip(p, p[1:]):
            s.wall([(a, v), (b, v)], min(za, zb) - 0.4, max(za, zb) + 0.98)
    o = 0.62
    shell = [(UC - o, VN), (UC - o, VC + o), (UW, VC + o), (UW, VS - o), (2.8, VS - o), (2.8, VSE), (UE + o, VSE), (UE + o, VN)]
    g = 0.62
    foot = [(UC + g, VN - g), (UC + g, VC - g), (UW + g, VC - g), (UW + g, VS + g), (2.8, VS + g), (2.8, VSE), (UE, VSE), (UE, VN - g)]
    s.block(foot, LOW, Y1)
    # the upper floors, with the two door recesses cut out
    a, b = BAYV
    d0, d1 = DOOR_N
    s.block([(d0, VN), (UC - o, VN), (UC - o, VC + o), (UW, VC + o), (UW, b), (UW + 1.1, b), (UW + 1.1, a), (UW, a), (UW, VS - o), (2.8, VS - o), (2.8, VSE), (UE + o, VSE), (UE + o, VN),
             (d1, VN), (d1, VN - 1.3), (d0, VN - 1.3)], Y1, 5.1)
    s.block(shell, 5.1, YT)
    c1 = row(UW + 0.32, 3.767, 11)[:10]
    for u in c1:
        s.block(rect(u - .28, u + .28, VC - .62, VC + .52), LOW, Y1)
        s.block(rect(u - .28, u + .28, VS - .52, VS + .62), LOW, Y1)
    for v in row(VC + 3.0, 3.75, 7):
        s.block(rect(UC - .52, UC + .62, v - .28, v + .28), LOW, Y1)
    for v in (VS + 0.30, VC - 0.30):
        s.block(rect(UW - .10, UW + .62, v - .3, v + .3), LOW, Y1)
    for u in (UC + 0.3, 6.6, 10.6, 14.5, 18.4, UE - 0.3):
        s.block(rect(u - .28, u + .28, VN - .62, VN), LOW, Y1)
    for x, y, h in ((-45.0, -43.4, 0.0), (-43.4, -41.9, 0.45), (-41.9, -40.4, 0.85)):
        s.block(rect(x, y, va, vd), LOW, h)
    s.ground("lawn along the 10th Street wall", rect(UE - 1.0, 27.2, -19.5, 7.5), 0.75)
    s.ground("lawn falling toward the bridge", rect(UE - 1.0, 27.2, 7.5, 17.5), slope=((25, 7.5), 0.75, (25, 17.5), -1.75))
