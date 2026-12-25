"""The 1969 block: a square board-formed concrete frame on 32 ft column lines. Its roof ring stands free above the lower
roof on paired brackets, and the rooms sit inside it as boxes of glass, white panels and concrete bands."""
import math

import params as P
from lib.geo import WF
from kit import frange
from zone_west import recess

G = P.C_GRID
L = G * P.C_BAYS
U0, V0 = P.C_U0, P.C_V0
U1, V1 = U0 + L, V0 + L
RO, RT, FB, SOF = P.C_RING_OUT, P.C_RING_TOP, P.C_FASCIA_BOTTOM, P.C_RING_SOFFIT
RI = 0.95                                  # inner edge of the ring, inside the column line
ROOF = P.C_ROOF_Z
BT0, BT1 = P.C_BAND_TOP
BM0, BM1 = P.C_BAND_MID
JOINTS = (3.70, 4.62, 7.98, 8.88, 10.98)   # [P] horizontal pour joints of the piers


class Side:
    """One facade in its own coordinates: a runs along it with the outside on the right, o points outward from the
    outer column line."""
    BOX = {"S": "SNWE", "E": "EWSN", "N": "NSEW", "W": "WENS"}      # front, back, start, end in Mesh.box letters

    def __init__(self, key):
        self.key = key

    def p(self, a, o):
        k = self.key
        return (U0 + a, V0 - o) if k == "S" else (U1 + o, V0 + a) if k == "E" else (U1 - a, V1 + o) if k == "N" else (U0 - o, V1 - a)

    def a(self, x):
        """From the grid coordinate along the facade: u for S and N, v for E and W."""
        return {"S": x - U0, "E": x - V0, "N": U1 - x, "W": V1 - x}[self.key]

    def wf(self, a0, a1, o):
        return WF(self.p(a0, o), self.p(a1, o))

    def P3(self, a, o, z):
        return (*self.p(a, o), z)

    def vec(self, da, do, dz=0.0):
        p, q = self.p(0, 0), self.p(da, do)
        return (q[0] - p[0], q[1] - p[1], dz)


S_, E_, N_, W_ = (Side(k) for k in "SENW")


def bar(m, s, a0, a1, o0, o1, z0, z1, mat, skip="", top=None, bottom=None):
    """Box in facade coordinates. skip: F front, K back, L start, R end, T, B."""
    p, q = s.p(a0, o0), s.p(a1, o1)
    names = dict(zip("FKLR", Side.BOX[s.key]))
    m.s.box(p[0], q[0], p[1], q[1], z0, z1, mat, skip="".join(names.get(c, c) for c in skip), top=top, bottom=bottom)


def joints(m, wf, s0, s1, zs, out=0.008):
    if m.lod:
        return
    for z in zs:
        m.s.poly([wf.P(s0, z - 0.012, out), wf.P(s1, z - 0.012, out), wf.P(s1, z + 0.012, out), wf.P(s0, z + 0.012, out)], "joint", wf.n3())


def build(m):
    ring(m)
    piers(m)
    lower_roof(m)
    high_part(m)
    atrium(m)
    south(m)
    sw_terrace(m)
    north(m)
    east(m)
    west(m)


# ---------------------------------------------------------------------------------------------------- the roof ring
def ring(m):
    S = m.s
    nw, nd = P.C_NOTCH_W / 2, P.C_NOTCH_D
    ca, co = P.C_CORNER

    def plate(z, mat, up):
        n = (0, 0, 1 if up else -1)
        for s in (S_, E_, N_, W_):
            inner = 1.18 if s is W_ else RI
            cuts = [ca] + [G * k + d for k in range(1, 6) for d in (-nw, nw)] + [L - ca]
            for i in range(len(cuts) - 1):
                a0, a1 = cuts[i], cuts[i + 1]
                o = RO if i % 2 == 0 else RO - nd
                if s in (E_, W_):                                       # their ends give way to the S and N arms
                    if i == 0:
                        S.poly([s.P3(a0, -0.5, z), s.P3(RI, -0.5, z), s.P3(RI, o, z), s.P3(a0, o, z)], mat, n)
                        a0 = RI
                    if i == len(cuts) - 2:
                        S.poly([s.P3(L - RI, -0.5, z), s.P3(a1, -0.5, z), s.P3(a1, o, z), s.P3(L - RI, o, z)], mat, n)
                        a1 = L - RI
                S.poly([s.P3(a0, -inner, z), s.P3(a1, -inner, z), s.P3(a1, o, z), s.P3(a0, o, z)], mat, n)
            S.poly([s.P3(-co, -0.5, z), s.P3(ca, -0.5, z), s.P3(ca, co, z), s.P3(-co, co, z)], mat, n)
    plate(RT, "roof", True)
    plate(SOF, "board", False)
    # hanging edge: outer face, underside and inner face, following every step and notch
    pts = []
    for s in (S_, E_, N_, W_):
        pts += [s.p(-co, co), s.p(ca, co), s.p(ca, RO)]
        for k in range(1, 6):
            a = G * k
            pts += [s.p(a - nw, RO), s.p(a - nw, RO - nd), s.p(a + nw, RO - nd), s.p(a + nw, RO)]
        pts += [s.p(L - ca, RO), s.p(L - ca, co)]
    t = 0.35
    n = len(pts)
    dirs = [WF(pts[i], pts[(i + 1) % n]) for i in range(n)]
    inn = []
    for i in range(n):
        a, b = dirs[i - 1].n, dirs[i].n
        inn.append((pts[i][0] - t * (a[0] + b[0]), pts[i][1] - t * (a[1] + b[1])))
    for i in range(n):
        j = (i + 1) % n
        wf = dirs[i]
        S.poly([(*pts[i], FB), (*pts[j], FB), (*pts[j], RT), (*pts[i], RT)], "board", wf.n3())
        if not m.lod:
            S.poly([(*inn[i], FB), (*inn[j], FB), (*inn[j], SOF), (*inn[i], SOF)], "board", (-wf.n[0], -wf.n[1], 0))
        S.poly([(*pts[i], FB), (*pts[j], FB), (*inn[j], FB), (*inn[i], FB)], "board", (0, 0, -1))
    # deep beam along the inner edge
    o0, o1, zb = P.C_INNER_BEAM
    for s in (S_, E_, N_, W_):
        inner = 1.18 if s is W_ else -o0
        bar(m, s, 0.25, L - 0.25, -inner, o1, zb, RT, "board", skip="LRT")


