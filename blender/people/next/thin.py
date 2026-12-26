"""Stage 5, here, no Blender: the four versions of every piece, plus eyes, lashes, cords and hair caps.

    python blender/people/next/thin.py
Reads high/part_*.npz, writes high/lod_<piece>.npz: v, n, uv, w, blink, tri0..tri3 (all versions share one list of vertices).
"""
import json
import os
import shutil
import subprocess

from flat import *

EYE = (820, 820, 200, 200)
LASH = (470, 868, 320, 150)
CORD = (660, 850, 300, 40)
WAKE = .14
EYE_C, EYE_R = np.array([.0303, -.1301, 1.6615]), .01618
EYE_MAX = np.radians(82)
TARGETS = dict(head=(3600, 1500, 420, 90), hands=(2000, 620, 170, 48), hoodie=(2700, 920, 430, 120), hood=(900, 300, 90, 30), jeans=(2000, 760, 300, 130), shoes=(1700, 480, 180, 40),
               socks=(120, 60, 0, 0), bag=(1500, 500, 230, 60))
WEIGHT = dict(head=(.35, 1.2), hands=(.35, 1.2), hoodie=(.30, .8), hood=(.30, .8), jeans=(.30, .8), shoes=(.25, .8), socks=(.1, .2), bag=(.25, .8))


def corners(d, n):
    """One vertex per place and flat place."""
    t, uv = d["tri"].reshape(-1), d["uv"].reshape(-1, 2)
    key = np.concatenate([t[:, None], np.round(uv * 8192).astype(np.int64)], 1)
    first, inv = weld(key)
    k = t[first]
    out = dict(v=d["v"][k].astype(np.float32), n=n[k].astype(np.float32), uv=uv[first].astype(np.float32), w=d["w"][k].astype(np.float32), src=k)
    out["blink"] = d["blink"][k] if "blink" in d else np.zeros_like(out["v"])
    return out, inv.reshape(-1, 3)


def compact(name, o, tris, **more):
    used = np.unique(np.concatenate([t.reshape(-1) for t in tris]))
    new = np.full(len(o["v"]), -1)
    new[used] = np.arange(len(used))
    save("lod_" + name, **{k: o[k][used] for k in ("v", "n", "uv", "w", "blink")}, **{f"tri{i}": new[t].astype(np.int32).reshape(-1, 3) for i, t in enumerate(tris)}, **more)
    print(f"{name:8}", len(used), "vertices", [len(t) for t in tris])


def simple(jobs):
    tmp = os.path.join(TMP, "lods")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    lst = []
    for name, (o, tri, targets, wn, wu) in jobs.items():
        o["v"].astype(np.float32).tofile(f"{tmp}/{name}.pos")
        np.concatenate([o["n"], o["uv"], np.zeros((len(o["v"]), 1))], 1).astype(np.float32).tofile(f"{tmp}/{name}.att")
        tri.astype(np.uint32).tofile(f"{tmp}/{name}.tri")
        np.zeros(len(o["v"]), np.uint8).tofile(f"{tmp}/{name}.lock")
        lst.append(dict(name=name, targets=[t for t in targets if t], weights=[wn] * 3 + [wu] * 2 + [0], prune=2))
    json.dump(lst, open(f"{tmp}/jobs.json", "w"))
    r = subprocess.run(["node", os.path.join(HERE, "lods.mjs"), tmp], cwd=ROOT, capture_output=True, text=True)
    print(r.stdout, r.stderr[-2000:])
    got = {}
    for j in lst:
        t = [np.fromfile(f"{tmp}/{j['name']}.lod{k}", np.uint32).reshape(-1, 3).astype(np.int64) for k in range(len(j["targets"]))]
        got[j["name"]] = t + [np.zeros((0, 3), np.int64)] * (4 - len(t))
    shutil.rmtree(tmp, ignore_errors=True)
    return got


