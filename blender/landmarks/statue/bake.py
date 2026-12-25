"""Texture baking in plain numpy: every texel of the atlas asks the material what is at its place on the statue.

Because the pattern is evaluated in 3D, tiles run across UV seams without a break. No light is baked.
Normals are stored in the tangent frame three.js derives from the UVs (perturbNormal2Arb), so no tangents are shipped.
"""
import os

import numpy as np

F32 = np.float32


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)


def linear(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexlin(h):
    h = h.lstrip("#")
    return linear([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


class Atlas:
    """Corner arrays of one mesh plus the texel -> triangle map."""

    def __init__(self, P3, N3, U3, size, ss=2):
        self.P3, self.N3, self.U3 = P3.astype(F32), N3.astype(F32), U3.astype(np.float64)
        self.size, self.ss, self.R = size, ss, size * ss
        X = self.U3 * self.R - 0.5
        self.X = X
        e1, e2 = P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]
        d1, d2 = U3[:, 1] - U3[:, 0], U3[:, 2] - U3[:, 0]
        self.gu = (e2 * d1[:, :1] - e1 * d2[:, :1]).astype(F32)
        self.gv = (e2 * d1[:, 1:2] - e1 * d2[:, 1:2]).astype(F32)
        self.det = ((X[:, 1, 0] - X[:, 0, 0]) * (X[:, 2, 1] - X[:, 0, 1]) - (X[:, 1, 1] - X[:, 0, 1]) * (X[:, 2, 0] - X[:, 0, 0]))
        self.overlap = 0
        self.tri = self._raster()

    def _raster(self):
        R, X = self.R, self.X
        out = np.full((R, R), -1, np.int32)
        hits = np.zeros((R, R), np.uint8)
        lo = np.floor(X.min(1)).astype(int); hi = np.ceil(X.max(1)).astype(int)
        span = (hi - lo).max(1) + 1
        ok = np.abs(self.det) > 1e-9
        g = 4
        while True:
            k = np.nonzero(ok & (span <= g) & (span > (g // 2 if g > 4 else 0)))[0]
            oy, ox = np.mgrid[0:g, 0:g]
            oy, ox = oy.ravel(), ox.ravel()
            per = max(1, 6_000_000 // (g * g))
            for i in range(0, len(k), per):
                t = k[i:i + per]
                x = lo[t, 0][:, None] + ox[None]; y = lo[t, 1][:, None] + oy[None]
                w = self._bary(t[:, None], x, y)
                m = (np.minimum(np.minimum(w[0], w[1]), w[2]) >= -1e-6) & (x >= 0) & (y >= 0) & (x < R) & (y < R)
                r, c = np.nonzero(m)
                yy, xx = y[r, c], x[r, c]
                out[yy, xx] = t[r]
                inner = np.minimum(np.minimum(w[0], w[1]), w[2])[r, c] > 1e-3
                np.add.at(hits, (yy[inner], xx[inner]), 1)
            if g > span.max():
                break
            g *= 2
        self.overlap = int((hits > 1).sum())
        self.hits = hits
        return out

    def _bary(self, t, x, y):
        X = self.X
        ax, ay = X[t, 0, 0], X[t, 0, 1]
        bx, by, cx, cy = X[t, 1, 0] - ax, X[t, 1, 1] - ay, X[t, 2, 0] - ax, X[t, 2, 1] - ay
        px, py = x - ax, y - ay
        d = bx * cy - by * cx
        v = (px * cy - py * cx) / d
        w = (bx * py - by * px) / d
        return 1 - v - w, v, w

    def coverage(self):
        return float((self.tri >= 0).mean())

    def run(self, shade, rows=192):
        """shade(tri, P, N) -> (color linear, roughness, metallic, world normal). Returns the four filled maps at `size`."""
        n, ss = self.size, self.ss
        acc = np.zeros((n, n, 8), F32); wgt = np.zeros((n, n), F32)
        for y0 in range(0, self.R, rows * ss):
            ids = self.tri[y0:y0 + rows * ss]
            ys, xs = np.nonzero(ids >= 0)
            if not len(ys):
                continue
            t = ids[ys, xs]
            w = self._bary(t, xs, ys + y0)
            w = np.stack(w, 1).astype(F32)
            P = np.einsum("ij,ijk->ik", w, self.P3[t])
            N = np.einsum("ij,ijk->ik", w, self.N3[t])
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
            col, rough, metal, nw = shade(t, P, N)
            nt = self.to_tangent(t, N, nw)
            v = np.concatenate([col.astype(F32), rough[:, None].astype(F32), metal[:, None].astype(F32), nt.astype(F32)], 1)
            yy, xx = (ys + y0) // ss, xs // ss
            flat = yy * n + xx
            c = np.bincount(flat, minlength=n * n).reshape(n, n)
            wgt += c
            for k in range(8):
                acc[..., k] += np.bincount(flat, v[:, k], minlength=n * n).reshape(n, n)
        full = pushpull(acc, wgt)
        nt = full[..., 5:8]
        nt = nt / np.maximum(np.linalg.norm(nt, axis=2, keepdims=True), 1e-6)
        return dict(color=full[..., 0:3], rough=full[..., 3], metal=full[..., 4], normal=nt, covered=wgt > 0)

    def to_tangent(self, t, N, nw):
        """World normal -> the frame of three.js' perturbNormal2Arb."""
        T = np.cross(self.gu[t], N); B = np.cross(self.gv[t], N)
        TT, BB, TB = (T * T).sum(1), (B * B).sum(1), (T * B).sum(1)
        s = 1 / np.sqrt(np.maximum(np.maximum(TT, BB), 1e-30))
        z = (nw * N).sum(1)
        a, b = (nw * T).sum(1), (nw * B).sum(1)
        D = np.maximum(TT * BB - TB * TB, 1e-30)
        x = (a * BB - b * TB) / D / s
        y = (b * TT - a * TB) / D / s
        out = np.stack([x, y, np.maximum(z, 0.05)], 1)
        return out / np.linalg.norm(out, axis=1, keepdims=True)


def pushpull(acc, wgt):
    """Average the samples and flood the empty space with nearby colors, so mipmaps never pull in a dark background."""
    levels = [(acc, wgt[..., None])]
    while levels[-1][0].shape[0] > 1:
        a, w = levels[-1]
        # each level holds sums; clamp the weight so well covered areas don't dominate
        k = np.minimum(1, w) / np.maximum(w, 1e-6)
        a, w = a * k, w * k
        h = a.shape[0] // 2
        a2 = a.reshape(h, 2, h, 2, -1).sum((1, 3)); w2 = w.reshape(h, 2, h, 2, 1).sum((1, 3))
        levels.append((a2, w2))
    a, w = levels[-1]
    up = a / np.maximum(w, 1e-6)
    for a, w in reversed(levels[:-1]):
        up = np.repeat(np.repeat(up, 2, 0), 2, 1)
        c = np.minimum(w, 1)
        up = np.where(w > 0, a / np.maximum(w, 1e-6) * c + up * (1 - c), up)
    return up


def dither(shape, seed=0):
    """A little noise before rounding to 8 bits, so smooth areas don't band."""
    return np.random.default_rng(seed).random(shape, F32) - 0.5


def to_image(name, rgb, colorspace, path):
    """Write an (H, W, 3) array in 0..1 (row 0 at v = 0) as PNG and return the Blender image that points to it."""
    import bpy
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = colorspace
    px = np.ones((h, w, 4), F32)
    px[..., :3] = np.clip(np.round(rgb * 255 + dither(rgb.shape) * 0.0), 0, 255) / 255
    im.pixels.foreach_set(px.ravel())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    im.source = "FILE"
    im.reload()
    return im


def resized(a, size):
    """Square float map at another size (lanczos)."""
    if a.shape[0] == size:
        return a
    import OpenImageIO as oiio
    a = np.ascontiguousarray(a.astype(F32))
    src = oiio.ImageBuf(oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], "float"))
    src.set_pixels(oiio.ROI(0, a.shape[1], 0, a.shape[0], 0, 1, 0, a.shape[2]), a)
    dst = oiio.ImageBufAlgo.resize(src, filtername="lanczos3", roi=oiio.ROI(0, size, 0, size, 0, 1, 0, a.shape[2]))
    if dst.has_error:
        raise RuntimeError(dst.geterror())
    return dst.get_pixels("float").reshape(size, size, a.shape[2])


def maps_to_images(m, name, folder, sizes):
    """The three glTF textures from one bake. sizes: (color, normal or None, occlusion-roughness-metal)."""
    col = to_image(name + "_color", srgb(resized(m["color"], sizes[0])), "sRGB", os.path.join(folder, name + "_color.png"))
    nrm = None
    if sizes[1]:
        q = resized(m["normal"], sizes[1])
        nrm = to_image(name + "_normal", q / np.linalg.norm(q, axis=2, keepdims=True) * 0.5 + 0.5, "Non-Color", os.path.join(folder, name + "_normal.png"))
    orm = resized(np.stack([np.ones_like(m["rough"]), m["rough"], m["metal"]], -1), sizes[2])
    orm = to_image(name + "_orm", orm, "Non-Color", os.path.join(folder, name + "_orm.png"))
    return col, nrm, orm


def material(name, col, nrm, orm, normal_strength=1.0):
    """Principled material wired the way the glTF exporter understands."""
    import bpy
    mt = bpy.data.materials.new(name)
    mt.use_nodes = True
    nt = mt.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(im, x, y):
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = im; n.location = (x, y); return n

    c = tex(col, -700, 300)
    nt.links.new(c.outputs["Color"], bs.inputs["Base Color"])
    if orm is not None:
        o = tex(orm, -700, 0)
        sp = nt.nodes.new("ShaderNodeSeparateColor"); sp.location = (-380, 0)
        nt.links.new(o.outputs["Color"], sp.inputs["Color"])
        nt.links.new(sp.outputs["Green"], bs.inputs["Roughness"])
        nt.links.new(sp.outputs["Blue"], bs.inputs["Metallic"])
    if nrm is not None:
        n = tex(nrm, -700, -300)
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.location = (-380, -300); nm.inputs["Strength"].default_value = normal_strength
        nm.uv_map = "UVMap"
        nt.links.new(n.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bs.inputs["Normal"])
    return mt
