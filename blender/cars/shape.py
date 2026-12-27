"""Bakes the normals of the designed surface for the light model: one sheet for half the car, laid out as the surface's
own grid, taken where each triangle really lies. Two half floats a texel: eight bits would move a highlight a centimeter
at a time across a flat panel. n = (left, up, forward); kept as (up, forward) / (1 + left), which bends nothing anywhere.

    node tools/blender.mjs blender/cars/shape.py -- coupe          after pack.mjs -> .tmp/cars/sheet/<car>_shape.bin
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import numpy as np  # noqa: E402
import fleet  # noqa: E402
import kit  # noqa: E402
import show  # noqa: E402
from lib import paths  # noqa: E402
from surface import even  # noqa: E402

W, H = 1024, 384


def raster(prims):
    """Normal and place of the light model at every texel, from its triangles as they lie on the sheet."""
    nor, pos, hit = np.zeros((H, W, 3)), np.zeros((H, W, 3)), np.zeros((H, W), bool)
    for p in prims:
        a = p["uv"][:, 0] - 1
        m = (p["surf"][:, 0] == 0) & (a >= 0) & ((p["surf"][:, 2] == 0) | (a < kit.POLE) | (a > 1 - kit.POLE))      # not the walls of the edges
        place = p["P"] + p["at"]
        for f in p["F"][m[p["F"]].all(1)]:
            t = (p["uv"][f] - [1, 0]) * [W, H] - 0.5
            lo, hi = np.floor(t.min(0)).astype(int) - 1, np.ceil(t.max(0)).astype(int) + 2
            x, y = np.meshgrid(np.arange(max(lo[0], 0), min(hi[0], W)), np.arange(max(lo[1], 0), min(hi[1], H)))
            if not x.size:
                continue
            d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            if abs(d) < 1e-6:                                                       # the walls of the edges have no place of their own
                continue
            u = ((x - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (y - t[0, 1])) / d
            v = ((t[1, 0] - t[0, 0]) * (y - t[0, 1]) - (x - t[0, 0]) * (t[1, 1] - t[0, 1])) / d
            core = (u >= 0) & (v >= 0) & (u + v <= 1)
            k = core & ~hit[y, x]
            if k.any():
                w = np.stack([1 - u - v, u, v], -1)[k]
                nor[y[k], x[k]], pos[y[k], x[k]] = w @ p["N"][f], w @ place[f]
                hit[y[k], x[k]] = True
    return nor / np.maximum(np.linalg.norm(nor, axis=-1, keepdims=True), 1e-9), pos, hit


def spread_out(d, m, rounds=6):
    """Fills the texels beside the panels with their neighbours, for filtering and the smaller copies."""
    for _ in range(rounds):
        s, n = np.zeros_like(d), np.zeros(m.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            k = np.roll(m, (dy, dx), (0, 1))
            s += np.roll(d, (dy, dx), (0, 1)) * k[..., None]
            n += k
        new = ~m & (n > 0)
        d[new] = s[new] / n[new][:, None]
        m = m | new
    return d


def bake(name):
    CAR = fleet.load(name)
    car, _ = show.load(os.path.join(show.ROOT, "public/models/cars/%s.glb" % name))
    n, p, m = raster([q for k in ("body", "door_L") for q in car[k] if not q["pane"]])
    q = np.stack([CAR.L / 2 - p[m][:, 2], p[m][:, 0], p[m][:, 1]], -1)          # car axes
    on = CAR.SKIN.snap(q)
    off = np.linalg.norm(on - q, axis=1)
    t = CAR.SKIN.normal(on)
    true = np.zeros((H, W, 3))
    true[m] = np.stack([t[:, 1], t[:, 2], -t[:, 0]], -1)
    print("[shape] " + name + ": light model off the surface: mean %.2f mm, 99%% below %.2f, worst %.2f" % (1000 * off.mean(), 1000 * np.percentile(off, 99), 1000 * off.max()))
    print("[shape] " + name + ": covered %.0f%%, normals turned by %.2f degrees on average" % (100 * m.mean(), np.degrees(np.arccos(np.clip((true[m] * n[m]).sum(-1), -1, 1))).mean()))
    true = spread_out(true, m, 3)
    # where no paint lies, the surface as the sheet would put it: nothing foreign blends in at an edge
    g = even(CAR.SKIN, 430, 90, 190)[1]
    g = np.stack([g[..., 1], g[..., 2], -g[..., 0]], -1)
    i, j = np.meshgrid((np.arange(W) + 0.5) / W * (g.shape[0] - 1), (np.arange(H) + 0.5) / H * (g.shape[1] - 1))
    i0, j0 = np.minimum(i.astype(int), g.shape[0] - 2), np.minimum(j.astype(int), g.shape[1] - 2)
    f, e = (i - i0)[..., None], (j - j0)[..., None]
    rest = (g[i0, j0] * (1 - f) + g[i0 + 1, j0] * f) * (1 - e) + (g[i0, j0 + 1] * (1 - f) + g[i0 + 1, j0 + 1] * f) * e
    empty = (np.abs(true).sum(-1) < 1e-6)
    true[empty] = rest[empty]
    true /= np.linalg.norm(true, axis=-1, keepdims=True)
    p = true[..., 1:] / (1 + true[..., :1])
    with open(paths.scratch("cars/sheet", name + "_shape.bin"), "wb") as o:
        o.write(np.array([W, H], np.uint32).tobytes())
        while True:
            o.write(p.astype(np.float16).tobytes())
            if max(p.shape[:2]) == 1:
                break
            for axis in (0, 1):                                                          # an odd last row or column is left out, as the card does
                if p.shape[axis] > 1:
                    p = np.moveaxis(p, axis, 0)
                    p = np.moveaxis((p[0:len(p) // 2 * 2:2] + p[1:len(p) // 2 * 2:2]) / 2, 0, axis)


if __name__ == "__main__":
    for name_ in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else fleet.names():
        bake(name_)
