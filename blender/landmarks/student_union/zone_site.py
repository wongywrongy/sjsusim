"""Around the building: junction terrace and its steps, dining terrace, north entrance, east terrace with the entrance
steps, sunken court with seat steps, and the outside stair. Paving is only modelled where the ground is a structure;
elsewhere the game's own terrain is the floor."""
import math

import numpy as np

import params as P
from lib.geo import WF
from kit import lerp, offset_path, unit

U1 = P.C_U0 + 6 * P.C_GRID                 # east column line of the 1969 block


def jt_z(u, v=0.0):
    """South junction terrace: rises gently from the walkway to the doors."""
    return lerp(P.JT_Z[0], P.JT_Z[1], min(1.0, max(0.0, (u + 25.0) / 17.0)))


def build(m):
    rng = np.random.default_rng([P.SEED, 61])
    junction_south(m, rng)
    dining(m)
    junction_north(m, rng)
    east_terrace(m, rng)
    court(m, rng)
    planters(m, rng)
    outside_stair(m, rng)


def block(m, u0, u1, v0, v1, z0, z1, mat="concrete", skip="B"):
    m.s.box(u0, u1, v0, v1, z0, z1, mat, skip=skip)


def bed(m, ring, z, top, t=0.30, mat="concrete", soil="soil", low=0.9):
    """Planter: a wall round a counter-clockwise ring, soil inside a little below its top."""
    pts = ring + [ring[0], ring[1]]
    inner = offset_path(pts, -t)
    inner = [inner[len(ring)]] + inner[1:len(ring)]
    n = len(ring)
    for i in range(n):
        a, b, c, d = ring[i], ring[(i + 1) % n], inner[(i + 1) % n], inner[i]
        t2, _ = unit(a, b)
        m.s.poly([(*a, top - low), (*b, top - low), (*b, top), (*a, top)], mat, (t2[1], -t2[0], 0))
        m.s.poly([(*a, top), (*b, top), (*c, top), (*d, top)], mat, (0, 0, 1))
        m.s.poly([(*d, z), (*c, z), (*c, top), (*d, top)], mat, (-t2[1], t2[0], 0))
    m.flat(inner, z, soil)


# ------------------------------------------------------------------------------------------------- south junction
def junction_south(m, rng):
    r = P.W_R_GLASS
    u0, u1, vt, n, tread, foot = P.JT_STEPS
    a, b = P.W_CU + r * math.sin(P.arc_w_phi(-25.2, r)), P.W_TIP[0]
    curve = [(u, P.arc_w(u, r) + 0.02) for u in np.linspace(a, b, 9 if not m.lod else 4)]
    ring = [(-21.45, P.JT_PLANTER[3]), (-21.45, P.JT_RAMP[4]), (u0, P.JT_RAMP[4]), (u0, vt), (u1, vt), (u1, -32.9), (6.8, -32.9), (6.8, -30.4),
            (1.0, -30.4), (1.0, P.L_SOUTH_V + 0.05), (P.W_TIP[0], P.L_SOUTH_V + 0.05)] + [(float(u), float(v)) for u, v in curve[::-1]]
    ring += [(float(curve[0][0]), P.JT_PLANTER[3])]
    m.paving(ring, jt_z, rng, cell=(3.1, 3.1), origin=(P.L_SOUTH_U[0], P.L_SOUTH_V), kinks=(-8.0,))
    top = jt_z(0)
    m.steps((u0, vt), (u1, vt), top, foot, n, tread, "pave_a")
    for x0, x1, zt in P.JT_CHEEKS:
        block(m, x0, x1, P.JT_CHEEK_V[0], P.JT_CHEEK_V[1], -1.2, zt)
    run = tread * (n - 1)
    for x in (u0 + 0.22, -3.85, -3.35, u1 - 0.22):
        m.handrail((x, vt, top), (x, vt - run, foot + (top - foot) / n))
    # ramp along the paseo: its two walls; the game's ground is the ramp
    x0, x1, vo, zo, vi, zi = P.JT_RAMP
    block(m, x0, x1, vo - 0.16, vo + 0.16, -1.3, zo)
    block(m, x0 + 1.6, x1, vi - 0.14, vi + 0.14, -1.0, zi)
    if not m.lod:
        m.railing([(x1 - 0.2, vi - 0.22), (x0 + 1.7, vi - 0.22)], [-0.38, 0.0], 0.92, gap=2.2, infill=0, r=0.04)
    for u, v0, v1, zt in P.JT_WALLS:
        block(m, u - 0.23, u + 0.23, v0, v1, -0.4, zt)
    x0, x1, v0, v1, zt = P.JT_PLANTER
    bed(m, [(x0, v0), (x1, v0), (x1, v1), (x0, v1)], zt - 0.07, zt, low=1.4)


