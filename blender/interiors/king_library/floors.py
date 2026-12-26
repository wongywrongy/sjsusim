"""Floors 2 to 8. One parametric floor, told by PLAN what stands where. The atrium side follows photos; positions in the slabs
are a guess (facts.APPROXIMATE), made of what the photos show: ranges at right angles to the windows, carrels under the light
shelf, a main aisle with a darker runner, white-topped carrels behind the atrium's bands."""
import math

from ..kit.mesh import ccw, rect
from ..kit.parts import Gap, along, door_shut, frame_bar, glazing, wall
from . import atrium, common as C, facts as F
from .common import CARPET, CEILING, CHERRY, RUNNER, STEEL, WHITE
from .ground import intersect

SW, NE = F.SW, F.NE
FLOOR2 = [(-36.28, -11.92), (-36.33, -26.17), (-7.36, -26.17), (4.5, -31.8), (21.08, -39.76), (27.6, -26.1), (48.43, -26.36), (58.24, -5.35), (42.7, -5.42), (42.7, 2.89), (42.84, 2.89),
          (52.9, 23.82), (15.22, 23.94), (15.21, 16.07), (4.14, 16.06), (4.1, 23.32), (-7.34, 28.35), (-35.85, 41.35), (-36.464, 40.005), (-43.7, 24.13), (-42.85, 17.83), (-36.9, 17.8), (-36.9, -7.73)]

# What stands where. Areas are listed in AREAS below.
PLAN = {
    "2": dict(sw="reference", sm="study", se="stacks", nw="reference", ne="study", mid="lounge", end="tables", north="study", south="lounge"),
    "3": dict(sw="stacks", sm="stacks", se="stacks", nw="stacks", ne="rooms", mid="lounge", end="tables", north="stacks", south="study"),
    "4": dict(sw="study", sm="study", se="study", nw="stacks", ne="rooms", mid="study", end="tables", north="study", south="study"),
    "5": dict(sw="stacks", sm="study", se="stacks", nw="closed", ne="study", mid="corridor", end="tables"),
    "6": dict(sw="stacks", sm="stacks", se="stacks", nw="stacks", ne="rooms", mid="study"),
    "7": dict(sw="stacks", sm="stacks", se="stacks", nw="stacks", ne="rooms", mid="study"),
    "8": dict(sw="stacks", sm="stacks", se="stacks", nw="stacks", ne="rooms", mid="reading"),
}
# Lamp rows (v, from u, to u) beyond the two slabs: the street wings of floors 2 to 4, the corner block of 3 and 4, the glass bumps above.
WINGS = {True: [(-28.4, -1.2, 25.4), (-32.0, 6.6, 23.6), (-35.6, 14.0, 21.9), (25.0, -8.0, -0.6), (26.4, -41.5, -9.0), (30.0, -40.0, -13.0), (33.6, -38.3, -20.8), (37.0, -36.8, -28.2)],
         False: [(-27.9, -2.4, 3.6), (25.6, -7.0, -1.4)]}
CORNER = [(-8.6, -42.0, -36.4), (-3.7, -52.5, -36.8), (1.15, -53.4, -36.8), (5.8, -51.2, -37.4), (8.6, -49.9, -37.4), (11.7, -48.4, -39.0), (15.4, -46.6, -41.0)]
PITCH = 1.6                              # from range to range: 1.04 m to walk between them
RANGE = 2.78                             # length of one shelving item


def ring_of(lv):
    return FLOOR2 if lv == "2" else F.OUTLINE[lv]


def holes_of(lv, below=False):
    """Openings in a floor's slab (below: as the ceiling under it sees them)."""
    out = [atrium.void(lv)] if lv in "2345" else []
    if lv == "5":
        out.append(rect(F.LOWROOF, SW, F.COURT[1], NE))
    if lv in "678":
        out.append(rect(F.COURT[0], SW, F.COURT[1], NE))
    out.append(C.stair_hole())
    e = atrium.esc_opening(lv)
    if e:
        out.append(e)
    return out


