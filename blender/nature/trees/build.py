"""Builds every tree model and texture of the game from nothing but this folder.

    node tools/blender.mjs blender/nature/trees/build.py                     everything (about 5 minutes)
    node tools/blender.mjs blender/nature/trees/build.py -- --only plane,elm only these species (reuses the rest)
    node tools/blender.mjs blender/nature/trees/build.py -- --blend          also saves .tmp/trees/trees.blend to look at

Writes public/models/nature/trees/ and public/textures/nature/trees/. Same input, same bytes. Needs Node on the PATH
(pack.mjs compresses the results). Runs in plain Python too, if numpy and Pillow are installed.
"""
import argparse
import importlib.util
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

from treegen import bark, far, glb, model, sprites, view  # noqa: E402
from treegen.core import srgb_to_linear  # noqa: E402
from treegen.images import shrink, to8, write_png  # noqa: E402

RAW = ROOT / ".tmp" / "trees" / "build"


def log(*a):
    print("[trees]", *a, flush=True)


def leaf_sheets(names):
    """Leaf pictures: one PNG pair per sheet, plus the measurements the models need."""
    def one(name):
        color, data, info = sprites.build_sheet(name)
        write_png(RAW / f"leaf_{name}.png", to8(color))
        write_png(RAW / f"leaf_{name}_data.png", to8(shrink(data, 2)))
        # how fast coverage is lost when the picture is shrunk: the shader adds it back
        a, base, loss = color[..., 3], np.mean(color[..., 3] > 0.5), []
        for _ in range(4):
            a = shrink(a, 2)
            lo, hi = 0.0, 1.0
            for _ in range(20):
                t = (lo + hi) / 2
                lo, hi = (t, hi) if np.mean(a > t) > base else (lo, t)
            loss.append(0.5 / max((lo + hi) / 2, 0.02) - 1)
        gain = float(np.clip(np.mean([v / (i + 1) for i, v in enumerate(loss)]), 0, 0.6))
        meta = {"info": info, "mipGain": round(gain, 3)}
        (RAW / f"leaf_{name}.json").write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")
        log("leaf sheet", name, "mip gain", round(gain, 3))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, names))


def bark_layers():
    for name in bark.ORDER:
        color, data = bark.layer(name)
        write_png(RAW / f"bark_{name}.png", to8(color))
        # normal x, y, roughness, cavity
        d = np.dstack([data[..., :2] * 0.5 + 0.5, data[..., 2:]])
        write_png(RAW / f"bark_{name}_data.png", to8(d))
    log("bark", len(bark.ORDER), "layers")


def load_sheet(name):
    from treegen.images import read_rgba
    color = read_rgba(RAW / f"leaf_{name}.png")
    data = read_rgba(RAW / f"leaf_{name}_data.png")
    ao = data[..., 2:3].repeat(2, 0).repeat(2, 1)
    lin = np.dstack([srgb_to_linear(color[..., :3]) * ao, color[..., 3]])
    return view.pyramid(lin), json.loads((RAW / f"leaf_{name}.json").read_text(encoding="utf-8"))["info"]


def load_bark(name):
    from treegen.images import read_rgba
    c = read_rgba(RAW / f"bark_{name}.png")[..., :3].astype(np.float64)
    c = srgb_to_linear(shrink(c, 16))
    return np.dstack([c, np.ones(c.shape[:2])]).astype(np.float32)


def one_tree(kind, i, sheet, info, bk):
    t = time.time()
    spec, lods, size = model.build(kind, i, info)
    name = f"{kind}_{i}"
    glb.write(RAW / f"{name}.glb", list(zip(model.LEVELS, lods)), name)
    color, vis, rows = far.paint(lods[0], sheet, bk)
    for part, c, v in zip(("level", "raised"), color, vis):
        write_png(RAW / f"far_{name}_{part}.png", to8(c))
        write_png(RAW / f"far_{name}_{part}_vis.png", to8(v))
    meta = {
        "kind": kind, "sheet": spec["sheet"], "bark": spec["bark"], "second": spec.get("second", spec["bark"]),
        "height": round(size["height"], 3), "radius": round(size["radius"], 3), "base": round(size["base"], 3), "dbh": round(spec.get("dbh", spec.get("girth", [[0, 0.15]])[0][1] * 2), 3),
        "triangles": [int(len(a["tri"])) for a in lods], "vertices": [int(len(a["pos"])) for a in lods],
        "far": [[round(v, 3) for v in r] for r in rows],
    }
    (RAW / f"{name}.json").write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")
    log(f"{name:14s} {size['height']:5.1f} m  r {size['radius']:4.1f}  hi {meta['triangles'][0]:6d}  near {meta['triangles'][1]:6d}  mid {meta['triangles'][2]:5d}  {time.time() - t:5.1f} s")
    return name, lods[0], spec


def save_blend(built):
    import bpy
    x = 0.0
    for name, a, spec in built:
        me = bpy.data.meshes.new(name)
        me.from_pydata(a["pos"].tolist(), [], a["tri"].tolist())
        uv = me.uv_layers.new(name="UVMap")
        loops = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", loops)
        q = a["uv"][loops].copy()
        q[:, 1] = 1 - q[:, 1]
        uv.data.foreach_set("uv", q.ravel().astype(np.float32))
        leaf = a["data"][a["tri"][:, 0], 0] > 0.5
        for file in (f"bark_{spec['bark']}.png", f"leaf_{spec['sheet']}.png"):
            mat = bpy.data.materials.get(file)
            if not mat:
                mat = bpy.data.materials.new(file)
                nt = mat.node_tree
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = bpy.data.images.load(str(RAW / file))
                bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
                nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            me.materials.append(mat)
        me.polygons.foreach_set("material_index", leaf.astype(np.int32))
        ob = bpy.data.objects.new(name, me)
        x += 2 * a["pos"][:, 0].max()
        ob.location.x = x
        x += 2
        bpy.context.scene.collection.objects.link(ob)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / ".tmp" / "trees" / "trees.blend"), compress=True)


def main():
    inside = importlib.util.find_spec("bpy") is not None
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [] if inside else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="species to rebuild, comma separated (and 'bark')")
    ap.add_argument("--no-pack", action="store_true")
    ap.add_argument("--blend", action="store_true")
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args(argv)
    if inside:
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
    t0 = time.time()
    RAW.mkdir(parents=True, exist_ok=True)
    only = [k for k in args.only.split(",") if k]
    todo = [(k, i) for k, i in model.variants() if not only or k in only or f"{k}_{i}" in only]
    sheets = sorted({model.spec_of(k, i)["sheet"] for k, i in todo}, key=sprites.ORDER.index)
    leaf_sheets(sheets)
    if not only or "bark" in only or not (RAW / "bark_boots.png").exists():
        bark_layers()
    loaded = {s: load_sheet(s) for s in sheets}
    both = lambda k, i: [model.spec_of(k, i)[b] for b in ("bark", "second") if b in model.spec_of(k, i)]
    barks = {b: load_bark(b) for b in {b for k, i in todo for b in both(k, i)}}
    with ThreadPoolExecutor(args.threads) as pool:
        jobs = [pool.submit(one_tree, k, i, *loaded[model.spec_of(k, i)["sheet"]], [barks[b] for b in both(k, i)]) for k, i in todo]
        built = [j.result() for j in jobs]
    if args.blend:
        save_blend(built)
    log(f"models done in {time.time() - t0:.0f} s")
    if not args.no_pack:
        subprocess.run(["node", str(HERE / "pack.mjs"), str(RAW)], check=True, cwd=ROOT)
    log(f"all done in {time.time() - t0:.0f} s")


main()