def stubs(name, o, groups):
    """The version for far away: every limb is the hull of a few of its outermost points, so the outline holds with a handful of
    triangles. A hull crosses the pattern pieces, so all of it takes one point of the sheet that has the mean color."""
    from scipy.spatial import ConvexHull
    import cv2
    k = dict(head=0, hands=0, hoodie=1, hood=1, bag=3, shoes=3, hair=3)[name]
    f = os.path.join(HIGH, f"sheet{k}_color.png")
    base, out, tris = len(o["v"]), {q: [o[q]] for q in ("v", "n", "uv", "w", "blink")}, []
    pic = [cv2.imread(os.path.join(HIGH, f"sheet{k}_{q}.png"), cv2.IMREAD_UNCHANGED).astype(float) for q in ("color", "nra")] if os.path.exists(f) else None
    for idx, dirs in groups:
        uv = o["uv"][idx].mean(0)
        if pic is not None:
            x = np.clip((o["uv"][idx] * S).astype(int), 0, S - 1)
            c = np.concatenate([pic[0][x[:, 1], x[:, 0]], pic[1][x[:, 1], x[:, 0]][:, [0, 3]]], 1)      # color, cover, roughness, open sky
            mean = np.median(c, 0) if name == "hair" else c.mean(0)
            if k == 0:          # skin: without painted hair, lips and creases
                lum = c[:, :3].sum(1)
                mean = np.median(c[lum > np.median(lum)], 0)
            uv = (x[np.abs(c - mean).sum(1).argmin()] + .5) / S
        p = o["v"][idx].astype(float)
        lo, size = p.min(0), np.ptp(p, 0)
        q = (p - lo) / size - .5
        i = np.arange(dirs) + .5
        a, b = np.arccos(1 - 2 * i / dirs), np.pi * (1 + 5 ** .5) * i
        d = np.stack([np.cos(b) * np.sin(a), np.sin(b) * np.sin(a), np.cos(a)], 1)
        pick = np.unique((q @ d.T).argmax(0))
        h = ConvexHull(q[pick])
        t = h.simplices.copy()
        m = q[pick]
        flip = (np.cross(m[t[:, 1]] - m[t[:, 0]], m[t[:, 2]] - m[t[:, 0]]) * h.equations[:, :3]).sum(1) < 0
        t[flip] = t[flip][:, ::-1]
        s = idx[pick]
        out["v"].append(o["v"][s]), out["w"].append(o["w"][s]), out["blink"].append(o["blink"][s] * 0)
        out["n"].append(norm(o["n"][s] * .5 + norm((p[pick] - p[pick].mean(0)) / size) * .5).astype(np.float32))
        out["uv"].append(np.tile(uv, (len(s), 1)).astype(np.float32))
        tris.append(t + base)
        base += len(s)
    return {q: np.concatenate(a) for q, a in out.items()}, np.concatenate(tris)


def limbs(name, o):
    """Which vertices belong to which limb, and how many points each hull may have."""
    v, w = o["v"], o["w"]
    of = lambda *names: w[:, [ix(n) for n in names]].sum(1)
    side = lambda n, s: np.flatnonzero(n & (v[:, 0] * s > 0))
    if name == "hoodie":
        up, low = of("upperarm_l", "upperarm_r"), of("lowerarm_l", "lowerarm_r", "hand_l", "hand_r")
        g = [(np.flatnonzero((up + low < .6) & (v[:, 2] < 1.52)), 26)]
        for s in (1, -1):
            g += [(side((up > .15) & (np.abs(v[:, 0]) > .13), s), 14), (side((low > .15), s), 14)]
        return g
    if name in ("hands", "shoes"):
        return [(side(np.ones(len(v), bool), s), 12 if name == "hands" else 16) for s in (1, -1)]
    if name == "head":
        n = of("neck_01", "spine_03") > .5
        return [(np.flatnonzero(~n), 26), (np.flatnonzero((v[:, 2] < 1.60) & (v[:, 1] > -.10)), 14)]
    if name == "bag":       # without the straps
        return [(np.flatnonzero(v[:, 1] > np.percentile(v[:, 1], 35)), 18)]
    return [(np.arange(len(v)), 18)]


