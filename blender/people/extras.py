"""Pieces that no CC0 pack has, made here from the body they go on: hood, backpack, headphones, cap, headscarf, turban.

Blender axes: +x the person's left, -y the way they face, +z up. Every piece is a grid of points bent around the body, so
it fits whoever wears it. Cloth pieces take their bone weights from what they lie on.
"""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


class Body:
    """What the pieces are fitted to: rays against everything worn so far, and the weights of the nearest point."""

    def __init__(self, pieces, hair):
        use = [p for p in pieces if p.part != hair]
        self.v = np.concatenate([p.v for p in use])
        off = np.cumsum([0] + [len(p.v) for p in use])
        self.tri = np.concatenate([p.tri + o for p, o in zip(use, off)])
        self.bones = np.concatenate([p.bones for p in use])
        self.weights = np.concatenate([p.weights for p in use])
        self.tree = BVHTree.FromPolygons(self.v.tolist(), self.tri.tolist())
        self.kd = KDTree(len(self.v))
        for i, q in enumerate(self.v):
            self.kd.insert(q, i)
        self.kd.balance()

    def ray(self, at, to, far=1.0):
        d = Vector(to).normalized()
        hit = self.tree.ray_cast(Vector(at), d, far)
        return None if hit[0] is None else np.array(hit[0])

    def out(self, at, to, far):
        """The last surface on the way out from a point inside: cloth over skin, but no arm beside it."""
        d = np.array(to, float)
        d /= np.linalg.norm(d)
        at = np.array(at, float)
        last, gone = None, 0.0
        while gone < far:
            hit = self.ray(at + d * gone, d, far - gone)
            if hit is None:
                break
            gone = float((hit - at) @ d) + 1e-4
            last = hit
        return last

    def near(self, pts):
        i = np.array([self.kd.find(Vector(p))[1] for p in pts])
        return self.bones[i], self.weights[i]


def grid(P, wrap_u=False, thick=0.0, uv=(1.0, 1.0)):
    """Points (rows, columns, 3) to triangles with a texture place each. `thick` adds an inside and closes the rims."""
    P = np.asarray(P, float)
    R, C = P.shape[:2]
    a = np.roll(P, -1, 1) - np.roll(P, 1, 1) if wrap_u else np.gradient(P, axis=1)
    b = np.gradient(P, axis=0)
    n = np.cross(a, b)
    n /= np.linalg.norm(n, axis=2)[..., None] + 1e-9
    sheets = [(P, n, 1)] + ([(P - n * thick, -n, -1)] if thick else [])
    V, N, T, U = [], [], [], []
    for S, m, way in sheets:
        o = sum(len(x) for x in V)
        V.append(S.reshape(-1, 3)), N.append(m.reshape(-1, 3))
        for r in range(R - 1):
            for c in range(C if wrap_u else C - 1):
                d = (c + 1) % C
                q = [o + r * C + c, o + r * C + d, o + (r + 1) * C + d, o + (r + 1) * C + c]
                w = [(c / C * uv[0], r / R * uv[1]), ((c + 1) / C * uv[0], r / R * uv[1]), ((c + 1) / C * uv[0], (r + 1) / R * uv[1]), (c / C * uv[0], (r + 1) / R * uv[1])]
                if way < 0:
                    q, w = q[::-1], w[::-1]
                T += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
                U += [[w[0], w[1], w[2]], [w[0], w[2], w[3]]]
    if thick:
        k = R * C
        rims = [[r * C + c for c in range(C)] for r in (0, R - 1)] + ([] if wrap_u else [[r * C + c for r in range(R)] for c in (0, C - 1)])
        for j, rim in enumerate(rims):
            close = wrap_u and j < 2
            for i in range(len(rim) if close else len(rim) - 1):
                p, q = rim[i], rim[(i + 1) % len(rim)]
                f = [[p, q, q + k], [p, q + k, p + k]]
                if j in (0, 3):
                    f = [x[::-1] for x in f]
                T += f
                U += [[(0.0, 0.0), (0.02, 0.0), (0.02, 0.02)], [(0.0, 0.0), (0.02, 0.02), (0.0, 0.02)]]
    return np.concatenate(V).astype(np.float32), np.concatenate(N).astype(np.float32), np.array(T, np.int32), np.array(U, np.float32)


