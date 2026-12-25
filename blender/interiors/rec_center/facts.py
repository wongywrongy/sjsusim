"""What is known about the inside of the Spartan Recreation and Aquatic Center, and where each thing was placed.

Plan points are (u, v) in metres in the exterior model's grid: u = campus east (compass 59.3), v = campus north, the paseo (329.3).
Heights are world Y. Sources: [X] the exterior model (blender/landmarks/rec_center: params.py, dims.json), [N] docs/modeling/interior-rec-center.md,
[P] photographs in refs/rec-center, looked at only, [G] placed by guess so that it agrees with [X], [N] and [P].
Nothing here came from a floor plan or a 3D tour: no public plan was found."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ID, SLUG, NAME = "w1078136775", "rec_center", "Spartan Recreation and Aquatic Center"
FRAME = dict(x=301.4, z=87.75, yawDeg=30.67)                        # [X]
LEVELS = [("ground", "Ground floor", 0.17), ("second", "Second floor", 5.65)]          # [X]
G, S = 0.17, 5.65
CEIL = 4.62                      # ceilings under the second floor [X: soffit on the pool side 4.54]
TOP = 9.95                       # ceilings of the second floor under the low roof [X: underside 10.0]
HIGH = 12.35                     # underside of the high roofs: gym, court, over the fitness floor [X: 12.4]
FASCIA = 5.80                    # the coloured edges of the balconies stand a little over the floor
RECESS = 0.06                    # paving at the outer rim of the entrance recess [X]

# ---- the shell, from the exterior model [X]
MAIN = ((-30.10, 29.70), (-34.45, 25.47))                           # line of the main doors
MAIN_W, MAIN_HEAD = 5.76, 3.08
ROWS = (4.88, 5.60, 6.52, 7.42, 8.32, 9.18, 10.05)
RECESS_RING = [(-37.5, 26.2), (-35.43, 25.38), (-34.45, 25.47), (-30.1, 29.7), (-34.6, 32.8), (-34.6, 33.85), (-37.5, 33.85)]
DECK = 0.17

# What each outside door of the exterior model leads to: name in dims.json -> (how it is used, room, zone, name).
# "open": opens for whoever comes near. "up": a second-floor door to a terrace, an inside door here because one only gets there through the building.
DOORS = {
    "main": ("open", "lobby", "hall", "Main entrance"),
    "north single": ("shut", "closed", None, "Emergency exit"),
    "north pair 1": ("open", "gym", "gym", "Gym doors to the paseo"),
    "north pair 2": ("open", "gym", "gym", "Gym doors to the paseo"),
    "climbing terrace": ("up", "terrace_n", "hall", "North terrace"),
    "climbing block west": ("open", "climbing", "hall", "7th Street doors"),
    "west exit": ("shut", "closed", None, "Emergency exit"),
    "south-west corner": ("shut", "closed", None, "Offices"),
    "deck store 1": ("shut", "closed", None, "Pool store"),
    "deck store 2": ("shut", "closed", None, "Pool store"),
    "south terrace": ("up", "terrace_s", "south", "South terrace"),
    "pool pair 1": ("open", "south", "south", "Pool deck"),
    "pool pair 2": ("open", "south", "south", "Pool deck"),
    "pool wall 1": ("shut", "closed", None, "Changing rooms"),
    "pool wall 2": ("shut", "closed", None, "Service"),
    "folding doors": ("shut", "closed", None, "Multipurpose room, folding doors"),
    "passage": ("shut", "closed", None, "Service passage"),
}
HIDE = ["stub_interior", "door_main_", "door_north_b", "door_north_c", "door_west", "door_pool_a", "door_pool_b", "door_terrace_n", "door_terrace_s"]

# ---- inside: walls and edges, all [G] unless noted
WALL_N, WALL_E = 33.50, 59.20                                       # inner faces of the outer walls
SPLIT = -1.6                                                        # west wall of the gym, behind its bench steps
TR = dict(u0=-33.6, v0=-0.7, u1=54.0, v1=33.4, r=7.5, w=3.3)        # outer edge, corner radius and width of the running track [N: 3 lanes, round the gym and the fitness floor; P 30, 32]
CLIMB = ((-50.07, 2.05), (-36.9, 8.45))                             # foot of the climbing wall, along the slanted wall of the roof notch [X]
COURT = (-50.07, -31.55, -28.35, -1.55)                             # multi-activity court: the high west wing is the only other room of this size [X, G]
CORRIDOR = -2.6                                                     # south side of the corridor along the gym
GATES_U = -26.6                                                     # access gates between lobby and fitness floor [P 22]
STAIR = dict(foot=(-24.6, 17.65), w=2.6, n=16, tread=0.30, landing=1.6)                 # grand stair with the yellow band [P 22]
COURTS = (10.6, 28.0, 45.4)                                         # middle of the three basketball courts [N: three courts; P 35]
MID_V = 16.6
MULTI = (43.5, -19.30, 51.0, -2.75)

APPROXIMATE = ["The plan of the second floor and the exact line of every inside wall: no public floor plan was found.",
               "The place of the multi-activity court in the west wing, and that its goal is at the south end.",
               "Sizes and rows of the machines; where the studios, the corridor and the closed doors stand.",
               "The run of the track (about 205 m on the inside lane) between the columns.",
               "The multipurpose room behind the folding doors at the pool: only its outside doors are known."]


with open(os.path.join(ROOT, "blender", "landmarks", "rec_center", "dims.json"), encoding="utf-8") as _f:
    X = json.load(_f)                                               # the exterior model's own facts: doors, glass lines, outline


def agree():
    """The numbers copied above against the exterior's facts file."""
    f = X["frame"]
    bad = [k for k in ("x", "z", "yawDeg") if abs(f[k] - FRAME[k]) > 0.02]
    bad += [l["id"] for l, m in zip(X["levels"], LEVELS) if abs(l["h"] - m[2]) > 0.01]
    bad += [d["name"] for d in X["doors"] if d["name"] not in DOORS]
    d = door("main")
    bad += ["main doors"] * (max(abs(d["a"][0] + d["b"][0] - MAIN[0][0] - MAIN[1][0]), abs(d["a"][1] + d["b"][1] - MAIN[0][1] - MAIN[1][1])) > 0.2)
    bad += ["paseo glass"] * (abs(glass("north band")["a"][1] - 34.55) > 0.05)
    if bad:
        raise ValueError("the exterior model has changed: " + ", ".join(bad))


def door(name):
    return next(d for d in X["doors"] if d["name"] == name)


def glass(wall):
    return next(g for g in X["glazing"] if g["wall"] == wall)


OUTLINE = [tuple(p) for p in X["outline"]]
LOWER = [tuple(p) for p in glass("pool side, ground floor")["path"]]
UPPER = [tuple(p) for p in glass("pool side, curved band")["path"]] + [(4.1, -22.22)]
