"""North side of the west wing: the long white panel wall with its slits, the perforated parapet, the ballroom's shed roof
and the recessed north-west corner."""
import numpy as np

import params as P
from kit import lerp
from lib.geo import WF
from zone_west import recess, strip_window

TOP = P.N_PARAPET_BASE
LOW = 9.4 - 18 * 0.6            # panel rows of 0.6 m, counted down from the parapet
UNDER = 9.4 - 12 * 0.6          # underside of the overhanging part, lidar 2.30


def build(m):
    long_wall(m)
    short_wall(m)
    parapet(m)
    corner(m)
    roofs(m)
    ballroom(m)


def long_wall(m):
    S = m.s
    v, (uw, ue), us = P.N_WALL_V, P.N_WALL_U, P.N_OVERHANG_U
    for a, b, zb in ((ue, us, LOW), (us, uw, UNDER)):
        holes, wf = [], WF((a, v), (b, v))
        for u in P.N_SLITS_U:
            if b < u < a:
                holes.append((a - u - 0.13, a - u + 0.13, 3.4, TOP))
        if b < P.N_WINDOW[0] < a:
            holes.append((a - P.N_WINDOW[1], a - P.N_WINDOW[0], P.N_WINDOW[2], P.N_WINDOW[3]))
        m.rbwall((a, v), (b, v), zb, TOP, 0.6, 2.4, holes=[] if m.lod else holes)
        for h in holes:
            if h[1] - h[0] < 1.0:
                if not m.lod:
                    recess(m, wf, *h, 0.35, "dark", "metal_dark")
            elif m.lod:
                S.poly([wf.P(h[0], h[2], 0.04), wf.P(h[1], h[2], 0.04), wf.P(h[1], h[3], 0.04), wf.P(h[0], h[3], 0.04)], "glass_solid", wf.n3())
            else:
                strip_window(m, wf, *h, 2, depth=0.22, glass="glass_green")
    # the west half hangs clear of the ground, with a wall set back under it
    m.flat([(uw, P.N_RECESS_V), (us, P.N_RECESS_V), (us, v), (uw, v)], UNDER, "white", up=False)
    m.pwall((us, P.N_RECESS_V), (uw, P.N_RECESS_V), P.SKIRT, UNDER, 3.0, 2.0, "cement")
    m.rbwall((us, v), (us, P.N_RECESS_V), LOW, UNDER, 0.6, 2.4)
    m.rbwall((uw, v), (uw, P.WE_BOX_V[1]), UNDER, TOP, 0.6, 2.4)
    m.rbwall((uw, P.N_RECESS_V), (uw, P.WE_BOX_V[1]), P.SKIRT, UNDER, 0.6, 2.4, "cement")


def short_wall(m):
    """The stretch next to the link stands back by 1.2 m and is plain up to 12.7."""
    v, (uw, ue), top = P.N_WALL2_V, P.N_WALL2_U, P.N_PARAPET2_TOP
    low = top - 23 * 0.6
    m.rbwall((ue, v), (uw, v), low, top, 0.6, 2.4)
    m.rbwall((ue, P.L_V[1] - 0.3), (ue, v), low, top, 0.6, 2.4, seed=2)
    m.rbwall((uw, v), (uw, P.N_WALL_V), low, P.N_PARAPET_TOP, 0.6, 2.4, seed=1)
    t, zr = 0.30, P.SERVICE_ROOF_Z
    m.pwall((uw, v - t), (ue - t, v - t), zr, top, 3.0, 1.2, "white")
    m.pwall((ue - t, v - t), (ue - t, P.B_BOX[3]), zr, top, 3.0, 1.2, "white")
    m.flat([(uw, v - t), (ue - t, v - t), (ue - t, P.B_BOX[3]), (ue, P.B_BOX[3]), (ue, v), (uw, v)], top, "white")


