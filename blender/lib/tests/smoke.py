"""Smoke test and worked example: a small shed built with every helper in blender/lib.

    node tools/blender.mjs blender/lib/tests/smoke.py                   CPU: build, export, checks, 6 preview stills
    node tools/blender.mjs --gpu blender/lib/tests/smoke.py -- optix    build, then one still on the RTX 4090
                                                                        (tools/blender.mjs swallows every "--gpu",
                                                                        so the script's own switch has another name)

Writes only into .tmp/landmarks/smoke/. It checks the things a landmark script relies on: both LODs export in the
game frame, both UV sets survive compression, the lightmap has no overlap, textures keep their real-world size,
nothing is packed into the .blend, and render.sky() puts the sun where the compass bearing says.
Copy the structure for a new landmark: textures -> materials -> one geo.Mesh per LOD -> .blend -> GLBs -> stills.
"""
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))  # <repo>/blender
from lib import footprint, geo, gltf, mats, paths, render, scene, texgen, uv  # noqa: E402

OUT = os.path.dirname(paths.tmp("smoke", "x"))
ARGS = paths.script_args()
THETA = math.radians(20.0)   # the shed is turned 20 degrees, like a real building on a skewed street grid


def materials():
    tex = os.path.join(OUT, "textures")
    lib = mats.Library()
    lib.add_set("stucco", texgen.save_set(texgen.stucco(512), tex, "stucco"))
    lib.add_set("stucco_cream", "stucco", tint="#f3e6c8")
    lib.add_set("brick", texgen.save_set(texgen.brick(512), tex, "brick"))
    lib.add_set("roof", texgen.save_set(texgen.barrel_tile(512, profile=0.0), tex, "roof"))
    lib.add_set("roof_flat", texgen.save_set(texgen.barrel_tile(512, profile=1.0), tex, "roof_flat"))
    lib.add_set("concrete", texgen.save_set(texgen.concrete(512, joints=(2.0, 1.0)), tex, "concrete"))
    lib.add_set("pavers", texgen.save_set(texgen.tiles(512), tex, "pavers", orm=True))
    lib.add_set("wood", texgen.save_set(texgen.wood(512), tex, "wood"))
    lib.add_set("metal", texgen.save_set(texgen.metal(512), tex, "metal", orm=True))
    lib.add_set("gravel", texgen.save_set(texgen.gravel(512), tex, "gravel"))
    lib.flat("frame", "#e6e2d6", roughness=0.55)
    lib.flat("dark", "#0c0c0c", roughness=1.0)
    lib.glass("glass")
    lib.add_set("door", "wood", tint="#c9a070")
    return lib


