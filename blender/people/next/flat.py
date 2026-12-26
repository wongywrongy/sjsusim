"""Stage 4, here, no Blender: flat patterns of the clothes, everything placed on four shared sheets, bone weights.

    python blender/people/next/flat.py
Writes high/part_<piece>.npz: v, n, tri, uv (sheet 0..1, y down), w (bones), kind and sheet per piece, v0.
Sheets of 1024: 0 skin (head, hand, eye, lashes), 1 hoodie and hood, 2 jeans, 3 shoes, bag, hair.
"""
import json
import sys

import numpy as np
from scipy.spatial import cKDTree

import shoe
from geom import *

S = 1024
HEAD = (4, 4, 1016)                      # x, y, width in pixels
HAND = (4, 700)

SHOES, BAG, HAIR = (4, 4, 1016, 300), (4, 312, 560, 708), (572, 312, 448, 708)

P = load("posed_student")
J = json.loads(str(P["joints"]))
NAMES = [j["name"] for j in J]
ix = NAMES.index
W = P["weights"]
body = np.unique(P["body_quads"])
tree = cKDTree(P["v"][body])


def near(p, k=6):
    d, i = tree.query(p, k)
    w = 1 / np.maximum(d, 1e-4) ** 2
    w /= w.sum(1, keepdims=True)
    return np.einsum("ij,ijk->ik", w, W[body][i])


def blur(x, tri, rounds, lam=0.6, fixed=None):
    n = len(x)
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    A = sp.coo_matrix((np.ones(len(e) * 2), (np.concatenate([e[:, 0], e[:, 1]]), np.concatenate([e[:, 1], e[:, 0]]))), (n, n)).tocsr()
    A.data[:] = 1
    D = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1))
    A = D @ A
    for _ in range(rounds):
        y = x + lam * (A @ x - x)
        if fixed is not None:
            y[fixed] = x[fixed]
        x = y
    return x


def give(w, a, b):
    """What bones `a` carry goes to bone `b`."""
    for s in "lr":
        for n in a:
            if n + "_" + s in NAMES:
                w[:, ix(b + "_" + s)] += w[:, ix(n + "_" + s)]
                w[:, ix(n + "_" + s)] = 0
    return w


FINGERS = [f"{f}_0{k}" for f in ("index", "middle", "ring", "pinky", "thumb") for k in (1, 2, 3)]


def charts(v, tri, zone, flips):
    """Every pattern piece laid flat at its real size: per corner place, meters."""
    uv = np.zeros((len(tri), 3, 2))
    for z in np.unique(zone):
        m = zone == z
        t = tri[m]
        used, inv = np.unique(t, return_inverse=True)
        t = inv.reshape(-1, 3)
        c = islands(t, len(used))
        big = np.bincount(c).argmax()
        x = v[used]
        s = flips[int(z)]
        u0 = np.stack([x[:, 0] * s, -x[:, 2]], 1)
        u = u0.copy()
        for k in np.unique(c):
            sel = np.flatnonzero(c == k)
            ren = np.full(len(used), -1)
            ren[sel] = np.arange(len(sel))
            tk = ren[t[ren[t[:, 0]] >= 0]]
            if len(sel) < 12:
                u[sel] = u0[sel]
                continue
            r, _ = flatten(x[sel], tk, u0[sel] - u0[sel].mean(0), np.ones(len(tk)), 160)
            u[sel] = r + (0 if k == big else u0[sel].mean(0))
            if k == big:
                a = signed(r, tk)
                print("  zone", z, "tris", len(tk), "folded", int((a * np.sign(np.median(a)) <= 0).sum()), "size", np.ptp(r, 0).round(3), "stretch", np.percentile(np.abs(a) / np.maximum(np.linalg.norm(np.cross(x[sel][tk[:, 1]] - x[sel][tk[:, 0]], x[sel][tk[:, 2]] - x[sel][tk[:, 0]]), axis=1) / 2, 1e-12), [2, 98]).round(2))
        uv[m] = u[t]
    return uv


def shelves(boxes, scale, pad=7):
    """Rows of boxes (w, h in meters) in a square sheet. Returns places in pixels or None."""
    order = sorted(range(len(boxes)), key=lambda i: -boxes[i][1])
    rows, out = [], {}
    for i in order:
        w, h = boxes[i][0] * scale + 2 * pad, boxes[i][1] * scale + 2 * pad
        for r in rows:
            if r[2] + w <= S and h <= r[1] + 1:
                out[i] = (r[2] + pad, r[0] + pad)
                r[2] += w
                break
        else:
            y = sum(r[1] for r in rows)
            if y + h > S or w > S:
                return None
            rows.append([y, h, w])
            out[i] = (pad, y + pad)
    return out


