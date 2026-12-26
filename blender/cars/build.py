"""Builds a car on the second machine: cuts the surface, makes the parts, measures how much sky every corner sees,
and writes dense parts to .tmp/cars/raw/<car>.{json,bin}. blender/cars/pack.mjs thins them out into the game's GLB.

    node tools/blender.mjs --gpu blender/cars/build.py
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from lib import gpu, paths, scene  # noqa: E402
import coupe  # noqa: E402
import coupe_lines  # noqa: E402
import coupe_parts  # noqa: E402
import kit  # noqa: E402
from mesh import Dense, Part, join  # noqa: E402
from surface import even  # noqa: E402

T0 = time.time()
TRACK = (0.7060, 0.7625)            # middle of the wheels from the middle of the car: tires flush with the fenders


def say(*a):
    print("[build] %5.1f s" % (time.time() - T0), *a, flush=True)


def as_object(name, part, L):
    me = bpy.data.meshes.new(name)
    v = np.stack([part.P[:, 1], part.P[:, 0] - L / 2, part.P[:, 2]], -1)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    m = np.stack([part.N[:, 1], part.N[:, 0], part.N[:, 2]], -1)
    F = part.F.copy()
    if len(F):                                    # the axes above are swapped, which turns a face over: wind each one after its normals
        A, B, C = (v[F[:, k]] for k in range(3))
        turned = (np.cross(B - A, C - A) * m[F].mean(1)).sum(1) < 0
        F[turned] = F[turned][:, ::-1]
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(m.tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def sky(jobs, reach=0.9, samples=96):
    """jobs: [(Part to measure, [Parts standing around it])]. Share of sky at every corner, the ground included."""
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = samples
    w = s.world or bpy.data.worlds.new("w")
    s.world = w
    w.light_settings.distance = reach
    s.render.bake.target = "VERTEX_COLORS"
    s.render.bake.use_selected_to_active = False
    out = []
    for part, around in jobs:
        o = as_object("bake", part, coupe.L)
        others = [as_object("near%d" % i, p, coupe.L) for i, p in enumerate(around) if len(p.F)]
        bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
        others.append(bpy.context.object)
        a = o.data.color_attributes.new("sky", "FLOAT_COLOR", "POINT")
        o.data.color_attributes.active_color = a
        mat = bpy.data.materials.new("b")
        mat.use_nodes = True
        o.data.materials.append(mat)
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="AO")
        c = np.empty(len(part.P) * 4, np.float32)
        a.data.foreach_get("color", c)
        out.append(np.clip(c.reshape(-1, 4)[:, 0], 0, 1))
        for q in [o] + others:
            bpy.data.objects.remove(q, do_unlink=True)
    return out


def calm(part, v, rounds=2):
    """Takes the grain out of the measured sky: every corner moves toward its neighbours."""
    e = np.concatenate([part.F[:, [0, 1]], part.F[:, [1, 2]], part.F[:, [2, 0]]])
    n = np.bincount(e.ravel(), minlength=len(part.P)).astype(float)
    for _ in range(rounds):
        s = np.bincount(e[:, 0], v[e[:, 1]], len(part.P)) + np.bincount(e[:, 1], v[e[:, 0]], len(part.P))
        v = np.where(n > 0, 0.4 * v + 0.6 * s / np.maximum(n, 1), v)
    return v


class Raw:
    def __init__(self):
        self.info, self.blob, self.at = [], [], 0

    def put(self, a):
        b = a.tobytes()
        b += b"\0" * (-len(b) % 4)
        r = {"at": self.at, "count": int(a.size), "type": {"float32": "f4", "uint8": "u1", "uint32": "u4"}[a.dtype.name]}
        self.blob.append(b)
        self.at += len(b)
        return r

    def part(self, name, part, sky_, **more):
        """glTF axes: x left, y up, z forward; the car's middle on the ground at 0."""
        at = np.asarray(more.pop("at", (coupe.L / 2, 0, 0)), float)
        p = part.P - at
        pos = np.stack([p[:, 1], p[:, 2], -p[:, 0]], -1)
        nor = np.stack([part.N[:, 1], part.N[:, 2], -part.N[:, 0]], -1)
        slot = np.array([kit.SLOTS.index(s) for s in part.slot], np.uint8) if len(part.P) else np.zeros(0, np.uint8)
        F = part.F
        A, B, C = (pos[F[:, k]] for k in range(3))
        n = np.cross(B - A, C - A)
        wrong = ((n * nor[F].mean(1)).sum(1) < 0).mean()
        if wrong > 0.5:
            F = F[:, ::-1]
            wrong = 1 - wrong
        self.info.append({"name": name, "origin": [round(float(v), 4) for v in (at[1], at[2], coupe.L / 2 - at[0])], "wrong": round(float(wrong), 4), **more,
                          "position": self.put(pos.astype(np.float32)), "normal": self.put(nor.astype(np.float32)), "uv": self.put(part.uv.astype(np.float32)), "index": self.put(F.astype(np.uint32)),
                          "slot": self.put(slot), "layer": self.put(part.layer.astype(np.uint8)), "tag": self.put(part.tag.astype(np.uint8)), "sky": self.put(np.round(np.clip(sky_, 0, 1) * 255).astype(np.uint8))})

    def save(self, name, **more):
        json.dump({"parts": self.info, "slots": kit.SLOTS, "layers": kit.LAYERS, **more}, open(paths.scratch("cars/raw", name + ".json"), "w", encoding="utf-8"), indent=1)
        open(paths.scratch("cars/raw", name + ".bin"), "wb").write(b"".join(self.blob))


