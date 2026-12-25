"""Every number behind the King Library model. No bpy here, so checks and the collision export can import it too.

Frame. Plan positions are (u, v) in meters from the manifest anchor of OSM w25774796:
    +u  along the tall slabs toward the campus plaza (true heading 124.3 degrees)
    +v  90 degrees counter-clockwise from it, toward San Fernando Street / Hugh Gillis Hall (true heading 34.3)
Heights are "local Y": meters above the project's y0 (NAVD88 minus 26.33), the same zero as the game's terrain.
build.py shifts everything by -BASE_Y at the end, so z = 0 of the GLB is the height the game stands the model on.

Where numbers come from (see the tag on each block):
    [ring]   the manifest footprint (OSM)                      [lidar]  USGS 3DEP 2020 returns, fitted planes
    [photo]  read from a photo whose camera was solved from lidar-known corners (about 0.2 m)
    [guess]  not visible in any reference; follows the pattern of the neighbouring face
"""
import math

OSM_ID = 25774796
CANOPY_ID = "w973338176"          # separate OSM roof entry for the campus canopy; it is part of this model
THETA = math.radians(-34.3)        # rotation of +u from east, counter-clockwise

# Height the game stands the model on: the manifest entry's baseY, which the pipeline sets to the median terrain along
# the outline. The number here is only the fallback for a missing entry (see base_y()); check.py compares the two.
BASE_Y = -0.63


def base_y(entry):
    b = float(entry.get("baseY") or 0.0) if entry else 0.0
    return b if abs(b) > 1e-6 else BASE_Y


# ------------------------------------------------------------------------------------------------ FLOORS
# Finished floor levels, local Y. An interior can be fitted straight to these.
# [lidar] the sunshade ledges sit at 7.75, 12.15, 21.05, 25.45, 29.85 and 34.25: 4.40 m floor to floor.
FLOOR = {
    1: -0.40,    # ground floor; city podium and campus doors are both within 0.1 m of it [lidar]
    2: 5.55,
    3: 9.95,
    4: 14.40,
    5: 18.90,
    6: 23.30,
    7: 27.70,
    8: 32.10,
}
LOWER_LEVEL = -5.0                 # below ground, not modeled [guess]
SLAB_THICK = 0.75                  # floor slab plus ceiling void shown behind the glass [guess]

ROOF = 37.20                       # tall slabs, top of the membrane [lidar]
PARAPET = 38.43                    # top of the coping [lidar]
LOW_ROOF = 19.20                   # the 4-storey street blocks and the campus glass box terrace [lidar]
LOW_PARAPET = 20.42                # [lidar]
WALL_BOTTOM = -1.75                # walls run below the lowest terrain so nothing floats
COPING_H = 0.12                    # thin dark lip on top of the fascia
FASCIA_H = 0.50                    # grey-brown metal strip under the coping of the tall slabs [photo]
PARAPET_T = 0.55

# One typical slab storey, measured up from its floor [lidar + photo]
DEEP = 0.64                        # sill of the stepped-down windows
SHALLOW = 1.36                     # sill of the ordinary lower strip
BAND0 = 2.00                       # metal band, bottom (= head of the lower strip)
BAND1 = 2.64                       # metal band, top (= sill of the recessed clerestory)
HEAD = 3.60                        # head of the clerestory
RIBBON0, RIBBON1 = 15.80, 17.80    # floor 4: one flush sheet of glass
SHADE_Z = 2.17                     # top of the projecting sunshade above the floor
# horizontal mullions of the curtain walls, above each floor [lidar]
CURTAIN_LINES = (0.42, 1.30, 2.72)

