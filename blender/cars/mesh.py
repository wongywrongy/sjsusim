"""From the car's surface to cut panels: lines drawn in a view are laid on the surface and become edges of one dense
mesh; each region then turns into a part with rounded, turned-in edges. Used by every car; needs Blender (mathutils).

Axes as in surface.py: u back, y to the side (only y >= 0 here), z up.
"""
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- lines in a view
class View:
    """A parallel projection along `look` (pointing at the car). to2(p): 3D to the picture plane."""

    def __init__(self, look, up=(0, 0, 1)):
        self.d = unit(look)
        self.a = unit(np.cross(self.d, up))
        self.b = np.cross(self.a, self.d)

    def to2(self, p):
        p = np.asarray(p, float)
        return np.stack([p @ self.a, p @ self.b], -1)

    def on(self, skin, q):
        """Where picture points meet the outside of the surface."""
        q = np.asarray(q, float)
        o = q[:, :1] * self.a + q[:, 1:] * self.b
        o = o + (np.array([2.2, 0, 0.6]) @ self.d - 4.5) * self.d
        f = skin.field
        val = lambda t: f(*np.moveaxis(o + t[:, None] * self.d, -1, 0))
        hi = np.full(len(q), np.nan)
        for t in np.arange(0, 9, 0.012):
            m = np.isnan(hi) & (val(np.full(len(q), t)) < 0)
            hi[m] = t
        lo = hi - 0.012
        for _ in range(24):
            m = 0.5 * (lo + hi)
            i = val(np.nan_to_num(m)) < 0
            hi, lo = np.where(i, m, hi), np.where(i, lo, m)
        return o + hi[:, None] * self.d


SIDE, FRONT, REAR, TOP = View((0, -1, 0)), View((1, 0, 0)), View((-1, 0, 0)), View((0, 0, -1), up=(1, 0, 0))
# picture coordinates of the straight views: SIDE (u, z), FRONT (y, z), REAR (y, z), TOP (u, y)
SIDE.a, SIDE.b = np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
FRONT.a, FRONT.b = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
REAR.a, REAR.b = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
TOP.a, TOP.b = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])


def fine(line, step=0.008, closed=False):
    """A polyline resampled at an even step, corners kept."""
    p = np.asarray(line, float)
    if closed:
        p = np.concatenate([p, p[:1]])
    out = []
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        out.append(a + (b - a) * np.linspace(0, 1, n, endpoint=False)[:, None])
    if not closed:
        out.append(p[-1:])
    return np.concatenate(out)


