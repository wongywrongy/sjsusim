"""The game versions of a broadleaf tree: trunk and limbs as tubes, leaves as flat pictures cut tightly around what is in them.

near    every twig is one card of 5 corners, bent; inner boughs are single cards
middle  every bough is 2 or 3 cards of 7 corners, seen from above, from the side and from its tip
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grow  # noqa: E402
from treegen import light  # noqa: E402
from treegen.core import UP, rng, unit  # noqa: E402
from treegen.mesh import Mesh, simplify, tube  # noqa: E402

TWIG, BOUGH = 1.0, 0.75   # first number of `data`: which of the two leaf sheets
# picture axes in a bough's own space: right, up, towards the viewer
VIEWS = [np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.0]]), np.array([[0, 0, -1.0], [0, 1, 0], [1, 0, 0]]), np.array([[-1.0, 0, 0], [0, 0, 1], [0, 1, 0]])]


def hull(points):
    p = np.unique(np.round(points, 5), axis=0)
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(q):
        out = []
        for v in q:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (v[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (v[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(v)
        return out[:-1]
    return np.array(half(p) + half(p[::-1]))


def tight(alpha, corners, at=0.08):
    """A convex outline with this many corners around everything above `at`: u right, v up, 0..1, counterclockwise."""
    h, w = alpha.shape
    y, x = np.nonzero(alpha > at)
    P = hull(np.concatenate([np.stack([(x + a) / w, 1 - (y + b) / h], 1) for a in (0, 1) for b in (0, 1)]))
    while len(P) > corners:
        # drop the edge whose removal adds the least area: its neighbors are extended until they meet
        best = None
        n = len(P)
        for i in range(n):
            a, b, c, d = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
            e, f = b - a, c - d
            den = e[0] * f[1] - e[1] * f[0]
            if abs(den) < 1e-9:
                continue
            t = ((d[0] - a[0]) * f[1] - (d[1] - a[1]) * f[0]) / den
            q = a + e * t
            if t < 1 or (q - d) @ f < (c - d) @ f - 1e-9 or np.any(q < -0.02) or np.any(q > 1.02):
                continue
            extra = abs((c[0] - b[0]) * (q[1] - b[1]) - (c[1] - b[1]) * (q[0] - b[0])) / 2
            if best is None or extra < best[0]:
                best = (extra, i, q)
        if best is None:
            break
        _, i, q = best
        P[i] = q
        P = np.delete(P, (i + 1) % n, 0)
    while len(P) < corners:
        i = int(np.argmax(np.linalg.norm(np.roll(P, -1, 0) - P, axis=1)))
        P = np.insert(P, i + 1, (P[i] + P[(i + 1) % len(P)]) / 2, 0)
    return np.clip(P, 0, 1)


def fan(n):
    """Triangles of a convex outline, as fat as possible: alternating from both ends."""
    a, b, out = 0, n - 1, []
    while b - a > 1:
        out.append((a, a + 1, b))
        a += 1
        if b - a > 1:
            out.append((a, b - 1, b))
            b -= 1
    return np.array(out)


def put(mesh, pic, axes, F, foot, scale, pivot, kind, flex, phase, tint, bend=0.0, plane=None, center=None):
    """One picture shown n times. pic: window (x0, y0, x1, y1) in meters, outline, cell (u, v, w, h of the sheet), depth."""
    n = len(foot)
    if not n:
        return
    o = pic["outline"]
    x0, y0, x1, y1 = pic["window"]
    x, y = x0 + o[:, 0] * (x1 - x0), y0 + o[:, 1] * (y1 - y0)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    z = pic["depth"] - bend * ((x - mx) ** 2 + 0.6 * (y - my) ** 2) + bend * 0.02
    P = x[:, None] * axes[0] + y[:, None] * axes[1] + z[:, None] * axes[2]
    slope = np.stack([2 * bend * (x - mx), 1.2 * bend * (y - my), np.ones(len(x))], 1)
    N = unit(slope @ axes)
    u, v, w, h = pic["cell"]
    uv = np.stack([u + o[:, 0] * w, v + (1 - o[:, 1]) * h], 1)
    m = len(o)
    P = np.einsum("nij,qj->nqi", F, P) * np.asarray(scale)[:, None, None] + foot[:, None]
    N = np.einsum("nij,qj->nqi", F, N)
    T = fan(m)
    data = np.stack([np.full(n, kind), flex, phase, tint], 1)
    mesh.add(P.reshape(-1, 3), N.reshape(-1, 3), np.tile(uv, (n, 1)), np.repeat(pivot, m, 0), np.repeat(data, m, 0), (np.arange(n)[:, None, None] * m + T[None]).reshape(-1, 3), len(T))


def foot_shape(key, dbh, root=1.0):
    """How the trunk widens into its roots: (extra radius at a height, factor around the trunk). root: how much, 1 = an old plane."""
    r = rng(key, "roots")
    n = int(r.integers(5, 7))
    at = (np.arange(n) + r.uniform(-0.28, 0.28, n)) / n * 2 * np.pi
    big = r.uniform(0.35, 0.95, n)
    wide = r.uniform(0.34, 0.50, n)

    def lobes(th):
        d = np.angle(np.exp(1j * (th[:, None] - at[None])))
        return (big * np.exp(-0.5 * (d / wide) ** 2)).sum(1)

    def around(th, z):
        s = np.exp(-np.maximum(z, -0.05) / (0.20 + 0.80 * dbh))[:, None]
        t = np.exp(-np.maximum(z, -0.05) / (0.09 + 0.34 * dbh))[:, None]
        toe = np.exp(-np.maximum(z, -0.02) / 0.032)[:, None]      # the roots run out flat along the ground
        below = np.clip(-z, 0, 0.3)[:, None]
        return 1 + root * (0.10 * s + lobes(th)[None] * (0.22 * s + 0.46 * t + 0.26 * toe) + 0.12 * toe) + below * (1.0 + 2.2 * lobes(th)[None]) + 0.012 * np.sin(3 * th + z[:, None] * 5) * np.exp(-z / 3)[:, None]
    return around


def wood(mesh, spec, lines, boughs, kinds, level, tile, thin=0.0):
    """Bark tubes. level 0 near, 1 middle. tile: meters one bark picture covers, around and along."""
    around = foot_shape(spec["name"], spec["dbh"], spec.get("root", 1.0))
    for ln in lines:
        pts, rad, order = ln["pts"], ln["rad"], ln["order"]
        if order == 0:
            z = pts[:, 2]
            zz = np.array([-0.25, 0.0, 0.018, 0.045, 0.085, 0.15, 0.26, 0.45, 0.8, 1.4]) if level == 0 else np.array([-0.25, 0.0, 0.10, 0.35, 1.2])
            rest = np.linspace(2.2 if level == 0 else spec["base"], z[-1], 9 if level == 0 else 4)
            q = np.r_[zz, rest[rest > zz[-1] + 0.3]]
            p = np.stack([np.interp(q, z, pts[:, 0]), np.interp(q, z, pts[:, 1]), q], 1)
            r = np.interp(q, z, rad)
            tube(mesh, p, r, 30 if level == 0 else 9, tile, ln["flex"] * np.clip(q / z[-1], 0, 1) ** 2, ln["phase"], shape=lambda th, i, q=q: around(th, q), v0=0.0)
            continue
        if order == 2 and level == 1 and rad[0] < thin:
            continue
        keep = simplify(pts, np.maximum(rad * (0.35 if level == 0 else 1.0), 0.008 if level == 0 else 0.03))
        p, r = pts[keep], rad[keep]
        sides = ([0, 9, 5] if level == 0 else [0, 5, 3])[order]
        s = np.linspace(0, 1, len(p))
        tube(mesh, p, r, sides, tile, ln["flex"] * s, ln["phase"], tint=0.52 + 0.06 * s, v0=ln["phase"] * 1.7, turn=ln["phase"] * 6)
    if level == 0:   # the boughs' own stems, which carry the twig cards
        for i in np.nonzero(boughs["fine"])[0]:
            for j, (p, r0, r1) in enumerate(kinds[boughs["kind"][i]]["stems"]):
                if j and rad is not None and r0 * boughs["scale"][i] < thin:
                    continue
                q = p[[0, len(p) // 2, -1]] if j == 0 else p[[0, -1]]
                w = boughs["foot"][i] + boughs["scale"][i] * q @ boughs["frame"][i].T
                k = len(mesh.pos)
                tube(mesh, w, np.linspace(r0, r1, len(w)) * boughs["scale"][i], 3, tile, boughs["flex"][i] * 0.6, boughs["phase"][i], tint=0.42)
                mesh.pivot[k] = np.broadcast_to(boughs["foot"][i], mesh.pivot[k].shape)


def tint_of(light_factor):
    """The shader multiplies by 0.84 + 0.32 tint."""
    return np.clip((light_factor - 0.84) / 0.32, 0, 1)


def build(S, spec, lines, boughs, twigs, kinds, leaves, sheets):
    """Vertex arrays of the near and the middle version. leaves: every single leaf, for the light through the crown."""
    limits = [int(v * np.clip(spec["height"] / 13.2, 0.8, 1.45)) for v in S["limits"]]   # a tall tree fills more of the picture
    area = S["leaf"]["area"] * leaves["width"] ** 2
    c = leaves["foot"] + leaves["frame"][..., 1] * leaves["width"][:, None] * 0.5
    vol = light.Leafiness(c, area)
    n = len(boughs["foot"])
    mid = boughs["foot"] + np.einsum("nij,j->ni", boughs["frame"], [0, 0.85, 0]) * boughs["scale"][:, None]
    open_ = vol.visibility_at(mid, dirs=48)[:, 3]
    rank = np.argsort(np.argsort(-open_)) / n          # 0 = most open
    tint = tint_of(boughs["light"])
    out = []
    for level in (0, 1):
        share = 1.0
        while True:
            m = Mesh()
            fine = rank < share if level == 0 else np.zeros(n, bool)
            b = {**boughs, "fine": fine}
            wood(m, spec, lines, b, kinds, level, S["bark"]["tile"], thin=0.007 if level == 0 else 0.016 + 0.02 * (1 - share))
            for k in range(grow.BOUGHS):
                here = boughs["kind"] == k
                if level == 0:
                    idx = np.nonzero(here & fine)[0]
                    t = kinds[k]
                    for j in range(len(t["foot"])):
                        F = np.einsum("nij,jk->nik", boughs["frame"][idx], t["frame"][j])
                        foot = boughs["foot"][idx] + np.einsum("nij,j->ni", boughs["frame"][idx], t["foot"][j]) * boughs["scale"][idx][:, None]
                        put(m, sheets["twig"][t["kind"][j]], VIEWS[0], F, foot, boughs["scale"][idx] * t["scale"][j], boughs["foot"][idx], TWIG, np.full(len(idx), 0.85), boughs["phase"][idx], tint_of(boughs["light"][idx] * t["light"][j]), bend=0.55)
                for v in range(3):
                    # the view from the tip fills the middle of the crown as seen from outside; deep inside nobody misses it
                    use = here & ~fine & ((v < 2) | (rank < 0.05 + 0.27 * share))
                    idx = np.nonzero(use)[0]
                    put(m, sheets["bough"][k * 3 + v], VIEWS[v], boughs["frame"][idx], boughs["foot"][idx], boughs["scale"][idx], boughs["foot"][idx], BOUGH, boughs["flex"][idx], boughs["phase"][idx], tint[idx], bend=0.10 if v < 2 else 0.25)
            total = sum(len(t) for t in m.tri)
            if total <= limits[level] or share < 0.05:
                break
            share -= 0.04
        a = m.arrays()
        a["vis"] = vol.visibility_at(a["pos"], dirs=96)
        soften(a, 0.70)
        out.append(a)
        print(f"[tree] {spec['name']} {'near' if level == 0 else 'middle'}: {total} triangles, {sum(len(t) for t in m.tri[:1])} trunk, {n} boughs, share {share:.2f}", flush=True)
    return out, vol


def soften(a, amount):
    """Leaf normals turn to the open side of the crown: it is lit like a soft body with grain, not like loose cards."""
    leaf = a["data"][:, 0] > 0.5
    out = unit(a["vis"][:, :3] + 0.02 * UP)
    n = a["nrm"]
    sign = np.where(np.sum(n * out, 1, keepdims=True) < 0, -1.0, 1.0)
    a["nrm"] = np.where(leaf[:, None], unit(n * sign * (1 - amount) + out * amount), n)
