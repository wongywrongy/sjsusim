"""Closed buildings next to the garages (Industrial Studies, Administration, Police Department): walls with holes, deep window
reveals, projecting sills, copings, roof units, doors. Heights are above the manifest's baseY, colours are per face corner.
Material slots carry telling names (stucco, concrete, metal, gravel, glass ...): the game's surface layer goes by them.
"""
import math
import os

from lib import geo, mats, texgen

import kit

# slot: (generator, tile in meters, roughness, metallic, normal strength)
TEX = {
    "stucco": (lambda: texgen.stucco(1024, 3.0, "#f2f1ee", 21, grain=1.0, dash=0.45, mottle=0.05, relief=0.003), 0.92, 0.0, 0.8),
    "concrete": (lambda: texgen.concrete(512, 4.0, "#f1f0ec", 4, mottle=0.05, pits=0.35), 0.88, 0.0, 0.8),
    "gravel": (lambda: texgen.gravel(1024, 3.0, "#f1efe9", 8, stone=0.022, relief=0.006, tone=0.12), 0.95, 0.0, 0.8),
    "tile": (lambda: texgen.tiles(512, 8, 8, tile=(0.2, 0.2), joint=0.008, colors=("#f0efed", "#e9e8e6", "#f4f3f1"), grout="#b9b8b4", seed=31), 0.6, 0.0, 0.6),
    "translucent_block": (lambda: texgen.tiles(512, 8, 8, tile=(0.19, 0.19), joint=0.012, colors=("#dfe6e0", "#cfd9d3", "#eaeeea"), grout="#fbfbf8", seed=5, bevel=0.03, relief=0.012), 0.22, 0.0, 1.0),
}
PLAIN = {"metal": (0.5, 0.25), "metal_panel": (0.38, 0.55), "metal_roof": (0.45, 0.3), "paint": (0.7, 0.0)}


def library(prefix, folder, used, far=False, glass="#26323a"):
    """Materials for the slots in `used`. Far models share one plain set without normal maps."""
    lib, out, size = mats.Library(), {}, {}
    for k in used:
        name = "%s_%s%s" % (prefix, k, "_far" if far else "")
        if k in TEX:
            gen, rough, metal, strength = TEX[k]
            files = texgen.save_set(gen(), folder, k, normal_strength=strength)
            lib.add(kit.tinted(name, kit.half(files, folder, k) if far else files, rough, metal, strength, normal=not far), files["meters"])
        elif k == "glass":
            lib.glass(name, glass, 0.12 if far else 0.07, 0.75)
        elif k == "lamp":
            lamp = mats.flat(name, "#f4f1e6", 0.4, emission="#fff1d6", emission_strength=6.0)
            lamp["night"] = "windows"                                              # src/light/models.ts: fades in at dusk
            lib.add(lamp)
        else:
            lib.add(kit.tinted(name, None, *PLAIN[k]))
        out[k] = lib.materials[name]
        if name in lib.tex_scale:
            size[k] = lib.tex_scale[name]
    return out, size


def offset(ring, d):
    """A counter-clockwise ring moved outward by d (mitred corners)."""
    n, out = len(ring), []
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        w0, w1 = geo.WF(a, b), geo.WF(b, c)
        k = 1.0 + w0.n[0] * w1.n[0] + w0.n[1] * w1.n[1]
        out.append((b[0] + d * (w0.n[0] + w1.n[0]) / k, b[1] + d * (w0.n[1] + w1.n[1]) / k))
    return out


