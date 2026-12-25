"""Shared facade kit for the four Campus Village halls.

One Kit collects the faces of one building at one level of detail and turns them into a single Blender mesh with a few
materials. Building scripts call the same functions for both levels: with lod=0 a window is a real opening with
reveals, frame, bars, glass and sill; with lod=1 the same call becomes one quad from the `far` atlas.

Coordinates: the building's grid frame (u, v) in meters, heights in absolute game Y (Kit subtracts base_y).
Walls run from p0 to p1 with the outside on the right, so a counter-clockwise outline faces outward and s grows to the
right when you look at the wall from outside.

Nothing is laid closer than 2 cm over a parallel face: the game's near plane is 0.1 m, so thin decals would flicker.
Randomness is crc32 of (building, wall, floor, column), the same every run.
"""
import math
import zlib
from collections import Counter

import numpy as np

import tex

GRID = 1024.0            # vertices snap to 1/1024 m, which also compresses well
LM = 2048                # lightmap layout resolution the padding is made for
WHITE = (1.0, 1.0, 1.0)

C = {k: tex.lin(v) for k, v in dict(
    pink="#cda593", cream="#e6d8be", stone="#e1ceb4", sign="#dcd8cc", trim="#efe5d0", green="#2f3f39", green_l="#5f7a6c", spandrel="#48605a", brown="#5d4338",
    gutter="#40322d", soffit="#8a7663", red="#823a2e", white="#eceae4", black="#23262a", deck="#b9b5ac", deck_d="#8f8c86", metal="#a9adb0",
    concrete="#b3aca0", cv2="#ebe7e0", cv2_u="#cfd0d1", cv2_s="#bfc2c4", cv2_d="#aeb2b7", shade="#655d61", salmon="#e2a48a", salmon_l="#efc0a6", silver="#c3c8cb", blue="#2f62a3", teal="#2c7f97", teal_l="#6f979c", bronze="#3d3734", yellow="#dca544", glass="#26333a",
    darkbrick="#6e3329", door="#a5634f", dark="#15181a", awning="#2d4a41", asphalt="#55565a").items()}


def rnd(*key):
    return zlib.crc32(repr(key).encode()) / 4294967296.0