def parapet(m):
    S, lod = m.s, m.lod
    rng = np.random.default_rng([P.SEED, 31])
    v, (uw, ue) = P.N_WALL_V - 0.09, P.N_WALL_U
    z0, z1 = P.N_PARAPET_BASE, P.N_PARAPET_TOP
    for p0, p1, n in (((ue, v), (uw, v), 42), ((uw, v), (uw, 27.3), 1)):
        wf = WF(p0, p1)
        n, rows = (n, 3) if not lod else (1, 1)
        w, h = wf.L / n, (z1 - z0) / rows
        for i in range(n):
            for k in range(rows):
                m.screen_quad(wf, i * w, (i + 1) * w, z0 + k * h, z0 + (k + 1) * h, rng)
        if lod:
            continue
        for i in range(0, n + 1, 2):                                   # posts behind the screen
            m._post(wf, min(max(i * w, 0.06), wf.L - 0.06), z0 - 0.3, z1, 0.10, "white", -0.05, 0.16)
        for z in (z0 + 0.03, z0 + 1.2, z0 + 2.4, z1 - 0.03):
            m._rail(wf, 0, wf.L, z - 0.03, z - 0.03, 0.06, "white", -0.04, 0.05)
    m.flat([(uw, v - 0.35), (ue, v - 0.35), (ue, v + 0.09), (uw, v + 0.09)], z0, "white")
    S.wall(WF((uw, v - 0.35), (ue, v - 0.35)), P.SERVICE_ROOF_Z, z0, "white")


def corner(m):
    """Recess between the hanging slab and the long wall: canopy, plain wall, one door."""
    S = m.s
    b1, zb = P.WE_BOX_V[1], P.WE_FRAME_Z[0]
    wf = WF((P.N_WALL_U[0], b1), (P.WE_BOX_U, b1))
    u0, u1, z0, z1 = P.N_DOOR
    s0, s1 = P.N_WALL_U[0] - u1, P.N_WALL_U[0] - u0
    if m.lod:
        S.wall(wf, P.SKIRT, zb, "cement")
    else:
        with m.pmap(wf, 2.4, 2.4, 0, 0, "cement"):
            m._row(wf, 0, wf.L, P.SKIRT, zb, "cement", [(s0, s1, z0, z1)], None)
        m.door_unit(wf, s0, s1, z0, z1, "SU_Door_NorthWest", "swing", 2, obj="SU_Door_Other")
    a, b, c, d, z0, z1 = P.N_CANOPY
    c = b1 + 0.02
    S.box(a, b, c, d, z0, z1, "white", skip="S", top="roof")


def roofs(m):
    S, zr = m.s, P.SERVICE_ROOF_Z
    uw, ue = P.N_WALL_U
    v = P.N_WALL_V - 0.40
    m.flat([(uw, P.B_V[1] - 0.4), (ue, P.B_V[1] - 0.4), (ue, v), (uw, v)], zr, "roof")
    m.flat([(-24.6, 24.0), (P.N_EAST_U, 24.0), (P.N_EAST_U, P.N_WALL2_V), (-24.6, P.N_WALL2_V)], zr, "roof")
    m.flat([(-20.9, 17.6), (P.N_EAST_U, 17.6), (P.N_EAST_U, 24.0), (-20.9, 24.0)], zr, "roof")
    (a, b), (c, d), v0, v1, z = P.N_UNITS
    for u0, u1 in ((a, b), (c, d)):
        S.box(u0, u1, v0, v1, zr, z, "metal", skip="B")
    # flat roof east of the shed, its walls and the lift head
    zf = P.B_FLAT_Z
    m.flat(P.B_FLAT, zf, "roof")
    ring = P.B_FLAT
    for i in range(1, len(ring) - 1):
        m.pwall(ring[i], ring[i + 1], 9.0, zf, 2.4, 1.0, "white")
    u0, u1, v0, v1, z = P.B_BOX
    S.box(u0, u1, v0, v1, 9.0, z, "white", skip="BW", top="roof")


def solar(m, z):
    """Rows of solar panels on the ballroom roof."""
    r0, pitch, depth, lo, hi = P.B_SOLAR_ROW
    S = m.s
    for u0, u1, k0, k1 in P.B_SOLAR:
        if m.lod:
            a, b = r0 + k0 * pitch, r0 + (k1 - 1) * pitch + depth
            S.poly([(u0, a, z(a) + hi), (u1, a, z(a) + hi), (u1, b, z(b) + hi), (u0, b, z(b) + hi)], "solar", (0, 0, 1))
            continue
        n = max(1, int(round((u1 - u0) / 1.98)))
        for k in range(k0, k1):
            a = r0 + k * pitch
            b = a + depth
            for i in range(n):
                p, q = lerp(u0, u1, i / n) + 0.02, lerp(u0, u1, (i + 1) / n) - 0.02
                if any(g0 < (p + q) / 2 < g1 and h0 <= k < h1 for g0, g1, h0, h1 in P.B_SOLAR_GAPS):
                    continue
                S.poly([(p, a, z(a) + lo), (q, a, z(a) + lo), (q, b, z(b) + hi), (p, b, z(b) + hi)], "solar", (0, 0, 1))
                S.poly([(q, b, z(b) + 0.02), (p, b, z(b) + 0.02), (p, b, z(b) + hi), (q, b, z(b) + hi)], "metal_dark", (0, 1, 0))


