"""Building blocks of the Engineering building on top of lib.geo: glazing grids, the 1962 concrete frame, curved walls, roofs, lettering.

Walls are WF frames (outside on the right of the direction of travel), so outlines run counter-clockwise.
"""
import math

import numpy as np

import dims as D
import tex
from lib import geo
from lib.geo import WF, Op  # noqa: F401


class Mesh(geo.Mesh):
    """Flat colours go to one palette material. The far model puts everything there."""

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.rng = np.random.default_rng(1988)
        self.zones = {}

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if self.lod or (mat not in tex.TEXTURED and mat not in tex.GLASS):
            uv = [tex.cell_uv(mat)] * len(idx)
            mat = "paint"
        super().face(idx, mat, smooth, uv, isl)

    def wall(self, wf, z0, z1, mat, ops=(), s0=0.0, s1=None):
        """A wall with rectangular openings that may stand above each other. The openings get reveals `depth` deep and no filling."""
        s1 = wf.L if s1 is None else s1
        cuts = sorted({s0, s1} | {x for o in ops for x in (o.a, o.b)})
        for a, b in zip(cuts[:-1], cuts[1:]):
            z = z0
            for o in sorted((o for o in ops if o.a < (a + b) / 2 < o.b), key=lambda o: o.z0):
                quad(self, wf, a, b, z, o.z0, mat)
                z = o.z1
            quad(self, wf, a, b, z, z1, mat)
        d = wf.d3()
        for o in ops:
            k = -o.depth
            self.poly([wf.P(o.a, o.z0), wf.P(o.a, o.z1), wf.P(o.a, o.z1, k), wf.P(o.a, o.z0, k)], mat, d)
            self.poly([wf.P(o.b, o.z0), wf.P(o.b, o.z1), wf.P(o.b, o.z1, k), wf.P(o.b, o.z0, k)], mat, tuple(-c for c in d))
            self.poly([wf.P(o.a, o.z0), wf.P(o.b, o.z0), wf.P(o.b, o.z0, k), wf.P(o.a, o.z0, k)], mat, (0, 0, 1))
            self.poly([wf.P(o.a, o.z1), wf.P(o.b, o.z1), wf.P(o.b, o.z1, k), wf.P(o.a, o.z1, k)], mat, (0, 0, -1))

    def zone(self, name, fn, *a, **k):
        t = self.tri_count()
        fn(self, *a, **k)
        self.zones[name] = self.zones.get(name, 0) + self.tri_count() - t


# ------------------------------------------------------------------------------------------------ flat pieces
def quad(m, wf, s0, s1, z0, z1, mat, out=0.0):
    if s1 - s0 > 1e-4 and z1 - z0 > 1e-4:
        m.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3())


def flat(m, u0, u1, v0, v1, z, mat, up=True):
    m.poly([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], mat, (0, 0, 1 if up else -1))


def walls(m, pts, z0, z1, mat):
    """Plain walls along a polyline that keeps the inside on its left."""
    for a, b in zip(pts[:-1], pts[1:]):
        quad(m, WF(a, b), 0.0, math.hypot(b[0] - a[0], b[1] - a[1]), z0, z1, mat)


def inset(ring, t):
    """A counter-clockwise ring moved inward by t with mitred corners."""
    n, out = len(ring), []
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        d0 = np.array([b[0] - a[0], b[1] - a[1]], float)
        d1 = np.array([c[0] - b[0], c[1] - b[1]], float)
        d0 /= np.linalg.norm(d0)
        d1 /= np.linalg.norm(d1)
        n0, n1 = np.array([-d0[1], d0[0]]), np.array([-d1[1], d1[0]])
        k = 1.0 + float(n0 @ n1)
        w = (n0 + n1) / max(k, 0.25)
        out.append((b[0] + w[0] * t, b[1] + w[1] * t))
    return out


def roof(m, ring, zr, zp, t=0.30, mat="roof", inner="cream", cap="cream"):
    """Roof surface at zr behind a parapet that ends at zp: inner faces, coping and the roof itself."""
    r2 = inset(ring, t)
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        m.poly([(*ring[i], zp), (*ring[j], zp), (*r2[j], zp), (*r2[i], zp)], cap, (0, 0, 1))
        d = (r2[j][0] - r2[i][0], r2[j][1] - r2[i][1])
        if math.hypot(*d) > 1e-4:
            m.poly([(*r2[i], zr), (*r2[j], zr), (*r2[j], zp), (*r2[i], zp)], inner, (-d[1], d[0], 0))
    m.poly([(*p, zr) for p in r2], mat, (0, 0, 1))


