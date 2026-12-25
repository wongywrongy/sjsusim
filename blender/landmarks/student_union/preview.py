"""Preview stills of the exported GLB on the game's own terrain (CPU Cycles, few samples, denoised).

    node tools/blender.mjs blender/landmarks/student_union/preview.py -- --views south,west,court [--lod1] [--size 960x540]
         [--samples 16] [--tag v3] [--patched] [--at name:u,v,z,yaw,pitch,fov,sunaz,sunalt]

The GLB is read back from public/, so the export is tested on the way. Views marked "photo" copy the camera of a reference
photo (solved from lidar points), so a render can be laid beside it. Pictures go to .tmp/student_union/.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
sys.path.insert(0, HERE)
from lib import footprint, paths, scene  # noqa: E402
import params as P  # noqa: E402

OUT = os.path.join(paths.REPO, ".tmp", "student_union")
SW, SE, NEA = (222, 46), (150, 48), (95, 38)      # sun azimuth from true north, altitude

# grid position u, v, z; yaw in degrees clockwise from grid north; pitch; horizontal field of view; sun
VIEWS = {
    "curve":        dict(at=(-109.0, -26.5, 0.75), yaw=52, pitch=9, fov=76, sun=SW),
    "west_far":     dict(at=(-150.0, -22.0, 0.75), yaw=78, pitch=4, fov=52, sun=SW),
    "westdoor":     dict(at=(-111.0, -7.0, 0.75), yaw=86, pitch=5, fov=70, sun=SW),
    "walkway":      dict(at=(-80.0, -9.2, 1.0), yaw=95, pitch=8, fov=70, sun=SW),
    "terrace":      dict(at=(-60.0, -30.0, 1.2), yaw=18, pitch=6, fov=72, sun=SW),
    "junction":     dict(at=(-2.5, -47.0, 1.2), yaw=-3, pitch=6, fov=72, sun=SW),
    "tower_w":      dict(at=(-37.0, -39.5, 1.2), yaw=73, pitch=14, fov=52, sun=SW),
    "south":        dict(at=(36.0, -84.0, 1.3), yaw=-2, pitch=5, fov=76, sun=SW),
    "southeast":    dict(at=(112.0, -62.0, 1.3), yaw=-52, pitch=6, fov=60, sun=SE),
    "east":         dict(at=(122.5, -26.5, 1.25), yaw=-88, pitch=6, fov=62, sun=NEA),
    "eastdoor":     dict(at=(111.0, -16.5, 1.3), yaw=-93, pitch=8, fov=70, sun=NEA),
    "northeast":    dict(at=(104.0, 52.0, 1.3), yaw=218, pitch=5, fov=78, sun=NEA),
    "court":        dict(at=(82.0, 12.0, -0.3), yaw=183, pitch=2, fov=80, sun=NEA),
    "theater":      dict(at=(83.0, 3.0, -2.5), yaw=185, pitch=8, fov=74, sun=NEA),
    "north":        dict(at=(34.0, 62.0, 1.0), yaw=182, pitch=7, fov=80, sun=NEA),
    "northwest":    dict(at=(-124.0, 60.0, 1.0), yaw=140, pitch=6, fov=62, sun=NEA),
    "northdoor":    dict(at=(-5.0, 44.0, 1.4), yaw=184, pitch=6, fov=70, sun=NEA),
    "northwing":    dict(at=(-50.0, 48.0, 1.0), yaw=205, pitch=7, fov=80, sun=NEA),
    "air_sw":       dict(at=(-150.0, -115.0, 70.0), yaw=50, pitch=-24, fov=58, sun=SW),
    "air_nw":       dict(at=(-150.0, 88.0, 38.0), yaw=128, pitch=-16, fov=56, sun=NEA),
    "air_ne":       dict(at=(150.0, 105.0, 62.0), yaw=223, pitch=-22, fov=54, sun=NEA),
    "air_top":      dict(at=(0.0, -0.5, 235.0), yaw=0, pitch=-89.9, fov=52, sun=SW),
    "air_center":   dict(at=(36.0, -75.0, 52.0), yaw=0, pitch=-34, fov=62, sun=SW),
    "eastroof":     dict(at=(118.0, 6.0, 13.0), yaw=236, pitch=-14, fov=66, sun=NEA),
    "outstair":     dict(at=(84.0, 17.5, 1.3), yaw=222, pitch=4, fov=74, sun=NEA),
    "neclose":      dict(at=(84.0, 37.0, 1.3), yaw=236, pitch=12, fov=62, sun=NEA),
    "photo_south":  dict(p=(-0.3832, -51.7263, 2.5311, -0.02386, 0.0, -0.00724, 1126.6, 190.6, 351.1), wh=(2265, 1200), sun=SW),
    "photo_court":  dict(p=(94.7434, 21.1239, 3.5594, 3.16942, -0.03443, 0.00087, 1374.7, -438.7, -61.8), wh=(1600, 958), sun=(75, 55)),
    "photo_west":   dict(p=(-125.857, -10.4507, 1.6661, 1.04198, 0.0, -0.00099, 1249.6, -266.4, 292.7), wh=(1920, 1278), sun=(240, 50)),
    "photo_ne":     dict(p=(109.97142, 30.21558, 1.4398, 3.89028, 0.11709, -0.0175, 688.7073, -144.20852, 51.88105), wh=(1410, 921), sun=(128, 42)),
}


def arg(args, name, default=None):
    for i, a in enumerate(args):
        if a == name:
            return args[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def frame():
    b = footprint.building(P.OSM_WAY)
    return footprint.Frame(b["anchor"], math.radians(P.THETA_DEG))


def terrain(fr, r=175.0, patched=False):
    with open(os.path.join(paths.PUBLIC, "data", "terrain.json"), encoding="utf-8") as f:
        t = json.load(f)
    h = np.fromfile(os.path.join(paths.PUBLIC, "data", "terrain.bin"), dtype="<f4").reshape(t["depth"], t["width"])
    ix0, ix1 = int(fr.ax - r - t["minX"]), int(fr.ax + r - t["minX"])
    iz0, iz1 = int(fr.az - r - t["minZ"]), int(fr.az + r - t["minZ"])
    sub = h[iz0:iz1 + 1, ix0:ix1 + 1]
    nz, nx = sub.shape
    xs = t["minX"] + np.arange(ix0, ix1 + 1) * t["cell"] - fr.ax
    ys = -(t["minZ"] + np.arange(iz0, iz1 + 1) * t["cell"] - fr.az)
    X, Y = np.meshgrid(xs, ys)
    if patched:                                       # the terrain corrections proposed in dims.json
        import outline
        sub = sub.copy()
        for p in outline.terrain_patches():
            c, s = math.cos(fr.theta), math.sin(fr.theta)
            U, V = X * c + Y * s, -X * s + Y * c
            for j, i in np.argwhere((U > -15) & (U < 105) & (abs(V) < 40)):
                if outline.inside((U[j, i], V[j, i]), p["ring"]):
                    sub[j, i] = outline.patch_y(p, U[j, i], V[j, i])
    co = np.stack([X, Y, sub], -1).reshape(-1, 3)
    i = np.arange((nz - 1) * nx).reshape(nz - 1, nx)[:, :-1].ravel()
    f = np.stack([i + nx, i + nx + 1, i + 1, i], 1)
    me = bpy.data.meshes.new("terrain")
    me.from_pydata(co.tolist(), [], f.tolist())
    ob = bpy.data.objects.new("terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    mt = bpy.data.materials.new("ground")
    bs = mt.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.30, 0.285, 0.26, 1)
    bs.inputs["Roughness"].default_value = 0.9
    me.materials.append(mt)
    return ob


def world(sc):
    w = bpy.data.worlds.new("sky")
    sc.world = w
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    bg, out = N("ShaderNodeBackground"), N("ShaderNodeOutputWorld")
    tc, sp, ramp = N("ShaderNodeTexCoord"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeValToRGB")
    L(tc.outputs["Generated"], sp.inputs[0])
    L(sp.outputs["Z"], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.30, 0.29, 0.27, 1)
    e[1].position, e[1].color = 0.75, (0.10, 0.24, 0.58, 1)
    m = ramp.color_ramp.elements.new(0.02)
    m.color = (0.62, 0.74, 0.90, 1)
    L(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.0
    L(bg.outputs[0], out.inputs[0])


def main():
    a = paths.script_args()
    names = arg(a, "--views", "curve,junction,northeast,air_sw").split(",")
    free = False
    for i, x in enumerate(a):                          # free cameras: --at name:u,v,z,yaw,pitch,fov[,sunaz,sunalt]
        if x == "--at":
            n, q = a[i + 1].split(":")
            q = [float(t) for t in q.split(",")]
            VIEWS[n] = dict(at=q[:3], yaw=q[3], pitch=q[4], fov=q[5], sun=tuple(q[6:8]) if len(q) > 7 else NEA)
            names = (names if free or "--views" in a else []) + [n]
            free = True
    if names == ["all"]:
        names = list(VIEWS)
    w, h = [int(x) for x in arg(a, "--size", "960x540").split("x")]
    tag = arg(a, "--tag", "")
    sc = scene.reset()
    fr = frame()
    glb = os.path.join(paths.MODELS_LANDMARKS, "student_union%s.glb" % ("_lod1" if "--lod1" in a else ""))
    bpy.ops.import_scene.gltf(filepath=glb)
    if "--hide-shell" in a:
        for o in bpy.data.objects:
            if o.name.startswith(("SU_InteriorShell",)):
                o.hide_render = True
    if "--no-ground" not in a:
        terrain(fr, patched="--patched" in a)
    world(sc)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 4.2, 0.009
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_fit, cam.data.sensor_width = "HORIZONTAL", 36.0
    cam.data.clip_start, cam.data.clip_end = 0.1, 2000.0
    if "--gpu" in a:
        from lib import gpu
        gpu.enable_optix(sc)
    else:
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
    sc.cycles.samples = int(arg(a, "--samples", "16"))
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.transparent_max_bounces = 12
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = 0.35
    sc.render.image_settings.file_format = "PNG"
    from mathutils import Matrix, Vector
    for n in names:
        v = VIEWS[n]
        if "p" in v:
            u0, v0, z0, yaw, pitch, roll, f, sx, sy = v["p"]
            W, H = v["wh"]
            rw, rh = w, int(round(w * H / W))
            cam.data.lens, cam.data.shift_x, cam.data.shift_y = f / W * 36.0, -sx / W, sy / W
        else:
            u0, v0, z0 = v["at"]
            yaw, pitch, roll = math.radians(v["yaw"]), math.radians(v["pitch"]), 0.0
            rw, rh = w, h
            cam.data.lens, cam.data.shift_x, cam.data.shift_y = 18.0 / math.tan(math.radians(v["fov"]) / 2), 0.0, 0.0
        cy, sy_, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
        fw = Vector((sy_ * cp, cy * cp, sp))
        r = Vector((cy, -sy_, 0.0))
        up = r.cross(fw)
        r2 = r * math.cos(roll) + up * math.sin(roll)
        u2 = -r * math.sin(roll) + up * math.cos(roll)
        g = Matrix.Rotation(fr.theta, 3, "Z")
        rot = Matrix((g @ r2, g @ u2, g @ -fw)).transposed()
        cam.matrix_world = Matrix.Translation((*fr.grid_to_blender(u0, v0), z0)) @ rot.to_4x4()
        az, alt = [math.radians(x) for x in v["sun"]]
        d = Vector((math.sin(az) * math.cos(alt), math.cos(az) * math.cos(alt), math.sin(alt)))
        sun.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = rw, rh, 100
        sc.render.filepath = os.path.join(OUT, "su_%s%s.png" % (n, "_" + tag if tag else ""))
        bpy.ops.render.render(write_still=True)
        print("[preview]", sc.render.filepath)


if __name__ == "__main__":
    main()
