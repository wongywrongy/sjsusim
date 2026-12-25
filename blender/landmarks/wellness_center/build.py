"""Student Wellness Center (OSM w411545037): builds everything from an empty scene.

    node tools/blender.mjs blender/landmarks/wellness_center/build.py

writes wellness_center.blend, override.json, structure.json, dims.json and textures/ here, and
public/models/landmarks/wellness_center.glb and wellness_center_lod1.glb. Shapes: model.py. Pictures: preview.py.
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)

import bpy  # noqa: E402

import kit  # noqa: E402
import mats  # noqa: E402
import model as M  # noqa: E402
from lib import footprint, gltf, paths, scene  # noqa: E402

KEY = "w%d" % M.OSM_ID


def pack(path, objs):
    raw = paths.scratch("wellness_washington", "raw_" + os.path.basename(path))
    gltf.export_glb(raw, objs, compression=None, image_format="WEBP", image_quality=84, extra={"export_vertex_color": "MATERIAL"})
    subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], check=True, cwd=paths.REPO)
    os.remove(raw)
    bpy.context.view_layer.update()
    rep = gltf.inspect(path)
    print("[wc] bbox error %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox(objs), tol=0.005))
    print(gltf.summary(rep))
    return {"triangles": rep["triangles"], "drawCalls": rep["primitives"], "MB": round(rep["bytes"] / 1048576, 2)}


def write(fr, base, budgets):
    g = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    dump = lambda name, d: open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n").write(json.dumps(d, indent=1) + "\n")  # noqa: E731
    dump("override.json", {KEY: {"baseY": base, "model": {"path": "models/landmarks/%s.glb" % M.NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % M.NAME},
                                 "collision": {"type": "polygons", "polygons": [[g(q) for q in r] for r in M.collision()]}}})
    body = M.collision()[0]
    dump("structure.json", {"building": KEY, "floors": [{"id": n, "ring": [g(q) for q in r], "y": round(base + M.FLOOR - 0.01, 3)} for n, r in M.aprons()],
                            "walls": [], "blocks": [],
                            "terrain": [{"name": "under the wellness center", "ring": [g(q) for q in body], "y": round(base - 0.05, 3)}]
                            + [{"name": "under the " + n.replace("_", " "), "ring": [g(q) for q in r], "y": round(base - 0.02, 3)} for n, r in M.aprons()]})
    doors = [{"name": n, "x": g((u, v))[0], "z": g((u, v))[1], "bearingDeg": 59 if d[0] > 0 else 239, "width": round(w, 2), "floorY": round(base + z0, 2), "topY": round(base + z1, 2)}
             for n, u, v, d, w, z0, z1 in M.DOORS]
    dump("dims.json", {"id": KEY, "baseY": base, "doors": doors, "guessed": M.GUESSED, "budgets": budgets})
    for d in doors:
        print("[wc] door", d)


def main():
    t0 = time.time()
    scene.reset()
    b = footprint.building(M.OSM_ID)
    fr = b["frame"]
    folder = os.path.join(HERE, "textures")
    os.makedirs(folder, exist_ok=True)
    tex = {}
    for n in ("su_panel_base", "su_panel_normal"):
        tex[n] = os.path.join(folder, n + ".png")
        if not os.path.exists(tex[n]):
            shutil.copyfile(paths.landmark("student_union", "textures", n + ".png"), tex[n])
    tex.update(mats.palette(folder))
    objs, budgets = [], {}
    for lod in (0, 1):
        m = kit.Model(lod)
        M.build(m)
        o = m.s.to_objects(fr, mats.make(tex, lod), scene.collection(M.NAME + ("_lod1" if lod else "")), 0.0008, m.pivots)
        print("[wc] lod%d %d triangles, %.1f s" % (lod, m.s.tri_count(), time.time() - t0))
        objs.append(o)
        bpy.context.view_layer.update()
        budgets["far" if lod else "near"] = pack(os.path.join(paths.MODELS_LANDMARKS, M.NAME + ("_lod1.glb" if lod else ".glb")), o)
    for o in objs[1]:
        o.hide_render = o.hide_viewport = True
    write(fr, b["manifest"]["baseY"], budgets)
    scene.save_blend(os.path.join(HERE, M.NAME + ".blend"))
    print("[wc] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
