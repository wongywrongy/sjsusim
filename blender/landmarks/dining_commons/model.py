"""Shape of the Dining Commons in its grid: u to the back (bearing 59, Joe West Hall), v to the pool (bearing 329),
z above baseY. The 8th Street front faces -u. Levels and the outside stair come from lidar, the wall section (roof edge,
dark recess, balcony parapet, low floor below) from the edge of the Joe West Hall photo of 2024-02-28."""
import math

from lib.geo import WF

OSM_ID, BRIDGE_ID, NAME = 25774754, 1020998411, "dining_commons"
BOT = -1.7
U, V = 21.30, 28.10                    # roof edge
PU, PV = 20.95, 27.75                  # balcony edge
CU, CV = 18.10, 25.00                  # glass line of the dining floor
LU, LV = 18.70, 25.60                  # walls of the lower floor
SLAB, DECK, RAILTOP = 3.60, 4.00, 5.00
SOFFIT, FASCIA, ROOF, TOP = 7.72, 7.45, 8.88, 9.05
SW = 2.62                              # half width of the 8th Street stair
FOOT, MID = 1.36, 2.20                 # ground and middle landing of that stair
FL_U = (-29.0, -27.4, -25.7, -22.38)   # foot of the lower flight, its top, foot of the upper flight, its top
BW, BE = 3.30, 34.24                   # bridge: half width, where it meets Joe West Hall
DOORS = []                             # name, u, v, compass, width, floor z, head z
GUESSED = ["which bays are glass and which are brick", "the public doors at the head of the 8th Street stair and the lettering over them",
           "all of the lower floor (windows, service doors)", "north, west and south sides follow the one corner seen in a photo",
           "roof equipment: places from lidar and the 2026 city photo, shapes simple", "the door under the white south roof"]

S = WF((-CU, -CV), (CU, -CV))
E = WF((CU, -CV), (CU, CV))
N = WF((CU, CV), (-CU, CV))
W = WF((-CU, CV), (-CU, -CV))


def rect(u, v):
    return (-u, u, -v, v)


