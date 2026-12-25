"""Preview pictures on the measured ground, for comparing with the references.

    node tools/blender.mjs --open blender/landmarks/engineering/engineering.blend blender/landmarks/engineering/preview.py -- [views | all] [--samples 24] [--size 960x540] [--tag x] [--far] [--clay]

Pictures go to .tmp/engineering/. Nothing here ships.
"""
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import dims as D  # noqa: E402
from lib import footprint, lidar, mats, paths, render as R  # noqa: E402

YZERO = 26.33
# eye, target (u, v, height above baseY), lens mm, sun (compass bearing, elevation)
VIEWS = {
    "davidson": ((54.8, -78.0, 1.7), (33.0, -54.0, 9.4), 20, (235, 40)),        # like the 2023 photo of the drum and stair block
    "su": ((22.0, -104.0, 7.5), (25.5, -55.0, 11.0), 30, (215, 45)),            # like the photo from the Student Union steps
    "southwest": ((-4.0, -92.0, 1.7), (18.0, -52.0, 9.5), 26, (225, 38)),       # like the 2012 photo of wing and drum
    "arcade": ((-20.0, -71.0, 1.7), (12.0, -52.0, 7.5), 22, (215, 42)),         # like the events photo of the south wing
    "su_wide": ((34.0, -112.0, 11.0), (-8.0, -52.0, 10.0), 28, (215, 45)),      # like the 1990 overview
    "drum_eye": ((22.5, -76.0, 1.7), (26.5, -58.0, 4.6), 24, (215, 45)),
    "lobby": ((19.5, -66.5, 1.65), (27.0, -59.0, 2.1), 22, (215, 45)),
    "walkround": ((17.9, -57.6, 1.65), (27.0, -61.5, 1.9), 18, (215, 40)),
    "in_arcade": ((13.0, -52.6, 1.65), (-14.0, -52.2, 2.2), 20, (215, 40)),
    "letters": ((44.0, -66.0, 1.7), (44.0, -54.0, 4.6), 26, (235, 40)),
    "sanfernando": ((47.5, 78.0, 1.7), (24.0, 57.0, 6.6), 24, (60, 40)),        # like the photo of the brick tower and canopy
    "entrance": ((40.0, 67.5, 1.65), (32.5, 58.5, 1.9), 22, (60, 40)),
    "tower_nw": ((22.0, 70.0, 1.7), (31.0, 59.0, 3.6), 24, (330, 40)),          # like the photo from the north-west
    "north_long": ((14.0, 74.0, 1.7), (-34.0, 57.0, 6.2), 24, (20, 45)),
    "drive": ((-2.0, 71.0, 1.7), (-7.6, 50.0, 3.0), 24, (10, 45)),
    "drive_in": ((-7.3, 55.5, 1.65), (-7.4, 20.0, 2.2), 22, (200, 50)),
    "ne": ((68.0, 72.0, 1.7), (46.0, 48.0, 6.0), 26, (70, 40)),
    "yard_nw": ((-2.0, 20.0, 1.7), (-34.0, 2.0, 5.5), 22, (140, 50)),
    "yard_s": ((-14.0, 10.0, 1.7), (0.0, -30.0, 8.0), 20, (330, 55)),
    "yard_e": ((-20.0, -4.0, 1.7), (10.0, 6.0, 5.0), 20, (260, 45)),
    "west": ((-88.0, -8.0, 1.7), (-56.0, 6.0, 6.0), 26, (260, 40)),
    "southwest_end": ((-84.0, -74.0, 1.7), (-56.0, -44.0, 8.5), 26, (235, 40)),
    "pavilion": ((-4.0, -72.0, 1.7), (-24.0, -58.0, 3.6), 24, (215, 45)),
    "east": ((86.0, 6.0, 1.7), (51.0, -4.0, 6.5), 24, (110, 40)),
    "southeast": ((82.0, -74.0, 1.7), (48.0, -42.0, 9.0), 26, (130, 40)),
    "notch": ((27.5, -96.0, 24.5), (26.5, -58.0, 20.5), 70, (215, 45)),
    "air_sw": ((-90.0, -150.0, 95.0), (0.0, -8.0, 4.0), 34, (215, 48)),
    "air_ne": ((105.0, 135.0, 95.0), (0.0, 4.0, 4.0), 34, (60, 48)),
    "top": ((0.0, -2.0, 260.0), (0.0, -1.0, 0.0), 50, (215, 55)),
}
REVIEW = ["davidson", "su", "southwest", "arcade", "drum_eye", "sanfernando", "entrance", "north_long", "yard_s", "west", "east", "air_sw"]


