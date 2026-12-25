"""The two bronze heads, modeled by hand at life size and then scaled and bowed into place.

Local frame: origin between the ear openings, +x his right, +y ahead, +z up, meters. Left and right are the same shape, so most
features are written once in |x|. `Face` holds what differs between the men; proportions follow the statue's own faces, which are
heavier and calmer than the 1968 photographs.
"""
import math

import numpy as np

import sdf as S
from sdf import F32, capsule, ellipsoid, smin, smax, smoothstep


class Face:
    """Proportions of one head. Lengths in meters at life size."""
    skull = 0.0745          # half width above the ears
    cheek = 0.0670          # half width at the cheekbones
    jaw = 0.0525            # half width at the jaw corners
    chin = 0.0235           # half width of the chin
    chin_z = -0.0920
    nose_w = 0.0205         # half width at the nostrils
    nose_y = 0.1105         # tip, before its own radius
    nose_z = -0.0165
    bridge = 0.0080
    lip_w = 0.0255
    lip_up = 0.0052
    lip_low = 0.0064
    lid_up = 20.0           # angle of the upper lid edge above the eye's middle, degrees; closed when it meets lid_low
    lid_low = -24.0
    gaze = -10.0            # degrees, up is positive
    iris = True
    eye_z = 0.0212
    eye_x = 0.0322
    eye_r = 1.0
    mouth_z = -0.0510
    mouth_y = 0.0           # lips and muzzle further ahead
    chin_y = 0.0
    hollow = 0.0012         # how much the cheeks fall in below the cheekbones
    brow = 0.0070
    brow_hair = 0.0016
    brow_z = 0.0
    ear_out = 24.0          # degrees the ear stands away from the head
    ear = 0.92
    hair = 0.0064
    hairline = ((0, 0.083), (14, 0.084), (30, 0.081), (42, 0.073), (50, 0.061), (57, 0.043), (62, 0.024), (66, 0.003), (69, -0.006), (76, -0.006),
                (80, 0.012), (84, 0.036), (92, 0.041), (100, 0.037), (108, 0.018), (115, -0.008), (125, -0.030), (140, -0.043), (180, -0.050))
    beard = "full"          # ring of moustache and goatee; "light" is thinner and shorter


class Smith(Face):
    skull = 0.0765
    cheek = 0.0680
    jaw = 0.0530
    chin = 0.0230
    chin_z = -0.0985
    nose_w = 0.0200
    nose_z = -0.0152
    lip_w = 0.0245
    lid_up = -27.0
    lid_low = -30.0
    iris = False
    eye_x = 0.0334
    eye_r = 0.93
    mouth_y = 0.0040
    chin_y = 0.0030
    brow_hair = 0.0007
    beard = "light"


class Carlos(Face):
    skull = 0.0760
    cheek = 0.0670
    jaw = 0.0555
    chin = 0.0255
    chin_z = -0.0985
    nose_w = 0.0215
    nose_y = 0.1090
    nose_z = -0.0142
    mouth_z = -0.0530
    mouth_y = 0.0025
    chin_y = 0.0050
    lip_w = 0.0265
    lid_up = 19.0
    lid_low = -25.0
    brow_z = 0.0015
    hairline = ((0, 0.080), (14, 0.081), (28, 0.081), (38, 0.077), (45, 0.068), (52, 0.050), (58, 0.030), (63, 0.010), (66, -0.006), (76, -0.008),
                (80, 0.012), (84, 0.036), (92, 0.041), (100, 0.037), (108, 0.018), (115, -0.008), (125, -0.030), (140, -0.043), (180, -0.050))


def gauss(q, c, r, amt):
    """Clay pushed on (amt < 0 adds) or thumbed away (amt > 0) around a point."""
    e = ((q - np.asarray(c, F32)) / np.asarray(r, F32)) ** 2
    return F32(amt) * np.exp(-e.sum(1))


