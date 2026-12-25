"""Tommie Smith, on step 1: right arm raised, head bowed, the olive-branch box held at his left thigh.

Every function returns a signed distance field in the statue frame (meters, +X east = his right, +Y north = ahead, +Z up,
0 = ground). Heights and widths were read from calibrated photographs; see measure.py.
"""
import numpy as np

import head as hd
import limbs as lb
import measure as M
import sdf as S
from sdf import vloft, Loft, smin, smax, union, capsule, ellipsoid, plane

STEP = M.SLAB_TOP + M.PODIUM["h1"]
P = M.SMITH
SCALE = 2.1  # the figures are a little over twice life size

# ---------------------------------------------------------------------------------------------- joints
SHOULDER_R = (0.375, 0.440, 4.640)
ELBOW_R = (0.518, 0.855, 5.170)
WRIST_R = (0.541, 1.168, 5.750)
SHOULDER_L = (-0.386, 0.402, 4.478)
ELBOW_L = (-0.525, 0.345, 3.780)
WRIST_L = (-0.567, 0.424, 3.320)
CUFF_R = P["cuffR"]
CUFF_L = P["cuffL"]


# ---------------------------------------------------------------------------------------------- trousers
_pelvis = vloft([
    (2.80, -0.270, 0.385, 0.270, 0.640, 2.4),
    (2.90, -0.318, 0.432, 0.234, 0.686, 2.4),
    (3.00, -0.338, 0.448, 0.221, 0.711, 2.5),
    (3.15, -0.346, 0.448, 0.202, 0.728, 2.4),
    (3.30, -0.346, 0.438, 0.196, 0.740, 2.4),
    (3.45, -0.336, 0.420, 0.214, 0.742, 2.4),
    (3.60, -0.325, 0.405, 0.240, 0.740, 2.4),
], cap=0.05, folds=[
    (((20, 3.26), (34, 3.12), (58, 3.00)), 0.032, 0.009), (((40, 3.24), (54, 3.12), (72, 3.03)), 0.030, -0.008),
    (((-14, 3.20), (-34, 3.06), (-58, 2.98)), 0.032, 0.008), (((168, 3.34), (150, 3.16), (150, 2.98)), 0.040, 0.008),
])

_legR = vloft([
    (1.745, 0.098, 0.350, 0.236, 0.470, 2.2),
    (1.90, 0.092, 0.358, 0.216, 0.520, 2.2),
    (2.10, 0.088, 0.380, 0.208, 0.548, 2.2),
    (2.28, 0.080, 0.394, 0.216, 0.578, 2.2),
    (2.46, 0.068, 0.402, 0.234, 0.618, 2.2),
    (2.60, 0.058, 0.412, 0.226, 0.646, 2.3),
    (2.75, 0.048, 0.428, 0.222, 0.674, 2.3),
    (2.90, 0.038, 0.442, 0.224, 0.694, 2.4),
    (3.05, 0.040, 0.432, 0.236, 0.700, 2.4),
    (3.22, 0.070, 0.385, 0.280, 0.660, 2.3),
], cap=0.012, folds=[
    # cloth pulled from the crotch across the thigh to the outside of the knee
    (((66, 2.80), (38, 2.69), (4, 2.59), (-30, 2.53)), 0.036, 0.015),
    (((60, 2.71), (32, 2.60), (2, 2.51), (-24, 2.46)), 0.030, -0.011),
    (((150, 2.58), (180, 2.47), (215, 2.44)), 0.032, -0.012),
    (((-120, 2.95), (-128, 2.75), (-140, 2.55)), 0.036, 0.008),
    (((-20, 2.32), (-12, 2.12), (-14, 1.93)), 0.032, 0.007),
])

