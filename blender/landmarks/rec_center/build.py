"""Spartan Recreation and Aquatic Center (OSM w1078136775) with its pool deck: builds everything from an empty scene.

    node tools/blender.mjs blender/landmarks/rec_center/build.py

writes  blender/landmarks/rec_center/rec_center.blend, dims.json, structure.json, override.json, textures/*.png
        public/models/landmarks/rec_center.glb        near model
        public/models/landmarks/rec_center_lod1.glb   far model
and compares the roofs with the lidar and the walls with the mapped outline (check.py); it fails if they are off.
Options after `--`: --near (skip the far model), --draft (near model, no GLB), --out <folder> (write everything there, for a repeat test).
The previews are a separate script: preview.py.
"""
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402

import check  # noqa: E402
import dims  # noqa: E402
import look  # noqa: E402
import model  # noqa: E402
import params as P  # noqa: E402
import structure  # noqa: E402
import surfaces  # noqa: E402
import tex  # noqa: E402
from kit import Kit  # noqa: E402
from lib import footprint, gltf, paths, scene  # noqa: E402

NAME = "rec_center"


def make(lod, frame, materials, reg):
    m = Kit(NAME + ("_lod1" if lod else ""), lod)
    model.build(m, reg)
    m.to_object(frame, materials, scene.collection(NAME + ("_lod1" if lod else "")), tex_scale=tex.METERS)
    return m


def export(m, path):
    raw = paths.scratch(NAME, os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, m.objects, compression=None, image_quality=86, extra={"export_vertex_color": "MATERIAL"})
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    print(gltf.summary(rep))
    print("  bounding box agrees with the scene within %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox(m.objects)))
    return rep


def main():
    args = paths.script_args()
    out = args[args.index("--out") + 1] if "--out" in args else None
    draft = "--draft" in args
    glb_dir = out or paths.MODELS_LANDMARKS
    t0 = time.time()
    scene.reset()
    b = footprint.building(int(P.OSM_ID[1:]))
    if math.dist(b["anchor"], P.ANCHOR) > 0.02:
        raise RuntimeError("the manifest anchor moved to %s; params.py was measured from %s" % (b["anchor"], P.ANCHOR))
    frame = footprint.Frame(P.ANCHOR, P.THETA)
    files = tex.make_all()
    reg = look.Register()
    near = make(0, frame, surfaces.near(files), reg)
    print("[rec_center] near model %.1f s, %d triangles in %d objects, %d thin faces skipped" % (time.time() - t0, near.tri_count(), len(near.objects), near.skipped))
    check.report(near)
    far = None
    if not draft:
        dims.write(out or HERE, frame, reg)
        structure.write(out or HERE, frame)
        if "--near" not in args:
            far = make(1, frame, surfaces.far(), look.Register())
            for o in far.objects:
                o.hide_render = o.hide_viewport = True
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)
    scene.save_blend(os.path.join(out or HERE, NAME + ".blend"))
    if not draft:
        export(near, os.path.join(glb_dir, NAME + ".glb"))
        if far:
            for o in far.objects:
                o.hide_viewport = False
            export(far, os.path.join(glb_dir, NAME + "_lod1.glb"))
    print("[rec_center] done in %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
