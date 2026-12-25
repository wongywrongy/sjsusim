"""Preview cameras. Loaded by build.py ("-- views"), or alone on the saved .blend:

    node tools/blender.mjs blender/landmarks/king_library/preview.py -- set=first            CPU, 960x540
    node tools/blender.mjs --gpu blender/landmarks/king_library/preview.py -- set=final optix  RTX 4090

set=<name> picks a group from VIEWS, only=<name,name> single cameras. Pictures go to .tmp/king_library/views/.
The "photo_*" cameras stand where four reference photos were taken (solved from lidar corners, 3 to 13 px error), so a
render can be laid next to the photo. The game's terrain stands in for the ground."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
    sys.path.insert(0, HERE)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from lib import footprint, mats, paths, render, scene  # noqa: E402

import params as P  # noqa: E402
import terrain  # noqa: E402

# (u, v, height above the ground there), looking at (u, v, local Y), lens in mm
VIEWS = {
    "corner": ((-98.0, -14.0, 1.7), (-40.0, 1.0, 13.0), 20),            # across the 4th and San Fernando crossing
    "campus": ((104.0, 14.0, 1.7), (46.0, -2.0, 14.0), 22),             # from the plaza
    "sw_4th": ((16.0, -100.0, 1.7), (6.0, -30.0, 15.0), 20),            # from across 4th Street
    "ne_gillis": ((36.0, 92.0, 1.7), (4.0, 20.0, 15.0), 20),            # from the north-east
    "aerial": ((-120.0, -95.0, 78.0), (0.0, -2.0, 12.0), 32),
    "aerial_campus": ((120.0, 80.0, 70.0), (8.0, -2.0, 12.0), 32),
    "door_campus": ((57.5, 9.5, 1.65), (45.4, 0.2, 1.7), 24),
    "door_city": ((-63.8, 14.4, 1.65), (-47.8, 7.4, 3.0), 24),
    "door_city_4th": ((-54.2, -18.9, 1.65), (-46.2, -3.3, 2.6), 24),
    "door_side": ((52.0, 13.0, 1.65), (39.5, 19.5, 1.8), 24),
    "cafe": ((-52.0, -36.0, 1.65), (-36.3, -20.0, 3.0), 24),
    "sail_up": ((-66.0, -22.0, 1.65), (-38.0, 0.0, 26.0), 22),
    "canopy": ((78.0, 2.0, 1.65), (50.0, 4.0, 5.5), 28),
    "slab_close": ((-22.0, -47.0, 1.65), (-20.0, -26.0, 14.0), 30),
}
SETS = {
    "first": ["corner", "campus", "sw_4th", "ne_gillis", "aerial", "aerial_campus", "door_campus", "door_city", "sail_up"],
    "eye": ["door_campus", "door_city", "door_city_4th", "door_side", "cafe", "canopy"],
    "photo": ["photo_corner", "photo_campus", "photo_4th", "photo_lawn", "photo_plaza"],
    "final": ["corner", "campus", "sw_4th", "ne_gillis", "aerial", "aerial_campus", "door_campus", "door_city", "door_city_4th", "door_side", "cafe", "sail_up"],
}
# solved photo cameras: (u, v, local Y), yaw and pitch and roll in degrees, focal length / image width, image size
PHOTOS = {
    "photo_corner": ((-121.27, -27.87, -1.68), 18.85, 14.63, 1.59, 1.257, (1920, 1377)),
    "photo_campus": ((88.86, 14.35, 1.47), -168.17, 21.65, 0.0, 0.757, (1280, 960)),
    "photo_4th": ((65.67, -92.08, 9.61), 119.16, 8.75, -1.75, 0.926, (1280, 960)),
    "photo_lawn": ((102.7, 72.46, 1.24), -136.45, 10.93, 1.38, 1.080, (1920, 1440)),
    "photo_plaza": ((77.17, 20.85, 1.24), -153.19, 18.27, -0.59, 0.725, (1280, 851)),
}


def photo_camera(name, frame, base, ter):
    (u, v, y), yaw, pitch, roll, f, size = PHOTOS[name]
    y = max(y, ter.uv(u, v) + 0.4)                          # the game's ground is higher than the street in places
    X, Y = frame.grid_to_blender(u, v)
    a, p, r = math.radians(yaw) + frame.theta, math.radians(pitch), math.radians(roll)
    fwd = Vector((math.cos(a) * math.cos(p), math.sin(a) * math.cos(p), math.sin(p)))
    right = Vector((math.sin(a), -math.cos(a), 0.0))
    up = right.cross(fwd)
    c, s = math.cos(r), math.sin(r)
    right, up = right * c + up * s, up * c - right * s
    cam = render.camera(name, (X, Y, y - base), (X + fwd.x, Y + fwd.y, y - base + fwd.z), lens=36.0 * f)
    m = Matrix((right, up, -fwd)).transposed().to_4x4()
    m.translation = Vector((X, Y, y - base))
    cam.matrix_world = m
    return cam, size


def game_ground(frame, base, ter, R=150.0, step=1.0):
    """The game's terrain around the library as a plain mesh (streets and lawns are other tracks' work)."""
    n = int(2 * R / step) + 1
    verts, faces = [], []
    for j in range(n):
        for i in range(n):
            X, Y = -R + i * step, -R + j * step
            x, z = frame.blender_to_game(X, Y)
            verts.append((X, Y, ter.at(x, z) - base - 0.005))
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + 1, a + n + 1, a + n))
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(verts, [], faces)
    me.materials.append(mats.flat("preview_paving", "#8f8b84", roughness=0.95))
    o = bpy.data.objects.new("preview_terrain", me)
    scene.collection(render.PREVIEW).objects.link(o)


def run(args, frame, base, ter):
    opt = dict(a.split("=", 1) for a in args if "=" in a)
    names = opt["only"].split(",") if "only" in opt else SETS[opt.get("set", "first")]
    mode = "gpu" if "optix" in args else "cpu"
    out = paths.scratch("king_library", "views", "x")[:-1]
    c = bpy.data.collections.get("model_lod1")
    show_far = "far" in args
    if c:
        c.hide_render = not show_far
        bpy.data.collections["model"].hide_render = show_far
    # the sky here is about 8 times brighter than the game's light units; lamps glow at 1.0 in the GLB
    for n in bpy.data.materials["paint"].node_tree.nodes:
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            n.inputs["Emission Strength"].default_value = 8.0
    render.sky(sun_elevation=float(opt.get("elev", 42)), sun_azimuth=float(opt.get("sun", 225)))
    render.ground(3000.0, "#7f7c76", -1.4)
    game_ground(frame, base, ter)
    files = []
    k = float(opt.get("scale", 1.0))
    for n in names:
        if n.startswith("photo_"):
            cam, size = photo_camera(n, frame, base, ter)
            w = 960 if mode == "cpu" else size[0]
            size = (int(w * k), int(w * k * size[1] / size[0]))
        else:
            eye, at, lens = VIEWS[n]
            X, Y = frame.grid_to_blender(*eye[:2])
            A, B = frame.grid_to_blender(*at[:2])
            z = ter.uv(*eye[:2]) + eye[2] - base
            cam, size = render.camera(n, (X, Y, z), (A, B, at[2] - base), lens=lens), None
            if k != 1.0:
                size = (int(960 * k), int(540 * k))
        files.append(render.still(os.path.join(out, "king_%s%s.png" % (n, "_far" if show_far else "")), cam, mode=mode, size=size,
                                  samples=int(opt["samples"]) if "samples" in opt else None, exposure=float(opt.get("exposure", -3.0))))
    if len(files) > 1:
        render.sheet(files, os.path.join(out, "king_sheet_%s.jpg" % opt.get("name", opt.get("set", "views"))), labels=names, cols=int(opt.get("cols", 3)))


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=paths.landmark("king_library", "king_library.blend"))
    b = footprint.building(P.OSM_ID)
    fr = footprint.Frame(b["anchor"], P.THETA)
    run(paths.script_args(), fr, P.base_y(b["manifest"]), terrain.Terrain(fr))
