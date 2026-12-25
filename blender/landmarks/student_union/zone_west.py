"""West wing: the curved front with its perforated screens, canopy and glass wall, and the west end behind it."""
import math

import numpy as np

import params as P
from lib.geo import WF, interp
from kit import unit

C = (P.W_CU, P.W_CV)
# paving along the curve (lidar), used for the foot of the glass
GROUND = [(-101.6, -0.95), (-92.0, -0.90), (-75.0, -0.65), (-65.0, -0.47), (-30.0, -0.45), (-20.0, 0.20), (-8.0, 0.34)]
# terrace door groups on the curve [F] (u0, u1), about +-1 m along the curve
TERRACE_DOORS = [(-67.1, -62.2), (-57.6, -52.8), (-48.3, -43.4), (-39.1, -34.2)]
WEST_DOOR = (-6.95, -1.30)     # [P] v0, v1


def ground(u, v=None):
    return interp(GROUND, u)


def phis(u0, u1, r, step):
    a, b = P.arc_w_phi(u0, r), P.arc_w_phi(u1, r)
    n = max(1, int(round((b - a) * r / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def arcmap(m, r, pw, ph, phi0, z0, mat="panel"):
    """Panel joints on a vertical surface that follows the circle."""
    def fn(p):
        phi = math.atan2(p[0] - C[0], p[1] - C[1])
        return ((phi - phi0) * r / (pw * 4), (p[2] - z0) / (ph * 4))
    return m.s.uvmap(mat, fn)


def build(m):
    front_roof(m)
    screens(m)
    canopy(m)
    front_glass(m)
    west_end(m)
    if not m.lod:
        lettering(m)
        shell(m)


# ------------------------------------------------------------------------------------------- roof plate of the front
def front_roof(m):
    S, lod = m.s, m.lod
    step = 4.5 if not lod else 13.0
    ph0 = P.arc_w_phi(P.W_ROOF_U0, P.W_R_ROOF)
    ph1 = P.arc_w_phi(P.W_SCREEN_END_U, P.W_R_ROOF)
    r, zb, zl, zr = P.W_R_ROOF, P.W_FASCIA_BOTTOM, P.W_LIP_Z, P.W_ROOF_Z
    n = max(1, int(round((ph1 - ph0) * r / step)))
    ph = [ph0 + (ph1 - ph0) * i / n for i in range(n + 1)]
    edge = [P.pt_w(a, r) for a in ph]
    vc = edge[0][1]
    u0, vw0, vw1 = P.W_ROOF_U0, P.W_CWALL_V - 0.02, P.W_CWALL_V + 0.32
    with arcmap(m, r, 4.5, zl - zb, ph0, zb):
        m.ribbon_v(edge, zb, zl, "panel")
    wf = WF((u0, vw1), (u0, vc))
    with m.pmap(wf, wf.L / 3, zl - zb, 0, zb):
        S.poly([wf.P(0, zb), wf.P(wf.L, zb), wf.P(wf.L, zl), wf.P(0, zl)], "panel", (-1, 0, 0))
    # lip and roof surface
    lip = 0.30
    inner = [P.pt_w(a, r + lip) for a in ph]
    inner[0] = (u0 + lip, P.arc_w(u0 + lip, r + lip))
    if not lod:
        with m.polar(C, r, 4.5, 1.0):
            m.ribbon(edge, inner, zl, zl, "panel", (0, 0, 1))
            m.flat([(u0, vw1), (u0, vc), inner[0], (u0 + lip, vw1)], zl, "panel")
        m.ribbon_v(inner[::-1], zr, zl, "panel")
        m.ribbon_v([inner[0], (u0 + lip, vw1)], zr, zl, "panel")
    else:
        inner = edge
    # roof strips from the edge back to the tall part
    tip = (P.W_TIP[0], P.W_TIP[1])
    uu = [p[0] for p in inner] + [-11.2, tip[0]]
    vv = [p[1] for p in inner] + [P.arc_w(-11.2, P.W_R_SCREEN) + 0.05, tip[1] + 0.05]

    def back(u):
        return P.W_BALLROOM_V0 if u <= P.W_LINK_U + 1e-6 else P.L_V[0] + 0.1
    pts = sorted(set(uu + [P.WE_BOX_U, P.W_LINK_U]))
    for a, b in zip(pts[:-1], pts[1:]):
        mid = (a + b) / 2
        top = vw1 if mid < P.WE_BOX_U else back(mid)
        va, vb = np.interp(a, uu, vv), np.interp(b, uu, vv)
        m.flat([(a, va), (b, vb), (b, top), (a, top)], zr if mid < P.W_LINK_U else zr + 0.02, "roof")
    # soffit between the roof edge and the glass
    phc = P.arc_w_phi(P.W_GLASS_U, P.W_R_GLASS)
    a = [x for x in ph if x > phc + 1e-4]
    outer = [P.pt_w(x, r) for x in [phc] + a]
    glass = [P.pt_w(x, P.W_R_GLASS + 0.12) for x in [phc] + a]
    with m.polar(C, r, 1.5 * 2, 1.13, mat="white", phi0=ph0):
        m.ribbon(outer, glass, zb, zb, "white", (0, 0, -1))
    west = [(u0, vw0), (u0, vc)] + [P.pt_w(x, r) for x in ph if x < phc - 1e-4] + [outer[0], (P.W_GLASS_U + 0.12, glass[0][1]),
                                                                                 (P.W_GLASS_U + 0.12, vw0)]
    with m.hmap((u0, vw0), 0.0, 2.1, 3.1, mat="white"):
        m.flat(west, zb, "white", up=False)
    # plain silver wall from the end of the screens to the tip, flush to the roof edge
    e = [P.pt_w(x, P.W_R_SCREEN) for x in phis(P.W_SCREEN_END_U, tip[0], P.W_R_SCREEN, 1.75 if not lod else 9)]
    e[-1] = tip
    with arcmap(m, P.W_R_SCREEN, 1.75, 1.14, P.arc_w_phi(P.W_SCREEN_END_U, P.W_R_SCREEN), zl - 1.14 * 10):
        m.ribbon_v(e, P.SKIRT, zl, "panel")
    m.pwall(tip, (tip[0], P.L_SOUTH_V + 0.05), P.SKIRT, zl, 2.0, 1.14, zj=zl - 1.14 * 10)
    q0, q1 = P.pt_w(ph1, P.W_R_GLASS + 0.1), P.pt_w(ph1, P.W_R_ROOF)
    m.pwall(q0, q1, P.SKIRT, zl, 2.0, 1.14, zj=zl - 1.14 * 10)
    # silver side wall that closes the front volume on the north
    zc = P.W_CANOPY_Z[0]
    m.pwall((P.WE_BOX_U + 0.3, vw1), (u0, vw1), zc, zl, 1.45, 1.1, zj=zb - 1.1 * 6)
    m.pwall((u0, vw0), (P.W_GLASS_U + 0.1, vw0), zc, zb, 1.45, 1.1, zj=zb - 1.1 * 6)
    with m.pmap(WF((u0, vw1), (u0, vw0)), 1.4, 1.1, 0, zb - 1.1 * 6):
        S.poly([(u0, vw1, zc), (u0, vw0, zc), (u0, vw0, zb), (u0, vw1, zb)], "panel", (-1, 0, 0))
    m.flat([(u0, vw0), (P.W_GLASS_U + 0.1, vw0), (P.W_GLASS_U + 0.1, vw1), (u0, vw1)], zc, "panel", up=False)


# ----------------------------------------------------------------------------------------------- perforated screens
def screens(m):
    S, lod = m.s, m.lod
    rng = np.random.default_rng([P.SEED, 21])
    z0, z1 = P.W_SCREEN_Z
    rows, r = P.W_SCREEN_ROWS, P.W_R_SCREEN
    h = (z1 - z0) / rows
    zz = [z0 + h * k for k in range(rows + 1)] if not lod else [z0, z1]
    pa, pb = P.arc_w_phi(P.W_SCREEN_U, r), P.arc_w_phi(P.W_SCREEN_END_U, r)
    first = 0.55 / r
    n = int(round((pb - pa - first) * r / P.W_SCREEN_PANEL)) if not lod else 7
    ph = [pa] + [pa + first + (pb - pa - first) * i / n for i in range(n + 1)] if not lod else [pa + (pb - pa) * i / n for i in range(n + 1)]
    pts = [P.pt_w(a, r) for a in ph]
    for i in range(len(pts) - 1):
        wf = WF(pts[i], pts[i + 1])
        for k in range(len(zz) - 1):
            m.screen_quad(wf, 0, wf.L, zz[k], zz[k + 1], rng, 0, 0.367 if i == 0 and not lod else 1.0)
    west = WF((P.W_SCREEN_U, P.W_SCREEN_V1), (P.W_SCREEN_U, pts[0][1]))
    ss = [0.0, 0.58] + [0.58 + 1.5 * i for i in range(1, 8)] + [west.L] if not lod else [0.0, west.L]
    for a, b in zip(ss[:-1], ss[1:]):
        for k in range(len(zz) - 1):
            m.screen_quad(west, a, b, zz[k], zz[k + 1], rng, 0, min(1.0, (b - a) / 1.5))
    if lod:
        return
    # framing behind the screens: a fin at every joint, rails at the rows, posts every third panel up to the soffit
    mat = "white"
    for i in range(1, len(pts)):
        wf = WF(pts[i - 1], pts[i])
        for zr in zz:
            zc = min(max(zr, z0 + 0.03), z1 - 0.03)
            S.poly([wf.P(0, zc - 0.03, -0.10), wf.P(wf.L, zc - 0.03, -0.10), wf.P(wf.L, zc + 0.03, -0.10), wf.P(0, zc + 0.03, -0.10)], mat, (0, 1, 0))
            S.poly([wf.P(0, zc - 0.03, -0.03), wf.P(wf.L, zc - 0.03, -0.03), wf.P(wf.L, zc - 0.03, -0.10), wf.P(0, zc - 0.03, -0.10)], mat, (0, 0, -1))
        for sgn, off in ((-1.0, -0.012), (1.0, 0.012)):
            S.poly([wf.P(wf.L + off, z0, -0.02), wf.P(wf.L + off, z0, -0.17), wf.P(wf.L + off, z1, -0.17), wf.P(wf.L + off, z1, -0.02)],
                   mat, (wf.d[0] * sgn, wf.d[1] * sgn, 0))
        if i % 3 == 1:
            m._post(wf, 0.0 if i > 1 else 0.3, P.W_CANOPY_Z[1], P.W_FASCIA_BOTTOM, 0.28, mat, -0.18, 0.16)
    for a in ss[1:-1]:
        for sgn, off in ((-1.0, -0.012), (1.0, 0.012)):
            S.poly([west.P(a + off, z0, -0.02), west.P(a + off, z0, -0.17), west.P(a + off, z1, -0.17), west.P(a + off, z1, -0.02)],
                   mat, (0, -sgn, 0))
    for zr in zz:
        zc = min(max(zr, z0 + 0.03), z1 - 0.03)
        S.poly([west.P(0, zc - 0.03, -0.10), west.P(west.L, zc - 0.03, -0.10), west.P(west.L, zc + 0.03, -0.10), west.P(0, zc + 0.03, -0.10)], mat, (1, 0, 0))
    for a in (3.58, 8.08):
        m._post(west, a, P.W_CANOPY_Z[1], P.W_FASCIA_BOTTOM, 0.28, mat, -0.18, 0.16)


# ---------------------------------------------------------------------------------------------------------- canopy
def canopy(m):
    S, lod = m.s, m.lod
    zb, zt = P.W_CANOPY_Z
    ro, ri = P.W_R_CANOPY, P.W_R_SCREEN + 0.06
    ui = P.W_SCREEN_U + 0.05
    pin = P.arc_w_phi(ui, ri)
    pend = P.arc_w_phi(P.W_SCREEN_END_U, ri)
    step = 3.0 if not lod else 13.0
    n = max(1, int(round((pend - pin) * ri / step)))
    ph = [pin + (pend - pin) * i / n for i in range(n + 1)]
    out, inn = [P.pt_w(a, ro) for a in ph], [P.pt_w(a, ri) for a in ph]
    u0 = P.W_CANOPY_U0
    p0 = P.arc_w_phi(u0, ro)
    corner = [P.pt_w(a, ro) for a in np.linspace(p0, pin, 4 if not lod else 2)[:-1]]
    vt = P.W_CWALL_V - 0.02
    with m.polar(C, ri, 3.0, 1.24, mat="white", phi0=pin):
        m.ribbon(out, inn, zb, zb, "white", (0, 0, -1))
    m.ribbon(out, inn, zt, zt, "roof", (0, 0, 1))
    ring = [(u0, vt)] + [tuple(p) for p in corner] + [out[0], inn[0], (ui, vt)]
    with m.hmap((u0, corner[0][1]), 0.0, 1.03, 3.0, mat="white"):
        m.flat(ring, zb, "white", up=False)
    m.flat(ring, zt, "roof")
    with arcmap(m, ro, 3.0, zt - zb + 0.02, p0, zb - 0.01, "white"):
        m.ribbon_v([tuple(p) for p in corner] + out, zb, zt, "white")
    m.pwall((u0, vt), tuple(corner[0]), zb, zt, 3.1, zt - zb + 0.02, "white")
    # dark inner fascia over the slot, end cap
    m.ribbon_v(inn[::-1], zb - 0.02, zt + 0.06, "metal_dark")
    m.ribbon_v([inn[0], (ui, vt)], zb - 0.02, zt + 0.06, "metal_dark")
    S.poly([(*out[-1], zb), (*inn[-1], zb), (*inn[-1], zt), (*out[-1], zt)], "white", (1, 0, 0))


# ------------------------------------------------------------------------------------------------------ glass wall
GLASS_END = P.pt_w(P.arc_w_phi(P.W_SCREEN_END_U, P.W_R_ROOF), P.W_R_GLASS)[0] - 0.02        # up to the silver return wall


def glass_path():
    """Glass line from the nook round the west corner to the end of the screens.
    -> points, gaps for the door units as (d0, d1) along the path, and the segment index of every unit."""
    r = P.W_R_GLASS
    pts = [(P.W_GLASS_U, P.W_CWALL_V - 0.02), (P.W_GLASS_U, P.arc_w(P.W_GLASS_U, r))]
    marks = []
    u = P.W_GLASS_U
    for a, b in TERRACE_DOORS + [(GLASS_END, None)]:
        ph = phis(u, a, r, 1.5)
        pts += [P.pt_w(x, r) for x in ph[1:]]
        if b is not None:
            marks.append(len(pts) - 1)
            pts.append(P.pt_w(P.arc_w_phi(b, r), r))
            u = b
    return pts, marks


def front_glass(m):
    pts, marks = glass_path()
    if m.lod:
        pts = [pts[0], pts[1]] + [P.pt_w(a, P.W_R_GLASS) for a in phis(P.W_GLASS_U, GLASS_END, P.W_R_GLASS, 13.0)[1:]]
        m.curtain(pts, lambda u, v: ground(u) - 0.3, P.W_FASCIA_BOTTOM)
        return
    d = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        d.append(d[-1] + unit(a, b)[1])
    head_w = P.Z_WEST_DOOR + 2.55
    head_t = P.Z_TERRACE_DOOR + 2.55
    v0, v1 = WEST_DOOR
    top = pts[0][1]
    gaps = [(top - v1, top - v0, head_w)] + [(d[k], d[k + 1], head_t) for k in marks]
    m.curtain(pts, ground, P.W_FASCIA_BOTTOM, step=1.5, transoms=(2.12, 4.10, 4.72, 6.65), gaps=gaps, vd=0.16)
    wf = WF(pts[0], pts[1])
    m.door_unit(wf, top - v1, top - v0, P.Z_WEST_DOOR + 0.02, head_w, "SU_Door_West", "slide", 2, side=1.40)
    for i, k in enumerate(marks):
        wf = WF(pts[k], pts[k + 1])
        m.door_unit(wf, 0.0, wf.L, P.Z_TERRACE_DOOR + 0.02, head_t, "SU_Door_Terrace_%d" % (i + 1), "swing", 4, obj="SU_Door_Terrace")
    # kick plate under the sill so the paving never shows a gap
    m.ribbon_v(pts, P.SKIRT, [ground(p[0]) + 0.05 for p in pts], "metal_dark")


# ------------------------------------------------------------------------------------------------- west end behind it
def recess(m, wf, s0, s1, z0, z1, depth, back, reveal):
    """Side faces and back of a rectangular hole in a wall."""
    S = m.s
    if m.lod:
        S.poly([wf.P(s0, z0), wf.P(s1, z0), wf.P(s1, z1), wf.P(s0, z1)], back, wf.n3())
        return
    d = wf.d3()
    S.poly([wf.P(s0, z0), wf.P(s0, z0, -depth), wf.P(s0, z1, -depth), wf.P(s0, z1)], reveal, d)
    S.poly([wf.P(s1, z0), wf.P(s1, z0, -depth), wf.P(s1, z1, -depth), wf.P(s1, z1)], reveal, (-d[0], -d[1], 0))
    S.poly([wf.P(s0, z0), wf.P(s1, z0), wf.P(s1, z0, -depth), wf.P(s0, z0, -depth)], reveal, (0, 0, 1))
    S.poly([wf.P(s0, z1), wf.P(s1, z1), wf.P(s1, z1, -depth), wf.P(s0, z1, -depth)], reveal, (0, 0, -1))
    S.poly([wf.P(s0, z0, -depth), wf.P(s1, z0, -depth), wf.P(s1, z1, -depth), wf.P(s0, z1, -depth)], back, wf.n3())


def strip_window(m, wf, s0, s1, z0, z1, n, depth=0.14, glass="glass_solid", mat="metal_dark", transom=None):
    """Recessed ribbon window with n lights."""
    recess(m, wf, s0, s1, z0, z1, depth, glass, mat)
    if m.lod:
        return
    for i in range(n + 1):
        x = s0 + (s1 - s0) * i / n
        m._post(wf, min(max(x, s0 + 0.03), s1 - 0.03), z0, z1, 0.06, mat, -depth + 0.05, 0.05)
    for z in (z0, z1 - 0.06) + ((transom,) if transom else ()):
        m._rail(wf, s0, s1, z, z, 0.06, mat, -depth + 0.055, 0.05)


def west_end(m):
    S, lod = m.s, m.lod
    u0, u1 = P.WE_FRAME_U
    v0, v1 = P.WE_FRAME_V
    zb, zt = P.WE_FRAME_Z
    # roof strip of the tall frame
    m.pwall((u0, v1), (u0, v0), zb, zt, 3.1, zt - zb, "white")
    m.pwall((u0, v0), (u1 + 0.02, v0), zb, zt, 1.75, zt - zb, "white")
    m.pwall((u1, v1), (u0, v1), zb, zt, 1.75, zt - zb, "white")
    with m.hmap((u0, v0), math.pi / 2, 3.1, 1.17, mat="white"):
        m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zb, "white", up=False)
    m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zt, "roof")
    # hanging slab at the north end, on one leg
    s0, s1 = P.WE_SLAB_V
    e, z = P.WE_SLAB_U1, P.WE_SLAB_BOTTOM
    m.rbwall((e, s1), (u0, s1), z, zt, 0.6, 2.4)
    m.rbwall((u0, s0), (e, s0), z, zb, 0.6, 2.4)
    m.rbwall((u0, s1), (u0, s0), z, zb, 0.6, 2.4)
    m.rbwall((e, s0), (e, s1), z, zt, 0.6, 2.4)
    m.flat([(u0, s0), (e, s0), (e, s1), (u0, s1)], z, "white", up=False)
    m.flat([(u1, s0), (e, s0), (e, s1), (u1, s1)], zt, "roof")
    S.box(u0 + 0.05, u0 + 0.55, s0 + 0.2, s1 - 0.2, P.SKIRT, z, "cement", skip="TB")
    # the grey box: vertical joints at uneven spacing, two ribbon windows
    ub, (b0, b1), top = P.WE_BOX_U, P.WE_BOX_V, P.WE_BOX_TOP
    wf = WF((ub, b1), (ub, b0))
    wu, wl = P.WE_WIN_UPPER, P.WE_WIN_LOWER
    js = sorted(b1 - v for v in P.WE_BOX_JOINTS)
    gap = 0.022
    if lod:
        S.poly([wf.P(0, P.SKIRT), wf.P(wf.L, P.SKIRT), wf.P(wf.L, top), wf.P(0, top)], "cement", (-1, 0, 0))
        for v2, v3, z0, z1 in (wu, wl):
            S.poly([wf.P(b1 - v3, z0, 0.05), wf.P(b1 - v2, z0, 0.05), wf.P(b1 - v2, z1, 0.05), wf.P(b1 - v3, z1, 0.05)], "glass_solid", (-1, 0, 0))
    else:
        S.poly([wf.P(0, P.SKIRT, -0.03), wf.P(wf.L, P.SKIRT, -0.03), wf.P(wf.L, wl[2], -0.03), wf.P(0, wl[2], -0.03)], "dark", (-1, 0, 0))
        S.poly([wf.P(0, wl[3], -0.03), wf.P(wf.L, wl[3], -0.03), wf.P(wf.L, wu[2], -0.03), wf.P(0, wu[2], -0.03)], "dark", (-1, 0, 0))
        S.poly([wf.P(0, wu[3], -0.03), wf.P(wf.L, wu[3], -0.03), wf.P(wf.L, top, -0.03), wf.P(0, top, -0.03)], "dark", (-1, 0, 0))
        for z0, z1, win in ((P.SKIRT, wl[2], None), (wl[2], wl[3], wl), (wl[3], wu[2], None), (wu[2], wu[3], wu), (wu[3], top, None)):
            cuts = [0.0] + (js if win is None else [b1 - win[1], b1 - win[0]]) + [wf.L]
            for i in range(len(cuts) - 1):
                if win is not None and i == 1:
                    continue
                a = cuts[i] + (gap / 2 if i and win is None else 0)
                b = cuts[i + 1] - (gap / 2 if i < len(cuts) - 2 and win is None else 0)
                S.poly([wf.P(a, z0), wf.P(b, z0), wf.P(b, z1), wf.P(a, z1)], "cement", (-1, 0, 0))
        strip_window(m, wf, b1 - wu[1], b1 - wu[0], wu[2], wu[3], 11, transom=None)
        strip_window(m, wf, b1 - wl[1], b1 - wl[0], wl[2], wl[3], 11, transom=None)
    S.wall(WF((ub, b0), (ub + P.WE_NOOK_DEPTH, b0)), P.SKIRT, P.WE_NOOK_Z, "cement")
    m.flat([(ub, b0), (ub + 0.35, b0), (ub + 0.35, b1), (ub, b1)], top, "metal_dark")
    # louvers from the box to the roof, round the south end, and one strip down to the recessed entrance
    lw = WF((ub + 0.04, v1 - 1.0), (ub + 0.04, P.W_BALLROOM_V0 + 1.0))
    m.louvers(lw, 0.0, lw.L, top, zb, P.WE_LOUVER_BLADES)
    ls = WF((ub + 0.04, P.W_BALLROOM_V0 + 1.0), (u1, P.W_BALLROOM_V0 + 1.0))
    m.louvers(ls, 0.0, ls.L, P.W_ROOF_Z, zb, 16)
    vs = WF((ub + 0.02, b0), (ub + 0.02, P.W_CWALL_V + 0.32))
    m.louvers(vs, 0.0, vs.L, P.WE_NOOK_Z, top, 33 if not lod else 1)
    # recess between the glass front and the box
    un, vg = ub + P.WE_NOOK_DEPTH, P.W_CWALL_V + 0.15
    m.flat([(ub, vg), (un, vg), (un, b0), (ub, b0)], P.WE_NOOK_Z, "white", up=False)
    m.curtain([(un, vg), (P.W_GLASS_U, vg)], P.Z_WEST_DOOR, P.WE_NOOK_Z, step=1.5, transoms=())
    nb = WF((un, b0), (un, vg))
    if lod:
        S.poly([nb.P(0, P.SKIRT), nb.P(nb.L, P.SKIRT), nb.P(nb.L, P.WE_NOOK_Z), nb.P(0, P.WE_NOOK_Z)], "glass_solid", (-1, 0, 0))
    else:
        m.curtain([(un, b0), (un, vg)], P.Z_WEST_DOOR, P.WE_NOOK_Z, step=1.3, gaps=[(1.0, 2.1, 1.6)])
        m.door_unit(nb, 1.0, 2.1, P.Z_WEST_DOOR + 0.02, 1.6, "SU_Door_WestNook", "swing", 1, obj="SU_Door_Other")
    m.ribbon_v([(un, b0), (un, vg), (P.W_GLASS_U, vg)], P.SKIRT, P.Z_WEST_DOOR, "metal_dark")


# ------------------------------------------------------------------------------------------------------- lettering
STROKES = {  # own plain capitals on a 4 x 6 grid: list of polylines
    "S": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3.1), (3, 2.9), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "U": [[(0, 6), (0, 1.2), (1, 0), (3, 0), (4, 1.2), (4, 6)]],
    "D": [[(0, 0), (0, 6), (2.6, 6), (4, 4.6), (4, 1.4), (2.6, 0), (0, 0)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3.1), (3.4, 3.1)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "I": [[(0, 0), (0, 6)]],
    "O": [[(1.1, 0), (0, 1.2), (0, 4.8), (1.1, 6), (2.9, 6), (4, 4.8), (4, 1.2), (2.9, 0), (1.1, 0)]],
    "W": [[(0, 6), (1.2, 0), (2.5, 5), (3.8, 0), (5, 6)]],
    "C": [[(4, 4.9), (2.9, 6), (1.1, 6), (0, 4.8), (0, 1.2), (1.1, 0), (2.9, 0), (4, 1.1)]],
    "M": [[(0, 0), (0, 6), (2.5, 1.6), (5, 6), (5, 0)]],
    "P": [[(0, 0), (0, 6), (2.8, 6), (4, 5.1), (4, 3.7), (2.8, 2.8), (0, 2.8)]],
    "Z": [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3.1), (4, 3.1)]],
    "A": [[(0, 0), (2, 6), (4, 0)], [(0.75, 2.1), (3.25, 2.1)]],
    "R": [[(0, 0), (0, 6), (2.8, 6), (4, 5.1), (4, 3.9), (2.8, 3), (0, 3)], [(2.2, 3), (4, 0)]],
}