def chain(q, pts, k=0.0):
    """Round cones through (x, y, z, r) points."""
    d = None
    for a, b in zip(pts[:-1], pts[1:]):
        e = capsule(q, a[:3], b[:3], a[3], b[3])
        d = e if d is None else smin(d, e, k) if k else np.minimum(d, e)
    return d


def cells(P, pitch, seed=0):
    """Distance to the nearest point of a jittered grid: the seed of curls and beard tufts."""
    q = P / F32(pitch)
    c = np.floor(q).astype(np.int32)
    best = np.full(len(P), 9.0, F32)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                n = c + np.array([i, j, k], np.int32)
                h = (n[:, 0].astype(np.int64) * 73856093) ^ (n[:, 1].astype(np.int64) * 19349663) ^ (n[:, 2].astype(np.int64) * 83492791) ^ (seed * 2654435761)
                h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
                jx, jy, jz = (h & 1023) / 1023.0, (h >> 10 & 1023) / 1023.0, (h >> 20 & 1023) / 1023.0
                d = (n[:, 0] + 0.15 + 0.7 * jx - q[:, 0]) ** 2 + (n[:, 1] + 0.15 + 0.7 * jy - q[:, 1]) ** 2 + (n[:, 2] + 0.15 + 0.7 * jz - q[:, 2]) ** 2
                best = np.minimum(best, d.astype(F32))
    return np.sqrt(best) * F32(pitch)


def dome(q, c, r, n):
    """Ellipsoid with fuller shoulders (n > 2)."""
    a = np.abs(q - np.asarray(c, F32)) / np.asarray(r, F32) + F32(1e-5)
    k = (a ** F32(n)).sum(1) ** F32(1 / n)
    g = k[:, None] ** F32(1 - n) * a ** F32(n - 1) / np.asarray(r, F32)
    return (k - 1) / np.maximum(np.linalg.norm(g, axis=1), 1e-3)


