"""Numbers of the Spartan Recreation and Aquatic Center, measured from lidar and from photographs with solved cameras.

Plan coordinates are (u, v) in meters in the grid frame of the building: origin = the manifest anchor, u = campus east
(compass 59.3), v = campus north (329.3). All heights in this folder are WORLD heights (game Y); the kit subtracts BASE
once, when a vertex is stored, so the GLB sits on the anchor of the manifest.
Sources: [L] lidar 2020 (first returns, 0.1 m), [P] photographs with a solved camera (about 0.1 to 0.3 m), [E] estimate.
"""
OSM_ID = "w1078136775"
ANCHOR = (301.4, 87.75)
THETA = 0.5352862834828477
BASE = 0.17                     # baseY of the manifest entry
FLOOR = 0.17                    # ground floor, level with the paving outside [L: paving 0.05 to 0.2]
FLOOR2 = 5.65                   # second floor and terraces [L]

# ---- roofs [L]
PARAPET = 13.95
ROOF_LOW = 10.28                # between the high bars and the light box


def roof_north(u, v):
    """North bar: falls to the north, [L] medians 13.12 at v 8, 12.90 at v 17, 12.65 at v 30."""
    return 13.13 - max(0.0, v - 6.0) * 0.0185


def roof_west(u, v):
    return 13.13 + min(0.0, v + 8.0) * 0.020


def lightbox_top(u):
    return 15.0 + (u + 2.0) * (15.93 - 15.0) / 44.5


# ---- heights of the glazing grid, the same on the paseo, the entrance and the pool side [P]
ROWS = (4.88, 5.60, 6.52, 7.42, 8.32, 9.18, 10.05)
COURSE = 0.415                  # height of a metal course [P]
PANEL = 2.44                    # length of a metal panel [P]

# ---- plan lines
N_BASE, N_METAL, N_GLASS, N_FOLD = 33.85, 34.15, 34.55, 34.50
W_BOX = -36.55                  # glass wall over the entrance
E_WALL = 59.85
W_METAL, W_STONE = -50.72, -50.42
S_METAL = -49.10
DIAG = ((-50.6, 1.5), (-36.6, 8.3))          # south wall of the climbing block's roof notch

# upper glass band on the pool side, from the south-west corner to the east [P, L]
UPPER = [(-20.3, -48.2), (-19.2, -42.0), (-18.3, -36.0), (-17.6, -32.0), (-17.0, -29.0), (-16.0, -26.7), (-14.5, -25.0), (-13.0, -24.2),
         (-10.0, -23.4), (-6.0, -22.75), (-2.0, -22.3), (2.0, -22.22), (43.1, -22.22)]
# glass of the ground floor under it
LOWER = [(-19.4, -32.2), (-18.8, -29.0), (-17.7, -26.0), (-15.8, -24.0), (-13.0, -22.6), (-10.0, -21.9), (-6.0, -21.1), (-2.0, -20.55), (4.1, -20.4)]
# outer and inner edge of the canopy over the band [L]
CANOPY = [(-19.45, -50.2), (-18.45, -45.0), (-17.55, -39.5), (-16.80, -35.0), (-16.15, -30.5), (-15.35, -28.0), (-14.10, -26.75), (-12.0, -25.62),
          (-8.0, -24.69), (-4.0, -24.03), (0.0, -23.55), (4.0, -23.42), (44.0, -23.40)]
CANOPY_IN = [(-21.75, -50.2), (-20.75, -45.0), (-19.85, -39.5), (-19.05, -34.6), (-18.30, -30.0), (-17.30, -26.7), (-15.40, -24.7), (-12.6, -23.45),
             (-8.0, -22.47), (-4.0, -21.90), (0.0, -21.35), (4.0, -21.20), (43.3, -21.20)]
P_WALL = -20.40                 # white wall of the pool side
DIAG_S = ((29.2, 10.05), (37.9, 4.88))       # diagonal end of the band: (u, y)
DIAG_N = ((15.0, 10.05), (21.0, 4.60))       # the same on the paseo
DIAG_E = ((-2.3, 10.80), (9.9, 3.05))        # the same on the east face: (v, y), one unsolved photo, about 0.5 m

# ---- pools and lawns: the rings of public/data/areas.json in the grid frame are read by site.py
DECK = 0.17                     # the pool deck, flat and level with the floor [L: median 0.16; the raster under it is bumpy]
POOL_REC, POOL_LAP = "w731960065", "w731960064"
WATER_REC, WATER_LAP = 0.145, -0.13          # flush with its gutter [P]; well under the deck edge [L, P]
BED_REC, BED_LAP = -0.95, -2.26               # [E]; 7 ft, painted on the edge [P]
LAWNS = ("w731960066", "w731960067")

# ---- cameras of five reference photographs, solved against lidar points (see .tmp/rec_center/cam.py)
CAMERAS = {
    "08": {"C": [-57.985, 45.703, 1.457], "f": 1171.1, "size": [2500, 1377], "c": [1338.6, 800.9], "R": [[-0.73401, -0.67913, -0.00207], [0.01386, -0.01194, -0.99983], [0.67899, -0.73392, 0.01818]]},
    "17": {"C": [-47.599, 53.34, 7.806], "f": 1149.9, "size": [2500, 1667], "c": [1233.6, 824.5], "R": [[-0.80286, -0.59602, -0.01282], [0.02027, -0.0058, -0.99978], [0.59582, -0.80295, 0.01674]]},
    "19": {"C": [55.143, -44.028, 6.232], "f": 1015.1, "size": [2500, 1667], "c": [1336.6, 936.6], "R": [[0.69622, 0.71779, 0.00735], [0.10553, -0.09222, -0.99013], [-0.71003, 0.69013, -0.13995]]},
    "03": {"C": [57.861, -41.562, 5.549], "f": 2744.6, "size": [2500, 1667], "c": [1419.9, 717.2], "R": [[0.40874, 0.91264, 0.00355], [-0.02523, 0.01519, -0.99957], [-0.9123, 0.40847, 0.02924]]},
    "M15": {"C": [-57.564, -63.789, 1.218], "f": 1331.9, "size": [1920, 1440], "c": [891.9, 749.0], "R": [[0.99745, 0.06266, -0.03422], [-0.04666, 0.20936, -0.97672], [-0.05404, 0.97583, 0.21175]]},
}
