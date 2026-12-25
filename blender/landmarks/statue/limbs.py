"""Bronze limbs: the two raised arms with their gloves, the two hanging hands, and the feet in socks.

Hands and feet are modeled at life size in their own frame and then scaled and posed. Forearms are lofts in the statue frame,
drawn from the outlines in the photographs.
"""
import math

import numpy as np

import sdf as S
from sdf import F32, capsule, ellipsoid, smin, smax, smoothstep, unit, vec


def frame(palm, thumb, distal):
    """Rows: toward the thumb, out of the palm, toward the fingers. Works for either hand."""
    d = unit(distal)
    p = unit(vec(palm) - d * np.dot(palm, d))
    t = np.cross(p, d)
    if np.dot(t, thumb) < 0:
        t = -t
    return np.stack([t, p, d])


def chain(q, pts, k=0.0):
    """Round cones through (x, y, z, r) points."""
    d = None
    for a, b in zip(pts[:-1], pts[1:]):
        e = capsule(q, a[:3], b[:3], a[3], b[3])
        d = e if d is None else smin(d, e, k) if k else np.minimum(d, e)
    return d


def groove(q, pts, w, depth):
    """Amount to add to a distance so that a thin crease follows the polyline."""
    d, t = S.segdist(q, pts)
    return F32(depth) * np.exp(-(d / F32(w)) ** 2) * np.sin(np.clip(t, 0.03, 0.97) * F32(math.pi)) ** F32(0.5)


