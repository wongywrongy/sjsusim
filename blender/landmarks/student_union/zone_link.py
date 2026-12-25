"""Glass link between the west wing and the 1969 block, its saw-tooth skylights, and the perforated tower beside it."""
import numpy as np

import params as P
from lib.geo import WF
from kit import frange

U_EAST = 4.9                     # the link roof runs under the ring of the 1969 block up to its wall
SOUTH_DOOR = P.L_DOOR_S
NORTH_DOOR = P.L_DOOR_N


def build(m):
    roof(m)
    glass(m)
    tower(m)
    if not m.lod:
        shell(m)


def roof(m):
    S = m.s
    z, lip = P.L_ROOF_Z, P.L_LIP_Z
    v0, v1 = P.L_SOUTH_V - 0.12, P.L_NORTH_V + 0.12
    u0, u1 = P.L_TEETH_U
    zh = P.L_TEETH_Z
    holes = [] if m.lod else [[(u0, a), (u1, a), (u1, b), (u0, b)] for a, b in P.L_TEETH]
    m.flat_holes([(P.L_U[0], v0 + 0.25), (U_EAST, v0 + 0.25), (U_EAST, v1 - 0.25), (P.L_U[0], v1 - 0.25)], holes, z, "roof")
    # metal edge over both glass walls
    S.box(P.W_TIP[0], U_EAST - 0.8, v0, v0 + 0.3, z - 0.02, lip, "panel", skip="B")
    S.box(P.N_EAST_U, P.C_HIGH[0] + 0.7, v1 - 0.3, v1, z - 0.02, lip, "panel", skip="B")
    for a, b in P.L_TEETH:
        zb = b - 0.10
        S.poly([(u0, a, lip), (u1, a, lip), (u1, b, zh), (u0, b, zh)], "panel", (0, -1, 2))
        S.poly([(u0, a, z), (u1, a, z), (u1, a, lip), (u0, a, lip)], "panel", (0, -1, 0))
        for u, sg in ((u0, -1.0), (u1, 1.0)):
            S.poly([(u, a, z), (u, b, z), (u, b, zh), (u, a, lip)], "panel", (sg, 0, 0))
        S.poly([(u1, b, zh - 0.28), (u0, b, zh - 0.28), (u0, b, zh), (u1, b, zh)], "panel", (0, 1, 0))
        if m.lod:
            S.poly([(u1, b, z), (u0, b, z), (u0, b, zh - 0.28), (u1, b, zh - 0.28)], "glass_solid", (0, 1, 0))
        else:
            S.poly([(u0, zb, zh - 0.28), (u1, zb, zh - 0.28), (u1, b, zh - 0.28), (u0, b, zh - 0.28)], "panel", (0, 0, -1))
            m.curtain([(u1, zb), (u0, zb)], z, zh - 0.28, step=1.4, glass="glass_dark", mat="metal", vd=0.08, base=0.14)
            with S.on("SU_InteriorShell"):                     # light well under the tooth, closed from below
                S.poly([(u0, a, z - 0.02), (u1, a, z - 0.02), (u1, b, z - 0.02), (u0, b, z - 0.02)], "in_ceiling", (0, 0, 1))


