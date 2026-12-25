"""Ground-floor outlines for collision, in building grid coordinates: what stops a body walking at ground level.

Covered walkways, terraces, steps and the overhangs stay open. The game's collision is flat (no heights), so an edge with a
drop behind it (terrace over the court, court walls) is a thin closed strip. Pure Python: no bpy.
"""
import math

import params as P

G = P.C_GRID
U0, V0 = P.C_U0, P.C_V0
U1, V1 = U0 + 6 * G, V0 + 6 * G


def arc(fn, u0, u1, step=4.0):
    n = max(1, int(round(abs(u1 - u0) / step)))
    return [(u0 + (u1 - u0) * i / n, fn(u0 + (u1 - u0) * i / n)) for i in range(n + 1)]


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def strip(pts, t):
    """Closed ring round an open polyline, t wide."""
    from kit import offset_path
    return offset_path(pts, t / 2) + offset_path(pts, -t / 2)[::-1]


def main_ring():
    """The whole building as one ring, counter-clockwise from the west doors along the south side."""
    r = P.W_R_GLASS
    gw = lambda u: P.arc_w(u, r)
    ge = lambda u: P.arc_e(u, P.E_R_GLASS)
    p = [(P.W_GLASS_U, gw(P.W_GLASS_U))] + arc(gw, P.W_GLASS_U + 0.01, P.W_TIP[0])                     # the long curve
    p += [(P.L_SOUTH_U[0], P.L_SOUTH_V), (1.06, P.L_SOUTH_V)]                                          # link, south doors
    p += [(1.06, V0 + 0.6), (4.77, V0 + 0.6), (4.77, V0 - 1.37), (6.75, V0 - 1.37)]                    # shop under the corner, corner pier
    p += [(7.35, V0 - 1.37), (7.35, -34.97), (14.40, -34.97), (14.40, -34.40), (16.90, -34.40), (16.90, -35.0), (24.30, -35.0), (24.30, V0 - 1.37)]
    wall, face = V0 + 0.40, V0 - 1.37
    for k in range(2, 6):                                                                             # bays 3 to 6 with their piers
        c = U0 + G * k
        a, b = c - 0.98, c + 0.98
        p += [(b, face), (b, wall)] if k == 2 else [(a, wall), (a, face), (b, face), (b, wall)]
        if k == 3:                                                                                     # covered court, open to its doors
            c0, c1, cv = P.C_COURT
            p += [(c0, wall), (c0, cv), (c1, cv), (c1, wall)]
    p += [(63.2, wall), (63.2, face), (65.1, face), (65.1, -30.9), (P.E_SF_U[0] + 0.5, -30.9), (P.E_SF_U[0] + 0.5, P.E_SF_GLASS[0])]
    p += [(P.E_SF_GLASS[1], P.E_SF_GLASS[0]), (P.E_SF_GLASS[1], P.E_WALL_V[0]), (P.E_WALL_U, P.E_WALL_V[0]), (P.E_WALL_U, P.E_WALL_V[1])]
    ud, vf = P.E_DOOR[0], P.E_FRAME_WALL_V + 0.14
    p += [(P.E_SLOT_U, P.E_WALL_V[1]), (P.E_SLOT_U, vf), (ud, vf)] + arc(ge, ud, P.E_PIER_U[1])       # east doors, terrace front
    f = P.arc_e(P.E_PIER_U[1], P.E_R_ROOF)
    p += [(P.E_PIER_U[1], f), (P.E_PIER_U[0], f), (P.E_BAY[1], P.E_BAY[2]), (P.E_BAY[0], P.E_BAY[2]), (P.E_BAY[0], P.E_BAY[2] - 1.4), (63.6, P.E_BAY[2] - 1.4)]
    for k in range(3, 6):                                                                             # 1969 east side
        c = V0 + G * k
        p += [(63.6, c - 0.98), (U1 + 1.37, c - 0.98), (U1 + 1.37, c + 0.98), (63.6, c + 0.98)]
    vg = P.V_NORTH_GROUND
    p += [(63.6, V1 - 1.2), (U1 + 1.37, V1 - 1.2), (U1 + 1.37, V1 + 1.37), (63.2, V1 + 1.37), (63.2, vg)]
    for k in range(5, 0, -1):                                                                         # north side, boxes 4 and 5 stand on the ground
        c = U0 + G * k
        if k == 4:
            p += [(53.5, vg), (53.5, 31.3), (45.6, 31.3), (45.6, vg)]
        if k == 3:
            p += [(43.8, vg), (43.8, 31.3), (35.9, 31.3), (35.9, vg)]
            continue                                                                                  # its pier is behind the box line
        p += [(c + 0.98, vg), (c + 0.98, V1 + 1.37), (c - 0.98, V1 + 1.37), (c - 0.98, vg)]
    p += [(6.7, vg), (6.7, V1 + 1.37), (4.8, V1 + 1.37), (4.8, 26.95), (1.80, 26.95), (1.80, P.L_NORTH_V)]
    e = P.N_EAST_U
    p += [(e, P.L_NORTH_V), (e, P.N_WALL2_V), (P.N_WALL_U[1], P.N_WALL2_V), (P.N_WALL_U[1], P.N_WALL_V), (P.N_OVERHANG_U, P.N_WALL_V)]
    p += [(P.N_OVERHANG_U, P.N_RECESS_V), (P.WE_BOX_U, P.N_RECESS_V), (P.WE_BOX_U, P.WE_BOX_V[0])]
    p += [(P.W_GLASS_U + P.WE_NOOK_DEPTH, P.WE_BOX_V[0]), (P.W_GLASS_U + P.WE_NOOK_DEPTH, P.W_CWALL_V), (P.W_GLASS_U, P.W_CWALL_V)]
    out = []
    for q in p:
        if not out or math.dist(q, out[-1]) > 0.03:
            out.append((float(q[0]), float(q[1])))
    return out