# ------------------------------------------------------------------------------------------------ PLAN
# Tall slabs. Faces run counter-clockwise, outside on the right.
W0 = (-36.33, -26.17)              # west corner of the 4th Street slab [ring]
BS0, BST, BS1 = (-7.36, -26.17), (4.50, -31.80), (4.50, -26.20)   # 4th Street bump [ring + lidar for the tip]
S0 = (48.43, -26.36)               # south corner [ring]
S1 = (58.24, -5.35)                # corner of the campus notch [ring]
INNER_S = -5.42                    # the notch wall of the 4th Street slab, v [ring]
BOX_U = 42.70                      # front of the 4-storey glass box: 0.4 m proud of the ring, 0.2 m inside lidar
BRIDGE_U0, BRIDGE_U1 = 31.95, 36.15  # full-height bridge between the slabs [lidar]
N0 = (42.84, 2.89)                 # inner corner of the San Fernando slab at the notch [ring]
N1 = (52.90, 23.82)                # its outer corner [ring]
R0, R1, R2, R3 = (15.22, 23.94), (15.21, 16.07), (4.14, 16.06), (4.10, 23.32)  # recess in the north-east face [ring]
BN1, BN2 = (-7.60, 29.35), (-7.60, 23.90)                          # San Fernando side bump [lidar]
NW1 = (-48.22, 23.86)              # north corner [ring]
E1 = (-45.84, 19.70)               # where the low corner block meets the blank wall [ring]
NW0 = (-36.87, 4.46)               # end of the blank wall at the sail
INNER_N = 2.89                     # inner wall of the San Fernando slab, v
SW_NW_TOP = (-36.30, -6.49)        # end wall of the 4th Street slab starts here, next to the sail

# Low blocks, on the street grid (true 59.3 / 329.3)
K = (-56.32, -2.40)                # the street corner itself, 4th and San Fernando [ring]
E2 = (-36.28, -11.92)              # end of the 4th Street face of the corner block [ring]
NB0, NB1 = (-7.34, 28.35), (-35.85, 41.35)   # San Fernando block, north-east face [ring]
NB2 = (-43.84, 23.86)
LB = (21.08, -39.76)               # 4th Street south block, south corner [ring]
LB2 = (27.60, -26.10)              # [ring]

# The sail: a glass wedge with a sloped top, over the atrium [lidar plane fit, rms 0.025 m]
SAIL_A, SAIL_B = (-42.63, 4.41), (-36.21, -6.49)   # its street face, before the overhang
SAIL_OUT = 0.70                    # the face stands this far in front of that line [lidar + photo]
SAIL_U1 = -5.70                    # campus end
SAIL_V0, SAIL_V1 = -6.55, 4.41
SAIL_PLANE = (0.0, 0.5007, 42.824)  # z = a u + b v + c

# Between the slabs [lidar]
ATRIUM_FLAT_U = 4.3                # flat main roof up to here
ATRIUM_SLOPE = (4.3, 32.16, 15.3, 25.93)   # sloped skylight: u0, z0, u1, z1
ATRIUM_MID = (15.3, 23.8, 23.7)    # flat skylight: u0, u1, z
ATRIUM_LOW = (23.8, 31.95, 19.2)   # lowest roof next to the bridge

# Rooftop: (u0, v0, u1, v1, top) [lidar]
PENTHOUSES = [(-25.9, 14.6, -10.6, 21.4, 41.77), (-25.9, -24.0, -12.5, -18.3, 41.77),
              (22.9, 13.5, 36.2, 18.4, 41.83), (7.0, -23.2, 23.0, -15.9, 41.72)]
LIFT_ROOMS = [(3.15, 9.9, 19.0, 15.70, 41.10), (24.5, -24.0, 33.0, -12.7, 41.10)]
# Thin walls on the roof: one plane over the back of the street recess, and the raised edges of the lift room in front of it
# u0, v0, u1, v1, foot, top
ROOF_WALLS = [(3.1, 15.70, 19.05, 16.00, ROOF, 42.68), (3.17, 9.92, 3.42, 15.70, 41.10, 41.57), (18.73, 9.92, 18.98, 15.70, 41.10, 41.57)]
SCREENS = [[(-29.0, 18.0), (-26.3, 21.7), (-7.3, 21.7), (-3.0, 17.0)],
           [(19.0, 16.6), (22.0, 18.6), (41.0, 18.6), (42.5, 13.2)],
           [(-31.0, -16.0), (-26.5, -24.4), (-9.0, -24.4), (-6.3, -19.0)],
           [(3.3, -20.8), (5.5, -24.4), (35.0, -24.4), (37.5, -20.2), (40.0, -20.2)]]
SCREEN_TOP = 41.65

