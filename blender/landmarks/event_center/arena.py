"""The arena: long walls with their stepped overhang, clay tile slopes, truss gables, roof and roof towers."""
import math

import params as P
import tex
from kit import WF, cross, lin, mix, norm, offset_line, rnd, seg_dist, sub, text_width, tone
from look import (BLACK, DARK, GLASS, GREY, INFILL, LETTER, MEMBRANE, MEMBRANE_D, RED, RED_D, SAND, SAND_D, SHADOW, TAN, UNIT, WHITE, door_pair)

K = (P.Z_KINK - 13.34) / (P.V_KINK + 28.75)          # slope of the gable's border
CAP = 0.35                                            # width of the gable border's top


def zs(v):
    """Top of the sloping border at v (south side)."""
    return P.Z_KINK + (min(v, P.V_KINK) - P.V_KINK) * K


def soil(path, col, amount, reach=1.3, lift=0.0, seed=0):
    """Colour function: darker just under the edge `path`, fading over `reach` meters."""
    def f(a, b):
        d = min(seg_dist(a, b, path[i], path[i + 1]) for i in range(len(path) - 1))
        t = max(0.0, 1.0 - d / reach)
        return tone(col, 1.0 + lift - amount * t * t * (0.6 + 0.8 * rnd(seed, round(a, 1), round(b, 1))))
    return f


def long_wall(m, reg):
    """South side; the north side is its mirror image."""
    vj = [P.U_PIER0 + 0.3 - P.BAY * k for k in range(8)]
    m.tint = SAND
    m.pwall((P.U_CORNER_W, P.V_S), (P.U_BLOCK_E, P.V_S), P.Z_WALL_BOTTOM, P.Z_LEDGE_TOP, vj=vj, dark=0.24, seed=("long", m.mirror))
    # stepped soffit
    w0 = P.U_OVERHANG_W if not m.mirror else P.U_CORNER_W
    prof = P.OVERHANG
    us = [w0] + [u for u in sorted(vj) if w0 + 1 < u < P.U_BLOCK_E - 1] + [P.U_BLOCK_E]
    for (va, za), (vb, zb) in zip(prof[:-1], prof[1:]):
        if za == zb:
            for a, b in zip(us[:-1], us[1:]):
                k = 0.90 + 0.05 * rnd("sof", va, a, m.mirror)
                m.poly([(a, va, za), (b, va, za), (b, vb, za), (a, vb, za)], "plaster", (0, 0, -1), col=tone(SAND_D, k))
        else:
            m.tint = SAND_D
            m.pwall((w0, va), (P.U_BLOCK_E, va), zb, za, vj=vj, dark=0.0, seed=("step", round(va, 2), m.mirror), smax=5.0)
    # piers and lintel of the ground floor, one plane
    piers = [P.U_PIER0 - P.BAY * k for k in range(9)]
    h = P.W_PIER / 2
    bays = []
    right = 58.54
    for c in piers:
        if c - h < w0 + 0.3:
            break
        bays.append((c + h, right))
        right = c - h
    bays.append((w0, right))
    m.tint = SAND_D
    wf = m.pwall((w0, P.V_PIER), (P.U_BLOCK_E, P.V_PIER), P.BASE, 3.30, holes=[(a, b, P.BASE, P.Z_HEAD) for a, b in bays],
                 dark=0.0, dirt=0.25, zg=0.05, seed=("pier", m.mirror), smax=3.4)
    d = P.V_RECESS - P.V_PIER
    s = lambda u: u - w0
    for i, (a, b) in enumerate(bays):
        m.reveal(wf, s(a), s(b), P.BASE, P.Z_HEAD, d, SAND_D, "LRT" if i < len(bays) - 1 else "RT")
        m.tint = RED
        back = WF((a, P.V_RECESS), (b, P.V_RECESS))
        if i == 0:                                            # the exits next to the corner
            doors = P.EXIT_DOORS
            m.pwall((a, P.V_RECESS), (b, P.V_RECESS), P.BASE, P.Z_HEAD, holes=[(x0 - 0.03, x1 + 0.03, 0.05, P.Z_EXIT_HEAD + .03) for x0, x1 in doors],
                    dark=0.0, dirt=0.2, zg=0.05, seed=("bay", i, m.mirror))
            exits(m, reg, back, a, doors, "corner")
        elif i == 1:                                          # red wall, then a deeper alcove with the exits
            x = P.U_ALCOVE
            m.pwall((a, P.V_PANEL), (x, P.V_PANEL), P.BASE, P.Z_HEAD, dark=0.0, dirt=0.2, zg=0.05, seed=("bay", i, m.mirror))
            m.pwall((x, P.V_PANEL), (x, P.V_ALCOVE), P.BASE, P.Z_HEAD, dark=0.0, dirt=0.2, zg=0.05, seed=("alc", m.mirror))
            m.pwall((x, P.V_ALCOVE), (b, P.V_ALCOVE), P.BASE, P.Z_HEAD, holes=[(x0 - 0.03, x1 + 0.03, 0.05, P.Z_EXIT_HEAD + .03) for x0, x1 in P.ALCOVE_DOORS],
                    dark=0.0, dirt=0.2, zg=0.05, seed=("bay", i, m.mirror))
            m.tint = SAND_D
            m.poly([(b, P.V_RECESS, P.BASE), (b, P.V_ALCOVE, P.BASE), (b, P.V_ALCOVE, P.Z_HEAD), (b, P.V_RECESS, P.Z_HEAD)], "plaster", (-1, 0, 0))
            m.poly([(x, P.V_RECESS, P.Z_HEAD), (b, P.V_RECESS, P.Z_HEAD), (b, P.V_ALCOVE, P.Z_HEAD), (x, P.V_ALCOVE, P.Z_HEAD)], "plaster", (0, 0, -1))
            exits(m, reg, WF((x, P.V_ALCOVE), (b, P.V_ALCOVE)), x, P.ALCOVE_DOORS, "alcove")
        else:
            m.pwall((a, P.V_RECESS), (b, P.V_RECESS), P.BASE, P.Z_HEAD, dark=0.0, dirt=0.2, zg=0.05, seed=("bay", i, m.mirror), smax=4.0,
                    vj=[(a + b) / 2])


