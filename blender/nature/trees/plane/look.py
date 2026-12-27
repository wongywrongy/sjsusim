"""How the full-detail tree looks under a sun: the goal for the game versions. Pictures only, nothing is kept.

    node tools/blender.mjs --gpu blender/nature/trees/plane/look.py -- plane_0 [elm_1 ...]      trees of one species at a time
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402

import grow  # noqa: E402
import high  # noqa: E402
from leafy import LEAFY  # noqa: E402

names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["plane_0"]
S = LEAFY[names[0].rsplit("_", 1)[0]]
twigs, boughs, parts = grow.grown(S)
s = high.start(96)
s.render.film_transparent = False
s.cycles.use_denoising = True
s.view_settings.view_transform = "AgX"
atlas, shape = high.leaf_atlas(S["leaf"]["files"])
bg = s.world.node_tree.nodes.get("Background") or s.world.node_tree.nodes.new("ShaderNodeBackground")
if not any(n.type == "OUTPUT_WORLD" for n in s.world.node_tree.nodes):
    o = s.world.node_tree.nodes.new("ShaderNodeOutputWorld")
    s.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
bg.inputs[0].default_value = (0.42, 0.60, 0.95, 1)
bg.inputs[1].default_value = 0.9
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = 5.0, 0.01, (1, 0.9, 0.75)
sun.rotation_euler = (np.radians(58), 0, np.radians(50))
s.collection.objects.link(sun)
mats = high.materials(atlas)
for name in ("leaf", "wood"):
    t = mats[name].node_tree
    t.nodes.clear()
    out, b, a = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeBsdfPrincipled"), t.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "albedo"
    b.inputs["Roughness"].default_value = 0.6
    if name == "wood":
        t.links.new(a.outputs["Color"], b.inputs["Base Color"])
        t.links.new(b.outputs[0], out.inputs[0])
        continue
    tex = t.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    m = t.nodes.new("ShaderNodeVectorMath")
    m.operation = "MULTIPLY"
    t.links.new(tex.outputs["Color"], m.inputs[0])
    t.links.new(a.outputs["Color"], m.inputs[1])
    t.links.new(m.outputs[0], b.inputs["Base Color"])
    tl = t.nodes.new("ShaderNodeBsdfTranslucent")
    t.links.new(m.outputs[0], tl.inputs[0])
    mix, clear, cut = t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.4
    t.links.new(b.outputs[0], mix.inputs[1])
    t.links.new(tl.outputs[0], mix.inputs[2])
    t.links.new(tex.outputs["Alpha"], cut.inputs[0])
    t.links.new(clear.outputs[0], cut.inputs[1])
    t.links.new(mix.outputs[0], cut.inputs[2])
    t.links.new(cut.outputs[0], out.inputs[0])
ground = dict(pos=np.array([[-400, -400, 0], [400, -400, 0], [400, 400, 0], [-400, 400, 0]], float), tri=np.array([[0, 1, 2], [0, 2, 3]]))
out_dir = HERE.parents[3] / ".tmp" / "trees" / "look"
out_dir.mkdir(parents=True, exist_ok=True)
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_depth = "8"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
s.collection.objects.link(cam)
s.camera = cam
cam.data.lens_unit = "FOV"
cam.data.angle = np.radians(60)
s.render.resolution_x, s.render.resolution_y = 1000, 1100
for spec in S["shapes"]:
    if spec["name"] not in names:
        continue
    high.clear_objects()
    lines, b = grow.tree(S, spec, parts)
    L = grow.leaves_of_tree(b, parts)
    m = high.leaf_mesh(L, shape, S["leaf"]["grid"][2] + 1)
    high.add_object("leaves", m, mats["leaf"], {"albedo": high.leaf_colors(L, S["leaf"])[m["leaf"]]})
    stems = [(ln["pts"], ln["rad"]) for ln in lines]
    for i in range(len(b["foot"])):
        for p, r0, r1 in boughs[b["kind"][i]]["stems"]:
            stems.append((b["foot"][i] + b["scale"][i] * p @ b["frame"][i].T, r0, r1))
    w = high.stem_mesh(stems, 8)
    high.add_object("wood", w, mats["wood"], {"albedo": np.tile([0.30, 0.27, 0.20], (len(w["pos"]), 1))})
    high.add_object("ground", ground, mats["wood"], {"albedo": np.tile([0.12, 0.17, 0.05], (4, 1))})
    from mathutils import Vector
    at = Vector((3.0, -spec["height"] * 1.15, 1.7))
    cam.location = at
    cam.rotation_euler = (Vector((0, 0, spec["height"] * 0.5)) - at).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = str(out_dir / f"high_{spec['name']}.png")
    bpy.ops.render.render(write_still=True)
    print("[look]", spec["name"], len(L["foot"]), "leaves", flush=True)
