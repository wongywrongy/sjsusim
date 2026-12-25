"""Builds the Engineering building from an empty scene: textures, .blend, both GLBs, override.json and dims.json.

    node tools/blender.mjs blender/landmarks/engineering/build.py [-- --keep-tex --lod0 --preview <views...>]

Numbers are in dims.py, shapes in model.py on top of kit.py, textures in tex.py, preview cameras in preview.py.
"""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import dims as D  # noqa: E402
import model as M  # noqa: E402
import tex  # noqa: E402
from lib import footprint, gltf, paths, scene  # noqa: E402

NAME = D.NAME
OUT = os.path.join(paths.MODELS_LANDMARKS, NAME + ".glb")
OUT1 = os.path.join(paths.MODELS_LANDMARKS, NAME + "_lod1.glb")


def frame():
    b = footprint.manifest_entry(D.KEY)
    a = b["anchor"]
    if math.hypot(a[0] - D.ANCHOR[0], a[2] - D.ANCHOR[1]) > 0.05:
        raise RuntimeError("the manifest anchor moved to %s; the numbers in dims.py were measured from %s" % (a, D.ANCHOR))
    return footprint.Frame(D.ANCHOR, math.radians(D.THETA))


def export(path, objs, quality):
    raw = paths.scratch(NAME, os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, objs, compression=None, image_quality=quality)
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path, NAME + "/build.py"], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    print(gltf.summary(rep))
    print("  bbox matches the scene within %.4f m" % worst)
    return {"file": paths.rel(path).replace("\\", "/"), "MB": round(rep["bytes"] / 1e6, 2), "triangles": rep["triangles"], "drawCalls": rep["primitives"],
            "textureMemoryMB": round(rep["textureMemoryMB"], 1)}


def compact(o, ind=0):
    """JSON with short lists kept on one line."""
    one = json.dumps(o, ensure_ascii=False)
    if len(one) + ind < 150 or not isinstance(o, (dict, list)):
        return one
    pad = " " * (ind + 2)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + compact(v, ind + 2) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + compact(v, ind + 2) for v in o) + "\n" + " " * ind + "]"


def write_json(fr, budgets):
    game = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    solids = M.collision()
    over = {D.KEY: {"baseY": D.BASE_Y, "model": {"path": "models/landmarks/%s.glb" % NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % NAME},
                    "collision": {"type": "polygons", "polygons": [[game(q) for q in ring] for _, ring in solids]}}}
    doors = []
    for i, (name, u, v, d, w, h, main, src) in enumerate(M.doors(), 1):
        x, z = game((u, v))
        e, n = d[0] * fr.c - d[1] * fr.s, d[0] * fr.s + d[1] * fr.c
        doors.append({"id": "%s:%d" % (D.KEY, i), "name": name, "x": round(x, 2), "z": round(z, 2), "bearingDeg": round(math.degrees(math.atan2(e, n)) % 360, 1), "width": w,
                      "floorY": D.BASE_Y, "topY": round(D.BASE_Y + h, 2), "main": main, "source": src})
    dims = {"about": "Written by blender/landmarks/engineering/build.py. World metres; bearingDeg is the way you face walking out.", "id": D.KEY,
            "model": {"baseY": D.BASE_Y, "note": "model y = world Y - baseY"}, "doors": doors,
            "driveThrough": {"from": game((sum(D.DRIVE) / 2, D.N_FACE)), "to": game((sum(D.DRIVE) / 2, D.N_YARD)), "width": round(D.DRIVE[1] - D.DRIVE[0] - 0.36, 2), "height": D.DRIVE_TOP - 0.35},
            "collisionPolygons": [n for n, _ in solids], "estimated": D.ESTIMATED, "budgets": budgets}
    for name, data in (("override.json", over), ("dims.json", dims)):
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(compact(data) + "\n")


def main():
    args = paths.script_args()
    t0 = time.time()
    scene.reset()
    fr = frame()
    files = tex.make(os.path.join(HERE, "textures"), "--keep-tex" in args)
    print("[build] textures %.1f s" % (time.time() - t0))
    objs, budgets = {}, {}
    for lod in (0, 1):
        if lod and "--lod0" in args:
            continue
        m = M.build(lod)
        m.to_object(fr, tex.materials(files, bool(lod)), scene.collection(NAME + ("_lod1" if lod else "")), tex_scale=tex.SIZE)
        objs[lod] = list(m.objects)
        print("[build] lod%d %d triangles, %d zero-area faces left out, %.1f s" % (lod, m.tri_count(), m.skipped, time.time() - t0))
        print("        " + ", ".join("%s %d" % q for q in m.zones.items()))
    for o in objs.get(1, []):
        o.hide_render = True
    scene.save_blend(paths.landmark(NAME, NAME + ".blend"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    budgets["near"] = export(OUT, objs[0], 88)
    if 1 in objs:
        for o in objs[1]:
            o.hide_render = False
        budgets["far"] = export(OUT1, objs[1], 88)
        for o in objs[1]:
            o.hide_render = True
        write_json(fr, budgets)
    print("[build] done in %.1f s" % (time.time() - t0))
    if "--preview" in args:
        import preview

        preview.render(**preview.parse(args[args.index("--preview") + 1:]))


if __name__ == "__main__":
    main()
