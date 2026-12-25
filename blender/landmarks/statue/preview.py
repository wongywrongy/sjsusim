"""Preview stills of the exported statue.glb (what players get, not the working scene).

    node tools/blender.mjs blender/landmarks/statue/preview.py -- front back left right eye tile          CPU, small
    node tools/blender.mjs --gpu blender/landmarks/statue/preview.py -- --gpu --size 1600x1200 front       RTX 4090, under the lock
    options: --samples 24  --size 960x540  --out .tmp/statue  --lod1  --sun 135,42 (bearing it shines from, height)
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import paths, scene  # noqa: E402

# name: (camera position, look-at point, vertical field of view in degrees, (width, height) shape)
VIEWS = {
    "front": ((0.0, 13.0, 1.70), (0.05, 0.0, 2.95), 32, "tall"),
    "back": ((0.0, -13.0, 1.70), (0.0, 0.0, 2.95), 32, "tall"),
    "left": ((-12.5, 0.0, 1.70), (0.0, 0.0, 2.95), 32, "wide"),
    "right": ((12.5, 0.0, 1.70), (0.0, 0.0, 2.95), 32, "wide"),
    "eye": ((-4.6, 5.2, 1.62), (0.0, -0.1, 3.05), 58, "wide"),
    "near": ((-2.6, 2.7, 1.62), (-0.05, 0.55, 3.55), 62, "tall"),
    "tile": ((-1.25, 1.75, 3.55), (-0.15, 0.60, 3.95), 34, "wide"),
    "tile_leg": ((-1.55, 0.95, 1.95), (-0.25, 0.40, 2.15), 32, "wide"),
    "smith_face": ((-0.55, 2.05, 3.95), (-0.03, 0.70, 4.78), 28, "tall"),
    "smith_face2": ((0.0, 2.3, 3.75), (-0.03, 0.70, 4.72), 26, "tall"),
    "carlos_face": ((-0.45, -0.05, 3.35), (0.08, -1.50, 4.18), 28, "tall"),
    "carlos_face2": ((0.55, 0.05, 3.25), (0.08, -1.50, 4.12), 28, "tall"),
    "smith_fist": ((-0.6, 2.8, 5.0), (0.50, 1.20, 5.80), 24, "tall"),
    "carlos_fist": ((-1.5, 0.4, 4.1), (-0.70, -1.05, 4.80), 26, "tall"),
    "box": ((-2.0, 0.7, 3.0), (-0.5, 0.42, 3.22), 28, "wide"),
    "back_carlos": ((-0.6, -4.6, 2.6), (0.0, -1.9, 3.25), 34, "tall"),
    "stand": ((-6.6, 1.6, 1.75), (0.0, 0.0, 0.75), 36, "wide"),
    "step2": ((0.4, 4.7, 1.75), (0.0, 1.9, 0.55), 40, "wide"),
    "top": ((-3.0, 4.0, 8.5), (0.0, 0.0, 1.5), 40, "wide"),
    # with --glb public/models/landmarks/statue_plaque.glb
    "plaque": ((0.05, 0.95, 1.55), (0.0, 0.0, 0.40), 38, "wide"),
    "plaque_side": ((1.9, 2.0, 1.35), (0.0, 0.0, 0.28), 26, "wide"),
}


def args():
    a = paths.script_args()
    o = dict(samples=24, size=None, out=os.path.join(paths.REPO, ".tmp", "statue"), gpu=False, lod1=False, sun=(155, 40), tag="", glb=None)
    v = []
    while a:
        x = a.pop(0)
        if x == "--samples": o["samples"] = int(a.pop(0))
        elif x == "--size": o["size"] = tuple(int(s) for s in a.pop(0).split("x"))
        elif x == "--out": o["out"] = os.path.abspath(a.pop(0))
        elif x == "--sun": o["sun"] = tuple(float(s) for s in a.pop(0).split(","))
        elif x == "--tag": o["tag"] = a.pop(0)
        elif x == "--glb": o["glb"] = os.path.abspath(a.pop(0))
        elif x == "--gpu": o["gpu"] = True
        elif x == "--lod1": o["lod1"] = True
        else: v.append(x)
    return o, v or ["front", "back", "left", "right", "eye", "tile"]


def main():
    o, views = args()
    sc = scene.reset()
    glb = o["glb"] or os.path.join(paths.MODELS_LANDMARKS, "statue_lod1.glb" if o["lod1"] else "statue.glb")
    bpy.ops.import_scene.gltf(filepath=glb)
    # lawn
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    g = bpy.context.object
    m = bpy.data.materials.new("lawn"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.055, 0.095, 0.028, 1); b.inputs["Roughness"].default_value = 0.95
    g.data.materials.append(m)
    w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
    n = w.node_tree.nodes.new("ShaderNodeTexSky"); n.sky_type = "MULTIPLE_SCATTERING"
    n.sun_elevation = math.radians(o["sun"][1]); n.sun_rotation = math.radians(o["sun"][0]); n.sun_size = math.radians(1.0); n.sun_intensity = 0.6
    bg = next(x for x in w.node_tree.nodes if x.type == "BACKGROUND")
    w.node_tree.links.new(n.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.09
    sc.render.engine = "CYCLES"
    if o["gpu"]:
        from lib import gpu
        gpu.enable_optix(sc)
    else:
        sc.cycles.device = "CPU"
    sc.cycles.samples = o["samples"]; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 4; sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "PNG"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    for v in views:
        p, t, fov, shape = VIEWS[v]
        W, H = o["size"] or ((960, 540) if shape == "wide" else (600, 800))
        if o["size"] and shape == "tall" and W > H: W, H = H, W
        sc.render.resolution_x, sc.render.resolution_y = W, H
        cam.location = p
        cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        cam.data.sensor_fit = "VERTICAL"; cam.data.angle = math.radians(fov); cam.data.clip_start = 0.02
        sc.render.filepath = os.path.join(o["out"], "view_%s%s%s.png" % (v, "_lod1" if o["lod1"] else "", o["tag"]))
        bpy.ops.render.render(write_still=True)
        print("wrote", sc.render.filepath)


main()