def glass(m):
    zt = P.L_ROOF_Z
    a, b = P.L_SOUTH_U
    v = P.L_SOUTH_V
    d0, d1, sill, head = SOUTH_DOOR
    path = [(a, v), (b, v)]
    m.curtain(path, 0.33, zt, step=P.L_MULL, transoms=P.L_TRANSOMS, mat="metal", vw=0.065, vd=0.17, gaps=[(d0 - a, d1 - a, head)])
    m.ribbon_v(path, P.SKIRT, 0.33, "metal_dark")
    wf = WF(*path)
    m.door_unit(wf, d0 - a, d1 - a, sill, head, "SU_Door_South", "slide", 2, side=1.17)
    # two more bays over the terrace of the 1969 block, behind a heavier post
    m.curtain([(b, v), (4.05, v)], P.Z_UPPER - 0.02, zt, step=1.29, transoms=P.L_TRANSOMS[1:], mat="metal", vw=0.065, vd=0.17, first=False)
    if not m.lod:
        m.s.box(b - 0.12, b + 0.12, v - 0.16, v + 0.10, P.Z_UPPER - 0.4, zt, "metal", skip="TB")
        m.s.box(b + 0.28, b + 0.40, v - 0.16, v + 0.10, P.Z_UPPER, zt, "metal", skip="TB")
        # white header box over the doors
        m.s.box(d0 - 0.18, d1 + 0.22, v - 0.62, v - 0.03, head, head + 0.40, "white", skip="N")
    a, b = P.C_HIGH[0], P.N_EAST_U
    v = P.L_NORTH_V
    d0, d1, sill, head = NORTH_DOOR
    path = [(a, v), (b, v)]
    m.curtain(path, 0.31, zt, step=P.L_MULL, transoms=P.L_TRANSOMS, mat="metal", vw=0.065, vd=0.17, gaps=[(a - d1, a - d0, head)])
    m.ribbon_v(path, P.SKIRT, 0.31, "metal_dark")
    m.pwall((1.90, v + 0.02), (a, v + 0.02), P.SKIRT, zt, 0.8, 2.86, "panel")           # closes the gap to the 1969 block
    m.door_unit(WF(*path), a - d1, a - d0, sill, head, "SU_Door_North", "slide", 2, side=0.80)
    if not m.lod:
        m.s.box(d0 - 0.18, d1 + 0.18, v + 0.03, v + 0.62, head, head + 0.40, "white", skip="S")


def tower(m):
    S, lod = m.s, m.lod
    rng = np.random.default_rng([P.SEED, 41])
    # concrete foot, dark neck
    (a, b), (c, d), (z0, z1) = P.T_BASE_U, P.T_BASE_V, P.T_BASE_Z
    S.box(a, b, c, d, -0.9, z1, "concrete", skip="B")
    if not lod:                                                              # [P] shallow upright ribs, seen on the east side in ref 02
        ring = [(a, c), (b, c), (b, d), (a, d)]
        for k in range(4):
            wf = WF(ring[k], ring[(k + 1) % 4])
            n = 8
            for i in range(n):
                m._post(wf, wf.L * (i + 0.5) / n, z0 - 0.6, z1 - 0.25, 0.20, "concrete", 0.055, 0.055)
    (u0, u1), (v0, v1), (zs, ze) = P.T_BOX_U, P.T_BOX_V, P.T_BOX_Z
    S.box(u0 + 0.25, u1 - 0.25, v0 + 0.25, v1 - 0.25, z1, zs + 0.05, "metal_dark", skip="B")
    # perforated box, 3 x 12 panels a side
    corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    nx, nz = (3, 12) if not lod else (1, 1)
    for k in range(4):
        wf = WF(corners[k], corners[(k + 1) % 4])
        w, h = wf.L / nx, (ze - zs) / nz
        for i in range(nx):
            for j in range(nz):
                m.screen_quad(wf, i * w, (i + 1) * w, zs + j * h, zs + (j + 1) * h, rng, half=1)
        if lod:
            continue
        for i in range(nx + 1):
            for off in ((0.03,) if i == 0 else (-0.03,) if i == nx else (-0.012, 0.012)):
                m.s.poly([wf.P(i * w + off, zs, -0.02), wf.P(i * w + off, zs, -0.15), wf.P(i * w + off, ze, -0.15), wf.P(i * w + off, ze, -0.02)],
                         "white", (wf.d[0] * (1 if off > 0 else -1), wf.d[1] * (1 if off > 0 else -1), 0))
        for j in range(nz + 1):
            z = min(max(zs + j * h, zs + 0.04), ze - 0.04)
            m._rail(wf, 0.05, wf.L - 0.05, z - 0.035, z - 0.035, 0.07, "white", -0.05, 0.07)
    # four posts to the roof, paired beams under it
    (a, b), (c, d), (zr, zt) = P.T_ROOF_U, P.T_ROOF_V, P.T_ROOF_Z
    if not lod:
        for x in (u0 + 0.28, u1 - 0.28):
            for y in (v0 + 0.28, v1 - 0.28):
                S.box(x - 0.13, x + 0.13, y - 0.13, y + 0.13, zs, zr, "white", skip="TB")
            for dx in (-0.24, 0.24):
                S.box(x + dx - 0.07, x + dx + 0.07, c + 0.18, P.T_WALL_V, zr - 0.42, zr, "white", skip="TN")
        for y in (v0 + 0.28, v1 - 0.28):
            S.box(a + 0.25, b - 0.25, y - 0.07, y + 0.07, zr - 0.30, zr, "white", skip="T")
    else:
        S.box(u0 + 0.3, u1 - 0.3, v0 + 0.3, v1 - 0.3, ze, zr, "white", skip="TB")
    # roof plate with its opening
    o = P.T_OPEN
    ring, hole = [(a, c), (b, c), (b, d), (a, d)], [(o[0], o[2]), (o[1], o[2]), (o[1], o[3]), (o[0], o[3])]
    with m.hmap((a, c), 0.0, 1.35, 1.35, "white"):
        m.flat_holes(ring, [hole], zr, "white", up=False)
    m.flat_holes(ring, [hole], zt, "roof")
    for p, q in zip(ring, ring[1:] + ring[:1]):
        m.pwall(p, q, zr, zt, 1.8, 0.4, "white")
    if not lod:
        for p, q in zip(hole, hole[1:] + hole[:1]):
            S.wall(WF(q, p), zr, zt, "white")
    # plain silver wall on the north side, carrying the roof
    w0, w1, zw = -27.25, d, P.T_WALL_Z0
    for p, q in (((a, w0), (b, w0)), ((b, w0), (b, w1)), ((b, w1), (a, w1)), ((a, w1), (a, w0))):
        m.pwall(p, q, zw, zr, 1.8, 1.2, "panel")
    m.flat([(a, w0), (b, w0), (b, w1), (a, w1)], zw, "panel", up=False)


