"""Furniture of the market in the Student Union: wall coolers, chest freezers, snack racks, tills, the pastry case. Seen in a 2024 tour
video, sizes estimated. No brands: bottles and bags are plain colours, the names on the freezers and signs are our own.
Same rules as the shared kit (kit/furniture.py): fronts look along +x."""
import math

import numpy as np

from ..kit.furniture import BLACK, CHROME
from ..kit.mesh import Mesh, rect
from .letters import word

NIGHT = ("satin", "#17181a")
RIM = ("satin", "#8b8f8e")
BAGS = ["#c3202b", "#c3202b", "#d8862a", "#2a58a8", "#d6b02e", "#a11c3e", "#3f7d3a", "#5a2f7a"]


def bag(m, x, y, z, w, h, c, lean=0.05):
    """A bag of chips standing on a shelf, face towards +x: two bent sheets and a pale label."""
    s = ("satin", c)
    a, b, q = w * 0.42, w * 0.5, h * 0.5
    m.face([(x, y - a, z), (x, y + a, z), (x + 0.03 - lean * 0.5, y + b, z + q), (x + 0.03 - lean * 0.5, y - b, z + q)], s)
    m.face([(x + 0.03 - lean * 0.5, y - b, z + q), (x + 0.03 - lean * 0.5, y + b, z + q), (x - lean, y + a, z + h), (x - lean, y - a, z + h)], s)
    m.face([(x + 0.022, y - a * 0.6, z + h * 0.36), (x + 0.022, y + a * 0.6, z + h * 0.36), (x + 0.036 - lean * 0.5, y + a * 0.6, z + h * 0.52), (x + 0.036 - lean * 0.5, y - a * 0.6, z + h * 0.52)], ("satin", "#f1e6cc"))


def bottle(m, x, y, z, h, c, lid, far=False, r=0.034):
    if far:
        m.upright((x + r, y - r), (x + r, y + r), z, z + h * 0.72, ("backglass", c))
        m.upright((x + r, y - r * 0.45), (x + r, y + r * 0.45), z + h * 0.72, z + h, ("satin", lid))
        return
    m.lathe((x, y, z), [(r * 0.95, 0), (r, h * 0.05), (r, h * 0.62), (r * 0.42, h * 0.84)], ("backglass", c), 8)
    m.lathe((x, y, z + h * 0.84), [(r * 0.46, 0), (r * 0.46, h * 0.16), (0.0005, h * 0.16)], ("satin", lid), 7)
    m.upright((x + r + 0.001, y - r * 0.6), (x + r + 0.001, y + r * 0.6), z + h * 0.20, z + h * 0.48, ("satin", "#f0ece0"))


