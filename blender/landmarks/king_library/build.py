"""Dr. Martin Luther King Jr. Library (OSM w25774796), exterior. Builds everything from an empty scene:

    node tools/blender.mjs blender/landmarks/king_library/build.py                      build + export + read-back checks
    node tools/blender.mjs blender/landmarks/king_library/build.py -- views             the same, then CPU previews
    node tools/blender.mjs --gpu blender/landmarks/king_library/build.py -- views optix previews on the 4090 (GPU lock)

Writes, next to this file: king_library.blend, dims.json (for the interior), override.json (for the lead), textures/;
and in public/models/landmarks/: king_library.glb, king_library_lod1.glb, king_library_canopy.glb,
king_library_canopy_lod1.glb. The campus canopy is its own OSM entry (w973338176), so it is its own small model.

    params.py    every number, with its source        kit.py       mesh pieces, palettes, draw-call bookkeeping
    exterior.py  the building, area by area           inside.py    what shows behind the glass (object interior_hint)
    textures.py  computed images                      materials.py the four materials      pack.mjs  compression
    dims.py      dims.json and override.json          preview.py   cameras        check.py  lidar and outline check
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)

from lib import footprint, gltf, paths, scene, uv  # noqa: E402

import dims  # noqa: E402
import exterior  # noqa: E402
import inside  # noqa: E402
import materials  # noqa: E402
import params as P  # noqa: E402
import terrain  # noqa: E402
import textures  # noqa: E402

NAME = "king_library"


def shared_layout(parts, cell, margin):
    """One lightmap layout for all objects of a GLB (uv.Islands per file, not per object)."""
    from lib.geo import mul, newell, norm
    isl = uv.Islands(cell)
    base, k = [], 0
    for p in parts:
        base.append(k)
        for fi, f in enumerate(p.faces):
            pts = [p.verts[i] for i in f]
            ex = p.fisl[fi]
            if isinstance(ex, tuple):
                isl.add_xy(k, (p.name, ex[0]), ex[1])
            else:
                isl.add(k, pts, norm(newell(pts)), sub=(p.name, ex or 0))
            k += 1
    uv1, info = isl.layout(margin)
    for p, b in zip(parts, base):
        p._uv0 = [list(q) for q in p.fuv]
        p._uv1 = [uv1[b + fi] for fi in range(len(p.faces))]
        p.lightmap = info
    return info


def to_objects(parts, frame, mats, coll, base_y, shift=(0.0, 0.0), hinge=None):
    objs = []
    for p in parts:
        if not p.faces:
            continue
        p.verts = [(u - shift[0], v - shift[1], z - base_y) for u, v, z in p.verts]
        if hinge and p.name in hinge:
            u, v, z = hinge[p.name]
            p.parts[0]["origin"] = (u, v, z - base_y)
        objs.append(p.to_object(frame, mats, coll))
    return objs


def export(name, objs):
    """Plain GLB from Blender, then pack.mjs (16-bit positions, meshopt), then read the result back and check it."""
    path = os.path.join(paths.MODELS_LANDMARKS, name + ".glb")
    raw = paths.scratch(NAME, "export", name + "_raw.glb")
    gltf.export_glb(raw, objs, compression=None)
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    print(gltf.summary(rep))
    print("[king] %s: bbox difference %.4f m, lightmap overlap %.3f%%" % (name, gltf.check_bbox(rep, gltf.expected_game_bbox(objs), 0.004), gltf.check_uv(rep) * 100))
    return rep


def main():
    args = paths.script_args()
    scene.reset()
    b = footprint.building(P.OSM_ID)
    entry, can = b["manifest"], footprint.manifest_entry(P.CANOPY_ID)
    frame = footprint.Frame(b["anchor"], P.THETA)
    base = P.base_y(entry)
    ter = terrain.Terrain(frame)
    files = textures.write(os.path.join(HERE, "textures"))
    mats = materials.build(files)
    print("[king] anchor %s, baseY %.3f, theta %.1f" % (b["anchor"], base, P.THETA * 57.29578))

    out = {}
    ctxs = []
    for lod in (0, 1):
        c = exterior.build(lod, ter.uv)
        if lod == 0:
            inside.hint(c, ter.uv)
            inside.ground_floor(c, ter.uv, exterior.drape)
        ctxs.append(c)
        tag = "" if lod == 0 else "_lod1"
        parts = [c.m] + ([c.g, c.h] + [c.parts[n] for n in sorted(c.parts)] if lod == 0 else [])
        table = dict(mats) if lod == 0 else dict(mats, precast=mats["precast_far"])
        coll = scene.collection("model" + tag)
        info = shared_layout(parts, 12.0, 0.0012 if lod == 0 else 0.004)
        for p in parts:
            print("[king] %-26s %7d triangles  %6d faces  materials %s  skipped %d" % (p.name, p.tri_count(), len(p.faces), p.mats, p.skipped))
        print("[king] lightmap", info)
        objs = to_objects(parts, frame, table, coll, base, hinge=c.hinge)
        shared_layout([c.k], 12.0, 0.004)
        if can:
            su, sv = frame.game_to_grid(can["anchor"][0], can["anchor"][2])
            cy = float(can.get("baseY") or 0.0)
        else:
            su, sv, cy = 0.0, 0.0, base
        print("[king] %-26s %7d triangles" % (c.k.name, c.k.tri_count()))
        kobj = to_objects([c.k], frame, table, coll, cy, (su, sv))
        out[lod] = (objs, kobj)
        # in the .blend everything stands in the building's own frame; the canopy file is exported around its own anchor
        reps = [export(NAME + tag, objs), export(NAME + "_canopy" + tag, kobj)]
        out[lod] += (reps,)
        X, Y = frame.grid_to_blender(su, sv)
        for o in kobj:
            o.location = (X, Y, cy - base)
        if lod == 1:
            coll.hide_render = coll.hide_viewport = True
    path = paths.landmark(NAME, NAME + ".blend")
    print("[king] %s %.2f MB" % (paths.rel(path), scene.save_blend(path) / 1048576))
    dims.write(HERE, ctxs[0], frame, b, can, ter, base)
    if "views" in args:
        import preview
        preview.run(args, frame, base, ter)


if __name__ == "__main__":
    main()
