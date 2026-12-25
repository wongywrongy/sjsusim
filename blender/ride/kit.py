"""Mesh, atlas and occlusion tools for the ride models. Numpy only; build_bike.py turns the result into Blender data.

    atlas = Atlas(1024, 512)
    atlas.add("alloy", 96, 96, paint_alloy)            # a painter returns the look of one rectangle
    kit = Kit(atlas)
    kit.bone = "front"                                  # everything added from here on moves with this bone
    kit.tube(path, 0.012, "alloy", sides=10)

Coordinates: x right, y forward, z up, meters. Every piece is smooth inside and sharp at its borders, so a crease is
simply the border between two pieces. UVs are given as s, t in 0..1 inside a named rectangle of the atlas.
"""
import math

import numpy as np

TAU = 2.0 * math.pi


def vec(*a):
    return np.array(a, dtype=np.float64)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def lerp(a, b, t):
    return a + (b - a) * t


def arc_length(path):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])


def resample(path, n):
    """n points evenly spaced along a polyline."""
    path = np.asarray(path, dtype=np.float64)
    s = arc_length(path)
    want = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(want, s, path[:, k]) for k in range(path.shape[1])], axis=1)


def spline(points, n, dense=24):
    """A smooth curve through the points (centripetal Catmull-Rom), as n evenly spaced samples."""
    p = np.asarray(points, dtype=np.float64)
    if len(p) == 2:
        return resample(p, n)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        t0 = 0.0
        t1 = t0 + math.sqrt(np.linalg.norm(p1 - p0)) + 1e-9
        t2 = t1 + math.sqrt(np.linalg.norm(p2 - p1)) + 1e-9
        t3 = t2 + math.sqrt(np.linalg.norm(p3 - p2)) + 1e-9
        t = np.linspace(t1, t2, dense, endpoint=False)[:, None]
        a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
        a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
        a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
        b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
        b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
        out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(p[-2][None, :])
    return resample(np.vstack(out), n)


def frames(path, hint=None):
    """Tangent, normal, binormal along a path without twist. `hint`: direction the normal starts near."""
    path = np.asarray(path, dtype=np.float64)
    t = np.zeros_like(path)
    t[1:-1] = path[2:] - path[:-2]
    t[0] = path[1] - path[0]
    t[-1] = path[-1] - path[-2]
    t = unit(t)
    h = vec(0, 0, 1) if hint is None else unit(hint)
    if abs(np.dot(h, t[0])) > 0.95:
        h = vec(0, 1, 0) if abs(t[0][1]) < 0.9 else vec(1, 0, 0)
    n = np.zeros_like(path)
    n[0] = unit(h - np.dot(h, t[0]) * t[0])
    for i in range(1, len(path)):
        a = np.cross(t[i - 1], t[i])
        c = np.dot(t[i - 1], t[i])
        v = n[i - 1]
        if np.linalg.norm(a) > 1e-9:
            v = v * c + np.cross(a, v) + a * np.dot(a, v) / (1.0 + c)
        n[i] = unit(v - np.dot(v, t[i]) * t[i])
    return t, n, np.cross(t, n)


def basis(axis, hint=None):
    """Two directions square to an axis, right-handed with it: u x w = axis."""
    a = unit(axis)
    h = vec(0, 0, 1) if hint is None else unit(hint)
    if abs(np.dot(h, a)) > 0.95:
        h = vec(0, 1, 0) if abs(a[1]) < 0.9 else vec(1, 0, 0)
    u = unit(h - np.dot(h, a) * a)
    return u, np.cross(a, u)


# ------------------------------------------------------------------------------------------------------ atlas
class Look:
    """One rectangle of the atlas: colour (sRGB), height in meters over `meters`, roughness, metalness, glow (sRGB)."""

    def __init__(self, rgb, meters=(0.1, 0.1), height=0.0, rough=0.5, metal=0.0, glow=None):
        self.rgb, self.meters, self.height, self.rough, self.metal, self.glow = rgb, meters, height, rough, metal, glow


