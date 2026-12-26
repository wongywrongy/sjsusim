"""The glass link between the 1969 building and the new wing: two storeys of air under four roof lights, bridges across it, the
Information Center, the south and north doors, an open stair, and the steps and the ramp down to Union Square.
The voids and bridges are on the upper floor plan; the look of the Information Center, the mahogany balustrade and the banded
floor come from photos. Where the floor drops to Union Square was not seen: the line at u -19.6 is a guess that fits the photo."""
import math

from ..kit.mesh import rect
from ..kit.parts import Gap, door_open, door_shut, downlight, flight, frame_bar, plate, railing, slot_light, wall
from . import facts as F
from .common import *

G, UP, SQ = F.GROUND, F.UPPER, F.SQUARE
CEIL, TOP = 3.70, F.L_CEIL
FACE = 5.70                                                 # the old building's front
UFACE = 5.90                                                # its upper front, a little further back
DROP = -19.60                                               # the floor steps down west of this line
VOID_S = [(-8.55, -0.90), (1.46, 2.05), (1.46, -17.60), (-8.55, -16.20)]      # clockwise
VOID_N = [(1.46, 17.90), (1.46, 11.30), (-8.55, 8.40), (-8.55, 17.90)]
WELL = (-18.60, -16.30, -13.40, -12.70)                     # stairwell
RAMP = (-21.50, -17.40, -7.70)                              # west side, foot, top (along v)
STEPS = (-5.60, 2.40)
BLUE = ("satin", "#003e84")
GOLD = ("satin", "#d79a2b")
CONCRETE_BEAM = ("cast", "#8fa19c")


def glass_line(u0, u1, n=5, inset=0.2):
    """Along the inside of the curved glass, west to east."""
    return [(u0 + (u1 - u0) * i / n, F.arc_w(u0 + (u1 - u0) * i / n) + inset) for i in range(n + 1)]


SOUTH = glass_line(DROP, -12.9) + [(-8.45, -21.80), (-8.35, -21.95), (1.15, -21.95), (1.15, -22.20)]
GROUND = SOUTH + [(FACE, -22.20), (FACE, -17.00), (1.35, -17.00), (1.35, -12.70), (FACE, -12.70), (FACE, -1.60), (1.95, -1.60), (1.95, 18.10), (-8.90, 18.10), (-8.90, 10.70), (DROP, 10.70)]
UPPER = glass_line(-20.0, -12.9) + [(-8.45, -21.80), (-8.35, -21.90), (1.15, -21.90), (1.15, -21.70), (UFACE, -21.70), (UFACE, 17.90), (1.46, 17.90), (1.46, 11.30), (-8.55, 8.40), (-8.55, 17.90), (-11.90, 17.90),
                                   (-11.90, -3.40), (-20.0, -3.40)]


def build(B):
    B.zone("link", sees=["corridor", "north", "square", "market", "upper", "atrium", "foyer", "foyer_w", "ballroom", "meeting3"], first=True)
    ground(B)
    information(B)
    drop(B)
    stair(B)
    upper(B)
    roof(B)
    furniture(B)
    rooms(B)


