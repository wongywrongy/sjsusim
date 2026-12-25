"""Step 2 of a bake: Cycles measures the light that reaches every sample point.

    node tools/blender.mjs [--gpu] blender/bake/trace.py -- <work folder> [<work folder> ...] [--samples 256] [--test]

Reads  <work>/model/, charts.npz, scene.npz.   Writes  <work>/light.npz, one number per sample point and layer:
    sky     share of a white sky (no sun) that arrives directly, 1 = an open roof
    bounce  the same light after up to four bounces: walls 0.35, ground 0.20
    back    share of the view that is the back of something: the point is buried in a wall
    near    share of the view that is free for the first two meters: low in corners, reveals, under eaves, at wall feet
    lamps   light from the building's own lamps and lit windows, in the game's units

Each sample point becomes a tiny triangle that no ray can see, with one pixel of a picture to itself; Cycles bakes that
picture. So a sample never lands beside a thin window frame, and nothing bleeds from one surface to the next.
"""
import json
import os
import sys
import time

import bpy
import numpy as np
import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))

WALL, GROUND = 0.35, 0.20
CARD = os.environ.get("SJSU_GPU_NAME") or "RTX 4090"     # the second machine names its own
WINDOW = 0.11            # radiance of see-through glass after dark, lit and dark rooms together (src/light, lcRooms)
REACH = 2.0              # meters that count as near
TILE = 1024              # samples per bake: TILE x TILE


def yup(a):
    """Game frame (+Y up, -Z north) to Blender's (+Z up)."""
    a = np.asarray(a, np.float32).reshape(-1, 3)
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)


def mesh(name, co, faces, mats, slot=None, uv=None):
    me = bpy.data.meshes.new(name)
    faces = np.asarray(faces, np.int32)
    me.vertices.add(len(co))
    me.vertices.foreach_set("co", np.asarray(co, np.float32).ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(faces), 3, np.int32))
    if slot is not None:
        me.polygons.foreach_set("material_index", np.asarray(slot, np.int32))
    if uv is not None:
        me.uv_layers.new(name="uv").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    me.update(calc_edges=True)
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


class Look:
    """One material per surface, whose emission is switched between the passes."""

    def __init__(self, name, albedo, coverage=1.0):
        self.m = m = bpy.data.materials.new(name)
        m.use_nodes = True
        t = self.t = m.node_tree
        t.nodes.clear()
        out = t.nodes.new("ShaderNodeOutputMaterial")
        d = t.nodes.new("ShaderNodeBsdfDiffuse")
        d.inputs["Color"].default_value = (albedo, albedo, albedo, 1)
        self.e = t.nodes.new("ShaderNodeEmission")
        self.e.inputs["Color"].default_value = (1, 1, 1, 1)
        self.e.inputs["Strength"].default_value = 0
        add = t.nodes.new("ShaderNodeAddShader")
        t.links.new(d.outputs[0], add.inputs[0])
        t.links.new(self.e.outputs[0], add.inputs[1])
        last = add
        if coverage < 0.999:
            mix, clear = t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeBsdfTransparent")
            mix.inputs[0].default_value = coverage
            t.links.new(clear.outputs[0], mix.inputs[1])
            t.links.new(add.outputs[0], mix.inputs[2])
            last = mix
        t.links.new(last.outputs[0], out.inputs[0])
        self.g = t.nodes.new("ShaderNodeNewGeometry")
        self.glow = None            # (strength, image or None)
        m.cycles.emission_sampling = "NONE"

    def dark(self):
        for l in list(self.e.inputs["Strength"].links) + list(self.e.inputs["Color"].links):
            self.t.links.remove(l)
        self.e.inputs["Strength"].default_value = 0
        self.m.cycles.emission_sampling = "NONE"

    def backs(self):
        self.dark()
        self.t.links.new(self.g.outputs["Backfacing"], self.e.inputs["Strength"])

    def evening(self):
        self.dark()
        if self.glow:
            strength, picture, small = self.glow
            self.e.inputs["Strength"].default_value = strength
            if picture:
                n = self.t.nodes.new("ShaderNodeTexImage")
                n.image = picture
                self.t.links.new(n.outputs["Color"], self.e.inputs["Color"])
            self.m.cycles.emission_sampling = "FRONT" if small else "NONE"