class Atlas:
    GUTTER = 8

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.items = {}
        self.rect = {}

    def add(self, name, w, h, painter):
        self.items[name] = (w, h, painter)

    def build(self, texgen):
        """Pack and paint. Returns base (sRGB), normal, orm, glow (sRGB) as float images, row 0 on top."""
        g = self.GUTTER
        order = sorted(self.items, key=lambda n: (-self.items[n][1], -self.items[n][0], n))
        x = y = shelf = 0
        for n in order:
            w, h, _ = self.items[n]
            if x + w + 2 * g > self.w:
                x, y, shelf = 0, y + shelf, 0
            if y + h + 2 * g > self.h:
                raise RuntimeError("the atlas is full at %s" % n)
            self.rect[n] = (x + g, y + g, w, h)
            x += w + 2 * g
            shelf = max(shelf, h + 2 * g)
        base = np.full((self.h, self.w, 3), 0.5)
        normal = np.zeros((self.h, self.w, 3)) + (0.5, 0.5, 1.0)
        orm = np.zeros((self.h, self.w, 3)) + (1.0, 0.6, 0.0)
        glow = np.zeros((self.h, self.w, 3))
        for n in order:
            w, h, painter = self.items[n]
            look = painter(w, h)
            full = lambda a: np.broadcast_to(np.asarray(a, dtype=np.float64), (h, w)).copy() if np.ndim(a) < 2 else np.asarray(a)  # noqa: E731
            colour = np.broadcast_to(np.asarray(look.rgb, dtype=np.float64), (h, w, 3)).copy()
            z = np.pad(full(look.height), 1, mode="edge")
            dx = (z[1:-1, 2:] - z[1:-1, :-2]) / (2.0 * look.meters[0] / w)
            dy = (z[:-2, 1:-1] - z[2:, 1:-1]) / (2.0 * look.meters[1] / h)
            nrm = unit(np.dstack([-dx, -dy, np.ones_like(dx)])) * 0.5 + 0.5
            packed = np.dstack([np.ones((h, w)), np.clip(full(look.rough), 0.04, 1.0), np.clip(full(look.metal), 0.0, 1.0)])
            light = np.zeros((h, w, 3)) if look.glow is None else np.broadcast_to(np.asarray(look.glow, dtype=np.float64), (h, w, 3))
            rx, ry, _, _ = self.rect[n]
            for image, piece in ((base, np.clip(colour, 0, 1)), (normal, nrm), (orm, packed), (glow, light)):
                image[ry - g:ry + h + g, rx - g:rx + w + g] = np.pad(piece, ((g, g), (g, g), (0, 0)), mode="edge")
        return base, normal, orm, glow

    def uv(self, name, s, t):
        """Atlas UV of (s, t) in a rectangle, half a pixel inside its border."""
        x, y, w, h = self.rect[name]
        s = np.clip(s, 0.0, 1.0)
        t = np.clip(t, 0.0, 1.0)
        u = (x + 0.5 + s * (w - 1)) / self.w
        v = 1.0 - (y + 0.5 + (1.0 - t) * (h - 1)) / self.h
        return np.stack([u, v], axis=-1)


