"""Pictures of the built models on the game's own terrain, for comparing with photographs. Opens the .blend and changes nothing.

    node tools/blender.mjs --open blender/landmarks/business_tower/business_tower.blend blender/landmarks/business_tower/preview.py -- court stair
    ... -- all | --far | --samples 32 | --scale 0.6 | --sun elevation,azimuth | --at name:u,v,y:u,v,y:lens

u, v = grid frame of the first building, heights = world. Joe West uses this file too (its preview.py passes its own views).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import footprint, mats, paths, render, scene  # noqa: E402
from terrain import Terrain  # noqa: E402

VIEWS = {   # name: (eye (u, v, y), target (u, v, y), lens mm)
    "west": ((-62, 6, 1.9), (-8, 0, 17), 20),
    "southwest": ((-46, -34, -0.1), (-6, 0, 20), 18),
    "north": ((-30, 46, 1.8), (2, 6, 17), 20),
    "east": ((52, 26, 1.8), (6, 0, 17), 22),
    "up": ((-25, -22, -0.1), (-6, 0, 26), 24),
    "stair": ((-31, 3, 1.8), (-13, 0.6, 4.6), 22),
    "ramp": ((-14, 27, 1.8), (-2, 13, 3.2), 22),
    "deck": ((-15.4, 11.4, 4.1), (0, 9.0, 4.6), 20),
    "bridge": ((-9, -15.5, -0.1), (8, -14, 2.6), 20),
    "court": ((-52, -20, 0.6), (-14, -42, 5), 22),
    "court_in": ((-24, -24, -0.1), (-8, -44, 4.0), 20),
    "bbc_west": ((-80, -36, 1.9), (-42, -55, 7), 26),
    "bbc_stair": ((-61, -50, 1.8), (-44, -54.6, 4), 24),
    "bbc_wall": ((-20, -36, -0.1), (-20, -43.7, 2.0), 22),
    "tenth": ((40, -76, 2.2), (14, -40, 7), 24),
    "tenth_n": ((36, -14, 2.0), (14, -34, 7), 24),
    "bbc_south": ((-6, -90, 2.5), (2, -67, 7), 20),
    "aerial": ((-75, -95, 70), (-4, -25, 6), 30),
    "aerial_ne": ((70, 60, 60), (0, -16, 8), 30),
}


def ground(sites, anchor, base, n=130):
    t = Terrain()
    for s in sites:
        t.patch(s["terrain"])
    ax, az = anchor
    verts, faces, w = [], [], 2 * n + 1
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x, z = round(ax) + i, round(az) + j
            verts.append((x - ax, -(z - az), t.at(x, z) - base))
    for j in range(2 * n):
        for i in range(2 * n):
            a = j * w + i
            faces.append((a, a + w, a + w + 1, a + 1))
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(verts, [], faces)
    me.materials.append(mats.flat("preview_terrain", "#8f9280", roughness=0.95))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    scene.collection(render.PREVIEW).objects.link(bpy.data.objects.new("preview_terrain", me))


def run(folder, wid, base, views, out, aerial_floor=None):
    a = paths.script_args()
    opt = {"--samples": 16, "--scale": 0.6, "--tag": "", "--mode": "cpu", "--sun": "46,235", "--ev": -3.8}
    names, i, far = [], 0, False
    while i < len(a):
        if a[i] == "--far":
            far = True
        elif a[i] == "--at":
            n, eye, target, lens = a[i + 1].split(":")
            views[n] = (tuple(map(float, eye.split(","))), tuple(map(float, target.split(","))), float(lens))
            names.append(n)
            i += 1
        elif a[i] in opt:
            opt[a[i]] = type(opt[a[i]])(a[i + 1])
            i += 1
        else:
            names.append(a[i])
        i += 1
    names = list(views) if names == ["all"] else names
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o.name.endswith("_lod1") != far
    b = footprint.building(wid)
    fr = b["frame"]
    W = lambda p: Vector((*fr.grid_to_blender(p[0], p[1]), p[2] - base))
    with open(os.path.join(folder, "structure.json"), encoding="utf-8") as f:
        d = json.load(f)
    ground(d["structures"] if "structures" in d else [d], b["anchor"], base)
    el, az = (float(x) for x in opt["--sun"].split(","))
    render.sky(sun_elevation=el, sun_azimuth=az)
    for n in names:
        eye, target, lens = views[n]
        cam = render.camera("cam_" + n, W(eye), W(target), lens=lens)
        k = opt["--scale"]
        render.still(os.path.join(paths.REPO, ".tmp", "tower_joewest", "%s%s_%s%s.png" % (out, "_far" if far else "", n, "_" + opt["--tag"] if opt["--tag"] else "")), cam, mode=opt["--mode"],
                     size=(int(1600 * k), int(900 * k)), samples=opt["--samples"], exposure=opt["--ev"], view="AgX", look="AgX - Medium High Contrast")


if __name__ == "__main__":
    run(HERE, 25774833, -1.81, VIEWS, "bt")
