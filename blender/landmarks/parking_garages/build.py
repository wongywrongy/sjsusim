"""The three parking garages from one parametric script.

    node tools/blender.mjs blender/landmarks/parking_garages/build.py [-- west,south,north] [--views a,b] [--no-preview] [--far]

Writes garage_<name>.blend, both GLBs per garage, and override.json, structure.json, stalls.json and dims.json for all three.
"""
import importlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import kit  # noqa: E402
from lib import paths, scene  # noqa: E402

ALL = ("west", "south", "north")


def merged(file, key, value):
    """Update one garage's entry of a shared JSON file, so a single garage can be rebuilt alone."""
    path = os.path.join(HERE, file)
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    if file == "structure.json":
        items = {s["building"]: s for s in data.get("structures", [])}
        items[key] = value
        return {"structures": [items[k] for k in sorted(items)]}
    if file == "stalls.json":
        data = {"about": "Parking stalls in world meters. x, y, z: middle of the stall on its deck. heading: compass bearing in degrees a car faces when parked nose in. level 0 is the ground.",
                "garages": dict(data.get("garages", {}), **{key: value})}
        data["garages"] = {k: data["garages"][k] for k in sorted(data["garages"])}
        return data
    data[key] = value
    return {k: data[k] for k in sorted(data)}


def main():
    args = paths.script_args()
    names = [n for n in ALL if args and n in args[0].split(",")] or list(ALL)
    for n in names:
        mod = importlib.import_module(n)
        scene.reset()
        budgets, objs, near = {}, {}, None
        for lod in (0, 1):
            g = mod.build(lod)
            near = near or g
            if lod:
                g.m.fold(kit.FAR)
            lib, size = kit.library("garage", os.path.join(HERE, "textures"), far=lod == 1)
            g.m.to_object(g.fr, lib, scene.collection(g.m.name), tex_scale=size)
            objs[lod] = g.m.objects
            budgets[g.m.name] = kit.export("parking_garages/build.py", g.m.name, g.m.objects)
        for o in objs[1]:
            o.hide_render = True
        scene.save_blend(paths.landmark("parking_garages", mod.NAME + ".blend"))
        ring = [[round(x, 2), round(z, 2)] for x, z in near.entry["footprint"][0]["outer"]]
        kit.write_json(HERE, "override.json", merged("override.json", mod.OSM, kit.override(near.base, mod.NAME, [ring])))
        kit.write_json(HERE, "structure.json", merged("structure.json", mod.OSM, near.S.d))
        kit.write_json(HERE, "stalls.json", merged("stalls.json", mod.OSM, near.stalls), indent=None)
        doors = []
        for o in near.openings:
            a, b = near.fr.grid_to_blender(*o["n"])
            x, z = near.fr.grid_to_game(o["u"], o["v"])
            doors.append({"name": o["name"], "kind": o["kind"], "x": round(x, 2), "z": round(z, 2), "y": round(o["z"] + near.base, 2),
                          "bearingDeg": round(math.degrees(math.atan2(a, b)) % 360, 1), "width": round(o["width"], 2)})
        kit.write_json(HERE, "dims.json", merged("dims.json", mod.NAME, {"budgets": budgets, "stalls": len(near.stalls), "openings": doors}))
        s = near.S.d
        print("[garage] %s: %d stalls, %d floors, %d walls, %d blocks" % (n, len(near.stalls), len(s["floors"]), len(s["walls"]), len(s["blocks"])))
        if "--no-preview" in args:
            continue
        far = "--far" in args
        for lod in (0, 1):
            for o in objs[lod]:
                o.hide_render = lod != (1 if far else 0)
        pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(mod.VIEWS)
        kit.shoot(mod.NAME, near.fr, near.base, {k: v for k, v in mod.VIEWS.items() if k in pick}, {mod.OSM}, s["terrain"], tag="_far" if far else "")


if __name__ == "__main__":
    main()
