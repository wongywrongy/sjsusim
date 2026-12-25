"""Every dimension of the Diaz Compean Student Union model, in one place.

Frame: the building grid (u, v, z). u runs along the building ("grid east"), v is 90 degrees counter-clockwise ("grid
north"), z is up. Origin in plan = the manifest anchor of w25774831. z is WORLD height: z = 0 is world Y = 0
(26.33 m NAVD88), not the ground beside the building, which lies between -0.95 (west paseo) and +0.4 (junction terrace).
The grid is turned THETA_DEG counter-clockwise from east.

Source tags used in the comments:
  [L]  USGS 3DEP lidar, measured in this grid (a few centimetres for flat roofs, about 0.1 m for edges and walls)
  [P]  read from a photo through a solved camera (0.1 to 0.3 m)
  [F]  read from the public floor plan drawing (about 1 m)
  [O]  OpenStreetMap outline
  [E]  estimated from photos by eye, or from usual building practice
"""
import math

OSM_WAY = 25774831
THETA_DEG = 30.65            # [L][O] straight walls of all three parts agree; the lib's automatic angle is skewed by the curve
SEED = 1969

# ------------------------------------------------------------------------------------------------ levels (world Y)
Z_LOWER = -4.10              # [L] court paving at the theater glass; lower floor
Z_COURT = -4.18              # [L] middle of the court
Z_GROUND = 0.36              # [P][L] floor at the south junction doors; terrace outside is 0.30 to 0.40
Z_UPPER = 4.70               # [L] upper terraces 4.65 to 4.75, taken as the upper floor
Z_WEST_DOOR = -0.95          # [L] paving at the west doors
Z_TERRACE_DOOR = -0.45       # [L] paving at the dining terrace doors
SKIRT = -1.60                # walls run down to this level so sloping ground never opens a gap
SKIRT_COURT = -4.80

# ---------------------------------------------------------------------------------- west wing: one circle, several radii
# Building on the outside of the circle: v = CV + sqrt(R^2 - (u - CU)^2), a larger R lies farther north (inside).
W_CU, W_CV = -89.785, -250.468      # [L] fitted, rms 0.02 m on the screen
W_R_CANOPY = 238.169                # [L] outer edge of the canopy
W_R_ROOF = 240.318                  # [L] roof edge
W_R_SCREEN = 240.579                # [L] face of the perforated screen
W_R_GLASS = 242.53                  # [P] glass line, about +-0.4 m
W_ROOF_Z = 9.20                     # [L]
W_LIP_Z = 9.45                      # [L]
W_FASCIA_BOTTOM = 8.53              # [P]
W_ROOF_U0 = -101.60                 # [L] west edge of the low roof
W_TIP = (-8.45, -24.05)             # [L] east tip, where the curve meets the glass link
W_SCREEN_Z = (3.12, 7.62)           # [L][P] four rows
W_SCREEN_ROWS = 4
W_SCREEN_PANEL = 1.50               # [P] panel width
W_SCREEN_U = -99.40                 # [L] west return of the screen
W_SCREEN_CORNER_V = -10.08
W_SCREEN_V1 = 2.25                  # north end of the west return
W_SCREEN_END_U = -13.6              # [L] screens stop here, plain panel to the tip (-15 to -12.5)
W_CANOPY_Z = (2.82, 3.14)           # [L] top 3.10 to 3.18, [P] underside
W_CANOPY_U0 = -101.40               # [L]
W_GLASS_U = -97.40                  # [P] west glass
W_CWALL_V = 2.30                    # [L] silver side wall closing the front volume on the north
W_BALLROOM_V0 = -4.90               # [L] south wall of the tall part
W_LINK_U = -16.0                    # [L] west side of the link roof

