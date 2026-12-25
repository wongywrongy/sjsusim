"""Shape of the Hammer Theatre Center in the frame of its blue blocks (turned 18.43 degrees): u to 3rd Street, v to the
parking lot, z above baseY. The plaza front faces -u. Heights from lidar; the leaning front, openings and coloured shapes
measured in two photos with solved cameras; awnings, plaza wall, steps and 3rd Street screen from the 2026 city photo."""
import math

from lib import geo
from lib.geo import WF, add, mul

OSM_ID, NAME, ANGLE = 26174501, "hammer_theatre", math.radians(18.43)
BOT = -1.5
RIM, DECK = 5.3, 4.85                    # concrete ground floor: parapet, roof
AU, AV0, AV1 = -22.1, 1.4, 13.9          # left block
BV0, BV1 = -26.9, -12.6                  # right block
BACK = 4.6
TOP, AROOF, BROOF, TERR = 25.0, 23.95, 24.4, 14.1
SOF = 5.95                               # underside of the leaning front
FIN = 0.48
HEAD = 13.3                              # head of the big window
SV0, SV1, SU = -23.6, -17.5, -25.6       # sign box
LOBU, LOBV, LOBN = -20.5, -24.2, -15.3   # glass of the lobby
RIB = 0.8                                # metres per rib texture (4 ribs)
DOORS = []
GUESSED = ["3rd Street wall: exact places of doors and windows (within about 2 m)", "glass and box office wall under the south flank",
           "machines behind the 3rd Street screen", "sizes of the small windows in the south flank", "restaurant window divisions"]

UL = lambda z: -24.35 + (z - 5.0) / 4.2              # leaning front  # noqa: E731
VB = lambda z: -5.3 - 0.39 * (z - 6.0)               # left edge of the right block on it  # noqa: E731
FF = lambda z: -24.7 + (z - SOF) * (2.6 / 19.05)     # front edge of the thin south fin  # noqa: E731
NL = geo.norm((-1.0, 0.0, 1 / 4.2))


def FP(v, z, out=0.0):
    return add((UL(z), v, z), mul(NL, out))


def rib(m, pts, n, mat="rib", flat=False):
    """Ribbed metal: ribs run up the slope, or level with flat=True."""
    n = geo.norm(n)
    h = geo.norm(geo.cross((0.0, 0.0, 1.0), n))
    t = geo.cross(n, h)
    a, b = (t, h) if flat else (h, t)
    m.poly(pts, mat, n, uv=[(geo.dot(p, a) / RIB, geo.dot(p, b) / RIB) for p in pts])


def vface(m, v, uz, mat, up=1, **k):
    """Face in a plane of constant v from (u, z) points; up = side it looks to. mat rib or a flat colour."""
    pts = [(u, v, z) for u, z in uz]
    if mat in ("rib", "ribgrey"):
        rib(m, pts, (0, up, 0), mat, **k)
    else:
        m.poly(pts, mat, (0, up, 0))


def uface(m, u, vz, mat, side=-1, **k):
    pts = [(u, v, z) for v, z in vz]
    if mat in ("rib", "ribgrey"):
        rib(m, pts, (side, 0, 0), mat, **k)
    else:
        m.poly(pts, mat, (side, 0, 0))


def rect(a, b, z0, z1):
    return [(a, z0), (b, z0), (b, z1), (a, z1)]


def level(m, u0, u1, v0, v1, z, mat, up=1):
    m.poly([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], mat, (0, 0, up))


def well(m, ring, top, roof, mat="roof", inner="inner"):
    """Open top: inner parapet faces and the roof below."""
    for a, b in zip(ring, ring[1:] + ring[:1]):
        m.poly([(*a, roof), (*b, roof), (*b, top), (*a, top)], inner, (-(b[1] - a[1]), b[0] - a[0], 0))
    m.poly([(*p, roof) for p in ring], mat, (0, 0, 1))


def strip(m, a, b, w, d, mat, n):
    """Trim along a 3D line on a face with normal n."""
    if m.lod:
        return
    ax, n = geo.norm(geo.sub(b, a)), geo.norm(n)
    s = mul(geo.cross(n, ax), w / 2)
    o = mul(n, d)
    P = [add(add(a, mul(s, -1)), o), add(add(b, mul(s, -1)), o), add(add(b, s), o), add(add(a, s), o)]
    m.poly(P, mat, n)
    for i, q in ((0, mul(s, -1)), (2, s)):
        x, y = P[i], P[(i + 1) % 4]
        m.poly([x, y, add(y, mul(o, -1.3)), add(x, mul(o, -1.3))], mat, q)


def pane(m, P, s0, s1, t0, t1, mat, n, w=0.09, d=0.10):
    """Small framed window on any plane. P(s, t, out) -> 3D."""
    m.poly([P(s0, t0, 0.03), P(s1, t0, 0.03), P(s1, t1, 0.03), P(s0, t1, 0.03)], mat, n)
    if m.lod:
        return
    for a0, a1, b0, b1 in ((s0 - w, s1 + w, t0 - w, t0), (s0 - w, s1 + w, t1, t1 + w), (s0 - w, s0, t0, t1), (s1, s1 + w, t0, t1)):
        c = [P(a0, b0, d), P(a1, b0, d), P(a1, b1, d), P(a0, b1, d)]
        g = [P(a0, b0, 0), P(a1, b0, 0), P(a1, b1, 0), P(a0, b1, 0)]
        m.poly(c, "trim", n)
        mid = mul(add(c[0], c[2]), 0.5)
        for i in range(4):
            j = (i + 1) % 4
            m.poly([g[i], g[j], c[j], c[i]], "trim", geo.sub(mul(add(c[i], c[j]), 0.5), mid))


