"""Event Center: every measured number the build uses. Meters.

Frame: grid (u, v) = Blender (X east, Y north, origin at the manifest anchor) turned by THETA counter-clockwise, so the
walls are axis-aligned: +u is "grid east" (toward 9th St), +v is "grid north". Heights are project Y (NAVD88 - 26.33 m), and
the GLB keeps them: its manifest entry needs anchor y = 0 and baseY = 0.

Sources: [L] USGS 3DEP lidar 2020 (wall and roof returns, about 0.05 m), [P] read by eye from photographs whose cameras
were matched to lidar corners (0.1-0.3 m), [T] the venue's published floor plans and tech guide, [E] estimate.
"""
import math

OSM_ID = 25774723
ANCHOR = (286.42, -3.63)          # game x, z of the manifest anchor these numbers were measured from
ARENA_OSM_ID = 973338163          # the arena box mapped a second time inside this footprint
THETA = math.radians(30.70)       # [L] all wall fits agree within 0.2 deg. The OSM outline is turned 0.7-0.9 deg further;
                                  # six other well-fitted campus buildings match OSM within 0.12 deg, so it is this outline
                                  # that is turned, not the frame.
V0 = 0.85                         # [L] symmetry axis: north side = mirror image of the south side, v -> 2 * V0 - v
BASE = -1.1                       # walls start below the lowest ground around the building (-0.7)

# ------------------------------------------------------------------------------------------------ levels
FLOOR_COURT = 0.05                # [L] lower entrance and arena floor (at grade: ground returns -0.1..0.2 all around)
FLOOR_PLAZA_N = 4.14              # [L] north plaza, top of the north stair
FLOOR_CONCOURSE = 6.25            # [L] terrace and concourse
Z_RED = 2.64                      # [P] top of the terracotta base

# ------------------------------------------------------------------------------------------------- arena
U_GABLE_W, U_GABLE_E = -23.35, 54.29                                   # [L]
V_S = -34.07                      # [L] upper south wall (north: +35.77)
U_CORNER_W = -19.10               # [L] west end of the upper long walls, where the diagonal starts
U_BLOCK_E = 59.32                 # [L] east faces of the corner blocks
Z_WALL_BOTTOM, Z_LEDGE, Z_LEDGE_TOP = 5.11, 9.37, 9.55                 # [P], [L], [L]
V_TILE_FOOT, Z_TILE_FOOT = -32.86, 9.40                                # [L]
V_KINK, Z_KINK = -21.90, 19.42                                         # [L]
TILE_SLOPE = 0.888                # [L] rise over run, 41.6 deg
Z_MEMBRANE_EDGE, Z_CROWN = 18.28, 18.70                                # [L]
V_CANT = -20.35                   # [L] foot of the sloping inside of the ridge parapet
DIAG_FACE = 52.1                  # [L] -u - v on the cut corners' outer face (gable border, end pier)
DIAG_WALL = 51.4                  # [L] the louvred wall under that border
OVERHANG = [(-34.07, 5.11), (-32.54, 5.11), (-32.54, 4.51), (-31.64, 4.51), (-31.64, 3.91), (-30.76, 3.91),
            (-30.76, 3.30), (-29.91, 3.30)]                            # [P] stepped soffit, (v, y)
V_PIER, V_RECESS = -29.91, -29.04                                      # [P] pier faces, ground floor wall between them
Z_HEAD = 2.66                                                          # [P] openings between the piers
V_PANEL, U_ALCOVE, V_ALCOVE = -29.33, 49.32, -28.65                    # [P] second bay: red wall, then a deeper door alcove
Z_EXIT_HEAD = 2.44                                                     # [P] exit door leaves
BAY = 9.70                        # [P] pier and joint spacing
U_PIER0, W_PIER = 54.00, 0.92     # [P]
U_OVERHANG_W = -16.20             # [L] east end of the south terrace block under the overhang
EXIT_DOORS = [(54.49, 56.51), (56.52, 58.53)]                          # [P] first pair seen, second pair [T], in the first bay
ALCOVE_DOORS = [(49.42, 51.42), (51.44, 53.44)]                        # [P]+[T] in the alcove of the second bay

