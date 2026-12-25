# Preview renders of the street furniture, from the exported GLB files (not from the .blend),
# so the pictures show the data the game will load.
#
#   node tools/blender.mjs --gpu blender/nature/furniture/render_preview.py
#   node tools/blender.mjs --gpu blender/nature/furniture/render_preview.py -- --only bench,lamp_post
#
# Writes PNGs to .tmp/nature/furniture/ :
#   <name>.png          1.75 m grey capsule, LOD0, LOD1, 3/4 view from the front
#   <name>_detail.png   LOD0 close up from behind
#   lamp_post_top.png, lamp_post_base.png, lamp_post_night.png
#   furniture_lineup.png   all six LOD0 models in a row with the capsule (not with --only)
#
# The preview material reads the vertex colour as albedo, its alpha as emission, TEXCOORD_0.x as
# metalness and TEXCOORD_0.y as roughness. Back faces render bright magenta: if any show, a part
# is inside out and three.js would cull it.
#
# Cycles on the GPU, OptiX, only the device named "NVIDIA GeForce RTX 4090". Always run it through
# the GPU lock (the --gpu flag above).
import json
import math
import os
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MODEL_DIR = os.path.join(ROOT, "public", "models", "nature", "furniture")
OUT_DIR = os.path.join(ROOT, ".tmp", "nature", "furniture")

GPU_NAME = os.environ.get("SJSU_GPU_NAME") or "NVIDIA GeForce RTX 4090"
SAMPLES = 48
SUN_ELEVATION = math.radians(42.0)
SUN_AZIMUTH = math.radians(-55.0)     # from the front (-Y) towards -X: light comes from the front left
SUN_STRENGTH = 5.0
SKY_STRENGTH = 0.075
EXPOSURE = 0.0
WIDE = (1280, 720)
TALL = (720, 1280)


