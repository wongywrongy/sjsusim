"""The King Library from the outside, area by area. Every number comes from params.py; lod 0 and 1 share this code."""
import math

import glyphs
import params as P
from kit import (Ctx, PANEL, PROUD, WALL_LO, WF, band, bar_h, bar_v, cheek, coping, curtain, cut, floor_lines, level, low_face, mul,
                 offset_path, pane, quad, recess, slab_face, small_window, striped, sweep, wall)

GLASS_TOP = P.PARAPET - P.COPING_H
WALL_TOP = GLASS_TOP - P.FASCIA_H
LOW_TOP = P.LOW_PARAPET - P.COPING_H


def plain(m, wf, s0, s1, z0, z1, holes=(), mat="precast"):
    """Precast wall cut at the floor lines, so the panel joints run through."""
    cuts = [z0] + [P.FLOOR[k] for k in range(2, 9) if z0 + 0.05 < P.FLOOR[k] < z1 - 0.05] + [z1]
    for a, b in zip(cuts, cuts[1:]):
        wall(m, wf, s0, s1, a, b, holes, mat)


def start(m, wf, s=0.0, panel=PANEL):
    m.o, m.panel = wf.P(s, 0)[:2], panel


def fascia(m, wf, s0, s1):
    band(m, wf, s0, s1, WALL_TOP, GLASS_TOP, "metal", 0.02, step=2.45, ends=False)


def up(m, ring, z, mat):
    m.poly([(p[0], p[1], z) for p in ring], mat, (0, 0, 1))


def down(m, ring, z, mat):
    m.poly([(p[0], p[1], z) for p in ring], mat, (0, 0, -1))


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


# ------------------------------------------------------------------------------------------------ tall slabs
def tall(c):
    m = c.m
    s_low = math.hypot(P.E2[0] - P.SW_NW_TOP[0], P.E2[1] - P.SW_NW_TOP[1])       # where the corner block ends on this wall
    F = P.FACES
    wf = slab_face(c, "NW_S", WALL_TOP, [(0.0, s_low, P.LOW_ROOF)], ground=CAFE_NW)
    fascia(m, wf, 0, wf.L)
    wf = slab_face(c, "SW_W", WALL_TOP, ground=CAFE_SW + SERVICE)
    fascia(m, wf, 0, wf.L)
    bump(c, P.BS0, P.BST, P.BS1)
    wf = slab_face(c, "SW_E", WALL_TOP, [(0.0, P.LB2[0] - P.BS1[0], P.LOW_ROOF)])
    fascia(m, wf, 0, wf.L)
    wf = slab_face(c, "SE_S", WALL_TOP)
    fascia(m, wf, 0, wf.L)
    wf = slab_face(c, "SE_N", WALL_TOP)
    fascia(m, wf, 0, wf.L)
    wf = slab_face(c, "NE_E", WALL_TOP)
    fascia(m, wf, 0, wf.L)
    # the recess in the north-east face: not visible in any photo [guess]
    for a, b in ((P.R0, P.R1), (P.R1, P.R2), (P.R2, P.R3)):
        wf = WF(a, b)
        start(m, wf)
        holes = []
        if a == P.R1:
            for k in (2, 3, 4, 5, 6, 7, 8):
                f = P.FLOOR[k]
                for s in (2.2, 3.6, 6.8, 8.2):
                    holes += small_window(c, wf, k, s, s + 0.65, "ul")
                band(m, wf, 0, wf.L, f + P.BAND0, f + P.BAND1, step=1.24, ends=False)
        cuts = [WALL_LO] + [P.FLOOR[k] for k in range(2, 9)] + [WALL_TOP]
        for z0, z1 in zip(cuts, cuts[1:]):
            wall(m, wf, 0, wf.L, z0, z1, [h for h in holes if z0 <= h[2] < z1])
        fascia(m, wf, 0, wf.L)
    bump(c, P.R3, P.BN1, P.BN2)
    wf = slab_face(c, "NE_W", WALL_TOP)
    fascia(m, wf, 0, wf.L)
    # north corner: glass from floor 5 up, turning from the north-east face onto the blank end wall
    wf = WF(F["NE_W"]["p1"], P.NW1)
    start(m, wf)
    plain(m, wf, 0, wf.L, WALL_LO, CORNER_GLASS)
    curtain(c, wf, 0, wf.L, CORNER_GLASS, GLASS_TOP, step=1.46, name="north corner")
    level(m, wf, 0, wf.L, 0.0, -0.02, CORNER_GLASS, "trim")
    wf = WF(P.NW1, P.NW0)
    start(m, wf, P.BLANK_STRIP)
    plain(m, wf, 0, P.BLANK_STRIP, WALL_LO, CORNER_GLASS)
    curtain(c, wf, 0, P.BLANK_STRIP, CORNER_GLASS, GLASS_TOP, step=1.6, name="north corner")
    plain(m, wf, P.BLANK_STRIP, wf.L, P.LOW_ROOF, WALL_TOP)
    fascia(m, wf, P.BLANK_STRIP, wf.L)


CORNER_GLASS = 20.30
TOP_PATH = [P.SW_NW_TOP, P.W0, P.BS0, P.BST, P.BS1, P.S0, P.S1, (P.BRIDGE_U1, P.INNER_S), (P.BRIDGE_U1, P.INNER_N), P.N0, P.N1,
            P.R0, P.R1, P.R2, P.R3, P.BN1, P.BN2, P.NW1, P.NW0]


def bump(c, p, q, r):
    """A slab wall that kinks outward: glass over the lower four floors, precast above with a glass strip at the tip."""
    m = c.m
    wf = WF(p, q)
    start(m, wf)
    s1 = wf.L - P.BUMP_STRIP
    plain(m, wf, 0, wf.L, WALL_LO, -0.30)
    curtain(c, wf, 0, wf.L, -0.30, P.BUMP_GLASS_TOP, step=1.32, name="bump, floors 1 to 4")
    plain(m, wf, 0, s1, P.BUMP_GLASS_TOP, WALL_TOP)
    fascia(m, wf, 0, s1)
    curtain(c, wf, s1, wf.L, P.BUMP_GLASS_TOP, GLASS_TOP, step=1.03, name="bump, corner strip")
    wf = WF(q, r)
    curtain(c, wf, 0, wf.L, P.LOW_ROOF, GLASS_TOP, step=1.1, name="bump, return")


# ------------------------------------------------------------------------------------------------ low blocks
def low_blocks(c):
    m = c.m
    low_face(c, "CB_4", P.OPEN_TOP, LOW_TOP)
    low_face(c, "CB_SF", P.OPEN_TOP, LOW_TOP)
    low_face(c, "NB_SF", P.OPEN_TOP, LOW_TOP)
    low_face(c, "NB_NE", WALL_LO, LOW_TOP)
    low_face(c, "SB_4", WALL_LO, LOW_TOP)
    low_face(c, "SB_E", WALL_LO, LOW_TOP)
    for path in ([P.E1, P.K, P.E2], [P.NB0, P.NB1, P.NB2], [P.BST, P.LB, P.LB2]):
        coping(m, path, P.LOW_PARAPET, P.LOW_ROOF)
    up(m, [P.K, P.E2, P.SW_NW_TOP, P.NW0, P.E1], P.LOW_ROOF, "roof")
    up(m, [P.NB2, P.BN2, P.NB0, P.NB1], P.LOW_ROOF, "roof")
    up(m, [P.BST, P.LB, P.LB2, P.BS1], P.LOW_ROOF, "roof")


# ------------------------------------------------------------------------------------------------ the sail
def sail_z(u, v):
    a, b, d = P.SAIL_PLANE
    return a * u + b * v + d


def on_line(p, q, v):
    """Point of the line p-q at the given v."""
    t = (v - p[1]) / (q[1] - p[1])
    return (p[0] + (q[0] - p[0]) * t, v)


