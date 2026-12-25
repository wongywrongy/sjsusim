"""Building kit of the Business Tower group, also used by blender/landmarks/joe_west. On top of blender/lib/geo.Mesh, started from
blender/landmarks/rec_center/kit.py.

Everything is authored in the building's grid frame (u, v) and in world heights; the base height is subtracted once, in vert().
Colours are real linear colours, one per face corner, and multiply neutral textures (their mean is divided out in face()).

Materials: conc (concrete, paving, plaster, roof), rib (the same with vertical ribs), brick, fit (metal, paint, letters), glass.
Far model: far, far_glass, colours only.
"""
import contextlib
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from lib import geo, gltf, paths  # noqa: E402
from lib import texgen as tg  # noqa: E402
from lib.geo import cross, mul, sub  # noqa: E402

TEX = os.path.join(HERE, "textures")
METERS = {"conc": (6.0, 6.0), "rib": (6.0, 6.0), "brick": (2.032, 2.032)}
GRAIN = 1.2
NEUTRAL = 0.86                                     # mean linear brightness of conc.png and rib.png


def lin(h, k=1.0):
    return tuple(min(1.0, k * float(tg.to_linear(int(h[i:i + 2], 16) / 255.0))) for i in (1, 3, 5))


BRICK_MEAN = lin("#935b49")


def tone(c, k):
    return tuple(min(1.0, x * k) for x in c)


# ------------------------------------------------------------------------------------------------------ planes
class Fr:
    """A vertical plane. P(a, z, o): a along it, z world height, o out of the building."""

    def __init__(self, p, d, n):
        self.p, self.d, self.n = p, d, n

    def P(self, a, z, o=0.0):
        return (self.p[0] + self.d[0] * a + self.n[0] * o, self.p[1] + self.d[1] * a + self.n[1] * o, z)

    def n3(self):
        return (self.n[0], self.n[1], 0.0)

    def d3(self):
        return (self.d[0], self.d[1], 0.0)


def FN(v):
    """Faces north at this v; a = u."""
    return Fr((0.0, v), (1.0, 0.0), (0.0, 1.0))


def FS(v):
    return Fr((0.0, v), (1.0, 0.0), (0.0, -1.0))


def FW(u):
    """Faces west at this u; a = v."""
    return Fr((u, 0.0), (0.0, 1.0), (-1.0, 0.0))


def FE(u):
    return Fr((u, 0.0), (0.0, 1.0), (1.0, 0.0))


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


