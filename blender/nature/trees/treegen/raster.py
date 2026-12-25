"""A small software renderer for the twig and frond pictures: flat-on view, textured triangles, depth, no light.

Light must not be baked into these pictures, only color, shape, which way each leaf faces and where leaves overlap, so
this is all a "render" needs, and it gives the same pixels on every machine.
"""
import numpy as np


class Tris:
    """A growing list of triangles in picture space: x right, y up, z towards the viewer, meters."""

    def __init__(self):
        self.p, self.n, self.uv, self.tex, self.tint = [], [], [], [], []

    def add(self, p, n, uv, tex, tint):
        """p, n (k,3,3); uv (k,3,2); tex (k,) picture index or -1 for plain color; tint (k,3) linear color factor."""
        k = len(p)
        self.p.append(np.asarray(p, float))
        self.n.append(np.asarray(n, float))
        self.uv.append(np.asarray(uv, float))
        self.tex.append(np.broadcast_to(tex, (k,)).astype(int))
        self.tint.append(np.broadcast_to(np.asarray(tint, float), (k, 3)))

    def merged(self):
        return tuple(np.concatenate(a) for a in (self.p, self.n, self.uv, self.tex, self.tint))


def sample(tex, u, v):
    """Bilinear lookup, u right 0..1, v up 0..1 (0 = bottom row)."""
    h, w = tex.shape[:2]
    x = np.clip(u, 0, 1) * w - 0.5
    y = (1 - np.clip(v, 0, 1)) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    x1, y1 = np.clip(x0 + 1, 0, w - 1), np.clip(y0 + 1, 0, h - 1)
    x0, y0 = np.clip(x0, 0, w - 1), np.clip(y0, 0, h - 1)
    return (tex[y0, x0] * (1 - fx) + tex[y0, x1] * fx) * (1 - fy) + (tex[y1, x0] * (1 - fx) + tex[y1, x1] * fx) * fy


def draw(tris, textures, window, width, height, back_color=1.35):
    """Draw into width x height pixels showing window = (x0, y0, x1, y1). Returns color, alpha, normal, depth, layers.

    A triangle seen from behind gets its normal turned to the viewer and the paler color of a leaf's underside.
    """
    P, N, UV, T, C = tris.merged()
    x0, y0, x1, y1 = window
    sx, sy = width / (x1 - x0), height / (y1 - y0)
    X, Y, Z = (P[..., 0] - x0) * sx, (y1 - P[..., 1]) * sy, P[..., 2]
    color = np.zeros((height, width, 3), np.float32)
    normal = np.zeros((height, width, 3), np.float32)
    normal[..., 2] = 1
    depth = np.full((height, width), -1e9, np.float32)
    layers = np.zeros((height, width), np.float32)
    facing = N.sum(1)[:, 2] < 0
    N = np.where(facing[:, None, None], -N, N)
    pale = np.where(facing[:, None], np.array([1.0, 1.0, 1.25]) * back_color, 1.0)
    area = (X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0])
    bx0 = np.clip(np.floor(X.min(1) - 0.5), 0, width).astype(int)
    bx1 = np.clip(np.ceil(X.max(1) + 0.5), 0, width).astype(int)
    by0 = np.clip(np.floor(Y.min(1) - 0.5), 0, height).astype(int)
    by1 = np.clip(np.ceil(Y.max(1) + 0.5), 0, height).astype(int)
    for i in range(len(P)):
        if abs(area[i]) < 1e-6 or bx1[i] <= bx0[i] or by1[i] <= by0[i]:
            continue
        gy, gx = np.mgrid[by0[i]:by1[i], bx0[i]:bx1[i]]
        px, py = gx + 0.5, gy + 0.5
        xa, xb, xc = X[i]
        ya, yb, yc = Y[i]
        w1 = ((px - xa) * (yc - ya) - (xc - xa) * (py - ya)) / area[i]
        w2 = ((xb - xa) * (py - ya) - (px - xa) * (yb - ya)) / area[i]
        w0 = 1 - w1 - w2
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        yy, xx = gy[inside], gx[inside]
        w = np.stack([w0[inside], w1[inside], w2[inside]], 1)
        if T[i] >= 0:
            texel = sample(textures[T[i]], w @ UV[i, :, 0], w @ UV[i, :, 1])
            solid = texel[:, 3] > 0.5
            if not solid.any():
                continue
            yy, xx, w, rgb = yy[solid], xx[solid], w[solid], texel[solid, :3] * C[i]
        else:
            rgb = np.broadcast_to(C[i], (len(yy), 3))
        z = w @ Z[i]
        layers[yy, xx] += 1
        near = z > depth[yy, xx]
        yy, xx = yy[near], xx[near]
        depth[yy, xx] = z[near]
        color[yy, xx] = rgb[near] * pale[i]
        normal[yy, xx] = w[near] @ N[i]
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)
    return color, (layers > 0).astype(np.float32), normal, depth, layers