def sail(c):
    m = c.m
    face = WF(P.SAIL_A, P.SAIL_B).shifted(P.SAIL_OUT)
    A, B = on_line(face.p0, face.p1, P.SAIL_V1), on_line(face.p0, face.p1, P.SAIL_V0)
    wf = WF(A, B)
    top = lambda s: sail_z(0, wf.P(s, 0)[1])
    curtain(c, wf, 0, wf.L, P.LOW_ROOF, 0, step=1.27, ztop=top, name="sail")
    # wide silver flashing along the sloping head, with its brackets
    d, n = wf.d3(), wf.n3()
    for o0, o1, lo, hi, mat in ((0.0, 0.14, -0.42, 0.26, "alu"), (-0.75, 0.14, 0.26, 0.30, "alu")):
        a = [wf.P(0, top(0) + z, o) for o, z in ((o1, lo), (o1, hi), (o0, hi), (o0, lo))]
        b = [wf.P(wf.L, top(wf.L) + z, o) for o, z in ((o1, lo), (o1, hi), (o0, hi), (o0, lo))]
        hints = (n, (0, 0, 1), mul(n, -1.0), (0, 0, -1))
        for i in range(4):
            j = (i + 1) % 4
            m.poly([a[i], b[i], b[j], a[j]], mat, hints[i])
        m.poly(a, mat, mul(d, -1.0))
        m.poly(b, mat, d)
    if c.lod == 0:
        for i in range(9):
            s = 0.7 + i * (wf.L - 1.4) / 8
            bar_v(m, wf, s, 0.09, 0.14, 0.24, top(s) - 0.30, top(s) + 0.10, "steel", skip="K")
    # side toward San Fernando Street: a glass return above the low block, clerestory above the slab roof
    ret = WF((P.NW0[0], P.SAIL_V1), A)
    curtain(c, ret, 0, ret.L, P.LOW_ROOF, sail_z(0, P.SAIL_V1), step=1.3, name="sail, return")
    cl = WF((P.SAIL_U1, P.SAIL_V1), (P.NW0[0], P.SAIL_V1))
    curtain(c, cl, 0, cl.L, P.ROOF, sail_z(0, P.SAIL_V1), step=1.56, lines=[P.ROOF + 1.3, P.ROOF + 3.9, P.ROOF + 6.5], name="sail, clerestory")
    # the low edge and the campus end
    lo = WF(B, (P.SAIL_U1, P.SAIL_V0))
    quad(m, lo, 0, lo.L, P.LOW_ROOF, sail_z(0, P.SAIL_V0), 0.0, "panel")
    en = WF((P.SAIL_U1, P.SAIL_V0), (P.SAIL_U1, P.SAIL_V1))
    m.poly([en.P(0, P.ROOF), en.P(en.L, P.ROOF), en.P(en.L, sail_z(0, P.SAIL_V1)), en.P(0, sail_z(0, P.SAIL_V0))], "panel", en.n3())
    ring = [B, (P.SAIL_U1, P.SAIL_V0), (P.SAIL_U1, P.SAIL_V1), A]
    m.poly([(u, v, sail_z(u, v)) for u, v in ring], "roof", (0, 0, 1))
    if c.lod == 0:
        for r in range(4):                                   # solar panels on the slope [aerial photo]
            for i in range(9):
                u0, v0 = -36.0 + i * 3.25, -5.6 + r * 2.35
                q = [(u0, v0), (u0 + 3.05, v0), (u0 + 3.05, v0 + 2.1), (u0, v0 + 2.1)]
                m.poly([(u, v, sail_z(u, v) + 0.10) for u, v in q], "solar", (0, 0, 1))


# ------------------------------------------------------------------------------------------------ the notch
def notch(c):
    m = c.m
    top = GLASS_TOP
    wf = WF(P.S1, (P.BRIDGE_U1, P.INNER_S))
    start(m, wf)
    box = P.S1[0] - P.BOX_U
    inner = P.S1[0] - P.CAMPUS_CORNER[0]
    mg = P.CURTAIN_MARGIN
    ground_hole = [(inner, box, WALL_LO, P.CANOPY_SOFFIT)]            # indoors: inside.py closes it for now
    plain(m, wf, 0, mg, WALL_LO, WALL_TOP)
    fascia(m, wf, 0, mg)
    plain(m, wf, mg, box, WALL_LO, P.CURTAIN_BOTTOM, ground_hole)
    curtain(c, wf, mg, box, P.CURTAIN_BOTTOM, top, step=1.24, name="notch, south wall")
    curtain(c, wf, box, wf.L, P.LOW_ROOF, top, step=1.31, name="notch, south wall above the terrace")
    br = WF((P.BRIDGE_U1, P.INNER_S), (P.BRIDGE_U1, P.INNER_N))
    curtain(c, br, 0, br.L, P.LOW_ROOF, top, step=1.19, name="bridge")
    wn = WF((P.BRIDGE_U1, P.INNER_N), P.N0)
    curtain(c, wn, 0, wn.L, P.LOW_ROOF, top, step=1.34, name="notch, north wall above the terrace")
    # the 4-storey glass box with its terrace
    bx = WF((P.BOX_U, P.INNER_S), (P.BOX_U, P.INNER_N))
    lo = 5.35                                                # just below where the glass pyramid meets it
    lines = [z for z in floor_lines(lo, 18.9)] + [P.LOW_ROOF - 0.05]
    curtain(c, bx, 0, bx.L, lo, P.LOW_ROOF + 0.10, step=1.19, lines=lines, name="glass box")
    up(m, [(P.BRIDGE_U1, P.INNER_S), (P.BOX_U, P.INNER_S), (P.BOX_U, P.INNER_N), (P.BRIDGE_U1, P.INNER_N)], P.LOW_ROOF + 0.05, "roof")
    m.wbox(bx, 0, bx.L, -0.25, 0.10, P.LOW_ROOF - 0.12, P.LOW_ROOF + 0.10, "white", skip="LR")
    pane(c, bx, 0.05, bx.L - 0.05, P.LOW_ROOF + 0.10, 20.45, 0.0, "g_curt")
    bar_h(m, bx, 0, bx.L, 20.47, 0.06, -0.04, 0.04, "alu", skip="LR")
    if c.lod == 0:
        for s in (0.12, 2.9, 5.6, bx.L - 0.12):              # white pipe columns on the terrace [photo]
            p = bx.P(s, 0, -0.55)
            m.cyl((p[0], p[1], P.LOW_ROOF), (p[0], p[1], 21.9 if s > 1 else GLASS_TOP), 0.09, "white", n=8)
        for z in (20.9, 21.4, 21.85):
            bar_h(m, bx, 2.9, bx.L, z, 0.05, -0.58, -0.52, "white", skip="LR")
        p = bx.P(0.0, 0, 0.0)
        m.cyl((p[0] + 0.12, p[1] + 0.12, 10.2), (p[0] + 0.12, p[1] + 0.12, P.LOW_ROOF), 0.11, "white", n=8)
    # light court between the slabs, seen from above only
    aw = P.ATRIUM_FLAT_U
    for a, b in (((P.BRIDGE_U0, P.INNER_S), (aw, P.INNER_S)), ((aw, P.INNER_N), (P.BRIDGE_U0, P.INNER_N)), ((P.BRIDGE_U0, P.INNER_N), (P.BRIDGE_U0, P.INNER_S))):
        w = WF(a, b)
        curtain(c, w, 0, w.L, P.LOW_ROOF, P.ROOF, lines=[23.7, 28.1, 32.5], light=True, name="atrium court")
        m.wbox(w, 0, w.L, -0.5, 0.0, P.ROOF, P.PARAPET, "coping", skip="B")
    w = WF((aw, P.INNER_S), (aw, P.INNER_N))
    quad(m, w, 0, w.L, P.LOW_ROOF, P.ROOF, 0.0, "panel")
    m.wbox(w, 0, w.L, -0.9, 0.0, P.ROOF, P.PARAPET, "coping", skip="LRB")
    u0, z0, u1, z1 = P.ATRIUM_SLOPE
    v0, v1 = P.INNER_S, P.INNER_N
    kind = "g_roof" if c.lod == 0 else "far_curt"
    g = c.g
    g.poly([(u0, v0, z0), (u1, v0, z1), (u1, v1, z1), (u0, v1, z0)], kind, (0, 0, 1))
    a0, a1, za = P.ATRIUM_MID
    g.poly([(a0, v0, za), (a1, v0, za), (a1, v1, za), (a0, v1, za)], kind, (0, 0, 1))
    m.poly([(u1, v0, za), (u1, v1, za), (u1, v1, z1), (u1, v0, z1)], "trim", (1, 0, 0))
    b0, b1, zb = P.ATRIUM_LOW
    up(m, [(b0, v0), (b1, v0), (b1, v1), (b0, v1)], zb, "roof")
    m.poly([(a1, v0, zb), (a1, v1, zb), (a1, v1, za), (a1, v0, za)], "panel", (1, 0, 0))
    if c.lod == 0:
        for i in range(8):
            u = u0 + (u1 - u0) * i / 7
            z = z0 + (z1 - z0) * i / 7
            m.box(u - 0.05, u + 0.05, v0, v1, z, z + 0.10, "white", skip="SNB")
        for i in range(8):
            u = a0 + (a1 - a0) * i / 7
            m.box(u - 0.05, u + 0.05, v0, v1, za, za + 0.10, "white", skip="SNB")
        for i in range(1, 6):
            v = v0 + (v1 - v0) * i / 6
            m.box(a0, a1, v - 0.03, v + 0.03, za, za + 0.07, "white", skip="WEB")


