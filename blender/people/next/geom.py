"""Plain numpy and scipy: flattening, drawing triangles into pictures, normals. No Blender, runs on this PC."""
import json
import os

import numpy as np
import scipy.ndimage as ndi
import scipy.sparse as sp
import scipy.sparse.linalg as spl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HIGH = os.path.join(HERE, "high")
TMP = os.path.join(ROOT, ".tmp", "student")

norm = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)
lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 1e-9, None) ** (1 / 2.4) - 0.055)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def load(name):
    return dict(np.load(os.path.join(HIGH, name + ".npz"), allow_pickle=False))


def save(name, **k):
    np.savez_compressed(os.path.join(HIGH, name + ".npz"), **k)


def split(quads):
    """Quads to triangles, corners kept in order: returns triangles and which corners they took."""
    c = np.array([[0, 1, 2], [0, 2, 3]])
    return quads[:, c].reshape(-1, 3), c


def weld(keys):
    """Unique rows: (first index of each, number of the unique row for every row)."""
    _, first, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    return first, inv.reshape(-1)


def islands(tri, n):
    g = sp.coo_matrix((np.ones(len(tri) * 3), (tri.ravel(), np.roll(tri, 1, 1).ravel())), (n, n))
    return sp.csgraph.connected_components(g, False)[1]


def vertex_normals(v, tri):
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(v, dtype=np.float64)
    for k in range(3):
        for i in range(3):
            n[:, i] += np.bincount(tri[:, k], fn[:, i], len(v))
    return norm(n).astype(np.float32)


def flatten(v, tri, uv0, scale, rounds=200, hold=None):
    """As rigid as possible: every triangle keeps its shape and `scale` times its size. uv0 gives the start (no folds)."""
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    e1 = b - a
    x1 = np.linalg.norm(e1, axis=1)
    ex = e1 / np.maximum(x1, 1e-12)[:, None]
    e2 = c - a
    x2 = (e2 * ex).sum(1)
    y2 = np.linalg.norm(e2 - x2[:, None] * ex, axis=1)
    P = np.stack([np.zeros((len(tri), 2)), np.stack([x1, 0 * x1], 1), np.stack([x2, y2], 1)], 1) * scale[:, None, None]
    # keep the turning sense of the start
    s = uv0[tri]
    if np.sum((s[:, 1, 0] - s[:, 0, 0]) * (s[:, 2, 1] - s[:, 0, 1]) - (s[:, 1, 1] - s[:, 0, 1]) * (s[:, 2, 0] - s[:, 0, 0])) < 0:
        P[:, 2, 1] *= -1
    n = len(uv0)
    W = np.zeros((len(tri), 3))
    for k in range(3):
        p, q = P[:, (k + 1) % 3] - P[:, k], P[:, (k + 2) % 3] - P[:, k]
        W[:, (k + 1) % 3] = np.clip((p * q).sum(1) / np.maximum(np.abs(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]), 1e-12), 0.08, 12) / 2  # opposite edge (k+1,k+2)
    I, J, X = [], [], []
    for k in range(3):
        i, j, w = tri[:, k], tri[:, (k + 1) % 3], W[:, k]
        I += [i, j, i, j]
        J += [i, j, j, i]
        X += [w, w, -w, -w]
    L = sp.csc_matrix((np.concatenate(X), (np.concatenate(I), np.concatenate(J))), (n, n))
    pin = np.zeros(n)
    pin[0] = 1e-3
    if hold is not None:
        pin += hold
    solve = spl.factorized((L + sp.diags(pin)).tocsc())
    size = np.sqrt(np.abs((P[:, 1, 0] * P[:, 2, 1]).sum()) / max(1e-12, np.abs((s[:, 1, 0] - s[:, 0, 0]) * (s[:, 2, 1] - s[:, 0, 1]) - (s[:, 1, 1] - s[:, 0, 1]) * (s[:, 2, 0] - s[:, 0, 0])).sum()))
    uv0 = uv0 * size
    uv = uv0.copy()
    for _ in range(rounds):
        U = uv[tri]
        S = np.zeros((len(tri), 2, 2))
        for k in range(3):
            du = U[:, (k + 1) % 3] - U[:, k]
            dp = P[:, (k + 1) % 3] - P[:, k]
            S += W[:, k, None, None] * dp[:, :, None] * du[:, None, :]
        ang = np.arctan2(S[:, 0, 1] - S[:, 1, 0], S[:, 0, 0] + S[:, 1, 1])
        co, si = np.cos(ang), np.sin(ang)
        rhs = pin[:, None] * uv0
        for k in range(3):
            dp = P[:, (k + 1) % 3] - P[:, k]
            r = np.stack([co * dp[:, 0] - si * dp[:, 1], si * dp[:, 0] + co * dp[:, 1]], 1) * W[:, k, None]
            for d in range(2):
                rhs[:, d] += np.bincount(tri[:, (k + 1) % 3], r[:, d], n) - np.bincount(tri[:, k], r[:, d], n)
        uv = np.stack([solve(rhs[:, 0]), solve(rhs[:, 1])], 1)
    return uv, uv0


