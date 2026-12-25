"""Robert D. Clark Hall (OSM w411542659): every measured number, in one place.

Pure Python (no bpy, no numpy), so the build, the previews and the checks all read the same values.

Frame ("grid"): u = along the building, about 59 deg true (toward 7th Street), v = 90 deg left of u, about 329 deg
true (toward San Fernando Street), meters, origin at the manifest anchor. The south front (v < 0) faces the statue lawn.
Heights are written as h = world Y (NAVD88 minus 26.33 m), the way the lidar and the game terrain give them.
Geometry uses z = h - BASE_Y.

Where a number comes from:
  [L] lidar (USGS 3DEP, 449,000 points on and around the building), good to about 0.05 to 0.1 m
  [P] photogrammetry: five photos whose cameras were solved against the lidar corners, good to about 0.05 to 0.2 m
  [O] the OSM footprint
  [G] a guess, or a mirror of a side that is documented
"""

OSM_ID = 411542659
MANIFEST_ID = "w411542659"
NAME = "clark_hall"

# The frame every measurement below was taken in; build.py stops if the footprint or anchor moves away from it.
THETA = 30.8288                 # degrees from east to +u, counter-clockwise
ANCHOR = (62.69, -102.58)       # game x, z

# Finished floor and paving at the main entrance: the game's terrain is -0.25 there. Pinned as baseY in the override.
BASE_Y = -0.25
# Walls run this far down so the lowest ground beside the building (-0.89 at the north-east) never shows a gap.
FOOT = -1.7


def Z(h):
    return h - BASE_Y


# ---------------------------------------------------------------------------------------------- footprint
# [O] outline in the grid frame, clockwise from the west wing's north-west corner
OSM_RING = [
    (-43.41, 16.71), (-35.79, 16.69), (-35.80, 23.46), (-27.30, 23.45), (-27.29, 20.94), (27.79, 20.87), (27.78, 23.40),
    (36.62, 23.39), (36.64, 16.55), (43.80, 16.54), (43.82, 8.42), (42.26, 8.42), (42.30, -5.99), (43.84, -6.00),
    (43.86, -14.00), (36.18, -13.99), (36.19, -18.11), (36.20, -20.79), (29.28, -20.78), (29.28, -21.10), (-3.63, -21.06),
    (-3.63, -23.68), (-15.60, -23.67), (-27.78, -23.65), (-27.79, -21.02), (-35.77, -21.01), (-35.80, -13.48),
    (-43.26, -13.47), (-43.28, -5.81), (-41.69, -5.81), (-41.73, 8.49), (-43.39, 8.50)]

# --------------------------------------------------------------------------------------- structural module
BAY = 7.98                      # [P] column spacing on the south front
M = BAY / 5.0                   # 1.596: windows, mirror glass and the end bays all follow it
COL0 = 0.07                     # [P] center line of the column grid
COLS = [COL0 + BAY * (k - 3.5) for k in range(8)]   # -27.86 ... 28.00
COL_W = 0.78                    # [P]

# Levels. Every floor is 4.10 m; the concrete shows a pair of reveals at each one. [L][P]
LIFT = 4.10
FLOORS = [-0.20, 3.90, 8.00, 12.10, 16.20]
REVEALS = [(3.90, 3.30), (8.00, 7.40), (12.10, 11.50), (16.20, 15.60), (20.30, 19.70)]
REVEAL_H = 0.045                # painted in the texture, see tex.py
REVEAL_D = 0.028

# Formwork, read off a rectified photo of the south-west tower and the west wing [P]
TIE_U = 0.9144                  # 3 ft
TIE_V = 0.4064                  # 16 in
PANEL = 1.2192                  # 4 ft plywood
# tie rows, meters below the upper reveal of a lift
TIE_ROWS = [0.14, 0.39] + [0.806 + 0.4064 * i for i in range(9)]