# ------------------------------------------------------------------------------------------------ roof
def roof(c):
    m = c.m
    coping(m, TOP_PATH, P.PARAPET, P.ROOF)
    u1, ub = P.SAIL_U1, P.BRIDGE_U1
    up(m, [P.SW_NW_TOP, P.W0, P.BS0, P.BST, P.BS1, P.S0, P.S1, (ub, P.INNER_S), (P.SAIL_U1, P.INNER_S), (P.SAIL_U1, P.SAIL_V0)], P.ROOF, "roof")
    up(m, [(P.NW0[0], P.SAIL_V1), (u1, P.SAIL_V1), (u1, P.INNER_N), (ub, P.INNER_N), P.N0, P.N1, P.R0, P.R1, P.R2, P.R3, P.BN1, P.BN2, P.NW1, P.NW0], P.ROOF, "roof")
    up(m, [(u1, P.INNER_S), (P.ATRIUM_FLAT_U, P.INNER_S), (P.ATRIUM_FLAT_U, P.INNER_N), (u1, P.INNER_N)], P.ROOF + 0.02, "roof")
    up(m, [(P.BRIDGE_U0, P.INNER_S), (ub, P.INNER_S), (ub, P.INNER_N), (P.BRIDGE_U0, P.INNER_N)], P.ROOF + 0.02, "roof")
    for a0, b0, a1, b1, z in P.PENTHOUSES + P.LIFT_ROOMS:
        m.box(a0, a1, b0, b1, P.ROOF, z, "panel", skip="B", top="roof")
        if c.lod == 0:
            m.box(a0 - 0.06, a1 + 0.06, b0 - 0.06, b1 + 0.06, z - 0.18, z + 0.04, "coping", skip="B")
    for a0, b0, a1, b1, foot, z in P.ROOF_WALLS:
        m.box(a0, a1, b0, b1, foot, z, "panel", skip="B", top="coping")
    for path in P.SCREENS:
        for p, q in zip(path, path[1:]):
            wf = WF(p, q)
            z0, z1 = P.ROOF, P.SCREEN_TOP                     # down to the roof: how it stands there is hidden in every photo
            quad(m, wf, 0, wf.L, z0, z1, 0.0, "panel")
            quad(m, wf, 0, wf.L, z0, z1, 0.0, "panel", back=True)
            if c.lod:
                continue
            for z in (z0 + 0.60, (z0 + z1) / 2 + 0.28, z1 - 0.05):
                m.wbox(wf, 0, wf.L, -0.07, 0.07, z - 0.05, z + 0.05, "white", skip="LR")
            n = max(1, int(round(wf.L / 1.5)))
            for i in range(n + 1):
                s = wf.L * i / n
                m.wbox(wf, s - 0.04, s + 0.04, -0.09, 0.09, z0, z1, "white", skip="TB")
    if c.lod == 0:
        # window-washing davit beside the sail, lightning rods on the corners [photo]
        u, v = P.SW_NW_TOP[0] + 1.6, P.SW_NW_TOP[1] - 1.9
        m.cyl((u, v, P.ROOF), (u, v, 42.3), 0.14, "steel", n=8, caps=True)
        m.cyl((u, v, 42.1), (u - 1.9, v - 3.1, 42.0), 0.08, "steel", n=6, caps=True)
        m.cyl((u, v, 41.0), (u - 0.95, v - 1.55, 42.0), 0.05, "steel", n=6)
        for p in (P.W0, P.S0, P.S1, P.N1, P.NW1):
            q = (p[0] * 0.985, p[1] * 0.985)
            m.cyl((q[0], q[1], P.PARAPET), (q[0], q[1], P.PARAPET + 1.3), 0.02, "steel", n=4)


# ------------------------------------------------------------------------------------------------ signs, rails, doors
def sign(m, wf, s_mid, z, h, out, mat, depth=0.05, width=None):
    """The library's name as raised capitals, reading left to right from outside. width: spread the letters to this length."""
    st, w = glyphs.strokes(P.SIGN_TEXT, h, width)
    n = wf.n3()
    for q in st:
        pts = [(s_mid - w / 2 + x, z + y) for x, y in q]
        m.poly([wf.P(s, y, out) for s, y in pts], mat, n)
        for i in range(4):
            (s0, y0), (s1, y1) = pts[i], pts[(i + 1) % 4]
            m.poly([wf.P(s0, y0, out - depth), wf.P(s1, y1, out - depth), wf.P(s1, y1, out), wf.P(s0, y0, out)], mat,
                   (wf.d[0] * (y1 - y0), wf.d[1] * (y1 - y0), -(s1 - s0)))
    return w


def rail(m, path, ground, h=1.05, bars=3, gap=1.6, mat="steel", r=0.022):
    """Metal railing along [(u, v), ...] standing on ground(u, v)."""
    for a, b in zip(path, path[1:]):
        L = math.dist(a, b)
        n = max(1, int(round(L / gap)))
        pts = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]
        pts = [(u, v, ground(u, v)) for u, v in pts]
        for u, v, z in pts:
            m.cyl((u, v, z - 0.05), (u, v, z + h), r, mat, n=5)
        for k in range(bars):
            y = h * (1.0 - k / max(1, bars) * 0.86)
            for p, q in zip(pts, pts[1:]):
                m.cyl((p[0], p[1], p[2] + y), (q[0], q[1], q[2] + y), r if k == 0 else r * 0.7, mat, n=5)


def door_leaf(c, name, wf, s0, s1, z0, z1, hinge="left", frame="f_white", glass="g_clear", mid=0.96, stile=0.075, out=0.0, kind="swing",
              entrance=None, group=None):
    """One glazed door leaf as its own object, 5 cm thick, standing in a real opening. Its origin is the hinge at the
    floor (for a sliding leaf: the edge it slides toward)."""
    c.doors.append(dict(object=name, entrance=entrance, kind=kind, wf=wf, s0=s0, s1=s1, z0=z0, z1=z1, hinge=hinge, out=out))
    if c.lod:
        quad(c.m, wf, s0, s1, z0, z1, out, "far_street")
        return
    d = c.part(name)
    t = 0.025
    g = 0.006
    a, b = s0 + g, s1 - g
    d.wbox(wf, a, a + stile, out - t, out + t, z0 + g, z1, frame)
    d.wbox(wf, b - stile, b, out - t, out + t, z0 + g, z1, frame)
    for lo, hi in ((z0 + g, z0 + 0.22), (z0 + mid - 0.045, z0 + mid + 0.045), (z1 - 0.09, z1)):
        d.wbox(wf, a + stile, b - stile, out - t, out + t, lo, hi, frame, skip="LR")
    for back in (False, True):
        o = out + (-0.006 if back else 0.006)
        quad(d, wf, a + stile, b - stile, z0 + 0.22, z0 + mid - 0.045, o, glass, back=back)
        quad(d, wf, a + stile, b - stile, z0 + mid + 0.045, z1 - 0.09, o, glass, back=back)
    x = (b - stile / 2) if hinge == "left" else (a + stile / 2)
    if kind == "swing":
        for o in (out + t, out - t - 0.05):
            d.wbox(wf, x - 0.014, x + 0.014, o, o + 0.05, z0 + 0.72, z0 + 1.38, "f_alu")
    h = wf.P(s0 if hinge == "left" else s1, z0, out)
    c.hinge[name] = h


# ------------------------------------------------------------------------------------------------ campus entrance
def campus_glass():
    """Foot of the entrance glass, counter-clockwise: corner on the notch wall, left door post, right door post."""
    return [P.CAMPUS_CORNER, P.CAMPUS_DOORS[0], P.CAMPUS_DOORS[1]]


def campus(c, ground):
    m = c.m
    lod = c.lod
    se, ne = WF(P.N0, P.N1), WF(P.N1, P.R0)
    # corner pier: a solid parallelogram under the slab
    a, b = se.P(P.PIER_SE, 0)[:2], ne.P(P.PIER_NE, 0)[:2]
    inner = (a[0] + b[0] - P.N1[0], a[1] + b[1] - P.N1[1])
    for p, q in ((a, P.N1), (P.N1, b), (b, inner), (inner, a)):
        wf = WF(p, q)
        start(m, wf, -(P.PIER_SE - 16.35) if p == a else 0.0)
        plain(m, wf, 0, wf.L, WALL_LO, P.PORTICO_SOFFIT if p != P.N1 else 4.70)
    if lod == 0:
        m.wbox(se, 20.12, 20.77, 0.0, 0.03, 1.61, 2.13, "plaque", skip="K")
    under_canopy(c, a, inner, b)
    storefront(c)
    quad(m, ne, P.NE_GLASS_END, ne.L, WALL_LO, 4.70, 0.0, "block")          # block wall under the north-east face
    entrance(c)
    canopy(c)
    pyramid(c)
    skylight(c, ground)