def build(B, lv):
    names = [l[0] for l in F.LEVELS]
    i = names.index(lv)
    near = [n for n in names[max(1, i - 1):i + 2] if n != lv]
    sees = ["stairs"] + (["atrium", "west", "east", "f2", "f3", "f4", "f5"] if lv in "2345" else []) + ["f" + n for n in near if lv not in "2345" or n == "6"]
    m = B.zone("f" + lv, sees)
    h = B.on(lv)
    plan = PLAN[lv]
    top = h + F.CEIL
    ring = ring_of(lv)
    # ---- outer walls, floor, ceiling
    gallery = (lambda p, q: max(p[0], q[0]) < -36.8 and abs(p[0] - q[0]) < 0.1) if lv == "2" else (lambda p, q: False)
    inner = C.perimeter(B, lv, ring, h, top, only=lambda p, q: not gallery(p, q), flush=gallery, **(dict(step=1.65, rails=(1.1, 3.0)) if lv == "8" else {}))
    lobby = rect(F.VOID_W if lv in "234" else -13.6, NE, 19.0, F.LIFT_WALL_V)
    holes = holes_of(lv)
    B.walk(lv + ".floor", inner, h, holes=holes, feel="carpet")
    cores = [rect(F.LIFT_U0, F.LIFT_WALL_V, F.LIFT_U1, F.LIFT_BACK - 0.4)]
    wood = rect(-36.3, SW, F.COURT[0], NE) if plan["mid"] == "corridor" else None
    C.level(m, inner, h, CARPET, holes=holes + cores + [lobby] + ([wood] if wood else []))
    C.terrazzo(m, lobby, h, holes=[q for q in holes if q[2][1] > NE])
    if wood:
        C.level(m, wood, h, ("plank", "#f0d9b4"), grain=(1, 0), holes=[atrium.void("5")])
    for a, b, c, d in ((-35.0, -13.2, 47.0, -10.9), (-41.5 if lv not in "2" else -36.0, 10.7, -13.8, 12.7)):
        C.level(m, rect(a, b, c, d), h + 0.004, RUNNER, grain=(1, 0))
    up = names[i + 1] if i + 1 < len(names) else None
    over = [C.stair_hole()] + ([atrium.void(lv)] if lv in "2345" else []) + ([rect(F.LOWROOF, SW, F.COURT[1], NE)] if lv == "5" else [rect(F.COURT[0], SW, F.COURT[1], NE)] if lv in "678" else [])
    e = atrium.esc_opening(up) if up else None
    if e:
        over.append(e)
    if lv == "8":
        over += [SAIL, SAIL_TIP]
        C.level(m, inner, top, C.DARKCEIL, up=False, holes=over + [rect(DARK_TO, -60, 80, 60)])
        C.level(m, inner, top, CEILING, up=False, holes=over + [rect(-80, -60, DARK_TO, 60)])
    else:
        C.level(m, inner, top, CEILING, up=False, holes=over)
    if lv in "5678":
        court(B, lv)
    if lv == "5":                                           # the exterior's roof over the corner block lies 0.3 m above this floor: a low step by the window
        step = intersect(inner, rect(-60, -45, -36.34, 4.6))[0]
        m.flat(ccw(step), h + 0.335, CARPET)
        vs = [p[1] for p in step if p[0] > -36.4]
        m.upright((-36.34, max(vs)), (-36.34, min(vs)), h, h + 0.335, WHITE)
        m.upright((-36.34, min(vs)), (-36.34, max(vs)), h, h + 0.335, WHITE)
        B.walk("5.step", step, h + 0.335, feel="carpet")
    # ---- fixed blocks and columns
    C.core(B, F.CORES["a"], h, top, doors=(("N", 1.2, 1.0, "Staff"),), name="a" + lv)
    C.core(B, F.CORES["b"], h, top, doors=(("N", 2.4, 1.0, "Staff"),), skip="S", name="b" + lv)
    C.core(B, F.CORES["c"], h, top, doors=(("S", 2.0, 1.0, "Restroom"), ("S", 5.2, 1.0, "Restroom")), skip="N", name="c" + lv)
    C.core(B, F.CORES["d"] if lv in "234" else (*F.CORES["d"][:3], 23.65), h, top, doors=(("S", 1.8, 1.0, "Staff"),), skip="" if lv in "234" else "N", name="d" + lv)
    for u in F.COLS + [44.7]:
        for v in (F.ROW_SW, F.ROW_NE, F.ROW_SW2, F.ROW_NE2):
            if u in (-4.3, 5.5, 15.3) and v in (F.ROW_SW, F.ROW_NE) and lv in "2345":
                continue                                    # part of the atrium
            if inside_any(u, v, [F.CORES["a"], (F.LIFT_U0, F.LIFT_WALL_V, F.LIFT_U1, F.LIFT_BACK), F.STAIR]) or (u > 42 and v in (F.ROW_SW, F.ROW_NE)):
                continue
            if lv == "8" and v in (F.ROW_SW, F.ROW_NE) and u < -4:
                C.wood_column(B, u, v, h, h + 4.45 if v == F.ROW_SW else top + 0.05, r=0.48, collar=0.12, veneer=h + 3.25 if v == F.ROW_SW else top, wood=C.HONEY, head=0.3, strip=(0.0, 1.0) if v == F.ROW_SW else (-0.5, -1.0))
                continue
            if lv == "2" and u < -36:
                continue
            C.column(B, u, v, h, top, w=0.7)
    if lv == "2":
        w = [(-36.9, 17.8), (-36.9, -7.73)]                 # the gallery over the street lobby
        C.band_edge(B, w[0], w[1], h)
    # ---- light
    rows = [(-24.0, -35.4, 47.4), (-20.4, -35.4, 49.2), (-16.9, -35.4, 50.8), (-12.0, -35.4, 53.2), (-8.6, -35.4, 54.8), (5.8, -36.5, 43.4), (8.6, -36.5, 44.8), (11.7, -38.0, 46.2), (15.4, -40.0, 47.8), (19.2, -41.8, 49.6), (22.4, -43.5, 51.0)]
    for v, a, b in rows:
        for s0, s1 in free(a, b, v, [(*F.CORES[k],) for k in "abcd"] + [(F.LIFT_U0, 10.0, F.LIFT_U1, 24), (F.STAIR[0], F.STAIR[1], F.STAIR[2], F.STAIR[3]), (4.1, 16, 15.3, 24), (-25.9, 18.2, -14.2, 23.6)] + ([tuple(e[0]) + tuple(e[2])] if e else [])):
            if lv == "8" and s0 < DARK_TO:                  # short warm lamps over the shelves [video]
                C.lamp_row(B, (s0 + 0.4, v), (min(s1, DARK_TO) - 0.4, v), top, w=0.14, lm=2100, k=3000, dash=(1.25, 2.45))
                s0 = DARK_TO
                if s1 - s0 < 1.2:
                    continue
            C.lamp_row(B, (s0 + 0.4, v), (s1 - 0.4, v), top, w=0.12, lm=2500, k=3700)
    for v, a, b in WINGS[lv in "234"] + (CORNER if lv in "34" else []):
        C.lamp_row(B, (a, v), (b, v), top, w=0.12, lm=2700, k=3700)
    # the middle strip, west of the atrium or the court; and the bridge
    end = (F.VOID_W if lv in "234" else F.COURT[0]) - 0.8
    if lv != "8":
        for v in (-3.7, 1.15):
            C.lamp_row(B, (-35.8, v), (end, v), top, w=0.12, lm=2700, k=3500)
    else:
        for v in (-3.7, 1.15):
            C.lamp_row(B, (-5.0, v), (end, v), top, w=0.14, lm=2300, k=3000, dash=(1.25, 2.45))
    if lv in "234":                                        # the glass box at the campus end
        for v in (-3.7, 1.15):
            C.lamp_row(B, (30.0, v), (41.8, v), top, w=0.12, lm=2700, k=3500)
    if lv in "5678":
        C.lamp_row(B, (F.COURT[1] + 2.0, SW + 0.5), (F.COURT[1] + 2.0, NE - 0.5), top, w=0.12, lm=2200, k=3500)
    # ---- contents
    fill(B, lv, plan, h, top)
    rooms(B, lv, inner, h, top)


