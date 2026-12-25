"""Preview stills: a physical sky with a sun, a ground plane, fixed cameras, short denoised Cycles renders.

    render.sky(sun_elevation=40, sun_azimuth=215)          # sun in the south-west, 40 degrees up
    render.ground()                                         # preview only, never exported
    cams = render.standard_views(lo, hi, front_bearing=240) # front, front_left, left, rear, right, front_right
    cams["entrance"] = render.camera("entrance", eye=(x, y, 1.7), target=(x2, y2, 3.0), lens=24)
    files = [render.still(paths.scratch("my_track", "th_%s.png" % n), c, mode="cpu") for n, c in cams.items()]
    render.sheet(files, paths.scratch("my_track", "th_views_sheet.jpg"), labels=list(cams))

Two modes (`mode=`):
    "cpu"   Cycles on the CPU, 960x540, 24 samples, OpenImageDenoise. For shape checks. Start the script with
            `node tools/blender.mjs script.py` (it waits for a free CPU slot).
    "gpu"   Cycles on the OptiX device "NVIDIA GeForce RTX 4090" only (or the one named by SJSU_GPU_NAME), 1600x900, 96 samples, denoised. For final
            looks. The script MUST be started with `node tools/blender.mjs --gpu script.py` (the GPU lock);
            gpu.enable_optix() refuses to run without it and prints which device renders.

Directions are compass bearings in degrees (0 = north = +Y, 90 = east = +X), positions are Blender world
coordinates (x east, y north, z up). Everything made here lives in the collection "preview"; pass only your model
objects to gltf.export_glb(). No lighting is baked by anything in this module.

Pictures that include a reference photo must have `ref` in their file name (CLAUDE.md); plain renders must not.
"""
import json
import math
import os
import subprocess
import time

import bpy
from mathutils import Vector

from . import gpu, mats, paths, scene as scn

PREVIEW = "preview"
MODES = {"cpu": {"size": (960, 540), "samples": 24}, "gpu": {"size": (1600, 900), "samples": 96}}
SHEET = os.path.join(paths.LIB, "sheet.mjs")


def _coll():
    return scn.collection(PREVIEW)


def bearing_vector(bearing, elevation=0.0):
    """Unit vector pointing toward compass `bearing` (degrees), `elevation` degrees above the horizon."""
    b, e = math.radians(bearing), math.radians(elevation)
    return Vector((math.sin(b) * math.cos(e), math.cos(b) * math.cos(e), math.sin(e)))


