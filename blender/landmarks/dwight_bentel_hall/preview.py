"""Preview pictures of the hall, standing on the measured ground.

    node tools/blender.mjs --open blender/landmarks/<name>/<name>.blend blender/landmarks/<name>/preview.py -- [views | all] [options]
    node tools/blender.mjs --gpu --open ... preview.py -- all --gpu        final set on the 4090

Options: --samples 24, --size 960x540, --tag x, --far (the far model), --clay. Views are in views.py, in the grid frame of the building.
Pictures go to .tmp/historic_halls/<name>/. Nothing here ships.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import model as M  # noqa: E402
from lib import footprint, lidar, mats, paths, render as R  # noqa: E402
import views  # noqa: E402
from views import VIEWS, REVIEW, PATCHES  # noqa: E402

YZERO = 26.33                       # NAVD88 height of world Y = 0


def terrain(fr, base, half=95.0, step=1.0):
    _, _, G = lidar.sample_grid(fr, -half, half, -half, half, step, "ground")
    n = G.shape[0]
    U = np.linspace(-half, half, G.shape[1])
    V = np.linspace(-half, half, n)
    H = np.nan_to_num(G - YZERO - base, nan=0.0) - 0.02
    P = [(*fr.grid_to_blender(u, v), float(H[j, i])) for j, v in enumerate(V) for i, u in enumerate(U)]
    w = len(U)
    F = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(n - 1) for i in range(w - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    ml = [mats.flat("preview_grass", "#5c6b3c", 1.0), mats.flat("preview_paving", "#a59c8e", 0.95)]
    for m in ml:
        me.materials.append(m)
    idx = np.zeros(len(F), dtype=np.int32)
    k = 0
    for j in range(n - 1):
        for i in range(w - 1):
            u, v = U[i] + step / 2, V[j] + step / 2
            if any(a <= u <= b and c <= v <= d for a, b, c, d in PATCHES):
                idx[k] = 1
            k += 1
    me.polygons.foreach_set("material_index", idx)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    ob = bpy.data.objects.new("preview_terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    R.ground(1600.0, z=-1.2)
    return H, U, V


def render(names, samples=24, size=(960, 540), tag="", mode="cpu", far=False, clay=False):
    b = footprint.building(M.OSM_ID)
    fr, base = b["frame"], b["manifest"]["baseY"]
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = ("_lod1" in o.users_collection[0].name) != far
    terrain(fr, base)
    if clay:
        bpy.context.view_layer.material_override = mats.flat("preview_clay", "#c9c6bf", 0.9)
    out = os.path.join(paths.REPO, ".tmp", "historic_halls", M.NAME)
    os.makedirs(out, exist_ok=True)
    done = []
    for n in names:
        eye, tgt, lens, sun = VIEWS[n]
        R.sky(sun_elevation=sun[1], sun_azimuth=sun[0])
        w = lambda q: (*fr.grid_to_blender(q[0], q[1]), q[2])  # noqa: E731
        cam = R.camera("cam_" + n, w(eye), w(tgt), lens=lens)
        f = os.path.join(out, "%s_%s%s.png" % (M.NAME, n, tag))
        R.still(f, cam, mode=mode, size=size, samples=samples, exposure=getattr(views, "EXPOSURE", -3.15), look="AgX - Medium High Contrast", threads=12)
        done.append(f)
    return done


def parse(argv):
    o = dict(names=[], samples=24, size=(960, 540), tag="", mode="cpu", far=False, clay=False)
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--samples":
            i += 1
            o["samples"] = int(argv[i])
        elif a == "--size":
            i += 1
            o["size"] = tuple(int(q) for q in argv[i].split("x"))
        elif a == "--tag":
            i += 1
            o["tag"] = "_" + argv[i]
        elif a == "--gpu":
            o.update(mode="gpu", size=(1600, 900), samples=96)
        elif a == "--far":
            o.update(far=True, tag=o["tag"] or "_far")
        elif a == "--clay":
            o["clay"] = True
        elif a == "all":
            o["names"] += REVIEW
        else:
            o["names"].append(a)
        i += 1
    return o


if __name__ == "__main__":
    render(**parse(paths.script_args()))