def frame():
    return footprint.Frame(D.ANCHOR, math.radians(D.THETA))


def terrain(fr, half=110.0, step=1.0):
    _, _, G = lidar.sample_grid(fr, -half, half, -half, half, step, "ground")
    n = G.shape[0]
    U, V = np.linspace(-half, half, G.shape[1]), np.linspace(-half, half, n)
    H = np.nan_to_num(G - YZERO - D.BASE_Y, nan=0.0) - 0.02
    w = len(U)
    P = [(*fr.grid_to_blender(u, v), float(H[j, i])) for j, v in enumerate(V) for i, u in enumerate(U)]
    F = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(n - 1) for i in range(w - 1)]
    me = bpy.data.meshes.new("preview_terrain")
    me.from_pydata(P, [], F)
    me.materials.append(mats.flat("preview_paving", "#a19a8f", 0.95))
    me.materials.append(mats.flat("preview_grass", "#5f7040", 1.0))
    idx = np.zeros(len(F), dtype=np.int32)
    lawn = ((-13.9, 12.2, -63.5, -54.2), (-53, 26, 57.4, 62.5), (39, 50, 57.4, 62.5), (-70, -58.6, -52, 50))
    k = 0
    for j in range(n - 1):
        for i in range(w - 1):
            if any(a <= U[i] + 0.5 <= b and c <= V[j] + 0.5 <= d for a, b, c, d in lawn):
                idx[k] = 1
            k += 1
    me.polygons.foreach_set("material_index", idx)
    ob = bpy.data.objects.new("preview_terrain", me)
    bpy.context.scene.collection.objects.link(ob)
    R.ground(1600.0, z=-1.6)


def render(names, samples=24, size=(960, 540), tag="", far=False, clay=False):
    fr = frame()
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = ("_lod1" in o.users_collection[0].name) != far
    terrain(fr)
    if clay:
        bpy.context.view_layer.material_override = mats.flat("preview_clay", "#c9c6bf", 0.9)
    out = os.path.join(paths.REPO, ".tmp", D.NAME)
    os.makedirs(out, exist_ok=True)
    w = lambda q: (*fr.grid_to_blender(q[0], q[1]), q[2])  # noqa: E731
    for n in names:
        eye, tgt, lens, sun = VIEWS[n]
        R.sky(sun_elevation=sun[1], sun_azimuth=sun[0])
        cam = R.camera("cam_" + n, w(eye), w(tgt), lens=lens)
        R.still(os.path.join(out, "engineering_%s%s.png" % (n, tag)), cam, mode="cpu", size=size, samples=samples, exposure=-3.15, look="AgX - Medium High Contrast", threads=12)


def parse(argv):
    o = dict(names=[], samples=24, size=(960, 540), tag="", far=False, clay=False)
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--samples", "--size", "--tag"):
            i += 1
            o[a[2:]] = int(argv[i]) if a == "--samples" else tuple(int(q) for q in argv[i].split("x")) if a == "--size" else "_" + argv[i]
        elif a == "--far":
            o.update(far=True, tag=o["tag"] or "_far")
        elif a == "--clay":
            o["clay"] = True
        else:
            o["names"] += REVIEW if a == "all" else [a]
        i += 1
    return o


if __name__ == "__main__":
    render(**parse(paths.script_args()))
