"""Builds a car on the second machine: cuts the surface, makes the parts, measures how much sky every corner sees,
and writes dense parts to .tmp/cars/raw/<car>.{json,bin}. blender/cars/pack.mjs thins them out into the game's GLB.

    node tools/blender.mjs --gpu blender/cars/build.py -- coupe wheels        or any type in designs.py: -- crossover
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
import fleet  # noqa: E402
import kit  # noqa: E402
from mesh import Part, join  # noqa: E402
from surface import even  # noqa: E402

T0 = time.time()
CAR = None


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
        o = as_object("bake", part, CAR.L)
        others = [as_object("near%d" % i, p, CAR.L) for i, p in enumerate(around) if len(p.F)]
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
        at = np.asarray(more.pop("at", (CAR.L / 2, 0, 0)), float)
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
        self.info.append({"name": name, "origin": [round(float(v), 4) for v in (at[1], at[2], CAR.L / 2 - at[0])], "wrong": round(float(wrong), 4), **more,
                          "position": self.put(pos.astype(np.float32)), "normal": self.put(nor.astype(np.float32)), "uv": self.put(part.uv.astype(np.float32)), "index": self.put(F.astype(np.uint32)),
                          "slot": self.put(slot), "layer": self.put(part.layer.astype(np.uint8)), "tag": self.put(part.tag.astype(np.uint8)), "sky": self.put(np.round(np.clip(sky_, 0, 1) * 255).astype(np.uint8))})

    def save(self, name, **more):
        json.dump({"parts": self.info, "slots": kit.SLOTS, "layers": kit.LAYERS, **more}, open(paths.scratch("cars/raw", name + ".json"), "w", encoding="utf-8"), indent=1)
        open(paths.scratch("cars/raw", name + ".bin"), "wb").write(b"".join(self.blob))


def put_wheel(raw, name, rim, turn, cal, far, r):
    """What turns, what stays still beside it on either side, and the flat wheel for far away. x toward the outside of the car."""
    for part, tag_, goal in ((rim + turn, "spin", 3400), (cal, "still", 240), (cal.moved(turn=[[-1, 0, 0], [0, 1, 0], [0, 0, 1]]).turned(), "stillR", 240)):
        hub = part.moved(by=(CAR.L / 2, 0, r))
        s = sky([(hub, [])], 0.25, 64)[0]
        raw.part("%s_%s" % (name, tag_), part, calm(part, s, 1), at=(0, 0, 0), goal=goal, half=False, pane=False, wheel=True)
    raw.part(name + "_far", far, np.full(len(far.P), 0.55), at=(0, 0, 0), goal=len(far.F), half=False, pane=False, wheel=True)
    say("wheel", name, len(rim.F) + len(turn.F))


def shared_wheels():
    """The coupe's rims and the after-market ones, all at 0.325 m."""
    raw = Raw()
    turn, cal = kit.tire() + kit.brake(), kit.caliper()
    for name, make in kit.RIMS.items():
        put_wheel(raw, name, make(), turn, cal, kit.wheel_far(arms={"fan": 10, "disc": 9, "six": 6}.get(name, 5)), 0.325)
    raw.save("wheels")


def build(car):
    """Every part of one car, dense, with the sky each corner sees."""
    d = car.dense(even(car.SKIN, 430, 90, 190))
    say("cut", len(d.F))
    P = car.parts(d)
    nodes = P.assemble()
    # what stands there for the others to see: halves with their other half
    whole = {k: join([p.both() if goal < 0 else p for p, goal in v["solid"]]) for k, v in nodes.items()}
    whole["door_R"] = whole["door_L"].mirrored()
    for k, p in whole.items():
        say(k, len(p.F), "NOT A NUMBER" if np.isnan(p.N).any() or np.isnan(p.P).any() else "")
    stand, T = Part(), car.track()
    for i, x in enumerate(car.A):
        tire = kit.tire(car.radii[i], car.tw[i], car.radii[i] - 0.082)
        for s in (-1, 1):
            stand = stand + (tire if s > 0 else tire.mirrored()).moved(by=(x, s * T[i], car.radii[i]))
    stock = [k for k in P.STOCK if k in whole]
    raw = Raw()
    for k, v in nodes.items():
        near = [whole[q] for q in stock if q != k and not (q.split("_")[0] == k.split("_")[0] and k not in stock)] + [stand]
        at = v.get("at", (car.L / 2, 0, 0))
        for p, goal in v["solid"]:
            rest = [q.both() if g < 0 else q for q, g in v["solid"] if q is not p] + ([p.mirrored()] if goal < 0 else [])
            raw.part(k, p, p.light if hasattr(p, "light") else calm(p, sky([(p, near + rest)])[0]), at=at, goal=abs(goal), half=goal < 0, pane=False)
        if "pane" in v:
            p, goal = v["pane"]
            raw.part(k, p, np.ones(len(p.P)), at=at, goal=abs(goal), half=goal < 0, pane=True)
        say("sky", k)
    for level, goal in ((1, 9000), (2, 2900), (3, 860)):
        p = P.far(level)
        near = [p.mirrored(), stand]
        raw.part("far%d" % level, p, calm(p, sky([(p, near)])[0]), goal=(getattr(car, "d", {}).get("goals", {}).get("far%d" % level, goal)) // 2, half=True, pane=False, level=level)
        q = P.far_lights(level)
        raw.part("far%d" % level, q, np.ones(len(q.P)), goal=len(q.F), half=True, pane=False, level=level)
        for q, goal, half in P.far_small(level):
            raw.part("far%d" % level, q, q.light if hasattr(q, "light") else calm(q, sky([(q, near + [p])])[0]), goal=goal, half=half, pane=False, level=level)
        say("far", level, len(p.F))
    for name in getattr(car, "rims", ()):
        rim, turn, cal = kit.wheel(car, name)
        n = car.d["rims"][name]
        put_wheel(raw, name, rim, turn, cal, kit.wheel_far(12, car.radii[0], car.tw[0], car.radii[0] - 0.098, n.get("far", n.get("n", 5))), car.radii[0])
    lid = getattr(P, "lid", None)
    if lid is not None:
        f = lid.facts()
        more = {"hood": [f["hinge"][1], round(car.L / 2 - f["hinge"][0], 4), f["angle"]], "edge": f["edge"]}
    else:
        more = {}
    raw.save(car.file, **more, axles=[[round(car.L / 2 - x, 4), round(t, 4), r, w] for x, t, r, w in zip(car.A, T, car.radii, car.tw)], radius=car.radii[0], length=car.L, tire=car.tw[0])


if __name__ == "__main__":
    scene.reset()
    gpu.enable_optix()
    for name in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["coupe", "wheels"]):
        CAR = fleet.load("coupe" if name == "wheels" else name)
        say(name)
        shared_wheels() if name == "wheels" else build(CAR)
    say("done")