class Hall:
    def __init__(self, name, lod, wall, foot=(0.0, 1.3, 0.78)):
        self.m = kit.CMesh(name, lod)
        self.lod, self.wallc = lod, wall
        self.covers = []                                        # (u0, u1, v0, v1, z, strength): slabs that keep sky light away
        self.foot = foot                                        # wall shade: this value at z0, 1 from z1 up
        self.m.shade = self.shade
        self.doors, self.posts = [], []

    # ---- light
    def shade(self, p, n):
        z0, z1, low = self.foot
        f = 1.0
        if abs(n[2]) < 0.5:
            f = low + (1.0 - low) * min(1.0, max(0.0, (p[2] - z0) / (z1 - z0)))
        elif n[2] < -0.5:
            f = 0.55
        for u0, u1, v0, v1, z, k in self.covers:
            if p[2] <= z + 0.03 and u0 - 0.06 <= p[0] <= u1 + 0.06 and v0 - 0.06 <= p[1] <= v1 + 0.06:
                f *= 1.0 - k * math.exp(-max(0.0, z - p[2]) / 2.2)
        return f

    def quad(self, pts, mat, n, f, color=None):
        """A face with its own shade factor per corner."""
        m = self.m
        if color:
            m.c(color)
        nn = geo.newell([tuple(map(float, p)) for p in pts])
        look = {tuple(round(c, 4) for c in p): k * self.shade(p, n) for p, k in zip(pts, f)}
        old, m.shade = m.shade, lambda p, _n: look.get(tuple(round(c, 4) for c in p), 1.0)
        m.poly(pts if geo.dot(nn, n) > 0 else pts[::-1], mat)
        m.shade = old

    # ---- walls
    def wall(self, wf, z0, z1, holes=(), s0=0.0, s1=None, mat="stucco", color=None, bands=(), out=0.0):
        """Wall with rectangular holes (a, b, c, d) = s from a to b, z from c to d. bands: [(top z, color, mat)] from the bottom up."""
        s1 = wf.L if s1 is None else s1
        color = color or self.wallc
        xs = sorted({s0, s1} | {round(x, 4) for h in holes for x in h[:2] if s0 < x < s1})
        cols = []
        for x0, x1 in zip(xs, xs[1:]):
            mid, cur, spans = (x0 + x1) / 2, z0, []
            for a, b, c, d in sorted(holes, key=lambda h: h[2]):
                if a < mid < b and d > z0 and c < z1:
                    if c > cur + 1e-4:
                        spans.append((cur, c))
                    cur = max(cur, d)
            if z1 > cur + 1e-4:
                spans.append((cur, z1))
            if cols and cols[-1][2] == spans:
                cols[-1][1] = x1
            else:
                cols.append([x0, x1, spans])
        n = wf.n3()
        levels = [(b[0], b[1], b[2] if len(b) > 2 else mat) for b in bands] + [(1e9, color, mat)]
        extra = [self.foot[1]] if z0 < self.foot[1] < z1 and not self.lod else []
        for x0, x1, spans in cols:
            for lo, hi in spans:
                zz = sorted({lo, hi} | {z for z in [lv[0] for lv in levels] + extra if lo + 0.02 < z < hi - 0.02})
                for a, b in zip(zz, zz[1:]):
                    _, c, mt = next(lv for lv in levels if (a + b) / 2 < lv[0])
                    self.m.c(c).poly([wf.P(x0, a, out), wf.P(x1, a, out), wf.P(x1, b, out), wf.P(x0, b, out)], mt, n)

    def reveal(self, wf, h, depth, color, mat="stucco", back=0.5, out=0.0, sill=None):
        """The four inner faces of a hole."""
        if self.lod:
            return
        a, b, c, d = h
        P, D = wf.P, out - depth
        dd = wf.d3()
        self.quad([P(a, c, out), P(a, c, D), P(a, d, D), P(a, d, out)], mat, dd, (0.95, back, back * 0.85, 0.85), color)
        self.quad([P(b, c, out), P(b, c, D), P(b, d, D), P(b, d, out)], mat, geo.mul(dd, -1), (0.95, back, back * 0.85, 0.85), color)
        self.quad([P(a, d, out), P(b, d, out), P(b, d, D), P(a, d, D)], mat, (0, 0, -1), (1.2, 1.2, 0.8, 0.8), color)
        self.quad([P(a, c, out), P(b, c, out), P(b, c, D), P(a, c, D)], mat, (0, 0, 1), (1.0, 1.0, back + 0.1, back + 0.1), sill or color)

    def bar(self, wf, s0, s1, z0, z1, o0, o1, skip="K", mat="metal"):
        self.m.wbox(wf, s0, s1, o0, o1, z0, z1, mat, skip=skip)

    def window(self, wf, h, cols=4, rows=(), depth=0.2, frame="#c9c6bd", color=None, sill=0.07, out=0.0, bar=0.05, deep=0.07, reveal=True, mat="stucco"):
        """Glass and frame of a hole. cols: panes across, or the positions of the bars; rows: heights of the cross bars above the sill."""
        a, b, c, d = h
        m, n = self.m, wf.n3()
        if self.lod:
            m.poly([wf.P(a, c, out - 0.02), wf.P(b, c, out - 0.02), wf.P(b, d, out - 0.02), wf.P(a, d, out - 0.02)], "glass", n)
            return
        g = out - depth - 0.02
        if reveal:
            self.reveal(wf, h, depth + 0.02, color or self.wallc, mat, out=out)
        m.poly([wf.P(a, c, g), wf.P(b, c, g), wf.P(b, d, g), wf.P(a, d, g)], "glass", n)
        m.c(frame)
        f, o1 = bar + 0.015, g + deep
        self.bar(wf, a, b, c, c + f, g, o1, "KBLR")
        self.bar(wf, a, b, d - f, d, g, o1, "KTLR")
        self.bar(wf, a, a + f, c + f, d - f, g, o1, "KTBL")
        self.bar(wf, b - f, b, c + f, d - f, g, o1, "KTBR")
        xs = [a + (b - a) * i / cols for i in range(1, cols)] if isinstance(cols, int) else cols
        for x in xs:
            self.bar(wf, x - bar / 2, x + bar / 2, c + f, d - f, g, o1 - 0.012, "KTB")
        for z in rows:
            self.bar(wf, a + f, b - f, c + z - bar / 2, c + z + bar / 2, g, o1 - 0.024, "KLR")
        if sill:
            m.c(color or self.wallc)
            m.wbox(wf, a - 0.06, b + 0.06, out, out + sill, c - 0.09, c - 0.005, mat, skip="K")

    def ribbon(self, wf, s0, s1, c, d, group=3.7, panes=3, rows=(), depth=0.1, frame="#44736b", out=0.0, extra=0.0, post=0.13, color=None):
        """A long band of panes in groups with double posts between them, so that the game puts a room of its own behind each
        group. extra: height below the head of one more bar in every third group. Returns the hole."""
        k = max(1, round((s1 - s0) / group))
        w = (s1 - s0) / k
        g = out - (0.02 if self.lod else depth + 0.02)
        self.reveal(wf, (s0, s1, c, d), depth + 0.02, color or self.wallc, out=out)
        for i in range(k):
            a, b = s0 + w * i + (post / 2 if i else 0), s0 + w * (i + 1) - (post / 2 if i < k - 1 else 0)
            more = (d - c - extra,) if extra and i % 3 == 1 else ()
            self.window(wf, (a, b, c, d), cols=panes, rows=tuple(rows) + more, depth=depth, frame=frame, out=out, sill=0, reveal=False)
            if i:
                self.m.c(frame).poly([wf.P(a - post, c, g + 0.03), wf.P(a, c, g + 0.03), wf.P(a, d, g + 0.03), wf.P(a - post, d, g + 0.03)], "metal", wf.n3())
        return (s0, s1, c, d)

    def vent(self, wf, s, z, w=0.4, h=0.17, out=0.0, color="#6b6a63"):
        if self.lod:
            return
        m, n = self.m, wf.n3()
        m.c(color).wbox(wf, s - w / 2, s + w / 2, out, out + 0.02, z, z + h, "metal", skip="K")
        m.c("#262624").poly([wf.P(s - w / 2 + 0.03, z + 0.03, out + 0.025), wf.P(s + w / 2 - 0.03, z + 0.03, out + 0.025), wf.P(s + w / 2 - 0.03, z + h - 0.03, out + 0.025), wf.P(s - w / 2 + 0.03, z + h - 0.03, out + 0.025)], "metal", n)

    def row(self, wf, first, bay, count, w, levels, **kw):
        """Holes for `count` windows on each level [(sill, head)]."""
        return [(first + bay * i - w / 2, first + bay * i + w / 2, c, d) for i in range(count) for c, d in levels]

    def score(self, wf, z=(), s=(), z0=0.0, z1=0.0, s0=0.0, s1=None, color=None, w=0.022, holes=(), out=0.0, mat="stucco", dark=0.62):
        """Joint lines in a render or between panels, left out where a hole is."""
        if self.lod:
            return
        s1 = wf.L if s1 is None else s1
        c = [x * dark for x in kit.lin(color or self.wallc)]
        n = wf.n3()

        def line(x0, x1, a, b):
            self.m.tint = tuple(c)
            self.m.poly([wf.P(x0, a, out + 0.006), wf.P(x1, a, out + 0.006), wf.P(x1, b, out + 0.006), wf.P(x0, b, out + 0.006)], mat, n)

        for zz in z:
            cur = s0
            for a, b, _c, _d in sorted(h for h in holes if h[2] < zz < h[3]) + [(s1, s1, 0, 0)]:
                if a > cur + 0.05:
                    line(cur, a, zz - w / 2, zz + w / 2)
                cur = max(cur, b)
        for x in s:
            cur = z0
            for _a, _b, c0, d0 in sorted((h for h in holes if h[0] - 0.08 < x < h[1] + 0.08), key=lambda h: h[2]) + [(0, 0, z1, z1)]:
                if c0 > cur + 0.05:
                    line(x - w / 2, x + w / 2, cur, c0)
                cur = max(cur, d0)

    # ---- roofs
    def roof(self, ring, z, color="#88877c", mat="gravel"):
        self.m.c(color).poly([(p[0], p[1], z) for p in ring], mat, (0, 0, 1))

    def coping(self, ring, z0, z1, deck, out=0.06, inn=0.3, color="#c4b7a4", mat="metal", inside=None):
        """Edge strip on a parapet: `out` proud of the wall from z0 to z1, inner face down to the roof deck."""
        A, B, C = offset(ring, out), ring, offset(ring, -inn)
        n = len(ring)
        m = self.m
        for i in range(n):
            j = (i + 1) % n
            wf = geo.WF(ring[i], ring[j])
            nn = wf.n3()
            m.c(color)
            m.poly([(*A[i], z0), (*A[j], z0), (*A[j], z1), (*A[i], z1)], mat, nn)
            m.poly([(*A[i], z1), (*A[j], z1), (*C[j], z1), (*C[i], z1)], mat, (0, 0, 1))
            if not self.lod:
                m.poly([(*B[i], z0), (*B[j], z0), (*A[j], z0), (*A[i], z0)], mat, (0, 0, -1))
            self.quad([(*C[i], deck), (*C[j], deck), (*C[j], z1), (*C[i], z1)], mat, geo.mul(nn, -1), (0.6, 0.6, 1, 1), inside or color)

    def unit(self, u, v, z, w=1.4, d=1.1, h=0.9, color="#a9aaa4", kind="box"):
        """Roof plant: a box on a curb with a dark grille and a fan, a pipe with a cap, a skylight, or a plain duct."""
        m = self.m
        if self.lod and (kind == "vent" or w * d * h < 0.8):
            return
        if kind == "vent":
            m.c(color).cyl((u, v, z), (u, v, z + h), w / 2, "metal", n=8)
            m.cyl((u, v, z + h - 0.05), (u, v, z + h + 0.12), w * 0.85, "metal", n=8, caps=True)
        elif kind == "skylight":
            m.c("#8f8f88").box(u - w / 2, u + w / 2, v - d / 2, v + d / 2, z, z + 0.22, "metal", skip="B")
            m.c("#dfe3e2").box(u - w / 2 + 0.08, u + w / 2 - 0.08, v - d / 2 + 0.08, v + d / 2 - 0.08, z + 0.22, z + 0.36, "metal", skip="B")
        else:
            lift = 0.0 if self.lod else (0.35 if kind == "duct" else 0.18)
            if lift:
                m.c("#6d6c66")
                if kind == "duct":
                    long_u = w > d
                    k = max(2, int(max(w, d) / 2.2) + 1)
                    for i in range(k):
                        t = -0.45 + 0.9 * i / (k - 1)
                        cu, cv = (u + t * w, v) if long_u else (u, v + t * d)
                        m.box(cu - 0.05, cu + 0.05, cv - 0.05, cv + 0.05, z, z + lift, "metal", skip="TB")
                else:
                    m.box(u - w / 2 + 0.08, u + w / 2 - 0.08, v - d / 2 + 0.08, v + d / 2 - 0.08, z, z + lift, "metal", skip="TB")
            m.c(color).box(u - w / 2, u + w / 2, v - d / 2, v + d / 2, z + lift, z + lift + h, "metal", skip="B" if kind != "duct" else "")
            if kind == "box" and not self.lod:
                zz = z + lift
                m.c("#4a4b49")
                for sgn in (-1, 1):
                    x = u + sgn * (w / 2 + 0.006)
                    m.poly([(x, v - d * 0.36, zz + h * 0.2), (x, v + d * 0.36, zz + h * 0.2), (x, v + d * 0.36, zz + h * 0.82), (x, v - d * 0.36, zz + h * 0.82)], "metal", (sgn, 0, 0))
                r = min(w, d) * 0.32
                m.cyl((u, v, zz + h), (u, v, zz + h + 0.1), r, "metal", n=10)
                m.poly([(u + r * math.cos(math.tau * i / 10), v + r * math.sin(math.tau * i / 10), zz + h + 0.06) for i in range(10)], "metal", (0, 0, 1))

    # ---- entrances
    def door(self, wf, s, w, z0, h, leaves=2, depth=0.25, frame="#d6d2c8", color=None, name=None, transom=0.0, solid=False, push=True, mat="stucco", out=0.0):
        """Returns the hole. Glazed leaves with a stile frame and push bars, or solid painted leaves."""
        a, b = s - w / 2, s + w / 2
        hole = (a, b, z0, z0 + h)
        m, n = self.m, wf.n3()
        if name:
            u, v, _ = wf.P(s, 0, out)
            self.doors.append({"name": name, "u": u, "v": v, "z": z0, "n": wf.n, "width": w})
        if self.lod:
            m.c(frame).poly([wf.P(a, z0, out - 0.02), wf.P(b, z0, out - 0.02), wf.P(b, z0 + h, out - 0.02), wf.P(a, z0 + h, out - 0.02)], "metal" if solid else "glass", n)
            return hole
        g = out - depth
        self.reveal(wf, hole, depth + 0.05, color or self.wallc, mat, out=out, back=0.6)
        top = z0 + h - transom
        m.c(frame)
        self.bar(wf, a, a + 0.06, z0, z0 + h, g - 0.04, g + 0.03, "KTBL")
        self.bar(wf, b - 0.06, b, z0, z0 + h, g - 0.04, g + 0.03, "KTBR")
        self.bar(wf, a, b, z0 + h - 0.06, z0 + h, g - 0.04, g + 0.03, "KTLR")
        if transom:
            self.bar(wf, a, b, top - 0.03, top + 0.04, g - 0.04, g + 0.03, "KLR")
            m.poly([wf.P(a, top, g - 0.04), wf.P(b, top, g - 0.04), wf.P(b, z0 + h, g - 0.04), wf.P(a, z0 + h, g - 0.04)], "glass", n)
        lw = (b - a - 0.12) / leaves
        for i in range(leaves):
            x0, x1 = a + 0.06 + lw * i + 0.006, a + 0.06 + lw * (i + 1) - 0.006
            t = top - (0.03 if transom else 0.06)
            if solid:
                m.wbox(wf, x0, x1, g - 0.05, g - 0.01, z0 + 0.01, t, "metal", skip="KTB")
            else:
                m.poly([wf.P(x0, z0, g - 0.04), wf.P(x1, z0, g - 0.04), wf.P(x1, t, g - 0.04), wf.P(x0, t, g - 0.04)], "glass", n)
                for q in ((x0, x0 + 0.09, z0, t), (x1 - 0.09, x1, z0, t), (x0 + 0.09, x1 - 0.09, z0, z0 + 0.24), (x0 + 0.09, x1 - 0.09, t - 0.1, t)):
                    self.bar(wf, *q, g - 0.04, g, "KTB" if q[3] - q[2] > 1 else "KLR")
            if push:
                m.c("#8b8d8c")
                x = x1 - 0.13 if i % 2 == 0 else x0 + 0.09
                self.bar(wf, x, x + 0.04, z0 + 0.85, z0 + 1.25, g + 0.02, g + 0.06, "")
                m.c(frame)
        return hole

    def louver(self, wf, h, pitch=0.12, depth=0.12, color="#55544f", back="#2a2a28", out=0.0, frame=0.05):
        """Slatted grille in a hole."""
        a, b, c, d = h
        m, n = self.m, wf.n3()
        g = out - depth
        m.c(back).poly([wf.P(a, c, out - 0.02 if self.lod else g), wf.P(b, c, out - 0.02 if self.lod else g), wf.P(b, d, out - 0.02 if self.lod else g), wf.P(a, d, out - 0.02 if self.lod else g)], "metal", n)
        if self.lod:
            return
        self.reveal(wf, h, depth, color, "metal", out=out)
        k = max(1, int((d - c) / pitch))
        for i in range(k):
            z = c + (d - c) * (i + 0.5) / k
            m.c(color).poly([wf.P(a, z - pitch * 0.42, out - 0.01), wf.P(b, z - pitch * 0.42, out - 0.01), wf.P(b, z + pitch * 0.3, g + 0.01), wf.P(a, z + pitch * 0.3, g + 0.01)], "metal", geo.add(n, (0, 0, 1)))

    def pipe(self, wf, s, z0, z1, color, r=0.05, out=0.08):
        """Downspout with two clips."""
        if self.lod:
            return
        m = self.m
        m.c(color).cyl(wf.P(s, z0, out), wf.P(s, z1, out), r, "metal", n=6)
        for z in (z0 + 0.6, (z0 + z1) / 2, z1 - 0.5):
            m.wbox(wf, s - r - 0.02, s + r + 0.02, 0.0, out + r + 0.01, z, z + 0.05, "metal", skip="K")

    def wall_lamp(self, wf, s, z, w=0.3, color="#5a5a55", out=0.0):
        m = self.m
        if self.lod:
            return
        m.c(color).wbox(wf, s - w / 2, s + w / 2, out, out + 0.16, z, z + 0.2, "metal", skip="KB")
        m.wbox(wf, s - w / 2 + 0.03, s + w / 2 - 0.03, out + 0.02, out + 0.14, z - 0.03, z, "lamp", skip="KT")

    def rail(self, pts, h=0.95, color="#8d908f", r=0.022, mid=True):
        """Handrail on posts along 3D points."""
        if self.lod:
            return
        m = self.m.c(color)
        for p, q in zip(pts, pts[1:]):
            for z in ((h, h * 0.55) if mid else (h,)):
                m.cyl((p[0], p[1], p[2] + z), (q[0], q[1], q[2] + z), r, "metal", n=6)
        for p in pts:
            m.cyl((p[0], p[1], p[2] - 0.02), (p[0], p[1], p[2] + h), r, "metal", n=6)