def pack(uvs, zones):
    keys = [(k, z) for k, zz in enumerate(zones) for z in np.unique(zz)]
    lo = {q: uvs[q[0]][zones[q[0]] == q[1]].reshape(-1, 2).min(0) for q in keys}
    hi = {q: uvs[q[0]][zones[q[0]] == q[1]].reshape(-1, 2).max(0) for q in keys}
    # wide pieces lie on their side if that is lower
    scale = 1600.0
    while True:
        got = shelves([hi[q] - lo[q] for q in keys], scale)
        if got:
            break
        scale *= 0.985
    for i, q in enumerate(keys):
        m = zones[q[0]] == q[1]
        uvs[q[0]][m] = (uvs[q[0]][m] - lo[q]) * scale + got[i]
    print("  scale", round(scale / 1000, 3), "pixels per mm")
    return [u / S for u in uvs], scale


def fit(uv, rect):
    x, y, w, h = rect
    return (uv * [w, h] + [x, y]) / S


def outward(v, tri, group, inside=()):
    """Turns the triangles of every connected piece so that they face away from its middle."""
    first, inv = weld(np.round(v * 20000))
    comp = islands(np.concatenate([inv[tri]]), len(first))[inv[tri[:, 0]]]
    out = tri.copy()
    for k in np.unique(comp * 100 + group):
        m = comp * 100 + group == k
        a, b, c = [v[tri[m][:, i]] for i in range(3)]
        n = np.cross(b - a, c - a)
        mid = (a + b + c) / 3
        s = (n * (mid - mid.mean(0))).sum()
        if group[m][0] in inside:
            s = -s
        if group[m][0] == 4:
            s = n[:, 2].sum()
        if group[m][0] == 99:       # an open dish on the back
            s = n[:, 1].sum()
        if s < 0:
            out[m] = out[m][:, ::-1]
    return out


def part(name, v, tri, uv, w, sheet, **k):
    n = vertex_normals(v, tri)
    save("part_" + name, v=v.astype(np.float32), n=n, tri=tri.astype(np.int32), uv=uv.astype(np.float32), w=w.astype(np.float32), sheet=sheet, **k)
    print(name, len(v), len(tri), "sheet", sheet, "uv", uv.reshape(-1, 2).min(0).round(3), uv.reshape(-1, 2).max(0).round(3))


def cuffs(v, v0):
    """The cuffs close round the wrist: they end 1.5 cm before the joint, a few mm off the skin, and turn with the forearm only."""
    lo = load("skin_low")
    hv, ht = lo["hand_v"].astype(float), lo["hand_tri"].astype(int)
    e = np.sort(np.concatenate([ht[:, [0, 1]], ht[:, [1, 2]], ht[:, [2, 0]]]), 1)
    ue, cnt = np.unique(e, axis=0, return_counts=True)
    rim = np.unique(ue[cnt == 1])
    at = {j["name"]: np.array(j["head"]) for j in J}
    for sd, sg in (("l", 1), ("r", -1)):
        h, el = at["hand_" + sd], at["lowerarm_" + sd]
        ax = norm(h - el)
        a = norm(np.cross(ax, [0, 1.0, 0]))
        b = np.cross(ax, a)
        q = hv[rim][hv[rim][:, 0] * sg > 0]
        c = q.mean(0)
        c = c - ax * ((c - h) @ ax)
        skin_ = np.hypot((q - c) @ a, (q - c) @ b)
        ang = np.arctan2((q - c) @ b, (q - c) @ a)
        o = np.argsort(ang)
        ang, skin_ = np.r_[ang[o] - 2 * np.pi, ang[o], ang[o] + 2 * np.pi], np.tile(skin_[o], 3)
        s0 = (v0 - h) @ ax
        s = (v - h) @ ax
        arm = (v0[:, 0] * sg > .15) & (s0 > -.13) & (np.linalg.norm(v0 - h - s0[:, None] * ax, axis=1) < .11)
        i = np.flatnonzero(arm)
        end = np.percentile(s[i], 99.5)
        x = s[i] - end                       # 0 at the edge, up the arm it is negative
        r = v[i] - h - s[i][:, None] * ax
        cen = c - h
        r = r - cen
        rad = np.hypot(r @ a, r @ b)
        th = np.arctan2(r @ b, r @ a)
        want = np.interp(th, ang, skin_) + np.interp(x, [-.075, -.055, -.02, 0], [.017, .0085, .0045, .0035])
        k = smooth(-.095, -.055, x)
        # folds of the sleeve run out into the cuff, the cuff itself is even
        new = rad * (1 - k) + want * k
        dirn = r / np.maximum(rad, 1e-6)[:, None]
        v[i] = h + cen + (s[i] - (end + .015) * smooth(-.10, 0, x))[:, None] * ax + dirn * new[:, None]
        print("cuff", sd, len(i), "end was", end.round(3), "radius", rad[x > -.01].min().round(3), rad[x > -.01].max().round(3), "skin", skin_.min().round(3), skin_.max().round(3))
    return v