def mul(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Win:
    """One window type. Sizes in meters; `bars` are ('v'|'h', position 0..1, from 0..1, to 0..1) inside the frame."""

    def __init__(self, name, w, h, depth=0.16, frame=0.055, fd=0.06, bars=(), arch=0.0, ring=0.0, sill=None, lintel=None, room="W", rooms=None, fcol="green",
                 rev=None, units=1, bar=0.045, seg=8, inner=True, lit=1.0, panels=None, quarter=None, blank=None, surround=None, trims=(), stack=1):
        self.name, self.w, self.h, self.depth, self.frame, self.fd = name, w, h, depth, frame, fd
        self.bars, self.arch, self.ring, self.sill, self.lintel, self.room, self.rooms = tuple(bars), arch, ring, sill, lintel, room, rooms
        self.quarter = quarter          # 'l' or 'r': which half of the shared arch this window shows
        self.blank = blank              # sunk wall panel of this shade instead of a window
        self.surround = surround        # flat stone surround: (side width, head height, sill height, projection)
        self.trims = tuple(trims)       # wall colour round the opening: (extra half width, z0, z1, colour), z from the sill
        self.stack = stack              # storeys behind one tall window, each with its own room
        self.fcol, self.rev, self.units, self.bar, self.seg, self.inner, self.lit, self.panels = fcol, rev, units, bar, seg, inner, lit, panels

    def arc(self, grow=0.0, seg=None):
        """Head curve from the left springing to the right one: [(ds, dz above the opening's bottom)], radially grown."""
        n = seg or self.seg
        a, r = self.w / 2, self.arch
        R = (a * a + r * r) / (2 * r)
        cz = self.h - R
        t = math.asin(min(1.0, a / R)) if r < a else math.pi / 2 + (math.asin((r - R) / R) if r > a else 0.0)
        return [((R + grow) * math.sin(-t + 2 * t * i / n), cz + (R + grow) * math.cos(-t + 2 * t * i / n)) for i in range(n + 1)]

    @property
    def spring(self):
        return self.h - self.arch


class Kit:
    def __init__(self, name, lod, base_y):
        self.name, self.lod, self.base = name, lod, base_y
        self.faces = {}              # material -> [(pts, uvs, cols, normals or None, chart, st)]
        self.charts = []
        self.tally = Counter()
        self.tag = "other"
        self.floors = []             # outdoor surfaces to stand on, for structure.json
        self.far_tiles, self.far_specs = {}, []          # lod1 atlas: tile key -> index, and what to paint there

    # ------------------------------------------------------------------------------------------------ faces
    def chart(self, w, h):
        self.charts.append((w, h))
        return len(self.charts) - 1

    def face(self, mat, pts, uv=None, col=WHITE, nrm=None, chart=None, st=None):
        """pts counter-clockwise from outside; heights absolute. uv None = planar meters/4 (untextured materials)."""
        n = len(pts)
        self.tally[self.tag] += n - 2
        if st is None:
            st, w, h = _plane2d(pts)
            chart = self.chart(w, h)
        if self.lod and mat != "far":
            uv, mat, col = [tex_far_plain()] * n, "far", tex_mean(mat, col)
        if uv is None:
            uv = [(a * 0.25, b * 0.25) for a, b in st]
        self.faces.setdefault(mat, []).append((pts, uv, col, nrm, chart, st))

    def box(self, u0, u1, v0, v1, z0, z1, col, mat="paint", skip="", uvs=None):
        """Axis-aligned box. skip: letters of the faces to leave out (n s e w t b)."""
        P = {"s": [(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], "n": [(u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1)],
             "e": [(u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1)], "w": [(u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1)],
             "t": [(u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)], "b": [(u0, v1, z0), (u1, v1, z0), (u1, v0, z0), (u0, v0, z0)]}
        for k, p in P.items():
            if k not in skip:
                self.face(mat, p, self.tuv(mat, p), col)

    def tuv(self, mat, p):
        """World-scale coordinates for a loose face: brick by course, panel inside one joint-free module."""
        if mat == "brick":
            a = [(q[0] + q[1]) / tex.BRICK_M for q in p]
            horizontal = abs(max(q[2] for q in p) - min(q[2] for q in p)) < 1e-6
            return [(q[0] / tex.BRICK_M, q[1] / tex.BRICK_M) for q in p] if horizontal else [(x, q[2] / tex.BRICK_M) for x, q in zip(a, p)]
        if mat == "panel":
            st, w, h = _plane2d(p)
            k = min(1 / 2.4, 0.4 / max(w, h, 1e-3))
            return [(0.05 + a * k, 0.05 + b * k) for a, b in st]
        if mat == "seam":
            st, _, _ = _plane2d(p)
            return [(a / tex.SEAM_M, b / tex.SEAM_M) for a, b in st]
        return None

    def stand(self, name, ring, y=None, slope=None, riser=None):
        """Note an outdoor surface people can stand on: level y, or slope (u0, v0, y0, u1, v1, y1), linear between the two lines."""
        self.floors.append(dict(id=name, ring=[(float(p[0]), float(p[1])) for p in ring], y=y, slope=slope, riser=riser))

    def poly(self, ring, z, col, mat="paint", up=True, uv=None):
        pts = [(p[0], p[1], z(p) if callable(z) else z) for p in ring]
        if not up:
            pts = pts[::-1]
        self.face(mat, pts, uv, col)

    def tube(self, p, q, r, col, n=6, mat="paint", r2=None, cap=False):
        """Round bar or cone between two points, smooth-shaded."""
        r2 = r if r2 is None else r2
        a, b = np.array(p, float), np.array(q, float)
        d = (b - a) / np.linalg.norm(b - a)
        x = np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0, 0])
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        R = [(math.cos(2 * math.pi * i / n) * x + math.sin(2 * math.pi * i / n) * y) for i in range(n)]
        for i in range(n):
            e, f = R[i], R[(i + 1) % n]
            self.face(mat, [tuple(a + e * r), tuple(a + f * r), tuple(b + f * r2), tuple(b + e * r2)] if r2 > 1e-6 else [tuple(a + e * r), tuple(a + f * r), tuple(b)],
                      None, col, [tuple(e), tuple(f), tuple(f), tuple(e)] if r2 > 1e-6 else [tuple(e), tuple(f), tuple((e + f) / np.linalg.norm(e + f))])
        if cap:
            self.face(mat, [tuple(b + e * r2) for e in R], None, col)

    # ------------------------------------------------------------------------------------------------ runs around the outline
    def band(self, path, prof, col, mat="panel", closed=False, caps=True, small=False, closed_face=False):
        """Extrude a profile [(out, z)], listed bottom to top, along wall-line points with mitred corners.
        small=True leaves it out of lod1, where the others shrink to one or two faces."""
        if self.lod and small:
            return
        if self.lod and min(o for o, _ in prof) > -0.1 and not closed_face:
            o1, z0, z1 = max(o for o, _ in prof), prof[0][1], max(z for _, z in prof)
            prof = [(0.6 * o1, z0), (0.6 * o1, z1)] if o1 < 0.2 else [(0.0, z0), (o1, z0 + 0.6 * (z1 - z0)), (o1, z1)]
        n = len(path)
        M = miters(path, closed)
        L = [0.0]
        for i in range(n - 1 if not closed else n):
            L.append(L[-1] + math.dist(path[i], path[(i + 1) % n]))
        V = [0.0]
        for (a, b), (c, d) in zip(prof, prof[1:]):
            V.append(V[-1] + math.hypot(c - a, d - b))
        kv = min(0.4 / max(V[-1], 1e-3), 1 / 2.4)

        def P(i, o, z):
            return (path[i % n][0] + M[i % n][0] * o, path[i % n][1] + M[i % n][1] * o, z)
        for i in range(len(L) - 1):
            j = i + 1
            for t, ((o0, z0), (o1, z1)) in enumerate(zip(prof, prof[1:])):
                self.face(mat, [P(i, o0, z0), P(j, o0, z0), P(j, o1, z1), P(i, o1, z1)],
                          [(L[i] / 4.8, .05 + V[t] * kv), (L[j] / 4.8, .05 + V[t] * kv), (L[j] / 4.8, .05 + V[t + 1] * kv), (L[i] / 4.8, .05 + V[t + 1] * kv)], col)
        if caps and not closed and not self.lod:
            for i, rev in ((0, True), (n - 1, False)):
                pts = [P(i, o, z) for o, z in prof]
                if abs(prof[0][0]) > 1e-6 or abs(prof[-1][0]) > 1e-6:
                    pts = pts + [P(i, 0, prof[-1][1]), P(i, 0, prof[0][1])]
                pts = _dedupe(pts)
                if len(pts) >= 3:
                    pts = pts[::-1] if not rev else pts
                    self.face(mat, pts, self.tuv(mat, pts), col)

    def flat_roof(self, ring, deck, top, col, thick=0.30, over=0.07, deck_col=None, mat="panel", coping=0.14):
        """Deck, inner parapet faces and coping for a counter-clockwise ring. The outer wall is the caller's."""
        n = len(ring)
        M = miters(ring, True)
        out = [(p[0] + m[0] * over, p[1] + m[1] * over) for p, m in zip(ring, M)]
        inn = [(p[0] - m[0] * thick, p[1] - m[1] * thick) for p, m in zip(ring, M)]
        for i in range(n):
            j = (i + 1) % n
            p = [(*out[i], top), (*out[j], top), (*inn[j], top), (*inn[i], top)]
            self.face(mat, p, self.tuv(mat, p), col)
            p = [(*inn[j], deck), (*inn[i], deck), (*inn[i], top), (*inn[j], top)]
            self.face(mat, p, self.tuv(mat, p), mul(col, 0.92))
            if not self.lod:
                p = [(*out[i], top - coping), (*out[j], top - coping), (*out[j], top), (*out[i], top)]
                self.face(mat, p, self.tuv(mat, p), col)
                p = [(*ring[i], top - coping), (*ring[j], top - coping), (*out[j], top - coping), (*out[i], top - coping)]
                self.face(mat, p, self.tuv(mat, p), mul(col, 0.8))
        self.poly(inn, deck, deck_col or C["deck"])

    def block(self, u0, u1, v0, v1, z0, deck, top, col, mat="panel", uvm=(3.0, 3.0), **kw):
        """Plain flat-roofed box with a parapet (lift towers, stair heads)."""
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        for i in range(4):
            w = Wall(self, ring[i], ring[(i + 1) % 4], "block%d%.1f%.1f" % (i, u0, v0))
            w.grid(z0, top, mat, col, w.panel_uv(uvm[0], 0, uvm[1], top))
        self.flat_roof(ring, deck, top, col, **kw)
        return ring

    # ------------------------------------------------------------------------------------------------ output
    def tris(self):
        return sum(self.tally.values())

    def lightmap(self):
        """Shelf-pack every chart into one square at the finest density that fits. Returns (positions, texels per meter)."""
        wh = np.round(np.array(self.charts) + 1.3e-6, 4)             # so the last digits of a float can't reorder equal charts
        order = np.lexsort((np.arange(len(wh)), -wh[:, 0], -np.round(wh[:, 1], 3)))

        def place(d, out=None):
            x = y = shelf = 0
            for i in order:
                w, h = max(1, math.ceil(wh[i, 0] * d)) + 3, max(1, math.ceil(wh[i, 1] * d)) + 3
                if w > LM:
                    return False
                if x + w > LM:
                    x, y, shelf = 0, y + shelf, 0
                shelf = max(shelf, h)
                if y + h > LM:
                    return False
                if out is not None:
                    out[i] = (x + 1.5, y + 1.5)
                x += w
            return True
        lo, hi = 0.05, 60.0
        for _ in range(22):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if place(mid) else (lo, mid)
        pos = np.zeros((len(wh), 2))
        if not place(lo, pos):
            raise RuntimeError("lightmap layout does not fit: %d charts" % len(wh))
        return pos, lo


