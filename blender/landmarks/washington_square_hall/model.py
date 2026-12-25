"""Washington Square Hall (1932): all dimensions and all geometry.

Plan in the building's grid frame (u, v), origin at the manifest anchor: +u looks along compass 59 degrees, +v along 329.
4th Street is the -u side, the paseo the -v side. Heights are meters above baseY (0.31). Where a number comes from:
    MAP    the OSM outline (walls stand on it)
    LIDAR  the county survey of 2020: heights about +-0.1 m
    PHOTO  scaled from photographs against edges known from the lidar: about +-0.2 m
    GUESS  not visible in any reference; listed in GUESSED
"""
import math

from kit import Hole, Kit, capitals, offset_path, stroke
from lib.geo import WF, add, mul
import tex

NAME = "washington_square_hall"
OSM_ID = 25774768
THETA = 30.7747
BOTTOM = -1.0                        # the ground runs from -0.55 to +0.75 along the walls

# ---- roof. LIDAR
Z, OV, SL, RUN = 9.62, 0.42, 0.40, 7.41          # tile edge, eave depth, slope, plan depth of the tile ring
ZW, SLW = 9.05, 0.40                              # south wing
DECK = 11.0
CREST = Z + SL * RUN
DROP = 0.22
# ---- levels. PHOTO
FLOOR = 0.90
BASE_T, SILL_T = 1.70, 1.78
STR0, STR1 = 6.04, 6.20                           # string course
LOW, UP = (1.92, 4.72), (6.36, 8.98)

GUESSED = ["courtyard side (329, and 59 of the north wing): windows in the rhythm of the front, door and ramp at the spot of the 2024 map",
           "149 side right of the south wing, gable wall of the south wing: windows", "north part of the 59 end and the upper floor there",
           "window count left of the entrance (the pepper trees hide most of it)", "back wall and doors inside the entrance arch",
           "loading ramp in front of the basement openings left out: the ground stays level", "rooftop box (lidar gives plan and height only)"]

S, W, E_, N1, CW, N2, NW, N3 = -18.15, -28.05, 39.67, 4.78, -4.87, 36.46, -18.85, 25.87          # MAP
G0, G1, G2, G3, GN, GS = 0.28, 1.28, 15.28, 16.30, -22.36, -23.35
P = [(W, S), (G0, S), (G0, GN), (G1, GN), (G1, GS), (G2, GS), (G2, GN), (G3, GN), (G3, S), (E_, S), (E_, N1), (CW, N1), (CW, N2), (NW, N2), (NW, N3), (W, N3),
     (W, -3.20), (-28.35, -3.20), (-28.35, -9.43), (W, -9.43)]
PASEO, WING_W, C1, C2, WING_S, C3, C4, WING_E, PASEO2, EAST, COURT, COURT_W, NORTH, NORTH_W, NORTH_S, STREET, BAY_N, BAY, BAY_S, BLANK = range(20)

BW = 6.23                                        # the entrance bay
BC = BW / 2
AR, ACROWN = 1.22, 4.36                          # entrance arch: radius, crown
UR, UZ, USILL = 1.28, 8.50, 6.58                 # arch over the twin windows: radius, springing, sill
INS, SH0, SH1 = 0.55, 5.40, 6.40                 # the shoulders of the bay
GE, GP = 10.28, 11.42                            # gable: foot, peak
PIER = -0.12
RISE, TREAD = 1.395 / 9, 0.34
RED_W, GREY_W = 1.75, 2.35                       # half widths of the two flights
O_RED = 0.32                                     # top nosing in front of the wall
O_L0 = O_RED + 4 * TREAD                         # landing starts
O_L1 = O_L0 + 2.10                               # landing ends, grey steps begin
Z_LAND = FLOOR - 5 * RISE
Z_WALK = FLOOR - 9 * RISE
RAMP = (12.2, 2.2, 0.10)                         # GUESS: ramp in the court: start of landing (s), length of landing, foot height


class Model(Kit):
    swatches = tex.swatch_uvs()
    strips = tex.strips()
    pictures = tex.pictures()
    far = {"brick": "brickfar", "brickred": "brickfar", "concrete": "deck"}


def wall(i):
    return WF(P[i], P[(i + 1) % len(P)])


# ------------------------------------------------------------------------------------------------- windows
def win(m, wf, s, w, z, arch=False, depth=0.20, leaves=2, cols=2, rows=3, frame="sage", sill=True, transom=None):
    """One window with its reveal. Returns the hole (None in the far model)."""
    h = Hole(s - w / 2, s + w / 2, z[0], z[1], arch=arch)
    m.tag = "windows"
    if m.lod:
        m.window(wf, h, 0.012, pic="win")
        return None
    m.reveal(wf, h, 0.0, -depth, "stucco")
    m.window(wf, h, -depth, frame=frame, fw=0.07, transom=transom, top_cols=cols * leaves, leaves=leaves, cols=cols, rows=rows, fan=False, blind_p=0.55)
    if sill:
        m.wbox(wf, h.s0 - 0.05, h.s1 + 0.05, 0.0, 0.06, z[0] - 0.09, z[0], "white", skip="K")
    return h


def triple(m, wf, c, z, lattice=False):
    """Narrow, wide, narrow with slim piers between them; upper ones carry carved lattice panels on the piers."""
    if m.lod:
        for s, w in ((c - 1.68, 0.95), (c, 1.5), (c + 1.68, 0.95)):
            win(m, wf, s, w, z)
        return []
    out = [win(m, wf, c - 1.68, 0.95, z, leaves=1, sill=False), win(m, wf, c, 1.50, z, sill=False), win(m, wf, c + 1.68, 0.95, z, leaves=1, sill=False)]
    m.wbox(wf, c - 2.22, c + 2.22, 0.0, 0.06, z[0] - 0.09, z[0], "white", skip="K")
    if lattice:
        m.tag = "ornament"
        for s in (c - 0.977, c + 0.977):
            a, b, z0, z1 = s - 0.19, s + 0.19, z[0] + 0.02, z[0] + 1.36
            for q in ((a, z0, a, z1), (b, z0, b, z1)):
                stroke(m, wf, q[:2], q[2:], 0.05, 0.0, 0.07, "stone")
            n = 4
            for k in range(n):
                y0, y1 = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
                stroke(m, wf, (a, y0), (b, y1), 0.045, 0.0, 0.055, "stone")
                stroke(m, wf, (b, y0), (a, y1), 0.045, 0.0, 0.050, "stone")
            stroke(m, wf, (a - 0.02, z1), (b + 0.02, z1), 0.07, 0.0, 0.08, "stone")
    return out


def face(m, i, holes, top=Z - DROP + 0.03, s0=0.0, s1=None, z0=None):
    m.tag = "walls"
    m.wallgrid(wall(i), SILL_T - 0.1 if z0 is None else z0, top, "stucco", [h for h in holes if h is not None], s0=s0, s1=s1)


def row(m, i, centres, w, z, **k):
    wf = wall(i)
    return [win(m, wf, s, w, z, **k) for s in centres]


def bays(L, n, m0, m1):
    return [m0 + (L - m0 - m1) * (k + 0.5) / n for k in range(n)]


def moulding(m, wf, s, w, z):
    """The small shaped cap over the tall ground floor windows of the east end."""
    if m.lod:
        return
    m.tag = "ornament"
    m.wbox(wf, s - w / 2 - 0.14, s + w / 2 + 0.14, 0, 0.09, z + 0.12, z + 0.20, "stucco", skip="K")
    m.wbox(wf, s - w / 2 - 0.08, s + w / 2 + 0.08, 0, 0.05, z + 0.05, z + 0.12, "stucco", skip="K")