# ------------------------------------------------------------------------------------------------- dining terrace
def west_ground(u):
    """Paving beside the curve: the west doors, the dining terrace, the junction."""
    pts = ((-100.0, -0.95), (-88.0, -0.92), (-78.0, -0.80), (-70.0, -0.52), (-40.0, -0.47))
    for (a, za), (b, zb) in zip(pts[:-1], pts[1:]):
        if u <= b:
            return lerp(za, zb, max(0.0, (u - a) / (b - a)))
    return pts[-1][1]


def dining(m):
    S, lod = m.s, m.lod
    x0, x1, v0, v1, zt = P.DT_BED
    bed(m, [(x0, v0), (x1, v0), (x1, v1), (x0, v1)], zt - 0.05, zt, low=1.6)
    # two-tier planter along the walkway: high wall behind, low wall in front, planting between
    a, b = P.DT_WALL_U
    n = 8 if not lod else 1
    dist, h = P.DT_FRONT
    back = [(lerp(a, b, i / n), P.DT_WALL_V + (P.arc_w(lerp(a, b, i / n), P.W_R_GLASS) - P.arc_w(a, P.W_R_GLASS)) * 0.35) for i in range(n + 1)]
    m.wall_path(back, 0.30, -1.8, P.DT_WALL_TOP, "concrete")
    front = [(u, v + dist) for u, v in back]
    zf = [west_ground(u) + h for u, _ in front]
    m.wall_path(front, 0.26, [z - 1.0 for z in zf], zf, "concrete")
    S_back, S_front = offset_path(back, -0.14), offset_path(front, 0.12)
    for i in range(n):
        S.poly([(*S_back[i], zf[i] - 0.05), (*S_back[i + 1], zf[i + 1] - 0.05), (*S_front[i + 1], zf[i + 1] - 0.05), (*S_front[i], zf[i] - 0.05)], "soil", (0, 0, 1))
    for i, sg in ((0, -1), (-1, 1)):                                    # closed ends
        x = back[i][0]
        S.box(min(x, x - sg * 0.26), max(x, x - sg * 0.26), back[i][1] - 0.02, front[i][1] + 0.13, -1.8, zf[i] - 0.01, "concrete", skip="B")
    # seat walls across the terrace and its edge above the paseo
    w0, w1 = P.DT_SEATS_V
    for u in P.DT_SEATS:
        block(m, u - 0.22, u + 0.22, w0 + (1.2 if u < -75 else 0), w1, -1.2, P.DT_SEATS_TOP)
    v, a, b = P.DT_EDGE
    pairs = list(zip(P.DT_SEATS[1::2], P.DT_SEATS[2::2]))              # planted bays between two seat walls
    for x0, x1 in pairs:
        block(m, x0, x1, v - 0.16, v + 0.16, -1.4, P.DT_SEATS_TOP - 0.01)
        m.flat([(x0 + 0.2, v + 0.1), (x1 - 0.2, v + 0.1), (x1 - 0.2, -31.8), (x0 + 0.2, -31.8)], -0.20, "soil")
        block(m, x0 + 0.2, x1 - 0.2, -31.95, -31.8, -0.6, -0.14)
    for (_, x0), (x1, _) in zip(pairs[:-1], pairs[1:]):                 # wide steps down to the paseo
        m.steps((x0 + 0.22, v + 0.35), (x1 - 0.22, v + 0.35), -0.24, -0.79 + 0.02 * (x0 + 60) / 4, 4, 0.38, "pave_a", ends=False)
    for u, v in P.UMBRELLAS:
        z = -0.36 + 0.016 * (v + 27)
        if not lod:
            parasol(m, u, v, z)
            continue
        q = [(u + 1.36 * math.cos(math.pi * (2 * i + 1) / 6), v + 1.36 * math.sin(math.pi * (2 * i + 1) / 6)) for i in range(6)]      # only the canopy
        for i in range(6):
            a, b = q[i], q[(i + 1) % 6]
            for sg in (1, -1):
                S.poly([(*a, z + 2.0), (*b, z + 2.0), (u, v, z + 2.6)], "fabric", (sg * (a[0] + b[0] - 2 * u), sg * (a[1] + b[1] - 2 * v), sg * 1.5))