def join(parts):
    V, N, T, U = [], [], [], []
    o = 0
    for v, n, t, u in parts:
        V.append(v), N.append(n), T.append(t + o), U.append(u)
        o += len(v)
    return np.concatenate(V), np.concatenate(N), np.concatenate(T), np.concatenate(U)


def outward(m, centre):
    """Turn a closed shape round if its triangles look inside."""
    v, n, t, u = m
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    if (f * (v[t].mean(axis=1) - centre)).sum() < 0:
        return v, -n, t[:, ::-1].copy(), u[:, ::-1].copy()
    return m


def tube(path, r, around=8, flat=1.0, side=None, closed=False):
    """A round (or flattened) tube along points. `side` per point: the direction across, for straps."""
    path = np.asarray(path, float)
    d = np.gradient(path, axis=0) if not closed else np.roll(path, -1, 0) - np.roll(path, 1, 0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
    r = np.broadcast_to(np.asarray(r, float), (len(path),))
    side = np.array([np.cross(x, (0, 0, 1) if abs(x[2]) < 0.9 else (0, 1, 0)) for x in d]) if side is None else np.asarray(side, float)
    side = side - (side * d).sum(axis=1)[:, None] * d
    side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    up = np.cross(d, side)
    a = np.linspace(0, 2 * math.pi, around, endpoint=False)
    P = np.array([[p + s * math.cos(t) * k + w * math.sin(t) * k * flat for t in a] for p, s, w, k in zip(path, side, up, r)])
    if closed:
        P = np.concatenate([P, P[:1]])
    v, n, t, u = grid(P, wrap_u=True, uv=(0.3, 1.0))
    c = np.repeat(path if not closed else np.concatenate([path, path[:1]]), around, axis=0)
    n = v - c
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    if (f * n[t[:, 0]]).sum() < 0:
        t, u = t[:, ::-1].copy(), u[:, ::-1].copy()
    return v, n.astype(np.float32), t, u


def box(size, bevel, at, n=5, bulge=0.0):
    """A soft box: a sphere pushed out to the walls. size = width, depth, height."""
    R, C = 4 * n, 8 * n
    P = np.zeros((R + 1, C, 3))
    h = np.array(size) / 2
    for r in range(R + 1):
        th = math.pi * r / R
        for c in range(C):
            ph = 2 * math.pi * c / C
            d = np.array([math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)])
            s = np.sign(d) * np.abs(d) ** 0.32
            q = s / max(np.abs(s).max(), 1e-6)
            inner = h - bevel
            k = np.clip(q * h, -inner, inner)
            away = d / (np.linalg.norm(d) + 1e-9)
            P[r, c] = k + away * bevel
            P[r, c, 1] *= 1 + bulge * (1 - (P[r, c, 0] / h[0]) ** 2) * (1 - (P[r, c, 2] / h[2]) ** 2)
    m = grid(P + np.array(at), wrap_u=True, uv=(0.6, 0.6))
    v, nn, t, u = outward(m, np.array(at))
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    nn = np.zeros_like(v)
    for k in range(3):
        np.add.at(nn, t[:, k], f)
    nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-9
    return v, nn.astype(np.float32), t, u


def smooth_closed(r, times=2):
    for _ in range(times):
        r = (np.roll(r, 1, -1) + 2 * r + np.roll(r, -1, -1)) / 4
    return r


# ---------- what goes on people ----------


def make(Piece, name, part, mesh, bones, weights, flat, **more):
    v, n, t, u = mesh
    p = Piece(name, part, v.astype(np.float32), t.astype(np.int32), u.astype(np.float32), bones, weights, flat=flat, **more)
    p.normals = n
    return p