def lean_to(m, a, b, zb, mat="teal", bars=1.5, ends="white2"):
    """A sloped skylight. a, b: low and high edge as ((u, v), (u, v), z), both in the same direction."""
    (p0, p1, zl), (q0, q1, zh) = a, b
    n = (p0[0] - q0[0], p0[1] - q0[1])
    d = math.hypot(*n)
    n3 = (n[0], n[1], d * d / (zh - zl))
    m.poly([(*p0, zl), (*p1, zl), (*q1, zh), (*q0, zh)], mat, n3)
    along = (p1[0] - p0[0], p1[1] - p0[1])
    L = math.hypot(*along)
    t = (along[0] / L, along[1] / L)
    for p, q, s in ((p0, q0, -1), (p1, q1, 1)):
        m.poly([(*p, zb), (*q, zb), (*q, zh), (*p, zl)], ends, (t[0] * s, t[1] * s, 0))
    m.poly([(*p0, zb), (*p1, zb), (*p1, zl), (*p0, zl)], ends, (*n, 0))
    if m.lod == 0:
        k = max(1, round(L / bars))
        for i in range(k + 1):
            c = [(p0[0] + along[0] * i / k + t[0] * o, p0[1] + along[1] * i / k + t[1] * o) for o in (-0.04, 0.04)]
            e = [(x - n[0], y - n[1]) for x, y in c]
            m.poly([(*c[0], zl + 0.03), (*c[1], zl + 0.03), (*e[1], zh + 0.03), (*e[0], zh + 0.03)], "frame", n3)


def unit(m, u0, u1, v0, v1, z0, z1, mat="louvre", grille=True):
    """A rooftop machine: a box with a darker grille band."""
    m.box(u0, u1, v0, v1, z0 - 0.05, z1, mat, skip="B")
    if grille and m.lod == 0:
        a, b = z0 + (z1 - z0) * 0.30, z0 + (z1 - z0) * 0.80
        for wf in (WF((u0, v0), (u1, v0)), WF((u1, v0), (u1, v1)), WF((u1, v1), (u0, v1)), WF((u0, v1), (u0, v0))):
            if wf.L > 0.8:
                quad(m, wf, 0.2, wf.L - 0.2, a, b, "louvredk", 0.012)


# ------------------------------------------------------------------------------------------------ glazing
def bar_v(m, wf, s, w, z0, z1, o0, o1, mat):
    if m.lod:
        quad(m, wf, s - w / 2, s + w / 2, z0, z1, mat, o1)
    else:
        m.wbox(wf, s - w / 2, s + w / 2, o0, o1, z0, z1, mat, skip="KTB")


def bar_h(m, wf, s0, s1, z, w, o0, o1, mat):
    if m.lod:
        quad(m, wf, s0, s1, z - w / 2, z + w / 2, mat, o1)
    else:
        m.wbox(wf, s0, s1, o0, o1, z - w / 2, z + w / 2, mat, skip="KLR")


def curtain(m, wf, s0, s1, z0, z1, nx, kinds, heavy=3, out=0.0, depth=0.10, glass="teal", solid="spandrel", frame="frame", drapes=0.35,
            thin=0.055, thick=0.11):
    """A glazed grid of nx panes by len(kinds) rows (bottom to top): 'v' clear, 's' solid coloured glass. Every `heavy`-th
    upright and every change of kind gets a thicker bar."""
    ny = len(kinds)
    zs = [z0 + (z1 - z0) * j / ny for j in range(ny + 1)]
    xs = [s0 + (s1 - s0) * i / nx for i in range(nx + 1)]
    g = out - depth
    j = 0
    groups = []
    while j < ny:
        k = j
        while k < ny and kinds[k] == kinds[j]:
            k += 1
        groups.append((zs[j], zs[k], kinds[j]))
        j = k
    for a, b, k in groups:
        quad(m, wf, s0, s1, a, b, glass if k == "v" else solid, g)
        if k == "v" and m.lod == 0 and drapes:
            for i in range(nx):
                if m.rng.random() < drapes:
                    lo = a if m.rng.random() < 0.45 else a + (b - a) * m.rng.choice((0.35, 0.5, 0.7))
                    quad(m, wf, xs[i], xs[i + 1], lo, b, "curtain", g + 0.012)
    edges = {z0, z1} | {a for a, _, _ in groups}
    for i, x in enumerate(xs):
        w = thick if i % heavy == 0 else thin
        bar_v(m, wf, min(max(x, s0 + w / 2), s1 - w / 2), w, z0, z1, g, out, frame)
    for z in zs:
        w = thick if z in edges else thin
        bar_h(m, wf, s0, s1, min(max(z, z0 + w / 2), z1 - w / 2), w, g, out - 0.006, frame)


