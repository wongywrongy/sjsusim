"""Ground floor of the 1969 building round the atrium: the main corridor with its shop fronts, the study space, the north
corridor, the way east past the bookstore to the glass lobby; and the two upper corridors that lead from the atrium to the bridges."""
import math

from ..kit.mesh import rect
from ..kit.mesh import area2
from ..kit.parts import Gap, door_shut, wall
from . import facts as F
from .atrium import CEIL_G, CEIL_U, E_G, N_G, W_G, W_U
from .common import *
from .link import FACE, UFACE

G, UP = F.GROUND, F.UPPER
V0 = F.A_V0
S1, S2, S3, S4 = -22.20, -21.90, -19.85, -21.00             # south wall: west part, middle, in front of the covered court, east part
CROSS = ((3.2, T_LIGHT), (1.6, T_GREY), (4.0, T_LIGHT), (1.0, T_DARK))
MAIN = [(FACE, S1), (24.7, S1), (24.7, -24.2), (28.2, -24.2), (28.2, S2), (36.6, S2), (36.6, S3), (44.1, S3), (44.1, S4), (E_G, S4), (E_G, V0), (FACE, V0)]
STUDY = [(5.85, -16.85), (15.6, -16.85), (15.6, 1.70), (5.85, 1.70)]
NORTH = [(2.10, 1.70), (W_G, 1.70), (W_G, N_G), (2.10, N_G)]


def strips(B, ring, h, pattern, start):
    """Bands across u through any outline."""
    x, i, end = start, 0, max(p[0] for p in ring)
    while x < end:
        w, s = pattern[i % len(pattern)]
        r = clip(ring if area2(ring) > 0 else ring[::-1], 0, x, x + w)
        if len(r) > 2:
            B.m.flat(r, h, s)
        x, i = x + w, i + 1


def lines(B, u0, u1, v, every=4.9, h=None):
    """Fluorescent lines along a corridor, hung just below the ribs."""
    n = max(1, round((u1 - u0) / every))
    z = (CEIL_G if h is None else h) - 0.50
    for i in range(n):
        u = u0 + (u1 - u0) * (i + 0.5) / n
        strip_light(B, (u - 1.8, v, z), (u + 1.8, v, z), r=0.05, lm=2600, k=3400)


def build(B):
    main(B)
    north(B)
    east(B)
    upper(B)


