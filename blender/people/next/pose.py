"""Stage 2, here, no Blender: the body in the pose everything is made in, and flat maps for skin.

Arms hang, feet stand under the hips. That is how people are seen nearly always, so clothes are simulated in it and skin
is bound in it: the usual poses then need the smallest turns. python blender/people/next/pose.py
"""
import json
import sys

import numpy as np

from geom import *


def turn(a, b):
    """The shortest rotation matrix from a to b."""
    a, b = norm(np.asarray(a, float)), norm(np.asarray(b, float))
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def about(axis, t):
    x, y, z = norm(np.asarray(axis, float))
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def relax(d):
    J = json.loads(str(d["joints"]))
    names = [j["name"] for j in J]
    at = {j["name"]: np.array(j["head"]) for j in J}
    R = {n: np.eye(3) for n in names}
    down = lambda deg, fwd, s: np.array([s * np.sin(np.radians(deg)), -np.sin(np.radians(fwd)), -np.cos(np.radians(deg))])
    for s, t in (("l", 1), ("r", -1)):
        u = turn(at[f"lowerarm_{s}"] - at[f"upperarm_{s}"], down(15, 1, t))
        fore = turn(u @ (at[f"hand_{s}"] - at[f"lowerarm_{s}"]), down(8, 19, t)) @ u
        # The thumb side looks forward and a little in.
        along = norm(fore @ (at[f"middle_01_{s}"] - at[f"hand_{s}"]))
        across = fore @ (at[f"index_01_{s}"] - at[f"pinky_01_{s}"])
        want = np.array([-0.42 * t, -1, 0.0])
        p = lambda x: norm(x - along * (x @ along))
        x, y = p(across), p(want)
        ang = np.arctan2(np.cross(x, y) @ along, x @ y)
        print("forearm twist", s, np.degrees(ang).round(1))
        axis = norm(fore @ (at[f"hand_{s}"] - at[f"lowerarm_{s}"]))
        R[f"upperarm_{s}"], R[f"lowerarm_{s}"], R[f"hand_{s}"] = u, about(axis, ang * 0.5) @ fore, about(axis, ang) @ fore
        # hands hang on straight
        h = R[f"hand_{s}"]
        h = turn(h @ (at[f"middle_01_{s}"] - at[f"hand_{s}"]), down(5, 14, t)) @ h
        R[f"hand_{s}"] = h
        for f in ("index", "middle", "ring", "pinky", "thumb"):
            for k in (1, 2, 3):
                R[f"{f}_0{k}_{s}"] = h
        hip, ankle = at[f"thigh_{s}"], at[f"foot_{s}"]
        leg = ankle - hip
        want = np.array([0.112 * t - hip[0], leg[1], 0])
        want[2] = -np.sqrt(leg @ leg - want @ want)
        q = turn(leg, want)
        R[f"thigh_{s}"] = R[f"calf_{s}"] = q
    pos, T = {}, []
    for j in J:
        n = j["name"]
        up = names[j["parent"]] if j["parent"] >= 0 else None
        pos[n] = at[n] if up is None else pos[up] + R[up] @ (at[n] - at[up])
        T.append((R[n], pos[n] - R[n] @ at[n]))
    # The feet stand on the ground again.
    W = d["weights"] / np.maximum(d["weights"].sum(1, keepdims=True), 1e-9)

    def move(v, W):
        out = np.zeros((len(v), 3))
        for k, (r, t) in enumerate(T):
            m = W[:, k] > 0
            out[m] += W[m, k, None] * (v[m] @ r.T + t)
        return out

    v = move(d["v"].astype(float), W)
    none = W.sum(1) < 0.5
    v[none] = d["v"][none]
    low = v[d["isbody"]][:, 2].min()
    v[:, 2] -= low
    joints = []
    for j, (r, t) in zip(J, T):
        joints.append(dict(name=j["name"], parent=j["parent"], head=(r @ np.array(j["head"]) + t - [0, 0, low]).tolist(), tail=(r @ np.array(j["tail"]) + t - [0, 0, low]).tolist()))
    head = names.index("head")
    # Eyes, lashes and lids turn with the head bone, which did not turn: only the floor moved.
    extra = {k: d[k] - np.array([0, 0, low], np.float32) for k in ("eyes_v", "eyelashes_v")}
    print("floor moved", low, "tall", v[d["isbody"]][:, 2].max(), "hand", joints[names.index("hand_l")]["head"], "ankle", joints[names.index("foot_l")]["head"])
    return v.astype(np.float32), W.astype(np.float32), joints, names, extra