# west end: tall white frame, concrete box, louvers
WE_FRAME_U = (-98.2, -94.7)         # [L] roof strip of the frame
WE_FRAME_V = (-5.0, 29.2)           # [L]
WE_FRAME_Z = (12.42, 13.22)         # [L] top, [P] underside
WE_SLAB_V = (28.3, 29.2)            # [L] hanging north slab
WE_SLAB_U1 = -93.5                  # [L]
WE_SLAB_BOTTOM = 1.35               # [P] hangs clear of the ground on one leg
WE_BOX_U = -97.30                   # [L] west face of the box
WE_BOX_V = (6.35, 26.88)            # [L] north, [P] south end (6.1 to 6.7)
WE_BOX_TOP = 8.90                   # [P][E] 8.4 to 8.95
WE_WIN_UPPER = (7.92, 24.95, 5.30, 6.42)     # [P][E] v0, v1, z0, z1 of the upper strip window
WE_WIN_LOWER = (8.05, 25.10, -0.35, 0.80)    # [P][E]
WE_BOX_JOINTS = (8.0, 9.9, 12.9, 14.4, 17.6, 19.9, 21.2, 24.2)   # [P][E] irregular vertical joints
WE_LOUVER_BLADES = 18               # [P]
WE_NOOK_Z = 2.37                    # [P] ceiling of the recess between glass and box
WE_NOOK_DEPTH = 3.0                 # [E]

# north side of the west wing
N_WALL_V = 29.19                    # [L] white panel wall
N_WALL_U = (-87.2, -24.6)           # [L]
N_WALL2_V = 27.97                   # [L] second, shallower stretch
N_WALL2_U = (-24.5, -12.82)         # [L]
N_EAST_U = -12.82                   # [L] east face, v 18.2 to 28
N_PARAPET_BASE = 9.40               # [L]
N_PARAPET_TOP = 13.00               # [L] perforated parapet
N_PARAPET2_TOP = 12.70              # [L]
N_UNDER_Z = 2.30                    # [L] underside of the overhang west of N_OVERHANG_U
N_OVERHANG_U = -60.0                # [L]
N_RECESS_V = 27.0                   # [E]
N_SLITS_U = (-69.5, -60.5, -51.5, -42.5, -33.5)   # [E] spacing by eye from the aerial view
N_WINDOW = (-84.6, -79.4, 3.0, 6.6)               # [E] u0, u1, z0, z1
N_CANOPY = (-94.0, -87.0, 22.0, 31.8, 2.42, 2.70) # [L] u0, u1, v0, v1, z0, z1 (top 2.7), thickness [E]
N_DOOR = (-91.8, -89.8, -0.82, 1.45)              # [F] u0, u1 in the recess behind the canopy; sill [L], head [E]
SERVICE_ROOF_Z = 9.14               # [L] 9.08 to 9.21, also the low roof in the north-east corner (u -20.5 to -12.8)
N_UNITS = ((-72.2, -68.2), (-67.6, -63.4), 27.4, 28.75, 12.05)    # [L] u of two units behind the parapet, v0, v1, top

# ballroom
B_U = (-94.7, -27.0)                # [L] shed roof
B_V = (-4.9, 27.2)                  # [L]
B_Z = (13.0, 16.3)                  # [L] south edge, north edge
B_EAST_U = -16.0                    # [L] flat part
B_FLAT_Z = 13.18                    # [L] 13.11 to 13.25
B_FLAT = ((-27.0, -4.9), (-16.0, -4.9), (-16.0, 19.3), (-20.5, 19.3), (-20.5, 24.4), (-24.6, 24.4), (-24.6, 27.2), (-27.0, 27.2))  # [L]
B_WELL = (-93.2, -77.7, 18.2, 24.7, 12.8)     # [L] mechanical well: u0, u1, v0, v1, floor
B_TRENCH_V, B_TRENCH_Z = 20.4, 9.2             # [L] its south part is an open shaft
B_SHAFT = (-47.4, -38.7, 22.6, 25.1, 9.2)      # [L] second shaft: u0, u1, v0, v1, floor
B_SOLAR = ((-55.2, -31.6, 0, 18), (-88.4, -57.0, 0, 12), (-72.3, -57.0, 12, 16))        # [L], seen on NAIP: u0, u1, first and last row of panels
B_SOLAR_GAPS = ((-76.6, -72.3, 9, 10), (-76.6, -70.7, 8, 9), (-72.6, -70.6, 2, 3))      # [L]
B_SOLAR_ROW = (-0.60, 1.18, 1.00, 0.15, 0.23)  # [L] first row v, pitch, depth, height over the roof at the south and north edge
B_BOX = (-16.3, -12.7, 9.8, 17.8, 12.1)       # [L] stair or lift head: u0, u1, v0, v1, top