def window62(m, wf, s0, s1, z0, z1, out, n=4, blinds=0.42, frame="sash"):
    """Steel windows of 1962: n lights with a low sash at the bottom and a narrow one at the top, some with blinds down."""
    g = out - 0.075
    quad(m, wf, s0, s1, z0, z1, "glass", g)
    xs = [s0 + (s1 - s0) * i / n for i in range(n + 1)]
    lo, hi = z0 + (z1 - z0) * 0.26, z1 - (z1 - z0) * 0.17
    if m.lod:
        for x in xs[1:-1]:
            quad(m, wf, x - 0.05, x + 0.05, z0, z1, frame, out)
        quad(m, wf, s0, s1, lo - 0.03, lo + 0.03, frame, out)
        return
    for i in range(n):
        if m.rng.random() < blinds:
            f = m.rng.choice((0.17, 0.45, 0.74, 1.0))
            quad(m, wf, xs[i], xs[i + 1], z1 - (z1 - z0) * f, z1, "blind", g + 0.012)
    for i, x in enumerate(xs):
        w = 0.09 if 0 < i < n else 0.06
        bar_v(m, wf, min(max(x, s0 + w / 2), s1 - w / 2), w, z0, z1, g, out, frame)
    for z, w in ((z0 + 0.03, 0.06), (lo, 0.05), (hi, 0.05), (z1 - 0.03, 0.06)):
        bar_h(m, wf, s0, s1, z, w, g, out - 0.012, frame)


def door(m, wf, s, w, z1, out=0.0, leaves=2, mat="alu", glass="glass", z0=0.0, transom=None, solid=False, louvre=False):
    """A door standing `out` from the wall line (its frame is 6 cm deep): glazed leaves with rails, pulls and kick plates, or steel leaves."""
    a, b = s - w / 2, s + w / 2
    top = transom or z1
    f, g = 0.055, out - 0.045
    if m.lod:
        quad(m, wf, a, b, z0, z1, mat if solid else glass, out)
        return
    quad(m, wf, a, b, z0 - 0.3, z1, mat if solid else glass, g)
    for x in (a + f / 2, b - f / 2):
        m.wbox(wf, x - f / 2, x + f / 2, g - 0.02, out + 0.02, z0 - 0.3, z1, mat, skip="KB")
    m.wbox(wf, a, b, g - 0.02, out + 0.02, z1 - f, z1, mat, skip="K")
    if transom:
        m.wbox(wf, a + f, b - f, g, out + 0.01, top - 0.04, top + 0.04, mat, skip="KLR")
    lw = (w - 2 * f) / leaves
    for i in range(leaves):
        x0, x1 = a + f + lw * i + 0.006, a + f + lw * (i + 1) - 0.006
        hand = x1 - 0.13 if (i % 2 == 0 and leaves > 1) else x0 + 0.13
        zt = top - (0.05 if transom else f)
        if solid:
            m.wbox(wf, x0, x1, g, g + 0.035, z0 + 0.01, zt, mat, skip="KB")
            if louvre:
                quad(m, wf, x0 + 0.15, x1 - 0.15, z0 + 0.35, z0 + 1.0, "louvredk", g + 0.04)
            m.wbox(wf, hand - 0.05, hand + 0.05, g + 0.03, g + 0.09, z0 + 0.98, z0 + 1.06, "alu", skip="K")
            continue
        st = 0.075
        for p, q in ((x0, x0 + st), (x1 - st, x1)):
            m.wbox(wf, p, q, g, g + 0.045, z0 + 0.01, zt, mat, skip="KB")
        for p, q in ((z0 + 0.01, z0 + 0.27), (z0 + 1.0, z0 + 1.09), (zt - 0.10, zt)):
            m.wbox(wf, x0 + st, x1 - st, g, g + 0.043, p, q, mat, skip="KLR")
        m.wbox(wf, hand - 0.015, hand + 0.015, g + 0.04, g + 0.10, z0 + 0.92, z0 + 1.38, "steel", skip="K")