def eyes():
    """A cap that looks forward, both eyes on one round picture (the right one mirrored)."""
    vs, ns, uvs, ts = [], [], [], [[], [], [], []]
    base = 0
    for s in (1, -1):
        for lod, (rings_, sect) in enumerate((((.0, .12, .24, .42, .62, .82, 1), 12), ((.0, .30, .62, 1), 10), ((.0, 1), 8))):
            a = np.array(rings_) * EYE_MAX
            v, tr = [[0, -1, 0]], []
            for k in range(1, len(a)):
                p = np.arange(sect) * 2 * np.pi / sect
                v += np.stack([np.sin(a[k]) * np.cos(p), np.full(sect, -np.cos(a[k])), np.sin(a[k]) * np.sin(p)], 1).tolist()
                c0, c1 = 1 + (k - 2) * sect, 1 + (k - 1) * sect
                for i in range(sect):
                    j = (i + 1) % sect
                    tr += [[0, c1 + i, c1 + j]] if k == 1 else [[c0 + i, c1 + i, c1 + j], [c0 + i, c1 + j, c0 + j]]
            v, tr = np.array(v, float), np.array(tr)
            r = np.arccos(np.clip(-v[:, 1], -1, 1)) / EYE_MAX
            q = np.hypot(v[:, 0], v[:, 2])
            uv = np.stack([v[:, 0] * s, -v[:, 2]], 1) / np.maximum(q, 1e-9)[:, None] * r[:, None]
            x = v * EYE_R + EYE_C * [s, 1, 1]
            f = np.cross(v[tr[:, 1]] - v[tr[:, 0]], v[tr[:, 2]] - v[tr[:, 0]])
            bad = (f * v[tr].mean(1)).sum(1) < 0
            tr[bad] = tr[bad][:, ::-1]
            vs.append(x), ns.append(v), uvs.append(fit(uv * .5 + .5, EYE)), ts[lod].append(tr + base)
            base += len(v)
    o = dict(v=np.concatenate(vs).astype(np.float32), n=np.concatenate(ns).astype(np.float32), uv=np.concatenate(uvs).astype(np.float32))
    o["w"] = np.zeros((base, len(NAMES)), np.float32)
    o["w"][:, ix("head")] = 1
    o["blink"] = np.zeros_like(o["v"])
    compact("eyes", o, [np.concatenate(t) if t else np.zeros((0, 3), int) for t in ts])


def lashes():
    v, t, uv = P["eyelashes_v"], P["eyelashes_tri"], P["eyelashes_uv"].copy()
    H = load("part_head")
    d, i = cKDTree(H["v"]).query(v, 6)
    w = 1 / np.maximum(d, 1e-4) ** 2
    w /= w.sum(1, keepdims=True)
    uv[..., 1] = 1 - uv[..., 1]
    side = np.where(v[:, :1] > 0, 1, -1)
    lowr = v[t][..., 2].mean(1) < EYE_C[2] - .003
    print("lower lashes", lowr.sum(), "v", uv[t[lowr]][..., 1].min() if uv.ndim == 2 else uv[lowr][..., 1].min().round(3), uv[lowr][..., 1].max().round(3), "upper", uv[~lowr][..., 1].min().round(3), uv[~lowr][..., 1].max().round(3))
    n = norm(v - EYE_C * [1, 1, 1] * np.concatenate([side, np.ones((len(v), 2))], 1))
    o, tri = corners(dict(v=v, tri=t, uv=fit(uv, LASH), w=np.eye(len(NAMES))[np.full(len(v), ix("head"))], blink=np.einsum("ij,ijk->ik", w, H["blink"][i])), n)
    z = np.zeros((0, 3), int)
    o["v"], o["blink"] = (o["v"] - WAKE * o["blink"]).astype(np.float32), o["blink"] * (1 + WAKE)
    compact("lashes", o, [tri, z, z, z])