def ground(B):
    B.on("ground")
    m = B.m
    wing_floor(B, GROUND, G)
    B.walk("link", GROUND, G)
    ceiling(B, UPPER, CEIL, holes=[rect(*WELL), VOID_S])
    ceiling(B, rect(-20.0, -3.40, -11.90, 10.70), CEIL)
    ceiling(B, rect(1.15, -22.20, FACE, -21.70), CEIL)                                    # as far as the front of the ground floor
    # the shop at the corner: windows only, its own door is outside
    bay_wall(B, (FACE, -22.20), (1.15, -22.20), G, CEIL, [(0, 0.6, "column"), (0.6, 4.1, "store", dict(step=1.7, head=3.0, depth=3.0, room_paint="#c9b58e")), (4.1, None, "white")], id="ls")
    spots_grid(B, -19.0, -11.8, -11.8, 10.0, CEIL, 3.4, 3.6, lm=1700)
    for v in (-16.4, -13.6, -10.8, -8.0, -5.2, -2.5, 0.6):   # under the west walkway, between the globes
        downlight(B, -10.4, v, CEIL, 0.15, 1700, 3400, square=False)
    spots_grid(B, -8.0, -21.4, 5.2, -18.2, CEIL, 3.2, 3.0)
    spots_grid(B, -7.8, 2.6, 1.6, 7.8, CEIL, 3.2, 2.8)
    # inside of the metal tower beside the south glass
    wall(B, (-8.42, -21.82), (-12.85, -20.26), G, CEIL, WHITE, base=BASE)
    # north-west: shaft and enclosed stair
    a = (DROP, 10.70)
    wall(B, a, (-16.50, 10.70), G, CEIL, ("paint", "#d8ccb0"), gaps=[Gap(0.55, 2.45, G, G + 2.14)], base=BASE)
    door_shut(B, "link.nw", (a[0] + 0.55, 10.70), (a[0] + 2.45, 10.70), G, 2.14, "room9", "link", "Student offices", surf="oak")
    wall(B, (-16.50, 10.70), (-8.90, 10.70), G, CEIL, ("satin", "#2f3d47"), base=BASE)
    m.picture("square", (-16.0, 10.688), (-12.6, 10.688), G + 1.55, G + 2.05)
    for i, c in enumerate(("#c99a2e", "#8f6d4a", "#a9b4bd")):          # round pictures on the dark wall
        m.cyl((-11.7 + 0.9 * i, 10.70, G + 1.7), (-11.7 + 0.9 * i, 10.665, G + 1.7), 0.36, ("satin", c), 24, caps=True)
    wall(B, (-8.90, 10.70), (-8.90, 18.10), G, CEIL, WHITE, gaps=[Gap(2.2, 3.25, G, G + 2.14)], base=BASE)
    door_shut(B, "link.stair", (-8.90, 12.90), (-8.90, 13.95), G, 2.14, "stair.n", "link", "Stairs", vision=(0.12, 0.9, 1.8))
    B.prop("plate_stairs", -8.89, 14.3, G + 1.6, 0)
    # old building: recessed part, then its front
    wall(B, (1.95, 18.10), (1.95, 7.60), G, CEIL, WHITE, gaps=[Gap(5.2, 6.25, G, G + 2.14)], base=BASE)
    door_shut(B, "link.room12", (1.95, 12.90), (1.95, 11.85), G, 2.14, "room12", "link", "Resource center", vision=(0.12, 0.9, 1.8))
    B.prop("plate_office", 1.94, 11.4, G + 1.55, 180)
    wall(B, (1.95, 5.00), (1.95, 2.70), G + 2.7, CEIL, NAVY)
    wall(B, (1.95, 7.60), (1.95, 5.00), G, CEIL, WHITE, base=BASE)
    wall(B, (1.95, 2.70), (1.95, -1.60), G, CEIL, WHITE, base=BASE)
    wall(B, (1.95, -1.60), (FACE, -1.60), G, CEIL, CONCRETE, base=None)
    bay_wall(B, (FACE, -1.60), (FACE, -12.70), G, CEIL, [(0, 0.5, "column"), (0.5, 9.4, "plain"), (9.4, 10.65, "column"), (10.65, None, "plain")], id="link.e")
    B.prop("screen_70", FACE - 0.02, -5.6, G + 1.75, 180)
    B.prop("screen_70", FACE - 0.02, -7.5, G + 1.75, 180)
    for i in range(4):                                      # posters in a row, thin frames
        v = -2.75 - 0.62 * i
        m.box(FACE - 0.03, v - 0.27, G + 1.25, FACE, v + 0.27, G + 2.05, ALU_, skip="E")
        m.picture("poster%d" % (i + 1), (FACE - 0.031, v + 0.25), (FACE - 0.031, v - 0.25), G + 1.27, G + 2.03, fit=False)
    for u, v in ((-12.9, -8.6), (-12.9, 6.4), (1.2, 8.4)):
        column(B, u, v, G, CEIL, 0.7)
    m.box(-12.9 - 0.35, -8.6 - 0.35, UP, -12.9 + 0.35, -8.6 + 0.35, TOP, WHITE, skip="TB")
    B.block(rect(-13.25, -8.95, -12.55, -8.25), UP - 0.2, TOP)
    for v in (-15.0, -12.2, -9.4, -6.6, -3.8, -1.2):
        B.prop("globe_pendant", -10.4, v, CEIL, 0)
    for u, v in ((-6.6, 4.6), (-3.4, 5.4), (-0.4, 6.2)):
        B.prop("globe_pendant", u, v, CEIL, 0)
    exit_sign(B, -4.6, -20.6, CEIL, 90)
    exit_sign(B, -4.3, 7.6, CEIL, 90)
    B.window((-3.6, -22.0, 1.95), (0, 1, 0), 9.4, 3.1, 0.55)
    B.window((-3.9, 18.2, 1.95), (0, -1, 0), 9.8, 3.1, 0.55)
    B.window((-16.2, F.arc_w(-16.2) + 0.1, 1.9), (0.31, 0.95, 0), 6.8, 3.0, 0.5)