def storefront(m, wf, s0, s1, z0, z1, nx, out=0.0, rails=(0.95, 2.35), glass="glass", frame="frame", doors=(), base=0.12, heavy=0):
    """Ground-floor glazing on a low base with rails; `doors` = indices of panes that hold a double door."""
    xs = [s0 + (s1 - s0) * i / nx for i in range(nx + 1)]
    quad(m, wf, s0, s1, D.ZB, z0 + base, "tile", out)
    quad(m, wf, s0, s1, z0 + base, z1, glass, out - 0.09)
    if m.lod == 0:
        flat_top = [wf.P(s0, z0 + base, out - 0.09), wf.P(s1, z0 + base, out - 0.09), wf.P(s1, z0 + base, out), wf.P(s0, z0 + base, out)]
        m.poly(flat_top, frame, (0, 0, 1))
        for i in range(nx):
            if i not in doors and m.rng.random() < 0.25:
                quad(m, wf, xs[i], xs[i + 1], z0 + 2.35 if m.rng.random() < 0.6 else z0 + 0.95, z1, "blind", out - 0.078)
    for i, x in enumerate(xs):
        w = 0.12 if heavy and i % heavy == 0 else 0.07
        bar_v(m, wf, min(max(x, s0 + w / 2), s1 - w / 2), w, z0 + base, z1, out - 0.09, out - 0.01, frame)
    for z in [z0 + base + 0.03] + [z0 + r for r in rails] + [z1 - 0.04]:
        bar_h(m, wf, s0, s1, z, 0.07, out - 0.09, out - 0.02, frame)
    for i in doors:
        door(m, wf, (xs[i] + xs[i + 1]) / 2, xs[i + 1] - xs[i] - 0.06, min(z1, z0 + 2.9), out + 0.05, mat=frame, glass=glass, transom=z0 + 2.25)


# ------------------------------------------------------------------------------------------------ 1962 concrete frame
def frame62(m, wf, edges, depth=D.DEPTH62, sills=(2.15, 6.15, 10.05), panels=("maroon", "maroon", "taupe"), floors=(0, 1, 2), n=4, open_=(), solid=(),
            z_top=D.EDGE62, up=0.36, doors=None):
    """Slab edges and uprights standing `depth` in front of a skin of panels and windows. edges = bay lines along the wall.
    open_: bays without a ground-floor wall. solid: (bay, floor) without a window. doors: {bay: (offset, width, leaves)}."""
    s0, s1 = edges[0], edges[-1]
    level = list(D.F62) + [D.EDGE62]
    base = D.ZB if 0 in floors else level[floors[0]] - 0.15
    # slab edges and the roof edge
    for k in range(1, 4):
        if k - 1 in floors or k in floors:
            t = SLAB if k < 3 else 0.42
            if k == floors[0]:
                continue
            z = level[k] if k < 3 else z_top
            m.wbox(wf, s0, s1, -depth, 0.0, z - t, z, "cream", skip="K")
    for i, e in enumerate(edges):
        a, b = max(s0, e - up / 2), min(s1, e + up / 2)
        if i in (0, len(edges) - 1):
            a, b = (s0, s0 + up * 0.75) if i == 0 else (s1 - up * 0.75, s1)
        m.wbox(wf, a, b, -depth, -0.02, base, z_top - 0.42, "cream", skip="KTB")
    for i in range(len(edges) - 1):
        a, b = edges[i] + up / 2, edges[i + 1] - up / 2
        for f in floors:
            zf = D.F62[f] if f else D.ZB
            top = (level[f + 1] - SLAB) if f < 2 else z_top - 0.42
            if f == 0 and i in open_:
                continue
            head = top if f < 2 else sills[2] + 2.15
            sill = sills[f]
            if (i, f) in solid or b - a < 1.0:
                quad(m, wf, a, b, zf, top, panels[f], -depth)
                continue
            quad(m, wf, a, b, zf, sill, panels[f], -depth)
            if m.lod == 0:
                m.wbox(wf, a, b, -depth, -depth + 0.05, sill - 0.05, sill, "sash", skip="KLR")
            k = max(1, int(round(n * (b - a) / 5.73)))
            window62(m, wf, a, b, sill, head, -depth + 0.02, k)
            if f == 2:
                quad(m, wf, a, b, head, top, "taupe", -depth + (0.02 if m.lod == 0 else 0.0))
            if f == 0 and doors and i in doors:
                o, w, lv = doors[i]
                door(m, wf, a + o, w, 2.15, -depth + 0.10, leaves=lv, mat="door", solid=True, louvre=True)


SLAB = D.SLAB


# ------------------------------------------------------------------------------------------------ curved walls of the drum
def polar(a, r):
    t = math.radians(a)
    return (D.C[0] + r * math.sin(t), D.C[1] - r * math.cos(t))