# ------------------------------------------------------------------------------------------------ gloved fist
def glove(Q, hem_tilt=0.0):
    """Closed fist in a leather glove, thumb laid along the index finger with its tip bent over the top.
    Origin in the middle of the hem, x toward the thumb, y out of the palm, z toward the knuckles; life size."""
    # palm and back of the hand: a wedge that widens from the wrist to the knuckles
    hand = S.Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [
        (-0.016, -0.0270, 0.0260, -0.0335, 0.0335, 2.3),
        (0.004, -0.0272, 0.0280, -0.0345, 0.0350, 2.3),
        (0.020, -0.0280, 0.0310, -0.0375, 0.0385, 2.4),
        (0.040, -0.0285, 0.0320, -0.0415, 0.0400, 2.5),
        (0.062, -0.0285, 0.0290, -0.0435, 0.0400, 2.6),
        (0.080, -0.0270, 0.0240, -0.0430, 0.0380, 2.6),
        (0.094, -0.0225, 0.0200, -0.0400, 0.0340, 2.4),
    ], cap=0.014)
    d = hand(Q * np.array([-1, 1, 1], F32))     # loft's left is -x here: rows above read little finger first
    # heel of the hand: ball of the thumb and the pad on the little finger side, with a crease between
    d = smin(d, ellipsoid(Q, (0.0200, 0.0230, 0.0330), (0.0205, 0.0180, 0.0280), S.basis(ax=(1, 0, -0.25), az=(0.25, 0, 1))), 0.012)
    d = smin(d, ellipsoid(Q, (-0.0205, 0.0215, 0.0300), (0.0180, 0.0160, 0.0260)), 0.012)
    # fingers: from the knuckle up and forward to the second joint, then down with the tip tucked into the palm
    F = None
    for x, r, top, out in ((0.0215, 0.0104, 0.1170, 0.0350), (0.0015, 0.0108, 0.1180, 0.0370), (-0.0180, 0.0103, 0.1130, 0.0355), (-0.0355, 0.0092, 0.1030, 0.0310)):
        e = chain(Q, [(x * 1.02, -0.0120, top - 0.0330, r + 0.0024), (x, 0.0100, top - 0.0135, r + 0.0008), (x, out - r - 0.0040, top - r - 0.0004, r + 0.0006), (x, out - r + 0.0045, top - 0.0300, r), (x * 0.97, out - r + 0.0020, top - 0.0480, r - 0.0002), (x * 0.95, out - r - 0.0120, top - 0.0520, r - 0.0010)], 0.004)
        F = e if F is None else smin(F, e, 0.0022)
    d = smin(d, F, 0.0050)
    # thumb: from its ball up the side of the hand, last joint bent forward across the index finger
    T = chain(Q, [(0.0250, 0.0120, 0.0120, 0.0165), (0.0400, 0.0200, 0.0390, 0.0165), (0.0450, 0.0300, 0.0640, 0.0142), (0.0400, 0.0400, 0.0830, 0.0134), (0.0250, 0.0455, 0.0940, 0.0118)], 0.006)
    T = smin(T, ellipsoid(Q, (0.0450, 0.0310, 0.0650), (0.0150, 0.0150, 0.0110)), 0.008)
    d = smin(d, T, 0.0055)
    # knuckles under the leather
    for x, z in ((0.0225, 0.0860), (0.0030, 0.0880), (-0.0170, 0.0840), (-0.0345, 0.0760)):
        d = smin(d, ellipsoid(Q, (x, -0.0180, z), (0.0085, 0.0085, 0.0095)), 0.006)
    # creases of the leather: under the fingers, across the palm, around the ball of the thumb, on the thumb joint
    c = groove(Q, [(0.030, 0.0440, 0.0620), (0.010, 0.0440, 0.0600), (-0.012, 0.0420, 0.0590), (-0.038, 0.0340, 0.0520)], 0.0028, 0.0050)
    c = c + groove(Q, [(0.0020, 0.0410, 0.0560), (0.0000, 0.0420, 0.0330), (0.0040, 0.0400, 0.0100)], 0.0024, 0.0036)
    c = c + groove(Q, [(0.0050, 0.0420, 0.0460), (0.0200, 0.0430, 0.0470), (0.0340, 0.0360, 0.0560)], 0.0020, 0.0024)
    c = c + groove(Q, [(-0.0040, 0.0410, 0.0380), (-0.0200, 0.0400, 0.0450), (-0.0370, 0.0270, 0.0450)], 0.0020, 0.0024)
    c = c + groove(Q, [(0.0020, 0.0400, 0.0180), (-0.0180, 0.0380, 0.0230), (-0.0360, 0.0230, 0.0240)], 0.0018, 0.0018)
    c = c + groove(Q, [(0.0100, 0.0410, 0.0300), (0.0260, 0.0400, 0.0270), (0.0400, 0.0280, 0.0320)], 0.0018, 0.0018)
    c = c + groove(Q, [(0.0330, 0.0500, 0.0780), (0.0480, 0.0450, 0.0750), (0.0580, 0.0310, 0.0740)], 0.0018, 0.0020)
    # on the back: folds running from the knuckles to the hem
    c = c + groove(Q, [(-0.0400, -0.0150, 0.0520), (-0.0200, -0.0290, 0.0480), (0.0100, -0.0300, 0.0530), (0.0330, -0.0230, 0.0600)], 0.0026, 0.0016)
    c = c + groove(Q, [(-0.0360, -0.0180, 0.0220), (-0.0100, -0.0280, 0.0260), (0.0200, -0.0270, 0.0200)], 0.0022, 0.0016)
    c = c + groove(Q, [(0.0130, -0.0290, 0.0800), (0.0110, -0.0300, 0.0560), (0.0040, -0.0290, 0.0300)], 0.0030, 0.0018)
    c = c + groove(Q, [(-0.0080, -0.0290, 0.0780), (-0.0060, -0.0300, 0.0560), (-0.0090, -0.0290, 0.0340)], 0.0030, 0.0016)
    c = c + groove(Q, [(0.0500, 0.0050, 0.0560), (0.0480, -0.0080, 0.0400), (0.0400, -0.0180, 0.0260)], 0.0024, 0.0020)
    d = d + c
    # hem: a rolled edge around the wrist, open so the wrist shows inside
    t = math.radians(hem_tilt)
    n = (0.0, -math.sin(t), math.cos(t))
    B = S.basis(ax=(1, 0, 0), az=n)
    h = S.local(Q, (0, 0.0005, 0.0), B)
    a = np.arctan2(h[:, 1], h[:, 0])
    ell = np.sqrt((h[:, 0] / F32(0.0365)) ** 2 + (h[:, 1] / F32(0.0322)) ** 2)
    z0 = F32(0.0014) * np.sin(3 * a + F32(0.7))
    ring = np.hypot((ell - 1) * F32(0.0340), (h[:, 2] - z0) * F32(0.72)) - F32(0.0042)
    d = smax(d, -h[:, 2] + z0 - F32(0.0010), 0.002)
    d = smax(d, -np.maximum((ell - F32(0.92)) * F32(0.034), h[:, 2] - F32(0.0080)), 0.001)
    return smin(d, ring, 0.0030)