def canopy_profile():
    i, t = P.CANOPY_IN2, 0.14
    return [(-i, P.CANOPY_LOW), (-i, P.CANOPY_NOSE), (0.0, P.CANOPY_NOSE), (0.0, P.CANOPY_LIP), (-t, P.CANOPY_LIP), (-t, P.CANOPY_TOP)]


def panel_joints(m, rails, z0, z1, step=1.22):
    """Dark joints across an upright band whose two edges stand above each other."""
    for p, q in zip(rails, rails[1:]):
        wf = WF(p, q)
        n = max(1, int(round(wf.L / step)))
        for j in range(1, n):
            s = wf.L * j / n
            quad(m, wf, s - 0.009, s + 0.009, z0, z1, PROUD, "joint")


def under_canopy(c, a, inner, b):
    """The canopy front runs on under the slab to the north-east face: band and low ceiling, and the higher portico ceiling in front."""
    m = c.m
    ne, sw = (P.N1, P.R0), (P.N0, P.N1)
    path = [P.CANOPY[0], P.CANOPY_END]
    prof = [(-P.CANOPY_IN2, P.CANOPY_SOFFIT - 0.15), (-P.CANOPY_IN2, P.CANOPY_NOSE), (0.0, P.CANOPY_NOSE), (0.0, P.PORTICO_SOFFIT)]
    sweep(m, path, prof, "bronze", end0=sw, end1=ne, caps=False)
    rin = offset_path(path, -P.CANOPY_IN2, False, sw, ne)
    level_ring = [P.CANOPY[0], a, inner, b, P.CANOPY_END]
    down(m, level_ring, P.PORTICO_SOFFIT, "soffit")
    st = P.STORE_GLASS
    wn = WF(P.N1, P.R0)
    end = wn.P(P.NE_GLASS_END, 0)[:2]
    down(m, [rin[0], rin[1], end] + st[::-1] + [P.N0], P.CANOPY_SOFFIT, "soffit")
    s = wn.s_of(P.CANOPY_END)
    quad(m, wn, P.PIER_NE, s, P.PORTICO_SOFFIT, 4.70, 0.0, "precast")
    quad(m, wn, s, P.NE_GLASS_END, P.CANOPY_SOFFIT, 4.70, 0.0, "bronze")
    if c.lod == 0:
        panel_joints(m, offset_path(path, 0.0, False, sw, ne), P.CANOPY_NOSE, P.PORTICO_SOFFIT)
        panel_joints(m, rin, P.CANOPY_SOFFIT, P.CANOPY_NOSE)
        for i in range(4):
            for j in range(2):
                u, v = 45.6 - 0.45 * i - 2.4 * j, 8.6 + 3.7 * i
                m.box(u - 0.09, u + 0.09, v - 0.09, v + 0.09, P.CANOPY_SOFFIT - 0.014, P.CANOPY_SOFFIT, "lamp", skip="WESNT")


def storefront(c):
    """Dark glass front set back under the slab, with one door near the far end."""
    m, lod, st = c.m, c.lod, P.STORE_GLASS
    zf, zt = P.CAMPUS_FLOOR, P.CANOPY_SOFFIT
    gl = c.part("glass_entry_storefront")
    for i, (p, q) in enumerate(zip(st, st[1:])):
        wf = WF(p, q)
        L = wf.L
        c.front("storefront", wf, 0, L, zf, zt, 1, "campus storefront", "glass_entry_storefront")
        if lod:
            quad(m, wf, 0, L, WALL_LO, zf + 0.16, 0.0, "alu")
            striped(c, wf, 0, L, zf + 0.16, zt, P.STORE_LINES[:2], 0.05, "g_street", "white")
            continue
        door = (L - 1.45, L - 0.45) if i == 2 else None      # [photo]
        for s0, s1 in cut(0, L, [door] if door else []):
            pane(c, wf, s0, s1, zf + 0.16, zt, 0.0, "g_street", m=gl, both=True)
            m.wbox(wf, s0, s1, -0.05, 0.05, WALL_LO, zf + 0.16, "alu", skip="KB")
        if door:
            pane(c, wf, door[0], door[1], P.STORE_LINES[1], zt, 0.0, "g_street", m=gl, both=True)
            door_leaf(c, "door_campus_side", wf, door[0], door[1], zf, P.STORE_LINES[1] - 0.04, hinge="right", entrance="campus side door")
            m.wbox(wf, door[0], door[1], -0.05, 0.05, WALL_LO, zf, "alu", skip="B")
            for s in door:
                bar_v(m, wf, s, 0.07, -0.03, 0.06, zf, P.STORE_LINES[1], "trim", skip="TB")
        n = max(1, int(round(L / 1.25)))
        for z in P.STORE_LINES:
            for s0, s1 in cut(0, L, [door] if door and z < P.STORE_LINES[1] - 0.01 else []):
                bar_h(m, wf, s0, s1, min(z, zt - 0.035), 0.07, -0.02, 0.07, "trim", skip="LR")
        for k in range(1, n):
            s = L * k / n
            if not door or not door[0] - 0.1 < s < door[1] + 0.1:
                bar_v(m, wf, s, 0.03, 0.0, 0.03, zf + 0.16, zt, "dark")


def entrance(c):
    """The campus doors: a wall of glass turned 45 degrees under the pyramid. Two sliding pairs, each between fixed panels."""
    m, lod = c.m, c.lod
    C, A, B = campus_glass()
    zf, zt = P.CAMPUS_FLOOR, P.CANOPY_SOFFIT
    h0, h1 = P.CAMPUS_HEAD
    wl, wf = WF(C, A), WF(A, B)
    L = wf.L
    k = L / P.CAMPUS_POSTS[-1]
    X = [x * k for x in P.CAMPUS_POSTS]
    c.front("entrance", wl, 0, wl.L, zf, zt, 1, "glass beside the campus doors", "glass_entry_campus")
    c.front("entrance", wf, 0, L, zf, zt, 1, "campus entrance", "glass_entry_campus")
    if lod:
        striped(c, wl, 0, wl.L, WALL_LO, zt, [P.CAMPUS_TRANSOM], 0.05, "g_street", "trim")
        quad(m, wf, 0, L, WALL_LO, zf, 0.0, "trim")
        striped(c, wf, 0, L, zf, zt, [(h0 + h1) / 2], (h1 - h0) / 2, "g_street", "trim")
        for s in (0.0, X[3], L):
            m.wbox(wf, s - 0.08, s + 0.08, 0.02, 0.14, zf, h0, "trim", skip="KTB")
        return
    ge = c.part("glass_entry_campus")
    # threshold down to the paving, which falls away toward the right
    m.wbox(wf, 0, L, -0.12, 0.12, WALL_LO, zf, "alu", skip="LRB")
    m.wbox(wl, 0, wl.L, -0.05, 0.05, WALL_LO, zf + 0.12, "alu", skip="LRB")
    # glass on the left, three lights with a transom
    pane(c, wl, 0, wl.L, zf + 0.12, zt, 0.0, "g_clear", m=ge, both=True)
    for i in range(4):
        s = min(max(wl.L * i / 3, 0.03), wl.L - 0.03)
        bar_v(m, wl, s, 0.06, -0.05, 0.05, zf + 0.12, zt, "trim" if i in (0, 3) else "dark", skip="TB")
    bar_h(m, wl, 0, wl.L, P.CAMPUS_TRANSOM, 0.05, -0.05, 0.05, "trim", skip="LR")
    # transom lights above the header
    pane(c, wf, 0, L, h1, zt, 0.0, "g_clear", m=ge, both=True)
    for i in range(1, 7):
        bar_v(m, wf, L * i / 7, 0.045, -0.04, 0.05, h1, zt, "trim", skip="TB")
    bar_h(m, wf, 0, L, zt - 0.03, 0.06, -0.05, 0.06, "trim", skip="LR")
    m.wbox(wf, 0, L, -0.10, 0.10, h0, h1, "trim", skip="LR")
    for s, w, top in ((0.07, 0.14, zt), (X[3], 0.10, h0), (L - 0.07, 0.14, zt)):
        bar_v(m, wf, s, w, -0.10, 0.10, zf, top, "trim", skip="TB")
    for g in (0, 1):
        x0, x1, x2, x3 = X[3 * g:3 * g + 4]
        x0, x3 = x0 + (0.14 if g == 0 else 0.05), x3 - (0.05 if g == 0 else 0.14)
        mid = (x1 + x2) / 2
        sidelight(ge, wf, x0, x1, zf, h0)
        sidelight(ge, wf, x2, x3, zf, h0)
        for tag, s0, s1 in (("L", x1, mid), ("R", mid, x2)):
            door_leaf(c, "door_campus_%d%s" % (g + 1, tag), wf, s0, s1, zf, h0, hinge="left" if tag == "L" else "right", kind="slide",
                      entrance="campus entrance", out=0.055)
        m.wbox(wf, mid - 0.09, mid + 0.09, 0.10, 0.15, h0 + 0.12, h0 + 0.20, "dark", skip="K")        # sensor