def inside_any(u, v, boxes, pad=0.3):
    return any(b[0] - pad < u < b[2] + pad and b[1] - pad < v < b[3] + pad for b in boxes)


def free(a, b, v, boxes, pad=0.0):
    """The stretches of a line along u at v that no box covers."""
    out = [(a, b)]
    for x0, v0, x1, v1 in boxes:
        if v0 - pad < v < v1 + pad:
            out = [t for s0, s1 in out for t in ((s0, min(s1, x0 - pad)), (max(s0, x1 + pad), s1)) if t[1] - t[0] > 0.8]
    return out


def rooms(B, lv, inner, h, top):
    use = {"2": "study", "3": "study", "4": "study", "5": "study"}.get(lv, "study")
    name = {"2": "Reference", "3": "City collection", "4": "Study floor", "5": "Special collections", "6": "University stacks", "7": "University stacks, silent", "8": "University stacks"}[lv]
    lo = h - 0.1
    air = h + 3.49                                         # 14 cm short of the ceiling: one layer of light cells less
    if lv == "8":
        B.room("8.reading", "study", [SAIL_W[1], *SAIL[1:3], SAIL_W[0]], lo, 45.0, "Reading room")
    B.room(lv + ".south", use, intersect(inner, rect(-60, -45, 60, SW))[0], lo, air, name)
    B.room(lv + ".lifts", "corridor", rect(F.VOID_W, NE, 19.0, F.LIFT_WALL_V), lo, air, "Lift lobby")
    B.room(lv + ".north", use, intersect(inner, rect(-60, NE, 60, 45))[0], lo, air, name)
    if lv != "8":
        B.room(lv + ".west", "lounge" if lv in "23" else "study", intersect(inner, rect(-60, SW, F.VOID_W if lv in "234" else F.COURT[0], NE))[0], lo, air, name)
    else:
        B.room(lv + ".west", "corridor", rect(SAIL[1][0], SW, F.COURT[0], NE), lo, air, name)
    if lv in "2345":
        B.room(lv + ".end", "study", rect(F.VOID_E, SW, 42.6 if lv != "5" else F.LOWROOF, NE), lo, air, "Atrium study area")
    if lv in "5678":
        B.room(lv + ".bridge", "corridor", rect(F.COURT[1], SW, 36.1, NE), lo, air, "Bridge")


def court(B, lv):
    """Glass towards the open court above the lower roofs."""
    h, top = F.H[lv], F.H[lv] + F.CEIL
    u0, u1 = (F.LOWROOF if lv == "5" else F.COURT[0]), F.COURT[1]
    o = 0.12
    o_ = dict(step=1.6, transoms=(h + 1.05, h + 2.5), frame=C.FRAME, w=0.06, d=0.1)
    for a, b, n in (((u0, SW - o), (u1, SW - o), (0, -1)), ((u1, NE + o), (u0, NE + o), (0, 1)), ((u1 + o, SW), (u1 + o, NE), (1, 0)), ((u0 - o, NE), (u0 - o, SW), (-1, 0))):
        glazing(B, b, a, h, top, glass=None, **o_)          # the exterior model has panes here
        C.daylight(B, a, b, h + 0.3, top, n, 0.34)