def rings():
    """Named rings, none of which overlap (the game counts edges even-odd over all of them)."""
    out = [("building", main_ring())]
    b, c = P.T_BASE_U, P.T_BASE_V
    out.append(("tower foot", rect(*b, *c)))
    # walls beside steps and terraces
    for i, (x0, x1, _) in enumerate(P.JT_CHEEKS):
        out.append(("steps wall %d" % (i + 1), rect(x0, x1, *P.JT_CHEEK_V)))
    run = P.JT_STEPS[4] * (P.JT_STEPS[3] - 1)
    out.append(("handrail south", rect(-3.90, -3.30, P.JT_STEPS[2] - run, P.JT_STEPS[2] + 0.05)))
    (a0, b0), (a1, b1) = P.ET_STEPS
    L, erun = math.dist((a0, b0), (a1, b1)), P.ET_TREAD * (P.ET_RISERS - 1)
    tx, ty = (a1 - a0) / L, (b1 - b0) / L
    for i, s in enumerate((L * 0.49, L - 0.4)):
        p, q = (a0 + tx * s, b0 + ty * s), (a0 + tx * s + ty * erun, b0 + ty * s - tx * erun)
        out.append(("handrail east %d" % (i + 1), strip([p, q], 0.10)))
    for i, (u, v0, v1, _) in enumerate(P.JT_WALLS):
        out.append(("seat wall %d" % (i + 1), rect(u - 0.23, u + 0.23, v0, v1)))
    x0, x1, v0, v1, _ = P.JT_PLANTER
    out.append(("junction planter", rect(x0, x1, v0, v1)))
    x0, x1, vo, _, vi, _ = P.JT_RAMP
    out.append(("ramp wall south", rect(x0, x1 - 0.02, vo - 0.16, vo + 0.16)))
    out.append(("ramp wall north", rect(x0 + 1.6, x1 - 0.02, vi - 0.14, vi + 0.14)))
    x0, x1, v0, v1, _ = P.DT_BED
    out.append(("dining bed", rect(x0, x1, v0, v1)))
    a, b = P.DT_WALL_U
    r = P.W_R_GLASS
    back = lambda u: P.DT_WALL_V + (P.arc_w(u, r) - P.arc_w(a, r)) * 0.35
    out.append(("walkway planter", [(a, back(a) - 0.15), (b, back(b) - 0.15), (b, back(b) + 0.9), ((a + b) / 2, back((a + b) / 2) + 0.9), (a, back(a) + 0.9)]))
    w0, w1 = P.DT_SEATS_V
    out.append(("terrace seat 0", rect(P.DT_SEATS[0] - 0.22, P.DT_SEATS[0] + 0.22, w0 + 1.2, w1)))
    for i, (p, q) in enumerate(zip(P.DT_SEATS[1::2], P.DT_SEATS[2::2])):                              # planted bays, open to the north
        out.append(("planted bay %d" % (i + 1), rect(p - 0.22, q + 0.22, P.DT_EDGE[0] - 0.16, -31.8)))
        out.append(("terrace seat %da" % (i + 1), rect(p - 0.22, p + 0.22, -31.8, w1)))
        out.append(("terrace seat %db" % (i + 1), rect(q - 0.22, q + 0.22, -31.8, w1)))
    for i, (u, v) in enumerate(P.UMBRELLAS):
        out.append(("table %d" % (i + 1), rect(u - 0.42, u + 0.42, v - 0.42, v + 0.42)))
    x0, x1, v0, v1, _ = P.NJ_WALL
    out.append(("north seat wall", [(x0, v0), (1.78, v0), (1.78, 26.97), (x1, 26.97), (x1, v1), (x0, v1)]))            # its south part runs along the building
    out.append(("yard", [(-12.70, 28.0), (-13.05, 28.0), (-13.05, 30.3), (-11.05, 30.3), (-7.95, 21.45), (-7.85, 20.0), (-11.0, 20.2), (-12.70, 20.2)]))
    # drops: terrace edge over the court with the glass below it, court walls, planted ground
    e = P.CT_WALL
    out.append(("terrace edge", rect(P.E_PIER_U[1] + 0.02, P.ET_U[1], P.TH_V - 0.15, P.ET_V + 0.02)))
    wall = [(u, v) for u, v in e if v > -7.5]
    wall = [(e[0][0], P.ET_V + 0.04)] + wall
    out.append(("court east", wall + [(P.PW_OUT[-1][0] - 0.8, 19.4), (P.PW_OUT[-1][0], P.PW_OUT[-1][1])] + [q for q in P.PW_OUT[::-1][1:] if q[1] > P.ET_V]
                + [(P.PW_OUT[0][0], P.ET_V + 0.04)]))
    out.append(("terrace planter", rect(P.PW_WIDE[0], P.PW_OUT[0][0], P.PW_WIDE[2], P.ET_V + 0.02)))
    out.append(("ramp curb", strip(P.ET_CURB, 0.40)))
    x0, x1 = P.CT_BLOCKS_U
    out.append(("stepped planters", rect(x0, x1, P.CT_BLOCKS[0][0], P.CT_BLOCKS[-1][1])))
    a = P.CT_STAIR[0]
    f0, f1, vp, vf, _ = P.OS_FLIGHT
    out.append(("planted ground", [(U1 + 1.40, P.NP_V), (a, P.NP_V), (a, P.CT_STAIR_V[3] + 0.6), (a - 0.26, P.CT_STAIR_V[3] + 0.6), (a - 0.26, vf - 0.4), (f0 - 0.34, vf - 0.4),
                                   (f0 - 0.34, 17.7), (66.2, 17.7), (66.2, V0 + 5 * G - 1.0), (63.62, V0 + 5 * G - 1.0),
                                   (63.62, V0 + 4 * G + 1.0), (U1 + 1.40, V0 + 4 * G + 1.0)]))
    out.append(("stair wall", rect(P.OS_WALL[0], P.OS_WALL[1], P.OS_WALL[2] - 0.15, P.OS_WALL[2] + 0.15)))
    for i, x in enumerate((71.3, 76.6)):
        out.append(("stair post %d" % (i + 1), rect(x - 0.2, x + 0.2, 5.2, 5.6)))
    return [{"name": n, "ring": [[round(u, 3), round(v, 3)] for u, v in r], "lo": height(n)[0], "hi": height(n)[1]} for n, r in out]