def wheels():
    """All rims with tire, brake and caliper. x toward the outside of the car."""
    raw = Raw()
    tire, disc, cal = kit.tire(), kit.brake(), kit.caliper()
    for name, make in kit.RIMS.items():
        rim = make()
        turn = rim + tire + disc
        guard = Part()
        for part, tag_, goal in ((turn, "spin", 3400), (cal, "still", 240), (cal.moved(turn=[[-1, 0, 0], [0, 1, 0], [0, 0, 1]]).turned(), "stillR", 240)):
            hub = part.moved(by=(coupe.L / 2, 0, 0.325))
            s = sky([(hub, [])], 0.25, 64)[0]
            raw.part("%s_%s" % (name, tag_), part, calm(part, s, 1), at=(0, 0, 0), goal=goal, half=False, pane=False)
        say("wheel", name, len(turn.F))
        _ = guard
        f = kit.wheel_far(name)
        raw.part(name + "_far", f, np.full(len(f.P), 0.55), at=(0, 0, 0), goal=len(f.F), half=False, pane=False)
    raw.save("wheels")


if __name__ == "__main__":
    scene.reset()
    gpu.enable_optix()
    grid_ = even(coupe.SKIN, 430, 90, 190)
    say("grid")
    d = Dense(coupe.SKIN, grid_, coupe_lines.cuts(), coupe_lines.lines())
    d.spread(coupe_lines.PANELS)
    say("cut", len(d.F))
    nodes = coupe_parts.assemble(d)
    # what stands there for the others to see: halves with their other half
    whole = {k: join([p.both() if goal < 0 else p for p, goal in v["solid"]]) for k, v in nodes.items()}
    whole["door_R"] = whole["door_L"].mirrored()
    np.savez_compressed(paths.scratch("cars/raw", "coupe_grid.npz"), P=grid_[0].astype(np.float32), N=grid_[1].astype(np.float32))
    for k, p in whole.items():
        say(k, len(p.F), "NOT A NUMBER" if np.isnan(p.N).any() or np.isnan(p.P).any() else "")
    tire = kit.tire()
    stand = Part()
    for x in coupe.B.axles:
        for s in (-1, 1):
            t = tire if s > 0 else tire.mirrored()
            stand = stand + t.moved(by=(x, s * TRACK[x > 2], coupe.R))
    stock = ["body", "cabin", "door_L", "door_R", "seat_L", "seat_R", "steering", "exhaust_stock", "lip_stock"]
    raw = Raw()
    for k, v in nodes.items():
        near = [whole[q] for q in stock if q != k and not (q.split("_")[0] == k.split("_")[0] and k not in stock)] + [stand]
        at = v.get("at", (coupe.L / 2, 0, 0))
        for p, goal in v["solid"]:
            rest = [q.both() if g < 0 else q for q, g in v["solid"] if q is not p] + ([p.mirrored()] if goal < 0 else [])
            raw.part(k, p, calm(p, sky([(p, near + rest)])[0]), at=at, goal=abs(goal), half=goal < 0, pane=False)
        if "pane" in v:
            p, goal = v["pane"]
            raw.part(k, p, np.ones(len(p.P)), at=at, goal=abs(goal), half=goal < 0, pane=True)
        say("sky", k)
    for level, goal in ((1, 9000), (2, 2900), (3, 760)):
        p = coupe_parts.far(d, level)
        near = [p.mirrored(), stand]
        raw.part("far%d" % level, p, calm(p, sky([(p, near)])[0]), goal=goal // 2, half=True, pane=False, level=level)
        q = coupe_parts.far_lights(d, level)
        raw.part("far%d" % level, q, np.ones(len(q.P)), goal=len(q.F), half=True, pane=False, level=level)
        q = kit.layered(coupe_parts.mirror() + (coupe_parts.fin() if level == 1 else Part()))
        raw.part("far%d" % level, q, np.ones(len(q.P)), goal=(110, 40, 16)[level - 1], half=True, pane=False, level=level)
        if level == 1:
            for q in (whole["exhaust_stock"], whole["lip_stock"]):
                raw.part("far1", q, calm(q, sky([(q, near + [p])])[0]), goal=110, half=False, pane=False, level=level)
        say("far", level, len(p.F))
    raw.save("coupe", axles=[[round(coupe.L / 2 - x, 4), y] for x, y in zip(coupe.B.axles, TRACK)], radius=coupe.R, length=coupe.L)
    wheels()
    say("done")
