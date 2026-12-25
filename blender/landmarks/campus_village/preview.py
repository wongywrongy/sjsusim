"""Preview stills of the exported GLBs, standing together on the game's terrain.

    node tools/blender.mjs blender/landmarks/campus_village/preview.py -- c_sw b_front ...        CPU, 960x540
    node tools/blender.mjs --gpu blender/landmarks/campus_village/preview.py -- --gpu all         final looks
    options: --lod1 (distant models)  --sun 35,235 (elevation, bearing)  --size 1280x720  --tag name  --samples 24

Pictures go to .tmp/campus_village/. Views are given in a building's grid frame with absolute heights.
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, "..", ".."))]
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from lib import footprint, mats, paths, render, scene  # noqa: E402

import params  # noqa: E402

OUT = os.path.join(paths.REPO, ".tmp", "campus_village")
# name: (frame building, eye (u, v, y), target (u, v, y), lens mm)
VIEWS = {
    "c_sw": ("c", (-62, -92, 44), (-6, -8, 14), 42),
    "c_west": ("c", (-52, -22, 2.3), (-18, 0, 12), 20),
    "c_street": ("c", (-34, 6, 2.2), (-21, -12, 9), 22),
    "c_lobby": ("c", (13, -13, 4.0), (-0.5, 2.5, 4.6), 26),
    "c_court": ("c", (24, -30, 4.0), (4, 4, 11), 22),
    "c_north": ("c", (45, 52, 2.4), (6, 20, 12), 24),
    "c_window": ("c", (-26, -9, 14), (-21.4, -13, 14), 24),
    "c_top": ("c", (-34, -20, 27), (-20, -12, 22), 28),
    "group_aerial": ("c", (-110, -120, 85), (40, 0, 10), 32),
    "group_ne": ("b", (110, 120, 80), (-20, 0, 10), 32),
    "a_nw": ("a", (-58, 62, 30), (-4, 4, 14), 36),
    "a_west": ("a", (-46, 6, 3.6), (-12, 2, 13), 20),
    "a_court": ("a", (30, 26, 4.0), (2, -2, 11), 20),
    "a_lobby": ("a", (9, 6, 4.0), (5, -5, 5.0), 24),
    "a_sw": ("a", (-52, -58, 2.6), (-2, -8, 14), 22),
    "a_corner10": ("a", (62, -58, 2.6), (6, -4, 13), 22),
    "a_ground": ("a", (-24, -30, 3.0), (-10, -18, 5.5), 24),
    "a_south": ("a", (6, -48, 2.5), (6, -20, 12), 20),
    "a_window": ("a", (-22, -14, 13.5), (-15.2, -12, 13), 24),
    "b_front": ("b", (-96, 1.9, 3.6), (-20, 1.9, 24), 24),
    "b_court": ("b", (-58, -22, 3.8), (-10, -8, 18), 18),
    "b_pavilion": ("b", (-54, 1.8, 3.9), (-34, 1.8, 7.5), 24),
    "b_lobby": ("b", (-43.5, -2.5, 3.9), (-34, 2.2, 5.0), 20),
    "b_top": ("b", (-80, -30, 52), (-18, 1.8, 48), 50),
    "b_southwing": ("b", (-16, -40, 3.6), (4, -58, 12), 20),
    "b_east": ("b", (62, -46, 2.4), (6, 0, 20), 20),
    "b_eastcourt": ("b", (30, 2, 2.6), (-8, 1.9, 8), 20),
    "b_ne": ("b", (64, 104, 2.6), (6, 40, 18), 24),
    "b_window": ("b", (-9, -46, 13), (1.9, -42, 13), 24),
    "cv2_se": ("2", (52, -60, 3.8), (4, -10, 15), 24),
    "cv2_ne": ("2", (46, 62, 2.6), (4, 14, 17), 24),
    "cv2_nw": ("2", (-58, 60, 2.6), (-6, 8, 17), 24),
    "cv2_sw": ("2", (-56, -58, 2.6), (-4, -14, 16), 24),
    "cv2_colonnade": ("2", (20, -46, 3.8), (6, -33, 5.5), 22),
    "cv2_lobby": ("2", (26, -2, 3.0), (14, 8, 4.4), 22),
    "cv2_window": ("2", (22, 4, 13), (14.9, 8, 13), 24),
    "a_terrace": ("a", (-27, -13, 3.0), (-15, -3, 3.0), 22),
    "a_terrace_corner": ("a", (-27, -33, 3.2), (-13, -20, 3.4), 24),
    "a_terrace_north": ("a", (-19, 41, 3.8), (-15.5, 22, 3.0), 22),
    "a_stoops": ("a", (-9, -33, 2.6), (8, -22, 3.4), 22),
    "b_gate": ("b", (28, 6, 2.8), (6, 1.5, 3.0), 24),
    "b_walk": ("b", (17.5, 2.2, 2.9), (0, 2.0, 3.4), 22),
    "c_porch": ("c", (-25, 32, 2.4), (-16.5, 22.4, 2.6), 26),
    "c_ramp": ("c", (-30, -42, 3.4), (-20, -31, 3.2), 26),
    "paseo_9th": ("c", (-46, 44, 2.6), (20, -6, 16), 20),
    "corner_10_salvador": ("a", (66, -66, 2.8), (-6, 2, 14), 22),
    "courtyard": ("c", (18, -20, 4.0), (72, 12, 18), 18),
    "elevated": ("a", (-190, -70, 95), (0, 46, 14), 36),
}


# Cameras of two reference photos, solved from known building corners (errors of 1 to 5 pixels), for like-for-like comparison:
# game x, north, y, yaw from north to east, pitch, roll, then focal length and image centre in photo widths, and the photo's size
PHOTOS = {"photo_aerial": (456.610, -80.163, 36.661, 0.539, -0.050, 0.005, 1160.328 / 2500, 1256.442 / 2500, 664.912 / 2500, (1250, 834)),
          "photo_pool": (376.549, -44.531, 8.281, 1.339, 0.091, -0.008, 951.958 / 1280, 637.424 / 1280, 479.094 / 1280, (1280, 960)),
          # press photos of Campus Village 2, stretched a little when their verticals were straightened; undone here
          "photo_cv2_se": (482.541, -52.445, 3.995, -1.2593, 0.0102, 0.0009, 1005.803 / 2014, 959.281 / 2014, 1019.316 / 2014, (1400, 829)),
          "photo_cv2_ne": (417.433, 31.907, 3.757, 3.4695, 0.0324, -0.0058, 1110.964 / 1566, 840.379 / 1566, 1521.664 / 1566, (1000, 1092))}


def photo_camera(name):
    x, n, y, yaw, pitch, roll, f, cx, cy, (w, h) = PHOTOS[name]
    fwd = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    right = Vector((math.cos(yaw), -math.sin(yaw), 0.0))
    up = right.cross(fwd)
    r, u = right * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - right * math.sin(roll)
    o = render.camera(name, (x, n, y), (x + fwd.x, n + fwd.y, y + fwd.z), 36.0 * f)
    o.rotation_euler = Matrix((r, u, -fwd)).transposed().to_euler()
    o.data.shift_x, o.data.shift_y = 0.5 - cx, cy - 0.5 * h / w
    return o, (w, h)


def terrain():
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        m = json.load(f)
    a = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), "<f4").reshape(m["depth"], m["width"])
    c = m["cell"]
    ix0, ix1, iz0, iz1 = (int((v - o) / c) for v, o in ((250, m["minX"]), (760, m["minX"]), (-230, m["minZ"]), (300, m["minZ"])))
    ix1, iz1 = min(ix1, m["width"] - 1), min(iz1, m["depth"] - 1)
    z = a[iz0:iz1 + 1, ix0:ix1 + 1]
    h, w = z.shape
    X, Z = np.meshgrid(m["minX"] + c * (np.arange(w) + ix0), m["minZ"] + c * (np.arange(h) + iz0))
    co = np.stack([X, -Z, z], -1).reshape(-1, 3)
    i = (np.arange(h - 1)[:, None] * w + np.arange(w - 1)[None, :]).ravel()
    me = bpy.data.meshes.new("terrain")
    me.from_pydata(co.tolist(), [], np.stack([i, i + w, i + w + 1, i + 1], -1).tolist())
    me.materials.append(mats.flat("preview_paving", "#a9a49a", roughness=1.0))
    o = bpy.data.objects.new("terrain", me)
    scene.collection("preview").objects.link(o)


def main():
    args = paths.script_args()
    opt = {a: args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--sun", "--size", "--tag", "--samples", "--only", "--exposure")}
    names = [a for a in args if a in VIEWS or a in PHOTOS] or (list(VIEWS) if "all" in args else ["c_sw"])
    lod = "_lod1" if "--lod1" in args else ""
    mode = "gpu" if "--gpu" in args else "cpu"
    scene.reset()
    frames = {}
    for n, way in params.WAY.items():
        b = footprint.building(way)
        frames[n] = b["frame"]
        path = os.path.join(paths.MODELS_LANDMARKS, params.NAME[n] + lod + ".glb")
        if not os.path.exists(path) or ("--only" in opt and n not in opt["--only"]):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        for o in set(bpy.data.objects) - before:
            if o.parent is None:
                o.location = (b["anchor"][0] + o.location.x, -b["anchor"][1] + o.location.y, params.BASE_Y[n] + o.location.z)
    terrain()
    el, az = (float(x) for x in opt.get("--sun", "38,225").split(","))
    render.sky(el, az)
    size = tuple(int(x) for x in opt["--size"].split("x")) if "--size" in opt else None
    for v in names:
        tag = opt.get("--tag", "")
        out = os.path.join(OUT, "view_%s%s%s.png" % (v, lod, "_" + tag if tag else ""))
        kw = dict(mode=mode, samples=int(opt["--samples"]) if "--samples" in opt else None, look="AgX - Medium High Contrast", exposure=float(opt.get("--exposure", "-3.9")))
        if v in PHOTOS:
            cam, s = photo_camera(v)
            render.still(out, cam, size=size or s, **kw)
            continue
        f, eye, target, lens = VIEWS[v]

        def W(p):
            x, z = frames[f].grid_to_game(p[0], p[1])
            return (x, -z, p[2])
        cam = render.camera(v, W(eye), W(target), lens)
        render.still(out, cam, size=size, **kw)


main()
