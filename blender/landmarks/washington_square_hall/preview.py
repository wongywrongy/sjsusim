"""CPU pictures of the exported GLB on the game's terrain (with the patches of structure.json).
    node tools/blender.mjs blender/landmarks/washington_square_hall/preview.py -- front,south [--lod1] [--size 960x540] [--tag x] [--gpu]
Views: views.py (eye, target in the building grid, height above baseY, lens in mm, sun compass and height). Output: .tmp/wellness_washington/."""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)
from lib import footprint, paths, render as R, scene  # noqa: E402
from views import EXPOSURE, NAME, OSM_ID, VIEWS  # noqa: E402


def terrain(fr, base, r=110.0):
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        t = json.load(f)
    h = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), dtype="<f4").reshape(t["depth"], t["width"])
    c = t["cell"]
    ix0, ix1 = int((fr.ax - r - t["minX"]) / c), int((fr.ax + r - t["minX"]) / c)
    iz0, iz1 = int((fr.az - r - t["minZ"]) / c), int((fr.az + r - t["minZ"]) / c)
    sub = h[iz0:iz1 + 1, ix0:ix1 + 1].copy()
    X, Z = np.meshgrid(t["minX"] + np.arange(ix0, ix1 + 1) * c, t["minZ"] + np.arange(iz0, iz1 + 1) * c)
    path = os.path.join(HERE, "structure.json")
    for p in (json.load(open(path, encoding="utf-8")).get("terrain", []) if os.path.exists(path) else []):
        for j, i in np.ndindex(sub.shape):
            if footprint.point_in_ring(X[j, i], Z[j, i], p["ring"]):
                if "y" in p:
                    sub[j, i] = p["y"]
                else:
                    x0, z0, y0, x1, z1, y1 = p["slope"]
                    k = ((X[j, i] - x0) * (x1 - x0) + (Z[j, i] - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
                    sub[j, i] = y0 + (y1 - y0) * min(1, max(0, k))
    nz, nx = sub.shape
    co = np.stack([X - fr.ax, -(Z - fr.az), sub - base], -1).reshape(-1, 3)
    i = np.arange((nz - 1) * nx).reshape(nz - 1, nx)[:, :-1].ravel()
    me = bpy.data.meshes.new("terrain")
    me.from_pydata(co.tolist(), [], np.stack([i + nx, i + nx + 1, i + 1, i], 1).tolist())
    ob = bpy.data.objects.new("terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    mt = bpy.data.materials.new("ground")
    b = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.30, 0.285, 0.26, 1)
    b.inputs["Roughness"].default_value = 0.9
    me.materials.append(mt)


def main():
    a = paths.script_args()
    opt = lambda n, d: a[a.index(n) + 1] if n in a else d  # noqa: E731
    names = list(VIEWS) if a[0] == "all" else a[0].split(",")
    size = tuple(int(x) for x in opt("--size", "960x540").split("x"))
    tag, lod, gpu = opt("--tag", ""), "--lod1" in a, "--gpu-final" in a
    scene.reset()
    b = footprint.building(OSM_ID)
    fr, base = b["frame"], b["manifest"]["baseY"]
    bpy.ops.import_scene.gltf(filepath=os.path.join(paths.MODELS_LANDMARKS, NAME + ("_lod1.glb" if lod else ".glb")))
    terrain(fr, base)
    R.ground(1600.0, z=-2.0)
    for n in names:
        eye, tgt, lens, sun = VIEWS[n]
        R.sky(sun_elevation=sun[1], sun_azimuth=sun[0])
        w = lambda q: (*fr.grid_to_blender(q[0], q[1]), q[2])  # noqa: E731
        cam = R.camera("cam_" + n, w(eye), w(tgt), lens=lens)
        f = paths.scratch("wellness_washington", "%s_%s%s%s.png" % (NAME, n, "_far" if lod else "", "_" + tag if tag else ""))
        R.still(f, cam, mode="gpu" if gpu else "cpu", size=size, samples=96 if gpu else int(opt("--samples", "20")), exposure=EXPOSURE, look="AgX - Medium High Contrast")
        print("[preview]", f)


main()
