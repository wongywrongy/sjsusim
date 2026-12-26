"""A quick picture of pieces while they are made: node tools/blender.mjs --gpu blender/people/next/look.py -- out.png view piece[,piece] [zoom]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

args = sys.argv[sys.argv.index("--") + 1:]
sc = empty()
gpu(sc, 32)
light(sc)
colors = {"hoodie": (.35, .4, .36), "jeans": (.16, .22, .33), "bag": (.1, .1, .11), "shoes": (.7, .7, .68), "hair": (.05, .035, .03), "hood": (.35, .4, .36)}
for name in args[1].split(","):
    d = load("piece_" + name) if name not in ("body",) else None
    if d is None:
        p = load("posed_student")
        o = mesh("body", p["v"], p["body_quads"])
        o.modifiers.new("s", "SUBSURF").render_levels = 2
        o.data.materials.append(clay())
        e = mesh("eyes", p["eyes_v"], p["eyes_tri"])
        e.data.materials.append(clay((.8, .8, .8), .1))
    else:
        o = mesh(name, d["v"], d["tri"])
        o.data.materials.append(clay(colors.get(name, (.5, .5, .5)), .8))
views = {"front": ((0, -4, 1.1), (0, 0, .92), 72), "three": ((2.2, -3.3, 1.3), (0, 0, .92), 72), "back": ((-1.4, 3.8, 1.3), (0, 0, .92), 72), "side": ((4, 0, 1.1), (0, 0, .92), 72),
         "top": ((.9, -1.9, 1.75), (0, 0, 1.35), 70), "topback": ((.8, 1.9, 1.8), (0, 0, 1.35), 70), "legs": ((1.1, -2.2, .7), (0, 0, .4), 70), "foot": ((.75, -.75, .38), (.11, -.05, .05), 85), "sleeve": ((1.6, -1.0, 1.2), (.25, -.03, 1.12), 85),
         "face": ((.28, -.95, 1.66), (0, -.02, 1.66), 85), "faceside": ((1, -.1, 1.66), (0, -.02, 1.66), 85), "faceback": ((.5, .95, 1.75), (0, 0, 1.66), 85), "crown": ((.1, -.7, 2.15), (0, -.02, 1.7), 85)}
for i, k in enumerate(args[2:]):
    at, to, lens = views[k]
    shoot(sc, args[0] + f"_{k}.png", at, to, lens, (700, 900) if k in ("front", "three", "back", "side") else (800, 800))