_legL = vloft([
    (1.752, -0.282, -0.022, 0.236, 0.488, 2.2),
    (1.90, -0.292, -0.014, 0.228, 0.516, 2.2),
    (2.10, -0.306, -0.006, 0.226, 0.536, 2.2),
    (2.30, -0.312, 0.000, 0.238, 0.572, 2.2),
    (2.48, -0.318, 0.012, 0.258, 0.612, 2.2),
    (2.62, -0.324, 0.024, 0.258, 0.632, 2.3),
    (2.78, -0.332, 0.038, 0.252, 0.650, 2.3),
    (2.92, -0.336, 0.048, 0.248, 0.672, 2.4),
    (3.05, -0.328, 0.046, 0.254, 0.684, 2.4),
    (3.22, -0.285, 0.020, 0.290, 0.650, 2.3),
], cap=0.012, folds=[
    (((-50, 2.66), (-14, 2.58), (24, 2.55)), 0.036, 0.009), (((-46, 2.56), (-12, 2.48), (22, 2.45)), 0.030, -0.008),
    (((26, 2.46), (34, 2.24), (30, 1.96)), 0.028, 0.009),
    (((150, 2.60), (185, 2.49), (216, 2.52)), 0.032, -0.011),
    (((118, 2.92), (126, 2.74), (138, 2.58)), 0.036, 0.008),
])
HEM_R, CUFF_TOP_R = 1.745, 1.897
HEM_L, CUFF_TOP_L = 1.752, 1.900


def turn_up(p, leg, hem, top, wall=0.024):
    """Trouser leg with its turned-up cuff, open at the bottom."""
    q = leg(p)
    z = p[:, 2]
    cuff = smax(q - np.float32(0.013), z - np.float32(top), 0.010)
    d = np.minimum(q, cuff)
    d = smax(d, np.float32(hem) - z, 0.008)
    return smax(d, -np.maximum(q + np.float32(wall), z - np.float32(hem + 0.075)), 0.006)


def tube(p, loft):
    """A loft that runs on past its open end."""
    return np.maximum(loft(p, caps=False), np.float32(loft.s0) - S.local(p, loft.o, loft.B)[:, 2])


def below(p, loft):
    return np.maximum(loft(p, caps=False), p[:, 2] - np.float32(loft.s1))


def trousers_solid(p):
    return np.minimum(np.minimum(below(p, _legR), below(p, _legL)), _pelvis(p))


def trousers(p):
    a = turn_up(p, _legR, HEM_R, CUFF_TOP_R)
    b = turn_up(p, _legL, HEM_L, CUFF_TOP_L)
    return smin(smin(a, b, 0.035), _pelvis(p), 0.09)


# ---------------------------------------------------------------------------------------------- jacket
BAND = (3.448, 3.665)  # knitted waistband
_torso = vloft([
    (3.448, -0.346, 0.426, 0.222, 0.752, 2.5),
    (3.55, -0.352, 0.426, 0.235, 0.764, 2.5),
    (3.65, -0.350, 0.416, 0.254, 0.770, 2.5),
    (3.72, -0.354, 0.414, 0.268, 0.780, 2.4),
    (3.82, -0.366, 0.416, 0.258, 0.790, 2.4),
    (3.95, -0.380, 0.422, 0.222, 0.800, 2.4),
    (4.10, -0.392, 0.432, 0.190, 0.798, 2.4),
    (4.25, -0.396, 0.440, 0.172, 0.778, 2.4),
    (4.40, -0.380, 0.440, 0.170, 0.742, 2.3),
    (4.52, -0.330, 0.410, 0.200, 0.700, 2.2),
    (4.64, -0.240, 0.320, 0.276, 0.650, 2.1),
    (4.74, -0.150, 0.180, 0.378, 0.615, 2.0),
], cap=0.06, bumps=[
    (-148, 4.22, 0.16, 0.26, -0.050),   # his right shoulder blade is drawn forward by the raised arm
    (152, 4.28, 0.13, 0.20, 0.012),     # left shoulder blade
    (180, 4.05, 0.05, 0.30, -0.012),    # hollow of the spine
    (0, 4.06, 0.05, 0.30, -0.008),      # between the chest muscles
    (28, 4.20, 0.11, 0.13, 0.010), (-28, 4.20, 0.11, 0.13, 0.010),
], folds=[
    # under the raised arm: the front panel is pulled up into a long vertical ridge, with a deep valley beside it
    (((-34, 4.56), (-40, 4.34), (-44, 4.12), (-46, 3.92)), 0.036, 0.026),
    (((-58, 4.52), (-62, 4.30), (-64, 4.08), (-62, 3.90)), 0.034, -0.026),
    (((-82, 4.50), (-86, 4.28), (-84, 4.06), (-78, 3.88)), 0.036, 0.016),
    (((-112, 4.44), (-110, 4.22), (-104, 4.00), (-96, 3.84)), 0.038, -0.018),
    (((-134, 4.40), (-128, 4.16), (-118, 3.94), (-108, 3.80)), 0.036, 0.014),
    # cloth sagging over the waistband
    (((-30, 3.86), (-60, 3.79), (-92, 3.78)), 0.028, 0.010), (((-96, 3.86), (-130, 3.80), (-165, 3.80)), 0.028, 0.010),
    (((24, 3.84), (56, 3.77), (88, 3.79)), 0.028, 0.010), (((92, 3.88), (128, 3.80), (166, 3.80)), 0.028, 0.010),
    (((40, 3.96), (66, 3.90), (94, 3.92)), 0.026, -0.008),
    # from the left armpit
    (((58, 4.30), (64, 4.12), (62, 3.94)), 0.032, 0.012), (((74, 4.24), (80, 4.06), (76, 3.90)), 0.030, -0.012),
    (((118, 4.30), (112, 4.10), (108, 3.92)), 0.032, 0.012),
])