# ------------------------------------------------------------------------------------------------ WINDOWS
# Tall-slab window groups. s runs along the face from its first point.
#   groups: name -> (s0, s1, modules, pier or None, sunshade projection)
#   deep:   (floor, group) -> runs of modules (first, last+1) whose sill steps down
#   band:   s ranges with the metal band;  ribbon: floor-4 glass;  small: (s0, s1, "u" above / "l" below the band)
FACES = {
    # campus end of the San Fernando slab [photo 10e78a]
    "SE_N": dict(p0=N0, p1=N1, floors=(2, 3, 5, 6, 7, 8),
                 groups={"a": (1.65, 21.25, 16, (11.12, 11.95), 0.62)},
                 deep={(8, "a"): [(1, 3), (6, 7), (10, 11), (13, 14)], (7, "a"): [(2, 4), (6, 7)],
                       (6, "a"): [(1, 3), (5, 7), (13, 15)], (5, "a"): [(1, 3), (9, 10), (13, 14)],
                       (3, "a"): [(1, 3), (6, 7), (11, 12), (14, 15)], (2, "a"): []},
                 band=[(21.25, 23.22)], ribbon=[(3.96, 23.22)], bottom=4.53),
    # long north-east face [photo eb764c]
    "NE_E": dict(p0=N1, p1=R0, floors=(2, 3, 5, 6, 7, 8),
                 groups={"a": (1.30, 18.70, 14, (9.50, 10.25), 0.0)},
                 deep={(8, "a"): [(1, 2), (5, 7), (9, 10), (12, 13)], (7, "a"): [(1, 2), (4, 5), (6, 7), (9, 11)],
                       (6, "a"): [(2, 4), (6, 7), (10, 12)], (5, "a"): [(1, 3), (4, 5), (7, 9), (11, 12)],
                       (3, "a"): [(1, 3), (7, 8), (9, 11)], (2, "a"): [(3, 5), (7, 8), (10, 12)]},
                 band=[(0.0, 34.65)], ribbon=[(0.0, 17.80)], band4=[(18.70, 35.05)],
                 small=[(25.50, 26.72, "u"), (30.30, 30.95, "ul"), (31.80, 32.45, "ul")], bottom=4.70),
    # 4th Street slab, long face south of the bump [photo 53a08f]
    "SW_E": dict(p0=BS1, p1=S0, floors=(2, 3, 5, 6, 7, 8),
                 groups={"a": (1.10, 17.50, 13, (8.50, 9.25), 0.80), "b": (30.00, 41.90, 10, (38.10, 38.85), 0.80)},
                 deep={(8, "a"): [(2, 5), (10, 12)], (7, "a"): [(1, 3), (8, 11)], (6, "a"): [(2, 4), (7, 8), (10, 11)],
                       (5, "a"): [(3, 5), (9, 10)],                                    # [guess] behind the low block
                       (8, "b"): [(7, 9)], (7, "b"): [(3, 6)], (6, "b"): [(2, 4), (8, 9)],
                       (5, "b"): [(1, 2), (5, 7)], (3, "b"): [(4, 6)], (2, "b"): [(2, 3), (7, 8)]},   # [guess]
                 band=[(17.50, 30.00), (41.90, 43.93)], ribbon=[(31.00, 43.93)],
                 small=[(24.90, 25.55, "ul")], bottom=WALL_BOTTOM),
    # 4th Street slab, west of the bump [photo 53a08f]
    "SW_W": dict(p0=W0, p1=BS0, floors=(2, 3, 5, 6, 7, 8),
                 groups={"c": (1.33, 8.93, 6, None, 0.80), "d": (20.83, 28.20, 6, None, 0.80)},
                 deep={(8, "c"): [(2, 3)], (7, "c"): [(1, 2), (4, 5)], (6, "c"): [(3, 5)], (5, "c"): [(2, 3)],
                       (3, "c"): [(1, 2)], (2, "c"): [(3, 4)],
                       (8, "d"): [(1, 2), (4, 5)], (7, "d"): [(1, 2), (3, 4)], (6, "d"): [(1, 2), (4, 5)],
                       (5, "d"): [(1, 2), (3, 5)], (3, "d"): [(2, 3)], (2, "d"): [(3, 4)]},
                 band=[(0.0, 20.83)], ribbon=[(0.0, 8.93), (20.60, 27.80)], band4=[(9.30, 20.25)],
                 small=[(13.98, 14.55, "ul"), (15.33, 15.92, "ul")], bottom=WALL_BOTTOM),
    # city end of the 4th Street slab [photo b451d8]
    "NW_S": dict(p0=SW_NW_TOP, p1=W0, floors=(2, 3, 5, 6, 7, 8),
                 groups={"a": (1.93, 17.58, 13, (8.75, 9.58), 0.60)},
                 low_groups={"a": (6.63, 17.73, 9, (9.22, 9.81), 0.0)},     # floors 2 and 3 are shorter here
                 deep={(8, "a"): [(1, 3), (8, 9), (10, 12)], (7, "a"): [(1, 2), (4, 5), (8, 10)],
                       (6, "a"): [(0, 1), (4, 6), (7, 8), (11, 12)], (5, "a"): [(5, 7), (8, 9), (11, 12)],
                       (3, "a"): [(3, 5), (7, 8)], (2, "a"): [(3, 5)]},
                 band=[(17.58, 19.68)], low_band=[(6.10, 19.68)], ribbon=[(9.00, 19.68)], bottom=WALL_BOTTOM),
    # campus end of the 4th Street slab [photo 10e78a, half hidden by a tree: steps are a guess]
    "SE_S": dict(p0=S0, p1=S1, floors=(2, 3, 5, 6, 7, 8),
                 groups={"a": (1.95, 20.95, 16, (11.30, 12.10), 0.62)},
                 deep={(8, "a"): [(2, 3), (6, 8), (12, 13)], (7, "a"): [(1, 3), (9, 10), (13, 14)],
                       (6, "a"): [(4, 5), (8, 10), (13, 15)], (5, "a"): [(2, 4), (7, 8), (11, 12)],
                       (3, "a"): [(1, 2), (5, 7), (12, 13)], (2, "a"): []},
                 band=[(0.0, 1.95)], ribbon=[(0.0, 17.95)], bottom=WALL_BOTTOM),
    # San Fernando slab above the low block [guess: mirrored from SW_E; lidar shows flat bands and no sunshades]
    "NE_W": dict(p0=BN2, p1=(-43.84, 23.86), floors=(5, 6, 7, 8),
                 groups={"a": (1.10, 17.50, 13, (8.50, 9.25), 0.0), "b": (24.40, 34.10, 8, None, 0.0)},
                 deep={(8, "a"): [(1, 3), (8, 11)], (7, "a"): [(2, 5), (10, 12)], (6, "a"): [(4, 5), (9, 11)],
                       (5, "a"): [(2, 4), (7, 8)], (8, "b"): [(2, 4)], (7, "b"): [(5, 6)], (6, "b"): [(1, 3)],
                       (5, "b"): [(4, 6)]},
                 band=[(0.0, 36.0)], ribbon=[], small=[(20.60, 21.25, "ul")], bottom=LOW_ROOF),
}
BLANK_STRIP = 4.79                 # glass corner strip on the blank north-west wall, floors 5 to 8 [photo + ring]
BUMP_STRIP = 3.10                  # glass strip at the tip of each bump [photo]
BUMP_GLASS_TOP = 18.15             # floors 1 to 4 of the 4th Street bump are all glass [photo]