def use_only_the_4090(scene):
    """OptiX on the RTX 4090 and nothing else: no CPU, no AMD adapter, no CUDA fallback."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    on = []
    for d in prefs.devices:
        d.use = (d.type == 'OPTIX' and d.name == GPU_NAME)
        if d.use:
            on.append(d)
    for d in prefs.devices:
        print("[preview] device %-40s %-6s %s" % (d.name, d.type, "ON" if d.use else "off"))
    if len(on) != 1:
        raise SystemExit("[preview] OptiX device '%s' not found; refusing to render on anything else" % GPU_NAME)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 6
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPTIX'
    except TypeError:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.denoising_use_gpu = True
    print("[preview] denoiser", scene.cycles.denoiser, "samples", SAMPLES)


def new_nodes(idblock):
    if getattr(idblock, "node_tree", None) is None:
        idblock.use_nodes = True
    nt = idblock.node_tree
    nt.nodes.clear()
    return nt


def preview_material(color_name, uv_name):
    mat = bpy.data.materials.new("furniture_preview")
    nt = new_nodes(mat)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = color_name
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    inv = nt.nodes.new("ShaderNodeMath")       # the importer flips V back, so roughness = 1 - v
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    glow = nt.nodes.new("ShaderNodeMath")
    glow.name = "glow"
    glow.operation = 'MULTIPLY'
    glow.inputs[1].default_value = 1.0
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    warn = nt.nodes.new("ShaderNodeEmission")
    warn.inputs["Color"].default_value = (1.0, 0.0, 1.0, 1.0)
    warn.inputs["Strength"].default_value = 4.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    L = nt.links.new
    L(uv.outputs["UV"], sep.inputs["Vector"])
    L(sep.outputs["Y"], inv.inputs[1])
    L(col.outputs["Color"], bsdf.inputs["Base Color"])
    L(sep.outputs["X"], bsdf.inputs["Metallic"])
    L(inv.outputs["Value"], bsdf.inputs["Roughness"])
    L(col.outputs["Color"], bsdf.inputs["Emission Color"])
    L(col.outputs["Alpha"], glow.inputs[0])
    L(glow.outputs["Value"], bsdf.inputs["Emission Strength"])
    L(geo.outputs["Backfacing"], mix.inputs["Fac"])
    L(bsdf.outputs["BSDF"], mix.inputs[1])
    L(warn.outputs["Emission"], mix.inputs[2])
    L(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def plain_material(name, rgb, rough, checker=None):
    mat = bpy.data.materials.new(name)
    nt = new_nodes(mat)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if checker is not None:        # 1 m squares, to read scale
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ch = nt.nodes.new("ShaderNodeTexChecker")
        ch.inputs["Scale"].default_value = 1.0
        ch.inputs["Color1"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        ch.inputs["Color2"].default_value = (checker[0], checker[1], checker[2], 1.0)
        nt.links.new(tc.outputs["Object"], ch.inputs["Vector"])
        nt.links.new(ch.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def make_world(scene):
    world = bpy.data.worlds.new("preview_sky")
    nt = new_nodes(world)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.name = "bg"
    sky = nt.nodes.new("ShaderNodeTexSky")
    for kind in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
        try:
            sky.sky_type = kind
            break
        except TypeError:
            continue
    for attr, val in (("sun_disc", False), ("sun_elevation", SUN_ELEVATION), ("sun_rotation", 0.0)):
        try:
            setattr(sky, attr, val)
        except (AttributeError, TypeError):
            pass
    print("[preview] sky type", sky.sky_type)
    bg.inputs["Strength"].default_value = SKY_STRENGTH
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = world
    return world


def make_sun(scene):
    data = bpy.data.lights.new("preview_sun", 'SUN')
    data.energy = SUN_STRENGTH
    data.color = (1.0, 0.95, 0.88)
    data.angle = math.radians(1.2)
    ob = bpy.data.objects.new("preview_sun", data)
    scene.collection.objects.link(ob)
    # direction towards the sun, then aim the lamp's -Z along the opposite
    to_sun = Vector((math.sin(SUN_AZIMUTH) * math.cos(SUN_ELEVATION), -math.cos(SUN_AZIMUTH) * math.cos(SUN_ELEVATION), math.sin(SUN_ELEVATION)))
    ob.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()
    return ob


def make_ground(scene):
    me = bpy.data.meshes.new("preview_ground")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60.0)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(plain_material("preview_ground", (0.20, 0.20, 0.20), 0.9, checker=(0.25, 0.25, 0.25)))
    ob = bpy.data.objects.new("preview_ground", me)
    scene.collection.objects.link(ob)
    return ob


def make_capsule(scene):
    """Human scale reference: 1.75 m tall, 0.4 m across."""
    r, h = 0.20, 1.75
    me = bpy.data.meshes.new("preview_human")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    for v in bm.verts:
        if v.co.z > 1e-6:
            v.co.z += h - 2 * r
        v.co.z += r
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.materials.append(plain_material("preview_human", (0.38, 0.38, 0.38), 0.8))
    ob = bpy.data.objects.new("preview_human", me)
    scene.collection.objects.link(ob)
    return ob


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    if len(meshes) != 1:
        raise SystemExit("[preview] %s: expected one mesh, found %d" % (path, len(meshes)))
    return meshes[0], [o for o in new if o.type != 'MESH']


def world_bounds(objs):
    pts = []
    for o in objs:
        pts.extend(o.matrix_world @ Vector(c) for c in o.bound_box)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def box_corners(lo, hi):
    return [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def aim_camera(cam, scene, lo, hi, azimuth, elevation, margin=0.88):
    """Look at the middle of the box from azimuth (0 = straight from the front, + = from +X) and
    elevation, as close as possible with the whole box in frame."""
    target = (lo + hi) / 2
    az, el = math.radians(azimuth), math.radians(elevation)
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    aspect = scene.render.resolution_x / scene.render.resolution_y
    sensor = cam.data.sensor_width
    tan_h = (sensor / 2) / cam.data.lens if aspect >= 1 else (sensor / 2) / cam.data.lens * aspect
    tan_v = tan_h / aspect
    rot = cam.rotation_euler.to_matrix()
    right, upv, back = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, 1))
    need = 0.0
    for p in box_corners(lo, hi):
        rel = p - target
        x, y, z = rel.dot(right), rel.dot(upv), rel.dot(back)
        need = max(need, z + abs(x) / (tan_h * margin), z + abs(y) / (tan_v * margin))
    cam.location = target + direction * need


def render(scene, name):
    path = os.path.join(OUT_DIR, name + ".png")
    scene.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print("[preview] %-24s %dx%d  %.1fs" % (name + ".png", scene.render.resolution_x, scene.render.resolution_y, time.time() - t0))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = None
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1].split(","))
    t_start = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    os.makedirs(OUT_DIR, exist_ok=True)
    use_only_the_4090(scene)
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.film_transparent = False
    scene.view_settings.exposure = EXPOSURE
    print("[preview] view transform", scene.view_settings.view_transform, "look", scene.view_settings.look)

    world = make_world(scene)
    sun = make_sun(scene)
    make_ground(scene)
    human = make_capsule(scene)
    cam_data = bpy.data.cameras.new("preview_cam")
    cam_data.lens = 50.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 300.0
    cam = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    with open(os.path.join(MODEL_DIR, "furniture.json"), "r", encoding="utf-8") as fh:
        doc = json.load(fh)

    models = []
    mat = None
    for name, entry in doc["models"].items():
        lods = []
        for lod in ("lod0", "lod1"):
            ob, extra = import_glb(os.path.join(MODEL_DIR, entry["files"][lod]))
            me = ob.data
            if mat is None:
                mat = preview_material(me.color_attributes[0].name, me.uv_layers[0].name)
            me.materials.clear()
            me.materials.append(mat)
            ob.hide_render = True
            for e in extra:
                e.hide_render = True
            lods.append(ob)
        models.append((name, lods))
    glow = mat.node_tree.nodes["glow"]
    bg = world.node_tree.nodes["bg"]

    for name, (hi_ob, lo_ob) in models:
        if only and name not in only:
            continue
        hi_ob.hide_render = False
        lo_ob.hide_render = False
        human.hide_render = False
        lo, hi = world_bounds([hi_ob])
        width = hi.x - lo.x
        hi_ob.location = (0.0, 0.0, 0.0)
        human.location = (lo.x - 0.55, 0.0, 0.0)
        lo_ob.location = (width + 0.6, 0.0, 0.0)
        bpy.context.view_layer.update()
        tall = (hi.z - lo.z) > 2.5

        # 1. overview: capsule, LOD0, LOD1
        scene.render.resolution_x, scene.render.resolution_y = TALL if tall else WIDE
        blo, bhi = world_bounds([hi_ob, lo_ob, human])
        aim_camera(cam, scene, blo, bhi, 32.0, 16.0 if not tall else 6.0)
        render(scene, name)

        # 2. LOD0 alone, from behind and a little above
        lo_ob.hide_render = True
        human.hide_render = True
        if not tall:
            scene.render.resolution_x, scene.render.resolution_y = WIDE
            aim_camera(cam, scene, lo, hi, 150.0, 28.0, margin=0.9)
            render(scene, name + "_detail")
        else:
            scene.render.resolution_x, scene.render.resolution_y = (960, 960)
            top_lo = Vector((lo.x, lo.y, hi.z - 1.15))
            aim_camera(cam, scene, top_lo, hi, 32.0, -12.0, margin=0.9)
            render(scene, name + "_top")
            base_hi = Vector((hi.x, hi.y, 0.80))
            aim_camera(cam, scene, lo, base_hi, 150.0, 24.0, margin=0.9)
            render(scene, name + "_base")
            # night: sun off, dim sky, globe emission up
            sun.hide_render = True
            bg.inputs["Strength"].default_value = SKY_STRENGTH * 0.004
            glow.inputs[1].default_value = 40.0
            lo_ob.hide_render = False
            human.hide_render = False
            scene.render.resolution_x, scene.render.resolution_y = TALL
            aim_camera(cam, scene, blo, bhi, 32.0, 6.0)
            render(scene, name + "_night")
            sun.hide_render = False
            bg.inputs["Strength"].default_value = SKY_STRENGTH
            glow.inputs[1].default_value = 1.0
        hi_ob.hide_render = True
        lo_ob.hide_render = True

    if not only:
        # every LOD0 model in one row, shortest first, with the capsule for scale
        row = sorted(models, key=lambda m: world_bounds([m[1][0]])[1].z)
        human.hide_render = False
        human.location = (0.0, 0.0, 0.0)
        x = 0.2
        shown = [human]
        for name, (hi_ob, _lo_ob) in row:
            lo, hi = world_bounds([hi_ob])
            half = (hi.x - lo.x) / 2
            x += 0.45 + half
            hi_ob.location = (hi_ob.location.x + x - (lo.x + hi.x) / 2, 0.0, 0.0)
            hi_ob.hide_render = False
            shown.append(hi_ob)
            x += half
        bpy.context.view_layer.update()
        scene.render.resolution_x, scene.render.resolution_y = WIDE
        blo, bhi = world_bounds(shown)
        aim_camera(cam, scene, blo, bhi, 14.0, 9.0, margin=0.94)
        render(scene, "furniture_lineup")

    print("[preview] done in %.1fs, images in %s" % (time.time() - t_start, OUT_DIR))


if __name__ == "__main__":
    main()
