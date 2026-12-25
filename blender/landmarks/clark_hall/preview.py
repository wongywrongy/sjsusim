"""Preview renders of Clark Hall: the six review views, and the same views as five reference photos.

    node tools/blender.mjs --open blender/landmarks/clark_hall/clark_hall.blend blender/landmarks/clark_hall/preview.py -- lawn commons
    ... -- all            the six review views
    ... -- photos         the photo cameras
    ... --gpu -- ...      on the 4090 (start through `node tools/blender.mjs --gpu`), more samples

Options: --scale 0.5, --samples 24, --clay, --out <dir>. build.py calls render() directly with --preview.
Pictures go to .tmp/clark_hall/. Nothing here ships.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import params as P  # noqa: E402
from lib import footprint, gpu, paths  # noqa: E402

# name: eye (u, v, h), target (u, v, h), horizontal field of view in degrees, size
VIEWS = {
    "view_lawn": ((-39.0, -66.0, 1.45), (-14.0, -20.0, 8.6), 74, (1280, 800)),
    "view_north": ((30.0, 72.0, 1.0), (-1.0, 21.0, 9.5), 62, (1280, 800)),
    "view_west": ((-88.0, -14.0, 1.4), (-43.0, 1.0, 9.6), 58, (1280, 800)),
    "view_east": ((90.0, -26.0, 1.0), (43.0, -1.0, 9.4), 58, (1280, 800)),
    "view_high": ((-62.0, -92.0, 48.0), (2.0, -6.0, 9.0), 46, (1280, 800)),
    "view_entrance": ((-17.0, -37.5, 1.45), (-15.2, -24.5, 2.6), 66, (1280, 800)),
    # extra looks for my own checking
    "near_stair": ((-45.5, -31.0, 1.45), (-35.4, -20.5, 4.4), 62, (1280, 800)),
    "near_door": ((-13.6, -28.6, 1.45), (-13.6, -22.8, 1.5), 62, (1280, 800)),
    "near_wall": ((-40.2, -16.6, 1.45), (-38.4, -13.87, 2.0), 62, (1280, 800)),
    "near_tile": ((-24.0, -31.0, 1.5), (-20.0, -23.0, 4.2), 40, (1280, 800)),
    "near_south_east": ((12.0, -33.0, 1.45), (19.0, -19.0, 6.4), 66, (1280, 800)),
    "near_bay": ((-54.0, 3.0, 1.45), (-43.0, 0.0, 6.0), 74, (1280, 800)),
    "far_lawn": ((-60.0, -135.0, 1.5), (-4.0, -20.0, 9.0), 40, (1280, 800)),
    "roof": ((40.0, 60.0, 62.0), (0.0, 0.0, 18.0), 46, (1280, 800)),
}
REVIEW = ["view_lawn", "view_north", "view_west", "view_east", "view_high", "view_entrance"]

# sun for each view as (true azimuth from north, elevation); the photos use the light seen in them
SUN = {"default": (205.0, 48.0), "lawn": (285.0, 18.0), "commons": (225.0, 24.0), "choice": (190.0, 60.0), "drone": (150.0, 66.0),
       "old": (250.0, 22.0), "view_north": (60.0, 30.0), "view_west": (235.0, 40.0), "view_east": (120.0, 40.0)}


def to_world(fr, q):
    """Grid (u, v, h) to the Blender world."""
    return Vector((q[0] * fr.c - q[1] * fr.s, q[0] * fr.s + q[1] * fr.c, P.Z(q[2])))


def dir_world(fr, d):
    return Vector((d[0] * fr.c - d[1] * fr.s, d[0] * fr.s + d[1] * fr.c, d[2]))


def photo_camera(cam, fr, name):
    """Blender camera from a solved photo: p = [f, cx, cy, yaw, pitch, roll, Cu, Cv, Ch, k1, aspect]."""
    spec = P.CAMERAS[name]
    W, H = spec["size"]
    f, cx, cy, y, pi, r, cu, cv, ch = spec["p"][:9]
    fwd = Vector((math.sin(y) * math.cos(pi), math.cos(y) * math.cos(pi), math.sin(pi)))
    right = Vector((math.cos(y), -math.sin(y), 0.0))
    up = right.cross(fwd)
    r2 = right * math.cos(r) + up * math.sin(r)
    u2 = -right * math.sin(r) + up * math.cos(r)
    fw, rw, uw = dir_world(fr, fwd), dir_world(fr, r2), dir_world(fr, u2)
    m = Matrix((rw, uw, -fw)).transposed().to_4x4()
    m.translation = to_world(fr, (cu, cv, ch))
    cam.matrix_world = m
    d = cam.data
    d.sensor_fit = "HORIZONTAL"
    d.sensor_width = 36.0
    d.lens = f / W * 36.0
    d.shift_x = (W / 2.0 - cx) / W
    d.shift_y = (cy - H / 2.0) / W
    return W, H


def view_camera(cam, fr, name):
    eye, tgt, fov, size = VIEWS[name]
    e, t = to_world(fr, eye), to_world(fr, tgt)
    cam.matrix_world = Matrix.Translation(e) @ (t - e).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    d = cam.data
    d.sensor_fit = "HORIZONTAL"
    d.lens = 18.0 / math.tan(math.radians(fov) / 2.0)
    d.sensor_width = 36.0
    d.shift_x = d.shift_y = 0.0
    return size


def stage(fr):
    """Sky, sun, ground and a few blocks of planting. Added to the open scene, never saved."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("preview_sky")
    sc.world = w
    nt = w.node_tree
    bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None) or nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.aerosol_density = 1.0
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.13
    ld = bpy.data.lights.new("preview_sun", "SUN")
    ld.energy = 3.6
    ld.angle = math.radians(0.6)
    ld.color = (1.0, 0.94, 0.85)
    sun = bpy.data.objects.new("preview_sun", ld)
    sc.collection.objects.link(sun)

    def flat_mat(name, rgb):
        m = bpy.data.materials.new(name)
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (*rgb, 1.0)
        b.inputs["Roughness"].default_value = 0.95
        return m

    paving, grass = flat_mat("preview_paving", (0.38, 0.36, 0.32)), flat_mat("preview_grass", (0.07, 0.13, 0.035))

    def slab(name, pts, h, mat):
        me = bpy.data.meshes.new(name)
        me.from_pydata([to_world(fr, (u, v, h)) for u, v in pts], [], [tuple(range(len(pts)))])
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        sc.collection.objects.link(ob)

    slab("preview_ground", [(-400, -400), (400, -400), (400, 400), (-400, 400)], -0.30, grass)
    slab("preview_plaza", [(-48, -52), (30, -52), (30, -18), (-48, -18)], -0.262, paving)
    slab("preview_walk", [(-47.2, -52), (-44.6, -52), (-44.6, 60), (-47.2, 60)], -0.258, paving)
    return sky, sun