def sky(strength):
    w = bpy.context.scene.world or bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    out, bg = t.nodes.new("ShaderNodeOutputWorld"), t.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (1, 1, 1, 1)          # 0.8 gray unless told otherwise
    where, z, up = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeSeparateXYZ"), t.nodes.new("ShaderNodeMath")
    up.operation = "GREATER_THAN"
    up.inputs[1].default_value = 0.0
    mul = t.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = strength
    t.links.new(where.outputs["Generated"], z.inputs[0])
    t.links.new(z.outputs["Z"], up.inputs[0])
    t.links.new(up.outputs[0], mul.inputs[0])
    t.links.new(mul.outputs[0], bg.inputs["Strength"])
    t.links.new(bg.outputs[0], out.inputs[0])


def setup(gpu, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    if gpu:
        from lib import gpu as G
        G.enable_optix(s)
    c = s.cycles
    c.samples = samples
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.max_bounces = 5
    c.diffuse_bounces = 4
    c.transparent_max_bounces = 8
    c.sample_clamp_indirect = 0
    c.sample_clamp_direct = 0
    c.blur_glossy = 0
    c.seed = 3
    b = s.render.bake
    b.margin = 0
    b.use_clear = True
    b.use_selected_to_active = False
    b.target = "IMAGE_TEXTURES"
    return s


def bake(pos, nrm, passes, looks, samples):
    """passes: [(name, prepare, direct, indirect, share of the samples)]. Returns {name: value per point}."""
    s = bpy.context.scene
    out = {n: np.zeros(len(pos), np.float32) for n, *_ in passes}
    probe = bpy.data.materials.new("probe")
    probe.use_nodes = True
    t = probe.node_tree
    t.nodes.clear()
    o, d, im = t.nodes.new("ShaderNodeOutputMaterial"), t.nodes.new("ShaderNodeBsdfDiffuse"), t.nodes.new("ShaderNodeTexImage")
    d.inputs["Color"].default_value = (1, 1, 1, 1)
    t.links.new(d.outputs[0], o.inputs[0])
    ao, glow = t.nodes.new("ShaderNodeAmbientOcclusion"), t.nodes.new("ShaderNodeEmission")
    ao.samples, ao.inside, ao.only_local = 4, False, False
    ao.inputs["Distance"].default_value = REACH
    t.links.new(ao.outputs["AO"], glow.inputs["Strength"])
    glow.inputs["Color"].default_value = (1, 1, 1, 1)
    t.nodes.active = im
    for first in range(0, len(pos), TILE * TILE):
        p, n = yup(pos[first:first + TILE * TILE]), yup(nrm[first:first + TILE * TILE])
        k = len(p)
        rows = (k + TILE - 1) // TILE
        ref = np.where(np.abs(n[:, [2]]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
        a = np.cross(ref, n)
        a /= np.linalg.norm(a, axis=1)[:, None]
        b = np.cross(n, a)
        c = p + n * 0.006
        r = 0.004
        turn = [(np.cos(x), np.sin(x)) for x in (np.pi / 2, np.pi * 7 / 6, np.pi * 11 / 6)]
        co = np.stack([c + a * (r * x) + b * (r * y) for x, y in turn], 1).reshape(-1, 3)
        px = np.stack([np.arange(k) % TILE + 0.5, np.arange(k) // TILE + 0.5], 1)
        uv = np.stack([(px + [0.48 * x, 0.48 * y]) / [TILE, rows] for x, y in turn], 1).reshape(-1, 2)
        ob = mesh("probe", co, np.arange(3 * k).reshape(-1, 3), [probe], uv=uv)
        for v in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
            setattr(ob, "visible_" + v, False)
        picture = bpy.data.images.new("bake", TILE, rows, float_buffer=True, alpha=False, is_data=True)
        im.image = picture
        for q in bpy.context.selected_objects:
            q.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        for name, prepare, direct, indirect, share in passes:
            prepare()
            s.cycles.samples = max(8, int(samples * share))
            s.render.bake.use_pass_direct, s.render.bake.use_pass_indirect, s.render.bake.use_pass_color = direct, indirect, False
            t.links.new((glow if name == "near" else d).outputs[0], o.inputs[0])
            bpy.ops.object.bake(type="EMIT" if name == "near" else "DIFFUSE")
            px4 = np.empty(TILE * rows * 4, np.float32)
            picture.pixels.foreach_get(px4)
            out[name][first:first + k] = px4.reshape(-1, 4)[:k, :3].mean(1)
        bpy.data.images.remove(picture)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    return out


def light_passes(looks):
    def day():
        sky(1.0)
        for l in looks:
            l.dark()

    def backs():
        sky(0.0)
        for l in looks:
            l.backs()

    def evening():
        sky(0.0)
        for l in looks:
            l.evening()
    return [("sky", day, True, False, 1.0), ("bounce", day, False, True, 0.75), ("near", day, False, False, 0.15), ("back", backs, True, False, 0.2), ("lamps", evening, True, True, 1.0)]


def test(samples):
    """Cases with a known answer: open roof 1, open wall 0.5 sky and 0.1 off the ground, under a wide slab about 0."""
    ground, wall = Look("ground", GROUND), Look("wall", WALL)
    mesh("ground", yup([[-900, 0, -900], [900, 0, -900], [900, 0, 900], [-900, 0, 900]]), [(0, 2, 1), (0, 3, 2)], [ground.m])
    mesh("slab", yup([[80, 3, -20], [120, 3, -20], [120, 3, 20], [80, 3, 20]]), [(0, 2, 1), (0, 3, 2)], [wall.m])
    pos = np.array([[0, 5, 0], [0, 5, 0], [0, 5, 0], [100, 1, 0], [100, 2.99, 0], [0, 0.01, 0], [0, 1, 0]], float)
    nrm = np.array([[0, 1, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0], [0, -1, 0], [1, 0, 0], [1, 0, 0]], float)
    r = bake(pos, nrm, light_passes([ground, wall])[:3], [], samples)
    # A wall h above the ground loses the part of its view that meets the ground within REACH: known in closed form.
    a = np.arcsin(1 / REACH)
    near = 0.5 + (2 * a + np.sin(2 * a)) / (2 * np.pi)
    print("[trace] near  ", np.round(r["near"], 3), "expected 1, 1, 1, 1, 1, 0.5, about", round(near, 2))
    print("[trace] sky   ", np.round(r["sky"], 3), "expected 1, 0.5, 0, about 0.02, 0")
    print("[trace] bounce", np.round(r["bounce"], 3), "expected 0, 0.1, 0.2, small, small")
    want = [(r["sky"][0], 1), (r["sky"][1], 0.5), (r["sky"][2], 0), (r["bounce"][0], 0), (r["bounce"][1], 0.1), (r["bounce"][2], 0.2)]
    want += [(r["near"][0], 1), (r["near"][1], 1), (r["near"][5], 0.5)]
    if any(abs(a - b) > 0.02 for a, b in want) or r["sky"][3] > 0.05 or not 0.6 < r["near"][6] < 0.95:
        raise SystemExit("[trace] the numbers are wrong")


def run(work, gpu, samples):
    t0 = time.time()
    setup(gpu, samples)
    folder = os.path.join(work, "model")
    with open(os.path.join(folder, "model.json"), encoding="utf-8") as f:
        info = json.load(f)
    with open(os.path.join(work, "lamps.json"), encoding="utf-8") as f:
        lamps = json.load(f)
    tri = np.fromfile(os.path.join(folder, "pos.f32"), np.float32).reshape(-1, 3)
    uv0 = np.fromfile(os.path.join(folder, "uv0.f32"), np.float32).reshape(-1, 2) * [1, -1] + [0, 1]
    ch, sc = np.load(os.path.join(work, "charts.npz")), np.load(os.path.join(work, "scene.npz"))

    looks, slot, keep = [], np.zeros(len(tri) // 3, np.int32), np.ones(len(tri) // 3, bool)
    for q in info["prims"]:
        s = slice(q["first"], q["first"] + q["count"])
        l = Look(q["material"], WALL, q["coverage"])
        if q["alpha"] == "BLEND":
            # Glass lets the light through; after dark it glows with the rooms behind it. Doors and railings: see lamps.json.
            l = Look(q["material"], 0.0, 0.0)
            l.glow = (WINDOW, None, False)
            keep[s] = q["glows"]
        elif q["extras"].get("night") == "windows":
            pic = None
            if q["emissiveTexture"]:
                name = os.path.join(folder, q["emissiveTexture"])
                with open(name, "rb") as f:          # on the second machine this is what fetches the file
                    f.read(1)
                pic = bpy.data.images.load(name)
            l.glow = (float(np.mean(q["emissive"])) * q["emissiveStrength"], pic, False)
        slot[s] = len(looks)
        looks.append(l)
    glass = [l for l in looks if l.glow and l.glow[1] is None]
    for l in lamps:
        if not l["triangles"]:
            continue
        look = Look("lamp", 0.8)
        look.glow = (l["radiance"], None, True)
        slot[l["triangles"]] = len(looks)
        looks.append(look)
    b = mesh("building", yup(tri), np.arange(len(tri)).reshape(-1, 3)[keep], [l.m for l in looks], slot[keep], uv0.reshape(-1, 3, 2)[keep].reshape(-1, 2))
    del b
    ground, around = Look("ground", GROUND), Look("around", WALL)
    mesh("terrain", yup(sc["tv"]), sc["tf"], [ground.m])
    low = float(sc["tv"][:, 1].min()) - 0.5
    mesh("plain", yup([[-3000, low, -3000], [3000, low, -3000], [3000, low, 3000], [-3000, low, 3000]]), [(0, 2, 1), (0, 3, 2)], [ground.m])
    if len(sc["nf"]):
        mesh("around", yup(sc["nv"]), sc["nf"], [around.m])
    around.backs = around.dark
    looks += [ground, around]

    passes = light_passes(looks)
    if not any(l.glow for l in looks):
        passes = passes[:4]

    # See-through glass is a window only after dark: a one-sided sheet that shines and stops nothing.
    for l in glass:
        l.backs = l.dark
        mix = next(n for n in l.t.nodes if n.type == "MIX_SHADER")
        clear = next(n for n in l.t.nodes if n.type == "BSDF_TRANSPARENT")
        add = l.t.nodes.new("ShaderNodeAddShader")
        out = next(n for n in l.t.nodes if n.type == "OUTPUT_MATERIAL")
        l.t.links.new(clear.outputs[0], add.inputs[0])
        l.t.links.new(l.e.outputs[0], add.inputs[1])
        l.t.links.new(add.outputs[0], out.inputs[0])
        l.t.nodes.remove(mix)
    r = bake(ch["s_pos"], ch["s_nrm"], passes, looks, samples)
    if "lamps" not in r:
        r["lamps"] = np.zeros_like(r["sky"])
    np.savez(os.path.join(work, "light.npz"), samples=samples, **r)
    print("[trace] %s: %d points x %d rays on the %s, %.1f s; sky %.2f, bounce %.2f, buried %.1f %%, lamps up to %.2f" % (
        os.path.basename(work), len(r["sky"]), samples, CARD if gpu else "CPU", time.time() - t0, r["sky"].mean(), r["bounce"].mean(), (r["back"] > 0.5).mean() * 100, r["lamps"].max()))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    samples = 256
    if "--samples" in args:
        i = args.index("--samples")
        samples = int(args[i + 1])
        del args[i:i + 2]
    on_gpu = "--cpu" not in args
    folders = [a for a in args if not a.startswith("--")]
    if "--test" in args:
        setup(on_gpu, samples)
        test(samples)
    for w in folders:
        run(os.path.abspath(w), on_gpu, samples)
