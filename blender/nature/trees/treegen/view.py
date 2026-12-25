"""Pictures of a whole tree from any side, as data (color, coverage, light visibility), by splatting its surface into
pixels. Used for the distant billboards, and with a simple sun for quick looks while shaping a species."""
import numpy as np

from .core import linear_to_srgb, unit
from .images import halve

CLASSES = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512])


def basis(azimuth, elevation):
    """Camera axes for looking at the tree from this side (degrees). Returns right, up, towards the camera."""
    a, e = np.radians(azimuth), np.radians(elevation)
    toward = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
    right = np.array([np.cos(a), np.sin(a), 0.0])
    return right, np.cross(toward, right), toward


def pyramid(rgba):
    """Smaller and smaller copies, color weighted by coverage."""
    out = [rgba.astype(np.float32)]
    while min(out[-1].shape[:2]) > 8:
        p = out[-1]
        pre = np.dstack([p[..., :3] * p[..., 3:], p[..., 3]])
        q = halve(pre)
        out.append(np.dstack([q[..., :3] / np.maximum(q[..., 3:], 1e-4), q[..., 3]]).astype(np.float32))
    return out


def lattice(n):
    i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
    k = i + j <= n
    b1, b2 = (i[k] + 0.0) / n, (j[k] + 0.0) / n
    return np.stack([1 - b1 - b2, b1, b2], 1)


def splat(a, sheet, bark, axes, window, w, h, seed=1):
    """a: mesh arrays. sheet, bark: pyramids of linear RGBA. Returns color, mask, vis, normal, leaf flag at (h, w)."""
    right, up, toward = axes
    x0, y0, x1, y1 = window
    px = (x1 - x0) / w
    py = (y1 - y0) / h
    X, Y, Z = (a["pos"] @ right - x0) / px, (y1 - a["pos"] @ up) / py, a["pos"] @ toward
    T = a["tri"]
    r = np.random.default_rng(seed)
    zbuf = np.full(w * h, -1e9)
    col = np.zeros((w * h, 3), np.float32)
    vis = np.zeros((w * h, 4), np.float32)
    nrm = np.zeros((w * h, 3), np.float32)
    leafy = np.zeros(w * h, np.float32)
    E = np.max([np.hypot(X[T[:, i]] - X[T[:, j]], Y[T[:, i]] - Y[T[:, j]]) for i, j in ((0, 1), (1, 2), (2, 0))], axis=0)
    cls = np.searchsorted(CLASSES, np.minimum(E * 1.2 + 0.5, CLASSES[-1]))
    kind = a["data"][T[:, 0], 0] > 0.5
    second = (a["data"][T[:, 0], 0] > 0.15) & ~kind  # the other bark of a palm
    # which pyramid level matches a pixel: leaf pictures hold about 0.65 mm per texel at the top
    lod_leaf = int(np.clip(np.round(np.log2(max(px, 1e-6) / 0.00065)), 0, len(sheet) - 1))
    for c in np.unique(cls):
        n = CLASSES[c]
        B = lattice(n)
        idx = np.nonzero(cls == c)[0]
        chunk = max(1, int(1_000_000 // len(B)))
        for s in range(0, len(idx), chunk):
            t = idx[s:s + chunk]
            V = T[t]
            xs, ys, zs = (X[V] @ B.T).ravel(), (Y[V] @ B.T).ravel(), (Z[V] @ B.T).ravel()
            ix, iy = np.floor(xs).astype(np.int64), np.floor(ys).astype(np.int64)
            ok = (ix >= 0) & (iy >= 0) & (ix < w) & (iy < h)
            uv = np.einsum("tvk,bv->tbk", a["uv"][V], B).reshape(-1, 2)
            leaf = np.repeat(kind[t], len(B))
            L = sheet[lod_leaf]
            u, v = uv[:, 0], uv[:, 1]
            sx = np.clip((u * L.shape[1]).astype(int), 0, L.shape[1] - 1)
            sy = np.clip((v * L.shape[0]).astype(int), 0, L.shape[0] - 1)
            tex = L[sy, sx]
            K = bark[0]
            bx = (np.mod(u, 1) * K.shape[1]).astype(int) % K.shape[1]
            by = (np.mod(-v, 1) * K.shape[0]).astype(int) % K.shape[0]
            wood = K[by, bx, :3]
            if len(bark) > 1:
                wood = np.where(np.repeat(second[t], len(B))[:, None], bark[1][by, bx, :3], wood)
            rgb = np.where(leaf[:, None], tex[:, :3], wood)
            ok &= ~leaf | (r.random(len(leaf)) < tex[:, 3])
            pid = (iy * w + ix)[ok]
            z = zs[ok]
            order = np.lexsort((z, pid))
            pid, src = pid[order], np.nonzero(ok)[0][order]
            last = np.r_[pid[1:] != pid[:-1], True] if len(pid) else np.zeros(0, bool)
            pid, src = pid[last], src[last]
            near = zs[src] > zbuf[pid]
            pid, src = pid[near], src[near]
            zbuf[pid] = zs[src]
            tid, bid = np.divmod(src, len(B))
            W = B[bid]
            Vs = V[tid]
            tint = np.sum(a["data"][Vs, 3] * W, 1)
            col[pid] = rgb[src] * np.where(leaf[src], 0.82 + 0.36 * tint, 0.5 + tint)[:, None]
            vis[pid] = np.einsum("nvk,nv->nk", a["vis"][Vs], W)
            nrm[pid] = np.einsum("nvk,nv->nk", a["nrm"][Vs], W)
            leafy[pid] = leaf[src]
    shape = lambda q: q.reshape(h, w, *q.shape[1:])
    return shape(col), shape((zbuf > -1e8).astype(np.float32)), shape(vis), shape(unit(nrm)), shape(leafy)


def shade(col, mask, vis, nrm, leafy, axes, sun=(0.45, -0.55, 0.70), background=(0.55, 0.68, 0.85)):
    """A rough daylight look for previews (the game has its own, better shader)."""
    l = unit(np.array(sun))
    toward = axes[2]
    n = np.where((nrm @ toward)[..., None] < 0, np.where(leafy[..., None] > 0.5, nrm, -nrm), nrm)
    direct = np.clip(vis[..., 3] + vis[..., :3] @ l, 0, 1)
    nl = n @ l
    front = np.where(leafy > 0.5, np.clip((nl + 0.35) / 1.35, 0, 1), np.clip(nl, 0, 1))
    glow = np.where(leafy > 0.5, 0.55 * np.clip(-nl * 0.6 + 0.4, 0, 1), 0)
    sky = np.clip(vis[..., 3] + 0.6 * vis[..., 2], 0.04, 1)
    warm, blue = np.array([3.4, 3.1, 2.7]), np.array([0.75, 0.9, 1.15])
    c = col * (direct * front)[..., None] * warm + col * np.array([1.15, 1.25, 0.45]) * (direct * glow)[..., None] * warm + col * sky[..., None] * blue
    c = c / (1 + 0.35 * c)
    return linear_to_srgb(c * mask[..., None] + (1 - mask[..., None]) * np.asarray(background))