# Low-block punched windows, above the floor [photo b451d8]
PUNCH_SILL, PUNCH_BAR0, PUNCH_BAR1, PUNCH_HEAD = 1.40, 2.32, 2.60, 3.50
NARROW, WIDE, WIDE_PIER = 0.90, 2.02, 0.28
# start of each window along the face, floors using it
LOW_WINDOWS = {
    "CB_4": dict(p0=K, p1=E2, narrow=[2.96, 7.93, 12.75, 17.52], wide=[4.88, 9.78, 14.62, 19.40], floors=(3, 4)),
    "CB_SF": dict(p0=E1, p1=K, narrow=[0.12, 5.35, 10.52, 15.70, 21.00], wide=[2.42, 7.68, 12.95, 18.15], floors=(3, 4)),
    "NB_SF": dict(p0=NB1, p1=NB2, narrow=[4.75, 10.10, 15.40], wide=[1.65, 6.95, 12.35], floors=(3, 4)),
    "NB_NE": dict(p0=NB0, p1=NB1, narrow=[2.6, 8.0, 13.4, 18.8, 24.2], wide=[4.7, 10.1, 15.5, 20.9, 26.3],
                  floors=(2, 3, 4), tall=True),                                        # [guess]
    "SB_4": dict(p0=BST, p1=LB, narrow=[5.10, 10.65, 16.20], wide=[1.90, 7.45, 13.00], floors=(2, 3, 4), tall=True),
    "SB_E": dict(p0=LB, p1=LB2, narrow=[1.64, 7.20], wide=[4.17, 9.75], floors=(2, 3, 4), tall=True),
}
TALL_SILL, TALL_HEAD = 0.55, 4.05   # slender ground-floor windows, local Y [photo]