# ------------------------------------------------------------------------------------------------------- the contents
def stacks(B, u0, u1, v0, n, h, skip=(), ends=(True, True)):
    """Ranges along v, side by side from u0 to u1, each n items long from v0. skip: boxes to stay out of."""
    k = int((u1 - u0) / PITCH)
    off = (u1 - u0 - (k - 1) * PITCH) / 2
    v1 = v0 + n * RANGE
    for i in range(k):
        u = u0 + off + i * PITCH
        box = (u - 0.3, v0 - 0.05, u + 0.3, v1 + 0.05)
        if any(box[0] < s[2] and box[2] > s[0] and box[1] < s[3] and box[3] > s[1] for s in skip):
            continue
        for j in range(n):
            B.prop("kl_stack", u, v0 + RANGE * (j + 0.5), h, 0 if (i + j) % 2 else 180, (i * 3 + j) % 4)
        for end, v, yaw in ((ends[0], v0 - 0.02, -90), (ends[1], v1 + 0.02, 90)):
            if end:
                B.prop("kl_stack_end", u, v, h, yaw)


COLUMN = 0.55


def col_boxes(rows):
    return [(u - COLUMN, v - COLUMN, u + COLUMN, v + COLUMN) for u in F.COLS + [44.7] for v in rows]


def carrels(B, a, b, h, yaw, skip=()):
    """A row of study carrels along a wall or window: yaw is where the reader looks."""
    d, n, L = along(a, b)
    k = int(L / 1.25)
    for i in range(k):
        s = L * (i + 0.5) / k
        u, v = a[0] + d[0] * s, a[1] + d[1] * s
        if inside_any(u, v, skip, 0.65):
            continue
        B.prop("kl_carrel", u, v, h, yaw)


def tables(B, u0, v0, u1, v1, h, du=3.6, dv=3.0, item="kl_table", skip=(), yaw=0, chairs=4):
    """Study tables with chairs on a loose grid."""
    nu, nv = max(1, int((u1 - u0) / du)), max(1, int((v1 - v0) / dv))
    for i in range(nu):
        for j in range(nv):
            u, v = u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv
            if inside_any(u, v, skip, 1.35):
                continue
            table(B, u, v, h, yaw, item, chairs, (i * 5 + j * 3) % 7)


def table(B, u, v, h, yaw=0, item="kl_table", chairs=4, seed=0, tint=None):
    """A 1.8 x 0.9 m table, long side along its own y; chairs on both long sides."""
    B.prop(item, u, v, h, yaw)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    spots = {4: ((-0.74, -0.45, 0), (-0.74, 0.45, 0), (0.74, -0.45, 180), (0.74, 0.45, 180)), 2: ((-0.74, 0, 0), (0.74, 0, 180)), 6: ((-0.74, -0.6, 0), (-0.74, 0, 0), (-0.74, 0.6, 0), (0.74, -0.6, 180), (0.74, 0, 180), (0.74, 0.6, 180))}[chairs]
    for i, (x, y, w) in enumerate(spots):
        k = 0.12 if (seed + i) % 5 == 0 else 0.0            # some are pushed back
        x += math.copysign(k, x)
        B.prop("kl_chair", u + x * c - y * s, v + x * s + y * c, h, yaw + w + ((seed * 7 + i * 5) % 9 - 4) * 2, tint)


def study_rooms(B, u0, v0, u1, v1, n, h, top, lv):
    """Group study rooms with glass fronts towards -v, their doors open."""
    W = (u1 - u0) / n
    gaps = [(W * (n - 1 - i) + W - 1.45, W * (n - 1 - i) + W - 0.35, h + 2.14) for i in range(n)]
    new = lv == "8"                                         # dark frames, light blue chairs [video of room 826; its place is a guess]
    glazing(B, (u0, v0), (u1, v0), h, top, step=W / 3, transoms=(h + 0.8, h + 2.2) if new else (h + 2.2,), frame=C.DARK if new else C.FRAME, gaps=sorted((L_, R, z) for L_, R, z in gaps))
    for i in range(n + 1):
        u = u0 + W * i
        wall(B, (u + 0.05, v0 + 0.06), (u + 0.05, v1), h, top, WHITE, t=0.10, back=WHITE, base=C.BASE)
    for i in range(n):
        u = u0 + W * (i + 0.5)
        table(B, u, (v0 + v1) / 2 + 0.3, h, 90, chairs=4, seed=i, tint=6 if new else None)
        C.lamp_row(B, (u - W / 2 + 0.6, (v0 + v1) / 2), (u + W / 2 - 0.6, (v0 + v1) / 2), top, w=0.2, lm=3600, k=3700)
        rm = "%s.room%d" % (lv, i + 1)
        B.room(rm, "study", rect(u - W / 2 + 0.05, v0, u + W / 2 - 0.05, v1), h - 0.3, top, "Group study room %d" % (i + 1), seats=4)
        L_, R, z = gaps[n - 1 - i]
        B.door(rm + ".door", "open", (u0 + L_, v0), (u0 + R, v0), h, 2.14, (0, 1), rm, frm=lv + ".north", name="Group study room %d" % (i + 1))


def lounge(B, u0, v0, u1, v1, h, step=4.2, skip=()):
    """Groups of four club chairs round a low table."""
    nu, nv = max(1, int((u1 - u0) / step)), max(1, int((v1 - v0) / step))
    for i in range(nu):
        for j in range(nv):
            u, v = u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv
            if inside_any(u, v, skip, 1.5):
                continue
            B.prop("kl_low_table", u, v, h, 0)
            for k, (x, y, w) in enumerate(((-1.05, 0, 0), (1.05, 0, 180), (0, -1.05, 90), (0, 1.05, -90))):
                B.prop("kl_club", u + x, v + y, h, w + ((i * 7 + j * 5 + k * 3) % 7 - 3) * 4, (i + j + k) % 3)