# ------------------------------------------------------------------------------------------------------- mesh
class Kit:
    def __init__(self, atlas):
        self.atlas = atlas
        self.verts, self.faces, self.uvs = [], [], []
        self.bones = []
        self.bone = "frame"
        self.label = "?"
        self.tally = {}

    # ---------- raw
    def _emit(self, points, faces, uvs):
        base = len(self.verts)
        self.verts.extend(np.asarray(points, dtype=np.float64).reshape(-1, 3))
        self.bones.extend([self.bone] * (len(self.verts) - base))
        tris = 0
        for f, c in zip(faces, uvs):
            self.faces.append(tuple(int(i) + base for i in f))
            self.uvs.append([tuple(map(float, q)) for q in c])
            tris += len(f) - 2
        self.tally[self.label] = self.tally.get(self.label, 0) + tris

    def grid(self, points, region, s, t, close=False, ref=None, flip=None):
        """A sheet of quads over points[i][j]. close: join the last column to the first (s then has one more column).
        ref: a point inside for each row (default: the row's middle); the sheet is turned to face away from it."""
        p = np.asarray(points, dtype=np.float64)
        n, m = p.shape[:2]
        cols = m if close else m - 1
        uv = self.atlas.uv(region, np.broadcast_to(s, (n, cols + 1)), np.broadcast_to(t, (n, cols + 1)))
        faces, corners = [], []
        for i in range(n - 1):
            for j in range(cols):
                k = (j + 1) % m
                faces.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
                corners.append((uv[i, j], uv[i, j + 1], uv[i + 1, j + 1], uv[i + 1, j]))
        if flip is None:
            r = p.mean(axis=1) if ref is None else np.broadcast_to(np.asarray(ref, dtype=np.float64), (n, 3))
            total = 0.0
            flat = p.reshape(-1, 3)
            for i in range(n - 1):
                for j in range(cols):
                    a, b, c, d = (flat[q] for q in faces[i * cols + j])
                    total += float(np.dot(np.cross(c - a, d - b), (a + b + c + d) / 4 - (r[i] + r[i + 1]) / 2))
            flip = total < 0
        if flip:
            faces = [f[::-1] for f in faces]
            corners = [c[::-1] for c in corners]
        self._emit(p, faces, corners)

    def cap(self, ring, normal, region, s=0.5, t=0.5, spread=0.0):
        """Close a ring of points with a flat face looking along `normal`."""
        ring = np.asarray(ring, dtype=np.float64)
        c = ring.mean(axis=0)
        area = sum(np.cross(ring[i] - c, ring[(i + 1) % len(ring)] - c) for i in range(len(ring)))
        idx = list(range(len(ring)))
        if np.dot(area, normal) < 0:
            idx.reverse()
        u, w = basis(normal)
        size = max(np.linalg.norm(ring - c, axis=1).max(), 1e-9)
        uv = [self.atlas.uv(region, s + spread * np.dot(ring[i] - c, w) / size, t + spread * np.dot(ring[i] - c, u) / size) for i in idx]
        self._emit(ring, [tuple(idx)], [uv])

    # ---------- shapes
    def tube(self, path, radius, region, sides=10, caps=(True, True), s=(0.0, 1.0), t=(0.0, 1.0), squash=1.0, hint=None):
        """A round tube along a path. radius: one number or one per point. squash: second radius / first; the first
        lies along the frame's normal, which starts near `hint`."""
        path = np.asarray(path, dtype=np.float64)
        n = len(path)
        r = np.broadcast_to(np.asarray(radius, dtype=np.float64), (n,))
        q = np.broadcast_to(np.asarray(squash, dtype=np.float64), (n,))
        tan, nor, bi = frames(path, hint)
        a = np.arange(sides) / sides * TAU
        ring = path[:, None, :] + r[:, None, None] * (np.cos(a)[None, :, None] * nor[:, None, :] + (q[:, None] * np.sin(a)[None, :])[..., None] * bi[:, None, :])
        along = arc_length(path)
        self.grid(ring, region, np.linspace(s[0], s[1], sides + 1)[None, :], lerp(t[0], t[1], along / along[-1])[:, None], close=True, ref=path)
        if caps[0]:
            self.cap(ring[0], -tan[0], region)
        if caps[1]:
            self.cap(ring[-1], tan[-1], region)
        return ring

    def lathe(self, profile, origin, axis, region, segs=16, t=(0.0, 1.0), s=(0.0, 1.0), crease=35.0, hint=None, turn=0.0):
        """Turn a profile [(radius, height along the axis)] around an axis. List it from the bottom to the top, so the
        outside comes out right. Corners sharper than `crease` degrees stay sharp."""
        prof = np.asarray(profile, dtype=np.float64)
        o, ax = np.asarray(origin, dtype=np.float64), unit(axis)
        u, w = basis(ax, hint)
        a = np.arange(segs) / segs * TAU + turn
        around = np.cos(a)[:, None] * u + np.sin(a)[:, None] * w
        length = arc_length(prof)
        tt = lerp(t[0], t[1], length / max(length[-1], 1e-9))
        cuts = [0]
        for i in range(1, len(prof) - 1):
            d0, d1 = unit(prof[i] - prof[i - 1]), unit(prof[i + 1] - prof[i])
            if math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(d0, d1)))))) > crease:
                cuts.append(i)
        cuts.append(len(prof) - 1)
        ss = np.linspace(s[0], s[1], segs + 1)
        for c0, c1 in zip(cuts[:-1], cuts[1:]):
            rows, cols_t = [], []
            for i in range(c0, c1 + 1):
                rows.append(o + ax * prof[i, 1] + around * prof[i, 0])
                cols_t.append(tt[i])
            lo, hi = prof[c0, 0] < 1e-9, prof[c1, 0] < 1e-9
            body = rows[1 if lo else 0:len(rows) - (1 if hi else 0)]
            body_t = cols_t[1 if lo else 0:len(rows) - (1 if hi else 0)]
            points = [q for row in body for q in row]
            uv = [self.atlas.uv(region, ss, np.full(segs + 1, v)) for v in body_t]
            faces, corners = [], []
            for i in range(len(body) - 1):
                for j in range(segs):
                    k = (j + 1) % segs
                    faces.append((i * segs + j, i * segs + k, (i + 1) * segs + k, (i + 1) * segs + j))
                    corners.append((uv[i][j], uv[i][j + 1], uv[i + 1][j + 1], uv[i + 1][j]))
            for pole, row, at in ((lo, 0, c0), (hi, len(body) - 1, c1)):
                if not pole:
                    continue
                points.append(o + ax * prof[at, 1])
                tip = len(points) - 1
                for j in range(segs):
                    k = (j + 1) % segs
                    q = self.atlas.uv(region, (ss[j] + ss[j + 1]) / 2, tt[at])
                    if at == c0:
                        faces.append((tip, row * segs + k, row * segs + j))
                        corners.append((q, uv[row][j + 1], uv[row][j]))
                    else:
                        faces.append((row * segs + j, row * segs + k, tip))
                        corners.append((uv[row][j], uv[row][j + 1], q))
            self._emit(points, faces, corners)

    def disc(self, center, normal, radius, region, segs=24, hint=None, bulge=0.0, rings=1):
        """A flat or bulging disc that shows its whole rectangle, `hint` pointing to the top of the picture."""
        up, _ = basis(normal, hint)
        right = np.cross(up, unit(normal))
        c = np.asarray(center, dtype=np.float64)
        a = np.arange(segs) / segs * TAU
        points, uvs = [c + unit(normal) * bulge], [self.atlas.uv(region, 0.5, 0.5)]
        for k in range(1, rings + 1):
            f = k / rings
            for x in a:
                points.append(c + radius * f * (math.cos(x) * right + math.sin(x) * up) + unit(normal) * bulge * (1 - f * f))
                uvs.append(self.atlas.uv(region, 0.5 + 0.5 * f * math.cos(x), 0.5 + 0.5 * f * math.sin(x)))
        faces = [(0, 1 + j, 1 + (j + 1) % segs) for j in range(segs)]
        for k in range(1, rings):
            i0, i1 = 1 + (k - 1) * segs, 1 + k * segs
            faces += [(i0 + j, i1 + j, i1 + (j + 1) % segs, i0 + (j + 1) % segs) for j in range(segs)]
        self._emit(points, faces, [[uvs[i] for i in f] for f in faces])

    def ring(self, center, pieces, region, segs, a0=0.0, a1=360.0, mirror=False, close_ends=False):
        """Sweep outlines [(radius, sideways)] around a wheel axle, from angle a0 to a1 in degrees, 0 = forward, 90 = up.
        pieces: [(points, t0, t1) or (points, t0, t1, region)], each smooth inside, listed so that together they run once
        around the section; an open section is closed in thought from its end to its start.
        mirror: the picture runs forth and back along the rim, so neighbours match and only one tile is needed."""
        c = np.asarray(center, dtype=np.float64)
        full = abs(a1 - a0) >= 359.999
        steps = segs if full else segs + 1
        ang = np.radians(np.linspace(a0, a1, segs + 1))[:steps]
        radial = np.stack([np.zeros(steps), np.cos(ang), np.sin(ang)], axis=1)
        # Along the sweep times along the outline points out of a section that runs counter-clockwise in (radius, x).
        q = np.vstack([np.asarray(p[0], dtype=np.float64) for p in pieces])
        area = 0.5 * float(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]))
        ss = (np.arange(segs + 1) % 2).astype(float) if mirror else np.linspace(0.0, 1.0, segs + 1)
        for piece in pieces:
            pts = np.asarray(piece[0], dtype=np.float64)
            along = arc_length(pts)
            tt = lerp(piece[1], piece[2], along / along[-1])
            grid = c + pts[:, None, 1:2] * vec(1, 0, 0) + pts[:, None, 0:1] * radial[None, :, :]
            self.grid(grid, piece[3] if len(piece) > 3 else region, ss[None, :], tt[:, None], close=full, flip=area < 0)
        if close_ends and not full:
            keep = [i for i in range(len(q)) if np.linalg.norm(q[i] - q[i - 1]) > 1e-7]
            for k, sign in ((0, 1.0), (-1, -1.0)):
                r = radial[k]
                self.cap(c + q[keep, 1:2] * vec(1, 0, 0) + q[keep, 0:1] * r, sign * np.cross(r, vec(1, 0, 0)), region)

    def bar(self, a, b, width, height, region, up=None, bevel=0.0):
        """A straight bar from a to b with a rectangular section, `height` along `up`; bevel cuts the long edges."""
        a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        ax = unit(b - a)
        u, w = basis(ax, up)
        hw, hh, c = width / 2, height / 2, min(bevel, width / 2.01, height / 2.01)
        if c > 0:
            sec = [(hw, -hh + c), (hw, hh - c), (hw - c, hh), (-hw + c, hh), (-hw, hh - c), (-hw, -hh + c), (-hw + c, -hh), (hw - c, -hh)]
        else:
            sec = [(hw, -hh), (hw, hh), (-hw, hh), (-hw, -hh)]
        ring = np.array([x * w + y * u for x, y in sec])
        n = len(sec)
        for i in range(n):
            q = np.array([[a + ring[i], a + ring[(i + 1) % n]], [b + ring[i], b + ring[(i + 1) % n]]])
            self.grid(q, region, np.array([[0.1, 0.9]]), np.array([[0.1], [0.9]]), ref=np.array([a, b]))
        self.cap(a + ring, -ax, region, spread=0.35)
        self.cap(b + ring, ax, region, spread=0.35)

    def plate(self, outline, origin, u, w, thickness, region):
        """A flat plate: outline [(along u, along w)] pushed out by `thickness` along u x w, half to each side."""
        o, u, w = np.asarray(origin, dtype=np.float64), unit(u), unit(w)
        n = np.cross(u, w)
        flat = np.array([o + a * u + b * w for a, b in outline])
        lo, hi = flat - n * thickness / 2, flat + n * thickness / 2
        self.cap(hi, n, region, spread=0.45)
        self.cap(lo, -n, region, spread=0.45)
        c = flat.mean(axis=0)
        m = len(outline)
        ring_dir = float(np.dot(sum(np.cross(flat[i] - c, flat[(i + 1) % m] - c) for i in range(m)), n))
        for i in range(m):
            k = (i + 1) % m
            q = np.array([[lo[i], lo[k]], [hi[i], hi[k]]])
            self.grid(q, region, np.array([[0.2, 0.8]]), np.array([[0.4], [0.6]]), flip=ring_dir < 0)

    # ---------- result
    def arrays(self):
        return np.array(self.verts), self.faces, self.uvs, self.bones