def frange(a, b, step):
    n = max(1, int(round((b - a) / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def dining_floor(m):
    """Bays between concrete piers: g glass, b brick, d doors."""
    top = SOFFIT + 0.02
    for wf, bays in ((W, "ggggdgggg"), (S, "bgggggb"), (E, "bbggdgbbb"), (N, "bbgggbb")):
        k = wf.L / len(bays)
        for i, kind in enumerate(bays):
            a, b = k * i + 0.35, k * (i + 1) - 0.35
            if kind == "b":
                m.quad(wf, a, b, DECK - 0.02, top, "brick")
                continue
            m.quad(wf, a, b, DECK - 0.02, DECK + 0.10, "tan")
            m.quad(wf, a, b, 7.30, top, "frame", 0.02)
            if kind == "g":
                m.glazing(wf, a, b, DECK + 0.10, 7.30, 1.2)
                continue
            c, w = (a + b) / 2, 0.92
            m.glazing(wf, a, b, DECK + 0.10, 7.30, (b - a) / 4, transoms=(DECK + 2.36,))
            for s in (c - 1.06, c + 1.06):
                m.door_pair(wf, s, DECK + 0.01, 2.28, w, out=0.13)
                p = wf.P(s, 0)
                if not m.lod:
                    DOORS.append(("8th Street doors" if wf is W else "bridge doors", p[0], p[1], 239 if wf is W else 59, 2 * w, DECK, DECK + 2.28))
        for i in range(len(bays) + 1):                                      # piers
            s = k * i
            m.wbox(wf, max(0.0, s - 0.35), min(wf.L, s + 0.35), -0.05, 0.28 if 0 < i < len(bays) else 0.0, DECK - 0.02, top, "tan", skip="KTB")
    for u in (-CU, CU):                                                     # corner piers, proud on both faces
        for v in (-CV, CV):
            m.box(u - 0.35, u + 0.35, v - 0.35, v + 0.35, DECK - 0.02, top, "tan", skip="TB")


def balcony(m):
    out, core = rect(PU, PV), rect(CU, CV)
    m.ring(out, core, DECK, "grey")
    m.ring(out, rect(LU - 0.3, LV - 0.3), SLAB, "soffit", up=False)
    t = 0.20
    for wf, gap in ((WF((-PU, -PV), (PU, -PV)), 0), (WF((PU, -PV), (PU, PV)), BW - 0.16), (WF((PU, PV), (-PU, PV)), 0), (WF((-PU, PV), (-PU, -PV)), SW)):
        mid = wf.L / 2
        for a, b in (((0.0, mid - gap), (mid + gap, wf.L)) if gap else ((0.0, wf.L),)):
            m.quad(wf, a, b, SLAB, RAILTOP, "tan")
            m.quad(WF(wf.P(b, 0, -t)[:2], wf.P(a, 0, -t)[:2]), t if b == wf.L else 0.0, (b - a) - (t if a == 0.0 else 0.0), DECK, RAILTOP, "tan")
            m.wbox(wf, a, b, -t - 0.03, 0.04, RAILTOP, RAILTOP + 0.06, "tan", skip="LR" if m.lod else "")
            m.joints(wf, frange(a, b, 3.0)[1:-1], SLAB, RAILTOP)
            for x, sg in ((a, -1), (b, 1)):
                if gap and 0.0 < x < wf.L:
                    d = wf.d3()
                    m.poly([wf.P(x, SLAB, 0), wf.P(x, SLAB, -t), wf.P(x, RAILTOP, -t), wf.P(x, RAILTOP, 0)], "tan", (d[0] * sg, d[1] * sg, 0))
        if gap:
            m.quad(wf, mid - gap, mid + gap, SLAB, DECK, "tan")
        m.quad(wf, 0.0, wf.L, SLAB - 0.02, SLAB + 0.06, "joint", 0.012)


def roof(m):
    a = rect(U, V)
    m.ring(a, rect(U - 0.42, V - 0.42), FASCIA, "tan", up=False)
    m.ring(rect(U - 0.42, V - 0.42), rect(CU - 0.3, CV - 0.3), SOFFIT, "soffit", up=False)
    for wf in (WF((-U, -V), (U, -V)), WF((U, -V), (U, V)), WF((U, V), (-U, V)), WF((-U, V), (-U, -V))):
        m.quad(wf, 0, wf.L, FASCIA, TOP, "tan")
        m.quad(WF(wf.P(wf.L, 0, -0.42)[:2], wf.P(0, 0, -0.42)[:2]), 0.42, wf.L - 0.42, FASCIA, SOFFIT, "tan")
        m.quad(WF(wf.P(wf.L, 0, -0.30)[:2], wf.P(0, 0, -0.30)[:2]), 0.30, wf.L - 0.30, ROOF, TOP, "roof")
        m.wbox(wf, -0.05, wf.L + 0.05, -0.32, 0.05, TOP, TOP + 0.09, "cap", skip="LR")
        k = wf.L / round(wf.L / 3.0)
        m.joints(wf, [k * i for i in range(1, int(round(wf.L / k)))], FASCIA, TOP)
    if not m.lod:                                                           # beams under the overhang, on the pier lines
        for wf, n in ((S, 7), (E, 9), (N, 7), (W, 9)):
            for i in range(n + 1):
                s = wf.L * i / n
                m.wbox(wf, s - 0.2, s + 0.2, 0.0, 2.75, SOFFIT - 0.22, SOFFIT + 0.02, "tan", skip="KTF")
    u, v = U - 0.3, V - 0.3
    m.poly([(-u, -v, ROOF), (u, -v, ROOF), (u, v, ROOF), (-u, v, ROOF)], "grey", (0, 0, 1))
    # screen fence round the machines: a rectangle with square corners standing out (NAIP picture, lidar 10.5 m)
    p = [(-10.4, -8.6), (-11.4, -8.6), (-11.4, -12.2), (-7.4, -12.2), (-7.4, -11.4), (6.6, -11.4), (6.6, -12.2), (10.8, -12.2), (10.8, -7.0),
         (9.6, -7.0), (9.6, 8.2), (11.0, 8.2), (11.0, 14.2), (5.8, 14.2), (5.8, 13.4), (-7.0, 13.4), (-7.0, 14.2), (-11.6, 14.2), (-11.6, 8.8), (-10.4, 8.8)]
    for a, b in zip(p, p[1:] + p[:1]):
        wf = WF(a, b)
        m.wbox(wf, 0, wf.L, -0.10, 0.0, ROOF - 0.02, ROOF + 1.6, "screen", skip="B")
        if not m.lod:
            m.joints(wf, frange(0, wf.L, 1.2)[1:-1], ROOF, ROOF + 1.6, 0.0)
    for u0, u1, v0, v1, h in ((-9.8, -6.6, 8.0, 11.6, 1.7), (-9.6, -5.4, -11.2, -7.4, 1.65), (5.6, 9.4, -10.6, -6.4, 1.7), (-2.8, 1.8, 10.6, 12.8, 1.5),
                              (-1.4, 0.6, -5.6, 10.0, 1.62), (3.6, 5.6, 2.4, 5.0, 1.0)):
        m.box(u0, u1, v0, v1, ROOF - 0.02, ROOF + h, "unit", skip="B")


def lower_floor(m):
    s, e, n, w = WF((-LU, -LV), (LU, -LV)), WF((LU, -LV), (LU, LV)), WF((LU, LV), (-LU, LV)), WF((-LU, LV), (-LU, -LV))
    for wf in (s, e, n, w):
        m.quad(wf, 0, wf.L, BOT, SLAB + 0.02, "ribs")
    # strip windows under the slab where the ground is low enough, steel doors, the loading dock on the Joe West side
    for wf, spans in ((s, ((6.0, 16.0), (20.0, 32.0))), (n, ((4.0, 14.0), (18.0, 28.0))), (e, ((3.0, 12.0), (14.0, 22.0)))):
        for a, b in spans:
            m.glazing(wf, a, b, 2.35, 3.35, 1.5, out=0.03, d=0.08)
    g = {"e": -0.75, "s": 0.12, "n": 0.05}
    for wf, x, z, name in ((e, 24.0, g["e"], "service door, Joe West side"), (e, 38.6, g["e"], None), (s, LU - 14.45, 0.14, "side door under the white roof"), (n, 16.0, g["n"], None)):
        m.door_pair(wf, x, z, 2.1, 0.92, out=0.02, glass=False)
        if name and not m.lod:
            p = wf.P(x, 0)
            DOORS.append((name, p[0], p[1], 59 if wf is e else 149, 1.84, z, z + 2.1))
    d0, d1 = LV + 7.4, LV + 10.6                                            # dock: raised slab 1 m above the yard
    m.wbox(e, d0, d1, 0.0, 9.6, BOT, 0.42, "grey", skip="KB")
    m.wbox(e, d0 + 0.2, d1 - 0.2, 0.0, 0.06, 0.42, 3.3, "door_metal", skip="KB")
    if not m.lod:
        m.hjoints(e, d0 + 0.2, d1 - 0.2, [0.42 + 0.24 * i for i in range(1, 12)], 0.06, w=0.02)
        z = 0.42
        q = lambda x, o: (*e.P(x, 0, o)[:2], z)  # noqa: E731
        m.rail(q(d0 + 0.08, 3.4), q(d0 + 0.08, 9.5), bars=2)
        m.rail(q(d1 - 0.08, 0.2), q(d1 - 0.08, 9.5), bars=2)


def south_canopy(m):
    """White ribbed roof over the way in at the south-west (city photo 2026; lidar 2.6 m at the wall, 3.0 m outside)."""
    u0, u1, v0, v1 = -15.8, -13.1, -33.2, -LV
    zt = lambda v: 2.62 + (v1 - v) / (v1 - v0) * 0.42  # noqa: E731
    top = [(u0, v0, zt(v0)), (u1, v0, zt(v0)), (u1, v1, zt(v1)), (u0, v1, zt(v1))]
    m.poly(top, "white", (0, 0, 1))
    m.poly([(p[0], p[1], p[2] - 0.12) for p in top], "white", (0, 0, -1))
    for i in (0, 1, 3):
        p, q = top[i], top[(i + 1) % 4]
        m.poly([(*p[:2], p[2] - 0.12), (*q[:2], q[2] - 0.12), q, p], "white", ((0, -1, 0), (1, 0, 0), None, (-1, 0, 0))[i])
    for v in () if m.lod else frange(v0, v1, 0.4)[1:-1]:
        m.beam((u0 + 0.02, v, zt(v) + 0.02), (u1 - 0.02, v, zt(v) + 0.02), 0.05, 0.05, "white", caps=False)
    for u in (u0 + 0.1, u1 - 0.1):
        for v in (v0 + 0.15, v0 + 2.7):
            m.box(u - 0.05, u + 0.05, v - 0.05, v + 0.05, -0.8, zt(v) - 0.1, "steel", skip="TB")


def stair(m):
    """8th Street stair: 5 risers, a landing, 11 risers, between solid concrete sides one metre above the steps."""
    wf = WF((0.0, SW), (0.0, -SW))                                          # outside on the right: -u
    L = wf.L
    for u_top, z0, z1, n, run in ((FL_U[3], MID, DECK, 11, None), (FL_U[1], FOOT, MID, 5, None)):
        u_foot = FL_U[2] if n == 11 else FL_U[0]
        w = WF((u_top, SW), (u_top, -SW))
        run = (u_top - u_foot) / (n - 1)
        if m.lod:
            m.poly([(u_top, SW, z1), (u_top, -SW, z1), (u_foot, -SW, z0), (u_foot, SW, z0)], "grey", (0, 0, 1))
        else:
            m.stairs(w, 0, L, z0, z1, n, run, "grey", sides=False)
            for i in range(n - 1):                                          # dark nosing lines
                m.quad(w, 0, L, z1 - (z1 - z0) / n * i - 0.045, z1 - (z1 - z0) / n * i, "joint", run * i + 0.006)
    m.poly([(FL_U[2], -SW, MID), (FL_U[1], -SW, MID), (FL_U[1], SW, MID), (FL_U[2], SW, MID)], "grey", (0, 0, 1))
    m.poly([(FL_U[3], -SW, DECK), (-PU, -SW, DECK), (-PU, SW, DECK), (FL_U[3], SW, DECK)], "grey", (0, 0, 1))
    line = [(-29.3, FOOT + 0.95), (FL_U[1], MID + 0.98), (FL_U[2] - 0.1, MID + 0.98), (FL_U[3], RAILTOP), (-PU, RAILTOP)]
    t = 0.36
    for v0, v1 in ((SW, SW + t), (-SW - t, -SW)):
        for (a, za), (b, zb) in zip(line[:-1], line[1:]):
            m.poly([(a, v0, BOT), (b, v0, BOT), (b, v0, zb), (a, v0, za)], "tan", (0, -1, 0))
            m.poly([(a, v1, BOT), (b, v1, BOT), (b, v1, zb), (a, v1, za)], "tan", (0, 1, 0))
            m.poly([(a, v0, za), (b, v0, zb), (b, v1, zb), (a, v1, za)], "tan", (0, 0, 1))
        a, za = line[0]
        m.poly([(a, v0, BOT), (a, v1, BOT), (a, v1, za), (a, v0, za)], "tan", (-1, 0, 0))
    m.poly([(-PU + 0.0, -SW - t, BOT), (-PU, SW + t, BOT), (-PU, SW + t, SLAB), (-PU, -SW - t, SLAB)], "tan", (1, 0, 0))
    for v in (-SW + 0.10, 0.0, SW - 0.10):                                  # handrails
        for a, za, b, zb in ((FL_U[0], FOOT + 0.17, FL_U[1], MID), (FL_U[2], MID + 0.16, FL_U[3], DECK)):
            m.rail((a, v, za), (b, v, zb), 0.90, 1.6, r=0.042)


def sign(m):
    """Plain letters on the lintel over the public doors."""
    m.text(lambda x, y, o: W.P(W.L / 2 + x, 7.37 + y, 0.05 + o), "DINING COMMONS", 0.24, "sign", thick=0.03, spacing=1.15)


def build(m):
    dining_floor(m)
    balcony(m)
    roof(m)
    lower_floor(m)
    south_canopy(m)
    stair(m)
    sign(m)


def bridge(m, u0, dz):
    """Covered walk to Joe West Hall: open deck, thin rails, a narrower blue vaulted roof on paired posts. Own GLB, origin at its own anchor."""
    a, b = PU - u0, BE - u0
    z = lambda q: q + dz  # noqa: E731
    m.box(a, b, -BW, BW, z(SLAB), z(DECK), "tan", skip="TBW")
    m.poly([(a, -BW, z(DECK)), (b, -BW, z(DECK)), (b, BW, z(DECK)), (a, BW, z(DECK))], "grey", (0, 0, 1))
    m.poly([(a, -BW, z(SLAB)), (b, -BW, z(SLAB)), (b, BW, z(SLAB)), (a, BW, z(SLAB))], "soffit", (0, 0, -1))
    for u in (25.2 - u0, 30.2 - u0):
        m.box(u - 0.3, u + 0.3, -1.9, 1.9, z(BOT), z(SLAB) + 0.01, "tan", skip="TB")
    n = 4 if m.lod else 10                                                  # shallow blue vault (city photo 2026, lidar 6.8 to 7.0 m)
    arc = [(-1.95 + 3.5 * i / n, z(6.72) + 0.30 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for (v0, z0), (v1, z1) in zip(arc, arc[1:]):
        m.poly([(a, v0, z0), (b, v0, z0), (b, v1, z1), (a, v1, z1)], "vault", (0, 0, 1))
        m.poly([(a, v0, z0 - 0.05), (b, v0, z0 - 0.05), (b, v1, z1 - 0.05), (a, v1, z1 - 0.05)], "vault", (0, 0, -1))
    for v in (-1.95, 1.55):
        m.box(a, b, v - 0.06, v + 0.06, z(6.60), z(6.74), "steel")
    for u in () if m.lod else (22.2, 25.2, 28.2, 31.2, 33.7):
        m.box(u - u0 - 0.05, u - u0 + 0.05, -1.95, 1.55, z(6.60), z(6.70), "steel", skip="SN")
    for u in (22.2, 25.2, 28.2, 31.2, 33.7):
        for v in (-1.8, 1.4):
            m.box(u - u0 - 0.06, u - u0 + 0.06, v - 0.06, v + 0.06, z(DECK) - 0.01, z(6.62), "steel", skip="TB")
    for v in (-BW + 0.08, BW - 0.08):
        m.rail((a + 0.05, v, z(DECK)), (b - 0.05, v, z(DECK)), 1.05, 1.6, pickets=0.13)


# ------------------------------------------------------------------------------------------------- where players stand
def box_ring(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def structure():
    """Floors, walls and solid blocks in the grid; build.py turns them into world metres."""
    floors = [("balcony", box_ring(-PU, PU, -PV, PV), DECK, None, None),
              ("stair head", box_ring(FL_U[3], -PU, -SW, SW), DECK, None, None),
              ("upper flight", box_ring(FL_U[2], FL_U[3], -SW, SW), None, (FL_U[2], MID + 0.05, FL_U[3], DECK), (DECK - MID) / 11),
              ("stair landing", box_ring(FL_U[1], FL_U[2], -SW, SW), MID, None, None),
              ("lower flight", box_ring(FL_U[0], FL_U[1], -SW, SW), None, (FL_U[0], FOOT + 0.05, FL_U[1], MID), (MID - FOOT) / 5)]
    hi = RAILTOP + 0.06
    p = PV - 0.1
    q = PU - 0.1
    walls = [((-q, -p), (q, -p), SLAB, hi), ((q, -p), (q, -BW + 0.2), SLAB, hi), ((q, BW - 0.2), (q, p), SLAB, hi), ((q, p), (-q, p), SLAB, hi),
             ((-q, p), (-q, SW), SLAB, hi), ((-q, -SW), (-q, -p), SLAB, hi)]
    for v in (SW + 0.18, -SW - 0.18):
        for a, b, z in ((-29.3, -28.3, 2.4), (-28.3, FL_U[2], 3.18), (FL_U[2], -24.0, 4.0), (-24.0, -PU, hi)):
            walls.append(((a, v), (b, v), BOT, z))
    for v in (-SW, SW):
        walls.append(((-PU, 0.0), (-PU, v), BOT, SLAB))                    # closed below the stair head
    blocks = [(box_ring(-LU, LU, -LV, LV), BOT, SLAB), (box_ring(-CU - 0.25, CU + 0.25, -CV - 0.25, CV + 0.25), SLAB, SOFFIT),
              (box_ring(LU, LU + 9.6, 7.4, 10.6), BOT, 1.5), (box_ring(-U, U, -V, V), FASCIA, TOP)]
    blocks.append((box_ring(FL_U[2] + 0.1, -PU, -SW, SW), BOT, MID - 0.1))                       # nobody under the upper flight
    blocks += [(box_ring(u - 0.07, u + 0.07, v - 0.07, v + 0.07), BOT, 2.9) for u in (-15.7, -13.2) for v in (-33.05, -30.5)]  # canopy posts
    return floors, walls, blocks


def bridge_structure():
    floors = [("bridge deck", box_ring(PU, BE + 0.1, -BW, BW), DECK, None, None)]
    walls = [((PU, v), (BE, v), SLAB, RAILTOP + 0.05) for v in (-BW + 0.08, BW - 0.08)]
    blocks = [(box_ring(u - 0.3, u + 0.3, -1.9, 1.9), BOT, SLAB) for u in (25.2, 30.2)]
    return floors, walls, blocks


def collision():
    return [box_ring(-LU, LU, -LV, LV), box_ring(LU, LU + 9.6, 7.4, 10.6)]
