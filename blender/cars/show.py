"""Pictures of the files the game loads: reads public/models/cars/*.glb back, puts the car together and renders it on
the second machine. What is wrong in the export is wrong here too.

    node tools/blender.mjs --gpu blender/cars/show.py -- car=coupe views=front34,rear34 [level=0] [mode=look|zebra|clay|wire] [rim=split]
        [parts=lip_stock,exhaust_stock] [drop=0] [camber=0] [color=8a1a20] [name=show] [open=0] [size=1100x620] [samples=96]
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from lib import gpu, paths, render, scene  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
# color, roughness, metal, coat; the same table as src/cars/material.ts
LOOK = {"paint": ((0.23, 0.012, 0.018), 0.36, 0.3, 1), "gloss": ((0.006,) * 3, 0.10, 0, 0), "trim": ((0.018,) * 3, 0.62, 0, 0), "gap": ((0.003,) * 3, 0.9, 0, 0), "rubber": ((0.017,) * 3, 0.85, 0, 0), "rim": ((0.36, 0.37, 0.38), 0.28, 0.9, 0),
        "chrome": ((0.75, 0.76, 0.77), 0.10, 1, 0), "bucket": ((0.030, 0.030, 0.032), 0.32, 0.3, 0), "amber": ((0.30, 0.10, 0.012), 0.2, 0.1, 0), "cloth": ((0.050, 0.050, 0.053), 0.9, 0, 0), "liner": ((0.07, 0.068, 0.065), 0.95, 0, 0),
        "plastic": ((0.034, 0.034, 0.036), 0.55, 0, 0), "decal": ((0.5,) * 3, 0.5, 0, 0), "under": ((0.006,) * 3, 0.95, 0, 0), "disc": ((0.30,) * 3, 0.34, 0.9, 0), "caliper": ((0.36, 0.36, 0.35), 0.42, 0.6, 0), "led_white": ((0.8, 0.82, 0.85), 0.25, 0, 0),
        "led_red": ((0.55, 0.012, 0.010), 0.25, 0, 0), "mirror": ((0.80,) * 3, 0.03, 1, 0), "carpet": ((0.014,) * 3, 0.98, 0, 0), "exhaust": ((0.50, 0.49, 0.47), 0.18, 1, 0), "glass": ((0.10, 0.115, 0.11), 0.0, 0, 0), "cover": ((0.95,) * 3, 0.0, 0, 0), "red": ((0.60, 0.02, 0.02), 0.0, 0, 0)}


def load(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    base = 28 + n
    kinds = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def get(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t, w = np.dtype(kinds[a["componentType"]]), width[a["type"]]
        s = v.get("byteStride", t.itemsize * w)
        raw = np.frombuffer(b, np.uint8, v["byteLength"], base + v["byteOffset"]).reshape(-1, s)[:, :t.itemsize * w]
        r = np.frombuffer(raw.tobytes(), t).reshape(-1, w)
        return r / np.iinfo(t).max if a.get("normalized") else r
    out = {}
    for nd in j["nodes"]:
        out[nd["name"]] = [dict(at=np.array(nd.get("translation", (0, 0, 0)), float), pane=p["material"] == 1, P=get(p["attributes"]["POSITION"]).astype(float), N=get(p["attributes"]["NORMAL"]), uv=get(p["attributes"]["TEXCOORD_0"]),
                                surf=get(p["attributes"]["_SURF"]), F=get(p["indices"]).reshape(-1, 3).astype(int)) for p in j["meshes"][nd["mesh"]]["primitives"]]
    return out, j["scenes"][0].get("extras", {})


MATS = {}
SHAPE = ["coupe"]


def material(name, mode, color, slots, tint):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    c, rough, metal, coat = LOOK[name]
    if name == "paint":
        c = color
    I = b.inputs
    I["Base Color"].default_value, I["Roughness"].default_value, I["Metallic"].default_value = (*c, 1), rough, metal
    if name in ("trim", "plastic", "rubber", "gap", "under", "cloth", "carpet", "liner"):
        I["Specular IOR Level"].default_value = 0.22
    if mode == "clay":
        I["Base Color"].default_value, I["Roughness"].default_value, I["Metallic"].default_value = (0.35, 0.35, 0.35, 1), 0.5, 0
    if name == "paint" and mode in ("look", "clay"):
        n = true_normal(t)
        if n is not None:
            t.links.new(n, I["Normal"]); t.links.new(n, I["Coat Normal"])
    if coat and mode != "clay":
        I["Coat Weight"].default_value, I["Coat Roughness"].default_value = 1, 0.015
    if name in ("glass", "cover", "red") and mode == "look":
        t.nodes.clear()
        N = t.nodes.new
        tr, gl, fr, mx, out = N("ShaderNodeBsdfTransparent"), N("ShaderNodeBsdfGlossy"), N("ShaderNodeFresnel"), N("ShaderNodeMixShader"), N("ShaderNodeOutputMaterial")
        k = {"glass": tuple(x * tint for x in (0.56, 0.60, 0.58)), "cover": (0.94,) * 3, "red": (0.62, 0.03, 0.03)}[name]
        tr.inputs[0].default_value, gl.inputs["Roughness"].default_value = (*k, 1), 0.0
        geo = N("ShaderNodeNewGeometry")
        flip = N("ShaderNodeMix")
        flip.data_type = "RGBA"
        t.links.new(fr.outputs[0], mx.inputs[0]); t.links.new(tr.outputs[0], mx.inputs[1]); t.links.new(gl.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], out.inputs[0])
        _ = geo
    if name in ("led_white", "led_red") and mode == "look":
        I["Emission Color"].default_value = (*((1, 1, 1) if name == "led_white" else (1, 0.03, 0.02)), 1)
        I["Emission Strength"].default_value = 1.5
    if mode == "sky":
        t.nodes.clear()
        at, em, out = t.nodes.new("ShaderNodeAttribute"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeOutputMaterial")
        at.attribute_name = "sky"
        t.links.new(at.outputs["Fac"], em.inputs[0]); t.links.new(em.outputs[0], out.inputs[0])
    elif mode == "look":
        sheet = os.path.join(ROOT, ".tmp", "cars", "sheet", "color.png")
        if os.path.exists(sheet) and os.path.exists(os.path.join(ROOT, ".tmp", "cars", "sheet", "relief.png")) and name not in ("paint", "glass", "cover", "red"):
            pictures(t, b, name, c)
    if mode == "back" and name not in ("glass", "cover", "red"):                              # faces that look the wrong way, invisible in the game, are magenta
        out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
        geo, em, mx = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeEmission"), t.nodes.new("ShaderNodeMixShader")
        em.inputs[0].default_value, em.inputs[1].default_value = (1, 0, 0.8, 1), 12
        t.links.new(geo.outputs["Backfacing"], mx.inputs[0]); t.links.new(b.outputs[0], mx.inputs[1]); t.links.new(em.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], out.inputs[0])
    MATS[name] = m
    return m


def true_normal(t):
    """The normal of the designed surface, as baked by shape.py."""
    f = os.path.join(ROOT, ".tmp", "cars", "sheet", SHAPE[0] + "_shape.bin")
    if not os.path.exists(f):
        return None
    N, k = t.nodes.new, t.links.new
    if "shape" not in bpy.data.images:
        raw = open(f, "rb").read()
        w, h = np.frombuffer(raw, np.uint32, 2)
        p = np.frombuffer(raw, np.float16, w * h * 2, 8).reshape(h, w, 2).astype(np.float32)[::-1]
        s = (p * p).sum(-1, keepdims=True)
        n = np.concatenate([1 - s, 2 * p], -1) / (1 + s)
        a = np.ones((h, w, 4), np.float32)
        a[..., :3] = n
        pic = bpy.data.images.new("shape", int(w), int(h), float_buffer=True, is_data=True)
        pic.pixels.foreach_set(a.ravel())
        pic.update()
    uv, im, geo, side, fix = N("ShaderNodeUVMap"), N("ShaderNodeTexImage"), N("ShaderNodeNewGeometry"), N("ShaderNodeAttribute"), N("ShaderNodeAttribute")
    uv.uv_map, side.attribute_name, fix.attribute_name = "place", "side", "fix"
    im.image, im.extension = bpy.data.images["shape"], "EXTEND"
    k(uv.outputs[0], im.inputs[0])
    sep, com = N("ShaderNodeSeparateColor"), N("ShaderNodeCombineXYZ")
    k(im.outputs[0], sep.inputs[0])

    def m(op, a, b_):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b_)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                k(v, n.inputs[i])
        return n.outputs[0]
    k(m("MULTIPLY", sep.outputs[0], side.outputs["Fac"]), com.inputs[0]); k(m("MULTIPLY", sep.outputs[2], -1), com.inputs[1]); k(sep.outputs[1], com.inputs[2])
    mix, nor = N("ShaderNodeMix"), N("ShaderNodeVectorMath")
    mix.data_type, nor.operation = "VECTOR", "NORMALIZE"
    v = [i for i in mix.inputs if i.type == "VECTOR"]
    k(fix.outputs["Fac"], mix.inputs[0]); k(geo.outputs["Normal"], v[-2]); k(com.outputs[0], v[-1])
    k([o for o in mix.outputs if o.type == "VECTOR"][0], nor.inputs[0])
    return nor.outputs[0]


def pictures(t, b, name, c):
    """The layers of the shared sheet, stacked in one tall picture for these renders."""
    N, k = t.nodes.new, t.links.new
    at, uv, sep, com, fy, ad, dv = N("ShaderNodeAttribute"), N("ShaderNodeUVMap"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeCombineXYZ"), N("ShaderNodeMath"), N("ShaderNodeMath"), N("ShaderNodeMath")
    fx = N("ShaderNodeMath")
    at.attribute_name = "layer"
    fx.operation = fy.operation = "FRACT"
    n = bpy.data.images.load(os.path.join(ROOT, ".tmp", "cars", "sheet", "color.png"), check_existing=True)
    count = n.size[1] // n.size[0]
    k(uv.outputs[0], sep.inputs[0]); k(sep.outputs[0], fx.inputs[0]); k(sep.outputs[1], fy.inputs[0])
    ad.operation, dv.operation = "ADD", "DIVIDE"
    k(fy.outputs[0], ad.inputs[0]); k(at.outputs["Fac"], ad.inputs[1]); k(ad.outputs[0], dv.inputs[0])
    dv.inputs[1].default_value = -count                                             # v runs down in the file, up in Blender
    k(fx.outputs[0], com.inputs[0]); k(dv.outputs[0], com.inputs[1])
    img = N("ShaderNodeTexImage"); img.image = n; img.interpolation = "Linear"
    k(com.outputs[0], img.inputs[0])
    mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1
    ins = [i for i in mul.inputs if i.type == "RGBA"]
    ins[0].default_value = (*((1, 1, 1) if name == "decal" else [x * 2 for x in c]), 1)
    k(img.outputs[0], ins[1]); k([o for o in mul.outputs if o.type == "RGBA"][0], b.inputs["Base Color"])
    d = bpy.data.images.load(os.path.join(ROOT, ".tmp", "cars", "sheet", "relief.png"), check_existing=True)
    d.colorspace_settings.name = "Non-Color"
    im2 = N("ShaderNodeTexImage"); im2.image = d
    k(com.outputs[0], im2.inputs[0])
    s2, c2, nm = N("ShaderNodeSeparateColor"), N("ShaderNodeCombineColor"), N("ShaderNodeNormalMap")
    k(im2.outputs[0], s2.inputs[0]); k(s2.outputs[0], c2.inputs[0]); k(s2.outputs[1], c2.inputs[1]); c2.inputs[2].default_value = 1
    k(c2.outputs[0], nm.inputs["Color"]); k(nm.outputs[0], b.inputs["Normal"])


def put(prims, M, at, opt, slots, name):
    for p in prims:
        v = p["P"] @ M.T + at
        n = p["N"] @ M.T
        me = bpy.data.meshes.new(name)
        co = np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1)
        me.from_pydata(co.tolist(), [], p["F"].tolist())
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices(np.stack([n[:, 0], -n[:, 2], n[:, 1]], -1).tolist())
        q, own = p["uv"].copy(), p["surf"][:, 0] == 0
        q[own | (p["surf"][:, 2] == 0)] = 0.5
        me.uv_layers.new(name="UVMap")
        place = p["uv"].copy()
        side = np.where(place[:, 0] < 0, -1.0, 1.0)
        for k, v_ in (("side", side), ("fix", np.where(own & (np.abs(place[:, 0]) >= 1), 1.0 - p["surf"][:, 2], 0.0))):
            me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", v_.astype(np.float32))
        me.uv_layers.new(name="place")
        place[:, 0] = np.abs(place[:, 0]) - 1
        place[:, 1] = 1 - place[:, 1]
        uv = me.uv_layers["UVMap"]
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        uv.data.foreach_set("uv", q[li].astype(np.float32).ravel())
        me.uv_layers["place"].data.foreach_set("uv", place[li].astype(np.float32).ravel())
        for k, i in (("layer", 2), ("sky", 1)):
            a = me.attributes.new(k, "FLOAT", "POINT")
            a.data.foreach_set("value", p["surf"][:, i].astype(np.float32) / (255 if k == "sky" else 1))
        s = p["surf"][p["F"][:, 0], 0]
        used = sorted(set(s.tolist()))
        for u in used:
            me.materials.append((opt["zebra"] if slots[u] == "paint" else opt["plain"]) if opt["mode"] == "zebra" else material(slots[u], opt["mode"], opt["color"], slots, opt["tint"]))
        me.polygons.foreach_set("material_index", [used.index(x) for x in s.tolist()])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        if opt["mode"] == "wire" and not p["pane"]:
            w = o.modifiers.new("w", "WIREFRAME")
            w.thickness, w.use_replace = 0.0022, False
            m = bpy.data.materials.get("line") or bpy.data.materials.new("line")
            m.use_nodes = True
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.0, 0.35, 1, 1)
            me.materials.append(m)
            w.material_offset = 60


VIEWS = {"front34": (40, 6.6, 1.55, 50, (0, 0, 0.55)), "side": (90, 8.2, 1.05, 60, (0, 0, 0.62)), "rear34": (142, 6.6, 1.6, 50, (0, 0, 0.6)), "front": (2, 7, 1.0, 62, (0, 0, 0.6)), "rear": (178, 7, 1.1, 62, (0, 0, 0.6)), "top": (62, 5.6, 4.6, 45, (0, 0, 0.5)),
         "low": (32, 4.6, 0.75, 40, (0, -0.3, 0.55)), "head": (38, 3.3, 1.15, 85, (0.55, -1.75, 0.55)), "taillamp": (150, 3.4, 1.15, 80, (0.45, 1.85, 0.75)), "wheel": (80, 3.4, 0.75, 85, (0.85, -1.28, 0.36)), "window": (62, 3.4, 1.45, 60, (0.4, 0.0, 0.95)),
         "handle": (100, 3.0, 1.2, 70, (0.78, 0.3, 0.75)), "nose": (4, 3.6, 0.95, 60, (0, -1.9, 0.45)), "plate": (178, 3.6, 1.0, 62, (0, 1.9, 0.65)), "door": (118, 3.6, 1.45, 48, (0.5, -0.1, 0.8)), "deck": (150, 2.6, 2.0, 60, (0.45, 1.6, 0.95)), "hood": (15, 4.2, 2.1, 50, (0.0, -1.0, 0.75)),
         "cowl": (30, 2.6, 1.9, 70, (0.35, -0.62, 0.90)), "cowl2": (75, 2.4, 1.35, 90, (0.62, -0.58, 0.90)), "mirror": (50, 2.4, 1.25, 110, (0.86, -0.25, 0.95)), "mirror2": (150, 2.4, 1.2, 110, (0.86, -0.25, 0.95)), "badge": (4, 2.4, 0.75, 160, (0, -2.05, 0.52)), "badge2": (178, 2.4, 1.0, 130, (0, 2.1, 0.82)),
         "seam": (140, 2.6, 1.15, 85, (0.62, 1.95, 0.80)), "arch": (72, 2.4, 0.85, 110, (0.88, -1.28, 0.60))}


def load_car(name):
    """Near model, lighter levels and all wheels that fit: ({node: primitives}, facts)."""
    at = lambda f: os.path.join(ROOT, "public/models/cars", f + ".glb")
    car, info = load(at(name))
    return {**load(at("wheels"))[0], **car, **load(at(name + "_far"))[0]}, info


def build(opt, at=(0, 0, 0)):
    car, info = load_car(opt["car"])
    rims = car
    slots, lv = info["slots"], opt["level"]
    I = np.eye(3)
    at = np.array(at, float)
    drop = np.array([0, -opt["drop"], 0])
    count = 0
    if lv == 0:
        for n in ["body", "cabin", "door_L", "door_R", "seat_L", "seat_R", "steering"] + [p for p in opt["parts"] if p in car]:
            M = I
            if opt["open"] and n in ("door_L", "door_R"):
                a = math.radians(-opt["open"] if n == "door_L" else opt["open"])
                M = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
            put(car[n], M, car[n][0]["at"] + at + drop, opt, slots, n)
            count += sum(len(p["F"]) for p in car[n])
    else:
        put(car["far%d" % lv], I, at + drop, opt, slots, "far")
        count += len(car["far%d" % lv][0]["F"])
    c = math.radians(opt["camber"])
    for z, x, r, *_ in info["axles"]:
        for s in (1, -1):
            # the wheel's own axis is y in the build, here x after the turn below
            spin = np.array([[0, 0, 0], [0, 0, 0], [0, 0, 0]], float)
            _ = spin
            K = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])       # the top leans in
            M = np.diag([s, 1, float(s)]) @ K              # the right side is the same wheel turned around
            for kind in ("spin", "far", "still" if s > 0 else "stillR"):
                nd = "%s_%s_%d" % (opt["rim"], kind, lv)
                if nd in rims:
                    q = rims[nd]
                    put(q, M, at + [s * (x + opt["out"]), r, z], opt, slots, nd)
                    count += len(q[0]["F"])
    print("[show] level %d: %d triangles" % (lv, count))
    return count


def run(args):
    a = dict(q.split("=", 1) for q in args if "=" in q)
    h = a.get("color", "7a1018")
    rgb = tuple(((int(h[i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4))
    opt = dict(car=a.get("car", "coupe"), level=int(a.get("level", 0)), mode=a.get("mode", "look"), color=rgb, rim=a.get("rim", {"coupe": "split"}.get(a.get("car", "coupe"), "")), parts=[p for p in a.get("parts", "lip_stock,exhaust_stock").split(",") if p], drop=float(a.get("drop", 0)), camber=float(a.get("camber", 0)),
               open=float(a.get("open", 0)), tint=float(a.get("tint", 1)), out=float(a.get("out", 0)))
    SHAPE[0] = opt["car"]
    if not opt["rim"]:
        import fleet
        opt["rim"] = fleet.load(opt["car"]).rims[0]
    scene.reset()
    gpu.enable_optix()
    if opt["mode"] == "zebra":
        import look
        z = opt["zebra"] = look.zebra()
        opt["plain"] = bpy.data.materials.new("plain")
        n = true_normal(z.node_tree) if a.get("raw") != "1" else None
        if n is not None:
            t = z.node_tree
            geo, rf = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeVectorMath")
            rf.operation = "REFLECT"
            neg = t.nodes.new("ShaderNodeVectorMath"); neg.operation = "SCALE"; neg.inputs["Scale"].default_value = -1
            t.links.new(geo.outputs["Incoming"], neg.inputs[0]); t.links.new(neg.outputs[0], rf.inputs[0]); t.links.new(n, rf.inputs[1])
            sep = next(q for q in t.nodes if q.type == "SEPXYZ")
            t.links.new(rf.outputs[0], sep.inputs[0])
    MATS.clear()
    build(opt)
    render.sky(float(a.get("sun", 38)), float(a.get("az", 215)))
    render.ground(color="#4a4a48")
    w, hh = (int(v) for v in a.get("size", "1100x620").split("x"))
    files = []
    s = bpy.context.scene
    for n in a.get("views", "front34,side,rear34,front,rear,top").split(","):
        az, dist, height, lens, target = VIEWS[n]
        r = math.radians(az)
        s.camera = render.camera("c" + n, (math.sin(r) * dist, -math.cos(r) * dist, height), target, lens=lens)
        s.render.resolution_x, s.render.resolution_y = w, hh
        s.cycles.samples = int(a.get("samples", 16 if opt["mode"] == "zebra" else 96))
        s.cycles.use_denoising = opt["mode"] != "zebra"
        s.view_settings.view_transform = "Standard" if opt["mode"] in ("zebra", "sky") else "AgX"
        s.view_settings.exposure = 0 if opt["mode"] in ("zebra", "sky") else float(a.get("exposure", -3.5))
        s.render.filepath = paths.scratch("cars", "%s_%s.png" % (a.get("name", "show"), n))
        bpy.ops.render.render(write_still=True)
        files.append(s.render.filepath)
    return files, a.get("name", "show")


if __name__ == "__main__":
    f, n = run(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    render.sheet(f, paths.scratch("cars", n + ".jpg"), cols=2) if "cols" in render.sheet.__code__.co_varnames else render.sheet(f, paths.scratch("cars", n + ".jpg"))