def on(count, *pairs):
    b, w = np.zeros((count, 4), np.int32), np.zeros((count, 4), np.float32)
    for k, (bone, weight) in enumerate(pairs):
        b[:, k], w[:, k] = bone, weight
    return b, w


def hood(body, neck, top):
    """A hood that lies on the back and its edge round the neck. Drawn thickest behind, thin at the throat."""
    rows = []
    M, K = 40, 14
    base = np.array(neck)
    for i in range(M + 1):
        a = -math.pi + 2 * math.pi * i / M  # 0 = behind
        back = (1 + math.cos(a)) / 2
        b2 = back ** 1.4
        c = base + np.array([math.sin(a) * (0.074 + 0.026 * back), math.cos(a) * (0.064 + 0.044 * back) + 0.004, -0.036 + 0.030 * back])
        out = np.array([math.sin(a), math.cos(a), 0])
        r, tall = 0.010 + 0.022 * b2, 0.016 + 0.024 * b2
        ring = []
        for k in range(K):
            t = 2 * math.pi * k / K
            x, y = math.cos(t), math.sin(t)
            # Behind, the lower half hangs down the back like a pouch.
            drop = 0.12 * b2 * max(0.0, -y) ** 1.1
            fold = (0.005 * math.sin(3 * t + 7 * a) + 0.004 * math.sin(2 * t - 11 * a)) * back
            ring.append(c + out * (r * x + 0.012 * b2 * max(0.0, -y) + fold) + np.array([0, 0, tall * y - drop]))
        rows.append(ring)
    m = grid(np.array(rows), wrap_u=True, uv=(0.5, 1.0))
    f = np.array(rows).mean(axis=1)
    v, n, t, u = m
    c = np.repeat(f, K, axis=0)
    if (np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]) * (v[t[:, 0]] - c[t[:, 0]])).sum() < 0:
        t, u, n = t[:, ::-1].copy(), u[:, ::-1].copy(), -n
    if (n * (v - c)).sum() < 0:
        n = -n
    return v, n, t, u


def torso_point(body, x, z, front, lift):
    p = body.ray((x, -0.6 if front else 0.6, z), (0, 1 if front else -1, 0))
    return None if p is None else p + np.array([0, -lift if front else lift, 0])


def backpack(body, joint, size=(0.29, 0.15, 0.42)):
    shoulder = (np.array(joint("upperarm_l")) + np.array(joint("upperarm_r"))) / 2
    top = shoulder[2] + 0.015
    zc = top - size[2] / 2 - 0.01
    ys = [p[1] for z in np.linspace(zc - 0.15, zc + 0.12, 7) for x in (-0.06, 0, 0.06) if (p := torso_point(body, x, z, False, 0)) is not None]
    back = max(ys) + 0.004
    at = (0, back + size[1] / 2, zc)
    parts = [box(size, 0.05, at, 5, 0.12)]
    parts.append(box((size[0] * 0.78, 0.06, size[2] * 0.42), 0.025, (0, back + size[1] + 0.012, zc - size[2] * 0.2), 3, 0.25))
    straps = []
    zs = top - 0.13
    low = zc - size[2] * 0.16
    for s in (-1, 1):
        rows = []
        # Where the ribbon runs, and from where it is laid on the body: over the shoulder, down the chest, round under the arm.
        stops = []
        for g in np.linspace(-0.9, 1.45, 15):
            stops.append(((s * 0.093, 0.0, zs), (0, -math.sin(g), math.cos(g)), (1, 0, 0), 0.028, 0.3))
        for t in np.linspace(0.0, 1.0, 14):
            z = zs - (zs - low) * t
            stops.append(((s * (0.093 + 0.03 * t ** 2), 0.0, z), (0, -1, 0), (1, 0, 0.25 * s * t), 0.028 - 0.012 * t, 0.3))
        for a in np.linspace(0.2, 1.0, 8):
            g = a * math.pi / 2 * 1.25
            d = np.array([-s * math.sin(g), math.cos(g), 0])
            mid = np.array([s * 0.03, 0.02, low - 0.05 * a])
            stops.append((tuple(mid), tuple(-d), (0, 0, 1), 0.014, 0.27))
        for at, to, across, half, far in stops:
            w = np.array(across, float)
            w /= np.linalg.norm(w)
            if abs(w[2]) > 0.9:
                w = w * -s
            row = []
            for k in np.linspace(-1, 1, 5):
                q = np.array(at) + w * k * half
                hit = body.out(q, to, far)
                row.append(None if hit is None else hit + np.array(to, float) / np.linalg.norm(to) * 0.010)
            if all(x is not None for x in row):
                rows.append(row)
        rows = np.array(rows)
        for _ in range(3):
            rows[1:-1] = (rows[:-2] + 2 * rows[1:-1] + rows[2:]) / 4
        m = grid(rows, thick=0.006, uv=(0.1, 1.0))
        c = np.array([0, 0.03, rows[..., 2].mean()])
        n0 = m[1][: rows.shape[0] * 5]
        if (n0 * (rows.reshape(-1, 3) - c)).sum() < 0:
            m = grid(rows[:, ::-1], thick=0.006, uv=(0.1, 1.0))
        straps.append(m)
    handle = [np.array([math.sin(a) * 0.035, back + 0.045, top - 0.012 + math.cos(a) * 0.035]) for a in np.linspace(-1.5, 1.5, 7)]
    parts.append(tube(handle, 0.007, 6))
    return parts, straps, back, zc, size


