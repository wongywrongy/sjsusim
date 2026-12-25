"""Measured facts about the Student Union that the interior is built on.

Frame: the building grid of the exterior model (blender/landmarks/student_union/params.py): origin at the manifest anchor,
u along the building, v to its left (north-west), turned 30.65 degrees counter-clockwise from east. Heights: metres of local Y
(NAVD88 minus 26.33), the same reference as the exterior. Not relative to the manifest anchor's height.

[X] exterior model (lidar and solved photos), [P] two public interior photos of the atrium solved for camera and room
together (residuals 1 to 15 px of 1410), [F] public floor plan, about 0.5 m inside the 1969 block, 1 m in the wings,
[E] estimate.
"""
import math

ID = "w25774831"
ANCHOR = (225.69, -139.98)
YAW = 30.65

# levels
LOWER = -4.10       # [X]
FOOT = -1.63        # the footings of the outside walls end just above this: ceilings below them go this low
GROUND = 0.36       # [X]
UPPER = 4.70        # [X]
SQUARE = -0.45      # [X] paving at the dining terrace doors
WEST = -0.93        # [X] paving at the west doors is -0.95
EAST = 0.40         # [X] east lobby
ROOF = 9.25         # [X] low roofs of the 1969 block

# 1969 block: 32 ft bays
BAY = 9.7536
U = [5.67 + BAY * k for k in range(7)]      # 5.67 15.42 25.18 34.93 44.68 54.44 64.19  [X]
V = [-31.10 + BAY * k for k in range(7)]    # -31.10 -21.35 -11.59 -1.84 7.91 17.67 27.42  [X]

# atrium: opening in the ground and upper floors [P] edges 29.10 and 40.83, [F] ends
A_U0, A_U1, A_V0, A_V1 = 29.10, 40.90, -17.00, 2.80
LIFT = (29.10, 33.40, -17.00, -14.30)       # [F][P]
# the two concrete piers are each other's half turn about this point [P]
MID = (35.22, -6.42)
PIER_N = (30.80, 36.56, -2.74, -2.38)       # u0 u1 v0 v1; tall west of 33.98
PIER_STEP, PIER_TALL, PIER_LOW = 33.98, 6.50, 5.29
JOINTS = (2.29, 1.43, -2.14, -3.00)         # pour joints [P]
# north stair [P]: a quarter turn. The lower flight runs along v from the north gallery up to the landing at the pier's end,
# the upper one from there along the pier to the west gallery. Read off photo 07 at known heights (12.5 in treads, 6.75 in risers).
STAIR_W = 1.77                              # with its two side beams of 0.13
LAND_U, LAND_V = (34.40, 36.17), (-2.38, 0.17)
LANE_A, LANE_B = 35.285, -1.255             # middle of the lower and of the upper flight
LAND_LO, LAND_HI = -1.87, 2.363
TREAD = 0.3175
SKY_TEETH = ((-16.6, -11.9), (-11.7, -7.0), (-6.8, -2.1), (-1.9, 2.8))      # [X] saw-tooth roof lights: low at the south end, glass at the north end
SKY_LOW, SKY_HIGH = 13.65, 15.55            # [X]
SKY_SLOPE = (2.9, 4.6, 13.6, 9.3)           # [X] sloping glass at the north end

# link between the old block and the west wing
L_SOUTH, L_NORTH = -22.10, 18.28            # [X] its glass walls
L_WEST = -12.8                              # [F]
L_TEETH = ((-19.0, -14.6), (-9.3, -4.7), (0.4, 5.1), (10.2, 14.9))          # [X]
L_TEETH_U = (-7.7, 0.85)                    # [X]
L_CEIL = 8.95                               # [X] roof 9.30 less its thickness
INFO = (1.35, 5.70, -17.00, -12.70)         # [F] Information Center

# west wing: glass on a circle [X]
W_C, W_R = (-89.785, -250.468), 242.53
E_C, E_R = (142.496, 200.768), 222.87


def turn(u, v):
    """The south stair and pier are the north ones turned half round."""
    return 2 * MID[0] - u, 2 * MID[1] - v


def arc_w(u, r=W_R):
    return W_C[1] + math.sqrt(r * r - (u - W_C[0]) ** 2)


def arc_e(u, r=E_R):
    return E_C[1] - math.sqrt(r * r - (u - E_C[0]) ** 2)