# --------------------------------------------------------------------------------------------- glass link and tower
L_U = (-16.0, 1.0)                  # [L]
L_V = (-22.5, 18.5)                 # [L]
L_ROOF_Z = 9.30                     # [L] 9.25 to 9.4
L_LIP_Z = 9.50                      # [L]
L_SOUTH_V = -22.10                  # [L] south glass
L_SOUTH_U = (-8.38, 1.47)           # [P]
L_NORTH_V = 18.28                   # [L] north glass
L_MULL = 1.233                      # [P] mullion spacing
L_TRANSOMS = (2.90, 5.76, 8.35)     # [P] door head, floor band, top band
L_DOOR_S = (-7.05, -2.18, 0.36, 2.71)   # [P] u0, u1, floor, head of the sliding unit
L_DOOR_N = (-6.0, -2.6, 0.36, 2.71)     # [F] plan, size [E]
L_TEETH = ((-19.0, -14.6), (-9.3, -4.7), (0.4, 5.1), (10.2, 14.9))    # [L] v of each sawtooth skylight
L_TEETH_U = (-7.7, 0.85)            # [L]
L_TEETH_Z = 11.70                   # [L]

T_ROOF_U = (-15.80, -10.45)         # [L]
T_ROOF_V = (-31.97, -26.55)         # [L]
T_ROOF_Z = (18.85, 19.17)           # [L]
T_OPEN = (-14.0, -12.1, -30.4, -28.2)   # [L] opening in the roof
T_WALL_V = -26.70                   # [L] plain silver wall on the north side
T_WALL_Z0 = 5.60                    # [P] its lower edge
T_BOX_U = (-14.87, -11.37)          # [L] perforated box, 3 panels a side
T_BOX_V = (-31.0, -27.5)            # [L]
T_BOX_Z = (4.44, 18.0)              # [P] 12 rows
T_BASE_U = (-15.41, -10.84)         # [L] concrete base
T_BASE_V = (-31.44, -27.07)         # [L]
T_BASE_Z = (0.0, 3.80)              # [L]

# ----------------------------------------------------------------------------------------------- centre block, 1969
C_GRID = 9.7536                     # [L] 32 ft bays
C_U0 = 5.67                         # [L] first column line
C_V0 = -31.10                       # [L]
C_BAYS = 6
C_RING_OUT = 4.52                   # [L][O] outer edge of the ring, outside the column line
C_RING_IN = -0.95                   # [L] inner edge
C_RING_TOP = 13.32                  # [L]
C_FASCIA_BOTTOM = 12.27             # [P]
C_RING_SOFFIT = 12.75               # [E] flat slab between the beams
C_NOTCH_W = 1.02                    # [O] recess in the fascia at every column line
C_NOTCH_D = 0.58                    # [O]
C_CORNER = (0.50, 0.95)             # [O] corner step: along, out
C_BRACKET_S = 0.72                  # [L] half spacing of a bracket pair (fold of 84 lidar returns)
C_BRACKET_W = 0.52                  # [L][P]
C_BRACKET_TIP = 5.10                # [L] 0.4 to 0.8 m past the fascia
C_BRACKET_Z = (12.05, 11.48, 10.95) # [P] tip top, tip bottom, root bottom
C_PIER_OUT = (-0.90, 1.37)          # [P]
C_INNER_BEAM = (-0.95, -0.25, 11.75)    # [E] out0, out1, bottom
C_ROOF_Z = 9.25                     # [L] enclosed roof inside the ring
C_BAND_TOP = (8.40, 9.38)           # [L] roof edge band
C_BAND_MID = (3.45, 4.68)           # [L][P] upper floor band
C_HIGH = (1.16, 26.2, -11.7, 17.75) # [L] part roofed at ring height
C_HIGH_SUB = (10.4, 20.7, -14.13, -11.7, 12.12) # [L] u0, u1, v0, v1, top
A_TEETH_U = (29.0, 41.0)            # [L] atrium skylights
A_TEETH_V = ((-16.6, -11.9), (-11.7, -7.0), (-6.8, -2.1), (-1.9, 2.8))  # [L]
A_TEETH_Z = (13.65, 15.55)          # [L]
A_SLOPE = (2.9, 4.6, 13.6, 9.3)     # [L] glass slope at the north end: v, v, top, bottom (almost no returns, so glass)
A_STAIR = (30.1, 37.7, -23.9, -21.2, 13.0)      # [L] stair and lift head
C_UNITS = ((26.9, 28.0, -2.3, 7.0, 11.15), (28.0, 33.7, 5.9, 7.0, 11.10), (34.9, 35.6, 6.2, 7.0, 10.8),          # [L] ducts and units on the low roof:
           (40.95, 43.9, 1.5, 2.8, 12.2), (43.9, 47.6, 1.5, 2.8, 11.15), (45.6, 46.6, 0.9, 1.5, 11.6),          # u0, u1, v0, v1, top
           (40.95, 43.9, -8.6, -7.3, 12.2), (43.9, 47.6, -8.6, -7.3, 11.15), (45.6, 46.6, -9.1, -8.6, 11.6),
           (40.95, 43.9, -15.7, -14.5, 12.2), (43.9, 47.6, -15.7, -14.5, 11.15), (45.6, 46.6, -16.4, -15.7, 11.6),
           (44.5, 50.2, -2.4, -1.3, 10.9), (49.4, 50.2, -1.3, 0.6, 10.8), (46.4, 46.9, -0.6, 0.6, 10.7), (46.4, 46.9, -10.8, -9.8, 10.7),
           (46.4, 46.9, -18.0, -17.0, 10.7), (44.3, 45.2, 7.4, 10.5, 10.55), (45.3, 46.3, 11.1, 11.9, 10.7), (44.4, 45.4, -12.0, -11.0, 10.3),
           (13.1, 14.4, 23.9, 24.6, 10.7), (45.3, 46.3, 22.5, 23.1, 10.7), (26.5, 27.6, -28.4, -27.8, 10.7))
