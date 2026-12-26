"""The Student Union's south entrance and dining terrace up close: geometry and its unique bake.

    node blender/landmarks/student_union/corner.mjs          does all of it: this file, the light (blender/bake/trace.py),
                                                             this file again, then the GLB and the pictures

    corner.py prepare    parts (corner_parts.py) -> charts, one sample per 2 x 2 texels, the light model without what is replaced
    corner.py finish     light + age -> two pictures of SIZE x SIZE on the second UV set, and the arrays for the GLB

Picture A   R G B  light as src/light reads it (tools/bake/fit.py): occlusion, share of the sky, lamps and lit rooms
            A      0.5 as built, below: dirt, above: rubbed or bleached
Picture B   R G    normal in the picture's own frame (chips, dents, folds), B roughness: 0.5 as the sheet has it,
            A      how much of the surface has come off (paint off steel, skin off concrete)
Everything that ages does so for a reason: water hangs from an edge and runs down, dust lies on what faces up, splash
darkens the foot, edges get knocked, feet scuff door frames, people sit on low walls. No sun and no sky in it."""
import json
import math
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "../../.."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools/bake"))
import corner_parts as C  # noqa: E402
from corner_kit import KINDS  # noqa: E402

BASE, WORK = os.path.join(ROOT, ".tmp/bake/student_union"), os.path.join(ROOT, ".tmp/bake/su_corner")
SIZE, PAD = 2048, 3
cos, sin = math.cos(C.TH), math.sin(C.TH)


def model(p):
    """Building grid (u, v, z) to the model's frame: +X east, +Y up, -Z north, origin at the anchor."""
    p = np.asarray(p, float)
    return np.stack([p[..., 0] * cos - p[..., 1] * sin, p[..., 2], -(p[..., 0] * sin + p[..., 1] * cos)], -1)


def pack(charts):
    """Shelves of charts in one square picture, as large as they fit. -> pixels per meter, x, y, turned."""
    w, h, res = (np.array([c[i] for c in charts], float) for i in (0, 1, 4))
    turn = h > w
    a, b = np.where(turn, h, w) * res, np.where(turn, w, h) * res

    def lay(d):
        x = y = tall = 0
        W, H = np.ceil(a * d).astype(int) + 1 + 2 * PAD, np.ceil(b * d).astype(int) + 1 + 2 * PAD
        at = np.zeros((len(w), 2), int)
        if W.max() > SIZE:
            return None
        for i in np.lexsort((-W, -H)):
            if x + W[i] > SIZE:
                x, y, tall = 0, y + tall, 0
            if y + H[i] > SIZE:
                return None
            at[i] = x, y
            x, tall = x + W[i], max(tall, H[i])
        return at
    lo, hi = 5.0, 400.0
    for _ in range(24):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if lay(mid) is not None else (lo, mid)
    return lo, lay(lo), turn, res


def placed(m, places):
    """A part drawn once per place: positions and normals of every copy."""
    for u, v, z, a in places:
        c, s = math.cos(a), math.sin(a)
        R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])
        yield m["p"] @ R + (u, v, z), m["n"] @ R