def hoodie():
    d, h = load("cloth_hoodie"), load("cloth_hood")
    zone = d["zone"]
    uv = charts(d["rest"], d["tri"], zone, {0: 1, 1: -1, 2: 1, 3: -1, 4: 1, 5: -1})
    # hood: its own grid. Around the neck, and along the section; real lengths from the shape it was made in
    N, M = 120, 34
    a, y = h["v0"][:, 0], h["v0"][:, 1]
    t = h["tri"]
    at, yt = a[t], y[t]
    at = np.where(at - at.min(1, keepdims=True) > np.pi, at - 2 * np.pi, at)
    # corners behind the seam at the back: on the side of the triangle
    hu = np.stack([(at + np.pi) / (2 * np.pi) * 0.80, yt * 0.30], -1)
    (uv, hu), scale = pack([uv, hu], [zone, np.zeros(len(t), int)])
    w = give(give(near(d["v0"]), FINGERS + ["hand"], "lowerarm"), ["thigh", "calf"], "thigh")
    # the hem goes where the trousers under it go
    low = smooth(1.02, .94, d["v0"][:, 2]) * (w[:, [i for i, n in enumerate(NAMES) if "arm" in n]].sum(1) < .4)
    j = load("cloth_jeans")
    jw = blur(give(near(j["v0"]), ["foot", "ball"], "calf"), j["tri"], 40)
    pel = jw[cKDTree(j["v"]).query(d["v"], 6)[1]].mean(1)
    w = w * (1 - low[:, None]) + pel * low[:, None]
    # the head does not pull on the collar
    w[:, ix("spine_03")] += w[:, ix("head")] + .6 * w[:, ix("neck_01")]
    w[:, ix("head")] = 0
    w[:, ix("neck_01")] *= .4
    w = blur(w, d["tri"], 40)
    d["v"] = cuffs(d["v"].astype(float), d["v0"])
    low_ = (d["v0"][:, 2] < .975) & (w[:, [i for i, n in enumerate(NAMES) if "arm" in n]].sum(1) < .3)
    nn = vertex_normals(d["v"], d["tri"])
    d["v"] = d["v"] + nn * (.006 * low_ * smooth(.975, .93, d["v0"][:, 2]))[:, None]
    part("hoodie", d["v"], d["tri"], uv, w, 1, zone=zone, v0=d["v0"], scale=scale)
    k = cKDTree(d["v"])
    _, i = k.query(h["v"], 8)
    hw = w[i].mean(1)
    fix = np.zeros(len(NAMES))
    fix[ix("spine_03")], fix[ix("neck_01")] = .72, .28
    s = np.clip(np.sin(np.pi * np.clip(y, 0, 1)) * 1.4, 0, 1)[:, None]
    hw = blur(hw * (1 - s) + fix * s, t, 12)
    part("hood", h["v"], t, hu, hw, 1, zone=np.zeros(len(t), int), v0=h["v0"], scale=scale)