C_COURT = (36.8, 43.9, -20.0)       # [F] covered court on the south side: u0, u1, back
C_COURT_RAMP = (-31.0, -0.26, -24.0, 0.34)      # [E] its floor climbs from the paseo to the doors: v, z, v, z
V_NORTH_GROUND = 28.65              # [F] ground floor wall of the north side
C_SW_TERRACE_V = (-31.0, -20.3)     # [L]
C_SW_TIP_U = 1.0                    # [P] tip of the terrace beam, white cap 0.85 m long

# ------------------------------------------------------------------------------------------------------- east wing
E_CU, E_CV = 142.496, 200.768       # [L] centre of the north face arc, rms 0.08 m
E_R_ROOF = 220.536                  # [L]
E_R_SCREEN = 220.920                # [L]
E_R_CANOPY = 218.761                # [L]
E_R_GLASS = 222.87                  # [P] about +-0.4 m
E_SCREEN_Z = (4.13, 8.61)           # [L][P] four rows
E_SCREEN_ROWS = 4
E_SCREEN_PANEL = 1.167              # [P]
E_SCREEN_U = (73.65, 99.30)         # [L][P]
E_FRAME_Z = (9.31, 10.25)           # [L] top, [P] fascia bottom
E_FRAME_U = (72.5, 101.75)          # [L]
E_SLAB = (-22.10, 9.88, 0.0255)     # [L] raised front slab: south edge v, its top there, rise per metre going north
E_FRAME_WALL_V = -21.74             # [L] south face of the tall frame's side wall
E_FRAME_WALL_T = 0.88               # [P]
E_CANOPY_Z = (3.65, 4.00)           # [L] top, [P] thickness
E_PIER_U = (72.5, 73.7)             # [L] silver pier at the west end of the screen
E_BAY = (68.95, 72.3, -8.15, -4.1, 9.38)        # [L] tall glass bay: u0, u1, v, z0, z1
E_ROOF_Z = 9.02                     # [L] main roof, 8.95 to 9.10
E_WALL_U = 97.80                    # [L] three-panel concrete wall
E_WALL_V = (-30.2, -23.3)           # [L]
E_WALL_TOP = 9.10                   # [L]
E_SLOT_U = 94.80                    # [L][O] back of the glass slot between that wall and the frame
E_SF_TOP = (8.80, 9.60)             # [L] south frame: roof band
E_SF_SLAB = (3.50, 4.00)            # [L] south frame: bottom slab
E_SF_V = (-35.9, -33.7)             # [L]
E_SF_U = (67.61, 99.6)              # [L]
E_SF_RETURN_V = -30.7               # [L] both slabs widen to here at the east end,
E_SF_RETURN_U = 93.2                # [L] east of this line
E_SF_SCREEN = (-35.70, 74.8, 99.2)  # [L] screen on the south side: v, u0, u1
E_SF_GLASS = (-34.70, 97.75)        # [L][P] glass behind it: v, and its east side u
E_UPPER_GLASS_U = 98.35             # [E] east side of the upper glass, 0.95 m behind the screen
E_LOBBY_Z = 0.40                    # [L] floor behind the east doors
E_DOOR = (99.6, -20.72, -18.05, 0.36, 2.75)     # [P][F] u, v0, v1, floor, head: between the frame wall and the glass corner