# -------------------------------------------------------------------------------------- towers and wings [L]
CHAMFER = 1.40                  # outer corners are cut below the square cap
TOWER_TOP = 23.72
TOWER_CAP = 22.20               # underside of the square cap
WING_TOP = 17.40
WING_CAP = 15.60
WING_ROOF = 16.32
MAIN_ROOF = 20.49
PARAPET_T = 0.50                # thickness of the free tower parapets

SW = dict(u0=-36.05, u1=-29.45, v0=-20.82, v1=-13.10, roof=23.43, roof_v1=-17.70, ret_u=-33.40)
SE = dict(u0=29.50, u1=36.36, v0=-20.87, v1=-13.30, roof=23.45, roof_v1=-17.70, ret_u=33.50)
NW = dict(u0=-36.05, u1=-27.15, v0=16.05, v1=23.62, roof=23.45)
NE = dict(u0=27.45, u1=36.34, v0=16.10, v1=23.52, roof=None, west_v0=20.00, south_u0=33.70)

WW = dict(u0=-43.57, u1=-35.80, v0=-13.87, v1=16.80, bay0=-5.81, bay1=8.55, bay_u=-42.00)
EW = dict(u0=43.88, u1=36.18, v0=-13.95, v1=16.60, bay0=-5.81, bay1=8.55, bay_u=42.30)

NORTH_V = 21.26                 # [L] face of the north front
WEST_WALL_U = -35.80            # floor 5 wall above the wing roofs [O][L]
EAST_WALL_U = 36.18

# --------------------------------------------------------------------------------------- main tile roofs [L]
# eave line, ridge line, extent along the wall
SOUTH_ROOF = dict(eave=(-21.15, 19.00), ridge=(-18.35, 22.35), a0=-29.45, a1=29.50)
WEST_ROOF = dict(eave=(-36.45, 19.00), ridge=(-33.50, 22.30), a0=-13.10, a1=16.05)
EAST_ROOF = dict(eave=(36.70, 19.00), ridge=(33.70, 22.30), a0=-13.30, a1=16.10)
TILE_W = BAY / 28.0             # 0.285 [P]
TILE_L = 0.42                   # exposed length of a course [P]
GUTTER = (18.95, 19.35)         # [P] dark brown box gutter
RIDGE_CAP = 0.35
NORTH_PARAPET = (18.60, 22.35)

# Roof items [L]
PENTHOUSE = dict(u0=-2.50, u1=4.60, v0=-18.50, v1=-15.00, top=21.78)
ROOF_UNITS = [                  # box, then the intake hood (toward the roof edge) and the sloped cowl (toward the middle)
    dict(u0=-20.05, u1=-11.00, v0=-10.50, v1=-6.95, top=24.04, hood=(-13.40, -11.10, -11.65), cowl=(-5.60, 23.30)),
    dict(u0=11.20, u1=20.40, v0=-10.50, v1=-6.95, top=24.04, hood=(11.40, 13.70, -11.65), cowl=(-5.60, 23.30)),
    dict(u0=-20.05, u1=-11.00, v0=9.80, v1=13.40, top=24.04, hood=(-13.40, -11.10, 14.40), cowl=(8.60, 23.30)),
    dict(u0=11.20, u1=20.40, v0=9.80, v1=13.40, top=24.04, hood=(11.40, 13.70, 14.40), cowl=(8.60, 23.30))]
ROOF_DUCT = dict(u0=-19.50, u1=20.00, v0=14.00, v1=15.70, top=22.29)
MAST = dict(u=-35.88, v=-17.72, top=27.4, r=0.03)   # [P] on the west parapet of the south-west tower