def dome(body, centre, lift, rows, cols, tilt, low):
    """Points on a shell around the head: from the crown down to `low` (angle from straight up), `lift` off the skin."""
    P = np.zeros((rows, cols, 3))
    R = np.zeros((rows, cols))
    c = np.array(centre)
    ct, st = math.cos(tilt), math.sin(tilt)
    D = np.zeros((rows, cols, 3))
    for r in range(rows):
        th = 0.02 + (low - 0.02) * r / (rows - 1)
        for k in range(cols):
            a = 2 * math.pi * k / cols  # 0 = front
            d = np.array([math.sin(th) * math.sin(a), -math.sin(th) * math.cos(a), math.cos(th)])
            d = np.array([d[0], d[1] * ct - d[2] * st, d[1] * st + d[2] * ct])
            hit = body.ray(c + d * 0.4, -d, 0.4)
            R[r, k] = 0.1 if hit is None else np.linalg.norm(hit - c)
            D[r, k] = d
    R = smooth_closed(R, 4)
    for _ in range(2):
        R[1:-1] = (R[:-2] + 2 * R[1:-1] + R[2:]) / 4
    P = c + D * (R + lift)[..., None]
    return P, D


def cap(body, head, tall):
    c = (0, head[1] - 0.012, tall - 0.092)
    P, D = dome(body, c, 0.013, 12, 40, -0.2, 1.5)
    crown = grid(P, wrap_u=True, thick=0.003, uv=(0.5, 0.35))
    rim = P[-1]
    front = [k for k in range(40) if k <= 7 or k >= 33]
    front.sort(key=lambda k: (k + 20) % 40)
    rows = []
    for t in np.linspace(0, 1, 7):
        row = []
        for k in front:
            a = ((k + 20) % 40 - 20) / 7.0
            e = rim[k]
            reach = 0.078 * math.sqrt(max(0.0, 1 - (abs(a) / 1.02) ** 2.6))
            row.append(e + np.array([0, -reach * t, 0.004 - 0.020 * t * t - 0.012 * a * a * t]))
        rows.append(row)
    visor = grid(np.array(rows), thick=0.004, uv=(0.3, 0.2))
    button = box((0.016, 0.016, 0.008), 0.004, P[0].mean(axis=0) + np.array([0, 0, 0.002]), 2)
    return [crown, visor, button]