def parasol(m, u, v, z):
    """Blue umbrella over a round steel table."""
    S, k, r = m.s, 8, 1.36
    m.beam((u, v, z - 0.1), (u, v, z + 2.62), 0.045, 0.045, "metal")
    S.box(u - 0.07, u + 0.07, v - 0.07, v + 0.07, z - 0.25, z + 0.71, "metal_dark", skip="B")       # table leg round the pole
    rim = [(u + r * math.cos(math.pi * (2 * i + 1) / k), v + r * math.sin(math.pi * (2 * i + 1) / k)) for i in range(k)]
    tab = [(u + 0.46 * math.cos(math.pi * (2 * i + 1) / k), v + 0.46 * math.sin(math.pi * (2 * i + 1) / k)) for i in range(k)]
    for i in range(k):
        j = (i + 1) % k
        mid = ((rim[i][0] + rim[j][0]) / 2 - u, (rim[i][1] + rim[j][1]) / 2 - v)
        S.poly([(*rim[i], z + 2.12), (*rim[j], z + 2.12), (u, v, z + 2.62)], "fabric", (*mid, 1.5))
        S.poly([(*rim[i], z + 2.12), (*rim[j], z + 2.12), (u, v, z + 2.60)], "fabric", (-mid[0], -mid[1], -1.5))
        S.poly([(*rim[i], z + 1.96), (*rim[j], z + 1.96), (*rim[j], z + 2.12), (*rim[i], z + 2.12)], "fabric", (*mid, 0))
        S.poly([(*tab[i], z + 0.71), (*tab[j], z + 0.71), (*tab[j], z + 0.74), (*tab[i], z + 0.74)], "metal_dark", (*mid, 0))
    m.flat(tab, z + 0.74, "metal")
    m.flat(tab, z + 0.71, "metal_dark", up=False)
    for a in (0.6, 0.6 + math.pi / 2, 0.6 + math.pi, 0.6 - math.pi / 2):    # four fixed seats
        c = (u + 0.86 * math.cos(a), v + 0.86 * math.sin(a))
        q = [(c[0] + 0.19 * math.cos(math.pi * i / 3), c[1] + 0.19 * math.sin(math.pi * i / 3)) for i in range(6)]
        m.flat(q, z + 0.45, "metal")
        m.beam((*c, z - 0.1), (*c, z + 0.45), 0.05, 0.05, "metal_dark")
        m.beam((u, v, z + 0.16), (*c, z + 0.16), 0.045, 0.045, "metal_dark")


# ------------------------------------------------------------------------------------------------- north junction
def junction_north(m, rng):
    v0 = P.L_NORTH_V - 0.05
    ring = [(P.N_EAST_U + 1.2, v0), (1.55, v0), (1.55, 25.9), (-6.4, 25.9), (-8.9, 23.9), (-8.0, 21.3), (-7.9, 20.0), (-11.0, 20.2), (-11.6, 20.2)]
    m.paving(ring, 0.30, rng, cell=(3.0, 3.0), origin=(P.C_HIGH[0], v0), edge=0.5)
    u0, u1, a, b, zt = P.NJ_WALL
    block(m, u0, u1, a, b, -0.8, zt)
    # screen wall of the yard, with a gate on its north side
    pts = [p for p in P.YARD]
    m.wall_path(pts[:2], 0.20, -1.2, P.YARD_TOP, "concrete")
    m.wall_path(pts[2:], 0.20, -1.2, P.YARD_TOP, "concrete")
    g = WF(pts[2], pts[1])
    m.louvers(g, 0, g.L, -0.52, P.YARD_TOP - 0.1, 15, mat="metal", depth=0.05, back="metal_dark", backing=0.07)
    m.louvers(WF((pts[1][0], pts[1][1] - 0.15), (pts[2][0], pts[2][1] - 0.15)), 0, g.L, -0.52, P.YARD_TOP - 0.1, 15, mat="metal", depth=0.05, back="metal_dark", backing=0.07)


