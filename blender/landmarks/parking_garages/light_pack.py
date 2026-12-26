"""Turns what light.py measured into the few files the game reads. Plain Python, no Blender. Started by light.mjs.

    python blender/landmarks/parking_garages/light_pack.py south

Writes into .tmp/garage/bake/<name>/: light.png (one picture, all floors and ceilings, four channels), air.raw (the grid of points
and the deck heights), sign.png (letters as distances to their outline), and public/data/garage/<name>.json.

light.png   lamps at 18 cm a dot in the upper part: R steady lamps, G lamps that flicker, B dirt (tyres, oil, water), A what shines
            daylight at 30 cm a dot below them: R, G, B, A = sky light from the four sides of the street grid
            Everything is stored as a square root, so dark places keep their steps.
"""
import base64
import json
import math
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GUTTER = 8
DOT = 0.18                                                                    # meters a dot of the lamp picture; the bake is finer, which takes its noise out
LAMP_MAX, DAY_MAX, AIR_LAMP_MAX, AIR_DAY_MAX, LENS_MAX = 0.05, 0.16, 0.05, 0.5, 1.5
CELL, SPREAD, ACROSS = 64, 7.0, 8
GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789^</"


def root(a, top):
    return np.clip(np.sqrt(np.clip(a / top, 0, 1)) * 255 + 0.5, 0, 255).astype(np.uint8)


def shrink(a, w, h):
    """(n, H, W, c) to (n, h, w, c), every new dot the mean of what it covers."""
    return np.stack([np.stack([np.asarray(Image.fromarray(np.ascontiguousarray(t[..., i])).resize((w, h), Image.HAMMING)) for i in range(t.shape[-1])], -1) for t in a])


def noise(shape, cell, rng):
    """Soft blotches, 0..1."""
    h, w = int(shape[0] / cell) + 3, int(shape[1] / cell) + 3
    g = rng.random((h, w))
    y, x = np.arange(shape[0]) / cell, np.arange(shape[1]) / cell
    i, j = y.astype(int), x.astype(int)
    f, e = (y - i)[:, None], (x - j)[None]
    f, e = f * f * (3 - 2 * f), e * e * (3 - 2 * e)
    return (g[i][:, j] * (1 - f) + g[i + 1][:, j] * f) * (1 - e) + (g[i][:, j + 1] * (1 - f) + g[i + 1][:, j + 1] * f) * e


def dirt(plan, levels, shape, step):
    """Where tyres run, where engines dripped, where water came through the slab. Made up, from the lanes and the bays."""
    u0, u1, v0, v1 = plan["bounds"]
    u, v = np.meshgrid(u0 + (np.arange(shape[2]) + 0.5) * step[0], v0 + (np.arange(shape[1]) + 0.5) * step[1])
    out = np.zeros(shape, np.float32)
    for k in range(levels):
        rng = np.random.default_rng(100 + k)
        a = np.zeros(shape[1:])
        patch = 0.55 * noise(shape[1:], 26, rng) + 0.45 * noise(shape[1:], 7, rng)
        arrows = [q for q in plan["arrows"] if q["to"][0]]
        for lane in sorted({q["v"] for q in arrows}):                         # along the lanes
            for side in (-0.85, 0.85):
                sway = 0.22 * (noise(shape[1:], 60, rng)[0][None] - 0.5) * 2
                a += 0.55 * np.exp(-((v - lane - side - sway) / 0.34) ** 2) * (np.abs(u) < 53)
        for lane in (-55.5, 52.0):                                            # across the ends
            for side in (-0.85, 0.85):
                a += 0.5 * np.exp(-((u - lane - side) / 0.36) ** 2) * (np.abs(v) < 38)
        a *= 0.45 + 0.9 * patch
        for r in plan["rows"]:
            if r["level"] != k:
                continue
            for i, s in enumerate(r["spots"]):
                if s < 0:
                    continue
                x = rng.random(6)
                m = [r["from"][j] + r["step"][j] * (i + 0.5) + r["into"][j] * (0.72 + 0.1 * x[0]) for j in (0, 1)]
                size, dark = 0.22 + 0.4 * x[1] ** 2, 0.85 * x[2] ** 1.6
                j0, j1 = int((m[1] - 1.4 - v0) / step[1]), int((m[1] + 1.4 - v0) / step[1])
                i0, i1 = int((m[0] - 1.4 - u0) / step[0]), int((m[0] + 1.4 - u0) / step[0])
                w = (slice(max(0, j0), j1), slice(max(0, i0), i1))
                d = np.hypot((u[w] - m[0]) * (0.8 + 0.5 * x[3]), (v[w] - m[1]) * (0.8 + 0.5 * x[4]))
                a[w] += dark * np.exp(-(d / size) ** 2) * (0.6 + 0.6 * patch[w])
        out[k] = np.clip(0.16 * patch + a, 0, 1)
        if k < levels - 1:                                                    # water marks under the slab, along its joints
            b = np.zeros(shape[1:])
            for _ in range(46):
                x = rng.random(5)
                cu, cv = u0 + x[0] * (u1 - u0), v0 + x[1] * (v1 - v0)
                b += (0.25 + 0.6 * x[2]) * np.exp(-((u - cu) / (0.25 + 1.6 * x[3] ** 2)) ** 2 - ((v - cv) / (0.4 + 2.6 * x[4] ** 2)) ** 2)
            out[levels + k] = np.clip(0.22 * patch + b * (0.4 + patch), 0, 1)
    return out