# -------------------------------------------------------------- south front, floor 4; lower floors are -4.1 and -8.2 [P]
S_U0, S_U1 = -29.45, 29.50      # between the tower walls
S4 = dict(
    lip_v=-20.79, lip=(11.45, 11.65),
    col_lo=(-20.72, 11.66), col_hi=(-18.94, 13.12),        # solar collectors, 40 deg
    sill=(-18.60, 13.38),
    win_v=-18.62, glass=(13.38, 14.04), head=14.26, beam_v=-18.62, beam_top=15.60,
    mir_hi=(-20.55, 15.42), mir_lo=(-19.93, 14.32), mir_frame=15.62,
    arm_h=14.30)
# Windows along the south front [P]: spans of glass; the rest of the wall is plain concrete
S_WIN_WEST_END = (-29.45, -28.25)
S_WIN_LAST_WEST = (-3.53, -2.32)
S_WIN_SMALL = (4.45, 5.60)
S_SLOT = (10.98, 11.65)
S_BLANK = [(-2.32, 4.45), (5.60, 10.98)]
S_WIN_EAST = (12.43, 27.61)
S_WIN_EAST_END = (28.39, 29.50)
COLLECTOR_W = 0.925             # four per half bay, then one 0.28 m strip
MIRROR_F2_U0 = -2.32            # floor 2 has mirror glass only east of the entrance pavilion

S5 = dict(face_v=-20.78, spandrel=(15.60, 17.35), lip_v=-21.00, opening=(17.35, 18.40), lintel=(18.40, 18.95),
          fin=(-20.78, -18.66), glass_v=-18.60, end_slot=1.24)

# South ground floor east of the pavilion [P]; the service door is only seen in a 1984 photo
S1 = dict(wall_v=-18.90, sill=0.10, head=2.10, windows=[(12.43, 19.63), (20.40, 27.60), (28.40, 29.50)],
          door=(4.50, 6.96, 1.95))

# ------------------------------------------------------------------------------------- entrance pavilion [P][L]
PAV = dict(
    u0=-28.41, u1=-3.37,
    fascia_v=-25.10, fascia=(2.36, 3.25), ledge_v=-24.35,
    roof_lo=(-24.35, 3.20), roof_hi=(-19.60, 5.46),
    rake_lo=(-25.07, 3.29), rake_hi=(-19.94, 5.73), rake_t=0.30,
    pier_v=(-24.60, -24.07), piers=[(-28.30, -27.53), (-20.25, -19.65), (-12.37, -11.95), (-3.90, -3.37)],
    downspout=(-11.83, -11.59),
    glass_v=-24.40, mull1=[-25.78, -24.02, -22.26, -20.49], mull2=[-18.84, -17.91, -16.96, -16.02, -15.08],
    mull3=[-9.72, -7.89, -6.10, -4.31],
    recess=(-14.70, -12.40), recess_v=-22.80,
    sign="ROBERT D. CLARK HALL", sign_u=(-17.90, -14.00), sign_h=(2.62, 2.92))

# ------------------------------------------------------------------------------------------- end bays [P]
# Written for the west end (u negative outward); the east end is its mirror [G]. Offsets are per floor: 0, -4.1, -8.2.
BAY_END = dict(
    parapet=(15.60, 17.40),
    box_u=-43.22, box=[(14.35, 15.60), (10.25, 11.50), (6.20, 7.40)],
    soffit_in=(-41.87, -0.54),                          # glazed soffit rises back to the wall: u, drop below the box
    ledge_u=-42.70, ledge_top=[12.00, 7.90, 3.85], ledge_t=0.25,
    rail_h=[12.95, 8.90, 4.87],
    window_u=-41.70,
    canopy=((-42.40, 3.10), (-43.40, 2.40)), base_u=-43.35, base_mull=0.80, panes=9)

# --------------------------------------------------------------------------------------- north front [L][P]
N_SPANDRELS = [(2.45, 5.10), (6.20, 9.20), (10.30, 13.20), (14.40, 17.30), (18.60, 22.35)]
N_LIP_V = 21.45
N_FACE_V = 21.30
N_SILL_V = 21.12
N_GLASS_V = 21.05
N_U0, N_U1 = -27.15, 27.45
N_BASE_SILL = 0.80