# ------------------------------------------------------------------------------------------------- east terrace
def east_terrace(m, rng):
    S, lod = m.s, m.lod
    r = P.E_R_GLASS
    (a0, b0), (a1, b1) = P.ET_STEPS
    u0, u1 = P.ET_U
    ud = P.E_DOOR[0]
    us = np.linspace(ud, u0, 13 if not lod else 4)
    ring = [(u0, P.ET_V), (u1, P.ET_V), (u1, -8.35), (a1, -8.35), (a1, b1), (a0, b0), (P.E_WALL_U, b0), (P.E_WALL_U, P.E_WALL_V[1]), (P.E_SLOT_U, P.E_WALL_V[1]),
            (P.E_SLOT_U, P.E_FRAME_WALL_V + 0.12), (ud, P.E_FRAME_WALL_V + 0.12)] + [(float(u), P.arc_e(float(u), r) - 0.02) for u in us]
    m.paving(ring, P.ET_Z, rng, cell=(2.9, 2.9), origin=(ud, P.E_FRAME_WALL_V), edge=0.0)
    # entrance steps along the 9th Street side
    n, tread = P.ET_RISERS, P.ET_TREAD
    m.steps_path([(P.E_WALL_U, b0), (a0, b0), (a1, b1)], P.ET_Z, P.ET_FOOT, n, tread, "pave_a", skirt=0.4)
    wf = WF((a0, b0), (a1, b1))
    S.poly([(u1, -8.35, -1.2), (a1, -8.35, -1.2), (a1, -8.35, P.ET_Z), (u1, -8.35, P.ET_Z)], "pave_b", (0, 1, 0))
    S.poly([(a1, b1, -1.2), (a1, -8.35, -1.2), (a1, -8.35, P.ET_Z), (a1, b1, P.ET_Z)], "pave_b", (1, 0, 0))
    run = tread * (n - 1)
    zf = P.ET_FOOT + (P.ET_Z - P.ET_FOOT) / n
    for s in (wf.L * 0.49, wf.L - 0.4):
        m.handrail(wf.P(s, P.ET_Z, 0), wf.P(s, zf, run))
    m.handrail((P.E_WALL_U + 0.22, b0, P.ET_Z), (P.E_WALL_U + 0.22, b0 - run, zf))
    # edge over the court: concrete coping, silver band, soffit back to the theater glass
    z0, z1 = P.ET_FASCIA
    e = P.ET_V
    for a, b, za, zb, out, mat in ((u1, u0, z1, P.ET_Z, 0.0, "concrete"),):
        S.poly([(a, e + out, za), (b, e + out, za), (b, e + out, zb), (a, e + out, zb)], mat, (0, 1, 0))
    m.pwall((u1 - 0.7, e - 0.03), (u0, e - 0.03), z0, z1, 3.35, z1 - z0, "panel")
    m.flat([(u0, e - 0.03), (u1, e - 0.03), (u1, e), (u0, e)], z1, "concrete", up=False)
    with m.hmap((u0, e), 0.0, 1.675, 0.85, mat="white"):
        m.flat([(u0, e - 0.03), (u1 - 0.7, e - 0.03), (u1 - 0.7, P.TH_V - 0.05), (u0, P.TH_V - 0.05)], z0, "white", up=False)
    if not lod:
        m.railing([(u1 - 0.75, e - 0.10), (u0 + 0.5, e - 0.10)], P.ET_Z, h=1.10, gap=1.55)
        for u in P.ET_BENCHES:
            v = P.arc_e(u, r) + 1.0
            m.bench((u, v), (1.0, (u - P.E_CU) / (P.E_CV - v)), 3.4, P.ET_Z)
    # concrete beside the theater glass, up to the terrace
    m.pwall((P.CT_WALL[0][0] + 0.05, P.TH_V), (P.TH_MULL[0] - 0.03, P.TH_V), P.SKIRT_COURT, z0, 1.2, 1.2, "cement")
    # low wall of the ramp that leaves the terrace to the north
    m.wall_path(P.ET_CURB[::-1], 0.40, -1.0, 0.36, "concrete")