_sleeveR = Loft(SHOULDER_R, S.vec(CUFF_R) - S.vec(SHOULDER_R), (0, 1, -0.6), [
    (-0.10, -0.170, 0.150, -0.150, 0.150, 2.1),
    (0.10, -0.168, 0.152, -0.150, 0.150, 2.1),
    (0.30, -0.150, 0.146, -0.140, 0.142, 2.1),
    (0.44, -0.138, 0.146, -0.134, 0.138, 2.1),
    (0.525, -0.131, 0.134, -0.129, 0.130, 2.1),
    (0.660, -0.134, 0.134, -0.130, 0.131, 2.1),
], cap=0.012, folds=[
    (((20, 0.02), (6, 0.20), (-6, 0.42)), 0.032, 0.012), (((44, 0.06), (32, 0.24), (22, 0.44)), 0.030, -0.012),
    (((-40, 0.10), (-26, 0.28), (-22, 0.46)), 0.030, 0.010), (((82, 0.10), (66, 0.28), (56, 0.47)), 0.032, 0.010),
    (((150, 0.12), (165, 0.30), (170, 0.48)), 0.032, 0.008), (((-110, 0.14), (-118, 0.32), (-124, 0.47)), 0.030, 0.008),
])

_sleeveL = Loft(SHOULDER_L, S.vec(CUFF_L) - S.vec(SHOULDER_L), (0, 1, 0), [
    (-0.115, -0.050, 0.040, -0.040, 0.045, 2.0),
    (-0.080, -0.098, 0.080, -0.078, 0.082, 2.0),
    (-0.020, -0.138, 0.112, -0.108, 0.114, 2.0),
    (0.08, -0.164, 0.130, -0.122, 0.132, 2.1),
    (0.20, -0.168, 0.136, -0.125, 0.136, 2.1),
    (0.36, -0.150, 0.136, -0.122, 0.132, 2.1),
    (0.48, -0.128, 0.126, -0.118, 0.124, 2.1),
    (0.640, -0.116, 0.118, -0.118, 0.120, 2.1),
], cap=0.012, folds=[
    (((30, 0.10), (62, 0.24), (100, 0.34)), 0.030, 0.011), (((26, 0.20), (60, 0.33), (98, 0.42)), 0.028, -0.010),
    (((160, 0.16), (130, 0.30), (108, 0.42)), 0.030, 0.010), (((-30, 0.18), (-20, 0.32), (4, 0.44)), 0.028, 0.009),
])
SLEEVE_R_END, SLEEVE_L_END = 0.660, 0.640


def open_end(p, d, sleeve, end, wall=0.020, deep=0.09):
    """Hollow out the last bit of a sleeve so the arm comes out of a real opening."""
    s = S.local(p, sleeve.o, sleeve.B)[:, 2]
    inner = np.maximum(sleeve(p, caps=False) + np.float32(wall), np.float32(end - deep) - s)
    return smax(d, -inner, 0.005)


