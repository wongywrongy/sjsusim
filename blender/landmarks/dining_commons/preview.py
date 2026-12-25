"""CPU pictures of the exported GLBs on the game's terrain. Also used for the Hammer Theatre.
    node tools/blender.mjs blender/landmarks/dining_commons/preview.py -- <views.py folder> all|front,back [--lod1] [--tag x] [--size WxH]
views.py holds NAME, OSM_ID, ANGLE (radians or None), EXTRA models and VIEWS: eye, target (grid u, v, z above baseY), lens in mm, sun."""
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from lib import footprint, paths, render as R, scene  # noqa: E402

A = paths.script_args()
sys.path.insert(0, paths.landmark(A[0]))
import views as VW  # noqa: E402


def patched(h, X, Z):
    """Ground patches of the landmark's structure.json, as the data pipeline applies them."""
    f = os.path.join(paths.landmark(A[0]), "structure.json")
    if os.path.exists(f):
        with open(f, encoding="utf-8") as g:
            data = json.load(g)
        for s in data if isinstance(data, list) else [data]:
            for t in s.get("terrain", []):
                inside = np.zeros(h.shape, bool)
                for (x0, z0), (x1, z1) in zip(t["ring"], t["ring"][1:] + t["ring"][:1]):
                    if z0 != z1:
                        inside ^= ((z0 > Z) != (z1 > Z)) & (X < (x1 - x0) * (Z - z0) / (z1 - z0) + x0)
                h[inside] = t["y"]
    return h


def terrain(fr, base, r=120.0):
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        t = json.load(f)
    h = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), dtype="<f4").reshape(t["depth"], t["width"])
    c = t["cell"]
    ix0, ix1 = max(0, int((fr.ax - r - t["minX"]) / c)), min(t["width"] - 1, int((fr.ax + r - t["minX"]) / c))
    iz0, iz1 = max(0, int((fr.az - r - t["minZ"]) / c)), min(t["depth"] - 1, int((fr.az + r - t["minZ"]) / c))
    X, Z = np.meshgrid(t["minX"] + np.arange(ix0, ix1 + 1) * c, t["minZ"] + np.arange(iz0, iz1 + 1) * c)
    sub = h[iz0:iz1 + 1, ix0:ix1 + 1]
    sub = patched(sub.copy(), X, Z)
    nz, nx = sub.shape
    co = np.stack([X - fr.ax, -(Z - fr.az), sub - base], -1).reshape(-1, 3)
    i = np.arange((nz - 1) * nx).reshape(nz - 1, nx)[:, :-1].ravel()
    me = bpy.data.meshes.new("terrain")
    me.from_pydata(co.tolist(), [], np.stack([i + nx, i + nx + 1, i + 1, i], 1).tolist())
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("terrain", me))
    mt = bpy.data.materials.new("ground")
    p = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (0.30, 0.285, 0.26, 1)
    p.inputs["Roughness"].default_value = 0.9
    me.materials.append(mt)


def neighbours(fr, base, own, r=95.0):
    """Plain blocks for the buildings around."""
    with open(paths.MANIFEST, encoding="utf-8") as f:
        man = json.load(f)
    mt = bpy.data.materials.new("block")
    next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.42, 0.40, 0.37, 1)
    for b in man["buildings"]:
        a = b["anchor"]
        if b["id"] in own or (a[0] - fr.ax) ** 2 + (a[2] - fr.az) ** 2 > r * r:
            continue
        for p in b["footprint"]:
            ring = [fr.game_to_blender(*q) for q in p["outer"]]
            n = len(ring)
            z0, z1 = b["baseY"] - base - 1, b["baseY"] - base + b["height"]
            me = bpy.data.meshes.new(b["id"])
            me.from_pydata([(*q, z0) for q in ring] + [(*q, z1) for q in ring], [], [[i, (i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)] + [list(range(n, 2 * n))])
            me.materials.append(mt)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(b["id"], me))


def main():
    opt = lambda n, d: A[A.index(n) + 1] if n in A else d  # noqa: E731
    names = list(VW.VIEWS) if A[1] == "all" else A[1].split(",")
    size = tuple(int(x) for x in opt("--size", "960x540").split("x"))
    lod = "_lod1" if "--lod1" in A else ""
    scene.reset()
    b = footprint.building(VW.OSM_ID)
    base = b["manifest"]["baseY"]
    fr = b["frame"] if VW.ANGLE is None else footprint.Frame(b["anchor"], VW.ANGLE)
    own = {b["id"]}
    bpy.ops.import_scene.gltf(filepath=os.path.join(paths.MODELS_LANDMARKS, VW.NAME + lod + ".glb"))
    for name, i in VW.EXTRA:
        e = footprint.manifest_entry(i)
        own.add(i)
        bpy.ops.import_scene.gltf(filepath=os.path.join(paths.MODELS_LANDMARKS, name + lod + ".glb"))
        x, y = fr.game_to_blender(e["anchor"][0], e["anchor"][2])
        for o in bpy.context.selected_objects:
            if o.parent is None:
                o.location = (o.location[0] + x, o.location[1] + y, o.location[2] + e["baseY"] - base)
    terrain(fr, base)
    neighbours(fr, base, own)
    R.ground(1600.0, z=-3.0)
    for n in names:
        eye, tgt, lens, sun = VW.VIEWS[n]
        R.sky(sun_elevation=sun[1], sun_azimuth=sun[0])
        w = lambda q: (*fr.grid_to_blender(q[0], q[1]), q[2])  # noqa: E731
        f = paths.scratch("dining_hammer", "%s_%s%s%s.png" % (VW.NAME, n, lod, "_" + opt("--tag", "") if "--tag" in A else ""))
        R.still(f, R.camera("cam_" + n, w(eye), w(tgt), lens=lens), mode="cpu", size=size, samples=int(opt("--samples", "20")), exposure=-3.15, look="AgX - Medium High Contrast")
        print("[preview]", f)


main()
