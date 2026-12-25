"""Broadleaf trees: trunk, limbs aimed at foliage masses, then twigs grown into the space between ("space colonization").

1. The crown outline of the species is filled with 10 to 30 foliage masses ("lobes"). Real crowns are made of these, with
   sky between them; a smooth ball is what makes a fake tree look like a lollipop.
2. The trunk sends a few limbs, each towards a group of masses, and a side limb into every mass.
3. Inside the masses the wood grows towards scattered points and removes each point it reaches, so twigs fill the space
   without crossing.
4. Thickness follows the pipe rule (a limb carries as much wood as its branches together), scaled to a real trunk girth.
"""
import numpy as np

from .core import GOLDEN, UP, rotate, side_of, smooth, unit, value_noise
from .mesh import Cards, simplify, tube


class Wood:
    """A tree of nodes. parent[i] < i always holds."""

    def __init__(self):
        self.pos, self.parent, self.limb = [], [], []

    def add(self, p, parent, limb):
        self.pos.append(np.asarray(p, float))
        self.parent.append(int(parent))
        self.limb.append(int(limb))
        return len(self.pos) - 1

    def chain(self, start, pts, limb):
        ids, last = [], start
        for p in pts:
            last = self.add(p, last, limb)
            ids.append(last)
        return ids


