"""Measured positions and sizes of the campus props. Everything in meters.

World frame of these numbers: (east, north) = (x, -z) of the game. The campus grid is turned: u points to "campus
east" (compass 59 degrees), v to "campus north" (329 degrees), so THETA = 31 degrees counter-clockwise from +X.

Where the numbers come from:
  [L] raw USGS 3DEP lidar points (data/cache/lidar, shifted to the map like data/derived/dsm_height.npy)
  [O] OpenStreetMap nodes and ways
  [N] USDA NAIP ortho photo (data/raw/nav_ortho.jpg)
  [P] proportions read off reference photos (looked at only), scaled with a lidar dimension
  [E] estimate
"""
import math

THETA = math.radians(31.0)

# ---- Arch of Dignity, Equality and Justice ----------------------------------------------------------------------
ARCH_POS = (172.49, 65.43)             # [L] middle of the arch
ARCH = dict(
    height=6.75,                       # [L] 6.55 to 6.9 over the flat top
    shaft_half_w=3.63, shaft_half_t=1.075,     # [L] 7.25 x 2.15 below z 3.5
    top_half_w=4.38, top_half_t=1.50,          # [L] 8.75 x 3.0 at the top
    flare_from=3.5,                    # [L] width and depth both start to widen here
    foot_half_w=3.76, foot_out=0.13, foot_z=0.28,          # [P]
    jamb_l=-1.49, jamb_r=1.52, spring=3.05,                # [P] opening
    head_l=-0.33, head_r=0.29, head_z=4.55,                # [P] slanted sides, small flat top
    niche_l=(-3.17, -1.94), niche_r=(1.97, 3.19), niche_z=(0.68, 3.38), niche_depth=0.12,   # [P]
)
# Stepped recess with the green tile. "full" = as built, "steps" = the steps without the head and beak, "plain" = none.
ARCH_RECESS = "full"

# ---- paving round the arch --------------------------------------------------------------------------------------
PLAZA_R = 6.3                          # [N] ochre circle round the arch, without its 0.34 m red and blue rim
PANEL_C = (-9.2, -0.12)                # [N] middle of the turquoise panel from the arch middle, (u, v): on the fountain
PANEL = (5.2, 6.3)                     # [N] u by v
COURT = (-18.0, -4.0, -8.4, 8.2)       # [N] cream court toward the paseo from the arch middle: u0, u1, v0, v1

# ---- Silva Family Fountain ---------------------------------------------------------------------------------------
SILVA_POS = (164.70, 60.61)            # [L]
SILVA = dict(bowl_r=0.875, rim_z=1.08, water_z=0.90)       # [L] radius and rim, [P] the rest is in silva.py

# ---- fountain where the two paseos meet ----------------------------------------------------------------------------
PASEO_POS = (220.44, -73.47)           # [L]
PASEO = dict(bowl_r=1.25, rim_z=2.30, ball_r=0.325, ball_top=2.80,      # [L]
             cubes=12, cube_r=3.0, cube_w=0.44, cube_h=0.40)             # [L] ring and height, [P] width
PASEO_PAD_R = 4.6                      # [E] flagstones; must pass the pool the ground track draws here (3.45 + 0.45 m, OSM way 1203991013)

# ---- Tower Lawn fountain -------------------------------------------------------------------------------------------
LAWN_POS = (-13.4, -59.4)              # [O] way 1203334339
LAWN_R = 7.0                           # [N] paved circle (OSM draws 5.5; the ortho photo shows 14 to 14.5 m across)
LAWN_JET_R = 0.75                      # [P]

# ---- gates ------------------------------------------------------------------------------------------------------------
# w: shaft, base: brick base, eave: edge of the roof; heights above the ground
TALL = dict(w=2.17, base=2.45, eave=2.58, brick_z=2.0, eave_z=9.42, apex=10.25, slots=2)
SMALL = dict(w=1.20, base=1.42, eave=1.65, brick_z=1.35, eave_z=6.30, apex=6.85, slots=1)
SHORT = dict(SMALL, eave_z=5.73, apex=6.28)            # [L] the Swenson and Ridder towers are 0.55 m lower than the Boyce ones

BOCCARDO_POS = (-39.82, -237.15)       # [L] midpoint of the two towers
BOCCARDO_HALF = 3.535                  # [L] towers stand at v = +-3.535
BOCCARDO_PIER_OUT = 8.70               # [L] outer end of the piers
LUCAS_TOWERS = ((485.00, 78.25), (490.45, 69.19))                  # [L]
BOYCE_TOWERS = ((231.68, 320.99), (240.30, 326.18))                # [L]
BOYCE_PIER_OUT = 8.95                  # [L] from the midpoint
NBG_TOWER = (331.39, -217.27)          # [L] National Bank gate
NBG_LINKED_POSTS = ((328.39, -213.63), (335.73, -215.46))          # [L]
NBG_FREE_POSTS = ((324.72, -215.78), (320.16, -208.19), (315.1, -200.4), (311.4, -194.7), (304.3, -181.9))   # [L] first two, [O] rest
SWENSON_TOWERS = ((-100.50, -147.87), (-97.21, -153.34))           # [L]
RIDDER_TOWER = (-101.31, 132.35)       # [L]
ROTARY_POST = (-28.02, 172.18)         # [L]