def jeans():
    d = load("cloth_jeans")
    zone = d["zone"]
    uv = charts(d["rest"], d["tri"], zone, {0: 1, 1: 1, 2: -1, 3: -1})
    (uv,), scale = pack([uv], [zone])
    # nothing of the shoe looks through
    from scipy.spatial import ConvexHull
    r = load("shoes_rough")["v"].astype(float)
    v = d["v"].astype(float)
    for k in (r[:, 0] > 0, r[:, 0] < 0):
        eq = ConvexHull(r[k]).equations
        for _ in range(4):
            q = np.flatnonzero((v[:, 2] < .13) & (v[:, 0] * r[k][0, 0] > 0))
            h = v[q] @ eq[:, :3].T + eq[:, 3]
            i = h.argmax(1)
            deep = np.maximum(.0045 - h[np.arange(len(q)), i], 0)
            v[q] += eq[i, :3] * [1, 1, .3] * deep[:, None]
    # under the hoodie they lie closer, so that nothing shows through its hem
    v -= vertex_normals(v, d["tri"]) * (.011 * smooth(.890, .915, v[:, 2]))[:, None]
    d["v"] = v
    w = give(near(d["v0"]), ["foot", "ball"], "calf")
    w = blur(w, d["tri"], 40)
    part("jeans", d["v"], d["tri"], uv, w, 2, zone=zone, v0=d["v0"], scale=scale)


def shoes():
    s = shoe.shoe(120, 22)
    v, t = shoe.pair(s, J)
    n = len(s["v"])
    w = np.concatenate([shoe.weights(s["v"], NAMES, a) for a in "lr"])
    z = np.concatenate([s["zone"]] * 2)
    uvv = np.zeros((len(v), 2))
    uvv[t] = np.concatenate([s["uv"][:, ::-1], s["uv"]])
    t = outward(v, t, z, (3,))
    uv = fit(uvv[t], SHOES)
    part("shoes", v, t, uv, w, 3, zone=z, v0=np.concatenate([s["v"]] * 2), first=len(s["tri"]))
    # ankles in socks: what shows when the trousers ride up
    q = P["body_quads"]
    z = P["v"][q][..., 2]
    leg = W[q][..., [ix("calf_l"), ix("calf_r"), ix("foot_l"), ix("foot_r")]].sum(-1).mean(1) > .5
    m = leg & (z.mean(1) > .045) & (z.mean(1) < .30)
    used, inv = np.unique(q[m], return_inverse=True)
    t, _ = split(inv.reshape(-1, 4))
    v = P["v"][used]
    c = np.where(v[:, :1] > 0, 1, -1) * [[.112, 0]]
    x = v[:, :2] - c
    a = np.arctan2(x[:, 0] * np.sign(v[:, 0]), -x[:, 1])
    at = a[t]
    at = np.where(at - at.min(1, keepdims=True) > np.pi, at - 2 * np.pi, at)
    # they share the knit of the tongue lining: a small patch in the shoes' part
    uv = fit(np.stack([.32 + .30 * np.clip(at / (2 * np.pi) + .5, 0, 1), .88 + .08 * np.clip((v[:, 2][t] - .04) / .27, 0, 1)], -1), SHOES)
    nrm = vertex_normals(v, t)
    part("socks", v + nrm * .0015, t, uv, W[used], 3, zone=np.full(len(t), 9), v0=v)


def bag():
    d = load("cloth_bag")
    h = load("part_hoodie")
    zone, t = d["zone"], d["tri"]
    # the simulated back pulls into a star of folds: calm it
    d["v"] = d["v"].astype(float)
    first, inv = weld(np.round(d["v"] * 20000))
    x = d["v"][first]
    big = np.zeros(len(first))
    big[np.unique(inv[t[zone == 1]])] = 1
    big[np.unique(inv[t[zone == 0]])] = 0
    big = blur(big[:, None], inv[t], 6)
    d["v"] = (x + .5 * big * (blur(x, inv[t], 20) - x))[inv]
    vz = np.zeros(len(d["v"]), int)
    vz[t.ravel()] = np.repeat(zone, 3)
    fix = np.zeros(len(NAMES))
    fix[ix("spine_03")], fix[ix("spine_02")] = .62, .38
    _, i = cKDTree(h["v"]).query(d["v"], 24)
    w = h["w"][i].mean(1)
    arm = [k for k, n in enumerate(NAMES) if n.startswith(("upperarm", "lowerarm", "hand"))]
    w[:, ix("spine_03")] += w[:, arm].sum(1)
    w[:, arm] = 0
    k = np.where((vz == 5) | (vz == 6) | (vz == 7), smooth(.115, .06, d["v"][:, 1]), 0)[:, None]
    w = blur(w * k + fix * (1 - k), t, 10)
    uvv = np.zeros((len(d["v"]), 2))
    uvv[t] = d["uv"]
    t = outward(d["v"].astype(float), t, np.where(zone < 3, 0, np.where(zone < 5, 99, zone)))
    part("bag", d["v"], t, fit(uvv[t], BAG), w, 3, zone=zone, v0=d["v"])