def exits(m, reg, wf, a, doors, where):
    side = "north" if m.mirror else "south"
    for k, (x0, x1) in enumerate(doors):
        s0, s1 = x0 - 0.03 - a, x1 + 0.03 - a
        if not m.lod:
            m.reveal(wf, s0, s1, 0.05, P.Z_EXIT_HEAD + .03, 0.16, RED_D, "LRTB")
        door_pair(m, reg, "door_service", "exit_%s_%s_%d" % (side, where, k + 1), wf, s0, s1, 0.05, P.Z_EXIT_HEAD + .03, 0.06,
                  "arena floor level, exit stair" if where == "corner" else "arena floor level", "P/T", frame=TAN, solid=True)


def tile_slope(m):
    m.tint = (1.0, 1.0, 1.0)
    u0, u1 = P.U_GABLE_W + CAP, P.U_GABLE_E - 0.30
    cut = (DIAG_IN - (-u0 - P.V_TILE_FOOT))                    # plan depth cut off at the west end by the diagonal border
    L = u1 - u0
    m.roof((u0, P.V_TILE_FOOT), (u1, P.V_TILE_FOOT), P.Z_TILE_FOOT, P.TILE_SLOPE, -21.85 - P.V_TILE_FOOT, "tile",
           lo=[(0.0, -cut), (-cut, 0.0), (L, 0.0)], pitch=0.24, amp=0.055, tex=tex.METERS["tile"], sub_n=3)
    # ledge behind the parapet, and the flat roof of the corner block
    ring = [(P.U_CORNER_W, P.V_S), (P.U_BLOCK_E, P.V_S), (P.U_BLOCK_E, P.V_RING), (P.U_GABLE_E, P.V_RING), (P.U_GABLE_E, -32.6), (P.U_CORNER_W, -32.6)]
    inner = m.coping(ring, P.Z_LEDGE, P.Z_LEDGE_TOP, [0.22, 0.22, 0, 0, 0, 0], SAND)
    m.flat(inner, P.Z_LEDGE, "plaster", MEMBRANE_D)


DIAG_IN = P.DIAG_FACE - CAP * math.sqrt(2)                     # -u - v on the inner edge of the diagonal border


