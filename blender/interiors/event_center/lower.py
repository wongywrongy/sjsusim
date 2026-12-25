"""Court level: the lobby behind the doors to the entrance court, the passage under the west stand, the halls behind the two corner
entrances. The published ground plan fixes the walls to about a metre."""
from ..kit.mesh import rect
from ..kit.parts import Gap, door_shut, wall
from . import facts as F
from .half import text
from .look import *

BASE = (TILE, 0.16, 0.015)
TOP = F.HALL_TOP
PASS_TOP = 2.70
SILL = 0.17
WEST_END = -20.5                            # west wall of the halls
BACK = -24.5                                # south wall of the south hall
WAY = (11.3, 16.9)                          # the passage


def panel(B, u, v, h, along_u=True, lm=3000):
    a, b = (0.6, 0.3) if along_u else (0.3, 0.6)
    B.m.box(u - a, v - b, h - 0.02, u + a, v + b, h, ("satin", "#f0eee6"), skip="T")
    B.m.flat(rect(u - a + 0.03, v - b + 0.03, u + a - 0.03, v + b - 0.03), h - 0.024, "lamp_soft", up=False)
    B.light("panel", (u, v, h - 0.08), lm, 3500)


def hall(H):
    """Behind a corner entrance; the way through is on the right as you come from the floor."""
    H.on("ground")
    m = H.zone("lower")
    a, b = F.WALL_A[0], F.WALL_B[0]
    v0 = F.W_V
    ring = [(WEST_END, v0), (WEST_END, BACK), (F.S_U0, BACK), b, a]
    m.flat(ring, F.COURT, BROWN)
    m.flat(ring, TOP, ACOUSTIC, up=False)
    t = 0.15
    wall(H, (F.S_U0, b[1]), (F.S_U0, BACK), F.COURT, TOP, CREAM_L, t=t, base=BASE)
    back = [(2.2, 3.15), (6.4, 7.35)]
    wall(H, (F.S_U0, BACK), (WEST_END, BACK), F.COURT, TOP, CREAM_L, [Gap(p, q, F.COURT, F.COURT + 2.1) for p, q in back], t=t, base=BASE)
    for i, (p, q) in enumerate(back):
        door_shut(H, "@.low.wc.%d" % i, (F.S_U0 - p, BACK), (F.S_U0 - q, BACK), F.COURT, 2.1, "@.hall", name="Restroom", surf=("satin", "#6d7480"))
        H.prop("plate_wc", F.S_U0 - q - 0.35, BACK, F.COURT + 1.55, 90)
    H.text((F.S_U0 - 1.4, BACK), (F.S_U0 - 8.2, BACK), F.COURT + 2.4, 0.22, "RESTROOMS", LEAD)
    wall(H, (WEST_END, BACK), (WEST_END, v0), F.COURT, TOP, CREAM_L, t=t, base=BASE)
    if H.north:                                             # open to the passage from the lobby
        gaps = [Gap(0.0, 6.0, F.COURT, PASS_TOP)]
    else:
        gaps = [Gap(2.0, 3.8, F.COURT, F.COURT + 2.1)]
        door_shut(H, "@.low.staff", (WEST_END + 2.0, v0), (WEST_END + 3.8, v0), F.COURT, 2.1, "@.hall", name="Staff only", surf=("satin", "#8d8674"))
    wall(H, (WEST_END, v0), a, F.COURT, TOP, CREAM_L, gaps, t=t, base=BASE, reveal=not H.north)
    for u, v in ((-11.8, -21.4), (-15.4, -21.4), (-18.8, -21.4), (-13.4, -17.8), (-17.4, -17.8)):
        panel(H, u, v, TOP)
    H.room("@.hall", "corridor", ring, F.COURT, TOP, name="Corner hall")
    H.walk("@.hall", [(WEST_END - 0.05, v0 + 0.05), (WEST_END - 0.05, BACK), (F.S_U0, BACK), (F.S_U0, -17.0), (-13.0, v0 + 0.05)], F.COURT, feel="stone")
    H.prop("bin_grey", F.S_U0 - 0.35, -20.6, F.COURT, 180)
    H.flush()