def scarf(body, head, neck, tall):
    """A headscarf: tight over the hair, open at the face, laid round the neck and over the chest."""
    cols, rows = 56, 26
    c = np.array([0, head[1] - 0.006, tall - 0.125])
    P = np.zeros((rows, cols, 3))
    crown_rows = 15
    Q, _ = dome(body, c, 0.012, crown_rows, cols, 0.0, 2.25)
    P[:crown_rows] = Q
    # From the jaw down it is a soft collar that gets wider over the shoulders.
    last = Q[-1]
    z0 = last[:, 2].mean()
    zend = neck[2] - 0.075
    for i, r in enumerate(range(crown_rows, rows)):
        t = (i + 1) / (rows - crown_rows)
        z = z0 * (1 - t) + zend * t
        for k in range(cols):
            a = 2 * math.pi * k / cols
            d = np.array([math.sin(a), -math.cos(a), 0])
            ax = np.array([0, neck[1] * t + c[1] * (1 - t), z])
            hit = body.ray(ax + d * 0.45, -d, 0.45)
            skin = 0.07 if hit is None else min(0.17 + 0.05 * abs(d[0]), np.linalg.norm(hit - ax))
            flare = 0.074 + 0.065 * t ** 1.5
            fold = 0.006 * t * math.sin(5 * a + 9 * t) + 0.004 * math.sin(11 * a - 6 * t)
            P[r, k] = ax + d * (max(skin + 0.016 + 0.018 * t, flare) + fold)
    band = P[crown_rows - 3:, :, :]
    for _ in range(3):
        band[1:-1] = (band[:-2] + 2 * band[1:-1] + band[2:]) / 4
    # The opening: an oval in front of the face. Points inside it are drawn to its edge.
    face = np.array([0, tall - 0.128])
    half = np.array([0.064, 0.088])
    inside = np.zeros((rows, cols), bool)
    for r in range(rows):
        for k in range(cols):
            p = P[r, k]
            if p[1] < c[1] - 0.01:
                e = (np.array([p[0], p[2]]) - face) / half
                l = np.hypot(*e)
                if l < 1:
                    inside[r, k] = True
                    if l > 0.72:
                        q = face + (np.array([p[0], p[2]]) - face) / l
                        hit = body.ray((q[0], -0.6, q[1]), (0, 1, 0))
                        P[r, k] = np.array([q[0], (p[1] if hit is None else hit[1] - 0.007), q[1]])
                        inside[r, k] = False
    v, n, t, u = grid(P, wrap_u=True, uv=(1.0, 0.8))
    keep = ~inside.reshape(-1)[t].any(axis=1)
    t, u = t[keep], u[keep]
    f = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    axis = np.stack([np.zeros(len(v)), np.full(len(v), c[1]), v[:, 2]], axis=1)
    if (f * (v[t[:, 0]] - axis[t[:, 0]])).sum() < 0:
        t, u, n = t[:, ::-1].copy(), u[:, ::-1].copy(), -n
    return v, n, t, u


def turban(body, head, tall):
    c = np.array([0, head[1] - 0.008, tall - 0.105])
    P, D = dome(body, c, 0.031, 10, 40, -0.05, 1.3)
    parts = [grid(P, wrap_u=True, uv=(0.5, 0.4))]
    for i, (tilt, roll, z, r) in enumerate([(0.30, 0.16, 0.000, 0.021), (0.28, -0.18, 0.016, 0.021), (0.24, 0.26, 0.032, 0.020), (0.18, -0.28, 0.046, 0.019), (0.12, 0.16, 0.056, 0.017)]):
        ring = []
        for k in range(44):
            a = 2 * math.pi * k / 44
            d = np.array([math.sin(a), -math.cos(a), 0])
            h = z + 0.012 + tilt * 0.105 * (-d[1]) + roll * 0.09 * d[0]
            at = c + np.array([0, 0, h])
            hit = body.ray(at + d * 0.35, -d, 0.35)
            ring.append(at + d * ((0.075 if hit is None else np.linalg.norm(hit - at)) + 0.012))
        ring = np.array(ring)
        for _ in range(4):
            ring = (np.roll(ring, 1, 0) + 2 * ring + np.roll(ring, -1, 0)) / 4
        parts.append(tube(ring, r, 9, 0.62, np.array([[0, 0, 1.0]] * 44), closed=True))
    return parts