def raster(k, parts):
    dens, at, turn, res = pack(k.charts)
    own = np.full((SIZE, SIZE), -1, np.int32)
    names = ("pos", "nrm", "st", "drop", "foot", "scuff", "kind")
    lay = dict(pos=np.zeros((SIZE, SIZE, 3), np.float32), nrm=np.zeros((SIZE, SIZE, 3), np.float32), st=np.zeros((SIZE, SIZE, 2), np.float32), **{n: np.zeros((SIZE, SIZE), np.float32) for n in names[3:]})
    best = np.full((SIZE, SIZE), -9.0, np.float32)
    for name, m in parts.items():
        ch, st = m["ch"], m["st"]
        scale = (dens * res)[ch]
        px = np.where(turn[ch][:, None], st[:, ::-1], st) * scale[:, None] + at[ch] + PAD + 0.5
        m["uv1"] = px / SIZE
        p, n = m["p"], m["n"]
        if name == "parasol":
            p, n = list(placed(m, k.places))[8]
        vals = np.concatenate([p, n, st, m["drop"][:, None], m["foot"][:, None], m["scuff"][:, None], m["kind"][:, None]], 1)
        for t in m["tri"][m["ras"]]:
            q = px[t]
            x0, y0 = np.maximum(np.floor(q.min(0) - 1.5).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(q.max(0) + 1.5).astype(int), SIZE)
            d = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])
            if abs(d) < 1e-9:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            b1 = ((X - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (Y - q[0, 1])) / d
            b2 = ((q[1, 0] - q[0, 0]) * (Y - q[0, 1]) - (X - q[0, 0]) * (q[1, 1] - q[0, 1])) / d
            b = np.stack([1 - b1 - b2, b1, b2], -1)
            side = np.array([np.linalg.norm(q[2] - q[1]), np.linalg.norm(q[0] - q[2]), np.linalg.norm(q[1] - q[0])])
            inn = (b * abs(d) / side).min(-1)              # pixels inside the triangle, negative outside
            take = (inn > -1.2) & (inn > best[y0:y1, x0:x1])
            if not take.any():
                continue
            b = np.clip(b[take], 0, 1)
            b /= b.sum(1, keepdims=True)
            v = b @ vals[t]
            Yi, Xi = Y[take].astype(int), X[take].astype(int)
            best[Yi, Xi] = np.minimum(inn[take], 0)
            own[Yi, Xi] = ch[t[0]]
            lay["pos"][Yi, Xi], lay["nrm"][Yi, Xi], lay["st"][Yi, Xi] = v[:, :3], v[:, 3:6], v[:, 6:8]
            for i, key in enumerate(names[3:]):
                lay[key][Yi, Xi] = v[:, 8 + i]
    lay["nrm"] /= np.maximum(np.linalg.norm(lay["nrm"], axis=-1, keepdims=True), 1e-6)
    # meters to the nearest edge that can be knocked
    edge = np.full((SIZE, SIZE), 9.0, np.float32)
    y, x = np.nonzero(own >= 0)
    c = own[y, x]
    order = np.argsort(c, kind="stable")
    y, x, c = y[order], x[order], c[order]
    cuts = np.searchsorted(c, np.arange(len(k.charts) + 1))
    for i, q in enumerate(k.charts):
        a, b = cuts[i], cuts[i + 1]
        if a == b:
            continue
        s, t = lay["st"][y[a:b], x[a:b]].T
        e = np.full(b - a, 9.0)
        for v in q[2]:
            e = np.minimum(e, abs(s - v))
        for v in q[3]:
            e = np.minimum(e, abs(t - v))
        edge[y[a:b], x[a:b]] = e
    return own, lay, edge, dens * res, turn


def noise(p, seed=0):
    """Smooth 3D noise, 0..1, about 0.5 on average."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        n = (i[..., 0] + dx) * 374761393 + (i[..., 1] + dy) * 668265263 + (i[..., 2] + dz) * 2147483647 + seed * 1274126177
        n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    x, y, z = f[..., 0], f[..., 1], f[..., 2]
    a = lambda dy, dz: h(0, dy, dz) * (1 - x) + h(1, dy, dz) * x
    b = lambda dz: a(0, dz) * (1 - y) + a(1, dz) * y
    return b(0) * (1 - z) + b(1) * z


def fbm(p, seed=0, n=3):
    return sum(noise(p * 2 ** i, seed + i) * .5 ** i for i in range(n)) / sum(.5 ** i for i in range(n))


step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def prepare():
    k, cuts = C.build()
    parts = k.done()
    dark = parts.pop("shade")
    own, lay, edge, dens, turn = raster(k, parts)
    dark["uv1"] = np.zeros((len(dark["p"]), 2))
    print("[corner] %d charts, %d m2, %.0f pixels per meter, %.0f %% of the picture used" % (len(k.charts), sum(c[0] * c[1] for c in k.charts), dens.max(), (own >= 0).mean() * 100))
    # the light model without what is replaced, plus the new parts
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(os.path.join(WORK, "model"))
    read = lambda n, w: np.fromfile(os.path.join(BASE, "model", n), np.float32).reshape(-1, 3, w)
    pos, nrm, uv0 = read("pos.f32", 3), read("nrm.f32", 3), read("uv0.f32", 2)
    with open(os.path.join(BASE, "model/model.json"), encoding="utf-8") as f:
        info = json.load(f)
    u = pos[..., 0] * cos - pos[..., 2] * sin
    v = -pos[..., 0] * sin - pos[..., 2] * cos
    gone = np.zeros(len(pos), bool)
    for a, b, c, d, e, f in cuts:
        gone |= ((u > a) & (u < d) & (v > b) & (v < e) & (pos[..., 1] > c) & (pos[..., 1] < f)).all(1)
    pos[gone] = (0, -60, 0)                                # out of the way, so the numbering stays
    P, N = [], []
    for name, m in parts.items():
        for p, n in (placed(m, k.places) if name == "parasol" else [(m["p"], m["n"])]):
            P.append(model(p)[m["tri"]]); N.append(model(n)[m["tri"]])
    P, N = np.concatenate(P).astype(np.float32), np.concatenate(N).astype(np.float32)
    prim = dict(next(q for q in info["prims"] if q["alpha"] == "OPAQUE"), material="corner", first=len(pos), count=len(P))
    prim.update(coverage=1.0, extras={})
    info["prims"].append(prim)
    np.concatenate([pos, P]).astype(np.float32).tofile(os.path.join(WORK, "model/pos.f32"))
    np.concatenate([nrm, N]).astype(np.float32).tofile(os.path.join(WORK, "model/nrm.f32"))
    np.concatenate([uv0, np.zeros((len(P), 3, 2), np.float32)]).tofile(os.path.join(WORK, "model/uv0.f32"))
    for q in info["prims"]:
        if q.get("emissiveTexture"):
            shutil.copy(os.path.join(BASE, "model", q["emissiveTexture"]), os.path.join(WORK, "model"))
    with open(os.path.join(WORK, "model/model.json"), "w", encoding="utf-8") as f:
        json.dump(info, f)
    shutil.copy(os.path.join(BASE, "scene.npz"), WORK)
    shutil.copy(os.path.join(BASE, "lamps.json"), WORK)
    # one sample for every 2 x 2 texels
    h = SIZE // 2
    q = own.reshape(h, 2, h, 2).transpose(0, 2, 1, 3).reshape(h, h, 4)
    pick = np.argmax(q >= 0, 2)
    y, x = np.nonzero((q >= 0).any(2))
    yy, xx = 2 * y + pick[y, x] // 2, 2 * x + pick[y, x] % 2
    np.savez(os.path.join(WORK, "charts.npz"), s_pos=model(lay["pos"][yy, xx]).astype(np.float32), s_nrm=model(lay["nrm"][yy, xx]).astype(np.float32), at=np.stack([y, x], 1), own=own[yy, xx])
    np.savez(os.path.join(WORK, "texels.npz"), own=own, edge=edge, dens=dens, turn=turn, **lay)
    with open(os.path.join(WORK, "cuts.json"), "w", encoding="utf-8") as f:
        json.dump(dict(cuts=cuts, places=k.places), f)
    parts["shade"] = dark
    np.savez(os.path.join(WORK, "parts.npz"), **{"%s_%s" % (n, key): m[key] for n, m in parts.items() for key in ("p", "n", "uv", "uv1", "col", "kind", "tri")})
    print("[corner] %d samples, %d triangles as drawn, %d of the light model replaced" % (len(yy), len(P), gone.sum()))


def spread(img, own, n):
    """Lets every chart run on a few pixels past its rim, so the filter never reads a neighbor."""
    img, own = img.copy(), own.copy()
    for _ in range(n):
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            o, m = np.roll(own, (dy, dx), (0, 1)), np.roll(img, (dy, dx), (0, 1))
            t = (own < 0) & (o >= 0)
            img[t], own[t] = m[t], o[t]
    return img, own


def finish():
    from fit import layers
    ch, t = np.load(os.path.join(WORK, "charts.npz")), np.load(os.path.join(WORK, "texels.npz"))
    li = np.load(os.path.join(WORK, "light.npz"))
    n = len(ch["own"])
    lit, _, _ = layers(dict(s_nrm=ch["s_nrm"], s_lens=np.zeros(n, bool), s_area=np.ones(n), s_under=np.zeros(n, bool)), li)
    h = SIZE // 2
    L, O = np.zeros((h, h, 4)), np.full((h, h), -1, np.int32)
    y, x = ch["at"].T
    L[y, x] = np.concatenate([np.clip(lit, 0, 1.15), li["near"][:, None] / .985], 1)
    O[y, x] = ch["own"]
    L[y[li["back"] > .55], x[li["back"] > .55]] = (.25, .2, 0, .3)
    for _ in range(2):                                     # calm the noise inside each chart
        a, w = L * 2, np.full((h, h, 1), 2.0)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            same = (np.roll(O, (dy, dx), (0, 1)) == O)[..., None]
            a, w = a + np.roll(L, (dy, dx), (0, 1)) * same, w + same
        L = a / w
    L, O = spread(L, O, 3)
    # up to full size: bilinear among the texels of the same chart
    own = t["own"]
    Y, X = np.mgrid[0:SIZE, 0:SIZE]
    fy, fx = (Y + .5) / 2 - .5, (X + .5) / 2 - .5
    y0, x0 = np.floor(fy).astype(int), np.floor(fx).astype(int)
    acc, w = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 1))
    for dy in (0, 1):
        for dx in (0, 1):
            yy, xx = np.clip(y0 + dy, 0, h - 1), np.clip(x0 + dx, 0, h - 1)
            k = (1 - abs(fy - y0 - dy)) * (1 - abs(fx - x0 - dx)) * (O[yy, xx] == own) + 1e-9 * (O[yy, xx] >= 0)
            acc, w = acc + L[yy, xx] * k[..., None], w + k[..., None]
    light = acc / np.maximum(w, 1e-12)
    near = light[..., 3]

    m = own >= 0
    P, N, st = t["pos"][m].astype(float), t["nrm"][m].astype(float), t["st"][m].astype(float)
    drop, foot, scuff, edge, near = t["drop"][m].astype(float), t["foot"][m].astype(float), t["scuff"][m] > .5, t["edge"][m].astype(float), near[m]
    kind = np.rint(t["kind"][m]).astype(int)
    is_ = lambda *k: np.isin(kind, [KINDS.index(q) for q in k])
    conc, metal, paint, cloth, rubber = is_("precast", "board"), is_("metal", "trim"), is_("paint", "panel"), is_("fabric"), is_("rubber")
    up, wallish = np.clip(N[:, 2], 0, 1), abs(N[:, 2]) < .5
    along = P[:, 0] * N[:, 1] - P[:, 1] * N[:, 0]          # meters along a wall
    dirt, bright, bare, rough, high = (np.zeros(len(P)) for _ in range(5))

    big, mid, fine = fbm(P * 1.1, 3), fbm(P * 5, 7), fbm(P * 24, 11)
    # water: a dark line where drops hang, then runs of different lengths, with clean wall between groups of them
    hangs = wallish & (drop >= 0)
    lane = np.stack([along * 26, P[:, 2] * .8, big * 0 + 3], 1)
    n1, n2, group = noise(lane, 21), noise(lane * [2.7, 1, 1] + 9, 22), noise(np.stack([along * 2.1, along * 0, along * 0], 1), 23)
    length = .05 + 1.1 * (n1 * .7 + n2 * .3) ** 3 * step(.25, .75, group)
    run = np.where(hangs, step(.42, .72, n1 * .6 + n2 * .4) * np.exp(-np.maximum(drop, 0) / length) * (.35 + .65 * step(.2, .7, group)), 0)
    line = np.where(hangs, np.exp(-np.maximum(drop, 0) / .018) * (.4 + .6 * mid), 0)
    dirt += conc * (.62 * run + .28 * line) + paint * (.30 * run + .15 * line)
    # splash and dust at the foot, dirt in corners
    f = np.maximum(foot, 0)
    dirt += np.where(wallish, conc * (.40 * np.exp(-f / (.03 + .06 * mid)) + .12 * np.exp(-f / .40)) + (metal | paint) * .45 * np.exp(-f / (.02 + .05 * mid)), 0)
    corner = np.clip(1 - near / .86, 0, 1)
    dirt += (conc * .40 + metal * .45 + paint * .45 + cloth * .1) * corner * (.45 + .75 * mid)
    # what lies on level tops: a film of dust, drip marks, the odd leaf stain
    leaf = step(.70, .80, noise(P * 9, 31)) * step(.45, .7, mid)
    dirt += conc * up * (.16 * step(.35, .75, big) + .20 * leaf + .10 * step(.5, .8, fine)) + metal * step(.8, 1, up) * .14 * step(.4, .8, mid)
    # edges: concrete chips, paint rubs through, cast corners go pale
    tooth = .55 * fbm(P * 42, 41, 2) + .45 * fbm(P * 120, 43, 2)
    chip = conc * step(.0, .10, tooth - .60 - edge / .025)
    high -= .0025 * chip
    bare += .8 * chip
    rough += .35 * chip
    bright += conc * .30 * np.exp(-edge / .010) * step(.3, .7, mid)
    rub = (paint | metal) * np.exp(-edge / .0035) * step(.52, .74, fbm(P * [17, 17, 9], 47))
    bare += rub * .8 * metal + rub * .35 * paint
    # people: polished and darkened seat edges, black shoe marks near doors, hands on rails
    seat = scuff & conc
    wax = seat * np.exp(-edge / .045) * step(.35, .7, noise(np.stack([along * 1.3 + P[:, 1] * 1.9, P[:, 0] * 1.9, P[:, 2]], 1), 51))
    dirt += .34 * wax
    rough -= .45 * wax
    kick = scuff & wallish & (foot < .42)
    q = np.stack([along * 7, P[:, 2] * 60 + along * 9, along * 0], 1)
    dirt += kick * (.6 * step(.68, .80, noise(q, 53)) * step(.42, .12, foot) * step(.45, .65, noise(q * [.5, .08, 1], 54)))
    rail = is_("metal") & (foot > .75) & (foot < 1.2) & ~scuff
    rough -= rail * .22 * step(-.2, .7, N[:, 2])
    rough += metal * (.10 * (fine - .5) + .18 * (mid - .5)) + paint * .18 * (mid - .5)
    # cloth: bleached on top, grey at the seams and the hem, soft folds
    bright += cloth * up * (.22 + .30 * (big - .5))
    dirt += cloth * (.30 * np.exp(-edge / .012) + .22 * step(.55, .8, mid) * (.4 + .6 * step(.7, 1.3, st[:, 0])) + .12 * leaf)
    high += cloth * (.0025 * fbm(P * [5, 5, 3], 61, 2) + .0045 * np.clip(st[:, 0] / 1.36, 0, 1) ** 2 * np.sin(st[:, 1] * 27 + 5 * fbm(P * 2, 63, 2)) + .00025 * np.sin(st[:, 1] * 900) * np.sin(st[:, 0] * 900))
    dirt += rubber * 0
    bright += rubber * .25 * up
    # joints in the white panels collect a grey rim
    dirt += paint * .22 * np.exp(-edge / .012) * step(.3, .7, mid)
    # cast walls are never quite flat
    high += conc * (.0016 * (fbm(P * 3.1, 71) - .5) + .0009 * (mid - .5))

    H = np.zeros((SIZE, SIZE)); H[m] = high
    d = np.zeros((SIZE, SIZE)); d[m] = t["dens"][own[m]]
    gx, gy = np.zeros_like(H), np.zeros_like(H)
    for axis, g in ((1, gx), (0, gy)):
        a, b = np.roll(H, 1, axis), np.roll(H, -1, axis)
        sa, sb = np.roll(own, 1, axis) == own, np.roll(own, -1, axis) == own
        g[:] = np.where(sa & sb, (b - a) / 2, np.where(sb, b - H, np.where(sa, H - a, 0))) * d
    k = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    put = lambda v, e: (lambda q: (q.__setitem__(m, v), q)[1])(np.full((SIZE, SIZE), float(e)))
    dirt = dirt * np.select([conc > .5, paint > .5], [.4, .25], .6)  # judged in the game: a building that gets cleaned
    A = np.dstack([light[..., :3], put(.5 + .5 * np.clip(bright * .8 * (1 - np.clip(dirt, 0, 1)) - dirt, -1, 1), .5)])
    B = np.dstack([-gx * k * .5 + .5, -gy * k * .5 + .5, put(np.clip(.5 + .5 * rough, 0, 1), .5), put(np.clip(bare, 0, 1), 0)])
    A[~m, :3] = 0
    A, B = spread(A, own, 6)[0], spread(B, own, 6)[0]
    rest = spread(own[..., None].astype(float), own, 6)[1] < 0
    A[rest], B[rest] = (1, 1, 0, .5), (.5, .5, .5, 0)
    for name, img in (("a", A), ("b", B)):
        np.rint(np.clip(img, 0, 1) * 255).astype(np.uint8).tofile(os.path.join(WORK, name + ".rgba"))
    # arrays for the GLB
    q, out = np.load(os.path.join(WORK, "parts.npz")), []
    with open(os.path.join(WORK, "cuts.json"), encoding="utf-8") as f:
        more = json.load(f)
    blob = b""
    for part in ("still", "cast", "parasol", "shade"):
        g = lambda key: q["%s_%s" % (part, key)]
        p, nn = model(g("p")), model(g("n"))
        col = np.concatenate([np.rint(np.clip(g("col"), 0, 1) * 255), g("kind")[:, None]], 1).astype(np.uint8)
        entry = dict(name=part, vertices=len(p), triangles=len(g("tri")))
        for key, a in (("p", p.astype(np.float32)), ("n", nn.astype(np.float32)), ("uv", g("uv").astype(np.float32)), ("uv1", g("uv1").astype(np.float32)), ("col", col), ("tri", g("tri").astype(np.uint32))):
            entry[key] = [len(blob), a.size]
            blob += a.tobytes()
        out.append(entry)
    with open(os.path.join(WORK, "glb.bin"), "wb") as f:
        f.write(blob)
    places = [[*(model(np.array(p[:3])) + (C.AT[0], 0, C.AT[1])).round(4).tolist(), round(p[3], 4)] for p in more["places"]]
    with open(os.path.join(WORK, "glb.json"), "w", encoding="utf-8") as f:
        json.dump(dict(parts=out, cuts=[[round(x, 3) for x in c] for c in more["cuts"]], places=places, size=SIZE, kinds=KINDS), f)
    print("[corner] light %.2f, sky %.2f, dirt %.2f of the concrete" % (light[m][:, 0].mean(), light[m][:, 1].mean(), dirt[conc].mean()))


{"prepare": prepare, "finish": finish}[sys.argv[1]]()