def signed(uv, tri):
    s = uv[tri]
    return ((s[:, 1, 0] - s[:, 0, 0]) * (s[:, 2, 1] - s[:, 0, 1]) - (s[:, 1, 1] - s[:, 0, 1]) * (s[:, 2, 0] - s[:, 0, 0])) / 2


def draw(uv, values, size, grow=6, back=None):
    """Triangles into a picture. uv: (m,3,2) in pixels (x right, y down). values: (m,3,k). Returns picture (h,w,k), mask, triangle number."""
    w, h = size
    k = values.shape[2]
    out = np.zeros((h, w, k), np.float32)
    ids = np.full((h, w), -1, np.int32)
    lo = np.floor(uv.min(1) - 0.5).astype(int)
    hi = np.ceil(uv.max(1) + 0.5).astype(int)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [w, h])
    nx, ny = np.maximum(hi[:, 0] - lo[:, 0], 0), np.maximum(hi[:, 1] - lo[:, 1], 0)
    count = nx * ny
    order = np.arange(len(uv))
    start = 0
    while start < len(uv):
        end = start + int(np.searchsorted(np.cumsum(count[start:]), 4_000_000)) + 1
        t = order[start:end]
        start = end
        rep = np.repeat(t, count[t])
        if not len(rep):
            continue
        first = np.repeat(np.cumsum(count[t]) - count[t], count[t])
        k0 = np.arange(len(rep)) - first
        x = lo[rep, 0] + k0 % nx[rep]
        y = lo[rep, 1] + k0 // nx[rep]
        a, b, c = uv[rep, 0], uv[rep, 1], uv[rep, 2]
        px, py = x + 0.5, y + 0.5
        den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        ok = np.abs(den) > 1e-12
        den = np.where(ok, den, 1)
        l1 = ((px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (py - a[:, 1]) * (c[:, 0] - a[:, 0])) / den
        l2 = ((b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (b[:, 1] - a[:, 1]) * (px - a[:, 0])) / den
        l0 = 1 - l1 - l2
        ok &= (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        r = rep[ok]
        out[y[ok], x[ok]] = values[r, 0] * l0[ok, None] + values[r, 1] * l1[ok, None] + values[r, 2] * l2[ok, None]
        ids[y[ok], x[ok]] = r
    mask = ids >= 0
    if grow and mask.any() and not mask.all():
        d, (iy, ix) = ndi.distance_transform_edt(~mask, return_indices=True)
        near = d <= grow
        out = np.where(near[..., None], out[iy, ix], out if back is None else back)
    return out, mask, ids


def frame_of(v, n, uvt, tri):
    """Per triangle the way u and v grow on it, from the mesh (the shader finds the same by its derivatives)."""
    p, s = v[tri], uvt
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    d1, d2 = s[:, 1] - s[:, 0], s[:, 2] - s[:, 0]
    r = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    r = np.where(np.abs(r) < 1e-14, 1e-14, r)[:, None]
    return (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / r, (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / r


def bilinear(pic, x, y):
    return np.stack([ndi.map_coordinates(pic[..., c], [y - 0.5, x - 0.5], order=1, mode="nearest") for c in range(pic.shape[2])], -1)


def noise(shape, cell, rng, octaves=1, gain=0.5):
    """Smooth value noise, about -1..1, `cell` pixels wide."""
    out = np.zeros(shape, np.float32)
    amp = 1.0
    for _ in range(octaves):
        gh, gw = int(shape[0] / cell) + 4, int(shape[1] / cell) + 4
        g = rng.standard_normal((gh, gw)).astype(np.float32)
        yy, xx = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
        out += amp * ndi.map_coordinates(g, [yy / cell + 1, xx / cell + 1], order=3, mode="wrap")
        amp *= gain
        cell = max(1.0, cell / 2)
    return out