# ------------------------------------------------------------------------------------------------- sunken court
def court(m, rng):
    S, lod = m.s, m.lod
    zc = P.Z_LOWER
    east = [p for p in P.CT_WALL]
    ring = [(63.8, P.TH_V - 0.05), (east[0][0], P.TH_V - 0.05), east[0], east[1], east[2], (east[3][0], 5.85), (80.7, 5.85), (80.7, P.CT_STAIR_V[0]), (76.2, P.CT_STAIR_V[0]),
            (76.2, P.NP_V), (63.8, P.NP_V)]
    m.paving(ring, zc, rng, cell=(3.35, 3.35), origin=(76.9, P.TH_V), edge=0.0)
    # east wall, planted strip and curb at its foot, curved rail on top
    t = 0.30
    top = P.PLAZA_Z + 0.22
    m.wall_path(east, t, P.SKIRT_COURT, top, "concrete", side="r")
    foot = [(u - 1.12, v) for u, v in east[:4]]
    foot = [(foot[0][0], P.TH_V + 0.02)] + foot[1:]
    m.wall_path(foot, 0.16, zc - 0.5, zc + 0.38, "concrete")
    for i in range(3):
        S.poly([(*foot[i], zc + 0.33), (*foot[i + 1], zc + 0.33), (*east[i + 1], zc + 0.33), (*east[i], zc + 0.33)], "soil", (0, 0, 1))
    if not lod:
        inner = offset_path(east, 0.15)
        fine = [inner[0]]
        for a, b in zip(inner[:-1], inner[1:]):
            n = max(1, int(round(math.dist(a, b) / 1.5)))
            fine += [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(1, n + 1)]
        m.railing(fine, top, h=1.05, gap=1.5, infill=2, r=0.055)
        for v in (-4.6, 0.4):
            m.bench((east[1][0] - 1.55, v), (0.0, 1.0), 2.6, zc)
    # seat steps
    u0, u1, n, tread = P.CT_SEATS
    vt = P.CT_NORTH
    m.steps((u0, vt), (u1, vt), P.PLAZA_Z, zc, n, tread, "concrete", ends=False)
    m.paving([(P.CT_STAIR[0] - 0.1, P.CT_STAIR_V[3]), (P.CT_BLOCKS_U[0], P.CT_STAIR_V[3]), (P.CT_BLOCKS_U[0], 18.1), (P.CT_BLOCKS_U[1], 18.1), (P.CT_BLOCKS_U[1], vt),
              (east[-1][0] + 0.4, vt), (east[-1][0] + 0.2, 15.6), (89.8, 18.7), (P.CT_STAIR[0] - 0.1, 18.7)], P.PLAZA_Z + 0.02, rng, cell=(3.0, 3.0), origin=(u0, vt), edge=0.35)
    # stair with a landing
    a, b = P.CT_STAIR
    f, l0, l1, t1 = P.CT_STAIR_V
    zl = P.CT_LANDING_Z
    lo = 15
    m.steps((a, l0), (b, l0), zl, zc, lo, (l0 - f) / (lo - 1), "pave_a", ends=False)
    m.flat([(a, l0), (b, l0), (b, l1), (a, l1)], zl, "pave_b")
    up = 9
    m.steps((a, t1), (b, t1), P.PLAZA_Z + 0.02, zl, up, (t1 - l1) / (up - 1), "pave_a", ends=False)
    for x in (a + 0.12, (a + b) / 2, b - 0.12):
        m.handrail((x, l0, zl), (x, f, zc + (zl - zc) / lo), posts=4)
        m.handrail((x, t1, P.PLAZA_Z), (x, l1, zl + (P.PLAZA_Z - zl) / up), posts=3)
    # stepped planters between the stair and the seats
    x0, x1 = P.CT_BLOCKS_U
    for v0, v1, zt in P.CT_BLOCKS:
        ring = [(x0, v0), (x1, v0), (x1, v1), (x0, v1)]
        if lod:
            block(m, x0, x1, v0, v1, zc - 0.6, zt)
        else:
            bed(m, ring, zt - 0.10, zt, t=0.22, low=zt - zc + 0.6)
    # wall between the stair and the planted ground to its west, guard rail on it
    m.wall_path([(a - 0.13, t1 + 0.6), (a - 0.13, P.NP_V)], 0.26, P.SKIRT_COURT, P.NP_TOP + 0.05, "concrete")
    if not lod:
        m.railing([(a - 0.13, t1 + 0.5), (a - 0.13, P.OS_FLIGHT[3] + 0.6)], P.NP_TOP + 0.05, h=1.05, gap=1.6, infill=3)