def sidelight(g, wf, s0, s1, z0, z1):
    """Fixed glazed panel next to a sliding door."""
    t = 0.05
    for a, b, y0, y1 in ((s0, s0 + t, z0, z1), (s1 - t, s1, z0, z1), (s0 + t, s1 - t, z0, z0 + 0.18), (s0 + t, s1 - t, z1 - 0.08, z1), (s0 + t, s1 - t, z0 + 0.92, z0 + 1.0)):
        g.wbox(wf, a, b, -0.02, 0.02, y0, y1, "f_white", skip="TB" if b - a < 0.1 else "LR")
    for back in (False, True):
        for y0, y1 in ((z0 + 0.18, z0 + 0.92), (z0 + 1.0, z1 - 0.08)):
            quad(g, wf, s0 + t, s1 - t, y0, y1, -0.004 if back else 0.004, "g_clear", back=back)


def canopy(c):
    """The bronze canopy with the name on it: an upright band, a second one hanging behind it, a low ceiling.
    It is a separate roof in OSM (params.CANOPY_ID), so it goes into its own GLB."""
    m = c.k
    path = P.CANOPY[::-1]
    se, sw = (P.N0, P.N1), (P.BS1, P.S0)
    prof = canopy_profile()
    i2, t = P.CANOPY_IN2, -prof[-1][0]
    sweep(m, path, prof, ["bronze", "bronze", "bronze", "bronze", "soffit"], end0=sw, end1=se, caps=False)
    sweep(m, path, [(-i2 - 0.02, P.CANOPY_SOFFIT), (-i2, P.CANOPY_LOW)], "bronze", end0=sw, end1=se, caps=False)
    rails = {o: offset_path(path, o, False, sw, se) for o in (0.0, -i2, -t)}
    C, A, B = campus_glass()
    up(m, rails[-t] + [(P.N0[0] + 0.45, 3.92), pyr_edge(P.INNER_S), P.S1, P.S0], P.CANOPY_TOP, "roof")
    down(m, rails[-i2] + [P.N0, B, A, C, P.S1, P.S0], P.CANOPY_SOFFIT, "soffit")
    p, q = P.CANOPY_CURB
    w = WF(q, p)
    m.wbox(w, 0, w.L, -0.45, 0.45, P.CANOPY_TOP, P.CANOPY_CURB_Z, "coping", skip="B", top="roof")
    if c.lod == 0:
        panel_joints(m, rails[0.0], P.CANOPY_NOSE, P.CANOPY_LIP)
        panel_joints(m, rails[-i2], P.CANOPY_LOW, P.CANOPY_NOSE)
        wf = WF(P.CANOPY[1], P.CANOPY[0])                    # the name stands in front of the lower band, flush with the nose
        sign(m, wf, P.SIGN_S, P.SIGN_Z, P.SIGN_H, -0.04, "white", 0.06)
        for u, v in soffit_lights():
            m.box(u - 0.09, u + 0.09, v - 0.09, v + 0.09, P.CANOPY_SOFFIT - 0.014, P.CANOPY_SOFFIT, "lamp", skip="WESNT")
        for p, q in zip(rails[0.0], rails[0.0][1:]):         # small downlights under the nose [photo]
            w = WF(p, q)
            n = int(w.L / 2.44)
            for i in range(n):
                u, v = w.P(w.L * (i + 0.5) / n, 0, -i2 / 2)[:2]
                m.box(u - 0.05, u + 0.05, v - 0.05, v + 0.05, P.CANOPY_NOSE - 0.014, P.CANOPY_NOSE, "lamp", skip="WESNT")
    # north-east canopy, plainer
    q = P.CANOPY_N[::-1]
    ne = (P.N1, P.R0)
    sweep(m, q, [(-0.45, 3.55), (0.0, 3.85), (0.0, 4.45), (-0.10, 4.45), (-0.10, 4.40)], "bronze", end0=ne, end1=ne, caps=False)
    a, b = offset_path(q, -0.10, False, ne, ne), offset_path(q, -0.45, False, ne, ne)
    up(m, a, 4.40, "roof")
    down(m, b, 3.55, "soffit")


def soffit_lights():
    """Lamp positions in the canopy ceiling: two rows in front of the doors, one along the walk to the south [photo: rows; spacing guessed]."""
    d = P.unit(P.CANOPY[1], P.CANOPY[0])
    out = []
    for i in range(6):
        for back in (2.1, 4.3):
            u, v = P.CANOPY[1][0] + d[0] * (0.8 + 2.9 * i) - d[1] * back, P.CANOPY[1][1] + d[1] * (0.8 + 2.9 * i) + d[0] * back
            if u + v > 46.6 and (v < P.N0[1] or (u - P.N0[0]) * 20.93 - (v - P.N0[1]) * 10.06 > 3.0):
                out.append((u, v))
    s = WF(P.S0, P.S1)
    return out + [s.P(3.0 + 2.9 * i, 0, 3.6)[:2] for i in range(7)]


def pyr_z(u, v):
    a, b, d = P.PYRAMID_PLANE
    return a * u + b * v + d


def pyr_edge(v, z=P.PYRAMID_BASE):
    a, b, d = P.PYRAMID_PLANE
    return ((z - d - b * v) / a, v)


def pyr_down(u, v):
    """Foot of the fall line through (u, v)."""
    a, b, d = P.PYRAMID_PLANE
    t = (pyr_z(u, v) - P.PYRAMID_BASE) / -(a + b)
    return (u + t, v + t)


def pyramid(c):
    """One tilted sheet of glass in the notch, from the canopy roof up to the inner corner."""
    m = c.m
    top = (P.BOX_U, P.INNER_S)
    e1 = (P.BOX_U, P.INNER_N)
    se = WF(P.N0, P.N1)
    s = next(i * 0.01 for i in range(400) if pyr_z(*se.P(i * 0.01, 0)[:2]) <= P.PYRAMID_BASE)
    e2 = se.P(s, 0)[:2]
    e3 = pyr_edge(P.INNER_S)
    ring = [(p[0], p[1], pyr_z(*p)) for p in (top, e1, e2, e3)]
    n = (0.57, 0.562, 1.0)
    if c.lod == 0:
        c.g.poly(ring, "g_curt", n)
    else:
        m.poly(ring, "far_curt", n)
    c.fronts.append(dict(kind="skylight", a=e3, b=e2, z0=P.PYRAMID_BASE, z1=round(ring[0][2], 3), out=se.n, floor=2, name="glass pyramid", object=None))

    def strip(p, q, w, side, mat="trim", lift=0.05):
        """A flat bar on the glass from p to q, w wide toward `side` (0: centred)."""
        t = P.unit(p, q)
        k0, k1 = {1: (0.0, w), -1: (-w, 0.0), 0: (-w / 2, w / 2)}[side]
        pts = [(p[0] - t[1] * k0, p[1] + t[0] * k0), (q[0] - t[1] * k0, q[1] + t[0] * k0), (q[0] - t[1] * k1, q[1] + t[0] * k1), (p[0] - t[1] * k1, p[1] + t[0] * k1)]
        m.poly([(a, b, pyr_z(a, b) + lift) for a, b in pts], mat, n)

    strip(e3, top, 0.34, -1)                                 # flashing along the precast wall and along the glass box
    strip(top, e1, 0.30, 1)
    if c.lod:
        return
    strip(e2, e3, 0.20, -1)
    hip = P.PYRAMID_HIP_U
    foot = lambda u: (u, (P.PYRAMID_BASE - P.PYRAMID_PLANE[2] - P.PYRAMID_PLANE[0] * u) / P.PYRAMID_PLANE[1])
    strip((hip, P.INNER_S), foot(hip), 0.09, 0, lift=0.045)
    for k in P.PYRAMID_RIBS:
        off = k * P.PYRAMID_RIB_STEP * math.sqrt(2.0)
        p = (top[0] + off, top[1]) if k >= 0 else (top[0], top[1] - off)
        q = pyr_down(*p)
        if k > 0:                                            # this one ends at the bar that runs straight down
            q = (hip, p[1] + hip - p[0])
        strip(p, q, 0.09, 0, lift=0.045)
        if k in (-1, 1):
            m.box(p[0] - 0.12, p[0] + 0.12, p[1] - 0.12, p[1] + 0.12, pyr_z(*p) + 0.05, pyr_z(*p) + 0.16, "dark", skip="B")


