"""Pictures of the built model, for comparing with references. Opens the .blend the build wrote; changes nothing.

    node tools/blender.mjs --open blender/landmarks/rec_center/rec_center.blend blender/landmarks/rec_center/preview.py -- 08 19 west
    ... -- all            every view
    ... --samples 32 --scale 0.6 --tag draft --far (show the far model) --look standard --ev -3.6 --sun 42,215
    ... --at name:u,v,y:u,v,y:lens   a free camera: eye, target (world heights), focal length

08, 17, 19, 03 and M15 stand where five reference photographs were taken (solved cameras, params.CAMERAS). Pictures go to
.tmp/rec_center/. Ground: the game's own terrain, flat grey, 0.1 m lower in the pools.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.abspath(os.path.join(HERE, "..", ".."))):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import params as P  # noqa: E402
from kit import in_poly  # noqa: E402
from lib import footprint, mats, paths, render, scene  # noqa: E402
from site_ import area  # noqa: E402
from terrain import Terrain  # noqa: E402

FR = footprint.Frame(P.ANCHOR, P.THETA)


def W(u, v, y):
    return Vector((*FR.grid_to_blender(u, v), y - P.BASE))


# name: (eye (u, v, y), target (u, v, y), lens mm)
VIEWS = {
    "entrance": ((-49.5, 35.0, 1.8), (-34, 27.5, 3.4), 22),
    "doors": ((-39.5, 32.5, 1.75), (-32.3, 27.6, 1.6), 24),
    "north": ((8, 88, 1.8), (4, 34, 6.0), 20),
    "north_e": ((78, 62, 1.8), (30, 34, 6.0), 24),
    "north_wall": ((-14, 41.5, 1.75), (-24, 33.8, 3.2), 22),
    "west": ((-92, -8, 1.8), (-50, -14, 6.0), 20),
    "west_near": ((-60.5, 14, 1.75), (-50.5, 6, 4.5), 20),
    "southwest": ((-73, -72, 1.8), (-45, -46, 6.0), 26),
    "south": ((-32, -84, 1.8), (-30, -50, 6.0), 24),
    "pool_w": ((34, -46.0, 1.8), (-6, -26, 6.0), 20),
    "pool_e": ((-9, -44.5, 1.8), (36, -20, 6.0), 20),
    "terrace": ((-15.9, -45.5, 7.35), (-8, -22, 7.0), 20),
    "east": ((94, -24, 1.8), (60, 2, 6.0), 20),
    "lap_s": ((80, 17.5, 1.8), (78, -40, 3.0), 24),
    "aerial_nw": ((-110, 95, 70), (0, -5, 3), 30),
    "aerial_se": ((130, -110, 75), (10, -8, 3), 30),
    "aerial_s": ((20, -120, 60), (15, -20, 3), 28),
    "top": ((20, -8, 190), (20, -7.99, 0), 40),
}


def camera(name):
    if name in P.CAMERAS:
        c = P.CAMERAS[name]
        cam = bpy.data.cameras.new(name)
        w, h = c["size"]
        cam.sensor_fit = "HORIZONTAL"
        cam.sensor_width = 36.0
        cam.lens = c["f"] * 36.0 / w
        cam.clip_start, cam.clip_end = 0.1, 4000.0
        cam.shift_x = (w / 2 - c["c"][0]) / w
        cam.shift_y = -(h / 2 - c["c"][1]) / w
        ob = bpy.data.objects.new("cam_" + name, cam)
        scene.collection(render.PREVIEW).objects.link(ob)
        right, down, fwd = [Vector((*FR.grid_to_blender(r[0], r[1]), r[2])) for r in c["R"]]
        m = Matrix((right, -down, -fwd)).transposed().to_4x4()
        m.translation = W(*c["C"])
        ob.matrix_world = m
        return ob, (w, h)
    eye, target, lens = VIEWS[name]
    return render.camera("cam_" + name, W(*eye), W(*target), lens=lens), (1600, 900)


def ground():
    t = Terrain()
    ax, az = P.ANCHOR
    n = 150
    pools = [area(P.POOL_REC), area(P.POOL_LAP)]
    verts, faces = [], []
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x, z = round(ax) + i, round(az) + j
            sink = 0.1 if any(in_poly(*FR.game_to_grid(x, z), r) for r in pools) else 0.0      # as the ground of the game does
            verts.append((x - ax, -(z - az), t.at(x, z) - sink - P.BASE))
    w = 2 * n + 1
    for j in range(2 * n):
        for i in range(2 * n):
            a = j * w + i
            faces.append((a, a + w, a + w + 1, a + 1))
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(verts, [], faces)
    me.materials.append(mats.flat("preview_terrain", "#a09d95", roughness=0.95))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new("preview_terrain", me)
    scene.collection(render.PREVIEW).objects.link(ob)


def main():
    a = paths.script_args()
    opt = {"--samples": 20, "--scale": 0.6, "--tag": "", "--mode": "cpu", "--sun": "48,215", "--look": "agx", "--ev": -3.8}
    names, i, far = [], 0, False
    while i < len(a):
        if a[i] == "--far":
            far = True
        elif a[i] == "--at":
            n, eye, target, lens = a[i + 1].split(":")
            VIEWS[n] = (tuple(map(float, eye.split(","))), tuple(map(float, target.split(","))), float(lens))
            names.append(n)
            i += 1
        elif a[i] in opt:
            opt[a[i]] = type(opt[a[i]])(a[i + 1])
            i += 1
        else:
            names.append(a[i])
        i += 1
    if names == ["all"]:
        names = list(P.CAMERAS) + list(VIEWS)
    for o in bpy.data.collections["rec_center"].objects:
        o.hide_render = far
    f = bpy.data.collections.get("rec_center_lod1")
    if f:
        for o in f.objects:
            o.hide_render = not far
    el, azi = (float(x) for x in opt["--sun"].split(","))
    render.sky(sun_elevation=el, sun_azimuth=azi)
    ground()
    for n in names:
        cam, (w, h) = camera(n)
        k = 1600.0 / max(w, h) * opt["--scale"]
        out = os.path.join(paths.REPO, ".tmp", "rec_center", "view%s_%s.png" % (("_" + opt["--tag"]) if opt["--tag"] else "", n))
        std = opt["--look"] == "standard"
        render.still(out, cam, mode=opt["--mode"], size=(int(w * k), int(h * k)), samples=opt["--samples"], exposure=opt["--ev"],
                     view="Standard" if std else "AgX", look=None if std else "AgX - Medium High Contrast")


if __name__ == "__main__":
    main()