def set_sun(sky, sun, fr, name):
    az, el = SUN.get(name, SUN["default"])
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    sun.matrix_world = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    sky.sun_elevation = e
    sky.sun_rotation = a


def render(names, scale=1.0, samples=20, out=None, clay=False, use_gpu=False, tag=""):
    fr = footprint.building(P.OSM_ID)["frame"]
    sc = bpy.context.scene
    sky, sun = stage(fr)
    cd = bpy.data.cameras.new("preview_cam")
    cd.clip_end = 2000.0
    cam = bpy.data.objects.new("preview_cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    if use_gpu:
        gpu.enable_optix(sc)
    else:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.05
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.seed = 1
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.0
    sc.render.image_settings.file_format = "PNG"
    if clay:
        m = bpy.data.materials.new("preview_clay")
        next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.6, 0.6, 0.58, 1)
        bpy.context.view_layer.material_override = m
    out = out or os.path.join(paths.REPO, ".tmp", "clark_hall")
    os.makedirs(out, exist_ok=True)
    done = []
    for n in names:
        W, H = photo_camera(cam, fr, n) if n in P.CAMERAS else view_camera(cam, fr, n)
        k = scale
        if n in P.CAMERAS:                       # photos come in odd sizes: render at about 1000 px on the long side
            k = scale * 1000.0 / max(W, H)
        sc.render.resolution_x, sc.render.resolution_y = int(round(W * k)), int(round(H * k))
        sc.render.resolution_percentage = 100
        set_sun(sky, sun, fr, n)
        sc.render.filepath = os.path.join(out, "clark_%s%s.png" % (n, tag))
        bpy.ops.render.render(write_still=True)
        done.append(sc.render.filepath)
        print("[preview]", paths.rel(sc.render.filepath), sc.render.resolution_x, sc.render.resolution_y)
    return done


def parse(argv):
    o = dict(names=[], scale=0.75, samples=20, clay=False, use_gpu=False, out=None, tag="")
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--scale", "--samples", "--out", "--tag"):
            i += 1
            o[a[2:]] = {"--scale": float, "--samples": int}.get(a, str)(argv[i])
        elif a == "--clay":
            o["clay"] = True
        elif a == "--gpu":
            o["use_gpu"] = True
        elif a == "all":
            o["names"] += REVIEW
        elif a == "photos":
            o["names"] += list(P.CAMERAS)
        else:
            o["names"].append(a)
        i += 1
    return o


if __name__ == "__main__":
    o = parse(paths.script_args())
    render(**o)