HEIGHTS = {                                    # bottom and top of the outlines, for a collision that knows heights
    "building": (P.Z_LOWER, 9.3), "handrail": (-0.5, 1.25), "tower foot": (-1.0, 18.0), "steps wall 1": (-1.2, P.JT_CHEEKS[0][2]), "steps wall 2": (-1.2, P.JT_CHEEKS[1][2]),
    "seat wall": (-0.4, 0.80), "junction planter": (-1.4, P.JT_PLANTER[4]), "ramp wall south": (-1.3, P.JT_RAMP[3]), "ramp wall north": (-1.0, P.JT_RAMP[5]),
    "dining bed": (-1.5, P.DT_BED[4]), "walkway planter": (-1.8, P.DT_WALL_TOP), "terrace seat": (-1.2, P.DT_SEATS_TOP), "planted bay": (-1.4, P.DT_SEATS_TOP),
    "table": (-0.5, 2.6), "north seat wall": (-0.8, P.NJ_WALL[4]), "yard": (-1.2, P.YARD_TOP), "terrace edge": (P.ET_FASCIA[0], P.ET_Z + 1.1),
    "court east": (P.Z_LOWER, 0.87), "terrace planter": (-1.2, P.PW_WIDE[4]), "ramp curb": (-1.0, 0.36), "stepped planters": (P.Z_LOWER, 0.20),
    "planted ground": (P.Z_LOWER, P.NP_TOP), "stair wall": (P.Z_LOWER, 3.0), "stair post": (P.Z_LOWER, 3.0),
}


