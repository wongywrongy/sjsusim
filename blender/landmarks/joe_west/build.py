"""Joe West Hall (w25774755) from an empty scene:

    node tools/blender.mjs blender/landmarks/joe_west/build.py [-- --draft]      (--draft: .blend and data files only, no GLB)

writes joe_west.blend, structure.json, override.json and public/models/landmarks/joe_west.glb + _lod1. The kit, materials and textures are
those of blender/landmarks/business_tower.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, "..", "business_tower"), os.path.join(HERE, "..", ".."), HERE):
    p = os.path.abspath(p)
    if p not in sys.path:
        sys.path.insert(0, p)

import hall  # noqa: E402
import kit  # noqa: E402
from lib import footprint, paths, scene  # noqa: E402

NAME, WID, HEIGHT = "joe_west", 25774755, 40.0


def main():
    t0 = time.time()
    scene.reset()
    files = kit.textures()
    b = footprint.building(WID)
    meshes = []
    for lod in (0, 1):
        m = kit.Kit(NAME + ("_lod1" if lod else ""), lod, hall.BASE)
        hall.build(m)
        m.to_object(b["frame"], kit.materials("jw", files, lod), scene.collection(m.name))
        print("[%s] %d triangles, %s, %d thin faces skipped" % (m.name, m.tri_count(), "/".join(m.mats), m.skipped))
        meshes.append(m)
    for d, p, n, w in meshes[0].doors:
        x, z = b["frame"].grid_to_game(p[0], p[1])
        print("  door %-46s x %.2f  y %.2f  z %.2f  width %.2f" % (d, x, p[2], z, w))
    s = kit.Site("w%d" % WID, b["frame"])
    hall.structure(s)
    kit.write_json(os.path.join(HERE, "structure.json"), s.data)
    kit.write_json(os.path.join(HERE, "override.json"), {"w%d" % WID: {
        "baseY": hall.BASE, "height": HEIGHT, "model": {"path": "models/landmarks/%s.glb" % NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % NAME},
        "collision": {"type": "polygons", "polygons": [s.data["blocks"][0]["ring"]]}}})
    for m in meshes:
        for o in m.objects:
            o.hide_render = o.hide_viewport = bool(m.lod)
    scene.save_blend(os.path.join(HERE, NAME + ".blend"))
    if "--draft" not in paths.script_args():
        for m in meshes:
            for o in m.objects:
                o.hide_viewport = False
            kit.export(m, os.path.join(paths.MODELS_LANDMARKS, m.name + ".glb"), "tower_joewest")
    print("[joe_west] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