# ------------------------------------------------------------------------------------------------- the long walls
def basement(m):
    """149 side: the brick base stands over a row of openings between white fins. PHOTO"""
    wf = wall(PASEO)
    m.tag = "basement"
    a, b = 1.2, 12.4
    zt = 0.36
    ss = [a + 0.95 + 1.86 * k for k in range(6)]
    hs = [Hole(s - 0.62, s + 0.62, -0.55, zt - 0.04) for s in ss]
    if m.lod:
        m.quad(wf, 0, wf.L, BOTTOM, zt, 0.0, "stucco")
        for h in hs:
            m.quad(wf, h.s0, h.s1, h.z0, h.z1, 0.012, "glass")
        return
    m.wallgrid(wf, BOTTOM, zt, "stucco", hs)
    for h in hs:
        m.reveal(wf, h, 0.0, -0.45, "stucco")
        m.window(wf, h, -0.45, frame="sage", leaves=2, cols=1, rows=1, blind=None)
    for s in [a + 1.86 * k for k in range(7)]:
        m.wprofile(wf, [(0.0, BOTTOM), (0.42, BOTTOM), (0.42, -0.45), (0.05, zt), (0.0, zt)], s - 0.10, s + 0.10, "stucco")


def paseo(m):
    wf = wall(PASEO)
    hs = []
    for c in (3.55, 16.1, 23.2):
        hs += triple(m, wf, c, LOW) + triple(m, wf, c, UP, lattice=True)
    hs += row(m, PASEO, (9.3, 11.1), 0.95, UP, leaves=1)
    face(m, PASEO, hs)
    basement(m)
    if not m.lod:
        m.tag = "ornament"
        for s in (9.75, 10.65):                              # two carved ovals
            pts = [(s + 0.21 * math.cos(math.tau * k / 16), 3.75 + 0.62 * math.sin(math.tau * k / 16)) for k in range(16)]
            m.poly([wf.P(x, y, 0.09) for x, y in pts], "terracotta", wf.n3())
            for k in range(16):
                (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % 16]
                m.poly([wf.P(x0, y0, 0), wf.P(x1, y1, 0), wf.P(x1, y1, 0.09), wf.P(x0, y0, 0.09)], "terracotta", add(mul(wf.d3(), (x0 + x1) / 2 - s), (0, 0, (y0 + y1) / 2 - 3.75)))
            for k in range(5):
                stroke(m, wf, (s - 0.13, 3.35 + 0.2 * k), (s + 0.13, 3.35 + 0.2 * k), 0.07, 0.09, 0.13, "stoned")
    m.downpipe(wf, 7.6, Z, 0.4, eave_out=OV)


def long_walls(m):
    # 4th Street, left of the entrance
    wf = wall(STREET)
    ss = bays(wf.L, 9, 0.9, 1.6)
    face(m, STREET, row(m, STREET, ss, 1.9, LOW) + row(m, STREET, ss, 1.9, UP))
    m.downpipe(wf, wf.L - 0.62, Z, -0.4, eave_out=OV)
    m.downpipe(wf, 0.45, Z, -0.4, eave_out=OV)
    # right of it: the blank wall
    face(m, BLANK, [])
    # paseo side, east part. GUESS
    wf = wall(PASEO2)
    ss = bays(wf.L, 7, 1.0, 0.8)
    face(m, PASEO2, row(m, PASEO2, ss, 1.7, LOW) + row(m, PASEO2, ss, 1.7, UP))
    m.downpipe(wf, wf.L - 0.4, Z, -0.4, mat="copper", eave_out=OV)
    # east end
    wf = wall(EAST)
    ss = bays(wf.L, 6, 0.9, 0.9)
    face(m, EAST, row(m, EAST, ss, 1.75, (1.92, 4.95), sill=False) + row(m, EAST, ss[:4], 1.7, UP))
    for s in ss:
        moulding(m, wf, s, 1.75, 4.95)
    m.downpipe(wf, (ss[4] + ss[5]) / 2, Z, -0.4, mat="copper", eave_out=OV)
    m.downpipe(wf, 0.4, Z, -0.4, mat="copper", eave_out=OV)
    # courtyard. GUESS
    wf = wall(COURT)
    ss = bays(wf.L, 14, 0.9, 1.2)
    face(m, COURT, row(m, COURT, ss, 1.8, LOW) + row(m, COURT, ss, 1.8, UP))
    for s in (0.4, (ss[6] + ss[7]) / 2, wf.L - 0.4):
        m.downpipe(wf, s, Z, 0.0, mat="copper", eave_out=OV)
    wf = wall(COURT_W)
    ss = [2.3, 5.3, 8.3, 11.3, 16.5, 19.5, 22.5]
    d = side_door(m, wf, 13.9)
    face(m, COURT_W, row(m, COURT_W, ss, 1.8, LOW) + row(m, COURT_W, ss[:4] + [13.9] + ss[4:], 1.8, UP) + [d], z0=FLOOR)
    m.downpipe(wf, 9.8, Z, 0.0, mat="copper", eave_out=OV)
    # north end and the walls toward the Science Building
    wf = wall(NORTH)
    top = lambda s: min(ZN(wf.P(s, 0)[0]), 30.0) - 0.05                        # noqa: E731
    top.breaks = [wf.L / 2]
    m.tag = "walls"
    m.wallgrid(wf, BOTTOM, 9.3, "stucco", top=top)
    face(m, NORTH_W, row(m, NORTH_W, (2.6, 5.6, 8.4), 1.7, UP))
    face(m, NORTH_S, row(m, NORTH_S, (2.7, 6.3), 1.8, UP))


def ZN(u):
    """Roof height over the north wing."""
    return Z + SL * min(u - (NW - OV), (CW + OV) - u)


def ZS(u):
    """Roof height over the south wing."""
    return ZW + SLW * min(u - (G0 - OV), (G3 + OV) - u)


def side_door(m, wf, s, w=1.9, zt=3.55):
    """Pair of glazed doors with a transom light, closed, part of the mesh. GUESS"""
    h = Hole(s - w / 2, s + w / 2, FLOOR, zt)
    m.tag = "doors"
    if m.lod:
        m.quad(wf, h.s0, h.s1, FLOOR, zt, 0.012, "door")
        return None
    m.reveal(wf, h, 0.0, -0.3, "stucco", sill="deck")
    doors_panel(m, wf, s, w, FLOOR, zt, -0.3)
    return h


def doors_panel(m, wf, s, w, z0, zt, o):
    a, b, zd = s - w / 2, s + w / 2, z0 + 2.15
    m.quad(wf, a, b, z0, zt, o, "door")
    m.quad(wf, a + 0.08, b - 0.08, zd + 0.08, zt - 0.08, o + 0.012, "glass")
    m.wbox(wf, a, b, o, o + 0.06, zd - 0.04, zd + 0.06, "door", skip="K")
    m.wbox(wf, s - 0.03, s + 0.03, o, o + 0.05, zd + 0.06, zt, "door", skip="K")
    for sg in (-1, 1):
        x0, x1 = sorted((s + sg * 0.10, s + sg * (w / 2 - 0.12)))
        m.quad(wf, x0, x1, z0 + 0.32, zd - 0.14, o + 0.02, "glass")
        for x in (x0 - 0.02, x1 + 0.02):
            m.wbox(wf, x - 0.03, x + 0.03, o, o + 0.045, z0 + 0.02, zd - 0.04, "door", skip="K")
        m.wbox(wf, x0, x1, o, o + 0.045, z0 + 0.95, z0 + 1.05, "door", skip="K")
        x = s + sg * 0.16
        m.wbox(wf, x - 0.015, x + 0.015, o + 0.05, o + 0.10, z0 + 0.85, z0 + 1.35, "bronze")


# ------------------------------------------------------------------------------------------------- bands
def bands(m):
    """Brick base, white cap and string course, mitred round every corner."""
    m.tag = "bands"
    n = len(P)
    own = {BAY, C1, C2, C3, C4, NORTH, NORTH_W, NORTH_S, BAY_N, BAY_S}
    main = [i for i in range(n) if i not in own]
    m.ring_band(P, 0.0, 0.06, BOTTOM, BASE_T, "brick", edges=[i for i in main if i != PASEO])
    m.ring_band(P, 0.0, 0.06, 0.34, BASE_T, "brick", edges=[PASEO])
    m.ring_band(P, 0.0, 0.10, BASE_T, SILL_T, "white", edges=main, slope=0.03)
    m.ring_band(P, 0.0, 0.07, STR0, STR1, "stucco", edges=[i for i in main + [NORTH_W, NORTH_S] if i not in (BAY,)], slope=0.03)
    m.ring_band(P, 0.0, 0.06, BOTTOM, BASE_T, "brick", edges=[NORTH_W, NORTH_S], bottom=False)
    for i, a, b in ((STREET, wall(STREET).L - 0.11, wall(STREET).L), (BLANK, 0.0, 0.11)):               # close the bands against the bay
        w = wall(i)
        for o, z0, z1, mat in ((0.06, BOTTOM, BASE_T, "brick"), (0.10, BASE_T, SILL_T - 0.03, "white"), (0.07, STR0, STR1 - 0.03, "stucco")):
            m.wbox(w, a, b, 0.0, o, z0, z1, mat, skip="K")
    for i in (NORTH_W, NORTH_S):
        w = wall(i)
        m.quad(w, 0, w.L, BASE_T, SILL_T, 0.0, "stucco")