# --------------------------------------------------------------------------------- east terrace, court, outside stair
ET_Z = 0.34                         # [L] east terrace
ET_V = -7.62                        # [L] edge over the court
ET_U = (73.7, 93.4)                 # [L]
ET_FASCIA = (-0.65, 0.08)           # [P] silver band under the edge
ET_STEPS = ((99.35, -23.7), (101.55, -8.5))     # [L] top edge of the entrance steps
ET_RISERS, ET_TREAD, ET_FOOT = 5, 0.46, -0.42   # [L][P]
ET_BENCHES = (90.6, 84.4, 76.2)     # [P] u of the middle of the wooden benches along the glass
ET_CURB = ((100.45, -8.1), (100.1, -4.0), (99.55, 3.6))         # [L] low wall of the ramp north of the terrace
TH_V = -8.45                        # [P] theater glass, about +-0.5 m
TH_U = (73.9, 91.8)                 # [P]
TH_HEAD = -1.50                     # [P]
TH_MULL = (91.85, 90.7, 88.7, 86.7, 84.7, 82.75, 80.85, 76.9, 75.4, 73.9)   # [P]
TH_DOOR = (76.9, 80.85, -4.10, -1.62)           # [P]
CT_WALL = ((92.75, -7.7), (92.70, -2.0), (92.60, 2.0), (92.25, 6.0), (91.80, 9.0), (91.35, 12.0), (91.05, 14.2))   # [L] east wall, court face
CT_NORTH = 13.05                    # [L] top edge of the seat steps, moved 0.5 m over the slope of the game terrain
CT_SEATS = (82.3, 92.6, 8, 1.03)    # [L] u0, u1, risers, tread; court floor to plaza
CT_STAIR = (76.2, 80.7)             # [L] u of the court stair
CT_STAIR_V = (7.35, 11.95, 13.55, 16.45)        # [L] foot, landing, foot of the upper flight, top
CT_LANDING_Z = -1.70                # [L]
CT_BLOCKS = ((6.1, 9.25, -2.40), (9.25, 12.45, -1.00), (12.45, 18.1, 0.20))     # [L] stepped planters: v0, v1, top
CT_BLOCKS_U = (80.7, 82.3)          # [L]
PLAZA_Z = -0.30                     # [L] plaza north and east of the court
NP_V, NP_TOP = 7.75, -0.12          # [L] planted ground between the court and the north-east plaza: south edge, wall top
PW_OUT = ((97.35, -8.5), (97.30, -6.0), (97.20, -4.0), (97.00, -2.0), (96.85, 0.0), (96.60, 2.0), (96.35, 4.0), (96.05, 6.0), (95.75, 8.0),
          (95.35, 10.0), (94.85, 12.0), (94.25, 14.0), (93.55, 16.0), (92.85, 18.0), (92.15, 19.8))     # [L] long curved wall, outer face
PW_TOP = (0.87, 0.87, 0.87, 0.87, 0.87, 0.84, 0.80, 0.70, 0.62, 0.52, 0.46, 0.44, 0.32, 0.26, 0.20)    # [L]
PW_T = 0.66                         # [L] 0.5 to 0.7
PW_WIDE = (94.2, 95.65, -8.5, -0.2, 0.87)       # [L] broad end beside the terrace: u, u, v, v, top
SIGN = ((94.75, 11.3), (93.3, 15.5), 0.72, 1.24)                # [P] blue theater sign behind the wall
OS_PLATFORM = (70.6, 77.3, 0.0, 6.45, 3.38)     # [L] outside stair platform
OS_FLIGHT = (72.5, 76.4, 6.45, 12.33, 22)       # [L][P] flight down to the plaza: u, u, v, v, risers
OS_SHORT = (68.65, 70.6, 1.0, 4.7, 8)           # [L] flight up to the upper terrace: u, u, v, v, risers
OS_WALL = (72.0, 75.0, 1.73)                    # [L] support wall
OS_TERRACE = (66.8, 68.6, -11.7, 8.2, 4.65)     # [L] upper terrace on the east side

