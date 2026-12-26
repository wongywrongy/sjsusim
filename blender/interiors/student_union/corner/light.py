"""The light of the corner, worked out once: maps for floors, walls, ceilings and counters, the cells of the light field that
everything else reads, and the shade that chairs and tables throw on themselves. Lamps and daylight in layers of their own.

  python blender/interiors/student_union/build_corner.py --scene      writes .tmp/foodcourt/bake/scene.npz
  node tools/blender.mjs --gpu blender/interiors/student_union/corner/trace.py -- .tmp/foodcourt/bake [--samples 384]
  python blender/interiors/student_union/build_corner.py --light      reads light.npz, writes the maps, the cells and the models"""
import json
import math
import os
import struct
import subprocess

import numpy as np

from ...kit import surfaces as S
from .. import facts as F
from ...kit.interior import PUBLIC, ROOT

WORK = os.path.join(ROOT, ".tmp", "foodcourt", "bake")
SIDE = {"square": 2048, "link": 2048}
PAD = 2                                                     # texels round every chart
SKY_OUT = 0.25                                              # daylight on the outside of the doors, per unit of sky; goes with SEEN_BY_DAY_CLEAR in src/interiors/runtime/visual.ts
HIDDEN = 11                                                 # metres: pieces that vanish nearer than this throw no shade
CELL, CELL_H = 1.0, 0.95                                    # as in src/interiors/light/field.ts
# directions of a probe with their weights: exact for everything a cell can hold
DIRS = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)] + [(x / 3 ** 0.5, y / 3 ** 0.5, z / 3 ** 0.5) for x in (1, -1) for y in (1, -1) for z in (1, -1)])
WEIGHT = np.array([1 / 15] * 6 + [3 / 40] * 8)


def means():
    """Mean linear colour of every surface's picture, times two as in the shader."""
    from PIL import Image
    seen = {}
    for layer in {v[0] for v in S.T.values()}:
        for f in (os.path.join(ROOT, ".tmp", "interiors", "build", "pictures", layer + ".png"), os.path.join(PUBLIC, "models", "interiors", "kit", layer + ".webp")):
            if os.path.exists(f):
                px = np.asarray(Image.open(f).convert("RGB").resize((64, 64), Image.BOX)) / 255.0
                seen[layer] = 2 * np.where(px <= 0.04045, px / 12.92, ((px + 0.055) / 1.055) ** 2.4).mean((0, 1))
                break
    return np.array([seen.get(S.T[n][0], np.ones(3)) for n in S.NAMES])


def soup(b, mean):
    """Triangles (n, 3, 3), colour, whether the piece's own colour goes on top. Lamps' own glass is left out: the light is added."""
    if not b.count:
        return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3), np.float32), np.zeros(0, bool)
    p, i, t = np.concatenate(b.p), np.concatenate(b.i), np.concatenate(b.t).astype(int)
    c = (t[:, :3] / 255.0) ** 2 * mean[t[:, 3] & 127]
    first = i[:, 0]
    glow = np.array([S.T[n][5] for n in S.NAMES])[t[first, 3] & 127]
    keep = glow < 1.5
    return p[i[keep]].astype(np.float32), np.clip(c[first[keep]], 0, 0.85).astype(np.float32), t[first[keep], 3] > 127


# ------------------------------------------------------------------------------------------------------------ charts
def texel(n, w, h, z, floor):
    """Metres per texel by what it is: people look at floors, shadows are sharpest there."""
    if n[2] > 0.9:
        return 0.032 if w * h > 1.0 and abs(z - floor) < 0.15 else 0.045
    if n[2] < -0.9:
        return 0.085
    return 0.055