# ------------------------------------------------------------------------------------------------- entrance bay
def prism(m, wf, a, b, h, o0, o1, mat, under=True):
    """A sloping coping: its top edge runs from a = (s, z) to b, h high, between the planes o0 and o1."""
    A, B = a, b
    m.poly([wf.P(A[0], A[1] - h, o1), wf.P(B[0], B[1] - h, o1), wf.P(B[0], B[1], o1), wf.P(A[0], A[1], o1)], mat, wf.n3())
    m.poly([wf.P(A[0], A[1], o0), wf.P(A[0], A[1], o1), wf.P(B[0], B[1], o1), wf.P(B[0], B[1], o0)], mat, (0, 0, 1))
    m.poly([wf.P(A[0], A[1] - h, o0), wf.P(B[0], B[1] - h, o0), wf.P(B[0], B[1], o0), wf.P(A[0], A[1], o0)], mat, mul(wf.n3(), -1.0))
    if under:
        m.poly([wf.P(A[0], A[1] - h, o0), wf.P(A[0], A[1] - h, o1), wf.P(B[0], B[1] - h, o1), wf.P(B[0], B[1] - h, o0)], mat, (0, 0, -1))


def arc(c, r, z, n, a0=0.0, a1=math.pi):
    return [(c + r * math.cos(a0 + (a1 - a0) * k / n), z + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]


def gable_z(s):
    return GE + (GP - GE) * (1.0 - abs(s - BC) / (BC - INS))


def entrance(m):
    wf = wall(BAY)
    c, L = BC, BW
    seg = m.arc_seg
    n3 = wf.n3()
    # ---- wall: full width below, shoulders, narrower above
    door = Hole(c - AR, c + AR, FLOOR, ACROWN, arch=True)
    m.tag = "entrance walls"
    m.wallgrid(wf, SILL_T - 0.1, SH0, "stucco", [door])
    m.poly([wf.P(0, SH0), wf.P(L, SH0), wf.P(L - INS, SH1), wf.P(INS, SH1)], "stucco", n3)
    up = Hole(c - UR, c + UR, USILL, UZ + UR, arch=True)
    top = lambda s: gable_z(s)                                                 # noqa: E731
    top.breaks = [c]
    m.wallgrid(wf, SH1, GE - 0.05, "stucco", [up], INS, L - INS, top=top)
    for s0, s1, sg in ((0.0, INS, -1), (L, L - INS, 1)):
        a, b = min(s0, s1), max(s0, s1)
        m.poly([wf.P(s0, SH0, 0), wf.P(s1, SH1, 0), wf.P(s1, SH1, PIER), wf.P(s0, SH0, PIER)], "stucco", add(mul(wf.d3(), sg), (0, 0, 0.6)))
        m.poly([wf.P(s1, SH1, 0), wf.P(s1, GE, 0), wf.P(s1, GE, PIER), wf.P(s1, SH1, PIER)], "stucco", mul(wf.d3(), sg))
        m.quad(wf, a, b, SH0, GE - 0.10, PIER, "stucco")
        m.wbox(wf, a - (0.04 if sg < 0 else 0), b + (0.04 if sg > 0 else 0), -1.3, PIER + 0.04, GE - 0.10, GE + 0.02, "white", skip="")
        # the side of the bay, from the ground to above the eaves
        m.poly([wf.P(s0, BOTTOM, 0), wf.P(s0, SH0, 0), wf.P(s0, SH0, -0.32), wf.P(s0, BOTTOM, -0.32)], "stucco", mul(wf.d3(), sg))
        m.poly([wf.P(s0, SH0, PIER), wf.P(s0, GE - 0.1, PIER), wf.P(s0, GE - 0.1, -1.8), wf.P(s0, SH0, -1.8)], "stucco", mul(wf.d3(), sg))
    # ---- brick base on both sides of the arch
    m.tag = "entrance base"
    for a, b in ((-0.06, c - AR), (c + AR, L + 0.06)):
        m.wbox(wf, a, b, -0.35, 0.06, BOTTOM, BASE_T, "brick", skip="KB")
        m.wbox(wf, a - 0.02, b + 0.02 if b > c else b, -0.3, 0.09, BASE_T, SILL_T, "white", skip="KB")
    m.tag = "entrance steps"
    m.poly([wf.P(c - AR, FLOOR, O_RED), wf.P(c + AR, FLOOR, O_RED), wf.P(c + AR, FLOOR, -0.65), wf.P(c - AR, FLOOR, -0.65)], "paver", (0, 0, 1))
    # ---- arch: flower tiles on the face, dark tiles inside
    m.tag = "entrance arch"
    sp = ACROWN - AR
    loop = lambda r: [(c + r, SILL_T)] + arc(c, r, sp, seg) + [(c - r, SILL_T)]                       # noqa: E731
    r1 = AR + 0.18
    ri, ro = loop(AR), loop(r1)
    vb, vt, per, _ = m.strips["ring"]
    run = 0.0
    for k in range(len(ri) - 1):
        (a, b), (d, e) = (ri[k], ri[k + 1]), (ro[k], ro[k + 1])
        l = math.dist(d, e)
        m.poly([wf.P(*a, 0.03), wf.P(*b, 0.03), wf.P(*e, 0.03), wf.P(*d, 0.03)], "atlas", n3, uv=[(run / per, vb), ((run + l) / per, vb), ((run + l) / per, vt), (run / per, vt)])
        if not m.lod:
            mid = add(mul(wf.d3(), (d[0] + e[0]) / 2 - c), (0, 0, max(0.0, (d[1] + e[1]) / 2 - sp)))
            m.poly([wf.P(*d, 0), wf.P(*e, 0), wf.P(*e, 0.03), wf.P(*d, 0.03)], "stoned", mid)
        run += l
    vb, vt, per, _ = m.strips["vault"]
    run = 0.0
    for k in range(len(ri) - 1):
        a, b = ri[k], ri[k + 1]
        l = math.dist(a, b)
        mid = add(mul(wf.d3(), c - (a[0] + b[0]) / 2), (0, 0, -max(0.0, (a[1] + b[1]) / 2 - sp)))
        m.poly([wf.P(*a, 0.03), wf.P(*b, 0.03), wf.P(*b, -0.63), wf.P(*a, -0.63)], "atlas", mid, uv=[(run / per, vb), ((run + l) / per, vb), ((run + l) / per, vt), (run / per, vt)])
        run += l
    for s, sg in ((c - AR, 1), (c + AR, -1)):
        m.poly([wf.P(s, FLOOR, 0.06), wf.P(s, SILL_T, 0.06), wf.P(s, SILL_T, -0.63), wf.P(s, FLOOR, -0.63)], "tiledark", mul(wf.d3(), sg))
    porch(m, wf, c)
    twin(m, wf, c, seg)
    balcony(m, wf, c)
    lanterns(m, wf, c)
    front_steps(m, wf, c)


def porch(m, wf, c):
    """The room behind the arch, with a pair of glazed doors at the back. GUESS"""
    m.tag = "porch"
    o0, o1, half, zc = -0.63, -2.6, 1.62, 4.62
    if m.lod:
        m.poly([wf.P(x, z, -0.63) for x, z in Hole(c - AR, c + AR, FLOOR, ACROWN, arch=True).loop(m.arc_seg)], "dark", wf.n3())
        return
    m.poly([wf.P(c - half, FLOOR, o0), wf.P(c + half, FLOOR, o0), wf.P(c + half, FLOOR, o1), wf.P(c - half, FLOOR, o1)], "paver", (0, 0, 1))
    m.poly([wf.P(c - half, zc, o0), wf.P(c + half, zc, o0), wf.P(c + half, zc, o1), wf.P(c - half, zc, o1)], "plaster", (0, 0, -1))
    for s, sg in ((c - half, 1), (c + half, -1)):
        m.poly([wf.P(s, FLOOR, o0), wf.P(s, zc, o0), wf.P(s, zc, o1), wf.P(s, FLOOR, o1)], "plaster", mul(wf.d3(), sg))
    h = Hole(c - 1.05, c + 1.05, FLOOR, 4.0)
    m.wallgrid(wf, FLOOR, zc, "plaster", [h], c - half, c + half, out=o1)
    m.reveal(wf, h, o1, o1 - 0.12, "door")
    doors_panel(m, wf, c, 2.1, FLOOR, 4.0, o1 - 0.12)
    m.wbox(wf, c - 0.14, c + 0.14, -1.75, -1.47, zc - 0.34, zc - 0.02, "lamp", skip="T")


def twin(m, wf, c, seg):
    """Two round-headed windows in a stone panel, brick arch and white moulding round it, tile gable above, small cornice."""
    n3 = wf.n3()
    m.tag = "twin windows"
    D = -0.22
    up = Hole(c - UR, c + UR, USILL, UZ + UR, arch=True)
    r, x = 0.46, 0.60
    small = [Hole(c + sg * x - r, c + sg * x + r, USILL + 0.05, UZ + r, arch=True) for sg in (-1, 1)]
    if not m.lod:
        m.reveal(wf, up, 0.0, D, "brick", sill="stone")
        lp = up.loop(seg)
        # stone panel: a grid of the box, the round top cut out of a second one
        m.wallgrid(wf, USILL, UZ, "stone", [Hole(h.s0, h.s1, h.z0, UZ) for h in small], c - UR, c + UR, out=D)
        outer = arc(c, UR, UZ, seg)
        for sg, h in ((-1, small[0]), (1, small[1])):
            q = arc(h.c, r, UZ, seg // 2)
            for k in range(len(q) - 1):
                f = lambda p: (p[0], UZ + 0.03 + math.sqrt(max(0.0, UR ** 2 - (p[0] - c) ** 2)))      # noqa: E731
                m.poly([wf.P(*q[k + 1], D), wf.P(*q[k], D), wf.P(*f(q[k]), D), wf.P(*f(q[k + 1]), D)], "stone", n3)
        f = lambda s: UZ + math.sqrt(max(0.0, UR ** 2 - (s - c) ** 2))                                 # noqa: E731
        for a, b in ((c - UR, c - x - r), (c - x + r, c), (c, c + x - r), (c + x + r, c + UR)):
            for k in range(6):
                p, q = a + (b - a) * k / 6, a + (b - a) * (k + 1) / 6
                m.poly([wf.P(p, UZ, D), wf.P(q, UZ, D), wf.P(q, f(q) + 0.03, D), wf.P(p, f(p) + 0.03, D)], "stone", n3)
        for h in small:
            m.reveal(wf, h, D, D - 0.16, "stone")
            m.window(wf, h, D - 0.16, frame="sage", fw=0.06, leaves=1, cols=2, rows=2, blind_p=0.0)
            o = arc(h.c, r + 0.10, UZ, seg // 2)
            i = arc(h.c, r, UZ, seg // 2)
            for k in range(len(o) - 1):
                m.poly([wf.P(*i[k], D + 0.05), wf.P(*i[k + 1], D + 0.05), wf.P(*o[k + 1], D + 0.05), wf.P(*o[k], D + 0.05)], "white", n3)
        m.wbox(wf, c - 0.09, c + 0.09, D, D + 0.10, USILL, UZ + 0.05, "stone", skip="KB")              # the middle post
        m.wbox(wf, c - 0.14, c + 0.14, D, D + 0.14, UZ - 0.16, UZ + 0.02, "stoned", skip="K")
        for k in range(7):                                                                             # carving above it
            a = math.pi * (k + 1) / 8
            stroke(m, wf, (c + 0.10 * math.cos(a), 9.12 + 0.10 * math.sin(a)), (c + 0.34 * math.cos(a), 9.12 + 0.30 * math.sin(a)), 0.05, D, D + 0.05, "stoned")
    else:
        m.poly([wf.P(q[0], q[1], 0.012) for q in up.loop(seg)], "stone", n3)
        for h in small:
            m.poly([wf.P(q[0], q[1], 0.03) for q in h.loop(seg)], "glass", n3)
    # brick jambs and arch, then the white moulding
    r1, r2 = UR + 0.21, UR + 0.42
    for s0, s1 in ((c - r1, c - UR), (c + UR, c + r1)):
        m.quad(wf, s0, s1, USILL, UZ, 0.015, "brick")
        m.quad(wf, s0, s1, UZ - 0.001, UZ, 0.015, "brick")
    for ra, rb, o, mat in ((UR, r1, 0.015, "brickred"), (r1, r2, 0.07, "white")):
        a, b = arc(c, ra, UZ, seg), arc(c, rb, UZ, seg)
        for k in range(seg):
            m.poly([wf.P(*a[k], o), wf.P(*a[k + 1], o), wf.P(*b[k + 1], o), wf.P(*b[k], o)], mat, n3)
            if o > 0.05 and not m.lod:
                t = math.pi * (k + 0.5) / seg
                nn = add(mul(wf.d3(), math.cos(t)), (0, 0, math.sin(t)))
                m.poly([wf.P(*b[k], 0), wf.P(*b[k + 1], 0), wf.P(*b[k + 1], o), wf.P(*b[k], o)], mat, nn)
                m.poly([wf.P(*a[k], 0), wf.P(*a[k + 1], 0), wf.P(*a[k + 1], o), wf.P(*a[k], o)], mat, mul(nn, -1.0))
    if not m.lod:                                                                                      # joints of the brick arch
        for k in range(1, 30):
            t = math.pi * k / 30
            stroke(m, wf, (c + (UR + 0.01) * math.cos(t), UZ + (UR + 0.01) * math.sin(t)), (c + (r1 - 0.01) * math.cos(t), UZ + (r1 - 0.01) * math.sin(t)), 0.014, 0.0, 0.0165, "stone")
    # ---- glazed tile in the gable
    m.tag = "gable"
    u0, v0, u1, v1 = m.pictures["gable"]
    s0, s1, z0, z1 = c - 2.6, c + 2.6, 8.42, 8.42 + 2.9
    a0, a1 = INS + 0.10, BW - INS - 0.10
    n = 28 if not m.lod else 12
    xs = sorted({a0 + (a1 - a0) * k / n for k in range(n + 1)} | {c - r2, c + r2, c})
    uv = lambda s, z: (u0 + (u1 - u0) * (s - s0) / (s1 - s0), v0 + (v1 - v0) * (z - z0) / (z1 - z0))   # noqa: E731
    lo = lambda s: UZ + math.sqrt(max(0.0, r2 ** 2 - (s - c) ** 2)) if abs(s - c) < r2 else z0 + 0.02  # noqa: E731
    for a, b in zip(xs[:-1], xs[1:]):
        inside = abs((a + b) / 2 - c) < r2
        la, lb = (max(z0, lo(a)), max(z0, lo(b))) if inside else (z0, z0)
        if inside and abs(abs(a - c) - r2) < 1e-6:
            la = UZ
        if inside and abs(abs(b - c) - r2) < 1e-6:
            lb = UZ
        q = [(a, la), (b, lb), (b, gable_z(b) - 0.16), (a, gable_z(a) - 0.16)]
        m.poly([wf.P(s, z, 0.02) for s, z in q], "atlas", n3, uv=[uv(s, z) for s, z in q])
    # ---- coping and cornice
    for a, b in (((INS - 0.03, gable_z(INS) + 0.02), (c, GP + 0.04)), ((BW - INS + 0.03, gable_z(INS) + 0.02), (c, GP + 0.04))):
        prism(m, wf, a, b, 0.22, -0.45, 0.08, "white")
    for a, b in ((INS - 0.02, c - r1), (c + r1, BW - INS + 0.02)):
        m.wbox(wf, a, b, 0, 0.14, 8.30, 8.42, "white", skip="K")
        if not m.lod:
            k = 9
            for i in range(k):
                x0 = a + 0.03 + (b - a - 0.14) * i / (k - 1)
                m.wbox(wf, x0, x0 + 0.08, 0, 0.10, 8.17, 8.30, "stoned", skip="KT")


def balcony(m, wf, c):
    """Carved stone balustrade on two scrolled brackets. PHOTO"""
    m.tag = "balcony"
    h, d = 1.68, 0.78
    z0, z1, z2, z3 = 5.22, 5.42, 6.40, 6.56
    m.wbox(wf, c - h, c + h, 0, d, z0, z1, "stone", skip="K")
    if m.lod:
        m.wbox(wf, c - h, c + h, 0, d, z1, z3, "stone", skip="KB")
        return
    m.wbox(wf, c - h - 0.05, c + h + 0.05, 0, d + 0.05, z1 - 0.06, z1 + 0.02, "stoned", skip="K")
    m.wbox(wf, c - h - 0.02, c + h + 0.02, d - 0.18, d + 0.03, z2, z3, "stone", skip="")
    m.wbox(wf, c - h + 0.28, c + h - 0.28, d - 0.13, d - 0.01, z1, z1 + 0.10, "stone", skip="BLR")
    for sg in (-1, 1):
        a, b = sorted((c + sg * h, c + sg * (h - 0.30)))
        m.wbox(wf, a, b, d - 0.16, d, z1, z2, "stone", skip="TB")                                      # corner posts
        for z in (5.62, 5.92, 6.18):
            stroke(m, wf, ((a + b) / 2 - 0.07, z - 0.07), ((a + b) / 2 + 0.07, z + 0.07), 0.05, d, d + 0.03, "stoned")
            stroke(m, wf, ((a + b) / 2 - 0.07, z + 0.07), ((a + b) / 2 + 0.07, z - 0.07), 0.05, d, d + 0.028, "stoned")
        a, b = sorted((c + sg * h, c + sg * (h - 0.14)))
        m.wbox(wf, a, b, 0, d - 0.16, z1, z3, "stone", skip="KB")                                      # solid sides
        a, b = sorted((c + sg * (h - 0.02), c + sg * (h - 0.34)))
        m.wprofile(wf, [(0, 4.72), (0.10, 4.72), (0.20, 4.80), (0.24, 4.95), (0.44, 5.02), (0.62, 5.12), (0.66, z0), (0, z0)], a, b, "stone")
        m.wprofile(wf, [(0.10, 4.78), (0.22, 4.78), (0.28, 4.90), (0.22, 5.02), (0.10, 5.02)], a - 0.02, b + 0.02, "stoned")
    n = 7                                                                                              # pierced front
    a, b = c - h + 0.30, c + h - 0.30
    zl, zh = z1 + 0.10, z2
    for k in range(n):
        x0, x1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
        xm, zm = (x0 + x1) / 2, (zl + zh) / 2 + 0.06
        for p, q in (((x0, zl), (x0 + 0.02, zm - 0.12)), ((x0 + 0.02, zm - 0.12), (xm, zh)), ((x1, zl), (x1 - 0.02, zm - 0.12)), ((x1 - 0.02, zm - 0.12), (xm, zh)), ((x0, zm - 0.12), (xm, zl)), ((x1, zm - 0.12), (xm, zl))):
            stroke(m, wf, p, q, 0.055, d - 0.11, d - 0.03, "stone", back=True)
        stroke(m, wf, (x0, zm + 0.08), (x0, zh), 0.05, d - 0.11, d - 0.032, "stone", back=True)
    m.wbox(wf, c - 1.32, c + 1.32, 0, 0.05, 4.80, 5.16, "stoned", skip="K")                            # tablet between the brackets
    m.wbox(wf, c - 1.24, c + 1.24, 0.05, 0.07, 4.87, 5.09, "stone", skip="K")


def lanterns(m, wf, c):
    if m.lod:
        return
    m.tag = "lanterns"
    for s in (c - 2.28, c + 2.28):
        o = 0.40
        m.wbox(wf, s - 0.07, s + 0.07, 0, 0.10, 2.72, 2.95, "rail", skip="K")
        m.cyl(wf.P(s, 2.83, 0.05), wf.P(s, 2.83, o), 0.022, "rail", n=6)
        m.cyl(wf.P(s, 2.78, o), wf.P(s, 3.02, o), 0.035, "rail", n=6)
        m.cyl(wf.P(s, 3.02, o), wf.P(s, 3.10, o), 0.05, "rail", n=6, r1=0.10)
        m.cyl(wf.P(s, 3.10, o), wf.P(s, 3.56, o), 0.10, "lamp", n=6, r1=0.165, smooth=False)
        for k in range(6):
            t = math.tau * (k + 0.0) / 6
            m.cyl(add(wf.P(s, 3.10, o), (0.105 * math.cos(t), 0.105 * math.sin(t), 0)), add(wf.P(s, 3.56, o), (0.17 * math.cos(t), 0.17 * math.sin(t), 0)), 0.012, "rail", n=4)
        m.cyl(wf.P(s, 3.56, o), wf.P(s, 3.61, o), 0.21, "rail", n=6, caps=True, smooth=False)
        m.cyl(wf.P(s, 3.61, o), wf.P(s, 3.80, o), 0.20, "rail", n=6, r1=0.03, smooth=False)
        m.cyl(wf.P(s, 3.80, o), wf.P(s, 3.95, o), 0.014, "rail", n=4)


def front_steps(m, wf, c):
    """Five red tile steps, a landing, four concrete steps, low curbs and black rails. PHOTO"""
    m.tag = "entrance steps"
    lw = WF(wf.P(0, 0, O_RED)[:2], wf.P(wf.L, 0, O_RED)[:2])
    a, b = c - RED_W, c + RED_W
    m.poly([wf.P(a, FLOOR, 0.06), wf.P(b, FLOOR, 0.06), wf.P(b, FLOOR, O_RED), wf.P(a, FLOOR, O_RED)], "paver", (0, 0, 1))
    m.stairs(lw, a, b, Z_LAND, FLOOR, 5, TREAD, "paverd", tread="paver", down_to=BOTTOM)
    if not m.lod:
        for k in range(5):                                                                             # nosings
            o = O_RED + TREAD * k
            m.wbox(wf, a, b, o - 0.02, o + 0.025, FLOOR - k * RISE - 0.04, FLOOR - k * RISE + 0.003, "brickred", skip="KB")
    for s0, s1 in ((a - 0.80, a), (b, b + 0.80)):
        m.wbox(wf, s0, s1, 0.0, 1.15, BOTTOM, 0.72, "concrete", skip="KB")
    a, b = c - GREY_W, c + GREY_W
    m.poly([wf.P(a, Z_LAND, 0.06), wf.P(b, Z_LAND, 0.06), wf.P(b, Z_LAND, O_L1), wf.P(a, Z_LAND, O_L1)], "concrete", (0, 0, 1))
    gw = WF(wf.P(0, 0, O_L1)[:2], wf.P(wf.L, 0, O_L1)[:2])
    m.stairs(gw, a, b, Z_WALK, Z_LAND, 4, TREAD, "concrete", down_to=BOTTOM)
    foot = O_L1 + 3 * TREAD
    n = wf.n3()
    for s0, s1 in ((a - 0.32, a), (b, b + 0.32)):                                                      # curbs
        m.wbox(wf, s0, s1, 0.9, O_L1, BOTTOM, Z_LAND + 0.32, "concrete", skip="KB")
        m.wprofile(wf, [(O_L1, BOTTOM), (foot + 0.5, BOTTOM), (foot + 0.5, Z_WALK + 0.22), (O_L1, Z_LAND + 0.32)], s0, s1, "concrete")
        m.wbox(wf, s0, s1, foot + 0.5, foot + 2.3, BOTTOM, Z_WALK + 0.16, "concrete", skip="KB")
    za = lambda o: Z_WALK - 0.21 * (o - foot) / 4.5                            # noqa: E731  (the paved walk in front of them)
    m.poly([wf.P(a, Z_WALK, foot), wf.P(b, Z_WALK, foot), wf.P(b, za(foot + 2.3), foot + 2.3), wf.P(a, za(foot + 2.3), foot + 2.3)], "concrete", (0, 0, 1))
    m.poly([wf.P(a, BOTTOM, foot + 2.3), wf.P(b, BOTTOM, foot + 2.3), wf.P(b, za(foot + 2.3), foot + 2.3), wf.P(a, za(foot + 2.3), foot + 2.3)], "concrete", n)
    if m.lod:
        return
    m.tag = "rails"
    for s in (c - RED_W + 0.10, c, c + RED_W - 0.10):
        for dz in (0.92, 0.50):
            q = [(s, FLOOR + dz, 0.12), (s, FLOOR + dz, O_RED), (s, Z_LAND + dz, O_L0), (s, Z_LAND + dz, O_L0 + 0.32)]
            m.rail([wf.P(*p) for p in q], r=0.021, posts=(0, 1, 2) if dz > 0.8 else (), z0=[FLOOR, FLOOR, Z_LAND])
        m.rail([wf.P(s, Z_LAND + 0.92, O_L0 + 0.32), wf.P(s, Z_LAND + 0.50, O_L0 + 0.32)], r=0.021)
    for s in (c - GREY_W + 0.18, c + GREY_W - 0.18):
        q = [(s, Z_LAND + 0.90, O_L1 - 0.35), (s, Z_LAND + 0.90, O_L1), (s, Z_WALK + 0.90, foot + 0.05), (s, Z_WALK + 0.90, foot + 0.45), (s, Z_WALK + 0.45, foot + 0.45)]
        m.rail([wf.P(*p) for p in q], r=0.021, posts=(0, 1, 2, 4), z0=[Z_LAND, Z_LAND, Z_WALK, Z_WALK - 0.2])


def blank_wall(m):
    """Right of the entrance: letters, carved panel, trellis, planter. PHOTO"""
    wf = wall(BLANK)
    m.downpipe(wf, 0.62, Z, -0.4, eave_out=OV)
    if m.lod:
        m.wbox(wf, 3.6, 4.45, 0, 0.2, 4.55, 6.05, "stone", skip="K")
        m.wbox(wf, 2.2, 5.5, 0.06, 0.95, BOTTOM, 1.80, "brick", skip="KB")
        return
    m.tag = "letters"
    e = capitals(m, wf, 1.62, 7.92, "SAN JOS^E STATE", 0.56, "blue")
    f = capitals(m, wf, 1.62, 7.16, "UNIVERSITY", 0.56, "blue")
    m.letter_ends = (e, f)
    m.tag = "ornament"
    c = 4.02
    m.wbox(wf, c - 0.26, c + 0.26, 0, 0.16, 4.72, 5.98, "stone", skip="K")
    for k in range(4):
        x = c - 0.18 + 0.12 * k
        m.wbox(wf, x - 0.03, x + 0.03, 0.16, 0.20, 4.85, 5.75, "stoned", skip="K")
    for sg in (-1, 1):
        for k in range(6):
            w = 0.16 if k % 2 else 0.10
            x0, x1 = sorted((c + sg * 0.26, c + sg * (0.26 + w)))
            m.wbox(wf, x0, x1, 0, 0.12, 4.80 + 0.2 * k, 5.0 + 0.2 * k, "stone", skip="K")
    m.wprofile(wf, [(0, 4.44), (0.06, 4.44), (0.24, 4.62), (0.24, 4.72), (0, 4.72)], c - 0.36, c + 0.36, "stone")
    # iron trellis: two legs and a bridge of crossed bars
    m.tag = "trellis"
    o0, o1 = 0.05, 0.075
    for a, b, z0, z1, n in ((c - 0.72, c - 0.40, 1.80, 3.45, 5), (c + 0.40, c + 0.72, 1.80, 3.45, 5)):
        for x in (a, b):
            stroke(m, wf, (x, z0), (x, z1), 0.03, o0, o1, "iron")
        for k in range(n):
            y0, y1 = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
            for p, q in (((a, y0), (b, y1)), ((b, y0), (a, y1)), ((a, y1), (b, y1))):
                stroke(m, wf, p, q, 0.022, o0, o1 - 0.004, "iron")
    for p, q in (((c - 0.72, 3.45), (c, 3.95)), ((c + 0.72, 3.45), (c, 3.95)), ((c - 0.40, 3.05), (c, 3.42)), ((c + 0.40, 3.05), (c, 3.42)), ((c - 0.56, 3.45), (c, 3.42)), ((c + 0.56, 3.45), (c, 3.42)), ((c, 3.42), (c, 3.95)),
                 ((c - 0.40, 3.45), (c - 0.2, 3.77)), ((c + 0.40, 3.45), (c + 0.2, 3.77))):
        stroke(m, wf, p, q, 0.026, o0, o1, "iron")
    # brick planter
    m.tag = "planter"
    m.wbox(wf, 2.2, 5.5, 0.06, 0.95, BOTTOM, 1.80, "brick", skip="KBT")
    m.poly([wf.P(2.2, 1.80, 0.06), wf.P(5.5, 1.80, 0.06), wf.P(5.5, 1.80, 0.95), wf.P(2.2, 1.80, 0.95)], "brickred", (0, 0, 1))
    m.wbox(wf, 2.42, 5.28, 0.1, 0.73, 1.80, 1.803, "dark", skip="KB")


# ------------------------------------------------------------------------------------------------- south wing
def south_wing(m):
    """Gabled wing toward the paseo: round-headed windows, corner piers with a corbelled top, sloping buttresses."""
    aw = (6.42, 8.62)
    for i, s in ((WING_W, 1.35), (WING_E, 2.85)):
        face(m, i, [win(m, wall(i), s, 1.0, aw, arch=True, leaves=1, rows=3)], top=ZW - DROP + 0.05)
    wf = wall(WING_S)
    hs = [win(m, wf, s, 1.15, (6.42, 8.95), arch=True, leaves=1, cols=2, rows=3) for s in (3.9, 7.0, 10.1)]
    hs += [win(m, wf, s, 1.7, LOW) for s in (3.9, 7.0, 10.1)]
    m.tag = "walls"
    top = lambda s: ZS(wf.P(s, 0)[0]) - 0.05                                   # noqa: E731
    top.breaks = [wf.L / 2]
    m.wallgrid(wf, SILL_T - 0.1, 9.32, "stucco", [h for h in hs if h is not None], top=top)
    m.tag = "piers"
    for u0, u1, sg in ((G0 - 0.12, G1 + 0.75, -1), (G2 - 0.75, G3 + 0.12, 1)):
        v0, v1 = GS - 0.18, GN + 0.45
        m.box(u0, u1, v0, v1, BASE_T, 9.02, "stucco", skip="BT")
        m.box(u0 - 0.06, u1 + 0.06, v0 - 0.06, v1, BOTTOM, BASE_T, "brick", skip="BN", top="white")
        m.box(u0 - 0.10, u1 + 0.10, v0 - 0.10, v1 + 0.05, 9.02, 9.30, "stucco", skip="")
        m.box(u0 - 0.05, u1 + 0.05, v0 - 0.05, v1, STR0, STR1, "stucco", skip="N")
        if not m.lod:
            for w, n in ((WF((u0, v1), (u0, v0)), 5), (WF((u0, v0), (u1, v0)), 6), (WF((u1, v0), (u1, v1)), 5)):
                for k in range(n):
                    s = w.L * (k + 0.5) / n
                    m.wprofile(w, [(0, 8.68), (0.04, 8.68), (0.10, 8.82), (0.10, 9.02), (0, 9.02)], s - w.L / n * 0.30, s + w.L / n * 0.30, "stucco")
        uc = (u0 + u1) / 2
        m.box(uc - 0.55, uc + 0.55, v0 + 0.35, v0 + 1.30, 9.30, 9.74, "verdigris", skip="B")
        # sloping buttress toward the paseo
        f = WF((u0, v0), (u1, v0))
        x0, x1 = (0.35, 1.45) if sg < 0 else (f.L - 1.45, f.L - 0.35)
        m.wprofile(f, [(0, BOTTOM), (0.95, BOTTOM), (0.80, 1.1), (0.12, 5.45), (0, 5.62)], x0, x1, "stucco")
    m.downpipe(wall(WING_E), 0.95, ZW, -0.3, mat="copper", eave_out=OV)


# ------------------------------------------------------------------------------------------------- roof
def roofs(m):
    we, ee, se, ne, cwe, n3e, nwe = W - OV, E_ + OV, S - OV, N1 + OV, CW + OV, N3 + OV, NW - OV

    def edge(p0, p1, a, b, ca, cb, eave=True, clip=()):
        m.tag = "roof"
        m.slope(p0, p1, Z, SL, RUN, a, b)
        m.tag = "eaves"
        w = WF(p0, p1)
        for s0, s1, c0, c1 in (clip or ((0.0, w.L, ca, cb),)):
            m.eave(w.P(s0, 0)[:2], w.P(s1, 0)[:2], OV, Z, c0=c0, c1=c1, drop=DROP, rafters=0.55)

    x0 = G0 - OV + (Z - ZW) / SLW - 0.1                                        # where the wing roof meets the eave
    x1 = G3 + OV - (Z - ZW) / SLW + 0.1
    edge((we, se), (ee, se), "hip", "hip", 1, 1, clip=((0.0, x0 - we, 1, 0), (x1 - we, ee - we, 0, 1)))
    edge((ee, se), (ee, ne), "hip", "hip", 1, 1)
    edge((ee, ne), (cwe, ne), "hip", "valley", 1, -1)
    edge((cwe, ne), (cwe, N2), "valley", "cut", -1, 0)
    edge((nwe, N2), (nwe, n3e), "cut", "valley", 0, -1)
    edge((nwe, n3e), (we, n3e), "valley", "hip", -1, 1)
    # 4th Street, open where the entrance bay comes through
    b0, b1 = P[BAY][1], P[BAY + 1][1]
    edge((we, n3e), (we, b0), "hip", "cut", 1, 0)
    edge((we, b1), (we, se), "cut", "hip", 0, 1)
    m.tag = "roof"
    m.roof((we, b0), (we, b1), Z, SL, RUN, "tile", lo=[(0, 0.8), (b0 - b1, 0.8)], tex=(1.92, 1.98), eave=False)
    # entrance bay
    ze, sl = GE - 0.22, 0.33
    for p0, p1 in (((-27.9, b1), (-23.4, b1)), ((-23.4, b0), (-27.9, b0))):
        m.roof(p0, p1, ze, sl, BC, "tile", tex=(1.92, 1.98))
    # south wing
    yv, rw = GS - 0.30, (G3 - G0) / 2 + OV
    for p0, p1, ca in (((G0 - OV, -11.4), (G0 - OV, yv), 0), ((G3 + OV, yv), (G3 + OV, -11.4), 1)):
        m.tag = "roof"
        m.slope(p0, p1, ZW, SLW, rw, "cut", "cut")
        m.tag = "eaves"
        q = ((p0[0], S - OV), p1) if ca == 0 else (p0, (p1[0], S - OV))
        m.eave(q[0], q[1], OV, ZW, drop=DROP, rafters=0.55)
    m.tag = "roof"
    uc = (G0 + G3) / 2
    for ua, sg in ((G0 - OV, 1), (G3 + OV, -1)):                               # verge: soffit and board
        zc = ZW + SLW * rw
        m.poly([(ua, yv, ZW - 0.17), (uc, yv, zc - 0.17), (uc, yv, zc + 0.02), (ua, yv, ZW + 0.02)], "soffit", (0, -1, 0))
        m.poly([(ua, yv, ZW - 0.10), (uc, yv, zc - 0.10), (uc, GS, zc - 0.10), (ua, GS, ZW - 0.10)], "white", (0, 0, -1))
    # hips, valleys stay open, crests
    ring = [(we, se), (ee, se), (ee, ne), (cwe, ne), (cwe, n3e), (we, n3e)]
    ir = [(we + RUN, se + RUN), (ee - RUN, se + RUN), (ee - RUN, ne - RUN), (cwe - RUN, ne - RUN), (cwe - RUN, n3e - RUN), (we + RUN, n3e - RUN)]
    zt = CREST + 0.03
    h = lambda p, z: (p[0], p[1], z)                                           # noqa: E731
    for i in (0, 1, 2, 5):
        m.ridge_tiles(h(ring[i], Z + 0.05), h(ir[i], zt), "tile", r=0.13)
    for a, b in zip(ir, ir[1:] + ir[:1]):
        m.ridge_tiles(h(a, zt), h(b, zt), "tile", r=0.13)
    m.ridge_tiles(h(ir[4], zt), (ir[4][0], N2, zt), "tile", r=0.13)
    m.ridge_tiles((uc, -11.6, ZW + SLW * rw + 0.03), (uc, yv, ZW + SLW * rw + 0.03), "tile", r=0.13)
    m.ridge_tiles((-24.2, (b0 + b1) / 2, ze + sl * BC + 0.03), (-28.0, (b0 + b1) / 2, ze + sl * BC + 0.03), "tile", r=0.12)
    # the flat middle
    m.tag = "deck"
    k = 0.10
    d = [(we + RUN + k, se + RUN + k), (ee - RUN - k, se + RUN + k), (ee - RUN - k, ne - RUN - k), (cwe - RUN - k, ne - RUN - k), (cwe - RUN - k, n3e - RUN - k), (we + RUN + k, n3e - RUN - k)]
    m.poly([(*p, DECK) for p in d], "deck", (0, 0, 1))
    for a, b in zip(d, d[1:] + d[:1]):
        w = WF(b, a)
        m.quad(w, 0, w.L, DECK, CREST - 0.02, 0.0, "white")
        m.poly([(*a, CREST - 0.02), (*b, CREST - 0.02), (b[0] + w.n[0] * -0.12, b[1] + w.n[1] * -0.12, CREST - 0.02), (a[0] + w.n[0] * -0.12, a[1] + w.n[1] * -0.12, CREST - 0.02)], "white", (0, 0, 1))
    m.box(6.0, 11.6, -8.8, -4.2, DECK, 13.2, "unit", skip="B")
    m.box(20.0, 23.0, -6.8, -4.2, DECK, 12.2, "unit", skip="B")
    m.box(-18.0, -15.4, 2.0, 5.2, DECK, 12.1, "unit", skip="B")


def court_ramp(m):
    """GUESS: the 2024 map marks a step-free door here; a ramp along the wall leads up to it."""
    wf = wall(COURT_W)
    m.tag = "ramp"
    s1, l, zf = RAMP
    s2 = s1 + l + 1.2
    s0 = s1 - 9.0
    o = 1.75
    m.wbox(wf, s1, s2, 0.0, o, BOTTOM, FLOOR, "concrete", skip="KB")
    m.poly([wf.P(s0, zf, 0.05), wf.P(s1, FLOOR, 0.05), wf.P(s1, FLOOR, o), wf.P(s0, zf, o)], "concrete", (0, 0, 1))
    m.poly([wf.P(s0, BOTTOM, o), wf.P(s1, BOTTOM, o), wf.P(s1, FLOOR, o), wf.P(s0, zf, o)], "concrete", wf.n3())
    m.poly([wf.P(s0, BOTTOM, 0.05), wf.P(s0, BOTTOM, o), wf.P(s0, zf, o), wf.P(s0, zf, 0.05)], "concrete", mul(wf.d3(), -1))
    for dz in (0.92, 0.5):
        q = [(s0, zf + dz, o - 0.08)] + [(s0 + (s1 - s0) * k / 5, zf + (FLOOR - zf) * k / 5 + dz, o - 0.08) for k in range(1, 6)] + [(s2 - 0.08, FLOOR + dz, o - 0.08), (s2 - 0.08, FLOOR + dz, 0.1)]
        m.rail([wf.P(*p) for p in q], r=0.02, posts=range(8) if dz > 0.8 else (), z0=[zf] + [zf + (FLOOR - zf) * k / 5 - 0.02 for k in range(1, 6)] + [FLOOR, FLOOR])


def build(lod=0):
    m = Model(NAME if lod == 0 else NAME + "_lod1", lod)
    paseo(m)
    long_walls(m)
    south_wing(m)
    bands(m)
    entrance(m)
    blank_wall(m)
    court_ramp(m)
    roofs(m)
    return m


# ------------------------------------------------------------------------------------------------- data
def Q(i, s, o):
    return tuple(wall(i).P(s, 0, o)[:2])


def rect(i, s0, s1, o0, o1):
    return [Q(i, s0, o1), Q(i, s1, o1), Q(i, s1, o0), Q(i, s0, o0)]


def solids():
    """[(name, outline, needs_floor)]: where a person can't walk (grid u, v)."""
    c = BC
    bay = [Q(BAY, 0, 0.06), Q(BAY, c - AR, 0.06), Q(BAY, c - AR, -0.63), Q(BAY, c - 1.62, -0.63), Q(BAY, c - 1.62, -2.6), Q(BAY, c + 1.62, -2.6), Q(BAY, c + 1.62, -0.63), Q(BAY, c + AR, -0.63), Q(BAY, c + AR, 0.06), Q(BAY, BW, 0.06)]
    o = 0.06
    u0, u1, v0 = G0 - 0.12, G3 + 0.12, GS - 0.18
    b0, b1 = u0 + 0.35, u0 + 1.45
    b2, b3 = u1 - 1.45, u1 - 0.35
    main = [(W - o, S - o), (G0 - o, S - o), (G0 - o, GN + 0.45), (u0, GN + 0.45), (u0, v0), (b0, v0), (b0, v0 - 0.82), (b1, v0 - 0.82), (b1, v0), (G1 + 0.75, v0), (G1 + 0.75, GS - o),
            (G2 - 0.75, GS - o), (G2 - 0.75, v0), (b2, v0), (b2, v0 - 0.82), (b3, v0 - 0.82), (b3, v0), (u1, v0), (u1, GN + 0.45), (G3 + o, GN + 0.45), (G3 + o, S - o),
            (E_ + o, S - o), (E_ + o, N1 + o), (CW + o, N1 + o), (CW + o, N2), (NW - o, N2), (NW - o, N3 + o), (W - o, N3 + o), (W - o, -3.20 + o)] + bay + [(W - o, -9.43 - o)]
    out = [("walls", main, False), ("planter", rect(BLANK, 2.2, 5.5, 0.06, 0.95), False)]
    s1, l, _ = RAMP
    out.append(("entrance steps", rect(BAY, c - GREY_W - 0.32, c + GREY_W + 0.32, 0.06, O_L1 + 3 * TREAD), True))
    out.append(("court ramp", rect(COURT_W, s1 - 9.0, s1 + l + 1.2, 0.06, 1.75), True))
    return out


def structure():
    """Outdoor floors, thin walls and solid blocks for structure.json, heights above baseY."""
    c, lo = BC, -1.2
    fl, walls = [], []
    blocks = [(ring, lo, 8.0 if n == "walls" else 1.8) for n, ring, f in solids() if not f]
    fl.append({"id": "entrance-porch", "ring": [Q(BAY, c - RED_W, O_RED), Q(BAY, c + RED_W, O_RED), Q(BAY, c + RED_W, 0.06), Q(BAY, c + AR, 0.06), Q(BAY, c + AR, -0.63), Q(BAY, c + 1.62, -0.63), Q(BAY, c + 1.62, -2.6), Q(BAY, c - 1.62, -2.6), Q(BAY, c - 1.62, -0.63), Q(BAY, c - AR, -0.63), Q(BAY, c - AR, 0.06), Q(BAY, c - RED_W, 0.06)], "y": FLOOR})
    blocks.append((rect(BAY, c - RED_W, c + RED_W, -2.6, O_RED), lo, FLOOR - 0.02))

    def flight(name, h, o, z1, n):
        for k in range(1, n):
            z, a, b = z1 - k * RISE, o + (k - 1) * TREAD, o + k * TREAD
            fl.append({"id": "%s-%d" % (name, k), "ring": rect(BAY, c - h, c + h, a, b), "y": z, "riser": RISE})
            for s in (c - h, c + h):
                walls.append((*Q(BAY, s, a), *Q(BAY, s, b), lo, z))

    flight("entrance-red", RED_W, O_RED, FLOOR, 5)
    fl.append({"id": "entrance-landing", "ring": rect(BAY, c - GREY_W, c + GREY_W, O_L0, O_L1), "y": Z_LAND, "riser": RISE})
    blocks.append((rect(BAY, c - GREY_W, c + GREY_W, O_L0, O_L1), lo, Z_LAND - 0.02))
    flight("entrance-grey", GREY_W, O_L1, Z_LAND, 4)
    foot = O_L1 + 3 * TREAD
    for sg in (-1, 1):
        a, b = sorted((c + sg * RED_W, c + sg * (RED_W + 0.80)))
        blocks.append((rect(BAY, a, b, 0.06, 1.15), lo, 0.72))
        a, b = sorted((c + sg * GREY_W, c + sg * (GREY_W + 0.32)))
        blocks.append((rect(BAY, a, b, 1.15, O_L1), lo, Z_LAND + 0.32))
        blocks.append((rect(BAY, a, b, O_L1, foot + 0.5), lo, Z_LAND + 0.20))
        blocks.append((rect(BAY, a, b, foot + 0.5, foot + 2.3), lo, Z_WALK + 0.16))
    s1, l, zf = RAMP
    s0, s2, o = s1 - 9.0, s1 + l + 1.2, 1.75
    fl.append({"id": "court-landing", "ring": rect(COURT_W, s1, s2, 0.06, o), "y": FLOOR})
    blocks.append((rect(COURT_W, s1, s2, 0.06, o), lo, FLOOR - 0.02))
    fl.append({"id": "court-ramp", "ring": rect(COURT_W, s0, s1, 0.06, o), "slope": (Q(COURT_W, s0, 0.9), zf, Q(COURT_W, s1, 0.9), FLOOR)})
    walls.append((*Q(COURT_W, s0, o), *Q(COURT_W, s2, o), lo, FLOOR + 0.92))
    walls.append((*Q(COURT_W, s2, o), *Q(COURT_W, s2, 0.06), lo, FLOOR + 0.92))
    # the 1 m ground climbs 0.3 m through the lower steps; the walk in front of them is level
    d = 0.06
    ground = [{"name": "entrance steps", "ring": rect(BAY, c - GREY_W - 0.3, c + GREY_W + 0.3, 0.0, foot + 0.2), "y": Z_WALK - d},
              {"name": "entrance walk", "ring": rect(BAY, c - GREY_W - 0.3, c + GREY_W + 0.3, foot + 0.2, foot + 4.5), "slope": (Q(BAY, c, foot + 0.2), Z_WALK - 0.04, Q(BAY, c, foot + 4.5), Z_WALK - 0.24)}]
    return {"floors": fl, "walls": walls, "blocks": blocks, "terrain": ground}


def collision():
    return [ring for _, ring, _ in solids()]


def doors():
    """name, u, v, bearing of the way out (grid du, dv), width, floor, top, nodes, source, main, note."""
    return [("main", *Q(BAY, BC, -2.6), (-1, 0), 2.1, FLOOR, FLOOR + 2.15, [], "photo", True, "behind the arch on 4th Street, 9 steps up; the arch itself is 2.44 m wide at u -28.35"),
            ("court", *Q(COURT_W, 13.9, 0.0), (1, 0), 1.9, FLOOR, FLOOR + 2.15, [], "2024 campus map", False, "step-free entrance; door, ramp and floor height guessed")]


def floors():
    c = BC
    foot = O_L1 + 3 * TREAD
    return [{"name": "entrance red steps", "y": [FLOOR, Z_LAND], "outline": rect(BAY, c - RED_W, c + RED_W, O_RED, O_L0)},
            {"name": "entrance landing", "y": Z_LAND, "outline": rect(BAY, c - GREY_W, c + GREY_W, O_L0, O_L1)},
            {"name": "entrance grey steps", "y": [Z_LAND, Z_WALK], "outline": rect(BAY, c - GREY_W, c + GREY_W, O_L1, foot)},
            {"name": "court ramp", "y": [FLOOR, RAMP[2]], "outline": rect(COURT_W, RAMP[0] - 9.0, RAMP[0], 0.06, 1.75)}]


if __name__ == "__main__":
    for lod in (0, 1):
        q = build(lod)
        print("lod", lod, q.tri_count(), "triangles", "skipped", q.skipped, "materials", q.mats)
        for k in sorted(q.count, key=lambda k: -q.count[k]):
            print("   %7d %s" % (q.count[k], k))