def soft(line, r=0.03, closed=False, k=5):
    """Rounds the corners of a polyline: each corner becomes a small curve that starts r before it."""
    p = np.asarray(line, float)
    n = len(p)
    r = np.broadcast_to(r, (n,))
    out = []
    for i in range(n):
        if not closed and i in (0, n - 1):
            out.append(p[i:i + 1])
            continue
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b)
        q = min(r[i], 0.48 * la, 0.48 * lc)
        if q < 1e-5:
            out.append(p[i:i + 1])
            continue
        s, e = b + (a - b) * q / la, b + (c - b) * q / lc
        t = np.linspace(0, 1, k + 1)[:, None]
        out.append((1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e)
    return np.concatenate(out)


def strip(line, w):
    """A closed band of width w around an open line."""
    p = np.asarray(line, float)
    t = unit(np.gradient(p, axis=0))
    m = np.stack([-t[:, 1], t[:, 0]], -1) * w / 2
    return np.concatenate([p + m, (p - m)[::-1]])


def grow(poly, d):
    """A closed outline moved outward by d (negative: inward)."""
    p = np.asarray(poly, float)
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    m = np.stack([t[:, 1], -t[:, 0]], -1) * np.sign(area)
    return p + m * d


def inside(poly, q):
    """Which points lie inside a closed outline."""
    x, y = q[:, 0], q[:, 1]
    r = np.zeros(len(q), bool)
    a, b = poly, np.roll(poly, -1, 0)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 == y1:
            continue
        m = (y0 > y) != (y1 > y)
        r ^= m & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return r


class Cut:
    """A region: closed outline in a view, the label its faces get, and where it may apply."""

    def __init__(self, label, view, poly, where=None, only=None, step=0.008, facing=0.10):
        """facing: how squarely a face must look at the viewer; -1 straight at it, 0 edge on."""
        self.label, self.view, self.poly, self.where, self.only, self.step, self.facing = label, view, np.asarray(poly, float), where, only, step, facing


# ---------------------------------------------------------------- the dense mesh
class Dense:
    def __init__(self, skin, grid, cuts, lines=()):
        """grid: result of surface.even(). cuts: list of Cut, later ones win. lines: (view, line) that only have to be edges."""
        P, N, S, T = grid
        self.skin = skin
        r, c = S.shape
        rows = S[:, 0]
        pts, edges = [], []
        near = np.zeros((r, c), bool)

        def index(p):
            """Ray angles of surface points, then their place in the grid."""
            a, b, h0, h1 = skin.a, skin.b, skin.h, skin.h1
            u, y, z = p[:, 0], np.maximum(p[:, 1], 0), p[:, 2]
            s = np.clip((u - a) / (b - a), 0, 1)
            h = h0 + s * (h1 - h0)
            th = np.degrees(np.arctan2(z - h, y))
            for cen, hh, sign, base in ((a, h0, -1, 0.0), (b, h1, 1, 1.0)):
                m = (u < a) if sign < 0 else (u > b)
                d = np.stack([u - cen, y, z - hh], -1)
                ph = np.degrees(np.arcsin(np.clip(d[:, 0] / np.maximum(np.linalg.norm(d, axis=1), 1e-9), -1, 1)))
                s = np.where(m, base + ph, s)
                th = np.where(m, np.degrees(np.arctan2(z - hh, y)), th)
            i = np.interp(s, rows, np.arange(r))
            i0 = np.clip(i.astype(int), 0, r - 2)
            f = i - i0
            j = np.empty(len(p))
            cols = np.arange(c)
            for k in range(len(p)):
                t = T[i0[k]] * (1 - f[k]) + T[i0[k] + 1] * f[k]
                j[k] = np.interp(th[k], t, cols)
            return np.stack([i, j], -1)

        def add(p, closed):
            ok = ~np.isnan(p).any(1)
            q = np.full((len(p), 2), np.nan)
            if ok.any():
                q[ok] = index(p[ok])
            first = sum(len(x) for x in pts)
            pts.append(q)
            n = len(p)
            for a in range(n if closed else n - 1):
                b = (a + 1) % n
                if ok[a] and ok[b] and np.linalg.norm(p[a] - p[b]) < 0.06:
                    edges.append((first + a, first + b))
                    m = max(2, int(np.ceil(np.abs(q[a] - q[b]).max() * 2)))
                    for t in np.linspace(0, 1, m):
                        x = q[a] * (1 - t) + q[b] * t
                        i, j = int(round(x[0])), int(round(x[1]))
                        if np.abs(x - (i, j)).max() < 0.36 and 0 <= i < r and 0 <= j < c:
                            near[i, j] = True

        for k in cuts:
            add(k.view.on(skin, fine(k.poly, k.step, True)), True)
        for view, line in lines:
            add(view.on(skin, fine(line, 0.008)), False)
        near[:, [0, -1]] = False                 # the middle of the car stays a straight row
        near[[0, -1], :] = False
        g = np.stack(np.meshgrid(np.arange(r), np.arange(c), indexing="ij"), -1).reshape(-1, 2).astype(float)[~near.ravel()]
        curve = np.concatenate(pts) if pts else np.zeros((0, 2))
        curve[:, 1] = np.where(curve[:, 1] < 0.02, 0, np.where(curve[:, 1] > c - 1.02, c - 1, curve[:, 1]))
        bad = np.isnan(curve).any(1)
        curve[bad] = g[0]
        vs, _, fs, *_ = delaunay_2d_cdt([Vector(q) for q in np.concatenate([curve, g]).tolist()], edges, [], 0, 1e-5)
        q = np.array([v[:] for v in vs])
        F = np.array([f[:] for f in fs if len(f) == 3])
        # back to the surface: angles between the grid's own, then a fresh ray
        i0 = np.clip(q[:, 0].astype(int), 0, r - 2)
        j0 = np.clip(q[:, 1].astype(int), 0, c - 2)
        a, b = q[:, 0] - i0, q[:, 1] - j0
        s = rows[i0] * (1 - a) + rows[i0 + 1] * a
        th = (T[i0, j0] * (1 - b) + T[i0, j0 + 1] * b) * (1 - a) + (T[i0 + 1, j0] * (1 - b) + T[i0 + 1, j0 + 1] * b) * a
        self.P = skin.hit(*skin.rays(s, th))
        self.uv = np.stack([1 + q[:, 0] / (r - 1), q[:, 1] / (c - 1)], -1)          # its place on the baked sheet of this car; 1 is added so 0 can mean none
        self.uv[(q[:, 0] < 0.5) | (q[:, 0] > r - 1.5), 1] = 0.5
        mid = (q[:, 1] < 1e-6) | (q[:, 1] > c - 1 - 1e-6)
        self.P[mid, 1] = 0
        self.N = skin.normal(self.P)
        self.N[mid, 1] = 0
        self.N = unit(self.N)
        A, B, C = (self.P[F[:, k]] for k in range(3))
        n = np.cross(B - A, C - A)
        area = np.linalg.norm(n, axis=1)
        F, n = F[area > 1e-10], n[area > 1e-10]
        flip = (n * self.N[F].mean(1)).sum(1) < 0
        F[flip] = F[flip][:, ::-1]
        self.F = F
        mc, mn = self.P[F].mean(1), unit(self.N[F].mean(1))
        self.label = np.full(len(F), "", dtype=object)
        for k in cuts:
            m = inside(fine(k.poly, k.step, True), k.view.to2(mc)) & ((mn @ k.view.d) < k.facing)
            if k.where is not None:
                m &= k.where(mc[:, 0], mc[:, 1], mc[:, 2])
            if k.only is not None:
                m &= np.isin(self.label, k.only)
            self.label[m] = k.label
        self.label[(self.label == "") & (mn[:, 2] < -0.75) & (mc[:, 2] < 0.45)] = "under"
        self.center, self.face_n = mc, mn

    def spread(self, names):
        """Every connected area without a label gets the name of the seed inside it. names: {name: (u, y, z)}."""
        open_ = np.flatnonzero(self.label == "")
        comp = components(self.F[open_], len(self.P))
        seeds = {k: self.center[open_] - np.array(p) for k, p in names.items()}
        taken = {}
        for k, d in seeds.items():
            c = comp[int(np.argmin((d * d).sum(1)))]
            if c in taken:
                print("[mesh] %s and %s are one piece: a cut line does not close" % (k, taken[c]))
                continue
            taken[c] = k
        for c in np.unique(comp):
            self.label[open_[comp == c]] = taken.get(c, "scrap")
        rest = (self.label == "scrap").sum()
        if rest:
            print("[mesh] %d faces in unnamed pieces, near %s" % (rest, np.round(self.center[self.label == "scrap"].mean(0), 2)))


def components(F, n):
    """Component number of every face, joined over shared edges."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    key = e[:, 0].astype(np.int64) * n + e[:, 1]
    face = np.tile(np.arange(len(F)), 3)
    o = np.argsort(key, kind="stable")
    k, face = key[o], face[o]
    same = np.flatnonzero(k[1:] == k[:-1])
    a, b = face[same], face[same + 1]
    c = np.arange(len(F))
    while True:
        m = np.minimum(c[a], c[b])
        d = c.copy()
        np.minimum.at(d, a, m)
        np.minimum.at(d, b, m)
        d = d[d]
        if (d == c).all():
            return c
        c = d


# ---------------------------------------------------------------- parts
class Part:
    """Triangles with exact normals, texture coordinates, material slot and picture layer. Corners that differ are split."""

    def __init__(self, P=None, N=None, F=None, slot="paint", uv=None, layer=0):
        self.P = np.zeros((0, 3)) if P is None else np.asarray(P, float)
        self.F = np.zeros((0, 3), int) if F is None else np.asarray(F, int)
        self.N = np.zeros((0, 3)) if P is None else (face_normals(self.P, self.F) if N is None else np.asarray(N, float))
        n = len(self.P)
        self.uv = np.zeros((n, 2)) if uv is None else np.asarray(uv, float)
        self.slot = np.full(n, slot, dtype=object)
        self.layer = np.full(n, layer, int)
        self.tag = np.zeros(n, int)                   # which body panel, for a panel of another color

    def __add__(self, o):
        r = Part()
        r.P, r.N, r.uv = np.concatenate([self.P, o.P]), np.concatenate([self.N, o.N]), np.concatenate([self.uv, o.uv])
        r.slot, r.layer, r.tag = np.concatenate([self.slot, o.slot]), np.concatenate([self.layer, o.layer]), np.concatenate([self.tag, o.tag])
        r.F = np.concatenate([self.F, o.F + len(self.P)])
        return r

    def copy(self):
        return self + Part()

    def moved(self, fn=None, by=None, turn=None):
        r = self.copy()
        if turn is not None:
            r.P, r.N = r.P @ np.asarray(turn).T, r.N @ np.asarray(turn).T
            if np.linalg.det(turn) < 0:
                r.F = r.F[:, ::-1]
        if by is not None:
            r.P = r.P + np.asarray(by)
        if fn is not None:
            r.P = fn(r.P)
            r.N = face_normals(r.P, r.F)
        return r

    def mirrored(self):
        r = self.copy()
        r.P = r.P * [1, -1, 1]
        r.N = r.N * [1, -1, 1]
        m = (r.slot == "paint") & (np.abs(r.uv[:, 0]) >= 1)
        r.uv[m, 0] *= -1                                         # below 0: the mirrored half
        r.F = r.F[:, ::-1]
        return r

    def both(self):
        return self + self.mirrored()

    def set(self, **k):
        for a, v in k.items():
            getattr(self, a)[:] = v
        return self

    def turned(self):
        """Other winding, same normals: after a mirroring."""
        r = self.copy()
        r.F = r.F[:, ::-1]
        return r

    def flipped(self):
        r = self.copy()
        r.F, r.N = r.F[:, ::-1], -r.N
        return r


def join(parts):
    r = Part()
    for p in parts:
        r = r + p
    return r


def face_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    out = np.zeros_like(P)
    for k in range(3):
        np.add.at(out, F[:, k], n)
    return unit(out)


def pick(d, labels, slot, offset=None, layer=0, uv=None, normals=True):
    """The faces with these labels as a Part; offset: fn(P, N) -> P moves them."""
    m = np.isin(d.label, labels if isinstance(labels, (list, tuple, set)) else [labels])
    F = d.F[m]
    use, inv = np.unique(F, return_inverse=True)
    P, N = d.P[use], d.N[use]
    F = inv.reshape(-1, 3)
    if offset is not None:
        Q = offset(P, N)
        part = Part(Q, None if normals else N, F, slot, layer=layer)
    else:
        part = Part(P, N, F, slot, layer=layer)
    if uv is not None:
        part.uv = uv(part.P)
    elif slot == "paint" and offset is None:
        part.uv = d.uv[use]
    return part


def panel(d, labels, slot, edge, base_too=True):
    """The faces with these labels, and along their border an edge that rolls inward.
    edge(label on the other side) -> None or (radius, depth, direction or None, slot of the wall or None).
    base_too=False: only that edge."""
    lab = [labels] if isinstance(labels, str) else list(labels)
    m = np.isin(d.label, lab)
    F = d.F[m]
    n = len(d.P)
    e = np.concatenate([d.F[:, [0, 1]], d.F[:, [1, 2]], d.F[:, [2, 0]]])
    own = np.tile(m, 3)
    other = np.tile(np.arange(len(d.F)), 3)
    key = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * n + np.maximum(e[:, 0], e[:, 1])
    o = np.argsort(key, kind="stable")
    k = key[o]
    pair = np.flatnonzero(k[1:] == k[:-1])
    a, b = o[pair], o[pair + 1]
    border = [(x, y) for x, y in ((a, b), (b, a))]
    mine = np.concatenate([x[own[x] & ~own[y]] for x, y in border])
    theirs = np.concatenate([y[own[x] & ~own[y]] for x, y in border])
    use, inv = np.unique(F, return_inverse=True)
    base = Part(d.P[use], d.N[use], inv.reshape(-1, 3), slot)
    if slot == "paint":
        base.uv = d.uv[use]
    if not len(mine):
        return base
    want = [edge(d.label[other[t]]) for t in theirs]
    keep = np.array([w is not None for w in want])
    mine, want = mine[keep], [w for w in want if w is not None]
    if not len(mine):
        return base
    E = e[mine]
    vs, ei = np.unique(E, return_inverse=True)
    ei = ei.reshape(-1, 2)
    P, N = d.P[vs], d.N[vs]
    t = d.P[E[:, 1]] - d.P[E[:, 0]]
    out = np.zeros((len(vs), 3))
    en = np.cross(unit(t), d.N[E].mean(1)) * np.linalg.norm(t, axis=1, keepdims=True)       # away from the panel
    np.add.at(out, ei[:, 0], en)
    np.add.at(out, ei[:, 1], en)
    out = unit(out - (out * N).sum(1, keepdims=True) * N)
    out[P[:, 1] < 1e-7, 1] = 0
    rad, dep, way = np.zeros(len(vs)), np.zeros(len(vs)), np.zeros((len(vs), 3))
    wall = np.full(len(vs), None, dtype=object)
    for (i, j), w in zip(ei, want):
        for v in (i, j):
            if w[1] >= dep[v]:
                rad[v], dep[v] = w[0], w[1]
                way[v] = -N[v] if w[2] is None else w[2]
                wall[v] = w[3]
    way = unit(way)
    r = rad[:, None]
    c = len(vs)
    big = rad.max() > 0.004
    steps = [0.0, 0.35, 0.7, 1.0] if big else [0.0, 1.0]
    rings, normals = [], []
    for s in steps:
        g = s * np.pi / 2
        rings.append(P + r * np.sin(g) * out + r * (1 - np.cos(g)) * way)
        normals.append(unit(np.cos(g) * N + np.sin(g) * out))
    rings.append(P + r * out + np.maximum(dep, rad + 1e-3)[:, None] * way)
    normals.append(normals[-1])
    G = []
    for q in range(len(rings) - 1):
        i, j = ei[:, 0], ei[:, 1]
        G += [np.stack([j + q * c, i + q * c, i + (q + 1) * c], -1), np.stack([j + q * c, i + (q + 1) * c, j + (q + 1) * c], -1)]
    roll = Part(np.concatenate(rings), np.concatenate(normals), np.concatenate(G), slot)
    if slot == "paint":
        roll.uv = np.tile(d.uv[vs], (len(rings), 1))
        roll.layer[c:] = 1                                       # the baked correction fades out over the edge
    # one mesh with the panel: the border is shared
    back = {int(v): k for k, v in enumerate(use)}
    first = np.array([back[int(v)] for v in vs])
    if not base_too:
        if any(w is not None for w in wall):
            roll.slot[(len(rings) - 1) * c:] = [w or slot for w in wall]
        return roll
    q = base + roll
    q.F = np.where((q.F >= len(use)) & (q.F < len(use) + c), first[np.clip(q.F - len(use), 0, c - 1)], q.F)
    if any(w is not None for w in wall):
        for v in range(c):
            if wall[v] is not None:
                q.slot[len(use) + (len(rings) - 1) * c + v] = wall[v]
    return q


# ---------------------------------------------------------------- simple shapes
def grid(P, slot, N=None, uv=None, layer=0, wrap=False):
    """A sheet from rows of points (a, b, 3)."""
    P = np.asarray(P, float)
    a, b = P.shape[:2]
    i = np.arange(a * b).reshape(a, b)
    if wrap:
        i = np.concatenate([i, i[:, :1]], 1)
    f = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    A = P.reshape(-1, 3)
    n = np.cross(A[f[:, 1]] - A[f[:, 0]], A[f[:, 2]] - A[f[:, 0]])
    f = f[np.linalg.norm(n, axis=1) > 1e-12]
    return Part(A, None if N is None else np.asarray(N, float).reshape(-1, 3), f, slot, None if uv is None else np.asarray(uv, float).reshape(-1, 2), layer)


def tube(line, r, slot, k=8, cap=True, flat=1.0, up=(0, 0, 1), closed=False):
    """A round bar along a line; flat: squashes it along `up`."""
    p = np.asarray(line, float)
    t = unit((np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else np.gradient(p, axis=0))
    r = np.broadcast_to(r, (len(p),))
    a = unit(np.cross(t, up))
    b = np.cross(a, t)
    g = np.arange(k) * 2 * np.pi / k
    q = p[:, None] + r[:, None, None] * (np.cos(g)[None, :, None] * a[:, None] + flat * np.sin(g)[None, :, None] * b[:, None])
    if closed:
        q = np.concatenate([q, q[:1]])
    s = grid(q, slot, wrap=True)
    if cap and not closed:
        for e, sign in ((0, 1), (-1, -1)):
            ring = q[e][::sign]
            m = len(ring)
            s = s + Part(np.concatenate([ring, ring.mean(0)[None]]), None, np.stack([np.arange(m), (np.arange(m) + 1) % m, np.full(m, m)], -1), slot)
    return outward(s)


def outward(part):
    """Turns a closed shape so its faces look away from its middle."""
    c = part.P.mean(0)
    A, B, C = (part.P[part.F[:, k]] for k in range(3))
    n = np.cross(B - A, C - A)
    if (n * ((A + B + C) / 3 - c)).sum() < 0:
        part.F, part.N = part.F[:, ::-1], -part.N
    return part


def lathe(profile, k, slot, axis="y", arc=(0, 2 * np.pi), uv=None, layer=0, sharp=30):
    """Turns (radius, along) points around an axis through 0. The surface looks to the left of the way the points go: along the
    axis when they go outward, outward when they go back down it. Corners sharper than `sharp` degrees stay corners."""
    p = np.asarray(profile, float)
    d = unit(np.diff(p, axis=0))
    runs, cur = [], [0]
    for i in range(1, len(p) - 1):
        cur.append(i)
        if (d[i - 1] * d[i]).sum() < np.cos(np.radians(sharp)):
            runs.append(cur)
            cur = [i]
    runs.append(cur + [len(p) - 1])
    full = abs(arc[1] - arc[0] - 2 * np.pi) < 1e-9
    g = np.linspace(arc[0], arc[1], k + 1)
    out = Part()
    for run in runs:
        q = p[run]
        t = unit(np.gradient(q, axis=0)) if len(q) > 1 else d[:1]
        P = np.stack([q[:, None, 0] * np.cos(g), np.repeat(q[:, 1:], k + 1, 1), q[:, None, 0] * np.sin(g)], -1)
        N = np.stack([-t[:, None, 1] * np.cos(g), np.repeat(t[:, :1], k + 1, 1), -t[:, None, 1] * np.sin(g)], -1)
        s = grid(P, slot, N, None if uv is None else uv(np.repeat(np.array(run)[:, None], k + 1, 1), np.broadcast_to(g, P.shape[:2])), layer)
        A, B, C = (s.P[s.F[:, j]] for j in range(3))
        n = np.cross(B - A, C - A)
        if (n * s.N[s.F].mean(1)).sum() < 0:
            s.F = s.F[:, ::-1]
        out = out + s
    if axis == "x":
        out = out.moved(turn=[[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
    if axis == "z":
        out = out.moved(turn=[[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    _ = full
    return out


def box(center, size, r, slot, k=2, turn=None):
    """A block with rounded edges."""
    n = k + 1
    g = np.linspace(-1, 1, 2 * n)
    half = np.asarray(size, float) / 2
    r = min(r, half.min() * 0.98)
    core = half - r
    a = np.tan(np.linspace(-np.pi / 4, 0, n))
    line = np.concatenate([a, -a[::-1]])
    side = np.concatenate([-np.ones(n), np.ones(n)])
    out = Part()
    for ax in range(3):
        for s in (-1, 1):
            b, c = (ax + 1) % 3, (ax + 2) % 3
            U, V = np.meshgrid(np.arange(2 * n), np.arange(2 * n), indexing="ij")
            d = np.zeros((2 * n, 2 * n, 3))
            d[..., ax] = s
            d[..., b] = np.where(np.isin(U, (n - 1, n)), 0, line[U])
            d[..., c] = np.where(np.isin(V, (n - 1, n)), 0, line[V])
            d = unit(d)
            q = np.zeros_like(d)
            q[..., ax] = s * core[ax]
            q[..., b] = side[U] * core[b]
            q[..., c] = side[V] * core[c]
            f = grid(q + r * d, slot, d)
            A, B, C = (f.P[f.F[:, j]] for j in range(3))
            if (np.cross(B - A, C - A) * f.N[f.F].mean(1)).sum() < 0:
                f.F = f.F[:, ::-1]
            out = out + f
    _ = g
    if turn is not None:
        out = out.moved(turn=turn)
    return out.moved(by=center)


def rot(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    m = {"u": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}
    return np.array(m[axis], float)