def skin(Q, f):
    """Everything but hair, beard and eyes, in |x|."""
    q = Q.copy()
    q[:, 0] = np.sqrt(q[:, 0] ** 2 + F32(1e-7))
    # cranium and forehead
    d = dome(q, (0, -0.011, 0.0485), (f.skull, 0.094, 0.0790), 2.4)
    d = smin(d, ellipsoid(q, (0, -0.0480, 0.0120), (0.0610, 0.0500, 0.0560)), 0.030)   # back of the skull, down to the nape
    d = smin(d, ellipsoid(q, (0, 0.022, 0.046), (0.0660, 0.0715, 0.060)), 0.030)
    # face block: cheeks, jaw, chin
    w = f.cheek
    face = S.Loft((0, 0, 0), (0, 0, 1), (0, 1, 0), [
        (f.chin_z, 0.030, 0.0790, -0.0150, 0.0150, 2.0),
        (f.chin_z + 0.010, 0.012, 0.0885, -f.chin - 0.008, f.chin + 0.008, 2.1),
        (-0.0680, 0.000, 0.0890, -f.jaw + 0.009, f.jaw - 0.009, 2.2),
        (-0.0500, -0.010, 0.0905, -f.jaw - 0.001, f.jaw + 0.001, 2.25),
        (-0.0300, -0.018, 0.0900, -f.jaw - 0.009, f.jaw + 0.009, 2.3),
        (-0.0100, -0.024, 0.0868, -w + 0.0005, w - 0.0005, 2.35),
        (0.0080, -0.030, 0.0830, -w, w, 2.35),
        (0.0280, -0.036, 0.0850, -w - 0.001, w + 0.001, 2.3),
        (0.0500, -0.045, 0.0900, -w - 0.001, w + 0.001, 2.2),
    ], cap=0.016)
    d = smin(d, face(q), 0.018)
    # jaw line from below the ear to the chin, cheek muscle over it
    d = smin(d, chain(q, [(f.jaw + 0.006, -0.004, -0.006, 0.0100), (f.jaw, 0.002, -0.046, 0.0110), (f.jaw - 0.012, 0.030, -0.069, 0.0110), (0.018, 0.070, f.chin_z + 0.0130, 0.0125)], 0.01), 0.030)
    d = smin(d, ellipsoid(q, (f.jaw - 0.0135, 0.0320, -0.0330), (0.0215, 0.0400, 0.0320)), 0.024)
    d = smin(d, ellipsoid(q, (0, 0.0720 + f.chin_y, f.chin_z + 0.0170), (f.chin + 0.002, 0.0205, 0.0165)), 0.018)
    # cheekbone
    d = smin(d, chain(q, [(0.0410, 0.0700, -0.0040, 0.0125), (0.0540, 0.0490, 0.0000, 0.0110), (0.0630, 0.0180, 0.0040, 0.0060)]), 0.026)
    d = d + gauss(q, (0.052, 0.062, -0.034), (0.018, 0.022, 0.016), f.hollow)
    # muzzle over the teeth
    d = smin(d, ellipsoid(q, (0, 0.0600 + f.mouth_y, -0.0450), (0.0370, 0.0385, 0.0290)), 0.020)
    # brow
    bz = f.brow_z
    d = smin(d, chain(q, [(0.0050, 0.0880, 0.0375, f.brow), (0.0220, 0.0885, 0.0425 + bz, f.brow), (0.0400, 0.0815, 0.0450 + bz, f.brow * 0.95), (0.0545, 0.0665, 0.0395 + bz, f.brow * 0.85), (0.0605, 0.0530, 0.0290, f.brow * 0.7)]), 0.014)
    d = d + gauss(q, (0.0690, 0.0500, 0.0350), (0.012, 0.020, 0.020), 0.0020)   # temple
    d = d + gauss(q, (0, 0.0970, 0.0560), (0.020, 0.02, 0.012), 0.0006)
    # eye socket
    d = smax(d, -ellipsoid(q, (0.0325, 0.0965, 0.0205), (0.0195, 0.0170, 0.0125), S.basis(ax=(1, -0.42, -0.06), az=(0, 0, 1))), 0.012)
    d = d + gauss(q, (0.0155, 0.0870, 0.0220), (0.0060, 0.010, 0.011), 0.0022)  # inner corner beside the bridge
    # nose: a broad wedge first, then bridge, tip and wings
    ny, nz, nw = f.nose_y, f.nose_z, f.nose_w
    d = smin(d, chain(q, [(0, 0.0745, 0.0300, 0.0125), (0, 0.0800, 0.0060, 0.0145), (0, 0.0835, nz + 0.0030, 0.0170)], 0.004), 0.012)
    d = smin(d, chain(q, [(0, 0.0815, 0.0330, f.bridge), (0, 0.0895, 0.0140, f.bridge + 0.0010), (0, 0.0965, -0.0020, f.bridge + 0.0024), (0, ny - 0.0095, nz + 0.0040, 0.0112)], 0.004), 0.010)
    tip = ellipsoid(q, (0, ny - 0.0065, nz - 0.0005), (0.0128, 0.0108, 0.0098))
    wing = ellipsoid(q, (nw - 0.0085, 0.0920, nz - 0.0030), (0.0088, 0.0135, 0.0086), S.basis(ax=(1, -0.40, 0), az=(0, 0.22, 1)))
    tip = smin(tip, wing, 0.0100)
    tip = smin(tip, capsule(q, (0, 0.0930, nz - 0.0095), (0, ny - 0.0040, nz - 0.0070), 0.0058, 0.0052), 0.005)
    d = smin(d, tip, 0.0040)
    d = smax(d, -ellipsoid(q, (nw - 0.0110, 0.0975, nz - 0.0120), (0.0056, 0.0080, 0.0062), S.basis(ax=(1, -0.25, 0), az=(0, 0.35, 1))), 0.0028)
    # fold from the nostril to the corner of the mouth
    d = d + F32(0.0009) * np.exp(-(S.segdist(q, [(nw + 0.0035, 0.0890, nz), (nw + 0.0090, 0.0870, nz - 0.0150), (f.lip_w + 0.0085, 0.0830, -0.0500)])[0] / F32(0.0040)) ** 2)
    return d, q