# ------------------------------------------------------------------------------------------------- blue blocks
def left_block(m):
    u, v0, v1 = AU, AV0, AV1
    kink, low = (v1, 17.6), (9.71, DECK)
    uface(m, u, [(v0, DECK), low, kink, (v1, TOP), (v0, TOP)], "rib")
    uface(m, u + 0.10, [low, (v1, DECK), kink], "conc")
    strip(m, (u, low[0], low[1]), (u, *kink), 0.22, 0.05, "trim", (-1, 0, 0))
    S = lambda z: -9.8 + (17.5 - z) * 0.4167                                # slanting edge of the big opening  # noqa: E731
    vface(m, v1, [(u, 17.5), (BACK, 17.5), (BACK, TOP), (u, TOP)], "rib")
    vface(m, v1, [(S(DECK), DECK), (BACK, DECK), (BACK, 17.5), (S(17.5), 17.5)], "rib")
    strip(m, (S(DECK), v1, DECK), (S(17.5), v1, 17.5), 0.22, 0.05, "trim", (0, 1, 0))
    strip(m, (u, v1, 17.5), (S(17.5), v1, 17.5), 0.22, 0.05, "trim", (0, 1, 0))
    strip(m, (-4.5, v1, DECK), (-4.5, v1, TOP), 0.10, 0.03, "trim", (0, 1, 0))
    f, w = v1 - 0.12, 0.6                                                   # concrete grid with four fields
    if m.lod:
        vface(m, f, [(u, DECK), (S(DECK), DECK), (S(17.5), 17.5), (u, 17.5)], "conc")
    else:
        c0, c1, r = -16.35, -15.55, u + 0.8
        for q in ([(u, 17.0), (S(17.0), 17.0), (S(17.5), 17.5), (u, 17.5)], [(u, DECK), (S(DECK), DECK), (S(5.9), 5.9), (u, 5.9)],
                  [(r, 11.4), (S(11.4) - w, 11.4), (S(12.1) - w, 12.1), (r, 12.1)], rect(u, r, 5.9, 17.0), rect(c0, c1, 5.9, 11.4), rect(c0, c1, 12.1, 17.0),
                  [(S(5.9) - w, 5.9), (S(5.9), 5.9), (S(17.0), 17.0), (S(17.0) - w, 17.0)]):
            vface(m, f, q, "conc")
        for q in (rect(r, c0, 5.9, 11.4), rect(r, c0, 12.1, 17.0), [(c1, 5.9), (S(5.9) - w, 5.9), (S(11.4) - w, 11.4), (c1, 11.4)],
                  [(c1, 12.1), (S(12.1) - w, 12.1), (S(17.0) - w, 17.0), (c1, 17.0)]):
            b = f - 0.95
            vface(m, b, q, "conc")
            cu, cz = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            for (a, za), (e, ze) in zip(q, q[1:] + q[:1]):
                m.poly([(a, f, za), (e, f, ze), (e, b, ze), (a, b, za)], "conc", (cu - (a + e) / 2, 0, cz - (za + ze) / 2) if abs(a - e) < 1e-6 or abs(za - ze) < 1e-6 else (-1, 0, -0.4))
    # pink ring, light blue bar, yellow and cream wedge
    n, c, d = (12 if m.lod else 40), (-13.05, 8.75), f + 0.10
    P = lambda r, i, v: (c[0] + r * math.cos(math.tau * i / n), v, c[1] + r * math.sin(math.tau * i / n))  # noqa: E731
    for i in range(n):
        m.poly([P(2.12, i, d), P(2.45, i, d), P(2.45, i + 1, d), P(2.12, i + 1, d)], "pink", (0, 1, 0))
        if not m.lod:
            k = math.tau * (i + 0.5) / n
            for r, s in ((2.45, 1), (2.12, -1)):
                m.poly([P(r, i, d), P(r, i + 1, d), P(r, i + 1, d - 0.30), P(r, i, d - 0.30)], "pink", (s * math.cos(k), 0, s * math.sin(k)))
    m.beam((-10.4, f - 0.1, 16.3), (-12.0, f - 0.1, 13.3), 0.34, 0.34, "sky")
    for x, z in () if m.lod else ((-10.7, 15.74), (-11.7, 13.86)):          # its pegs to the back wall
        m.box(x - 0.06, x + 0.06, f - 0.97, f - 0.1, z - 0.06, z + 0.06, "steel", skip="SN")
    a0, r = (u + 0.85, 5.95), 2.5
    for lo, hi, mat in ((0, 58, "yellow"), (58, 90, "cream")):
        k = max(1, (hi - lo) // (30 if m.lod else 8))
        arc = [(a0[0] + r * math.cos(math.radians(lo + (hi - lo) * i / k)), a0[1] + r * math.sin(math.radians(lo + (hi - lo) * i / k))) for i in range(k + 1)]
        vface(m, f + 0.03 if m.lod else f - 0.35, [a0] + arc, mat)
    pane(m, lambda s, t, o: (-s, v1 + o, t), 3.6, 4.5, 16.3, 17.3, "yellow", (0, 1, 0))
    m.beam((-4.1, v1 - 0.4, TOP - 0.1), (-3.8, v1 - 0.4, TOP + 1.2), 0.2, 0.2, "sky")
    # yellow square high on the front: two leaves
    for a, b in ((9.75, 10.72), (10.78, 11.75)):
        m.box(u - 0.14, u + 0.01, a, b, 22.1, 23.9, "yellow", skip="E")
    # face to the terrace: two metres of ribs, then smooth, with the green strip on top
    vface(m, v0, [(u, TERR), (u + 2.1, TERR), (u + 2.1, TOP), (u, TOP)], "rib", -1)
    vface(m, v0, [(u + 2.1, TERR), (BACK, TERR), (BACK, TOP), (u + 2.1, TOP)], "inner", -1)
    m.box(-19.0, -8.0, v0 - 0.12, v0 + 0.02, TOP - 0.42, TOP + 0.06, "teal", skip="N")
    vface(m, v0, [(UL(SOF), SOF), (u, SOF), (u, 14.25), (UL(14.25), 14.25)], "rib", 1)  # triangular cheek of the middle part
    uface(m, BACK, rect(v0, v1, DECK, TOP), "rib", 1)
    well(m, [(u + .3, v0 + .3), (BACK - .3, v0 + .3), (BACK - .3, v1 - .3), (u + .3, v1 - .3)], TOP, AROOF)
    m.ring((u, BACK, v0, v1), (u + 0.3, BACK - 0.3, v0 + 0.3, v1 - 0.3), TOP, "trim")
    if not m.lod:                                                           # skylight
        for i in range(2):
            for j in range(3):
                x, y = -9.9 + 2.4 * i, 3.6 + 2.4 * j
                m.box(x, x + 2.2, y, y + 2.2, AROOF, AROOF + 0.35, "white", skip="B")


def middle(m):
    """Lower leaning front with the roof terrace behind it."""
    z1 = 14.25
    rib(m, [FP(AV0, SOF), FP(VB(SOF), SOF), FP(VB(z1), z1), FP(AV0, z1)], NL)
    strip(m, FP(AV0, z1 - 0.1), FP(VB(z1), z1 - 0.1), 0.2, 0.05, "trim", NL)
    level(m, UL(z1), UL(z1) + 0.3, VB(z1), AV0, z1, "trim")
    level(m, UL(z1) + 0.25, BACK, BV1, AV0, TERR, "roof")
    uface(m, BACK, rect(BV1, AV0, TERR, 19.15), "inner", -1)
    a, b = (UL(z1) + 0.55, AV0 - 0.1, TERR), (UL(z1) + 0.55, VB(z1) + 0.2, TERR)
    m.rail(a, b, 1.1, 1.5, bars=3, mat="trim", r=0.05)
    f = lambda s, t, o: FP(-s, t, o)  # noqa: E731
    pane(m, f, 4.4, 5.6, 7.2, 8.35, "lime", NL)


def right_block(m):
    e, vr = 0.14, BV0 + FIN
    top = lambda v, z: FP(v, z, e)  # noqa: E731
    rib(m, [top(VB(HEAD), HEAD), top(vr, HEAD), top(vr, TOP), top(VB(TOP), TOP)], NL)
    rib(m, [top(VB(SOF), SOF), top(SV1, SOF), top(SV1, HEAD), top(VB(HEAD), HEAD)], NL)
    rib(m, [top(SV0, SOF), top(vr, SOF), top(vr, HEAD), top(SV0, HEAD)], NL)
    strip(m, top(VB(HEAD), HEAD), top(vr, HEAD), 0.14, 0.05, "joint", NL)
    m.poly([FP(VB(SOF), SOF, 0), FP(VB(TOP), TOP, 0), FP(VB(TOP), TOP, e), FP(VB(SOF), SOF, e)], "trim", (0, 1, 0.39))
    strip(m, top(VB(SOF) - 0.1, SOF), top(VB(TOP) - 0.1, TOP), 0.2, 0.04, "trim", NL)
    # the front stands past the side wall as a thin mask seen from the terrace
    t = lambda v, z: FP(v, z, -0.35)  # noqa: E731
    m.poly([t(VB(TERR), TERR), t(BV1, TERR), t(BV1, 24.7)], "inner", mul(NL, -1))
    m.poly([FP(VB(TERR), TERR, 0), FP(VB(TOP), TOP, 0), t(VB(TOP), TOP), t(VB(TERR), TERR)], "trim", (0, 1, 0.39))
    vface(m, BV1, [(UL(TERR), TERR), (BACK, TERR), (BACK, TOP), (UL(TOP), TOP)], "inner", 1)
    uface(m, BACK, rect(BV0, BV1, DECK, TOP), "rib", 1)
    # south flank, one plane with the thin fin that stands out in front
    vface(m, BV0, [(FF(SOF), SOF), (BACK, SOF), (BACK, TOP), (FF(TOP), TOP)], "rib", -1)
    vface(m, vr, [(FF(SOF), SOF), (UL(SOF), SOF), (UL(TOP), TOP), (FF(TOP), TOP)], "blue", 1)
    m.poly([(FF(SOF), BV0, SOF), (FF(SOF), vr, SOF), (FF(TOP), vr, TOP), (FF(TOP), BV0, TOP)], "blue", (-1, 0, 0.13))
    m.poly([(FF(TOP), BV0, TOP), (FF(TOP), vr, TOP), (UL(TOP), vr, TOP), (UL(TOP), BV0, TOP)], "trim", (0, 0, 1))
    m.poly([(FF(SOF), BV0, SOF), (FF(SOF), vr, SOF), (UL(SOF), vr, SOF), (UL(SOF), BV0, SOF)], "trim", (0, 0, -1))
    c = BV0 + FIN / 2
    m.beam((FF(8.0) - 0.08, c, 8.0), (FF(26.8) - 0.08, c, 26.8), 0.22, 0.40, "teal")
    a, b = (-22.6, 13.3), (1.0, 7.4)                                        # dark fold line and scattered windows of the flank
    strip(m, (a[0], BV0, a[1]), (b[0], BV0, b[1]), 0.16, 0.02, "joint", (0, -1, 0))
    strip(m, (FF(SOF) + 0.05, BV0, SOF + 0.08), (BACK, BV0, SOF + 0.08), 0.16, 0.04, "trim", (0, -1, 0))
    for u, w, z0, z1 in ((-16.4, 1.0, 7.75, 9.3), (-12.7, 0.6, 10.4, 12.4), (-9.0, 1.4, 14.6, 17.2), (-6.6, 1.2, 10.4, 12.6), (1.6, 0.9, 9.6, 11.2)):
        pane(m, lambda s, t, o: (s, BV0 - o, t), u - w / 2, u + w / 2, z0, z1, "glass", (0, -1, 0), 0.07)
    q = UL(TOP)
    well(m, [(q + .3, BV0 + .3), (BACK - .3, BV0 + .3), (BACK - .3, BV1 - .3), (q + .3, BV1 - .3)], TOP, BROOF)
    m.ring((q, BACK, BV0, BV1), (q + 0.3, BACK - 0.3, BV0 + 0.3, BV1 - 0.3), TOP, "trim")
    m.poly([FP(VB(TOP), TOP, e), FP(vr, TOP, e), (q + 0.02, vr, TOP), (q + 0.02, VB(TOP), TOP)], "trim", (0, 0, 1))
    f = lambda s, t, o: FP(-s, t, o + e)  # noqa: E731
    pane(m, f, 13.3, 15.1, 12.35, 13.15, "lime", NL)
    # orange-red arc
    n = 8 if m.lod else 36
    A = lambda i, r, o: FP(-15.4 + (6.35 + r) * math.cos(p(i)), 23.3 + (6.65 + r) * math.sin(p(i)), o)  # noqa: E731
    p = lambda i: math.radians(-41 - 153.5 * i / n)  # noqa: E731
    for i in range(n):
        m.poly([A(i, -0.17, e + 0.24), A(i, 0.17, e + 0.24), A(i + 1, 0.17, e + 0.24), A(i + 1, -0.17, e + 0.24)], "arc", NL)
        if not m.lod:
            k = p(i + 0.5)
            for r, s in ((0.17, 1), (-0.17, -1)):
                m.poly([A(i, r, e + 0.24), A(i + 1, r, e + 0.24), A(i + 1, r, e), A(i, r, e)], "arc", (0, s * math.cos(k), s * math.sin(k)))


def sign_box(m):
    """Big window in a leaning blue frame over the entrance, with the theatre's name."""
    z0, z1, t, back = 6.35, 8.0, 0.55, -21.0
    prof = [(SU, z0), (UL(z0), z0), (UL(HEAD), HEAD), (SU, z1)]
    for v, s in ((SV1, 1), (SV1 - t, -1), (SV0 + t, 1), (SV0, -1)):
        vface(m, v, prof if s * (v - (SV0 + SV1) / 2) > 0 else [(SU, z1), (back, z1), (back, HEAD), (UL(HEAD), HEAD)], "rib", s)
    for v in (SV1 - t, SV0):
        m.poly([(SU, v, z1), (SU, v + t, z1), (UL(HEAD), v + t, HEAD), (UL(HEAD), v, HEAD)], "blue", (-1, 0, 0.6))
    uface(m, SU, rect(SV0, SV1, z0, z1), "blue")
    level(m, SU, back, SV0 + t, SV1 - t, z1, "trim")
    level(m, UL(HEAD) - 0.1, back, SV0, SV1, HEAD, "navy", -1)
    level(m, SU, UL(SOF) + 0.3, SV0, SV1, z0, "navy", -1)
    w = WF((back, SV1 - t), (back, SV0 + t))
    m.quad(w, 0, w.L, z1, 9.0, "blue")
    m.glazing(w, 0, w.L, 9.0, HEAD, 1.7, transoms=(11.9,), frame="trim", d=0.10)
    if m.lod:
        m.poly([(SU - 0.06, SV1 - 0.5, 6.75), (SU - 0.06, SV0 + 0.5, 6.75), (SU - 0.06, SV0 + 0.5, 7.15), (SU - 0.06, SV1 - 0.5, 7.15)], "white", (-1, 0, 0))
        return
    f = WF((SU, SV1), (SU, SV0))
    for words, z in (("SUSAN AND PHIL HAMMER", 7.32), ("THEATRE CENTER", 6.62)):
        k = [1.0]
        k[0] = 5.55 / m.text(lambda x, y, o: f.P(0, -50, 0), words, 0.46, "white")      # first pass measures the width
        m.text(lambda x, y, o: f.P(f.L / 2 + x * k[0], z + y, 0.10 + o), words, 0.46, "white", thick=0.05, back=0.10)
        m.wbox(f, 0.25, f.L - 0.25, 0.0, 0.14, z - 0.13, z - 0.07, "redline", skip="K")


# ------------------------------------------------------------------------------------------------- ground floor
CORNER = (30.1, -14.3)
NW = (-28.4, 19.45)
PLAZA = [NW, (-24.85, 4.5), (-23.9, 0.5), (-23.9, -0.9), (-25.2, -1.3), (-23.9, -5.3), (-23.9, LOBN), (LOBU, LOBN)]
SOUTH = [(LOBU, LOBV), (-8.0, LOBV), (-8.0, -26.6), (8.1, -26.6), (13.9, -26.9), (14.0, -18.0), CORNER]
EAST = [(25.8, 4.1), (26.6, 4.3), (20.6, 30.4)]
RING = PLAZA + SOUTH + EAST


def awning(m, wf, s0, s1, z=2.75, h=0.95, d=1.25):
    """Black cloth awning: slope, front valance, ends."""
    q = [(0.0, z + h), (d, z + 0.12), (d, z - 0.12)]
    P = lambda s, i: wf.P(s, q[i][1], q[i][0])  # noqa: E731
    n, a = wf.n3(), wf.d3()
    m.poly([P(s0, 0), P(s1, 0), P(s1, 1), P(s0, 1)], "awning", add(n, (0, 0, 1)))
    m.poly([P(s0, 1), P(s1, 1), P(s1, 2), P(s0, 2)], "awning", n)
    m.poly([P(s0, 0), P(s1, 0), P(s1, 1), P(s0, 1)], "awning", mul(add(n, (0, 0, 1)), -1))
    for s, k in ((s0, -1), (s1, 1)):
        m.poly([wf.P(s, z + 0.12, 0), P(s, 1), P(s, 0)], "awning", mul(a, k))


def shop(m, wf, s0, s1, z0, z1, step=1.5, out=0.03, frame="frame"):
    m.glazing(wf, s0, s1, z0, z1, step, transoms=(z1 - 0.75,) if z1 - z0 > 2 else (), frame=frame, out=out, d=0.09)


def door(m, wf, s, z, name, brg, h=2.25, leaf=0.92, out=0.05, note=True, **k):
    m.door_pair(wf, s, z, h, leaf, out=out, **k)
    if note and not m.lod:
        p = wf.P(s, 0)
        DOORS.append((name, p[0], p[1], brg, 2 * leaf, z, z + h))


def ground_floor(m):
    mats = ["olive"] + ["conc"] * 6 + [None] * 2 + ["blue"] * 2 + ["conc"] * 3 + ["stucco"] * 3 + ["conc"]
    n = len(RING)
    W = [WF(RING[i], RING[(i + 1) % n]) for i in range(n)]
    for i, (w, mt) in enumerate(zip(W, mats)):
        if mt is None:
            continue
        under = i in (7, 8, 9, 10)                                          # below the overhang: up to its underside
        m.quad(w, 0, w.L, BOT, SOF if under or i == 6 else RIM, mt)
        if not under and i != 6:
            m.wbox(w, 0, w.L, -0.3, 0.0, RIM - 0.45, RIM, "conc", skip="FBLR")
    m.poly([(*p, DECK) for p in RING], "roof", (0, 0, 1))
    front, wall2, lob, side, north = W[0], W[5], W[7], W[8], W[-1]
    # restaurant at the corner: windows under black awnings on both faces
    z = -0.05
    shop(m, front, 0.6, 14.6, 0.55, 2.75)
    awning(m, front, 0.1, 15.1)
    L = north.L
    shop(m, north, L - 6.0, L - 0.6, 0.45, 2.75)
    awning(m, north, L - 6.4, L - 0.1)
    shop(m, north, L - 24.4, L - 12.9, 0.45, 2.75)
    awning(m, north, L - 24.9, L - 12.4)
    door(m, front, 11.4, 0.12, "restaurant, plaza side", 239)
    door(m, north, L - 14.4, -0.12, "shop on the parking lot", 329)
    door(m, north, 15.2, -0.2, None, 329, note=False, glass=False)
    shop(m, north, 1.0, 7.5, 0.3, 2.9)
    m.quad(front, 0.0, front.L, BOT, 0.55, "conc", 0.03)
    # dark gap between the concrete and the leaning blue front
    uface(m, -23.3, rect(LOBN, AV0, RIM - 0.4, SOF), "navy")
    level(m, UL(SOF), -23.3, LOBN, AV0, SOF, "navy", -1)
    m.poly([(-23.9, LOBN, RIM - 0.03), (-23.9, -5.3, RIM - 0.03), (-25.2, -1.3, RIM - 0.03), (-23.9, -0.9, RIM - 0.03), (-23.9, 0.5, RIM - 0.03), (-24.1, AV0, RIM - 0.03), (-23.3, AV0, RIM - 0.03), (-23.3, LOBN, RIM - 0.03)], "conc", (0, 0, 1))
    # poster cases, programme screen and lettering on the plaza wall
    for i, v in enumerate((-6.9, -9.2, -11.6, -13.9)):
        s = wall2.s_of((-23.9, v)) if v > -5.3 else -5.3 - v
        k = "poster%d" % (i % 4)
        m.wbox(wall2, s - 0.72, s + 0.72, 0.0, 0.09, 0.95, 3.0, "frame", skip="KB")
        m.quad(wall2, s - 0.62, s + 0.62, 1.05, 2.9, k, 0.10)
        if not m.lod:
            m.quad(wall2, s - 0.62, s + 0.62, 1.05, 1.45, "cream", 0.104)
            m.quad(wall2, s - 0.45 + 0.1 * i, s + 0.25, 1.75, 2.25 + 0.1 * i, ("white", "yellow", "sky", "navy")[i], 0.106)
    m.wbox(wall2, 3.3, 9.7, 0.0, 0.32, 3.45, 5.55, "frame", skip="K")
    m.quad(wall2, 3.4, 9.6, 3.55, 4.85, "led", 0.33)
    m.quad(wall2, 3.4, 9.6, 4.92, 5.5, "band", 0.33)
    m.text(lambda x, y, o: wall2.P(6.5 + x * 0.9, 5.06 + y, 0.33 + o), "HAMMER THEATRE CENTER", 0.30, "white", thick=0.02, back=0.0)
    m.text(lambda x, y, o: wall2.P(6.5 + x, 4.3 + y, 0.33 + o), "NOW ON STAGE", 0.36, "yellow", thick=0.015, back=0.0)
    m.text(lambda x, y, o: wall2.P(6.5 + x, 3.8 + y, 0.33 + o), "MUSIC  DANCE  FILM", 0.22, "white", thick=0.015, back=0.0)
    # lobby: glass, two double doors, blue round posts, underside with lights
    g = 0.44
    m.glazing(lob, 0, lob.L, g - 0.1, SOF, 1.11, transoms=(2.85, 4.3), d=0.12)
    m.glazing(side, 0, side.L, g - 0.1, SOF, 1.25, transoms=(2.85, 4.3), d=0.12)
    for w in (lob, side):
        m.quad(w, 0, w.L, BOT, g + 0.12, "navy", 0.13)
        m.wbox(w, 0, w.L, 0.0, 0.13, g + 0.10, g + 0.12, "navy", skip="KBLR")
    for s in (4.45, 6.65):
        door(m, lob, s, g + 0.01, "lobby doors, plaza", 239, 2.35, out=0.14)
    m.poly([(UL(SOF), LOBN, SOF), (UL(SOF), BV0, SOF), (BACK, BV0, SOF), (BACK, LOBV, SOF), (LOBU, LOBV, SOF), (LOBU, LOBN, SOF)], "navy", (0, 0, -1))
    for u, v in ((-24.55, -17.0), (LOBU - 0.42, LOBV - 0.42)):
        m.cyl((u, v, BOT), (u, v, 6.35 if v > -20 else SOF), 0.30, "blue", 8 if m.lod else 20)
    for u, v in () if m.lod else [(x, y) for x in (-23.4, -21.8) for y in (-16.6, -19.4, -22.2, -25.4)] + [(x, -25.6) for x in (-18, -15, -12, -9)]:
        m.cyl((u, v, SOF - 0.03), (u, v, SOF + 0.01), 0.11, "cream", 10, caps=True)
    # glass porch on the paseo with light frames
    u0, u1, v0, h = -17.0, -10.6, -26.3, 3.05
    m.box(u0 - 0.06, u1 + 0.06, v0 - 0.06, LOBV, h, h + 0.22, "steel", skip="N")
    for w, a in ((WF((u0, LOBV), (u0, v0)), 1.05), (WF((u0, v0), (u1, v0)), 1.07), (WF((u1, v0), (u1, LOBV)), 1.05)):
        m.glazing(w, 0, w.L, g - 0.3, h, a, transoms=(2.45,), frame="steel", d=0.05)
    w = WF((u0, v0), (u1, v0))
    door(m, w, w.L / 2, g + 0.01, "lobby doors, paseo", 149, 1.95, out=0.06, frame="steel", leaf_mat="steel")
    # dark wall with the box office under the narrow tower
    w = W[10]
    shop(m, w, 11.4, 15.2, 1.1, 2.7)
    m.wbox(w, 11.2, 15.6, 0.0, 0.10, 2.95, 3.55, "navy", skip="K")
    m.text(lambda x, y, o: w.P(13.4 + x, 3.1 + y, 0.10 + o), "BOX OFFICE", 0.30, "arc", thick=0.03, spacing=1.25)
    m.wbox(w, 2.0, 3.2, 0.0, 0.08, 1.0, 2.7, "frame", skip="K")
    m.quad(w, 2.08, 3.12, 1.08, 2.62, "poster1", 0.085)
    entrance(m, W[13])
    third_street(m, W[14], W[16])


def entrance(m, w):
    """149 side at 3rd Street: white double doors in a glass front, programme screen and sign above. w ends at the corner."""
    L, z = w.L, 0.52
    m.glazing(w, L - 6.1, L - 0.4, z + 0.05, 2.85, 1.15, out=0.03, frame="white", d=0.08)
    door(m, w, L - 5.0, z + 0.01, "3rd Street doors", 149, 2.25, out=0.08, frame="white", leaf_mat="white")
    m.wbox(w, L - 6.15, L - 0.05, 0.0, 0.16, 3.40, 5.00, "frame", skip="K")
    m.quad(w, L - 6.05, L - 0.15, 3.5, 4.92, "led", 0.17)
    m.wbox(w, L - 6.15, L - 0.05, 0.0, 0.16, 5.02, 5.72, "band", skip="K")
    m.text(lambda x, y, o: w.P(L - 3.1 + x * 0.95, 5.2 + y, 0.16 + o), "HAMMER THEATRE CENTER", 0.34, "white", thick=0.02, back=0.0)
    m.text(lambda x, y, o: w.P(L - 3.1 + x, 4.1 + y, 0.17 + o), "NOW ON STAGE", 0.40, "yellow", thick=0.015, back=0.0)
    # raised piece behind it: light pier, ribbed grey metal to the street (city photo and lidar, 8.8 m)
    a, b, c, d = (20.0, -16.6), (24.1, -15.68), (22.0, -5.4), (19.7, -5.6)
    m.quad(WF(a, b), 0, WF(a, b).L, RIM - 0.1, 8.8, "conc")
    e = WF(b, c)
    m.quad(e, 0, e.L, DECK, 6.7, "conc")
    rib(m, [e.P(0, 6.7, 0.08), e.P(e.L, 6.7, 0.08), e.P(e.L, 8.86, 0.08), e.P(0, 8.86, 0.08)], e.n3(), "ribgrey")
    m.poly([e.P(0, 6.7, 0), e.P(e.L, 6.7, 0), e.P(e.L, 6.7, 0.08), e.P(0, 6.7, 0.08)], "steel", (0, 0, -1))
    m.quad(WF(c, d), 0, WF(c, d).L, DECK, 8.8, "conc")
    m.quad(WF(d, a), 0, WF(d, a).L, DECK, 8.8, "conc")
    m.poly([(*p, 8.86) for p in (a, e.P(0, 0, 0.08)[:2], e.P(e.L, 0, 0.08)[:2], d)], "white", (0, 0, 1))


def third_street(m, a, b):
    z = -0.32
    shop(m, a, 0.5, 8.2, 0.35, 2.85, 1.9)
    shop(m, a, 9.6, 11.6, 0.35, 2.85, 1.0)
    door(m, a, 13.4, z, None, 59, note=False, glass=False)
    door(m, a, 16.2, z, None, 59, note=False, glass=False)
    if not m.lod:
        p = b.P(10.2, 0)
        DOORS.append(("roll-up loading door", p[0], p[1], 59, 5.8, z - 0.1, 4.0))
    m.wbox(b, 7.3, 13.1, 0.0, 0.05, BOT, 4.0, "roll", skip="KB")
    m.hjoints(b, 7.3, 13.1, [z + 0.22 * i for i in range(1, 20)], 0.05, w=0.03)
    for x in (7.1, 13.1):
        m.wbox(b, x, x + 0.2, 0.0, 0.14, BOT, 4.2, "olive", skip="KB")
    m.wbox(b, 7.1, 13.3, 0.0, 0.14, 4.0, 4.2, "olive", skip="K")
    if not m.lod:
        for s in (5.9, 14.2):
            for i in range(6):
                m.wbox(b, s, s + 0.4, 0.0, 0.03, 2.9 + 0.2 * i, 3.0 + 0.2 * i, "joint", skip="K")
        for s in (6.6, 13.9):
            m.cyl(b.P(s, BOT, 0.7), b.P(s, 0.55, 0.7), 0.09, "yellow", 10, caps=True)
    door(m, b, 16.0, z, None, 59, note=False, glass=False, leaf=0.6)
    m.wbox(b, 17.4, b.L, -0.3, 0.10, BOT, RIM + 0.35, "stucco", skip="KB")
    shop(m, b, 18.2, 26.0, 0.1, 2.9, 1.3, out=0.13)
    door(m, b, 19.5, z, "shop on 3rd Street", 59, out=0.15)


# ------------------------------------------------------------------------------------------------- back parts
def spine(m):
    u0, u1, v0 = BACK, 8.4, -32.1                                           # narrow tower over the paseo
    lo, top = 3.4, 18.15
    uface(m, u0, rect(v0, BV0, lo, top), "blue", -1)
    vface(m, v0, rect(u0, u1, lo, top), "blue", -1)
    uface(m, u1, rect(v0, -18.0, lo, top), "blue", 1)
    for wf in (WF((u0, BV0), (u0, v0)), WF((u0, v0), (u1, v0)), WF((u1, v0), (u1, BV0))):
        m.hjoints(wf, 0, wf.L, [lo + 0.95 * i for i in range(1, 16)], w=0.05)
    level(m, u0, u1, v0, -26.6, lo, "navy", -1)
    m.cyl(((u0 + u1) / 2, v0 + 0.9, BOT), ((u0 + u1) / 2, v0 + 0.9, lo + 0.05), 0.26, "blue", 8 if m.lod else 18)
    level(m, u0, u1, v0, -18.0, top, "roof")
    m.box(u0, 7.9, -18.0, AV0, TERR, 19.15, "blue", skip="BW", top="roof")
    # small terrace in the corner between the flank and the tower
    t = [(-3.9, BV0), (u0, v0), (u0, BV0)]
    w = WF(t[0], t[1])
    rib(m, [w.P(0, 5.0), w.P(w.L, 5.0), w.P(w.L, 6.45), w.P(0, 6.45)], w.n3())
    m.poly([(*p, 5.0) for p in t], "navy", (0, 0, -1))
    m.poly([(*p, 6.3) for p in t], "roof", (0, 0, 1))
    m.rail((*w.P(0.5, 0, -0.1)[:2], 6.4), (*w.P(w.L - 0.1, 0, -0.1)[:2], 6.4), 0.9, 1.3, bars=2, mat="trim")
    # low roof towards 3rd Street and the leaning louvred screen
    st = lambda v: min(21.35, 21.3 + (v + 8.0) * 0.375)  # noqa: E731
    level(m, u1, 14.3, -26.9, -18.0, 13.95, "roof")
    level(m, 7.9, 14.3, -18.0, 1.6, 17.0, "roof")
    vface(m, -18.0, rect(7.9, 14.3, 13.9, 17.0), "inner", -1)
    vface(m, -18.0, rect(BACK, 7.9, 17.9, 19.15), "blue", -1)
    vface(m, 1.6, rect(BACK, 14.3, 17.0, 21.35), "inner", -1)
    vface(m, -26.9, [(u1, RIM), (14.3, RIM), (14.3, st(-26.9)), (u1, 14.2)], "rib", -1)
    uface(m, 14.3, [(-26.9, RIM), (-17.0, RIM), (-17.0, st(-17.0)), (-26.9, st(-26.9))], "rib", 1)
    N = (0.96, 0, 0.17)
    for a, b, fa, fb in ((-17.0, -8.0, 14.5, 15.9), (-8.0, 1.6, 15.9, 17.4)):
        rib(m, [(fa, a, DECK), (fb, b, DECK), (14.3, b, st(b)), (14.3, a, st(a))], N, flat=True)
        m.poly([(14.25, a, 13.9), (14.25, b, 13.9), (14.25, b, st(b)), (14.25, a, st(a))], "inner", (-1, 0, 0))
    m.poly([(14.25, -26.9, 13.9), (14.25, -17.0, 13.9), (14.25, -17.0, st(-17.0)), (14.25, -26.9, st(-26.9))], "inner", (-1, 0, 0))
    vface(m, 1.6, [(BACK, DECK), (17.4, DECK), (14.3, 21.35), (BACK, 21.35)], "rib", 1, flat=True)
    # its north end steps back behind the left block
    vn = lambda z: 15.0 - (z - DECK) * 4.0 / 16.5                           # louvres leaning to the parking lot too  # noqa: E731
    e0, e1, w1 = (12.5, vn(DECK), DECK), (11.6, vn(21.35), 21.35), (9.0, vn(21.35), 21.35)
    rib(m, [(13.9, 1.6, DECK), e0, e1, (12.7, 1.6, 21.35)], (0.96, 0.2, 0.12), flat=True)
    rib(m, [(BACK, vn(DECK), DECK), e0, e1, w1, (6.8, vn(17.4), 17.4), (BACK, vn(14.0), 14.0)], (0, 0.97, 0.24), flat=True)
    uface(m, BACK, [(AV1, DECK), (vn(DECK), DECK), (AV1, DECK + (15.0 - AV1) * 16.5 / 4.0)], "rib", -1)
    m.poly([(12.7, 1.6, 21.35), e1, w1, (9.0, 1.6, 21.35)], "inner", (0, 0, 1))
    m.poly([(BACK, 1.6, 17.4), (9.0, 1.6, 17.4), (9.0, vn(17.4), 17.4), (BACK, vn(17.4), 17.4)], "roof", (0, 0, 1))
    m.poly([(9.0, 1.6, 17.4), (9.0, vn(17.4), 17.4), w1, (9.0, 1.6, 21.35)], "inner", (-1, 0, 0))
    for u0, u1, v0, v1, z0, h in ((9.0, 12.6, -11.2, -7.4, 17.0, 1.9), (9.4, 12.8, -16.6, -12.2, 17.0, 2.2), (8.6, 11.6, -5.0, -2.2, 17.0, 1.2), (10.6, 13.0, -22.6, -20.8, 13.95, 1.2),
                                  (-0.6 + 3.8, 4.2, -25.6, -19.4, BROOF, 1.0)):
        m.box(u0, u1, v0, v1, z0, z0 + h, "unit", skip="B")


# ------------------------------------------------------------------------------------------------- outside: steps and low walls
AX = geo.norm((-6.0, -1.4, 0.0))                                            # along the entrance wall, away from the corner
OX = (-AX[1], AX[0], 0.0)                                                   # out of it, to the paseo
OX = OX if OX[1] < 0 else mul(OX, -1.0)
G = lambda a, o: (CORNER[0] + AX[0] * a + OX[0] * o, CORNER[1] + AX[1] * a + OX[1] * o)  # noqa: E731
LAND, FOOTZ, RISERS, RUN, STOP, SLEN = 0.52, -0.35, 5, 0.42, 2.75, 10.4
BENCH = [(-33.7, 0.3), (-32.7, -4.4), (-31.0, -9.3), (-28.9, -13.9), (-26.3, -18.2)]
LOWW = [(17.6, -28.9), (30.3, -25.5)]


def thick(line, w):
    """Outline of a wall w thick along a polyline."""
    out = []
    for sg in (1, -1):
        pts = []
        for i, p in enumerate(line):
            a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            pts.append((p[0] + (b[1] - a[1]) / d * sg * w / 2, p[1] - (b[0] - a[0]) / d * sg * w / 2))
        out += pts if sg == 1 else pts[::-1]
    return out


def outside(m):
    foot = STOP - (RISERS - 1) * RUN
    m.poly([(*G(a, o), LAND) for a, o in ((STOP, 0.0), (9.4, 0.0), (9.4, SLEN), (STOP, SLEN))], "conc", (0, 0, 1))
    for (a0, o0), (a1, o1) in (((9.4, 0), (9.4, SLEN)), ((9.4, SLEN), (STOP, SLEN))):
        w = WF(G(a0, o0), G(a1, o1))
        m.quad(w, 0, w.L, -0.9, LAND, "conc")
    w = WF(G(STOP, SLEN), G(STOP, 0.0))
    if m.lod:
        m.poly([(*G(STOP, 0), LAND), (*G(STOP, SLEN), LAND), (*G(foot, SLEN), FOOTZ), (*G(foot, 0), FOOTZ)], "conc", (0, 0, 1))
    else:
        m.stairs(w, 0, w.L, FOOTZ, LAND, RISERS, RUN, "conc", down_to=-0.9)
        h = (LAND - FOOTZ) / RISERS
        for i in range(RISERS - 1):
            m.quad(w, 0, w.L, LAND - h * i - 0.04, LAND - h * i, "joint", RUN * i + 0.006)
        for o in (0.35, 2.3, 4.25, 6.2, 8.15, SLEN - 0.25):
            m.rail((*G(STOP + 0.35, o), LAND), (*G(foot - 0.15, o), FOOTZ), 0.92, 1.1, bars=1, r=0.042)
    m.prism(thick(BENCH, 0.5), -0.7, 0.72, "conc", top="conc")
    m.prism(thick(LOWW, 0.75), -0.9, 1.15, "conc", top="conc")


def build(m):
    left_block(m)
    middle(m)
    right_block(m)
    sign_box(m)
    ground_floor(m)
    spine(m)
    outside(m)


# ------------------------------------------------------------------------------------------------- where players walk
def disc(u, v, r, n=8):
    return [(u + r * math.cos(math.tau * i / n), v + r * math.sin(math.tau * i / n)) for i in range(n)]


def solids():
    """Ground-level outlines with their upper height."""
    porch = [(-17.06, -26.36), (-10.54, -26.36), (-10.54, LOBV), (-17.06, LOBV)]
    return [(RING, RIM), (porch, 3.27), (disc(-24.55, -17.0, 0.3), SOF), (disc(LOBU - 0.42, LOBV - 0.42, 0.3), SOF), (disc(6.5, -31.2, 0.26), 3.4),
            (thick(BENCH, 0.5), 0.72), (thick(LOWW, 0.75), 1.15)]


def structure():
    foot = STOP - (RISERS - 1) * RUN
    q = lambda a0, a1: [G(a1, 0.0), G(a1, SLEN), G(a0, SLEN), G(a0, 0.0)]  # noqa: E731
    floors = [("3rd Street landing", q(STOP, 9.4), LAND, None, None),
              ("3rd Street steps", q(foot - 0.1, STOP), None, (G(foot - RUN, 0.0), FOOTZ, G(STOP, 0.0), LAND), (LAND - FOOTZ) / RISERS)]
    walls = [(G(STOP + 0.35, o), G(foot - 0.15, o), FOOTZ - 0.3, LAND + 0.9) for o in (0.35, 2.3, 4.25, 6.2, 8.15, SLEN - 0.25)]
    over = [(FF(SOF), BV0), (BACK, BV0), (BACK, -32.1), (8.4, -32.1), (8.4, -26.6), (14.0, -26.6), (14.0, 1.6), (BACK, AV1), (AU, AV1), (AU, AV0), (UL(SOF), AV0)]
    blocks = [(r, BOT, hi) for r, hi in solids()] + [(over, SOF, TOP), ([(SU, SV0), (-24.0, SV0), (-24.0, SV1), (SU, SV1)], 6.35, HEAD)]
    terrain = [("ground under the 3rd Street steps", q(foot - 0.45, STOP + 0.3), FOOTZ - 0.03)]
    return floors, walls, blocks, terrain


def collision():
    return [r for r, _ in solids()]