# truss of the gables (v, y); mirrored about V_TRUSS
V_TRUSS, HALF_BAY, POST = 0.82, 3.24, 0.80                             # [P]
Z_TR0, Z_TR1, Z_TRJ = 12.58, 17.47, 17.68
TRUSS_RECESS_W, TRUSS_RECESS_E = 0.60, 0.05                            # [P]
BORDER_JOINT = 1.67               # vertical distance of the border's inner joint below the sloping edge

# roof towers: (u0, u1, v0, v1)                                         [L]
Z_TOWER = 23.60
TOWERS = {"SW": (-14.95, -9.47, -22.13, -15.25), "NW": (-14.95, -9.50, 16.92, 23.77),
          "SE": (49.20, 54.29, -22.10, -15.22), "NE": (49.17, 54.32, 16.92, 23.74)}
ROOF_HATCHES = [(-5.5, 1.93), (3.41, .46), (12.34, 3.35), (20.98, -2.06), (30.02, 1.13), (38.7, -.48)]  # [L] 2.3 m, top 20.1
ROOF_DUCTS = [(-3.2, 7.0, 16.6, 17.4, 19.9), (16.1, 19.0, -15.6, -14.7, 20.1), (24.0, 25.2, -14.8, -13.8, 20.2),
              (30.0, 37.0, -16.4, -15.4, 20.3), (51.8, 53.2, -2.6, .6, 19.9)]                              # [L]

# --------------------------------------------------------------------------------------- upper concourse
U_CONC_W = -36.61                 # [L]
Z_CONC0, Z_CONC1 = 10.84, 11.47   # [L] roof at u = -35 and at the gable
Z_CONC_PARAPET = 11.10            # [L] west parapet
BAND = 51.9                       # [L] -u - v on the diagonal beam
Z_BAND0, Z_BAND1 = 9.85, 11.70    # [P], [L]
STEP = 2.43                       # [L] sawtooth of the entrance bays, in u and in v
T0 = (-35.83, -15.77)             # [L] first tip; tip k = T0 + k * (STEP, -STEP)
Z_DOOR_HEAD = 8.40                # [P]
CUBE = 1.30                       # [L] medallion blocks at both ends of the beam
CUBE_W, CUBE_E = (-36.95, -16.10), (-23.75, -29.20)                    # [L] outer corners
Z_CUBE0, Z_CUBE1 = 9.85, 11.13

# ---------------------------------------------------------------------------------------- west buildings
U_W = -81.80                      # [L] west faces
V_TERR_S = -34.09                 # [L]
V_TERR_N = 29.73                  # [L]
SPORT = (-49.89, -42.62, -17.62, 17.72)                                # [L]
Z_SPORT_ROOF, Z_SPORT = 8.64, 8.98
MEDAL = (-56.26, -48.60, -1.75, 3.47)                                  # [L]
Z_MEDAL_ROOF, Z_MEDAL = 9.63, 9.88
MEDALLION = (0.84, 7.34, 4.24)    # [P] centre v, centre y, size
Z_EAVE, LEANTO_SLOPE = 3.72, 0.42                                      # [L]
Z_FASCIA = 4.00
Z_CANOPY_ROOF = 3.72
CANOPY = [(-49.89, 9.80), (-56.26, 3.47)]                              # [L]
LEANTO_WINDOWS = [(-2.83, -4.74, 3), (-5.20, -8.41, 5), (-9.39, -11.31, 3), (-11.75, -13.67, 3)]           # [P]
LEANTO_DOOR = (-14.92, -16.72)     # [P] in the back wall of a recess 1 m deep, v -14.72..-16.84
U_LEANTO_DOOR, V_LEANTO_RECESS = -55.27, -14.72
Z_SILL = 0.79
COURT_WINDOWS = [(-56.44, -58.83), (-59.50, -62.03), (-62.74, -65.18), (-65.97, -68.42)]                    # [P] along u, 6 x 3 panes
Z_CWIN = (2.66, 3.93)
LOWER_DOORS = [(-48.6, 16.02, 14.57), (-47.5, 13.36, 11.58), (-45.6, 10.54, 8.55)]                          # [P] v, [T] u: door pairs
LOWER_STEPS = [13.59, 10.64]      # [P] v where the recess steps back from one door wall to the next
LOBBY_WINDOW = (6.95, 4.60, 1.05, 2.20)                                # [P] v north, v south, sill, head
Z_LOBBY_HEAD = 2.32               # [P] door frames
LIFT = 0.06                       # the court's paving lies this far above the ground the game drapes
BLUR = 3.5                        # that ground is the terrain blurred by this many meters, see terrain.py
V_COURT_S, V_COURT_N = -16.84, 16.08                                   # [L] court walls