def mouth(q, f, d):
    """Two full lips that meet in a soft line."""
    w, u, l, z = f.lip_w, f.lip_up, f.lip_low, F32(f.mouth_z + 0.0510)
    q = q - np.array([0, f.mouth_y, z], F32)
    up = chain(q, [(0, 0.0958, -0.0452, u), (0.0060, 0.0965, -0.0443, u + 0.0004), (0.0135, 0.0935, -0.0453, u - 0.0002), (w - 0.002, 0.0862, -0.0496, 0.0022)], 0.002)
    lo = chain(q, [(0, 0.0942, -0.0572, l), (0.0100, 0.0928, -0.0570, l - 0.0004), (0.0170, 0.0895, -0.0550, l - 0.0018), (w - 0.002, 0.0862, -0.0510, 0.0020)], 0.002)
    d = smin(d, up, 0.0050)
    d = smin(d, lo, 0.0050)
    # parting line and the dip under the lower lip
    line = S.segdist(q, [(0, 0.1010, -0.0512), (0.0060, 0.1002, -0.0503), (0.0140, 0.0965, -0.0511), (w, 0.0885, -0.0508)])[0]
    d = d + F32(0.0026) * np.exp(-(line / F32(0.0019)) ** 2)
    d = d + gauss(q, (0, 0.0930, -0.0690), (0.0170, 0.010, 0.0050), 0.0026)
    d = d + F32(0.0010) * np.exp(-(S.segdist(q, [(0, 0.1000, nose_base(f) - float(z)), (0, 0.1010, -0.0390)])[0] / F32(0.0032)) ** 2)
    return d + gauss(q, (w + 0.0035, 0.0860, -0.0515), (0.0040, 0.008, 0.0045), 0.0012)


def nose_base(f):
    return f.nose_z - 0.0125


def eyes(q, f, d, fine=True):
    """Eyeball, upper and lower lid. The lids turn about the line through the corners of the eye."""
    c = (f.eye_x, 0.0712, f.eye_z)
    k = F32(f.eye_r)
    B = S.basis(ax=(1, -0.20, -0.035), az=(0, 0, 1))
    p = S.local(q, c, B)
    r = np.linalg.norm(p, axis=1)
    ball = r - F32(0.0126) * k
    a, b = math.radians(f.lid_up), math.radians(f.lid_low)
    up = p[:, 1] * F32(-math.sin(a)) + p[:, 2] * F32(math.cos(a))     # positive above the upper lid edge
    lo = p[:, 1] * F32(math.sin(b)) - p[:, 2] * F32(math.cos(b))      # positive below the lower lid edge
    ahead = F32(-0.002) - p[:, 1]
    upper = smax(r - F32(0.0147) * k, smax(-up, ahead, 0.0010), 0.0012)
    lower = smax(r - F32(0.0143) * k, smax(-lo, ahead, 0.0010), 0.0012)
    # crease between lid and brow
    d = d + F32(0.0012) * np.exp(-((r - F32(0.0165)) / F32(0.0016)) ** 2 - ((p[:, 2] - F32(0.0085)) / F32(0.0040)) ** 2) * (p[:, 1] > 0)
    out = smin(d, np.minimum(upper, lower), 0.0045)
    if f.iris and fine:
        g = math.radians(f.gaze)
        ax = S.unit((0.06, math.cos(g), math.sin(g)))
        t = p @ np.asarray(ax, F32)
        rad = np.sqrt(np.maximum(r * r - t * t, 0))
        ball = np.where(t > 0, ball + F32(0.0011) * smoothstep(0.0062, 0.0055, rad) + F32(0.0016) * smoothstep(0.0030, 0.0022, rad), ball)
    return np.minimum(out, ball)