# ------------------------------------------------------------------------------------------------- piers and brackets
def plate(m, s, a, zg, w=P.C_BRACKET_W):
    """One continuous plate: pier below, tapering bracket above."""
    S = m.s
    o0, o1 = P.C_PIER_OUT
    tip, (z_top, z_tip, z_root) = P.C_BRACKET_TIP, P.C_BRACKET_Z
    for x, sg in ((a - w / 2, -1.0), (a + w / 2, 1.0)):
        n = s.vec(sg, 0)
        S.poly([s.P3(x, o0, zg), s.P3(x, o1, zg), s.P3(x, o1, SOF), s.P3(x, o0, SOF)], "board", n)
        S.poly([s.P3(x, o1, z_root), s.P3(x, tip, z_tip), s.P3(x, tip, z_top), s.P3(x, RO, FB), s.P3(x, o1, FB)], "board", n)
        S.poly([s.P3(x, o1, FB), s.P3(x, RO - 0.35, FB), s.P3(x, RO - 0.35, SOF), s.P3(x, o1, SOF)], "board", n)
        if not m.lod:
            wf = s.wf(x, x + 1e-3, 0)
            for z in JOINTS:
                if z > zg:
                    q = 0.008 * sg
                    S.poly([s.P3(x + q, o0, z - 0.012), s.P3(x + q, o1, z - 0.012), s.P3(x + q, o1, z + 0.012), s.P3(x + q, o0, z + 0.012)], "joint", n)
    p, q = a - w / 2, a + w / 2
    S.poly([s.P3(p, o1, zg), s.P3(q, o1, zg), s.P3(q, o1, z_root), s.P3(p, o1, z_root)], "board", s.vec(0, 1))
    S.poly([s.P3(p, o0, zg), s.P3(q, o0, zg), s.P3(q, o0, SOF), s.P3(p, o0, SOF)], "board", s.vec(0, -1))
    S.poly([s.P3(p, o1, z_root), s.P3(q, o1, z_root), s.P3(q, tip, z_tip), s.P3(p, tip, z_tip)], "board", (0, 0, -1))
    S.poly([s.P3(p, tip, z_tip), s.P3(q, tip, z_tip), s.P3(q, tip, z_top), s.P3(p, tip, z_top)], "board", s.vec(0, 1))
    S.poly([s.P3(p, tip, z_top), s.P3(q, tip, z_top), s.P3(q, RO, FB), s.P3(p, RO, FB)], "board", (0, 0, 1))
    joints(m, s.wf(p, q, o1), 0, w, [z for z in JOINTS if zg < z < z_root])


def foot(s, k):
    """How far down the pier at column line k has to go."""
    if s is E_:
        return P.SKIRT_COURT if 1 <= k <= 4 else P.SKIRT
    return P.SKIRT


def piers(m):
    S = m.s
    b = P.C_BRACKET_S
    for s in (S_, E_, N_, W_):
        for k in range(1, 6):
            a, zg = G * k, foot(s, k)
            if s is W_ and 1 <= k <= 3:
                zg = 9.0                                                 # inside the link below its roof
            for x in (a - b, a + b):
                plate(m, s, x, zg)
            if not m.lod:
                wf = s.wf(a - b, a + b, 0.30)
                S.poly([wf.P(0, zg), wf.P(wf.L, zg), wf.P(wf.L, SOF), wf.P(0, SOF)], "board", wf.n3())
                wf = s.wf(a + b, a - b, -0.80)
                S.poly([wf.P(0, zg), wf.P(wf.L, zg), wf.P(wf.L, SOF), wf.P(0, SOF)], "board", wf.n3())
        # corner: one bracket per facade and a cluster of stepped piers between them
        zg = P.SKIRT
        for a in (0.78, L - 0.78):
            plate(m, s, a, zg, 0.55)

        def cb(a0, a1, o0, o1, z1):
            bar(m, s, a0, a1, o0, o1, zg, z1, "board", skip="B")
        cb(-0.55, 0.10, -0.10, 0.55, 11.90)
        cb(0.10, 0.505, -0.90, 0.85, SOF)
        cb(-0.85, 0.90, -0.50, -0.10, SOF)
        if not m.lod:
            for a0, a1, o in ((-0.55, 0.10, 0.55), (0.10, 0.505, 0.85), (-0.85, -0.55, -0.10)):
                joints(m, s.wf(a0, a1, o), 0, a1 - a0, JOINTS)
            for a, o0, o1 in ((-0.55, -0.10, 0.55), (0.10, 0.55, 0.85), (-0.85, -0.50, -0.10)):
                p, q = s.p(a, o1), s.p(a, o0)
                joints(m, WF(p, q), 0, o1 - o0, JOINTS)


