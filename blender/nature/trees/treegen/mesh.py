"""Vertex buffers of one tree model, and the two things trees are made of: bark tubes and leaf cards.

Every vertex carries, besides position, normal and uv:
  pivot   the point it hangs on (center line of a branch, foot of a twig). The game stretches pivots to fit each real
          tree and moves the rest along unstretched, so leaves keep their size and shape.
  data    kind (0 bark, 1 leaf), flex (how far the wind moves it, 0..1), phase (same for one limb), tint (0..1)
  vis     how much light arrives from each side through the crown: direction xyz and average (see light.py)
"""
import numpy as np

from .core import UP, rotate, unit


class Mesh:
    def __init__(self):
        self.pos, self.nrm, self.uv, self.pivot, self.data, self.tri, self.patch = [], [], [], [], [], [], []
        self.count = 0
        self.patches = 0

    def add(self, pos, nrm, uv, pivot, data, tri, per_patch=None):
        """per_patch: triangles per piece (one leaf card, one frond, one tube). Pieces stay together in the file."""
        n = len(pos)
        ids = np.arange(len(tri)) // (per_patch or max(1, len(tri)))
        self.patch.append(ids + self.patches)
        self.patches += int(ids[-1]) + 1 if len(tri) else 0
        self.pos.append(np.asarray(pos, float))
        self.nrm.append(np.asarray(nrm, float))
        self.uv.append(np.asarray(uv, float))
        self.pivot.append(np.broadcast_to(np.asarray(pivot, float), (n, 3)))
        self.data.append(np.broadcast_to(np.asarray(data, float), (n, 4)))
        self.tri.append(np.asarray(tri, int) + self.count)
        self.count += n

    def arrays(self):
        a = {k: np.concatenate(getattr(self, k)) for k in ("pos", "nrm", "uv", "pivot", "data", "tri", "patch")}
        a["vis"] = np.zeros((len(a["pos"]), 4))
        a["vis"][:, 3] = 1
        return a


# ---------- tubes ----------

def frames(pts):
    """Tangent and a side vector that turns as little as possible along the line."""
    d = unit(np.gradient(pts, axis=0))
    s = np.empty_like(d)
    ref = np.array([1.0, 0, 0]) if abs(d[0][0]) < 0.8 else np.array([0, 1.0, 0])
    s[0] = unit(ref - d[0] * (ref @ d[0]))
    for i in range(1, len(d)):
        v = s[i - 1] - d[i] * (s[i - 1] @ d[i])
        s[i] = unit(v)
    return d, s, np.cross(d, s)


def tube(mesh, pts, rad, sides, tile, flex, phase, tint=0.5, shape=None, v0=0.0, turn=0.0, cap=False):
    """A bark tube. tile = (meters around, meters along) of one bark picture. shape(theta, i) scales the radius."""
    pts, rad = np.asarray(pts, float), np.asarray(rad, float)
    k = len(pts)
    d, s, b = frames(pts)
    th = np.linspace(0, 2 * np.pi, sides + 1) + turn
    around = np.cos(th)[None, :, None] * s[:, None] + np.sin(th)[None, :, None] * b[:, None]
    scale = np.ones((k, sides + 1)) if shape is None else shape(th, np.arange(k))
    ring = pts[:, None] + around * (rad[:, None] * scale)[..., None]
    slope = np.gradient(rad) / np.maximum(np.linalg.norm(np.gradient(pts, axis=0), axis=1), 1e-6)
    nrm = unit(around - d[:, None] * slope[:, None, None])
    girth = 2 * np.pi * np.percentile(rad, 80)
    reps = max(1, int(round(girth / tile[0])))
    squeeze = np.clip(girth / (reps * tile[0]), 0.3, 1.25)
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    u = np.broadcast_to(np.linspace(0, reps, sides + 1), (k, sides + 1))
    v = np.broadcast_to((v0 + length / (tile[1] * squeeze))[:, None], (k, sides + 1))
    data = np.zeros((k, sides + 1, 4))
    data[..., 1] = np.asarray(flex, float)[:, None] if np.ndim(flex) else flex
    data[..., 2] = phase
    data[..., 3] = np.asarray(tint, float)[:, None] if np.ndim(tint) else tint
    tri = sheet_triangles(k, sides + 1)
    P, N = ring.reshape(-1, 3), nrm.reshape(-1, 3)
    UV, D = np.stack([u, v], -1).reshape(-1, 2), data.reshape(-1, 4)
    piv = np.repeat(pts, sides + 1, 0)
    if cap:
        top = len(P)
        P = np.vstack([P, pts[-1] + d[-1] * rad[-1] * 0.3])
        N, UV, D, piv = np.vstack([N, d[-1]]), np.vstack([UV, UV[-1]]), np.vstack([D, D[-1]]), np.vstack([piv, pts[-1]])
        last = (k - 1) * (sides + 1) + np.arange(sides)
        tri = np.vstack([tri, np.stack([last, last + 1, np.full(sides, top)], 1)])
    mesh.add(P, N, UV, piv, D, tri)