def strap(Q, z, tilt, rx=0.0315, ry=0.0275, wide=0.0110, thick=0.0026, seed=0.0):
    """Loose wrist strap below the glove: a flat band with a slightly wavy edge, tilted toward the palm."""
    t = math.radians(tilt)
    B = S.basis(ax=(1, 0, 0), az=(0.0, -math.sin(t), math.cos(t)))
    h = S.local(Q, (0, 0, z), B)
    a = np.arctan2(h[:, 1], h[:, 0])
    ell = np.sqrt((h[:, 0] / F32(rx)) ** 2 + (h[:, 1] / F32(ry)) ** 2)
    w = F32(0.0010) * np.sin(4 * a + F32(seed)) + F32(0.0006) * np.sin(9 * a + F32(1.0 + seed))
    radial = np.abs((ell - 1) * F32(min(rx, ry)) - F32(0.4 * thick)) - F32(thick) - F32(0.0006) * np.sin(7 * a)
    return smax(radial, np.abs(h[:, 2] - w) - F32(wide), 0.0022)


def posed(p, fn, at, distal, palm, thumb, scale, **kw):
    """Evaluate a life-size shape placed in the statue."""
    B = frame(palm, thumb, distal)
    k = np.broadcast_to(np.asarray(scale, F32), 3)
    return fn(S.local(p, at, B) / k, **kw) * k.min()


# ------------------------------------------------------------------------------------------------ raised forearms
class Arm:
    """Elbow to wrist as a loft with tendons and muscle edges, plus the upper arm that disappears in the sleeve."""

    def __init__(self, elbow, wrist, palm, rows, folds, upper, r_upper):
        self.loft = S.Loft(elbow, vec(wrist) - vec(elbow), palm, rows, folds=folds, cap=0.02)
        self.elbow, self.upper, self.r = elbow, upper, r_upper

    def __call__(self, p):
        return smin(self.loft(p), capsule(p, self.elbow, self.upper, self.r, self.r * 0.98), 0.05)


# ------------------------------------------------------------------------------------------------ bare hand, loosely closed
def resting_fist(Q):
    """Right hand behind the back: palm open to the viewer behind him, four fingers curled one above the other, thumb up.
    Origin at the wrist, x toward the thumb, y out of the palm, z toward the knuckles; life size."""
    hand = S.Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [
        (-0.050, -0.0230, 0.0230, -0.0270, 0.0270, 2.3),
        (0.000, -0.0220, 0.0220, -0.0290, 0.0290, 2.3),
        (0.025, -0.0210, 0.0240, -0.0350, 0.0340, 2.4),
        (0.055, -0.0200, 0.0210, -0.0410, 0.0390, 2.5),
        (0.080, -0.0180, 0.0140, -0.0420, 0.0390, 2.5),
        (0.094, -0.0140, 0.0100, -0.0390, 0.0350, 2.3),
    ], cap=0.012)
    d = hand(Q * np.array([-1, 1, 1], F32))
    d = smin(d, ellipsoid(Q, (0.0240, 0.0170, 0.0330), (0.0190, 0.0150, 0.0290), S.basis(ax=(1, 0, -0.4), az=(0.4, 0, 1))), 0.012)
    d = smin(d, ellipsoid(Q, (-0.0240, 0.0160, 0.0290), (0.0150, 0.0130, 0.0280)), 0.012)
    F = None
    for x, r, top, back in ((0.0290, 0.0088, 0.1180, 0.0640), (0.0085, 0.0092, 0.1220, 0.0600), (-0.0120, 0.0088, 0.1170, 0.0580), (-0.0310, 0.0078, 0.1060, 0.0580)):
        e = chain(Q, [(x, -0.0090, 0.0860, r + 0.0022), (x, 0.0080, top - 0.0090, r + 0.0010), (x, 0.0270, top - r + 0.0010, r + 0.0008), (x * 0.98, 0.0400, top - 0.0240, r), (x * 0.96, 0.0400, back + 0.0080, r - 0.0004), (x * 0.94, 0.0330, back, r - 0.0012)], 0.003)
        F = e if F is None else smin(F, e, 0.0016)
    d = smin(d, F, 0.0040)
    T = chain(Q, [(0.0230, 0.0110, 0.0150, 0.0135), (0.0410, 0.0160, 0.0390, 0.0128), (0.0600, 0.0170, 0.0620, 0.0112), (0.0740, 0.0140, 0.0790, 0.0106), (0.0870, 0.0090, 0.0950, 0.0088)], 0.005)
    T = smin(T, ellipsoid(Q, (0.0740, 0.0145, 0.0790), (0.0120, 0.0120, 0.0105)), 0.005)
    T = smax(T, -ellipsoid(Q, (0.0860, 0.0000, 0.0960), (0.0085, 0.0035, 0.0120), S.basis(ax=(1, 0, -0.75), az=(0.75, 0, 1))), 0.0015)   # nail bed
    d = smin(d, T, 0.0060)
    c = groove(Q, [(0.0100, 0.0260, 0.0100), (0.0080, 0.0330, 0.0300), (0.0200, 0.0310, 0.0560)], 0.0020, 0.0022)
    c = c + groove(Q, [(-0.0360, 0.0270, 0.0480), (-0.0100, 0.0310, 0.0420), (0.0120, 0.0320, 0.0400)], 0.0018, 0.0018)
    return d + c