def text_width(text, h, track=1.35):
    g = h / 6.0
    w = 0.0
    for ch in text:
        w += 2.6 * g if ch == " " else (max(p[0] for ln in STROKES[ch] for p in ln) + track) * g
    return w - track * g


def write(m, wf, s, z, h, text, weight, mat, out=0.02, track=1.35):
    """Raised lettering from strokes, left to right along the wall as seen from outside. Returns the end position."""
    g = h / 6.0
    for ch in text:
        if ch == " ":
            s += 2.6 * g
            continue
        wmax = 0.0
        for ln in STROKES[ch]:
            for (x0, y0), (x1, y1) in zip(ln[:-1], ln[1:]):
                dx, dy = (x1 - x0) * g, (y1 - y0) * g
                L = math.hypot(dx, dy)
                ex, ey = dx / L * weight * 0.42, dy / L * weight * 0.42      # overlap the corners
                nx, ny = -dy / L * weight / 2, dx / L * weight / 2
                a = (s + x0 * g - ex, z + y0 * g - ey)
                b = (s + x1 * g + ex, z + y1 * g + ey)
                m.s.poly([wf.P(a[0] - nx, a[1] - ny, out), wf.P(b[0] - nx, b[1] - ny, out), wf.P(b[0] + nx, b[1] + ny, out),
                          wf.P(a[0] + nx, a[1] + ny, out)], mat, wf.n3())
            wmax = max(wmax, max(p[0] for p in ln))
        s += (wmax + track) * g
    return s