def diagonal(m):
    """The sloping border turns the corner and comes down as a free beam over a louvred wall."""
    m.tint = SAND
    v0, v1 = -28.75, -(P.DIAG_FACE + P.U_CORNER_W)             # upper and lower end
    A = lambda v, plane=P.DIAG_FACE: (-plane - v, v)
    drop = 1.55
    r2 = math.sqrt(2)
    fr = lambda v, z, o: (A(v)[0] - o / r2, v - o / r2, z)
    n = (-1, -1, 0)
    out = [(v0, zs(v0) - drop), (v1, zs(v1) - drop), (v1, zs(v1)), (v0, zs(v0))]
    top = [(v1, zs(v1)), (v0, zs(v0))]
    m.sheet(fr, out, n, col=soil(top, SAND, 0.22, 1.0, seed="dg"), seed=("dg", m.mirror), fine=0.8)
    back = (P.DIAG_FACE - P.DIAG_WALL) / r2 + 0.02
    m.poly([fr(*out[0], 0), fr(*out[1], 0), fr(*out[1], -back), fr(*out[0], -back)], "plaster", (0, 0, -1), col=SHADOW)
    # top of the border, in the plane of the slope
    vi0, vi1 = -(DIAG_IN + P.U_GABLE_W + CAP) , -(DIAG_IN + P.U_CORNER_W)
    m.poly([(*A(v0), zs(v0)), (*A(v1), zs(v1)), (P.U_CORNER_W, vi1, zs(vi1)), (P.U_GABLE_W + CAP, vi0, zs(vi0))], "plaster", (0, 0, 1), col=tone(SAND, .97))
    lift = 0.35
    m.poly([(P.U_CORNER_W, vi1, zs(vi1)), (P.U_GABLE_W + CAP, vi0, zs(vi0)), (P.U_GABLE_W + CAP, vi0, zs(vi0) - lift), (P.U_CORNER_W, vi1, zs(vi1) - lift)],
           "plaster", (1, 1, 0), col=tone(SAND, .9))
    # end pier: west face, its top, and its east face over the ledge
    zt = zs(v1)
    zb = 7.0 if not m.mirror else P.Z_WALL_BOTTOM
    m.pwall((P.U_CORNER_W, v1), (P.U_CORNER_W, P.V_S), zb, zt, dark=0.2, seed=("dp", m.mirror))
    m.poly([(P.U_CORNER_W, P.V_S, zt), (P.U_CORNER_W + .4, P.V_S, zt), (P.U_CORNER_W + .4, vi1, zt), (P.U_CORNER_W, vi1, zt)], "plaster", (0, 0, 1), col=tone(SAND, .97))
    m.poly([(P.U_CORNER_W + .4, P.V_S, P.Z_LEDGE), (P.U_CORNER_W + .4, vi1, P.Z_LEDGE), (P.U_CORNER_W + .4, vi1, zt), (P.U_CORNER_W + .4, P.V_S, zt)], "plaster", (1, 0, 0), col=tone(SAND, .9))
    m.poly([(P.U_CORNER_W, vi1, zt), (P.U_CORNER_W + .4, vi1, zt), (P.U_CORNER_W + .4, vi1, P.Z_LEDGE), (P.U_CORNER_W, vi1, P.Z_LEDGE)], "plaster", (0, 1, 0), col=tone(SAND, .9))
    # wall under it, on its own plane, with the louvres
    w = P.DIAG_WALL
    fw = lambda v, z, o: (-w - v - o / r2, v - o / r2, z)
    va, vb = -28.60, -(w + P.U_CORNER_W)
    sof = lambda v: zs(v - (P.DIAG_FACE - w) / 2) - drop + 0.05
    bottom = 6.9 if not m.mirror else P.BASE
    sill = 7.75
    ve = v0 + (sill + drop - 0.05 - zs(v0)) / K + (P.DIAG_FACE - w) / 2      # where the beam's underside comes down to the sill
    m.sheet(fw, [(va, bottom), (vb, bottom), (vb, max(sof(vb), bottom + .1)), (ve, sill), (va, sill)], n, col=GREY if not m.mirror else tone(SAND, .95),
            lines=[] if not m.mirror else [[(va + 1, P.Z_RED), (vb - 1, P.Z_RED)]], seed=("dw", m.mirror))
    if m.mirror:                                               # it stands on the ground here, with a red base
        m.poly([fw(va, bottom, .012), fw(vb, bottom, .012), fw(vb, P.Z_RED, .012), fw(va, P.Z_RED, .012)], "plaster", n, col=RED)
        u = P.U_CORNER_W
        m.tint = RED
        m.pwall((u, vb), (u, P.V_RECESS), P.BASE, P.Z_HEAD, dark=0.0, dirt=0.2, zg=0.0, seed="dr")
        m.tint = SAND_D                                        # and up to the steps of the soffit
        for (p, z1), (q, _) in zip(P.OVERHANG[:-1], P.OVERHANG[1:]):
            if q > max(p, vb):
                m.pwall((u, max(p, vb)), (u, q), P.Z_HEAD, z1, dark=0.0, seed=("ds", q))
        m.tint = SAND
    # the end pier goes on behind the beam, down to its foot
    m.tint = SAND
    foot, under = (P.Z_WALL_BOTTOM if m.mirror else bottom), zs(v1) - drop
    m.pwall((P.U_CORNER_W, vb), (P.U_CORNER_W, v1), foot, under + .02, dark=0.0, seed=("dq", m.mirror))
    # the dark back reaches past the opening on all sides, so nobody looks round its edge
    m.poly([fw(va + .5, sill - .3, -.35), fw(ve - .8, sill - .3, -.35), fw(ve - .8, sof(ve - .8) + .7, -.35), fw(va + .5, sof(va + .5) + .7, -.35)], "matte", n, col=lin("#14130f"))
    m.poly([fw(va, sill, 0), fw(ve, sill, 0), fw(ve, sill, -.35), fw(va, sill, -.35)], "plaster", (0, 0, 1), col=GREY)
    if not m.lod:
        z = sill + 0.24
        while z < sof(va) - 0.15:
            v2 = v0 + (z + drop - 0.05 - zs(v0)) / K + (P.DIAG_FACE - w) / 2
            q = [(va, z), (v2, z), (v2 + .1, z + .11), (va, z + .11)]
            m.poly([fw(a, b, -.03) for a, b in q], "paint", n, col=lin("#a9a398"))
            m.poly([fw(q[0][0], q[0][1], -.03), fw(q[1][0], q[1][1], -.03), fw(q[1][0], q[1][1], -.2), fw(q[0][0], q[0][1], -.2)], "paint", (0, 0, -1), col=lin("#6d685f"))
            m.poly([fw(q[3][0], q[3][1], -.03), fw(q[2][0], q[2][1], -.03), fw(q[2][0], q[2][1], -.2), fw(q[3][0], q[3][1], -.2)], "paint", (0, 0, 1), col=lin("#a9a398"))
            z += 0.42


