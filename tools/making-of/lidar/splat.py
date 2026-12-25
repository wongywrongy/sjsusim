"""Draws tens of millions of lidar points on the processor, so pictures never wait for (or block) the shared graphics card.

A pinhole camera with the same conventions as the game (position in meters, compass yaw, pitch, vertical field of view), a
depth buffer, points that grow when they are close, and eye-dome lighting: a pixel gets darker the more of its neighbours are
nearer to the camera. That one trick turns loose dots into readable surfaces.
"""
import math

import numpy as np
from numba import njit, prange

EMPTY = np.uint64(0xFFFFFFFFFFFFFFFF)


class Camera:
    def __init__(self, x, y, z, yaw, pitch, fov=65.0, size=(1920, 1080)):
        """yaw: compass degrees, 0 north (-Z), 90 east (+X). pitch: 0 level, -90 straight down. fov: vertical, degrees."""
        self.pos = np.array([x, y, z], np.float64)
        self.yaw, self.pitch, self.fov, self.size = yaw, pitch, fov, size
        a, p = math.radians(yaw), math.radians(pitch)
        self.forward = np.array([math.sin(a) * math.cos(p), math.sin(p), -math.cos(a) * math.cos(p)])
        self.right = np.array([math.cos(a), 0.0, math.sin(a)])
        self.up = np.cross(self.right, self.forward)

    @staticmethod
    def look_at(eye, target, **kw):
        d = np.subtract(target, eye).astype(float)
        return Camera(*eye, math.degrees(math.atan2(d[0], -d[2])), math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), **kw)

    def basis(self):
        return np.array([self.right, self.up, self.forward])

    def project(self, pts):
        """World points [n, 3] -> pixel x, pixel y, distance along the view axis."""
        q = (np.asarray(pts, float) - self.pos) @ self.basis().T
        f = self.size[1] / 2 / math.tan(math.radians(self.fov) / 2)
        with np.errstate(divide="ignore", invalid="ignore"):
            return self.size[0] / 2 + f * q[:, 0] / q[:, 2], self.size[1] / 2 - f * q[:, 1] / q[:, 2], q[:, 2]


@njit(parallel=True, fastmath=True, cache=False)
def _splat(xyz, val, starts, counts, lo, hi, pos, B, f, W, H, near, far, radius_m, rmin, rmax, step, buf, bands):
    """Each thread owns a band of rows and only looks at the cells that touch it, so no two threads write one pixel."""
    nc = starts.size
    top, bot = np.empty(nc, np.int32), np.empty(nc, np.int32)
    for c in prange(nc):
        y0, y1, x0, x1, any_front, any_back = 1e30, -1e30, 1e30, -1e30, False, False
        dmin = 1e30
        for k in range(8):
            px = (hi[c, 0] if k & 1 else lo[c, 0]) - pos[0]
            py = (hi[c, 1] if k & 2 else lo[c, 1]) - pos[1]
            pz = (hi[c, 2] if k & 4 else lo[c, 2]) - pos[2]
            d = B[2, 0] * px + B[2, 1] * py + B[2, 2] * pz
            dmin = min(dmin, d)
            if d <= near:
                any_back = True
                continue
            any_front = True
            sx = W * 0.5 + f * (B[0, 0] * px + B[0, 1] * py + B[0, 2] * pz) / d
            sy = H * 0.5 - f * (B[1, 0] * px + B[1, 1] * py + B[1, 2] * pz) / d
            x0, x1, y0, y1 = min(x0, sx), max(x1, sx), min(y0, sy), max(y1, sy)
        if not any_front or dmin > far:
            top[c], bot[c] = 1, 0
        elif any_back:
            top[c], bot[c] = 0, H - 1
        elif x1 < -rmax or x0 > W + rmax or y1 < -rmax or y0 > H + rmax:
            top[c], bot[c] = 1, 0
        else:
            top[c], bot[c] = max(0, int(y0 - rmax)), min(H - 1, int(y1 + rmax) + 1)
    for b in prange(bands):
        r0, r1 = b * H // bands, (b + 1) * H // bands
        for c in range(nc):
            if bot[c] < top[c] or bot[c] < r0 or top[c] >= r1:
                continue
            s = starts[c]
            for i in range(s, s + counts[c], step):
                px, py, pz = xyz[i, 0] - pos[0], xyz[i, 1] - pos[1], xyz[i, 2] - pos[2]
                d = B[2, 0] * px + B[2, 1] * py + B[2, 2] * pz
                if d <= near or d >= far:
                    continue
                inv = f / d
                sy = H * 0.5 - inv * (B[1, 0] * px + B[1, 1] * py + B[1, 2] * pz)
                r = min(rmax, max(rmin, radius_m * inv))
                if sy + r < r0 or sy - r >= r1:
                    continue
                sx = W * 0.5 + inv * (B[0, 0] * px + B[0, 1] * py + B[0, 2] * pz)
                if sx + r < 0 or sx - r >= W:
                    continue
                key = (np.uint64(d * 1000.0) << np.uint64(32)) | np.uint64(val[i])
                iy0, iy1 = max(r0, int(math.floor(sy - r + 0.5))), min(r1 - 1, int(math.floor(sy + r - 0.5)))
                ix0, ix1 = max(0, int(math.floor(sx - r + 0.5))), min(W - 1, int(math.floor(sx + r - 0.5)))
                if iy1 < iy0:
                    iy0 = iy1 = min(r1 - 1, max(r0, int(sy)))
                if ix1 < ix0:
                    ix0 = ix1 = min(W - 1, max(0, int(sx)))
                r2 = r * r + 0.25
                for yy in range(iy0, iy1 + 1):
                    dy = yy + 0.5 - sy
                    for xx in range(ix0, ix1 + 1):
                        dx = xx + 0.5 - sx
                        if r > 1.5 and dx * dx + dy * dy > r2:
                            continue
                        if key < buf[yy, xx]:
                            buf[yy, xx] = key