def beard(pieces, part, Piece, head, tall):
    """A short full beard: the skin of the jaw once more, a little further out in three layers, with strands cut out."""
    skin = next(p for p in pieces if p.part == part["SKIN"])
    v = skin.v
    mouth, ear = tall - 0.178, head[1] + 0.005
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2] - mouth
    # How far inside the beard a point is, meters: below a line from the ear to the corner of the mouth, not on the lips.
    front = np.clip((ear - y) / 0.09, 0, 1)
    line = 0.062 * (1 - front) ** 1.3 + 0.006
    line = np.where(x < 0.034, np.maximum(line, 0.020), line)
    inside = np.minimum(line - z, z + 0.075)
    inside = np.minimum(inside, ear + 0.004 - y)
    lips = 1 - np.sqrt((x / 0.030) ** 2 + ((z + 0.002) / 0.0115) ** 2)
    inside = np.where(lips > -0.12, np.minimum(inside, -0.002), inside)
    grow = np.clip(inside / 0.014, 0, 1)
    f = np.flatnonzero((grow[skin.tri] > 0).any(axis=1))
    out = []
    for k, far in enumerate((0.0022, 0.0048, 0.0075)):
        p = skin.keep(f)
        used = np.unique(skin.tri[f])
        n = p.normals / (np.linalg.norm(p.normals, axis=1)[:, None] + 1e-9)
        down = np.array([0, -0.2, -0.6])
        p.v = (p.v + n * ((far + 0.002) * grow[used] - 0.002)[:, None] + down * (far * 0.7 * grow[used])[:, None]).astype(np.float32)
        q = p.v[p.tri]
        p.uv = np.stack([np.arctan2(q[..., 0], ear + 0.02 - q[..., 1]) * 1.3 % 4 + 0.13 * k, q[..., 2] * 4.5], axis=-1).astype(np.float32)
        p.uv -= np.floor(p.uv.min(axis=1, keepdims=True))
        p.part, p.name, p.color, p.normal, p.ao, p.tint, p.density, p.blink, p.flat = part["HAIR"], f"beard{k}", "own:strands", None, None, True, 1.6, None, None
        out.append(p)
    return out


def headphones(body, head, tall):
    ear = tall - 0.135
    parts = []
    xs = []
    for s in (-1, 1):
        p = body.ray((s * 0.4, head[1] + 0.012, ear), (-s, 0, 0))
        xs.append(0.085 if p is None else abs(p[0]))
    w = max(xs) + 0.012
    cy = head[1] + 0.012
    for s in (-1, 1):
        a = np.linspace(0, 2 * math.pi, 20, endpoint=False)
        for r0, d0, d1 in ((0.036, 0.0, 0.016), (0.031, 0.016, 0.027)):
            ring = np.array([[[s * (w - 0.014 + d), cy + math.cos(t) * r * 0.86, ear + math.sin(t) * r] for t in a] for d, r in ((d0, r0 * 0.75), (d0 + 0.002, r0 * 0.97), ((d0 + d1) / 2, r0), (d1 - 0.002, r0 * 0.95), (d1, r0 * 0.7), (d1, 0.002))])
            parts.append(outward(grid(ring, wrap_u=True, uv=(0.2, 0.2)), np.array([s * (w - 0.004), cy, ear])))
    band = []
    H = tall + 0.012
    for t in np.linspace(-1, 1, 25):
        a = t * math.pi / 2
        band.append([math.sin(a) * (w + 0.004), cy - 0.004, ear + 0.02 + math.cos(a) ** 0.75 * (H - ear - 0.012)])
    parts.append(tube(np.array(band), 0.012, 8, 0.36, np.array([[0, 1.0, 0]] * 25)))
    return parts