# -------------------------------------------------------------------------------------------------------- mesh
class Kit(geo.Mesh):
    def __init__(self, name, lod, base):
        super().__init__(name, lod)
        self.base, self.fcol, self.tint, self.doors = base, [], (0.8, 0.8, 0.8), []

    def vert(self, p):
        return super().vert((p[0], p[1], p[2] - self.base))

    @contextlib.contextmanager
    def c(self, col, k=1.0):
        """Colour of everything built inside: '#rrggbb', a linear tuple, or a function of the point (world height)."""
        prev = self.tint
        self.tint = col if callable(col) else tone(lin(col) if isinstance(col, str) else col, k)
        try:
            yield
        finally:
            self.tint = prev

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if callable(self.tint):
            cols = [self.tint((self.verts[i][0], self.verts[i][1], self.verts[i][2] + self.base)) for i in idx]
        else:
            cols = [self.tint] * len(idx)
        if self.lod:
            uv, mat = None, "far_glass" if mat == "glass" else "far"
        elif mat in ("conc", "rib"):
            cols = [tone(c, 1.0 / NEUTRAL) for c in cols]
        elif mat == "brick":
            cols = [tuple(min(1.0, x / y) for x, y in zip(c, BRICK_MEAN)) for c in cols]
        super().face(list(idx), mat, smooth, uv, isl)
        self.fcol.append(cols)

    # ---- faces and boxes on a plane
    def quad(self, fr, a0, a1, z0, z1, mat, o=0.0):
        if a1 - a0 > 1e-4 and z1 - z0 > 1e-4:
            self.poly([fr.P(a0, z0, o), fr.P(a1, z0, o), fr.P(a1, z1, o), fr.P(a0, z1, o)], mat, fr.n3())

    def bar(self, fr, a0, a1, z0, z1, o0, o1, mat, skip="", slope=0.0):
        """Box on a plane. skip letters: L R (ends), F front, K back, T, B. slope: the front top edge is this much lower."""
        d, n, A = fr.d3(), fr.n3(), fr.P
        zf = z1 - slope
        if "F" not in skip:
            self.poly([A(a0, z0, o1), A(a1, z0, o1), A(a1, zf, o1), A(a0, zf, o1)], mat, n)
        if "K" not in skip:
            self.poly([A(a0, z0, o0), A(a1, z0, o0), A(a1, z1, o0), A(a0, z1, o0)], mat, mul(n, -1.0))
        if "L" not in skip:
            self.poly([A(a0, z0, o0), A(a0, z0, o1), A(a0, zf, o1), A(a0, z1, o0)], mat, mul(d, -1.0))
        if "R" not in skip:
            self.poly([A(a1, z0, o0), A(a1, z0, o1), A(a1, zf, o1), A(a1, z1, o0)], mat, d)
        if "T" not in skip:
            self.poly([A(a0, z1, o0), A(a1, z1, o0), A(a1, zf, o1), A(a0, zf, o1)], mat, (0, 0, 1))
        if "B" not in skip:
            self.poly([A(a0, z0, o0), A(a1, z0, o0), A(a1, z0, o1), A(a0, z0, o1)], mat, (0, 0, -1))

    def flat(self, ring, z, mat="conc", up=True):
        self.poly([(p[0], p[1], z) for p in ring], mat, (0, 0, 1 if up else -1))

    def plate(self, fr, ring, o0, o1, mat, skip=""):
        """A polygon [(a, z)] in the plane, thick from o0 to o1. skip: F, K; B = edges that look straight down."""
        if "F" not in skip:
            self.poly([fr.P(a, z, o1) for a, z in ring], mat, fr.n3())
        if "K" not in skip:
            self.poly([fr.P(a, z, o0) for a, z in ring], mat, mul(fr.n3(), -1.0))
        area = sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring)))
        q = ring if area > 0 else ring[::-1]
        for i in range(len(q)):
            (a, za), (b, zb) = q[i], q[(i + 1) % len(q)]
            na, nz = zb - za, a - b
            if "B" in skip and nz < -1e-6 and abs(na) < 1e-6:
                continue
            d = fr.d3()
            self.poly([fr.P(a, za, o0), fr.P(b, zb, o0), fr.P(b, zb, o1), fr.P(a, za, o1)], mat, (d[0] * na, d[1] * na, nz))

    def joints(self, fr, a0, a1, z0, z1, mat, at=(), vert=(), w=0.025, k=0.55, o=0.0):
        """A wall face with thin dark joint lines: horizontal at the heights `at`, vertical at the positions `vert`."""
        if self.lod:
            return self.quad(fr, a0, a1, z0, z1, mat, o)
        def cut(lo, hi, marks):
            out, x = [], lo
            for m in sorted(m for m in marks if lo + w < m < hi - w):
                out += [(x, m - w / 2, 0), (m - w / 2, m + w / 2, 1)]
                x = m + w / 2
            return out + [(x, hi, 0)]
        for za, zb, dz in cut(z0, z1, at):
            for aa, ab, da in ([(a0, a1, 0)] if dz else cut(a0, a1, vert)):
                if dz or da:
                    base = self.tint
                    with self.c((lambda p, b=base: tone(b(p), k)) if callable(base) else tone(base, k)):
                        self.quad(fr, aa, ab, za, zb, mat, o)
                else:
                    self.quad(fr, aa, ab, za, zb, mat, o)

    def pavers(self, u0, u1, v0, v1, z, col, step=1.5, w=0.012):
        """Paving slabs with open joints."""
        if self.lod:
            with self.c(col):
                return self.flat(rect(u0, u1, v0, v1), z)
        with self.c(col, 0.5):
            self.flat(rect(u0, u1, v0, v1), z - 0.012)
        nu, nv = max(1, round((u1 - u0) / step)), max(1, round((v1 - v0) / step))
        for i in range(nu):
            for j in range(nv):
                a, b = u0 + (u1 - u0) * i / nu, u0 + (u1 - u0) * (i + 1) / nu
                c, d = v0 + (v1 - v0) * j / nv, v0 + (v1 - v0) * (j + 1) / nv
                k = 0.95 + 0.1 * ((i * 7 + j * 13 + i * j * 5) % 11) / 10.0
                with self.c(col, k):
                    self.flat(rect(a + w / 2, b - w / 2, c + w / 2, d - w / 2), z)

    # ---- glass, doors
    def glazing(self, fr, a0, a1, z0, z1, o, cols, rows, glass, frame, bar=0.06, deep=0.10, edge=True):
        """Glass with bars: cols = number of lights across (or positions), rows = heights of the cross bars."""
        with self.c(glass):
            self.quad(fr, a0, a1, z0, z1, "glass", o)
        if self.lod:
            return
        xs = [a0 + (a1 - a0) * i / cols for i in range(1, cols)] if isinstance(cols, int) else list(cols)
        with self.c(frame):
            for x in xs:
                self.bar(fr, x - bar / 2, x + bar / 2, z0, z1, o, o + deep, "fit", skip="KTB")
            for z in rows:
                self.bar(fr, a0, a1, z - bar / 2, z + bar / 2, o, o + deep * 0.9, "fit", skip="KLR")
            if edge:
                for a, b in ((a0, a0 + bar), (a1 - bar, a1)):
                    self.bar(fr, a, b, z0, z1, o, o + deep, "fit", skip="KTB")
                for a, b in ((z0, z0 + bar), (z1 - bar, z1)):
                    self.bar(fr, a0, a1, a, b, o, o + deep * 0.9, "fit", skip="KLR")

    def door(self, fr, ac, w, z0, h, o, glass, frame, leaves=2, name="door"):
        """Glazed doors in a metal frame, standing `o` out of the plane, with transom-free head, kick plates and pulls."""
        self.doors.append((name, fr.P(ac, z0, o), fr.n, w))
        a0, a1 = ac - w / 2, ac + w / 2
        with self.c(glass):
            self.quad(fr, a0, a1, z0, z0 + h, "glass", o + 0.02)
        if self.lod:
            return
        with self.c(frame):
            for a in [a0 + (a1 - a0) * i / leaves for i in range(leaves + 1)]:
                self.bar(fr, max(a0, a - 0.06), min(a1, a + 0.06), z0, z0 + h, o, o + 0.09, "fit", skip="KB")
            self.bar(fr, a0, a1, z0 + h - 0.10, z0 + h, o, o + 0.09, "fit", skip="KLR")
            self.bar(fr, a0, a1, z0 + 0.01, z0 + 0.26, o, o + 0.075, "fit", skip="KLR")
        with self.c("#b9bcbc"):
            for i in range(leaves):
                s = a0 + (a1 - a0) * (i + 0.5) / leaves
                q = (a1 - a0) / leaves * 0.36
                self.bar(fr, s - q, s + q, z0 + 1.02, z0 + 1.07, o + 0.10, o + 0.14, "fit")
                for e in (s - q, s + q - 0.04):
                    self.bar(fr, e, e + 0.04, z0 + 1.02, z0 + 1.07, o + 0.02, o + 0.10, "fit", skip="FK")

    # ---- steps and rails
    def flight(self, fr, a0, z0, a1, z1, o0, o1, n, low, mat="conc", nose=0.72):
        """n risers from (a0, z0) up to (a1, z1), solid down to `low`. The top riser meets the floor at a1."""
        run, rise = (a1 - a0) / n, (z1 - z0) / n
        if self.lod:
            return self.plate(fr, [(a0, low), (a1, low), (a1, z1), (a0, z0)], o0, o1, mat, skip="B")
        back = mul(fr.d3(), -1.0 if a1 > a0 else 1.0)
        base = self.tint
        for i in range(n):
            a, b, z, zt = a0 + run * i, a0 + run * (i + 1), z0 + rise * i, z0 + rise * (i + 1)
            P = fr.P
            self.poly([P(a, z, o0), P(a, z, o1), P(a, zt, o1), P(a, zt, o0)], mat, back)
            e = a + math.copysign(0.05, run)
            with self.c(tone(base, nose)):
                self.poly([P(a, zt, o0), P(a, zt, o1), P(e, zt, o1), P(e, zt, o0)], mat, (0, 0, 1))
            self.poly([P(e, zt, o0), P(e, zt, o1), P(b, zt, o1), P(b, zt, o0)], mat, (0, 0, 1))
            self.quad(fr, min(a, b), max(a, b), low, zt, mat, o1)
            self.poly([P(a, low, o0), P(b, low, o0), P(b, zt, o0), P(a, zt, o0)], mat, mul(fr.n3(), -1.0))

    def beam(self, p, q, w, h, mat="fit"):
        """A bar of width w and height h from p to q (its centre line), upright sides."""
        d = sub(q, p)
        l = math.hypot(d[0], d[1])
        if l < 1e-6:
            return
        s = (-d[1] / l * w / 2, d[0] / l * w / 2)
        A = [[(e[0] + s[0] * i, e[1] + s[1] * i, e[2] + h / 2 * j) for i, j in ((1, -1), (-1, -1), (-1, 1), (1, 1))] for e in (p, q)]
        side = (s[0], s[1], 0.0)
        for i, n in ((0, (0, 0, -1)), (1, mul(side, -1.0)), (2, (0, 0, 1)), (3, side)):
            j = (i + 1) % 4
            self.poly([A[0][i], A[1][i], A[1][j], A[0][j]], mat, n)
        self.poly(A[0], mat, mul(d, -1.0))
        self.poly(A[1], mat, d)

    def rail(self, pts, h=0.95, col="#6f7f7a", post=1.6, mids=(0.32, 0.62), t=0.045, foot=0.06):
        """Railing along [(u, v, z of the floor)]."""
        if self.lod:
            return
        with self.c(col):
            for p, q in zip(pts, pts[1:]):
                l = math.hypot(q[0] - p[0], q[1] - p[1])
                n = max(1, round(l / post))
                at = lambda t: tuple(a + (b - a) * t for a, b in zip(p, q))
                for i in range(n + 1):
                    x = at(i / n)
                    self.box(x[0] - t / 2, x[0] + t / 2, x[1] - t / 2, x[1] + t / 2, x[2] - foot, x[2] + h - 0.02, "fit", skip="B")
                for z in tuple(mids) + (h,):
                    k = t if z == h else t * 0.7
                    self.beam((p[0], p[1], p[2] + z), (q[0], q[1], q[2] + z), k * (1.25 if z == h else 1.0), k)

    # ---- letters
    def letters(self, text, fr, a, z, h, o, col, depth=0.05, track=0.13, left=False):
        """Plain block capitals; a = left end as seen from outside. left: `a` of the plane runs to the viewer's left."""
        if self.lod:
            return
        x, k = 0.0, -1.0 if left else 1.0
        with self.c(col):
            for ch in text:
                if ch == " ":
                    x += 0.36 * h
                    continue
                polys, w = GLYPHS[ch]
                for ring in polys:
                    q = [(a + k * (x + r * h), z + s * h) for r, s in ring]
                    self.poly([fr.P(r, s, o + depth) for r, s in q], "fit", fr.n3())
                    for i in range(len(q)):
                        b, e = q[i], q[(i + 1) % len(q)]
                        t = sub(fr.P(*e, 0.0), fr.P(*b, 0.0))
                        self.poly([fr.P(*b, o), fr.P(*e, o), fr.P(*e, o + depth), fr.P(*b, o + depth)], "fit", mul(cross(t, fr.n3()), k))
                x += (w + track) * h

    # ---- output
    def to_object(self, frame, materials, collection=None, tex_scale=None):
        obj = super().to_object(frame, materials, collection, METERS)
        me = obj.data
        flat = np.array([x for cs in self.fcol for c in cs for x in (c[0], c[1], c[2], 1.0)], dtype=np.float32)
        if len(flat) != 4 * len(me.loops):
            raise RuntimeError("%s: %d colours for %d loops" % (obj.name, len(flat) // 4, len(me.loops)))
        ca = me.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="CORNER")
        ca.data.foreach_set("color", flat)
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0
        return obj


def text_width(text, h, track=0.13):
    return sum(0.36 * h if c == " " else (GLYPHS[c][1] + track) * h for c in text) - track * h


def _offset(pts, d):
    out = []
    for i in range(len(pts)):
        ns = []
        for a, b in ((i - 1, i), (i, i + 1)):
            if a >= 0 and b < len(pts):
                dx, dy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
                l = math.hypot(dx, dy)
                ns.append((-dy / l, dx / l))
        mx, my = sum(q[0] for q in ns), sum(q[1] for q in ns)
        l = math.hypot(mx, my)
        mx, my = mx / l, my / l
        k = d / max(0.3, mx * ns[0][0] + my * ns[0][1])
        out.append((pts[i][0] + mx * k, pts[i][1] + my * k))
    return out


def _glyphs():
    """Capitals of a plain grotesque, height 1, as strokes of one width (no font file)."""
    s = 0.17
    e = s / 2

    def stroke(path):
        q = _offset(path, -e) + _offset(path, e)[::-1]
        return q if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) > 0 else q[::-1]

    def arc(cx, cy, rx, ry, a0, a1, k=6):
        return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / k)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / k))) for i in range(k + 1)]

    G = {"I": ([stroke([(e, 0), (e, 1)])], s), ".": ([[(0, 0), (s, 0), (s, s), (0, s)]], s)}
    G["E"] = ([[(0, 0), (.58, 0), (.58, s), (s, s), (s, .42), (.52, .42), (.52, .42 + s), (s, .42 + s), (s, 1 - s), (.58, 1 - s), (.58, 1), (0, 1)]], .58)
    G["F"] = ([[(0, 0), (s, 0), (s, .42), (.52, .42), (.52, .42 + s), (s, .42 + s), (s, 1 - s), (.58, 1 - s), (.58, 1), (0, 1)]], .56)
    G["N"] = ([[(0, 0), (s, 0), (s, .68), (.72 - s, 0), (.72, 0), (.72, 1), (.72 - s, 1), (.72 - s, .32), (s, 1), (0, 1)]], .72)
    G["M"] = ([[(0, 0), (s, 0), (s, .70), (.36, .25), (.48, .25), (.84 - s, .70), (.84 - s, 0), (.84, 0), (.84, 1), (.84 - s, 1), (.42, .45), (s, 1), (0, 1)]], .84)
    G["T"] = ([[(.33 - e, 0), (.33 + e, 0), (.33 + e, 1 - s), (.66, 1 - s), (.66, 1), (0, 1), (0, 1 - s), (.33 - e, 1 - s)]], .66)
    G["A"] = ([[(0, 0), (.18, 0), (.40, .78), (.62, 0), (.80, 0), (.50, 1), (.30, 1)], [(.235, .20), (.565, .20), (.525, .20 + .8 * s), (.275, .20 + .8 * s)]], .80)
    bowl = lambda x, cy, r, t: stroke([(s, cy + r), (x, cy + r)] + arc(x, cy, .215, r, 90, -90)[1:-1] + [(x, cy - r), (s, cy - r)])
    G["P"] = ([stroke([(e, 0), (e, 1)]), bowl(.36, .70, .215, 0)], .66)
    G["R"] = (G["P"][0] + [[(.30, .40), (.48, 0), (.68, 0), (.46, .43)]], .68)
    G["B"] = ([stroke([(e, 0), (e, 1)]), bowl(.33, .725, .19, 0), stroke([(s, .535), (.37, .535)] + arc(.37, .31, .215, .225, 90, -90)[1:-1] + [(.37, e), (s, e)])], .67)
    G["D"] = ([stroke([(e, 0), (e, 1)]), stroke([(s, 1 - e), (.28, 1 - e)] + arc(.28, .5, .345, .415, 90, -90, 8)[1:-1] + [(.28, e), (s, e)])], .71)
    G["U"] = ([stroke([(e, 1), (e, .33)] + arc(.36, .33, .275, .245, 180, 360, 8)[1:-1] + [(.72 - e, .33), (.72 - e, 1)])], .72)
    G["J"] = ([stroke([(.50 - e, 1), (.50 - e, .30)] + arc(.23, .30, .185, .215, 0, -165, 7)[1:])], .50)
    G["C"] = ([stroke(arc(.42, .5, .335, .415, 45, 315, 12))], .74)
    G["O"] = ([stroke(arc(.42, .5, .335, .415, 90, 270, 8)), stroke(arc(.42, .5, .335, .415, -90, 90, 8))], .84)
    G["S"] = ([stroke(arc(.33, .725, .245, .19, 25, 250, 8) + arc(.33, .295, .25, .21, 80, -155, 8)[1:])], .66)
    G["W"] = ([[(.22, 0), (.36, 0), (.50, .62), (.64, 0), (.78, 0), (1.0, 1), (.83, 1), (.70, .36), (.57, 1), (.43, 1), (.30, .36), (.17, 1), (0, 1)]], 1.0)
    G["H"] = ([stroke([(e, 0), (e, 1)]), stroke([(.70 - e, 0), (.70 - e, 1)]), [(s, .42), (.70 - s, .42), (.70 - s, .42 + s), (s, .42 + s)]], .70)
    G["L"] = ([[(0, 0), (.55, 0), (.55, s), (s, s), (s, 1), (0, 1)]], .55)
    return G


