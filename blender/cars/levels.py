"""Numbers on the exported files, no Blender needed: how far the outline of each lighter level is from the near model
(side, front, rear), and how much room the tires have, normal, lowered and tilted.

    PYTHONDONTWRITEBYTECODE=1 python blender/cars/levels.py crossover
"""
import json
import os
import struct

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(ROOT, "blender/cars/show.py"), encoding="utf-8").read()
ns = {"np": np, "json": json, "struct": struct}
exec(src[src.index("def load(path):"):src.index("MATS = {}")], ns)                      # the same reader, without bpy
import sys  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fleet  # noqa: E402

NAME = sys.argv[1] if len(sys.argv) > 1 else "coupe"
SPEC = fleet.load(NAME)
at = lambda f: os.path.join(ROOT, "public/models/cars", f + ".glb")
CAR, INFO = ns["load"](at(NAME))
CAR.update(ns["load"](at(NAME + "_far"))[0])
RIMS = {**ns["load"](at("wheels"))[0], **CAR}
RIM = getattr(SPEC, "rims", ("split",))[0]
STEP = 0.002


def tris(nodes, src_=CAR):
    return np.concatenate([(p["P"] + p["at"])[p["F"]] for n in nodes for p in src_[n]])


def shape(T, a, b, half=False):
    """Filled outline as a picture, 2 mm a pixel."""
    from PIL import Image, ImageDraw
    im = Image.new("1", (2400, 800))
    d = ImageDraw.Draw(im)
    for t in T[:, :, [a, b]] / STEP + [1200, 50]:
        d.polygon([tuple(v) for v in t], fill=1)
    return np.asarray(im)


def edge(m):
    """Top and side borders of an outline."""
    top = np.where(m.any(0), m.shape[0] - 1 - m[::-1].argmax(0), -1)
    return top


NEAR = [n for n in ("body", "door_L", "door_R", "lip_stock") if n in CAR]
for name, a, b, mirror in (("side", 2, 1, 1), ("front and rear", 0, 1, 1)):
    base = shape(tris(NEAR), a, b)
    for lv in (1, 2, 3):
        far = shape(tris(["far%d" % lv]), a, b)
        t0, t1 = edge(base), edge(far)
        ok = (t0 >= 0) & (t1 >= 0)
        if name != "side":                                   # the mirrors go away
            c = np.abs(np.arange(2400) - 1200) * STEP < 0.86
            ok &= c
        e = np.abs(t0 - t1)[ok] * STEP * 1000
        x0, x1 = np.flatnonzero(t0 >= 0), np.flatnonzero(t1 >= 0)
        print("level %d %-14s top edge: mean %.1f mm, 99%% below %.0f; length/width differs %.0f mm" % (lv, name, e.mean(), np.percentile(e, 99), 1000 * STEP * abs((x0[-1] - x0[0]) - (x1[-1] - x1[0]))))

# tires against the designed fender: every tire corner that is higher than the edge of the opening must stay inside
WALL = 0.006                              # radius of the opening, thickness of its rolled lip
tire = RIMS[RIM + "_spin_0"][0]
T = tire["P"][tire["surf"][:, 0] == 4]
print("tire: radius %.0f mm, half width %.0f" % (1000 * np.hypot(T[:, 1], T[:, 2]).max(), 1000 * T[:, 0].max()))
for what, drop, camber, inset in (("stock", 0, 0, 0), ("low 25 mm, 1.5 deg", 0.025, 1.5, 0), ("low 40 mm, 3 deg", 0.040, 3, 0.004), ("low 55 mm, 6 deg", 0.055, 6, 0.004)):
    c = np.radians(camber)
    K = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    out = []
    for (z, x, R, *_), u0 in zip(INFO["axles"], SPEC.A):
        ARCH = R + SPEC.gap
        q = T @ K.T + [x - inset, R, z]
        u, h = SPEC.L / 2 - q[:, 2], q[:, 1] + drop                # in the car's own axes the wheel moves up
        behind = (np.hypot(u - u0, h - R) > ARCH - 0.004) & (h > R)
        room = SPEC.side(u, h) - q[:, 0]
        top = h > R + 0.25
        s_ = "flush: %+.0f mm to the fender" % (1000 * (SPEC.side(np.array([u0]), np.array([R + ARCH + 0.005]))[0] - q[top][:, 0].max()))
        out.append(s_ + (", behind the lip: %.0f mm of room" % (1000 * (room[behind].min() - WALL)) if behind.any() else ", clear of the lip, gap %.0f mm" % (1000 * (ARCH - np.hypot(u - u0, h - R).max()))))
    print("%-20s front %s | rear %s" % (what, *out))