def main(B):
    B.zone("corridor", sees=["link", "atrium", "east", "north"])
    B.on("ground")
    m = B.m
    strips(B, MAIN, G, CROSS, FACE)
    B.walk("corridor", [(FACE - 0.05, S1), *MAIN[1:9], (E_G + 0.05, S4), (E_G + 0.05, V0 + 0.05), (FACE - 0.05, V0 + 0.05)], G)
    ribs(B, FACE, S1, 24.7, V0, CEIL_G, across="v")
    ribs(B, 24.7, -24.2, 28.2, V0, CEIL_G, across="v")
    ribs(B, 28.2, S2, E_G, V0, CEIL_G, across="v")
    m.upright((FACE, S1), (FACE, V0), 3.70, CEIL_G, NAVY)
    # north side
    bay_wall(B, (FACE, V0), (W_G, V0), G, CEIL_G, [
        (0, 0.6, "column"), (0.6, 4.4, "teal", dict(yellow=(1.4, 2.0))), (4.4, 6.3, "open", dict(back=False)), (6.3, 9.1, "white"), (9.1, 10.4, "column"),
        (10.4, 14.6, "teal", dict(yellow=(2.6, 3.4))), (14.6, 17.4, "door", dict(w=1.9, room="room18", name="Student services", vision=(0.14, 0.9, 1.9))), (17.4, 18.9, "white"), (18.9, None, "column")], id="cn")
    # south side, east to west
    bay_wall(B, (24.7, S1), (FACE, S1), G, CEIL_G, [
        (0, 1.6, "white"), (1.6, 4.2, "door", dict(w=1.9, room="room21", name="Student activities", vision=(0.14, 0.9, 1.9))), (4.2, 8.65, "store", dict(step=1.5, head=2.75, room_paint="#c4b48c")),
        (8.65, 9.9, "column"), (9.9, 12.9, "teal"), (12.9, 15.9, "door", dict(w=1.02, room="room20", name="Meeting room")), (15.9, 18.4, "white"), (18.4, None, "column")], id="cs")
    # restrooms behind a short passage
    wall(B, (24.7, -24.2), (24.7, S1), G, CEIL_G, WHITE, base=BASE)
    bay_wall(B, (28.2, -24.2), (24.7, -24.2), G, CEIL_G, [(0, 1.75, "door", dict(room="wc.g1", name="Restroom")), (1.75, None, "door", dict(room="wc.g2", name="Restroom"))], id="cw")
    wall(B, (28.2, S2), (28.2, -24.2), G, CEIL_G, WHITE, base=BASE)
    for u in (26.0, 27.75):
        B.prop("plate_wc", u - 0.24, -24.19, G + 1.6, 90)
    bay_wall(B, (36.6, S2), (28.2, S2), G, CEIL_G, [(0, 0.8, "column"), (0.8, 5.2, "teal", dict(yellow=(2.0, 2.7))), (5.2, None, "white")], id="cm")
    wall(B, (36.6, S3), (36.6, S2), G, CEIL_G, WHITE, base=BASE)
    # glass doors to the covered court: the exterior draws the leaves, they stay shut
    wall(B, (44.1, S3), (36.6, S3), G, CEIL_G, CONCRETE, gaps=[Gap(44.1 - 41.35, 44.1 - 39.15, G, G + 2.25)], stop=False)
    B.stop((44.1, S3), (36.6, S3), G - 0.2, CEIL_G)
    exit_sign(B, 40.25, S3 + 0.4, G + 2.95, 90)
    wall(B, (44.1, S4), (44.1, S3), G, CEIL_G, WHITE, base=BASE)
    wall(B, (E_G, S4), (44.1, S4), G, CEIL_G, WHITE, base=BASE)
    # what hangs on the walls and stands along them
    m.picture("arrows", (19.6, V0 - 0.012), (21.6, V0 - 0.012), G + 2.72, G + 3.68)
    m.picture("map", (12.35, V0 - 0.012), (13.5, V0 - 0.012), G + 0.9, G + 2.45)
    B.prop("plate_lift", 32.75, V0 - 0.01, G + 1.6, 270)
    B.prop("poster_stand", 23.9, V0 - 0.8, G, 250)
    B.prop("bin_grey", 28.6, S2 + 0.28, G, 90)
    B.prop("bin_grey", 7.3, S1 + 0.28, G, 90)
    for u in (30.4, 33.1):
        B.prop("sofa_low", u, S2 + 0.5, G, 90, 0)
    B.prop("table_low", 31.75, S2 + 0.55, G, 0)
    B.prop("planter", 34.9, S2 + 0.4, G, 0)
    exit_sign(B, 9.0, -19.6, CEIL_G - 0.42, 0)
    exit_sign(B, 24.0, -19.6, CEIL_G - 0.42, 0)
    B.window((40.25, S3 + 0.1, G + 1.2), (0, 1, 0), 2.0, 2.1, 0.35)
    lines(B, FACE, E_G, (S1 + V0) / 2 + 0.3)
    B.room("corridor", "corridor", MAIN, G, CEIL_G, "Main corridor", level="ground")


