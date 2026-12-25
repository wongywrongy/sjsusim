"""Measured numbers of the Engineering building. Grid frame: u = campus east, v = campus north, z = height above baseY, metres.

Sources: [L] raw USGS lidar points (sections every half metre), [O] OpenStreetMap outline r22601, [P] photographs (looked at,
never used as textures), [E] estimated because no picture or measurement shows it.
"""
import math

NAME = "engineering"
KEY = "r22601"
ANCHOR = (136.06, -203.91)
THETA = 30.66966421285849
BASE_Y = -0.69
ZB = -1.4                   # every outside wall runs down to here: the lowest ground beside the building is -0.9 [L]

# ---- 1962 wings (San Fernando Street, 7th Street and yard sides) [L] slabs and heights, [P] rhythm and colours
F62 = (0.0, 4.75, 8.75)     # floor levels = top of the slab edges
SLAB = 0.35                 # height of a slab edge
ROOF62, EDGE62 = 13.05, 13.40
DEPTH62 = 0.95              # glass stands this far behind the concrete frame
N_FACE = 57.05              # frame face on San Fernando Street
N_YARD = 27.30              # frame face on the yard side of the same wing
W_FACE = -55.10             # 7th Street wall
W_YARD = -33.60             # yard side of the 7th Street wing
BAY = 6.089                 # 13 bays west of the brick tower
N_WEST, N_EAST = -53.10, 50.84
TOWER = (26.15, 32.43, 59.90, 16.20)            # u0, u1, front v, top
EDGES_W = [26.15 - BAY * k for k in range(14)]
EDGES_W[-1] = N_WEST
EDGES_E = [32.43 + (N_EAST - 32.43) * k / 3 for k in range(4)]
DRIVE = (EDGES_W[6], EDGES_W[5])                # covered drive-through to the yard, u -10.38..-4.30 [L] both ends, [O]
DRIVE_TOP = 4.40
CANOPY = (31.9, 38.85, 56.0, 61.8, 2.62, 3.12)  # u0, u1, v0, v1, z0, z1 [L]
VEST = (32.43, 35.25, 59.75)                    # glazed vestibule: u0, u1, front v [P]
GARDEN_WALL = (38.45, 43.9, 60.75, 61.1, 2.64)  # brick wall that carries the east end of the canopy [P]
PENT = (-47.1, -10.0, 33.0, 43.9, 16.8)

# ---- 1988 wing [L] levels and planes, [P] pattern
ROW = 0.88                  # height of a glazing row: 5 rows a storey
COL_PITCH = 4.6
COLS_S = [15.3 - COL_PITCH * k for k in range(14)]      # round white columns, u [L]
S_FACE, S_COL, S_2ND, S_GROUND = -54.0, -53.55, -53.0, -51.3
S_GRID = (-44.5, 15.9)      # u range of the big glass grid
S_GRID_Z = (7.9, 16.7)
S_ROOF, S_PAR = 18.5, 19.6
S_YARD = -29.2
E_FACE, E_ROOF, E_PAR = 51.5, 14.0, 15.1
E_GRID_Z = (4.2, 12.3)
E_COLS = [25.7 - 9.2 * k for k in range(6)]             # v of the piers along the east side [L]

# ---- drum
C = (26.5, -53.5)
R = 9.55
DRUM_Z = (8.0, 23.3)
DRUM_ROOF = 22.7
NOTCH = (math.degrees(math.asin((24.75 - C[0]) / R)), math.degrees(math.asin((28.21 - C[0]) / R)))
NOTCH_Z = 14.1
PILLARS = (-90, -54, -18, 18, 54, 90)                   # degrees from south, + = east [L][P]
WINDOWS = [-81 + 18 * k for k in range(10)]             # one row, h 10.2..12 [L][P]
WIN_W, WIN_Z = 1.65, (10.2, 12.0)
R_SPAN, R_LOBBY = 8.92, 7.0                             # curved spandrels and glass of the second floor; lobby glass [L][E]
SPAN_Z = (3.4, 5.35, 7.55)                              # soffit, top of the white spandrels, top of the glass
STAIR = (39.4, 49.33, -53.93, -48.25, 25.2, 25.8)       # u0, u1, v0, v1, roof, parapet
STAIR_WIN = ((5.4, 7.1), (9.8, 11.5), (14.0, 15.7))
GAP_V = -50.2                                           # glass strip between drum and stair block

# ---- pavilion on the main walk (roof terrace "Engineering Balcony") [L][O]
PAV = [(-42.43, -54.0), (-42.43, -63.66), (-22.98, -63.64), (-22.99, -62.39), (-20.67, -62.18), (-20.0, -61.99), (-19.39, -61.59),
       (-18.93, -61.04), (-18.68, -60.37), (-18.62, -60.02), (-18.56, -57.3), (-17.37, -55.66), (-17.38, -54.0)]
PAV_ROOF, PAV_PAR = 4.9, 5.95

LETTERS = ("CHARLES W. DAVIDSON", "COLLEGE OF ENGINEERING")

ESTIMATED = [
    "7th Street front: window rhythm and panel colours are carried round from San Fernando Street (lidar gives sills at 1.4, 6.0 and 10.0 m and no projecting frame)",
    "yard sides of all wings: levels and glazing rows from lidar, doors and louvres guessed",
    "east side of the 1988 wing: rows, ledge and pier spacing from lidar, glass colours carried over from the south front",
    "west and east ends of the south wing: position and head of the big central window from lidar, its panes guessed",
    "how far the drum lobby glass stands back (radius 7.0 m) and the doors of the 7th Street and yard sides",
    "lower two windows in the tiled west end of the south wing (only the top one shows in a photo)",
    "whether the covered walk beside 7th Street goes on into the yard: modelled as closed by a glazed screen",
]