# ------------------------------------------------------------------------------------ small things [P]
SLITS = [(17.14, 18.42), (13.07, 14.18), (9.00, 10.08), (4.88, 6.02)]    # tall tower west face, v -14.33 to -13.87
SLIT_V = (-14.33, -13.87)
WING_WINDOW = dict(u=(-38.62, -37.50), h=(13.15, 14.27))
WING_DOOR = dict(u=(-38.08, -36.78), h=(3.92, 6.00), recess=0.32, surround=6.15)
WALL_LIGHTS = [("W", -14.60, 7.40), ("C", 0.0, 5.20), ("S", -31.00, 3.50)]
SCUPPER = dict(v=-15.55, h=20.62, r=0.085)

# White steel stairs at both south towers [L]; west values, the east ones mirror them about MIRROR_U
MIRROR_U = 0.155                # half way between the west and east tower faces and wings [L]
STAIR = dict(
    landing=(-38.40, -36.05, -15.60, -13.87, 3.87),
    flight1=((-15.60, 3.87), (-19.40, 1.83)), flight1_risers=12,
    mid_h=1.82,
    flight2=((-34.50, 1.82), (-31.40, -0.25)), flight2_v=(-23.00, -20.90), flight2_risers=12,
    fascia=0.33, rail=1.02, rails=8, mid_h_east=1.71)

# ------------------------------------------------------------------------------------- colours (sRGB hex)
COLORS = dict(
    concrete="#c6c4b7", concrete_dark="#8d8b80", tile="#cf8a60", tile_light="#dfa680", glass="#262d2b",
    collector="#8d9092", collector_seam="#5c5e63", frame="#33363a", bronze="#4b463f", gutter="#4a3d36",
    ridge="#8b8e90", unit="#9a9c9a", white="#e6e6e2", cream="#d8c8a0", roof="#a6a7a2", sign="#23262a",
    olive_glass="#45432e", mirror="#b9b4a4", blind="#a4957a", brown_door="#5d4636")

# ---------------------------------------------------------------------------------- solved photo cameras
# p = [f, cx, cy, yaw, pitch, roll, Cu, Cv, Ch, k1, aspect]: see preview.photo_camera(). Look-only comparison views.
# f, cx, cy in pixels of `size`; angles in radians; C in grid u, v and h. The photos stay in .tmp and refs (never shipped).
CAMERAS = dict(
    lawn=dict(size=(1024, 768), image="refs/black-power-statue/X2IuanBn-e88f24.jpg",
        p=[1288.739, 561.621, 318.184, 0.03111, 0.163736, -0.011663, -37.5606, -86.6101, 0.2788, -0.0231, 1.0]),
    choice=dict(size=(598, 800), image=".tmp/clark_hall/ref_choice1984.jpg",
        p=[1250.578, 282.62, 468.536, 1.034412, 0.119278, 0.020533, -61.9154, -51.0733, 1.2935, 0.01835, 1.0]),
    commons=dict(size=(4320, 3240), image=".tmp/clark_hall/ref_commons_dsc03919_full.jpg",
        p=[3584.603, 2267.224, 1659.59, 0.922513, 0.225763, -0.020496, -64.9984, -39.9564, 1.4326, -0.01143, 1.0]),
    old=dict(size=(745, 1074), image="refs/clark-hall/clark-18c474.jpg",
        p=[1559.315, 41.628, 591.179, 0.433605, 0.062843, -0.016328, -50.4399, -61.3643, 3.0617, 0.0, 1.0]),
    drone=dict(size=(1380, 960), image=".tmp/clark_hall/ref_drone_hero@2x.jpg",
        p=[1356.87, 666.605, 442.14, 0.523574, -0.053592, 0.006027, -45.2504, -77.4159, 16.6826, -0.02889, 1.00398]),
)