def sky(sun_elevation=40.0, sun_azimuth=215.0, strength=1.0, sun_intensity=1.0, model=None, scene=None):
    """World lighting: Blender's physical sky with its sun disc. sun_azimuth = compass bearing where the sun
    stands (180 = due south). Returns the world. The exposure that goes with it is still()'s default."""
    scene = scene or bpy.context.scene
    world = bpy.data.worlds.get("preview_sky") or bpy.data.worlds.new("preview_sky")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sk = nt.nodes.new("ShaderNodeTexSky")
    types = [e.identifier for e in sk.bl_rna.properties["sky_type"].enum_items]
    for want in (model, "MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        if want in types:
            sk.sky_type = want
            break
    sk.sun_disc = True
    sk.sun_intensity = sun_intensity
    sk.sun_elevation = math.radians(sun_elevation)
    sk.sun_rotation = math.radians(sun_azimuth) * SUN_ROTATION_SIGN + SUN_ROTATION_ZERO
    nt.links.new(sk.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Strength"].default_value = strength
    world["sun_elevation_deg"] = float(sun_elevation)
    world["sun_azimuth_deg"] = float(sun_azimuth)
    return world


# How the Sky Texture's sun_rotation maps to a compass bearing in Blender 5.3; tests/smoke.py renders the sun and
# checks it (run it after a Blender upgrade).
SUN_ROTATION_SIGN = 1.0
SUN_ROTATION_ZERO = 0.0


def ground(size=800.0, color="#5f6e48", z=0.0, roughness=1.0):
    """A big flat plane to stand the model on and catch its shadow. Preview only."""
    name = "preview_ground"
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old)
    h = size / 2.0
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)], [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.get(name) or mats.flat(name, color, roughness=roughness)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    _coll().objects.link(obj)
    return obj


def look_at(obj, eye, target):
    """Place a camera (or light) at `eye` looking at `target`, upright."""
    eye, target = Vector(eye), Vector(target)
    obj.location = eye
    obj.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    return obj


def camera(name, eye, target, lens=35.0, sensor=36.0, clip=(0.1, 4000.0)):
    """A perspective camera at `eye` looking at `target`. lens in mm on a 36 mm sensor (24 wide, 35 normal, 85 tele)."""
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.sensor_width = sensor
    cam.clip_start, cam.clip_end = clip
    obj = bpy.data.objects.new(name, cam)
    _coll().objects.link(obj)
    return look_at(obj, eye, target)


def fit_distance(width, height, lens=35.0, aspect=16.0 / 9.0, sensor=36.0, fill=0.8):
    """How far a camera must stand for something `width` x `height` meters to fill `fill` of the frame."""
    half_h = math.atan(sensor / (2.0 * lens))
    half_v = math.atan(sensor / aspect / (2.0 * lens))
    return max(width / 2.0 / math.tan(half_h), height / 2.0 / math.tan(half_v)) / fill


def orbit(name, target, bearing, distance, height=1.7, lens=35.0):
    """A camera standing `distance` meters from `target` in compass direction `bearing` (seen from the target),
    `height` above the ground, looking at the target."""
    d = bearing_vector(bearing)
    eye = (target[0] + d.x * distance, target[1] + d.y * distance, height)
    return camera(name, eye, target, lens=lens)


def standard_views(lo, hi, front_bearing, eye=1.7, lens=30.0, aspect=16.0 / 9.0, prefix=""):
    """Six eye-level cameras around a bounding box (lo, hi = min and max corners, world coordinates):
    front, front_left, left, rear, right, front_right. front_bearing: compass direction the main front FACES
    (the camera stands out that way). Returns {name: camera object} in that order."""
    cx, cy = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
    height = hi[2] - max(lo[2], 0.0)
    target = (cx, cy, max(lo[2], 0.0) + height * 0.45)
    corners = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    out = {}
    for name, turn in (("front", 0.0), ("front_left", 45.0), ("left", 90.0), ("rear", 180.0), ("right", 270.0),
                       ("front_right", 315.0)):
        b = front_bearing + turn
        v = bearing_vector(b)
        side = Vector((v.y, -v.x, 0.0))
        across = [(p[0] - cx) * side.x + (p[1] - cy) * side.y for p in corners]
        depth = max((p[0] - cx) * v.x + (p[1] - cy) * v.y for p in corners)
        dist = depth + fit_distance(max(across) - min(across), height * 1.15, lens, aspect)
        out[name] = orbit(prefix + name, target, b, dist, eye, lens)
    return out


def still(path, cam, mode="cpu", size=None, samples=None, exposure=-3.0, view="AgX", look=None, denoise=True,
          threads=8, scene=None, seed=0):
    """Render one still through `cam` to `path` (.png or .jpg) and return the path.

    mode "cpu" or "gpu" (see the module text). size (w, h) and samples default per mode. exposure: stops applied
    in the view transform; -3 suits sky() at strength 1. threads: CPU threads in cpu mode (0 = all)."""
    if mode not in MODES:
        raise ValueError("mode must be 'cpu' or 'gpu'")
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    c = scene.cycles
    r = scene.render
    if mode == "gpu":
        dev = gpu.enable_optix(scene)
        device = "%s (%s)" % (dev.name, dev.type)
    else:
        c.device = "CPU"
        device = "CPU"
        r.threads_mode = "FIXED" if threads else "AUTO"
        if threads:
            r.threads = threads
    w, h = size or MODES[mode]["size"]
    c.samples = samples or MODES[mode]["samples"]
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03 if mode == "cpu" else 0.015
    c.seed = seed
    c.max_bounces = 4
    c.diffuse_bounces = 3
    c.glossy_bounces = 3
    c.transmission_bounces = 2
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 4.0
    c.use_denoising = denoise
    if denoise:
        chosen = None
        for want in (("OPTIX",) if mode == "gpu" else ()) + ("OPENIMAGEDENOISE",):
            try:
                c.denoiser = want
                chosen = want
                break
            except TypeError:
                continue
        if hasattr(c, "denoising_use_gpu"):
            c.denoising_use_gpu = (mode == "gpu")
        if mode == "cpu" and hasattr(c, "denoising_quality"):
            c.denoising_quality = "BALANCED"
        device += ", denoiser %s" % chosen
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(w), int(h), 100
    r.film_transparent = False
    r.use_file_extension = False
    ext = os.path.splitext(path)[1].lower()
    ims = r.image_settings
    if hasattr(ims, "media_type"):
        ims.media_type = "IMAGE"
    if ext in (".jpg", ".jpeg"):
        ims.file_format = "JPEG"
        ims.quality = 90
    else:
        ims.file_format = "PNG"
        ims.color_mode = "RGB"
        ims.color_depth = "8"
        ims.compression = 60
    vs = scene.view_settings
    try:
        vs.view_transform = view
    except TypeError:
        print("[render] view transform %r not available, keeping %s" % (view, vs.view_transform))
    if look:
        try:
            vs.look = look
        except TypeError:
            print("[render] look %r not available" % look)
    vs.exposure = exposure
    scene.camera = cam
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    r.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(path):
        raise RuntimeError("render did not write %s" % path)
    print("[render] %s  %dx%d  %d samples  mode=%s  rendered on: %s  %.1f s"
          % (paths.rel(path), w, h, c.samples, mode, device, time.time() - t))
    return path


def stills(folder, cams, mode="cpu", prefix="", ext=".png", **kw):
    """Render every camera of {name: camera} to <folder>/<prefix><name><ext>. Returns ([paths], [names])."""
    files = [still(os.path.join(folder, "%s%s%s" % (prefix, name, ext)), cam, mode=mode, **kw) for name, cam in cams.items()]
    return files, list(cams)


def sheet(files, out, labels=None, cols=3, cell=(800, 450), title=None):
    """Tile pictures into one labeled contact sheet (.jpg or .png) with node + sharp. Returns `out`.
    Put `ref` in the name of `out` if any of the pictures is a reference photo."""
    job = {"out": os.path.abspath(out), "cols": cols, "cell": list(cell), "title": title,
           "items": [{"file": os.path.abspath(f), "label": (labels[i] if labels else os.path.splitext(os.path.basename(f))[0])}
                     for i, f in enumerate(files)]}
    os.makedirs(os.path.dirname(job["out"]), exist_ok=True)
    r = subprocess.run(["node", SHEET], input=json.dumps(job), capture_output=True, text=True, cwd=paths.REPO, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("sheet.mjs failed: %s %s" % (r.stdout, r.stderr))
    print("[render] sheet %s (%d pictures)" % (paths.rel(out), len(files)))
    return out


def clear():
    """Remove everything this module made (cameras, ground, sky)."""
    coll = bpy.data.collections.get(PREVIEW)
    if coll is not None:
        for o in list(coll.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(coll)
    w = bpy.data.worlds.get("preview_sky")
    if w is not None:
        bpy.data.worlds.remove(w)