# ------------------------------------------------------------------------------------------------ CITY ENTRANCE
# (a, b) frame of the street corner: a along the 4th Street face from K, b along the San Fernando face from K.
OPEN_TOP = 9.10                    # outer lintel of the two-storey openings [photo]
SOFFIT = 8.65                      # soffit behind the stepped lintel [photo]
OPEN_4 = (2.40, 19.80)             # opening in the 4th Street face, along a
OPEN_SF = (2.45, 24.05)            # opening in the San Fernando face, along b
ARCADE = 3.50                      # glass line behind the faces [lidar: ground returns stop here; photo agrees]
NOTCH = 6.60                       # the glass steps back to (NOTCH, NOTCH) behind the corner pier [photo]
OPEN_NB = (0.30, 17.75)            # San Fernando block opening, distance from NB2
CITY_BAYS_SF, CITY_BAYS_4 = 9, 7   # glass bays between the notch and the far end of each side, 1.94 and 1.89 m wide [photo]
CITY_JOINTS = tuple(round(3.02 + 0.94 * k, 2) for k in range(1, 6))    # horizontal glass joints above the ledge [photo]
CITY_DOOR_BAYS = (1, 2)            # bays with a pair of glass doors each, counted from the corner: San Fernando side [photo],
                                   # mirrored on 4th Street [guess; the OSM door node there is 0.3 m from the first pair]
LEDGE_OUT = 0.95                   # the ledge with the name: flat underside, bright nose, dark top sloping back up to the glass [photo]
LEDGE_Z0, LEDGE_NOSE, LEDGE_Z1 = 2.62, 2.73, 3.02
LEDGE_SIGN = (0.32, 9.8, 1.0)      # letter height, length of the name, gap to the corner end [photo]
DOOR_H = 2.25                      # city and cafe door leaves

# Podium, steps and ramps [lidar]. The game's own ground is blurred and thinned, so at the steps it lies up to 0.25 m off the
# real one: the podium is modelled, and outdoor_floors() below hands the same planes to whoever has to walk on it.
STEP_OUT = [(-47.55, 37.45), (-51.10, 29.80), (-55.60, 19.80), (-60.25, 9.80), (-64.30, 0.80), (-65.50, -2.45),
            (-64.05, -8.15), (-61.35, -14.60), (-56.45, -17.05)]
STEP_IN = [(-46.10, 36.75), (-49.65, 29.15), (-54.15, 19.15), (-58.80, 9.15), (-62.85, 0.25), (-63.85, -2.45),
           (-62.60, -7.60), (-60.35, -13.45), (-56.75, -15.45)]
STEP_BOTTOM_Z, STEP_TOP_Z, STEP_RISERS = -1.10, -0.67, 4   # lidar: -1.28 to -0.67; the ground the game draws is higher at the foot
PODIUM_FACE_Z, PODIUM_GLASS_Z = -0.60, -0.46               # at the outer wall line, at the glass line behind the piers
CHEEKS = [(-46.40, 36.50), (-49.75, 29.60), (-54.05, 20.05), (-58.65, 10.25), (-62.90, 0.45), (-62.45, -8.40),
          (-56.05, -15.95)]
