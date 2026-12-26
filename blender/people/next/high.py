"""Stage 3, on either machine: the fine skin. Head and hands divided three times, with creases, baked shade and thickness.

    node tools/blender.mjs --gpu blender/people/next/high.py -- [--look]
Reads high/posed_student.npz, writes high/skin_high.npz (fine) and high/skin_low.npz (one division, what the game mesh is cut from).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

sc = empty()
d = load("posed_student")
v, W = d["v"], d["weights"]


def grown(quads, verts, uvs, level):
    """The quads divided `level` times: a mesh with vertex groups for the bones and two flat maps."""
    used, inv = np.unique(quads, return_inverse=True)
    o = mesh("part", verts[used], inv.reshape(-1, 4), uvs[0])
    o.data.uv_layers.new(name="old").data.foreach_set("uv", uvs[1].astype(np.float32).ravel())
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = level
    m.uv_smooth = "PRESERVE_BOUNDARIES"
    m.quality = 4
    for k in range(W.shape[1]):
        w = W[used, k]
        if (w > 0).any():
            g = o.vertex_groups.new(name=str(k))
            for x in np.unique(np.round(w[w > 0], 3)):
                g.add(np.flatnonzero(np.round(w, 3) == x).tolist(), float(x), "REPLACE")
    return o


def arrays(o, weights=True):
    me = evaluated(o)
    out = dict(v=co(me), n=normals(me))
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    t, l = np.empty(n * 3, np.int32), np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    me.loop_triangles.foreach_get("loops", l)
    out["tri"] = t.reshape(-1, 3)
    for k, name in ((0, "uv"), (1, "old")):
        u = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[k].data.foreach_get("uv", u)
        out[name] = u.reshape(-1, 2)[l].reshape(-1, 3, 2)
    if weights:
        names = [int(g.name) for g in o.vertex_groups]
        w = np.zeros((len(me.vertices), W.shape[1]), np.float32)
        for i, x in enumerate(me.vertices):
            for g in x.groups:
                w[i, names[g.group]] = g.weight
        out["weights"] = w
    return out, me


def shade(me, blockers, samples, far):
    """Share of open sky around each vertex, up to `far` meters: a bake into a color attribute."""
    for x in sc.collection.objects:
        x.hide_render = True
    o = bpy.data.objects.new("bake", me)
    sc.collection.objects.link(o)
    for b in blockers:
        b.hide_render = False
    me.materials.clear()
    m = bpy.data.materials.new("ao")
    m.use_nodes = True
    me.materials.append(m)
    c = me.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = c
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.light_settings.distance = far
    sc.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    a = np.empty(len(me.vertices) * 4, np.float32)
    me.color_attributes["ao"].data.foreach_get("color", a)
    bpy.data.objects.remove(o)
    return a.reshape(-1, 4)[:, 0]


def thickness(p, n, tri):
    """How far it is to the other side, meters: rays inward in a narrow cone, the median of nine."""
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(p.tolist(), tri.tolist())
    rng = np.random.default_rng(2)
    out = np.full(len(p), 0.1, np.float32)
    cone = rng.normal(size=(7, 3)) * 0.35
    for i in range(len(p)):
        got = []
        a = Vector(p[i] - n[i] * 0.0004)
        for c in cone:
            h = tree.ray_cast(a, Vector(-n[i] + c).normalized(), 0.05)
            got.append(h[3] if h[0] is not None else 0.05)
        out[i] = sorted(got)[3]
    return out


# the whole body stands around as a blocker
bq = d["body_quads"]
def without(*gone):
    """The body quads that are in none of the given sets."""
    key = lambda q: np.sort(q, axis=1) @ np.array([1, 10 ** 5, 10 ** 10, 0]) + np.sort(q, axis=1)[:, 3] * 7919
    return bq[~np.isin(key(bq.astype(np.int64)), np.concatenate([key(g.astype(np.int64)) for g in gone]))]


eyes = mesh("eyeballs", d["eyes_v"], d["eyes_tri"])
gpu(sc, 64)
fine, low = {}, {}
for part, uvname in (("head", ("head_map", "head_old")), ("hand", ("hand_map", "hand_old"))):
    q = d[part + "_quads"]
    side = None
    if part == "hand":
        side = d["hand_side"]
        q, uv = q[side == 0], [d[k][side == 0] for k in uvname]
    else:
        uv = [d[k] for k in uvname]
    whole = mesh("whole_" + part, v, without(q))
    o = grown(q, v, uv, 3 if part == "head" else 2)
    a, me = arrays(o, False)
    a["ao"] = shade(me, [whole, eyes], 160, 0.09 if part == "head" else 0.05)
    a["thick"] = thickness(a["v"], a["n"], a["tri"])
    fine.update({f"{part}_{k}": x for k, x in a.items()})
    print(part, "fine", len(a["v"]), len(a["tri"]), "shade", a["ao"].min(), a["ao"].mean(), "thick", np.percentile(a["thick"], [1, 20, 50]))
    sc.collection.objects.unlink(o)
    if part == "hand":  # both hands for the game
        q, uv = d["hand_quads"], [d[k] for k in uvname]
    o = grown(q, v, uv, 1)
    a, _ = arrays(o)
    if part == "head":
        o2 = grown(q, v + d["blink"], uv, 1)
        a["blink"] = arrays(o2, False)[0]["v"] - a["v"]
    low.update({f"{part}_{k}": x for k, x in a.items()})
    print(part, "low", len(a["v"]), len(a["tri"]))
save("skin_high", **fine)
save("skin_low", **low)

if "--look" in sys.argv:
    sc = empty()
    c = clay()
    for part in ("head", "hand"):
        o = mesh(part, fine[part + "_v"], fine[part + "_tri"])
        o.data.materials.append(c)
    whole = mesh("whole", v, without(d["head_quads"], d["hand_quads"][d["hand_side"] == 0]))
    whole.modifiers.new("s", "SUBSURF").render_levels = 2
    whole.data.materials.append(c)
    e = mesh("eyes", d["eyes_v"], d["eyes_tri"])
    e.data.materials.append(clay((0.8, 0.8, 0.8), 0.1))
    gpu(sc, 48)
    light(sc)
    top = v[bq].reshape(-1, 3)[:, 2].max()
    j = {b["name"]: b for b in json.loads(str(d["joints"]))}
    shoot(sc, "r1_face.png", (0.28, -0.95, top - 0.12), (0, -0.02, top - 0.12), 85, (900, 900))
    shoot(sc, "r1_side.png", (1.0, -0.1, top - 0.12), (0, -0.02, top - 0.12), 85, (900, 900))
    h = np.array(j["middle_01_l"]["head"])
    shoot(sc, "r1_hand.png", h + (0.55, -0.35, 0.1), h, 85, (900, 900))
    shoot(sc, "r1_body.png", (0.9, -4, 1.1), (0, 0, 0.9), 85, (900, 900))