def close_lips(d):
    """The lips of the base stand a millimeter apart."""
    v = d["v"]
    lips = np.array(json.loads(str(d["groups"]))["lips"])
    p = v[lips]
    mid = p[np.abs(p[:, 0]) < 0.001]
    seam = mid[(mid[:, 1] > mid[:, 1].min() + 0.003)]
    low, high = None, None
    z = np.sort(seam[:, 2])
    k = np.abs(p[:, 0]).argmax()
    z0 = 1.5833 + (v[d["isbody"]][:, 2].max() - 1.7717)
    a = (p[k, 2] - z0) / p[k, 0] ** 2
    x = v[lips]
    line = z0 + a * x[:, 0] ** 2
    dz = x[:, 2] - line
    wide = np.clip(1 - (np.abs(x[:, 0]) / abs(p[k, 0])) ** 4, 0, 1)
    v[lips, 2] -= np.sign(dz) * 0.0010 * np.exp(-(dz / 0.007) ** 2) * wide * (np.abs(dz) > 1e-5)


def seen(c, n, near_, v, tri, extra):
    """Share of rays from c that leave the head: the backs of lids and lips have none. extra: the eyeballs."""
    r = np.random.default_rng(1)
    dirs = norm(r.standard_normal((64, 3)))
    T = np.concatenate([v[tri], extra]).astype(np.float32)
    a, e1, e2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    out = np.ones(len(c))
    for i in np.flatnonzero(near_):
        D = norm(n[i] + dirs * .999).astype(np.float32)
        o = (c[i] + n[i] * .0004).astype(np.float32)
        h = np.cross(D[:, None], e2[None])
        det = (h * e1).sum(-1)
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)
        s = o - a
        u = (h * s).sum(-1) / det
        q = np.cross(s, e1)
        w = (D @ q.T) / det
        t = (q * e2).sum(-1)[None] / det
        out[i] = 1 - ((u >= 0) & (w >= 0) & (u + w <= 1) & (t > 1e-5)).any(1).mean()
    return out