ALU_ = ("alu", "#aeb3b5")


def information(B):
    """Seen from the south: a long white counter on a silver plinth with a lower blue wing, the blue wall with the i, a gold wall
    with a pale door behind, a mahogany pier on the left, three oval globes, the concrete beam of the old building on the right."""
    m = B.m
    B.walk("info", rect(1.30, -17.05, FACE, -12.70), G)
    m.flat(rect(1.35, -17.0, FACE, -12.70), G, T_BLUE)
    y0, y1 = -17.35, -16.62
    # counter
    m.box(1.72, y0, G + 0.21, 4.58, y1, G + 1.07, "solidstone", skip="")
    for k, (a, z0, z1) in enumerate(((0.10, 0.10, 0.21), (0.14, 0.0, 0.10))):
        m.box(1.85, y0 + a, G + z0, 5.60, y1 - 0.06, G + z1, ("alu", "#a7bacd" if k == 0 else "#8d9fb2"), skip="B")
    m.box(4.58, y0 + 0.05, G + 0.21, 5.62, y1, G + 0.42, ("alu", "#a7bacd"), skip="BW")
    m.box(4.58, y0 + 0.05, G + 0.42, 5.62, y1, G + 0.80, ("satin", "#638eb0"), skip="BWT")
    m.box(4.58, y0 + 0.02, G + 0.80, 5.64, y1, G + 0.845, "solidstone", skip="W")
    m.box(1.9, y1, G + 0.70, 5.6, y1 + 0.42, G + 0.74, ("laminate", "#3a332b"))
    B.block(rect(1.72, y0, 5.64, y1 + 0.42), G - 0.2, G + 1.07)
    B.prop("chair_mesh", 3.55, -15.75, G, 268)
    m.box(2.75, y0 + 0.32, G + 1.07, 3.15, y0 + 0.36, G + 1.36, ("plastic", "#1c1d1e"), skip="B")
    for u, w, c in ((3.6, 0.22, "#5aa845"), (3.95, 0.28, "#d8dde0"), (4.25, 0.2, "#c45a3a")):
        m.box(u, y0 + 0.12, G + 1.07, u + w, y0 + 0.40, G + 1.082, ("laminate", c), skip="B")
    B.queue("info", 3.1, y0 - 0.55, 90, "link", 4, (-0.55, -0.835), 0.8, h=G)
    B.spot("info.staff", "serve", 3.2, -15.9, 270, "info", G)
    # mahogany pier in level panels, all the way up
    px0, px1, py0, py1 = 1.35, 2.05, -15.20, -12.70
    z = G
    while z < TOP - 0.05:
        z1 = min(TOP, z + 1.22)
        m.box(px0, py0, z + 0.006, px1, py1, z1 - 0.006, MAHOG, skip="TB", grain=(0, 1, 0))
        z = z1
    m.box(px0 + 0.01, py0 + 0.01, G, px1 - 0.01, py1 - 0.01, TOP, ("satin", "#2b1710"), skip="TB")
    B.block(rect(px0, py0, px1, py1), G - 0.2, TOP)
    # back: grey return, gold wall with the door, blue wall with the sign
    m.upright((2.95, -14.4), (2.95, -12.75), G, CEIL, ("paint", "#b9b8b0"))
    m.box(px1, -14.4, G, 2.95, -12.7, CEIL, ("paint", "#b9b8b0"), skip="TBE")
    B.block(rect(px1, -14.4, 2.95, -12.7), G - 0.2, CEIL)
    wall(B, (2.95, -12.95), (4.12, -12.95), G, CEIL, GOLD, gaps=[Gap(0.12, 1.06, G, G + 2.14)], base=BASE)
    door_shut(B, "info.door", (3.07, -12.95), (4.01, -12.95), G, 2.14, "info.office", "info", "Staff", surf=("oak", "#f2dcb4"))
    exit_sign(B, 3.54, -13.2, CEIL - 0.72, 90)
    by = -13.70
    m.upright((4.12, by), (FACE, by), G, CEIL, BLUE)
    m.upright((4.12, -12.95), (4.12, by), G, CEIL, ("satin", "#c9ccd0"))
    B.stop((4.12, by), (FACE, by), G - 0.2, CEIL)
    B.stop((4.12, -12.95), (4.12, by), G - 0.2, CEIL)
    m.picture("i", (4.55, by - 0.004), (5.55, by - 0.004), G + 1.75, G + 2.75, tint="#ffffff")
    n = 8                                                   # gold corner breaking up into discs, lower left
    s = 0.17
    for i in range(n):
        for j in range(n - i + 1):
            u, zz = 4.12 + s * (i + 0.5), G + 0.55 + s * (j + 0.5)
            if i + j < n - 1:
                m.upright((u - s / 2, by - 0.002), (u + s / 2, by - 0.002), zz - s / 2, zz + s / 2, GOLD)
                if (i * 3 + j * 5) % 4 < 2:
                    disc(m, u, by - 0.004, zz, s * (0.28 + 0.05 * ((i + j) % 3)), BLUE)
            else:
                disc(m, u, by - 0.004, zz, s * 0.34, GOLD)
    m.upright((4.12, by - 0.002), (5.7, by - 0.002), G, G + 0.55, ("satin", "#003674"))
    m.upright((FACE - 0.005, by), (FACE - 0.005, -17.8), G, CEIL, BLUE)
    B.stop((FACE, by), (FACE, -17.0), G - 0.2, CEIL)
    m.picture("info", (FACE - 0.010, -14.35), (FACE - 0.010, -16.45), G + 2.0, G + 2.3)
    m.box(5.28, -17.9, CEIL - 0.62, FACE, by, CEIL, CONCRETE_BEAM, skip="ET", grain=(0, 1, 0))
    # back of the box towards the link
    wall(B, (FACE, -12.70), (1.35, -12.70), G, CEIL, WHITE, base=BASE)
    for u, v in ((2.35, -16.7), (3.05, -14.95), (4.75, -16.3)):
        B.prop("globe_pendant", u, v, CEIL, 0)
    slot_light(B, (2.1, -14.1, CEIL), (5.2, -14.1, CEIL), 0.06, 1500, 3600)
    downlight(B, 3.55, -16.7, CEIL, 0.2, 900, 3300)
    B.prop("poster_stand", 1.15, -17.9, G, 250)


