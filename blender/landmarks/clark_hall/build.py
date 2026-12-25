"""Robert D. Clark Hall: builds the .blend and both GLBs from an empty scene.

    node tools/blender.mjs blender/landmarks/clark_hall/build.py

writes  blender/landmarks/clark_hall/clark_hall.blend
        public/models/landmarks/clark_hall.glb        the full model
        public/models/landmarks/clark_hall_lod1.glb   from 120 m away, and while the full one loads
        override.json (manifest lines for the lead), dims.json (doors, floors, outline), textures/*.png

Options after `--`: --flat (plain colours, no texture files), --keep-tex (reuse textures/), --lod0 (skip the far model),
--preview <views...> (render straight after building; see preview.py), --scale, --samples, --tag, --clay.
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

import dims  # noqa: E402
import model  # noqa: E402
import mats  # noqa: E402
import params as P  # noqa: E402
import tex  # noqa: E402
from lib import footprint, gltf, paths, scene  # noqa: E402

OUT = os.path.join(paths.MODELS_LANDMARKS, P.NAME + ".glb")
OUT1 = os.path.join(paths.MODELS_LANDMARKS, P.NAME + "_lod1.glb")
BLEND = paths.landmark(P.NAME, P.NAME + ".blend")
COLOR = {"export_vertex_color": "NAME", "export_vertex_color_name": "Color"}


def export(path, objs, quality):
    """Plain float GLB from Blender, then pack.mjs (quantize + meshopt)."""
    raw = paths.scratch(P.NAME, os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, objs, compression=None, image_quality=quality, extra=COLOR)
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))


def report(path, objs, tris):
    rep = gltf.inspect(path)
    worst = gltf.check_bbox(rep, gltf.expected_game_bbox(objs))
    print(gltf.summary(rep))
    print("  bbox matches the scene within %.4f m" % worst)
    for k in sorted(tris, key=lambda k: -tris[k]):
        print("    %7d  %s" % (tris[k], k))
    return rep


def main():
    args = paths.script_args()
    flat = "--flat" in args
    t0 = time.time()
    scene.reset()
    fr = footprint.building(P.OSM_ID)["frame"]
    if abs(math.degrees(fr.theta) - P.THETA) > 0.02 or math.hypot(fr.ax - P.ANCHOR[0], fr.az - P.ANCHOR[1]) > 0.05:
        raise RuntimeError("the footprint frame moved: theta %.4f anchor %.3f %.3f; the measurements in params.py assume %.4f %s"
                           % (math.degrees(fr.theta), fr.ax, fr.az, P.THETA, P.ANCHOR))
    if not flat and "--keep-tex" not in args:
        tex.make()
        print("[build] textures %.1f s" % (time.time() - t0))
    m0 = mats.build(textured=not flat)
    objs, tris = model.build(0, fr, m0, scene.collection("clark_hall"))
    print("[build] full model %.1f s" % (time.time() - t0))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    scene.save_blend(BLEND)
    export(OUT, objs, 90)
    report(OUT, objs, tris)
    if "--lod0" not in args:
        m1 = mats.build(textured=not flat, small=True)
        objs1, tris1 = model.build(1, fr, m1, scene.collection("clark_hall_lod1"))
        export(OUT1, objs1, 84)
        report(OUT1, objs1, tris1)
        for o in objs1:
            o.hide_render = "--far" not in args
        if "--far" in args:
            for o in objs:
                o.hide_render = True
    dims.write(HERE)
    print("[build] done in %.1f s" % (time.time() - t0))
    if "--preview" in args:
        import preview

        a = [x for x in args[args.index("--preview") + 1:] if x != "--far"]
        preview.render(**preview.parse(a))


if __name__ == "__main__":
    main()