CHEEK_PROFILE = [(-0.75, -1.35), (0.95, -1.35), (0.95, -0.60), (-0.35, 0.15), (-0.75, 0.15)]   # step walls: (outward, height) [lidar]
CHEEK_W = 1.75                     # they are thick [lidar]
CUBE = (1.55, 0.60, 0.70, -0.50)   # plain stone block at the foot of a step wall: out, across, size, top [lidar + photo]
CUBES = (1, 3)                     # at these step walls [photo]
RAMP_S = [(-52.60, -8.30), (-46.40, -9.60), (-44.60, -22.60), (-55.60, -16.70)]    # top edge, then bottom edge
RAMP_N = [(-43.60, 27.40), (-41.60, 28.60), (-37.40, 38.00), (-46.00, 36.60)]
RAMP_S_FOOT, RAMP_N_FOOT = (-1.05, -1.00), (-1.03, -1.07)  # heights of the last two corners: a finger above the drawn ground
PATIO = [(-46.30, -9.55), (-44.25, -23.55), (-36.33, -26.17), (-36.33, -11.92)]
PATIO_Z = -0.60
CAFE_CANOPY_Z = 2.75               # brown canopy over the cafe front, wraps the corner [lidar]
CAFE_CANOPY = [(-36.33, -11.95), (-38.05, -11.95), (-38.05, -28.0), (-25.0, -28.0), (-25.0, -26.17), (-36.33, -26.17)]

# ------------------------------------------------------------------------------------------------ CAMPUS ENTRANCE
CANOPY = [(48.98, 15.66), (54.85, -1.50), (60.40, -4.00), (49.35, -28.30), (27.30, -28.25), (27.55, -26.20)]   # outer edge [lidar]
CANOPY_END = (46.18, 23.83)                  # its front runs on in a straight line under the slab to the north-east face [photo]
CANOPY_TOP, CANOPY_LIP = 4.45, 4.60          # roof of the canopy, top of its fascia [lidar: highest right at the edge]
CANOPY_NOSE, CANOPY_LOW, CANOPY_SOFFIT = 3.73, 3.07, 3.22   # upright band down to the nose; a second one hangs behind it [photo]
CANOPY_IN2 = 0.72                            # how far back the lower band stands [photo]
CANOPY_CURB = [(47.55, 12.40), (54.05, -5.42)]     # raised curb on the canopy roof, 0.9 m wide [lidar]
CANOPY_CURB_Z = 4.73
CANOPY_N = [(17.70, 24.95), (34.50, 25.50), (43.80, 28.40), (45.55, 23.85)]     # north-east canopy, outer edge [lidar]
SIGN_TEXT = "DR. MARTIN LUTHER KING, JR. LIBRARY"
SIGN_H, SIGN_Z, SIGN_S = 0.395, 3.345, 8.75     # letters: height, foot, middle along the front from CANOPY[1] [photo]
PYRAMID_PLANE = (-0.570, -0.562, 31.37)      # the sloped glass in the notch, z = a u + b v + c [lidar, rms < 0.06 m]
PYRAMID_BASE = 4.50
PYRAMID_RIBS = (-2, -1, 0, 1)                # glazing bars down the fall line, 2.5 m apart, counted from the one at the apex [photo]
PYRAMID_RIB_STEP = 2.50
PYRAMID_HIP_U = 48.63                        # one bar runs straight down at this u [photo]
CAMPUS_FLOOR = -0.24                         # threshold of all campus doors; the ground there falls from -0.23 to -0.33
CAMPUS_CORNER = (49.35, -5.42)               # the entrance glass starts here on the notch wall [photo, +-0.5 m]
CAMPUS_DOORS = ((47.91, -2.36), (42.17, 3.38))   # door wall under the pyramid, turned 45 degrees [two photos, +-0.15 m]
CAMPUS_POSTS = (0.0, 1.12, 2.97, 4.08, 5.15, 6.98, 8.12)   # its uprights: fixed panel, sliding pair, fixed panel, twice [photo]
CAMPUS_HEAD = (2.00, 2.36)                   # header beam over the leaves [photo]
CAMPUS_TRANSOM = 2.07                        # horizontal bar of the glass beside the doors [photo]
SKYLIGHT = ((49.35, -5.42, 2.38), (53.55, -5.42), (48.05, -2.52))    # small skylight in that corner: top, foot on the wall, foot at the doors [photo]
SKYLIGHT_CURB = 0.02                         # top of its curb
STORE_GLASS = [(42.17, 3.38), (42.95, 10.0), (40.20, 16.2), (39.15, 21.2), (38.80, 23.60)]   # storefront under the slab [photo, +-1.5 m]
STORE_LINES = (0.73, 1.97, 3.22)             # its horizontal mullions [photo]
PIER_SE, PIER_NE = 19.25, 3.00               # corner pier: from this s on SE_N, and this far along NE_E [photo]
NE_GLASS_END = 14.10                         # along NE_E: glass until here, block wall after [photo]
PORTICO_SOFFIT = 4.53
BLOCK = dict(s=(3.0, 22.85), out=1.90, batter=0.12, tops=((3.0, 2.30), (9.5, 2.50)), z0=-0.60)   # red-brown split-face wall
                                             # standing under the canopy in front of the 4th Street slab, stepped top [photo + lidar]