def shell(m):
    """Plain floors, ceilings and side walls so the link does not look hollow. The interior model replaces this object."""
    S = m.s
    with S.on("SU_InteriorShell"):
        a, b, c, d = P.L_SOUTH_U[0] - 0.05, U_EAST - 0.6, P.L_SOUTH_V + 0.12, P.L_NORTH_V - 0.12
        ue = P.N_EAST_U + 0.05
        zc = P.L_ROOF_Z - 0.35
        m.flat([(ue, c), (b, c), (b, d), (ue, d)], P.Z_GROUND - 0.01, "in_floor")
        # the upper floor crosses the link as a bridge, 6 m behind the south glass
        s0, s1 = c + 6.2, d - 5.0
        m.flat([(ue, s0), (b, s0), (b, s1), (ue, s1)], P.Z_UPPER, "in_floor")
        m.flat([(ue, s0), (b, s0), (b, s1), (ue, s1)], P.Z_UPPER - 0.55, "in_ceiling", up=False)
        for v, n in ((s0, -1), (s1, 1)):
            S.poly([(ue, v, P.Z_UPPER - 0.55), (b, v, P.Z_UPPER - 0.55), (b, v, P.Z_UPPER), (ue, v, P.Z_UPPER)], "sign_white", (0, n, 0))
        u0, u1 = P.L_TEETH_U
        for x0, x1 in ((ue, u0), (u1, b)):
            m.flat([(x0, c), (x1, c), (x1, d), (x0, d)], zc, "in_ceiling", up=False)
        prev = c
        for t0, t1 in list(P.L_TEETH) + [(d, d)]:
            m.flat([(u0, prev), (u1, prev), (u1, t0), (u0, t0)], zc, "in_ceiling", up=False)
            prev = t1
        for t0, t1 in P.L_TEETH:
            for p, q in (((u0, t0), (u1, t0)), ((u1, t0), (u1, t1)), ((u1, t1), (u0, t1)), ((u0, t1), (u0, t0))):
                S.wall(WF(q, p), zc, P.L_ROOF_Z - 0.02, "in_ceiling")
        for x, n in ((a, 1), (b, -1)):
            S.poly([(x, c, 0.3), (x, d, 0.3), (x, d, zc), (x, c, zc)], "in_wall", (n, 0, 0))
        for y in frange(c + 4.5, d - 4.5, 7.0):
            for x in (a + 0.8, b - 1.2):
                S.cyl((x, y, 0.3), (x, y, zc), 0.28, "in_ceiling", n=10)