def ear(q, f):
    """Shell of the ear: plate, rim, hollow and lobe."""
    a = math.radians(f.ear_out)
    # plate axes: thickness, toward the back of the ear, up (leaning back a little)
    back = S.unit((math.sin(a), -math.cos(a), 0))
    up = S.unit(np.array((0.05, -0.16, 1.0)))
    B = S.basis(ay=back, az=up)
    p = S.local(q, (0.0700, 0.0050, 0.0030), B) / F32(f.ear)
    n, b, u = p[:, 0], p[:, 1], p[:, 2]      # n: outward on one side, b: toward the rear, u: up
    s = -1.0 if B[0][0] < 0 else 1.0
    n = n * F32(s)
    p = np.stack([n, b, u], 1)
    plate = ellipsoid(p, (0.0005, 0.0130, 0.0020), (0.0042, 0.0165, 0.0285))
    rim = chain(p, [(0.0030, 0.0015, 0.0060, 0.0022), (0.0040, 0.0040, 0.0240, 0.0026), (0.0040, 0.0140, 0.0318, 0.0030), (0.0040, 0.0245, 0.0265, 0.0031), (0.0036, 0.0295, 0.0130, 0.0029), (0.0030, 0.0275, -0.0030, 0.0026), (0.0022, 0.0210, -0.0170, 0.0026)], 0.002)
    inner = chain(p, [(0.0024, 0.0120, 0.0200, 0.0022), (0.0034, 0.0195, 0.0100, 0.0026), (0.0030, 0.0185, -0.0060, 0.0026), (0.0030, 0.0110, -0.0150, 0.0030)], 0.002)
    lobe = ellipsoid(p, (0.0010, 0.0110, -0.0235), (0.0040, 0.0085, 0.0095))
    d = smin(smin(plate, rim, 0.0025), smin(inner, lobe, 0.004), 0.0025)
    d = smax(d, -ellipsoid(p, (0.0060, 0.0080, -0.0010), (0.0062, 0.0072, 0.0120)), 0.0025)
    tragus = capsule(p, (0.0025, -0.0005, 0.0010), (0.0030, 0.0000, -0.0060), 0.0030, 0.0030)
    return smin(d, tragus, 0.003) * F32(f.ear)


def hair_mask(Q, f):
    """0 on skin, 1 on hair, with a crisp but not razor-sharp hairline. Also how far a point is above the line."""
    ang = np.degrees(np.arctan2(np.abs(Q[:, 0]), Q[:, 1] + F32(0.0)))
    a, h = zip(*f.hairline)
    over = Q[:, 2] - np.interp(ang, a, h).astype(F32)
    return over


def beard_mask(Q, f):
    """Moustache joined to a goatee around the mouth, as a signed 'depth inside the hair' in meters."""
    x, z = np.abs(Q[:, 0]), Q[:, 2]
    light = f.beard == "light"
    mz = f.mouth_z
    ow = f.lip_w + (0.0072 if light else 0.0105)
    iw, ih = f.lip_w + (0.0030 if light else 0.0040), 0.0185 if light else 0.0175
    # outline: under the nose, past the corners of the mouth, round the chin
    top = np.interp(x, [0, 0.004, 0.013, 0.024, ow], [nose_base(f) - 0.0040, nose_base(f) - 0.0020, nose_base(f) - 0.0035, mz + 0.0115, mz - 0.0010]).astype(F32)
    out = np.minimum(top - z, F32(ow) - np.hypot(x, np.minimum(z - F32(f.chin_z + 0.0170), 0) * F32(0.8)))
    out = np.minimum(out, Q[:, 1] - F32(0.052 if light else 0.044))
    # the bare window with the lips, open below them down to the front of the chin
    lo, hi = mz - (0.0365 if light else 0.0310), mz + 0.0135
    zc, ih = (lo + hi) / 2, (hi - lo) / 2
    e = (x / F32(iw)) ** 3.0 + (np.abs(z - F32(zc)) / F32(ih)) ** 3.0
    window = (e ** F32(1 / 3.0) - 1) * F32(ih)
    if light:   # thin sides and only a fringe along the edge of the chin, bare underneath
        out = np.minimum(out, z - F32(f.chin_z + 0.0010))
    patch = F32(0.0050) - np.hypot(x * F32(0.8), (z - F32(mz - 0.0165)) * F32(1.3))
    return np.minimum(np.maximum(np.minimum(out, window), patch), Q[:, 1] - F32(0.040))