def disc(m, u, v, z, r, s, n=12):
    m.face([(u + r * math.cos(2 * math.pi * i / n), v, z + r * math.sin(2 * math.pi * i / n)) for i in range(n)], s)


def drop(B):
    """0.81 m down to Union Square: wide steps in the middle, a ramp of 1:12 along the glass side, rails elsewhere."""
    m = B.m
    n, r, t = 5, (G - SQ) / 5, 0.34
    v0, v1 = STEPS
    flight(B, "square.steps", (DROP - (n - 1) * t, (v0 + v1) / 2), (1, 0), v1 - v0, SQ, n, r, t, side=("cast", "#b5b1a6"), under=SQ, curb=0.16)
    w, r0, r1 = RAMP
    B.walk("square.ramp", rect(w, r0 - 0.05, DROP + 0.02, r1 + 0.05), slope=(0, r0, SQ, 0, r1, G))
    m.face([(w, r0, SQ), (DROP, r0, SQ), (DROP, r1, G), (w, r1, G)], T_GREY)
    B.walk("square.landing", rect(w, r1 - 0.02, DROP + 0.05, STEPS[0]), G)
    m.flat(rect(w, r1, DROP, STEPS[0]), G, T_GREY)
    side_ = ("cast", "#b5b1a6")
    m.face([(w, r1, SQ), (w, r0, SQ), (w, r1, G)], side_)
    m.upright((w, STEPS[0]), (w, r1), SQ, G, side_)
    m.face([(DROP, r0, SQ), (DROP, r1, G), (DROP, r0, G)], side_)
    m.upright((DROP, r0), (DROP, SOUTH[0][1]), SQ, G, side_)
    m.upright((DROP, 10.70), (DROP, v1), SQ, G, side_)
    rail = lambda pts: railing(B, pts, step=1.3, lo=SQ - 0.3)
    rail([(w + 0.06, r0, SQ), (w + 0.06, r1, G), (w + 0.06, STEPS[0] + 0.06, G), (DROP - 0.1, STEPS[0] + 0.06, G)])
    rail([(DROP + 0.06, SOUTH[0][1] + 0.1, G), (DROP + 0.06, r1, G)])
    rail([(DROP + 0.06, v1 + 0.02, G), (DROP + 0.06, 10.62, G)])
    for v in (v0 + 2.7, v1 - 2.7):                           # handrails on the steps
        foot, top = (DROP - (n - 1) * t - 0.3, v, SQ + 0.9), (DROP + 0.05, v, G + 0.92)
        m.tube([(foot[0], v, SQ), foot, top, (top[0] + 0.3, v, top[2]), (top[0] + 0.3, v, G)], 0.021, "steel", 8)
        B.stop((foot[0], v), (top[0] + 0.3, v), SQ - 0.1, G + 0.95, clear=True)