def north(B):
    B.zone("north", sees=["link", "atrium", "corridor"])
    B.on("ground")
    m = B.m
    m.flat(STUDY, G, ("carpet", "#8d8f88"))
    B.walk("study", [(5.85, -16.85), (15.6, -16.85), (15.6, 1.75), (5.85, 1.75)], G, feel="carpet")
    B.walk("study.door", rect(FACE + 4.4, V0 - 0.05, FACE + 6.3, -16.80), G)
    m.flat(rect(FACE + 4.4, V0, FACE + 6.3, -16.85), G, T_GREY)
    strips(B, NORTH, G, CROSS, 2.1)
    m.flat(rect(1.95, 2.70, 2.10, 5.00), G, T_GREY)
    B.walk("north", [(1.90, 2.70), (2.10, 2.70), (2.10, 1.65), (W_G + 0.05, 1.65), (W_G + 0.05, N_G), (2.10, N_G), (2.10, 5.00), (1.90, 5.00)], G)
    ribs(B, 5.85, -16.85, 15.6, 1.70, CEIL_G, across="u")
    ribs(B, 2.10, 1.70, W_G, N_G, CEIL_G, across="v")
    # way in from the link
    m.upright((2.10, 2.70), (1.95, 2.70), G, G + 2.7, WHITE)
    m.upright((1.95, 5.00), (2.10, 5.00), G, G + 2.7, WHITE)
    m.face([(1.95, 5.0, G + 2.7), (2.10, 5.0, G + 2.7), (2.10, 2.7, G + 2.7), (1.95, 2.7, G + 2.7)], NAVY)
    wall(B, (2.10, 1.70), (2.10, 2.70), G, CEIL_G, WHITE, base=BASE)
    wall(B, (2.10, 2.70), (2.10, 5.00), G + 2.7, CEIL_G, NAVY)
    wall(B, (2.10, 5.00), (2.10, N_G), G, CEIL_G, WHITE, base=BASE)
    # north corridor
    bay_wall(B, (2.10, N_G), (W_G, N_G), G, CEIL_G, [
        (0, 0.9, "white"), (0.9, 2.9, "door", dict(room="room12", name="Resource center", vision=(0.12, 0.9, 1.8))), (2.9, 4.2, "column"), (4.2, 9.6, "store", dict(step=1.35, head=3.4, room_paint="#aeb795")), (9.6, 12.1, "white"),
        (12.1, 14.9, "door", dict(w=1.9, room="room13", name="Student government")), (14.9, 16.2, "column"), (16.2, 21.4, "teal", dict(yellow=(1.5, 2.3))), (21.4, None, "white")], id="nn")
    bay_wall(B, (W_G, 1.70), (15.6, 1.70), G, CEIL_G, [(0, 0.7, "column"), (0.7, 2.4, "white"), (2.4, 5.4, "store", dict(step=1.5, head=3.4, depth=2.0, room_paint="#c4b48c")), (5.4, 8.8, "teal", dict(yellow=(2.1, 2.8))), (8.8, None, "white")], id="ns")
    wall(B, (5.85, 1.70), (2.10, 1.70), G, CEIL_G, WHITE, base=BASE)
    # study space
    bay_wall(B, (15.6, 1.70), (15.6, -16.85), G, CEIL_G, [
        (0, 2.8, "white"), (2.8, 5.9, "door", dict(room="room17", name="Study room", vision=(0.14, 0.9, 1.9))), (5.9, 9.0, "store", dict(step=1.55, head=2.75, depth=2.0, room_paint="#aeb795")), (9.0, 12.7, "white"), (12.7, 14.0, "column"), (14.0, None, "white")], id="se")
    bay_wall(B, (15.6, -16.85), (5.85, -16.85), G, CEIL_G, [(0, 3.7, "white"), (3.6, 5.5, "open", dict(back=False)), (5.5, None, "white")], id="ss")
    bay_wall(B, (5.85, -16.85), (5.85, 1.70), G, CEIL_G, [(0, 4.6, "white"), (4.6, 5.9, "column"), (5.9, 14.4, "white"), (14.4, 15.7, "column"), (15.7, None, "white")], id="sw")
    for u in (FACE + 4.4, FACE + 6.3):                       # reveals of the opening to the main corridor
        q = [(u, V0), (u, -16.85)]
        m.upright(*(q if u > 11 else q[::-1]), G, G + 2.62, WHITE)
    m.face([(FACE + 4.4, V0, G + 2.62), (FACE + 4.4, -16.85, G + 2.62), (FACE + 6.3, -16.85, G + 2.62), (FACE + 6.3, V0, G + 2.62)], NAVY)
    chairs = lambda u, v, t: [B.prop("chair_shell", u + 0.62 * s, v + o, G, 180 if s > 0 else 0, t) for s in (-1, 1) for o in (-0.38, 0.38)]
    for i, v in enumerate((-14.4, -11.3, -8.2)):
        for u in (8.2, 12.9):
            B.prop("table_study", u, v, G, 0)
            chairs(u, v, 1)
            B.prop("linear_pendant", u, v, CEIL_G - 0.42, 0)
    for i, (u, v) in enumerate(((7.3, -4.6), (9.2, -4.4), (7.4, -2.6), (9.3, -2.3))):
        B.prop("lounge_round", u, v, G, (-50, 230, 40, 130)[i], 3)
    B.prop("table_low", 8.3, -3.5, G, 0)
    for i, (u, v) in enumerate(((12.6, -4.3), (12.6, -1.6))):
        B.prop("table_round", u, v, G, 0)
        for y in (30, 120, 210, 300):
            a = math.radians(y + 11 * i)
            B.prop("chair_shell", u + 0.9 * math.cos(a), v + 0.9 * math.sin(a), G, y + 11 * i + 180, 1)
    B.prop("globe_pendant", 8.3, -3.5, CEIL_G - 0.42, 0)
    B.prop("globe_pendant", 12.6, -4.3, CEIL_G - 0.42, 0)
    B.prop("globe_pendant", 12.6, -1.6, CEIL_G - 0.42, 0)
    B.prop("shelf_low", 6.05, -13.4, G, 0)
    B.prop("shelf_low", 6.05, -14.35, G, 0)
    B.prop("planter", 15.2, -16.4, G, 0)
    B.prop("bin_grey", 15.3, -10.6, G, 180)
    B.prop("lounge_round", 20.4, 2.4, G, 90, 0)
    B.prop("lounge_round", 18.9, 2.4, G, 90, 0)
    exit_sign(B, 3.3, 4.0, CEIL_G - 0.42, 0)
    lines(B, 2.1, W_G, 3.9)
    B.room("study", "study", STUDY, G, CEIL_G, "Study space", level="ground", seats=36)
    B.room("study.way", "corridor", rect(FACE + 4.4, V0, FACE + 6.3, -16.85), G, G + 2.62, level="ground")
    B.room("north", "corridor", [(1.95, 2.70), (2.10, 2.70), (2.10, 1.70), (W_G, 1.70), (W_G, N_G), (2.10, N_G), (2.10, 5.0), (1.95, 5.0)], G, CEIL_G, "North corridor", level="ground")