def settle(p):
    """The knitted waistband is not level: it rides up on the side of the raised arm and at the back. Points are moved so that
    the band can be drawn level; higher up the shift fades out."""
    k = 1 - S.smoothstep(np.float32(3.70), np.float32(4.02), p[:, 2])
    q = p.copy()
    q[:, 2] -= k * (np.float32(0.044) + np.float32(0.10) * p[:, 0] - np.float32(0.10) * (p[:, 1] - np.float32(0.5)))
    return q


def jacket_solid(p):
    """The jacket as if it were filled, open ends included: what is deep inside is never seen in daylight."""
    return np.minimum(below(settle(p), _torso), np.minimum(tube(p, _sleeveR), tube(p, _sleeveL)))


def jacket(p):
    q = settle(p)
    d = _torso(q)
    z = q[:, 2]
    d = d + np.float32(0.011) * np.exp(-((z - np.float32(BAND[1] + 0.004)) / np.float32(0.013)) ** 2) - np.float32(0.006) * np.exp(-((z - np.float32(BAND[1] + 0.050)) / np.float32(0.030)) ** 2)
    yoke = capsule(p, (0.33, 0.42, 4.52), (-0.290, 0.400, 4.405), 0.165, 0.138)
    d = smin(d, yoke, 0.10)
    d = smin(d, capsule(p, (-0.110, 0.430, 4.650), (-0.360, 0.402, 4.500), 0.085, 0.075), 0.06)
    d = smin(d, _sleeveR(p), 0.15)
    d = smin(d, _sleeveL(p), 0.07)
    d = open_end(p, d, _sleeveR, SLEEVE_R_END)
    d = open_end(p, d, _sleeveL, SLEEVE_L_END)
    # open at the bottom too: from the lawn you look up into the hem
    return smax(d, -np.maximum(_torso(q, caps=False) + np.float32(0.022), z - np.float32(3.50)), 0.005)


# ---------------------------------------------------------------------------------------------- bronze
_armR = lb.Arm(ELBOW_R, WRIST_R, (0, 1, -0.54), [
    (-0.060, -0.110, 0.090, -0.098, 0.100, 2.1),
    (0.030, -0.116, 0.098, -0.102, 0.104, 2.1),
    (0.100, -0.112, 0.107, -0.105, 0.104, 2.1),
    (0.200, -0.099, 0.103, -0.104, 0.098, 2.15),
    (0.300, -0.097, 0.077, -0.096, 0.086, 2.2),
    (0.400, -0.083, 0.053, -0.080, 0.070, 2.3),
    (0.500, -0.065, 0.043, -0.066, 0.061, 2.4),
    (0.600, -0.053, 0.050, -0.062, 0.060, 2.4),
    (0.760, -0.052, 0.052, -0.062, 0.060, 2.4),
], [
    # tendons on the palm side of the wrist, then the edge of the long muscle on the thumb side
    (((14, 0.66), (10, 0.52), (4, 0.36)), 0.014, 0.0055), (((-16, 0.66), (-14, 0.54), (-10, 0.40)), 0.013, 0.0045), (((0, 0.66), (-2, 0.54), (-4, 0.42)), 0.010, -0.0045),
    (((52, 0.58), (46, 0.40), (30, 0.22), (8, 0.06)), 0.020, -0.0085), (((74, 0.50), (66, 0.34), (54, 0.18), (40, 0.05)), 0.028, 0.0085),
    (((112, 0.56), (108, 0.36), (104, 0.16)), 0.018, -0.0060), (((-120, 0.62), (-128, 0.38), (-140, 0.12)), 0.020, -0.0055),
    (((160, 0.56), (168, 0.34), (176, 0.12)), 0.022, 0.0050),
], (0.448, 0.690, 4.950), 0.104)
FIST_R = dict(at=(0.540, 1.192, 5.787), distal=(-0.109, 0.139, 0.984), palm=(0.032, 0.990, -0.137), thumb=(-1, 0, 0), scale=(2.31, 2.23, 2.00))


def arm_right(p):
    return _armR(p)