def stair(B):
    """Open stair from the link to the upper floor: two flights side by side, a landing at half height on a mahogany box."""
    m = B.m
    u0, v0, u1, v1 = WELL
    n, t = 13, 0.30
    r = (UP - G) / 26
    run = (n - 1) * t
    w = 1.6
    va, vb = v1 - w / 2, v0 + w / 2
    hl = G + n * r
    ul = u1 - run                                           # east edge of the landing
    flight(B, "stair.link.a", (u1, va), (-1, 0), w, G, n, r, t, side=("satin", "#30363a"), waist=0.22, under=G)
    flight(B, "stair.link.b", (ul, vb), (1, 0), w, hl, n, r, t, side=("satin", "#30363a"), waist=0.22)
    plate(B, "stair.link.l", rect(u0, v0, ul, v1), hl, 0.22, ("terrazzo_step", "#cfcab6"), side=("satin", "#30363a"))
    m.box(u0 + 0.05, v0 + 0.05, G, ul - 0.05, v1 - 0.05, hl - 0.22, MAHOG, skip="TB")
    B.block(rect(u0 + 0.05, v0 + 0.05, ul - 0.05, v1 - 0.05), G - 0.2, hl - 0.25)
    e, lip = 0.065, 0.05
    railing(B, [(u1 + t, v1 - e, G), (ul, v1 - e, hl + lip), (u0 + e, v1 - e, hl + lip), (u0 + e, v0 + e, hl + lip), (ul + t, v0 + e, hl + lip), (u1, v0 + e, UP + lip)], step=1.15, inner=(-0.08, 0.84))
    railing(B, [(u1 + t, va - w / 2 + e, G), (ul, va - w / 2 + e, hl + lip), (ul, vb + w / 2 - e, hl + lip), (u1, vb + w / 2 - e, UP + lip)], step=1.15, inner=(0.08, 0.84))
    fascia(B, [(u1, v0), (u0, v0), (u0, v1), (u1, v1), (u1, vb + w / 2)], UP, CEIL)
    B.walk("stair.link.top", rect(u1 - 0.12, v0, u1 + 0.3, vb + w / 2), UP)