# ------------------------------------------------------------------------------------------------ gables
def truss():
    """(holes, joints) of the truss relief, as (v, y)."""
    c0, h = P.V_TRUSS, P.HALF_BAY
    z0, z1 = P.Z_TR0, P.Z_TR1 - 0.012
    holes = []
    for k in (-6, -4, -2, 0, 2, 4, 6):
        c = c0 + h * k
        holes += [[(c - 2.08, z1), (c - .1, 15.48), (c + .1, 15.48), (c + 2.08, z1)],
                  [(c - 1.75, z0), (c + 1.75, z0), (c + .1, 14.32), (c - .1, 14.32)],
                  [(c + 2.84, z0), (c + 2.84, 16.92), (c + .66, 14.96), (c + .66, 14.76)],
                  [(c - 2.84, z0), (c - .66, 14.76), (c - .66, 14.96), (c - 2.84, 16.92)]]
    for s in (1, -1):
        M = lambda v: c0 + s * (v - c0)
        holes += [[(M(23.94), 16.92), (M(26.09), 14.96), (M(26.09), 14.76), (M(23.94), 12.60)],
                  [(M(26.88), 14.30), (M(28.80), z0), (M(25.10), z0), (M(26.68), 14.30)]]
    zj = P.Z_TRJ
    joints = []
    for k in (-5, -3, -1, 1, 3, 5):
        p = c0 + h * k
        joints.append([(p - 1.16, z1), (p - .95, zj), (p + .95, zj), (p + 1.16, z1)])
        if k in (-5, -1, 3):
            joints.append([(p, zj), (p, P.Z_KINK)])
    for s in (1, -1):
        M = lambda v: c0 + s * (v - c0)
        p = c0 + 7 * h
        vk = 23.6 - (zj + P.BORDER_JOINT - P.Z_KINK) / K
        joints.append([(M(p - 1.16), z1), (M(p - .95), zj), (M(vk), zj), (M(30.45), P.Z_KINK - (30.45 - 23.6) * K - P.BORDER_JOINT)])
    joints.append([(c0 + 7 * h, zj), (c0 + 7 * h, P.Z_KINK)])
    return holes, joints