def _cooler(rows, title=None):
    """Open wall cooler, 1.40 m wide and 2.05 m high, black, a line of light under every shelf. The wall is at x = 0.
    rows: from the bottom, (kind, [colours])."""
    def make():
        m, f = Mesh(), Mesh()
        W, D = 0.70, 0.80
        for mm in (m, f):
            mm.box(0, -W, 0, D, W, 0.36, NIGHT, skip="BW")
            mm.box(0, -W, 1.74, D - 0.02, W, 2.05, NIGHT, skip="W")
            for s in (-1, 1):
                a, b = sorted((s * W, s * (W - 0.035)))
                mm.box(0, a, 0.36, D - 0.04, b, 1.74, NIGHT, skip="BTW")
            mm.upright((0.10, -W), (0.10, W), 0.36, 1.74, ("satin", "#2b2d2f"))
            mm.box(D - 0.05, -W + 0.04, 1.715, D - 0.02, W - 0.04, 1.735, "lamp_soft", skip="TW")
        m.box(D, -W + 0.02, 0.06, D + 0.012, W - 0.02, 0.30, ("satin", "#232527"), skip="W")
        zs = [0.40 + 0.268 * i for i in range(5)]
        for k, (z, (kind, cs)) in enumerate(zip(zs, rows)):
            d = 0.72 - 0.035 * k
            for mm in (m, f):
                mm.box(0.10, -W + 0.035, z - 0.022, d, W - 0.035, z - 0.004, ("satin", "#1f2123"), skip="WSN")
                mm.upright((d + 0.002, -W + 0.04), (d + 0.002, W - 0.04), z - 0.026, z + 0.010, ("satin", "#c9ccca"))
                if k:
                    mm.box(d - 0.05, -W + 0.05, z - 0.034, d - 0.02, W - 0.05, z - 0.023, "lamp_soft", skip="TW")
            if kind == "bottle":
                n = 15
                for i in range(n):
                    y = -W + 0.09 + (2 * W - 0.18) * i / (n - 1)
                    c = cs[(i * len(cs)) // n]
                    lid = ("#e8e6de", "#2a2c2e", "#d5762a")[(i * len(cs) // n + k) % 3]
                    bottle(m, d - 0.055, y, z, 0.20, c, lid)
                    bottle(f, d - 0.055, y, z, 0.20, c, lid, True)
                for mm in (m, f):                            # the rows behind the first one
                    for j, c in enumerate(cs):
                        y0, y1 = -W + 0.06 + (2 * W - 0.12) * j / len(cs), -W + 0.06 + (2 * W - 0.12) * (j + 1) / len(cs)
                        mm.box(0.14, y0, z, d - 0.10, y1, z + 0.14, ("backglass", c), skip="BWSN")
            elif kind == "bowl":
                for i in range(8):
                    y = -W + 0.12 + 0.166 * i
                    c = cs[i % len(cs)]
                    m.lathe((d - 0.10, y, z), [(0.048, 0), (0.066, 0.065), (0.068, 0.072), (0.0005, 0.076)], ("satin", c), 10)
                    m.lathe((d - 0.10, y, z + 0.074), [(0.066, 0), (0.05, 0.012), (0.0005, 0.013)], ("satin", "#ece8dc"), 10)
                    f.box(d - 0.16, y - 0.06, z, d - 0.04, y + 0.06, z + 0.08, ("satin", c), skip="BW")
            else:                                            # sandwiches in wedges
                for i in range(9):
                    y = -W + 0.11 + 0.148 * i
                    c = cs[i % len(cs)]
                    for mm in (m, f):
                        mm.face([(d - 0.03, y - 0.062, z), (d - 0.03, y + 0.062, z), (d - 0.10, y + 0.062, z + 0.12), (d - 0.10, y - 0.062, z + 0.12)], ("satin", c))
                    m.face([(d - 0.045, y - 0.04, z + 0.03), (d - 0.045, y + 0.04, z + 0.03), (d - 0.075, y + 0.04, z + 0.075), (d - 0.075, y - 0.04, z + 0.075)], ("satin", "#f4f1e6"))
        if title:
            for mm in (m, f):
                word(mm, (D - 0.018, -W), (D - 0.018, W), 1.86, 0.085, title, ("satin", "#f1efe8"), "sans", gap=0.012, off=0.0)
        return dict(mesh={"": m, "_lod1": f}, size=[0.80, 1.40, 2.05], solid=[[0, -0.70, 0.80, 0.70, 0, 2.05]], lod=7,
                    lights=[dict(kind="strip", p=[0.92, -0.55, 1.50], q=[0.92, 0.55, 1.50], lm=900, k=4600)], spots=[dict(kind="stand", p=[1.35, 0], yawDeg=180)])
    return make


cooler_soda = _cooler([("bottle", ["#e0a22a", "#d8641f", "#c8b13a", "#b9382a"]), ("bottle", ["#a81d24", "#c9302c", "#7c1a2a"]), ("bottle", ["#7ac62f", "#9ad23a", "#58a83a"]),
                       ("bottle", ["#c9c4b2", "#8a3b6a", "#d8d2c0", "#3f6fb0"]), ("bottle", ["#e2dccb", "#bcd3de", "#d9b65a"])])
cooler_mixed = _cooler([("wedge", ["#d8b27a", "#c98f4a", "#a9c06a"]), ("wedge", ["#c65a3a", "#d9c79a", "#8aa85a"]), ("bowl", ["#d9c89a", "#b0583a", "#7f9a4a"]),
                        ("bottle", ["#e08a1f", "#d9a72a", "#e2701f", "#c8401f"]), ("bottle", ["#e39a2a", "#d8571f", "#e6b63a", "#b8302a"])], "MARKET")
cooler_juice = _cooler([("bottle", ["#b9382a", "#7c3a8a", "#d8641f"]), ("bottle", ["#e6d9a8", "#c9a24a", "#e9e3d2"]), ("bowl", ["#e9e4d6", "#d9a0a8", "#c9d7e2"]),
                        ("bottle", ["#e9e4d6", "#d8c9a0", "#b98a5a"]), ("bottle", ["#c8401f", "#e08a1f", "#e6d9a8"])])


def _freezer(half, body, panel, lines, drawing=False, hot="#ffffff"):
    """Chest freezer with two curved glass lids, 0.92 m high, on castors. The front (with the name) looks along +x."""
    def make():
        m, f = Mesh(), Mesh()
        W, D = half, 0.33
        prof = [(-D, 0.93), (-0.20, 0.945), (-0.02, 0.925), (0.16, 0.875), (D, 0.79)]        # the lid seen from its side
        for mm in (m, f):
            mm.box(-D + 0.01, -W + 0.01, 0.05, D - 0.01, W - 0.01, 0.74, body, skip="BT")
            mm.box(-D + 0.04, -W + 0.05, 0.0, D - 0.04, W - 0.05, 0.05, BLACK, skip="BT")
            for s in (-1, 1):                                # rim: ends that follow the curve
                ring = [(-D, 0.74), (D, 0.74)] + [(x, z) for x, z in prof[::-1]]
                y = s * W
                p = [(x, y, z) for x, z in ring]
                mm.face(p if s < 0 else p[::-1], RIM)
                p = [(x, y - s * 0.045, z) for x, z in ring]
                for (x0, z0), (x1, z1) in zip(prof, prof[1:]):
                    a, b = sorted((y, y - s * 0.045))
                    mm.face([(x0, a, z0), (x1, a, z1), (x1, b, z1), (x0, b, z0)], RIM)
            mm.upright((D, -W), (D, W), 0.70, 0.79, RIM)
            mm.upright((D - 0.012, W), (D - 0.012, -W), 0.72, 0.79, RIM)
            mm.upright((-D, W), (-D, -W), 0.70, 0.93, RIM)
            mm.flat(rect(-D + 0.01, -W + 0.045, D - 0.012, W - 0.045), 0.60, ("satin", "#e9edef"))
            for (x0, z0), (x1, z1) in zip(prof, prof[1:]):
                mm.face([(x0, -W + 0.045, z0), (x1, -W + 0.045, z1), (x1, W - 0.045, z1), (x0, W - 0.045, z0)], "glass")
        for (x0, z0), (x1, z1) in zip(prof, prof[1:]):       # the bar between the two lids, the bright line along the back
            m.face([(x0, -0.022, z0 + 0.004), (x1, -0.022, z1 + 0.004), (x1, 0.022, z1 + 0.004), (x0, 0.022, z0 + 0.004)], RIM)
        rng = np.random.default_rng(int(half * 100))
        cs = ["#f2f0ea", "#d9b98a", "#8a4a2c", "#e2a7b5", "#cfe0ea", "#c8405a", "#e6cf7a"]
        nx, ny = 3, max(3, round(W * 2 / 0.13))
        for i in range(nx):
            for j in range(ny):
                x, y = -0.21 + 0.20 * i, -W + 0.12 + (2 * W - 0.24) * j / (ny - 1)
                h = 0.62 + 0.09 * float(rng.random())
                m.box(x - 0.085, y - 0.055, 0.60, x + 0.085, y + 0.05, h, ("satin", cs[int(rng.integers(7))]), skip="B")
        part = Mesh()
        P0, P1 = (D - 0.008, -W + 0.015), (D - 0.008, W - 0.015)
        part.upright(P0, P1, 0.07, 0.70, panel)
        if drawing:                                          # icicles along the top, and a cone that ate itself too fast
            at = lambda pts, c, k: part.face([(D - 0.0075 + 0.0011 * k, y, z) for y, z in pts], ("satin", c))
            n = 14
            for i in range(n):
                y0, y1 = P0[1] + (P1[1] - P0[1]) * i / n, P0[1] + (P1[1] - P0[1]) * (i + 1) / n
                at([(y0, 0.64), ((y0 + y1) / 2, 0.64 - (0.10, 0.17, 0.07, 0.13)[i % 4]), (y1, 0.64), (y1, 0.70), (y0, 0.70)], "#cfe6f2", 1)
            c = P1[1] - 0.22
            blob = lambda y, z, r, k, col, m_=14: at([(c + y + r * math.cos(2 * math.pi * q / m_), z + r * math.sin(2 * math.pi * q / m_)) for q in range(m_)], col, k)
            at([(c - 0.085, 0.31), (c, 0.10), (c + 0.085, 0.31)], "#d9a55c", 1)
            blob(0, 0.36, 0.115, 2, "#f0b7c4")
            for s in (-1, 1):
                blob(0.045 * s, 0.385, 0.030, 3, "#fbf8f0", 10)
                blob(0.045 * s + 0.008, 0.380 - 0.008 * s, 0.012, 4, "#1c2430", 8)
            at([(c - 0.035, 0.305), (c + 0.035, 0.305), (c + 0.025, 0.325), (c - 0.025, 0.325)], "#8a2f45", 3)
        for mm in (m, f):
            mm.stamp(part)
            for z, s, t, font in lines:
                word(mm, (D - 0.003, P0[1] + 0.02), (D - 0.003, P1[1] - (0.36 if drawing else 0.02)), z, s, t, ("satin", hot), font, off=0.003)
        m.upright((D - 0.002, W - 0.17), (D - 0.002, W - 0.05), 0.60, 0.68, ("satin", "#ecebe4"))
        return dict(mesh={"": m, "_lod1": f}, size=[2 * D, 2 * W, 0.945], solid=[[-D, -W, D, W, 0, 0.93]], lod=9, spots=[dict(kind="stand", p=[0.80, 0], yawDeg=180)])
    return make


freezer_brain = _freezer(0.62, ("satin", "#1b2c57"), ("satin", "#223a72"), [(0.30, 0.095, "BRAIN", "sans"), (0.16, 0.095, "FREEZE", "sans")], True, "#f3f1e6")
freezer_take = _freezer(0.38, ("satin", "#0f5c5c"), ("satin", "#14706c"), [(0.44, 0.080, "COLD", "sans"), (0.32, 0.080, "TAKE", "sans"), (0.20, 0.028, "NOBODY ASKED", "sans")], hot="#f7e3a6")
freezer_quiz = _freezer(0.38, ("satin", "#a8551c"), ("satin", "#c46a22"), [(0.44, 0.095, "POP", "sans"), (0.31, 0.095, "QUIZ", "sans"), (0.20, 0.030, "IT COUNTS", "sans")])


def rack_wheels():
    """Snack rack on castors, 0.92 m wide and 1.42 m high: grey slat panel, shelves on both sides."""
    m, f = Mesh(), Mesh()
    iron = ("powder", "#3b3d3f")
    for mm in (m, f):
        mm.box(-0.02, -0.44, 0.16, 0.02, 0.44, 1.40, ("satin", "#b9bbb8"), skip="B")
        for s in (-1, 1):
            mm.box(-0.025, s * 0.455 - 0.02, 0.10, 0.025, s * 0.455 + 0.02, 1.42, iron, skip="B")
            mm.box(-0.28, s * 0.455 - 0.02, 0.09, 0.28, s * 0.455 + 0.02, 0.13, iron)
    for s in (-1, 1):
        for x in (-0.25, 0.25):
            m.cyl((x, s * 0.455 - 0.014, 0.045), (x, s * 0.455 + 0.014, 0.045), 0.045, BLACK, 10, caps=True)
        for k in range(8):
            z = 0.26 + 0.145 * k
            a, b = ((0.0205, -0.44), (0.0205, 0.44)) if s > 0 else ((-0.0205, 0.44), (-0.0205, -0.44))
            m.upright(a, b, z, z + 0.012, ("satin", "#8d908d"))
        part, far = Mesh(), Mesh()
        for k, z in enumerate((0.17, 0.47, 0.77, 1.07)):
            d = 0.27 - 0.02 * k
            for mm in (part, far):
                mm.box(0.02, -0.43, z - 0.014, d, 0.43, z, ("satin", "#d9dad6"), skip="W")
            for i in range(6):
                bag(part, d - 0.055, -0.36 + 0.144 * i, z, 0.132, 0.21, BAGS[(i // 2 + 3 * k + (s > 0)) % 8])
                far.upright((d - 0.06, -0.425 + 0.144 * i), (d - 0.06, -0.293 + 0.144 * i), z, z + 0.20, ("satin", BAGS[(i // 2 + 3 * k + (s > 0)) % 8]))
        m.stamp(part, yaw=0 if s > 0 else 180)
        f.stamp(far, yaw=0 if s > 0 else 180)
    return dict(mesh={"": m, "_lod1": f}, size=[0.56, 0.95, 1.42], solid=[[-0.28, -0.475, 0.28, 0.475, 0, 1.42]], lod=9,
                spots=[dict(kind="stand", p=[0.75, 0], yawDeg=180), dict(kind="stand", p=[-0.75, 0], yawDeg=0)])


def _snack(half, h, tiers, d0):
    def make():
        m, f = Mesh(), Mesh()
        for mm in (m, f):
            mm.box(0, -half, 0, 0.03, half, h, NIGHT, skip="BW")
            mm.box(0.03, -half, 0, d0, half, 0.10, NIGHT, skip="BW")
            for s in (-1, 1):
                p = [(0.03, 0.10), (d0, 0.10), (0.16, h), (0.03, h)]
                y = s * half
                q = [(x, y, z) for x, z in p]
                mm.face(q if s < 0 else q[::-1], NIGHT)
                mm.face(q[::-1] if s < 0 else q, NIGHT)
        n = round(2 * half / 0.135)
        w = (2 * half - 0.03) / n
        for k in range(tiers):
            z = 0.12 + (h - 0.14) * k / tiers
            d = d0 - (d0 - 0.17) * (z - 0.10) / (h - 0.10) - 0.015
            for mm in (m, f):
                mm.box(0.03, -half + 0.01, z - 0.012, d, half - 0.01, z, NIGHT, skip="W")
            m.upright((d + 0.002, -half + 0.01), (d + 0.002, half - 0.01), z - 0.018, z + 0.022, ("satin", "#c9cac6"))
            for i in range(n):
                y, c = -half + 0.015 + w * (i + 0.5), BAGS[(i // 3 + 2 * k) % 8]
                hh = min(0.19, (h - 0.14) / tiers - 0.035)
                bag(m, d - 0.05, y, z, w * 0.95, hh, c)
                f.upright((d - 0.05, y - w * 0.46), (d - 0.05, y + w * 0.46), z, z + hh, ("satin", c))
        return dict(mesh={"": m, "_lod1": f}, size=[d0, 2 * half, h], solid=[[0, -half, d0, half, 0, h]], lod=9, spots=[dict(kind="stand", p=[d0 + 0.45, 0], yawDeg=180)])
    return make


snack_low = _snack(0.46, 0.88, 3, 0.32)                      # leans on a counter
snack_tall = _snack(0.25, 1.38, 5, 0.34)


def till_touch():
    """Till on a counter top (origin at the height of the top): cash drawer, screen on a stand, printer, card reader."""
    m, f = Mesh(), Mesh()
    for mm in (m, f):
        mm.box(-0.20, -0.21, 0, 0.20, 0.21, 0.10, NIGHT, skip="B")
        mm.bar((-0.02, 0, 0.10), (-0.05, 0, 0.24), 0.06, 0.05, NIGHT)
        mm.bar((-0.12, 0, 0.17), (0.02, 0, 0.42), 0.40, 0.03, NIGHT, up=(1, 0, 0))
        # the lit side looks along -x, to whoever sells
    m.box(-0.18, 0.25, 0, 0.06, 0.40, 0.15, NIGHT, skip="B")
    m.box(-0.10, -0.42, 0, 0.0, -0.33, 0.03, NIGHT, skip="B")
    m.bar((-0.05, -0.375, 0.03), (0.03, -0.375, 0.19), 0.085, 0.035, NIGHT, up=(1, 0, 0))
    m.face([(0.0415, -0.17, 0.42), (0.0415, 0.17, 0.42), (0.043, 0.17, 0.425), (0.043, -0.17, 0.425)], BLACK)
    # small screen for the customer, in blue
    m.bar((0.10, 0.0, 0.14), (0.05, 0.0, 0.34), 0.34, 0.012, ("satin", "#2a63b4"), up=(1, 0, 0))
    return dict(mesh={"": m, "_lod1": f}, size=[0.42, 0.84, 0.44], lod=8)


def self_check():
    """Self-checkout for a counter top: a black box with a slanted screen, a shelf for the goods, a white lamp on a pole."""
    m, f = Mesh(), Mesh()
    for mm in (m, f):
        mm.box(-0.24, -0.20, 0, 0.10, 0.20, 0.62, NIGHT, skip="B")
        mm.box(-0.20, 0.20, 0.36, 0.16, 0.62, 0.42, ("steel", "#c3c6c7"))
        mm.box(-0.05, 0.36, 0, 0.03, 0.46, 0.36, NIGHT, skip="BT")
        mm.cyl((-0.18, 0.16, 0.62), (-0.18, 0.16, 1.02), 0.014, ("satin", "#e9eae8"), 8)
        mm.cyl((-0.18, 0.16, 1.02), (-0.18, 0.16, 1.14), 0.028, ("satin", "#f4f4f0"), 10, caps=True)
        mm.bar((0.18, 0.0, 0.30), (0.11, 0.0, 0.58), 0.34, 0.03, NIGHT, up=(1, 0, 0))
    m.face([(0.199, -0.15, 0.32), (0.199, 0.15, 0.32), (0.1365, 0.15, 0.57), (0.1365, -0.15, 0.57)], ("satin", "#33465c"))
    m.face([(0.1998, -0.12, 0.36), (0.1998, 0.12, 0.36), (0.1898, 0.12, 0.40), (0.1898, -0.12, 0.40)], ("satin", "#5fae6a"))
    m.box(0.10, -0.06, 0.12, 0.16, 0.06, 0.24, ("satin", "#2c2e31"), skip="W")
    return dict(mesh={"": m, "_lod1": f}, size=[0.44, 0.82, 1.14], lod=8)


def case_pastry():
    """Glass case on a counter (origin at the height of the top), 1.45 m wide: three shelves of pastries. The guest stands on +x."""
    m, f = Mesh(), Mesh()
    W, D, H = 0.725, 0.31, 0.74
    fr = ("satin", "#1b1c1e")
    cs = ["#c08a4a", "#d9a55c", "#7a4a26", "#b5702e", "#e2bd80", "#4a2a18"]
    for mm in (m, f):
        mm.box(-D, -W, 0, D, W, 0.04, fr, skip="B")
        mm.box(-D, -W, H - 0.035, D, W, H, fr)
        for x in (-D + 0.012, D - 0.012):
            for y in (-W + 0.012, 0.0, W - 0.012):
                mm.box(x - 0.012, y - 0.012, 0.04, x + 0.012, y + 0.012, H - 0.035, fr, skip="BT")
        mm.box(D - 0.07, -W + 0.03, H - 0.05, D - 0.04, W - 0.03, H - 0.036, "lamp_soft", skip="T")
        mm.upright((D, -W), (D, W), 0.04, H - 0.035, "glass")
        mm.upright((-D, -W), (D, -W), 0.04, H - 0.035, "glass")
        mm.upright((D, W), (-D, W), 0.04, H - 0.035, "glass")
    for k, z in enumerate((0.05, 0.28, 0.50)):
        for mm in (m, f):
            mm.box(-D + 0.03, -W + 0.03, z - 0.008, D - 0.05 - 0.05 * k, W - 0.03, z, ("steel", "#b9bcbd"), skip="B")
        for i in range(9):
            y = -W + 0.13 + 0.149 * i
            for j in range(2):
                x = D - 0.14 - 0.05 * k - 0.17 * j
                c = ("satin", cs[(i // 2 + 2 * k + j) % 6])
                if (i // 3 + k) % 3 == 0:
                    m.lathe((x, y, z), [(0.040, 0), (0.055, 0.03), (0.05, 0.055), (0.0005, 0.07)], c, 8)
                elif (i // 3 + k) % 3 == 1:
                    m.lathe((x, y, z), [(0.03, 0), (0.05, 0.02), (0.03, 0.045), (0.0005, 0.05)], c, 8, stretch=(1, 1.35))
                else:
                    m.cyl((x, y, z), (x, y, z + 0.018), 0.055, c, 9, caps=True)
        f.box(D - 0.36 - 0.05 * k, -W + 0.08, z, D - 0.09 - 0.05 * k, W - 0.08, z + 0.045, ("satin", cs[k]), skip="B")
        m.upright((D - 0.049 - 0.05 * k, -W + 0.2), (D - 0.049 - 0.05 * k, -W + 0.34), z, z + 0.045, ("satin", "#f3f1ea"))
        m.upright((D - 0.049 - 0.05 * k, 0.24), (D - 0.049 - 0.05 * k, 0.38), z, z + 0.045, ("satin", "#f3f1ea"))
    return dict(mesh={"": m, "_lod1": f}, size=[0.62, 1.45, 0.74], solid=[[-D, -W, D, W, 0, H]], lod=8, lights=[dict(kind="strip", p=[0.05, -0.6, 0.62], q=[0.05, 0.6, 0.62], lm=700, k=3000)])


def brewer():
    """Three black coffee urns in a row on a counter (origin at the height of the top), 0.95 m wide, with their taps and cups."""
    m, f = Mesh(), Mesh()
    for i in range(3):
        y = -0.32 + 0.32 * i
        for mm in (m, f):
            mm.box(-0.20, y - 0.13, 0, 0.14, y + 0.13, 0.05, NIGHT, skip="B")
            mm.box(-0.20, y - 0.13, 0.05, -0.06, y + 0.13, 0.62, NIGHT, skip="B")
            mm.box(-0.06, y - 0.13, 0.42, 0.12, y + 0.13, 0.62, ("steel", "#b9bcbd"))
        m.cyl((0.04, y, 0.62), (0.04, y, 0.78), 0.09, ("glass_yellow", "#5a3a20") if i % 2 else ("satin", "#2c2320"), 12, r2=0.11, caps=True)
        m.cyl((0.03, y, 0.05), (0.03, y, 0.30), 0.075, ("steel", "#c6c9ca"), 12, caps=True)
        m.box(0.10, y - 0.02, 0.16, 0.13, y + 0.02, 0.22, NIGHT)
        m.box(0.12, y - 0.08, 0.48, 0.123, y + 0.08, 0.56, ("satin", "#24282c"), skip="W")
        m.box(0.123, y - 0.05, 0.505, 0.124, y - 0.01, 0.53, ("satin", "#59d18a"), skip="W")
    return dict(mesh={"": m, "_lod1": f}, size=[0.34, 0.95, 0.80], lod=8)


def box_sign():
    """Yellow cardboard box to stand on the floor, 1.30 m high: our own words."""
    m = Mesh()
    m.box(-0.17, -0.24, 0, 0.17, 0.24, 1.30, ("satin", "#e3b02f"), skip="B")
    for s in (1, -1):
        part = Mesh()
        a, e = (0.171, -0.24), (0.171, 0.24)
        part.upright(a, e, 0.0, 0.20, ("satin", "#3a2a5c"))
        for i, t in enumerate(("SNACK", "NOW,", "STUDY", "LATER")):
            word(part, a, e, 1.08 - 0.160 * i, 0.088, t, ("satin", "#3a2a5c" if i < 2 else "#a8391f"), "sans", off=0.001)
        word(part, a, e, 0.42, 0.032, "THE LIBRARY", ("satin", "#3a2a5c"), "sans", off=0.001)
        word(part, a, e, 0.36, 0.032, "CAN WAIT", ("satin", "#3a2a5c"), "sans", off=0.001)
        m.stamp(part, yaw=0 if s > 0 else 180)
    return dict(mesh={"": m}, size=[0.34, 0.48, 1.30], solid=[[-0.17, -0.24, 0.17, 0.24, 0, 1.30]])


def lamp_amber():
    """Small bell of amber glass on a thin wire. The origin is on the ceiling, the lamp hangs 0.95 m lower."""
    m, f = Mesh(), Mesh()
    for mm, n in ((m, 10), (f, 6)):
        mm.cyl((0, 0, -0.80), (0, 0, 0), 0.006, BLACK, 4)
        mm.lathe((0, 0, -1.06), [(0.055, 0), (0.05, 0.06), (0.032, 0.16), (0.02, 0.22), (0.016, 0.27)], ("lamp_soft", "#ffd59a"), n)
        mm.cyl((0, 0, -0.80), (0, 0, -0.74), 0.02, CHROME, 6, caps=True)
    m.cyl((0, 0, -0.02), (0, 0, 0), 0.05, CHROME, 10, caps=True)
    return dict(mesh={"": m, "_lod1": f}, size=[0.11, 0.11, 1.06], lights=[dict(kind="globe", p=[0, 0, -1.10], lm=350, k=2700)], lod=9)


def lamp_shade():
    """Square paper shade, 0.32 m, on a wire. The origin is on the ceiling."""
    m = Mesh()
    m.cyl((0, 0, -0.62), (0, 0, 0), 0.006, BLACK, 4)
    m.box(-0.16, -0.16, -0.84, 0.16, 0.16, -0.62, ("lamp_soft", "#ffe2b0"), skip="B")
    return dict(mesh={"": m}, size=[0.32, 0.32, 0.84], lights=[dict(kind="globe", p=[0, 0, -0.90], lm=450, k=2800)])


ITEMS = dict(cooler_soda=cooler_soda, cooler_mixed=cooler_mixed, cooler_juice=cooler_juice, freezer_brain=freezer_brain, freezer_take=freezer_take, freezer_quiz=freezer_quiz,
             rack_wheels=rack_wheels, snack_low=snack_low, snack_tall=snack_tall, till_touch=till_touch, self_check=self_check, case_pastry=case_pastry, brewer=brewer,
             box_sign=box_sign, lamp_amber=lamp_amber, lamp_shade=lamp_shade)