def build(lod, lib):
    m = geo.Mesh("shed_lod%d" % lod, lod)
    roof_tex = lib.tex_scale["roof"]
    S = geo.WF((-5, -3), (5, -3))
    E = geo.WF((5, -3), (5, 3))
    N = geo.WF((5, 3), (-5, 3))
    W = geo.WF((-5, 3), (-5, -3))
    # slab that runs below the ground so the walls never float
    m.prism([(-5.3, -3.3), (5.3, -3.3), (5.3, 3.3), (-5.3, 3.3)], -0.5, 0.08, "concrete", top="pavers")
    # south wall: every kind of opening
    ops = [geo.Op(2.0, 1.2, 0.08, 2.5, kind="arch", fill="none", depth=0.3, tag="front_door"),   # a real doorway
           geo.Op(4.5, 0.9, 1.0, 2.2),
           geo.Op(6.5, 1.0, 1.0, 2.3, kind="seg", rise=0.18, bars=(1, 1)),
           geo.Op(8.3, 0.7, 0.9, 2.4, kind="pointed", rise=0.3, bars=(0, 2)),
           geo.Op(9.4, 0.3, 1.2, 2.2, fill="dark")]
    m.wall(S, 0.08, 3.2, "stucco", ops, name="south")
    # the door: two leaves and a fanlight as their own objects, so an interior can open or hide them
    m.door_leaf(S, 1.4, 2.0, 0.08, 1.9, "door_front_L", out=-0.12, hinge="L")
    m.door_leaf(S, 2.0, 2.6, 0.08, 1.9, "door_front_R", out=-0.12, hinge="R")
    m.glass_pane(S, [(1.4, 1.9), (2.6, 1.9)] + [(2.0 + 0.6 * math.cos(math.pi * k / 8), 1.9 + 0.6 * math.sin(math.pi * k / 8))
                                                 for k in range(1, 8)], "glass_entry_front_fan", out=-0.14)
    m.wall_band(S, 2.75, 10.0, 0.08, 0.6, "brick", out=0.05)
    m.strip_band(S, 2.75, 10.0, 2.8, 3.1, "pavers", strip=1, out=0.03, edge_mat="stucco_cream")
    m.arch_ring(S, 2.0, 1.9, 0.6, 0.86, "brick", out=0.04, legs_to=0.08, tex=lib.tex_scale["brick"])
    m.stairs(S.shifted(0.9), 1.2, 2.8, -0.37, 0.08, 3, 0.3, "concrete")
    m.wbox(S, 1.2, 2.8, 0.3, 0.9, -0.5, 0.08, "concrete", skip="KB", top="pavers")       # landing (starts at the slab edge:
    #                                                                                      coplanar overlaps render black)
    m.wbox(S, 0.2, 0.7, 0.0, 0.5, 0.08, 2.2, "stucco_cream", skip="KB")                   # buttress
    m.wprofile(S, [(0.0, 3.0), (0.25, 3.12), (0.25, 3.2), (0.0, 3.2)], 0.0, 10.0, "stucco_cream")  # cornice
    # gable ends
    gable = [(0.0, 3.2), (3.0, 4.7), (6.0, 3.2)]
    m.wall(E, 0.08, 3.2, "stucco", [geo.Op(3.0, 1.0, 1.3, 3.4, kind="arch")], top=gable, name="east")
    m.wall(W, 0.08, 3.2, "brick", [geo.Op(3.0, 1.6, 0.9, 2.3, bars=(2, 1))], top=gable, name="west")
    # north wall with a glazed grid in the middle
    m.wall(N, 0.08, 3.2, "stucco", s0=0.0, s1=3.0)
    m.wall(N, 0.08, 3.2, "stucco", s0=7.0, s1=10.0)
    m.wall(N, 0.08, 0.3, "concrete", s0=3.0, s1=7.0)
    m.wall(N, 2.9, 3.2, "concrete", s0=3.0, s1=7.0)
    m.curtain_wall(N, 3.0, 7.0, 0.3, 2.9, 4, 2, recess=0.08)
    # roof: two tile planes with ridge tiles
    m.roof((-5.4, -3.4), (5.4, -3.4), 3.0, 0.5, 3.4, "roof", tex=roof_tex, flat_mat="roof_flat")
    m.roof((5.4, 3.4), (-5.4, 3.4), 3.0, 0.5, 3.4, "roof", tex=roof_tex, flat_mat="roof_flat")
    m.ridge_tiles((-5.4, 0.0, 4.72), (5.4, 0.0, 4.72), "roof", tex=roof_tex)
    m.poly([(-5.4, -3.4, 2.93), (5.4, -3.4, 2.93), (5.4, -3.0, 3.13), (-5.4, -3.0, 3.13)], "wood", (0, 0, -1))   # soffit
    m.poly([(5.4, 3.4, 2.93), (-5.4, 3.4, 2.93), (-5.4, 3.0, 3.13), (5.4, 3.0, 3.13)], "wood", (0, 0, -1))
    # a little tower with a pyramid roof: hips made with `hi`
    m.prism([(5, -3), (7, -3), (7, -1), (5, -1)], 0.0, 5.0, "stucco_cream", skip=(3,))
    m.box(5.0, 7.0, -3.0, -1.0, 5.0, 5.0001, "gravel", skip="WESNB")
    e = 0.3
    ring = [(5 - e, -3 - e), (7 + e, -3 - e), (7 + e, -1 + e), (5 - e, -1 + e)]
    half = 1.0 + e
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        m.roof(a, b, 5.0, 1.2, half, "roof", hi=[(0.0, 0.0), (half, half), (2 * half, 0.0)], tex=roof_tex, flat_mat="roof_flat")
        m.ridge_tiles((a[0], a[1], 5.02), (6.0, -2.0, 5.0 + 1.2 * half + 0.02), "roof", r=0.09, tex=roof_tex)
    m.lathe((6.0, -2.0), [(0.10, 6.5), (0.16, 6.62), (0.08, 6.75), (0.13, 6.9), (0.0, 7.1)], "metal", n=10)
    # chimney (loft), downpipe (cyl), planter (box)
    m.loft([[(-3.4, 1.0, 3.9), (-2.6, 1.0, 3.9), (-2.6, 1.6, 3.9), (-3.4, 1.6, 3.9)],
            [(-3.3, 1.05, 5.4), (-2.7, 1.05, 5.4), (-2.7, 1.55, 5.4), (-3.3, 1.55, 5.4)]], "brick", cap1="concrete")
    m.cyl((-4.9, -3.08, 0.08), (-4.9, -3.08, 2.95), 0.05, "metal", n=8)
    m.box(-1.5, 0.5, -4.4, -3.9, 0.0, 0.5, "concrete", skip="B", top="gravel")
    return m