def main():
    d = load("body_student")
    close_lips(d)
    v, W, joints, names, extra = relax(d)
    q, uv, body = d["quads"], d["uv"], d["isbody"]
    on = body[q].all(1)
    q, uv = q[on], uv[on]
    ix = lambda n: names.index(n)
    out = dict(v=v, weights=W, joints=np.array(json.dumps(joints)), blink=(d["blink_l"] + d["blink_r"]).astype(np.float32), body_quads=q, body_uv=uv, **extra)
    out.update({k: d[k] for k in ("eyes_tri", "eyes_uv", "eyelashes_tri", "eyelashes_uv")})

    # ---- head: the big island on the right of the MakeHuman map
    u, y = uv[..., 0].mean(1), uv[..., 1].mean(1)
    head = (u > 0.635) & (y > 0.142)
    hq, huv = q[head], uv[head]
    # Upright: the top of the head is on the left of that map.
    p = np.stack([huv[..., 1], -huv[..., 0]], -1)
    key = lambda: np.concatenate([hq.reshape(-1, 1).astype(float), np.round(p.reshape(-1, 2) * 1e5)], 1)
    first, inv = weld(key())
    comp = islands(split(inv.reshape(-1, 4))[0], len(first))
    keep = comp[inv.reshape(-1, 4)[:, 0]] == np.bincount(comp).argmax()
    hq, huv, p = hq[keep], huv[keep], p[keep]
    # backs of the lids and lips away: nobody sees them, and laid flat they would lie on the face
    t3, _ = split(hq)
    cq = v[hq].mean(1)
    nq = norm(np.cross(v[hq[:, 2]] - v[hq[:, 0]], v[hq[:, 3]] - v[hq[:, 1]]))
    e0 = extra["eyes_v"].astype(float)
    E0 = np.array([np.abs(e0[:, 0]).mean(), e0[:, 1].min(), e0[:, 2].mean()])
    by_eye = np.linalg.norm(np.stack([np.abs(cq[:, 0]), cq[:, 1], cq[:, 2]], 1) - E0, axis=1) < .035
    by_mouth = (np.abs(cq[:, 0]) < .04) & (np.abs(cq[:, 2] - (E0[2] - .071)) < .024) & (cq[:, 1] < -.05)
    see = seen(cq, nq, by_eye | by_mouth, v, t3, e0[d["eyes_tri"]])
    print("near eye", by_eye.sum(), "near mouth", by_mouth.sum(), "shares", np.percentile(see[by_eye], [5, 25, 50, 75]).round(2), np.percentile(see[by_mouth], [5, 25, 50, 75]).round(2))
    gone = see < .05
    print("raw hidden", gone.sum())
    np.savez(os.path.join(TMP, "seen.npz"), c=cq, n=nq, see=see, e=by_eye, m=by_mouth)
    first, inv = weld(hq.reshape(-1, 1))
    q0 = inv.reshape(-1, 4)
    for _ in range(2):        # one more row stays behind the edge, single leftovers go with their neighbors
        cnt = np.zeros(len(first))
        np.add.at(cnt, q0[~gone].ravel(), 1)
        gone = gone & (cnt[q0] == 0).any(1) | (gone & ((cnt[q0] > 0).sum(1) < 2))
    # islands that hang on nothing
    left_ = ~gone
    g = sp.coo_matrix((np.ones(left_.sum() * 4), (q0[left_].ravel(), np.roll(q0[left_], 1, 1).ravel())), (len(first), len(first)))
    c_ = sp.csgraph.connected_components(g, False)[1][q0[:, 0]]
    gone |= c_ != np.bincount(c_[left_]).argmax()
    print("hidden inside lids and lips", gone.sum(), "of", len(hq))
    hq, huv, p = hq[~gone], huv[~gone], p[~gone]
    first, inv = weld(key())
    inv = inv.reshape(-1, 4)
    P = p.reshape(-1, 2)[first]
    V = v[hq.reshape(-1)[first]]
    tri, c = split(inv)
    # The old map has no fold; the face gets more room by a lens that never folds either.
    top = V[:, 2].max()
    E = np.array([E0[0], E0[1], E0[2]])
    near_ = lambda x, y_, z_, r: (np.abs(np.abs(V[:, 0]) - x) < r) & (np.abs(V[:, 1] - y_) < 2 * r) & (np.abs(V[:, 2] - z_) < r)
    mid = P[near_(0, -.155, E[2] - .035, .012)].mean(0)
    k = 1 / np.ptp(P[:, 0])
    X = (P - mid) * k
    lens = [(.60, .20, lambda X: np.zeros(2))]
    for sg_ in (1, -1):
        lens.append((1.25, .060, lambda X, sg_=sg_: X[near_(E[0], E[1], E[2], .014) & (V[:, 0] * sg_ > 0)].mean(0)))
        lens.append((.9, .055, lambda X, sg_=sg_: X[(V[:, 0] * sg_ > .074) & (np.abs(V[:, 1] + .03) < .02) & (np.abs(V[:, 2] - E[2]) < .03)].mean(0)))
    lens.append((.7, .075, lambda X: X[near_(0, E[1] - .01, E[2] - .071, .012)].mean(0)))
    for g_, sg, at_ in lens:
        at_ = at_(X)
        r = np.linalg.norm(X - at_, axis=1, keepdims=True)
        X = at_ + (X - at_) * (1 + g_ * np.exp(-(r / sg) ** 2))
    # the bridge of the nose is a few pixels wide in that map: more room sideways, rows stay rows, so nothing folds
    br = (np.abs(V[:, 0]) < .003) & (V[:, 1] < -.11) & (np.abs(V[:, 2] - (E[2] - .008)) < .02)
    c_ = X[br].mean(0)
    dx = X[:, 0] - c_[0]
    X[:, 0] += 1.25 * dx * np.exp(-(dx / .020) ** 2 / 2) * np.exp(-((X[:, 1] - c_[1]) / .075) ** 2)
    U = X
    # ---- the neck, down into the collar: a strip of its own, cut at the back
    cen = v[q].mean(1)
    nk = ~head & (cen[:, 2] > 1.452) & (cen[:, 2] < 1.60) & (np.abs(cen[:, 0]) < .085)
    i_ = np.flatnonzero(nk)
    f_, qi = np.unique(q[nk], return_inverse=True)      # not the throat
    g = islands(split(qi.reshape(-1, 4))[0], len(f_))
    nk[i_[g[qi.reshape(-1, 4)[:, 0]] != np.bincount(g).argmax()]] = False
    nq_, nuv = q[nk], uv[nk]
    w = np.arctan2(v[nq_][..., 0], -(v[nq_][..., 1] + .012))
    sd = np.sign(cen[nk][:, :1])
    w = np.where((np.abs(w) > 3.1), np.pi * sd, w)
    z_ = v[nq_][..., 2]
    area = lambda A, t: np.abs(signed(A, t)).sum()
    m3 = lambda T: (np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2).sum()
    size = np.sqrt(area(U, tri) / m3(V[tri])) * .62
    neck_map = np.stack([w * .062, z_ - z_.max()], -1) * size
    lo, hi = U.min(0), U.max(0)
    print("neck strip", np.ptp(neck_map.reshape(-1, 2), 0) / (hi - lo)[0] * 1016, "head", (hi - lo) / (hi - lo)[0] * 1016)
    neck_map += [(lo + hi)[0] / 2 + .085 * (hi - lo)[0], lo[1] - .012 * (hi - lo)[0]]
    from geom import draw
    k_ = 1000 / (hi - lo)[0]
    _, m_, _ = draw(((U - lo) * k_)[tri], np.zeros((len(tri), 3, 1), np.float32), (1001, int((hi - lo)[1] * k_) + 2), 0)
    print("lies double, share", (np.abs(signed(U * k_, tri)).sum() / m_.sum() - 1).round(4))
    hq, huv, hm = np.concatenate([hq, nq_]), np.concatenate([huv, nuv]), np.concatenate([U[inv].reshape(-1, 4, 2), neck_map])
    out.update(head_quads=hq, head_map=hm, head_old=huv)
    first, inv = np.unique(hm.reshape(-1, 2).round(6), axis=0, return_index=True, return_inverse=True)[1:]
    U, tri = hm.reshape(-1, 2)[first], split(inv.reshape(-1, 4))[0]
    lo, hi = U.min(0), U.max(0)

    # ---- hands: the palm and back islands. The right one lies on the left one, mirrored.
    hb = [i for i, n in enumerate(names) if n.startswith(("hand", "index", "middle", "ring", "pinky", "thumb"))]
    hands = (u > 0.355) & (u < 0.77) & (y < 0.2) & (W[q][..., hb].sum(-1).mean(1) > 0.15)
    left = hands & (v[q].mean(1)[:, 0] > 0)
    right = hands & ~left
    c0 = (uv[left].reshape(-1, 2)[:, 0].min() + uv[right].reshape(-1, 2)[:, 0].max()) / 2, (uv[left].reshape(-1, 2)[:, 0].max() + uv[right].reshape(-1, 2)[:, 0].min()) / 2
    print("hand mirror lines", c0, left.sum(), right.sum())
    lu, ru = uv[left].copy(), uv[right].copy()
    ru[..., 0] = c0[0] + c0[1] - ru[..., 0]
    if lu[..., 0].mean() > ru[..., 0].mean() + 0.01:
        print("left hand is on the right side", lu[..., 0].mean(), ru[..., 0].mean())
    out.update(hand_quads=np.concatenate([q[left], q[right]]), hand_map=np.concatenate([lu, ru]), hand_old=np.concatenate([uv[left], uv[right]]), hand_side=np.repeat([0, 1], [left.sum(), right.sum()]))
    save("posed_student", **out)
    import cv2
    im = np.zeros((1300, 1500, 3), np.uint8)
    k = 1480 / (hi - lo)[0]
    pts = ((U - lo) * k + 10)
    for t in tri:
        cv2.polylines(im, [np.int32([[pts[i][0], 1290 - pts[i][1]] for i in t])], True, (200, 180, 90), 1, cv2.LINE_AA)
    cv2.imwrite(os.path.join(TMP, "headmap.png"), im)


main()