def gable(m, east):
    u = P.U_GABLE_E if east else P.U_GABLE_W
    g = 1.0 if east else -1.0
    n = (g, 0.0, 0.0)
    fr = lambda a, b, o: (u + g * o, a, b)
    N = lambda v: 2 * P.V0 - v
    holes, joints = truss()
    if east:
        a0 = -33.0
        r = P.V_RING
        top = [(a0, zs(a0)), (P.V_KINK, P.Z_KINK), (N(P.V_KINK), P.Z_KINK), (N(a0), zs(a0))]
        outer = [(a0, 9.30), (r, 9.30), (r, 11.95), (N(r), 11.95), (N(r), 9.30), (N(a0), 9.30)] + top[::-1]
        joints = joints + [[(-28.47, 12.40), (r - 0.02, 12.40)], [(N(r) + 0.02, 12.40), (N(-28.47), 12.40)],
                           [(-28.47, 9.30), (-28.47, zs(-28.47) - .02)], [(N(-28.47), 9.30), (N(-28.47), zs(-28.47) - .02)]]
        rec, infill = P.TRUSS_RECESS_E, tone(INFILL, 0.92)
    else:
        a0 = -28.75
        top = [(a0, zs(a0)), (P.V_KINK, P.Z_KINK), (N(P.V_KINK), P.Z_KINK), (N(a0), zs(a0))]
        outer = [(a0, 11.2), (N(a0), 11.2)] + top[::-1]
        rec, infill = P.TRUSS_RECESS_W, INFILL
    guides = [offset_line(top, -d)[0:] for d in (0.12, 0.45, 1.1)]
    guides = [[(max(min(a, N(a0) - .01), a0 + .01), b) for a, b in q] for q in guides]
    sand = soil(top, SAND, 0.26, 1.2, seed=("g", east))
    m.sheet(fr, outer, n, holes=holes, grooves=joints, col=sand, seed=("gable", east), uv_swap=False,
            inside=(infill if m.lod else None), lines=[] if m.lod else guides, fine=1.3)
    if m.lod:
        return
    for i, h in enumerate(holes):
        ztop = max(b for _, b in h)
        zbot = min(b for _, b in h)
        k = 0.96 + 0.08 * rnd("inf", east, i)
        cols = [tone(infill, k * (0.80 + 0.20 * (ztop - b) / (ztop - zbot))) for _, b in h]
        c = tuple(sum(p[j] for p in h) / len(h) for j in (0, 1))
        for (a1, b1), (a2, b2) in zip(h, h[1:] + h[:1]):
            q = [fr(a1, b1, 0), fr(a2, b2, 0), fr(a2, b2, -rec), fr(a1, b1, -rec)]
            shade = tone(SAND, 0.92 if (b1 + b2) / 2 < c[1] else 0.80)
            m.poly(q, "plaster", sub(fr(c[0], c[1], 0), fr((a1 + a2) / 2, (b1 + b2) / 2, 0)), col=shade)
        o = (rnd("iu", i, east), rnd("iv", i, east))
        m.poly([fr(a, b, -rec) for a, b in h], "plaster", n, uv=[(a / 10 + o[0], b / 10 + o[1]) for a, b in h], col=cols)