# --------------------------------------------------------------------------------------------- roofs inside the ring
def lower_roof(m):
    hu0, hu1, hv0, hv1 = P.C_HIGH
    su0, su1, sv0, sv1, _ = P.C_HIGH_SUB
    outer = [(4.9, V0 + 0.4), (U1 + 0.4, V0 + 0.4), (U1 + 0.4, V1 + 1.0), (4.9, V1 + 1.0), (4.9, hv1), (hu1, hv1), (hu1, hv0), (su1, hv0),
             (su1, sv0), (su0, sv0), (su0, hv0), (4.9, hv0)]
    a, b = P.A_TEETH_U
    c, d = P.A_TEETH_V[0][0], P.A_SLOPE[1]
    if m.lod:
        m.flat_holes(outer, [], ROOF, "roof")
        return
    m.flat_holes(outer, [[(a, c), (b, c), (b, d), (a, d)]], ROOF, "roof")
    u0, u1, v0, v1, z = P.A_STAIR
    m.s.box(u0, u1, v0, v1, ROOF, z, "white", skip="B", top="roof")
    for a, b, c, d, z in P.C_UNITS:
        m.s.box(a, b, c, d, ROOF, z, "metal", skip="B")


def high_part(m):
    S = m.s
    u0, u1, v0, v1 = P.C_HIGH
    zt = P.C_RING_TOP - 0.02
    ui = U0 + 1.18
    m.flat([(ui, v0), (u1, v0), (u1, v1), (ui, v1)], zt, "roof")
    for p, q in (((4.9, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (4.9, v1))):
        S.wall(WF(p, q), ROOF - 0.1, zt, "board")
    S.wall(WF((4.9, v1), (4.9, v0)), P.L_ROOF_Z - 0.1, SOF, "board")
    a, b, c, d, z = P.C_HIGH_SUB
    S.box(a, b, c, d, ROOF, z, "board", skip="BN", top="roof")


def atrium(m):
    """Saw-tooth skylight: white slopes rising north, vertical glass on every north side, a steep glass end."""
    S = m.s
    u0, u1 = P.A_TEETH_U
    zl, zh = P.A_TEETH_Z
    va, vb = P.A_TEETH_V[0][0], P.A_TEETH_V[-1][1]
    s0, s1, z0, z1 = P.A_SLOPE
    for p, q in (((u0, va), (u1, va)), ((u1, va), (u1, vb)), ((u0, vb), (u0, va))):
        m.pwall(p, q, ROOF, zl, 3.0, 2.2, "white")
    for a, b in P.A_TEETH_V:
        S.poly([(u0, a, zl), (u1, a, zl), (u1, b, zh), (u0, b, zh)], "white", (0, -1, 2))
        for u, sg in ((u0, -1.0), (u1, 1.0)):
            S.poly([(u, a, zl), (u, b, zl), (u, b, zh)], "white", (sg, 0, 0))
        S.poly([(u1, b, zh - 0.42), (u0, b, zh - 0.42), (u0, b, zh), (u1, b, zh)], "white", (0, 1, 0))
        if m.lod:
            S.poly([(u1, b, zl), (u0, b, zl), (u0, b, zh - 0.42), (u1, b, zh - 0.42)], "glass_solid", (0, 1, 0))
            continue
        g = b - 0.12
        S.poly([(u0, g, zh - 0.42), (u1, g, zh - 0.42), (u1, b, zh - 0.42), (u0, b, zh - 0.42)], "white", (0, 0, -1))
        m.curtain([(u1, g), (u0, g)], zl, zh - 0.42, step=1.5, glass="glass_dark", mat="sign_white", vd=0.08, base=0.10)
    # steep glass at the north end down to the low roof
    n = 8
    for i in range(n):
        x0, x1 = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        with S.on("SU_Glass"):
            S.poly([(x1, s1, z1), (x0, s1, z1), (x0, s0, z0), (x1, s0, z0)], "glass_dark", (0, 1, 0.4))
    if not m.lod:
        for i in range(n + 1):
            x = u0 + (u1 - u0) * i / n
            m.beam((x, s1, z1), (x, s0, z0), 0.07, 0.10, "sign_white")
        for t in (0.0, 0.5, 1.0):
            y, z = s1 + (s0 - s1) * t, z1 + (z0 - z1) * t
            m.beam((u0, y, z), (u1, y, z), 0.07, 0.07, "sign_white")
        with S.on("SU_InteriorShell"):                                   # closes the roof hole from below
            m.flat([(u0, va), (u1, va), (u1, s1), (u0, s1)], ROOF - 0.05, "in_wall")
    for u, sg in ((u0, -1.0), (u1, 1.0)):
        S.poly([(u, vb, ROOF), (u, s1, ROOF), (u, s0, z0), (u, vb, z0)], "white", (sg, 0, 0))


# ------------------------------------------------------------------------------------------------- facade vocabulary
def glazed(m, s, pts, z0, z1, step=1.5, transoms=(), glass="glass_solid", mat="metal", **k):
    """Curtain wall through facade points (a, o)."""
    m.curtain([s.p(*q) for q in pts], z0, z1, step=step, transoms=transoms, glass=glass, mat=mat, **k)


def recessed(m, s, a0, a1, o, ground="glass", zg=P.Z_GROUND, upper=True):
    """A bay that stays inside the frame: two concrete bands, glass between and below them."""
    if upper:
        bar(m, s, a0, a1, o - 0.3, o + 0.28, BT0, BT1, "board", skip="LRK", top="board")
        glazed(m, s, [(a0, o), (a1, o)], BM1, BT0, step=1.6, transoms=(6.9,))
    bar(m, s, a0, a1, o - 0.3, o + 0.28, BM0, BM1, "board", skip="LRK")
    if ground == "glass":
        bar(m, s, a0, a1, o - 0.3, o + 0.10, P.SKIRT, zg + 0.02, "concrete", skip="LRKB")
        glazed(m, s, [(a0, o), (a1, o)], zg + 0.02, BM0, step=1.6, transoms=(2.6,))
    elif ground:
        m.rbwall(s.p(a0, o), s.p(a1, o), P.SKIRT, BM0, 0.72, 2.9, ground)


def box(m, s, a0, a1, o, back, fills, top="board", z0=BM0, ends=(True, True)):
    """A projecting upper-floor box: concrete band below, band or white cap above, `fills` = [(a, a, 'glass'|'white')]
    along the front; the returns at glass ends are glass, otherwise concrete."""
    S = m.s
    cap = top != "board"
    zt0, zt1 = (8.62, 9.42) if cap else (BT0, BT1)
    e = 0.10 if cap else 0.0
    bar(m, s, a0, a1, back, o, z0, BM1, "board", skip="K")
    bar(m, s, a0 - e, a1 + e, back, o + e, zt0, zt1, top, skip="K", top="roof")
    for k, (x0, x1, kind) in enumerate(fills):
        first, last = k == 0, k == len(fills) - 1
        if kind == "white":
            m.rbwall(s.p(x0, o - 0.05), s.p(x1, o - 0.05), BM1, zt0, (zt0 - BM1) / 4, 2.9, "white", seed=k)
            if first and ends[0]:
                m.rbwall(s.p(x0, back), s.p(x0, o - 0.05), BM1, zt0, (zt0 - BM1) / 4, 2.9, "white")
            if last and ends[1]:
                m.rbwall(s.p(x1, o - 0.05), s.p(x1, back), BM1, zt0, (zt0 - BM1) / 4, 2.9, "white")
            continue
        g = o - 0.12
        path = [(x0, g), (x1, g)]
        if first and ends[0]:
            path = [(x0 + 0.08, back)] + [(x0 + 0.08, g), (x1, g)]
        if last and ends[1]:
            path = path[:-1] + [(x1 - 0.08, g), (x1 - 0.08, back)]
        glazed(m, s, path, BM1, zt0, step=1.4, transoms=(6.05,))


# ------------------------------------------------------------------------------------------------------------- south
S1 = (7.05, 14.75)                    # [L] u of the box in the first bay
S_OUT = V0 + 35.05                    # [L] its face, v -35.05
S2 = (16.90, 24.30)                   # [L] white ground wall of the second bay
SHOP_DOOR = (1.55, 2.60, 0.26, 2.55)  # [P] o0, o1 on the west side of the box, sill, head
COURT = P.C_COURT                     # recess under the upper floor
COURT_DOOR = (38.6, 41.9)             # [F]


def south(m):
    s, S = S_, m.s
    a0, a1 = s.a(S1[0]), s.a(S1[1])
    o = S_OUT
    # first bay: glass and white box, white panels below it, glass and a white door on its west side
    box(m, s, a0, a1, o, 0.2, [(a0, a0 + 0.35, "glass"), (a0 + 0.35, a1 - 1.5, "white"), (a1 - 1.5, a1, "glass")], top="white")
    base = 0.55
    bar(m, s, a0 + 0.12, a1 - 0.1, 0.2, o - 0.03, P.SKIRT, base, "concrete", skip="KB")
    m.rbwall(s.p(a0 + 0.30, o - 0.08), s.p(a1 - 0.35, o - 0.08), base, BM0, (BM0 - base) / 4, 2.9, "white")
    m.rbwall(s.p(a1 - 0.35, o - 0.08), s.p(a1 - 0.35, 0.2), base, BM0, (BM0 - base) / 4, 2.9, "white")
    d0, d1, sill, head = SHOP_DOOR
    west = WF(s.p(a0 + 0.30, 0.2), s.p(a0 + 0.30, o - 0.08))
    m.curtain([west.p0, west.p1], base - 0.25, BM0, step=1.3, transoms=(2.55,), glass="glass_solid", mat="metal",
              gaps=[(d0 - 0.2, d1 - 0.2, head)], last=False)
    if not m.lod:
        with m.pmap(west, 1.0, 1.0, 0, 0, "concrete"):
            S.poly([west.P(d0 - 0.2, P.SKIRT, 0.19), west.P(d1 - 0.2, P.SKIRT, 0.19), west.P(d1 - 0.2, sill, 0.19), west.P(d0 - 0.2, sill, 0.19)],
                   "concrete", west.n3())
    m.door_unit(west, d0 - 0.2, d1 - 0.2, sill, head, "SU_Door_SouthShop", "swing", 1, obj="SU_Door_Other", glass="glass")
    # recess at the column line
    a2, a3 = s.a(S2[0]), s.a(S2[1])
    m.rbwall(s.p(a1 - 0.35, 3.30), s.p(a2, 3.30), P.SKIRT, BM0, 0.72, 2.9, "white")
    # second bay: white ground wall, open terrace on top of it
    bar(m, s, a2, a3, 0.2, o - 0.03, P.SKIRT, base, "concrete", skip="KB")
    m.rbwall(s.p(a2, o - 0.05), s.p(a3, o - 0.05), base, BM0, (BM0 - base) / 4, 2.9, "white", seed=3)
    m.rbwall(s.p(a3, o - 0.05), s.p(a3, 0.2), base, BM0, (BM0 - base) / 4, 2.9, "white", seed=1)
    m.rbwall(s.p(a2, 3.3), s.p(a2, o - 0.05), base, BM0, (BM0 - base) / 4, 2.9, "white", seed=1)
    a1e, a3e = a1 + 0.02, s.a(25.0)
    bar(m, s, a1e, a3e, -0.4, o, 4.38, 4.70, "board", skip="KL", top="concrete")
    bar(m, s, a1e, a3e - 0.1, -0.4, o - 0.45, BM0, 4.38, "metal_dark", skip="KLTB")
    if not m.lod:
        m.railing([s.p(a1e + 0.05, o - 0.14), s.p(a3e - 0.12, o - 0.14), s.p(a3e - 0.12, 0.5)], 4.70)
    recessed(m, s, a1, G * 2 - 0.98, -0.40, ground=None)
    # the other bays stay inside the frame
    cu0, cu1, cv = COURT
    for k in range(2, 6):
        x0, x1 = G * k + 0.98, G * (k + 1) - 0.98
        if k == 5:
            x1 = L - 1.05
        if k == 3:
            recessed(m, s, x0, x1, -0.40, ground=None)
            continue
        recessed(m, s, x0, x1, -0.40, ground="glass" if k != 4 else "white")
    # fourth bay: covered court under the upper floor
    z0, zc = -1.2, BM0
    v = V0 + 0.4
    m.rbwall((G * 3 + U0 + 0.9, v), (cu0, v), P.SKIRT, zc, 0.72, 2.9, "white")
    m.rbwall((cu1, v), (G * 4 + U0 - 0.9, v), P.SKIRT, zc, 0.72, 2.9, "white")
    m.rbwall((cu0, v), (cu0, cv), P.SKIRT, zc, 0.72, 2.9, "white")
    m.rbwall((cu1, cv), (cu1, v), P.SKIRT, zc, 0.72, 2.9, "white")
    m.flat([(cu0, v), (cu1, v), (cu1, cv), (cu0, cv)], zc, "board", up=False)
    d0, d1 = COURT_DOOR
    path = [(cu0, cv), (cu1, cv)]
    m.curtain(path, P.Z_GROUND - 0.03, zc, step=1.4, transoms=(2.6,), glass="glass_solid", mat="metal", gaps=[(d0 - cu0, d1 - cu0, 2.6)])
    m.ribbon_v(path, z0, P.Z_GROUND - 0.03, "metal_dark")
    m.door_unit(WF(*path), d0 - cu0, d1 - cu0, P.Z_GROUND, 2.6, "SU_Door_SouthCourt", "swing", 2, side=0.70, obj="SU_Door_Other")
    # its floor: a ramp up from the paseo, level in front of the doors
    r0, h0, r1, h1 = P.C_COURT_RAMP
    n = 4
    for i in range(n):
        va, vb = r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n - 0.012
        S.poly([(cu0, va, h0 + (h1 - h0) * i / n), (cu1, va, h0 + (h1 - h0) * i / n), (cu1, vb, h0 + (h1 - h0) * (i + 1) / n), (cu0, vb, h0 + (h1 - h0) * (i + 1) / n)],
               "pave_" + "abca"[i], (0, 0, 1))
    m.flat([(cu0, r1), (cu1, r1), (cu1, cv), (cu0, cv)], h1, "pave_a")
    S.poly([(cu0, r0, h0 - 0.5), (cu1, r0, h0 - 0.5), (cu1, r0, h0), (cu0, r0, h0)], "pave_a", (0, -1, 0))


def sw_terrace(m):
    """Upper terrace in the south-west corner, over a dark shop front."""
    s, S = S_, m.s
    ut, v0 = P.C_SW_TIP_U, P.C_SW_TERRACE_V[0]
    v1 = P.L_SOUTH_V - 0.1
    zt = 4.70
    ue = U0 - 0.6
    m.flat([(ut + 0.3, v0 + 0.1), (ue, v0 + 0.1), (ue, v1), (ut + 0.3, v1)], zt, "concrete")
    m.flat([(ut + 0.3, v0), (ue, v0), (ue, v1), (ut + 0.3, v1)], 4.06, "board", up=False)
    # tapered beam along the south edge, from the pier to the white tip
    x0, x1 = 1.85, U0 - P.C_PIER_OUT[1]
    for v, n in ((v0, -1), (v0 + 0.42, 1)):
        S.poly([(x0, v, 4.06), (x1, v, 3.74), (x1, v, zt + 0.02), (x0, v, zt + 0.02)], "board", (0, n, 0))
    S.poly([(x0, v0, 4.06), (x1, v0, 3.74), (x1, v0 + 0.42, 3.74), (x0, v0 + 0.42, 4.06)], "board", (0, 0, -1))
    m.flat([(x0, v0), (x1, v0), (x1, v0 + 0.42), (x0, v0 + 0.42)], zt + 0.02, "board")
    # white cap round the tip and along the west edge
    z0, z1 = 4.31, 4.95
    m.pwall((ut, v0 - 0.03), (x0, v0 - 0.03), z0, z1, 0.85, z1 - z0, "white")
    m.pwall((ut, v1), (ut, v0 - 0.03), z0, z1, 1.8, z1 - z0, "white")
    m.flat([(ut, v0 - 0.03), (x0, v0 - 0.03), (x0, v0 + 0.32), (ut + 0.32, v0 + 0.32), (ut + 0.32, v1), (ut, v1)], z1, "white")
    m.flat([(ut, v0 - 0.03), (x0, v0 - 0.03), (x0, v0 + 0.32), (ut + 0.32, v0 + 0.32), (ut + 0.32, v1), (ut, v1)], z0, "white", up=False)
    if not m.lod:
        S.wall(WF((ut + 0.32, v0 + 0.32), (ut + 0.32, v1)), zt, z1, "white")
        S.wall(WF((x0, v0 + 0.32), (ut + 0.32, v0 + 0.32)), zt, z1, "white")
        S.poly([(x0, v0 - 0.03, z0), (x0, v0 + 0.32, z0), (x0, v0 + 0.32, z1), (x0, v0 - 0.03, z1)], "white", (1, 0, 0))
        m.railing([(ut + 0.45, v1 + 0.02), (ut + 0.45, v0 + 0.22), (x1, v0 + 0.22)], zt + 0.02)
    # shop front under it: black glass, three panes on the south side
    g, vg = P.Z_GROUND, v0 + 0.5
    m.curtain([(ut + 0.06, v1 + 0.05), (ut + 0.06, vg), (x1 + 0.1, vg)], g - 0.02, 4.06, step=1.12, transoms=(2.75,), glass="glass_solid",
              mat="dark", base=0.16)
    m.ribbon_v([(ut + 0.06, v1 + 0.05), (ut + 0.06, vg), (x1 + 0.1, vg)], P.SKIRT, g - 0.02, "concrete")
    # wall of the upper floor behind the terrace
    w = W_
    recessed(m, w, w.a(P.L_SOUTH_V + 0.1), L - 1.05, 0.60, ground=None)


# ------------------------------------------------------------------------------------------------------------- north
N_OUT = 31.38 - V1                     # [L] face of the boxes, v 31.38
N_BOXES = [(26.10, 34.10, 28.0, 32.5), (35.80, 43.90, 38.0, 42.3), (45.50, 53.60, 47.0, 52.3)]     # [L] u0, u1, white panel u0, u1
N_GROUND = P.V_NORTH_GROUND            # [F] ground floor wall
WELCOME = (11.3, 14.0, -0.10, 2.45)    # [F][E] u0, u1, sill, head


def north(m):
    s, S = N_, m.s
    og, o = N_GROUND - V1, N_OUT
    for i, (u0, u1, w0, w1) in enumerate(N_BOXES):
        a0, a1 = s.a(u1), s.a(u0)
        b0, b1 = s.a(w1), s.a(w0)
        box(m, s, a0, a1, o, og, [(a0, b0, "glass"), (b0, b1, "white"), (b1, a1, "glass")], top="white")
        if i:                                                           # these two reach the ground
            m.rbwall(s.p(b0 - 0.2, o - 0.03), s.p(b1 + 0.2, o - 0.03), P.SKIRT, BM0, 0.72, 2.9, "white", seed=i)
            glazed(m, s, [(a0 + 0.08, og), (a0 + 0.08, o - 0.12), (b0 - 0.2, o - 0.12)], -0.28, BM0, step=1.4, transoms=(2.3,), mat="metal_dark")
            glazed(m, s, [(b1 + 0.2, o - 0.12), (a1 - 0.08, o - 0.12), (a1 - 0.08, og)], -0.28, BM0, step=1.4, transoms=(2.3,), mat="metal_dark")
            m.ribbon_v([s.p(a0 + 0.08, og), s.p(a0 + 0.08, o - 0.12), s.p(a1 - 0.08, o - 0.12), s.p(a1 - 0.08, og)], P.SKIRT, -0.28, "concrete")
    # concrete between the boxes at the column lines
    for (u0, _), (_, u1) in zip([b[:2] for b in N_BOXES[1:]], [b[:2] for b in N_BOXES[:-1]]):
        bar(m, s, s.a(u0) - 0.02, s.a(u1) + 0.02, og, 3.28, BM0, BT1, "board", skip="KLR", top="roof")
    # inner bays: glass and bands on the ground floor line
    recessed(m, s, 1.05, G - 0.98, 0.95, ground=None)
    for u0, u1 in ((G * 1 + U0 + 0.98, G * 2 + U0 - 0.98), (U0 + 1.05, G + U0 - 0.98)):
        recessed(m, s, s.a(u1), s.a(u0), 0.95, ground=None)
    # ground floor wall behind the piers
    d0, d1, sill, head = WELCOME
    spans = [(U1 - 1.05, G * 5 + U0 + 0.98), (G * 5 + U0 - 0.98, 53.5), (45.6, 43.8), (35.9, G * 3 + U0 - 0.98), (G * 3 + U0 - 0.98, G * 2 + U0 + 0.98),
             (G * 2 + U0 - 0.98, G + U0 + 0.98), (G + U0 - 0.98, U0 + 1.05)]
    for x0, x1 in spans:
        if x0 - x1 < 0.3:
            continue
        a0, a1 = s.a(x0), s.a(x1)
        door = x0 > d1 and x1 < d0
        bar(m, s, a0, a1, og - 0.3, og + 0.06, P.SKIRT, 0.30, "concrete", skip="LRKB") if not door else None
        gaps = [(s.a(d1) - a0, s.a(d0) - a0, head)] if door else []
        glazed(m, s, [(a0, og), (a1, og)], 0.30 if not door else -0.12, BM0 + 0.02, step=1.55, transoms=(2.45,), gaps=gaps, mat="metal_dark")
        if door:
            m.ribbon_v([s.p(a0, og), s.p(a1, og)], P.SKIRT, -0.12, "concrete")
            m.door_unit(s.wf(a0, a1, og), gaps[0][0], gaps[0][1], sill, head, "SU_Door_Welcome", "swing", 2, side=0.45, obj="SU_Door_Other")
    m.flat([s.p(1.05, og), s.p(L - 1.05, og), s.p(L - 1.05, 0.6), s.p(1.05, 0.6)], BM0, "board", up=False)


# -------------------------------------------------------------------------------------------------------------- east
E_OUT = 68.25 - U1                     # [L] face of the boxes, u 68.25
E_GROUND = 63.6 - U1                   # [F] ground floor wall
E_BOX = (9.95, 25.75)                  # [L][P] v of the upper box
E_TERRACE = P.OS_TERRACE               # upper terrace: u0, u1, v0, v1, z
E_LOW = (-10.0, 0.9, 0.10, 3.30)       # [L][P] white wall under the terrace: v0, v1, z0, z1
UP_DOOR = (1.6, 3.4)                   # [E] v of the door at the head of the outside stair


def east(m):
    s, S = E_, m.s
    a = s.a
    v0, v1 = E_BOX
    box(m, s, a(v0), a(v1), E_OUT, 0.3, [(a(v0), a(12.3), "glass"), (a(12.3), a(15.4), "white"), (a(15.4), a(16.9), "board"),
                                         (a(16.9), a(19.2), "glass"), (a(19.2), a(24.1), "white"), (a(24.1), a(v1), "glass")])
    wf = s.wf(a(15.4), a(16.9), E_OUT)
    S.poly([wf.P(0, BM1), wf.P(wf.L, BM1), wf.P(wf.L, BT0), wf.P(0, BT0)], "board", wf.n3())
    # upper terrace with its slab, the wall behind it and the door from the outside stair
    u0, u1, w0, w1, z = E_TERRACE
    o1 = u1 - U1
    bar(m, s, a(w0), a(v0), 0.0, o1, z - 0.36, z, "board", skip="K", top="concrete")
    zl = 3.30
    bar(m, s, a(-7.0), a(v0) - 0.2, 0.3, o1 - 0.9, zl, z - 0.36, "board", skip="KT")
    o = 0.62
    d0, d1 = UP_DOOR
    b0, b1 = a(w0) - 2.0, a(v0) + 0.1
    bar(m, s, b0, b1, o - 0.3, o + 0.30, BT0, BT1, "board", skip="LRK", top="board")
    glazed(m, s, [(b0, o), (b1, o)], z, BT0, step=1.55, transoms=(6.9,), gaps=[(a(d0) - b0, a(d1) - b0, 6.9)])
    m.door_unit(s.wf(b0, b1, o), a(d0) - b0, a(d1) - b0, z + 0.02, 6.9, "SU_Door_UpperEast", "swing", 2, obj="SU_Door_Other")
    if not m.lod:
        e = o1 - 0.10
        m.railing([s.p(a(w0) + 0.1, e), s.p(a(0.95), e)], z)
        m.railing([s.p(a(4.75), e), s.p(a(v0) - 0.05, e)], z)
    # white wall and concrete beam under the terrace, dark lower floor behind
    p0, p1, z0, z1 = E_LOW
    m.rbwall(s.p(a(p0), E_OUT), s.p(a(p1), E_OUT), z0, z1, (z1 - z0) / 4, 2.9, "white")
    m.rbwall(s.p(a(p1), E_OUT), s.p(a(p1), 0.0), z0, z1, (z1 - z0) / 4, 2.9, "white")
    bar(m, s, a(p0), a(p1), 0.0, E_OUT + 0.03, z0 - 0.45, z0, "board", skip="KT")
    # ground and lower floor behind the piers
    og = E_GROUND
    for k in range(1, 6):
        x0, x1 = G * k + 0.98, G * (k + 1) - 0.98
        if k == 5:
            x1 = L - 1.05
        if k == 1:
            x0 = a(-20.0)
        low = k <= 4
        zg = P.Z_LOWER if low else P.Z_GROUND
        glazed(m, s, [(x0, og), (x1, og)], 0.36, BM0 + 0.3, step=1.6, transoms=(2.6,), mat="metal_dark")
        if low:
            bar(m, s, x0, x1, og - 0.3, og + 0.25, -0.45, 0.36, "board", skip="LRK")
            glazed(m, s, [(x0, og), (x1, og)], zg, -0.45, step=1.6, transoms=(-1.6,), mat="metal_dark")
            m.ribbon_v([s.p(x0, og), s.p(x1, og)], P.SKIRT_COURT, zg, "concrete")
        else:
            m.ribbon_v([s.p(x0, og), s.p(x1, og)], P.SKIRT, 0.36, "concrete")
    m.flat([s.p(a(-20.0), og), s.p(L - 1.05, og), s.p(L - 1.05, 1.2), s.p(a(-20.0), 1.2)], BM0 + 0.3, "board", up=False)
    # closes the slot between the south-east corner and the east wing
    m.rbwall((U1 + 0.8, V0 + 0.2), (69.4, V0 + 0.2), P.SKIRT, 9.0, 0.72, 2.9, "cement")
    S.wall(WF((U1 + 0.3, V0), (U1 + 0.3, -8.0)), 3.0, BT1, "board")


# -------------------------------------------------------------------------------------------------------------- west
def west(m):
    """North-west corner beside the north entrance: closed box down to the ground."""
    s, S = W_, m.s
    o = U0 - 1.85
    v0, v1 = P.L_NORTH_V, 26.95
    a0, a1 = s.a(v1), s.a(v0)
    bar(m, s, a0, a1, 0.2, o, BT0, BT1, "board", skip="KR", top="roof")
    bar(m, s, a0, a1, 0.2, o, BM0, BM1, "board", skip="KRTB")
    for z0, z1, n in ((P.SKIRT, BM0, 6), (BM1, BT0, 4)):
        m.rbwall(s.p(a0, o - 0.05), s.p(a1, o - 0.05), z0, z1, (z1 - z0) / n, 2.9, "white", seed=n)
        m.rbwall(s.p(a0, 0.2), s.p(a0, o - 0.05), z0, z1, (z1 - z0) / n, 2.9, "white", seed=n + 1)


# ------------------------------------------------------------------------------------------------- for the interior
def _line(s, x0, x1, o):
    return [list(s.p(s.a(x0), o)), list(s.p(s.a(x1), o))]


GLAZING = {
    "southWestShop": {"pointsGrid": [[1.06, -22.15], [1.06, -30.5], [4.4, -30.5]], "z": [0.34, 4.06], "source": "P"},
    "southWestUpper": {"pointsGrid": [[5.07, -22.0], [5.07, -30.05]], "z": [BM1, BT0], "source": "E"},
    "southBox": {"pointsGrid": [[7.13, -31.3], [7.13, -34.93], [7.4, -34.93]], "z": [BM1, 8.62], "source": "P"},
    "southRecess": {"v": V0 + 0.4, "bays": [2, 3, 4, 5, 6], "z": [BM1, BT0], "source": "E"},
    "northBoxes": {"v": 31.26, "uBoxes": [b[:2] for b in N_BOXES], "whitePanelsU": [b[2:] for b in N_BOXES], "z": [BM1, 8.62], "source": "L/P"},
    "northGround": {"v": N_GROUND, "z": [0.30, BM0], "source": "F"},
    "eastBox": {"u": 68.13, "v": E_BOX, "glassV": [[9.95, 12.3], [16.9, 19.2], [24.1, 25.75]], "z": [BM1, BT0], "source": "L/P"},
    "eastTerrace": {"u": U1 + 0.62, "v": [-13.6, 9.95], "z": [P.OS_TERRACE[4], BT0], "source": "E"},
    "eastGround": {"u": 63.6, "v": [-20.0, 26.4], "z": [P.Z_LOWER, BM0], "source": "F"},
    "atriumNorthSlope": {"u": P.A_TEETH_U, "v": P.A_SLOPE[:2], "z": P.A_SLOPE[2:], "source": "L"},
}
