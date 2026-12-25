"""Parts shared by the three garages. Every part writes the mesh and, on the near model, the walkable data beside it.

Grid frame: u toward bearing 59, v toward bearing 329, z above the manifest's baseY. A level or slope is always planar, so
structure.json (linear slopes) and the mesh agree.
"""
import math

import kit
from lib import footprint, geo
from lib.geo import WF

SEE = 1.05                                         # guard height over a deck
STALL_W = 2.6


def lerp(a, b, t):
    return a + (b - a) * t


def pair(z):
    return z if isinstance(z, tuple) else (z, z)


class Garage:
    def __init__(self, name, osm, lod, colors):
        self.name, self.osm, self.lod, self.C = name, osm, lod, colors
        self.entry = footprint.manifest_entry(osm)
        self.fr, self.base = kit.frame_of(self.entry), self.entry["baseY"]
        self.m = kit.CMesh(name + ("_lod1" if lod else ""), lod)
        self.m.shade = self.shade
        self.S = kit.Structure(osm, self.fr, self.base)
        self.stalls, self.openings = [], []
        self.roof = lambda u, v: 0.0               # top of the highest deck over a point; -1e9 where there is none
        self.depth = lambda u, v: 0.0              # meters to the nearest open side
        self.keep = lambda u, v, k: True           # may a stall stand here?

    # ------------------------------------------------------------------------------------------ light under the decks
    def shade(self, p, n):
        """How much of the sky a surface under the decks sees, plus bounced light. Fronts and roof decks stay at 1."""
        u, v, z = p[0] + n[0] * 0.3, p[1] + n[1] * 0.3, p[2] + n[2] * 0.3
        d = self.depth(u, v)
        if z >= self.roof(p[0], p[1]) - 0.05 and z >= self.roof(u, v) - 0.05:
            return 1.0
        if abs(n[2]) > 0.5:                                   # floors and undersides: dark up to the very edge
            d = max(d, 0.0) + (3.2 if self.lod else 1.2)      # the far model has corners at the edge only
        elif d <= 0:
            return 1.0
        else:
            d += 2.0 if self.lod else 0.9
        return (0.24 + 0.58 * math.exp(-d / 3.0)) * (0.6 if n[2] < -0.5 else 1.0)

    def col(self, c):
        return self.m.c(self.C.get(c, c))

    # ------------------------------------------------------------------------------------------ boxes
    def bar(self, p, q, o0, o1, lo, hi, mat="conc", c="wall", seg=0, skip=""):
        """Box along p -> q (outside on the right), lo and hi may differ at the ends. seg: cut into pieces for the shade."""
        m, wf = self.col(c), WF(p, q)
        (la, lb), (ha, hb) = pair(lo), pair(hi)
        k = max(1, math.ceil(wf.L / (seg * (3 if self.lod else 1)))) if seg else 1
        for i in range(k):
            a, b = i / k, (i + 1) / k
            s0, s1 = a * wf.L, b * wf.L
            l0, l1, h0, h1 = lerp(la, lb, a), lerp(la, lb, b), lerp(ha, hb, a), lerp(ha, hb, b)
            P = wf.P
            if "F" not in skip:
                m.poly([P(s0, l0, o1), P(s1, l1, o1), P(s1, h1, o1), P(s0, h0, o1)], mat, wf.n3())
            if "K" not in skip:
                m.poly([P(s0, l0, o0), P(s1, l1, o0), P(s1, h1, o0), P(s0, h0, o0)], mat, geo.mul(wf.n3(), -1))
            if "T" not in skip:
                m.poly([P(s0, h0, o0), P(s1, h1, o0), P(s1, h1, o1), P(s0, h0, o1)], mat, (0, 0, 1))
            if "B" not in skip:
                m.poly([P(s0, l0, o0), P(s1, l1, o0), P(s1, l1, o1), P(s0, l0, o1)], mat, (0, 0, -1))
            if i == 0 and "L" not in skip:
                m.poly([P(s0, l0, o0), P(s0, l0, o1), P(s0, h0, o1), P(s0, h0, o0)], mat, geo.mul(wf.d3(), -1))
            if i == k - 1 and "R" not in skip:
                m.poly([P(s1, l1, o0), P(s1, l1, o1), P(s1, h1, o1), P(s1, h1, o0)], mat, wf.d3())

    def box(self, u0, u1, v0, v1, z0, z1, mat="conc", c="wall", skip="", walk=False):
        self.col(c).box(u0, u1, v0, v1, z0, z1, mat, skip=skip)
        if walk:
            self.S.block((u0, u1, v0, v1), z0, z1)

    # ------------------------------------------------------------------------------------------ decks
    def deck(self, name, u0, u1, v0, v1, z0, z1=None, axis="u", t=0.22, cell=8.0, soffit=True, edges="", walk=True, c="deck"):
        """Rectangular slab, level or sloped along one axis from z0 to z1."""
        z1 = z0 if z1 is None else z1
        a0, a1 = (u0, u1) if axis == "u" else (v0, v1)
        zf = lambda u, v: lerp(z0, z1, ((u if axis == "u" else v) - a0) / (a1 - a0))  # noqa: E731
        cell = cell * (3.0 if self.lod else 1.0)
        nu, nv = max(1, math.ceil((u1 - u0) / cell)), max(1, math.ceil((v1 - v0) / cell))
        us, vs = [lerp(u0, u1, i / nu) for i in range(nu + 1)], [lerp(v0, v1, j / nv) for j in range(nv + 1)]
        for i in range(nu):
            for j in range(nv):
                ring = [(us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1])]
                self.col(c).poly([(u, v, zf(u, v)) for u, v in ring], "deck", (0, 0, 1))
                if soffit:
                    self.col("ceiling").poly([(u, v, zf(u, v) - t) for u, v in ring], "conc", (0, 0, -1))
        for e in edges:
            p, q = {"W": ((u0, v1), (u0, v0)), "E": ((u1, v0), (u1, v1)), "S": ((u0, v0), (u1, v0)), "N": ((u1, v1), (u0, v1))}[e]
            self.bar(p, q, 0, 0, (zf(*p) - t, zf(*q) - t), (zf(*p), zf(*q)), skip="KTBLR", seg=8)
        if walk:
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            slope = None if abs(z1 - z0) < 1e-6 else ((u0, vm), z0, (u1, vm), z1) if axis == "u" else ((um, v0), z0, (um, v1), z1)
            self.S.floor(name, (u0, u1, v0, v1), z0, slope)
        return zf

    def guard(self, p, q, z, h=SEE, lo=0.3):
        """Collision along a deck edge: short pieces, so a slope never opens a gap over or under one."""
        za, zb = pair(z)
        k = max(1, math.ceil(abs(zb - za) / 0.35))
        for i in range(k):
            a, b = i / k, (i + 1) / k
            y0, y1 = lerp(za, zb, a), lerp(za, zb, b)
            self.S.wall((lerp(p[0], q[0], a), lerp(p[1], q[1], a)), (lerp(p[0], q[0], b), lerp(p[1], q[1], b)), min(y0, y1) - lo, max(y0, y1) + h)

    def rails(self, p, q, z, hs=(0.55, 0.95), post=2.4, t=0.06, c="rail", foot=0.0, o=0.0):
        """Pipe rails on posts, sloped with z."""
        za, zb = pair(z)
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        for h in hs:
            self.bar(p, q, o - t / 2, o + t / 2, (za + h - t, zb + h - t), (za + h, zb + h), "metal", c, skip="LR" + ("KB" if self.lod else ""))
        if self.lod:
            return
        wf, k = WF(p, q), max(1, round(L / post))
        for i in range(k + 1):
            s = min(max(L * i / k, t), L - t)
            zz = lerp(za, zb, s / L)
            self.col(c).wbox(wf, s - t / 2, s + t / 2, o - t / 2 - 0.01, o + t / 2 + 0.01, zz + foot, zz + hs[-1], "metal", skip="TB")

    def column(self, u, v, z0, z1, a=0.5, b=0.5, c="column", inner=True):
        if self.lod and inner:
            return
        self.box(u - a / 2, u + a / 2, v - b / 2, v + b / 2, z0, z1, "conc", c, "TB")

    def lamp(self, u, v, zc, along="u", L=1.3):
        """Strip light under a deck whose underside is at zc."""
        if self.lod:
            return
        a, b = (L / 2, 0.1) if along == "u" else (0.1, L / 2)
        self.m.c("#ffffff").box(u - a, u + a, v - b, v + b, zc - 0.09, zc + 0.01, "lamp", skip="T")

    def post(self, u, v, z, h=6.5, heads=2, c="#8d8f8c"):
        """Lamp post on the roof deck. heads: 2 along u, 4 as a cross."""
        self.box(u - 0.28, u + 0.28, v - 0.28, v + 0.28, z - 0.1, z + 0.75, "conc", "column", "B")
        self.box(u - 0.07, u + 0.07, v - 0.07, v + 0.07, z + 0.7, z + h, "metal", c, "TB")
        r = 0.75
        for du, dv in ((r, 0), (-r, 0), (0, r), (0, -r))[:heads]:
            u0, u1, v0, v1 = min(0, du), max(0, du), min(0, dv), max(0, dv)
            if not self.lod:
                self.box(u + u0 - 0.03, u + u1 + 0.03, v + v0 - 0.03, v + v1 + 0.03, z + h - 0.1, z + h - 0.03, "metal", c)
            self.box(u + du - 0.26, u + du + 0.26, v + dv - 0.26, v + dv + 0.26, z + h - 0.12, z + h + 0.06, "metal", "#c9cac6", "B")
            self.m.c("#ffffff").box(u + du - 0.2, u + du + 0.2, v + dv - 0.2, v + dv + 0.2, z + h - 0.13, z + h - 0.06, "lamp", skip="T")

    # ------------------------------------------------------------------------------------------ paint
    def line(self, p, q, zf, w=0.1, c="line", lift=0.015):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        d = ((q[0] - p[0]) / L * w / 2, (q[1] - p[1]) / L * w / 2)
        ring = [(p[0] - d[1], p[1] + d[0]), (q[0] - d[1], q[1] + d[0]), (q[0] + d[1], q[1] - d[0]), (p[0] + d[1], p[1] - d[0])]
        self.col(c).poly([(u, v, zf(u, v) + lift) for u, v in ring], "paint", (0, 0, 1))

    def arrow(self, u, v, d, zf, L=2.2, w=0.16, head=0.8):
        """Straight lane arrow pointing along d (unit vector in the grid)."""
        n = (-d[1], d[0])
        P = lambda a, b: (u + d[0] * a + n[0] * b, v + d[1] * a + n[1] * b)  # noqa: E731
        put = lambda pts: self.col("line").poly([(a, b, zf(a, b) + 0.015) for a, b in pts], "paint", (0, 0, 1))  # noqa: E731
        put([P(-L / 2, -w / 2), P(L / 2 - head, -w / 2), P(L / 2 - head, w / 2), P(-L / 2, w / 2)])
        put([P(L / 2 - head, -0.38), P(L / 2, 0), P(L / 2 - head, 0.38)])

    def row(self, k, p, d, n, into, zf, pitch, lines=True, double=False):
        """n stalls from p along the unit vector d; `into` is the way a car drives in (vector, stall depth long)."""
        L = math.hypot(*into)
        nose = self.fr.grid_to_blender(into[0], into[1])
        head = round(math.degrees(math.atan2(nose[0], nose[1])) % 360, 1)
        near = lambda i: (p[0] + d[0] * pitch * i, p[1] + d[1] * pitch * i)  # noqa: E731
        ok = []
        for i in range(n):
            a = near(i + 0.5)
            mid = (a[0] + into[0] * 0.5, a[1] + into[1] * 0.5)
            ok.append(self.keep(mid[0], mid[1], k))
            if ok[-1] and not self.lod:
                x, z = self.fr.grid_to_game(*mid)
                self.stalls.append({"level": k, "x": round(x, 2), "y": round(zf(*mid) + self.base, 3), "z": round(z, 2), "heading": head})
        if not lines:
            return
        for i in range(n + 1):
            if not ((i > 0 and ok[i - 1]) or (i < n and ok[i])):
                continue
            a = near(i)
            for off in ((-0.13, 0.13) if double and not self.lod else (0,)):
                b = (a[0] + d[0] * off, a[1] + d[1] * off)
                self.line(b, (b[0] + into[0], b[1] + into[1]), zf, 0.1 if not self.lod else 0.16)
        return L

    # ------------------------------------------------------------------------------------------ stairs
    def stair(self, name, rect, zs, run="u", start=0, land=1.35, c="stair", rail="rail", gate=0.0, guards=True):
        """Dog-leg stair in a shaft, one turn per storey. zs: heights of the landings at the A end (where the decks join).
        run: the flights' axis; start 0: the A end is at the low end of that axis. Lane 1 (up) is at the low side across."""
        u0, u1, v0, v1 = rect
        A, B = (u1 - u0, v1 - v0) if run == "u" else (v1 - v0, u1 - u0)

        def f(a, b, z=None):
            a = a if start == 0 else A - a
            p = (u0 + a, v0 + b) if run == "u" else (u0 + b, v0 + a)
            return p if z is None else (p[0], p[1], z)

        def ring(a0, a1, b0, b1):
            q = [f(a0, b0), f(a1, b1)]
            return (min(q[0][0], q[1][0]), max(q[0][0], q[1][0]), min(q[0][1], q[1][1]), max(q[0][1], q[1][1]))

        m, half, well = self.m, B / 2, 0.08
        ax = (1, 0, 0) if run == "u" else (0, 1, 0)
        ax = ax if start == 0 else geo.mul(ax, -1)
        side = (0, 1, 0) if run == "u" else (1, 0, 0)
        reach = 0.0
        for k in range(len(zs) - 1):
            za, zb = zs[k], zs[k + 1]
            zm = (za + zb) / 2
            n = math.ceil((zm - za) / 0.18)
            h = (zm - za) / n
            tr = min(0.29, (A - land - 1.15) / (n - 1))
            R = tr * (n - 1)
            reach = max(reach, R)
            for lane, (b0, b1), (s0, z0, z1) in ((1, (0.0, half - well), (1, za, zm)), (2, (half + well, B), (-1, zm, zb))):
                at = (lambda x: land + x) if s0 > 0 else (lambda x: land + R - x)
                self.S.floor("%s %d.%d" % (name, k, lane), ring(land, land + R, b0, b1), slope=(f(at(0), (b0 + b1) / 2), z0, f(at(R), (b0 + b1) / 2), z1), riser=h)
                face = geo.mul(ax, -s0)
                self.col(c)
                if self.lod:
                    m.poly([f(at(0), b0, z0 + 0.1), f(at(R), b0, z1), f(at(R), b1, z1), f(at(0), b1, z0 + 0.1)], "conc", (0, 0, 1))
                else:
                    for i in range(n):
                        x = tr * i
                        m.poly([f(at(x), b0, z0 + h * i), f(at(x), b1, z0 + h * i), f(at(x), b1, z0 + h * (i + 1)), f(at(x), b0, z0 + h * (i + 1))], "conc", face)
                        if i < n - 1:
                            m.poly([f(at(x), b0, z0 + h * (i + 1)), f(at(x + tr), b0, z0 + h * (i + 1)), f(at(x + tr), b1, z0 + h * (i + 1)), f(at(x), b1, z0 + h * (i + 1))], "conc", (0, 0, 1))
                m.poly([f(at(0), b0, z0 - 0.18), f(at(R), b0, z1 - 0.18), f(at(R), b1, z1 - 0.18), f(at(0), b1, z0 - 0.18)], "conc", (0, 0, -1))
                for b, sg in ((b0, -1), (b1, 1)):                                                                   # stringers
                    m.poly([f(at(0), b, z0 - 0.18), f(at(R), b, z1 - 0.18), f(at(R), b, z1 + 0.06), f(at(0), b, z0 + 0.24)], "conc", geo.mul(side, sg))
                if not self.lod:
                    for b in ((b0 + 0.05, b1 - 0.05) if guards else (b1 - 0.05 if lane == 1 else b0 + 0.05,)):
                        self.rails(f(at(0), b), f(at(R), b), (z0 + 0.12, z1 + 0.05), hs=(0.35, 0.65, 0.95), post=1.3, t=0.045, c=rail)
            r = ring(land + R, A, 0, B)                                                                             # half landing
            self.box(*r, zm - 0.18, zm, "conc", c)
            self.S.floor("%s %d.5" % (name, k), r, zm)
        for k, z in enumerate(zs):
            r = ring(0, land, 0, B)
            if k:
                self.box(*r, z - 0.2, z, "conc", c)
            else:
                r = ring(0, A, 0, B)
                self.box(*r, z - 0.9, z, "conc", c, "B")
            self.S.floor("%s landing %d" % (name, k), r, z)
        self.S.wall(f(land, half), f(land + reach, half), zs[0] - 0.2, zs[-1] + 1.0)                                          # between the lanes
        self.S.wall(f(land, half), f(land, B), zs[0] - 0.2, zs[0] + 1.9)                                           # under the second flight
        self.S.wall(f(land, 0), f(land, half), zs[-1] - 0.1, zs[-1] + 1.0)                                         # end of the top landing
        self.rails(f(land, 0.05), f(land, half - 0.05), zs[-1], hs=(0.35, 0.65, 0.95), post=1.0, t=0.045, c=rail)
        return f

    def steps(self, name, rect, z0, z1, axis="u", c="stair", lo=-1.2):
        """Straight outside steps on a solid base: z0 at the low end of the axis, z1 at the high end (either may be higher)."""
        u0, u1, v0, v1 = rect
        a0, a1 = (u0, u1) if axis == "u" else (v0, v1)
        n = max(1, math.ceil(abs(z1 - z0) / 0.17))
        for i in range(n):
            a, b = lerp(a0, a1, i / n), lerp(a0, a1, (i + 1) / n)
            z = lerp(z0, z1, (i + (1 if z1 > z0 else 0)) / n)
            self.box(*((a, b, v0, v1) if axis == "u" else (u0, u1, a, b)), min(z0, z1) + lo, z, "conc", c, "B")
        um, vm = (u0 + u1) / 2, (v0 + v1) / 2
        self.S.floor(name, rect, slope=((u0, vm), z0, (u1, vm), z1) if axis == "u" else ((um, v0), z0, (um, v1), z1), riser=abs(z1 - z0) / n)

    def panel(self, p, q, z0, z1, t=0.22, c="wall", walk=True, o=0.0):
        """A plain wall slab with its outer face on the line p -> q (outside on the right)."""
        self.bar(p, q, o - t, o, z0, z1, "conc", c)
        if walk:
            wf = WF(p, q)
            self.S.wall(wf.P(0, 0, o - t / 2)[:2], wf.P(wf.L, 0, o - t / 2)[:2], z0 if isinstance(z0, (int, float)) else min(z0), z1 if isinstance(z1, (int, float)) else max(z1))