def lettering(m):
    """STUDENT UNION WEST on the west canopy fascia, near its south end [P]."""
    wf = WF((P.W_CANOPY_U0, P.W_CWALL_V - 0.02), (P.W_CANOPY_U0, P.arc_w(P.W_CANOPY_U0, P.W_R_CANOPY)))
    h = 0.215
    w1, w2 = text_width("STUDENT UNION ", h), text_width("WEST", h)
    s = wf.L - 0.18 - (w1 + 0.35 * h + w2)
    e = write(m, wf, s, P.W_CANOPY_Z[0] + 0.052, h, "STUDENT UNION ", 0.045, "letters")
    write(m, wf, e, P.W_CANOPY_Z[0] + 0.052, h, "WEST", 0.022, "letters")


# --------------------------------------------------------------------------------------------- what shows through the glass
def shell(m):
    """Plain floors, ceilings, back walls and columns behind the glass. The interior model replaces this object."""
    S = m.s
    with S.on("SU_InteriorShell"):
        r0 = P.W_R_GLASS + 0.35
        ph = phis(P.W_GLASS_U + 0.35, P.W_SCREEN_END_U, r0, 9.0)
        edge = [P.pt_w(a, r0) for a in ph]
        back = [(p[0], -1.6 if p[0] < -72 else -4.6) for p in edge]
        for i in range(len(edge) - 1):
            a, b, c, d = edge[i], edge[i + 1], back[i + 1], back[i]
            z0, z1 = ground(a[0]), ground(b[0])
            S.poly([(*a, z0), (*b, z1), (*c, z1), (*d, z0)], "in_floor", (0, 0, 1))
            S.poly([(*a, 4.15), (*b, 4.15), (*c, 4.15), (*d, 4.15)], "in_ceiling", (0, 0, -1))
            S.poly([(*a, P.Z_UPPER), (*b, P.Z_UPPER), (*c, P.Z_UPPER), (*d, P.Z_UPPER)], "in_floor", (0, 0, 1))
            S.poly([(*a, 8.5), (*b, 8.5), (*c, 8.5), (*d, 8.5)], "in_ceiling", (0, 0, -1))
            S.poly([(*a, 4.15), (*b, 4.15), (*b, P.Z_UPPER), (*a, P.Z_UPPER)], "in_ceiling", (0, -1, 0))
            S.poly([(*d, z0), (*c, z1), (*c, 8.5), (*d, 8.5)], "in_wall", (0, -1, 0))
            q = P.pt_w((ph[i] + ph[i + 1]) / 2, P.W_R_GLASS + 2.4)
            S.cyl((*q, z0), (*q, 8.5), 0.30, "in_wall", n=10)
        x = edge[-1]
        S.poly([(*x, 0.0), (*back[-1], 0.0), (*back[-1], 8.5), (*x, 8.5)], "in_wall", (-1, 0, 0))
        S.poly([(P.W_GLASS_U + 0.35, 2.0, -0.95), (-72.0, 2.0, -0.6), (-72.0, 2.0, 8.5), (P.W_GLASS_U + 0.35, 2.0, 8.5)], "in_wall", (0, -1, 0))
        m.flat([(edge[0][0], 2.0), (edge[0][0], -1.6), (-72.0, -1.6), (-72.0, 2.0)], -0.62, "in_floor")
