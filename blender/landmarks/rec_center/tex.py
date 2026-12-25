"""Recreation Center textures, all made here with numpy (blender/lib/texgen.py): no photographs, nothing downloaded.

    stone     limestone slabs, 6 courses of 0.86 m in random widths, 12.04 x 5.16 m; carries its own colour
    planks    neutral cladding panels: 10 courses of 0.415 m, 2 panels of 2.44 m; tinted by vertex colours (grey metal, the
              white fold, dark boards when turned by 90 degrees, ribbed siding when scaled down)
    conc      neutral smooth concrete, 6 m; tinted by vertex colours (precast, paving, roof membrane)
    grain     its fine relief, 1.2 m
    inside    the picture of the lit rooms behind the glass, used as colour and as light (stub_interior)
    fittings  8 plain cells: everything that only has a vertex colour; fittings_orm says how rough and metallic each is

    python tex.py     writes the images to textures/ (build.py does it too)
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
from lib import texgen as tg  # noqa: E402  (pure numpy)

OUT = os.path.join(HERE, "textures")
METERS = {"stone": (12.04, 5.16), "planks": (4.88, 4.15), "conc": (6.0, 6.0)}
GRAIN = 1.2
MEAN = 0.86                         # mean linear brightness of the neutral textures: tints are divided by it
STONE_MEAN = (0.660, 0.520, 0.325)  # mean linear colour of the stone picture, for the far model (checked in make_all)
FAR_GLASS = (0.085, 0.140, 0.155)

CELLS = {                           # name: (column, row, roughness, metallic) in a 4 x 2 atlas
    "paint": (0, 0, 0.50, 0.0), "metal": (1, 0, 0.34, 0.9), "glass": (2, 0, 0.06, 0.85), "matte": (3, 0, 0.92, 0.0),
    "satin": (0, 1, 0.38, 0.25), "lens": (1, 1, 0.20, 0.0), "frost": (2, 1, 0.16, 0.12)}


def cell_uv(name):
    x, y = CELLS[name][:2]
    return ((x + 0.5) / 4, 1.0 - (y + 0.5) / 2)


INSIDE = {"floor": (0.0, 0.0), "wall": (0.5, 0.0), "ceiling": (0.0, 0.5), "dark": (0.5, 0.5)}     # lower left corners


def inside_uv(cell, a, b):
    x, y = INSIDE[cell]
    return (x + 0.02 + 0.46 * a, y + 0.02 + 0.46 * b)


def _level(img, mean=MEAN):
    """Scale an sRGB image so its mean linear brightness is `mean`."""
    l = tg.to_linear(np.clip(img, 0, 1))
    return tg.to_srgb(np.clip(l * (mean / l.mean()), 0, 1))


def stone(w=2048, h=1024):
    """Slabs in stacked courses: the joints of one course do not follow the next one."""
    size = (w, h)
    U, V = tg.grid(size)
    W, H = METERS["stone"]
    rng = np.random.default_rng(12)
    course = np.floor(V * 6).astype(int)
    fv = (V * 6 - course) * (H / 6)                       # meters above the lower joint
    pal = np.array([tg.rgb(c) for c in ("#e2cfa6", "#dcc496", "#d6b983", "#e6d6b4", "#d3b684", "#dfc89f", "#d9bf90", "#cfb07c", "#e4d3ad")])
    weight = np.array([3, 3, 2, 3, 0.9, 3, 3, 0.4, 2.5])
    img = np.zeros((h, w, 3))
    height = np.zeros((h, w))
    vein1 = tg.fbm(size, (18, 60), 4, 21) - 0.5
    vein2 = tg.fbm(size, (70, 14), 4, 22) - 0.5
    fine = tg.fbm(size, (300, 130), 2, 23) - 0.5
    blot = tg.fbm(size, (9, 4), 4, 24) - 0.5
    for c in range(6):
        widths, left = [], W
        while left > 1.45:
            x = float(rng.choice([0.34, 0.43, 0.52, 0.61, 0.76, 0.92, 1.05]))
            widths.append(x)
            left -= x
        widths += [left / 2, left / 2] if left > 1.05 else [left]
        rng.shuffle(widths)
        e = np.concatenate([[0], np.cumsum(widths)])
        e[-1] = W
        row = course == c
        X = U * W
        k = np.clip(np.searchsorted(e, X, side="right") - 1, 0, len(widths) - 1)
        base = pal[rng.choice(len(pal), len(widths), p=weight / weight.sum())] * (1 + 0.07 * (rng.random((len(widths), 1)) - 0.5))
        kind = rng.random(len(widths))[k]                 # which way the bedding runs in the slab
        vein = np.where(kind < 0.6, vein1, vein2)
        shift = (rng.random(len(widths)) - 0.5)[k]
        t = 1 + 0.16 * vein + 0.05 * fine + 0.05 * blot + 0.02 * shift
        col = base[k] * t[:, :, None]
        col *= 1 - np.clip(vein * 1.2, 0, 1)[:, :, None] * np.array([0.01, 0.045, 0.10])
        dx = np.minimum(X - e[k], e[k + 1] - X)
        dy = np.minimum(fv, H / 6 - fv)
        d = np.minimum(dx, dy)
        j = 1 - tg.smoothstep(0.0025, 0.0065, d)
        col = col * (1 - j[:, :, None]) + np.array(tg.rgb("#8d7850")) * j[:, :, None]
        img[row] = col[row]
        z = -0.003 * (1 - tg.smoothstep(0.002, 0.008, d)) + 0.0012 * (rng.random(len(widths))[k] - 0.5) * tg.smoothstep(0.004, 0.010, d) + 0.0002 * fine
        height[row] = z[row]
    img = tg.to_srgb(np.clip(tg.to_linear(np.clip(img, 0, 1)) * 0.92, 0, 1))
    return img, tg.normal_map(tg.blur(height, 0.7), METERS["stone"], 1.0)


def planks(size=1024):
    U, V = tg.grid(size)
    W, H = METERS["planks"]
    rng = np.random.default_rng(5)
    course, col = np.floor(V * 10).astype(int), np.floor(U * 2).astype(int)
    fv, fu = (V * 10 - course) * H / 10, (U * 2 - col) * W / 2
    t = rng.random((10, 2))[course, col] - 0.5
    d = np.minimum(np.minimum(fu, W / 2 - fu) * 1.3, np.minimum(fv, H / 10 - fv))
    j = 1 - tg.smoothstep(0.002, 0.008, d)
    soft = tg.fbm(size, (6, 5), 4, 3) - 0.5
    brush = tg.fbm(size, (7, 240), 3, 4) - 0.5
    tone = (1 + 0.045 * t + 0.045 * soft + 0.018 * brush) * (1 - 0.50 * j)
    tone *= 1 - 0.06 * tg.smoothstep(H / 10 - 0.03, H / 10 - 0.004, fv)
    img = _level(np.repeat(tone[:, :, None], 3, 2) * 0.93)
    height = -0.007 * (1 - tg.smoothstep(0.002, 0.012, d)) + 0.0012 * (fv / (H / 10)) * 0 + 0.0006 * soft
    return img, tg.normal_map(tg.blur(height, 0.8), METERS["planks"], 1.0)


def conc(size=1024):
    blot = tg.fbm(size, 3, 5, 101) - 0.5
    fine = tg.fbm(size, 220, 2, 103) - 0.5
    mid = tg.fbm(size, 22, 3, 107) - 0.5
    walk = tg.smoothstep(0.5, 0.8, tg.fbm(size, (4, 5), 4, 127))
    tone = 1.0 + 0.10 * blot + 0.07 * fine + 0.045 * mid - 0.05 * walk
    rgb = tone[:, :, None] * (1.0 - np.clip(0.4 * walk, 0, 1)[:, :, None] * np.array([0.0, 0.012, 0.03]))
    return _level(rgb * 0.9)


def grain(size=512):
    a = tg.fbm(size, 130, 2, 71) - 0.5
    soft = tg.fbm(size, 10, 4, 79) - 0.5
    d1, _, _ = tg.worley(size, 70, 73)
    return tg.normal_map(tg.blur(0.0006 * a - 0.0004 * tg.smoothstep(0.5, 0.2, d1) + 0.0010 * soft, 0.6), GRAIN, 1.0)


def inside(size=512):
    """Four cells of 256 px: floor, back wall with doorways, ceiling with light strips, dark wall under lamps."""
    s = size // 2
    U, V = tg.grid(s)
    img = np.zeros((size, size, 3))

    def put(name, a):
        x, y = INSIDE[name]
        x0, y0 = int(x * size), int((0.5 - y) * size)
        img[y0:y0 + s, x0:x0 + s] = np.clip(a, 0, 1)

    n = tg.fbm(s, 6, 4, 201)[:, :, None] - 0.5
    f = np.array(tg.rgb("#77756e"))[None, None] * (1 + 0.15 * n)
    put("floor", f)
    w = np.array(tg.rgb("#b9b4a8"))[None, None] * (0.80 + 0.25 * V[:, :, None]) * (1 + 0.05 * n)
    for a, b, top, c in ((0.08, 0.14, 0.62, "#5a5b5c"), (0.30, 0.46, 0.70, "#8c9a9b"), (0.62, 0.67, 0.62, "#66625c"), (0.76, 0.94, 0.70, "#8c9a9b")):
        m = ((U > a) & (U < b) & (V < top))[:, :, None]
        w = np.where(m, np.array(tg.rgb(c)) * (0.8 + 0.3 * V[:, :, None]), w)
    for a in (0.2, 0.5, 0.71):
        w = np.where((np.abs(U - a) < 0.010)[:, :, None], np.array(tg.rgb("#cfccc4")), w)
    put("wall", w)
    c = np.array(tg.rgb("#8f8e8a"))[None, None] * (1 + 0.05 * n)
    for k in range(4):
        m = np.abs(V - (k + 0.5) / 4) < 0.022
        m &= (U * 2 % 1.0 > 0.06) & (U * 2 % 1.0 < 0.94)
        c = np.where(m[:, :, None], np.array([1.0, 0.985, 0.94]), c)
    put("ceiling", c)
    d = np.exp(-((U * 3 % 1.0 - 0.5) / 0.23) ** 2) * np.clip(V * 1.1, 0, 1) ** 1.6      # walls of the recess at the main doors, washed by three lamps
    put("dark", np.array(tg.rgb("#4a4a4d"))[None, None] + np.array([0.33, 0.29, 0.22])[None, None] * d[:, :, None])
    return img


def fittings(size=64):
    img = np.ones((size // 2, size, 3))
    orm = np.zeros((size // 2, size, 3))
    orm[:, :, 0], orm[:, :, 1] = 1.0, 0.8
    q = size // 4
    for x, y, rough, metal in CELLS.values():
        orm[y * q:(y + 1) * q, x * q:(x + 1) * q, 1:] = (rough, metal)
    return img, orm


def make_all(folder=OUT):
    """Write every image (only when it changed) and return {name: path}."""
    os.makedirs(folder, exist_ok=True)
    f = lambda n: os.path.join(folder, n + ".png")
    st, stn = stone()
    m = tg.to_linear(st).reshape(-1, 3).mean(0)
    if np.abs(m - np.array(STONE_MEAN)).max() > 0.03:
        print("[tex] STONE_MEAN should be (%.3f, %.3f, %.3f)" % tuple(m))
    pl, pln = planks()
    fi, orm = fittings()
    return {"stone": tg.write_png(f("stone"), st), "stone_normal": tg.write_png(f("stone_normal"), stn[::2, ::2]),
            "planks": tg.write_png(f("planks"), pl), "planks_normal": tg.write_png(f("planks_normal"), pln),
            "conc": tg.write_png(f("conc"), conc()), "grain": tg.write_png(f("grain"), grain()), "inside": tg.write_png(f("inside"), inside()),
            "fittings": tg.write_png(f("fittings"), fi), "fittings_orm": tg.write_png(f("fittings_orm"), orm)}


if __name__ == "__main__":
    import time
    t0 = time.time()
    for k, p in make_all().items():
        print("%-14s %6d KB  %s" % (k, os.path.getsize(p) // 1024, os.path.basename(p)))
    print("%.1f s" % (time.time() - t0))
