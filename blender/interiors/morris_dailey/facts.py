"""Facts about Tower Hall's lobby and Morris Dailey Auditorium that the interior is built on.

Frame: the building grid of the exterior model: origin at the manifest anchor, u toward campus east (true 59 degrees), v toward
campus north (329). The audience looks along +u. docs/modeling uses another origin: its u = this u + 23.05, its v = this v + 20.2.
Heights: metres of local Y, the same reference as the exterior.

Whatever is shared with the outside (wall faces, windows, doors, portal, floor levels) is read from what the exterior model
publishes, blender/landmarks/tower_hall/dims.json, so a rebuild follows it. The numbers in SHARED are what it said on
2026-12-24 and only stand in if that file is missing.

[X] exterior model   [P] three public photos of the hall, all toward the stage   [T] text: 781 seats
[E] measured off a photo, about 0.5 to 1.5 m   [G] guess: nothing shows the lobby, the upper foyer, the rear wall or the balcony
"""
import json
import math
import os

ID = "w25774628"
NAME = "Tower Hall and Morris Dailey Auditorium"
DIMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "landmarks", "tower_hall", "dims.json")

SHARED = dict(anchor=[0.76, 0.07, -1.29], yaw=31.0374, wall=0.45, lobby=1.11, upper=5.39, grade=0.21, recess=1.10,
              portal=(-19.27, -0.89, 3.5, 1.11, 4.26), leaves=(2.10, 2.25),
              north=[(15.95, 12.24), (10.95, 12.24), (5.95, 12.24), (0.95, 12.24)], south=[(0.95, -13.97), (5.95, -13.97), (10.95, -13.97), (15.95, -13.97)],
              window=(2.20, 2.87, 7.07, 0.26), door=(1.60, 0.16, 2.51),
              five=[(2.33, 0.94, 6.97, 9.03), (0.72, 0.94, 6.97, 9.03), (-0.89, 0.94, 6.97, 9.03), (-2.5, 0.94, 6.97, 9.03), (-4.11, 0.94, 6.97, 9.03)],
              small=[(5.46, 0.56, 3.01, 3.53), (4.62, 0.56, 3.01, 3.53), (-6.4, 0.56, 3.01, 3.53), (-7.24, 0.56, 3.01, 3.53)], others=[])


def shared():
    if not os.path.exists(DIMS):
        print("facts: dims.json of the exterior is missing, using the pinned numbers")
        return SHARED
    with open(DIMS, encoding="utf-8") as f:
        d = json.load(f)
    t = math.radians(d["gridAngleDeg"])
    c, s = math.cos(t), math.sin(t)
    y0 = d["anchor"][1]
    ops = {}
    for o in d["openings"]:
        e, y, z = o["local"]
        ops[o["id"]] = dict(o, u=round(e * c - z * s, 3), v=round(-e * s - z * c, 3), lo=round(y + y0, 3), hi=round(o["head_y"] + y0, 3))
    lv = d["levels"]
    p = ops["portal_main"]
    win = ops["naisle_u_1"]
    door = ops["door_naisle_1"]
    row = lambda o: (o["v"], o["width"], o["lo"], o["hi"])
    flank = lambda k: [(ops["door_%s_%d" % (k, i)]["u"], ops["door_%s_%d" % (k, i)]["v"]) for i in range(1, 5)]
    for k in ("naisle", "saisle"):                          # every window has its door right below it
        for i in range(1, 5):
            assert abs(ops["%s_u_%d" % (k, i)]["u"] - ops["door_%s_%d" % (k, i)]["u"]) < 0.02, "a flank window left its door"
    return dict(anchor=d["anchor"], yaw=d["gridAngleDeg"], wall=d["wallThickness"]["exterior"], recess=d["entrance"]["recessDepth"],
                lobby=round(lv["main_floor_y"]["local"] + y0, 3), upper=round(lv["upper_floor_y"]["local"] + y0, 3), grade=round(lv["ground_at_entrance_y"]["local"] + y0, 3),
                portal=(p["u"], p["v"], p["width"], p["lo"], p["hi"]), leaves=SHARED["leaves"], north=flank("naisle"), south=flank("saisle"),
                window=(win["width"], win["lo"], win["hi"], win["depth"]), door=(door["width"], door["lo"], door["hi"]),
                five=[row(ops["west_up_%d" % i]) for i in range(4, 9)], small=[row(ops["west_flank_" + i]) for i in ("n1", "n2", "s1", "s2")],
                others=[(k, ops[k]["u"], ops[k]["v"], ops[k]["width"], ops[k]["lo"], ops[k]["hi"], ops[k]["bearing_out"])
                        for k in ("door_swing_e", "door_nrange_e", "door_naisle_e", "door_saisle_e", "door_stage_e", "door_leanto_n", "door_leanto_s")])


S = shared()
ANCHOR = (S["anchor"][0], S["anchor"][2])
YAW = S["yaw"]
T = S["wall"]

# ---- levels
LOBBY = S["lobby"]                          # [X] the entrance landing
FRONT = S["grade"]                          # [E] floor in front of the stage: level with the ground at the exit doors
STAGE = FRONT + 1.15                        # [E] 1.0 to 1.4
UPPER = S["upper"]                          # [X] an estimate there too
CEIL = FRONT + 9.50                         # [E]
CAP = FRONT + 2.50                          # [E] top of the wainscot, level all round
FRIEZE = (FRONT + 4.50, FRONT + 5.60)       # [E]

