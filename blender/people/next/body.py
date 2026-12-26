"""Stage 1, only on this PC: the undressed person as plain arrays. MakeHuman base mesh and targets (CC0), read through the MPFB add-on (a tool).

    source .tmp/people/env.sh; node tools/blender.mjs --here blender/people/next/body.py -- student
Writes blender/people/next/high/body_<id>.npz: everything the later stages need, so they run without the add-on.
Blender axes: +x the person's left, -y the way they face, +z up, meters.
"""
import json
import os
import shutil
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from recipe import PEOPLE  # noqa: E402

import addon_utils  # noqa: E402

addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.user_default.mpfb.services.locationservice import LocationService  # noqa: E402
from bl_ext.user_default.mpfb.services.targetservice import TargetService  # noqa: E402

DATA = LocationService.get_user_data()
TARGETS = os.path.join(os.path.dirname(sys.modules["bl_ext.user_default.mpfb"].__file__), "data", "targets")


def coords(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    ev.to_mesh_clear()
    return v.reshape(-1, 3).copy()


def shaped(o):
    """All vertices with every target applied, helpers included, no mask."""
    keys = o.data.shape_keys.key_blocks
    n = len(o.data.vertices)
    base = np.empty(n * 3, np.float32)
    keys[0].data.foreach_get("co", base)
    out = base.copy()
    b = np.empty(n * 3, np.float32)
    for k in keys[1:]:
        if k.value and not k.mute:
            k.data.foreach_get("co", b)
            out += (b - base) * k.value
    return out.reshape(-1, 3)


def build(name, s):
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
    addon_utils.enable("bl_ext.user_default.mpfb", default_set=True, persistent=False)
    m = TargetService.get_default_macro_info_dict()
    m.update(s["macro"])
    m["race"] = dict(s["race"])
    lo, hi = 0.0, 1.0
    m["height"] = 0.5
    for _ in range(8):
        body = HumanService.create_human(macro_detail_dict=m, feet_on_ground=True)
        tall = float(np.ptp(coords(body)[:, 2]))
        if abs(tall - s["tall"]) < 0.004:
            break
        lo, hi = (m["height"], hi) if tall < s["tall"] else (lo, m["height"])
        m["height"] = (lo + hi) / 2
        if _ < 7:
            bpy.data.objects.remove(body)
    print("tall", tall)

    def load(path, w):
        TargetService.load_target(body, path, weight=w, name="t-" + os.path.basename(path).split(".")[0])

    for t, w in s["shape"].items():
        d, f = t.split("/")
        for g in ([f, "r-" + f[2:]] if f.startswith("l-") else [f]):
            load(os.path.join(TARGETS, d, g + ".target.gz"), w)
    for t, (l, r) in s["sides"].items():
        d, f = t.split("/")
        for side, w in (("l-", l), ("r-", r)):
            if w:
                TargetService.load_target(body, os.path.join(TARGETS, d, side + f + ".target.gz"), weight=w, name=f"side-{side}{f}")
    race = max(s["race"], key=s["race"].get)
    unit = lambda n: os.path.join(TARGETS, "expression", "units", race, n + ".target.gz")
    for n, w in s["face"].items():
        for side in ("left", "right") if "{}" in n else ("",):
            if w:
                load(unit(n.format(side)), w)
    rig = HumanService.add_builtin_rig(body, "game_engine")
    bpy.context.view_layer.update()
    v = shaped(body)
    blink = []
    for side in ("left", "right"):
        k = TargetService.load_target(body, unit(f"eye-{side}-closure"), weight=1.0, name="blink-" + side)
        blink.append(shaped(body) - v)
        k.value = 0
    me = body.data
    counts = np.array([len(p.vertices) for p in me.polygons])
    assert (counts == 4).all(), np.unique(counts)
    quads = np.empty(len(me.polygons) * 4, np.int32)
    me.polygons.foreach_get("vertices", quads)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    bones = [b.name for b in rig.data.bones]
    names = {g.index: g.name for g in body.vertex_groups}
    W = np.zeros((len(v), len(bones)), np.float32)
    groups = {}
    for i, x in enumerate(me.vertices):
        for g in x.groups:
            n = names[g.group]
            if n in bones:
                W[i, bones.index(n)] = g.weight
            else:
                groups.setdefault(n, []).append(i)
    # Real body faces only: helpers for clothes and joints go.
    print({k: len(x) for k, x in groups.items()})
    isbody = np.zeros(len(v), bool)
    isbody[groups["body"]] = True
    M = np.array(rig.matrix_world)
    joints = [dict(name=b.name, parent=bones.index(b.parent.name) if b.parent else -1, head=list(b.head_local), tail=list(b.tail_local)) for b in rig.data.bones]
    print("rig matrix", M.tolist(), "floor", v[isbody][:, 2].min())
    out = dict(v=v, quads=quads.reshape(-1, 4), uv=uv.reshape(-1, 4, 2), weights=W, isbody=isbody, blink_l=blink[0], blink_r=blink[1], joints=np.array(json.dumps(joints)), groups=np.array(json.dumps({k: x for k, x in groups.items()})))
    os.makedirs(os.path.join(HERE, "high"), exist_ok=True)
    # Eyeball, lashes: where they sit.
    for kind, which in (("eyes", "low-poly"), ("eyelashes", "eyelashes01")):
        d = os.path.join(DATA, kind, which)
        o = HumanService.add_mhclo_asset(os.path.join(d, next(f for f in sorted(os.listdir(d)) if f.endswith(".mhclo"))), body, asset_type="Eyes" if kind == "eyes" else "Eyelashes", subdiv_levels=0, material_type="GAMEENGINE")
        for x in o.modifiers:
            x.show_viewport = False
        e = o.data
        ev = np.empty(len(e.vertices) * 3, np.float32)
        e.vertices.foreach_get("co", ev)
        e.calc_loop_triangles()
        t = np.empty(len(e.loop_triangles) * 3, np.int32)
        e.loop_triangles.foreach_get("vertices", t)
        l = np.empty(len(e.loop_triangles) * 3, np.int32)
        e.loop_triangles.foreach_get("loops", l)
        u = np.empty(len(e.loops) * 2, np.float32)
        e.uv_layers[0].data.foreach_get("uv", u)
        out[kind + "_v"], out[kind + "_tri"], out[kind + "_uv"] = ev.reshape(-1, 3), t.reshape(-1, 3), u.reshape(-1, 2)[l].reshape(-1, 3, 2)
        if kind == "eyelashes":
            shutil.copy(os.path.join(d, next(f for f in sorted(os.listdir(d)) if f.endswith(".png"))), os.path.join(HERE, "high", "lashes.png"))
    np.savez_compressed(os.path.join(HERE, "high", f"body_{name}.npz"), **out)
    d = os.path.join(DATA, "skins", s["skin"])
    shutil.copy(os.path.join(d, next(f for f in sorted(os.listdir(d)) if f.endswith(".png"))), os.path.join(HERE, "high", f"skin_{name}.png"))
    print("BODY", name, len(v), "vertices", len(quads) // 4, "quads", isbody.sum(), "of the body", len(bones), "bones")


for one in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(PEOPLE):
    build(one, PEOPLE[one])