def planters(m, rng):
    """Planted ground around the court, the long curved wall towards 9th Street and the theater sign."""
    S, lod = m.s, m.lod
    out = [p for p in P.PW_OUT]
    tops = list(P.PW_TOP)
    if lod:
        out, tops = out[::4] + [out[-1]], tops[::4] + [tops[-1]]
    m.wall_path(out[::-1], P.PW_T, -1.2, tops[::-1], "concrete", side="r")
    if not lod:                                                          # joints every 3 m, seen on the outside
        d = 0.0
        for i in range(len(out) - 1):
            wf = WF(out[i], out[i + 1])
            for s in np.arange((3.0 - d % 3.0) % 3.0, wf.L, 3.0):
                zt = lerp(tops[i], tops[i + 1], s / wf.L) - 0.01
                w2 = WF(out[i + 1], out[i])
                q = wf.L - s
                S.poly([w2.P(q - 0.012, -1.0, 0.006), w2.P(q + 0.012, -1.0, 0.006), w2.P(q + 0.012, zt, 0.006), w2.P(q - 0.012, zt, 0.006)], "joint", w2.n3())
            d += wf.L
    a, b, v0, v1, zt = P.PW_WIDE
    block(m, a, b + 1.1, v0, v0 + 0.9, -1.2, zt - 0.005)
    block(m, a + 0.9, b + 1.1, v0 + 0.9, v1, -1.2, zt - 0.005)
    block(m, 93.05, a + 0.95, -8.4, -6.9, -1.2, P.ET_Z - 0.01)            # fills the corner beside the terrace
    # ground between the court wall and this wall
    inner = offset_path(P.PW_OUT, -(P.PW_T - 0.05))
    east = [(u + 0.28, v) for u, v in P.CT_WALL]
    vs = [-8.4, -5.0, -2.0, 2.0, 6.0, 9.0, 12.0, 14.2, 16.6, 19.4]

    def at(path, v):
        for (ua, va), (ub, vb) in zip(path[:-1], path[1:]):
            if va <= v <= vb:
                return lerp(ua, ub, (v - va) / (vb - va))
        return path[0][0] if v < path[0][1] else path[-1][0]
    left = [(at(east, v) if v < 14.3 else lerp(91.2, 91.35, (v - 14.2) / 5.2), v) for v in vs]
    right = [(at(inner, v), v) for v in vs]
    m.ribbon(left, right, P.PLAZA_Z + 0.03, P.PLAZA_Z + 0.03, "soil", (0, 0, 1))
    S.poly([(*left[-1], -1.0), (*right[-1], -1.0), (*right[-1], P.PLAZA_Z + 0.03), (*left[-1], P.PLAZA_Z + 0.03)], "concrete", (0, 1, 0))
    m.wall_path([(left[7][0], 14.2), (left[-1][0], 19.4)], 0.2, -1.0, P.PLAZA_Z + 0.14, "concrete")
    # sign
    p, q, z0, z1 = P.SIGN
    wf = WF(p, q)
    m.obox(p, q, 0.16, -0.5, z0, "sign_white", off=-0.02)
    m.obox(p, q, 0.14, z0, z1, "sign_blue")
    if not lod:
        from zone_west import text_width, write
        text = "STUDENT UNION THEATER"
        h = 0.27
        write(m, wf, (wf.L - text_width(text, h)) / 2, (z0 + z1 - h) / 2, h, text, 0.052, "sign_white", out=0.085)
    # planted ground between the court and the plaza, west of the stair
    a = P.CT_STAIR[0] - 0.26
    x0 = U1 - 0.5
    zs = P.NP_TOP - 0.16
    f0, f1, _, vf, _ = P.OS_FLIGHT
    m.wall_path([(x0, P.NP_V + 0.15), (a, P.NP_V + 0.15)], 0.30, P.SKIRT_COURT, P.NP_TOP, "concrete")
    m.flat([(x0, P.NP_V + 0.2), (a, P.NP_V + 0.2), (a, vf), (x0, vf)], zs, "soil")
    m.flat([(x0, vf), (f0 - 0.45, vf), (f0 - 0.45, 17.6), (x0, 17.6)], zs, "soil")
    m.paving([(f0 - 0.45, vf - 0.4), (a, vf - 0.4), (a, 18.7), (f0 - 0.45, 18.7)], P.PLAZA_Z + 0.02, rng, cell=(3.0, 3.0), origin=(a, vf), edge=0.35)
    m.wall_path([(f0 - 0.45, 17.6), (f0 - 0.45, vf - 0.4)], 0.22, -2.2, P.NP_TOP + 0.10, "concrete")
    m.wall_path([(x0, 17.6), (f0 - 0.34, 17.6)], 0.22, -2.2, P.NP_TOP, "concrete")