def height(name):
    return HEIGHTS[max((k for k in HEIGHTS if name.startswith(k)), key=len)]


def surfaces():
    """Outdoor floors that are structures, in the format of src/interiors/types.ts (SurfaceData): stairs are sloped, with a riser."""
    gw, ge = (lambda u: P.arc_w(u, P.W_R_GLASS)), (lambda u: P.arc_e(u, P.E_R_GLASS))
    out = []

    def flat(i, h, ring):
        out.append({"id": i, "ring": ring, "h": h})

    def stair(i, ring, a, za, b, zb, riser):
        out.append({"id": i, "ring": ring, "slope": [a[0], a[1], za, b[0], b[1], zb], **({"riser": riser} if riser else {})})

    # south junction
    u0, u1, vt, n, tread, foot = P.JT_STEPS
    ramp = P.JT_RAMP
    west = arc(gw, P.W_TIP[0], -25.2)
    out.append({"id": "south terrace", "slope": [-25.0, 0.0, P.JT_Z[0], -8.0, 0.0, P.JT_Z[1]],
                "ring": [(-21.45, P.JT_PLANTER[3]), (-21.45, ramp[4]), (u0, ramp[4]), (u0, vt), (u1, vt), (u1, -32.9), (6.8, -32.9), (6.8, -30.4), (1.0, -30.4),
                         (1.0, P.L_SOUTH_V), (P.W_TIP[0], P.L_SOUTH_V)] + west + [(-25.2, P.JT_PLANTER[3])]})
    top, rise, run = P.JT_Z[1], (P.JT_Z[1] - foot) / n, tread * (n - 1)
    stair("south steps", rect(u0, u1, vt - run, vt), (0, vt), top, (0, vt - run), foot + rise, rise)
    flat("north terrace", 0.30, [(P.N_EAST_U + 1.2, P.L_NORTH_V), (1.55, P.L_NORTH_V), (1.55, 25.9), (-6.4, 25.9), (-8.9, 23.9), (-8.0, 21.3), (-7.9, 20.0), (-11.6, 20.2)])
    c0, c1, cv = P.C_COURT
    r0, h0, r1, h1 = P.C_COURT_RAMP
    stair("covered court", rect(c0, c1, r0, cv), (0, r0), h0, (0, r1), h1, None)
    # east terrace: a bridge over the theater
    (a0, b0), (a1, b1) = P.ET_STEPS
    eu0, eu1 = P.ET_U
    ud = P.E_DOOR[0]
    flat("east terrace", P.ET_Z, [(eu0, P.ET_V), (eu1, P.ET_V), (eu1, -8.35), (a1, -8.35), (a1, b1), (a0, b0), (P.E_WALL_U, b0), (P.E_WALL_U, P.E_WALL_V[1]),
                                  (P.E_SLOT_U, P.E_WALL_V[1]), (P.E_SLOT_U, P.E_FRAME_WALL_V + 0.12), (ud, P.E_FRAME_WALL_V + 0.12)] + arc(ge, ud, eu0, 3.0))
    n, tread = P.ET_RISERS, P.ET_TREAD
    rise, run = (P.ET_Z - P.ET_FOOT) / n, tread * (n - 1)
    L = math.dist((a0, b0), (a1, b1))
    nx, ny = (b1 - b0) / L, -(a1 - a0) / L                                                                # out of the steps, to 9th Street
    k = run * (1 - ny * -1) / nx if nx else 0.0                                                           # mitre with the short return on the south
    c = (a0 + k, b0 - run)
    stair("east steps", [(a0, b0), c, (a1 + nx * run, b1 + ny * run), (a1, b1)], (a0, b0), P.ET_Z, (a0 + nx * run, b0 + ny * run), P.ET_FOOT + rise, rise)
    stair("east steps return", [(P.E_WALL_U, b0), (P.E_WALL_U, b0 - run), c, (a0, b0)], (a0, b0), P.ET_Z, (a0, b0 - run), P.ET_FOOT + rise, rise)
    # sunken court
    zc, zp = P.Z_LOWER, P.PLAZA_Z + 0.02
    e = P.CT_WALL
    s0, s1, n, tread = P.CT_SEATS
    f, l0, l1, t1 = P.CT_STAIR_V
    a, b = P.CT_STAIR
    flat("court", zc, [(63.8, P.TH_V), (e[0][0], P.TH_V), e[0], e[1], e[2], e[3], (P.CT_BLOCKS_U[0], e[3][1]), (P.CT_BLOCKS_U[0], f), (a, f), (a, P.NP_V), (63.8, P.NP_V)])
    rise, run = (P.PLAZA_Z - zc) / n, tread * (n - 1)
    stair("court seats", rect(s0, s1, P.CT_NORTH - run, P.CT_NORTH), (0, P.CT_NORTH - run), zc + rise, (0, P.CT_NORTH), P.PLAZA_Z, rise)
    zl = P.CT_LANDING_Z
    stair("court stair 1", rect(a, b, f, l0), (0, f), zc + (zl - zc) / 15, (0, l0), zl, (zl - zc) / 15)
    flat("court landing", zl, rect(a, b, l0, l1))
    stair("court stair 2", rect(a, b, l1, t1), (0, l1), zl + (zp - zl) / 9, (0, t1), zp, (zp - zl) / 9)
    flat("court plaza", zp, [(P.OS_FLIGHT[0] - 0.45, P.OS_FLIGHT[3] - 0.4), (a, P.OS_FLIGHT[3] - 0.4), (a, t1), (P.CT_BLOCKS_U[0], t1), (P.CT_BLOCKS_U[0], 18.1), (P.CT_BLOCKS_U[1], 18.1),
                             (P.CT_BLOCKS_U[1], P.CT_NORTH), (91.45, P.CT_NORTH), (91.25, 15.6), (89.8, 18.7), (P.OS_FLIGHT[0] - 0.45, 18.7)])
    # outside stair and upper terrace
    u0, u1, v0, v1, z = P.OS_PLATFORM
    flat("stair platform", z, rect(u0, u1, v0, v1))
    a, b, f0, f1, n = P.OS_FLIGHT
    rise = (z - P.PLAZA_Z) / n
    stair("outside stair", rect(a, b, f0, f1), (0, f0), z, (0, f1), P.PLAZA_Z + rise, rise)
    s0, s1, w0, w1, n = P.OS_SHORT
    t0, t1_, tv0, tv1, zt = P.OS_TERRACE
    stair("outside stair 2", rect(s0, s1, w0, w1), (s0, 0), zt, (s1, 0), z + (zt - z) / n, (zt - z) / n)
    flat("upper terrace", zt, rect(U1 + 0.70, t1_, tv0, tv1))
    for q in out:
        q["ring"] = [(float(u), float(v)) for u, v in q["ring"]]
    return out