GLYPHS = _glyphs()


# --------------------------------------------------------------------------------------------------- materials
def textures():
    """conc.png and grain.png come from rec_center, cv_brick*.png from campus_village (both painted by our own scripts); rib.png is conc
    with a vertical groove every 0.30 m."""
    f = lambda n: os.path.join(TEX, n)
    size, pitch = 1024, 0.30
    x = (np.arange(size) + 0.5) / size * 6.0 % pitch
    d = np.minimum(x, pitch - x)
    groove = tg.smoothstep(0.020, 0.008, d)[None, :] * np.ones((size, 1))
    blur = tg.fbm(size, (60, 6), 3, 311) - 0.5                       # rain streaks
    shade = (1.0 - 0.34 * groove) * (1.0 + 0.10 * blur)
    fine = tg.fbm(size, 200, 2, 313) - 0.5
    img = np.clip(tg.to_srgb(NEUTRAL) * shade * (1.0 + 0.05 * fine), 0, 1)
    tg.write_png(f("rib.png"), np.repeat(img[:, :, None], 3, axis=2))
    tg.write_png(f("rib_n.png"), tg.normal_map(tg.blur(-0.010 * groove + 0.0008 * fine, 0.8), 6.0, 1.0))
    return {n: f(n + ".png") for n in ("conc", "grain", "rib", "rib_n", "cv_brick", "cv_brick_n")}


