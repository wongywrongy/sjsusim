"""Builds one hall from an empty scene: textures, .blend, both GLBs, override.json and dims.json.

    node tools/blender.mjs blender/landmarks/<name>/build.py [-- options]

writes  blender/landmarks/<name>/<name>.blend, textures/*.png
        public/models/landmarks/<name>.glb        the full model
        public/models/landmarks/<name>_lod1.glb   the far model
        override.json (manifest lines for the lead), dims.json (doors, raised floors, budgets)

All shapes and numbers are in model.py, the textures in tex.py. Options: --keep-tex (reuse textures/), --lod0 (skip the
far model), --preview <views...> (CPU pictures straight after building, see preview.py).
"""
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), os.path.abspath(os.path.join(HERE, "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402

import model as M  # noqa: E402
import tex  # noqa: E402
from lib import footprint, geo, gltf, mats, paths, scene  # noqa: E402
import flat_tiles  # noqa: E402

flat_tiles.install(geo.Mesh)

NAME = M.NAME
KEY = "w%d" % M.OSM_ID
TEX = os.path.join(HERE, "textures")
OUT = os.path.join(paths.MODELS_LANDMARKS, NAME + ".glb")
OUT1 = os.path.join(paths.MODELS_LANDMARKS, NAME + "_lod1.glb")


def cutout(mat):
    """Alpha of the base image as a hard edge (glTF alphaMode MASK)."""
    nt = mat.node_tree
    img = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    r = nt.nodes.new("ShaderNodeMath")
    r.operation = "ROUND"
    nt.links.new(img.outputs["Alpha"], r.inputs[0])
    nt.links.new(r.outputs[0], bsdf.inputs["Alpha"])
    return mat


def materials(small=False):
    """{name: material}, {name: texture size in meters} for the near or the far model."""
    out, size = {}, {}
    for f in tex.materials(TEX, small):
        k = f["name"]
        m = mats.pbr(NAME + "_" + k + ("_far" if small else ""), base=f["base"], normal=f.get("normal"), orm=f.get("orm"), roughness=f.get("roughness", 0.9),
                     metallic=0.0, double_sided=f.get("double", False))
        if f.get("cutout"):
            cutout(m)
        out[k] = m
        if f.get("meters"):
            size[k] = f["meters"]
    return out, size


def export(path, objs, quality):
    """Plain float GLB from Blender, then pack.mjs (quantize + meshopt)."""
    raw = paths.scratch("historic_halls", os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, objs, compression=None, image_quality=quality)
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path, NAME + "/build.py"], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    print(gltf.summary(rep))
    print("  bbox matches the scene within %.4f m" % worst)
    return {"file": paths.rel(path).replace("\\", "/"), "MB": round(rep["bytes"] / 1048576, 2), "triangles": rep["triangles"], "drawCalls": rep["primitives"],
            "textureMemoryMB": round(rep["textureMemoryMB"], 1)}


def bearing(fr, du, dv):
    e, n = du * fr.c - dv * fr.s, du * fr.s + dv * fr.c
    return round(math.degrees(math.atan2(e, n)) % 360, 1)


def compact(o, ind=0):
    """JSON with short lists kept on one line."""
    flat = json.dumps(o, ensure_ascii=False)
    if len(flat) + ind < 150 or not isinstance(o, (dict, list)):
        return flat
    pad = " " * (ind + 2)
    if isinstance(o, dict):
        return "{\n" + ",\n".join(pad + json.dumps(k) + ": " + compact(v, ind + 2) for k, v in o.items()) + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + compact(v, ind + 2) for v in o) + "\n" + " " * ind + "]"


