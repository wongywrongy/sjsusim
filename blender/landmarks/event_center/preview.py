"""Pictures of the built model, for comparing with references. Opens the .blend the build wrote; changes nothing.

    node tools/blender.mjs --open blender/landmarks/event_center/event_center.blend blender/landmarks/event_center/preview.py -- A C D west
    ... -- all            every view
    ... --samples 32 --scale 0.6 --tag draft --far (show the far model) --mode gpu (only with `blender.mjs --gpu`)
    ... --look standard (plain sRGB, for comparing colours with photographs; default: AgX) --ev -3.6 --sun 42,215
    ... --at name:u,v,y:u,v,y:lens   a free camera: eye, target, focal length

A, C, D, F and H stand where five reference photographs were taken (solved cameras, params.CAMERAS). Pictures go to
.tmp/event_center/. Ground: the game's own terrain, flat grey, plus boxes for the neighbours' outlines.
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
from lib import footprint, mats, paths, render, scene  # noqa: E402
from terrain import Terrain  # noqa: E402

FR = footprint.Frame(P.ANCHOR, P.THETA)


def W(u, v, y):
    return Vector((*FR.grid_to_blender(u, v), y))


def D(u, v, y):
    return W(u, v, y)


# name: (eye (u, v, y), target (u, v, y), lens mm)
VIEWS = {
    "west": ((-122, 3, 3.2), (-40, 1, 7.0), 26),
    "entrance": ((-79, 3.5, 1.25), (-50, 5.5, 3.0), 24),
    "southwest": ((-112, -58, 2.0), (-40, -10, 6.5), 28),
    "south": ((10, -108, 2.0), (-2, -30, 6.5), 22),
    "southeast": ((96, -62, 2.0), (45, -10, 8.0), 28),
    "east": ((128, 2, 2.0), (55, 1, 7.5), 26),
    "northeast": ((100, 66, 2.0), (45, 8, 8.0), 28),
    "north": ((2, 118, 2.4), (-6, 30, 6.5), 22),
    "northwest": ((-118, 52, 2.0), (-45, 8, 6.0), 28),
    "aerial_w": ((-150, -30, 48), (-20, 0, 4), 32),
    "aerial_e": ((130, 60, 60), (20, 0, 4), 32),
    "aerial_s": ((-30, -150, 60), (-5, 0, 5), 32),
    "top": ((-6, 0.8, 190), (-6, 0.85, 0), 36),
    "terrace": ((-66, -30.5, 7.9), (-30, -20.5, 8.0), 24),
    "stair": ((-90, -24, 1.4), (-70, -21, 4.2), 24),
    "bays": ((-44.5, -30.0, 7.85), (-28.5, -21.0, 8.1), 28),
    "corridor": ((-39.6, -24, 7.85), (-39.6, 5, 8.0), 24),
    "exits": ((62, -38, 1.7), (50, -29.5, 1.9), 28),
    "dock": ((78, 24, 2.0), (58, 12, 2.4), 24),
    "box_office": ((-93, -42, 1.4), (-81.5, -31, 3.2), 28),
    "north_stair": ((-92, 13, 1.4), (-74, 12, 3.6), 24),
    "plaza_n": ((-78, 26, 5.8), (-46, 20, 6.8), 24),
    "drum_e": ((74, -40, 1.7), (63, -26, 4.2), 28),
    "truss": ((-60, 14, 9.8), (-23, 6, 15.0), 35),
    "wall_near": ((-70.5, -12.5, 1.6), (-66.0, -16.84, 2.3), 28),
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
        cam.shift_y = -(h / 2 - c.get("cy", h / 2)) / w           # a photo cropped from a taller one
        ob = bpy.data.objects.new("cam_" + name, cam)
        scene.collection(render.PREVIEW).objects.link(ob)
        rot = [Vector((*FR.grid_to_blender(r[0], r[1]), r[2])) for r in c["R"]]
        right, down, fwd = rot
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
    verts, faces = [], []
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x, z = round(ax) + i, round(az) + j
            verts.append((x - ax, -(z - az), t.at(x, z) - 0.01))
    w = 2 * n + 1
    for j in range(2 * n):
        for i in range(2 * n):
            a = j * w + i
            faces.append((a, a + w, a + w + 1, a + 1))
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(verts, [], faces)
    me.materials.append(mats.flat("preview_terrain", "#8f8d86", roughness=0.95))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new("preview_terrain", me)
    scene.collection(render.PREVIEW).objects.link(ob)


def main():
    a = paths.script_args()
    opt = {"--samples": 20, "--scale": 0.6, "--tag": "", "--mode": "cpu", "--sun": "42,215", "--look": "agx", "--ev": -3.5}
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
    for o in bpy.data.collections["event_center"].objects:
        o.hide_render = far
    f = bpy.data.collections.get("event_center_lod1")
    if f:
        for o in f.objects:
            o.hide_render = not far
    el, azi = (float(x) for x in opt["--sun"].split(","))
    render.sky(sun_elevation=el, sun_azimuth=azi)
    ground()
    for n in names:
        cam, (w, h) = camera(n)
        k = 1600.0 / max(w, h) * opt["--scale"]
        out = os.path.join(paths.REPO, ".tmp", "event_center", "view%s_%s.png" % (("_" + opt["--tag"]) if opt["--tag"] else "", n))
        std = opt["--look"] == "standard"
        render.still(out, cam, mode=opt["--mode"], size=(int(w * k), int(h * k)), samples=opt["--samples"], exposure=opt["--ev"],
                     view="Standard" if std else "AgX", look=None if std else "AgX - Medium High Contrast")


if __name__ == "__main__":
    main()