@njit(parallel=True, fastmath=True, cache=False)
def _eye_dome(depth, radius, strength):
    """Eye-dome lighting on log depth, 8 directions at 2 distances. 1 = open, towards 0 = hidden behind nearer neighbours."""
    H, W = depth.shape
    out = np.empty((H, W), np.float32)
    ox = np.array([1.0, 0.7071, 0.0, -0.7071, -1.0, -0.7071, 0.0, 0.7071])
    oy = np.array([0.0, 0.7071, 1.0, 0.7071, 0.0, -0.7071, -1.0, -0.7071])
    for y in prange(H):
        for x in range(W):
            d = depth[y, x]
            if d <= 0:
                out[y, x] = 1.0
                continue
            ld, s = math.log2(d), 0.0
            for ring in range(1, 3):
                for k in range(8):
                    xx = min(W - 1, max(0, int(x + ox[k] * radius * ring + 0.5)))
                    yy = min(H - 1, max(0, int(y + oy[k] * radius * ring + 0.5)))
                    n = depth[yy, xx]
                    if n > 0:
                        s += min(0.12, max(0.0, ld - math.log2(n))) / ring
            out[y, x] = math.exp(-strength * s / 12.0)
    return out


def splat(sets, cam, *, ss=2, radius_m=0.16, rmin=0.5, rmax=6.0, far=5000.0, step=1, bands=48):
    """sets: list of (xyz [n,3], val uint32 [n], cells [m,8]). -> (value image uint32, depth image in meters, 0 where empty)."""
    W, H = cam.size[0] * ss, cam.size[1] * ss
    buf = np.full((H, W), EMPTY, np.uint64)
    f = H / 2 / math.tan(math.radians(cam.fov) / 2)
    for xyz, val, cells in sets:
        _splat(xyz, val, cells[:, 0].astype(np.int64), cells[:, 1].astype(np.int64), cells[:, 2:5].copy(), cells[:, 5:8].copy(),
               cam.pos, cam.basis(), f, W, H, 0.5, float(far), float(radius_m), float(rmin * ss), float(rmax * ss), int(step), buf, bands)
    # In bands, to keep the memory of a 4K picture (8K inside) under a gigabyte.
    depth, val = np.empty((H, W), np.float32), np.empty((H, W), np.uint32)
    for r in range(0, H, 512):
        k = buf[r:r + 512]
        hit = k != EMPTY
        depth[r:r + 512] = np.where(hit, (k >> np.uint64(32)).astype(np.float32) / 1000.0, 0.0)
        val[r:r + 512] = np.where(hit, k & np.uint64(0xFFFFFFFF), 0).astype(np.uint32)
    return val, depth


def shade(val, depth, color, background, *, ss=2, strength=9.0, radius=1.4, fog=None):
    """Value image + depth -> finished sRGB image, uint8 [h, w, 3]. `color` turns a value image into linear colors."""
    light = _eye_dome(depth, radius * ss, strength)
    h, w = depth.shape[0] // ss, depth.shape[1] // ss
    done = np.empty((h, w, 3), np.uint8)
    for r in range(0, h, 180):
        s = slice(r * ss, min(h, r + 180) * ss)
        d = depth[s]
        out = color(val[s]) * light[s][..., None]
        if fog:
            t = np.clip((d - fog[0]) / (fog[1] - fog[0]), 0, 1)[..., None]
            out = out * (1 - t) + background * t
        out = np.where((d > 0)[..., None], out, background).astype(np.float32)
        done[r:r + 180] = to_srgb8(out.reshape(out.shape[0] // ss, ss, w, ss, 3).mean((1, 3)))
    return done


def to_srgb8(lin):
    lin = np.clip(lin, 0, 1)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
    return (s * 255 + 0.5).astype(np.uint8)


def to_linear(srgb):
    s = np.asarray(srgb, np.float32)
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4).astype(np.float32)


def ramp(stops, n=1024):
    """[(position 0..1, '#rrggbb'), ...] -> linear-light lookup table, blended in sRGB so the steps look even."""
    p = [s[0] for s in stops]
    c = np.array([[int(s[1][i:i + 2], 16) / 255 for i in (1, 3, 5)] for s in stops])
    t = np.linspace(0, 1, n)
    return to_linear(np.column_stack([np.interp(t, p, c[:, k]) for k in range(3)]))


def hexlin(h):
    return to_linear([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
