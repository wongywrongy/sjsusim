"""Pictures of an interior without the game: Cycles on the CPU, colours without their patterns, the building's own lamps.
For shapes, sizes and gaps while the queue for the graphics card is long. Back faces are left out, as in the game.

  python blender/interiors/kit/preview.py <building folder> <out prefix> "name:u,v,h,yaw,pitch[,lens]" ...      h: floor height; the eye is 1.7 m above"""
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def collect(slug, out):
    import importlib

    import numpy as np
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    if os.path.exists(os.path.join(HERE, "..", slug, "build.py")):
        B = importlib.import_module("interiors.%s.build" % slug).make()
    else:                                                    # one of the generated buildings
        B = importlib.import_module("interiors.academic.build").one(slug)
    from interiors.kit import furniture
    from interiors.kit.surfaces import NAMES, T
    items = dict(furniture.ITEMS)
    try:
        items.update(importlib.import_module("interiors.%s.furniture" % slug).ITEMS)
    except ImportError:
        pass
    glow = np.array([T[n][5] for n in NAMES])
    mean = {}                                                # the game multiplies the colour by twice the picture
    for layer in {v[0] for v in T.values()} - {"signs", "pictures"}:
        f = os.path.join(ROOT, ".tmp", "interiors", "build", "pictures", layer + ".png")
        if os.path.exists(f):
            from PIL import Image
            px = np.asarray(Image.open(f).convert("RGB").resize((64, 64), Image.BOX)) / 255.0
            mean[layer] = 2 * np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4).mean((0, 1))
    mean = np.array([mean.get(T[n][0], np.ones(3)) for n in NAMES])
    P, C, I, G, n = [], [], [], [], 0

    def add(mesh, move=None, tint=None):
        nonlocal n
        for kind in ("solid", "glass"):
            b = mesh.b[kind]
            if not b.count or kind == "glass":
                continue
            p, i, t = np.concatenate(b.p), np.concatenate(b.i), np.concatenate(b.t).astype(int)
            c = (t[:, :3] / 255.0) ** 2 * mean[t[:, 3] & 127]
            if tint is not None:
                c = np.where((t[:, 3:4] > 127), c * tint, c)
            if move is not None:
                a, at = math.radians(move[3]), move[:3]
                r = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]])
                p = p @ r + np.array(at)
            P.append(p), C.append(c), I.append(i + n), G.append(glow[t[:, 3] & 127])
            n += len(p)

    lin = lambda h: np.array([(lambda x: x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)(int(h[k:k + 2], 16) / 255) for k in (1, 3, 5)])
    for m in B.zones.values():
        add(m)
    lamps = [[*q["p"], q["lm"]] for q in B.lights]
    for name, rows in B.props.items():
        d = items[name]()
        for r in rows:
            tints = d.get("tints")
            add(d["mesh"][""], r[:4], lin(tints[r[4] if len(r) > 4 else 0]) if tints else None)
            a = math.radians(r[3])
            for q in d.get("lights") or []:
                x, y, z = q["p"]
                lamps.append([r[0] + x * math.cos(a) - y * math.sin(a), r[1] + x * math.sin(a) + y * math.cos(a), r[2] + z, q["lm"]])
    np.savez(out, p=np.concatenate(P).astype(np.float32), c=np.concatenate(C).astype(np.float32), i=np.concatenate(I).astype(np.int32), g=np.concatenate(G).astype(np.float32), lamps=np.array(lamps, np.float32))


def render(npz, prefix, views):
    import bpy
    import numpy as np
    d = np.load(npz)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    me = bpy.data.meshes.new("i")
    i = d["i"]
    me.vertices.add(len(d["p"]))
    me.vertices.foreach_set("co", d["p"].ravel())
    me.loops.add(i.size)
    me.loops.foreach_set("vertex_index", i.ravel())
    me.polygons.add(len(i))
    me.polygons.foreach_set("loop_start", np.arange(0, i.size, 3, dtype=np.int32))
    me.update()
    a = me.attributes.new("col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.column_stack([d["c"], np.ones(len(d["c"]), np.float32)]).astype(np.float32).ravel())
    a = me.attributes.new("glow", "FLOAT", "POINT")
    a.data.foreach_set("value", np.abs(d["g"]))
    ob = bpy.data.objects.new("i", me)
    sc.collection.objects.link(ob)
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out, mix, clear, add_, bsdf, em, geo = N("ShaderNodeOutputMaterial"), N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeAddShader"), N("ShaderNodeBsdfDiffuse"), N("ShaderNodeEmission"), N("ShaderNodeNewGeometry")
    c, g = N("ShaderNodeAttribute"), N("ShaderNodeAttribute")
    c.attribute_name, g.attribute_name = "col", "glow"
    L = nt.links.new
    L(c.outputs["Color"], bsdf.inputs["Color"]), L(c.outputs["Color"], em.inputs["Color"]), L(g.outputs["Fac"], em.inputs["Strength"])
    L(bsdf.outputs[0], add_.inputs[0]), L(em.outputs[0], add_.inputs[1])
    L(geo.outputs["Backfacing"], mix.inputs[0]), L(add_.outputs[0], mix.inputs[1]), L(clear.outputs[0], mix.inputs[2]), L(mix.outputs[0], out.inputs[0])
    me.materials.append(mat)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.86, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(os.environ.get("SAMPLES", "24"))
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.view_settings.view_transform = "AgX"
    lamps = []
    for q in d["lamps"]:
        l = bpy.data.lights.new("l", "POINT")
        l.energy, l.color, l.shadow_soft_size = float(q[3]) / 25, (1, 0.9, 0.78), 0.12
        o = bpy.data.objects.new("l", l)
        o.location = (float(q[0]), float(q[1]), float(q[2]) - 0.15)
        sc.collection.objects.link(o)
        lamps.append(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    for v in views:
        name, q = v.split(":")
        u, vv, h, yaw, pitch, *lens = [float(x) for x in q.split(",")]
        cam.location = (u, vv, h + 1.7)
        cam.rotation_euler = (math.radians(90 + pitch), 0, math.radians(yaw - 90))
        cam.data.angle = math.radians(lens[0] if lens else 84)
        cam.data.clip_start = 0.05
        for o in lamps:                                      # only what is near lights the picture
            o.hide_render = math.dist(o.location, cam.location) > 45 or abs(o.location[2] - h) > 9
        sc.render.filepath = os.path.abspath("%s_%s.png" % (prefix, name))
        bpy.ops.render.render(write_still=True)
        print("[preview]", name, flush=True)


if __name__ == "__main__":
    if "--" in sys.argv:                                     # inside Blender
        a = sys.argv[sys.argv.index("--") + 1:]
        with open(a[0], encoding="utf-8") as f:
            job = json.load(f)
        render(job["npz"], job["prefix"], job["views"])
    else:
        slug, prefix, *views = sys.argv[1:]
        tmp = os.path.join(ROOT, ".tmp", "interiors", "preview_%s" % slug)
        collect(slug, tmp + ".npz")
        with open(tmp + ".json", "w", encoding="utf-8") as f:
            json.dump(dict(npz=tmp + ".npz", prefix=os.path.abspath(prefix), views=views), f)
        sys.exit(subprocess.run(["node", os.path.join(ROOT, "tools", "blender.mjs"), "--here", os.path.abspath(__file__), "--", tmp + ".json"], cwd=ROOT).returncode)