def charts(b, side, floor):
    """Which parts of a mesh get a place on the map, and where: rows (chart, x, y, columns, rows, turned), size of the whole."""
    glow = np.array([S.T[n][5] for n in S.NAMES])
    pick = []
    for k, (c, p, n, t) in enumerate(zip(b.charts, b.p, b.n, b.t)):
        w, h = c[2], c[3]
        if w * h < 0.09 or min(w, h) < 0.05 or glow[t[0, 3] & 127] >= 1.5:
            continue
        pick.append((k, w, h, texel(n[0], w, h, float(p[0][2]), floor)))
    scale = 1.0
    while True:
        size = np.array([(math.ceil(w / (t * scale)) + 1, math.ceil(h / (t * scale)) + 1) for _, w, h, t in pick])
        turn = size[:, 1] > size[:, 0]
        s = np.where(turn[:, None], size[:, ::-1], size) + 2 * PAD
        order = np.lexsort((np.arange(len(s)), -s[:, 0], -s[:, 1]))
        at, ok = np.zeros((len(s), 2), int), s.max() <= side
        shelves, top = [], 0                                 # [y, height, filled]
        for i in order if ok else ():
            w, h = s[i]
            for q in shelves:
                if h <= q[1] and q[2] + w <= side and q[1] <= 1.6 * h + 8:
                    break
            else:
                q = [top, h, 0]
                top += h
                shelves.append(q)
                if top > side:
                    ok = False
                    break
            at[i] = (q[2], q[0])
            q[2] += w
        if ok:
            break
        scale *= 1.04
    print("  light map %d: %d charts, floor %.1f cm a texel, %d %% used" % (side, len(pick), 3.2 * scale, 100 * (s[:, 0] * s[:, 1]).sum() / side ** 2))
    return [(p[0], *at[i], *size[i], bool(turn[i])) for i, p in enumerate(pick)]


def samples(b, C):
    """Points and normals for every texel of the charts. Returns pos, nrm, place (x, y) on the map; texels off the polygon take their neighbour's."""
    P, N, X, U = [], [], [], []
    for k, x0, y0, nx, ny, turn in C:
        st, p, n, tri = b.st[k], b.p[k], b.n[k], b.i[k] - b.charts[k][0]
        w, h = b.charts[k][2:]
        s = np.linspace(0, w, nx).clip(min(0.02, w / 4), w - min(0.02, w / 4))
        t = np.linspace(0, h, ny).clip(min(0.02, h / 4), h - min(0.02, h / 4))
        pos, nrm, hit = np.zeros((ny, nx, 3)), np.zeros((ny, nx, 3)), np.zeros((ny, nx), bool)
        for a, b_, c in tri:
            A, B, D = st[a], st[b_], st[c]
            det = (B[0] - A[0]) * (D[1] - A[1]) - (D[0] - A[0]) * (B[1] - A[1])
            if abs(det) < 1e-10:
                continue
            lo, hi = np.minimum(np.minimum(A, B), D) - 1e-6, np.maximum(np.maximum(A, B), D) + 1e-6
            i0, i1, j0, j1 = np.searchsorted(s, lo[0]), np.searchsorted(s, hi[0], "right"), np.searchsorted(t, lo[1]), np.searchsorted(t, hi[1], "right")
            if i0 >= i1 or j0 >= j1:
                continue
            S_, T_ = np.meshgrid(s[i0:i1], t[j0:j1])
            v = ((S_ - A[0]) * (D[1] - A[1]) - (D[0] - A[0]) * (T_ - A[1])) / det
            u = ((B[0] - A[0]) * (T_ - A[1]) - (S_ - A[0]) * (B[1] - A[1])) / det
            q = (v >= -1e-5) & (u >= -1e-5) & (u + v <= 1 + 1e-5)
            for out, src in ((pos, p), (nrm, n)):
                block = out[j0:j1, i0:i1]
                block[q] = ((1 - u - v)[..., None] * src[a] + v[..., None] * src[b_] + u[..., None] * src[c])[q]
            hit[j0:j1, i0:i1] |= q
        jj, ii = np.nonzero(hit)
        x, y = (jj, ii) if turn else (ii, jj)
        P.append(pos[hit]), N.append(nrm[hit])
        X.append(np.stack([x0 + PAD + x, y0 + PAD + y], 1))
    P, N, X = np.concatenate(P), np.concatenate(N), np.concatenate(X)
    return P.astype(np.float32), (N / np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]).astype(np.float32), X.astype(np.int32)