def ridge(m):
    """Tops of the gable borders and the curb along the ridge, the sloping inside of the parapet, and the roof."""
    N = lambda v: 2 * P.V0 - v
    uw, ue = P.U_GABLE_W, P.U_GABLE_E
    ui, ei = uw + CAP, ue - 0.30
    vk, zk = P.V_KINK, P.Z_KINK
    cap = tone(SAND, 0.97)
    for f in (lambda v: v, N):
        # sloping tops, west and east, with their inner faces down to the tiles
        w0, w1 = -28.75, -(DIAG_IN + ui)
        m.poly([(uw, f(w0), zs(w0)), (uw, f(vk), zk), (ui, f(vk), zk), (ui, f(w1), zs(w1))], "plaster", (0, 0, 1), col=cap)
        m.poly([(ui, f(w1), zs(w1)), (ui, f(vk), zk), (ui, f(vk), zk - .35), (ui, f(w1), zs(w1) - .35)], "plaster", (1, 0, 0), col=tone(SAND, .88))
        e0 = -33.0
        m.poly([(ue, f(e0), zs(e0)), (ue, f(vk), zk), (ei, f(vk), zk), (ei, f(e0), zs(e0))], "plaster", (0, 0, 1), col=cap)
        m.poly([(ei, f(e0), zs(e0)), (ei, f(vk), zk), (ei, f(vk), zk - .35), (ei, f(e0), zs(e0) - .35)], "plaster", (-1, 0, 0), col=tone(SAND, .88))
        m.poly([(ue, f(e0), zs(e0)), (ei, f(e0), zs(e0)), (ei, f(e0), 9.3), (ue, f(e0), 9.3)], "plaster", (0, f(-1) - f(0), 0), col=tone(SAND, .9))
        # ridge curb above the tiles, its cap
        m.poly([(ui, f(vk), 19.0), (ei, f(vk), 19.0), (ei, f(vk), zk), (ui, f(vk), zk)], "plaster", (0, f(-1) - f(0), 0), col=tone(SAND, .9))
    a, b = vk, -21.55
    ring = [(uw, a), (ue, a), (ue, N(a)), (uw, N(a))]
    inn = [(ui, b), (ei, b), (ei, N(b)), (ui, N(b))]
    low = [(ui + 1.2, P.V_CANT), (ei - 1.2, P.V_CANT), (ei - 1.2, N(P.V_CANT)), (ui + 1.2, N(P.V_CANT))]
    for i in range(4):
        j = (i + 1) % 4
        m.poly([(*ring[i], zk), (*ring[j], zk), (*inn[j], zk), (*inn[i], zk)], "plaster", (0, 0, 1), col=cap)
        m.poly([(*inn[i], zk), (*inn[j], zk), (*low[j], P.Z_MEMBRANE_EDGE), (*low[i], P.Z_MEMBRANE_EDGE)], "plaster", (0, 0, 1), col=tone(MEMBRANE, .95))
    # membrane in 3 m sheets, a low crown along the middle
    x0, x1 = low[0][0], low[1][0]
    nx = 1 if m.lod else 24
    for i in range(nx):
        a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
        for v0, v1, z0, z1 in ((P.V_CANT, P.V0, P.Z_MEMBRANE_EDGE, P.Z_CROWN), (P.V0, N(P.V_CANT), P.Z_CROWN, P.Z_MEMBRANE_EDGE)):
            k = 0.95 + 0.08 * rnd("mem", i, v0)
            o = (rnd("mu", i, v0), rnd("mv", i, v0))
            q = [(a, v0, z0), (b, v0, z0), (b, v1, z1), (a, v1, z1)]
            m.poly(q, "plaster", (0, 0, 1), col=[tone(MEMBRANE, k * (0.9 if z < 18.5 else 1.0)) for _, _, z in q],
                   uv=[(p[1] / 10 + o[0], p[0] / 10 + o[1]) for p in q])
    # the crown's ends stand above the straight foot of the parapet: close them, or the sun shines into the bowl
    for x, side in ((x0, -1), (x1, 1)):
        q = [(x, P.V_CANT, P.Z_MEMBRANE_EDGE), (x, N(P.V_CANT), P.Z_MEMBRANE_EDGE), (x, P.V0, P.Z_CROWN)]
        m.poly(q, "plaster", (side, 0, 0), col=tone(MEMBRANE, .95))


def roof_z(v):
    return P.Z_CROWN - (P.Z_CROWN - P.Z_MEMBRANE_EDGE) * abs(v - P.V0) / (P.V0 - P.V_CANT)


def roof_things(m):
    for u, v in P.ROOF_HATCHES:
        z = roof_z(v)
        m.tint = tone(UNIT, .8)
        m.box(u - .95, u + .95, v - .95, v + .95, z - .1, 19.55, "metal", skip="BT")
        m.tint = UNIT
        m.box(u - 1.15, u + 1.15, v - 1.15, v + 1.15, 19.55, 20.1, "metal")
    for u0, u1, v0, v1, z1 in P.ROOF_DUCTS:
        z = roof_z((v0 + v1) / 2)
        m.tint = UNIT
        m.box(u0, u1, v0, v1, z + .35, z1, "metal")
        if not m.lod:
            for x in (u0 + .4, u1 - .4):
                m.tint = tone(UNIT, .6)
                m.box(x - .08, x + .08, v0 + .05, v1 - .05, z - .1, z + .35, "metal", skip="BT")