def displays(B, u0, v0, u1, v1, h, du=2.6, dv=3.4, skip=(), yaw=0):
    """Low shelves one can look over."""
    nu, nv = max(1, int((u1 - u0) / du)), max(1, int((v1 - v0) / dv))
    for i in range(nu):
        for j in range(nv):
            u, v = u0 + (u1 - u0) * (i + 0.5) / nu, v0 + (v1 - v0) * (j + 0.5) / nv
            if not inside_any(u, v, skip, 1.0):
                B.prop("kl_display", u, v, h, yaw, (i + j) % 4)


def fill(B, lv, plan, h, top):
    skip2 = col_boxes((F.ROW_SW2, F.ROW_NE2, F.ROW_SW, F.ROW_NE))
    core = [F.CORES[k] for k in "abcd"]
    grow = lambda b, d: (b[0] - d, b[1] - d, b[2] + d, b[3] + d)
    fat = [grow(b, 1.05) for b in core]
    # ---- the south-west slab: windows at v = -26, main aisle at -12
    # carrels under the light shelf, all along the glass
    glass = [(-34.6, -27.4), (-15.6, -8.2)] + ([(5.8, 22.0)] if lv in "5678" else []) + [(34.6, 46.4)]
    for a, b in glass:
        carrels(B, (a, -25.25), (b, -25.25), h, -90)
    for key, a, b in (("sw", -35.2, -25.7), ("sm", -17.4, 23.8), ("se", 34.1, 46.6)):
        kind = plan[key]
        if kind == "stacks":
            stacks(B, a, b, -23.55, 3, h, skip2 + fat)
        elif kind == "reference":
            displays(B, a, -23.6, b, -14.4, h, skip=skip2)
        elif kind == "study":
            stacks(B, a, a + (b - a) * 0.36, -23.55, 3, h, skip2 + fat)
            tables(B, a + (b - a) * 0.36 + 0.8, -23.8, b, -14.2, h, skip=skip2 + core)
        elif kind == "lounge":
            lounge(B, a, -23.6, b, -14.4, h, skip=skip2)
    # between the aisle and the middle strip
    if lv in "678":
        for a, b in ((-35.2, -6.0), (6.0, 30.5)):
            stacks(B, a, b, -10.4, 1, h, skip2)
    else:
        tables(B, -34.8, -10.4, -6.2, -6.6, h, du=4.9, skip=skip2)
        carrels(B, (-3.4, -6.6), (4.6, -6.6), h, 90, skip=skip2)
        carrels(B, (6.4, -6.6), (14.4, -6.6), h, 90, skip=skip2)
        tables(B, 16.2, -10.4, 33.0, -6.6, h, du=4.2, skip=skip2)
    lounge(B, 36.8, -10.6, 52.0, -6.4, h, skip=skip2)
    # ---- the north-east slab: windows at v = 24
    nw = plan["nw"]
    a = -40.5 if lv != "2" else -35.8
    if nw == "stacks":
        stacks(B, a + (5.4 if lv in "5678" else 3.0), -13.9, 4.45, 2, h, skip2 + [(F.STAIR[0] - 1, 0, 0, 30)])
        stacks(B, a, -32.2, 14.6, 2 if lv in "5678" else 3, h, skip2)
    elif nw == "reference":
        displays(B, a, 4.2, -14.4, 9.8, h, skip=skip2)
        displays(B, a, 14.6, -32.4, 22.8, h, skip=skip2)
    if lv in "5678":
        carrels(B, (-41.4, 22.95), (-32.2, 22.95), h, 90)
        study_rooms(B, -25.9, 18.2, -14.2, 23.45, 3, h, top, lv)
        stacks(B, -25.6, -14.2, 13.9, 1, h, skip2)
    elif lv in "234":
        study_rooms(B, -25.9, 18.2, -14.2, 23.0, 3, h, top, lv)
        wall(B, (-14.2, 23.05), (-25.9, 23.05), h, top, WHITE, t=0.1, back=WHITE, base=C.BASE)
    # campus end of that slab
    ne = plan["ne"]
    if ne == "rooms":
        stacks(B, 30.0, 42.8, 4.45, 2, h, skip2)
        stacks(B, 30.2, 46.0, 14.6, 2, h, skip2 + fat)
    else:
        tables(B, 29.6, 4.2, 43.4, 10.0, h, skip=skip2)
        tables(B, 30.0, 14.4, 47.0, 21.8, h, skip=skip2 + core)
    carrels(B, (35.0, 22.95), (49.3, 22.95), h, 90)
    lounge(B, 20.0, 4.2, 28.6, 9.6, h, skip=skip2)
    # ---- the middle strip
    mid = plan["mid"]
    w1 = -6.0 if lv in "234" else 3.2
    w0 = -35.6 if lv in "234" else -34.5
    if mid == "lounge":
        lounge(B, w0, SW + 0.3, w1, NE - 0.3, h, step=4.9)
    elif mid == "study":
        tables(B, w0, SW + 0.4, w1, NE - 0.4, h, du=3.8, dv=3.6)
    elif mid == "corridor":
        corridor(B, h, top)
    elif mid == "reading":
        reading_room(B, h)
    if lv in "2345":
        e1 = 42.0 if lv != "5" else 23.0
        n = round((e1 - 16.6) / 3.3)
        for i in range(n):
            for v in (-3.7, 1.1):
                table(B, 17.6 + (e1 - 17.6) * i / max(1, n - 1) * 0.96, v, h, 90, chairs=4, seed=i * 2 + (v > 0))
        warm_panels(B, 16.6, min(e1, 30), h, top)
    # ---- the blocks towards the streets, floors 2 to 4
    if lv in "234":
        for key, area in (("south", (6.5, -31.0, 23.5, -27.4)), ("south", (12.0, -35.2, 21.6, -31.4)), ("north", (-36.5, 24.6, -8.6, 28.0)), ("north", (-34.6, 28.4, -18.0, 32.4))):
            kind = plan[key]
            if kind == "stacks":
                stacks(B, area[0], area[2], area[1], 1, h, skip2 + fat)
            elif kind == "study":
                tables(B, *area, h, skip=skip2 + core)
            else:
                lounge(B, *area, h, skip=skip2 + core)