def write_json(fr, base, budgets):
    game = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    over = {KEY: {"baseY": base, "model": {"path": "models/landmarks/%s.glb" % NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % NAME},
                  "collision": {"type": "polygons", "polygons": [[game(q) for q in ring] for ring in M.collision()]}}}
    doors = []
    for i, (name, u, v, d, w, z0, z1, nodes, src, main, note) in enumerate(M.doors(), 1):
        x, z = game((u, v))
        doors.append({"id": "%s:%d" % (KEY, i), "name": name, "x": round(x, 2), "z": round(z, 2), "bearingDeg": bearing(fr, *d), "width": round(w, 2),
                      "floorY": round(base + z0, 2), "topY": round(base + z1, 2), "main": main, "nodes": nodes, "source": src, "note": note})
    floors = [dict(f, y=[round(base + y, 2) for y in f["y"]] if isinstance(f["y"], (list, tuple)) else round(base + f["y"], 2),
                   outline=[game(q) for q in f["outline"]]) for f in M.floors()]
    dims = {"about": "Written by blender/landmarks/%s/build.py. Positions are world x, z; heights are world Y; bearingDeg is the way you face walking out. "
                     "raisedFloors are outdoor steps and landings (also in structure.json, whose blocks replace the solid polygons of override.json once merged): y is one height, or [top, bottom] for steps and ramps." % NAME,
            "id": KEY, "frame": {"x": fr.ax, "z": fr.az, "uAxisBearingDeg": bearing(fr, 1, 0), "vAxisBearingDeg": bearing(fr, 0, 1)},
            "model": {"baseY": base, "note": "model y = world Y - baseY"}, "doors": doors, "collisionPolygons": [{"index": i, "name": n, "solidUntilFloorsExist": f} for i, (n, _, f) in enumerate(M.solids())], "raisedFloors": floors, "estimated": M.GUESSED, "budgets": budgets}
    for name, data in (("override.json", over), ("dims.json", dims)):
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(compact(data) + "\n")
    write_structure(fr, base)
    for d in doors:
        print("    door %-14s x %.2f z %.2f floor %.2f faces %.1f, %.2f m wide [%s]" % (d["name"], d["x"], d["z"], d["floorY"], d["bearingDeg"], d["width"], d["source"]))


def write_structure(fr, base):
    """structure.json: outdoor floors, thin walls and solid blocks in world meters (type Structure in shared/types.ts)."""
    st = M.structure()
    g = lambda q: [round(c, 3) + 0.0 for c in fr.grid_to_game(*q)]  # noqa: E731
    y = lambda z: round(base + z, 2)  # noqa: E731

    def level(f):
        if "slope" in f:
            a, za, b, zb = f["slope"]
            return {"slope": [*g(a), y(za), *g(b), y(zb)]}
        return {"y": y(f["y"])}

    floors = []
    for f in st["floors"]:
        o = {"id": f["id"], "ring": [g(q) for q in f["ring"]], **level(f)}
        if "riser" in f:
            o["riser"] = round(f["riser"], 3)
        floors.append(o)
    out = {"building": KEY, "floors": floors, "walls": [[*g(w[:2]), *g(w[2:4]), y(w[4]), y(w[5])] for w in st["walls"]],
           "blocks": [{"ring": [g(q) for q in r], "lo": y(a), "hi": y(b)} for r, a, b in st["blocks"]]}
    if st.get("terrain"):
        out["terrain"] = [{"name": t["name"], "ring": [g(q) for q in t["ring"]], **level(t)} for t in st["terrain"]]
    with open(os.path.join(HERE, "structure.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(compact(out) + "\n")


def main():
    args = paths.script_args()
    t0 = time.time()
    scene.reset()
    b = footprint.building(M.OSM_ID)
    fr = b["frame"]
    if abs(math.degrees(fr.theta) - M.THETA) > 0.02:
        raise RuntimeError("the footprint frame moved: theta %.4f, model.py was measured at %.4f" % (math.degrees(fr.theta), M.THETA))
    if "--keep-tex" not in args:
        tex.make(TEX)
        print("[build] textures %.1f s" % (time.time() - t0))
    budgets = {}
    objs = {}
    for lod in (0, 1):
        if lod and "--lod0" in args:
            continue
        m = M.build(lod)
        lib, size = materials(bool(lod))
        m.to_object(fr, lib, scene.collection(NAME + ("_lod1" if lod else "")), tex_scale=size)
        objs[lod] = list(m.objects)
        print("[build] lod%d %d triangles in the script, %d zero-area faces left out, %.1f s" % (lod, m.tri_count(), m.skipped, time.time() - t0))
        if lod == 0:
            os.makedirs(os.path.dirname(OUT), exist_ok=True)
    far = objs.get(1, [])
    for o in far:
        o.hide_render = True
    scene.save_blend(paths.landmark(NAME, NAME + ".blend"))
    budgets["near"] = export(OUT, objs[0], 90)
    if far:
        for o in far:
            o.hide_render = False
        budgets["far"] = export(OUT1, far, 84)
        for o in far:
            o.hide_render = True
    write_json(fr, b["manifest"]["baseY"], budgets)
    print("[build] done in %.1f s" % (time.time() - t0))
    if "--preview" in args:
        import preview

        preview.render(**preview.parse(args[args.index("--preview") + 1:]))


if __name__ == "__main__":
    main()