def skylight(c, ground):
    """Small sloping skylight in the corner left of the doors, with its curb and railing."""
    m = c.m
    ap, L, R = P.SKYLIGHT
    zb = P.SKYLIGHT_CURB
    C = P.CAMPUS_CORNER
    base = [(L[0], L[1]), (R[0], R[1])]
    n = (0.57, 0.8, 0.9)
    (c.g if c.lod == 0 else m).poly([(*L, zb), (*R, zb), ap], "g_street" if c.lod == 0 else "far_street", n)
    m.prism([L, R, C], WALL_LO, zb, "plain", skip=(1, 2))
    if c.lod:
        return
    for p, q in (((*L, zb), ap), ((*R, zb), ap), ((*L, zb), (*R, zb))):
        m.cyl(p, q, 0.055, "alu", n=5)
    for f in (0.36, 0.68):                                   # glazing bars up the slope
        x = (L[0] + (R[0] - L[0]) * f, L[1] + (R[1] - L[1]) * f)
        g = min(1.0, (f if f < 0.5 else 1 - f) / 0.5) * 0.94
        e = L if f < 0.5 else R
        q = tuple(a + (b - a) * g for a, b in zip((*e, zb), ap))
        m.cyl((*x, zb), q, 0.022, "alu", n=4)
    rail(m, skylight_rail(), ground, h=0.98, bars=2, gap=2.05, mat="trim", r=0.028)


def skylight_rail():
    """Plan of the railing around the campus skylight, from the wall round to the doors."""
    _, L, R = P.SKYLIGHT
    t = P.unit(L, R)
    o = (abs(t[1]) * 0.55, abs(t[0]) * 0.55)
    return [(L[0] + o[0] + 0.35, L[1] + 0.05), (L[0] + o[0] + 0.35, L[1] + o[1] + 0.15), (R[0] + o[0] - t[0] * 0.25, R[1] + o[1] - t[1] * 0.25)]


# ------------------------------------------------------------------------------------------------ paving
def drape(m, ring, zf, cell=2.0, mat="precast"):
    """Paving over an outline, following zf(u, v): the outline is cut into cells so it can follow the slope."""
    us, vs = [p[0] for p in ring], [p[1] for p in ring]

    def clip(poly, axis, k, keep_less):
        out = []
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            a, b = (p[axis] <= k) == keep_less or p[axis] == k, (q[axis] <= k) == keep_less or q[axis] == k
            if a:
                out.append(p)
            if a != b and abs(q[axis] - p[axis]) > 1e-9:
                t = (k - p[axis]) / (q[axis] - p[axis])
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        return out

    u = math.floor(min(us) / cell) * cell
    while u < max(us):
        col = clip(clip(ring, 0, u, False), 0, u + cell, True)
        v = math.floor(min(vs) / cell) * cell
        while v < max(vs) and len(col) >= 3:
            q = clip(clip(col, 1, v, False), 1, v + cell, True)
            q = [p for i, p in enumerate(q) if math.dist(p, q[i - 1]) > 1e-4]
            if len(q) >= 3 and abs(sum(q[i - 1][0] * p[1] - p[0] * q[i - 1][1] for i, p in enumerate(q))) > 0.02:
                cz = [zf(*p) for p in q]
                if len(q) == 3 or max(cz) - min(cz) < 0.004:
                    m.poly([(p[0], p[1], z) for p, z in zip(q, cz)], mat, (0, 0, 1))
                else:
                    for i in range(1, len(q) - 1):
                        t = (q[0], q[i], q[i + 1])
                        if abs((t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1])) > 1e-4:
                            m.poly([(p[0], p[1], zf(*p)) for p in t], mat, (0, 0, 1))
            v += cell
        u += cell


# ------------------------------------------------------------------------------------------------ city entrance
CAFE_NW = [(6.30, 18.95, -0.55, 2.42)]
CAFE_SW = [(0.70, 5.60, -0.55, 2.42)]
SERVICE = [(21.20, 27.90, -0.80, 2.55)]


CITY_RAIL = 3.62


def city(c, ground):
    m, lod = c.m, c.lod
    ab = P.ab
    w4, wS = WF(P.K, P.E2), WF(P.E1, P.K)
    LS = wS.L
    zt, zs = P.OPEN_TOP, P.SOFFIT
    # the corner pier and the two end piers
    pw = (P.OPEN_4[0], P.OPEN_SF[0])
    ring = [ab(0, 0), ab(pw[0], 0), ab(pw[0], pw[1]), ab(0, pw[1])]
    for i in range(4):
        wf = WF(ring[i], ring[(i + 1) % 4])
        start(m, wf)
        plain(m, wf, 0, wf.L, WALL_LO, zt if i in (0, 3) else zs)
        if lod == 0:
            m.wbox(wf, -0.07, wf.L + 0.07, 0.0, 0.07, WALL_LO, -0.32, "plain", skip="KB")
    start(m, w4)
    plain(m, w4, P.OPEN_4[1], w4.L, WALL_LO, zt)
    start(m, wS)
    plain(m, wS, 0, LS - P.OPEN_SF[1], WALL_LO, zt)
    d = P.ARCADE
    for p, q in ((ab(P.OPEN_4[1], d), ab(P.OPEN_4[1], 0)), (ab(0, P.OPEN_SF[1]), ab(d, P.OPEN_SF[1]))):
        wf = WF(p, q)
        start(m, wf)
        plain(m, wf, 0, wf.L, WALL_LO, zt)
    # stepped lintels, soffit with downlights
    e = 0.55
    level(m, w4, P.OPEN_4[0], P.OPEN_4[1], 0.0, -e, zt, "plain", up=False)
    level(m, wS, LS - P.OPEN_SF[1], LS - P.OPEN_SF[0], 0.0, -e, zt, "plain", up=False)
    quad(m, w4, P.OPEN_4[0], P.OPEN_4[1], zs, zt, -e, "plain")
    quad(m, wS, LS - P.OPEN_SF[1], LS - P.OPEN_SF[0], zs, zt, -e, "plain")
    n = P.NOTCH
    down(m, [ab(e, e), ab(P.OPEN_4[1], e), ab(P.OPEN_4[1], d), ab(n, d), ab(n, n), ab(d, n), ab(d, P.OPEN_SF[1]), ab(e, P.OPEN_SF[1])], zs, "soffit")
    if lod == 0:
        for s in range(6):
            for p in (ab(5.0 + 2.7 * s, 2.0), ab(2.0, 5.0 + 3.4 * s)):
                m.box(p[0] - 0.11, p[0] + 0.11, p[1] - 0.11, p[1] + 0.11, zs - 0.012, zs, "lamp", skip="WESNT")
    # the glass wall: San Fernando side, two short sides of the notch, 4th Street side
    path = [ab(d, P.OPEN_SF[1]), ab(d, n), ab(n, n), ab(n, d), ab(P.OPEN_4[1], d)]
    info = [("sf", P.CITY_BAYS_SF, True, "city entrance, San Fernando Street"), (None, 2, None, None), (None, 2, None, None),
            ("4th", P.CITY_BAYS_4, False, "city entrance, 4th Street")]
    for (p, q), (tag, bays, far_end, ent) in zip(zip(path, path[1:]), info):
        city_glass(c, WF(p, q), tag, bays, far_end, ent)
    # the ledge with the name runs along all four sides
    i, o, z0, z1, z2 = 0.0, P.LEDGE_OUT, P.LEDGE_Z0, P.LEDGE_NOSE, P.LEDGE_Z1
    sweep(m, path, [(i, z0), (o, z0), (o, z1), (o - 0.03, z1), (i, z2)], ["alu", "trim", "trim", "metal"], caps=True)
    if lod == 0:
        h, width, gap = P.LEDGE_SIGN
        for (p, q), right in (((path[0], path[1]), True), ((path[3], path[4]), False)):
            wf = WF(p, q)
            mid = wf.L - gap - width / 2 if right else gap + width / 2
            sign(m, wf, mid, z1 + 0.01, h, o - 0.02, "white", 0.05, width)
            s = wf.L - 0.02 if right else 0.02               # glass side panel with a bronze front edge under the ledge's end [photo]
            for r in (True, False):
                cheek(c.g, wf, s + (0.006 if r else -0.006), 0.03, o - 0.10, P.PODIUM_GLASS_Z, z0, "g_clear", r)
            bar_v(m, wf, s, 0.05, o - 0.10, o - 0.02, P.PODIUM_GLASS_Z - 0.05, z0, "bronze", skip="TB")
        # glass pyramid with its railing in the re-entrant corner behind the pier [photo]
        q = [ab(4.0, 4.0), ab(6.1, 4.0), ab(6.1, 6.1), ab(4.0, 6.1)]
        ap = (*ab(5.05, 5.05), 1.15)
        for i in range(4):
            p, r = q[i], q[(i + 1) % 4]
            wf = WF(p, r)
            m.wbox(wf, 0, wf.L, -0.10, 0.0, -0.75, -0.15, "plain", skip="KLRB")
            c.g.poly([(*p, -0.15), (*r, -0.15), ap], "g_street", (wf.n[0], wf.n[1], 0.7))
            m.cyl((*p, -0.15), ap, 0.035, "steel", n=5)
        rail(m, [ab(n - 0.15, CITY_RAIL), ab(CITY_RAIL, CITY_RAIL), ab(CITY_RAIL, n - 0.15)], P.podium_z, h=0.95, bars=2, gap=1.5)
    north_block(c)
    podium(c, ground)
    cafe(c, ground)