WARMLIGHT = ("lamp_soft", "#a08a63")


def warm_panels(B, u0, u1, h, top):
    """Two framed panels of warm light in the ceiling of the rooms at the campus end of the atrium. [photo]"""
    m = B.m
    z = top - 0.16
    for a, b in ((u0, u0 + 5.6), (u0 + 7.4, u0 + 13.0)):
        if b > u1 + 0.2:
            continue
        frame_bar(m, lambda s, o: (a + s, -5.0 + o), 0, b - a, z - 0.03, z + 0.06, 0, 0.09, C.DARK)
        frame_bar(m, lambda s, o: (a + s, 2.38 + o), 0, b - a, z - 0.03, z + 0.06, 0, 0.09, C.DARK)
        for i in range(4):
            x0, x1 = a + (b - a) * i / 4, a + (b - a) * (i + 1) / 4
            m.flat(rect(x0 + 0.05, -4.9, x1 - 0.05, 2.37), z, WARMLIGHT, up=False)
            m.flat(rect(x0 + 0.05, -4.9, x1 - 0.05, 2.37), z + 0.04, WHITE)
        for i in range(2):
            for v in (-3.1, 0.6):
                B.light("panel", (a + (b - a) * (i + 0.5) / 2, v, z + 0.3), 4200 * C.EYE, 3000)


def corridor(B, h, top):
    """Special collections: pale boards, white walls, glass cases, dark chairs. The rooms behind are closed. [photo; place a guess]"""
    from ..kit.parts import door_shut as shut
    for (a, b), n in ((((-34.6, NE + 0.25), (-13.6, NE + 0.25)), 1), (((F.VOID_W - 9.0, SW - 0.2), (-34.6, SW - 0.2)), 2)):
        L = math.dist(a, b)
        # seen from the corridor: right-hand side of a -> b
        gaps = [Gap(L * t - 0.9, L * t + 0.9, h, h + 2.14) for t in (0.3, 0.72)]
        wall(B, a, b, h, top, WHITE, gaps, t=0.14, back=WHITE, base=C.BASE)
        e = along(a, b)[0]
        for i, g in enumerate(gaps):
            shut(B, "5.special%d%d" % (n, i), (a[0] + e[0] * g.s0, a[1] + e[1] * g.s0), (a[0] + e[0] * g.s1, a[1] + e[1] * g.s1), h, 2.14, "closed", name="Special collections", surf=("oak", "#e2b98a"))
    for i in range(7):
        u = -32.0 + 4.6 * i
        B.prop("kl_case", u, -1.2, h, 0)
    for i in range(4):
        B.prop("kl_club", -30.0 + 6.4 * i, 1.7, h, -90, 3)
        B.prop("kl_club", -29.0 + 6.4 * i, 1.7, h, -90, 3)


# ------------------------------------------------------------------------------------------------- the reading room, floor 8
SAIL = [(-36.7, SW - 0.95), (-5.8, SW - 0.95), (-5.8, 4.3), (-36.8, 4.3)]
SAIL_W = [(-43.1, 4.3), (-36.8, -6.4)]
SAIL_TIP = [(-43.9, 4.6), (-36.8, -7.2), (-36.7, -7.2), (-36.7, 4.6)]   # the glass corner has no flat ceiling [video]
DARK_TO = 4.2                            # dark ceiling west of the light court; the rest of the floor was not filmed


def slope_h(v):
    p = F.X["roof"]["sail"]["plane"]
    return p[1] * v + p[2]