def rails():
    """Guard rails and walls above the ground floor outlines, as WallRow [u0, v0, u1, v1, bottom, top] of src/interiors/types.ts."""
    out = []

    def path(pts, z, h=1.07):
        zs = list(z) if isinstance(z, (list, tuple)) else [z] * len(pts)
        for (a, za), (b, zb) in zip(zip(pts[:-1], zs[:-1]), zip(pts[1:], zs[1:])):
            out.append([*a, *b, min(za, zb), max(za, zb) + h])

    path([(P.ET_U[1] - 0.75, P.ET_V - 0.10), (P.ET_U[0] + 0.5, P.ET_V - 0.10)], P.ET_Z)
    path(P.CT_WALL, P.PLAZA_Z + 0.22)
    u0, u1, v0, v1, z = P.OS_PLATFORM
    s0, s1, w0, w1, _ = P.OS_SHORT
    a, b, f0, f1, _ = P.OS_FLIGHT
    path([(u0 + 0.1, w0 - 0.05), (u0 + 0.1, v0 + 0.08), (u1 - 0.08, v0 + 0.08), (u1 - 0.08, v1 - 0.1), (b + 0.11, v1 - 0.1)], z)
    path([(a - 0.11, v1 - 0.1), (u0 + 0.1, v1 - 0.1), (u0 + 0.1, w1 + 0.05)], z)
    for x in (a - 0.11, b + 0.11):                                                                         # four pieces, so the top follows the slope
        path([(x, f0 + (f1 - f0) * i / 4) for i in range(5)], [z + (P.PLAZA_Z - z) * i / 4 for i in range(5)])
    t0, t1, tv0, tv1, zt = P.OS_TERRACE
    for v in (w0, w1):
        path([(s0, v), (s1, v)], [zt, z])
    path([(U1 + 0.70, tv0), (t1, tv0), (t1, w0)], zt)
    path([(t1, w1), (t1, tv1), (U1 + 0.70, tv1)], zt)
    path([(U1 + 0.70, tv0), (U1 + 0.70, tv1)], zt, 3.7)                                                     # the glass wall behind it, door included
    d0, d1 = P.TH_DOOR[:2]                                                                                  # theater glass under the terrace, doors left out
    for x0, x1 in ((63.6, d0), (d1, P.CT_WALL[0][0])):
        out.append([x0, P.TH_V, x1, P.TH_V, P.Z_LOWER, P.ET_FASCIA[0]])
    x = P.CT_STAIR[0] - 0.13
    path([(x, P.CT_STAIR_V[3] + 0.6), (x, P.OS_FLIGHT[3] + 0.6)], P.NP_TOP)
    return out


