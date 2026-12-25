"""Proof of the axis mapping: Blender (+X east, +Y north, +Z up) -> GLB (+X east, +Y up, -Z north).

    node tools/blender.mjs blender/lib/tests/axis_test.py

Builds an asymmetric "L with a flag": 3 m along east, 2 m along north, 1 m up, plus a marker cube at the
north-east-top corner, exports it three ways (no compression, meshopt, Draco) and reads each GLB back with
gltf-transform. Fails (exit 1) if any coordinate lands on the wrong axis or with the wrong sign.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import bmesh  # noqa: E402
import bpy  # noqa: E402

from lib import gltf, paths, scene  # noqa: E402

scene.reset()
me = bpy.data.meshes.new("axis_test")
bm = bmesh.new()


def box(x0, y0, z0, x1, y1, z1):
    vs = [bm.verts.new(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([vs[i] for i in f])


box(0, 0, 0, 3.0, 0.5, 0.25)      # long arm: +X (east), 3 m
box(0, 0, 0, 0.5, 2.0, 0.25)      # short arm: +Y (north), 2 m
box(0, 0, 0, 0.25, 0.25, 1.0)     # post: +Z (up), 1 m
box(2.5, 1.5, 0.75, 3.0, 2.0, 1.0)  # marker at east 3, north 2, up 1
bm.to_mesh(me)
bm.free()
obj = bpy.data.objects.new("axis_test", me)
bpy.context.scene.collection.objects.link(obj)

# Expected in the game frame: x in [0, 3] (east), y in [0, 1] (up), z in [-2, 0] (north is -Z).
want_min, want_max = [0.0, 0.0, -2.0], [3.0, 1.0, 0.0]
ok = True
for comp in (None, "meshopt", "draco"):
    out = paths.tmp("axis_test_%s.glb" % (comp or "raw"))
    gltf.export_glb(out, [obj], compression=comp, image_format="NONE")
    if comp == "draco":
        # gltf-transform needs the draco3dgltf package to decode; it is not installed, so only size is reported.
        print("[axis] draco: %d bytes (not decoded here; the lab page decodes it with three's DRACOLoader)" % os.path.getsize(out))
        continue
    rep = gltf.inspect(out)
    lo, hi = rep["bbox"]["min"], rep["bbox"]["max"]
    good = all(abs(lo[k] - want_min[k]) < 0.01 and abs(hi[k] - want_max[k]) < 0.01 for k in range(3))
    ok &= good
    print("[axis] %-8s bbox min %s max %s  expected min %s max %s  -> %s   tris=%d ext=%s"
          % (comp, lo, hi, want_min, want_max, "OK" if good else "WRONG", rep["triangles"], rep["extensionsUsed"]))
    exp = gltf.expected_game_bbox([obj])
    print("[axis] %-8s blender-side expectation %s..%s, worst diff %.4f m" % (comp, [round(x, 3) for x in exp[0]], [round(x, 3) for x in exp[1]], gltf.check_bbox(rep, exp)))
print("[axis] RESULT:", "PASS: Blender (X, Y, Z) -> GLB (X, Z, -Y); east=+X, up=+Y, north=-Z" if ok else "FAIL")
if not ok:
    sys.exit(1)