def uv1(b, C, side):
    """Second coordinates of all vertices as 16 bit shares of the map; (0, 0) where there is none."""
    out = np.zeros((b.count, 2))
    for k, x0, y0, nx, ny, turn in C:
        a, e, w, h = b.charts[k]
        q = b.st[k] / [w, h] * [nx - 1, ny - 1]
        out[a:e] = (q[:, ::-1] if turn else q) + [x0 + PAD + 0.5, y0 + PAD + 0.5]
    return np.round(out / side * 65535).clip(0, 65535).astype("<u2")


def put_uv1(path, uv):
    """Writes them over the ones mesh.glb made: same vertices in the same order."""
    raw = bytearray(open(path, "rb").read())
    n = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + n])
    prim = next(p for p in doc["meshes"][0]["primitives"] if "TEXCOORD_1" in p["attributes"])
    acc = doc["accessors"][prim["attributes"]["TEXCOORD_1"]]
    if acc["count"] != len(uv):
        raise ValueError("%s has %d vertices, the maps were made for %d: bake again" % (path, acc["count"], len(uv)))
    at = 28 + n + doc["bufferViews"][acc["bufferView"]].get("byteOffset", 0)
    raw[at:at + uv.nbytes] = uv.tobytes()
    open(path, "wb").write(raw)


# ------------------------------------------------------------------------------------------------------------ lamps
def kelvin(k):
    """Colour of a lamp against one of 4000 K (the hall is neutral, the stalls warm), linear, same brightness."""
    def rgb(t):
        t /= 100
        r = 1.0 if t <= 66 else 1.29294 * (t - 60) ** -0.1332
        g = 0.39008 * math.log(t) - 0.63184 if t <= 66 else 1.12989 * (t - 60) ** -0.0755
        b = 1.0 if t >= 66 else 0.0 if t <= 19 else 0.54321 * math.log(t - 10) - 1.19625
        return np.array([max(0.0, min(1.0, x)) ** 2.2 for x in (r, g, b)])
    c = (rgb(k) / rgb(4000)) ** 0.5                         # toned down: eyes adapt, and the pieces lit by the cells have no colour of their own
    return c / (c @ [0.2126, 0.7152, 0.0722])


