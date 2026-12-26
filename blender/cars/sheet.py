"""Draws the outlines of spec.py: the sheet with all 15 cars, the overlap sheet, the blind test, and outlines.json.

    python blender/cars/sheet.py [--blind SEED]        writes to labs/cars/outlines/ and blender/cars/outlines.json
"""
import json
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from curves import Body, beziers, points  # noqa: E402
from spec import CARS, MAKES  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "labs", "cars", "outlines")
SS = 4


def font(px, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/" + ("arialbd.ttf" if bold else "arial.ttf"), px)


class Ink:
    """A black shape on a grid of `s` pixels per meter; x0 is the left edge in meters, the ground is at the bottom."""

    def __init__(self, x0, x1, top, s, down=0.0):
        self.x0, self.top, self.s = x0, top, s * SS
        self.im = Image.new("L", (int(round((x1 - x0) * s)) * SS, int(round((top + down) * s)) * SS), 0)
        self.d = ImageDraw.Draw(self.im)

    def poly(self, p, v=255):
        self.d.polygon([((x - self.x0) * self.s, (self.top - z) * self.s) for x, z in p], fill=v)

    def disc(self, x, z, r, v=255):
        self.poly([(x + r * np.cos(a), z + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 120)], v)

    def done(self):
        return self.im.resize((self.im.width // SS, self.im.height // SS), Image.LANCZOS)


def side(b, s, x0=-0.1, x1=None, ink=None, at=0.0):
    k = ink or Ink(x0, x1 or b.L + 0.1, 2.05, s)
    move = lambda p: np.asarray(p) + [at, 0]  # noqa: E731
    k.poly(move(b.loop_pts))
    for q in b.c.get("slits", []):
        k.poly(move(q), 0)
    for i in (0, 1):
        k.poly(move(points(b.arch(i))), 0)
    # the arch opening is cut again only through the body; ground stays white
    for i in (0, 1):
        k.disc(b.axles[i] + at, b.tires[i] / 2, b.tires[i] / 2)
    for e in b.c.get("extras", []):
        k.poly(move(points(beziers(e["path"], closed=True))))
    return k


def end(b, rear, s):
    k = Ink(-1.25, 1.25, 2.05, s)
    z, hw = b.end_outline(rear)
    k.poly(np.concatenate([np.stack([-hw, z], 1), np.stack([hw, z], 1)[::-1]]))
    for p in b.end_parts(rear).values():
        for sx in (-1, 1):
            k.poly(points(p) * [sx, 1])
    return k


def person(k, x):
    """1.75 m, standing, arms at the sides."""
    half = [(0.0, 1.75, 0), (0.082, 1.75, 0.08), (0.082, 1.535, 0.09), (0.05, 1.50, 0.02), (0.06, 1.455, 0.03), (0.215, 1.41, 0.06), (0.265, 1.10, 0.10), (0.25, 0.76, 0.03), (0.195, 0.76, 0.03),
            (0.19, 0.95, 0.03), (0.17, 1.02, 0.02), (0.185, 0.88, 0.06), (0.15, 0.45, 0.10), (0.125, 0.07, 0.04), (0.17, 0.0, 0.02), (0.05, 0.0, 0.02), (0.055, 0.40, 0.10), (0.012, 0.80, 0.01), (0.0, 0.80, 0)]
    p = points(beziers(half))
    k.poly(np.concatenate([p * [1, 1], (p * [-1, 1])[::-1]]) + [x, 0])


def paste(page, im, x, y):
    page.paste(0, (int(x), int(y)), im)


def sheet(bodies, path):
    S, E, left, cw, rh = 120, 74, 90, 775, 470
    page = Image.new("L", (left + 3 * cw + 15, 5 * rh + 30), 255)
    d = ImageDraw.Draw(page)
    for i, b in enumerate(bodies):
        x, y = left + (i % 3) * cw, 15 + (i // 3) * rh
        if i % 3 == 0:
            k = Ink(-0.35, 0.35, 2.05, S)
            person(k, 0)
            paste(page, k.done(), 2, y)
        paste(page, side(b, S).done(), x, y)
        yy = y + int(2.05 * S) + 18
        d.text((x + 14, yy + 52), str(b.c["id"]), font=font(46, True), fill=0)
        d.text((x + 84, yy + 60), b.c["name"], font=font(27), fill=0)
        paste(page, end(b, False, E).done(), x + 375, yy)
        paste(page, end(b, True, E).done(), x + 375 + 178, yy)
        for j, t in enumerate(("front", "rear")):
            d.text((x + 375 + j * 178 + 92, yy + 2.05 * E + 5), t, font=font(17), fill=0, anchor="ma")
    page.save(path)


def silhouettes(bodies, s=100, scaled=False):
    out = {}
    for b in bodies:
        f = 2.75 / b.wb if scaled else 1.0
        k = Ink(-1.3, 5.6, 2.3, s * 1.0)
        k.s *= f
        k.x0, k.top = -1.3 / f, 2.3 / f
        side(b, s, ink=k, at=-b.axles[0])
        out[b.c["id"]] = np.asarray(k.done()) > 127
    return out


def differ(sil):
    ids = sorted(sil)
    return {(a, b): float((sil[a] ^ sil[b]).sum() / (sil[a] | sil[b]).sum()) for i, a in enumerate(ids) for b in ids[i + 1:]}


def overlap_sheet(bodies, path):
    real, shape = differ(silhouettes(bodies)), differ(silhouettes(bodies, scaled=True))
    names = {b.c["id"]: b.c["name"] for b in bodies}
    by = {b.c["id"]: b for b in bodies}
    pairs = set()
    for i in names:
        near = sorted((v, p) for p, v in real.items() if i in p)
        pairs.add(near[0][1])
    for v, p in sorted((v, p) for p, v in real.items())[:12]:
        pairs.add(p)
    pairs = sorted(pairs, key=lambda p: real[p])
    S, cw, rh, cols = 116, 800, 330, 3
    rows = (len(pairs) + cols - 1) // cols
    page = Image.new("RGB", (cols * cw, rows * rh + 60), "white")
    d = ImageDraw.Draw(page)
    d.text((20, 14), "Front wheels lined up. Dark: both. Blue: only the first. Orange: only the second. Percent: area that doesn't overlap, of the area of both together. In brackets: the same with wheelbases scaled to equal.", font=font(21), fill="black")
    for n, (a, b) in enumerate(pairs):
        m = []
        for q in (a, b):
            k = Ink(-1.1, 5.4, 2.0, S)
            m.append(np.asarray(side(by[q], S, ink=k, at=-by[q].axles[0]).done()).astype(float) / 255)
        A, B = m[0][..., None], m[1][..., None]
        c = lambda *v: np.array(v, float)  # noqa: E731
        im = c(255, 255, 255) * (1 - A) * (1 - B) + c(45, 45, 45) * A * B + c(40, 110, 225) * A * (1 - B) + c(245, 135, 20) * B * (1 - A)
        x, y = (n % cols) * cw + 20, 60 + (n // cols) * rh
        page.paste(Image.fromarray(im.clip(0, 255).astype("uint8")), (x, y))
        d.text((x + 10, y + 2.0 * S + 12), f"{a} {names[a]}  /  {b} {names[b]}:  {real[(a, b)] * 100:.1f}%  ({shape[(a, b)] * 100:.1f}%)", font=font(22), fill="black")
    page.save(path)
    return real, shape


def blind(bodies, seed, folder):
    order = list(bodies)
    random.Random(seed).shuffle(order)
    os.makedirs(folder, exist_ok=True)
    json.dump([b.c["id"] for b in order], open(os.path.join(folder, "key.json"), "w"))
    for name, s in (("big", 80), ("small", 20.5)):      # 20.5 px a meter: the pickup is 120 px wide
        cw, rh = int(6.2 * s), int(2.05 * s) + 30
        page = Image.new("L", (5 * cw, 3 * rh), 255)
        d = ImageDraw.Draw(page)
        for i, b in enumerate(order):
            im = side(b, s, x1=6.05).done()
            paste(page, im, (i % 5) * cw, (i // 5) * rh)
            d.text(((i % 5) * cw + 4, (i // 5) * rh + rh - 22), "ABCDEFGHIJKLMNO"[i], font=font(16), fill=0)
        page.save(os.path.join(folder, name + ".png"))


def export(bodies, path):
    r = lambda a: np.round(np.asarray(a), 4).tolist()  # noqa: E731
    out = {"axes": "u from the front bumper to the rear, z up from the ground, y half width; meters; cubic Bezier pieces of 4 points", "makes": MAKES, "cars": []}
    for b in bodies:
        c = b.c
        ends = {}
        for name, rear in (("front", False), ("rear", True)):
            z, hw = b.end_outline(rear)
            ends[name] = {"body": r(np.stack([hw, z], 1)), "parts": {n: r(p) for n, p in b.end_parts(rear).items()}}
        out["cars"].append({"id": c["id"], "key": c["key"], "make": c["make"], "dims": {**c["dims"], "rear": b.ro}, "axles": r(b.axles), "measured": measure(b),
                            "side": {"loop": r(b.loop), "belt": r(b.belt), "arches": [r(b.arch(0)), r(b.arch(1))], "slits": c.get("slits", []),
                                     "extras": [{**e, "path": r(beziers(e["path"], closed=True))} for e in c.get("extras", [])], "mods": [{**e, "path": r(beziers(e["path"], closed=True))} for e in c.get("mods", [])]},
                            "plan": r(b.plan), "section": c["section"], "end": ends})
    json.dump(out, open(path, "w"), separators=(",", ":"))


def measure(b):
    """What the finished curves really give."""
    n = b.upper_nodes
    cu, cz = b.belt_pts[0, 0], b.belt_pts[0, 1]
    ci = min(range(len(n)), key=lambda i: abs(n[i][0] - cu) + abs(n[i][1] - cz))
    p = b.upper_pts
    peak = p[p[:, 1].argmax()]
    ang = lambda a, c: round(float(np.degrees(np.arctan2(abs(c[1] - a[1]), abs(c[0] - a[0])))), 1)  # noqa: E731
    be = min(range(len(n)), key=lambda i: abs(n[i][0] - b.belt_pts[-1, 0]) + abs(n[i][1] - b.belt_pts[-1, 1]))
    return {"rear_overhang": b.ro, "hood_front_z": round(float(np.interp(0.25, p[:, 0], p[:, 1])), 3), "cowl_u": round(n[ci][0], 3), "cowl_z": round(n[ci][1], 3), "cowl_behind_axle": round(n[ci][0] - b.fo, 3),
            "roof_peak_u": round(float(peak[0]), 3), "windshield_deg": ang(n[ci], n[ci + 1]), "rear_glass_deg": ang(n[be - 1], n[be]), "deck_z": round(n[be][1], 3), "deck_len": round(b.body_len - n[be][0], 3), "belt_z": round(float(cz), 3)}


def main():
    os.makedirs(OUT, exist_ok=True)
    bodies = [Body(c) for c in CARS]
    for b in bodies:
        lo, hi = b.upper_pts.min(0), b.upper_pts.max(0)
        want = b.c.get("roof_z", b.H)
        assert abs(hi[0] - lo[0] - b.body_len) < 0.005, (b.c["key"], hi - lo)
        assert abs(b.fo + b.wb + b.ro - b.L) < 1e-6
        print(b.c["id"], b.c["key"], "top %.3f" % hi[1], json.dumps(measure(b)))
    if "--blind" in sys.argv:
        blind(bodies, sys.argv[sys.argv.index("--blind") + 1], os.path.join(ROOT, ".tmp", "cars", "blind"))
        return
    sheet(bodies, os.path.join(OUT, "sheet.png"))
    real, shape = overlap_sheet(bodies, os.path.join(OUT, "pairs.png"))
    for v, p in sorted((v, p) for p, v in real.items())[:10]:
        print(p, "%.1f%%  scaled %.1f%%" % (v * 100, shape[p] * 100))
    print("scaled:", [(p, round(v * 100, 1)) for v, p in sorted((v, p) for p, v in shape.items())[:8]])
    export(bodies, os.path.join(HERE, "outlines.json"))


main()