# ---- the hall, inside faces
AX = S["portal"][1]                         # axis of portal, aisles and stage
U0, U1 = -9.40, 18.40                       # rear wall [G: from the flat roof, lidar], proscenium wall [X end wall less its thickness]
V0, V1 = S["south"][0][1] + T, S["north"][0][1] - T
LOBBY_E = U0 - T                            # the other side of the rear wall
APRON = 16.90                               # [E] edge of the forestage; keeps clear of the first exit doors
FRAME_U = U1 - 0.22                         # [P] the plaster frame stands out a little
OPEN_W, OPEN_TOP = 10.0, STAGE + 7.0        # [E] proscenium opening
FRAME_W = 1.30                              # [E]
FRAME_TOP = OPEN_TOP + 0.72                  # the plaster surround is lower than it is wide, to clear the cornice
SPLAY_U = U1 + T                            # [P] the surround slopes back to the far side of the wall
WINGS = AX - 5.0, AX + 5.0                  # black drapes close the stage at the sides and at the back [G]: nothing is built behind them
BACK_U = 21.50
# [P] house left of the stage: a switchback ramp, its upper run behind a panelled parapet. Its lengths are fitted, about 1:7 [E]
APRON_N = AX + OPEN_W / 2 + FRAME_W + 0.09  # the forestage ends here, the ramp begins
RAMP_U = (15.70, APRON, U1)                 # outer edge of the lower run, parapet, wall
RAMP_V = (APRON_N, 9.75, 10.85)             # foot, start and end of the landing
RAMP_H = FRONT + 0.62                       # landing
PARAPET = STAGE + 0.85
# floor: level in front of the stage, then rising to the lobby. Steeper at the back, as such floors were built [G]
RAKE = [(U1, FRONT), (11.0, FRONT), (2.0, FRONT + 0.21), (-7.4, LOBBY), (U0, LOBBY)]

# ---- windows, exit doors
WINDOW_W, SILL, CROWN, GLASS_IN = S["window"]
BAYS = sorted((u for u, _ in S["north"]), reverse=True)
RECESS_W = 3.20                             # [E]
EXIT_W, EXIT_SILL, EXIT_HEAD = S["door"]

# ---- seats [T] 781 in all; [P] a centre block as wide as the opening, two aisles, a block each side; the split is a guess
SEAT_W = 0.55
N_CENTRE, N_SIDE = 18, 8
AISLE = (N_CENTRE * SEAT_W / 2, N_CENTRE * SEAT_W / 2 + 1.80)
AISLE_C = sum(AISLE) / 2
SIDE_END = AISLE[1] + N_SIDE * SEAT_W
PITCH = 1.04
ROW_1 = 13.20
ROWS = 18
B_ROWS = 5
TOTAL = 781
SPLIT_WALL = ROW_1 - PITCH * (ROWS - 1) - 0.50      # low panelled wall behind the last row [G]

# ---- balcony [P] front edge 18 to 20 m from the stage, flat dark underside about 3 m above the rear floor; the rest [G]
B_EDGE = -1.90
B_UNDER = LOBBY + 2.90
B_TOP_AISLE = -7.95
B_RISE = (UPPER - (B_UNDER + 0.38)) / B_ROWS
B_FRONT_H = UPPER - B_RISE * B_ROWS
B_RAIL = B_FRONT_H + 0.92

# ---- lobby and upper foyer [G], between the front wall [X] and the hall
L_U0, L_U1 = S["portal"][0] + T, LOBBY_E
L_V0, L_V1 = AX - 6.98, AX + 6.98
L_CEIL = UPPER - 0.40
F_CEIL = 9.40
DOOR_U = S["portal"][0] + S["recess"]       # the glazed door screen
N_RISERS = 26
RISER = (UPPER - LOBBY) / N_RISERS
TREAD = 0.29
FOOT = -12.0                                # first riser
LANDING_U = FOOT - TREAD * (N_RISERS // 2 - 1)
LANDING_END = LANDING_U - 1.45
LANE = 1.45


def door_numbers():
    """Outside doors are numbered once, by the Nav track (tools/nav/door-ids.json), which keeps the numbers."""
    with open(os.path.join(os.path.dirname(DIMS), "..", "..", "..", "tools", "nav", "door-ids.json"), encoding="utf-8") as f:
        return {r["name"]: r["n"] for r in json.load(f)[ID] if "name" in r}


def outside_rings():
    """What the exterior model publishes as solid on the ground, in the grid: the outer walls, then the cheeks of the entrance steps."""
    with open(os.path.join(os.path.dirname(DIMS), "override.json"), encoding="utf-8") as f:
        polys = json.load(f)[ID]["collision"]["polygons"]
    c, s = math.cos(math.radians(YAW)), math.sin(math.radians(YAW))
    return [[((x - ANCHOR[0]) * c - (z - ANCHOR[1]) * s, -(x - ANCHOR[0]) * s - (z - ANCHOR[1]) * c) for x, z in r] for r in polys]


def floor_h(u):
    """Height of the hall's main floor."""
    if u >= RAKE[0][0]:
        return RAKE[0][1]
    for (a, ha), (b, hb) in zip(RAKE, RAKE[1:]):
        if u >= b:
            return ha + (hb - ha) * (a - u) / (a - b)
    return RAKE[-1][1]
