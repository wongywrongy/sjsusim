"""SJSU Dining Commons (OSM w25774754) and its bridge to Joe West Hall (w1020998411), from an empty scene.

    node tools/blender.mjs blender/landmarks/dining_commons/build.py

writes dining_commons.blend, override.json, structure.json, dims.json, textures/ and four GLBs in public/models/landmarks:
dining_commons(.|_lod1.)glb and dining_commons_bridge(.|_lod1.)glb. Shape: model.py. Pictures: preview.py."""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)

import kit  # noqa: E402
import model as M  # noqa: E402
from lib import footprint, paths, scene  # noqa: E402

FLATS = {
    "frame": ("#4b4540", 0.45, 0.30), "door_metal": ("#6d675f", 0.45, 0.30), "steel": ("#5a5c5c", 0.40, 0.55), "joint": ("#5e5347", 0.9, 0.0),
    "soffit": ("#a89984", 0.9, 0.0), "cap": ("#2c2a28", 0.6, 0.1), "roof": ("#9ba09d", 0.92, 0.0), "screen": ("#6f756f", 0.6, 0.2),
    "unit": ("#a9adab", 0.55, 0.2), "sign": ("#ece8df", 0.5, 0.0), "vault": ("#5c87a8", 0.45, 0.1), "white": ("#d6d6d0", 0.5, 0.1),
}
TEXTURED = {
    "tan": (("campus_props", "precast_base.png"), None, 2.6, "#fffbfc", 0.88, "#c2b1a1"),
    "grey": (("rec_center", "conc.png"), None, 4.0, "#a3a29c", 0.92, "#9a9994"),
    "ribs": (("rec_center", "conc.png"), ("campus_village", "cv_seam_n.png"), 1.2, "#968a6e", 0.85, "#8d8269"),
    "brick": (("campus_village", "cv_brick.png"), ("campus_village", "cv_brick_n.png"), 2.032, "#a87a70", 0.9, "#5d3a31"),
}


def world(fr, base, parts):
    g = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    y = lambda z: round(base + z, 3)  # noqa: E731
    floors, walls, blocks = parts
    fl = []
    for n, r, z, slope, riser in floors:
        f = {"id": n, "ring": [g(q) for q in r]}
        if slope:
            a, b = g((slope[0], 0.0)), g((slope[2], 0.0))
            f.update(slope=[*a, y(slope[1]), *b, y(slope[3])], riser=round(riser, 3))
        else:
            f["y"] = y(z)
        fl.append(f)
    return {"floors": fl, "walls": [[*g(a), *g(b), y(lo), y(hi)] for a, b, lo, hi in walls], "blocks": [{"ring": [g(q) for q in r], "lo": y(lo), "hi": y(hi)} for r, lo, hi in blocks], "terrain": []}


def main():
    t0 = time.time()
    scene.reset()
    b = footprint.building(M.OSM_ID)
    fr, base = b["frame"], b["manifest"]["baseY"]
    br = footprint.manifest_entry("w%d" % M.BRIDGE_ID)
    bu, bv = fr.game_to_grid(br["anchor"][0], br["anchor"][2])
    assert abs(bv) < 0.05, bv
    k = kit.Kit(M.NAME, FLATS, TEXTURED)
    lib = k.library()
    budgets = {}
    for lod in (0, 1):
        s = "_lod1" if lod else ""
        m = k.mesh(M.NAME + s, lod)
        M.build(m)
        budgets[M.NAME + s] = k.export(m, fr, lib, M.NAME + s, os.path.join(paths.MODELS_LANDMARKS, M.NAME + s + ".glb"))
        w = k.mesh("dining_commons_bridge" + s, lod)
        M.bridge(w, bu, base - br["baseY"])
        budgets["bridge" + s] = k.export(w, fr, lib, "bridge" + s, os.path.join(paths.MODELS_LANDMARKS, "dining_commons_bridge" + s + ".glb"))
        for o in w.objects:                       # stands in its real place in the .blend
            x, y = fr.grid_to_blender(bu, bv)
            o.location = (x, y, br["baseY"] - base)
        if lod:
            for o in m.objects + w.objects:
                o.hide_render = o.hide_viewport = True
    g = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    path = "models/landmarks/%s.glb"
    kit.dump(HERE, "override.json", {
        "w%d" % M.OSM_ID: {"baseY": base, "height": 9.05, "model": {"path": path % M.NAME, "lod1Path": path % (M.NAME + "_lod1")},
                           "collision": {"type": "polygons", "polygons": [[g(q) for q in r] for r in M.collision()]}},
        "w%d" % M.BRIDGE_ID: {"baseY": br["baseY"], "model": {"path": path % "dining_commons_bridge", "lod1Path": path % "dining_commons_bridge_lod1"},
                              "collision": {"type": "none"}}})
    kit.dump(HERE, "structure.json", [{"building": "w%d" % M.OSM_ID, **world(fr, base, M.structure())},
                                      {"building": "w%d" % M.BRIDGE_ID, **world(fr, base, M.bridge_structure())}])
    doors = [{"name": n, "x": g((u, v))[0], "z": g((u, v))[1], "bearingDeg": brg, "width": round(w, 2), "floorY": round(base + a, 2), "topY": round(base + z, 2)}
             for n, u, v, brg, w, a, z in M.DOORS]
    kit.dump(HERE, "dims.json", {"id": "w%d" % M.OSM_ID, "baseY": base, "doors": doors, "guessed": M.GUESSED, "budgets": budgets})
    for d in doors:
        print("[dc] door", d)
    scene.save_blend(os.path.join(HERE, M.NAME + ".blend"))
    print("[dc] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