def city_glass(c, wf, tag, bays, far_end, ent):
    """One side of the frameless glass wall: butt-jointed panes, glass fins with steel fittings behind the joints, and on the
    long sides two bays of paired glass doors. far_end: the corner is at the right end."""
    m, lod = c.m, c.lod
    L, zf, zs = wf.L, P.PODIUM_GLASS_Z, P.SOFFIT
    w = L / bays
    c.front("entrance", wf, 0, L, zf, zs, 1, "city lobby glass", "glass_entry_city")
    if lod:
        striped(c, wf, 0, L, zf - 0.6, zs, [], 0.0, "g_street", "alu")
        return
    g = c.part("glass_entry_city")
    door_bays = [(bays - 1 - k if far_end else k) for k in P.CITY_DOOR_BAYS] if tag else []
    head, box = zf + P.DOOR_H, 0.17
    for k in range(bays):
        s0, s1 = k * w, (k + 1) * w
        low = head + box if k in door_bays else zf
        pane(c, wf, s0, s1, low, zs, 0.0, "g_street", m=g, both=True)
        if k in door_bays:
            i = sorted(door_bays, key=lambda x: abs(x - (bays if far_end else 0))).index(k) + 1
            mid = (s0 + s1) / 2
            for side, a, b in (("L", s0 + 0.015, mid), ("R", mid, s1 - 0.015)):
                glass_leaf(c, "door_city_%s_%d%s" % (tag, i, side), wf, a, b, zf, head, "left" if side == "L" else "right", ent)
                m.wbox(wf, a + 0.02, b - 0.02, -0.07, 0.07, head + 0.004, head + box, "alu")
        else:
            m.wbox(wf, s0, s1, -0.05, 0.05, zf - 0.30, zf + 0.10, "alu", skip="KBLR")
    for k in range(bays + 1):
        s = min(max(k * w, 0.012), L - 0.012)
        z0 = head + box if (k in door_bays and k - 1 in door_bays) else zf
        quad(g, wf, s - 0.008, s + 0.008, z0, zs, 0.006, "f_dark")
        if not 0 < k < bays:
            continue
        for a, b in (((z0, P.LEDGE_Z0 + 0.1), (P.LEDGE_Z1 - 0.1, zs)) if z0 == zf and not (k in door_bays or k - 1 in door_bays) else ((P.LEDGE_Z1 - 0.1, zs),)):
            for r in (True, False):                          # glass fin behind the joint
                cheek(g, wf, s + (0.006 if r else -0.006), -0.03, -0.42, a, b, "g_fin", r)
        for z in P.CITY_JOINTS:                              # four-armed steel fitting
            for sg in (-1, 1):
                g.poly([wf.P(s - 0.11, z - 0.08 * sg - 0.010, 0.02), wf.P(s - 0.11, z - 0.08 * sg + 0.010, 0.02),
                        wf.P(s + 0.11, z + 0.08 * sg + 0.010, 0.02), wf.P(s + 0.11, z + 0.08 * sg - 0.010, 0.02)], "f_steel", wf.n3())
    for z in P.CITY_JOINTS:
        quad(g, wf, 0, L, z - 0.007, z + 0.007, 0.006, "f_dark")


def glass_leaf(c, name, wf, s0, s1, z0, z1, hinge, entrance):
    """Frameless glass door leaf: slim metal shoes at top and bottom and a U-shaped pull. Own object, origin at the hinge."""
    c.doors.append(dict(object=name, entrance=entrance, kind="swing", wf=wf, s0=s0, s1=s1, z0=z0, z1=z1, hinge=hinge, out=0.0))
    d = c.part(name)
    a, b, t = s0 + 0.004, s1 - 0.004, 0.022
    lo, hi = z0 + 0.012, z1 - 0.004
    d.wbox(wf, a, b, -t, t, lo, lo + 0.09, "f_alu")
    d.wbox(wf, a, b, -t, t, hi - 0.07, hi, "f_alu")
    for back in (False, True):
        quad(d, wf, a, b, lo + 0.09, hi - 0.07, -0.006 if back else 0.006, "g_clear", back=back)
    for s, r in ((a, False), (b, True)):
        cheek(d, wf, s, -0.006, 0.006, lo + 0.09, hi - 0.07, "f_alu", r)
    x = b - 0.09 if hinge == "left" else a + 0.09
    for o0, o1 in ((0.05, 0.075), (-0.075, -0.05)):
        d.wbox(wf, x - 0.013, x + 0.013, o0, o1, z0 + 0.80, z0 + 1.35, "f_alu")
    for z in (z0 + 0.80, z0 + 1.325):
        d.wbox(wf, x - 0.013, x + 0.013, -0.05, 0.05, z, z + 0.025, "f_alu", skip="FK")
    c.hinge[name] = wf.P(s0 if hinge == "left" else s1, z0, 0.0)


def north_block(c):
    """San Fernando Street block: a two-storey opening with the glass set back, no known door."""
    m = c.m
    wf = WF(P.NB1, P.NB2)
    L, d = wf.L, P.ARCADE
    s0, s1 = L - P.OPEN_NB[1], L - P.OPEN_NB[0]
    start(m, wf)
    plain(m, wf, 0, s0, WALL_LO, P.OPEN_TOP)
    plain(m, wf, s1, L, WALL_LO, P.OPEN_TOP)
    for s, right in ((s0, True), (s1, False)):
        p, q = wf.P(s, 0)[:2], wf.P(s, 0, -d)[:2]
        w = WF(p, q) if right else WF(q, p)
        start(m, w)
        plain(m, w, 0, w.L, WALL_LO, P.OPEN_TOP)
    level(m, wf, s0, s1, 0.0, -0.55, P.OPEN_TOP, "plain", up=False)
    quad(m, wf, s0, s1, P.SOFFIT, P.OPEN_TOP, -0.55, "plain")
    level(m, wf, s0, s1, -0.55, -d, P.SOFFIT, "soffit", up=False)
    curtain(c, wf, s0, s1, P.PODIUM_FACE_Z - 0.05, P.SOFFIT, step=1.94, kind="g_street", lines=[P.LEDGE_Z0] + list(P.CITY_JOINTS[1::2]), set_back=d, name="San Fernando block", frame="alu")