def upper(B):
    B.on("upper")
    m = B.m
    holes = [rect(*WELL), VOID_S]
    m.flat(UPPER, UP, ("terrazzo", "#c9c6bb"), holes=holes)
    B.walk("link.u", UPPER, UP, holes=holes)
    fascia(B, VOID_S, UP, CEIL)
    fascia(B, VOID_N, UP, CEIL)
    fascia(B, [(-8.35, -21.90), (1.15, -21.90)], UP, CEIL)
    # the long mahogany balustrade of the west walkway
    a, b = -16.20, -0.90
    u, zb, zt = -8.55, 3.22, UP + 1.10
    k = 10
    for i in range(k):
        v, q = a + (b - a) * i / k + 0.008, a + (b - a) * (i + 1) / k - 0.008
        m.upright((u + 0.02, v), (u + 0.02, q), zb, zt, MAHOG, grain=(0, 1, 0), shift=(0.37 * i % 1.2, 0.61 * i % 1.2))
        m.upright((u - 0.12, q), (u - 0.12, v), UP, zt, MAHOG, grain=(0, 1, 0), shift=(0.17 * i % 1.2, 0.31 * i % 1.2))
    m.upright((u + 0.005, a), (u + 0.005, b), zb, zt, ("satin", "#2b1710"))
    m.upright((u - 0.12, b), (u - 0.12, a), zb, CEIL, WHITE)
    m.box(u - 0.14, a, zt, u + 0.04, b, zt + 0.05, ("mahogany", "#ffdcb8"), grain=(0, 1, 0))
    m.face([(u - 0.12, a, zb), (u - 0.12, b, zb), (u + 0.02, b, zb), (u + 0.02, a, zb)], ("satin", "#c9a77d"))
    for v, q in ((a, 1), (b, -1)):
        f = [(u - 0.12, v, zb), (u + 0.02, v, zb), (u + 0.02, v, zt), (u - 0.12, v, zt)]
        m.face(f if q > 0 else f[::-1], MAHOG, grain=(0, 0, 1))
    B.stop((u, a), (u, b), UP - 0.3, zt)
    # walls
    top = TOP
    # west: open to the foyer of the ballroom
    wall(B, (-20.0, -4.55), (-20.0, -3.40), UP, top, WHITE, base=BASE)                     # corner of the foyer, and the step down to its ceiling
    m.upright((-20.0, F.arc_w(-20.0)), (-20.0, -4.55), 8.45, top, WHITE)
    wall(B, (-20.0, -3.40), (-11.90, -3.40), UP, top, WHITE, gaps=[Gap(1.6, 2.6, UP, UP + 2.14), Gap(4.4, 5.4, UP, UP + 2.14)], base=BASE)
    for i, s in enumerate((1.6, 4.4)):
        door_shut(B, "wc.lu%d" % (i + 1), (-20.0 + s, -3.40), (-19.0 + s, -3.40), UP, 2.14, "wc.link", "link.u", "Restroom")
        B.prop("plate_wc", -18.65 + s, -3.42, UP + 1.6, 270)
    wall(B, (-11.90, -3.40), (-11.90, 17.90), UP, top, WHITE, gaps=[Gap(13.0, 14.0, UP, UP + 2.14)], base=BASE)
    door_shut(B, "stair.nu", (-11.90, 9.60), (-11.90, 10.60), UP, 2.14, "stair.n", "link.u", "Stairs", vision=(0.12, 0.9, 1.8))
    wall(B, (UFACE, 17.90), (UFACE, 6.95), UP, top, WHITE, gaps=[Gap(4.6, 6.5, UP, UP + 2.14)], base=BASE)
    door_shut(B, "meeting4", (UFACE, 13.30), (UFACE, 11.40), UP, 2.14, "meeting4", "link.u", "Meeting room", vision=(0.14, 0.9, 1.9))
    wall(B, (UFACE, 2.80), (UFACE, -17.00), UP, top, WHITE, gaps=[Gap(4.0, 5.9, UP, UP + 2.14), Gap(13.4, 15.3, UP, UP + 2.14)], base=BASE)
    for i, s in enumerate((4.0, 13.4)):
        if i == 0:
            door_open(B, "meeting3.w", (UFACE, 2.80 - s), (UFACE, 0.90 - s), UP, 2.14, "meeting3", "link.u", "Meeting Room 3")
        else:
            door_shut(B, "meeting2.w", (UFACE, 2.80 - s), (UFACE, 0.90 - s), UP, 2.14, "meeting2", "link.u", "Meeting room", vision=(0.14, 0.9, 1.9))
        B.prop("plate_room", UFACE - 0.01, 0.55 - s, UP + 1.5, 180)
    for v0, v1 in ((6.95, 2.80), (-17.0, -21.70)):          # over the openings to the two corridors
        wall(B, (UFACE, v0), (UFACE, v1), UP + 2.9, top, NAVY, back=NAVY)
    wall(B, (1.46, 17.90), (UFACE, 17.90), UP, top, WHITE, base=BASE)
    wall(B, (UFACE, -21.70), (1.15, -21.70), UP, top, WHITE, gaps=[Gap(1.5, 3.4, UP, UP + 2.14)], base=BASE)
    door_shut(B, "meeting1", (UFACE - 1.5, -21.70), (UFACE - 3.4, -21.70), UP, 2.14, "meeting1", "link.u", "Meeting room", vision=(0.14, 0.9, 1.9))
    wall(B, (-8.42, -21.82), (-12.85, -20.26), UP, top, WHITE, base=BASE)
    # glass that belongs to the exterior stops a body too
    B.stops(glass_line(-20.0, -12.9), UP - 0.3, top, clear=True)
    B.stop((-8.35, -21.95), (1.15, -21.95), UP - 0.3, top, clear=True)
    railing(B, [(-8.7, 17.80, UP), (-11.8, 17.80, UP)], glass=False, lo=UP - 0.3)