ES = -20.90                                                 # south wall of the corridor and the lobby
def lobby_glass(n=8, inset=0.25):
    return [(73.75 + (99.45 - 73.75) * i / n, F.arc_e(73.75 + (99.45 - 73.75) * i / n) - inset) for i in range(n + 1)]


def east(B):
    """Past the bookstore's windows to the lobby behind the long bent glass."""
    B.zone("east", sees=["corridor", "atrium"], first=True)
    B.on("ground")
    m = B.m
    arc = lobby_glass()
    lob = [(69.6, V0), (69.6, -9.70), (73.55, -9.70), (73.55, arc[0][1])] + arc[1:]
    ring = [(E_G, S4), (66.4, S4), (66.4, ES + 0.6), (94.9, ES + 0.6), (94.9, ES - 0.5), (99.4, ES - 0.5)] + [p for p in reversed(lob)] + [(E_G, V0)]
    strips(B, ring, G, CROSS, E_G)
    B.walk("east", [(E_G - 0.05, S4), *ring[1:-1], (E_G - 0.05, V0)], G)
    top = 4.40
    ribs(B, E_G, S4, 66.4, V0, CEIL_G, across="v")
    m.upright((66.4, S4), (66.4, V0), 3.9, CEIL_G, NAVY)
    m.upright((66.4, V0), (66.4, S4), 3.9, CEIL_G, NAVY)
    lobby_ring = [(66.4, ES + 0.6), (94.9, ES + 0.6), (94.9, ES - 0.5), (99.4, ES - 0.5)] + [p for p in reversed(lob)] + [(66.4, V0)]
    ceiling(B, lobby_ring, 3.9)
    # bookstore
    cut = 63.40
    bay_wall(B, (E_G, V0), (cut, V0), G, CEIL_G, [
        (0, 6.4, "store", dict(step=1.6, head=3.4, depth=0)), (6.4, 8.8, "store", dict(step=1.2, head=3.4, depth=0)), (8.8, 10.0, "column"), (10.0, 14.9, "store", dict(step=1.23, head=3.4, depth=0)),
        (14.9, None, "store", dict(step=1.7, head=3.4, depth=0))], id="en")
    m.picture("bookstore", (51.6, V0 - 0.02), (56.4, V0 - 0.02), G + 3.46, G + 3.98)
    for u in (51.95, 53.15):                                 # its doors are shut
        m.cyl((u + 0.12, V0 - 0.02, G + 0.8), (u + 0.12, V0 - 0.02, G + 1.4), 0.014, "steel", 8)
    m.picture("closed", (52.2, V0 - 0.02), (52.8, V0 - 0.02), G + 1.45, G + 1.75)
    room = rect(E_G + 0.1, V0 + 0.15, cut, V0 + 9.0)
    m.flat(room, G + 0.002, ("carpet", "#6a6f78"))
    m.flat(room, 3.76, ("acoustic", "#d8d6ce"), up=False)
    for a, b in (((E_G + 0.1, V0 + 0.15), (E_G + 0.1, V0 + 9.0)), ((E_G + 0.1, V0 + 9.0), (cut, V0 + 9.0)), ((cut, V0 + 9.0), (cut, V0 + 0.15))):
        m.upright(a, b, G, 3.76, ("paint", "#e8e4d8"))
        B.stop(a, b, G - 0.2, 3.76)
    m.upright((55.2, V0 + 0.16), (53.8, V0 + 0.16), G, 3.76, ("paint", "#e8e4d8"))
    m.upright((46.0, V0 + 8.98), (62.8, V0 + 8.98), G + 2.5, 3.5, ("satin", "#1d3557"))
    for i in range(6):
        for j in range(3):
            u, v = 47.6 + 2.75 * i, V0 + 2.6 + 2.0 * j
            if j == 0 and i in (2, 3):
                B.prop("table_sq", u, v, G, 0)
            else:
                B.prop("shelf_goods", u, v, G, 90)
    for i in range(12):
        B.prop("shelf_low", 46.9 + 1.0 * i + (3.0 if i > 5 else 0), V0 + 8.75, G, 270)
    for u in (48.5, 51.5, 54.5, 57.5, 60.5):
        for v in (V0 + 2.6, V0 + 5.6):
            B.light("panel", (u, v, 3.7), 3000, 4000)
            m.flat(rect(u - 0.6, v - 0.15, u + 0.6, v + 0.15), 3.75, "lamp_soft", up=False)
    B.room("bookstore", "shop", room, G, 3.76, "Bookstore", level="ground")
    # corner with the stair and the lift
    wall(B, (cut, V0), (65.0, V0), G, CEIL_G, CONCRETE)
    wall(B, (65.0, V0), (69.6, V0), G, CEIL_G, WHITE, gaps=[Gap(1.8, 3.7, G, G + 2.14)], base=BASE)
    door_shut(B, "east.stairs", (66.8, V0), (68.7, V0), G, 2.14, "stair.e", "east.lobby", "Stairs", vision=(0.14, 0.9, 1.9))
    B.prop("plate_stairs", 69.1, V0 - 0.01, G + 1.6, 270)
    wall(B, (69.6, V0), (69.6, -9.70), G, 3.9, WHITE, base=BASE)
    wall(B, (69.6, -9.70), (73.55, -9.70), G, 3.9, CONCRETE, gaps=[Gap(1.1, 2.4, G, G + 2.12)])
    for a, b in ((70.7, 71.345), (71.355, 72.0)):
        m.upright((a, -9.60), (b, -9.60), G, G + 2.12, "steel")
    B.doors.append(dict(id="lift.east", kind="shut", a=[70.7, -9.7], b=[72.0, -9.7], h=G, height=2.12, level="ground", outside=None, out=[0, 1], room="lift.e", name="Lift"))
    B.prop("plate_lift", 72.4, -9.71, G + 1.6, 270)
    wall(B, (73.55, -9.70), (73.55, arc[0][1]), G, 3.9, WHITE, back=WHITE, t=0.1)
    # south side, east to west
    wall(B, (99.4, ES - 0.5), (94.9, ES - 0.5), G, 3.9, WHITE, base=BASE)
    wall(B, (94.9, ES - 0.5), (94.9, ES + 0.6), G, 3.9, WHITE, base=BASE)
    bay_wall(B, (94.9, ES + 0.6), (66.4, ES + 0.6), G, 3.9, [
        (0, 4.0, "door", dict(w=1.9, room="room25", name="Offices", plain=True)), (4.0, 9.0, "plain"), (9.0, 12.4, "teal", dict(yellow=(1.2, 1.9))), (12.4, 15.4, "plain"),
        (15.4, 18.4, "door", dict(w=1.02, room="room24", name="Office", plain=True)), (18.4, 22.8, "plain"), (22.8, 25.6, "door", dict(room="wc.g3", name="Restroom", plain=True)), (25.6, None, "door", dict(room="wc.g4", name="Restroom", plain=True))], id="es")
    for u in (71.6, 68.9):
        B.prop("plate_wc", u - 1.0, ES + 0.61, G + 1.6, 90)
    wall(B, (66.4, ES + 0.6), (66.4, S4), G, CEIL_G, WHITE)
    bay_wall(B, (66.4, S4), (E_G, S4), G, CEIL_G, [
        (0, 2.0, "white"), (2.0, 4.0, "teal"), (4.0, 8.6, "door", dict(w=1.9, room="room23", name="Cultural center", vision=(0.14, 0.9, 1.9))), (8.6, 11.4, "store", dict(step=1.4, head=2.75, room_paint="#c08a5a")), (11.4, 12.6, "column"),
        (12.6, 18.0, "teal", dict(yellow=(2.4, 3.1))), (18.0, 21.0, "white"), (21.0, None, "column")], id="ec")
    # the end wall round the east door belongs to the exterior; it stops a body on both sides of the opening
    spots_grid(B, 70.2, -20.0, 73.4, -10.2, 3.9, 3.0, 3.0)
    spots_grid(B, 74.0, -20.0, 99.0, -18.4, 3.9, 3.2, 2.0)
    for i in range(4):
        u = 77.0 + 5.3 * i
        v = F.arc_e(u) - 1.15
        B.prop("lounge_round", u, v, G, 255, 0)
        B.prop("lounge_round", u + 1.5, F.arc_e(u + 1.5) - 1.15, G, 255, 0)
        B.prop("table_low", u + 0.78, F.arc_e(u + 0.7) - 0.75, G, 0)
    B.prop("planter", 74.3, -12.3, G, 0)
    B.prop("planter", 98.6, -20.9, G, 0)
    B.prop("poster_stand", 70.3, -15.2, G, 0)
    B.prop("bin_grey", 74.6, ES + 0.9, G, 90)
    B.prop("sofa_low", 50.2, S4 + 0.5, G, 90, 0)
    exit_sign(B, 97.8, -19.4, 3.9, 0)
    lines(B, E_G, 66.4, (S4 + V0) / 2)
    exit_sign(B, 66.0, -19.0, CEIL_G - 0.42, 0)
    for i in range(4):
        u = 77.0 + 6.0 * i
        n = (u - F.E_C[0], F.arc_e(u) - F.E_C[1])
        k = math.hypot(*n)
        B.window((u, F.arc_e(u) - 0.1, 2.1), (n[0] / k, n[1] / k, 0), 5.8, 3.2, 0.55)
    B.window((99.3, -19.4, 1.7), (-1, 0, 0), 2.2, 2.3, 0.5)
    B.stops(arc, G - 0.2, 3.9, clear=True)
    B.room("east", "corridor", [(E_G, S4), (66.4, S4), (66.4, V0), (E_G, V0)], G, CEIL_G, "East corridor", level="ground")
    B.room("east.lobby", "lobby", lobby_ring, G, 3.9, "East lobby", level="ground")


