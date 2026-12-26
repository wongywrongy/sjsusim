"""The dressed person in the light of an afternoon, with the baked sheets: node tools/blender.mjs --gpu blender/people/next/view.py -- out [lod=0] [night] view view ...

Outfit colors come from recipe.py like in the game. Tangent frames are Blender's, close to those of the game.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import recipe

args = sys.argv[sys.argv.index("--") + 1:]
out, rest = args[0], args[1:]
lod = next((int(a[4:]) for a in rest if a.startswith("lod=")), 0)
only = next((a[5:].split(",") for a in rest if a.startswith("only=")), None)
pose = next((a[5:] for a in rest if a.startswith("pose=")), None)
night = "night" in rest
views = [a for a in rest if "=" not in a and a != "night"]
sc = empty()
gpu(sc, 96)
O = recipe.PEOPLE["student"]["outfit"]
lin = lambda c: tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c)

PIECES = dict(head=(0, "skin", 0), hands=(0, "skin", 0), eyes=(0, "eye", None), lashes=(0, "lash", None), hoodie=(1, "top", 1), hood=(1, "top", 1), jeans=(2, "bottom", 2), shoes=(3, "shoes", None), socks=(3, "shoes", None), bag=(3, "bag", 3), hair=(3, "hair", None))
REPEAT = {0: 28, 1: 70, 2: 78, 3: 65}
imgs = {}


def img(name, data):
    if name not in imgs:
        p = os.path.join(HIGH, name + ".png")
        open(p, "rb").read(1)
        i = bpy.data.images.load(p)
        i.colorspace_settings.name = "Non-Color" if data else "sRGB"
        i.alpha_mode = "CHANNEL_PACKED"
        imgs[name] = i
    return imgs[name]


def material(piece):
    sheet, kind, weave = PIECES[piece]
    m = bpy.data.materials.new(piece)
    m.use_nodes = True
    t = m.node_tree
    N, L = t.nodes, t.links
    b = N["Principled BSDF"]
    new = N.new

    def tex(name, data, scale=1):
        x = new("ShaderNodeTexImage")
        x.image = img(name, data)
        if scale != 1:
            u, mp = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
            u.uv_map = "UV"
            mp.inputs["Scale"].default_value = (scale, scale, 1)
            L.new(u.outputs[0], mp.inputs[0])
            L.new(mp.outputs[0], x.inputs[0])
        return x

    def mul(a, c, f=1.0):
        x = new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "MULTIPLY"
        x.inputs[0].default_value = f if not hasattr(f, "links") else 1
        if hasattr(f, "links"):
            L.new(f, x.inputs[0])
        L.new(a, x.inputs[6])
        if hasattr(c, "links"):
            L.new(c, x.inputs[7])
        else:
            x.inputs[7].default_value = (*c, 1)
        return x.outputs[2]

    def math_(op, a, c):
        x = new("ShaderNodeMath")
        x.operation = op
        for i, q in enumerate((a, c)):
            if hasattr(q, "links"):
                L.new(q, x.inputs[i])
            else:
                x.inputs[i].default_value = q
        return x.outputs[0]

    c, n = tex(f"sheet{sheet}_color", False), tex(f"sheet{sheet}_nra", True)
    col = c.outputs[0]
    if kind in ("top", "bottom", "bag"):
        col = mul(col, lin(O[kind]), c.outputs[1])
    if kind == "hair":
        col = mul(col, lin(O["hair"]))
    s = new("ShaderNodeSeparateColor")
    L.new(n.outputs[0], s.inputs[0])
    x, y, rough = s.outputs[0], s.outputs[1], s.outputs[2]
    if weave is not None:
        w = tex(f"weave{weave}", True, REPEAT[weave])
        ws = new("ShaderNodeSeparateColor")
        L.new(w.outputs[0], ws.inputs[0])
        x = math_("ADD", x, math_("SUBTRACT", ws.outputs[0], .5))
        y = math_("ADD", y, math_("SUBTRACT", ws.outputs[1], .5))
        g = math_("ADD", math_("MULTIPLY", ws.outputs[2], 1.1), .45)
        cc = new("ShaderNodeCombineColor")
        for i in range(3):
            L.new(g, cc.inputs[i])
        col = mul(col, cc.outputs[0])
    # z from x and y; the picture's y runs down
    j = new("ShaderNodeCombineColor")
    L.new(x, j.inputs[0])
    L.new(math_("SUBTRACT", 1, y), j.inputs[1])
    a, d = math_("MULTIPLY_ADD", x, 2), math_("MULTIPLY_ADD", y, 2)
    for q in (a, d):
        q.node.inputs[2].default_value = -1
    z2 = math_("SUBTRACT", math_("SUBTRACT", 1, math_("MULTIPLY", a, a)), math_("MULTIPLY", d, d))
    L.new(math_("ADD", math_("MULTIPLY", math_("SQRT", math_("MAXIMUM", z2, .02), 0), .5), .5), j.inputs[2])
    nm = new("ShaderNodeNormalMap")
    nm.uv_map = "UV"
    L.new(j.outputs[0], nm.inputs["Color"])
    L.new(nm.outputs[0], b.inputs["Normal"])
    L.new(rough, b.inputs["Roughness"])
    L.new(col, b.inputs["Base Color"])
    b.inputs["Specular IOR Level"].default_value = .5 if kind in ("skin", "eye") else .18 if kind == "hair" else .3
    if kind == "skin":
        b.inputs["Subsurface Weight"].default_value = 1
        b.inputs["Subsurface Radius"].default_value = (1, .35, .18)
        b.inputs["Subsurface Scale"].default_value = .0022
    if kind in ("hair", "lash"):
        L.new(c.outputs[1], b.inputs["Alpha"])
        L.new(rough, b.inputs["Roughness"])
    return m


mats = {}
# several poses next to each other: pose=a,b,c gap=0.9
who = pose.split(",") if pose else [None]
gap = next((float(a[4:]) for a in rest if a.startswith("gap=")), .95)
yaws = next(([float(x) for x in a[4:].split(",")] for a in rest if a.startswith("yaw=")), [0])
for i, one in enumerate(who):
    q = load("pose_" + one) if one else None
    ang = math.radians(yaws[i % len(yaws)])
    R = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])
    for name in PIECES:
        if only and name not in only:
            continue
        d = load("lod_" + name)
        t = d[f"tri{lod}"]
        if not len(t):
            continue
        v, n = (q[name + "_v"], q[name + "_n"]) if q else (d["v"], d["n"])
        v, n = v @ R.T + [(i - (len(who) - 1) / 2) * gap, 0, 0], n @ R.T
        uv = d["uv"][t].copy()
        uv[..., 1] = 1 - uv[..., 1]
        o = mesh(name, v, t, uv)
        o.data.normals_split_custom_set_from_vertices(n.tolist())
        if name not in mats:
            mats[name] = material(name)
        o.data.materials.append(mats[name])
g = mesh("ground", [(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [[0, 1, 2, 3]])
g.data.materials.append(clay((.33, .32, .31), .9))
light(sc, (52, 0, 28), 3.2, .7)
if night:
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = .012
    s = next(o for o in sc.objects if o.type == "LIGHT")
    s.data.type = "SPOT"
    s.location, s.data.energy, s.data.color = (1.3, -1.6, 4.2), 420, (1, .78, .55)
    s.data.spot_size = 2.4
    s.rotation_euler = (Vector((0, 0, 1)) - s.location).to_track_quat("-Z", "Y").to_euler()
V = {"front": ((0, -4, 1.1), (0, 0, .92), 72), "three": ((2.2, -3.3, 1.3), (0, 0, .92), 72), "back": ((-1.4, 3.8, 1.3), (0, 0, .92), 72), "side": ((4, 0, 1.1), (0, 0, .92), 72),
     "top": ((.8, -1.7, 1.6), (0, 0, 1.32), 70), "topback": ((.8, 1.9, 1.8), (0, 0, 1.35), 70), "legs": ((1.1, -2.2, .7), (0, 0, .4), 70), "foot": ((.75, -.75, .38), (.11, -.05, .05), 85), "hand": ((.75, -.62, 1.0), (.29, -.11, .84), 85),
     "face": ((.24, -.95, 1.66), (0, -.03, 1.655), 85), "faceside": ((1, -.1, 1.66), (0, -.02, 1.66), 85), "faceback": ((.5, .95, 1.75), (0, 0, 1.66), 85), "eyes": ((.10, -.52, 1.665), (0.005, -.1, 1.655), 100), "sleeve": ((1.0, -1.0, 1.2), (.25, -.03, 1.12), 85)}
W = (len(who)) * gap
V["strip"] = ((W * .12, -W * 1.55 - 1.2, 1.25), (0, 0, .88), 50)
for k in views:
    at, to, lens = V[k]
    if k == "strip":
        shoot(sc, f"{out}_{k}.png", at, to, lens, (1920, int(1920 * 2.05 / W) if W > 2.2 else 1080))
        continue
    shoot(sc, f"{out}_{k}.png", at, to, lens, (700, 900) if k in ("front", "three", "back", "side") else (900, 900))