# stairs
S_OPENINGS = [[(-80.30, 1.56), (-76.00, 3.75), (-76.00, 6.20), (-80.30, 6.20)],
              [(-74.90, 4.18), (-71.00, 6.11), (-71.00, 6.20), (-74.90, 6.20)]]                              # [P] (u, y)
N_OPENING = [(-80.30, 1.86), (-78.39, 1.86), (-75.05, 3.72), (-75.05, 4.02), (-80.30, 4.02)]                # [P]
U_N_RED = -74.35                  # [P] the north cheek is sand coloured to the ground west of here
S_STAIR = dict(v0=-26.42, v1=-17.60, u0=-81.50, z0=-0.10, n1=20, r1=0.155, t1=0.305, land=3.00, u2=-74.50, n2=18,
               r2=3.25 / 18, t2=0.3085, top=6.25)                      # [L]
N_STAIR = dict(v0=7.15, v1=16.04, u0=-81.10, z0=-0.30, n1=18, r1=2.8 / 18, t1=0.2965, land=2.50, u2=-75.10, n2=10,
               r2=0.164, t2=0.31, top=4.14)                            # [L]
N_STAIR2 = dict(v0=18.0, v1=28.0, u0=-47.45, z0=4.14, n1=13, r1=2.11 / 13, t1=0.312, top=6.25)            # [L]
RAILS_S, RAILS_N, RAILS_N2 = (-19.8, -22.0, -24.2), (9.4, 11.6, 13.8), (20.4, 22.9, 25.4)      # handrails standing on the three stairs, v
BEAM = (-81.80, -80.93, 2.64, 4.15)                                    # [L] over the foot of both stairs
PYLON_S, PYLON_N = (-17.55, -16.40), (5.85, 7.15)                      # [L]
PYLON_U1, Z_PYLON, Z_PYLON_CAP = -80.30, 7.30, 7.45
Z_WALL_S, Z_WALL_N = 7.45, 5.25   # [L] walls beside the stairs
N_DRUM = (-69.86, 15.08, 8.43)    # [L] centre, outer radius

# planter blocks and railings
Z_BLOCK, Z_BLOCK_IN = 7.38, 6.95
S_BLOCKS = [-68.6, -62.1, -55.6, -49.2, -42.8, -36.2, -29.5]           # [L] 1.75 wide, v -34.09..-32.5
ROW2 = [-62.2, -55.7, -49.3, -42.8, -36.3, -29.6]                      # [L] v -29.2..-27.6
N_BLOCKS_LOW = [-68.5, -62.0, -55.7]                                   # [L] north plaza, top 5.25
N_BLOCKS_HIGH = [-36.2, -29.5]                                         # [L] north terrace
COURT_BLOCKS = [(-68.0, -63.29), (-61.61, -56.99), (-55.19, -50.36)]   # [P]+[L] railings on the wall over the court, blocks between

# --------------------------------------------------------------------------------------------- east side
U_RING, V_RING = 63.415, -20.73   # [L] (north wall +22.42)
Z_RING0, Z_RING1, Z_RING = 12.21, 12.00, 12.75                         # [L] roof at the gable, at the edge, parapet
ANNEX = (63.415, 69.94, -15.12, 7.55)                                  # [L]
Z_ANNEX_ROOF, Z_ANNEX = 6.18, 6.60
ANNEX_LOW = (63.415, 69.98, -23.30, -15.12)
Z_LOW_ROOF, Z_LOW = 4.05, 4.75
E_DRUM = (64.09, -24.50, 4.27)    # [L] centre, outer radius; the round wall goes on to v = V_RING on both sides
E_DRUM_IN = 0.50                  # [L] its thickness
Z_E_DRUM = 4.45                   # [L]
Z_E_LAND = 3.39                   # [L] half landing
E_CHEEK = (-24.87, -24.55, 7.55, 4.42)                                 # [L] wall between the flights: v0, v1, top at the block and at the landing
E_UPPER = dict(u0=63.95, z0=3.39, n=18, r=2.86 / 18, t=0.2875)         # [L] climbs west to 6.25
E_LOWER = dict(u0=59.00, z0=0.10, n=20, r=3.29 / 20, t=0.2632)         # [L] climbs east from under the block to the landing
E_RECESS = (57.80, 8.55)          # [P] upper exit doors: back of the recess, its head
DOCK = (8.40, 21.70, 4.57)        # [L]+[T] opening in the east wall: v0, v1, head
YARD_WALL = [(68.10, 2.60), (73.30, 2.30)]                             # [P] u, top; along v = -24.3
BOLLARDS = [(67.1, -32.4), (67.1, -30.9), (71.2, -32.5), (70.9, -29.4)]                                    # [P]
RING_JOINTS = [-15.44, -7.30, 0.85, 9.00, 17.14]                       # [P] first one, the others by symmetry [E]
FENCE = (8.0, 34.0, -32.2, 2.60)  # [P] black steel fence round the bicycle racks: u0, u1, v, height

