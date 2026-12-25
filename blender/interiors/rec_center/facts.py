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
OUTLINE = [(-34.6, 33.85), (-34.6, 32.8), (-30.1, 29.7), (-34.45, 25.47), (-35.43, 25.38), (-37.5, 26.2), (-37.5, 23.9), (-36.9, 23.9), (-36.9, 22.57), (-43.95, 20.94),
           (-44.44, 20.73), (-44.44, 20.4), (-50.42, 20.4), (-50.42, -48.78), (-15.4, -48.78), (-15.4, -32.2),
           (-19.4, -32.2), (-18.8, -29.0), (-17.7, -26.0), (-15.8, -24.0), (-13.0, -22.6), (-10.0, -21.9), (-6.0, -21.1), (-2.0, -20.55),
           (4.1, -20.4), (43.1, -20.4), (43.1, -19.65), (61.2, -19.65), (61.2, -2.5), (59.55, -2.5), (59.55, 33.85)]
LOWER = [(-19.4, -32.2), (-18.8, -29.0), (-17.7, -26.0), (-15.8, -24.0), (-13.0, -22.6), (-10.0, -21.9), (-6.0, -21.1), (-2.0, -20.55), (4.1, -20.4)]
UPPER = [(-20.3, -48.2), (-19.2, -42.0), (-18.3, -36.0), (-17.6, -32.0), (-17.0, -29.0), (-16.0, -26.7), (-14.5, -25.0), (-13.0, -24.2),
         (-10.0, -23.4), (-6.0, -22.75), (-2.0, -22.3), (2.0, -22.22), (43.1, -22.22)]
ROWS = (4.88, 5.60, 6.52, 7.42, 8.32, 9.18, 10.05)
RECESS_RING = [(-37.5, 26.2), (-35.43, 25.38), (-34.45, 25.47), (-30.1, 29.7), (-34.6, 32.8), (-34.6, 33.85), (-37.5, 33.85)]
DECK = 0.17

# outside doors: number, exterior object, a, b, out, head, opens (item of the leaves), room, name. Numbers 1 and 2 are those of data/nav/doors.json,
# the others follow on. The exact line of the pool doors is read from dims.json.
N1 = (-0.6971, 0.7170)
DOORS = [
    dict(n=1, obj="door_main", a=None, b=None, out=N1, head=2.58, leaf="rc_leaf_double", room="lobby", zone="hall", name="Main entrance", source="photo"),
    dict(n=2, obj="door_southwest", a=(-50.42, -45.0), b=(-50.42, -45.85), out=(-1, 0), head=2.40, name="Offices", source="photo"),
    dict(n=3, obj="door_north_a", a=(-22.05, 33.85), b=(-23.05, 33.85), out=(0, 1), head=3.0, name="Emergency exit", source="photo"),
    dict(n=4, obj="door_north_b", a=(1.70, 33.85), b=(-0.80, 33.85), out=(0, 1), head=2.5, leaf="rc_leaf", room="gym", zone="gym", name="Gym exit to the paseo", source="photo"),
    dict(n=5, obj="door_north_c", a=(4.20, 33.85), b=(1.70, 33.85), out=(0, 1), head=2.5, leaf="rc_leaf", room="gym", zone="gym", name="Gym exit to the paseo", source="photo"),
    dict(n=6, obj="door_west", a=(-50.42, 11.6), b=(-50.42, 10.1), out=(-1, 0), head=2.55, leaf="rc_leaf", room="climbing", zone="hall", name="7th Street doors", source="photo"),
    dict(n=7, obj="door_exit_west", a=(-50.42, -9.6), b=(-50.42, -10.6), out=(-1, 0), head=2.40, name="Emergency exit", source="photo"),
    dict(n=8, obj="door_pool_a", near=(-18.9, -29.25), head=2.55, leaf="rc_leaf", room="south", zone="south", name="Pool deck", source="photo"),
    dict(n=9, obj="door_pool_b", near=(-5.4, -21.0), head=2.55, leaf="rc_leaf", room="south", zone="south", name="Pool deck", source="photo"),
    dict(n=10, obj="door_pool_e", a=(52.1, -19.65), b=(53.1, -19.65), out=(0, -1), head=2.40, leaf="rc_leaf", room="passage", zone="cardio", name="Pool deck", source="photo"),
    dict(n=11, obj="door_fold", a=(44.6, -19.65), b=(48.7, -19.65), out=(0, -1), head=3.0, name="Multipurpose room, folding doors", source="photo"),
]
HIDE = ["stub_interior", "door_main_", "door_north_b", "door_north_c", "door_west", "door_pool_a", "door_pool_b", "door_pool_e", "door_terrace_n", "door_terrace_s"]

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
PASSAGE = (51.35, -19.30, 53.9, -2.6)

APPROXIMATE = ["The plan of the second floor and the exact line of every inside wall: no public floor plan was found.",
               "The place of the multi-activity court in the west wing, and that its goal is at the south end.",
               "Sizes and rows of the machines; where the studios, the corridor and the closed doors stand.",
               "The run of the track (about 205 m on the inside lane) between the columns.",
               "The multipurpose room and the passage east of the pool: only their outside doors are known."]


def load():
    """Door lines from the exterior's own facts file when it exists; its numbers must agree with the ones above."""
    path = os.path.join(ROOT, "blender", "landmarks", "rec_center", "dims.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


X = load()