def podium(c, ground):
    """The raised floor of the city side: planes from params.outdoor_floors(), real steps, the upright faces between them, step
    walls and rails. At LOD 1 it lies 8 cm higher, so the far terrain does not poke through."""
    m, lod = c.m, c.lod
    dz = 0.0 if lod == 0 else 0.08
    m.flat = P.DS
    m.o, m.panel = P.K, PANEL
    for name, ring, riser in P.outdoor_floors():
        if name.startswith("steps") or name == "cafe terrace":
            continue
        m.poly([(u, v, z + dz) for u, v, z in ring], "precast", (0, 0, 1))
    A, B = P.STEP_OUT, P.STEP_IN
    n = P.STEP_RISERS if lod == 0 else 1
    rise = (P.STEP_TOP_Z - P.STEP_BOTTOM_Z) / n

    def path(t):
        return [lerp(a, b, t) for a, b in zip(A, B)]

    for j in range(n):
        # n risers and n - 1 treads: the last riser ends at the podium edge
        p, q = path(j / max(1, n - 1) if n > 1 else 0.6), path((j + 1) / (n - 1) if n > 1 and j < n - 1 else 1.0)
        lo = P.STEP_BOTTOM_Z + rise * j - (0.25 if j == 0 else 0.0)
        hi = P.STEP_BOTTOM_Z + rise * (j + 1) + dz
        for i in range(len(p) - 1):
            wf = WF(p[i], p[i + 1])
            m.o = wf.p0
            quad(m, wf, 0, wf.L, lo, hi, 0.0, "plain")
            if math.dist(p[i], q[i]) > 0.02:
                m.poly([(*p[i], hi), (*p[i + 1], hi), (*q[i + 1], hi), (*q[i], hi)], "plain", (0, 0, 1))
                if lod == 0:                                 # dark nosing strip
                    a, b = lerp(p[i], q[i], 0.14), lerp(p[i + 1], q[i + 1], 0.14)
                    m.poly([(*p[i], hi + PROUD), (*p[i + 1], hi + PROUD), (*b, hi + PROUD), (*a, hi + PROUD)], "soffit", (0, 0, 1))
    m.o = P.K
    for p, q, b0, b1, t0, t1 in P.retaining():
        d = P.unit(p, q)
        pts = [(*p, b0), (*q, b1), (*q, t1 + dz), (*p, t0 + dz)]
        pts = [x for i, x in enumerate(pts) if math.dist(x, pts[i - 1]) > 1e-4]
        m.poly(pts, "plain", (d[1], -d[0], 0.0))
    if lod:
        return
    # thick slanted walls between the flights, with a rail down both edges; plain stone cubes at the foot of two of them
    prof, w = P.CHEEK_PROFILE, P.CHEEK_W
    for i, ((cx, cy), t, o) in enumerate(cheek_frames()):
        m.o = (cx, cy)
        m.extrude(prof, (cx, cy), o, t, w, "plain")
        at = lambda x, y, z: (cx + o[0] * x + t[0] * y, cy + o[1] * x + t[1] * y, z)
        for y in (-w / 2 - 0.12, w / 2 + 0.12):
            top, foot = at(-0.80, y, P.STEP_TOP_Z), at(1.05, y, P.STEP_BOTTOM_Z)
            for x in (top, foot):
                m.cyl((x[0], x[1], x[2] - 0.05), (x[0], x[1], x[2] + 0.90), 0.022, "steel", n=6)
            m.cyl((top[0], top[1], top[2] + 0.90), (foot[0], foot[1], foot[2] + 0.90), 0.022, "steel", n=6)
        if i in P.CUBES:
            x, y, size, z1 = P.CUBE
            p, q = at(x, y - size / 2, 0), at(x, y + size / 2, 0)
            m.wbox(WF(p[:2], q[:2]), 0, size, -size / 2, size / 2, -1.45, z1, "tan", skip="B")
    for p, q in stair_rails():                               # handrails down the middle of the wide flights
        for x, z in ((p, P.STEP_BOTTOM_Z), (q, P.STEP_TOP_Z)):
            m.cyl((*x, z - 0.05), (*x, z + 0.92), 0.022, "steel", n=6)
        m.cyl((*p, P.STEP_BOTTOM_Z + 0.92), (*q, P.STEP_TOP_Z + 0.92), 0.022, "steel", n=6)
    for p in ramp_rails():
        rail(m, p, P.podium_z, bars=3)


def stair_rails():
    """[(foot, top)] of the handrails in the flights."""
    A, B = P.STEP_OUT, P.STEP_IN
    return [(lerp(A[i], A[i + 1], f), lerp(B[i], B[i + 1], f)) for i, f in ((1, 0.5), (3, 0.5), (5, 0.45))]


def ramp_rails():
    """Railings between the podium and the two ramps."""
    return [[lerp(r[3], r[0], 0.04), lerp(r[3], r[0], 0.96)] for r in (P.RAMP_S, P.RAMP_N)]


def cheek_frames():
    """[(centre), direction along the steps, direction down the steps] of each step wall."""
    B, out = P.STEP_IN, []
    for c in P.CHEEKS:
        i = min(range(len(B) - 1), key=lambda i: math.dist(c, ((B[i][0] + B[i + 1][0]) / 2, (B[i][1] + B[i + 1][1]) / 2)))
        t = P.unit(B[i], B[i + 1])
        out.append((c, t, (t[1], -t[0])))
    return out


def cafe(c, ground):
    """Corner cafe: glazed front under a flat bronze canopy, raised terrace with a rail."""
    m, lod = c.m, c.lod
    ring = P.CAFE_CANOPY[::-1] if P.CAFE_CANOPY[0][0] > P.CAFE_CANOPY[1][0] else P.CAFE_CANOPY
    ring = [P.CAFE_CANOPY[i] for i in (0, 1, 2, 3, 4, 5)]
    m.prism(ring, P.CAFE_CANOPY_Z - 0.32, P.CAFE_CANOPY_Z, "bronze", top="roof", bottom="soffit", skip=(4, 5))
    g = c.part("glass_entry_cafe")
    for face, holes, nm in (("NW_S", CAFE_NW, "cafe, terrace side"), ("SW_W", CAFE_SW, "cafe, 4th Street side")):
        F = P.FACES[face]
        wf = WF(F["p0"], F["p1"])
        for s0, s1, z0, z1 in holes:
            d = 0.12 if lod == 0 else 0.0
            door = (12.0, 13.0) if face == "NW_S" else None
            head = z0 + 2.2
            for a, b in cut(s0, s1, [door] if door else []):
                pane(c, wf, a, b, z0, z1, -d, "g_clear" if lod == 0 else "g_street", m=g, both=True)
            c.front("entrance" if door else "storefront", wf, s0, s1, z0, z1, 1, nm, "glass_entry_cafe")
            if door:
                pane(c, wf, door[0], door[1], head, z1, -d, "g_clear", m=g, both=True)
                door_leaf(c, "door_cafe", wf, door[0], door[1], z0, head, "left", "f_dark", entrance="cafe door", out=-d)
            if lod:
                continue
            level(m, wf, s0, s1, 0.0, -d, z0, "plain")
            level(m, wf, s0, s1, 0.0, -d, z1, "plain", up=False)
            cheek(m, wf, s0, 0.0, -d, z0, z1, "plain", True)
            cheek(m, wf, s1, 0.0, -d, z0, z1, "plain", False)
            n = max(1, int(round((s1 - s0) / 1.6)))
            xs = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
            xs = [x for x in xs if not door or not door[0] - 0.3 < x < door[1] + 0.3] + (list(door) if door else [])
            for x in xs:
                bar_v(m, wf, min(max(x, s0 + 0.03), s1 - 0.03), 0.06, -d - 0.03, -d + 0.04, z0, z1, "dark", skip="TB")
            for a, b in cut(s0, s1, [door] if door else []):
                bar_h(m, wf, a, b, z0 + 0.06, 0.12, -d - 0.03, -d + 0.035, "dark", skip="LR")
            bar_h(m, wf, s0, s1, head, 0.06, -d - 0.03, -d + 0.035, "dark", skip="LR")
    wf = WF(P.FACES["SW_W"]["p0"], P.FACES["SW_W"]["p1"])
    for s0, s1, z0, z1 in SERVICE:                          # recessed service bay on 4th Street [photo: dark opening]
        recess(c, wf, s0, s1, z0, z1, 0.9 if lod == 0 else 0.0, "g_clere")
        if lod == 0:
            for i in range(1, 5):
                bar_v(m, wf, s0 + (s1 - s0) * i / 5, 0.08, -0.9, -0.84, z0, z1, "dark")
    # terrace: a raised slab with a low wall and rail
    a, b, p, q = P.PATIO
    m.o = P.K
    m.prism([a, b, p, q], -1.6, P.PATIO_Z, "plain", top="precast", skip=(2, 3))
    if lod == 0:
        for x, y in ((a, b), (b, p)):
            w = WF(x, y)
            m.o = w.p0
            m.wbox(w, 0, w.L, -0.22, 0.02, P.PATIO_Z - 0.4, P.PATIO_Z + 0.32, "plain", skip="B")
        rail(m, [a, b, (p[0] + 0.0, p[1])], lambda u, v: P.PATIO_Z + 0.30, h=0.75, bars=2, gap=1.7)


# ------------------------------------------------------------------------------------------------ ground of the south slab
def base_south(c):
    """Red-brown split-face stone at the foot of the 4th Street slab: a thick leaning wall with a stepped top under the canopy on
    the plaza side, and a course of it along the 4th Street side."""
    m = c.m
    k = P.BLOCK
    wf = WF(P.S0, P.S1)
    (s0, s1), o, bt, z0 = k["s"], k["out"], k["batter"], k["z0"]
    cuts = [t[0] for t in k["tops"]] + [s1]
    for i, (a, z1) in enumerate(k["tops"]):
        e = cuts[i + 1]
        mid = wf.P((a + e) / 2, 0)
        m.o = wf.p0
        m.extrude([(0.0, z0), (o + bt, z0), (o, z1 - 0.10), (0.0, z1 - 0.10)], mid[:2], wf.n, wf.d, e - a, "block")
        m.wbox(wf, a - 0.02, e + 0.02, 0.0, o + 0.05, z1 - 0.10, z1, "far_block", skip="K")
    wf = WF(P.LB2, P.S0)
    start(m, wf)
    m.wbox(wf, 0, wf.L, 0.0, 0.12, WALL_LO, P.BLOCK_SW, "block", skip="KB")


def build(lod, ground):
    c = Ctx(lod)
    tall(c)
    low_blocks(c)
    sail(c)
    notch(c)
    roof(c)
    campus(c, ground)
    city(c, ground)
    base_south(c)
    return c
