"""Parked cars: six generic shapes that belong to no maker, each at four levels of detail.

    node tools/blender.mjs blender/streets/build_cars.py [-- --preview [shape ...]]

A body is a smooth loft: a cross-section for every step along its length, from the curves in cars_spec.py. Windows, door
gaps, lights, grilles and wheel arches are then cut into that surface exactly, so its normals (and with them the
reflections) stay as smooth as the loft. Writes public/models/streets/cars.glb: per shape "<name>_0" .. "<name>_3" and
"<name>_glass", with POSITION, NORMAL and _SURF = (what it is, baked shade). Colors belong to the game (src/streets/cars/).

Car axes here: +X its left side, front toward -Y, up +Z, middle of the ground contact at the origin. Only x >= 0 is built;
the other half is its mirror image.
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt  # noqa: E402
from cars_spec import CARS  # noqa: E402
from lib import paths, render, scene  # noqa: E402

SLOTS = ["paint", "trim", "gloss", "gap", "rubber", "rim", "chrome", "glass", "lens", "tail", "amber", "bucket", "cloth", "liner", "plate", "under", "disc", "led"]
S = {n: i for i, n in enumerate(SLOTS)}
SIDE, FRONT, TOP = (1, 2), (0, 2), (0, 1)       # which two axes a cut is drawn in


# ---- triangle soups: positions (n, 3, 3), normals (n, 3, 3), what each triangle is (n) ----
class Soup:
    def __init__(self, p=None, n=None, s=None):
        self.p = np.zeros((0, 3, 3)) if p is None else np.asarray(p, float)
        self.n = np.zeros((0, 3, 3)) if n is None else np.asarray(n, float)
        self.s = np.zeros(0, int) if s is None else np.asarray(s, int)

    def add(self, o):
        self.p, self.n, self.s = np.concatenate([self.p, o.p]), np.concatenate([self.n, o.n]), np.concatenate([self.s, o.s])
        return self

    def pick(self, mask):
        return Soup(self.p[mask], self.n[mask], self.s[mask])

    def mirror(self):
        """This and its mirror image at x = 0."""
        k = np.array([-1.0, 1, 1])
        return Soup(self.p, self.n, self.s).add(Soup((self.p * k)[:, ::-1], (self.n * k)[:, ::-1], self.s))


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def flat(tris, slot, want=None):
    """Flat shaded triangles; `want`: a direction their front should show."""
    p = np.asarray(tris, float).reshape(-1, 3, 3)
    n = unit(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]))
    if want is not None:
        w = np.broadcast_to(np.asarray(want, float), n.shape)
        turn = (n * w).sum(1) < 0
        p[turn] = p[turn][:, ::-1]
        n[turn] *= -1
    return Soup(p, np.repeat(n[:, None], 3, 1), np.full(len(p), S[slot]))


def quad(a, b, c, d, slot, want=None):
    return flat([[a, b, c], [a, c, d]], slot, want)


def grid(P, N, slot, flip=False):
    """A smooth surface over rows and columns of points."""
    a, b, c, d = P[:-1, :-1], P[:-1, 1:], P[1:, 1:], P[1:, :-1]
    na, nb, nc, nd = N[:-1, :-1], N[:-1, 1:], N[1:, 1:], N[1:, :-1]
    # the shorter diagonal follows the shape better
    short = np.linalg.norm(a - c, axis=-1) <= np.linalg.norm(b - d, axis=-1)
    def tri(x, y, z):
        return np.stack([x, y, z], -2).reshape(-1, 3, 3)
    k = short.reshape(-1)
    p = np.concatenate([tri(a, b, c)[k], tri(a, c, d)[k], tri(a, b, d)[~k], tri(b, c, d)[~k]])
    n = np.concatenate([tri(na, nb, nc)[k], tri(na, nc, nd)[k], tri(na, nb, nd)[~k], tri(nb, nc, nd)[~k]])
    big = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > 1e-9
    p, n = p[big], n[big]
    if flip:
        p, n = p[:, ::-1], -n[:, ::-1]
    # wind every triangle the way its normals look
    turn = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * n.sum(1)).sum(1) < 0
    p[turn], n[turn] = p[turn][:, ::-1], n[turn][:, ::-1]
    return Soup(p, n, np.full(len(p), S[slot]))


def lathe(profile, sides, slot, x=0.0, y=0.0, z=0.0):
    """Turned around the X axis. profile: (x, radius), outer surface to the left of its direction."""
    pr = np.array(profile, float)
    d = np.gradient(pr, axis=0)
    nr = unit(np.stack([-d[:, 1], d[:, 0]], 1))
    a = np.linspace(0, 2 * math.pi, sides + 1)
    ring = np.stack([np.zeros_like(a), np.cos(a), np.sin(a)], 1)
    P = pr[:, None, 1, None] * ring[None] + np.stack([pr[:, 0], 0 * pr[:, 0], 0 * pr[:, 0]], 1)[:, None] + np.array([x, y, z])
    N = nr[:, None, 1, None] * ring[None] + np.stack([nr[:, 0], 0 * nr[:, 0], 0 * nr[:, 0]], 1)[:, None]
    return grid(P, N, slot)


def rbox(center, size, r, slot, k=3, turn=None):
    """A box with round edges."""
    c, h = np.array(center, float), np.array(size, float) / 2
    r = min(r, *h)
    out = Soup()
    t = np.sin(np.linspace(-1, 1, k * 2) * math.pi / 2)
    for ax in range(3):
        for sg in (-1, 1):
            u, v = np.meshgrid(t, t, indexing="ij")
            q = np.zeros(u.shape + (3,))
            q[..., ax], q[..., (ax + 1) % 3], q[..., (ax + 2) % 3] = sg, u, v
            full = q * h
            inner = np.clip(full, -(h - r), h - r)
            n = unit(full - inner + q * 1e-6)
            p = inner + n * r
            if turn is not None:
                p, n = p @ turn.T, n @ turn.T
            out.add(grid(p + c, n, slot))
    return out


def rot_x(deg):
    a = math.radians(deg)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def tube(points, r, slot, sides=6):
    pts = np.array(points, float)
    t = unit(np.gradient(pts, axis=0))
    up = np.array([0.0, 0, 1])
    a = unit(np.cross(t, up) + np.array([1e-6, 0, 0]))
    b = np.cross(a, t)
    k = np.linspace(0, 2 * math.pi, sides + 1)
    N = a[:, None] * np.cos(k)[None, :, None] + b[:, None] * np.sin(k)[None, :, None]
    return grid(pts[:, None] + N * r, N, slot)


# ---- cutting ----
def inside(poly, q):
    x, y = q[..., 0], q[..., 1]
    c = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(poly, np.roll(poly, -1, 0)):
        with np.errstate(divide="ignore", invalid="ignore"):
            c ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return c


def cut(soup, axes, poly, slot, mask, only=("paint",)):
    """Everything of `soup` that lies inside the outline becomes `slot`; triangles on the outline are split along it."""
    poly = np.array(poly, float)
    ax = list(axes)
    ok = np.isin(soup.s, [S[n] for n in only]) & mask(soup)
    q = soup.p[:, :, ax]
    lo, hi = q.min(1), q.max(1)
    ok &= (hi > poly.min(0)).all(1) & (lo < poly.max(0)).all(1)
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return soup
    a, b = poly, np.roll(poly, -1, 0)
    elo, ehi = np.minimum(a, b), np.maximum(a, b)
    touch = ((hi[idx, None] > elo[None]) & (lo[idx, None] < ehi[None])).all(2)
    whole = ~touch.any(1)
    hit = idx[whole]
    soup.s[hit[inside(poly, q[hit].mean(1))]] = S[slot]
    P, N, L, gone = [], [], [], []
    for i, near in zip(idx[~whole], touch[~whole]):
        t = q[i]
        area = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[1, 1] - t[0, 1]) * (t[2, 0] - t[0, 0])
        if abs(area) < 1e-10:
            if inside(poly, t.mean(0)[None])[0]:
                soup.s[i] = S[slot]
            continue
        verts = [Vector(v) for v in t]
        edges = []
        for e in np.nonzero(near)[0]:
            edges.append((len(verts), len(verts) + 1))
            verts += [Vector(a[e]), Vector(b[e])]
        v2, _, faces, *_ = delaunay_2d_cdt(verts, edges, [(0, 1, 2) if area > 0 else (0, 2, 1)], 1, 1e-7)
        if len(faces) < 1:
            continue
        w = np.array([tuple(v) for v in v2])
        l1 = ((w[:, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (w[:, 1] - t[0, 1]) * (t[2, 0] - t[0, 0])) / area
        l2 = ((t[1, 0] - t[0, 0]) * (w[:, 1] - t[0, 1]) - (t[1, 1] - t[0, 1]) * (w[:, 0] - t[0, 0])) / area
        bary = np.stack([1 - l1 - l2, l1, l2], 1)
        wp, wn = bary @ soup.p[i], unit(bary @ soup.n[i])
        f = np.array([tuple(x) for x in faces])
        c = w[f].mean(1)
        s2 = (w[f[:, 1], 0] - w[f[:, 0], 0]) * (w[f[:, 2], 1] - w[f[:, 0], 1]) - (w[f[:, 1], 1] - w[f[:, 0], 1]) * (w[f[:, 2], 0] - w[f[:, 0], 0])
        keep = np.abs(s2) > 1e-10
        f, c, s2 = f[keep], c[keep], s2[keep]
        back = (s2 > 0) != (area > 0)
        f[back] = f[back][:, ::-1]
        P.append(wp[f])
        N.append(wn[f])
        L.append(np.where(inside(poly, c), S[slot], soup.s[i]))
        gone.append(i)
    if gone:
        keep = np.ones(len(soup.s), bool)
        keep[gone] = False
        rest = soup.pick(keep).add(Soup(np.concatenate(P), np.concatenate(N), np.concatenate(L)))
        soup.p, soup.n, soup.s = rest.p, rest.n, rest.s
    return soup


def strip(line, width):
    """The outline of a line drawn `width` wide."""
    p = np.array(line, float)
    d = unit(np.gradient(p, axis=0))
    n = np.stack([-d[:, 1], d[:, 0]], 1) * width / 2
    return np.concatenate([p + n, (p - n)[::-1]])


def sideways(k=0.35):
    return lambda s: s.n.mean(1)[:, 0] > k


def forward(k=0.35):
    return lambda s: (s.n.mean(1)[:, 1] < -k) & (-s.n.mean(1)[:, 1] >= s.n.mean(1)[:, 0])


def backward(k=0.3):
    return lambda s: (s.n.mean(1)[:, 1] > k) & (s.n.mean(1)[:, 1] >= s.n.mean(1)[:, 0])


def upward(k=0.25):
    return lambda s: s.n.mean(1)[:, 2] > k


def keys(p):
    return np.round(p, 5) + 0.0


def rim_of(soup, mask):
    """Edges between the triangles in `mask` and the rest, as (a, b, normal a, normal b, middle of the triangle)."""
    inner, outer = {}, set()
    for i in range(len(soup.s)):
        k = [tuple(v) for v in keys(soup.p[i])]
        for e in range(3):
            a, b = k[e], k[(e + 1) % 3]
            if mask[i]:
                inner[(a, b)] = (i, e)
            else:
                outer.add((b, a))
    mine = set(inner)
    out = []
    for (a, b), (i, e) in inner.items():
        if (b, a) in mine or a == b:
            continue
        if (a, b) in outer or abs(a[0]) + abs(b[0]) > 1e-4:       # not where the two halves of the car meet
            out.append((soup.p[i, e], soup.p[i, (e + 1) % 3], soup.n[i, e], soup.n[i, (e + 1) % 3], soup.p[i].mean(0)))
    return out


def recess(soup, slot, depth, wall, to=None):
    """Push what is `slot` inward and close the edge with a wall."""
    m = soup.s == S[slot]
    if not m.any():
        return soup
    move = to or (lambda p, n: p - n * depth)
    walls = Soup()
    for a, b, na, nb, mid in rim_of(soup, m):
        walls.add(quad(a, b, move(b[None], nb[None])[0], move(a[None], na[None])[0], wall, mid - (a + b) / 2))
    soup.p[m] = move(soup.p[m].reshape(-1, 3), soup.n[m].reshape(-1, 3)).reshape(-1, 3, 3)
    return soup.add(walls)


# ---- the body ----
def curve(points, soft=0.03):
    """A line through (u, value) points, its corners rounded over about `soft` meters."""
    p = np.array(points, float)
    x = np.arange(p[0, 0] - 0.5, p[-1, 0] + 0.5, 0.005)
    v = np.interp(x, p[:, 0], p[:, 1])
    k = np.arange(-60, 61) * 0.005
    g = np.exp(-0.5 * (k / max(soft, 1e-3)) ** 2)
    v = np.convolve(np.pad(v, 60, "edge"), g / g.sum(), "valid")
    return lambda u: np.interp(u, x, v)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Body:
    def __init__(self, spec):
        self.c = spec
        self.L, self.W = spec["length"], spec["width"] / 2
        self.top, self.belt = curve(spec["top"], spec.get("soft", 0.045)), curve(spec["belt"], 0.12)
        self.plan = curve([(u, k * self.W) for u, k in spec["plan"]], 0.12)
        self.floor = curve(spec["floor"], 0.1)
        self.glass0, self.glass1 = spec["cabin"]          # where the windshield starts and the rear window ends
        self.mid = (self.glass0 + self.glass1) / 2
        self.sweep = spec.get("sweep", (0.17, 0.12))      # how far the edges of windshield and rear window lie back

    def shift(self, u):
        t = smoothstep(self.mid - 0.5, self.mid + 0.5, u)
        return self.sweep[0] * (1 - t) - self.sweep[1] * t

    def edge(self, u):
        """Height of the roof edge, above the side windows."""
        cab = smoothstep(self.glass0 - 0.25, self.glass0 + 0.1, u) * (1 - smoothstep(self.glass1 - 0.05, self.glass1 + 0.2, u))
        return self.top(u - self.shift(u) * cab) - 0.03

    def section(self, u, cols):
        """Half a cross-section at `u`, from under the sill up to the middle of the roof: (columns, 2) in x, z."""
        c = self.c
        W, f, b, e = self.plan(u), self.floor(u), self.belt(u), self.edge(u)
        e = max(e, b + 0.004)
        lean = c.get("lean", 0.36)
        We = W - 0.05 - lean * max(0.0, e - b) - 0.02
        side = [(0.0, f), (W - 0.17, f), (W - 0.055, f + 0.008), (W - 0.018, f + 0.09), (W, 0.52), (W - 0.004, 0.66), (W - 0.02, b - 0.09), (W - 0.047, b)]
        glass = [(W - 0.05 + (We - W + 0.05) * t + 0.014 * math.sin(math.pi * t) * min(1, (e - b) / 0.2), b + (e - b) * t) for t in np.linspace(0, 1, 9)][1:]
        cab = self.shift(u) * smoothstep(self.glass0 - 0.25, self.glass0 + 0.1, u) * (1 - smoothstep(self.glass1 - 0.05, self.glass1 + 0.2, u))
        roof = []
        for t in np.linspace(0, 1, 25)[1:]:
            x = We * (1 - t)
            roof.append((x, self.top(u - cab * (1 - t) ** 2) - 0.03 * (1 - t) ** 2.4 if e > b + 0.005 else e + (self.top(u) - e) * (1 - (1 - t) ** 2)))
        pts = np.array(side + glass + roof)
        marks = [0, 1, 3, len(side) - 1, len(side) + len(glass) - 1, len(pts) - 1]
        # even steps, then rounded: every corner of the section gets a soft radius
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        s = np.concatenate([[0], np.cumsum(seg)])
        step = 0.006
        n = max(8, int(s[-1] / step))
        t = np.linspace(0, s[-1], n)
        q = np.stack([np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])], 1)
        w = 14
        k = np.arange(-w, w + 1) * (s[-1] / (n - 1))
        g = np.exp(-0.5 * (k / c.get("round", 0.022)) ** 2)
        left = q[1:w + 1][::-1] * np.array([-1, 1])
        right = q[-w - 1:-1][::-1] * np.array([-1, 1])
        full = np.concatenate([left, q, right])
        q = np.stack([np.convolve(full[:, i], g / g.sum(), "valid") for i in (0, 1)], 1)
        q[-1, 0] = q[0, 0] = 0
        out = []
        for i, m in enumerate(cols):
            a, z = s[marks[i]], s[marks[i + 1]]
            r = np.linspace(0, 1, m + 1)
            r = r + 0.55 * np.sin(2 * math.pi * r) / (2 * math.pi) * -1      # closer together at both ends
            out.append(a + (z - a) * (r if i == len(cols) - 1 else r[:-1]))
        at = np.concatenate(out)
        return np.stack([np.interp(at, t, q[:, 0]), np.interp(at, t, q[:, 1])], 1)

    def stations(self, n):
        u = np.linspace(0, self.L, 800)
        e = np.array([self.edge(x) for x in u])
        ds = np.hypot(np.diff(u), 1.3 * np.diff(e)) + 0.004 * (np.minimum(u[1:], self.L - u[1:]) < 0.22) + 0.0022 * (np.abs(np.gradient(np.gradient(e)))[1:] > 2e-5)
        s = np.concatenate([[0], np.cumsum(ds)])
        return np.interp(np.linspace(0, s[-1], n), s, u)

    def surface(self, rows, cols, inset=0.0):
        """Points and normals of half the body, rows from front to back, columns from the sill to the middle of the roof."""
        c = self.c
        U = self.stations(rows)
        rings, along = [], []
        R0, R1 = c.get("nose", (0.17, 0.15)), c.get("tail", (0.24, 0.15))
        caps = [0.0, 0.3, 0.6, 0.82, 0.94] if rows > 34 else [0.0, 0.6, 0.94] if rows > 20 else [0.0, 0.9]
        def ring(u, k):
            q = self.section(u, cols)
            h0 = 0.52
            rings.append(np.stack([q[:, 0] * k, h0 + (q[:, 1] - h0) * k], 1))
            along.append(u)
        for k in caps:
            ring(0.0, k * (1 - R0[1]))
        for u in U:
            k = 1.0
            for d, (r, a) in ((u, R0), (self.L - u, R1)):
                if d < r:
                    k = min(k, 1 - a * (1 - math.sqrt(max(0.0, 1 - (1 - d / r) ** 2))))
            ring(u, k)
        for k in caps[::-1]:
            ring(self.L, k * (1 - R1[1]))
        q = np.array(rings)
        u = np.array(along)[:, None]
        x, z = q[..., 0].copy(), q[..., 1]
        # corners of the bumpers lie back, the face leans
        f0, f1 = np.clip(1 - u / 0.95, 0, 1) ** 1.6, np.clip(1 - (self.L - u) / 0.8, 0, 1) ** 1.6
        b0, b1 = c.get("bow", (0.30, 0.24))
        l0, l1 = c.get("rake", (0.16, 0.10))
        over = lambda d: 0.5 * (d + np.sqrt(d * d + 0.0016))
        nose = lambda x, z: b0 * (np.abs(x) / self.W) ** 2.6 + l0 * over(z - 0.50) + 0.10 * over(0.36 - z)
        rear = lambda x, z: b1 * (np.abs(x) / self.W) ** 2.6 + l1 * over(z - 0.55) + 0.10 * over(0.40 - z)
        y = u + f0 * nose(x, z) - f1 * rear(x, z)
        # the flat middle of nose and tail swells a little; it is one smooth function of x and z
        nc = len(caps)
        ends = []
        for rows_, edge_, face, sign in ((slice(0, nc), nc, nose, -1), (slice(-nc, None), -nc - 1, rear, 1)):
            w_, zc, hh = np.abs(x[edge_]).max(), (z[edge_].max() + z[edge_].min()) / 2, (z[edge_].max() - z[edge_].min()) / 2
            def out_of(x, z, face=face, w_=w_, zc=zc, hh=hh):
                return 0.02 * np.clip(1 - (x / w_) ** 2, 0, 1) * np.clip(1 - ((z - zc) / hh) ** 2, 0, 1) - face(x, z)
            y[rows_] = (0 if sign < 0 else self.L) + sign * out_of(x[rows_], z[rows_])
            e = 1e-3
            gx = (out_of(x[rows_] + e, z[rows_]) - out_of(x[rows_] - e, z[rows_])) / (2 * e)
            gz = (out_of(x[rows_], z[rows_] + e) - out_of(x[rows_], z[rows_] - e)) / (2 * e)
            ends.append((rows_, unit(np.stack([-gx, np.full(gx.shape, float(sign)), -gz], -1))))
        # what the side does between the wheels: a hollow, a crease above it, and a swell around each arch
        a0, a1, R = c["axles"][0], c["axles"][1], c["wheel"]
        out = smoothstep(0.55, 0.8, x / self.W)
        between = smoothstep(a0 + 0.25, a0 + 0.75, y) * (1 - smoothstep(a1 - 0.75, a1 - 0.25, y))
        crease = c.get("crease", 0.80) + 0.03 * (y - self.L / 2)
        dent = -0.016 * np.exp(-((z - 0.50) / 0.10) ** 2) * between
        dent += 0.012 * np.clip(1 - np.abs(z - crease) / 0.09, 0, 1) * smoothstep(a0 - 0.1, a0 + 0.5, y) * (1 - smoothstep(self.L - 0.5, self.L - 0.1, y))
        for a in (a0, a1):
            d = np.hypot(y - a, z - R)
            dent += c.get("flare", 0.022) * np.exp(-((d - R - 0.05) / 0.10) ** 2) * (z < R + 0.45)
        x += dent * out
        P = np.stack([x, y - self.L / 2, z], -1)
        dr, dc = np.gradient(P, axis=0), np.gradient(P, axis=1)
        dc[:, -1] = np.array([-1.0, 0, 0]) * np.linalg.norm(dc[:, -1], axis=-1, keepdims=True)   # level across the middle
        dc[:, 0] = np.array([1.0, 0, 0]) * np.linalg.norm(dc[:, 0], axis=-1, keepdims=True)
        N = np.cross(dc, dr)
        weak = np.linalg.norm(N, axis=-1) < 1e-9
        N[weak] = np.array([0, 0, 1.0])
        N = unit(N)
        # the surface looks outward: up on the roof
        if N[len(N) // 2, -1, 2] < 0:
            N = -N
        for rows_, n in ends:
            N[rows_] = n
        N[:, -1, 0] = N[:, 0, 0] = 0
        N = unit(N)
        P[:, -1, 0] = P[:, 0, 0] = 0
        return P - N * inset, N

    def y(self, u):
        return u - self.L / 2

    def windows(self, lod=0):
        """Outlines of the side windows in (y, z)."""
        c = self.c
        u = np.linspace(self.glass0, self.glass1 + 0.1, 240)
        lo = self.belt(u) + 0.035
        hi = np.array([self.edge(v) for v in u]) - c.get("pillar", 0.05)
        out = []
        for a, b in c["windows"]:
            k = (u >= a) & (u <= b) & (hi > lo + 0.02)
            if k.sum() < 3:
                continue
            v, l, h = u[k], lo[k], hi[k]
            line = np.concatenate([simple(np.stack([v, l], 1), TOL[lod]), simple(np.stack([v, h], 1)[::-1], TOL[lod])])
            line[:, 0] -= self.L / 2
            out.append(line)
        return out


def simple(line, tol):
    """The same open line with every point left out that lies closer than `tol` to it."""
    p = np.array(line, float)
    if len(p) < 3:
        return p
    d = p[-1] - p[0]
    L = np.linalg.norm(d)
    off = np.abs((p[:, 0] - p[0, 0]) * d[1] - (p[:, 1] - p[0, 1]) * d[0]) / L if L > 1e-9 else np.linalg.norm(p - p[0], axis=1)
    k = int(np.argmax(off))
    if off[k] < tol:
        return p[[0, -1]]
    return np.concatenate([simple(p[:k + 1], tol)[:-1], simple(p[k:], tol)])


TOL = (0.0012, 0.005, 0.02, 0.06)


def grow(poly, d):
    """An outline moved outward by d."""
    p = np.array(poly, float)
    area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    e0, e1 = unit(p - np.roll(p, 1, 0)), unit(np.roll(p, -1, 0) - p)
    n0, n1 = np.stack([e0[:, 1], -e0[:, 0]], 1), np.stack([e1[:, 1], -e1[:, 0]], 1)
    m = n0 + n1
    k = 2 / np.maximum(0.6, (m * m).sum(1, keepdims=True))
    return p + m * k * d * (1 if area > 0 else -1)


def rounded(x0, x1, z0, z1, r, n=4):
    out = []
    for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a + 90 * k / n)), cz + r * math.sin(math.radians(a + 90 * k / n))) for k in range(n + 1)]
    return out


def shell(b, lod):
    """The outer skin, cut into what it is made of. lod 0 has every gap, 1 the windows and lights, 2 and 3 the windows."""
    c = b.c
    rows, cols = [(66, (2, 2, 11, 6, 9)), (26, (1, 1, 5, 2, 4)), (13, (1, 1, 2, 1, 1)), (8, (1, 1, 1, 1, 1))][lod]
    P, N = b.surface(rows, cols)
    s = grid(P, N, "paint")
    y, L, W = b.y, b.L, b.W
    a0, a1, R = c["axles"][0], c["axles"][1], c["wheel"]
    s.s[s.n.mean(1)[:, 2] < -0.72] = S["gap"]
    if lod < 3:
        for a in (a0, a1):
            r = R + c.get("arch", 0.055)
            cut(s, TOP, [(W - 0.40, y(a) - r), (W + 0.1, y(a) - r), (W + 0.1, y(a) + r), (W - 0.40, y(a) + r)], "under", lambda q: (q.n.mean(1)[:, 2] < -0.3) & (q.p[:, :, 2].mean(1) < b.floor(a) + 0.09), ("paint", "gap"))
    # glass
    win = b.windows(lod)
    for w in win:
        if lod < 2:
            cut(s, SIDE, grow(w, 0.016), "gap", sideways(0.3))
    for w in win:
        cut(s, SIDE, w, "glass", sideways(0.3), ("paint", "gap"))
    if lod < 2:
        for a, z in c["pillars"]:       # black posts between the windows
            t = np.linspace(a, z, 2)
            lo, hi = b.belt(t) + 0.035, np.array([b.edge(v) for v in t]) - c.get("pillar", 0.05)
            cut(s, SIDE, np.stack([np.concatenate([t, t[::-1]]) - L / 2, np.concatenate([lo, hi[::-1]])], 1), "gloss", sideways(0.3), ("paint", "gap"))
    def across(u, back):
        """A line over the car at `u`, bent the way the glass is."""
        x = np.linspace(0, 1, (9, 5, 2, 2)[lod])
        We = W - 0.07 - c.get("lean", 0.36) * max(0, b.edge(u) - b.belt(u)) - c.get("post", 0.075)
        return np.stack([x * We, y(u) + (1 if back else -1) * -0 + (b.sweep[0] if not back else -b.sweep[1]) * x ** 2], 1)
    g0, g1 = c["windshield"]
    shield = np.concatenate([across(g0, False), across(g1, False)[::-1]])
    if lod < 2:
        cut(s, TOP, grow(shield, 0.022), "gap", upward())
    cut(s, TOP, shield, "glass", upward(), ("paint", "gap"))
    if "rearglass" in c:
        r0, r1 = c["rearglass"]
        rear = np.concatenate([across(r0, True), across(r1, True)[::-1]])
        if lod < 2:
            cut(s, TOP, grow(rear, 0.02), "gap", upward())
        cut(s, TOP, rear, "glass", upward(), ("paint", "gap"))
    if "backglass" in c:
        x1, x2, z0, z1 = c["backglass"]
        rear = [(-0.01, z0), (x1, z0), (x2, z1), (-0.01, z1)]
        if lod < 2:
            cut(s, FRONT, [(-0.01, z0 - 0.03), (x1 + 0.035, z0 - 0.03), (x2 + 0.035, z1 + 0.03), (-0.01, z1 + 0.03)], "gap", backward(0.25))
        cut(s, FRONT, rear, "glass", backward(0.25), ("paint", "gap"))
    if lod == 3:
        cut(s, FRONT, c["lights"]["tail"], "tail", backward())
        return s
    # lights
    h = c["lights"]
    for poly, mask in ((h["front"], forward()), (h["side"], lambda q: sideways(0.3)(q) & ~forward()(q))):
        cut(s, FRONT if mask is not None and poly is h["front"] else SIDE, [(p[0] if poly is h["front"] else y(p[0]), p[1]) for p in poly], "lens", mask)
    for poly, mask in ((h["tail"], backward()), (h["tailside"], lambda q: sideways(0.3)(q) & ~backward()(q))):
        cut(s, FRONT if poly is h["tail"] else SIDE, [(p[0] if poly is h["tail"] else y(p[0]), p[1]) for p in poly], "tail", mask)
    # wheel arches: a hole in the side
    if lod < 3:
        for a in (a0, a1):
            r = R + c.get("arch", 0.055)
            t = np.linspace(0, math.pi, 25 if lod == 0 else 13 if lod == 1 else 7)
            hole = [(y(a) + r * math.cos(v), R + r * math.sin(v)) for v in t] + [(y(a) - r, 0.0), (y(a) + r, 0.0)]
            if c.get("clad") and lod < 2:
                ring = [(y(a) + (r + 0.06) * math.cos(v), R + (r + 0.06) * math.sin(v)) for v in t] + [(y(a) - r - 0.06, 0.0), (y(a) + r + 0.06, 0.0)]
                cut(s, SIDE, ring, "trim", sideways(0.12), ("paint",))
            cut(s, SIDE, hole, "under", lambda q: q.p[:, :, 0].mean(1) > W * 0.45, ("paint", "trim"))
    if c.get("clad") and lod < 3:
        cut(s, SIDE, [(-L, 0), (L, 0), (L, c["clad"]), (-L, c["clad"])], "trim", lambda q: q.p[:, :, 0].mean(1) > -1)
    elif lod < 2:
        cut(s, SIDE, [(-L, 0), (L, 0), (L, b.floor(L / 2) + 0.035), (-L, b.floor(L / 2) + 0.035)], "trim", lambda q: q.p[:, :, 0].mean(1) > -1)
    # nose and tail
    for poly in c["grille"]:
        cut(s, FRONT, poly, "gap", forward(0.2), ("paint", "trim"))
    if lod < 2:
        for poly in c.get("tailtrim", []):
            cut(s, FRONT, poly, "trim", backward(0.1))
    if lod == 0:
        gap = 0.007
        for line in c["gaps"]["side"]:
            cut(s, SIDE, strip([(y(u), z) for u, z in line], gap), "gap", lambda q: sideways(0.2)(q) & ~forward(0.3)(q) & ~backward(0.3)(q))
        for line in c["gaps"]["top"]:
            cut(s, TOP, strip([(x, y(u)) for x, u in line], gap), "gap", upward(0.6))
        for line in c["gaps"]["rear"]:
            cut(s, FRONT, strip(line, gap), "gap", backward(0.1))
        for line in c["gaps"].get("front", []):
            cut(s, FRONT, strip(line, gap), "gap", forward(0.1))
        # slats: what is left of the grille stands in front
        for z in c.get("slats", []):
            for poly in c["grille"][:1]:
                k = np.array(poly)
                cut(s, FRONT, [(-0.01, z), (k[:, 0].max(), z), (k[:, 0].max(), z + 0.012), (-0.01, z + 0.012)], "gloss", forward(0.2), ("gap",))
        for x in c.get("bars", []):
            cut(s, FRONT, [(x, 0.1), (x + 0.012, 0.1), (x + 0.012, 1.2), (x, 1.2)], "gloss", forward(0.2), ("gap",))
        for poly in h.get("led", []):
            cut(s, FRONT, poly, "led", backward(0.1), ("tail",))
        for poly in c.get("reflectors", []):
            cut(s, FRONT, poly, "tail", backward(0.1), ("paint", "trim"))
    return s


def wheel(c, a, lod, L):
    """One wheel at the left side, axle at (a, R)."""
    R, w = c["wheel"], c.get("tire", 0.215)
    x = c["width"] / 2 - w / 2 - (0.012 if a < L / 2 else 0.004)
    rr = R - c.get("sidewall", 0.115)
    h = w / 2
    at = dict(x=x, y=a - L / 2, z=R)
    if lod >= 2:
        if lod == 3:
            t = np.linspace(0, 2 * math.pi, 9)
            ring = lambda r, d=0.0: [(x + h + d, a - L / 2 + r * math.cos(v), R + r * math.sin(v)) for v in t]
            return flat([[(x + h, a - L / 2, R), p, q] for p, q in zip(ring(R), ring(R)[1:])], "rubber", (1, 0, 0)).add(
                flat([[(x + h + 0.01, a - L / 2, R), p, q] for p, q in zip(ring(rr, 0.01)[::2], ring(rr, 0.01)[2::2])], "disc", (1, 0, 0)))
        s = lathe([(-h, R - 0.01), (h, R - 0.01), (h, rr)], 12, "rubber", **at)
        s.add(lathe([(h, rr), (h - 0.02, 0.001)], 12, "rim", **at))
        # the dark between the spokes
        n = c["spokes"][0]
        def g(r, t):
            return (x + h - 0.02 * (1 - r / rr) + 0.004, a - L / 2 + r * math.cos(t), R + r * math.sin(t))
        for k in range(n):
            t, q = 2 * math.pi * (k + 0.5) / n + 0.3, math.pi / n
            s.add(quad(g(0.34 * rr, t - 0.35 * q), g(0.88 * rr, t - 0.66 * q), g(0.88 * rr, t + 0.66 * q), g(0.34 * rr, t + 0.35 * q), "gap", (1, 0, 0)))
        return s
    side = 36 if lod == 0 else 14
    if lod == 0:
        prof = [(-h + 0.01, rr), (-h - 0.004, rr + 0.03), (-h + 0.002, R - 0.045), (-h + 0.02, R - 0.008), (-h + 0.04, R),
                (-0.040, R), (-0.037, R - 0.008), (-0.028, R - 0.008), (-0.025, R), (0.025, R), (0.028, R - 0.008), (0.037, R - 0.008), (0.040, R),
                (h - 0.04, R), (h - 0.02, R - 0.008), (h - 0.002, R - 0.045), (h + 0.004, rr + 0.03), (h - 0.006, rr)]
    else:
        prof = [(-h, rr), (-h, R - 0.03), (-h + 0.03, R), (h - 0.03, R), (h, R - 0.03), (h - 0.002, rr)]
    s = lathe(prof, side, "rubber", **at)
    s.add(lathe([(h - 0.006, rr + 0.002), (h - 0.004, rr - 0.006), (h - 0.014, rr - 0.014), (h - 0.03, rr - 0.02), (-h + 0.02, rr - 0.03)] if lod == 0 else [(h - 0.004, rr + 0.002), (h - 0.05, rr - 0.02)], side, "rim", **at))
    s.add(lathe([(-0.012, rr - 0.02), (-0.02, 0.001)], side, "gap", **at))
    n, pair, w0, w1 = c["spokes"]
    face, hub = h - 0.028, 0.062
    for k in range(n):
        for off in ((-pair, pair) if pair else (0,)):
            t = 2 * math.pi * k / n + 0.3
            u, v = np.array([0, math.cos(t), math.sin(t)]), np.array([0, -math.sin(t), math.cos(t)])
            o = np.array([x, a - L / 2, R])
            r0, r1 = hub * 0.6, rr - 0.012
            def p(r, side_, d):
                f = (r - r0) / (r1 - r0)
                half = (w0 + (w1 - w0) * f) / 2
                depth = face - 0.018 * (1 - f) * 0 - 0.022 * math.sin(math.pi * f * 0.5) * 0 + 0.012 * f
                return o + u * r + v * (off * (0.55 + 0.75 * f) + side_ * half * (0.72 if d == 0 else 1.0)) + np.array([depth - d, 0, 0])
            steps = (r0, (r0 + r1) / 2, r1) if lod == 0 else (r0, r1)
            for q0, q1 in zip(steps, steps[1:]):
                s.add(quad(p(q0, -1, 0), p(q1, -1, 0), p(q1, 1, 0), p(q0, 1, 0), "rim", (1, 0, 0)))
                if lod == 0:
                    s.add(quad(p(q0, -1, 0), p(q1, -1, 0), p(q1, -1, 0.02), p(q0, -1, 0.02), "rim", -v + np.array([0.3, 0, 0])))
                    s.add(quad(p(q0, 1, 0), p(q1, 1, 0), p(q1, 1, 0.02), p(q0, 1, 0.02), "rim", v + np.array([0.3, 0, 0])))
    s.add(lathe([(face - 0.03, hub), (face + 0.002, hub - 0.006), (face + 0.006, hub * 0.55), (face + 0.006, 0.001)], 16 if lod == 0 else 8, "rim", **at))
    if lod == 0:
        s.add(lathe([(0.0, 0.155), (0.012, 0.155), (0.012, 0.07)], 28, "disc", **at))
        s.add(rbox((x + 0.01, a - L / 2 + 0.115, R + 0.03), (0.07, 0.07, 0.17), 0.012, "trim", 1))
        for k in range(5):
            t = 2 * math.pi * k / 5 + 0.3
            q = np.array([x + face + 0.007, a - L / 2 + 0.036 * math.cos(t), R + 0.036 * math.sin(t)])
            s.add(quad(q + (0, -.008, -.008), q + (0, .008, -.008), q + (0, .008, .008), q + (0, -.008, .008), "gap", (1, 0, 0)))
    return s


def underside(b, lod):
    """Floor, wheel wells: dark, and nothing to look at."""
    c, L, W = b.c, b.L, b.W
    a0, a1, R = c["axles"][0], c["axles"][1], c["wheel"]
    r = R + c.get("arch", 0.055)
    s = Soup()
    z = b.floor(L / 2) + 0.02
    ins = W - 0.40
    if lod < 2:
        for a in (a0, a1):
            t = np.linspace(0, math.pi, 17 if lod == 0 else 8)
            ring = np.stack([np.cos(t) * r, np.sin(t) * r + R], 1)
            ring = np.concatenate([[[r, z]], ring, [[-r, z]]])
            P = np.array([[(x, b.y(a) + q[0], q[1]) for q in ring] for x in (ins, W - 0.03)])
            N = np.repeat(unit(np.stack([0 * ring[:, 0], -ring[:, 0], R - ring[:, 1]], 1))[None], 2, 0)
            s.add(grid(P, N, "under"))
            fan = [[(ins, b.y(a), z), (ins, b.y(a) + p[0], p[1]), (ins, b.y(a) + q[0], q[1])] for p, q in zip(ring, ring[1:])]
            s.add(flat(fan, "under", (1, 0, 0)))
    return s


def details(b, lod):
    """What sticks out: mirrors, handles, plates, wipers, rails."""
    c, L, W = b.c, b.L, b.W
    s = Soup()
    if lod == 2:
        return s.add(quad((0, b.y(L) + 0.02, c["plates"][1] - 0.07), (0.15, b.y(L) + 0.02, c["plates"][1] - 0.07), (0.15, b.y(L) + 0.02, c["plates"][1] + 0.07), (0, b.y(L) + 0.02, c["plates"][1] + 0.07), "plate", (0, 1, 0)))
    m = c["mirror"]
    k = 3 if lod == 0 else 1
    mx, my, mz = W + 0.075, b.y(m[0]), m[1]
    s.add(rbox((mx, my, mz), (0.20, 0.13, 0.135), 0.055, "paint", k))
    if lod == 0:
        s.add(rbox((W - 0.03, my - 0.01, mz - 0.055), (0.12, 0.05, 0.03), 0.012, "trim", 2))
        s.add(quad((mx - 0.075, my + 0.066, mz - 0.045), (mx + 0.075, my + 0.066, mz - 0.045), (mx + 0.075, my + 0.066, mz + 0.045), (mx - 0.075, my + 0.066, mz + 0.045), "chrome", (0, 1, 0)))
        s.add(quad((mx - 0.085, my + 0.0655, mz - 0.055), (mx + 0.085, my + 0.0655, mz - 0.055), (mx + 0.085, my + 0.0655, mz + 0.055), (mx - 0.085, my + 0.0655, mz + 0.055), "gap", (0, 1, 0)))
    if lod < 2:
        P, _ = b.surface(60, (1, 2, 8, 4, 4))
        flatp = P.reshape(-1, 3)
        def on(u, z):
            d = (flatp[:, 1] - b.y(u)) ** 2 + (flatp[:, 2] - z) ** 2 + (flatp[:, 0] < W * 0.6)
            return flatp[np.argmin(d), 0]
        for u, z in c["handles"]:
            s.add(rbox((on(u, z) + 0.014, b.y(u), z), (0.035, 0.17, 0.028), 0.012, c.get("handle", "paint"), 2 if lod == 0 else 1))
            if lod == 0:
                s.add(rbox((on(u, z) - 0.003, b.y(u), z), (0.012, 0.13, 0.05), 0.005, "gap", 1))
        # the plate: blank on purpose
        for sign, z, u in ((-1, c["plates"][0], 0.0), (1, c["plates"][1], L)):
            col = flatp[(np.abs(flatp[:, 0]) < 0.2) & (np.abs(flatp[:, 2] - z) < 0.09)]
            face = (col[:, 1].min() if sign < 0 else col[:, 1].max()) if len(col) else b.y(u)
            y = face + sign * 0.008
            s.add(quad((0, y, z - 0.08), (0.155, y, z - 0.08), (0.155, y, z + 0.08), (0, y, z + 0.08), "trim", (0, sign, 0)))
            y += sign * 0.003
            s.add(quad((0, y, z - 0.073), (0.148, y, z - 0.073), (0.148, y, z + 0.073), (0, y, z + 0.073), "plate", (0, sign, 0)))
            if lod == 0:
                s.add(quad((0.155, y - sign * 0.003, z - 0.08), (0.155, y - sign * 0.05, z - 0.08), (0.155, y - sign * 0.05, z + 0.08), (0.155, y - sign * 0.003, z + 0.08), "trim", (1, 0, 0)))
                s.add(quad((0, y - sign * 0.003, z + 0.08), (0.155, y - sign * 0.003, z + 0.08), (0.155, y - sign * 0.05, z + 0.08), (0, y - sign * 0.05, z + 0.08), "trim", (0, 0, 1)))
        if c.get("rails"):
            u = np.linspace(*c["rails"], 15 if lod == 0 else 5)
            pts = []
            for v in u:
                e = b.edge(v)
                x = W - 0.07 - c.get("lean", 0.36) * max(0, e - b.belt(v)) - 0.02
                lift = 0.030 * (1 - abs(2 * (v - u[0]) / (u[-1] - u[0]) - 1) ** 6)
                pts.append((x, b.y(v), e + 0.016 + lift))
            s.add(tube(pts, 0.014, "trim", 6 if lod == 0 else 4))
    if lod == 0:
        # wipers on the lower edge of the windshield, only on one side each but close enough mirrored
        g0 = c["windshield"][0]
        def ws(x, u):
            q = x / (W - 0.07)
            return (x, b.y(u + b.sweep[0] * q * q), b.top(u) + 0.012 - 0.03 * q ** 2.4)
        s.add(tube([ws(0.03, g0 + 0.035), ws(0.30, g0 + 0.05), ws(0.55, g0 + 0.06)], 0.007, "trim", 5))
        s.add(rbox((0, b.y(c["fin"][0]), b.top(c["fin"][0]) + 0.008), (0.03, 0.12, 0.05), 0.014, "gloss", 2))
        for x, _, z in c.get("exhaust", []):
            col = flatp[(np.abs(flatp[:, 0] - x) < 0.1) & (np.abs(flatp[:, 2] - z) < 0.06)]
            u = (col[:, 1].max() if len(col) else L / 2 - 0.1) + L / 2 - 0.085
            s.add(tube([(x, b.y(u), z), (x, b.y(u) + 0.10, z)], 0.032, "chrome", 12))
            s.add(tube([(x, b.y(u) + 0.10, z), (x, b.y(u), z)], 0.027, "gap", 12))
    return s


def lamps(b):
    """Behind the clear lens: two round projectors and a strip."""
    s = Soup()
    P0, _ = b.surface(60, (1, 2, 8, 4, 4))
    skin = P0.reshape(-1, 3)
    skin = skin[skin[:, 1] < b.y(0.7)]
    for x, _, z, r in b.c["lights"]["bulbs"]:
        n = 14
        u = skin[np.argmin((skin[:, 0] - x) ** 2 + (skin[:, 2] - z) ** 2), 1] + b.L / 2 + 0.062
        P, N = [], []
        for i in range(5):
            t = math.pi / 2 * i / 4
            P.append([(x + r * math.cos(t) * math.cos(2 * math.pi * k / n), b.y(u) - r * 0.7 * math.sin(t), z + r * math.cos(t) * math.sin(2 * math.pi * k / n)) for k in range(n + 1)])
            N.append([(math.cos(t) * math.cos(2 * math.pi * k / n), -math.sin(t) - 0.05, math.cos(t) * math.sin(2 * math.pi * k / n)) for k in range(n + 1)])
        s.add(grid(np.array(P), unit(np.array(N)), "chrome"))
        s.add(tube([(x, b.y(u) + 0.03, z), (x, b.y(u) - 0.01, z)], r * 1.18, "gloss", 14))
    return s


def cabin(b):
    """Seats, dash and the inside of the skin, seen through the glass."""
    c, L, W = b.c, b.L, b.W
    P, N = b.surface(28, (1, 1, 4, 3, 5), 0.05)
    s = grid(P, N, "cloth", flip=True)
    y = b.y
    for w in b.windows():
        cut(s, SIDE, grow(simple(w, 0.01), 0.02), "glass", lambda q: q.n.mean(1)[:, 0] < -0.05, ("cloth",))
    g0, g1 = c["windshield"]
    def opening(u0, u1, bend, side):
        x = np.linspace(0, 1, 7)
        a, z_ = [np.stack([x * (W - 0.03 - c.get("lean", 0.36) * max(0, b.edge(u) - b.belt(u))) , y(u) + bend * x ** 2], 1) for u in (u0, u1)]
        cut(s, TOP, np.concatenate([a, z_[::-1]]), "glass", side, ("cloth",))
    opening(g0 - 0.15, g1 + 0.03, b.sweep[0], lambda q: (q.n.mean(1)[:, 2] < -0.1) & (q.p[:, :, 2].mean(1) > b.belt(g0) - 0.1))
    if "rearglass" in c:
        opening(c["rearglass"][0] - 0.12, c["rearglass"][1] + 0.12, -b.sweep[1], lambda q: q.n.mean(1)[:, 2] < -0.1)
    if "backglass" in c:
        x1, x2, z0, z1 = c["backglass"]
        cut(s, FRONT, [(-0.01, z0 - 0.02), (x1 + 0.02, z0 - 0.02), (x2 + 0.02, z1 + 0.02), (-0.01, z1 + 0.02)], "glass", lambda q: q.n.mean(1)[:, 1] < -0.2, ("cloth",))
    c0, c1 = g0 - 0.10, c["seatback"] + (0.3 if "backglass" in c else 0)
    u = s.p.mean(1)[:, 1] + L / 2
    z = s.p.mean(1)[:, 2]
    keep = (s.s != S["glass"]) & (u > c0) & (u < c1) & (z > 0.30)
    up = s.n.mean(1)[:, 2]
    s.s[(up < -0.55) & (z > 1.0)] = S["liner"]
    s = s.pick(keep)
    s.add(quad((0, y(c0), 0.31), (W - 0.1, y(c0), 0.31), (W - 0.1, y(c1), 0.31), (0, y(c1), 0.31), "cloth", (0, 0, 1)))
    deck = b.belt(g0) - 0.03
    s.add(quad((0, y(g0 - 0.05), deck), (W - 0.12, y(g0 + 0.02), deck - 0.01), (W - 0.12, y(g0 + 0.62), deck - 0.03), (0, y(g0 + 0.60), deck), "trim", (0, 0, 1)))
    s.add(rbox((0, y(g0 + 0.62), deck - 0.13), (2 * W - 0.24, 0.22, 0.24), 0.06, "trim", 2))
    f = c["seats"][0]
    x = W * 0.46
    hip = c.get("hip", 0.52)
    def seat(u, x, width, slot="cloth"):
        s.add(rbox((x, y(u), hip - 0.08), (width, 0.52, 0.20), 0.07, slot, 2))
        s.add(rbox((x, y(u + 0.30), hip + 0.27), (width, 0.17, 0.62), 0.075, slot, 2, rot_x(-16)))
        s.add(rbox((x, y(u + 0.42), hip + 0.70), (min(0.27, width * 0.5), 0.10, 0.19), 0.045, slot, 2, rot_x(-10)))
    seat(f, x, 0.50)
    for r in c["seats"][1:]:
        s.add(rbox((0, y(r), hip - 0.06), (2 * W - 0.42, 0.50, 0.20), 0.07, "cloth", 2))
        s.add(rbox((0, y(r + 0.30), hip + 0.26), (2 * W - 0.42, 0.16, 0.58), 0.07, "cloth", 2, rot_x(-18)))
        s.add(rbox((x, y(r + 0.42), hip + 0.62), (0.26, 0.09, 0.15), 0.04, "cloth", 2, rot_x(-10)))
    # keep to one half: the mirror image makes the other
    return clip_half(s)


def clip_half(s):
    """Only what lies at x >= 0; what crosses the middle is cut there."""
    far = 4.0
    lo = s.p[:, :, 0].min(1)
    hi = s.p[:, :, 0].max(1)
    cross = (lo < -1e-5) & (hi > 1e-5)
    keep = s.pick((lo >= -1e-5))
    P, N, L = [], [], []
    for i in np.nonzero(cross)[0]:
        p, n = list(s.p[i]), list(s.n[i])
        q, m = [], []
        for k in range(3):
            a, b_, na, nb = p[k], p[(k + 1) % 3], n[k], n[(k + 1) % 3]
            if a[0] >= 0:
                q.append(a), m.append(na)
            if (a[0] >= 0) != (b_[0] >= 0):
                t = a[0] / (a[0] - b_[0])
                q.append(a + (b_ - a) * t), m.append(na + (nb - na) * t)
        for k in range(1, len(q) - 1):
            P.append([q[0], q[k], q[k + 1]]), N.append([m[0], m[k], m[k + 1]]), L.append(s.s[i])
    if P:
        keep.add(Soup(np.array(P), unit(np.array(N)), np.array(L)))
    return keep


def steering(b):
    """On the left, so it is added after mirroring."""
    c = b.c
    u, x, z = c["windshield"][0] + 0.86, b.W * 0.46, b.belt(c["windshield"][0]) - 0.03
    t = np.linspace(0, 2 * math.pi, 21)
    m = rot_x(-22)
    ring = np.stack([np.cos(t) * 0.18, 0 * t, np.sin(t) * 0.18], 1) @ m.T + np.array([x, b.y(u), z])
    return tube(ring, 0.014, "trim", 6).add(rbox((x, b.y(u), z), (0.30, 0.04, 0.07), 0.018, "trim", 1, m))


def build(name):
    """{level: opaque soup} and the clear glass of level 0."""
    b = Body(CARS[name])
    out = {}
    glass = None
    for lod in range(4):
        s = shell(b, lod)
        s = s.pick(s.s != S["under"])        # the wheel arches
        if "bed" in b.c:
            u0, u1, x1, floor = b.c["bed"]
            cut(s, TOP, [(-0.01, b.y(u0)), (x1, b.y(u0)), (x1, b.y(u1)), (-0.01, b.y(u1))], "under", upward(0.5), ("paint", "gap", "trim"))
            recess(s, "under", 0, "trim", lambda p, n: np.stack([p[:, 0], p[:, 1], np.full(len(p), floor)], 1))
            s.n[s.s == S["under"]] = np.array([0, 0, 1.0])
            s.s[s.s == S["under"]] = S["trim"]
        if lod == 0:
            pane = s.pick((s.s == S["glass"]) | (s.s == S["lens"]))
            pane.p[pane.s == S["glass"]] -= pane.n[pane.s == S["glass"]] * 0.006
            glass = pane.mirror()
            recess(s, "glass", 0.02, "gap")
            s = s.pick(s.s != S["glass"])
            recess(s, "lens", 0.07, "bucket")
            s.s[s.s == S["lens"]] = S["bucket"]
            # the open part of the grille lies back (door gaps are as narrow as they look and stay)
            wide = (s.s == S["gap"]) & (s.n.mean(1)[:, 2] > -0.5) & (s.p[:, :, 1].mean(1) < b.y(0.45)) & (s.p[:, :, 2].mean(1) < b.c["grille"][0][2][1] + 0.02)
            s.s[wide] = S["amber"]
            recess(s, "amber", 0.022, "gap")
            s.s[s.s == S["amber"]] = S["gap"]
            s.add(lamps(b))
            s.add(cabin(b))
        s.add(underside(b, lod))
        if lod < 3:
            s.add(details(b, lod))
        for a in b.c["axles"]:
            s.add(wheel(b.c, a, lod, b.L))
        s = s.mirror()
        if lod == 0:
            s.add(steering(b))
        out[lod] = s
    return b, out, glass


def shade(s, over, reach=0.9, rays=40):
    """How much of the sky each corner sees past the car itself and the ground under it, 0..1."""
    g = 30.0
    v = np.concatenate([over.p.reshape(-1, 3), [[-g, -g, 0], [g, -g, 0], [g, g, 0], [-g, g, 0]]])
    n = len(over.p) * 3
    tree = BVHTree.FromPolygons([Vector(p) for p in v], [(i, i + 1, i + 2) for i in range(0, n, 3)] + [(n, n + 1, n + 2), (n, n + 2, n + 3)])
    rng = np.random.default_rng(7)
    d = rng.normal(size=(rays, 3))
    d = unit(d)
    done, out = {}, np.zeros(s.p.shape[:2])
    for i in range(len(s.p)):
        for k in range(3):
            p, m = s.p[i, k], s.n[i, k]
            key = (tuple(np.round(p, 3)), tuple(np.round(m, 1)))
            if key not in done:
                w = unit(d + m * 1.02)
                o = Vector(p + m * 0.006)
                hit = 0.0
                for q in w:
                    h = tree.ray_cast(o, Vector(q), reach)
                    if h[0] is not None:
                        hit += 1 - 0.35 * (h[3] / reach)
                done[key] = 1 - hit / rays
            out[i, k] = done[key]
    return out


def write_glb(path, parts):
    """parts: {name: (positions, normals, surf, index)}, already in game axes."""
    blob, views, acc, meshes, nodes = b"", [], [], [], []
    def put(a, ctype, kind, target, norm=False, bounds=False):
        nonlocal blob
        blob += b"\0" * (-len(blob) % 4)
        raw = a.tobytes()
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw), "target": target, **({"byteStride": a.strides[0]} if target == 34962 else {})})
        blob += raw
        x = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind}
        if norm:
            x["normalized"] = True
        if bounds:
            x["min"], x["max"] = [float(v) for v in a.min(0)], [float(v) for v in a.max(0)]
        acc.append(x)
        return len(acc) - 1
    for name, (p, n, s, i) in parts.items():
        n8 = np.zeros((len(n), 4), np.int8)
        n8[:, :3] = np.round(n * 127)
        meshes.append({"name": name, "primitives": [{"attributes": {
            "POSITION": put(p.astype("<f4"), 5126, "VEC3", 34962, bounds=True), "NORMAL": put_normal(put, n8), "_SURF": put(s.astype(np.uint8), 5121, "VEC4", 34962)},
            "indices": put(i.astype("<u4").reshape(-1), 5125, "SCALAR", 34963)}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1})
    doc = {"asset": {"version": "2.0", "generator": "blender/streets/build_cars.py"}, "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
           "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    blob += b"\0" * (-len(blob) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
    return 28 + len(js) + len(blob)


def put_normal(put, n8):
    return put(n8, 5120, "VEC3", 34962, norm=True)


def indexed(s, ao):
    """Shared corners, in game axes (x, z up, -y)."""
    p = s.p.reshape(-1, 3)
    n = s.n.reshape(-1, 3)
    p = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)
    n = np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1)
    surf = np.zeros((len(p), 4), int)
    surf[:, 0] = np.repeat(s.s, 3)
    surf[:, 1] = np.clip(np.round(ao.reshape(-1) * 255), 0, 255)
    k = np.concatenate([np.round(p * 2000), np.round(n * 40), surf[:, :1]], 1).astype(int)
    _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    idx = inv.reshape(-1, 3)
    idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
    return p[first], n[first], surf[first], idx


# ---- preview ----
LOOK = {"paint": ("#c9cbcc", 0.28, 0.1), "trim": ("#1a1b1c", 0.62, 0), "gloss": ("#08090a", 0.15, 0), "gap": ("#040404", 0.9, 0), "rubber": ("#17171a", 0.85, 0),
        "rim": ("#9a9da1", 0.32, 0.9), "chrome": ("#d5d8da", 0.12, 1), "glass": ("#0b1012", 0.05, 0), "lens": ("#cfd6da", 0.05, 0), "tail": ("#8d0a0d", 0.08, 0), "amber": ("#b85a10", 0.2, 0),
        "bucket": ("#54585c", 0.3, 0.8), "cloth": ("#2a2a2c", 0.9, 0), "liner": ("#8d8a84", 0.95, 0), "plate": ("#d8dade", 0.5, 0), "under": ("#0b0b0b", 0.95, 0), "disc": ("#7b7d80", 0.4, 0.9), "led": ("#ff6a5a", 0.15, 0)}


def look(name, glass=False):
    key = name + ("_pane" if glass else "")
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    col, rough, metal = LOOK[name]
    rgb = [(int(col[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough, metal
    if name == "paint":
        p.inputs["Coat Weight"].default_value, p.inputs["Coat Roughness"].default_value = 1.0, 0.03
    if glass:
        p.inputs["Alpha"].default_value = 0.42 if name == "glass" else 0.12
    return m


def as_object(name, s, glass=False):
    me = bpy.data.meshes.new(name)
    v = s.p.reshape(-1, 3)
    me.from_pydata(v.tolist(), [], np.arange(len(v)).reshape(-1, 3).tolist())
    used = sorted(set(s.s.tolist()))
    for k in used:
        me.materials.append(look(SLOTS[k], glass))
    me.polygons.foreach_set("material_index", [used.index(k) for k in s.s.tolist()])
    me.normals_split_custom_set(s.n.reshape(-1, 3).tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    args = paths.script_args()
    want = [a for a in args if a in CARS] or list(CARS)
    preview = "--preview" in args
    scene.reset()
    parts, report = {}, []
    for name in want:
        b, lods, glass = build(name)
        report.append("%-10s %s, glass %d" % (name, " ".join("%d" % len(lods[k].s) for k in range(4)), len(glass.s)))
        print(report[-1], flush=True)
        if preview:
            o = [as_object(name, lods[0]), as_object(name + "_glass", glass, True)]
            render.sky(38, 215 if "--back" not in args else 35)
            render.ground(200, "#5b5b5c", roughness=0.9)
            L = b.L
            views = {"front": ((3.2, -L / 2 - 2.6, 1.65), (0.2, -0.3, 0.7), 32), "rear": ((3.4, L / 2 + 2.6, 1.65), (0.1, 0.4, 0.75), 32),
                     "side": ((7.6, 0.0, 1.5), (0, 0, 0.72), 42), "close": ((2.3, -1.0, 1.6), (0.4, 0.5, 0.85), 28), "nose": ((0.9, -L / 2 - 2.0, 1.5), (0.1, -L / 2 + 0.3, 0.6), 35)}
            pick = [a[7:] for a in args if a.startswith("--view=")]
            files = []
            for v, (eye, at, lens) in views.items():
                if pick and v not in pick:
                    continue
                files.append(render.still(paths.scratch("streets", "car_%s_%s.png" % (name, v)), render.camera(name + v, eye, at, lens), size=(960, 540), samples=32))
            for q in o:
                bpy.data.objects.remove(q)
            continue
        for k in range(4):
            ao = shade(lods[k], lods[0] if k == 0 else lods[k], rays=40 if k == 0 else 28)
            parts["%s_%d" % (name, k)] = indexed(lods[k], ao)
        parts[name + "_glass"] = indexed(glass, np.ones(glass.p.shape[:2]))
    if not preview:
        dst = os.path.join(paths.REPO, "public", "models", "streets", "cars.glb")
        size = write_glb(dst, parts)
        print("[cars] wrote %s, %.2f MB, %d triangles" % (os.path.basename(dst), size / 1e6, sum(len(p[3]) for p in parts.values())))
        for n, p in parts.items():
            print("   %-16s %6d triangles %6d vertices, %s .. %s" % (n, len(p[3]), len(p[0]), np.round(p[0].min(0), 2), np.round(p[0].max(0), 2)))


main()