def ballroom(m):
    S, lod = m.s, m.lod
    (u0, u1), (v0, v1), (za, zb) = P.B_U, P.B_V, P.B_Z

    def z(v):
        return za + (zb - za) * (v - v0) / (v1 - v0)
    a, b, c, d, zw = P.B_WELL
    a2, b2, c2, d2, zs = P.B_SHAFT
    for p, q, r, s in ((u0, a, v0, v1), (a, b, v0, c), (a, b, d, v1), (b, a2, v0, v1), (a2, b2, v0, c2), (a2, b2, d2, v1), (b2, u1, v0, v1)):
        S.poly([(p, r, z(r)), (q, r, z(r)), (q, s, z(s)), (p, s, z(s))], "roof", (0, 0, 1))
    # mechanical well with an open shaft along its south side, and a second shaft
    vt, zt = P.B_TRENCH_V, P.B_TRENCH_Z
    m.flat([(a, vt), (b, vt), (b, d), (a, d)], zw, "roof")
    S.poly([(a, vt, zt), (b, vt, zt), (b, vt, zw), (a, vt, zw)], "white", (0, -1, 0))
    for p, q, r, s, zf, mat in ((a, b, c, vt, zt, "dark"), (a, b, vt, d, zw, None), (a2, b2, c2, d2, zs, "dark")):
        if mat:
            m.flat([(p, r), (q, r), (q, s), (p, s)], zf, mat)
        if s != vt:
            S.poly([(p, s, zf), (q, s, zf), (q, s, z(s)), (p, s, z(s))], "white", (0, -1, 0))
        if r != vt:
            S.poly([(p, r, zf), (q, r, zf), (q, r, z(r)), (p, r, z(r))], "white", (0, 1, 0))
        S.poly([(p, r, zf), (p, s, zf), (p, s, z(s)), (p, r, z(r))], "white", (1, 0, 0))
        S.poly([(q, r, zf), (q, s, zf), (q, s, z(s)), (q, r, z(r))], "white", (-1, 0, 0))
    solar(m, z)
    # white gables at both ends
    for u, base, sg in ((u0, P.WE_FRAME_Z[1], -1.0), (u1, P.B_FLAT_Z, 1.0)):
        vm = v0 + (v1 - v0) * (base - za) / (zb - za)
        wf = WF((u, v1), (u, v0)) if sg < 0 else WF((u, v0), (u, v1))
        with m.pmap(wf, 3.0, 1.1, 0, base, "white"):
            S.poly([(u, vm, base), (u, v1, base), (u, v1, zb)], "white", (sg, 0, 0))
    # south clerestory over the low roof: dark glass, white posts, white fascia
    ue, g, zg = P.B_EAST_U, v0 + 0.5, 12.45
    m.curtain([(u0, g), (ue, g)], P.W_ROOF_Z, zg, step=1.5, transoms=(10.8,), glass="glass_solid", mat="metal_dark", vd=0.08)
    m.pwall((u0, v0), (u1, v0), zg, za, 4.5, 0.6, "white")
    m.pwall((u1, v0), (ue, v0), zg, P.B_FLAT_Z, 4.5, 0.73, "white")
    m.flat([(u0, v0), (ue, v0), (ue, g), (u0, g)], zg, "white", up=False)
    if not lod:
        wf = WF((u0, g), (ue, g))
        for i in range(int(wf.L / 4.5) + 1):
            m._post(wf, 0.2 + i * 4.5, P.W_ROOF_Z, zg, 0.26, "white", 0.30, 0.26)
    # tall north clerestory behind the parapet: green glass, white frames
    g = v1 - 0.25
    m.curtain([(u1, g), (u0, g)], P.SERVICE_ROOF_Z, 15.98, step=1.5, transoms=(11.4, 13.7), glass="glass_green", mat="white", vd=0.10)
    m.pwall((u1, v1), (u0, v1), 15.98, zb, 4.5, 0.4, "white")
    m.flat([(u0, g), (u1, g), (u1, v1), (u0, v1)], 15.98, "white", up=False)
    S.wall(WF((u0, v1), (u0, g)), 13.0, zb, "white")
    S.wall(WF((u1, g), (u1, v1)), 13.0, zb, "white")