def roof(B):
    m = B.m
    u0, u1 = F.L_TEETH_U
    ring = glass_line(-20.0, -12.9, inset=0.05) + [(-8.40, -22.05), (UFACE, -22.05), (UFACE, 18.25), (-11.90, 18.25), (-11.90, -3.40), (-20.0, -3.40)]
    ceiling(B, ring, TOP, holes=[rect(u0, a, u1, b) for a, b in F.L_TEETH])
    lo, hi = 9.5, 11.7
    for a, b in F.L_TEETH:
        for p, q in (((u1, a), (u0, a)), ((u1, b), (u1, a)), ((u0, a), (u0, b)), ((u0, b), (u1, b))):
            m.upright(p, q, TOP, lo, "skywell")
        m.face([(u0, a, lo), (u0, b, hi), (u1, b, hi), (u1, a, lo)], "skywell", grain=(0, 1, 0))
        for u, sg in ((u0, 1), (u1, -1)):
            f = [(u, a, lo), (u, b, lo), (u, b, hi)]
            m.face(f if sg > 0 else f[::-1], "skywell")
        for k in range(7):
            u = u0 + (u1 - u0) * k / 6
            m.box(u - 0.03, b - 0.06, lo, u + 0.03, b, hi, ("satin", "#e9ebea"), skip="TB")
        m.upright((u1, b - 0.03), (u0, b - 0.03), lo, hi, "glass_sky")
        B.window(((u0 + u1) / 2, (a + b) / 2, TOP + 0.02), (0, 0, -1), 8.4, 4.4, 0.45)
    B.window((-3.6, -22.0, 6.9), (0, 1, 0), 9.4, 4.0, 0.5)
    B.window((-3.7, 18.2, 6.9), (0, -1, 0), 9.6, 4.0, 0.5)
    B.window((-16.4, F.arc_w(-16.4) + 0.1, 6.8), (0.31, 0.95, 0), 7.0, 3.6, 0.25)
    spots_grid(B, -19.4, -17.0, 5.4, 17.6, TOP, 3.6, 3.7, lm=2200, skip=[(u0 - 0.3, a - 0.3, u1 + 0.3, b + 0.3) for a, b in F.L_TEETH] + [(-20.0, -3.6, -11.7, 18.3), (-20, -23, -8, -19.5)])