# ----------------------------------------------------------------------- junction terrace, dining terrace, low walls
JT_Z = (0.24, 0.35)                 # [L] south junction terrace at u -25 and from u -8 on
JT_STEPS = (-8.25, 1.05, -33.05, 7, 0.39, -0.42)                # [L][P] u0, u1, v of the top edge, risers, tread, foot
JT_CHEEKS = ((-9.35, -8.25, 0.52), (1.05, 1.95, 0.48))          # [L] walls beside the steps: u0, u1, top
JT_CHEEK_V = (-36.0, -32.75)        # [L]
JT_RAMP = (-21.4, -9.35, -35.10, 0.15, -33.25, 0.47)            # [L] ramp: u0, u1, outer wall v and top, inner curb v and top
JT_WALLS = ((-18.6, -31.1, -27.5, 0.80), (-8.85, -30.7, -28.3, 0.80))                 # [L] seat walls: u, v0, v1, top
JT_PLANTER = (-29.75, -22.0, -35.0, -27.55, 0.33)               # [L] raised bed west of the tower: u0, u1, v0, v1, top
DT_BED = (-83.9, -75.6, -26.6, -15.6, 0.05)     # [L] raised bed at the west end of the dining terrace
DT_WALL_V, DT_WALL_TOP = -13.35, 0.06           # [L] upper tier of the planter along the walkway
DT_WALL_U = (-84.6, -69.0)          # [L]
DT_FRONT = (0.75, 0.42)             # [P] lower tier: distance in front of it, height above the walkway
DT_SEATS = (-75.2, -68.4, -65.1, -59.9, -55.5, -50.2, -45.8, -40.5, -37.1)            # [L] u of the seat walls across the terrace
DT_SEATS_V, DT_SEATS_TOP = (-34.3, -28.2), 0.08 # [L]
DT_EDGE = (-34.35, -69.6, -36.8)    # [L] v, u0, u1 of the terrace edge above the paseo
UMBRELLAS = ((-55.7, -18.7), (-52.5, -17.0), (-49.7, -19.3), (-46.2, -18.9), (-42.5, -20.7), (-39.0, -20.4), (-55.8, -22.1), (-52.6, -20.4),
             (-49.4, -22.3), (-46.0, -21.6), (-42.3, -23.6), (-39.1, -23.4), (-55.0, -25.0), (-52.5, -23.5), (-49.7, -25.0), (-46.0, -24.7),
             (-42.4, -26.4), (-52.6, -26.8))    # [L] middles of the parasols, seen from above
NJ_WALL = (1.55, 2.40, 21.3, 29.0, 0.50)        # [L] seat wall beside the north entrance
YARD = ((-12.95, 28.1), (-12.95, 30.2), (-11.15, 30.2), (-8.05, 21.4), (-7.95, 20.1), (-11.0, 20.3))   # [L] screen wall of the yard
YARD_TOP = 2.05                     # [L]

# --------------------------------------------------------------------- construction sizes nobody can read from outside
WALL_T_NEW = 0.30                   # [E] solid walls of the wings
WALL_T_OLD = 0.35                   # [E] 1969 walls
GLASS_T = 0.15                      # [E] depth of the curtain wall frames
SLAB_T = 0.55                       # [E] upper floor, structure and ceiling not included


# --------------------------------------------------------------------------------------------------- derived helpers
def arc_w(u, r):
    """v on the west wing circle of radius r at u."""
    return W_CV + math.sqrt(r * r - (u - W_CU) ** 2)


def arc_w_phi(u, r):
    return math.asin((u - W_CU) / r)


def pt_w(phi, r):
    """(u, v) on the west circle; phi grows eastward, 0 = grid north of the centre."""
    return (W_CU + r * math.sin(phi), W_CV + r * math.cos(phi))


def arc_e(u, r):
    """v on the east wing circle of radius r at u (building south of the arc)."""
    return E_CV - math.sqrt(r * r - (u - E_CU) ** 2)


def arc_e_phi(u, r):
    return math.asin((u - E_CU) / r)


def pt_e(phi, r):
    """(u, v) on the east circle; phi grows eastward, 0 = grid south of the centre."""
    return (E_CU + r * math.sin(phi), E_CV - r * math.cos(phi))


def col_u(k):
    return C_U0 + C_GRID * k


def col_v(k):
    return C_V0 + C_GRID * k