# ------------------------------------------------------------------------------------------------- court
PLANTERS = [(-78.4, .8), (-73.4, .8), (-68.3, .8), (-63.5, .8)]        # [L] centres
PLANTER_R, PLANTER_H = 0.70, 1.07 # [P]
CHEVRON = (-78.45, 5.08, 0.30)    # [P] dark paving bands at 45 deg: first point (on the first planter), spacing, width
BORDER = [(-81.52, -81.24), (-80.60, -80.32)]                          # [P] double band along the paseo
U_COURT_W = -81.80                # [P] west edge of the pink paving
LAWN = [(-57.00, -4.45), (-68.20, -4.45), (-78.55, -14.80), (-78.90, -15.60), (-57.00, -15.60)]             # [P] paving strip 1.2 m along the wall

# ------------------------------------------------------------------------------------------------ cameras
# Solved from lidar corners (residuals 0.5-7 px). Position (u, v, y); rows of R = image right, image down, forward.
CAMERAS = {
    "A": dict(C=(-104.981213, -20.896684, 1.516401), f=3150.5287, k1=-0.18224, size=(3210, 2403),
              R=((0.2321673860, -0.9725188038, 0.0174780184), (0.0839007104, 0.0021209411, -0.9964718623),
                 (0.9690505538, 0.2328146856, 0.0820874318))),
    "C": dict(C=(-127.189040, -67.826177, 9.760759), f=1114.6953, k1=0.0, size=(1270, 710),
              R=((0.6153632003, -0.7881980894, 0.0084795946), (-0.0872635654, -0.0788121133, -0.9930627981),
                 (0.7833984949, 0.6103543419, -0.1172790498))),
    "D": dict(C=(85.435262, -41.848463, 2.046256), f=1454.5628, k1=0.0, size=(1920, 1440),
              R=((0.4085140137, 0.9127124023, 0.0085071316), (-0.1685190716, 0.0845796997, -0.9820629292),
                 (-0.8970605460, 0.3997528550, 0.1883614392))),
    "F": dict(C=(-89.586975, -2.510005, 1.603464), f=1056.9676, k1=-0.11433, size=(1920, 1080),
              R=((0.0004160336, -0.9998344122, 0.0181927208), (0.1741833678, -0.0178421603, -0.9845515790),
                 (0.9847131467, 0.0035784759, 0.1741471022))),
    "H": dict(C=(-113.808605, -7.680504, 10.389921), f=1170.1504, k1=-0.07163, size=(1920, 640), cy=181.01,
              R=((-0.0903305246, -0.9959036891, 0.0040296760), (0.0424176919, -0.0078898553, -0.9990688112),
                 (0.9950081084, -0.0900754802, 0.0429566306))),
}

# ------------------------------------------------------------------------ inside, for the interior builder
# [T] floor plans registered to the lidar outline; about +-0.5 m
BOWL = {
    "floor": [(-13.0, -11.8), (46.0, -11.8), (46.0, 13.5), (-13.0, 13.5)],
    "stands": {"south": [(-9.5, -27.2), (49.0, -27.2), (49.0, -18.7), (-9.5, -18.7)],
               "north": [(-9.5, 20.6), (48.7, 20.6), (48.7, 29.0), (-9.5, 29.0)],
               "west": [(-22.4, -15.2), (-5.7, -15.2), (-5.7, 16.4), (-22.4, 16.4)]},
    "seatsPermanent": 4010, "seatsBleachers": 450, "clearHeightLowSteel": 11.58, "clearHeightHighSteel": 15.03,
}