def sheet(tiles, cols, gutter):
    """Tiles side by side with their borders repeated outward, so that smaller versions do not mix neighbours."""
    n, h, w, c = tiles.shape
    rows = math.ceil(n / cols)
    H, W = h + 2 * gutter, w + 2 * gutter
    out = np.zeros((rows * H, cols * W, c), np.uint8)
    for i, t in enumerate(tiles):
        y, x = i // cols * H, i % cols * W
        out[y:y + H, x:x + W] = np.pad(t, ((gutter, gutter), (gutter, gutter), (0, 0)), "edge")
    return out


def letters(font):
    """One channel: how far a dot is inside (above half) or outside the outline."""
    n = len(GLYPHS)
    out = np.zeros((math.ceil(n / ACROSS) * CELL, ACROSS * CELL), np.uint8)
    size = (CELL - 2 * SPREAD - 2)
    y, x = np.meshgrid(np.arange(CELL) + 0.5, np.arange(CELL) + 0.5, indexing="ij")
    wide = {}
    for i, c in enumerate(GLYPHS):
        g = font["glyphs"][c]
        s = np.array(g["seg"], float) / (1.0 if c in font["own"] else font["cap"])
        w = s[:, [0, 2]].max()
        fit = min(1.0, 1.0 / w)                                               # the widest letters are squeezed, and drawn wider again
        X, Y = (x - SPREAD - 1) / size / fit, 1 - (y - SPREAD - 1) / size
        P = np.stack([X, Y], -1)[..., None, :]
        d = np.stack([s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]], -1)
        a = s[:, :2]
        t = np.clip(((P - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
        dist = np.sqrt((((P - a - t[..., None] * d) * [fit, 1]) ** 2).sum(-1)).min(-1) * size
        y0, y1 = s[:, 1], s[:, 3]
        cross = ((y0 > Y[..., None]) != (y1 > Y[..., None])) & (X[..., None] < (s[:, 2] - s[:, 0]) * (Y[..., None] - y0) / np.where(y1 == y0, 1, y1 - y0) + s[:, 0])
        inside = cross.sum(-1) % 2 == 1
        v = 0.5 + np.where(inside, dist, -dist) / (2 * SPREAD)
        r, q = i // ACROSS * CELL, i % ACROSS * CELL
        out[r:r + CELL, q:q + CELL] = np.clip(v * 255 + 0.5, 0, 255).astype(np.uint8)
        wide[c] = [i, round(float(w), 3)]
    return out, wide


def main():
    name = sys.argv[1]
    folder = os.path.join(REPO, ".tmp", "garage", "bake", name)
    read = lambda f: np.load(os.path.join(folder, f))  # noqa: E731
    plan = json.load(open(os.path.join(folder, "plan.json"), encoding="utf-8"))
    levels = len(plan["levels"])
    m, vol, hgt = read("maps.npz"), read("volume.npz"), read("heights.npz")
    lamps, lens, day = m["lamps"].astype(np.float32), m["lens"].astype(np.float32), m["day"].astype(np.float32)
    # A dot that lies in a lamp measures the inside of the lamp.
    ceil = lamps[levels:]
    np.minimum(ceil, LAMP_MAX * 0.9, out=ceil)
    u0, u1, v0, v1 = plan["bounds"]
    ok = m["lamps_ok"]
    total = lamps.sum(-1)
    floor = np.concatenate([total[i][ok[i]] for i in range(levels - 1)])
    w, h = round((u1 - u0) / DOT), round((v1 - v0) / DOT)
    lamps, lens = shrink(lamps, w, h), shrink(lens, w, h)
    n = len(lamps)
    step = ((u1 - u0) / w, (v1 - v0) / h)
    top = np.stack([root(lamps[..., 0], LAMP_MAX), root(lamps[..., 1], LAMP_MAX), np.clip(dirt(plan, levels, (n, h, w), step) * 255, 0, 255).astype(np.uint8), root(lens.sum(-1), LENS_MAX)], -1)
    low = root(day, DAY_MAX)
    A, B = sheet(top, 3, GUTTER), sheet(low, 5, GUTTER)
    W, H = (max(A.shape[1], B.shape[1]) + 3) // 4 * 4, (A.shape[0] + B.shape[0] + 3) // 4 * 4
    pic = np.zeros((H, W, 4), np.uint8)
    pic[:A.shape[0], :A.shape[1]] = A
    pic[A.shape[0]:A.shape[0] + B.shape[0], :B.shape[1]] = B
    Image.fromarray(pic, "RGBA").save(os.path.join(folder, "light.png"), compress_level=1)

    air, sky, box = vol["lamps"].astype(np.float32), vol["day"].astype(np.float32), vol["box"]
    k, l, nv, nu, _ = air.shape
    slabs = np.zeros((3, k * l, nv, nu, 4), np.uint8)
    flat = air.reshape(k * l, nv, nu, 7)
    slabs[0], slabs[1, ..., :3] = root(flat[..., :4], AIR_LAMP_MAX), root(flat[..., 4:7], AIR_LAMP_MAX)
    slabs[1, ..., 3] = 255
    slabs[2] = root(sky.reshape(k * l, nv, nu, 4), AIR_DAY_MAX)
    table = hgt["table"]
    decks = np.concatenate([table[..., :4], table[..., 4:]], 0).astype(np.float16)
    # Half the steps, and each dot as the difference to its neighbour: a third less to download (undone in src/garage/files.ts).
    half = np.moveaxis(((slabs.astype(np.uint16) + 1) // 2).astype(np.uint8), -1, 0)
    step1 = half.copy()
    step1[..., 1:] = half[..., 1:] - half[..., :-1]
    raw = step1.tobytes() + decks.tobytes()
    with open(os.path.join(folder, "air.raw"), "wb") as f:
        f.write(raw)

    font = json.load(open(os.path.join(folder, "font.json"), encoding="utf-8"))
    sdf, wide = letters(font)
    Image.fromarray(np.stack([sdf] * 3 + [np.full_like(sdf, 255)], -1), "RGBA").save(os.path.join(folder, "sign.png"))

    seen = hgt["seen"]
    plan["light"] = {
        "about": "How to read the baked files (src/garage/files.ts). Light = (dot/255)^2 * max; lamps in units of the brightest lens, sky in units of an even white sky.",
        "map": {"size": [W, H], "gutter": GUTTER, "lamps": {"cols": 3, "tile": [w, h], "max": LAMP_MAX, "lens": LENS_MAX}, "day": {"cols": 5, "tile": [day.shape[2], day.shape[1]], "top": A.shape[0], "max": DAY_MAX}},
        "air": {"box": [round(float(x), 3) for x in box], "size": [nu, nv, l, k], "lampMax": AIR_LAMP_MAX, "dayMax": AIR_DAY_MAX, "bytes": len(raw), "decks": [table.shape[1], table.shape[0]]},
        "seen": {"size": [seen.shape[2], seen.shape[1], seen.shape[0]], "bits": base64.b64encode(seen.tobytes()).decode()},
        "sign": {"cell": CELL, "across": ACROSS, "size": [sdf.shape[1], sdf.shape[0]], "pad": SPREAD + 1, "glyphs": wide},
        "shade": {"near": [1.2, 0.9], "far": [3.2, 2.0]},
    }
    out = os.path.join(REPO, "public", "data", "garage", name + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    keys = [q for q in plan if q not in ("floors", "rows", "lamps", "signs", "columns", "arrows")]
    text = "{\n" + ",\n".join('"%s":%s' % (q, json.dumps(plan[q], separators=(",", ":"))) for q in keys)
    for q in ("floors", "rows", "lamps", "signs", "columns", "arrows"):       # one thing a line: easy to read, easy to change
        text += ',\n"%s":[\n%s\n]' % (q, ",\n".join(json.dumps(x, separators=(",", ":")) for x in plan[q]))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n}\n")

    print("[pack] %s: picture %d x %d, air %.1f MB raw, plan %.0f KB" % (name, W, H, len(raw) / 1e6, os.path.getsize(out) / 1e3))
    print("[pack] lamps on covered floors: darkest dot %.5f, 1 %% %.5f, middle %.5f, 99 %% %.5f; cut off %.2f %%" % (floor.min(), *np.percentile(floor, [1, 50, 99]), (floor > LAMP_MAX).mean() * 100))
    print("[pack] day cut off: map %.2f %%, air %.2f %%" % ((np.delete(day, levels - 1, 0) > DAY_MAX).mean() * 100, (sky > AIR_DAY_MAX).mean() * 100))


if __name__ == "__main__":
    main()