def _plane2d(pts):
    p = np.array(pts, float)
    e = p[1] - p[0]
    k = 1
    while np.linalg.norm(e) < 1e-6 and k + 1 < len(p):
        k += 1
        e = p[k] - p[0]
    e /= max(np.linalg.norm(e), 1e-9)
    n = np.zeros(3)
    for i in range(len(p)):
        n += np.cross(p[i], p[(i + 1) % len(p)])
    n /= max(np.linalg.norm(n), 1e-12)
    f = np.cross(n, e)
    a, b = (p - p[0]) @ e, (p - p[0]) @ f
    a -= a.min()
    b -= b.min()
    return list(zip(a.tolist(), b.tolist())), float(a.max()), float(b.max())


def _dedupe(pts):
    out = []
    for p in pts:
        if not out or max(abs(a - b) for a, b in zip(p, out[-1])) > 1e-5:
            out.append(p)
    while len(out) > 1 and max(abs(a - b) for a, b in zip(out[0], out[-1])) < 1e-5:
        out.pop()
    return out


def miters(path, closed):
    """Unit-offset vectors: path[i] + miters[i] * d is the outline moved out by d (outside on the right)."""
    n = len(path)
    N = []
    for i in range(n):
        a, b = path[i], path[(i + 1) % n]
        L = math.dist(a, b) or 1.0
        N.append(((b[1] - a[1]) / L, -(b[0] - a[0]) / L))
    out = []
    for i in range(n):
        if not closed and i == 0:
            out.append(N[0])
        elif not closed and i == n - 1:
            out.append(N[n - 2])
        else:
            p, q = N[i - 1], N[i]
            d = 1 + p[0] * q[0] + p[1] * q[1]
            d = max(d, 0.25)
            out.append(((p[0] + q[0]) / d, (p[1] + q[1]) / d))
    return out


def tex_far_plain():
    """Centre of the plain white cell of the far atlas."""
    return (1 - 0.5 / FAR_COLS, 0.5 / FAR_COLS)


FAR_COLS, FAR_PX, FAR_M = 8, 64, 5.4          # lod1 atlas: tiles per side, pixels and meters per tile


