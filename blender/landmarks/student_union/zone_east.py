"""East wing: the smaller curved front over the sunken court, the tall frame at its east end with the 9th Street entrance,
the concrete wall, and the frame with corner glass on the south side."""
import math

import numpy as np

import params as P
from lib.geo import WF
from kit import frange, unit

C = (P.E_CU, P.E_CV)
GLASS_U = (73.80, P.E_DOOR[0])
EAST = P.E_FRAME_U[1]
# door units on the terrace [P]: u0, u1, leaves
TERRACE_DOORS = ((90.30, 92.30, 2), (87.20, 89.20, 2), (73.95, 74.95, 1))


def ztop(v):
    v0, z, k = P.E_SLAB
    return z + (v - v0) * k


def phis(u0, u1, r, step):
    a, b = P.arc_e_phi(u0, r), P.arc_e_phi(u1, r)
    n = max(1, int(round(abs(b - a) * r / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def arcmap(m, r, pw, ph, phi0, z0, mat="panel"):
    def fn(p):
        phi = math.atan2(p[0] - C[0], C[1] - p[1])
        return ((phi0 - phi) * r / (pw * 4), (p[2] - z0) / (ph * 4))
    return m.s.uvmap(mat, fn)


def build(m):
    front_roof(m)
    screens(m)
    canopy(m)
    frame_and_pier(m)
    glass(m)
    bay(m)
    concrete_wall(m)
    south_frame(m)
    theater(m)
    if not m.lod:
        lettering(m)
        shell(m)


# ------------------------------------------------------------------------------------------------------ front roof
def front_roof(m):
    S, lod = m.s, m.lod
    r = P.E_R_ROOF
    zb, zt = P.E_FRAME_Z
    u0 = P.E_FRAME_U[0]
    ph = phis(EAST, u0, r, 2.334 if not lod else 10.0)
    edge = [P.pt_e(a, r) for a in ph]
    with arcmap(m, r, 2.334, zt - zb, ph[0], zb):
        m.ribbon_v(edge, zb, zt, "panel")
    vw = P.E_FRAME_WALL_V
    m.pwall((EAST, vw), edge[0], zb, zt, 2.9, zt - zb, "white")
    # roof surface, rising a little to the north
    vs = P.E_SLAB[0]
    for i in range(len(edge) - 1):
        (a, va), (b, vb) = edge[i], edge[i + 1]
        S.poly([(a, vs, ztop(vs)), (a, va, zt - 0.03), (b, vb, zt - 0.03), (b, vs, ztop(vs))], "roof", (0, 0, 1))
    S.wall(WF((u0, vs), (P.E_SLOT_U, vs)), P.E_ROOF_Z - 0.1, ztop(vs), "panel")
    S.poly([(u0, vs, 8.9), (u0, edge[-1][1], 8.9), (u0, edge[-1][1], zt), (u0, vs, ztop(vs))], "panel", (-1, 0, 0))
    # soffit from the edge to the glass, and round the east end
    rg = P.E_R_GLASS + 0.12
    ue = P.E_SCREEN_U[1]
    ph2 = phis(ue, u0 + 0.9, r, 2.334 if not lod else 10.0)
    with m.polar(C, r, 2.334, 1.17, sign=-1.0, mat="white", phi0=ph[0]):
        m.ribbon([P.pt_e(a, r) for a in ph2], [P.pt_e(a, rg) for a in ph2], zb, zb, "white", (0, 0, -1))
    with m.hmap((EAST, vw), 0.0, 1.23, 2.0, mat="white"):
        m.flat([(ue, vw), (EAST, vw), edge[0], (ue, P.arc_e(ue, r))], zb, "white", up=False)
    # lower main roof
    zr = P.E_ROOF_Z
    m.flat([(68.95, P.E_SF_V[1]), (P.E_WALL_U - 0.05, P.E_SF_V[1]), (P.E_WALL_U - 0.05, P.E_WALL_V[1]), (P.E_SLOT_U, P.E_WALL_V[1]),
            (P.E_SLOT_U, vs), (68.95, vs)], zr, "roof")
    m.flat([(68.95, vs), (u0, vs), (u0, -8.6), (68.95, -8.6)], zr - 0.06, "roof")
    if not lod:
        S.box(69.5, 70.1, -27.5, -26.9, zr, 9.75, "metal", skip="B")                           # [L] the only thing on this roof


def screens(m):
    """Four rows of perforated panels along the curve and round the east end."""
    S, lod = m.s, m.lod
    rng = np.random.default_rng([P.SEED, 51])
    z0, z1 = P.E_SCREEN_Z
    r, rows, pw = P.E_R_SCREEN, P.E_SCREEN_ROWS, P.E_SCREEN_PANEL
    u0, u1 = P.E_SCREEN_U
    a0, a1 = P.arc_e_phi(u1, r), P.arc_e_phi(u0, r)
    n = int(round((a0 - a1) * r / pw)) if not lod else 3
    ph = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    north = [P.pt_e(a, r) for a in ph]
    ve = P.E_FRAME_WALL_V + P.E_FRAME_WALL_T
    k = max(1, int(round((north[0][1] - ve) / pw))) if not lod else 1
    east = [(u1, ve + (north[0][1] - ve) * i / k) for i in range(k + 1)]
    pts = east[:-1] + north
    if lod:
        rows = 1
    h = (z1 - z0) / rows
    for i in range(len(pts) - 1):
        wf = WF(pts[i], pts[i + 1])
        for j in range(rows):
            m.screen_quad(wf, 0, wf.L, z0 + j * h, z0 + (j + 1) * h, rng, half=1)
        if lod:
            continue
        for sg, off in ((1.0, 0.012), (-1.0, -0.012)):
            S.poly([wf.P(off, z0, -0.02), wf.P(off, z0, -0.16), wf.P(off, z1, -0.16), wf.P(off, z1, -0.02)], "white", (wf.d[0] * sg, wf.d[1] * sg, 0))
        for j in range(rows + 1):
            z = min(max(z0 + j * h, z0 + 0.03), z1 - 0.03)
            m._rail(wf, 0, wf.L, z - 0.03, z - 0.03, 0.06, "white", -0.04, 0.05)
        if (i - k) % 4 == 0 or i == 0:
            m._post(wf, 0.16, P.E_CANOPY_Z[1], P.E_FRAME_Z[0], 0.24, "white", -0.18, 0.18)


def canopy(m):
    S, lod = m.s, m.lod
    zb, zt = P.E_CANOPY_Z
    ro, ri = P.E_R_CANOPY, P.E_R_SCREEN + 0.06
    u0, ue = P.E_PIER_U[1], P.E_SCREEN_U[1] - 0.05
    ph = phis(ue, u0, ri, 2.334 if not lod else 10.0)
    out, inn = [P.pt_e(a, ro) for a in ph], [P.pt_e(a, ri) for a in ph]
    vs = P.E_FRAME_WALL_V + 0.02
    x = EAST + 0.12
    corner = [(x, P.arc_e(x, ro)), ((x + out[0][0]) / 2, P.arc_e((x + out[0][0]) / 2, ro))]
    with m.polar(C, ri, 2.334, 1.10, sign=-1.0, mat="white", phi0=ph[0]):
        m.ribbon(out, inn, zb, zb, "white", (0, 0, -1))
    m.ribbon(out, inn, zt, zt, "roof", (0, 0, 1))
    ring = [(ue, vs), (x, vs), corner[0], corner[1], out[0], inn[0]]
    with m.hmap((x, vs), 0.0, 1.27, 2.33, mat="white"):
        m.flat(ring, zb, "white", up=False)
    m.flat(ring, zt, "roof")
    m.pwall((x, vs), corner[0], zb, zt, 2.9, zt - zb, "white")
    with arcmap(m, ro, 2.334, zt - zb, P.arc_e_phi(x, ro), zb, "white"):
        m.ribbon_v(corner + out, zb, zt, "white")
    m.ribbon_v(inn[::-1], zb - 0.02, zt + 0.05, "metal_dark")
    m.ribbon_v([inn[0], (ue, vs)], zb - 0.02, zt + 0.05, "metal_dark")
    S.wall(WF((P.E_SLOT_U + 1.4, vs), (x, vs)), zb, zt, "white")


def frame_and_pier(m):
    """The side wall that makes the east end a tall C, and the silver pier at the west end over the court."""
    S = m.s
    v0, v1 = P.E_FRAME_WALL_V, P.E_FRAME_WALL_V + P.E_FRAME_WALL_T
    zc, zt = P.E_CANOPY_Z[1], P.E_FRAME_Z[1]
    ua = P.E_SLOT_U
    rows = (zt - P.E_CANOPY_Z[0]) / 6
    m.pwall((ua, v0), (EAST, v0), P.E_CANOPY_Z[0], zt, (EAST - ua) / 3, rows, "panel")
    m.pwall((EAST, v0), (EAST, v1), zc, P.E_FRAME_Z[0], 0.88, rows, "white", zj=P.E_CANOPY_Z[0])
    m.pwall((EAST, v1), (P.E_SCREEN_U[1] - 0.1, v1), zc, P.E_FRAME_Z[0], 1.25, rows, "panel", zj=P.E_CANOPY_Z[0])
    m.flat([(ua, v0), (EAST, v0), (EAST, v0 + 0.3), (ua, v0 + 0.3)], P.E_CANOPY_Z[0], "panel", up=False)
    m.flat([(ua, v0), (EAST, v0), (EAST, P.E_SLAB[0] + 0.5), (ua, P.E_SLAB[0] + 0.5)], zt - 0.02, "roof")
    S.poly([(ua, v0, P.E_ROOF_Z), (ua, P.E_SLAB[0], P.E_ROOF_Z), (ua, P.E_SLAB[0], ztop(P.E_SLAB[0])), (ua, v0, zt)], "panel", (-1, 0, 0))
    # pier
    a, b = P.E_PIER_U
    f = P.arc_e(b, P.E_R_ROOF) - 0.02
    k = P.arc_e(a, P.E_R_GLASS) - 0.3
    z0, z1 = P.SKIRT_COURT, P.E_FRAME_Z[0]
    ph = 1.19
    m.pwall((b, f), (a, f), z0, z1, b - a, ph, zj=z1 - ph * 12)
    m.pwall((b, k), (b, f), z0, z1, 1.6, ph, zj=z1 - ph * 12)
    m.pwall((a, f), (a, k), z0, z1, 1.6, ph, zj=z1 - ph * 12)


# ----------------------------------------------------------------------------------------------------------- glass
def glass_path():
    """From the slot beside the concrete wall round the east corner and along the curve to the pier."""
    r = P.E_R_GLASS
    ue = GLASS_U[1]
    vs = P.E_FRAME_WALL_V + 0.14
    pts = [(P.E_SLOT_U, P.E_WALL_V[1]), (P.E_SLOT_U, vs), (ue, vs), (ue, P.arc_e(ue, r))]
    marks = []
    u = ue
    for b, a, n in TERRACE_DOORS:
        ph = phis(u, a, r, 1.5)
        pts += [P.pt_e(x, r) for x in ph[1:]]
        marks.append((len(pts) - 1, n))
        pts.append(P.pt_e(P.arc_e_phi(b, r), r))
        u = b
    pts.append(P.pt_e(P.arc_e_phi(GLASS_U[0] - 0.05, r), r))
    return pts, marks


def glass(m):
    r = P.E_R_GLASS
    z0, zt = P.ET_Z, P.E_FRAME_Z[0]
    zc = P.E_CANOPY_Z[0]
    if m.lod:
        pts = [(P.E_SLOT_U, P.E_WALL_V[1]), (P.E_SLOT_U, P.E_FRAME_WALL_V + 0.14), (GLASS_U[1], P.E_FRAME_WALL_V + 0.14)]
        pts += [P.pt_e(a, r) for a in phis(GLASS_U[1], GLASS_U[0], r, 10.0)]
        m.curtain(pts[:3], P.SKIRT, zc)
        m.curtain(pts[2:], P.SKIRT, zt)
        S = m.s
        S.poly([(P.E_SLOT_U, P.E_WALL_V[1], zc), (P.E_SLOT_U, P.E_FRAME_WALL_V, zc), (P.E_SLOT_U, P.E_FRAME_WALL_V, 9.0), (P.E_SLOT_U, P.E_WALL_V[1], 9.0)],
               "glass_solid", (1, 0, 0))
        return
    pts, marks = glass_path()
    d = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        d.append(d[-1] + unit(a, b)[1])
    _, v0, v1, sill, head = P.E_DOOR
    s0 = d[2] + (v0 - pts[2][1])
    s1 = d[2] + (v1 - pts[2][1])
    head_t = z0 + 2.21                                             # [P] 2.55
    # the glass under the frame wall stops at the canopy
    m.curtain(pts[1:3], z0 - 0.02, zc, step=1.5, transoms=(2.75,), last=False)
    m.curtain(pts[:2], z0 - 0.02, P.E_ROOF_Z - 0.1, step=0.80, transoms=(2.75, 4.35, 6.6))
    gaps = [(s0 - d[2], s1 - d[2], head)] + [(d[k] - d[2], d[k + 1] - d[2], head_t) for k, _ in marks]
    m.curtain(pts[2:], z0 - 0.02, zc, step=1.5, transoms=(2.75,), gaps=gaps, vd=0.16)
    # upper floor: one more glass line, its east side stands back behind the screen
    ue = P.E_UPPER_GLASS_U
    vs = P.E_FRAME_WALL_V + 0.14
    zm = P.E_CANOPY_Z[1] - 0.06
    upper = [(ue, P.E_FRAME_WALL_V + P.E_FRAME_WALL_T)] + [P.pt_e(a, r) for a in phis(ue, GLASS_U[0] - 0.05, r, 1.5)]
    m.curtain(upper, zm, zt, step=1.5, transoms=(4.35, 6.6), vd=0.16)
    curve = [P.pt_e(a, r - 0.02) for a in phis(GLASS_U[1], GLASS_U[0] - 0.05, r, 3.0)]
    edge = [P.pt_e(a, P.E_R_SCREEN + 0.05) for a in phis(GLASS_U[1], GLASS_U[0] - 0.05, r, 3.0)]
    m.ribbon(edge, curve, zm, zm, "metal_dark", (0, 0, 1))              # floor of the gap between screen and glass
    m.flat([(ue, vs), (GLASS_U[1] + 0.02, vs), curve[0], (ue, P.arc_e(ue, r))], zm, "metal_dark")
    m.flat([(ue, vs), (GLASS_U[1] + 0.02, vs), curve[0], (ue, P.arc_e(ue, r))], zc, "metal_dark", up=False)
    m.ribbon_v(pts, P.SKIRT, z0 - 0.02, "metal_dark")
    wf = WF(pts[2], pts[3])
    m.door_unit(wf, s0 - d[2], s1 - d[2], sill, head, "SU_Door_East", "slide", 2, side=0.62)
    for i, (k, n) in enumerate(marks):
        wf = WF(pts[k], pts[k + 1])
        m.door_unit(wf, 0.0, wf.L, z0 + 0.02, head_t, "SU_Door_EastTerrace_%d" % (i + 1), "swing", n, obj="SU_Door_Other")


def bay(m):
    """Tall glass bay between the curve and the 1969 block, standing in the court."""
    S = m.s
    u0, u1, v, z0, z1 = P.E_BAY
    f, w = 0.45, 0.62
    zb = P.SKIRT_COURT
    for a, b in ((u0, u0 + f), (u1 - f, u1)):
        m.pwall((b, v), (a, v), zb, z1, f, 1.19, zj=z1 - 1.19 * 12)
        S.wall(WF((a, v), (a, v - 2.6)), zb, z1, "panel")
        S.wall(WF((b, v - 2.6), (b, v)), zb, z1, "panel")
    S.box(u0, u1, v - 0.8, v, z1 - f, z1, "panel", skip="S")
    m.flat([(u0, v - 2.6), (u1, v - 2.6), (u1, v), (u0, v)], z1 - 0.02, "roof")
    m.curtain([(u1 - f, v - 0.28), (u0 + f, v - 0.28)], z0, z1 - f, step=1.22, transoms=(-2.0, -0.55, 0.9, 2.75, 4.6, 6.6), glass="glass_solid",
              mat="metal", vd=0.12)
    m.ribbon_v([(u1 - f, v - 0.28), (u0 + f, v - 0.28)], zb, z0, "concrete")
    # between the bay and the pier
    m.pwall((P.E_PIER_U[0], v - 1.4), (u1, v - 1.4), zb, P.E_ROOF_Z, 1.2, 1.19, "panel")


def concrete_wall(m):
    """Three tall concrete panels beside the east entrance."""
    S = m.s
    u, (v0, v1), zt = P.E_WALL_U, P.E_WALL_V, P.E_WALL_TOP
    wf = WF((u, v0), (u, v1))
    if m.lod:
        S.wall(wf, P.SKIRT, zt, "cement")
    else:
        g = 0.015
        n = 3
        S.poly([wf.P(0, P.SKIRT, -0.03), wf.P(wf.L, P.SKIRT, -0.03), wf.P(wf.L, zt, -0.03), wf.P(0, zt, -0.03)], "dark", wf.n3())
        for i in range(n):
            a, b = wf.L * i / n + (g if i else 0), wf.L * (i + 1) / n - (g if i < n - 1 else 0)
            for z0, z1 in ((P.SKIRT, 3.40 - g), (3.40 + g, zt)):
                S.poly([wf.P(a, z0), wf.P(b, z0), wf.P(b, z1), wf.P(a, z1)], "cement", wf.n3())
    m.pwall((u, v1), (P.E_SLOT_U, v1), P.SKIRT, zt, 3.0, 5.7, "cement", zj=3.40)
    m.pwall((P.E_SF_GLASS[1] - 0.3, v0), (u, v0), P.SKIRT, zt, 3.0, 5.7, "cement", zj=3.40)
    m.flat([(u - 0.35, v0), (u, v0), (u, v1), (u - 0.35, v1)], zt, "concrete")
    m.flat([(P.E_SLOT_U, v1 - 0.35), (u - 0.35, v1 - 0.35), (u - 0.35, v1), (P.E_SLOT_U, v1)], zt, "concrete")


# ----------------------------------------------------------------------------------------------------- south frame
def south_frame(m):
    S, lod = m.s, m.lod
    (u0, u1), (v0, v1) = P.E_SF_U, P.E_SF_V
    ur, vr = P.E_SF_RETURN_U, P.E_SF_RETURN_V
    ring = [(u0, v0), (u1, v0), (u1, vr), (ur, vr), (ur, v1), (u0, v1)]
    zt0, zt1 = P.E_SF_TOP
    zb0, zb1 = P.E_SF_SLAB
    for z0, z1, top in ((zt0, zt1, "roof"), (zb0, zb1, "roof")):
        for p, q in zip(ring, ring[1:] + ring[:1]):
            if z0 == zb0 and q[0] < u1 - 0.1 and p[1] > v0 + 0.1:
                continue
            m.pwall(p, q, z0 if p[1] < v1 - 0.1 or p[0] > ur + 0.1 else 8.9, z1, 2.334, z1 - z0, "white")
        with m.hmap((u1, v0), 0.0, 2.334, 1.1, mat="white"):
            m.flat(ring, z0, "white", up=False)
        m.flat(ring, z1, top)
    # west end wall, white panels, over a louvred recess
    m.rbwall((u0, -30.9), (u0, v0 + 0.02), zb0, zt0, (zt0 - zb0) / 8, 2.4)
    m.rbwall((u0 + 0.35, v0 + 0.02), (u0 + 0.35, -30.9), zb1, zt0, (zt0 - zb1) / 8, 2.4)
    S.wall(WF((u0, v0 + 0.02), (u0 + 0.35, v0 + 0.02)), zb1, zt0, "white")
    lw = WF((u0 + 0.5, -30.9), (u0 + 0.5, P.E_SF_GLASS[0]))
    m.louvers(lw, 0, lw.L, P.SKIRT if lod else 0.0, zb0, 12)
    m.ribbon_v([lw.p0, lw.p1], P.SKIRT, 0.0, "concrete")
    # screen on the south side, glass behind it and round the corner
    rng = np.random.default_rng([P.SEED, 52])
    vs, a, b = P.E_SF_SCREEN
    wf = WF((a, vs), (b, vs))
    z0, z1 = zb1 + 0.12, zt0 - 0.12
    n, rows = (21, 4) if not lod else (1, 1)
    w, h = wf.L / n, (z1 - z0) / rows
    for i in range(n):
        for j in range(rows):
            m.screen_quad(wf, i * w, (i + 1) * w, z0 + j * h, z0 + (j + 1) * h, rng, half=1)
    if not lod:
        for i in range(n + 1):
            x = min(max(i * w, 0.03), wf.L - 0.03)
            m._post(wf, x, z0 if i % 3 else zb1, z1 if i % 3 else zt0, 0.05 if i % 3 else 0.10, "white", -0.02, 0.14)
        for j in range(rows + 1):
            z = min(max(z0 + j * h, z0 + 0.03), z1 - 0.03)
            m._rail(wf, 0, wf.L, z - 0.03, z - 0.03, 0.06, "white", -0.04, 0.05)
        S.box(u1 - 0.42, u1 - 0.18, v0 + 0.16, v0 + 0.40, zb1, zt0, "metal", skip="TB")
        S.box(u1 - 0.42, u1 - 0.18, vr - 0.5, vr - 0.26, zb1, zt0, "metal", skip="TB")
    vg, ug = P.E_SF_GLASS
    path = [(u0 + 0.35, vg), (ug, vg), (ug, P.E_WALL_V[0])]
    m.curtain(path, zb1, zt0, step=1.55, transoms=(6.55,), glass="glass", mat="metal")
    # ground floor: low concrete wall with a glass strip under the slab
    m.curtain(path, 2.54, zb0, step=1.55, glass="glass_solid", mat="metal", base=0.08)
    with m.hmap((0, 0), 0.0, 3.1, 3.1, mat="cement"):
        for p, q in zip(path[:-1], path[1:]):
            m.pwall(p, q, P.SKIRT, 2.54, 3.1, 4.2, "cement", zj=-1.6)


def theater(m):
    """Lower floor glass towards the sunken court, under the terrace."""
    v = P.TH_V
    mull = P.TH_MULL
    z0, zt, head = P.Z_LOWER, P.ET_FASCIA[0], P.TH_DOOR[3]
    d0, d1 = P.TH_DOOR[0], P.TH_DOOR[1]
    if m.lod:
        m.curtain([(mull[0], v), (mull[-1], v)], P.SKIRT_COURT, zt)
        return
    pts = [(u, v) for u in mull if not d0 < u < d1]
    k = [i for i, p in enumerate(pts) if abs(p[0] - d1) < 0.01][0]
    dist = pts[0][0] - pts[k][0]
    m.curtain(pts, z0, zt, step=9.0, transoms=(head,), gaps=[(dist, dist + d1 - d0, head)], mat="metal", vw=0.07)
    m.ribbon_v(pts, P.SKIRT_COURT, z0, "concrete")
    wf = WF((d1, v), (d0, v))
    m._post(wf, wf.L / 2, z0, head, 0.10, "metal", 0.05, 0.14)
    for i in range(2):
        s = wf.L * i / 2
        m.door_unit(wf, s, s + wf.L / 2, z0 + 0.02, head, "SU_Door_Theater_%d" % (i + 1), "swing", 2, obj="SU_Door_Other")


def lettering(m):
    """The building's name on the canopy edge over the terrace; extent [P] from the photo from the north-east."""
    from zone_west import text_width, write
    zb, _ = P.E_CANOPY_Z
    h = 0.20
    words, r = ("DIAZ", "COMPEAN", "STUDENT", "UNION"), P.E_R_CANOPY
    gap = 0.17
    u, total = 89.87, sum(text_width(w, h) for w in words) + 3 * gap
    k = (89.87 - 84.74) / total                                  # [P] a little wider than the plain strokes
    for w in words:                                              # word by word, so the letters follow the curve
        L = text_width(w, h) * k
        wf = WF(P.pt_e(P.arc_e_phi(u, r), r), P.pt_e(P.arc_e_phi(u - L, r), r))
        write(m, wf, 0.0, zb + 0.075, h, w, 0.036, "letters", out=0.03, track=1.35 * k)
        u -= L + gap * k


def shell(m):
    """Floors, ceilings, a back wall and columns behind the glass, until the interior model replaces them."""
    S = m.s
    with S.on("SU_InteriorShell"):
        r = P.E_R_GLASS + 0.3
        ph = phis(P.E_UPPER_GLASS_U - 0.35, GLASS_U[0] + 0.3, r, 8.0)
        edge = [P.pt_e(a, r) for a in ph]
        vb = P.E_FRAME_WALL_V + 0.35
        z0 = P.ET_Z
        for i in range(len(edge) - 1):
            a, b = edge[i], edge[i + 1]
            for z, mat, up in ((z0, "in_floor", 1), (4.12, "in_ceiling", -1), (P.Z_UPPER, "in_floor", 1), (9.22, "in_ceiling", -1)):
                S.poly([(*a, z), (*b, z), (b[0], vb, z), (a[0], vb, z)], mat, (0, 0, up))
            S.poly([(*a, 4.12), (*b, 4.12), (*b, P.Z_UPPER), (*a, P.Z_UPPER)], "in_ceiling", (0, 1, 0))
            S.poly([(a[0], vb, z0), (b[0], vb, z0), (b[0], vb, 9.22), (a[0], vb, 9.22)], "in_wall", (0, 1, 0))
            q = P.pt_e((ph[i] + ph[i + 1]) / 2, r + 2.0)
            S.cyl((*q, z0), (*q, 9.22), 0.28, "in_ceiling", n=10)
        # slot and south corner
        m.flat([(P.E_SLOT_U - 6, P.E_WALL_V[1]), (P.E_SLOT_U - 0.1, P.E_WALL_V[1]), (P.E_SLOT_U - 0.1, vb), (P.E_SLOT_U - 6, vb)], z0, "in_floor")
        S.poly([(P.E_SLOT_U - 3, P.E_WALL_V[1], z0), (P.E_SLOT_U - 3, vb, z0), (P.E_SLOT_U - 3, vb, 8.9), (P.E_SLOT_U - 3, P.E_WALL_V[1], 8.9)], "in_wall", (1, 0, 0))
        vg, ug = P.E_SF_GLASS
        u0 = P.E_SF_U[0] + 0.5
        m.flat([(u0, vg + 0.2), (ug - 0.2, vg + 0.2), (ug - 0.2, -29.6), (u0, -29.6)], 4.05, "in_floor")
        m.flat([(u0, vg + 0.2), (ug - 0.2, vg + 0.2), (ug - 0.2, -29.6), (u0, -29.6)], 8.75, "in_ceiling", up=False)
        S.poly([(u0, -29.6, 4.05), (ug - 0.2, -29.6, 4.05), (ug - 0.2, -29.6, 8.75), (u0, -29.6, 8.75)], "in_wall", (0, -1, 0))
        # theater lobby
        a, b = P.TH_U
        zl, zc = P.Z_LOWER, P.ET_FASCIA[0]
        m.flat([(a, P.TH_V - 0.2), (b, P.TH_V - 0.2), (b, -15.0), (a, -15.0)], zl, "in_floor")
        m.flat([(a, P.TH_V - 0.2), (b, P.TH_V - 0.2), (b, -15.0), (a, -15.0)], zc, "in_ceiling", up=False)
        S.poly([(a, -15.0, zl), (b, -15.0, zl), (b, -15.0, zc), (a, -15.0, zc)], "in_wall", (0, 1, 0))
        for u, sg in ((a, 1), (b, -1)):
            S.poly([(u, P.TH_V - 0.2, zl), (u, -15.0, zl), (u, -15.0, zc), (u, P.TH_V - 0.2, zc)], "in_wall", (sg, 0, 0))
