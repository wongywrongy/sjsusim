"""Measured numbers for the statue. Nothing here is read from a photo at build time; these are the results.

Frame: meters, +X east, +Y north, +Z up, both men facing north, origin at the middle of the podium on the ground.
(The real podium is turned 13.2 degrees clockwise from north; props.json does that turn.)

How: eleven photographs from different sides were calibrated against the podium, then solved together with the raw USGS lidar
returns, which alone set scale, position and bearing (median lidar residual 1.5 cm). Points on the figures were then
intersected from 2 to 11 photos each. Independent check: the head tops come out at 5.11 m (Smith) and 4.53 m (Carlos)
above ground; the highest lidar returns there are 5.13 m and 4.43 m."""

# --- place in the world (game frame: x east, z = -north)
PLACE = dict(x=61.80, z=-28.20, bearing_deg=13.21, ground_navd88=25.807, slab_top_navd88=25.878)
SLAB_TOP = 0.072  # above the ground at the centre; every z below is above ground

# --- podium, half sizes and heights (heights above the slab top)
PODIUM = dict(
    c1T=1.199,  # centre block, half length at the top
    c1B=1.045,  # ... at the bottom: the ends lean outward
    w1T=0.685,  # centre block, half width at the top
    w1B=0.704,  # ... at the bottom
    z1b=0.119,  # bottom edge of the centre block, it hangs over a dark gap
    h1=1.112,  # top of step 1
    e2T=2.866,  # north end of step 2 at the top
    e2B=2.780,  # ... at the bottom
    e3T=2.885,  # south end of step 3 at the top
    e3B=2.792,  # ... at the bottom
    wsT=0.603,  # side blocks, half width at the top
    wsB=0.595,  # ... at the bottom
    hs=0.498,  # top of steps 2 and 3
    a2=3.019,  # slab, north end
    a3=3.054,  # slab, south end
    wS=0.846,  # slab, half width
    rz=0.517,  # rings, centre height of the upper row
    rsp=0.302,  # rings, spacing
    rdz=0.140,  # rings, drop of the lower row
    rf=-0.005,  # rings and numeral 1, offset along the podium
    n1t=1.042,  # numeral 1, top
    n1b=0.743,  # numeral 1, bottom
)

# --- points on Tommie Smith (step 1)
SMITH = dict(
    fistTop=(0.484, 1.256, 6.001),
    fistC=(0.513, 1.242, 5.877),
    wristR=(0.539, 1.178, 5.758),
    cuffR=(0.503, 0.842, 5.152),
    bandR=(0.473, 0.775, 5.040),
    headTop=(-0.031, 0.666, 5.114),
    nose=(-0.035, 0.836, 4.644),
    chin=(-0.027, 0.676, 4.555),
    earL=(-0.200, 0.604, 4.810),
    cuffL=(-0.520, 0.329, 3.874),
    handLbot=(-0.474, 0.436, 3.023),
    medal=(-0.008, 0.817, 4.064),
    badge=(-0.206, 0.684, 4.385),
    bibTR=(0.354, 0.690, 4.106),
    bibBR=(0.366, 0.675, 3.740),
    bibTL=(-0.207, 0.765, 4.054),
    bibBL=(-0.181, 0.748, 3.698),
    bbTL=(-0.225, 0.194, 4.334),
    bbTR=(0.303, 0.265, 4.359),
    bbBR=(0.300, 0.319, 4.020),
    bbBL=(-0.250, 0.230, 3.989),
    boxFIT=(-0.340, 0.697, 3.382),
    boxFOT=(-0.448, 0.715, 3.368),
    boxFOB=(-0.414, 0.701, 3.071),
    boxFIB=(-0.310, 0.681, 3.093),
    boxROT=(-0.622, 0.092, 3.369),
    boxROB=(-0.597, 0.094, 3.074),
    boxRIT=(-0.593, 0.083, 3.365),
    boxRIB=(-0.603, 0.089, 3.067),
    hemR=(0.219, 0.362, 1.744),
    hemL=(-0.149, 0.370, 1.757),
    toeR=(0.339, 0.731, 1.215),
    toeL=(-0.241, 0.832, 1.208),
    heelL=(-0.098, 0.244, 1.204),
    heelR=(0.142, 0.205, 1.233),
)

# --- points on John Carlos (step 3)
CARLOS = dict(
    fistTop=(-0.691, -1.057, 5.033),
    fistC=(-0.697, -1.046, 4.901),
    wristL=(-0.721, -1.159, 4.741),
    cuffL=(-0.715, -1.460, 4.326),
    bandL=(-0.654, -1.518, 4.250),
    headTop=(0.092, -1.537, 4.525),
    nose=(0.145, -1.368, 4.125),
    chin=(0.085, -1.503, 3.965),
    earR=(0.168, -1.597, 4.257),
    medal=(-0.009, -1.413, 3.415),
    badge=(-0.329, -1.531, 3.698),
    b9TL=(-0.242, -1.450, 3.321),
    b9TR=(-0.383, -1.558, 3.380),
    b9BR=(-0.489, -1.599, 3.048),
    b9BL=(-0.347, -1.503, 2.984),
    b5TR=(0.174, -1.441, 3.131),
    b5BR=(0.230, -1.500, 2.776),
    b25TL=(0.393, -1.629, 3.186),
    b25BL=(0.456, -1.685, 2.848),
    beads=(-0.035, -1.445, 2.866),
    bbTL=(-0.203, -2.077, 3.809),
    bbTR=(0.330, -2.028, 3.733),
    bbBR=(0.294, -2.023, 3.408),
    bbBL=(-0.232, -2.040, 3.458),
    elbowR=(0.824, -1.973, 3.118),
    handR=(0.011, -2.082, 3.102),
    thumbR=(-0.020, -2.153, 3.283),
    hemL=(-0.413, -1.836, 1.090),
    toeR=(0.246, -1.454, 0.589),
)