def reading_room(B, h):
    """Under the raised sloping roof: honey veneer panels, white steel, a clerestory on the high side, single places with a lamp each,
    and the glass corner at the west end with loose tables. [tour video 2024; roof from lidar. Sizes: see docs/INTERIORS.md]"""
    m = B.m
    top = h + F.CEIL
    a, b = SAIL[0][0], SAIL[1][0]
    v0, v1 = SAIL[0][1], SAIL[2][1]
    ALU = ("satin", "#8b979d")
    # the west end is the glass front of the sail: a triangle of floor beyond a
    z = lambda v, k: slope_h(v) - 0.45 - (0.5 if k % 2 else 0.0)
    n = 12
    for i in range(n):
        u0, u1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        q = [(u0, v0, z(v0, i)), (u1, v0, z(v0, i + 1)), (u1, v1, z(v1, i + 1)), (u0, v1, z(v1, i))]
        m.face(q[::-1], ROOFWOOD, grain=(0, 1, 0.5))
    w0, w1 = SAIL_W
    m.face([(w0[0], v1, z(v1, 0)), (a, v1, z(v1, 0)), (a, v0, z(v0, 0))], ROOFWOOD, grain=(0, 1, 0.5))
    # low side, over the shelves: a band of honey panels from 3.3 m, a white steel rail on it, more panels up to the roof [video]
    lo, up = h + 3.3, h + 4.2
    k = max(1, round((b - a) / 3.0))
    m.upright((b, v0), (a, v0), up, slope_h(v0), C.HONEY, grain=(0, 0, 1))
    for i in range(k):
        s0, s1 = a + (b - a) * i / k + 0.008, a + (b - a) * (i + 1) / k - 0.008
        panel(m, s0, s1, v0 - 0.06, v0 + 0.07, lo, up)
    m.box(a, v0 - 0.05, lo + 0.02, b, v0 + 0.05, up - 0.02, C.DARK, skip="TB")             # the joints are dark
    m.box(a, v0, up, b, v0 + 0.16, up + 0.2, WHITE, skip="")
    m.box(a, v0 - 0.42, lo + 0.05, b, v0 - 0.34, top, ("satin", "#b9bcbb"), skip="T")      # pale metal baffle along the dark ceiling
    # high side: a white wall between the shelves' ceiling and the clerestory
    m.upright((a, v1), (b, v1), top, 37.35, WHITE)
    L = b - w0[0]
    k = 16
    for i in range(k + 1):
        u = w0[0] + L * i / k
        if u > a - 0.3:
            m.box(u - 0.04, v1 - 0.06, 37.3, u + 0.04, v1 + 0.02, slope_h(v1) - 0.3, ALU, skip="TB")
    for zz in (37.3, 39.8, 42.2):
        m.box(a, v1 - 0.06, zz, b, v1 + 0.02, zz + 0.09, ALU)
    m.upright((a, v1), (b, v1), 37.35, slope_h(v1), "glass")
    C.daylight(B, (a, v1), (b, v1), 37.4, 44.4, (0, -1), 0.6)
    # east end
    m.face([(b, v1, top), (b, v0, top), (b, v0, slope_h(v0)), (b, v1, slope_h(v1))], WHITE)
    corner(B, h, top, a, v0, v1, ALU)
    # white steel: struts fan out from the heads of the columns to flat stars, posts carry the roof beams on them [video; sizes a guess]
    cols = [u for u in F.COLS if a < u < b]
    star = lambda u: (u, v0 + 5.3, h + 5.75)
    knots = [c - 4.9 for c in cols] + [cols[-1] + 4.9]
    for c in cols:
        head = (c, F.ROW_SW, h + 4.4)
        for u in (c - 4.9, c + 4.9):
            m.bar(head, star(max(a + 0.5, min(b - 0.4, u))), 0.2, 0.22, WHITE, caps=False)
            m.bar(head, (max(a + 0.4, min(b - 0.3, u)), v0 + 0.3, h + 5.5), 0.16, 0.2, WHITE, caps=False)
        m.bar(head, (c, v0 + 5.3, h + 5.95), 0.2, 0.22, WHITE, caps=False)
    for u in [max(a + 0.5, min(b - 0.4, u)) for u in knots] + cols:
        p = star(u)
        m.cyl(p, (u, p[1] + 0.8, slope_h(p[1] + 0.8) - 1.2), 0.06, WHITE, 8)
        m.cyl(p, (u, v1 - 0.15, 37.3), 0.06, WHITE, 8)
    for i in range(6):
        u = a + 1.3 + (b - a - 2.6) * i / 5
        z0, z1 = slope_h(v0) - 1.25, slope_h(v1) - 1.25
        m.bar((u, v0, z0), (u, v1, z1), 0.16, 0.3, WHITE, caps=False)
    m.flat(rect(a, v0, 0.4, v1), h + 0.003, C.BLUECARPET)
    m.flat([(a, v0), (a, v1), (w0[0], v1)], h + 0.003, C.BLUECARPET)
    # lamps along both walls that shine on the panels at night [guess: the video is by day]
    for v, s, zz in ((v0, 1, up + 0.2), (v1, -1, top + 0.2)):
        for i in range(5):
            u = a + (b - a) * (i + 0.5) / 5
            m.box(u - 0.9, min(v, v + s * 0.3), zz, u + 0.9, max(v, v + s * 0.3), zz + 0.1, WHITE)
            m.flat(rect(u - 0.85, min(v + s * 0.17, v + s * 0.28), u + 0.85, max(v + s * 0.17, v + s * 0.28)), zz + 0.104, "lamp_soft")
            B.light("globe", (u, v + s * 1.3, top + 1.2), 5600, 3000)
    # rows of single places across the room, 4.1 to 4.9 m apart as in the video; the last ones stand under the low ceiling
    for i, u in enumerate((-26.3, -21.4, -16.6, -12.0, -7.9, -3.2)):
        for j, v in enumerate((-4.2, -2.1, 1.6)):
            B.prop("kl_read_desk", u, v, h, 0)
            for x, w in ((-1.12, 0), (1.12, 180)):
                for k, y in enumerate((-0.48, 0.48)):
                    q = i * 7 + j * 3 + k + (x > 0)
                    B.prop("kl_chair", u + x + (0.16 if x > 0 else -0.16) * (q % 4 == 0), v + y, h, w + (q * 5 % 9 - 4) * 3, 3 if (q * 3 + j) % 5 > 1 else 4)


