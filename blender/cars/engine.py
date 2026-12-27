"""What lies under the hood: one engine bay for all cars with an engine in front, one for the engine in the middle. Drawn
twice from the same list of shapes: fine for the picture, coarse for the game. As a script it bakes the picture:

    node tools/blender.mjs --atlas --gpu blender/cars/engine.py        -> .tmp/cars/engine/<kind>.png

Axes of a bay: l away from whoever looks in, x to the side, h up; 0.80 x 1.10 x 0.42 m, then fitted to each car (hood.py).
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import kit  # noqa: E402
from mesh import box, join, lathe, tube  # noqa: E402

LONG, WIDE, HIGH = 0.80, 1.10, 0.42
KINDS = ("front", "middle")
TILT = np.radians(34)          # the picture is taken from above and in front, as one looks in
UP = LONG * np.cos(TILT) + HIGH * np.sin(TILT)
# linear color, how rough
INK = {"black": ((0.012, 0.012, 0.013), 0.55), "dark": ((0.030, 0.030, 0.032), 0.6), "cast": ((0.30, 0.30, 0.295), 0.5), "steel": ((0.42, 0.42, 0.41), 0.35), "red": ((0.42, 0.018, 0.014), 0.45), "blue": ((0.02, 0.09, 0.36), 0.5),
       "white": ((0.62, 0.61, 0.55), 0.5), "yellow": ((0.75, 0.48, 0.03), 0.5), "foil": ((0.55, 0.54, 0.50), 0.4), "copper": ((0.45, 0.18, 0.07), 0.45), "rust": ((0.12, 0.055, 0.03), 0.85), "orange": ((0.70, 0.16, 0.02), 0.5)}


def lean(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def uv(P, kind):
    """Where a corner lies in the picture of the two bays: the front one is the upper half."""
    y = (P[:, 0] * np.cos(TILT) + P[:, 2] * np.sin(TILT)) / UP                  # 0 at the near edge
    x = 0.5 - P[:, 1] / WIDE                                                   # +y is at the left of whoever looks in from the front
    return np.stack([np.clip(x, 0.004, 0.996), KINDS.index(kind) * 0.5 + 0.5 * np.clip(1 - y, 0.008, 0.992)], -1)


def shapes(kind, fine):
    """[(shape, ink)]. fine: with the small things that only the picture shows."""
    out = []
    n = (lambda a, b: a) if fine else (lambda a, b: b)

    def block(ink, c, s, r=0.012, turn=None, small=False):
        if fine or not small:
            out.append((box(c, s, r if fine else 0.0005, "decal", n(3, 0), turn), ink))

    def hose(ink, pts, r, small=False, k=0):
        if fine or not small:
            out.append((tube(kit.spline(pts, n(28, k or 5)), r, "decal", n(14, 5), cap=fine), ink))

    def can(ink, c, r, h, small=False, axis="z", k=0):
        if fine or not small:
            p = lathe([(0.0, h), (r - n(0.006, 0.0005), h), (r, h - n(0.006, 0.0005)), (r, 0.0)], n(36, k or 8), "decal", axis="y" if axis == "x" else axis)
            if axis == "x":                                                     # its closed end toward whoever looks in
                p = p.moved(turn=[[0, -1, 0], [1, 0, 0], [0, 0, 1]])
            out.append((p.moved(by=c), ink))

    def bolts(c, r, m=6, ink="steel"):
        for a in np.arange(m) * 2 * np.pi / m:
            can(ink, (c[0] + r * np.cos(a), c[1] + r * np.sin(a), c[2]), 0.007, 0.007, True)
    if kind == "front":
        # radiator and its fans, the beam over it
        block("dark", (0.035, 0, 0.20), (0.05, 0.86, 0.36))
        block("black", (0.030, 0, 0.392), (0.085, 1.02, 0.030), 0.006)
        block("black", (0.085, -0.17, 0.20), (0.055, 0.34, 0.34), 0.02)
        block("black", (0.085, 0.19, 0.20), (0.055, 0.34, 0.34), 0.02)
        can("steel", (0.060, 0.30, 0.395), 0.026, 0.022)
        block("yellow", (0.030, -0.27, 0.4085), (0.040, 0.13, 0.002), 0.0005, small=True)
        for y in np.linspace(-0.45, 0.45, 7):
            can("steel", (0.030, y, 0.407), 0.007, 0.006, True)
        # the engine: block, head, a red cover with ribs, four coils, oil cap
        block("cast", (0.420, 0.010, 0.150), (0.440, 0.280, 0.300), 0.02)
        block("cast", (0.420, 0.010, 0.315), (0.430, 0.210, 0.050), 0.01)
        block("red", (0.420, 0.010, 0.360), (0.415, 0.170, 0.055), 0.022)
        for y in (-0.052, -0.030, 0.050, 0.072):
            block("red", (0.420, y, 0.390), (0.36, 0.008, 0.012), 0.003, small=True)
        for a in np.linspace(0.285, 0.555, 4):
            block("black", (a, 0.010, 0.395), (0.042, 0.036, 0.030), 0.006, small=True)
            hose("dark", [(a, 0.018, 0.405), (a + 0.012, 0.052, 0.412), (a + 0.03, 0.090, 0.380)], 0.005, True)
        can("black", (0.250, -0.045, 0.385), 0.024, 0.020)
        for y in (-0.072, 0.092):
            for a in np.linspace(0.23, 0.61, 6):
                can("steel", (a, y, 0.383), 0.006, 0.008, True)
        # belt and pulleys at the front of it
        for y, z, r in ((0.010, 0.14, 0.070), (0.110, 0.25, 0.044), (-0.105, 0.25, 0.050)):
            can("steel", (0.196, y, z), r, 0.022, axis="x")
        block("black", (0.186, 0.004, 0.262), (0.018, 0.27, 0.010), 0.003, small=True)
        can("foil", (0.215, -0.170, 0.255), 0.062, 0.120, axis="x")                 # alternator
        # intake at the left: plenum, four runners, throttle, a long pipe to the filter box
        hose("cast", [(0.230, 0.300, 0.330), (0.420, 0.305, 0.335), (0.610, 0.300, 0.330)], 0.052, k=3)
        for a in np.linspace(0.265, 0.565, 4):
            hose("cast", [(a, 0.290, 0.350), (a, 0.200, 0.372), (a, 0.110, 0.330)], 0.026, k=3)
        can("steel", (0.180, 0.300, 0.330), 0.040, 0.050, axis="x")
        hose("black", [(0.185, 0.300, 0.330), (0.135, 0.315, 0.345), (0.130, 0.400, 0.350), (0.175, 0.450, 0.330)], 0.040)
        block("black", (0.285, 0.450, 0.260), (0.220, 0.170, 0.210), 0.02)
        block("dark", (0.285, 0.450, 0.372), (0.200, 0.150, 0.016), 0.006, small=True)
        for s in (-1, 1):
            block("steel", (0.285, 0.450 + s * 0.086, 0.350), (0.030, 0.008, 0.040), 0.003, small=True)
        # exhaust at the right under a dented shield, turbo with its glowing-brown housing
        block("foil", (0.430, -0.170, 0.285), (0.330, 0.110, 0.120), 0.03)
        for a in np.linspace(0.31, 0.55, 5):
            block("foil", (a, -0.180, 0.347), (0.012, 0.090, 0.010), 0.004, small=True)
        can("rust", (0.300, -0.285, 0.270), 0.062, 0.070, axis="x")
        can("cast", (0.240, -0.285, 0.270), 0.056, 0.055, axis="x")
        hose("steel", [(0.245, -0.285, 0.285), (0.170, -0.300, 0.300), (0.130, -0.380, 0.260), (0.120, -0.440, 0.180)], 0.030)
        # battery, fuse box, bottles
        block("black", (0.300, -0.455, 0.250), (0.180, 0.150, 0.200), 0.010)
        block("dark", (0.300, -0.455, 0.356), (0.180, 0.150, 0.014), 0.004, small=True)
        block("yellow", (0.300, -0.455, 0.364), (0.090, 0.140, 0.002), 0.0005, small=True)
        for a, ink in ((0.235, "red"), (0.365, "black")):
            block(ink, (a, -0.410, 0.372), (0.034, 0.040, 0.022), 0.006, small=True)
        hose("red", [(0.235, -0.410, 0.380), (0.215, -0.330, 0.372), (0.300, -0.250, 0.352), (0.480, -0.245, 0.345)], 0.008, True)
        block("black", (0.700, -0.360, 0.330), (0.120, 0.200, 0.085), 0.012)
        block("white", (0.700, -0.360, 0.373), (0.080, 0.130, 0.002), 0.0005, small=True)
        block("white", (0.690, 0.390, 0.290), (0.120, 0.160, 0.160), 0.03)
        can("blue", (0.690, 0.390, 0.365), 0.026, 0.024)
        block("white", (0.735, 0.130, 0.340), (0.080, 0.110, 0.070), 0.02)
        can("yellow", (0.735, 0.130, 0.372), 0.022, 0.018)
        # strut towers and the bar between them
        for s in (-1, 1):
            can("dark", (0.520, s * 0.475, 0.250), 0.078, 0.080)
            can("steel", (0.520, s * 0.475, 0.330), 0.040, 0.012, True)
            bolts((0.520, s * 0.475, 0.330), 0.056, 3)
        hose("red", [(0.520, -0.470, 0.350), (0.560, -0.30, 0.408), (0.600, 0.0, 0.412), (0.560, 0.30, 0.408), (0.520, 0.470, 0.350)], 0.013)
        # hoses and wires
        hose("black", [(0.070, -0.330, 0.360), (0.150, -0.260, 0.380), (0.210, -0.110, 0.372), (0.235, -0.070, 0.330)], 0.020)
        hose("black", [(0.690, 0.330, 0.330), (0.640, 0.200, 0.352), (0.630, 0.080, 0.340)], 0.012, True)
        hose("dark", [(0.640, -0.300, 0.350), (0.655, -0.10, 0.365), (0.655, 0.12, 0.360), (0.640, 0.30, 0.345)], 0.011, True)
        hose("dark", [(0.640, 0.10, 0.360), (0.50, 0.105, 0.392), (0.30, 0.105, 0.392), (0.22, 0.12, 0.34)], 0.009, True)
        hose("orange", [(0.735, 0.090, 0.340), (0.690, 0.030, 0.360), (0.640, -0.040, 0.300)], 0.006, True)
        for s in (-0.02, 0.0, 0.02):
            hose("steel", [(0.760, -0.10 + s, 0.300), (0.700, -0.16 + s, 0.310), (0.62, -0.42 + s, 0.300), (0.40, -0.535 + 0.3 * s, 0.290)], 0.0035, True)
        block("dark", (0.785, 0, 0.260), (0.020, 1.06, 0.24), 0.005)
        block("foil", (0.772, 0.0, 0.250), (0.008, 0.46, 0.16), 0.004, small=True)
    else:
        # a wide engine seen from behind: two red covers leaning out, a plenum between them, eight trumpets
        block("cast", (0.420, 0, 0.140), (0.520, 0.420, 0.270), 0.03)
        for s in (-1, 1):
            block("red", (0.420, s * 0.215, 0.300), (0.480, 0.150, 0.070), 0.022, lean(-s * 24))
            for k in (-0.03, 0.0, 0.03):
                block("red", (0.420, s * (0.222 + k), 0.340 - 0.42 * k), (0.42, 0.008, 0.012), 0.003, lean(-s * 24), True)
            for a in np.linspace(0.22, 0.62, 5):
                can("steel", (a, s * 0.145, 0.345), 0.007, 0.008, True)
                can("steel", (a, s * 0.292, 0.275), 0.007, 0.008, True)
            for a in np.linspace(0.27, 0.57, 4):
                hose("cast", [(a, s * 0.060, 0.350), (a, s * 0.115, 0.362), (a, s * 0.160, 0.320)], 0.024, k=3)
                hose("dark", [(a + 0.03, s * 0.100, 0.372), (a + 0.035, s * 0.190, 0.360), (a + 0.02, s * 0.240, 0.330)], 0.0045, True)
            # exhaust: four pipes into one, a can across the tail
            for a in np.linspace(0.27, 0.57, 4):
                hose("copper", [(a, s * 0.290, 0.240), (a - 0.02, s * 0.345, 0.225), (a - 0.08, s * 0.360, 0.180)], 0.020, k=3)
            hose("foil", [(0.470, s * 0.365, 0.180), (0.300, s * 0.370, 0.170), (0.180, s * 0.330, 0.170), (0.120, s * 0.240, 0.180)], 0.034)
            can("steel", (0.140, s * 0.430, 0.210), 0.052, 0.030, axis="x")
            # towers, filter boxes
            can("dark", (0.420, s * 0.480, 0.250), 0.066, 0.090)
            can("steel", (0.420, s * 0.480, 0.340), 0.034, 0.012, True)
            block("black", (0.665, s * 0.400, 0.270), (0.180, 0.200, 0.180), 0.025)
            block("steel", (0.600, s * 0.400, 0.362), (0.012, 0.060, 0.010), 0.003, small=True)
            hose("black", [(0.660, s * 0.330, 0.330), (0.670, s * 0.200, 0.372), (0.640, s * 0.060, 0.365)], 0.036)
        block("dark", (0.420, 0, 0.372), (0.420, 0.130, 0.070), 0.030)
        block("steel", (0.420, 0, 0.4085), (0.300, 0.036, 0.003), 0.001, small=True)
        block("foil", (0.110, 0, 0.190), (0.130, 0.560, 0.140), 0.060)
        for y in (-0.18, 0.18):
            block("steel", (0.110, y, 0.190), (0.137, 0.020, 0.147), 0.062, small=True)
        hose("red", [(0.180, -0.480, 0.330), (0.420, -0.24, 0.400), (0.700, 0.0, 0.405)], 0.013, k=3)
        hose("red", [(0.180, 0.480, 0.330), (0.420, 0.24, 0.400), (0.700, 0.0, 0.405)], 0.013, k=3)
        can("black", (0.250, 0.110, 0.355), 0.024, 0.020)
        block("dark", (0.775, 0, 0.250), (0.030, 1.06, 0.26), 0.006)
        block("foil", (0.755, 0.0, 0.250), (0.010, 0.36, 0.20), 0.004, small=True)
        block("white", (0.110, -0.420, 0.250), (0.110, 0.130, 0.120), 0.03)
        can("yellow", (0.110, -0.420, 0.305), 0.022, 0.018)
    return out


def coarse(kind):
    """The bay for the game, all of it in one picture."""
    p = join([q for q, _ in shapes(kind, False)])
    p.slot[:] = "decal"
    p.uv = uv(p.P, kind)
    p.layer[:] = kit.LAYERS.index("engine")
    return p


def bake():
    import bpy
    from lib import gpu, paths, scene
    for kind in KINDS:
        scene.reset()
        gpu.enable_optix()
        s = bpy.context.scene
        for i, (p, ink) in enumerate(shapes(kind, True) + [(box((LONG / 2, 0, -0.02), (1.6, 2.2, 0.02), 0.001, "decal", 0), "black")]):
            me = bpy.data.meshes.new("m%d" % i)
            me.from_pydata([tuple(v) for v in p.P.tolist()], [], [tuple(f) for f in p.F.tolist()])
            me.shade_smooth()
            me.normals_split_custom_set_from_vertices(p.N.tolist())
            o = bpy.data.objects.new("o%d" % i, me)
            s.collection.objects.link(o)
            m = bpy.data.materials.get(ink) or bpy.data.materials.new(ink)
            if ink not in done(bpy):
                m.use_nodes = True
                b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
                b.inputs["Base Color"].default_value = (*INK[ink][0], 1)
                b.inputs["Roughness"].default_value = INK[ink][1]
                m["set"] = 1
            me.materials.append(m)
        # an even sky: the picture holds color, the shade between the parts and a soft shine on their upper edges, no sun
        w = bpy.data.worlds.new("w")
        s.world = w
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
        w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
        cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
        s.collection.objects.link(cam)
        s.camera = cam
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = WIDE
        import mathutils
        # looking away from the viewer and down; the picture's up is away
        d, up = mathutils.Vector((np.sin(TILT), 0, -np.cos(TILT))), mathutils.Vector((np.cos(TILT), 0, np.sin(TILT)))
        right = d.cross(up)
        cam.matrix_world = mathutils.Matrix((right, up, -d)).transposed().to_4x4()
        cam.location = up * (UP / 2) - d * 3
        s.render.engine = "CYCLES"
        s.cycles.samples = 256
        s.cycles.use_denoising = True
        s.render.resolution_x, s.render.resolution_y = 2048, int(round(2048 * UP / WIDE))
        s.view_settings.view_transform = "Standard"
        s.render.image_settings.file_format = "PNG"
        s.render.filepath = paths.scratch("cars/engine", kind + ".png")
        bpy.ops.render.render(write_still=True)
        print("[engine]", kind, "coarse", len(coarse(kind).F), "right", tuple(right), flush=True)


def done(bpy):
    return {m.name for m in bpy.data.materials if "set" in m}


if __name__ == "__main__":
    bake()