def furniture(B):
    B.on("ground")
    def group(u, v, turn, n=4, item="table_round", tint=0):
        B.prop(item, u, v, G, turn)
        for i in range(n):
            a = math.radians(turn + 360 * i / n + (7 if i % 2 else -5))
            r = 0.86 + 0.05 * ((i * 3 + int(abs(u) * 10)) % 3)
            B.prop("chair_shell", u + math.cos(a) * r, v + math.sin(a) * r, G, math.degrees(a) + 180 + (6 if i % 3 else -9), tint)
    for i, (u, v) in enumerate(((-17.4, -9.9), (-14.9, -10.6), (-16.2, -7.4), (-17.5, 4.4), (-14.9, 4.0), (-17.2, 7.4), (-14.9, 8.0), (-10.9, 8.9), (-10.7, 3.9), (-5.9, 7.4), (-2.9, 4.0))):
        group(u, v, 20 + 37 * i)
    B.prop("sofa_low", 0.95, 14.2, G, 180, 0)
    B.prop("sofa_low", 0.95, 16.6, G, 180, 0)
    B.prop("table_low", -0.35, 15.4, G, 0)
    B.prop("lounge_round", -1.7, 15.5, G, 0, 2)
    B.prop("planter", 1.45, 12.6 + 0.55, G, 0)
    B.prop("planter", FACE - 0.4, -10.1, G, 0)
    B.prop("bin_grey", FACE - 0.28, -9.9, G, 180)
    B.prop("bin_grey", -8.6, 11.3, G, 0)
    for v in (-3.6, -5.9, -8.0):
        B.prop("cube_grey", FACE - 0.6, v, G, 3)
    B.prop("poster_stand", -7.6, -20.9, G, 60)


def rooms(B):
    B.room("link", "lobby", GROUND, G, CEIL, "Student Union junction", level="ground")
    B.room("info", "service", rect(1.35, -17.0, FACE, -12.70), G, CEIL, "Information Center", level="ground")
    B.room("link.void", "atrium", VOID_S, CEIL, 9.45, "Junction", level="ground")
    B.room("link.void.n", "atrium", VOID_N, CEIL, 9.45, "Junction", level="ground")
    B.room("link.u", "corridor", UPPER, UP, TOP, "Upper junction", level="upper")
    B.room("link.glass", "atrium", [(-8.35, -22.05), (1.15, -22.05), (1.15, -21.85), (-8.35, -21.85)], CEIL, TOP, level="upper")