# ------------------------------------------------------------------------------------------------ feet and shoes
def foot(Q):
    """Foot in a thin sock. Origin at the back of the heel on the ground, y toward the toes, x to the outside, z up; 0.28 long."""
    f = S.Loft((0, 0, 0), (0, 1, 0), (0, 0, 1), [
        (0.000, 0.0120, 0.0460, -0.0170, 0.0170, 2.2),
        (0.012, 0.0000, 0.0660, -0.0270, 0.0270, 2.3),
        (0.045, 0.0000, 0.0820, -0.0330, 0.0320, 2.4),
        (0.085, 0.0000, 0.0900, -0.0345, 0.0345, 2.4),
        (0.120, 0.0000, 0.0800, -0.0370, 0.0380, 2.3),
        (0.155, 0.0000, 0.0640, -0.0420, 0.0440, 2.3),
        (0.190, 0.0000, 0.0490, -0.0470, 0.0490, 2.3),
        (0.218, 0.0000, 0.0390, -0.0475, 0.0480, 2.3),
        (0.245, 0.0000, 0.0310, -0.0445, 0.0400, 2.4),
        (0.266, 0.0000, 0.0250, -0.0390, 0.0260, 2.4),
        (0.280, 0.0060, 0.0170, -0.0270, 0.0080, 2.2),
    ], cap=0.012, bumps=[(0, 0.150, 0.016, 0.050, 0.0030)])
    d = f(Q)
    leg = S.Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [
        (0.030, 0.0060, 0.1000, -0.0300, 0.0300, 2.2),
        (0.070, 0.0040, 0.1080, -0.0330, 0.0340, 2.2),
        (0.100, 0.0070, 0.1000, -0.0335, 0.0345, 2.2),
        (0.130, 0.0090, 0.0930, -0.0335, 0.0345, 2.2),
        (0.180, 0.0085, 0.0950, -0.0375, 0.0385, 2.2),
        (0.250, 0.0060, 0.0990, -0.0440, 0.0450, 2.2),
        (0.360, 0.0040, 0.1010, -0.0460, 0.0470, 2.2),
    ], cap=0.006)
    d = smin(d, leg(Q * np.array([-1, 1, 1], F32)), 0.022)
    d = smin(d, ellipsoid(Q, (-0.0335, 0.0620, 0.0840), (0.0090, 0.0130, 0.0140)), 0.014)
    d = smin(d, ellipsoid(Q, (0.0330, 0.0500, 0.0740), (0.0090, 0.0130, 0.0140)), 0.014)
    # Achilles tendon with the hollows beside it
    d = d + S.F32(0.0040) * np.exp(-((Q[:, 1] - F32(0.0180)) / F32(0.013)) ** 2 - ((Q[:, 2] - F32(0.095)) / F32(0.035)) ** 2 - ((np.abs(Q[:, 0]) - F32(0.024)) / F32(0.010)) ** 2)
    # the toes press through the sock a little
    for x0, x1 in ((-0.0130, -0.0170), (0.0040, 0.0010), (0.0190, 0.0160), (0.0330, 0.0280)):
        d = d + groove(Q, [(x0 * 1.05, 0.2150, 0.0400), (x1 * 1.02, 0.2450, 0.0300), (x1, 0.2720, 0.0160)], 0.0038, 0.0016)
    return smax(d, -Q[:, 2], 0.003)