def glove_right(p):
    return lb.posed(p, lb.glove, hem_tilt=-15.0, **FIST_R)


# left forearm hanging, back of the hand to the west; fingers and thumb go under the lower edge of the box
_armL = S.Loft(ELBOW_L, S.vec(WRIST_L) - S.vec(ELBOW_L), (0, 1, 0), [
    (-0.220, -0.092, 0.092, -0.094, 0.094, 2.1),
    (-0.050, -0.106, 0.104, -0.100, 0.100, 2.1),
    (0.040, -0.110, 0.110, -0.102, 0.102, 2.1),
    (0.120, -0.109, 0.106, -0.099, 0.099, 2.15),
    (0.200, -0.102, 0.096, -0.092, 0.092, 2.2),
    (0.280, -0.094, 0.088, -0.083, 0.083, 2.3),
    (0.380, -0.086, 0.078, -0.072, 0.072, 2.4),
    (0.475, -0.074, 0.072, -0.062, 0.064, 2.5),
], cap=0.02, folds=[
    (((-60, 0.02), (-74, 0.18), (-88, 0.36)), 0.022, 0.0090), (((-96, 0.04), (-104, 0.20), (-108, 0.38)), 0.016, -0.0080),
    (((-20, 0.04), (-34, 0.18), (-50, 0.34)), 0.020, -0.0070), (((-130, 0.06), (-126, 0.24), (-118, 0.42)), 0.018, 0.0070),
    (((20, 0.06), (14, 0.24), (6, 0.42)), 0.020, 0.0050),
])
_handL = S.Loft(WRIST_L, (-0.030, 0.0, -0.21), (0, 1, 0), [
    (-0.060, -0.074, 0.072, -0.060, 0.062, 2.5),
    (0.000, -0.074, 0.070, -0.052, 0.054, 2.5),
    (0.070, -0.076, 0.080, -0.042, 0.046, 2.6),
    (0.140, -0.088, 0.086, -0.036, 0.042, 2.6),
    (0.210, -0.096, 0.080, -0.032, 0.038, 2.6),
    (0.240, -0.092, 0.074, -0.028, 0.034, 2.4),
], cap=0.02)


def arm_left(p):
    # forearm turns into the back of the hand without a step
    w = S.smoothstep(-0.060, 0.030, S.local(p, _handL.o, _handL.B)[:, 2])
    d = _armL(p, caps=False) * (1 - w) + _handL(p, caps=False) * w
    d = smax(d, np.maximum(_handL(p) * w - np.float32(1) * (1 - w), np.float32(-0.200) - S.local(p, _armL.o, _armL.B)[:, 2]), 0.012)
    F = None
    for y, k, r in ((0.476, 3.108, 0.0245), (0.432, 3.106, 0.0250), (0.388, 3.112, 0.0240), (0.346, 3.128, 0.0215)):
        low = 3.004 + r
        # tendon from the wrist, knuckle, two joints, tip under the box
        w = 0.424 + (y - 0.411) * 0.45
        d = smin(d, lb.chain(p, [(-0.604, w, 3.330, 0.0090), (-0.606, (w + y) / 2, 3.220, 0.0095), (-0.603, y, k + 0.030, 0.0120)]), 0.016)
        e = lb.chain(p, [(-0.583, y, k, r + 0.004), (-0.586, y, k - 0.040, r), (-0.566, y, low + 0.006, r - 0.001), (-0.516, y, low, r - 0.002), (-0.474, y + 0.004, low + 0.006, r - 0.005)], 0.010)
        F = e if F is None else smin(F, e, 0.006)
    d = smin(d, F, 0.014)
    t = lb.chain(p, [(-0.560, 0.462, 3.270, 0.044), (-0.546, 0.506, 3.180, 0.042), (-0.532, 0.535, 3.100, 0.037), (-0.512, 0.540, 3.050, 0.034), (-0.468, 0.532, 3.036, 0.030)], 0.014)
    return smin(d, t, 0.020)


HEAD = dict(center=(-0.030, 0.651, 4.803), pitch=-36.0, yaw=2.0, roll=-2.0, scale=2.052)