def upper(B):
    B.zone("upper", sees=["link", "atrium"])
    h = B.on("upper")
    m = B.m
    s0, s1, n0, n1 = -21.70, -17.00, 2.80, 6.95
    for name, a, b in (("s", s0, s1), ("n", n0, n1)):
        r = rect(UFACE, a, W_U, b)
        strips(B, r, h, ((3.0, T_LIGHT), (1.2, T_GREY)), UFACE)
        B.walk("upper." + name, rect(UFACE - 0.05, a, W_U + 0.05, b), h)
        ribs(B, UFACE, a, W_U, b, CEIL_U, 0.5, 1.45, "v")
        B.room("upper." + name, "corridor", r, h, CEIL_U, "Upper corridor", level="upper")
        for u in (UFACE + 4.0, UFACE + 10.0, UFACE + 16.0):
            strip_light(B, (u - 1.8, (a + b) / 2, CEIL_U - 0.62), (u + 1.8, (a + b) / 2, CEIL_U - 0.62), r=0.05, lm=2400, k=3400)
    L = W_U - UFACE
    bay_wall(B, (UFACE, s1), (W_U, s1), h, CEIL_U, [(0, 1.2, "white"), (1.2, 5.4, "door", dict(w=1.9, room="meeting2", name="Meeting room", vision=(0.14, 0.9, 1.9))), (5.4, 8.9, "white"), (8.9, 10.2, "column"), (10.2, 13.4, "teal", dict(yellow=(1.1, 1.7))),
                                                   (13.4, 17.6, "door", dict(w=1.9, room="meeting2b", name="Meeting room", vision=(0.14, 0.9, 1.9))), (17.6, None, "white")], id="us.n")
    bay_wall(B, (W_U, s0), (UFACE, s0), h, CEIL_U, [(0, 0.6, "column"), (0.6, 6.0, "teal", dict(yellow=(2.2, 3.0))), (6.0, 9.6, "door", dict(w=1.9, room="meeting1", name="Meeting room", vision=(0.14, 0.9, 1.9))), (9.6, 10.9, "column"), (10.9, None, "white")], id="us.s")
    bay_wall(B, (UFACE, n1), (W_U, n1), h, CEIL_U, [(0, 5.0, "white"), (5.0, 8.4, "door", dict(w=1.9, room="meeting4", name="Meeting room", vision=(0.14, 0.9, 1.9))), (8.4, 8.9, "white"), (8.9, 10.2, "column"), (10.2, 16.4, "teal", dict(yellow=(3.0, 3.7))), (16.4, None, "white")], id="un.n")
    bay_wall(B, (W_U, n0), (UFACE, n0), h, CEIL_U, [(0, 4.2, "white"), (4.2, 8.0, "door", dict(w=1.9, room="meeting3", name="Meeting room", vision=(0.14, 0.9, 1.9))), (8.0, 9.6, "white"), (9.6, 10.9, "column"), (10.9, 15.0, "teal"), (15.0, None, "white")], id="un.s")
    for u, v, yaw in ((9.4, s0 + 0.45, 90), (20.9, n0 + 0.45, 90)):
        B.prop("sofa_low", u, v, h, yaw, 0)
    B.prop("bin_grey", 24.6, s0 + 0.3, h, 90)
    B.prop("planter", 6.5, n1 - 0.4, h, 0)