# ------------------------------------------------------------------------------------------------- occlusion
def hemisphere(n):
    """n directions around +z, denser near the pole (cosine weighted)."""
    out = []
    for i in range(n):
        r = math.sqrt((i + 0.5) / n)
        a = i * math.pi * (3.0 - math.sqrt(5.0))
        out.append((r * math.cos(a), r * math.sin(a), math.sqrt(max(0.0, 1.0 - r * r))))
    return out


def occlusion(points, normals, tree, reach=0.10, rays=40, lift=0.0008):
    """Share of the sky each point sees within `reach` meters, 0..1. tree: a mathutils BVHTree."""
    from mathutils import Vector

    dirs = hemisphere(rays)
    out = np.ones(len(points))
    for i in range(len(points)):
        n = Vector(normals[i])
        u, w = basis(normals[i])
        u, w = Vector(u), Vector(w)
        start = Vector(points[i]) + n * lift
        dark = 0.0
        for x, y, z in dirs:
            d = u * x + w * y + n * z
            hit, hn, _, dist = tree.ray_cast(start, d, reach)
            if hit is None:
                continue
            if hn.dot(d) > 0.0 and dist < 0.004:  # started just inside a neighbouring part
                continue
            dark += 1.0 - (dist / reach) ** 2
        out[i] = 1.0 - dark / rays
    return out