def materials(prefix, files, lod=0):
    import bpy

    def img(path, color):
        im = bpy.data.images.load(path, check_existing=True)
        im.colorspace_settings.name = "sRGB" if color else "Non-Color"
        return im

    def make(name, base=None, normal=None, rep=1.0, rough=0.85, metal=0.0, strength=1.0):
        m = bpy.data.materials.new(prefix + "_" + name)
        m.use_backface_culling = True
        nt = m.node_tree
        nt.nodes.clear()
        new, link = nt.nodes.new, nt.links.new
        out, bsdf, col = new("ShaderNodeOutputMaterial"), new("ShaderNodeBsdfPrincipled"), new("ShaderNodeVertexColor")
        link(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value, bsdf.inputs["Metallic"].default_value = rough, metal
        col.layer_name = "Color"
        if base:
            mix, t = new("ShaderNodeMix"), new("ShaderNodeTexImage")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            t.image = img(base, True)
            link(t.outputs["Color"], mix.inputs[6])
            link(col.outputs["Color"], mix.inputs[7])
            link(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            link(col.outputs["Color"], bsdf.inputs["Base Color"])
        if normal:
            t, nm = new("ShaderNodeTexImage"), new("ShaderNodeNormalMap")
            t.image = img(normal, False)
            nm.inputs["Strength"].default_value = strength
            nm.uv_map = "UVMap"
            if rep != 1.0:                                           # exported as KHR_texture_transform
                uv, mp = new("ShaderNodeUVMap"), new("ShaderNodeMapping")
                uv.uv_map = "UVMap"
                mp.inputs["Scale"].default_value = (rep, rep, 1.0)
                link(uv.outputs["UV"], mp.inputs["Vector"])
                link(mp.outputs["Vector"], t.inputs["Vector"])
            link(t.outputs["Color"], nm.inputs["Color"])
            link(nm.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    if lod:
        return {"far": make("far", rough=0.8), "far_glass": make("far_glass", rough=0.12, metal=0.55)}
    return {"conc": make("conc", files["conc"], files["grain"], METERS["conc"][0] / GRAIN, 0.86, strength=0.8),
            "rib": make("rib", files["rib"], files["rib_n"], 1.0, 0.88),
            "brick": make("brick", files["cv_brick"], files["cv_brick_n"], 1.0, 0.88),
            "fit": make("fit", rough=0.5, metal=0.05), "glass": make("glass", rough=0.07, metal=0.6)}


# ------------------------------------------------------------------------------------------------------- output
def export(m, path, track):
    raw = paths.scratch(track, os.path.basename(path).replace(".glb", "_raw.glb"))
    gltf.export_glb(raw, m.objects, compression=None, image_quality=86, extra={"export_vertex_color": "MATERIAL"})
    r = subprocess.run(["node", os.path.join(HERE, "pack.mjs"), raw, path], capture_output=True, text=True, encoding="utf-8", cwd=paths.REPO)
    if r.returncode != 0:
        raise RuntimeError("pack.mjs failed: %s%s" % (r.stdout, r.stderr))
    os.remove(raw)
    rep = gltf.inspect(path)
    print(gltf.summary(rep))
    print("  bounding box agrees with the scene within %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox(m.objects)))
    return rep


class Site:
    """structure.json in world meters: floors, walls, blocks and terrain patches, given in one building's grid frame."""

    def __init__(self, bid, frame):
        self.f, self.data = frame, {"building": bid, "floors": [], "walls": [], "blocks": [], "terrain": []}

    def w(self, p):
        x, z = self.f.grid_to_game(float(p[0]), float(p[1]))
        return [round(x, 3), round(z, 3)]

    def ring(self, q):
        return [self.w(p) for p in q]

    def slope(self, a, ya, b, yb):
        return [*self.w(a), round(ya, 3), *self.w(b), round(yb, 3)]

    def floor(self, name, ring, y=None, slope=None, riser=None):
        e = {"id": name, "ring": self.ring(ring)}
        e.update({"y": round(y, 3)} if slope is None else {"slope": self.slope(*slope)})
        if riser:
            e["riser"] = round(riser, 3)
        self.data["floors"].append(e)

    def wall(self, pts, lo, hi):
        for a, b in zip(pts, pts[1:]):
            self.data["walls"].append([*self.w(a), *self.w(b), round(lo, 3), round(hi, 3)])

    def block(self, ring, lo, hi):
        self.data["blocks"].append({"ring": self.ring(ring), "lo": round(lo, 3), "hi": round(hi, 3)})

    def ground(self, name, ring, y=None, slope=None):
        e = {"name": name, "ring": self.ring(ring)}
        e.update({"y": round(y, 3)} if slope is None else {"slope": self.slope(*slope)})
        self.data["terrain"].append(e)


def write_json(path, data):
    def rows(v, d):
        flat = json.dumps(v, ensure_ascii=False)
        if len(flat) < 150 or not isinstance(v, (dict, list)):
            return flat
        pad = "  " * (d + 1)
        if isinstance(v, dict):
            body = ",\n".join("%s%s: %s" % (pad, json.dumps(k), rows(x, d + 1)) for k, x in v.items())
            return "{\n%s\n%s}" % (body, "  " * d)
        return "[\n%s\n%s]" % (",\n".join(pad + rows(x, d + 1) for x in v), "  " * d)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(rows(data, 0) + "\n")