def finish(track_file, folder, name, osm, prefix, build, views, args, glass="#26323a", patches=(), more=None):
    """Build both models, export, save the .blend and the JSON files, take the preview pictures. build(lod) -> (Hall, frame, entry, rings, structure or None)."""
    import importlib  # noqa: F401  (kept local: only this path needs bpy scenes)
    from lib import paths, scene
    scene.reset()
    budgets, objs, near = {}, {}, None
    for lod in (0, 1):
        got = build(lod)
        near = near or got
        H, fr = got[0], got[1]
        if lod:
            H.m.fold({"concrete": "stucco", "metal": "stucco", "paint": "stucco", "lamp": "stucco", "tile": "stucco", "translucent_block": "stucco", "metal_panel": "stucco", "metal_roof": "stucco"})
        lib, size = library(prefix, os.path.join(folder, "textures"), H.m.mats, far=lod == 1, glass=glass)
        H.m.to_object(fr, lib, scene.collection(H.m.name), tex_scale=size)
        objs[lod] = H.m.objects
        budgets[H.m.name] = kit.export(track_file, H.m.name, H.m.objects)
    for o in objs[1]:
        o.hide_render = True
    scene.save_blend(os.path.join(folder, name + ".blend"))
    H, fr, entry, rings, S = near
    doors = []
    for o in H.doors:
        a, b = fr.grid_to_blender(*o["n"])
        x, z = fr.grid_to_game(o["u"], o["v"])
        doors.append({"name": o["name"], "x": round(x, 2), "z": round(z, 2), "y": round(o["z"] + entry["baseY"], 2),
                      "bearingDeg": round(math.degrees(math.atan2(a, b)) % 360, 1), "width": round(o["width"], 2)})
    rings = [[[round(c, 2) for c in fr.grid_to_game(*p)] for p in r] for r in rings]
    result = {"override": kit.override(entry["baseY"], name, rings), "structure": S.d if S else None, "dims": {"budgets": budgets, "openings": doors}}
    if "--no-preview" not in args:
        far = "--far" in args
        for lod in (0, 1):
            for o in objs[lod]:
                o.hide_render = lod != (1 if far else 0)
        pick = args[args.index("--views") + 1].split(",") if "--views" in args else list(views)
        kit.shoot(name, fr, entry["baseY"], {k: v for k, v in views.items() if k in pick}, {osm}, S.d["terrain"] if S else (), tag="_far" if far else "")
    return result


def entry_of(osm):
    import json
    from lib import paths
    with open(paths.MANIFEST, encoding="utf-8") as f:
        e = next(b for b in json.load(f)["buildings"] if b["id"] == osm)
    return e


def grid_ring(fr, entry):
    return [tuple(round(c, 3) for c in fr.game_to_grid(*p)) for p in entry["footprint"][0]["outer"]]