def build(Q, f, fine=True):
    """Signed distance of the whole head at life size (neck not included)."""
    d, q = skin(Q, f)
    d = mouth(q, f, d)
    d = eyes(q, f, d, fine)
    base = d
    # eyebrows
    b = S.segdist(q, [(0.0120, 0.0950, 0.0375 + f.brow_z), (0.0250, 0.0955, 0.0430 + f.brow_z), (0.0410, 0.0880, 0.0455 + f.brow_z), (0.0545, 0.0735, 0.0400 + f.brow_z)])[0]
    strokes = 1 + 0.45 * np.sin((q[:, 0] * F32(0.75) + q[:, 2] * F32(-1.1)) * F32(2 * math.pi / 0.0038) + 2.0 * S.noise(q, 0.012, 3)) if fine else 1.0
    d = d - F32(f.brow_hair) * np.exp(-(b / F32(0.0030)) ** 2) * strokes
    over = hair_mask(Q, f)
    near = np.abs(base) < 0.03
    m = smoothstep(-0.0012, 0.0022, over)
    curls = np.zeros(len(Q), F32)
    if fine:
        i = np.nonzero(near & (over > -0.004))[0]
        if len(i):
            c = cells(Q[i] * np.array([1.0, 0.62, 1.0], F32), 0.0076, 1)
            curls[i] = F32(0.0042) * np.sqrt(np.maximum(1 - (c / F32(0.0060)) ** 2, 0)) - F32(0.0024)
    d = d - m * (F32(f.hair) * (0.30 + 0.70 * smoothstep(0.0, 0.026, over)) + curls)
    bm = beard_mask(Q, f)
    g = smoothstep(-0.0008, 0.0016, bm)
    tuft = np.zeros(len(Q), F32)
    if fine:
        i = np.nonzero(near & (bm > -0.002))[0]
        if len(i):
            c = cells(Q[i], 0.0058, 2)
            tuft[i] = F32(0.0024) * np.sqrt(np.maximum(1 - (c / F32(0.0046)) ** 2, 0)) - F32(0.0012)
    dot = np.hypot(Q[:, 0], (Q[:, 2] - F32(f.mouth_z - 0.0165)) * F32(1.3))   # the small patch under the lip stays plain
    tuft = tuft * smoothstep(0.0060, 0.0100, dot)
    d = d - g * (F32(0.0024 if f.beard == "full" else 0.0014) + tuft * F32(1.0 if f.beard == "full" else 0.7))
    return smin(d, ear(q, f), 0.004)


def place(P, f, center, pitch, yaw, roll, scale, fine=True):
    """Head posed in the statue: center between the ears, pitch < 0 bows it, yaw > 0 turns it toward his right."""
    R = S.rot((0, 0, 1), -yaw) @ S.rot((1, 0, 0), pitch) @ S.rot((0, 1, 0), roll)
    return build(S.local(P, center, R.T) / F32(scale), f, fine) * F32(scale)


def spot(at, center, pitch, yaw, roll, scale):
    """Where a point of the head ends up in the statue."""
    R = S.rot((0, 0, 1), -yaw) @ S.rot((1, 0, 0), pitch) @ S.rot((0, 1, 0), roll)
    return S.vec(center) + R @ (S.vec(at) * scale)