ROOFWOOD = ("oak", "#d2a56a")


def panel(m, u0, u1, v0, v1, lo, hi):
    """A flat panel with upright grain."""
    q = rect(u0, v0, u1, v1)
    for p0, p1 in zip(q, q[1:] + q[:1]):
        m.upright(p0, p1, lo, hi, C.HONEY, grain=(0, 0, 1))
    m.flat(q, hi, C.HONEY)
    m.flat(q, lo, C.HONEY, up=False)


def corner(B, h, top, a, v0, v1, ALU):
    """The glass corner at the west end: glass on both sides from the floor to the roof, a deep white beam across it at 5.2 m, one
    square column. [video; the exterior model has the same panes]"""
    m = B.m
    w0, w1 = SAIL_W
    lo, hi = h + 5.2, h + 6.1
    for p, q in ((w1, w0), (w0, (a, v1))):                  # the west front, then the side towards San Fernando Street
        d, nn, L = along(p, q)
        # which side is indoors
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        s = 1 if (a - mid[0]) * nn[0] + (-1.0 - mid[1]) * nn[1] > 0 else -1
        P = lambda t, o: (p[0] + d[0] * t + nn[0] * o * s, p[1] + d[1] * t + nn[1] * o * s)
        zt = lambda t: slope_h(P(t, 0)[1])
        m.face([(*P(0, 0), top), (*P(L, 0), top), (*P(L, 0), zt(L)), (*P(0, 0), zt(0))][::-s], "glass")
        k = max(1, round(L / 1.65))
        for i in range(k + 1):
            t = min(max(L * i / k, 0.05), L - 0.05)
            m.bar((*P(t, 0.03), top - 0.02), (*P(t, 0.03), zt(t) - 0.4), 0.07, 0.12, ALU, up=(d[0], d[1], 0), caps=False)
        for zz in (h + 7.9, h + 10.2):
            t0 = max(0.0, next((t / 20 * L for t in range(21) if zt(t / 20 * L) > zz + 0.5), L))
            if t0 < L - 0.3:
                m.bar((*P(t0, 0.04), zz), (*P(L, 0.04), zz), 0.08, 0.08, ALU, caps=False)
        ring = [P(-0.1 if p is w1 else 0, 0.10), P(L, 0.10), P(L, 0.55), P(0, 0.55)]
        for x, y in zip(ring, ring[1:] + ring[:1]):
            m.upright(*((x, y) if s > 0 else (y, x)), lo, hi, WHITE)
        for zz, u in ((lo, False), (hi, True)):
            m.flat(ccw(ring), zz, WHITE, up=u)
        n_in = (nn[0] * s, nn[1] * s)
        C.daylight(B, p, q, top + 0.2, min(zt(0), zt(L)) - 0.6, n_in, 0.45)
    C.column(B, -39.4, 3.35, h, slope_h(3.35) - 0.5, w=0.85)
    # flat grilles in the floor along the front
    d, nn, L = along(w1, w0)
    for i in range(3):
        t0, t1 = 1.2 + i * 3.4, 3.4 + i * 3.4
        s = 1 if (a - (w0[0] + w1[0]) / 2) * nn[0] > 0 else -1
        c = [(w1[0] + d[0] * t + nn[0] * o * s, w1[1] + d[1] * t + nn[1] * o * s) for t, o in ((t0, 1.0), (t1, 1.0), (t1, 1.15), (t0, 1.15))]
        m.flat(ccw(c), h + 0.007, ("satin", "#4e5254"))
    # loose tables on wheels; the chairs have been turned to the window [video]
    seats = {0: ((-0.85, -0.4, 0), (0.85, 0.35, 180), (0.95, -0.55, 200)), 1: ((-0.82, 0.1, 0), (0.84, -0.4, 175), (0.86, 0.42, 190)),
             2: ((0.84, 0.3, 160), (0.1, 1.35, -95), (0.84, -0.5, 185)), 3: ((-0.84, 0.35, 8), (-0.84, -0.42, -6), (0.84, 0.35, 180), (0.86, -0.4, 172))}
    for i, (u, v, yaw) in enumerate(((-30.8, -4.0, 70), (-35.2, -4.2, 58), (-37.9, -1.2, 58), (-35.6, 1.3, 100))):
        B.prop("kl_roll_table", u, v, h, yaw)
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for j, (x, y, w) in enumerate(seats[i]):
            B.prop("kl_chair", u + x * c - y * s, v + x * s + y * c, h, yaw + w, 5 if (i, j) == (2, 1) else 3 if (i + j) % 3 else 4)
    B.prop("kl_chair", -38.6, 1.5, h, 150, 4)