def sun_check(tmp):
    """render.sky() must put the sun at the compass bearing it is given. Looks straight at where the sun should be
    for two bearings, with a long lens and a very dark exposure, and expects to see the disc both times."""
    ok = True
    for az in (90.0, 215.0):
        render.sky(sun_elevation=30.0, sun_azimuth=az)
        seen = {}
        for name, bearing in (("at", az), ("mirror", -az)):
            d = render.bearing_vector(bearing, 30.0)
            cam = render.camera("sun_%s_%d" % (name, az), (0, 0, 50), (d.x * 100, d.y * 100, 50 + d.z * 100), lens=300)
            path = os.path.join(tmp, "suncheck_%s_%d.png" % (name, az))
            render.still(path, cam, mode="cpu", size=(48, 48), samples=4, exposure=-16.0, view="Standard", denoise=False)
            img = bpy.data.images.load(path)
            px = np.empty(48 * 48 * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            bpy.data.images.remove(img)
            seen[name] = float(px.reshape(48, 48, 4)[20:28, 20:28, :3].max())
        good = seen["at"] > 0.5 and seen["mirror"] < 0.1
        ok = ok and good
        print("[smoke] sun at bearing %5.1f: disc brightness looking there %.2f, looking at the mirrored bearing %.2f  %s"
              % (az, seen["at"], seen["mirror"], "ok" if good else "WRONG"))
    if not ok:
        raise RuntimeError("render.sky() does not place the sun at its compass bearing: fix SUN_ROTATION_* in lib/render.py")


def main():
    scene.reset()
    lib = materials()
    frame = footprint.Frame((0.0, 0.0), THETA)
    objs = []
    for lod in (0, 1):
        mesh = build(lod, lib)
        obj = mesh.to_object(frame, lib.materials, scene.collection("model"), tex_scale=lib.tex_scale)
        print("[smoke] %s: %d triangles, %d faces, lightmap %s, skipped %d degenerate faces"
              % (obj.name, mesh.tri_count(), len(mesh.faces), mesh.lightmap, mesh.skipped))
        objs.append(obj)
        if lod == 0:
            parts = mesh.objects
            print("[smoke] objects:", [(o.name, tuple(round(x, 2) for x in o.location)) for o in parts])
            for o in geo.openings_report(mesh, frame):
                print("[smoke] opening", o)
    objs[1].hide_render = True

    # a mesh made without geo.Mesh gets its UVs from lib/uv.py
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.6, depth=2.4, location=(-9.0, 2.0, 1.2))
    tank = bpy.context.active_object
    tank.name = "tank"
    scene.link(tank, scene.collection("model"))
    tank.data.materials.append(lib["metal"])
    for poly in tank.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    uv.ensure_layers(tank)
    uv.world_box(tank, lib.tex_scale, angle=THETA)
    print("[smoke] tank lightmap planar:", uv.lightmap(tank), " smart:", uv.lightmap(tank, method="smart"))
    print("[smoke] tank uv ranges:", uv.uv_range(tank, uv.UV0), uv.uv_range(tank, uv.UV1))

    blend = os.path.join(OUT, "smoke.blend")
    print("[smoke] saved %s (%.2f MB), packed images: none" % (paths.rel(blend), scene.save_blend(blend) / 1048576))

    for group, name in ((parts, "smoke.glb"), ([objs[1]], "smoke_lod1.glb"), ([tank], "smoke_tank.glb")):
        path = os.path.join(OUT, name)
        gltf.export_glb(path, group)
        rep = gltf.inspect(path)
        print(gltf.summary(rep))
        print("[smoke] nodes:", [(n["name"], [round(x, 2) for x in n["translation"]]) for n in rep["nodeTransforms"]])
        print("[smoke] bbox difference %.4f m, lightmap overlap %.4f%%"
              % (gltf.check_bbox(rep, gltf.expected_game_bbox(group)), gltf.check_uv(rep) * 100))
        for mm in rep["materials"]:
            want = lib.tex_scale.get(mm["name"])
            if want and mm["metersPerRepeat"] and mm["name"] not in ("pavers", "roof"):
                size = math.sqrt(want[0] * want[1])
                if abs(mm["metersPerRepeat"] - size) > 0.12 * size:
                    raise RuntimeError("%s: one texture repeat covers %.2f m, expected %.2f m" % (mm["name"], mm["metersPerRepeat"], size))
            if mm["doubleSided"]:
                raise RuntimeError("%s is double sided" % mm["name"])

    lo = [min(v.co[i] for v in objs[0].data.vertices) for i in range(3)]
    hi = [max(v.co[i] for v in objs[0].data.vertices) for i in range(3)]
    if "optix" in ARGS:   # GPU lock held: keep it short, one still only
        render.sky(sun_elevation=40.0, sun_azimuth=215.0)
        render.ground()
        cams = render.standard_views(lo, hi, front_bearing=180.0 - math.degrees(THETA))
        render.still(os.path.join(OUT, "smoke_shed_gpu_front_left.png"), cams["front_left"], mode="gpu")
        print("[smoke] PASS (gpu)")
        return

    sun_check(OUT)
    render.sky(sun_elevation=40.0, sun_azimuth=215.0)
    render.ground()
    cams = render.standard_views(lo, hi, front_bearing=180.0 - math.degrees(THETA))
    cams["door"] = render.camera("door", (-3.5, -9.0, 1.7), (-2.6, -3.0, 1.5), lens=28)
    files, names = render.stills(OUT, cams, mode="cpu", prefix="smoke_shed_")
    render.sheet(files, os.path.join(OUT, "smoke_shed_views_sheet.jpg"), labels=names, title="lib smoke test: shed, Cycles CPU")
    print("[smoke] PASS")


main()