def dress(name, s, pieces, rig, bones, Piece, part):
    want = s.get("extras", [])
    if not want:
        return pieces
    body = Body(pieces, part["HAIR"])
    joint = lambda b: tuple(rig.data.bones[b].head_local)
    head, neck = joint("head"), joint("neck_01")
    tall = max(p.v[:, 2].max() for p in pieces if p.part == part["SKIN"])
    grey = (0.80, 0.80, 0.80)
    knit = dict(tint=True)
    out = list(pieces)
    if "beard" in want:
        out += beard(pieces, part, Piece, head, tall)
    H, NK, S3 = bones["head"], bones["neck_01"], bones["spine_03"]
    if "hoodie" in want:
        m = hood(body, neck, None)
        b, w = on(len(m[0]), (S3, 0.8), (NK, 0.2))
        out.append(make(Piece, "hood", part["TOP"], m, b, w, grey, **knit))
    if "backpack" in want:
        parts, straps, back, zc, size = backpack(body, joint)
        for m, what in ((join(parts), "pack"), (join(straps), "straps")):
            if what == "pack":
                b, w = on(len(m[0]), (S3, 0.55), (bones["spine_02"], 0.45))
            else:
                b, w = body.near(m[0])
                b, w = b.copy(), w.copy()
                # Straps stay with the chest: no arm may pull them along.
                keep = {bones[k] for k in ("spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r")}
                w = np.where(np.isin(b, list(keep)), w, 0)
                none = w.sum(axis=1) < 0.05
                b[none, 0], w[none, 0] = S3, 1
                w /= w.sum(axis=1)[:, None]
            out.append(make(Piece, what, part["PLAIN"], m, b.astype(np.int32), w.astype(np.float32), grey, **knit))
    if "cap" in want:
        m = join(cap(body, head, tall))
        out = [cut_hair(p, part, tall, head) for p in out]
        out.append(make(Piece, "cap", part["UNDER"], m, *on(len(m[0]), (H, 1.0)), grey, **knit))
    if "headscarf" in want:
        m = scarf(body, head, neck, tall)
        t = np.clip((m[0][:, 2] - (neck[2] - 0.01)) / (head[2] - neck[2] + 0.02), 0, 1)
        b, w = on(len(m[0]), (H, 1.0), (NK, 0.0), (S3, 0.0))
        w[:, 0] = t ** 1.2
        w[:, 1] = (1 - t ** 1.2) * np.clip((m[0][:, 2] - (neck[2] - 0.06)) / 0.07, 0, 1)
        w[:, 2] = 1 - w[:, 0] - w[:, 1]
        out.append(make(Piece, "headscarf", part["UNDER"], m, b, w, grey, **knit))
    if "turban" in want:
        m = join(turban(body, head, tall))
        out.append(make(Piece, "turban", part["UNDER"], m, *on(len(m[0]), (H, 1.0)), grey, **knit))
    if "headphones" in want:
        m = join(headphones(body, head, tall))
        out.append(make(Piece, "headphones", part["UNDER"], m, *on(len(m[0]), (H, 1.0)), (0.35, 0.35, 0.36), **knit))
    return out


def cut_hair(p, part, tall, head):
    """Under a cap the hair lies flat: what stands higher than the cap's edge goes in toward the skull."""
    if p.part != part["HAIR"] or p.v[:, 2].max() < tall - 0.05:
        return p
    c = np.array([0, head[1] - 0.012, tall - 0.115])
    d = p.v - c
    r = np.linalg.norm(d, axis=1)[:, None]
    up = np.clip((p.v[:, 2:3] - (tall - 0.115)) / 0.03, 0, 1)
    p.v = (c + d * (1 - up * np.clip(1 - 0.088 / np.maximum(r, 1e-6), 0, 1))).astype(np.float32)
    return p