def skin():
    lo, hi = load("skin_low"), load("skin_high")
    a = lo["head_uv"].reshape(-1, 2)
    s = HEAD[2] / np.ptp(a[:, 0])
    top = a[:, 1].max()
    left = a[:, 0].min()
    put = lambda u: np.stack([(u[..., 0] - left) * s + HEAD[0], (top - u[..., 1]) * s + HEAD[1]], -1) / S
    print("head map", s / 1000, "pixels per mm at scale 1, height", np.ptp(a[:, 1]) * s)
    # neck: only what the collar shows, plus some
    c = lo["head_v"][lo["head_tri"]].mean(1)
    keep = c[:, 2] > 1.46 + .5 * (c[:, 1] + .08)
    t = lo["head_tri"][keep]
    used, inv = np.unique(t, return_inverse=True)
    part("head", lo["head_v"][used], inv.reshape(-1, 3), put(lo["head_uv"])[keep], lo["head_weights"][used], 0, blink=lo["head_blink"][used], zone=np.zeros(keep.sum(), int), v0=lo["head_v"][used], n0=lo["head_n"][used])
    save("bake_head", v=hi["head_v"], n=hi["head_n"], tri=hi["head_tri"], uv=put(hi["head_uv"]).astype(np.float32), old=hi["head_old"], ao=hi["head_ao"], thick=hi["head_thick"])
    b = lo["hand_uv"].reshape(-1, 2)
    left_, top_ = b[:, 0].min(), b[:, 1].max()
    size = np.ptp(b, 0)
    s2 = min(690 / size[0], 316 / size[1])
    print("hand map", size, "scale", s2, size * s2)
    puth = lambda u: np.stack([(u[..., 0] - left_) * s2 + HAND[0], (top_ - u[..., 1]) * s2 + HAND[1]], -1) / S
    # hands with a bit of arm that goes into the sleeve
    v, t, n, w, uv = lo["hand_v"].astype(float), lo["hand_tri"].astype(int), lo["hand_n"].astype(float), lo["hand_weights"], puth(lo["hand_uv"])
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    eu = np.concatenate([uv[:, [0, 1]], uv[:, [1, 2]], uv[:, [2, 0]]])
    _, back, cnt = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
    rim = cnt[back.ravel()] == 1
    e, eu = e[rim], eu[rim]
    ring = np.unique(e)
    print("wrist", len(ring), "of", len(v))
    at = {j["name"]: np.array(j["head"]) for j in J}
    to = np.full(len(v), -1)
    to[ring] = len(v) + np.arange(len(ring))
    q, qw = v[ring].copy(), np.zeros((len(ring), w.shape[1]), w.dtype)
    for sd, sg in (("l", 1), ("r", -1)):
        m = q[:, 0] * sg > 0
        ax_ = norm(at["lowerarm_" + sd] - at["hand_" + sd])
        c = q[m].mean(0)
        q[m] = c + (q[m] - c) * .97 + ax_ * .06
        qw[m, ix("lowerarm_" + sd)] = 1
    mid = uv.reshape(-1, 2).mean(0)
    iu = eu + norm(mid - eu) * 26 / S
    a, b = e[:, 0], e[:, 1]
    t = np.concatenate([t, np.stack([b, a, to[a]], 1), np.stack([b, to[a], to[b]], 1)])
    uv = np.concatenate([uv, np.stack([eu[:, 1], eu[:, 0], iu[:, 0]], 1), np.stack([eu[:, 1], iu[:, 0], iu[:, 1]], 1)])
    v, n, w = np.concatenate([v, q]), np.concatenate([n, n[ring]]), np.concatenate([w, qw])
    part("hands", v, t, uv, w, 0, zone=np.zeros(len(t), int), v0=v, n0=n)
    save("bake_hands", v=hi["hand_v"], n=hi["hand_n"], tri=hi["hand_tri"], uv=puth(hi["hand_uv"]).astype(np.float32), old=hi["hand_old"], ao=hi["hand_ao"], thick=hi["hand_thick"])


def main():
    todo = sys.argv[1:] or ["skin", "hoodie", "jeans", "shoes", "bag"]
    for f in todo:
        globals()[f]()


if __name__ == "__main__":
    main()