def terrain_patches():
    """Where the game's terrain (lidar ground, 1 m grid) contradicts the building. Under roofs and terraces the lidar ground is only
    interpolated, and walls turn into slopes. Rings with the height the terrain should have: level (y) or sloped (slope: u, v, y at both
    ends). Apply them in this order; a later one wins. Under modelled floors the terrain ends up 0.03 to 0.06 m below them."""
    ge = lambda u: P.arc_e(u, P.E_R_GLASS)
    zc, zp = P.Z_LOWER, P.PLAZA_Z
    back = P.TH_V - 1.6                                                   # so far behind the theater glass, the 1 m slope stays out of sight
    s0, s1, n, tread = P.CT_SEATS
    a, b = P.CT_STAIR
    f, l0, l1, t1 = P.CT_STAIR_V
    foot = P.CT_NORTH - tread * (n - 1)
    r0, h0, r1, h1 = P.C_COURT_RAMP
    c0, c1, cv = P.C_COURT
    u0, u1, vt, k, tr, z0 = P.JT_STEPS
    run, rise = tr * (k - 1), (P.JT_Z[1] - z0) / k
    (a0, b0), (a1, b1) = P.ET_STEPS
    er, erun, el = (P.ET_Z - P.ET_FOOT) / P.ET_RISERS, P.ET_TREAD * (P.ET_RISERS - 1), math.dist((a0, b0), (a1, b1))
    nx, ny = (b1 - b0) / el, -(a1 - a0) / el
    out = [
        {"name": "planted ground", "y": zp - 0.06, "ring": [[63.0, P.NP_V + 1.3], [75.9, P.NP_V + 1.3], [75.9, 18.0], [63.0, 18.0]],
         "why": "interpolated between the court and the plaza, up to 2.4 m too low"},
        {"name": "bed behind the court wall", "y": zp - 0.03, "ring": [[93.9, -7.4], [97.0, -7.4], [96.6, 0.0], [95.6, 8.0], [94.2, 14.0], [92.4, 14.4], [93.2, 8.0]],
         "why": "the wall is 0.3 m thick, the 1 m grid turns it into a slope"},
        {"name": "sunken court", "y": zc - 0.06, "ring": [[63.0, back], [93.8, back], [93.7, 2.0], [93.2, foot], [a, foot], [a, P.NP_V + 0.3], [63.0, P.NP_V + 0.3]],
         "why": "the ground climbs in front of the theater glass and under the outside stair"},
        {"name": "seat steps", "slope": [0.0, foot, zc - 0.06, 0.0, P.CT_NORTH, zp - (zp - zc) / n - 0.06],
         "ring": [[P.CT_BLOCKS_U[0], foot], [93.2, foot], [92.5, 11.0], [91.9, P.CT_NORTH], [P.CT_BLOCKS_U[0], P.CT_NORTH]], "why": "keeps the slope under the steps"},
        {"name": "court stair, lower flight", "slope": [0.0, f, zc - 0.06, 0.0, l0, P.CT_LANDING_Z - 0.25], "ring": rect(a - 1.1, b + 1.0, f - 0.6, l0 + 0.2), "why": "as above"},
        {"name": "court stair, upper flight", "slope": [0.0, l1 - 0.4, P.CT_LANDING_Z - 0.08, 0.0, t1 + 0.4, zp - 0.10], "ring": rect(a - 1.1, b + 1.0, l0 + 0.2, t1 + 0.4), "why": "as above"},
        {"name": "east terrace", "y": 0.30, "ring": [[73.7, back], [97.0, back], [99.6, -15.0]] + [[u, v] for u, v in arc(ge, 99.6, 73.7, 6.0)],
         "why": "the terrace is a bridge over the theater, the ground below it falls to -3.9"},
        {"name": "court plaza", "y": zp - 0.04, "ring": [[P.CT_BLOCKS_U[1], P.CT_NORTH], [91.4, P.CT_NORTH], [91.2, 15.6], [89.8, 18.6], [P.OS_FLIGHT[0], 18.6], [P.OS_FLIGHT[0], t1 + 0.4], [P.CT_BLOCKS_U[1], t1 + 0.4]],
         "why": "keeps it under the paving"},
        {"name": "east steps", "slope": [a0, b0, P.ET_Z - er - 0.04, a0 + nx * erun, b0 + ny * erun, P.ET_FOOT - 0.01],
         "ring": [[a0 - 0.3, b0 - 0.3], [a0 - 0.3 + nx * (erun + 1.0), b0 - erun - 1.0], [a1 + nx * (erun + 1.0), b1 + ny * (erun + 1.0)], [a1 - 0.3, b1]], "why": "keeps the slope under the steps"},
        {"name": "covered court, south side", "slope": [0.0, r0, h0 - 0.03, 0.0, r1, h1 - 0.03], "ring": rect(c0 - 0.8, c1 + 0.8, r0 + 0.3, cv + 0.8),
         "why": "under the roof, interpolated, up to 1 m too low"},
        {"name": "south steps", "slope": [0.0, vt, P.JT_Z[1] - rise - 0.04, 0.0, vt - run, z0 - 0.01], "ring": rect(u0 - 0.6, u1 + 0.4, vt - run - 1.0, vt + 0.4),
         "why": "keeps the slope under the steps"},
    ]
    for q in out:
        q["ring"] = [[float(u), float(v)] for u, v in q["ring"]]
    return out


def patch_y(p, u, v):
    if "y" in p:
        return p["y"]
    u0, v0, y0, u1, v1, y1 = p["slope"]
    t = ((u - u0) * (u1 - u0) + (v - v0) * (v1 - v0)) / ((u1 - u0) ** 2 + (v1 - v0) ** 2)
    return y0 + (y1 - y0) * min(1.0, max(0.0, t))


def inside(p, ring):
    c = False
    for i, b in enumerate(ring):
        a = ring[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c