def limb_path(r, p0, d0, p1, d1, step, wobble, sag=0.0):
    """A crooked curve from p0 (leaving along d0) to p1 (arriving along d1), without p0 itself."""
    L = np.linalg.norm(p1 - p0)
    c0, c1 = p0 + unit(d0) * L * 0.38, p1 - unit(d1) * L * 0.30
    n = max(2, int(np.ceil(L * 1.08 / step)))
    t = np.linspace(0, 1, n + 1)[1:, None]
    q = (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * c0 + 3 * (1 - t) * t * t * c1 + t**3 * p1
    env = np.sin(np.pi * t[:, 0]) ** 0.7
    k = r.uniform(0, 100, 3)
    freq = max(1.0, L / 1.1)
    wob = np.stack([value_noise(np.stack([t[:, 0] * freq + a, np.full(n, a), np.zeros(n)], 1), 7, 2) for a in k], 1)
    q = q + wob * (wobble * L * env)[:, None]
    q[:, 2] -= sag * L * env
    return q


def cluster(points, k, r, rounds=12):
    """Plain k-means with spread-out starts."""
    c = [points[r.integers(len(points))]]
    for _ in range(k - 1):
        d = np.min([np.linalg.norm(points - q, axis=1) for q in c], axis=0)
        c.append(points[int(np.argmax(d))])
    c = np.array(c)
    for _ in range(rounds):
        lab = np.argmin(np.linalg.norm(points[:, None] - c[None], axis=-1), 1)
        for i in range(k):
            if np.any(lab == i):
                c[i] = points[lab == i].mean(0)
    return lab, c


def make_lobes(spec, r):
    """Foliage masses: centers and radii that follow the crown profile, uneven on purpose."""
    H, R, base = spec["H"], spec["R"], spec["base"]
    prof = np.array(spec["profile"])
    n = spec["lobes"]
    depth = H - base
    t = (np.arange(n) + 0.5) / n
    t = np.clip(t ** spec.get("lobe_bias", 0.85) + r.normal(0, 0.35 / n, n), 0.04, 0.96)
    az = np.arange(n) * GOLDEN + r.normal(0, 0.45, n) + r.uniform(0, 6.28)
    width = np.interp(t, prof[:, 0], prof[:, 1]) * R
    size = R * spec.get("lobe_size", 0.36) * r.uniform(0.72, 1.28, n) * (0.55 + 0.45 * width / R)
    out = np.clip(width * r.uniform(0.80, 1.06, n) - size * 0.85, 0, None)
    inner = r.random(n) < spec.get("inner", 0.2)
    out = np.where(inner, out * r.uniform(0.1, 0.6, n), out)
    lop = 1 + spec.get("lopsided", 0.12) * np.cos(az - r.uniform(0, 6.28))
    z = base + depth * t
    z = np.minimum(z, H - size * 0.62)
    z = np.maximum(z, base + size * 0.45)
    c = np.stack([np.cos(az) * out * lop, np.sin(az) * out * lop, z], 1)
    top = np.array([[r.normal(0, 0.12) * R, r.normal(0, 0.12) * R, H - R * 0.30]])
    return np.vstack([c, top]), np.r_[size, R * 0.34]


def grow(wood, tips_from, points, step, reach, kill, r, up=0.12, keep=0.35, rounds=160, max_nodes=9000):
    """Space colonization from the given nodes towards the points."""
    P = np.array(wood.pos)
    src = np.asarray(tips_from)
    d = np.linalg.norm(points[:, None] - P[src][None], axis=-1)
    near = src[np.argmin(d, 1)]
    dist = d.min(1)
    alive = dist > kill
    heading = {}
    for _ in range(rounds):
        act = alive & (dist < reach)
        if not act.any():
            if not alive.any():
                break
            reach *= 1.35
            if reach > 12:
                break
            continue
        P = np.array(wood.pos)
        node = near[act]
        pull = unit(points[act] - P[node])
        uniq, inv = np.unique(node, return_inverse=True)
        s = np.zeros((len(uniq), 3))
        np.add.at(s, inv, pull)
        s = unit(s)
        new_ids, new_pos = [], []
        for u, v in zip(uniq, s):
            old = heading.get(u)
            if old is None:
                q = wood.parent[u]
                old = unit(P[u] - P[q]) if q >= 0 else UP
            count = heading.get((u, "n"), 0)
            if count >= 3:
                alive[act & (near == u)] = False
                continue
            v = unit(v + keep * old + up * UP + r.normal(0, 0.10, 3))
            i = wood.add(P[u] + v * step * r.uniform(0.85, 1.15), u, wood.limb[u])
            heading[i] = v
            heading[(u, "n")] = count + 1
            new_ids.append(i)
            new_pos.append(wood.pos[i])
        if not new_ids or len(wood.pos) > max_nodes:
            break
        d = np.linalg.norm(points[:, None] - np.array(new_pos)[None], axis=-1)
        j = np.argmin(d, 1)
        dm = d[np.arange(len(points)), j]
        better = dm < dist
        near[better] = np.array(new_ids)[j[better]]
        dist = np.minimum(dist, dm)
        alive &= dist > kill


def skeleton(spec, r):
    H, R, base = spec["H"], spec["R"], spec["base"]
    step = spec.get("step", 0.27)
    lobes, size = make_lobes(spec, r)
    wood = Wood()
    stems = spec.get("stems", 1)
    trunk_ids, tops = [], []
    fork, lead = spec["fork"], base + (H - base) * spec.get("leader", 0.35)
    for s in range(stems):
        a = s * 2 * np.pi / stems + r.uniform(0, 1.2)
        spread = 0.0 if stems == 1 else spec.get("stem_gap", 0.13)
        foot = np.array([np.cos(a) * spread, np.sin(a) * spread, -0.30])
        lean = spec.get("lean", 0.03) if stems == 1 else spec.get("stem_lean", 0.30)
        end = np.array([np.cos(a) * lean * lead, np.sin(a) * lean * lead, lead * r.uniform(0.9, 1.05)]) + foot * [1, 1, 0]
        d0 = unit(UP + np.array([np.cos(a), np.sin(a), 0]) * (0 if stems == 1 else 0.35))
        first = wood.add(foot, -1, 0)
        ids = [first] + wood.chain(first, limb_path(r, foot, d0, end, UP + (end - foot) * [1, 1, 0] * 0.1, step, spec.get("wobble", 0.025)), 0)
        trunk_ids.append(ids)
        tops.append(end)
    P = np.array(wood.pos)
    k = min(spec["limbs"], len(lobes))
    lab, cen = cluster(lobes, k, r)
    order = np.argsort(cen[:, 2])
    used = {i: [] for i in range(stems)}
    limb_no = 0
    for g in order:
        c = cen[g]
        s = int(np.argmin([np.linalg.norm((c - t)[:2]) for t in tops])) if stems > 1 else 0
        ids = np.array(trunk_ids[s])
        tz = P[ids][:, 2]
        limb_no += 1
        axis = P[ids[np.argmin(np.abs(tz - c[2]))]]
        away = c - axis
        flat = np.linalg.norm(away[:2])
        ang = np.radians(spec["limb_angle"]) * r.uniform(0.85, 1.15)
        z = np.clip(c[2] - flat / np.tan(ang), fork * r.uniform(0.94, 1.1), lead)
        for q in used[s]:  # limbs do not all leave at one height
            if abs(q - z) < 0.22:
                z = q + 0.22 * (1 if r.random() < 0.6 else -1)
        z = np.clip(z, fork * 0.9, lead)
        used[s].append(z)
        i0 = int(ids[np.argmin(np.abs(tz - z))])
        p0 = P[i0]
        out = unit(np.array([away[0], away[1], 0]) + 1e-6)
        d0 = unit(UP * np.cos(ang) + out * np.sin(ang)) if flat > 0.25 * R * 0.5 else UP
        end = p0 + (c - p0) * 0.82
        d1 = unit(unit(c - p0) + UP * spec.get("tip_up", 0.25))
        limb = wood.chain(i0, limb_path(r, p0, d0, end, d1, step, spec.get("crook", 0.05), spec.get("sag", 0.0)), limb_no)
        for m in np.nonzero(lab == g)[0]:
            L = np.array([wood.pos[i] for i in limb])
            to = lobes[m] - L
            far = np.linalg.norm(to, axis=1)
            along = unit(np.gradient(L, axis=0)) if len(L) > 1 else unit(to)
            cosang = np.sum(unit(to) * along, 1)
            cost = far * (1 + 0.9 * (1 - cosang)) + 0.15 * R * smooth(0.25, 0, np.linspace(0, 1, len(L)))
            j = int(np.argmin(cost))
            if far[j] < 1.4 * step:
                continue
            q0 = L[j]
            aim = unit(lobes[m] - q0)
            q1 = lobes[m] - aim * size[m] * 0.35
            if np.linalg.norm(q1 - q0) < step:
                continue
            limb_no += 1
            wood.chain(limb[j], limb_path(r, q0, unit(along[j] * 0.75 + aim * 0.6), q1, unit(aim + UP * spec.get("tip_up", 0.25)), step, spec.get("crook", 0.05) * 1.2), limb_no)
    # points to grow towards
    vol = size**3
    total = spec.get("points", 2300) * np.clip((R / 3.9) ** 1.4, 0.55, 1.7)
    n = np.maximum(12, (0.62 * total * vol / vol.sum()).astype(int))
    pts = []
    for c, s, m in zip(lobes, size, n):
        v = r.normal(size=(m, 3))
        pts.append(c + unit(v) * (r.random(m) ** 0.42)[:, None] * s * [1, 1, spec.get("squash", 0.82)])
    # The masses alone would leave windows of sky between them: the rest of the points fill the whole crown outline.
    m = int(0.38 * total)
    prof = np.array(spec["profile"])
    t = r.random(m) ** 0.9
    ring = np.interp(t, prof[:, 0], prof[:, 1]) * R * np.sqrt(r.uniform(0.12, 0.98, m))
    a = r.uniform(0, 6.2832, m)
    ring = ring * (1 + 0.16 * value_noise(np.stack([np.cos(a) * 2, np.sin(a) * 2, t * 5], 1), 23, 2))
    pts.append(np.stack([np.cos(a) * ring, np.sin(a) * ring, base + (H - base) * (0.03 + 0.95 * t)], 1))
    pts = np.concatenate(pts)
    axis = np.array([np.interp(pts[:, 2], P[trunk_ids[0]][:, 2], P[trunk_ids[0]][:, i]) for i in (0, 1)]).T
    clear = np.linalg.norm(pts[:, :2] - axis, axis=1) > 0.35 * smooth(base + (H - base) * 0.6, base, pts[:, 2])
    pts = pts[clear & (pts[:, 2] > base * 0.92) & (pts[:, 2] < H)]
    ids = np.arange(len(wood.pos))
    start = ids[(np.array(wood.limb) > 0) | (np.array(wood.pos)[:, 2] > fork)]
    grow(wood, start, pts, step, spec.get("reach_in", 2.0), step * 1.7, r, spec.get("up", 0.12), spec.get("straight", 0.35))
    return wood, trunk_ids


def strands_of(wood, trunk_ids, spec, r):
    """Thickness, then cut the node tree into lines: each line follows the thickest child as far as it goes."""
    P = np.array(wood.pos)
    par = np.array(wood.parent)
    n = len(P)
    kids = [[] for _ in range(n)]
    for i in range(n):
        if par[i] >= 0:
            kids[par[i]].append(i)
    for _ in range(2):  # take the stair-steps out of the grown wood
        Q = P.copy()
        for i in range(n):
            if par[i] >= 0 and len(kids[i]) == 1:
                Q[i] = 0.5 * P[i] + 0.25 * (P[par[i]] + P[kids[i][0]])
        P = Q
    e = spec.get("pipe", 2.35)
    tip = spec.get("tip", 0.0055)
    acc = np.zeros(n)
    for i in range(n - 1, -1, -1):
        acc[i] = max(acc[i], 0) + (tip**e if not kids[i] else tip**e * 0.06)
        if par[i] >= 0:
            acc[par[i]] += acc[i]
    rad = acc ** (1 / e)
    want = spec["dbh"] / 2 / np.sqrt(max(1, spec.get("stems", 1))) * (1.25 if spec.get("stems", 1) > 1 else 1)
    at_base = max(rad[ids[min(3, len(ids) - 1)]] for ids in trunk_ids)
    g = np.log(want / tip) / np.log(at_base / tip)
    rad = tip * (rad / tip) ** g
    dist = np.zeros(n)
    in_trunk = np.zeros(n, bool)
    for ids in trunk_ids:
        in_trunk[ids] = True
    for i in range(n):
        if par[i] >= 0 and not in_trunk[i]:
            dist[i] = dist[par[i]] + np.linalg.norm(P[i] - P[par[i]])
    flex = smooth(0, 1, dist / max(dist.max() * 0.85, 1e-6))
    phase = np.array([((l * 0.61803) % 1) for l in wood.limb])
    lines = []
    todo = [(ids[0], None) for ids in trunk_ids]
    while todo:
        start, joint = todo.pop()
        line = [start]
        while kids[line[-1]]:
            c = kids[line[-1]]
            back = P[line[-1]] - (P[line[-2]] if len(line) > 1 else P[line[-1]] - UP)
            score = [rad[k] * (1 + 0.45 * float(unit(P[k] - P[line[-1]]) @ unit(back))) for k in c]
            b = int(np.argmax(score))
            todo += [(k, line[-1]) for i, k in enumerate(c) if i != b]
            line.append(c[b])
        idx = ([joint] if joint is not None else []) + line
        pr = rad[idx].copy()
        if joint is not None:
            pr[0] = min(rad[joint] * 0.92, pr[1] * 1.45)  # a collar where the branch leaves
        lines.append({"pts": P[idx], "rad": pr, "flex": flex[idx], "phase": phase[line[len(line) // 2]], "trunk": joint is None and start in [t[0] for t in trunk_ids], "nodes": np.array(line)})
    return lines, {"P": P, "rad": rad, "flex": flex, "phase": phase, "kids": kids, "par": par}


def twig_cards(spec, r, nodes, info):
    """A twig picture on every thin piece of wood, pointing the way the branch grows, outwards and up."""
    P, rad, par, kids = nodes["P"], nodes["rad"], nodes["par"], nodes["kids"]
    H, R, base = spec["H"], spec["R"], spec["base"]
    thin = np.nonzero((rad < spec.get("leaf_rad", 0.016)) & (par >= 0))[0]
    tips = np.array([not kids[i] for i in thin])
    grow_dir = unit(P[thin] - P[par[thin]])
    mid = np.array([0, 0, base + (H - base) * 0.42])
    outward = unit((P[thin] - mid) * [1, 1, 0.8])
    per = spec.get("per_node", 1.0)
    if "lai" in spec:
        one = np.mean([m["size"][0] * m["size"][1] * m["cover"] * (m["box"][2] - m["box"][0]) * (m["box"][3] - m["box"][1]) for m in info[:2]]) * spec.get("card_scale", 1.0) ** 2
        want = int(spec["lai"] * np.pi * R * R / one)
    else:
        want = spec["cards"]
    parts = []
    # one at each tip, then along the wood on alternating sides
    passes = max(1, int(np.ceil((want - tips.sum()) / max(len(thin), 1))) + 1)
    for k in range(passes):
        sel = np.nonzero(tips)[0] if k == 0 else np.arange(len(thin))
        m = len(sel)
        roll = sel * 2.4 + k * 2.0 + r.normal(0, 0.5, m)
        gd = grow_dir[sel]
        s = side_of(gd)
        lateral = rotate(s, gd, roll)
        lean = 0.15 if k == 0 else spec.get("splay", 0.85)
        d = unit(gd * 0.7 + lateral * lean + outward[sel] * spec.get("card_out", 0.35) + UP * spec.get("card_up", 0.18) + r.normal(0, 0.18, (m, 3)))
        d[:, 2] -= spec.get("weep", 0.0)
        d = unit(d)
        up = unit(UP * 0.8 + outward[sel] * 0.75 + r.normal(0, 0.55, (m, 3)))
        shift = r.uniform(-0.12, 0.10, m)[:, None]
        parts.append(Cards(foot=P[thin[sel]] + gd * shift, dir=d, face=up, scale=spec.get("card_scale", 1.0) * r.uniform(0.82, 1.15, m),
                           sprite=r.integers(0, 2, m), flex=np.clip(nodes["flex"][thin[sel]] * 0.8 + 0.2, 0, 1), phase=nodes["phase"][thin[sel]], tint=np.clip(r.normal(0.5, 0.22, m), 0, 1)))
    first, rest = parts[0], Cards.join(parts[1:]) if len(parts) > 1 else None
    if rest is not None:
        need = max(0, want - len(first))
        if len(rest) > need:
            rest = rest.take(np.sort(r.permutation(len(rest))[:need]))
        first = Cards.join([first, rest])
    elif len(first) > want:
        first = first.take(np.sort(r.permutation(len(first))[:want]))
    return first


def root_flare(rad0, amount, r, lobes=5):
    """Trunk cross-section: roots that spread into the ground, uneven, and a trunk that is never quite round."""
    ph, ph2 = r.uniform(0, 6.28, 2)
    at = np.arange(lobes) * 2 * np.pi / lobes + r.normal(0, 0.28, lobes) + ph
    big = r.uniform(0.45, 1.25, lobes)
    wide = r.uniform(5.0, 11.0, lobes)

    def make(z):
        def shape(th, idx):
            zz = np.maximum(z[idx], 0)[:, None]
            f = np.exp(-zz / (0.9 * rad0 + 0.10))
            root = np.max([b * np.exp(w * (np.cos(th - q) - 1)) for q, b, w in zip(at, big, wide)], axis=0)[None]
            return 1 + amount * (0.38 * f + 1.15 * f**1.7 * root) + 0.035 * np.cos(2 * th[None] + ph2 + zz * 0.8) + 0.025 * np.cos(3 * th[None] + ph - zz * 1.3)
        return shape
    return make


def wood_mesh(mesh, lines, spec, r, level):
    """Bark for one detail level: 0 close, 1 near, 2 middle."""
    tile = spec["bark_tile"]
    cut = (0.0075, 0.0105, 0.030)[level] * (spec.get("mid_cut", 1.0) if level == 2 else 1) * spec.get("cut", 1.0)
    for ln in lines:
        pts, rad = ln["pts"], ln["rad"]
        top = rad.max()
        if not ln["trunk"] and top < cut:
            continue
        if level == 2:  # stop where the wood gets thin
            keep = max(2, int(np.sum(rad > cut * 0.5)))
            pts, rad = pts[:keep], rad[:keep]
        if len(pts) < 2:
            continue
        flex = ln["flex"][:len(pts)]
        if level == 0:
            sides = 28 if ln["trunk"] and top > 0.08 else 16 if top > 0.10 else 11 if top > 0.055 else 7 if top > 0.032 else 5 if top > 0.018 else 3
            tol = 0.10 * rad + 0.010
        elif level == 1:
            sides = 18 if ln["trunk"] and top > 0.08 else 12 if top > 0.10 else 8 if top > 0.055 else 5 if top > 0.032 else 4 if top > 0.022 else 3
            tol = 0.16 * rad + 0.016
        else:
            sides = 9 if top > 0.16 else 7 if top > 0.09 else 5 if top > 0.05 else 3
            tol = 0.35 * rad + 0.045
        idx = simplify(pts, tol)
        shape = None
        if ln["trunk"]:
            z = pts[:, 2]
            low = [np.argmin(np.abs(z - h)) for h in ((0.0, 0.12, 0.3, 0.55, 1.0) if level < 2 else (0.0, 0.3))]
            idx = np.unique(np.r_[idx, low])
            fine, fr, ff = pts[idx], rad[idx], flex[idx]
            if level < 2 and spec.get("stems", 1) == 1:  # more rings where the roots flare
                zs = np.array([-0.30, -0.02, 0.05, 0.12, 0.2, 0.3, 0.44, 0.65, 0.95] if level == 0 else [-0.30, -0.02, 0.08, 0.2, 0.36, 0.6, 0.95])
                up = pts[:, 2] > 1.05
                q = np.stack([np.interp(zs, z, pts[:, i]) for i in range(3)], 1)
                fine = np.vstack([q, pts[idx][pts[idx][:, 2] > 1.05]])
                fr = np.r_[np.interp(zs, z, rad), rad[idx][pts[idx][:, 2] > 1.05]]
                ff = np.r_[np.interp(zs, z, flex), flex[idx][pts[idx][:, 2] > 1.05]]
                del up
            shape = root_flare(rad[min(3, len(rad) - 1)], spec.get("flare", 0.45), r, spec.get("roots", 5))(fine[:, 2])
            tube(mesh, fine, fr, sides, tile, ff, ln["phase"], 0.5, shape)
            continue
        tube(mesh, pts[idx], rad[idx], sides, tile, flex[idx], ln["phase"], 0.5)


def merge_cards(cards, info, spec, r):
    """Middle detail: replace groups of twig cards by branch-size cards with the same leaves and the same leaf area."""
    area = cards.area(info)
    total = area.sum()
    big = np.array([m["size"][0] * m["size"][1] * m["cover"] * (m["box"][2] - m["box"][0]) * (m["box"][3] - m["box"][1]) for m in info])[2:4].mean()
    want = int(np.clip(total / big * spec.get("mid_fill", 1.0), 60, spec.get("mid_cards", 600)))
    c = cards.center(info)
    # groups of equal leaf area: split the longest side again and again
    groups = [np.arange(len(cards))]
    while len(groups) < want:
        i = int(np.argmax([area[g].sum() * np.ptp(c[g], axis=0).max() ** 0.7 if len(g) > 1 else 0 for g in groups]))
        g = groups.pop(i)
        if len(g) < 2:
            groups.append(g)
            break
        ax = int(np.argmax(np.ptp(c[g], axis=0)))
        o = g[np.argsort(c[g, ax], kind="stable")]
        half = np.searchsorted(np.cumsum(area[o]), area[o].sum() / 2) + 1
        half = min(max(half, 1), len(o) - 1)
        groups += [o[:half], o[half:]]
    n = len(groups)
    pick = [int(g[np.argmax(area[g])]) for g in groups]
    ga = np.array([area[g].sum() for g in groups])
    d = unit(np.array([(cards.dir[g] * area[g][:, None]).sum(0) for g in groups]) + r.normal(0, 0.12, (n, 3)) * ga[:, None])
    away = np.array([c[g].mean(0) for g in groups]) - np.average(c, axis=0, weights=area)
    f = cards.face[pick] * 0.45 + unit(away * [1, 1, 0.4]) * 0.8 + r.normal(0, 0.45, (n, 3))
    sprite = r.integers(2, 4, n)
    unit_area = np.array([m["size"][0] * m["size"][1] * m["cover"] * (m["box"][2] - m["box"][0]) * (m["box"][3] - m["box"][1]) for m in info])[sprite]
    scale = np.clip(np.sqrt(ga * spec.get("mid_area", 1.12) / unit_area), 0.6, 1.4)
    out = Cards(foot=np.array([np.average(c[g], axis=0, weights=area[g]) for g in groups]), dir=d, face=f, scale=scale, sprite=sprite,
                flex=np.array([cards.flex[g].mean() for g in groups]), phase=cards.phase[pick], tint=np.array([cards.tint[g].mean() for g in groups]))
    out.foot = 2 * out.foot - out.center(info)  # centered on the group instead of hanging from it
    return out


def build(spec, r, info):
    wood, trunks = skeleton(spec, r)
    lines, nodes = strands_of(wood, trunks, spec, r)
    cards = twig_cards(spec, r, nodes, info)
    return lines, cards