BLOCK_SW = 2.40                              # the same stone along the foot of the slab's 4th Street side [guess]
CURTAIN_BOTTOM = 10.20                       # notch curtain wall starts here [photo + lidar]
CURTAIN_MARGIN = 1.90                        # precast margin at the outer corner [photo]

# Shifts of whole faces away from the ring (outward, meters). Zero on purpose: the ring rules the outline and
# check.py reports where the lidar walls really are.
FACE_OUTSET = {}


# ------------------------------------------------------------------------------------------------ small helpers
def unit(a, b):
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


D4 = unit(K, E2)                             # along the 4th Street face, away from the corner
DS = unit(K, E1)                             # along the San Fernando face, away from the corner


def ab(a, b):
    """Street-corner frame -> (u, v). a along 4th Street, b along San Fernando, both from the corner K."""
    return (K[0] + D4[0] * a + DS[0] * b, K[1] + D4[1] * a + DS[1] * b)


def along(p, q, s, inward=0.0):
    """Point s meters from p toward q, `inward` meters to the left (inside of a counter-clockwise outline)."""
    d = unit(p, q)
    return (p[0] + d[0] * s - d[1] * inward, p[1] + d[1] * s + d[0] * inward)


def storey(z):
    """Continuous storey coordinate: 5.0 at floor 5, 5.5 half way up to floor 6. Drives the panel texture."""
    f = [FLOOR[k] for k in range(2, 9)]
    if z <= f[0]:
        return 2.0 + (z - f[0]) / 4.40
    for i in range(6):
        if z <= f[i + 1]:
            return 2.0 + i + (z - f[i]) / (f[i + 1] - f[i])
    return 8.0 + (z - f[6]) / 4.40


# Plain outline of everything solid at roof level, used for roofs, LOD1 and checks
TALL_SW = [W0, BS0, BST, BS1, S0, S1, (BRIDGE_U1, INNER_S), (BRIDGE_U0, INNER_S), (SAIL_U1, INNER_S), SW_NW_TOP]
TALL_NE = [(SAIL_U1, INNER_N), (BRIDGE_U0, INNER_N), (BRIDGE_U1, INNER_N), N0, N1, R0, R1, R2, R3, BN1, BN2, NW1, NW0]
CORNER_BLOCK = [K, E2, SW_NW_TOP, NW0, E1]
SF_BLOCK = [NB2, BN2, NB0, NB1]
SOUTH_BLOCK = [BST, LB, LB2, BS1]


# ------------------------------------------------------------------------------------------------ outdoor floors
def to_ab(u, v):
    """(u, v) -> street-corner frame. a < 0 is outside the San Fernando face, b < 0 outside the 4th Street face."""
    x, y = u - K[0], v - K[1]
    return x * D4[0] + y * D4[1], x * DS[0] + y * DS[1]


def podium_z(u, v):
    """Height of the city podium: a little higher at the walls than at the top of the steps, rising again behind the piers."""
    a, b = to_ab(u, v)
    F, T, G = PODIUM_FACE_Z, STEP_TOP_Z, PODIUM_GLASS_Z
    if a >= 0 and b >= 0:
        return F + (G - F) * min(1.0, min(a, b) / ARCADE)
    return min(F, F + (T - F) * min(1.0, -a / 7.4), F + (T - F) * min(1.0, -b / 11.9))