def sheet_triangles(rows, cols):
    """Two triangles per cell of a grid of vertices, each next to the one before it (such lists compress best)."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(cols - 1), indexing="ij")
    a = (i * cols + j).ravel()
    c = a + cols
    return np.stack([a, a + 1, c, c, a + 1, c + 1], 1).reshape(-1, 3)


def simplify(pts, tol):
    """Ramer-Douglas-Peucker: indices of the points worth keeping. tol may differ per point."""
    keep = np.zeros(len(pts), bool)
    keep[[0, -1]] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d = pts[b] - pts[a]
        q = pts[a + 1:b] - pts[a]
        t = np.clip(q @ d / max(d @ d, 1e-12), 0, 1)
        off = np.linalg.norm(q - t[:, None] * d, axis=1) / tol[a + 1:b]
        i = int(np.argmax(off))
        if off[i] > 1:
            keep[a + 1 + i] = True
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return np.nonzero(keep)[0]


# ---------- leaf cards ----------

class Cards:
    """Many twig pictures: foot, direction, facing, size, which sprite. Kept as records so every detail level, the
    light bake and the distant pictures are made from the same list."""

    FIELDS = ("foot", "dir", "face", "scale", "sprite", "flex", "phase", "tint")

    def __init__(self, **a):
        n = len(a["foot"])
        for f in self.FIELDS:
            v = np.asarray(a[f], float if f != "sprite" else int)
            shape = (n, 3) if f in ("foot", "dir", "face") else (n,)
            setattr(self, f, np.broadcast_to(v, shape).copy())
        self.dir = unit(self.dir)
        f = self.face - self.dir * np.sum(self.face * self.dir, 1, keepdims=True)
        self.face = unit(f)

    def __len__(self):
        return len(self.foot)

    def take(self, idx):
        return Cards(**{f: getattr(self, f)[idx] for f in self.FIELDS})

    @staticmethod
    def join(parts):
        return Cards(**{f: np.concatenate([getattr(p, f) for p in parts]) for f in Cards.FIELDS})

    def side(self):
        return np.cross(self.dir, self.face)

    def extent(self, info):
        """Per card: left, right, low, high in meters from the foot (x along side, y along dir)."""
        size = np.array([m["size"] for m in info])[self.sprite]
        org = np.array([m["origin"] for m in info])[self.sprite]
        box = np.array([m["box"] for m in info])[self.sprite]
        s = self.scale[:, None]
        lo = (box[:, :2] - org) * size * s
        hi = (box[:, 2:] - org) * size * s
        return lo[:, 0], hi[:, 0], lo[:, 1], hi[:, 1]

    def area(self, info):
        x0, x1, y0, y1 = self.extent(info)
        return (x1 - x0) * (y1 - y0) * np.array([m["cover"] for m in info])[self.sprite]

    def center(self, info, at=0.5):
        x0, x1, y0, y1 = self.extent(info)
        return self.foot + self.dir * (y0 + (y1 - y0) * at)[:, None] + self.side() * ((x0 + x1) / 2)[:, None]


def add_cards(mesh, cards, info, fold=0.35, bend=0.0):
    """Each card as two quads meeting at the stem (fold > 0, 4 triangles) or one flat quad (fold = 0, 2 triangles)."""
    if not len(cards):
        return
    x0, x1, y0, y1 = cards.extent(info)
    cell = np.array([m["cell"] for m in info])[cards.sprite]
    box = np.array([m["box"] for m in info])[cards.sprite]
    org = np.array([m["origin"] for m in info])[cards.sprite]
    s, d, f = cards.side(), cards.dir, cards.face
    n = len(cards)

    def uv(u, v):  # sprite coordinates (v up) to sheet coordinates (v down)
        return np.stack([cell[:, 0] + u * cell[:, 2], cell[:, 1] + (1 - v) * cell[:, 3]], 1)

    data = np.stack([np.ones(n), cards.flex, cards.phase, cards.tint], 1)
    if fold > 0:
        cf, sf = np.cos(fold), np.sin(fold)
        cols = [(x0[:, None], box[:, 0], -1), (np.zeros((n, 1)), org[:, 0], 0), (x1[:, None], box[:, 2], 1)]
    else:
        cf, sf = 1.0, 0.0
        cols = [(x0[:, None], box[:, 0], 0), (x1[:, None], box[:, 2], 0)]
    P, N, T = [], [], []
    for x, u, sign in cols:
        for y, v, tip in ((y0[:, None], box[:, 1], 0), (y1[:, None], box[:, 3], 1)):
            lift = np.abs(x) * sf - (bend * y * y if tip else 0)
            P.append(cards.foot + s * x * cf + f * lift + d * y)
            N.append(unit(f * cf - s * sign * sf + d * (0.25 if tip else -0.1)))
            T.append(uv(u, v))
    m = len(P)
    strip = np.array([(0, 2, 1), (1, 2, 3), (2, 4, 3), (3, 4, 5)] if fold > 0 else [(0, 2, 1), (1, 2, 3)])
    tri = (np.arange(n)[:, None, None] * m + strip[None]).reshape(-1, 3)
    mesh.add(np.stack(P, 1).reshape(-1, 3), np.stack(N, 1).reshape(-1, 3), np.stack(T, 1).reshape(-1, 2),
             np.repeat(cards.foot, m, 0), np.repeat(data, m, 0), tri, len(strip))


def bend_normals(a, cards_from, amount):
    """Turn leaf normals towards the side the light comes from: a crown is lit like a soft body, not like loose cards."""
    leaf = a["data"][:, 0] > 0.5
    out = unit(a["vis"][:, :3] + 1e-4 * UP)
    n = a["nrm"]
    sign = np.where(np.sum(n * out, 1, keepdims=True) < 0, -1.0, 1.0)
    a["nrm"] = np.where(leaf[:, None], unit(n * sign * (1 - amount) + out * amount), n)


__all__ = ["Mesh", "Cards", "tube", "simplify", "frames", "add_cards", "bend_normals", "rotate"]
