"""Floor 1: the public spine from the street corner to the campus doors, and the open rooms on both sides of it.
Spine, columns, atrium, desks and entrance halls follow photos. Which room lies where beside the spine is a guess."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, along, frame_bar, glazing, wall
from . import common as C, doors, facts as F
from .common import CEILING, SASH, T_CREAM, WHITE

TOP = F.H["2"] - F.SLAB                  # 4.8: ceiling of the rooms
LOW = 3.75                               # ceiling of the passage to the campus doors [photo: a glass bulkhead closes the difference]
LOBBY_TOP = F.H["3"] - 1.3               # 8.65: ceiling of the street lobby [out]
H1 = F.H["1"]
G = F.ground_h
SW, NE = F.SW, F.NE
W_E, E_W = -14.1, 24.9                   # where the zones west | atrium | east meet

# the outline as one walks it: without the closed corner pier in the north
RING = [p for p in F.OUTLINE["1"] if not (p[0] < -43.72 and p[1] > 18)]
LOBBY = [(-36.94, -7.73), (-48.86, -2.07), (-47.53, 0.73), (-50.33, 2.06), (-42.85, 17.83), (-36.9, 17.8)]
CAFE = (-36.33, -26.17, -24.6, -13.2)
VOID = rect(F.VOID_W, SW, F.VOID_E, NE)
PASS = (15.85, 42.7)                     # the low passage, along u
WALL_N = 17.8                            # front of the children's room
SERVICES = (2.0, -16.3, 19.0, -12.6)     # closed rooms behind the services counter
CIRC = (20.4, 12.4, 28.6, 14.2)          # wall behind the circulation counter
BREAKS = [u for u, _ in F.SLOPES]


def build(B, stairs):
    walk(B)
    B.zone("west", ["atrium", "stairs", "f2"], first=True)
    west(B)
    B.zone("atrium")
    middle(B)
    B.zone("east", ["atrium", "stairs", "f2"], first=True)
    east(B)
    for zone, lo, hi in (("west", -60, W_E), ("atrium", W_E, E_W), ("east", E_W, 70)):
        B.zone(zone)
        finishes(B, lo, hi)


def strip(ring, lo, hi):
    """The part of any outline between u = lo and u = hi."""
    r = C.clip(ring, 1, 0, lo, less=False) if min(p[0] for p in ring) < lo else ring
    return C.clip(r, 1, 0, hi) if r and max(p[0] for p in r) > hi else r


def walk(B):
    """The floor one stands on. It falls a few centimetres to each entrance, so it is written as strips along the spine."""
    us = [-70, *BREAKS, 70]
    cafe = rect(*CAFE)
    for i, (a, b) in enumerate(zip(us, us[1:])):
        r = strip(RING, a, b)
        holes = [cafe] if a < CAFE[2] and b > CAFE[0] else None
        ha, hb = G(a), G(b)
        if abs(ha - hb) < 1e-6:
            B.walk("1.spine%d" % i, r, ha, holes=holes)
        else:
            B.walk("1.spine%d" % i, r, slope=(a, 0, ha, b, 0, hb), holes=holes)
    B.walk("1.cafe.a", rect(CAFE[0], CAFE[1], -30, CAFE[3]), slope=(-36.2, -20, F.CAFE_H, -30, -20, H1))
    B.walk("1.cafe.b", rect(-30, CAFE[1], CAFE[2], CAFE[3]), H1)


def cafe_h(u, v=0):
    return F.CAFE_H + (H1 - F.CAFE_H) * min(1, max(0, (u + 36.2) / 6.2))


def finishes(B, lo, hi):
    """Floors and ceilings of one zone."""
    m = B.m
    r = strip(RING, lo, hi)
    us = [u for u in BREAKS if lo < u < hi]
    g = lambda u, v: G(u)
    soft = []                                               # carpeted rooms: (ring, surface)
    if lo < -40:
        soft.append((rect(-44.5, WALL_N, W_E, 41.4), C.BLUECARPET))
        soft.append((rect(*CAFE), None))
    elif hi < 40:
        soft.append((rect(W_E, WALL_N, 4.2, 28.4), C.BLUECARPET))
        soft.append((rect(W_E, -40, E_W, SERVICES[1]), C.CARPET))
    else:
        soft.append((rect(E_W, -27, 58.3, -8.2), C.CARPET))
    C.terrazzo(m, r, g, holes=[s for s, _ in soft], extra=us)
    for s, surf in soft:
        if surf:
            q = intersect(r, s)
            for p in q:
                C.level(m, p, g, surf, extra=us)
    # ceilings
    holes = [VOID, C.stair_hole(), rect(PASS[0], SW, PASS[1], NE), esc_hole(B)]
    c = strip(CEIL_RING, lo, hi)
    C.level(m, c, TOP, CEILING, up=False, holes=[h for h in holes if h])


CEIL_RING = [(-36.9, -7.75), (-36.28, -11.92), (-36.33, -26.17), (-7.36, -26.17), (4.5, -31.8), (21.08, -39.76), (27.6, -26.1), (48.43, -26.36), (58.24, -5.35), (42.7, -5.42),
             (42.7, 2.89), (42.95, 10), (40.2, 16.2), (39.15, 21.2), (38.8, 23.865), (15.22, 23.94), (15.21, 16.07), (4.14, 16.06), (4.1, 23.32), (-7.34, 28.35), (-35.85, 41.35),
             (-36.464, 40.005), (-33.281, 38.551), (-40.532, 22.679), (-43.7, 24.1), (-42.85, 17.83), (-36.9, 17.8)]


def intersect(ring, box):
    """An outline cut to an upright box, as a list of rings."""
    r = ring
    for nx, ny, d in ((1, 0, max(p[0] for p in box)), (-1, 0, -min(p[0] for p in box)), (0, 1, max(p[1] for p in box)), (0, -1, -min(p[1] for p in box))):
        if not r:
            return []
        r = C.clip(r, nx, ny, d)
    return [r] if r else []


def esc_hole(B):
    from . import atrium
    return atrium.esc_opening("2")


def glass_wall(B, a, b, z0, z1, gaps=(), surf=C.PALEGLASS, step=1.2, back=True):
    """The pale glass panels that line the passage: upright panes with slim steel joints, opaque. Seen from the right of a -> b."""
    m = B.m
    d, n, L = along(a, b)
    P = lambda s, o=0.0: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
    x = 0.0
    spans = []
    for g0, g1 in sorted(gaps):
        spans.append((x, g0))
        x = g1
    spans.append((x, L))
    for s0, s1 in spans:
        if s1 - s0 < 0.05:
            continue
        k = max(1, round((s1 - s0) / step))
        for i in range(k):
            p, q = s0 + (s1 - s0) * i / k, s0 + (s1 - s0) * (i + 1) / k
            m.upright(P(p + 0.012), P(q - 0.012), z0 + 0.12, z1, surf)
        m.upright(P(s0, 0.02), P(s1, 0.02), z0, z1, ("satin", "#6f7778"))
        if back:
            m.upright(P(s1, 0.14), P(s0, 0.14), z0, z1, WHITE)
        for s, w in ((s0, 0), (s1, 1)):
            c = [P(s), P(s, 0.14)]
            m.upright(*(c if w else c[::-1]), z0, z1, SASH)
        B.stop(P(s0), P(s1), z0 - 0.3, z1)
        B.stop(P(s0, 0.14), P(s1, 0.14), z0 - 0.3, z1)


# ------------------------------------------------------------------------------------------------------------- west
def west(B):
    m = B.m
    B.on("1")
    H = lambda u: G(u)
    city = lambda p, q: max(p[0], q[0]) < -36.5 and max(p[1], q[1]) < 18.2 and min(p[1], q[1]) > -8.0
    west_ = lambda p, q: (p[0] + q[0]) / 2 < W_E and not city(p, q)
    cafe = lambda p, q: (p[0] + q[0]) / 2 < CAFE[2] and max(p[1], q[1]) < -11
    op = doors.openings()
    C.perimeter(B, "1", RING, F.CITY_H, LOBBY_TOP, open_at=op, only=city, base=None, step=1.9)
    C.perimeter(B, "1", RING, F.CAFE_H, TOP, open_at=op, only=lambda p, q: cafe(p, q))
    C.perimeter(B, "1", RING, H1, TOP, open_at=op, only=lambda p, q: west_(p, q) and not cafe(p, q))
    # the street lobby: two storeys, a light ceiling, floor 2 looks into it
    C.level(m, LOBBY, LOBBY_TOP, CEILING, up=False)
    for a, b in ((LOBBY[-1], LOBBY[0]),):
        m.upright((a[0], a[1]), (b[0], b[1]), F.H["3"] - 1.32, LOBBY_TOP + 0.02, WHITE)
    m.upright((-42.85, 17.83), (-36.9, 17.8), TOP, LOBBY_TOP, WHITE)
    for i in range(4):
        u, v = -46.0 + 2.9 * i, -1.5 + 4.6 * i
        for du, dv in ((0, 0), (2.6, -1.3), (5.0, -2.6)):
            if u + du < -38:
                C.spot_lamp(B, u + du, v + dv, LOBBY_TOP, 3600, 3300, r=0.14)
    # the ledge over the doors
    for a, b in (((-42.85, 17.83), (-50.33, 2.06)), ((-48.86, -2.07), (-36.94, -7.73))):
        d, n, L = along(a, b)
        P = lambda s, o: (a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o)
        frame_bar(m, P, 0.4, L - 0.4, 2.2, 2.5, 0.05, 0.75, ("satin", "#c9cdcd"))
    # cafe
    u0, v0, u1, v1 = CAFE
    for x0, x1 in ((u0, -30), (-30, u1)):
        C.level(m, rect(x0, v0, x1, v1), cafe_h if x1 <= -30 else H1, ("tile", "#a9a59a"))
    glazing(B, (-24.6, v1), (u0 + 0.45, v1), H1 - 0.05, TOP, step=1.5, transoms=(H1 + 2.4,), frame=C.FRAME, gaps=[(4.8, 6.8, H1 + 2.4)])
    wall(B, (-24.6, -20.8), (-24.6, v1), H1, TOP, C.WARM, t=0.15, back=WHITE, base=C.BASE)
    # children's room behind a glass front
    d_ = F.CORES["d"]
    glazing(B, (d_[0], WALL_N), (-42.6, WALL_N), H1 - 0.05, TOP, step=1.45, transoms=(H1 + 2.4,), frame=C.FRAME)
    glazing(B, (W_E, WALL_N), (d_[2], WALL_N), H1 - 0.05, TOP, step=1.45, transoms=(H1 + 2.4,), frame=C.FRAME, gaps=[(5.2, 7.4, H1 + 2.4)])
    C.core(B, d_, H1, TOP, C.WARM, doors=(("S", 0.8, 1.0, "Restroom"), ("S", 2.6, 1.0, "Restroom")), name="d1")
    C.core(B, F.CORES["b"], H1, TOP, doors=(("E", 2.0, 1.0, "Staff"),), skip="S", name="b1")
    for u in F.COLS[:3]:
        for v in (F.ROW_SW, F.ROW_NE):
            C.wood_column(B, u, v, G(u) - 0.02, TOP, face=(0, 1 if v < 0 else -1))
        if u < -14.2:
            C.column(B, u, F.ROW_NE2, G(u) - 0.02, TOP)
    # light
    for v in (-2.9, 0.4):
        downs(B, (-35.5, v), (W_E, v), TOP, 1.6, every=3)
    for v in (5.6, 9.2, 12.0, 15.4):
        C.lamp_row(B, (-36.0, v), (W_E, v), TOP)
    for v in (-10.8, -7.6):
        C.lamp_row(B, (-35.5, v), (W_E, v), TOP)
    for v in (-23.6, -19.7, -15.8):
        C.lamp_row(B, (-35.6, v), (-25.4, v), TOP, k=3200)
    for v in (20.5, 24.5, 28.5, 32.5):
        a, b = {20.5: (-40.0, -31.6), 24.5: (-40.0, W_E), 28.5: (-37.0, W_E), 32.5: (-35.0, -18.5)}[v]
        C.lamp_row(B, (a, v), (b, v), TOP, k=3400)
    # rooms
    B.room("city_lobby", "lobby", LOBBY, -0.8, LOBBY_TOP, "Street lobby")
    B.room("cafe", "dining", rect(*CAFE), -0.9, TOP, "Cafe")
    B.room("children", "study", [p for p in intersect(RING, rect(-44.5, WALL_N, W_E, 42))[0]], -0.8, TOP, "Children's room")
    B.room("lounge", "lounge", rect(-36.9, NE, W_E + 1.6, WALL_N), -0.8, TOP, "New books")
    B.room("spine_west", "corridor", rect(-36.94, SW, W_E, NE), -0.8, TOP, "Promenade")
    B.room("pickup", "service", rect(-36.94, -26.17, W_E, SW), -0.8, TOP, "Holds and self-checkout")


def downs(B, a, b, h, step, every=2, lm=1300, k=3200):
    """Round downlights in a row; every so many also lights the room (stronger, for its neighbours)."""
    d, n, L = along(a, b)
    c = max(1, round(L / step))
    for i in range(c):
        s = L * (i + 0.5) / c
        C.spot_lamp(B, a[0] + d[0] * s, a[1] + d[1] * s, h, lm * every, k, light=i % every == every // 2)


# ----------------------------------------------------------------------------------------------------------- middle
def middle(B):
    m = B.m
    B.on("1")
    mine = lambda p, q: W_E < (p[0] + q[0]) / 2 < E_W
    C.perimeter(B, "1", RING, H1, TOP, only=mine)
    for u in F.COLS[3:6]:
        for v in (F.ROW_SW, F.ROW_NE):
            C.wood_column(B, u, v, H1, F.H["2"] - 0.9 if u < 16 else TOP, face=(0, 1 if v < 0 else -1))
    for u in (-4.3,):
        C.column(B, u, F.ROW_SW2, H1, TOP)
        C.column(B, u, F.ROW_NE2, H1, TOP)
    # closed rooms behind the services counter, the wall behind the circulation counter, the back wall in the north
    C.core(B, SERVICES, H1, TOP, C.WARM, doors=(("N", 1.2, 1.0, "Staff"), ("W", 1.4, 1.0, "Staff")), name="s1")
    C.core(B, CIRC, H1, TOP, C.VENEER, name="w1", base=None)
    C.core(B, F.CORES["c"], H1, TOP, doors=(("S", 2.0, 1.0, "Restroom"), ("S", 5.2, 1.0, "Restroom")), skip="N", name="c1")  # its back would stand in front of the block wall outside
    wall(B, (W_E, 32), (W_E, WALL_N + 0.15), H1, TOP, WHITE, t=0.15, base=C.BASE)      # the children's room ends here
    wall(B, (W_E, WALL_N), (4.2, WALL_N), H1, TOP, WHITE, [Gap(15.6, 16.6, H1, H1 + 2.14)], t=0.15, back=C.WARM, base=C.BASE)
    from ..kit.parts import door_shut
    door_shut(B, "n1.staff", (W_E + 15.6, WALL_N), (W_E + 16.6, WALL_N), H1, 2.14, "closed", name="Staff", surf=("oak", "#d9a877"))
    # the low passage towards the campus doors begins with a glass bulkhead
    m.upright((PASS[0], NE), (PASS[0], SW), LOW, TOP + 0.02, WHITE)
    m.upright((F.VOID_E + 0.1, NE), (F.VOID_E + 0.1, SW), LOW + 0.05, F.H["2"] - 0.98, "glass")
    frame_bar(m, lambda s, o: (F.VOID_E + 0.1 + o, NE - s), 0, NE - SW, LOW, LOW + 0.06, -0.04, 0.04, C.STEEL)
    C.level(m, rect(PASS[0], SW, E_W, NE), LOW, CEILING, up=False)
    for a, b in (((PASS[0], NE), (E_W, NE)), ((E_W, SW), (PASS[0], SW))):
        n = along(a, b)[1]
        m.upright((b[0] + n[0] * 0.14, b[1] + n[1] * 0.14), (a[0] + n[0] * 0.14, a[1] + n[1] * 0.14), LOW - 0.02, TOP, WHITE)
        m.face([(a[0], a[1], LOW), (b[0], b[1], LOW), (b[0] + n[0] * 0.14, b[1] + n[1] * 0.14, LOW), (a[0] + n[0] * 0.14, a[1] + n[1] * 0.14, LOW)][::-1], WHITE)
    # light
    for v in (-4.3, -3.1, 0.55, 1.75):
        downs(B, (PASS[0] + 0.4, v), (E_W + 0.1, v), LOW, 1.25, every=4, lm=800)
    for v in (-2.9, 0.4):
        downs(B, (W_E, v), (F.VOID_W - 0.6, v), TOP, 1.6, every=3)
    for v in (-10.2, -7.4):
        C.lamp_row(B, (W_E, v), (E_W, v), TOP)
    for v in (-24.2, -20.2):
        C.lamp_row(B, (-17.8 if v < -21 else W_E, v), (E_W, v), TOP, k=3500)
    for v, a, b in ((-28.3, -2.0, 25.5), (-32.0, 6.0, 23.8), (-35.6, 13.5, 22.0)):
        C.lamp_row(B, (a, v), (b, v), TOP, k=3500)
    C.lamp_row(B, (-13.4, 8.9), (3.4, 8.9), TOP)
    C.lamp_row(B, (-13.4, 5.6), (3.0, 5.6), TOP)
    C.lamp_row(B, (4.2, 9.0), (16.6, 9.0), TOP)               # along the lift wall [photo]
    C.lamp_row(B, (-4.6, 13.0), (3.0, 13.0), TOP)
    C.lamp_row(B, (19.8, 15.8), (28.4, 15.8), TOP)
    C.lamp_row(B, (17.4, 16.8), (17.4, 23.2), TOP)
    for v in (5.6, 9.0, 11.8):
        C.lamp_row(B, (17.2 if v < 10 else 19.4, v), (E_W, v), TOP)
    # rooms
    B.room("atrium", "atrium", VOID, -0.8, F.H["5"] - F.SLAB, "Atrium")
    B.room("atrium_top", "atrium", rect(F.VOID_M, SW, F.VOID_E, NE), F.H["5"] - F.SLAB, F.SKY["from"], "Atrium", level="5")
    B.room("spine_mid", "corridor", rect(W_E, SW, E_W, NE), -0.8, TOP, "Promenade")
    B.room("escalators", "corridor", rect(3.0, NE, 17.2, 10.0), -0.8, TOP, "Escalators and lifts")
    B.room("stair_hall", "corridor", rect(W_E - 3, NE, 4.2, WALL_N), -0.8, TOP, "Stair hall")
    B.room("circulation", "service", rect(17.2, NE, E_W, 17.4), -0.8, TOP, "Circulation")
    B.room("alcove", "corridor", rect(15.3, 16.0, 19.7, 23.8), -0.8, TOP, "Corridor")
    B.room("services", "service", rect(W_E, SERVICES[1], E_W + 6, SW), -0.8, TOP, "University library services")
    B.room("periodicals", "study", intersect(RING, rect(W_E - 4.5, -41, E_W, SERVICES[1]))[0], -0.8, TOP, "Periodicals")


# ------------------------------------------------------------------------------------------------------------- east
def east(B):
    m = B.m
    B.on("1")
    op = doors.openings()
    store = lambda p, q: min(p[0], q[0]) > 38.5 and min(p[1], q[1]) > 3.0
    entry = lambda p, q: min(p[0], q[0]) > 42.0 and -5.6 < min(p[1], q[1]) and max(p[1], q[1]) < 3.6 and not (p[0] > 57 or q[0] > 57)
    rest = lambda p, q: (p[0] + q[0]) / 2 > E_W and not store(p, q) and not entry(p, q)
    head = 3.22
    C.perimeter(B, "1", RING, F.CAMPUS_H, head, open_at=op, only=store, base=None)
    C.perimeter(B, "1", RING, F.CAMPUS_H, head, open_at=op, only=entry, base=None, step=1.0)
    C.perimeter(B, "1", RING, F.CAMPUS_H, TOP, only=rest)
    r = [p for p in RING if store(p, p) or p == (42.17, 3.38)]
    for a, b in zip(r, r[1:]):
        m.upright((b[0] - 0.1, b[1]), (a[0] - 0.1, a[1]), head - 0.02, TOP, WHITE)
    # the entrance hall under the glass pyramid
    pa, pb, pc = F.X["openings"]["campusLobby"]["roof"]["plane"]
    hp = lambda u, v: pa * u + pb * v + pc - 0.12
    L_ = [(42.7, SW), (49.35, SW), (47.91, -2.36), (42.17, 3.38), (42.7, 2.89)]
    front = [(49.35, SW), (47.91, -2.36), (42.17, 3.38)]
    m.face([(*p, hp(*p)) for p in reversed(L_[:4])], "glass_sky")
    for a, b in zip(front, front[1:]):
        m.face([(b[0], b[1], head - 0.05), (a[0], a[1], head - 0.05), (*a, hp(*a)), (*b, hp(*b))], WHITE)
    for i in range(6):                                      # steel bars under the glass
        t = i / 5
        a, b = (42.7, NE - (NE - SW) * t), (front[1][0] + (front[2][0] - front[1][0]) * (1 - t), front[1][1] + (front[2][1] - front[1][1]) * (1 - t))
        m.bar((*a, hp(*a) - 0.05), (*b, hp(*b) - 0.05), 0.06, 0.1, C.STEEL)
    m.upright((42.7, 2.89), (42.7, SW), LOW, F.H["2"] - 0.2, WHITE)
    m.upright((57.9, SW - 0.02), (42.7, SW - 0.02), TOP - 0.02, TOP, WHITE)
    c = (45.0, -2.0)
    B.window((c[0] + 0.7, c[1] + 0.7, hp(*c) + 1.2), (-0.5, -0.5, -0.7), 1.0, 1.0, 26 * 0.55)
    # the passage: low ceiling full of small lamps, pale glass on both sides
    C.level(m, rect(E_W, SW, PASS[1], NE), LOW, CEILING, up=False)
    g0, g1 = 25.5, 36.2
    glass_wall(B, (g1, NE), (g0, NE), H1 - 0.02, LOW, back=True)
    glass_wall(B, (g0, SW), (g1, SW), H1 - 0.02, LOW, back=True)
    for a, b in (((E_W, NE), (PASS[1], NE)), ((PASS[1], SW), (E_W, SW))):
        d, n, L = along(a, b)
        m.upright((b[0] + n[0] * 0.14, b[1] + n[1] * 0.14), (a[0] + n[0] * 0.14, a[1] + n[1] * 0.14), LOW - 0.02, TOP, WHITE)
        m.face([(a[0], a[1], LOW), (b[0], b[1], LOW), (b[0] + n[0] * 0.14, b[1] + n[1] * 0.14, LOW), (a[0] + n[0] * 0.14, a[1] + n[1] * 0.14, LOW)][::-1], WHITE)
    for v in (-4.3, -3.1, 0.55, 1.75):
        downs(B, (E_W + 0.3, v), (42.2, v), LOW, 1.25, every=4, lm=800)
    glazing(B, (49.1, SW), (42.7, SW), F.CAMPUS_H, LOW, step=1.6, frame=C.FRAME)
    m.upright((49.1, SW), (42.7, SW), LOW, hp(42.7, SW), WHITE)
    for u in F.COLS[6:]:
        for v in (F.ROW_SW, F.ROW_NE):
            C.wood_column(B, u, v, G(u) - 0.02, TOP, face=None)
        if u > 30:
            C.column(B, u, F.ROW_SW2, G(u) - 0.02, TOP)
            C.column(B, u, F.ROW_NE2, G(u) - 0.02, TOP)
    C.column(B, 44.7, F.ROW_SW2, G(44) - 0.02, TOP)
    C.core(B, F.CORES["a"], H1, TOP, doors=(("N", 1.2, 1.0, "Staff"), ("E", 3.0, 1.0, "Staff")), name="a1")
    # light
    for v in (-24.0, -20.0, -13.8, -10.0, -7.2):
        a, b = {-24.0: (33.8, 48.0), -20.0: (33.8, 50.0), -13.8: (E_W, 53.5), -10.0: (E_W, 55.2), -7.2: (E_W, 56.4)}[v]
        C.lamp_row(B, (a, v), (b, v), TOP)
    for v in (5.6, 9.2, 15.6, 19.6, 22.2):
        a, b = {5.6: (E_W, 42.0), 9.2: (E_W, 42.4), 15.6: (29.2, 39.8), 19.6: (29.2, 38.8), 22.2: (29.2, 38.2)}[v]
        C.lamp_row(B, (a, v), (b, v), TOP)
    # rooms
    B.room("campus_lobby", "lobby", L_[:4] + [(42.17, 2.89), (36.2, 2.89), (36.2, SW)], -0.8, 9.9, "Campus lobby")
    B.room("passage", "corridor", rect(E_W, SW, 36.2, NE), -0.8, LOW, "Promenade")
    B.room("commons", "study", intersect(RING, rect(E_W, -27, 59, SW))[0], -0.8, TOP, "Computer commons")
    B.room("browsing", "study", intersect(RING, rect(E_W - 6, NE, 44, 24))[0], -0.8, TOP, "Browsing library")
