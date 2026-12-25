"""Diaz Compean Student Union (OSM w25774831): one command builds everything from an empty scene.

    node tools/blender.mjs blender/landmarks/student_union/build.py
    node tools/blender.mjs blender/landmarks/student_union/build.py -- --only west,link --no-export

Writes student_union.blend, dims.json, override.json (for the manifest) and textures/ next to this file, and
public/models/landmarks/student_union.glb and student_union_lod1.glb.
Same input, same result: every random choice comes from params.SEED.
"""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)

from lib import footprint, gltf, paths, scene  # noqa: E402

import params as P  # noqa: E402
import kit  # noqa: E402
import mats  # noqa: E402
import tex  # noqa: E402

ZONES = ["west", "north", "link", "centre", "east", "site"]


def frame():
    """Building grid at the manifest anchor. Only x and z are used: heights in this model are world heights."""
    b = footprint.building(P.OSM_WAY)
    return b, footprint.Frame(b["anchor"], math.radians(P.THETA_DEG))


def build(lod, zones, fr, materials, coll):
    m = kit.Model(lod)
    for z in zones:
        t = time.time()
        n = m.s.tri_count()
        mod = __import__("zone_" + z)
        mod.build(m)
        print("[su] lod%d %-7s %6d triangles  %.1f s" % (lod, z, m.s.tri_count() - n, time.time() - t))
    return m, m.s.to_objects(fr, materials, coll, 0.0008, m.pivots)


def pack(path, objs):
    """Export plain floats, then let pack.mjs snap, quantize and compress. Blender's own meshopt export rounds
    positions this far from the origin to 16 mm, too coarse for panel joints."""
    import subprocess
    raw = os.path.join(paths.REPO, ".tmp", "student_union", "raw_" + os.path.basename(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    gltf.export_glb(raw, objs, compression=None, image_format="WEBP", image_quality=84, extra={"export_vertex_color": "MATERIAL"})
    subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], check=True, cwd=paths.REPO)
    os.remove(raw)


def main():
    import bpy
    args = paths.script_args()
    only = [a.split("=", 1)[1] if "=" in a else args[args.index(a) + 1] for a in args if a.startswith("--only")]
    zones = only[0].split(",") if only else ZONES
    export = "--no-export" not in args
    t0 = time.time()
    scene.reset()
    b, fr = frame()
    print("[su] anchor", b["anchor"], b["anchor_source"])
    textures = tex.make_all(os.path.join(HERE, "textures"), P.SEED, mats.FLAT, mats.CELLS)
    print("[su] textures %.1f s" % (time.time() - t0))
    out0 = os.path.join(paths.MODELS_LANDMARKS, "student_union.glb")
    out1 = os.path.join(paths.MODELS_LANDMARKS, "student_union_lod1.glb")
    m0, o0 = build(0, zones, fr, mats.make(textures, 0), scene.collection("student_union"))
    m1, o1 = build(1, zones, fr, mats.make(textures, 1), scene.collection("student_union_lod1"))
    import dims
    dims.write(os.path.join(HERE, "dims.json"), fr, m0)
    dims.write_override(os.path.join(HERE, "override.json"), fr)
    if export:
        for path, objs in ((out0, o0), (out1, o1)):
            bpy.context.view_layer.update()
            pack(path, objs)
            rep = gltf.inspect(path)
            print("[su] bbox error %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox(objs), tol=0.005))
            print(gltf.summary(rep))
    lc = bpy.data.collections["student_union_lod1"]
    lc.hide_render = True
    lc.hide_viewport = True
    size = scene.save_blend(os.path.join(HERE, "student_union.blend"))
    print("[su] .blend %.2f MB, lightmap %s, total %.1f s" % (size / 1048576, getattr(m0.s, "lightmap", None), time.time() - t0))


if __name__ == "__main__":
    main()
