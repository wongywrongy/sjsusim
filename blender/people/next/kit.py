"""Shared helpers of the new people: arrays in, Blender objects out, pictures of clay."""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HIGH = os.path.join(HERE, "high")
TMP = os.path.join(ROOT, ".tmp", "student")
os.makedirs(TMP, exist_ok=True)
os.makedirs(HIGH, exist_ok=True)


def empty():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def load_body(name="student"):
    d = dict(np.load(os.path.join(HIGH, f"body_{name}.npz")))
    d["joints"] = json.loads(str(d["joints"]))
    d["groups"] = json.loads(str(d["groups"]))
    return d


def mesh(name, v, faces, uv=None, smooth=True, link=True):
    """faces: (n,3) or (n,4) array or a list of lists; uv: per corner, (total corners, 2) or (n,k,2)."""
    me = bpy.data.meshes.new(name)
    f = faces.tolist() if isinstance(faces, np.ndarray) else faces
    me.from_pydata(np.asarray(v, float).tolist(), [], f)
    if uv is not None:
        me.uv_layers.new(name="UV").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.update()
    o = bpy.data.objects.new(name, me)
    if link:
        bpy.context.scene.collection.objects.link(o)
    return o


def co(me):
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3)


def normals(me):
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", v)
    return v.reshape(-1, 3)


def evaluated(o):
    """The object with its modifiers, as a new mesh datablock."""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)


def triangles(me):
    """(tri vertex numbers, tri corner uvs)"""
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    t = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    l = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get("loops", l)
    uv = None
    if me.uv_layers:
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)[l].reshape(-1, 3, 2)
    return t.reshape(-1, 3), uv


def gpu(scene, samples=64):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    want = os.environ.get("SJSU_GPU_NAME", "RTX 4090")
    if os.environ.get("SJSU_GPU_LOCKED") or "--gpu" in os.sys.argv:
        p = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                p.compute_device_type = kind
            except TypeError:
                continue
            p.get_devices()
            hit = False
            for dev in p.devices:
                dev.use = want in dev.name and dev.type == kind
                hit |= dev.use
            if hit:
                scene.cycles.device = "GPU"
                break
    print("device", scene.cycles.device)


def clay(color=(0.55, 0.5, 0.47), rough=0.55):
    m = bpy.data.materials.new("clay")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m


def light(scene, sun=(50, 0, 35), power=3.0, sky=0.55):
    w = bpy.data.worlds.new("w")
    scene.world = w
    w.use_nodes = True
    n = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    n.inputs[0].default_value = (0.75, 0.85, 1.0, 1)
    n.inputs[1].default_value = sky
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy, s.data.angle = power, 0.03
    s.rotation_euler = [math.radians(a) for a in sun]
    scene.collection.objects.link(s)
    scene.view_settings.view_transform = "AgX"


def shoot(scene, path, at, to, lens=80, size=(800, 800)):
    cam = scene.camera
    if cam is None:
        cam = scene.camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.clip_start = 0.01
        scene.collection.objects.link(cam)
    cam.location = at
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(TMP, path)
    bpy.ops.render.render(write_still=True)


def save(name, **arrays):
    np.savez_compressed(os.path.join(HIGH, name + ".npz"), **arrays)


def load(name):
    return dict(np.load(os.path.join(HIGH, name + ".npz"), allow_pickle=False))


def picture(a, path):
    """Write an RGB(A) array, first row at the top, 0..1 as stored."""
    h, w = a.shape[:2]
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, 2)
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones((h, w, 1), a.dtype)], 2)
    img = bpy.data.images.new("out", w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(np.clip(a[::-1], 0, 1).astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def read_picture(path):
    """RGBA 0..1 as stored, first row at the top."""
    open(path, "rb").read(1)  # the second machine sends what Python opens
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)[::-1].copy()