def antenna(m, wf, s, z0, z1, w=0.30, d=0.16, off=0.28):
    """A panel antenna on a pipe in front of a wall."""
    m.bar(wf, s - w / 2, s + w / 2, z0, z1, off, off + d, "paint", lin("#b7aa92"))
    m.tube([wf.P(s, z0 - .25, off - .08), wf.P(s, z1 + .1, off - .08)], 0.035, "metal", 6, UNIT)
    for z in (z0 + .25, z1 - .3):
        m.bar(wf, s - .03, s + .03, z - .03, z + .03, 0.0, off - .05, "metal", tone(UNIT, .7), "FK")


def towers(m):
    for name, (u0, u1, v0, v1) in P.TOWERS.items():
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        z1 = P.Z_TOWER
        for i, k in enumerate("SENW"):
            a, b = ring[i], ring[(i + 1) % 4]
            mid = (a[0] + b[0]) / 2 if k in "SN" else (a[1] + b[1]) / 2
            z0 = 18.0
            if k == "E" and name in ("SE", "NE"):
                z0 = P.Z_KINK                                   # carries on from the gable, in one plane
            holes, lv = [], []
            if k in "SN":
                h = 0.72
                for c in (mid - .94, mid + .94):
                    for q0, q1 in ((19.55, 20.75), (21.38, 22.65)):
                        lv.append((c - h, c + h, q0, q1))
                holes = [] if m.lod else lv
            m.tint = SAND
            wf = m.pwall(a, b, z0, z1, vj=[mid], hj=[21.07], holes=holes, dark=0.24, seed=("tw", name, k), smax=2.0)
            for c0, c1, q0, q1 in lv:
                s0, s1 = sorted((wf.s_of((c0, a[1])), wf.s_of((c1, a[1]))))
                if m.lod:
                    m.tint = lin("#5a5246")
                    m.poly([wf.P(s0, q0, .02), wf.P(s1, q0, .02), wf.P(s1, q1, .02), wf.P(s0, q1, .02)], "paint", wf.n3())
                else:
                    m.louvre(wf, s0, s1, q0, q1, lin("#a89474"), DARK, pitch=0.155, depth=0.16)
            if not m.lod:
                if name in ("SW", "NW") and k == "W":
                    for s in ((.35, 1.0, 2.7, 3.35, 5.0, 5.7) if name == "SW" else (.4, 1.15, 1.9, 3.6, 5.2, 6.2)):
                        antenna(m, wf, s, 21.75, 23.95)
                if name == "SE" and k == "W":
                    antenna(m, wf, wf.L - .3, 20.9, 23.9)
                    antenna(m, wf, wf.L - 1.0, 21.6, 23.9)
        inner = m.coping(ring, z1 - .5, z1, .22, SAND)
        m.flat(inner, z1 - .5, "plaster", MEMBRANE_D)
        if not m.lod:
            c = ((u0 + u1) / 2, (v0 + v1) / 2)
            m.tint = UNIT
            m.box(c[0] - 1.2, c[0] + .9, c[1] - 1.4, c[1] + 1.1, z1 - .5, z1 - .05, "metal", skip="B")
            m.tube([(c[0] + 1.6, c[1] + 1.8, z1 - .5), (c[0] + 1.6, c[1] + 1.8, z1 + 2.6)], .022, "metal", 5, UNIT)


def lettering(m):
    """Plain dark letters on brackets along the top border of the west gable."""
    text, h = "EVENT CENTER", 0.74
    w = text_width(text, h)
    v = P.V0 + w / 2
    u = P.U_GABLE_W
    y0 = 18.20
    m.letters(text, lambda x, y, o: (u - .16 - o, v - x, y0 + y), (-1, 0, 0), h, LETTER, depth=.07)
    if not m.lod:
        wf = WF((u, v + .2), (u, v - w - .2))
        for z in (y0 + .16, y0 + h - .16):
            m.bar(wf, 0, wf.L, z - .025, z + .025, .10, .15, "metal", tone(UNIT, .5))
        for i in range(9):
            s = .2 + (wf.L - .4) * i / 8
            m.bar(wf, s - .02, s + .02, y0 + .1, y0 + h - .1, .0, .10, "metal", tone(UNIT, .5), "K")


def build(m, reg):
    for side in (False, True):
        m.mirror = side
        long_wall(m, reg)
        tile_slope(m)
        diagonal(m)
    m.mirror = False
    gable(m, False)
    gable(m, True)
    ridge(m)
    roof_things(m)
    towers(m)
    lettering(m)