def lamps(B, items):
    """All lamps as small glowing sheets and tubes: triangles and their radiance, in the light field's units."""
    rows = [(l["kind"], l["p"], l.get("q"), l["lm"], l["k"]) for l in B.lights]
    for name, places in B.props.items():
        for l in items.get(name, {}).get("lights", ()):
            for r in places:
                c, s = math.cos(math.radians(r[3])), math.sin(math.radians(r[3]))
                at = lambda p: [r[0] + p[0] * c - p[1] * s, r[1] + p[0] * s + p[1] * c, r[2] + p[2]] if p else None
                rows.append((l["kind"], at(l["p"]), at(l.get("q")), l["lm"], l["k"]))
    T, R = [], []
    def add(tris, flux, k):
        tris = np.asarray(tris, float)
        area = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1).sum() / 2
        T.append(tris)
        R.append(np.repeat((flux / 185 / (math.pi * area) * kelvin(k))[None], len(tris), 0))
    quad = lambda a, b, c, d: [(a, b, c), (a, c, d)]
    for kind, p, q, lm, k in rows:
        p = np.asarray(p, float)
        if kind == "strip" and q:
            q = np.asarray(q, float)
            d = (q - p) / np.linalg.norm(q - p)
            s = np.cross(d, (0, 0, 1.0))
            s = s / np.linalg.norm(s) if np.linalg.norm(s) > 0.1 else np.array([1.0, 0, 0])
            t = np.cross(s, d)
            ring = [0.02 * (math.cos(a) * s + math.sin(a) * t) for a in np.arange(5) * 2 * math.pi / 5]
            tr = []
            for i in range(5):
                a, b = ring[i], ring[(i + 1) % 5]
                tr += quad(p + a, p + b, q + b, q + a)
            tr = np.array(tr)                                # outward
            mid = (p + q) / 2
            m = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
            off = tr.mean(1) - mid
            off -= (off @ d)[:, None] * d
            flip = (m * off).sum(1) < 0
            tr[flip] = tr[flip][:, ::-1]
            add(tr, lm, k)
        elif kind == "globe":
            r = 0.07
            c = [p + r * np.array(v) for v in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
            add([(c[i], c[(i + 1) % 4], c[4]) for i in range(4)] + [(c[(i + 1) % 4], c[i], c[5]) for i in range(4)], lm, k)
        else:
            a, b = (0.45, 0.2) if kind == "panel" else (0.06, 0.06)
            c = [p + v for v in ((-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0))]
            add(quad(*c) if kind == "up" else quad(*c[::-1]), lm, k)
    return np.concatenate(T).astype(np.float32), np.concatenate(R).astype(np.float32)


def windows(B):
    """Panes that shine into the room as the sky and the ground outside do (trace.py knows how bright by direction)."""
    T, R = [], []
    for w in B.windows:
        n = np.array(w["n"], float)
        flat = math.hypot(n[0], n[1])
        a = np.array([1.0, 0, 0]) if flat < 0.05 else np.array([-n[1] / flat, n[0] / flat, 0])
        b = np.cross(n, a)
        p = np.array(w["p"], float) + 0.08 * n
        c = [p + a * x * w["w"] / 2 + b * y * w["d"] / 2 for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if np.cross(c[1] - c[0], c[2] - c[0]) @ n < 0:
            c = c[::-1]
        T += [(c[0], c[1], c[2]), (c[0], c[2], c[3])]
        R += [w["t"]] * 2
    return np.array(T, np.float32), np.array(R, np.float32)


# ------------------------------------------------------------------------------------------------------------- cells
def cells(B, zone):
    """The same boxes as lightField() makes: lower corner, size of a cell, number of cells."""
    R = [r for r in B.rooms if r["zone"] == zone]
    pts = np.array([q[:2] for r in R for q in r["ring"]], float)
    lo = [*(pts.min(0) - 0.5), min(r["lo"] for r in R) - 0.1]
    hi = [*(pts.max(0) + 0.5), max(r["hi"] for r in R) + 0.1]
    n = [max(2, math.ceil((hi[a] - lo[a]) / (CELL if a < 2 else CELL_H) - 1e-9)) for a in range(3)]
    return np.array(lo), np.array([(hi[a] - lo[a]) / n[a] for a in range(3)]), n


def scene(B, items, meshes, zones):
    """Everything trace.py needs, in the building's grid."""
    os.makedirs(WORK, exist_ok=True)
    mean, out = means(), {}
    st = [soup(m.b["solid"], mean) for m in B.zones.values()]
    out["s_tri"], out["s_col"] = np.concatenate([x[0] for x in st]), np.concatenate([x[1] for x in st])
    names = [n for n in B.props if n in meshes and items[n].get("hide", 99) >= HIDDEN]
    lin = lambda h: [(lambda x: x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4)(int(h[k:k + 2], 16) / 255) for k in (1, 3, 5)]
    at, rows = 0, []
    tri, col, own = [], [], []
    for i, n in enumerate(names):
        a, c, t = soup(meshes[n].b["solid"], mean)
        tri.append(a), col.append(c), own.append(t)
        tints = items[n].get("tints") or ["#ffffff"]
        rows += [(at, at + len(a), *r[:4], *lin(tints[(r[4] if len(r) > 4 else 0) % len(tints)])) for r in B.props[n]]
        at += len(a)
    out.update(k_tri=np.concatenate(tri), k_col=np.concatenate(col), k_own=np.concatenate(own), k_at=np.array(rows, np.float64))
    out["l_tri"], out["l_rad"] = lamps(B, items)
    out["w_tri"], out["w_t"] = windows(B)
    P, N, meta = [], [], {}
    for z in zones:
        b = B.zones[z].b["solid"]
        C = charts(b, SIDE[z], B.h)
        p, n, x = samples(b, C)
        P.append(p), N.append(n)
        out["xy_" + z] = x
        meta[z] = len(p)
    out["pos"], out["nrm"] = np.concatenate(P), np.concatenate(N)
    G = []
    for z in zones:
        lo, size, n = cells(B, z)
        i, j, k = np.meshgrid(*[np.arange(m) for m in n], indexing="ij")
        G.append((np.stack([i, j, k], 3).transpose(2, 1, 0, 3).reshape(-1, 3) + 0.5) * d + lo)
    out["probe"], out["dirs"] = np.concatenate(G).astype(np.float32), DIRS.astype(np.float32)
    # the kit, one piece beside the other, for the shade it throws on itself
    order, vp, vn, vt, row = [], [], [], [], []
    for i, (n, m) in enumerate(sorted(meshes.items())):
        b = m.b["solid"]
        if not b.count:
            continue
        p = np.concatenate(b.p)
        base = np.array([4.0 * (i % 16), 4.0 * (i // 16), 0])
        low = p[:, 2].min()
        order.append((n, b.count, bool(-0.02 < low < 0.03)))
        vp.append(p + base), vn.append(np.concatenate(b.n)), vt.append((p + base)[np.concatenate(b.i)])
        if order[-1][2]:
            row.append(base)
    out.update(a_pos=np.concatenate(vp).astype(np.float32), a_nrm=np.concatenate(vn).astype(np.float32), a_tri=np.concatenate(vt).astype(np.float32), a_floor=np.array(row, np.float32))
    np.savez(os.path.join(WORK, "scene.npz"), **out)
    json.dump(dict(points=meta, kit=order), open(os.path.join(WORK, "scene.json"), "w"))
    print("  scene: %d triangles, %d pieces, %d lamps' triangles, %d points, %d cells, %d kit vertices" % (len(out["s_tri"]), len(rows), len(out["l_tri"]), len(out["pos"]), len(out["probe"]), len(out["a_pos"])))


# ------------------------------------------------------------------------------------------------------------ results
def spread(img, have, turns=6):
    """Fills texels without light from their neighbours."""
    img, have = img.copy(), have.copy()
    for _ in range(turns):
        s, n = np.zeros_like(img), np.zeros(have.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            h = np.roll(have, (dy, dx), (0, 1))
            s += np.roll(img, (dy, dx), (0, 1)) * h[..., None]
            n += h
        new = ~have & (n > 0)
        img[new] = s[new] / n[new][:, None]
        have |= new
    return img


def calm(img, chart, rounds=4):
    """Takes the grain out: neighbours of the same chart count as far as they are as bright and as deep in a corner (wider each round)."""
    for r in range(rounds):
        k = 2 ** r
        grey = img[..., :3].mean(2)
        s, n = img * 4, np.full(chart.shape, 4.0, np.float32)
        for dy, dx, w in ((0, 1, 2), (0, -1, 2), (1, 0, 2), (-1, 0, 2), (1, 1, 1), (1, -1, 1), (-1, 1, 1), (-1, -1, 1)):
            q = np.roll(img, (dy * k, dx * k), (0, 1))
            same = (np.roll(chart, (dy * k, dx * k), (0, 1)) == chart) & (chart >= 0)
            g = q[..., :3].mean(2)
            h = w * same * np.exp(-((g - grey) / (0.22 / (1 + r) * (g + grey) + 1e-4)) ** 2 - ((q[..., 4] - img[..., 4]) / 0.06) ** 2)
            s = s + q * h[..., None]
            n = n + h
        img = (s / n[..., None]).astype(np.float32)
    return img


def ground(pos, near):
    """How deep the floor is shaded by what stands on it (its close shade, made stronger than measured) and how worn it is:
    lanes where everybody walks, dull patches where they wait. Returns (n, 3) factors."""
    from . import layout
    u, v = pos[:, 0], pos[:, 1]
    rng = np.random.default_rng(31)
    noise = np.zeros(len(u))
    for size, amp in ((5.0, 0.5), (1.9, 0.3), (0.7, 0.2)):   # smooth noise on a lattice
        g = rng.random((96, 96))
        x, y = np.mod(u / size, 95), np.mod(v / size, 95)
        i, j = x.astype(int), y.astype(int)
        s, t = x - i, y - j
        s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)
        noise += amp * ((g[i, j] * (1 - s) + g[i + 1, j] * s) * (1 - t) + (g[i, j + 1] * (1 - s) + g[i + 1, j + 1] * s) * t)
    band = lambda x, c, w: np.exp(-((x - c) / w) ** 2)
    wear = np.zeros(len(u))
    hall = (v < 20.3) & (u < -26)
    for a, b in layout.AISLES:
        wear = np.maximum(wear, band(u, (a + b) / 2 + 0.35 * np.sin(v * 0.35), 0.75) * hall * (v < 12))
    for c, w, k in ((0.9, 0.55, 0.9), (11.0, 0.8, 1.0), (14.6, 1.5, 0.55), (18.9, 0.85, 1.25)):      # across; the last one along the counters
        wear = np.maximum(wear, k * band(v, c + 0.25 * np.sin(u * 0.4), w) * hall)
    wear = np.maximum(wear, 0.8 * band(np.hypot(u + 23.0, (v + 1.0) * 0.6), 0, 2.6))                 # foot of the steps
    wear = np.clip(wear * (0.35 + 1.3 * noise), 0, 1.4)
    dull = 1 - 0.34 * wear - 0.16 * (noise - 0.5)
    deep = 0.08 + 0.92 * np.clip(near, 0, 1) ** 2.4
    return (dull * deep)[:, None] * (1 - np.array([0.0, 0.018, 0.055]) * np.clip(wear, 0, 1)[:, None])


def half(a):
    return np.asarray(a, np.float16).view(np.uint16)


def write(B, zones, slug):
    """Maps and cells into the game's folder. Returns the `light` entry of the building's file."""
    from matplotlib.path import Path
    from PIL import Image
    r = np.load(os.path.join(WORK, "light.npz"))
    s = np.load(os.path.join(WORK, "scene.npz"))
    meta = json.load(open(os.path.join(WORK, "scene.json")))
    folder = "models/interiors/%s" % slug
    raw = os.path.join(WORK, "maps")
    os.makedirs(raw, exist_ok=True)
    out, at, jobs = dict(probes="data/interiors/%s_light.bin" % slug, cells=[], zones={}), 0, []
    for z in zones:
        n, side = meta["points"][z], SIDE[z]
        xy, q = s["xy_" + z], slice(at, at + n)
        at += n
        img, have = np.zeros((side, side, 5), np.float32), np.zeros((side, side), bool)
        good = r["back"][q] < 0.5
        x = xy[good]
        img[x[:, 1], x[:, 0]] = np.concatenate([r["lamps"][q], r["day"][q][:, None], r["near"][q][:, None]], 1)[good]
        have[x[:, 1], x[:, 0]] = True
        chart = np.full((side, side), -1, np.int32)
        for i, (_, x0, y0, nx, ny, turn) in enumerate(charts(B.zones[z].b["solid"], side, B.h)):
            chart[y0:y0 + (nx if turn else ny) + 2 * PAD, x0:x0 + (ny if turn else nx) + 2 * PAD] = i
        img = calm(img, np.where(have, chart, -1))
        k = np.repeat(0.5 + 0.5 * img[..., 4:], 4, 2)        # corners a little deeper than measured
        pos, nrm = s["pos"][q][good], s["nrm"][q][good]
        low = (nrm[:, 2] > 0.9) & (abs(pos[:, 2] - (F.SQUARE if z == "square" else F.GROUND)) < 0.06)
        f = ground(pos[low], img[x[low, 1], x[low, 0], 4])
        k[x[low, 1], x[low, 0]] = np.concatenate([f, f.mean(1, keepdims=True)], 1)
        img[..., :4] *= k
        img[x[low, 1], x[low, 0], 4] **= 2                    # the floor mirrors less under there, too
        img = spread(img, have)
        scale = [float(np.quantile(r["lamps"][q][good], 0.999)), float(np.quantile(r["day"][q][good], 0.9995))]
        enc = lambda a: (np.sqrt(np.clip(a, 0, 1)) * 255 + 0.5).astype(np.uint8)
        A = enc(img[..., :3] / scale[0])
        D = np.stack([enc(img[..., 3] / scale[1]), (np.clip(img[..., 4], 0, 1) * 255 + 0.5).astype(np.uint8), np.zeros((side, side), np.uint8)], 2)
        for name, a in (("lamps", A), ("day", D)):
            f = os.path.join(raw, "%s_%s.png" % (z, name))
            Image.fromarray(a).save(f)
            jobs += [f, os.path.join(PUBLIC, folder, "light_%s_%s.ktx2" % (z, name))]
        out["zones"][z] = dict(lamps="%s/light_%s_lamps.ktx2" % (folder, z), day="%s/light_%s_day.ktx2" % (folder, z), scale=[round(v, 4) for v in scale])
        print("  %s: lamps mean %.2f max %.2f, day mean %.3f max %.3f, buried %.1f %%" % (z, r["lamps"][q][good].mean(), scale[0], r["day"][q][good].mean(), scale[1], 100 * (~good).mean()))
    subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "maps.mjs"), *jobs], check=True, cwd=ROOT)
    # cells: light vector and total out of fourteen directions
    k, blob, at = len(DIRS), [], 0
    for z in zones:
        lo, size, n = cells(B, z)
        m = n[0] * n[1] * n[2]
        i, j = np.meshgrid(np.arange(n[0]), np.arange(n[1]))
        air = ~Path(B.outline).contains_points(np.stack([lo[0] + (i + 0.5) * size[0], lo[1] + (j + 0.5) * size[1]], 2).reshape(-1, 2)).reshape(n[1], n[0])      # outdoors
        out["cells"].append(dict(zone=z, n=n))
        good = (r["p_back"][at:at + m] < 0.35) & ~np.tile(air.ravel(), n[2])
        for layer in ("p_lamps", "p_day"):
            e = r[layer][at:at + m]                          # (cells, directions)
            total = 4 * (e @ WEIGHT)
            vec = 3 * np.einsum("cd,d,dx->cx", e, WEIGHT, DIRS) * 2
            f = np.concatenate([vec, total[:, None]], 1)
            g = np.where(good[:, None], f, 0).reshape(n[2], n[1], n[0], 4)
            have = good.reshape(n[2], n[1], n[0]).copy()
            for _ in range(4):                               # cells in walls take what their neighbours have
                a, c = np.zeros_like(g), np.zeros(have.shape)
                for ax in (2, 1, 0):
                    for d in (1, -1):
                        h = np.roll(have, d, ax)
                        edge = [slice(None)] * 3
                        edge[ax] = 0 if d == 1 else -1
                        h[tuple(edge)] = False
                        a += np.roll(g, d, ax) * h[..., None]
                        c += h
                new = ~have & (c > 0)
                g[new] = a[new] / c[new][:, None]
                have |= new
            # Nothing was traced outdoors. The lamps keep the game's own numbers there; the day is the sky as a wall under the
            # terrace's roof gets it, from in front and a little above: the outer side of the doors' frames reads this.
            g[:, air] = np.nan
            if layer == "p_day":
                front = np.where(np.arange(n[1]) + 0.5 < n[1] / 2, -1.0, 1.0)
                sky = np.zeros((n[2], n[1], n[0], 4))
                sky[..., 1], sky[..., 2], sky[..., 3] = 0.55 * front[None, :, None], 0.30, 1.0
                g[:, air] = SKY_OUT * sky[:, air]
            blob.append(half(g.reshape(-1, 4)))
        at += m
        print("  %s: %d cells, %.0f %% in walls" % (z, m, 100 * (~good).mean()))
    with open(os.path.join(PUBLIC, out["probes"]), "wb") as f:
        f.write(np.concatenate(blob).astype("<u2").tobytes())
    return out


def shade_kit(meshes):
    """Multiplies the kit's colours by the shade its pieces throw on themselves and get from the floor below."""
    r = np.load(os.path.join(WORK, "light.npz"))["ao"]
    at = 0
    for n, count, _ in json.load(open(os.path.join(WORK, "scene.json")))["kit"]:
        if n not in meshes:                                  # the shared kit stays as it is
            at += count
            continue
        b = meshes[n].b["solid"]
        if b.count != count:
            raise ValueError("%s has changed: bake again" % n)
        k = np.clip(r[at:at + count], 0, 1)
        at += count
        k = np.sqrt(0.30 + 0.70 * k ** 0.9)                  # the colour is stored as a square root
        i = 0
        for j, t in enumerate(b.t):
            t = np.array(t)
            t[:, :3] = np.clip(np.round(t[:, :3] * k[i:i + len(t), None]), 0, 255)
            b.t[j] = t
            i += len(t)