def neck(p, pose, low, wide, notch):
    """Column of the neck with the two muscles that run from behind the ears to the pit of the throat."""
    top = hd.spot((0, -0.030, -0.020), **pose)
    d = capsule(p, top, low, 0.126, wide)
    for side in (1, -1):
        a = hd.spot((side * 0.058, -0.016, -0.034), **pose)
        d = smin(d, capsule(p, a, S.vec(notch) + S.vec((side * 0.030, 0, 0)), 0.034, 0.024), 0.05)
    return d


def head(p, fine=True):
    d = hd.place(p, hd.Smith, fine=fine, **HEAD)
    return smin(d, neck(p, HEAD, (-0.030, 0.462, 4.500), 0.150, (-0.020, 0.625, 4.470)), 0.035)


def feet(p):
    r = lb.standing(p, lb.foot, (0.135, 0.243), (0.352, 0.780), STEP, 0.28, (1, 0, 0))
    l = lb.standing(p, lb.foot, (-0.098, 0.246), (-0.245, 0.832), STEP, 0.28, (-1, 0, 0))
    return np.minimum(r, l)


def shoe(p):
    return lb.standing(p, lb.sneaker, (0.060, -0.575), (-0.560, -0.600), STEP, 0.30, (0, -1, 0))


# the box with the olive branch: open wooden tray, tiled panel sunk into its outer face
BOX_FRONT, BOX_BACK = S.vec((-0.324, 0.715, 0)), S.vec((-0.556, 0.092, 0))   # middle of the two ends, plan position
BOX_C = (BOX_FRONT + BOX_BACK) / 2 + S.vec((0, 0, 3.215))
BOX_B = S.basis(ax=BOX_FRONT - BOX_BACK, az=(0, 0, 1))        # x to the front end, y = away from his leg or toward it, z up
if BOX_B[1][0] > 0:                                           # keep y pointing outward (west)
    BOX_B = np.stack([-BOX_B[0], -BOX_B[1], BOX_B[2]])
BOX_HALF = (0.332, 0.058, 0.140)


def box(p):
    q = S.local(p, BOX_C, BOX_B)
    d = S.box(q, (0, 0, 0), BOX_HALF, r=0.005)
    well = S.box(q, (0, BOX_HALF[1], 0), (BOX_HALF[0] - 0.034, 0.010, BOX_HALF[2] - 0.028), r=0.002)
    return smax(d, -well, 0.002)


MEDAL = dict(c=(-0.008, 0.808, 4.070), n=(0.0, 1.0, 0.10), r=0.066, h=0.012)


def medal(p):
    return lb.disc(p, **MEDAL)


def parts():
    """name, field, box, grid size, triangle budget, material family"""
    return [
        ("s_trousers", trousers, (-0.45, 0.05, 1.70), (0.55, 0.85, 3.60), 0.012, 9000, "suit"),
        ("s_jacket", jacket, (-0.80, 0.02, 3.40), (0.75, 1.05, 5.30), 0.012, 9000, "suit"),
        ("s_armR", arm_right, (0.25, 0.60, 4.90), (0.75, 1.40, 5.88), 0.008, 2500, "bronze"),
        ("s_glove", glove_right, (0.25, 0.95, 5.60), (0.80, 1.55, 6.15), 0.005, 5000, "bronze"),
        ("s_armL", arm_left, (-0.80, 0.10, 2.92), (-0.25, 0.75, 4.05), 0.007, 5000, "bronze"),
        ("s_head", head, (-0.35, 0.25, 4.36), (0.30, 1.02, 5.27), 0.007, 8000, "bronze"),
        ("s_feet", feet, (-0.45, 0.05, 1.10), (0.55, 0.95, 1.95), 0.008, 4000, "bronze"),
        ("s_shoe", shoe, (-0.70, -0.80, 1.10), (0.20, -0.35, 1.55), 0.006, 2500, "bronze"),
        ("s_box", box, (-0.80, 0.00, 2.98), (-0.15, 0.85, 3.45), 0.006, 300, "bronze"),
        ("s_medal", medal, (-0.10, 0.74, 3.98), (0.10, 0.88, 4.18), 0.005, 300, "bronze"),
    ]
