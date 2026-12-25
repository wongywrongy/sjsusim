"""Measures of the Event Center's inside. Sources: docs/modeling/interior-event-center.md, the published seating and floor plans laid over
the lidar outline (about 0.5 m), photos. What the outside model knows (doors, stairs, terraces) is read from its dims.json at build time.
Grid: +u along the building towards 9th Street, +v towards the student union, heights are world Y. The bowl is symmetric about v = AXIS."""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SLUG = "event_center"
with open(os.path.join(HERE, "..", "..", "landmarks", SLUG, "dims.json"), encoding="utf-8") as f:
    OUT = json.load(f)
ID, NAME = OUT["id"], "Event Center"
FRAME = OUT["frame"]
DOORS = {int(d["id"].split(":")[1]): d for d in OUT["doors"]}

AXIS = 0.85                                 # v of the middle; the south half is described, the north half is its mirror image
COURT, UP = 0.05, 6.25                      # arena floor, concourse
CUT = 15.4                                  # u where the bowl and the concourse are cut into zones

# ---- the stands: rows of seats, k = 0 at the floor
ROWS, RISE, PULL_OUT = 19, 0.31, 9          # nine rows pull out over the floor, ten are concrete
S_FRONT, S_PITCH = -10.98, 0.854
W_FRONT, W_PITCH = -5.62, 0.883
S_BACK, W_BACK = S_FRONT - ROWS * S_PITCH, W_FRONT - ROWS * W_PITCH      # -27.21, -22.40
S_U0, S_U1, W_V = -9.4, 49.0, -15.2         # ends of the south stand; south end of the west stand
AISLE = 1.65
S_AISLES = [-5.17 + 8.853 * i for i in range(7)]
W_AISLES = [(-4.4, -2.8), (-11.7, -10.35)]
tread = lambda k: COURT + RISE * (k + 1)    # height of row k

# ---- the two stairs beside each corner entrance, and the walls along it (south side)
FOOT2, HEAD2 = ((0.0, -9.7), (0.7, -10.98)), ((-6.0, -15.1), (-4.35, -16.05))        # outer edge, inner edge
FOOT1, HEAD1 = ((-3.9, -6.0), (-5.62, -4.4)), ((-10.0, -11.7), (-11.5, -10.35))
WALL_A = ((-13.6, W_V), (-3.4, -5.8))       # on the west stand's side
WALL_B = ((S_U0, -17.9), (0.4, -9.3))       # on the south stand's side
STEPS = 20                                  # counted on the plan
LANDING = tread(6)
HALL_TOP = 3.0                              # ceiling of the hall under the concourse

# seats per section, from the published seating chart: 4,010
SEATS = {int(k): n for k, n in OUT["inside"]["seats"]["bySection"].items()}

# ---- above
CHORD, DECK = 11.6, 18.3                    # underside of the main trusses, underside of the roof
SLOPE = ((-32.86, 9.40), (-21.9, 18.3))     # the roof comes down over the long sides
slope_h = lambda v: SLOPE[0][1] + (v - SLOPE[0][0]) * (SLOPE[1][1] - SLOPE[0][1]) / (SLOPE[1][0] - SLOPE[0][0])
TRUSSES = [-9.6, -0.74, 8.11, 16.97, 25.82, 34.67, 43.52]
PYLONS = {6: -0.74, 5: 8.11, 4: 16.97, 3: 25.82, 2: 34.67}
CEIL = 9.35                                 # entrances and west side of the concourse; the outside roof is at 9.39 in the east corners
OPEN = (0.10, 34.0)                         # here the concourse has no wall towards the bowl
WALL_T = 0.25

# concourse, south half: inner faces of its outer walls, from the east corner round to the middle of the west side. The room is on the right.
OUTER = [(49.25, -20.6), (57.6, -20.6), (57.6, -25.9), (56.2, -28.1), (54.9, -28.1), (54.9, -33.72), (-18.75, -33.72), (-18.75, -32.3), (-22.3, -28.75),
         (-22.3, -27.72), (-23.48, -27.72), (-23.48, -25.29), (-25.91, -25.29), (-25.91, -22.86), (-28.34, -22.86), (-28.34, -20.43), (-30.77, -20.43),
         (-30.77, -18.0), (-33.2, -18.0), (-33.2, -13.9), (-31.2, -13.9), (-31.2, -12.4), (-27.4, -12.4), (-27.4, -11.5), (-26.25, -11.5), (-26.25, -8.3),
         (-25.5, -8.3), (-25.5, AXIS)]
STAND = ((-20.6, -15.45), (-9.65, -25.5))   # front of the food stand, seen from the doors

# the building at the ground: the terrain is cut out inside
CORNER_S = [(-36.61, -15.77), (-33.4, -15.77), (-33.4, -18.2), (-30.97, -18.2), (-30.97, -20.63), (-28.54, -20.63), (-28.54, -23.06), (-26.11, -23.06), (-26.11, -25.49),
            (-23.68, -25.49), (-23.68, -28.95)]
OUTLINE = [(-48.6, 16.08), (-48.6, 13.59), (-47.5, 13.59), (-47.5, 10.64), (-45.6, 10.64), (-45.6, 3.47), (-36.61, 3.47), *CORNER_S, (-16.2, -29.04), (59.32, -29.04),
           (59.32, 30.74), (-19.1, 30.74), (-23.68, 29.7), *[(u, 1.7 - v) for u, v in CORNER_S[-2::-1]], (-36.61, 17.72), (-48.6, 17.72)]
LEVELS = [("ground", "Arena floor", COURT), ("concourse", "Concourse", UP)]

# basketball, regulation, metres
COURT_MID, COURT_L, COURT_W = (22.65, AXIS), 28.65, 15.24
APRON = (4.7, -8.9, 40.6, 10.6)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def on_line(a, b, v=None, u=None):
    """The point of a line at this v (gives u) or at this u (gives v)."""
    return a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1]) if u is None else a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0])


def ground(u, v):
    """Height of the campus terrain outside."""
    global _ground
    if _ground is None:
        import numpy as np
        pub = os.path.join(HERE, "..", "..", "..", "public", "data")
        with open(os.path.join(pub, "terrain.json"), encoding="utf-8") as g:
            t = json.load(g)
        _ground = t, np.fromfile(os.path.join(pub, "terrain.bin"), "<f4").reshape(t["depth"], t["width"])
    t, h = _ground
    c, s = math.cos(math.radians(FRAME["yawDeg"])), math.sin(math.radians(FRAME["yawDeg"]))
    x, z = FRAME["x"] + u * c - v * s, FRAME["z"] - (u * s + v * c)
    return float(h[int(round((z - t["minZ"]) / t["cell"])), int(round((x - t["minX"]) / t["cell"]))])


_ground = None