def lobby(B):
    """Doors to the entrance court, a lobby, the passage under the stand. North side only."""
    B.on("ground")
    m = B.zone("lower")
    d = [F.DOORS[n] for n in (3, 4, 5)]
    white = ("satin", "#dcdad2")
    u = [x["a"][0] for x in d]                              # -48.6, -47.5, -45.6
    top = 2.62
    v = [16.62, 13.55, 10.60, 6.6]                          # the front steps back twice
    east = -41.0
    ring = [(u[0] + 0.2, v[0]), (u[0] + 0.2, v[1]), (u[1] + 0.2, v[1]), (u[1] + 0.2, v[2]), (u[2] + 0.2, v[2]), (u[2] + 0.2, v[3]), (east, v[3]), (east, v[0])]
    m.flat(ring, SILL, BROWN)
    m.flat(ring, top, ACOUSTIC, up=False)
    B.walk("lobby", [(p - 0.12 if p < -44 else p, q) for p, q in ring], SILL)
    B.room("lobby", "lobby", ring, SILL - 0.05, top, name="Lobby")
    for i, x in enumerate(d):
        lo, hi = sorted((x["a"][1], x["b"][1]))
        w = u[i] + 0.2
        head = x["h"] + x["height"]
        wall(B, (w, v[i + 1]), (w, v[i]), SILL, top, CREAM_L, [Gap(lo - v[i + 1], hi - v[i + 1], SILL, head, jamb=white)], t=0.2, base=BASE)
        B.door(x["id"], "swing", x["a"], x["b"], x["h"], x["height"], x["out"], "lobby", outside=True, name="Lobby", leaf="ec_leaf", zone="lower", source="nav")
        for q in (lo, hi - 0.05):
            m.box(u[i] - 0.02, q, SILL, u[i] + 0.10, q + 0.05, head, white, skip="B")
        m.box(u[i] - 0.02, lo, head - 0.05, u[i] + 0.10, hi, head, white, skip="T")
        B.prop("exit_sign", w + 0.12, (lo + hi) / 2, top, 0)
        m.flat(rect(w + 0.2, (lo + hi) / 2 - 0.85, w + 1.7, (lo + hi) / 2 + 0.85), SILL + 0.012, ("carpet", "#4a63a8"))
        if i < 2:
            wall(B, (u[i + 1] + 0.2, v[i + 1]), (w, v[i + 1]), SILL, top, CREAM_L, t=0.1, base=BASE)
    wall(B, (east, v[3]), (u[2] + 0.2, v[3]), SILL, top, CREAM_L, t=0.15, base=BASE)
    wall(B, (u[0] + 0.2, v[0]), (east, v[0]), SILL, top, CREAM_L, t=0.15, base=BASE)
    wall(B, (east, v[0]), (east, v[3]), SILL, top, CREAM_L, [Gap(0.0, v[0] - WAY[0], SILL, top)], t=0.15, base=BASE, reveal=False)
    for p, q in ((-43.2, 8.4), (-43.2, 12.0), (-46.0, 12.0), (-43.2, 15.2), (-46.6, 15.2)):
        panel(B, p, q, top, False)
    B.prop("ec_table", -41.7, 8.6, SILL, 180)
    B.prop("bin_grey", -41.35, 10.4, SILL, 180)
    B.prop("poster_stand", -44.6, 7.3, SILL, 60)
    # the passage
    e1 = -14.55
    m.face([(east, WAY[0], SILL), (-34.0, WAY[0], F.COURT), (-34.0, v[0], F.COURT), (east, v[0], SILL)], BROWN)
    m.flat([(-34.0, WAY[0]), (e1, WAY[0]), (e1, WAY[1]), (-20.65, WAY[1]), (-20.65, v[0]), (-34.0, v[0])], F.COURT, BROWN)
    B.walk("ramp", [(east - 0.05, WAY[0]), (-33.95, WAY[0]), (-33.95, v[0]), (east - 0.05, v[0])], slope=(east, 12, SILL, -34.0, 12, F.COURT))
    B.walk("passage", rect(-34.0, WAY[0], e1, WAY[1] + 0.05), F.COURT)
    m.flat([(east, WAY[0]), (e1, WAY[0]), (e1, WAY[1]), (-20.65, WAY[1]), (-20.65, v[0]), (east, v[0])], top, ACOUSTIC, up=False)
    doors = [(7.5, 8.45), (14.0, 15.8)]
    wall(B, (e1, WAY[0]), (east, WAY[0]), F.COURT, top, CREAM_L, [Gap(p, q, F.COURT, F.COURT + 2.1) for p, q in doors], t=0.15, base=BASE)
    for i, (p, q) in enumerate(doors):
        door_shut(B, "pass.%d" % i, (e1 - p, WAY[0]), (e1 - q, WAY[0]), F.COURT, 2.1, "passage", name="Staff only", surf=("satin", "#8d8674"))
    wall(B, (east, v[0]), (-20.65, v[0]), F.COURT, top, CREAM_L, t=0.15, base=BASE)
    wall(B, (-20.65, v[0]), (-20.65, WAY[1]), F.COURT, top, CREAM_L, t=0.1, base=BASE)
    wall(B, (e1, WAY[1]), (e1, WAY[0]), F.COURT, top, CREAM_L, t=0.15, base=BASE)
    for i in range(7):
        panel(B, -38.8 + 3.5 * i, 14.0, top)
    B.room("passage", "corridor", [(east, WAY[0]), (e1, WAY[0]), (e1, WAY[1]), (-20.65, WAY[1]), (east, v[0])], F.COURT, top, name="Passage to the arena")
    text(m, (-40.8, v[0]), (-34.6, v[0]), 1.95, 0.20, "ARENA", LEAD)
    # the shell outside this part: walls beside the doors, seen from the court
    out = [(-49.89, 17.72), (-49.89, 16.08), (-48.6, 16.08), (-48.6, 13.59), (-47.5, 13.59), (-47.5, 10.64), (-45.6, 10.64), (-45.6, 3.47), (-56.26, 3.47), (-56.26, -14.72), (-55.27, -14.72),
           (-55.27, -16.84), (-49.89, -16.84), (-49.89, -17.62), (-42.62, -17.62), (-42.62, 17.72), (-49.89, 17.72)]
    for a, b in zip(out, out[1:]):
        x = next((x for x in d if a[0] == b[0] == x["a"][0]), None)
        if x is None or a[1] > 16.1:
            B.stop(a, b, -1.1 if a[0] != -42.62 or b[0] != -42.62 else 3.0, 8.98)
            continue
        lo, hi = sorted((x["a"][1], x["b"][1]))
        B.stop((a[0], b[1]), (a[0], lo), -1.1, 8.98)
        B.stop((a[0], hi), (a[0], a[1]), -1.1, 8.98)
        B.stop((a[0], lo), (a[0], hi), x["h"] + x["height"], 8.98)