def outdoor_floors():
    """Raised ground outside the walls that the game's terrain does not carry, as planes: [(id, [(u, v, z), ...], riser)].
    exterior.podium() draws them, dims.py writes them as SurfaceData (src/interiors/types.ts)."""
    F, T, G, d, n = PODIUM_FACE_Z, STEP_TOP_Z, PODIUM_GLASS_Z, ARCADE, NOTCH
    A, B, S, N = STEP_OUT, STEP_IN, RAMP_S, RAMP_N
    X = lambda i: ab(0.0, to_ab(*B[i])[1])          # step edge point B[i] moved onto the San Fernando wall line
    Y = lambda i: ab(to_ab(*B[i])[0], 0.0)          # ... onto the 4th Street wall line
    pt = lambda p, z: (p[0], p[1], z)
    on = lambda p: (p[0], p[1], podium_z(*p))
    out = [("podium 1", [pt(K, F), pt(X(3), F), pt(B[3], T), pt(B[4], T)], 0),
           ("podium 2", [pt(X(3), F), pt(X(2), F), pt(B[2], T), pt(B[3], T)], 0),
           ("podium 3", [pt(X(2), F), pt(X(1), F), pt(B[1], T), pt(B[2], T)], 0),
           ("podium 4", [pt(X(1), F), pt(N[1], F), on(N[0]), pt(N[3], T), pt(B[0], T), pt(B[1], T)], 0),
           ("podium 5", [pt(K, F), pt(B[4], T), pt(B[5], T)], 0), ("podium 6", [pt(K, F), pt(B[5], T), pt(B[6], T)], 0),
           ("podium 7", [pt(K, F), pt(B[6], T), pt(B[7], T), pt(Y(7), F)], 0),
           ("podium 8", [pt(Y(7), F), pt(B[7], T), pt(B[8], T), pt(Y(8), F)], 0),
           ("podium 9", [pt(Y(8), F), pt(B[8], T), pt(S[3], T), on(S[0])], 0),
           ("podium 10", [pt(Y(8), F), on(S[0]), on(S[1])], 0), ("podium 11", [pt(Y(8), F), on(S[1]), pt(PATIO[3], F)], 0),
           ("arcade, 4th Street", [pt(K, F), pt(ab(OPEN_4[1], 0), F), pt(ab(OPEN_4[1], d), G), pt(ab(d, d), G)], 0),
           ("arcade, San Fernando Street", [pt(K, F), pt(ab(d, d), G), pt(ab(d, OPEN_SF[1]), G), pt(ab(0, OPEN_SF[1]), F)], 0),
           ("arcade, corner", [pt(ab(d, d), G), pt(ab(n, d), G), pt(ab(n, n), G), pt(ab(d, n), G)], 0),
           ("arcade, San Fernando block", [pt(along(NB2, NB1, s, -q), F) for s, q in ((OPEN_NB[0], 0), (OPEN_NB[0], d), (OPEN_NB[1], d), (OPEN_NB[1], 0))], 0),
           ("ramp, 4th Street", [on(S[0]), pt(S[3], RAMP_S_FOOT[1]), pt(S[2], RAMP_S_FOOT[0]), on(S[1])], 0),
           ("ramp, San Fernando Street", [on(N[0]), pt(N[1], F), pt(N[2], RAMP_N_FOOT[0]), pt(N[3], RAMP_N_FOOT[1])], 0),
           ("cafe terrace", [pt(q, PATIO_Z) for q in PATIO], 0)]
    rise = (STEP_TOP_Z - STEP_BOTTOM_Z) / STEP_RISERS
    for i in range(len(A) - 1):
        out.append(("steps %d" % (i + 1), [pt(A[i], STEP_BOTTOM_Z), pt(A[i + 1], STEP_BOTTOM_Z), pt(B[i + 1], T), pt(B[i], T)], round(rise, 4)))
    return out


def retaining():
    """Upright faces where two of those levels meet: [(p, q, bottom at p and q, top at p and q)], seen from the right of p -> q."""
    F, T, S, N, B = PODIUM_FACE_Z, STEP_TOP_Z, RAMP_S, RAMP_N, STEP_IN
    s0, n0, lo = podium_z(*S[0]), podium_z(*N[0]), STEP_BOTTOM_Z - 0.35
    a, b = along(NB2, NB1, OPEN_NB[1]), along(NB2, NB1, OPEN_NB[0])
    return [(S[3], S[0], RAMP_S_FOOT[1] - 0.05, s0, T, s0), (B[8], S[3], lo, lo, T, T), (S[3], S[2], lo, lo, RAMP_S_FOOT[1], RAMP_S_FOOT[0]),
            (N[0], N[3], n0, RAMP_N_FOOT[1] - 0.05, n0, T), (N[3], B[0], lo, lo, T, T), (N[2], N[3], lo, lo, RAMP_N_FOOT[0], RAMP_N_FOOT[1]),
            (a, b, lo, lo, F, F)]