def hair():
    d = load("part_hair")
    v, n, tri, w = d["v"], d["n"], d["tri"], d["w"]
    uvv = np.zeros((len(v), 2))
    uvv[tri] = d["uv"]
    c = islands(tri, len(v))
    first = np.flatnonzero(np.r_[True, np.diff(c) != 0])
    size = np.diff(np.r_[first, len(v)])
    # the version for the middle distance: fewer, wider cards with two bends
    r = np.random.default_rng(5)
    segs = size // 2 - 1
    pick = np.concatenate([r.permutation(np.flatnonzero(segs == s))[:m] for s, m in ((3, 90), (5, 90), (6, 76))])
    V, N, U, T = [v], [n], [uvv], []
    base = len(v)
    for k in pick:
        a, m = first[k], size[k]
        rows = [0, (m // 2) // 2, m // 2 - 1]
        i = np.array([[a + 2 * q, a + 2 * q + 1] for q in rows])
        p = v[i].astype(float)
        mid = p.mean(1, keepdims=True)
        V.append((mid + (p - mid) * 1.55).reshape(-1, 3))
        N.append(n[i].reshape(-1, 3)), U.append(uvv[i].reshape(-1, 2))
        T += [[base, base + 1, base + 3], [base, base + 3, base + 2], [base + 2, base + 3, base + 5], [base + 2, base + 5, base + 4]]
        base += 6
    # far away: a closed cap over the scalp, as thick as the hair
    H = load("part_head")
    from hair import side_line, CW, CH, X, Y
    hv = H["v"].astype(float)
    hn = vertex_normals(hv, H["tri"]).astype(float)
    k = cKDTree(v[np.concatenate([np.arange(a, a + m) for a, m in zip(first, size)])].astype(float))
    thick = np.zeros(len(hv))
    s = side_line(hv)
    for i in np.flatnonzero(s > -.004):
        near_ = v[k.query_ball_point(hv[i] + hn[i] * .008, .016)]
        if len(near_):
            thick[i] = np.percentile((near_ - hv[i]) @ hn[i], 90)
    thick = blur(np.clip(thick * 1.12, 0, .036)[:, None], H["tri"], 14)[:, 0] * smooth(-.004, .004, s)
    keep = s[H["tri"]].min(1) > -.004
    used, inv = np.unique(H["tri"][keep], return_inverse=True)
    q = hv[used] + hn[used] * (thick[used, None] + .001)
    cn = norm(norm(q - [0, -.045, hv[:, 2].max() - .105]) * .6 + hn[used] * .4)
    a = np.arctan2(q[:, 0], q[:, 1] + .045)
    # quiet full part of one drawn card
    cu = np.stack([X + CW * (.32 + .36 * (np.sin(a * 2) * .5 + .5)), Y + CH * (.35 + .30 * np.clip((hv[:, 2].max() + .02 - q[:, 2]) / .2, 0, 1))], 1) / S
    cap = dict(v=q.astype(np.float32), n=cn.astype(np.float32), uv=cu)
    t = simple({"cap": (cap, inv.reshape(-1, 3), (230, 56), .2, 0)})["cap"]
    V.append(q), N.append(cn), U.append(cu)
    o = dict(v=np.concatenate(V).astype(np.float32), n=np.concatenate(N).astype(np.float32), uv=np.concatenate(U).astype(np.float32))
    o["w"] = np.zeros((len(o["v"]), len(NAMES)), np.float32)
    o["w"][:, ix("head")] = 1
    o["blink"] = np.zeros_like(o["v"])
    cap_ = np.unique(t[0] + base)
    o, far = stubs("hair", o, [(cap_, 26)])
    compact("hair", o, [tri.astype(int), np.array(T), t[0] + base, far])


def cords(h):
    """The two strings of the hood, lying on the front."""
    V, U, W_, T = [], [], [], []
    tree_ = cKDTree(h["v"])
    base = 0
    for s in (1, -1):
        z = np.linspace(1.452, 1.262 + .012 * s, 11)
        x = s * (.030 + .006 * np.sin(np.linspace(0, 2.2, 11)) + .004 * s * np.linspace(0, 1, 11) ** 2)
        y = np.zeros(11)
        for i in range(11):
            m = (np.abs(h["v"][:, 0] - x[i]) < .008) & (np.abs(h["v"][:, 2] - z[i]) < .008) & (h["v"][:, 1] < 0)
            y[i] = h["v"][m][:, 1].min() if m.any() else np.nan
        y = np.interp(z[::-1], z[::-1][~np.isnan(y[::-1])], y[::-1][~np.isnan(y[::-1])])[::-1]
        y = np.minimum(y, .5 * y + .25 * (np.r_[y[0], y[:-1]] + np.r_[y[1:], y[-1]])) - .0022
        y[0] += .006
        wide = np.r_[np.full(9, .0046), .0052, .0050]
        g = shoe.tube(np.stack([x, y, z], 1), 1, 1, (0, 0, 1, 1), 0, sides=5, up=(0, -1, 0))
        p = g["v"].reshape(11, 6, 3)
        c = p.mean(1, keepdims=True)
        c = np.stack([x, y, z], 1)[:, None]
        p = c + (p - c) * wide[:, None, None]
        uvv = np.zeros((66, 2))
        uvv[g["tri"]] = g["uv"]
        V.append(p.reshape(-1, 3)), U.append(fit(uvv, CORD)), T.append(g["tri"] + base)
        _, i = tree_.query(p.reshape(-1, 3), 12)
        W_.append(h["w"][i].mean(1))
        base += 66
    v, t = np.concatenate(V), np.concatenate(T)
    n = vertex_normals(v, t)
    # outward
    if ((n * (v - np.repeat(v.reshape(-1, 6, 3).mean(1), 6, 0))).sum(1)).mean() < 0:
        t, n = t[:, ::-1], -n
    return dict(v=v.astype(np.float32), n=n, uv=np.concatenate(U).astype(np.float32), w=np.concatenate(W_).astype(np.float32), blink=np.zeros_like(v, np.float32)), t


def main():
    jobs = {}
    for name, targets in TARGETS.items():
        d = load("part_" + name)
        if name == "head":      # eyes a little more open than the body came with
            d["v"], d["blink"] = d["v"] - WAKE * d["blink"], d["blink"] * (1 + WAKE)
        n = d["n0"].astype(float) if "n0" in d else vertex_normals(d["v"].astype(float), d["tri"]).astype(float)
        if name in ("hoodie", "hood", "jeans"):
            n = norm(blur(n, d["tri"], 14))
        o, tri = corners(d, n)
        jobs[name] = (o, tri, targets, *WEIGHT[name])
    # far away the shoulder straps sink into the simpler hoodie: a version of their own, a little further out
    o, tri, targets, wn, wu = jobs["bag"]
    zone = load("part_bag")["zone"]
    y = o["v"][tri][..., 1].mean(1)
    strap = (zone == 5) | ((zone == 6) & (y < .09) & (o["v"][tri][..., 2].mean(1) < 1.22))
    k = len(o["v"])
    far = {q: a.copy() for q, a in o.items()}
    out_ = norm(far["v"] * [1, 1, 0] - [0, -.01, 0]) * [1, 1, 0] + [0, 0, 1] * smooth(1.42, 1.50, far["v"][:, 2])[:, None]
    far["v"] = (far["v"] + norm(out_) * .013).astype(np.float32)
    jobs["straps"] = (far, tri[strap], (110, 60), wn, wu)
    jobs["body"] = (o, tri[~strap & (zone != 6) & (zone != 7)], (170, 60), wn, wu)
    got = simple(jobs)
    s2, b2 = got.pop("straps")[0], got.pop("body")[0]
    got["bag"][2] = np.concatenate([b2, s2 + k])
    jobs["bag"] = ({q: np.concatenate([o[q], far[q]]) for q in o}, tri, targets, wn, wu)
    for name, t in got.items():
        o = jobs[name][0]
        if name == "hoodie":
            c, ct = cords(load("part_hoodie"))
            k = len(o["v"])
            o = {q: np.concatenate([o[q], c[q]]) for q in ("v", "n", "uv", "w", "blink")}
            t[0] = np.concatenate([t[0], ct + k])
        if name in ("head", "hands", "hoodie", "hood", "shoes", "bag"):
            g = limbs(name, {q: o[q][:len(jobs[name][0]["v"])] for q in ("v", "w")})
            o, t[3] = stubs(name, o, g)
        compact(name, o, t)
    eyes()
    lashes()
    hair()


if __name__ == "__main__":
    main()
