"""Builds the four Campus Village halls from an empty scene.

    node tools/blender.mjs blender/landmarks/campus_village/build.py                all four, full and lod1
    node tools/blender.mjs blender/landmarks/campus_village/build.py -- c b         only these (a, b, c, 2)
    ... -- --no-export      stop after the .blend, for quick looks

Writes campus_village_{a,b,c,2}.blend here and campus_village_{a,b,c,2}[_lod1].glb in public/models/landmarks/.
"""
import importlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path[:0] = [HERE, os.path.abspath(os.path.join(HERE, "..", ".."))]
from lib import footprint, gltf, paths, scene  # noqa: E402

import blend  # noqa: E402
import kit  # noqa: E402
import params  # noqa: E402
import tex  # noqa: E402

BUDGET = {0: (120000, 4.0), 1: (8000, 1.0)}          # triangles, MB
MODULE = {"a": "hall_a", "b": "hall_b", "c": "hall_c", "2": "hall_cv2"}


def export(path, o):
    """Plain floats out of Blender, then pack.mjs (16-bit positions, meshopt). Returns the read-back report."""
    raw = os.path.join(paths.REPO, ".tmp", "campus_village", "raw_" + os.path.basename(path))
    os.makedirs(os.path.dirname(raw), exist_ok=True)
    gltf.export_glb(raw, [o], compression=None, extra={"export_vertex_color": "MATERIAL", "export_extras": True})
    subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], check=True, cwd=paths.REPO)
    os.remove(raw)
    rep = gltf.inspect(path)
    print(gltf.summary(rep))
    print("     bbox check: largest difference %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox([o]), 0.004))
    return rep


def main():
    args = paths.script_args()
    names = [a for a in args if a in params.WAY] or list(params.WAY)
    texs = tex.all_textures()
    report = {}
    for n in names:
        t0 = time.time()
        b = footprint.building(params.WAY[n])
        scene.reset()
        objs = []
        for lod in (0, 1):
            k = kit.Kit(params.NAME[n] + ("_lod1" if lod else ""), lod, params.BASE_Y[n])
            importlib.import_module(MODULE[n]).build(k)
            tx = dict(texs)
            if lod:
                tx.update(blend.far_textures(k, tex.DIR))
            o, density, bad = blend.to_object(k, b["theta"], tx, scene.collection("lod1" if lod else "full"))
            objs.append(o)
            print("[cv] %-22s %6d triangles  lightmap %.1f texels/m at %d  invalid=%s" % (k.name, k.tris(), density, kit.LM, bad))
            print("     " + "  ".join("%s %d" % (a, c) for a, c in k.tally.most_common()))
        blend_path = os.path.join(HERE, params.NAME[n] + ".blend")
        scene.save_blend(blend_path)
        if "--no-export" not in args:
            for lod, o in enumerate(objs):
                out = os.path.join(paths.MODELS_LANDMARKS, o.name + ".glb")
                rep = export(out, o)
                size = os.path.getsize(out)
                report[o.name] = dict(triangles=rep["triangles"], mb=round(size / 1048576, 3), draws=rep["primitives"], bbox=rep["bbox"])
                if rep["triangles"] > BUDGET[lod][0] or size > BUDGET[lod][1] * 1048576:
                    raise RuntimeError("%s is over budget: %d triangles, %.2f MB" % (o.name, rep["triangles"], size / 1048576))
        print("[cv] %s done in %.1f s" % (params.NAME[n], time.time() - t0))
    print("[cv] report " + json.dumps(report))


main()
