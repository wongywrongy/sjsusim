"""The campus bike: a steel city bike with swept bars, built from numbers. No photo, no brand, no download.

    node tools/blender.mjs blender/ride/build_bike.py                  bike.glb, bike_lod1.glb and bike.blend
    node tools/blender.mjs blender/ride/build_bike.py -- --preview     also CPU stills into .tmp/ride/

One skinned mesh and one material, so a bike is one draw call however many parts move. Each moving part is a bone that
turns about its own +Y axis. Turning by a positive angle means:
    wheelF wheelR crank pedalL pedalR   rolling or pedalling forward
    front                               steering to the right (its +Y points down the fork)
    leverL leverR                       pulling the brake
    kickstand                           folding it out, by "kickstandOpen" (numbers in quotes are extras on the rig)
    needle                              more speed, "needleSweep" radians for "needleMph"
    spokesF spokesR                     never turn; scaled to zero when the wheel is a blur
    saddle                              never turns; scaled to zero in first person, where the rider would cover it
Frame: x right, y forward, z up, meters. Origin: where the rear tire touches the ground. The game needs the wheelbase
and wheel radius of src/ride/tuning.ts; src/ride/model.test.ts compares them.
"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import looks  # noqa: E402
from kit import Atlas, Kit, arc_length, basis, lerp, occlusion, spline, unit, vec  # noqa: E402
from lib import gltf, mats, paths, render, scene, texgen  # noqa: E402

ARGS = paths.script_args()
OUT = os.path.join(paths.PUBLIC, "models", "ride")
TEX = os.path.join(HERE, "textures")
T0 = time.time()

WHEELBASE = 1.08
WHEEL = 0.34
TUBE = 0.0195  # half the tire's width
REST_LEAN = math.radians(7.0)  # to the left, onto the kickstand


def log(*a):
    print("[bike %5.1fs]" % (time.time() - T0), *a, flush=True)


def p(forward, up, side=0.0):
    return vec(side, forward, up)


REAR = p(0.0, WHEEL)
FRONT = p(WHEELBASE, WHEEL)
BB = p(0.445, 0.290)  # bottom bracket: the crank's axle
RIGHT, FORE, UP = vec(1, 0, 0), vec(0, 1, 0), vec(0, 0, 1)
STEER = unit(p(-math.cos(math.radians(69)), math.sin(math.radians(69))))  # up along the steering axis


def steer(t):
    """A point on the steering axis, t meters from the point closest to the front axle."""
    return p(1.0286, 0.3203) + STEER * t


SEAT_TOP = BB + unit(p(-math.cos(math.radians(70)), math.sin(math.radians(70)))) * 0.46
CRANK = 0.165
DIAL = p(0.826, 1.088)
DIAL_N = unit(p(-0.80, 0.60))  # looks at the rider

# Kickstand: folded along the chainstay, or out to the left so its foot meets the ground when the bike leans on it.
KICK = p(0.385, 0.262, -0.047)
KICK_FOOT = p(0.350, math.tan(REST_LEAN) * 0.185, -0.185)
KICK_LEN = float(np.linalg.norm(KICK_FOOT - KICK))
KICK_OUT = unit(KICK_FOOT - KICK)
KICK_IN = unit(p(-0.270, 0.022, -0.040))

# Half of the handlebar, center to right end.
BAR = [p(0.842, 1.030, 0.0), p(0.842, 1.030, 0.040), p(0.850, 1.046, 0.082), p(0.858, 1.084, 0.122), p(0.850, 1.124, 0.165),
       p(0.824, 1.148, 0.212), p(0.784, 1.158, 0.262), p(0.728, 1.160, 0.330)]


def mirrored(points):
    q = np.asarray(points, dtype=np.float64)
    return np.vstack([q[::-1] * (-1, 1, 1), q[1:]])


class Bar:
    """Places along the handlebar by distance from its middle, on either side."""

    def __init__(self):
        self.half = spline(BAR, 80)
        self.s = arc_length(self.half)
        self.length = float(self.s[-1])

    def at(self, s, side):
        q = vec(*[np.interp(s, self.s, self.half[:, k]) for k in range(3)])
        d = vec(*[np.interp(s + 0.004, self.s, self.half[:, k]) - np.interp(s - 0.004, self.s, self.half[:, k]) for k in range(3)])
        flip = vec(side, 1, 1)
        return q * flip, unit(d) * flip


BARS = Bar()
LEVER_S = BARS.length - 0.152


def lever_frame(side):
    """Clamp center, direction out along the grip, direction the lever reaches (forward and down)."""
    c, g = BARS.at(LEVER_S, side)
    d = p(0.86, -0.42)
    return c, g, unit(d - np.dot(d, g) * g)


def lever_pivot(side):
    c, g, d = lever_frame(side)
    return c + d * 0.030


def bones():
    """name: (parent, position, axis)."""
    out = {
        "frame": (None, vec(0, 0, 0), UP),
        "front": ("frame", steer(0.46), -STEER),
        "wheelF": ("front", FRONT, -RIGHT),
        "spokesF": ("wheelF", FRONT, -RIGHT),
        "wheelR": ("frame", REAR, -RIGHT),
        "spokesR": ("wheelR", REAR, -RIGHT),
        "crank": ("frame", BB, -RIGHT),
        "pedalR": ("crank", BB + p(CRANK, 0, 0.112), -RIGHT),
        "pedalL": ("crank", BB + p(-CRANK, 0, -0.112), -RIGHT),
        "kickstand": ("frame", KICK, unit(np.cross(KICK_IN, KICK_OUT))),
        "needle": ("front", DIAL + DIAL_N * 0.0025, -DIAL_N),
        "saddle": ("frame", SEAT_TOP, UP),
    }
    for name, side in (("leverL", -1), ("leverR", 1)):
        _, g, d = lever_frame(side)
        out[name] = ("front", lever_pivot(side), unit(np.cross(g, -d)))
    return out


# ------------------------------------------------------------------------------------------------------ parts
class Bike:
    def __init__(self, atlas, lod):
        self.k = Kit(atlas)
        self.lod = lod
        for part in (self.wheels, self.frame, self.rear_fender, self.saddle, self.drivetrain, self.kickstand, self.fork,
                     self.front_fender, self.stem, self.levers, self.lamp, self.speedometer, self.bell, self.cables):
            self.k.label = part.__name__
            part()

    def n(self, full, light):
        return light if self.lod else full

    # ---------- wheels
    def wheels(self):
        k = self.k
        segs = self.n(48, 22)
        for name, c in (("F", FRONT), ("R", REAR)):
            k.bone = "wheel" + name
            rc = WHEEL - TUBE
            th = np.radians(np.linspace(-124, 124, self.n(10, 6)))
            k.ring(c, [(np.stack([rc + TUBE * np.cos(th), TUBE * np.sin(th)], 1), 0, 1)], "tire", segs, mirror=True)
            section = self.n([(0.3105, 0.0152), (0.2995, 0.0122), (0.2950, 0.0055), (0.2950, -0.0055), (0.2995, -0.0122), (0.3105, -0.0152)],
                             [(0.3105, 0.0152), (0.2955, 0.0075), (0.2955, -0.0075), (0.3105, -0.0152)])
            k.ring(c, [(section, 0, 1)], "rim", segs, mirror=True)
            # Hub, axle nuts.
            f, r = (0.030, 0.0115) if name == "F" else (0.033, 0.0205)
            if self.lod:
                k.lathe([(0, -0.055), (r + 0.004, -f - 0.004), (r + 0.004, f + 0.004), (0, 0.055)], c, RIGHT, "alloy", segs=6)
            else:
                k.lathe([(0, -0.050), (0.0075, -0.050), (0.0075, -f - 0.005), (r + 0.0095, -f - 0.003), (r + 0.0095, -f + 0.001), (r, -f + 0.007),
                         (r, f - 0.007), (r + 0.0095, f - 0.001), (r + 0.0095, f + 0.003), (0.0075, f + 0.005), (0.0075, 0.050), (0, 0.050)],
                        c, RIGHT, "alloy", segs=10)
                # Something that shows the wheel turning: the valve and a reflector between the spokes.
                k.tube([c + p(0, -0.300), c + p(0, -0.268)], [0.0036, 0.0026], "black", sides=5)
                k.bar(c + p(0.247 * math.cos(1.15) - 0.022, 0.247 * math.sin(1.15) + 0.010), c + p(0.247 * math.cos(1.15) + 0.022, 0.247 * math.sin(1.15) - 0.010),
                      0.007, 0.020, "amber", up=UP)
            # Spokes, crossed three times.
            k.bone = "spokes" + name
            count = self.n(32, 14)
            for i in range(count):
                a = (i + 0.5) / count * 2 * math.pi
                side = 1 if i % 2 else -1
                lean = (1 if (i // 2) % 2 else -1) * math.radians(66 if not self.lod else 30)
                hub = c + p((r + 0.0065) * math.cos(a + lean), (r + 0.0065) * math.sin(a + lean), side * f)
                rim = c + p(0.297 * math.cos(a), 0.297 * math.sin(a), side * 0.003)
                k.tube([hub, rim], self.n(0.00115, 0.0016), "chrome", sides=3, caps=(False, False))

    # ---------- frame
    def frame(self):
        k, sides = self.k, self.n(12, 5)
        k.bone = "frame"
        head_lo, head_hi = steer(0.397), steer(0.518)
        k.tube([BB, SEAT_TOP], 0.0148, "paint", sides=sides)
        k.tube([BB, steer(0.420)], 0.0165, "paint", sides=sides)
        k.tube([BB + (SEAT_TOP - BB) * 0.945, steer(0.500)], 0.0148, "paint", sides=sides)
        k.tube([head_lo, head_hi], 0.0186, "cream", sides=self.n(16, 6))
        k.lathe([(0, -0.036), (0.0215, -0.036), (0.0215, 0.036), (0, 0.036)], BB, RIGHT, "paint", segs=self.n(14, 6))
        for side in (-1, 1):
            k.tube(spline([p(0.440, 0.290, side * 0.018), p(0.350, 0.297, side * 0.036), p(0.200, 0.318, side * 0.053), p(0.012, 0.338, side * 0.060)], self.n(9, 4)),
                   np.linspace(0.0105, 0.0075, self.n(9, 4)), "paint", sides=self.n(8, 4))
            k.tube(spline([p(0.297, 0.692, side * 0.008), p(0.268, 0.662, side * 0.030), p(0.180, 0.555, side * 0.045), p(0.008, 0.350, side * 0.060)], self.n(9, 4)),
                   np.linspace(0.0082, 0.0066, self.n(9, 4)), "paint", sides=self.n(8, 4))
            if self.lod:
                continue
            k.plate([(-0.022, -0.016), (0.026, -0.010), (0.030, 0.006), (0.006, 0.030), (-0.016, 0.022)], REAR + p(0, 0, side * 0.0575), FORE, UP, 0.005, "alloy")
            k.lathe([(0, 0), (0.0105, 0), (0.0105, 0.004), (0.0085, 0.010), (0.0045, 0.013), (0, 0.013)], REAR + p(0, 0, side * 0.060), RIGHT * side, "chrome", segs=8)
        if self.lod:
            return
        for t0, t1 in ((0.385, 0.400), (0.515, 0.530)):  # headset cups
            k.lathe([(0.012, t0 - 0.46), (0.0215, t0 - 0.46), (0.0225, (t0 + t1) / 2 - 0.46), (0.0215, t1 - 0.46), (0.012, t1 - 0.46)], steer(0.46), STEER, "alloy", segs=12)
        axis = unit(SEAT_TOP - BB)
        k.lathe([(0.012, -0.014), (0.0182, -0.014), (0.0182, 0.004), (0.012, 0.004)], SEAT_TOP, axis, "alloy", segs=14)
        k.bar(SEAT_TOP - axis * 0.005 + p(-0.030, -0.010), SEAT_TOP - axis * 0.005 + p(-0.014, -0.005), 0.018, 0.009, "alloy", up=axis, bevel=0.002)
        # Bridges that carry the rear fender, and the housing of the rear brake along the top tube.
        k.tube([p(0.300, 0.304, -0.040), p(0.300, 0.304, 0.040)], 0.0055, "paint", sides=6, caps=(False, False))
        k.tube([p(0.215, 0.597, -0.040), p(0.215, 0.597, 0.040)], 0.0050, "paint", sides=6, caps=(False, False))
        a, b = steer(0.500), BB + (SEAT_TOP - BB) * 0.945
        k.tube(spline([a + p(-0.02, -0.022, 0.006), lerp(a, b, 0.3) + p(0, -0.0178, 0.004), lerp(a, b, 0.8) + p(0, -0.0178, 0.004), b + p(-0.022, -0.028, 0.012),
                       p(0.232, 0.622, 0.020)], 12), 0.0026, "black", sides=4)
        self.brake(p(0.222, 0.612), REAR)

    def brake(self, mount, axle):
        """A side-pull caliper around the tire: an arch, two pads on the rim, a bolt."""
        k = self.k
        out = unit(mount - axle)
        along = np.cross(out, RIGHT)
        pad = axle + out * 0.304
        base = axle + out * 0.392 + along * 0.0
        arch = []
        for a in np.linspace(-1, 1, 11):
            x = 0.037 * math.sin(a * math.pi / 2)
            y = 0.392 - 0.075 * (1 - math.cos(a * math.pi / 2)) ** 1.0
            arch.append(axle + out * y + RIGHT * x)
        arch = np.array(arch) + along * 0.022
        k.tube(arch, 0.0048, "alloy", sides=6, squash=1.5, hint=out)
        for side in (-1, 1):
            k.bar(pad + RIGHT * side * 0.0215 + along * 0.004, pad + RIGHT * side * 0.0215 + along * 0.044, 0.010, 0.012, "black", up=out, bevel=0.002)
            k.tube([pad + RIGHT * side * 0.026 + along * 0.022, pad + RIGHT * side * 0.034 + along * 0.022 + out * 0.012], 0.0042, "alloy", sides=6)
        k.lathe([(0, 0), (0.0075, 0), (0.0075, 0.006), (0.004, 0.009), (0, 0.009)], base + along * 0.028, along, "chrome", segs=8)

    # ---------- fenders
    def fender(self, c, a0, a1, segs):
        w, rise, r0, th = 0.0265, 0.0085, 0.3555, 0.0012
        x = np.linspace(-1, 1, self.n(7, 4))
        outer = np.stack([r0 + rise * (1 - np.abs(x) ** 2.4), w * x], 1)
        xi = np.linspace(1, -1, self.n(4, 3))
        inner = np.stack([r0 - th + rise * (1 - np.abs(xi) ** 2.4), (w - 0.0008) * xi], 1)
        pieces = [(outer, 0, 1), (inner, 0.2, 0.8, "paint")]
        if not self.lod:
            pieces = [(outer, 0, 1), ([outer[-1], inner[0]], 0.45, 0.55, "paint"), (inner, 0.2, 0.8, "paint"), ([inner[-1], outer[0]], 0.45, 0.55, "paint")]
        self.k.ring(c, pieces, "fender", segs, a0=a0, a1=a1, close_ends=not self.lod)

    def stays(self, c, side_hub, angles):
        for side in (-1, 1):
            for a in angles:
                q = c + p(0.3545 * math.cos(math.radians(a)), 0.3545 * math.sin(math.radians(a)), side * 0.0262)
                self.k.tube([c + p(0, 0, side * side_hub), q], 0.0021, "chrome", sides=4, caps=(False, False))

    def rear_fender(self):
        k = self.k
        k.bone = "frame"
        self.fender(REAR, -8, 206, self.n(26, 11))
        if self.lod:
            return
        self.stays(REAR, 0.060, (152, 194))
        # Tail lamp: a chrome shell with a red lens on the rear of the fender.
        a = math.radians(163)
        out = p(math.cos(a), math.sin(a))
        c = REAR + out * 0.364
        k.lathe([(0, -0.004), (0.011, -0.004), (0.019, 0.008), (0.0205, 0.018), (0.0190, 0.0200)], c, out, "chrome", segs=14)
        k.disc(c + out * 0.0195, out, 0.0192, "red", segs=14, bulge=0.005, rings=2)

    def front_fender(self):
        k = self.k
        k.bone = "front"
        self.fender(FRONT, 26, 208, self.n(24, 10))
        if self.lod:
            return
        self.stays(FRONT, 0.056, (158, 199))
        # A little rubber flap at the back end.
        a = math.radians(207)
        out, along = p(math.cos(a), math.sin(a)), p(-math.sin(a), math.cos(a))
        k.plate([(-0.018, 0.0), (0.018, 0.0), (0.025, 0.055), (-0.025, 0.055)], FRONT + out * 0.3595, RIGHT, unit(along + out * 0.10), 0.0022, "black")

    # ---------- saddle
    def saddle(self):
        k = self.k
        k.bone = "saddle"
        k.tube([SEAT_TOP + unit(SEAT_TOP - BB) * -0.004, p(0.222, 0.906)], 0.0128, "alloy", sides=self.n(10, 5))
        n = self.n(15, 6)
        m = self.n(13, 5)
        u = np.linspace(0, 1, n)
        ease = np.interp(u, [0, 0.04, 0.18, 0.35, 0.55, 0.75, 0.93, 1.0], [0.058, 0.076, 0.094, 0.080, 0.045, 0.025, 0.020, 0.011])
        top = np.interp(u, [0, 0.06, 0.2, 0.45, 0.7, 0.95, 1.0], [0.976, 0.984, 0.980, 0.968, 0.966, 0.967, 0.958])
        drop = np.interp(u, [0, 0.2, 0.45, 0.7, 0.95, 1.0], [0.030, 0.052, 0.056, 0.044, 0.036, 0.022])
        fore = lerp(0.050, 0.330, u)
        q = np.linspace(-1, 1, m)
        side = np.sign(q) * np.sin(np.abs(q) * math.pi / 2) ** 0.9
        fall = (1 - np.cos(np.abs(q) * math.pi / 2)) ** 1.25
        shell = np.stack([ease[:, None] * side[None, :], np.broadcast_to(fore[:, None], (n, m)), top[:, None] - drop[:, None] * fall[None, :]], axis=2)
        inside = np.stack([np.zeros(n), fore, top - 0.06], 1)
        k.grid(shell, "leather", lerp(0.03, 0.97, (q + 1) / 2)[None, :], u[:, None], ref=inside)
        rim = np.stack([shell[:, 0], shell[:, -1]], axis=1)
        k.grid(rim + p(0, 0.006), "black", np.array([[0.1, 0.9]]), u[:, None], ref=inside + p(0, 0.5))
        for i, d in ((0, -1), (n - 1, 1)):
            k.cap(shell[i], FORE * d, "leather", s=0.05, t=0.05 if d < 0 else 0.95, spread=0.03)
        if self.lod:
            return
        for sgn in (-1, 1):
            k.tube(spline([p(0.306, 0.934, sgn * 0.007), p(0.255, 0.912, sgn * 0.018), p(0.180, 0.908, sgn * 0.022), p(0.105, 0.908, sgn * 0.040), p(0.088, 0.918, sgn * 0.052)], 9),
                   0.0034, "chrome", sides=5)
            # Coil springs under the tail.
            turns, per = 4, 7
            a = np.linspace(0, turns * 2 * math.pi, turns * per + 1)
            coil = np.stack([sgn * 0.052 + 0.0145 * np.cos(a), 0.088 + 0.0145 * np.sin(a), np.linspace(0.884, 0.938, len(a))], 1)
            k.tube(coil, 0.0031, "chrome", sides=3)
            for i in range(3):  # copper rivets along the tail
                j = 1 + i
                s = shell[1, (m - 1) // 2 + sgn * (j * 2 - 1)]
                k.lathe([(0, 0.0022), (0.0035, 0.0012), (0.0046, -0.001)][::-1], s + p(-0.0045, 0.0005), unit(p(-0.55, 0.8)), "brass", segs=6)
        k.bar(p(0.196, 0.905), p(0.244, 0.905), 0.052, 0.018, "steel", up=UP, bevel=0.004)

    # ---------- cranks, chain
    def drivetrain(self):
        k = self.k
        line = 0.045  # sideways position of the chain
        big, small = 0.086, 0.036
        k.bone = "crank"
        segs = self.n(26, 12)
        ring = [(big + 0.002, line - 0.0016), (big + 0.002, line + 0.0016), (0.068, line + 0.0016), (0.068, line - 0.0016)]
        k.ring(BB, [([ring[i], ring[(i + 1) % 4]], 0.1, 0.9) for i in range(4)], "chrome", segs)
        arm = 0.112 - 0.045
        for side in (-1, 1):
            end = BB + p(side * CRANK, 0, side * (arm + 0.003))
            k.tube([BB + p(-side * 0.010, 0, side * (arm - 0.006)), BB + p(side * 0.03, 0, side * (arm - 0.004)), end + p(-side * 0.02, 0), end + p(side * 0.010, 0)],
                   [0.0155, 0.0150, 0.0115, 0.0110], "alloy", sides=self.n(10, 5), squash=0.45, hint=UP)
            if not self.lod:
                k.lathe([(0, 0), (0.0125, 0), (0.0125, 0.006), (0.009, 0.010), (0, 0.010)], BB + p(0, 0, side * (arm - 0.004)), RIGHT * side, "chrome", segs=12)
        k.tube([BB + p(0, 0, -arm + 0.004), BB + p(0, 0, arm - 0.004)], 0.0095, "steel", sides=self.n(10, 5), caps=(False, False))
        if not self.lod:
            for i in range(5):
                a = i / 5 * 2 * math.pi + 0.3
                k.bar(BB + p(0.012 * math.cos(a), 0.012 * math.sin(a), line), BB + p(0.070 * math.cos(a), 0.070 * math.sin(a), line), 0.004, 0.017, "chrome",
                      up=np.cross(p(math.cos(a), math.sin(a)), RIGHT), bevel=0.001)
        for name, side in (("pedalR", 1), ("pedalL", -1)):
            k.bone = name
            c = BB + p(side * CRANK, 0, side * 0.118)
            half = 0.045
            if self.lod:
                k.bar(c - RIGHT * half, c + RIGHT * half, 0.066, 0.020, "black", up=UP)
                continue
            k.tube([BB + p(side * CRANK, 0, side * (arm - 0.004)), c + RIGHT * side * half], 0.0055, "steel", sides=8)
            for sgn in (-1, 1):
                k.bar(c + p(sgn * 0.0215, 0, -half), c + p(sgn * 0.0215, 0, half), 0.023, 0.022, "tread", up=UP, bevel=0.003)
                k.bar(c + p(sgn * 0.0338, 0, -0.026), c + p(sgn * 0.0338, 0, 0.026), 0.0024, 0.012, "amber", up=UP)
                k.bar(c + p(-0.033, 0, sgn * half), c + p(0.033, 0, sgn * half), 0.004, 0.018, "steel", up=UP, bevel=0.001)
        k.bone = "wheelR"
        k.lathe([(0.018, line - 0.0016), (small + 0.002, line - 0.0016), (small + 0.002, line + 0.0016), (0.018, line + 0.0016)], REAR, RIGHT, "steel", segs=self.n(16, 8))
        k.bone = "frame"
        # The chain: around the front of the chainring, over to the sprocket and back. External tangents touch at these angles.
        d = REAR - BB
        psi = math.atan2(d[2], d[1])
        phi = math.acos((big - small) / float(np.hypot(d[1], d[2])))
        t0, t1 = psi - phi, psi + phi
        loop = [BB + p(big * math.cos(a), big * math.sin(a), line) for a in np.linspace(t1 - 2 * math.pi, t0, 40)]
        loop += [REAR + p(small * math.cos(a), small * math.sin(a), line) for a in np.linspace(t0, t1, 20)]
        loop = np.array(loop + [loop[0]])
        rows = self.n(int(round(arc_length(loop)[-1] / 0.0254)), 14)
        s = np.linspace(0, arc_length(loop)[-1], rows + 1)
        at = arc_length(loop)
        path = np.stack([np.interp(s, at, loop[:, i]) for i in range(3)], 1)
        self.chain(path)
        # Guard over the upper run.
        edge = [BB + p(0.112 * math.cos(a), 0.112 * math.sin(a)) for a in np.radians(np.linspace(-38, 92, self.n(14, 6)))]
        edge += [REAR + p(0.052 * math.cos(a), 0.052 * math.sin(a)) for a in np.radians(np.linspace(96, 176, self.n(6, 3)))]
        edge = np.array(edge)
        t = np.gradient(edge, axis=0)
        inward = unit(np.cross(t, RIGHT))
        if np.dot(inward[0], BB - edge[0]) < 0:
            inward = -inward
        deep = np.interp(np.arange(len(edge)), [0, 4, len(edge) - 6, len(edge) - 1], [0.022, 0.040, 0.034, 0.024])[:, None] if not self.lod else 0.036
        outer = edge + RIGHT * 0.0550
        lip = edge + RIGHT * 0.0400
        tuck = edge + inward * deep + RIGHT * 0.0550
        th = 0.0012
        strips = [(lip, outer, 0.45, 0.55, "paint"), (outer, tuck, 0.0, 1.0, "fender"), (tuck, tuck - RIGHT * th, 0.45, 0.55, "paint"),
                  (tuck - RIGHT * th, edge + inward * th + RIGHT * (0.0550 - th), 0.2, 0.8, "paint"), (edge + inward * th + RIGHT * (0.0550 - th), lip + inward * th, 0.2, 0.4, "paint")]
        if self.lod:
            strips = [strips[0], strips[1], (tuck - RIGHT * th, lip, 0.2, 0.8, "paint")]
        middle = edge + inward * 0.012 + RIGHT * 0.052
        for i, (a, b, u0, u1, region) in enumerate(strips):
            flip = None
            ref = middle
            if i in (3, 4):  # inner faces look at the bike
                ref = 2 * (a + b) / 2 - middle if i == 4 else middle
            self.k.grid(np.stack([a, b], 1), region, np.array([[0.5, 0.5]]) if region == "fender" else np.array([[u0, u1]]),
                        np.array([[0.94, 0.06]]) if region == "fender" else np.linspace(0, 1, len(edge))[:, None], ref=ref, flip=flip)

    def chain(self, path):
        """Closed loop with a flat section, one texture tile (two links) per step, mirrored from step to step."""
        n = len(path) - 1
        q = path[:n]
        t = unit(np.roll(q, -1, 0) - np.roll(q, 1, 0))
        out = np.cross(t, RIGHT)
        w, h = 0.0040, 0.0046
        corners = [(w, -h), (w, h), (-w, h), (-w, -h)]
        for i in (3, 0, 1):  # nobody sees the side that faces the wheel
            a, b = corners[i], corners[(i + 1) % 4]
            strip = np.stack([q + RIGHT * a[0] + out * a[1], q + RIGHT * b[0] + out * b[1]], 1)
            strip = np.concatenate([strip, strip[:1]], 0)
            ref = np.concatenate([q, q[:1]], 0)
            self.k.grid(strip, "chain", np.array([[0.05, 0.95]]), (np.arange(n + 1) % 2).astype(float)[:, None], ref=ref)

    def kickstand(self):
        k = self.k
        k.bone = "frame"
        if not self.lod:
            k.bar(p(0.402, 0.283, -0.020), p(0.392, 0.262, -0.052), 0.024, 0.018, "steel", up=FORE, bevel=0.003)
        k.bone = "kickstand"
        foot = KICK + KICK_IN * KICK_LEN
        bow = unit(np.cross(KICK_IN, RIGHT))
        path = spline([KICK, KICK + KICK_IN * KICK_LEN * 0.45 + RIGHT * 0.006, foot - KICK_IN * 0.02 + RIGHT * 0.001, foot], self.n(9, 3))
        k.tube(path, 0.0062, "alloy", sides=self.n(8, 4))
        if not self.lod:
            k.tube([foot - KICK_IN * 0.030, foot + KICK_IN * 0.0], 0.0085, "black", sides=8)
            k.lathe([(0, -0.012), (0.011, -0.012), (0.011, 0.012), (0, 0.012)], KICK, np.cross(KICK_IN, bow), "steel", segs=10)

    # ---------- fork, stem, bars
    def fork(self):
        k = self.k
        k.bone = "front"
        for side in (-1, 1):
            blade = spline([steer(0.374) + RIGHT * side * 0.036, steer(0.30) + RIGHT * side * 0.0415, steer(0.17) + RIGHT * side * 0.0455,
                            steer(0.075) + p(0.010, 0.003, side * 0.0485), FRONT + p(-0.002, 0.004, side * 0.0515)], self.n(11, 5))
            k.tube(blade, np.interp(np.linspace(0, 1, len(blade)), [0, 0.5, 1], [0.0128, 0.0112, 0.0078]), "paint", sides=self.n(8, 5))
            if not self.lod:
                k.plate([(-0.012, -0.012), (0.012, -0.012), (0.014, 0.010), (-0.008, 0.016)], FRONT + RIGHT * side * 0.0515, FORE, UP, 0.0055, "alloy")
                k.lathe([(0, 0), (0.0105, 0), (0.0105, 0.004), (0.0085, 0.010), (0.0045, 0.013), (0, 0.013)], FRONT + RIGHT * side * 0.054, RIGHT * side, "chrome", segs=8)
        x = np.linspace(-1, 1, self.n(7, 3))
        crown = np.array([steer(0.374 + 0.006 * (1 - v * v)) + RIGHT * 0.0395 * v for v in x])
        k.tube(crown, 0.0142, "alloy", sides=self.n(8, 5), squash=1.15, hint=STEER)
        if not self.lod:
            self.brake(steer(0.40), FRONT)

    def stem(self):
        k = self.k
        k.bone = "front"
        clamp = p(0.842, 1.030)
        path = spline([steer(0.52), steer(0.62), steer(0.685), p(0.7735, 0.992), p(0.787, 1.016), p(0.812, 1.028), clamp], self.n(16, 7))
        k.tube(path, np.interp(np.linspace(0, 1, len(path)), [0, 0.35, 0.36, 0.7, 1], [0.0112, 0.0112, 0.0118, 0.0135, 0.0150]), "alloy", sides=self.n(10, 5))
        if not self.lod:
            k.lathe([(0.011, 0.529), (0.0185, 0.529), (0.0195, 0.533), (0.0195, 0.545), (0.0175, 0.549), (0.011, 0.549)], steer(0), STEER, "chrome", segs=8)
            k.lathe([(0, -0.0235), (0.0165, -0.0235), (0.0190, -0.020), (0.0190, 0.020), (0.0165, 0.0235), (0, 0.0235)], clamp, RIGHT, "alloy", segs=16)
            k.lathe([(0, 0), (0.0055, 0), (0.0055, 0.008), (0.003, 0.010), (0, 0.010)], clamp + p(0.008, -0.019), unit(p(0.2, -1)), "chrome", segs=6)
        bar = spline(mirrored(BAR), self.n(41, 13))
        k.tube(bar, 0.0111, "alloy", sides=self.n(10, 5))
        # Grips on the last 13 cm, a little fatter in the palm.
        for side in (-1, 1):
            s = np.linspace(BARS.length - 0.130, BARS.length + 0.001, self.n(9, 3))
            path = np.array([BARS.at(v, side)[0] for v in s])
            path[-1] = BARS.at(BARS.length, side)[0] + BARS.at(BARS.length, side)[1] * 0.002
            fat = np.interp(np.linspace(0, 1, len(s)), [0, 0.06, 0.45, 0.85, 0.95, 1.0], [0.0163, 0.0158, 0.0172, 0.0160, 0.0168, 0.0150])
            k.tube(path, fat, "grip", sides=self.n(12, 6), hint=UP, caps=(True, False))
            tip, g = BARS.at(BARS.length, side)
            k.lathe([(0.0150, 0.0018), (0.0135, 0.0060), (0.0070, 0.0080), (0, 0.0082)], tip, g, "black", segs=self.n(14, 6))

    def levers(self):
        if self.lod:
            return
        k = self.k
        for name, side in (("leverL", -1), ("leverR", 1)):
            c, g, d = lever_frame(side)
            up = np.cross(g, d) * -side
            pivot = lever_pivot(side)
            k.bone = "front"
            k.lathe([(0.0108, -0.008), (0.0165, -0.008), (0.0172, -0.005), (0.0172, 0.005), (0.0165, 0.008), (0.0108, 0.008)], c, g, "black", segs=12)
            k.tube([c + d * 0.012 - g * 0.002, pivot - g * 0.006, pivot + d * 0.004 - g * 0.020], [0.0088, 0.0085, 0.0062], "black", sides=8, hint=up)
            k.lathe([(0, -0.0085), (0.0040, -0.0085), (0.0040, 0.0085), (0, 0.0085)], pivot, up, "chrome", segs=6)
            k.bone = name
            blade = spline([pivot - g * 0.004, pivot + g * 0.014 + d * 0.012, pivot + g * 0.045 + d * 0.019, pivot + g * 0.082 + d * 0.014, pivot + g * 0.104 + d * 0.017], 11)
            k.tube(blade, np.interp(np.linspace(0, 1, 11), [0, 0.15, 0.6, 0.9, 1.0], [0.0062, 0.0066, 0.0064, 0.0056, 0.0062]), "alloy", sides=6, squash=0.52, hint=up)
            tip = pivot + g * 0.105 + d * 0.017
            k.lathe([(0.0062 * math.sin(a), -0.0062 * math.cos(a)) for a in np.linspace(0, math.pi, 5)], tip, g, "alloy", segs=7)

    # ---------- what sits on the bars
    def lamp(self):
        k = self.k
        k.bone = "front"
        c = p(0.944, 0.936)
        axis = unit(p(1.0, -0.05))
        r = 0.044
        shell = [(0, -0.070), (0.010, -0.0685), (0.022, -0.062), (0.033, -0.048), (0.040, -0.030), (0.0435, -0.010), (0.0445, 0.004)]
        if self.lod:
            k.lathe([shell[0], shell[3], shell[6], (r, 0.012)], c, axis, "chrome", segs=8)
            k.disc(c + axis * 0.012, axis, r, "lens", segs=8, bulge=0.004)
            return
        k.lathe(shell, c, axis, "paint", segs=18)
        k.lathe([(0.0445, 0.003), (0.0475, 0.004), (0.0480, 0.010), (0.0462, 0.015), (0.0430, 0.0155), (0.0420, 0.012)], c, axis, "chrome", segs=18)
        k.disc(c + axis * 0.0125, axis, 0.0425, "lens", segs=18, bulge=0.006, rings=2)
        # A bracket from the headset to the lamp.
        k.tube(spline([steer(0.538) + p(0.012, 0.0), p(0.880, 0.838), p(0.915, 0.858), p(0.928, 0.892)], 9), 0.0062, "steel", sides=6, squash=0.55, hint=UP)
        k.lathe([(0, -0.008), (0.009, -0.008), (0.009, 0.008), (0, 0.008)], p(0.929, 0.894), RIGHT, "chrome", segs=8)

    def speedometer(self):
        k = self.k
        k.bone = "front"
        if self.lod:
            k.lathe([(0, -0.030), (0.031, -0.024), (0.031, 0.003)], DIAL, DIAL_N, "black", segs=8)
            k.disc(DIAL + DIAL_N * 0.003, DIAL_N, 0.031, "dial", segs=8, hint=UP)
            return
        k.lathe([(0, -0.034), (0.016, -0.033), (0.026, -0.026), (0.0308, -0.014), (0.0318, 0.000)], DIAL, DIAL_N, "black", segs=20)
        k.lathe([(0.0318, -0.001), (0.0338, 0.000), (0.0342, 0.004), (0.0326, 0.0072), (0.0302, 0.0068), (0.0300, 0.000)], DIAL, DIAL_N, "chrome", segs=20)
        k.disc(DIAL + DIAL_N * 0.0008, DIAL_N, 0.0302, "dial", segs=20, hint=UP)
        k.tube([DIAL - DIAL_N * 0.030, p(0.842, 1.036)], 0.0075, "steel", sides=8)
        # The needle points at 0; it lies just above the face.
        k.bone = "needle"
        top, _ = basis(DIAL_N, UP)
        right = np.cross(top, DIAL_N)
        a = looks.dial_angle(0)
        out = right * math.sin(a) + top * math.cos(a)
        across = np.cross(out, DIAL_N)
        c = DIAL + DIAL_N * 0.0032
        k.plate([(-0.0065, -0.0010), (0.0235, -0.00035), (0.0235, 0.00035), (-0.0065, 0.0010)], c, out, across, 0.0007, "needle")
        k.lathe([(0.0042, -0.0010), (0.0038, 0.0016), (0, 0.0022)], c, DIAL_N, "black", segs=10)

    def bell(self):
        if self.lod:
            return
        k = self.k
        k.bone = "front"
        c, g = BARS.at(LEVER_S - 0.047, -1)
        up = p(-0.30, 0.95)
        up = unit(up - np.dot(up, g) * g)
        k.lathe([(0.0108, -0.006), (0.0145, -0.006), (0.0145, 0.006), (0.0108, 0.006)], c, g, "chrome", segs=12)
        k.tube([c + up * 0.012, c + up * 0.021], 0.0060, "chrome", sides=8)
        o = c + up * 0.019
        dome = [(0.0225, 0.0025), (0.0262, 0.0000), (0.0268, 0.0030)] + [(0.0262 * math.cos(a), 0.0040 + 0.0170 * math.sin(a)) for a in np.linspace(0.12, math.pi / 2 - 0.16, 6)]
        k.lathe(dome + [(0, 0.0212)], o, up, "brass", segs=16, crease=50)
        k.lathe([(0.0045, 0.0205), (0.0045, 0.0230), (0.0030, 0.0245), (0, 0.0248)], o, up, "chrome", segs=8)
        side = unit(np.cross(up, g))
        if side[1] > 0:
            side = -side  # the thumb lever is on the rider's side
        k.tube(spline([o + up * 0.003 + side * 0.012, o + up * 0.002 + side * 0.028, o + up * 0.004 + side * 0.037 + g * 0.006], 5), [0.0028, 0.0028, 0.0030, 0.0040, 0.0036], "chrome", sides=6, squash=0.6, hint=up)

    def cables(self):
        if self.lod:
            return
        k = self.k
        k.bone = "front"
        ends = {}
        for side in (-1, 1):
            _, g, d = lever_frame(side)
            q = lever_pivot(side) + d * 0.004 - g * 0.020
            ends[side] = (q, g)
        q, g = ends[-1]
        out = unit(steer(0.40) - FRONT)
        stop = FRONT + out * 0.386 + np.cross(out, RIGHT) * 0.024 + RIGHT * 0.030
        k.tube(spline([q + g * 0.004, q - g * 0.045 + p(0.010, 0.002), p(0.945, 1.105, -0.085), p(0.966, 1.020, -0.014), p(0.985, 0.900, 0.052), p(0.958, 0.790, 0.052),
                       stop + p(0.006, 0.030, 0.008), stop], 28), 0.0026, "black", sides=4)
        k.tube([stop, stop - out * 0.022 - RIGHT * 0.004], [0.0040, 0.0034], "chrome", sides=6)
        q, g = ends[1]
        k.tube(spline([q + g * 0.004, q - g * 0.045 + p(0.008, 0.000), p(0.930, 1.090, 0.080), p(0.928, 1.000, 0.026), p(0.886, 0.880, 0.026), p(0.846, 0.795, 0.024), p(0.826, 0.772, 0.012)], 24),
               0.0026, "black", sides=4)


# --------------------------------------------------------------------------------------------- into Blender
def material(files):
    mat = mats.pbr("bike", base=files["base"], normal=files["normal"], orm=files["orm"])
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    glow = nt.nodes.new("ShaderNodeTexImage")
    glow.image = mats.image(files["glow"], "sRGB")
    nt.links.new(glow.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def show_occlusion(mat):
    """After the export: multiply the colour with the baked occlusion, as the game does."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    base = bsdf.inputs["Base Color"].links[0].from_socket
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color"
    mixer = nt.nodes.new("ShaderNodeVectorMath")
    mixer.operation = "MULTIPLY"
    nt.links.new(base, mixer.inputs[0])
    nt.links.new(col.outputs["Color"], mixer.inputs[1])
    nt.links.new(mixer.outputs["Vector"], bsdf.inputs["Base Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.0


SPIN = {"wheelF": "wheelF", "spokesF": "wheelF", "wheelR": "wheelR", "spokesR": "wheelR", "crank": "crank", "pedalL": "pedalL", "pedalR": "pedalR"}


def bake_occlusion(me, names):
    """Parts that turn only see themselves, so nothing painted dark in one position is wrong in another."""
    group = [SPIN.get(b, "still") for b in names]
    co = np.array([v.co for v in me.vertices])
    nr = np.array([v.normal for v in me.vertices])
    polys = [tuple(f.vertices) for f in me.polygons]
    out = np.ones(len(co))
    for g in sorted(set(group)):
        thin = {"spokesF", "spokesR"}
        if g == "still":
            see = [f for f in polys if group[f[0]] == "still" or (names[f[0]] in ("wheelF", "wheelR"))]
        else:
            see = [f for f in polys if group[f[0]] == g and names[f[0]] not in thin]
        tree = BVHTree.FromPolygons([tuple(v) for v in co], see, all_triangles=False)
        idx = [i for i in range(len(co)) if group[i] == g and names[i] not in thin]
        out[idx] = occlusion(co[idx], nr[idx], tree, reach=0.09 if g == "still" else 0.05, rays=36)
    return 0.30 + 0.70 * out ** 1.1


def to_objects(kit, name, mat, coll):
    verts, faces, uvs, names = kit.arrays()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uv = me.uv_layers.new(name="UVMap")
    flat = [c for f in uvs for q in f for c in q]
    uv.data.foreach_set("uv", flat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    thin = [i for i, f in enumerate(me.polygons) if f.area < 1e-11]
    if thin:
        raise RuntimeError("%s: %d degenerate faces, first at %s" % (name, len(thin), tuple(me.polygons[thin[0]].center)))
    ao = bake_occlusion(me, names)
    col = me.color_attributes.new("Color", "BYTE_COLOR", "POINT")
    # BYTE_COLOR stores sRGB bytes of linear values; glTF colours are linear, and so is the multiplication.
    col.data.foreach_set("color", [c for a in ao for c in (a, a, a, 1.0)])
    me.color_attributes.active_color = col
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)

    arm = bpy.data.armatures.new(name + "_rig")
    rig = bpy.data.objects.new(name + "_rig", arm)
    coll.objects.link(rig)
    scene.select_only(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for b, (parent, head, axis) in bones().items():
        e = arm.edit_bones.new(b)
        e.head = tuple(head)
        e.tail = tuple(np.asarray(head) + unit(axis) * 0.08)
        e.roll = 0.0
        e.use_connect = False
        if parent:
            e.parent = made[parent]
        made[b] = e
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in bones():
        idx = [i for i, n in enumerate(names) if n == b]
        ob.vertex_groups.new(name=b).add(idx, 1.0, "REPLACE")
    ob.parent = rig
    ob.modifiers.new("rig", "ARMATURE").object = rig
    # Numbers the game reads from the file instead of keeping a copy. On the rig: the exporter drops those on bones.
    rig["restLean"] = REST_LEAN
    rig["kickstandOpen"] = math.acos(float(np.dot(KICK_IN, KICK_OUT)))
    rig["needleSweep"] = math.radians(looks.DIAL_SWEEP)
    rig["needleMph"] = float(looks.DIAL_MPH)
    return ob, rig


def write_textures(images, folder, scale):
    """scale: how much smaller than the painted atlas (1 for the colour of the full model)."""
    base, normal, orm, glow = images

    def shrink(a, n):
        h, w = a.shape[:2]
        return a if n == 1 else a.reshape(h // n, n, w // n, n, 3).mean(axis=(1, 3))

    out = {}
    for key, img, extra in (("base", base, 1), ("normal", normal, 1), ("orm", orm, 2), ("glow", glow, 4)):
        small = shrink(img, scale * extra)
        if key == "normal":
            small = unit(small * 2 - 1) * 0.5 + 0.5
        out[key] = texgen.write_png(os.path.join(folder, "bike%s_%s.png" % ("" if scale == 1 else "_lod1", key)), small)
    return out


def main():
    sc = scene.reset()
    atlas = Atlas(1024, 512)
    looks.fill(atlas)
    images = atlas.build(texgen)
    log("atlas painted")
    made = []
    for lod, name in ((0, "bike"), (1, "bike_lod1")):
        mat = material(write_textures(images, TEX, 1 + lod))
        mat.name = name
        bike = Bike(atlas, lod)
        coll = scene.collection(name)
        ob, rig = to_objects(bike.k, name, mat, coll)
        tally = bike.k.tally
        log("%s: %d triangles  %s" % (name, sum(tally.values()), "  ".join("%s %d" % kv for kv in tally.items())))
        path = os.path.join(OUT, name + ".glb")
        gltf.export_glb(path, [rig, ob], image_quality=88,
                        extra={"export_skins": True, "export_vertex_color": "ACTIVE", "export_extras": True, "export_def_bones": False,
                               "export_all_influences": False, "export_influence_nb": 4})
        rep = gltf.inspect(path)
        print(gltf.summary(rep))
        gltf.check_bbox(rep, gltf.expected_game_bbox([ob]), tol=0.01)
        made.append((ob, rig, mat))
    for _, _, mat in made:
        show_occlusion(mat)
    made[1][1].location.x = 1.2  # side by side in the .blend
    size = scene.save_blend(os.path.join(HERE, "bike.blend"))
    log("saved bike.blend, %.2f MB" % (size / 1e6))

    if "--preview" in ARGS:
        preview(made)
    return sc


def preview(made):
    made[1][1].hide_render = made[1][0].hide_render = True
    render.sky(sun_elevation=42, sun_azimuth=230)
    render.ground(size=60, color="#a9a49a", roughness=0.95)
    eye = p(-0.08, 1.58)
    cams = {
        "right_side": render.camera("right_side", tuple(p(0.52, 0.80, 3.1)), tuple(p(0.52, 0.60)), lens=46),
        "front_left": render.camera("front_left", tuple(p(2.3, 1.15, -1.7)), tuple(p(0.55, 0.60)), lens=44),
        "rear_right": render.camera("rear_right", tuple(p(-1.35, 1.25, 1.6)), tuple(p(0.50, 0.60)), lens=40),
        "crank_side": render.camera("crank_side", tuple(p(0.75, 0.42, 1.05)), tuple(p(0.40, 0.33)), lens=50),
        "fork_close": render.camera("fork_close", tuple(p(1.75, 0.95, -0.65)), tuple(p(0.92, 0.75)), lens=50),
        "bars": render.camera("bars", tuple(p(0.02, 1.52, 0.30)), tuple(p(0.82, 1.08, 0.0)), lens=48),
        "rider_level": render.camera("rider_level", tuple(eye), tuple(eye + FORE), lens=15.9),
        "rider_down": render.camera("rider_down", tuple(eye), tuple(eye + p(1.0, -0.85)), lens=15.9),
    }
    for cam in cams.values():
        cam.data.clip_start = 0.02
    only = [a for a in ARGS if a in cams]
    if only:
        cams = {n: c for n, c in cams.items() if n in only}
    files, labels = render.stills(paths.scratch("ride", ""), cams, prefix="bike_model_", size=(960, 540), samples=28)
    render.sheet(files, paths.scratch("ride", "bike_model_sheet.jpg"), labels=labels, cols=2)


main()