# ---------------------------------------------------------------------------------------------------- walls
class Wall:
    def __init__(self, k, p0, p1, key):
        self.k, self.p0, self.p1, self.key = k, p0, p1, key
        self.L = math.dist(p0, p1)
        self.d = ((p1[0] - p0[0]) / self.L, (p1[1] - p0[1]) / self.L)
        self.n = (self.d[1], -self.d[0])

    def P(self, s, z, out=0.0):
        return (self.p0[0] + self.d[0] * s + self.n[0] * out, self.p0[1] + self.d[1] * s + self.n[1] * out, z)

    def s(self, c):
        """Distance along the wall of a u (walls along u) or v (walls along v) coordinate."""
        return (c - self.p0[0]) / self.d[0] if abs(self.d[0]) > abs(self.d[1]) else (c - self.p0[1]) / self.d[1]

    def V(self, along, up, out):
        """Direction vector in the wall's own axes."""
        return (self.d[0] * along + self.n[0] * out, self.d[1] * along + self.n[1] * out, up)

    # ---- texture coordinates
    def brick_uv(self):
        o = (self.p0[0] * self.d[0] + self.p0[1] * self.d[1])
        return lambda s, z: ((o + s) / tex.BRICK_M, z / tex.BRICK_M)

    def panel_uv(self, pitch, s_joint, storey, z_joint):
        """Precast joints at s_joint + i*pitch and z_joint + j*storey; the tone starts at a different module per wall."""
        a, b = int(rnd(self.key, "pu") * 2) * 0.5, int(rnd(self.key, "pv") * 2) * 0.5
        return lambda s, z: ((s - s_joint) / pitch * 0.5 + a, (z - z_joint) / storey * 0.5 + b)

    # ---- faces
    def quad(self, mat, s0, s1, z0, z1, out=0.0, uv=None, col=WHITE):
        p = [self.P(s0, z0, out), self.P(s1, z0, out), self.P(s1, z1, out), self.P(s0, z1, out)]
        self.k.face(mat, p, [uv(s0, z0), uv(s1, z0), uv(s1, z1), uv(s0, z1)] if callable(uv) else (uv or self.k.tuv(mat, p)), col)

    def quad_top(self, s0, s1, z, o0, o1, col, mat="paint", up=True):
        """Horizontal strip along the wall between depths o0 < o1."""
        p = [self.P(s0, z, o1), self.P(s1, z, o1), self.P(s1, z, o0), self.P(s0, z, o0)]
        p = p if up else p[::-1]
        self.k.face(mat, p, self.k.tuv(mat, p), col)

    def boxs(self, s0, s1, z0, z1, o0, o1, col, mat="paint", skip=""):
        """Box standing on the wall between depths o0 < o1. skip letters: f(ront) t b l r k(back)."""
        P = self.P
        F = {"f": [P(s0, z0, o1), P(s1, z0, o1), P(s1, z1, o1), P(s0, z1, o1)], "t": [P(s0, z1, o1), P(s1, z1, o1), P(s1, z1, o0), P(s0, z1, o0)],
             "b": [P(s0, z0, o0), P(s1, z0, o0), P(s1, z0, o1), P(s0, z0, o1)], "l": [P(s0, z0, o0), P(s0, z0, o1), P(s0, z1, o1), P(s0, z1, o0)],
             "r": [P(s1, z0, o1), P(s1, z0, o0), P(s1, z1, o0), P(s1, z1, o1)], "k": [P(s1, z0, o0), P(s0, z0, o0), P(s0, z1, o0), P(s1, z1, o0)]}
        for q, p in F.items():
            if q not in skip:
                self.k.face(mat, p, self.k.tuv(mat, p), col)

    def grid(self, z0, z1, mat, col, uv, holes=(), s0=0.0, s1=None, out=0.0, zs=(), ss=(), fields=()):
        """The wall face as a full grid (no T-junctions) with rectangular holes (a, b, c, d) = s from a to b, z from c to d,
        and fields (a, b, c, d, colour) of another colour; later fields win."""
        s1 = self.L if s1 is None else s1
        S = _edges([s0, s1] + [x for h in tuple(holes) + tuple(fields) for x in h[:2]] + list(ss), s0, s1)
        Z = _edges([z0, z1] + [x for h in tuple(holes) + tuple(fields) for x in h[2:4]] + list(zs), z0, z1)
        ch = self.k.chart(s1 - s0, z1 - z0)
        for c, d in zip(Z, Z[1:]):
            for a, b in zip(S, S[1:]):
                x, y = (a + b) / 2, (c + d) / 2
                if any(h[0] < x < h[1] and h[2] < y < h[3] for h in holes):
                    continue
                self.k.face(mat, [self.P(a, c, out), self.P(b, c, out), self.P(b, d, out), self.P(a, d, out)], [uv(a, c), uv(b, c), uv(b, d), uv(a, d)], field_at(fields, x, y, col),
                            None, ch, [(a - s0, c - z0), (b - s0, c - z0), (b - s0, d - z0), (a - s0, d - z0)])

    # ---- a storey band with windows
    def zone(self, z0, z1, mat, col, uv, rows=(), s0=0.0, s1=None, out=0.0, fields=()):
        """Wall from z0 to z1 with window rows [(Win, sill height, [s centres], floor key)] and coloured fields."""
        s1 = self.L if s1 is None else s1
        k = self.k
        if k.lod:                                            # full-height fields become strips; window trims are painted in the atlas
            tall = [f for f in fields if f[2] <= z0 + 0.3 and f[3] >= z1 - 0.3]
            E = _edges([s0, s1] + [x for f in tall for x in f[:2]], s0, s1)
            for a, b in zip(E, E[1:]):
                self._far_zone(z0, z1, mat, field_at(tall, (a + b) / 2, (z0 + z1) / 2, col), [(W, z, [c for c in cs if a <= c < b], f) for W, z, cs, f in rows], a, b, out)
            return
        holes = []
        fields = list(fields)
        rows = [(Ws, z, sorted(cs), fl) for Ws, z, cs, fl in rows]
        for Ws, z, cs, fl in rows:
            for i, c in enumerate(cs):
                W = _nth(Ws, i)
                g = W.ring
                holes.append((c - W.w / 2 - g, c + W.w / 2 + g, z, z + W.h + g) if W.arch else (c - W.w / 2, c + W.w / 2, z, z + W.h))
                for dx, t0, t1, tc in W.trims:
                    f0, f1 = max(z0, z + t0), min(z1, z + t1)
                    if f1 - f0 > 0.15:
                        fields.append((c - W.w / 2 - dx, c + W.w / 2 + dx, f0, f1, tc))
        t, k.tag = k.tag, "wall"
        self.grid(z0, z1, mat, col, uv, holes, s0, s1, out, fields=fields)
        k.tag = "window"
        for Ws, z, cs, fl in rows:
            for i, c in enumerate(cs):
                self.window(_nth(Ws, i), c, z, (fl, round(c, 1)), mat, field_at([f for f in fields if f[3] - f[2] > 1.5], c, z + 0.1, col), uv, out)
        k.tag = t

    def _far_zone(self, z0, z1, mat, col, rows, s0, s1, out):
        k = self.k
        t, k.tag = k.tag, "wall"
        tint = tex_mean(mat, col)
        ch = k.chart(s1 - s0, z1 - z0)

        def plain(a, b, c, d):
            if b - a > 1e-3 and d - c > 1e-3:
                k.face("far", [self.P(a, c, out), self.P(b, c, out), self.P(b, d, out), self.P(a, d, out)], [tex_far_plain()] * 4, tint, None, ch,
                       [(a - s0, c - z0), (b - s0, c - z0), (b - s0, d - z0), (a - s0, d - z0)])
        H = FAR_M / 2 - 0.05
        rows = sorted((r for r in rows if r[2] and not _nth(r[0], 0).blank), key=lambda r: r[1])
        z = z0
        for ri, (Ws, zs, cs, fl) in enumerate(rows):
            h = max(w.h for w in (Ws if isinstance(Ws, tuple) else (Ws,)))
            cz = zs + h / 2
            hi = z1 if ri + 1 == len(rows) else (zs + h + rows[ri + 1][1]) / 2
            lo, top = max(z, cz - H), min(hi, cz + H)
            plain(s0, s1, z, lo)
            cs = sorted(cs)
            x = s0
            for i, c in enumerate(cs):
                b = s1 if i + 1 == len(cs) else (c + cs[i + 1]) / 2
                a0, b0 = max(x, c - H), min(b, c + H)
                plain(x, a0, lo, top)
                u, v = far_cell(k, _nth(Ws, i), mat, col, rnd(k.name, self.key, fl, i))
                f = 1 / (FAR_M * FAR_COLS)
                q = [(a0, lo), (b0, lo), (b0, top), (a0, top)]
                k.face("far", [self.P(e, g, out) for e, g in q], [(u + (e - c) * f, v + (g - cz) * f) for e, g in q], WHITE, None, ch, [(e - s0, g - z0) for e, g in q])
                plain(b0, b, lo, top)
                x = b
            plain(s0, s1, top, hi)
            z = hi
        plain(s0, s1, z, z1)
        k.tag = t

    # ---- one window unit
    def window(self, W, c, z, key, mat, col, uv, out=0.0):
        k, P = self.k, self.P
        a, b, top = c - W.w / 2, c + W.w / 2, z + W.h
        rc = W.rev or mul(col, 0.94)
        rm = mat if (W.rev is None) else "panel"
        o_g, o_f = out - W.depth, out - W.depth + W.fd
        if W.arch:
            arc = [(c + x, z + y) for x, y in W.arc()]
            if W.ring:
                g = W.ring
                big = [(c + x, z + y) for x, y in W.arc(g)]
                big = [(min(max(x, a - g), b + g), y) for x, y in big]
                n = len(arc) - 1
                rc2 = mul(col, 0.86)
                acc = 0.0
                for i in range(n):
                    q = [arc[i], arc[i + 1], big[i + 1], big[i]]
                    l = math.dist(arc[i], arc[i + 1])
                    # radial bricks: the course direction follows the arch
                    U = [(0.05, acc / tex.BRICK_M), (0.05, (acc + l) / tex.BRICK_M), (0.05 + g / tex.BRICK_M, (acc + l) / tex.BRICK_M), (0.05 + g / tex.BRICK_M, acc / tex.BRICK_M)]
                    k.face(mat, [P(q[0][0], q[0][1], out), P(q[1][0], q[1][1], out), P(q[2][0], q[2][1], out), P(q[3][0], q[3][1], out)], U, rc2)
                    acc += l
                # spandrels between the ring and the square hole, and the jambs beside the opening
                H = top + g
                m = n // 2
                left, right = (a - g, H), (b + g, H)
                for i in range(m):
                    self._tri(mat, [left, big[i], big[i + 1]], uv, col, out)
                    self._tri(mat, [right, big[n - i - 1], big[n - i]], uv, col, out)
                zs = arc[0][1]
                for x0, x1 in ((a - g, a), (b, b + g)):
                    self._tri(mat, [(x0, z), (x1, z), (x1, zs), (x0, zs)], uv, col, out)
                if math.dist(big[0], (a - g, zs)) > 0.004:                    # flat arches spring at an angle
                    self._tri(mat, [(a - g, zs), (a, zs), big[0], left], uv, col, out)
                    self._tri(mat, [(b, zs), (b + g, zs), right, big[n]], uv, col, out)
            else:
                n, m = len(arc) - 1, (len(arc) - 1) // 2
                for i in range(m):
                    self._tri(mat, [(a, top), arc[i], arc[i + 1]], uv, col, out)
                    self._tri(mat, [(b, top), arc[n - i - 1], arc[n - i]], uv, col, out)
            loop = [(a, z), (b, z)] + arc[::-1]
        else:
            loop = [(a, z), (b, z), (b, top), (a, top)]
        # reveals: between the wall face and the glass
        m = len(loop)
        for i in range(m):
            p, q = loop[i], loop[(i + 1) % m]
            f = [P(p[0], p[1], out), P(p[0], p[1], o_g), P(q[0], q[1], o_g), P(q[0], q[1], out)]
            f = f[::-1]
            bottom = i == 0
            k.face(rm if not bottom else ("panel" if W.sill else rm), f, k.tuv(rm if not bottom else ("panel" if W.sill else rm), f), (C["trim"] if bottom and W.sill else rc))
        if W.surround:
            sw, sh, ss, so = W.surround
            for q in ((a - sw, a, z - ss, top + sh, "k"), (b, b + sw, z - ss, top + sh, "k"), (a, b, top, top + sh, "klr"), (a, b, z - ss, z, "klr")):
                if q[3] - q[2] > 0.01:
                    self.boxs(*q[:4], out, out + so, C["trim"], "panel", q[4])
        if W.blank:
            k.face(mat, [P(a, z, o_g), P(b, z, o_g), P(b, top, o_g), P(a, top, o_g)], None if mat == "paint" else [uv(a, z), uv(b, z), uv(b, top), uv(a, top)], mul(col, W.blank))
            return
        # frame: mitred ring, its inner faces, bars
        fc = C[W.fcol]
        fr = W.frame
        inset = _inset(loop, fr)
        for i in range(m):
            j = (i + 1) % m
            k.face("paint", [P(*loop[i], o_f), P(*loop[j], o_f), P(*inset[j], o_f), P(*inset[i], o_f)], None, fc)
            if W.inner:
                k.face("paint", [P(*inset[i], o_f), P(*inset[j], o_f), P(*inset[j], o_g), P(*inset[i], o_g)], None, mul(fc, 0.8))
        ia, ib, iz, it = a + fr, b - fr, z + fr, top - fr
        for ax, t, f0, f1 in W.bars:
            hb = W.bar / 2
            if ax == "v":
                x = ia + (ib - ia) * t
                self._bar(x - hb, x + hb, iz + (it - iz) * f0, iz + (it - iz) * f1, o_g, o_f - 0.008, fc, "v")
            else:
                y = iz + (it - iz) * t
                self._bar(ia + (ib - ia) * f0, ia + (ib - ia) * f1, y - hb, y + hb, o_g, o_f - 0.008, fc, "h")
        if W.quarter:
            n, r0 = 7, (ib - ia)
            zq = it - r0 * 1.12
            ox = ib if W.quarter == "l" else ia
            sg = -1 if W.quarter == "l" else 1
            q = [(ox + sg * r0 * math.sin(math.pi / 2 * i / n), zq + r0 * 1.12 * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
            for (x0, y0), (x1, y1) in zip(q, q[1:]):
                l = math.dist((x0, y0), (x1, y1))
                nx, ny = (y1 - y0) / l * W.bar / 2, -(x1 - x0) / l * W.bar / 2
                f = [P(x0 + nx, y0 + ny, o_f - 0.012), P(x1 + nx, y1 + ny, o_f - 0.012), P(x1 - nx, y1 - ny, o_f - 0.012), P(x0 - nx, y0 - ny, o_f - 0.012)]
                k.face("paint", f if sg < 0 else f[::-1], None, fc)
        # glass: one card of the room atlas per unit
        nu = W.units
        for i in range(W.stack if W.stack > 1 else 0):
            y0, y1 = z + W.h * i / W.stack, z + W.h * (i + 1) / W.stack
            u0, v0, u1, v1 = tex.room_uv(W.room, pick_room(k.name, self.key, key, i, W))
            shade = 0.82 + 0.36 * rnd(self.key, key, i, "shade")
            g = [(a, y0), (b, y0)] + ([(x, y) for x, y in loop[2:]] if i == W.stack - 1 else [(b, y1), (a, y1)])
            k.face("rooms", [P(x, y, o_g) for x, y in g], [(u0 + (u1 - u0) * (x - a) / W.w, v0 + (v1 - v0) * (y - y0) / (y1 - y0)) for x, y in g], (shade, shade, shade))
        for i in range(nu if W.stack == 1 else 0):
            x0, x1 = a + W.w * i / nu, a + W.w * (i + 1) / nu
            u0, v0, u1, v1 = tex.room_uv(W.room, pick_room(k.name, self.key, key, i, W))
            if rnd(self.key, key, i, "flip") < 0.5 and not W.rooms:
                u0, u1 = u1, u0
            shade = 0.82 + 0.36 * rnd(self.key, key, i, "shade")

            def R(x, y, x0=x0, x1=x1, u0=u0, u1=u1, v0=v0, v1=v1):
                return (u0 + (u1 - u0) * (x - x0) / (x1 - x0), v0 + (v1 - v0) * (y - z) / W.h)
            g = loop if nu == 1 else [(x0, z), (x1, z), (x1, top), (x0, top)]
            k.face("rooms", [P(x, y, o_g) for x, y in g], [R(x, y) for x, y in g], (shade, shade, shade))
        if W.panels:                                        # opaque lower panes (blinds down, spandrel): (z0, z1, colour) in 0..1
            for f0, f1, pc in W.panels:
                self.quad("paint", ia, ib, iz + (it - iz) * f0, iz + (it - iz) * f1, o_g + 0.02, None, C[pc])
        if W.sill:
            sh, so, sx = W.sill
            self.boxs(a - sx, b + sx, z - sh, z, out, out + so, C["trim"], "panel", "k")
        if W.lintel:
            lh, lo, lx = W.lintel
            self.boxs(a - lx, b + lx, top, top + lh, out, out + lo, C["trim"], "panel", "k")

    def _bar(self, s0, s1, z0, z1, o0, o1, col, ax):
        self.boxs(s0, s1, z0, z1, o0, o1, col, "paint", "ktb" if ax == "v" else "klr")

    def _tri(self, mat, pts, uv, col, out):
        pts = _dedupe(pts)
        if len(pts) > 2:
            self.k.face(mat, [self.P(x, y, out) for x, y in pts], [uv(x, y) for x, y in pts], col)

    def course(self, z0, z1, o, gaps=(), col=None, s0=0.0, s1=None, mat="panel"):
        """Thin stone course broken at openings: gaps are (from, to) along the wall."""
        if self.k.lod:
            return
        s1 = self.L if s1 is None else s1
        x = s0
        for a, b in sorted(gaps) + [(s1, s1)]:
            if a - x > 0.05:
                self.boxs(x, a, z0, z1, 0.0, o, col or C["trim"], mat, ("k" if x > s0 + 1e-6 else "kl") if a < s1 - 1e-6 else ("kr" if x > s0 + 1e-6 else "klr"))
            x = max(x, b)

    # ---- fittings
    def downspout(self, s, z0, z1, col=None, out=0.05, w=0.15, head=True):
        k = self.k
        t, k.tag = k.tag, "downspout"
        col = col or C["brown"]
        if k.lod:
            self.boxs(s - 0.09, s + 0.09, z0, z1, out, out + 0.12, col, skip="ktblr")
        else:
            self.boxs(s - w / 2, s + w / 2, z0, z1, out, out + w, col, skip="ktb")
            if head:
                self.boxs(s - 0.14, s + 0.14, z1 - 0.34, z1, out - 0.02, out + 0.27, col, skip="k")
        k.tag = t

    def balcony(self, c, w, z, d=0.55, rail=1.05, pick=0.12, slab=0.16, col="green"):
        """Juliet balcony: cream slab, top and bottom rail, pickets."""
        k = self.k
        t, k.tag = k.tag, "balcony"
        a, b = c - w / 2, c + w / 2
        g = C[col]
        self.boxs(a, b, z - slab, z, 0.0, d, C["trim"], "panel", "k")
        if k.lod:
            self.boxs(a + 0.04, b - 0.04, z + 0.05, z + rail, 0.0, d - 0.05, mul(g, 1.6), skip="ktb")
        else:
            o0, o1 = d - 0.09, d - 0.05
            for zz, hh in ((z + 0.08, 0.035), (z + rail - 0.045, 0.045)):
                self.boxs(a + 0.03, b - 0.03, zz, zz + hh, o0, o1, g, skip="k" if zz < z + 0.5 else "")
                for s in (a + 0.03, b - 0.07):
                    self.boxs(s, s + 0.04, zz, zz + hh, 0.0, o0, g, skip="kf")
            n = max(2, int(round((w - 0.06) / pick)))
            for i in range(n + 1):
                s = a + 0.03 + (w - 0.06) * i / n
                e = 0.02 if i in (0, n) else 0.009
                self.boxs(s - e, s + e, z + 0.1 if i not in (0, n) else z, z + rail - 0.04, o0 + 0.01, o0 + 0.03 + (0.02 if i in (0, n) else 0), g, skip="ktb")
            m = max(1, int(round((d - 0.1) / pick)))
            for i in range(1, m):
                o = (d - 0.09) * i / m
                for s in (a + 0.05, b - 0.05):
                    self.boxs(s - 0.009, s + 0.009, z + 0.1, z + rail - 0.04, o - 0.009, o + 0.009, g, skip="tbfk")
        k.tag = t

    def lattice(self, z0, z1, cols, rows, col, mat="rooms", depth=0.05, bar=0.06, room="S", s0=0.0, s1=None, spandrel=(), key="", storey=3.05, spcol="spandrel", major=()):
        """Glazed strip: a bar grid in front of room cards, one card per storey. spandrel = row indices (from the bottom of
        each storey) that are opaque; rows = panes per storey; major = column lines drawn heavier."""
        k = self.k
        s1 = self.L if s1 is None else s1
        t, k.tag = k.tag, "strip"
        n = max(1, int(round((z1 - z0) / storey)))
        for f in range(n):
            c, d = z0 + (z1 - z0) * f / n, z0 + (z1 - z0) * (f + 1) / n
            i = int(rnd(k.name, self.key, key, f, "strip") * 4)
            if k.lod:
                u, v = far_strip(k, i)
                q = [(s0, c), (s1, c), (s1, d), (s0, d)]
                r = 0.47 / FAR_COLS
                k.face("far", [self.P(*p, -depth) for p in q], [(u - r, v - r), (u + r, v - r), (u + r, v + r), (u - r, v + r)], WHITE)
                continue
            u0, v0, u1, v1 = tex.room_uv(room, i)
            m = 0.8 + 0.3 * rnd(k.name, self.key, key, f, "sh")
            self.quad("rooms", s0, s1, c, d, -depth, lambda s, z, c=c, d=d: (u0 + (u1 - u0) * (s - s0) / (s1 - s0), v0 + (v1 - v0) * (z - c) / (d - c)), (m, m, m))
            for r in range(rows):
                z = c + (d - c) * r / rows
                if r in spandrel:
                    self.quad("paint", s0, s1, z, z + (d - c) / rows, -depth + 0.025, None, C[spcol])
                self.boxs(s0, s1, max(z0, z - bar / 2), z + bar / 2, -depth, 0.0, col, skip="klr")
        if not k.lod:                                        # the outer bars stay inside the opening: the wall around it lies in the same plane
            self.boxs(s0, s1, z1 - bar / 2, z1, -depth, 0.0, col, skip="klr")
            for i in range(cols + 1):
                s = s0 + (s1 - s0) * i / cols
                b = bar * (1.5 if i in major or i in (0, cols) else 1.0)
                self.boxs(max(s0, s - b / 2), min(s1, s + b / 2), z0, z1, -depth, 0.012, col, skip="ktb")
        k.tag = t


def field_at(fields, s, z, col):
    for a, b, c, d, fc in reversed(tuple(fields)):
        if a < s < b and c < z < d:
            return fc
    return col


def _nth(Ws, i):
    return Ws[i % len(Ws)] if isinstance(Ws, tuple) else Ws


def _edges(v, lo, hi):
    out = []
    for x in sorted(v):
        if x < lo - 1e-6 or x > hi + 1e-6:
            continue
        if not out or x - out[-1] > 1e-4:
            out.append(x)
    return out


def _inset(loop, d):
    """Loop (counter-clockwise from outside) moved inward by d."""
    n = len(loop)
    out = []
    for i in range(n):
        a, b, c = loop[i - 1], loop[i], loop[(i + 1) % n]
        l1, l2 = math.dist(a, b) or 1.0, math.dist(b, c) or 1.0
        n1, n2 = (-(b[1] - a[1]) / l1, (b[0] - a[0]) / l1), (-(c[1] - b[1]) / l2, (c[0] - b[0]) / l2)
        k = max(1 + n1[0] * n2[0] + n1[1] * n2[1], 0.35)
        out.append((b[0] + (n1[0] + n2[0]) / k * d, b[1] + (n1[1] + n2[1]) / k * d))
    return out


def pick_room(name, wall, key, i, W):
    if W.rooms:
        return W.rooms[int(rnd(name, wall, key, i, "room") * len(W.rooms))]
    nc, nr = tex.ROOM_GRID[W.room][:2]
    n = nc * nr
    r = int(rnd(name, wall, key, i, "room") * n) % n
    lit = tex.LIT[W.room]
    # about one room in five keeps its light on
    if r in lit and rnd(name, wall, key, i, "lit") > 0.85 * W.lit:
        r = (r + 1) % n
        while r in lit:
            r = (r + 1) % n
    return r


# ---------------------------------------------------------------------------------------------------- lod1 atlas
def tex_mean(mat, col):
    m = {"brick": tex.lin("#935949"), "panel": (0.90, 0.898, 0.885), "seam": tex.lin("#863d34"), "rooms": (0.06, 0.07, 0.07), "glass": (0.05, 0.06, 0.06)}.get(mat, WHITE)
    return tuple(min(1.0, a * b) for a, b in zip(m, col))


def _tile(k, key, spec):
    if key not in k.far_tiles:
        if len(k.far_specs) >= FAR_COLS * FAR_COLS - 1:
            raise RuntimeError("far atlas is full: %s" % list(k.far_tiles))
        k.far_tiles[key] = len(k.far_specs)
        k.far_specs.append(spec)
    i = k.far_tiles[key]
    return (i % FAR_COLS + 0.5) / FAR_COLS, 1 - (i // FAR_COLS + 0.5) / FAR_COLS


def far_cell(k, W, mat, col, r):
    v = int(r * 3)
    return _tile(k, (W.name, mat, tuple(round(q, 3) for q in col), v), ("win", W, tex_mean(mat, col), v, mat))


def far_strip(k, i):
    return _tile(k, ("strip", i % 2), ("strip", i % 2))


def far_atlas(k, rooms_rgb, glow_rgb):
    """Paint every requested tile (linear colour in, display-encoded out): facade cells and their night glow."""
    ss, N = 4, FAR_PX * 4
    n = FAR_COLS * FAR_PX
    img, em = np.ones((n, n, 3)), np.zeros((n, n, 3))
    Y, X = np.meshgrid((np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
    x, z = (X - 0.5) * FAR_M, (0.5 - Y) * FAR_M
    H, Wd = rooms_rgb.shape[:2]
    gh = glow_rgb.shape[0]

    def sample(cls, i, fx, fy):
        u0, v0, u1, v1 = tex.room_uv(cls, i)
        u, v = u0 + (u1 - u0) * np.clip(fx, 0, 1), v0 + (v1 - v0) * np.clip(fy, 0, 1)
        r, c = np.clip(((1 - v) * H).astype(int), 0, H - 1), np.clip((u * Wd).astype(int), 0, Wd - 1)
        return rooms_rgb[r, c], glow_rgb[np.minimum(r * gh // H, gh - 1), np.minimum(c * gh // Wd, gh - 1)]
    for idx, sp in enumerate(k.far_specs):
        t = np.zeros((N, N, 3))
        g = np.zeros((N, N, 3))
        if sp[0] == "win":
            _, W, wall, var, mat = sp
            t[:] = wall
            y0 = -W.h / 2
            inside = (np.abs(x) < W.w / 2) & (z > y0) & (z < W.h / 2)
            if W.arch:
                R = ((W.w / 2) ** 2 + W.arch ** 2) / (2 * W.arch)
                inside &= (z < W.h / 2 - W.arch) | (x ** 2 + (z - (W.h / 2 - R)) ** 2 < R * R)
            if W.sill:
                m = (np.abs(x) < W.w / 2 + W.sill[2]) & (z < y0) & (z > y0 - W.sill[0])
                t[m] = C["trim"]
                m = (np.abs(x) < W.w / 2 + W.sill[2]) & (z < y0 - W.sill[0]) & (z > y0 - W.sill[0] - 0.12)
                t[m] *= 0.72
            if W.lintel:
                t[(np.abs(x) < W.w / 2 + W.lintel[2]) & (z > W.h / 2) & (z < W.h / 2 + W.lintel[0])] = C["trim"]
            for dx, z0, z1, tc in W.trims:
                for up in (0.0, 3.05):                                      # the next storey's trim shows at the top of the cell
                    t[(np.abs(x) < W.w / 2 + dx) & (z > y0 + z0 + up) & (z < y0 + z1 + up)] = tex_mean(mat, tc)
            if W.surround:
                t[(np.abs(x) < W.w / 2 + W.surround[0]) & (z > y0 - W.surround[2]) & (z < W.h / 2 + W.surround[1])] = C["trim"]
            cnt = tex.ROOM_GRID[W.room][0] * tex.ROOM_GRID[W.room][1]
            pool = W.rooms or [q for q in range(cnt) if q not in tex.LIT[W.room]]
            for un in range(W.units):
                a = -W.w / 2 + W.w * un / W.units
                m = inside & (x >= a) & (x < a + W.w / W.units)
                r = pool[(var * 5 + un * 3 + 1) % len(pool)] if not (var == 2 and not W.rooms) else sorted(tex.LIT[W.room])[un % len(tex.LIT[W.room])]
                c1, g1 = sample(W.room, r, (x[m] - a) / (W.w / W.units), (z[m] - y0) / W.h)
                t[m], g[m] = c1, g1
            fr = np.zeros((N, N), bool)
            fr |= inside & ((np.abs(x) > W.w / 2 - W.frame) | (z < y0 + W.frame) | (z > W.h / 2 - W.frame))
            for ax, p, f0, f1 in W.bars:
                if ax == "v":
                    fr |= inside & (np.abs(x - (-W.w / 2 + W.w * p)) < W.bar / 2)
                else:
                    fr |= inside & (np.abs(z - (y0 + W.h * p)) < W.bar / 2)
            if W.panels:
                for f0, f1, pc in W.panels:
                    m = inside & (z > y0 + W.h * f0) & (z < y0 + W.h * f1)
                    t[m], g[m] = C[pc], 0
            t[fr], g[fr] = C[W.fcol], 0
            sh = inside & (z > W.h / 2 - 0.14 - 0.3 * W.depth)          # the head shadow a recessed window always has
            t[sh] *= 0.55
        else:
            _, i = sp
            t[:], g[:] = sample("S", i * 2 + 1 if i else 0, X, 1 - Y)
            row, colx = (1 - Y) * 4, X * 3
            t[(row % 4) < 2] = np.array(C["spandrel"])
            g[(row % 4) < 2] = 0
            b = (np.abs(row - np.rint(row)) < 0.045) | (np.abs(colx - np.rint(colx)) < 0.05)
            t[b], g[b] = C["green"], 0
        r, c = idx // FAR_COLS, idx % FAR_COLS
        img[r * FAR_PX:(r + 1) * FAR_PX, c * FAR_PX:(c + 1) * FAR_PX] = tex.down(t, ss)
        em[r * FAR_PX:(r + 1) * FAR_PX, c * FAR_PX:(c + 1) * FAR_PX] = tex.down(g, ss)
    return tex.srgb(img), tex.srgb(em)


# ---------------------------------------------------------------------------------------------------- outlines
def outline(ring, inset=None):
    """Wall segments [(p0, p1, tag)] of a counter-clockwise ring [(u, v, tag)]. inset {tag: (depth, splay)} pushes a
    segment back between two returns, whose tags get a trailing < or >."""
    out = []
    n = len(ring)
    for i in range(n):
        p, q, tag = ring[i][:2], ring[(i + 1) % n][:2], ring[i][2] if len(ring[i]) > 2 else ""
        if inset and tag in inset:
            dep, spl = inset[tag]
            L = math.dist(p, q)
            d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
            m = (d[1], -d[0])
            a = (p[0] + d[0] * spl - m[0] * dep, p[1] + d[1] * spl - m[1] * dep)
            b = (q[0] - d[0] * spl - m[0] * dep, q[1] - d[1] * spl - m[1] * dep)
            out += [(p, a, tag + "<"), (a, b, tag), (b, q, tag + ">")]
        else:
            out.append((p, q, tag))
    return out


def tag_ring(ring):
    """Give each untagged return the tag of the wall that stands forward of it, with a trailing '."""
    n = len(ring)
    out = []
    for i, (u, v, t) in enumerate(ring):
        if not t:
            q, r = ring[(i + 1) % n], ring[(i + 2) % n]
            d, e = (q[0] - u, q[1] - v), (r[0] - q[0], r[1] - q[1])
            fwd = d[0] * e[1] - d[1] * e[0] > 0                 # turning left after the return: it leads out to the next wall
            t = (q[2] if fwd else ring[i - 1][2]) + "'"
        out.append((u, v, t))
    return out


def runs(segs, keep):
    """Point paths over consecutive segments that pass keep(tag): [(points, closed)]."""
    n = len(segs)
    ok = [bool(keep(s[2])) for s in segs]
    if all(ok):
        return [([s[0] for s in segs], True)]
    out = []
    for i in range(n):
        if ok[i] and not ok[i - 1]:
            pts, j = [segs[i][0]], i
            while ok[j % n]:
                pts.append(segs[j % n][1])
                j += 1
            out.append((pts, False))
    return out


def bands(k, paths, prof, col, mat="panel", small=False):
    for pts, closed in paths:
        k.band(pts, prof, col, mat, closed, small=small)


def mould(z0, z1, o, lip=0.35):
    """Moulded string course: a lower fillet stepping out to the full projection."""
    m = z0 + (z1 - z0) * lip
    return [(0, z0), (o * 0.45, z0), (o * 0.55, m), (o, m + 0.02), (o, z1 - 0.02), (o * 0.9, z1), (0, z1 + 0.02)]


def flat_band(z0, z1, o):
    return [(0, z0), (o, z0), (o, z1), (0, z1 + 0.015)]