def sneaker(Q):
    """Low track-era training shoe, empty and untied. Origin at the heel on the ground, y toward the toe, z up; 0.30 long."""
    sole = S.Loft((0, 0, 0), (0, 1, 0), (0, 0, 1), [
        (0.000, 0.0000, 0.0280, -0.0230, 0.0230, 4.0),
        (0.014, 0.0000, 0.0280, -0.0335, 0.0335, 5.0),
        (0.060, 0.0000, 0.0275, -0.0365, 0.0365, 6.0),
        (0.110, 0.0000, 0.0265, -0.0350, 0.0370, 6.0),
        (0.160, 0.0000, 0.0260, -0.0420, 0.0440, 6.0),
        (0.210, 0.0000, 0.0255, -0.0485, 0.0495, 6.0),
        (0.250, 0.0010, 0.0260, -0.0460, 0.0430, 5.0),
        (0.280, 0.0030, 0.0270, -0.0370, 0.0290, 4.0),
        (0.300, 0.0060, 0.0270, -0.0210, 0.0110, 3.0),
    ], cap=0.006)
    upper = S.Loft((0, 0, 0), (0, 1, 0), (0, 0, 1), [
        (0.003, 0.0100, 0.0820, -0.0200, 0.0200, 2.6),
        (0.016, 0.0100, 0.0900, -0.0290, 0.0290, 2.7),
        (0.060, 0.0100, 0.0900, -0.0325, 0.0325, 2.7),
        (0.100, 0.0100, 0.0960, -0.0330, 0.0345, 2.5),
        (0.135, 0.0100, 0.0880, -0.0370, 0.0385, 2.4),
        (0.175, 0.0100, 0.0700, -0.0430, 0.0440, 2.4),
        (0.215, 0.0100, 0.0545, -0.0445, 0.0440, 2.4),
        (0.250, 0.0100, 0.0470, -0.0415, 0.0380, 2.4),
        (0.278, 0.0100, 0.0400, -0.0330, 0.0250, 2.3),
        (0.293, 0.0150, 0.0320, -0.0190, 0.0090, 2.2),
    ], cap=0.008)
    u = upper(Q)
    # mouth of the shoe, lower at the ankles than at the heel and tongue
    dip = F32(0.0790) + F32(0.012) * ((Q[:, 1] - F32(0.052)) / F32(0.050)) ** 2
    well = S.Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [(0.030, 0.012, 0.150, -0.026, 0.026, 2.4), (0.075, 0.0085, 0.105, -0.026, 0.026, 2.3), (0.120, 0.0050, 0.112, -0.030, 0.030, 2.2)], cap=0.004)
    u = smax(u, np.minimum(Q[:, 2] - dip, F32(0.108) - Q[:, 1]), 0.003)
    u = smax(u, -well(Q), 0.0025)
    tongue = S.box(Q, (0, 0.1160, 0.0880), (0.0200, 0.0030, 0.0280), S.basis(ax=(1, 0, 0), az=(0, -0.62, 0.78)), 0.0028)
    d = np.minimum(smin(u, tongue, 0.003), sole(Q))
    # laces: crossings, a loose loop and two ends
    for i in range(5):
        y = 0.1150 + 0.0155 * i
        z = float(np.interp(y, [0.100, 0.135, 0.175, 0.215], [0.0975, 0.0895, 0.0715, 0.0560]))
        d = smin(d, capsule(Q, (-0.0170, y, z - 0.0035), (0.0170, y + 0.0060, z - 0.0045), 0.0024), 0.0015)
    d = smin(d, chain(Q, [(0.0100, 0.1120, 0.0980, 0.0022), (0.0280, 0.1300, 0.0930, 0.0022), (0.0400, 0.1500, 0.0760, 0.0021), (0.0400, 0.1720, 0.0640, 0.0020)]), 0.0015)
    d = smin(d, chain(Q, [(-0.0100, 0.1140, 0.0980, 0.0022), (-0.0300, 0.1250, 0.0880, 0.0022), (-0.0400, 0.1420, 0.0700, 0.0021)]), 0.0015)
    return d


def standing(p, fn, heel, toe, floor, length, outside):
    """Foot or shoe standing on `floor` with its heel and toe over the given points."""
    h, t = vec((heel[0], heel[1], floor)), vec((toe[0], toe[1], floor))
    k = np.linalg.norm(t - h) / length
    f = unit(t - h)
    o = np.cross(f, (0, 0, 1.0))
    if np.dot(o, outside) < 0:
        o = -o
    return fn(((p - S._f(h)) @ S._f(np.stack([o, f, vec((0, 0, 1))])).T) / F32(k)) * F32(k)


def disc(p, c, n, r, h):
    """Medal: flat disc with a rolled rim, facing n."""
    B = S.basis(az=n)
    q = S.local(p, c, B)
    a = np.hypot(q[:, 0], q[:, 1])
    d = smax(a - F32(r), np.abs(q[:, 2]) - F32(h), 0.004)
    return smin(d, np.hypot(a - F32(r - 0.006), q[:, 2] - F32(h)) - F32(0.0035), 0.003)