def arcwall(m, angs, zs, r, mat, hole=None, inward=False):
    """Smooth cylinder wall around the drum's centre. mat: name or f(z0, z1). hole(a0, a1, z0, z1): leave out this cell."""
    key = m.island()
    ids = {}

    def vid(i, j):
        if (i, j) not in ids:
            ids[(i, j)] = m.vert((*polar(angs[i], r), zs[j]))
        return ids[(i, j)]

    for i in range(len(angs) - 1):
        for j in range(len(zs) - 1):
            if hole and hole(angs[i], angs[i + 1], zs[j], zs[j + 1]):
                continue
            k = mat(zs[j], zs[j + 1]) if callable(mat) else mat
            xy = [(r * math.radians(angs[a]), zs[b]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            q = [vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)]
            su, sv = tex.SIZE.get(k, (1.0, 1.0))
            if inward:
                q, xy = q[::-1], xy[::-1]
            m.face(q, k, True, [(x / su, y / sv) for x, y in xy], (key, xy))


def panes(m, angs, z0, z1, r, mat, f0=0.0, f1=1.0, out=0.0):
    """Flat panes between uprights on the curve. The game places lit rooms by the wall's normal, so curved shading would tear them."""
    for a, b in zip(angs[:-1], angs[1:]):
        p, q, t = polar(a, r), polar(b, r), math.radians((a + b) / 2)
        n = (math.sin(t), -math.cos(t))
        g, h = [(p[0] + (q[0] - p[0]) * f + n[0] * out, p[1] + (q[1] - p[1]) * f + n[1] * out) for f in (f0, f1)]
        m.poly([(*g, z0), (*h, z0), (*h, z1), (*g, z1)], mat, (*n, 0))


def arcring(m, angs, r0, r1, z, mat, up):
    """Flat ring segment between two radii."""
    for a, b in zip(angs[:-1], angs[1:]):
        m.poly([(*polar(a, r0), z), (*polar(b, r0), z), (*polar(b, r1), z), (*polar(a, r1), z)], mat, (0, 0, 1 if up else -1))


def arcbar(m, angs, r0, r1, z0, z1, mat):
    """A curved rail: front, top and bottom."""
    arcwall(m, angs, [z0, z1], r1, mat)
    if m.lod == 0:
        arcring(m, angs, r0, r1, z1, mat, True)
        arcring(m, angs, r0, r1, z0, mat, False)


def post(m, a, r0, r1, w, z0, z1, mat, skip="KTB"):
    """An upright on the curve: w wide, from radius r0 to r1."""
    c, t = polar(a, 0.0), math.radians(a)
    tu, tv = math.cos(t), math.sin(t)
    wf = WF((c[0] - tu * w / 2, c[1] - tv * w / 2), (c[0] + tu * w / 2, c[1] + tv * w / 2))
    m.wbox(wf, 0.0, w, r0, r1, z0, z1, mat, skip=skip)
    return wf


def span(a0, a1, step):
    n = max(1, int(math.ceil((a1 - a0) / step - 1e-6)))
    return [a0 + (a1 - a0) * i / n for i in range(n + 1)]


# ------------------------------------------------------------------------------------------------ lettering
def text(m, wf, s, z, words, cap, mat, out=0.0, thick=0.035, embed=0.01):
    """Plain sans letters (Blender's built-in font) standing on a wall: left edge at s, base line at z, capitals `cap` high."""
    if m.lod:
        return 0.0
    import bpy

    cu = bpy.data.curves.new("eng_text", "FONT")
    cu.body = words
    cu.resolution_u = 2
    cu.size = cap / 0.729
    cu.offset = 0.004
    ob = bpy.data.objects.new("eng_text", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = ob.to_mesh()
    co = [(v.co.x, v.co.y) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    ob.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    n = wf.n3()
    x0 = min(c[0] for c in co)
    edge = {}
    for f in faces:
        pts = [co[i] for i in f]
        ar = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
        g = f if ar > 0 else f[::-1]
        m.poly([wf.P(s + co[i][0] - x0, z + co[i][1], out + thick) for i in g], mat, n)
        for i in range(len(g)):
            a, b = g[i - 1], g[i]
            if (b, a) in edge:
                del edge[(b, a)]
            else:
                edge[(a, b)] = 1
    for a, b in edge:
        p, q = co[a], co[b]
        m.poly([wf.P(s + p[0] - x0, z + p[1], out - embed), wf.P(s + q[0] - x0, z + q[1], out - embed),
                wf.P(s + q[0] - x0, z + q[1], out + thick), wf.P(s + p[0] - x0, z + p[1], out + thick)], mat)
    return max(c[0] for c in co) - x0
