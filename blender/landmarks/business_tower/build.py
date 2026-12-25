"""Business Tower (w25774833) and Boccardo Business Center (w25774691), one group around a sunken court, from an empty scene:

    node tools/blender.mjs blender/landmarks/business_tower/build.py [-- --draft]      (--draft: near models and .blend only)

writes business_tower.blend, structure.json, override.json, textures/rib*.png and, in public/models/landmarks/, business_tower.glb,
business_tower_boccardo.glb and their _lod1. Every GLB has its origin at its manifest anchor and the base height given in override.json.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402

import boccardo  # noqa: E402
import kit  # noqa: E402
import tower  # noqa: E402
from lib import footprint, paths, scene  # noqa: E402

PARTS = (("business_tower", 25774833, tower, 42.5), ("business_tower_boccardo", 25774691, boccardo, 18.95))


def main():
    draft = "--draft" in paths.script_args()
    t0 = time.time()
    scene.reset()
    files = kit.textures()
    override, sites, meshes = {}, [], []
    for name, wid, mod, height in PARTS:
        b = footprint.building(wid)
        for lod in (0, 1):
            m = kit.Kit(name + ("_lod1" if lod else ""), lod, mod.BASE)
            mod.build(m)
            m.to_object(b["frame"], kit.materials("bt" if mod is tower else "bbc", files, lod), scene.collection(m.name))
            print("[%s] %d triangles, %s, %d thin faces skipped" % (m.name, m.tri_count(), "/".join(m.mats), m.skipped))
            meshes.append(m)
            if not lod:
                for d, p, n, w in m.doors:
                    x, z = b["frame"].grid_to_game(p[0], p[1])
                    print("  door %-46s x %.2f  y %.2f  z %.2f  width %.2f" % (d, x, p[2], z, w))
        s = kit.Site("w%d" % wid, b["frame"])
        mod.structure(s)
        sites.append(s.data)
        rings = [q["ring"] for q in s.data["blocks"][:1]]
        override["w%d" % wid] = {"baseY": mod.BASE, "height": height, "model": {"path": "models/landmarks/%s.glb" % name, "lod1Path": "models/landmarks/%s_lod1.glb" % name},
                                 "collision": {"type": "polygons", "polygons": rings}}
    kit.write_json(os.path.join(HERE, "structure.json"), {"structures": sites})
    kit.write_json(os.path.join(HERE, "override.json"), override)
    # Boccardo stands where it belongs next to the tower in the .blend, and goes back to the origin for its export
    a, b = (footprint.building(w)["anchor"] for _, w, _, _ in PARTS)
    shift = (b[0] - a[0], -(b[1] - a[1]), boccardo.BASE - tower.BASE)
    for m in meshes:
        for o in m.objects:
            if "boccardo" in m.name:
                o.location = shift
            o.hide_render = o.hide_viewport = bool(m.lod)
    scene.save_blend(os.path.join(HERE, "business_tower.blend"))
    if not draft:
        for m in meshes:
            for o in m.objects:
                o.location = (0, 0, 0)
                o.hide_viewport = False
            bpy.context.view_layer.update()
            kit.export(m, os.path.join(paths.MODELS_LANDMARKS, m.name + ".glb"), "tower_joewest")
    print("[business_tower] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