# ------------------------------------------------------------------------------------------------- outside stair
def outside_stair(m, rng):
    S, lod = m.s, m.lod
    u0, u1, v0, v1, z = P.OS_PLATFORM
    S.box(u0, u1, v0, v1, z - 0.38, z, "board", skip="T")
    m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z, "concrete")
    a, b, v = P.OS_WALL
    S.box(a, b, v - 0.15, v + 0.15, P.SKIRT_COURT, z - 0.38, "board", skip="TB")
    for x in (71.3, 76.6):
        S.box(x - 0.2, x + 0.2, 5.2, 5.6, P.SKIRT_COURT, z - 0.38, "board", skip="TB")
    # flight to the plaza between two stringers
    a, b, f0, f1, n = P.OS_FLIGHT
    foot = P.PLAZA_Z
    tread = (f1 - f0) / (n - 1)
    m.steps((b, f0), (a, f0), z, foot, n, tread, "concrete", ends=False)
    for x0, x1 in ((a - 0.22, a), (b, b + 0.22)):
        for x, sg in ((x0, -1), (x1, 1)):
            S.poly([(x, f0, z - 0.42), (x, f1 + 0.1, foot - 0.45), (x, f1 + 0.1, foot + 0.18), (x, f0, z + 0.14)], "concrete", (sg, 0, 0))
        S.poly([(x0, f0, z + 0.14), (x1, f0, z + 0.14), (x1, f1 + 0.1, foot + 0.18), (x0, f1 + 0.1, foot + 0.18)], "concrete", (0, 0.5, 1))
        S.poly([(x0, f1 + 0.1, foot - 0.45), (x1, f1 + 0.1, foot - 0.45), (x1, f1 + 0.1, foot + 0.18), (x0, f1 + 0.1, foot + 0.18)], "concrete", (0, 1, 0))
    S.poly([(a, f0, z - 0.40), (b, f0, z - 0.40), (b, f1, foot - 0.40), (a, f1, foot - 0.40)], "board", (0, -0.5, -1))
    # short flight up to the terrace of the building
    s0, s1, w0, w1, k = P.OS_SHORT
    zt = P.OS_TERRACE[4]
    ts = (s1 - s0) / (k - 1)
    m.steps((s0, w0), (s0, w1), zt, z, k, ts, "concrete", skirt=0.35)
    S.poly([(s0, w0, zt - 0.40), (s1, w0, z - 0.38), (s1, w1, z - 0.38), (s0, w1, zt - 0.40)], "board", (-0.5, 0, -1))
    if lod:
        return
    # steel rails: glass-like mesh on the platform, bars along the flights
    top = z + 0.02
    m.railing([(u0 + 0.1, w0 - 0.05), (u0 + 0.1, v0 + 0.08), (u1 - 0.08, v0 + 0.08), (u1 - 0.08, v1 - 0.1), (b + 0.11, v1 - 0.1)], top, h=1.07, gap=1.45)
    m.railing([(a - 0.11, v1 - 0.1), (u0 + 0.1, v1 - 0.1), (u0 + 0.1, w1 + 0.05)], top, h=1.07, gap=1.45)
    for x in (a - 0.11, b + 0.11):
        m.railing([(x, f0 - 0.05), (x, f1)], [z + 0.06, foot + 0.18], h=1.0, gap=1.4, infill=4)
    m.railing([((a + b) / 2, f0), ((a + b) / 2, f1 - 0.2)], [z, foot + 0.17], h=0.92, gap=1.9, infill=0)
    for v in (w0 + 0.06, w1 - 0.06):
        m.handrail((s0, v, zt), (s1, v, z + 0.05), posts=2, mid=True)
