"""The campus gates: one kit of parts for the family of precast towers, piers, half arches and ball-topped posts.

Every part is modeled with its street front toward -Y (Blender) = +Z (game) and turned into place by rotationYDeg, so
towers and posts are shared between gates. A gate is several props because a prop carries one collision outline and
people walk between the towers and under the half arches.

Heights were read off a frontal photo of the Boccardo gate, scaled with the lidar height of the tower; plan sizes and
positions are lidar. Lettering is plain capitals drawn as strokes, no font file.
"""
import math

import bpy

import kit
import surfaces
from dims import (BOCCARDO_HALF, BOCCARDO_PIER_OUT, BOCCARDO_POS, BOYCE_PIER_OUT, BOYCE_TOWERS, LUCAS_TOWERS, NBG_FREE_POSTS,
                  NBG_LINKED_POSTS, NBG_TOWER, RIDDER_TOWER, ROTARY_POST, SHORT, SMALL, SWENSON_TOWERS, TALL)

WF, Op = kit.geo.WF, kit.geo.Op
LOW = -0.7
FOOT, BRICK, LEDGE = 0.14, 1.31, 1.49
ROW0, ROW = 2.58, 0.53                      # first panel over the lettering, height of a panel; every second has slots
FLAT = kit.footprint.Frame((0.0, 0.0), 0.0)


def side(k, hx, hy=None):
    """Wall frame of side k (0 = front, then counter-clockwise) of a box with half sizes hx, hy."""
    hy = hx if hy is None else hy
    c = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
    return WF(c[k], c[(k + 1) % 4])


# ---- lettering: plain capitals drawn as strokes, no font file. Capital height 1, y up.
SW = 0.125                   # stroke width
_H, _T = SW / 2, 1.0 - SW / 2


def _arc(cx, cy, rx, ry, a0, a1, n=6):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _bowl(x, y0, y1):
    """Stroke that leaves a stem at y1, turns and comes back at y0; x: where the turn starts."""
    r = (y1 - y0) / 2
    return [(_H, y1)] + _arc(x, y0 + r, r, r, 90, -90) + [(_H, y0)]


_STEM = [(_H, 0.0), (_H, 1.0)]
LETTERS = {                  # name: (width, strokes)
    "A": (0.80, [[(0.06, 0.0), (0.40, 0.98)], [(0.74, 0.0), (0.40, 0.98)], [(0.17, 0.31), (0.63, 0.31)]]),
    "B": (0.60, [_STEM, _bowl(0.32, 0.52, _T), _bowl(0.31, _H, 0.52)]),
    "C": (0.80, [_arc(0.46, 0.5, 0.40, 0.44, 48, 312, 10)]),
    "D": (0.77, [_STEM, [(_H, _T)] + _arc(0.28, 0.5, 0.43, _T - 0.5, 90, -90, 8) + [(_H, _H)]]),
    "E": (0.54, [_STEM, [(_H, _T), (0.54, _T)], [(_H, 0.51), (0.48, 0.51)], [(_H, _H), (0.54, _H)]]),
    "G": (0.87, [_arc(0.46, 0.5, 0.40, 0.44, 48, 310, 10) + [(0.80, 0.24)], [(0.80, 0.12), (0.80, 0.48)], [(0.52, 0.45), (0.8625, 0.45)]]),
    "I": (SW, [_STEM]),
    "J": (0.42, [[(0.355, 1.0)] + _arc(0.17, 0.25, 0.185, 0.19, 0, -140, 5)]),
    "L": (0.50, [_STEM, [(_H, _H), (0.50, _H)]]),
    "N": (0.77, [_STEM, [(_H, 0.97), (0.7075, 0.03)], [(0.7075, 0.0), (0.7075, 1.0)]]),
    "O": (0.94, [_arc(0.47, 0.5, 0.41, 0.44, 0, 360, 14)]),
    "R": (0.63, [_STEM, _bowl(0.33, 0.48, _T), [(0.31, 0.48), (0.57, 0.0)]]),
    "S": (0.56, [_arc(0.29, 0.72, 0.20, 0.2175, 35, 265, 8) + _arc(0.27, 0.28, 0.225, 0.2175, 85, -145, 8)]),
    "T": (0.64, [[(0.0, _T), (0.64, _T)], [(0.32, 0.0), (0.32, 1.0)]]),
    "U": (0.72, [[(_H, 1.0)] + _arc(0.36, 0.36, 0.2975, 0.2975, 180, 360, 8) + [(0.6575, 1.0)]]),
    "V": (0.76, [[(0.06, 1.0), (0.38, 0.02)], [(0.70, 1.0), (0.38, 0.02)]]),
    "Y": (0.72, [[(0.06, 1.0), (0.36, 0.47)], [(0.66, 1.0), (0.36, 0.47)], [(0.36, 0.52), (0.36, 0.0)]]),
}


def _ribbon(pts):
    """Triangles of a stroke with mitred corners."""
    d = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    d = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in d]
    edge = []
    for i, (x, y) in enumerate(pts):
        a, b = d[max(i - 1, 0)], d[min(i, len(d) - 1)]
        n = (-(a[1] + b[1]), a[0] + b[0])
        k = SW / 2 * 2 / max(n[0] ** 2 + n[1] ** 2, 0.8)          # half the width along the bisector
        edge.append(((x + n[0] * k, y + n[1] * k), (x - n[0] * k, y - n[1] * k)))
    out = []
    for (l0, r0), (l1, r1) in zip(edge, edge[1:]):
        out += [(r0, r1, l1), (r0, l1, l0)]
    return out


def glyph(text, cap):
    """Triangles [(x, z) * 3] of a line of text, centred on x = 0, standing on z = 0, capitals `cap` high."""
    tris, x = [], 0.0
    for ch in text:
        if ch == " ":
            x += 0.32
            continue
        w, strokes = LETTERS[ch]
        tris += [[(px + x, py) for px, py in t] for s in strokes for t in _ribbon(s)]
        x += w + 0.17
    x -= 0.17
    return [[((px - x / 2) * cap, py * cap) for px, py in t] for t in tris]


def letter(m, wf, s, z, text, cap, out=0.004):
    if m.lod:
        return
    for tri in glyph(text, cap):
        m.poly([wf.P(s + x, z + y, out) for x, y in tri], "letter", wf.n3())


def joint(m, wf, z, s0=0.0, s1=None, h=0.018, mat="joint", out=0.005):
    s1 = wf.L if s1 is None else s1
    m.poly([wf.P(s0, z - h / 2, out), wf.P(s1, z - h / 2, out), wf.P(s1, z + h / 2, out), wf.P(s0, z + h / 2, out)], mat, wf.n3())


def diamond(m, wf, s, z, r, mat, out):
    m.poly([wf.P(s, z - r, out), wf.P(s + r, z, out), wf.P(s, z + r, out), wf.P(s - r, z, out)], mat, wf.n3())


def tiles(m, wf, s, z, k=1.0):
    """The diamond of green and cream tile set into the brick."""
    diamond(m, wf, s, z, 0.17 * k, "tile_cream", 0.006)
    diamond(m, wf, s, z, 0.075 * k, "tile_green", 0.011)
    if m.lod:
        return
    for dx, dz in ((0.255, 0), (-0.255, 0), (0, 0.255), (0, -0.255)):
        diamond(m, wf, s + dx * k, z + dz * k, 0.095 * k, "tile_cream", 0.006)
        diamond(m, wf, s + dx * k, z + dz * k, 0.070 * k, "tile_green", 0.011)


def base(m, hx, hy):
    """Concrete foot, brick, sloped ledge."""
    m.box(-hx - 0.16, hx + 0.16, -hy - 0.16, hy + 0.16, LOW, FOOT, "foot", skip="B")
    m.box(-hx - 0.06, hx + 0.06, -hy - 0.06, hy + 0.06, FOOT, BRICK, "gate_brick", skip="TB")
    for k in range(4):
        wf = side(k, hx, hy)
        o = 0.08
        a, b = wf.P(0, 0), wf.P(wf.L, 0)
        d = wf.d
        # one mitred strip per side: vertical face, then the slope back to the shaft
        def P(s, out, z):
            return wf.P(-out if s == 0 else wf.L + out, z, out)
        m.poly([P(0, o, BRICK), P(1, o, BRICK), P(1, o, LEDGE - 0.10), P(0, o, LEDGE - 0.10)], "precast", wf.n3())
        m.poly([P(0, o, LEDGE - 0.10), P(1, o, LEDGE - 0.10), P(1, 0.0, LEDGE), P(0, 0.0, LEDGE)], "precast", (wf.n[0], wf.n[1], 1.0))
        m.poly([P(0, 0.05, BRICK), P(1, 0.05, BRICK), P(1, o, BRICK), P(0, o, BRICK)], "precast", (0, 0, -1))


def slots_row(m, wf, z, xs):
    """A panel with narrow dark slots standing on its lower joint."""
    w, h = 0.15, 0.36
    if m.lod:
        m.poly([wf.P(0, z), wf.P(wf.L, z), wf.P(wf.L, z + ROW), wf.P(0, z + ROW)], "precast", wf.n3())
        for x in xs:
            m.poly([wf.P(x - w / 2, z + 0.01, 0.006), wf.P(x + w / 2, z + 0.01, 0.006), wf.P(x + w / 2, z + h, 0.006), wf.P(x - w / 2, z + h, 0.006)],
                   "slot", wf.n3())
        return
    m.wall(wf, z, z + ROW, "precast", [Op(x, w, z + 0.012, z + h, fill="dark", depth=0.12, fill_mat="slot") for x in xs])
    for x in xs:                                    # fine joints run up from the slot to the panel's top
        for e in (x - w / 2 - 0.004, x + w / 2 + 0.004):
            m.poly([wf.P(e - 0.005, z + h, 0.004), wf.P(e + 0.005, z + h, 0.004), wf.P(e + 0.005, z + ROW, 0.004), wf.P(e - 0.005, z + ROW, 0.004)],
                   "joint", wf.n3())


def plain(m, wf, z0, z1):
    m.poly([wf.P(0, z0), wf.P(wf.L, z0), wf.P(wf.L, z1), wf.P(0, z1)], "precast", wf.n3())


def tower(name, spec, panels, front):
    """panels = number of panels over the lettering, every second with slots; front(m, wf) puts the lettering on the street side."""
    h = spec["w"] / 2
    band = ROW0 + panels * ROW                    # dark band under the belfry
    eave, apex, e = spec["eave_z"], spec["apex"], spec["eave"] / 2
    xs = [-0.37, 0.37] if spec["slots"] == 2 else [0.0]

    def build(lod):
        m = kit.Mesh(name, lod)
        base(m, h, h)
        top = eave - 0.38                           # underside of the dark band under the eave
        for k in range(4):
            wf = side(k, h)
            c = wf.L / 2
            bk = side(k, h + 0.06)
            tiles(m, bk, bk.L / 2, 0.73, 1.0 if spec is TALL else 0.72)
            plain(m, wf, LEDGE, ROW0)
            for i in range(panels):
                if i % 2 == 0:
                    slots_row(m, wf, ROW0 + i * ROW, [c + x for x in xs])
                else:
                    plain(m, wf, ROW0 + i * ROW, ROW0 + (i + 1) * ROW)
            ww, wz0, wz1 = (0.88, band + 0.19, top - 0.55) if spec is TALL else (0.50, band + 0.17, top - 0.38)
            if lod == 0:
                m.wall(wf, band, top, "precast", [Op(c, ww, wz0, wz1, kind="seg", rise=ww * 0.25, depth=0.13, frame=0.03, bars=(1, 2),
                                                     frame_mat="mullion", reveal="precast")])
            else:
                plain(m, wf, band, top)
                m.poly([wf.P(c - ww / 2, wz0, 0.01), wf.P(c + ww / 2, wz0, 0.01), wf.P(c + ww / 2, wz1 - ww * 0.2, 0.01), wf.P(c, wz1, 0.01),
                        wf.P(c - ww / 2, wz1 - ww * 0.2, 0.01)], "glass", wf.n3())
            m.wall_band(wf.shifted(0.0), -0.02, wf.L + 0.02, band, band + 0.16, "capband", out=0.02, ends=False)
            m.wall_band(wf, -0.03, wf.L + 0.03, top, top + 0.15, "capband", out=0.03, ends=False)
            m.poly([wf.P(0, top + 0.15), wf.P(wf.L, top + 0.15), wf.P(wf.L, eave), wf.P(0, eave)], "roof_rib", wf.n3())
            if lod == 0:
                for z in (LEDGE + 0.06, LEDGE + 0.16, ROW0 - 0.16, ROW0):
                    joint(m, wf, z)
                for i in range(1, panels):
                    joint(m, wf, ROW0 + i * ROW)
                for f in (0.28, 0.50, 0.72):
                    z = band + 0.16 + (top - band - 0.16) * f
                    lim = c - ww / 2 if wz0 < z < wz1 else c
                    joint(m, wf, z, 0.0, lim, h=0.035 if f == 0.50 else 0.018)
                    joint(m, wf, z, wf.L - lim, wf.L, h=0.035 if f == 0.50 else 0.018)
                m.poly([wf.P(c - 0.009, wz1 + 0.12, 0.005), wf.P(c + 0.009, wz1 + 0.12, 0.005), wf.P(c + 0.009, top, 0.005), wf.P(c - 0.009, top, 0.005)],
                       "joint", wf.n3())
        front(m, side(0, h))
        # low hipped metal roof with standing ribs
        t = 0.07
        q = [(-e, -e), (e, -e), (e, e), (-e, e)]
        m.poly([(x, y, eave) for x, y in q], "roof_rib", (0, 0, -1))
        for k in range(4):
            a, b = q[k], q[(k + 1) % 4]
            nrm = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0)
            m.poly([(*a, eave), (*b, eave), (*b, eave + t), (*a, eave + t)], "roof_rib", nrm)
            m.poly([(*a, eave + t), (*b, eave + t), (0, 0, apex)], "roof", (nrm[0], nrm[1], 1.0))
            if lod == 0:
                r = 0.018
                m.cyl((*a, eave + t), (0, 0, apex), r, "roof_rib", n=4, smooth=False)
                n = 5 if spec is TALL else 3
                for i in range(1, n + 1):
                    f = i / (n + 1)
                    p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                    g = 1 - abs(2 * f - 1)                      # the rib meets the hip this far up the slope
                    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    up = (p[0] - mid[0] * g, p[1] - mid[1] * g)
                    m.cyl((*p, eave + t), (*up, eave + t + (apex - eave - t) * g), r, "roof_rib", n=4, smooth=False)
        return m
    return build


def shaft(m, hx, hy, top, name_lines=(), slot=True):
    """Pier or post up to its flat cap."""
    base(m, hx, hy)
    bz = top - 0.33
    for k in range(4):
        wf = side(k, hx, hy)
        c = wf.L / 2
        bk = side(k, hx + 0.06, hy + 0.06)
        tiles(m, bk, bk.L / 2, 0.73, 0.8)
        plain(m, wf, LEDGE, ROW0)
        if slot:
            slots_row(m, wf, ROW0, [c])
            plain(m, wf, ROW0 + ROW, bz)
        else:
            plain(m, wf, ROW0, bz)
        if m.lod == 0:
            for z in (LEDGE + 0.06, LEDGE + 0.16, ROW0 - 0.16, ROW0, ROW0 + ROW):
                joint(m, wf, z)
    wf = side(0, hx, hy)
    for i, t in enumerate(name_lines):
        letter(m, wf, wf.L / 2, 2.12 - 0.25 * i, t, 0.115)
    m.box(-hx + 0.02, hx - 0.02, -hy + 0.02, hy - 0.02, bz, top - 0.16, "capband", skip="TB")
    m.box(-hx - 0.05, hx + 0.05, -hy - 0.05, hy + 0.05, top - 0.16, top, "precast")


def wing(name, s, tower_half, pier_out, pier, depth, z_tower, z_pier, lines):
    """Half arch and pier beside a tower at the origin. s = +1: toward +X, -1: toward -X. pier = (width, depth)."""
    x0, x1 = tower_half, pier_out - pier[0]
    cx = pier_out - pier[0] / 2
    spring, rise = 2.60, 0.62 if x1 - x0 > 2.5 else 0.50

    def build(lod):
        m = kit.Mesh(name, lod)
        pm = kit.Mesh(name, lod)
        shaft(pm, pier[0] / 2, pier[1] / 2, z_pier + 0.10, lines)
        for f, mat, sm, uv in zip(pm.faces, pm.fmat, pm.fsmooth, pm.fuv):
            pts = [(pm.verts[i][0] + s * cx, pm.verts[i][1], pm.verts[i][2]) for i in f]
            nm = pm.mats[mat]
            if nm == "palette":
                m.geo_face(pts, nm, uv)
            else:
                m.poly(pts, nm, uv=uv)
        n = 14 if lod == 0 else 5
        half = (x1 - x0) / 2
        R = (half * half + rise * rise) / (2 * rise)
        d = depth / 2

        def under(x):
            t = x - (x0 + x1) / 2
            return spring + rise - R + math.sqrt(R * R - t * t)

        def top(x):
            return z_tower + (z_pier - 0.05 - z_tower) * (x - x0) / (x1 - x0)
        xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
        for a, b in zip(xs, xs[1:]):
            for sy in (-1, 1):
                m.poly([(s * a, sy * d, under(a)), (s * b, sy * d, under(b)), (s * b, sy * d, top(b)), (s * a, sy * d, top(a))], "precast", (0, sy, 0))
                if lod == 0:                         # joint that follows the arch
                    ja, jb = under(a) + 0.40, under(b) + 0.40
                    y = sy * (d + 0.005)
                    if jb < top(b) - 0.12:
                        m.poly([(s * a, y, ja), (s * b, y, jb), (s * b, y, jb + 0.018), (s * a, y, ja + 0.018)], "joint", (0, sy, 0))
            m.poly([(s * a, -d, under(a)), (s * b, -d, under(b)), (s * b, d, under(b)), (s * a, d, under(a))], "precast",
                   (0.0, 0.0, -1.0))
        # coping along the slope
        o, t = 0.05, 0.12
        a, b = x0, x1 + 0.02
        for sy in (-1, 1):
            y0, y1 = sy * (d + o), sy * d
            m.poly([(s * a, y0, top(a) - t), (s * b, y0, top(b) - t), (s * b, y0, top(b)), (s * a, y0, top(a))], "precast", (0, sy, 0))
            m.poly([(s * a, y0, top(a) - t), (s * b, y0, top(b) - t), (s * b, y1, top(b) - t), (s * a, y1, top(a) - t)], "precast", (0, 0, -1))
            if lod == 0:
                m.poly([(s * (x0 + x1) / 2 + g, sy * (d + 0.005), z) for g, z in
                        ((-0.009, spring + rise + 0.40), (0.009, spring + rise + 0.40), (0.009, top((x0 + x1) / 2) - t), (-0.009, top((x0 + x1) / 2) - t))],
                       "joint", (0, sy, 0))
        m.poly([(s * a, -d - o, top(a)), (s * b, -d - o, top(b)), (s * b, d + o, top(b)), (s * a, d + o, top(a))], "precast", (0, 0, 1))
        return m
    return build


def post(lod):
    """Ball-topped post of the bank gate."""
    m = kit.Mesh("gate_ball_post", lod)
    shaft(m, 0.565, 0.565, 4.0)
    r, z = 0.39, 4.41
    m.lathe((0, 0), [(0.20, 4.0), (0.16, 4.06)], "precast", n=16 if lod == 0 else 6)
    k = 12 if lod == 0 else 5
    m.lathe((0, 0), [(r * math.cos(t), z + r * math.sin(t)) for t in (-1.35 + (1.35 + math.pi / 2) * i / k for i in range(k + 1))], "precast",
            n=24 if lod == 0 else 8)
    return m


WALL_L = 3.02


def link_wall(lod):
    """Low wall with a segmental opening and a bench ledge that ties a post to the bank gate's tower."""
    m = kit.Mesh("gate_bank_wall", lod)
    h, d = WALL_L / 2, 0.24
    wf = side(0, h, d)
    bk = side(2, h, d)
    op = dict(w=2.05, z0=0.62, z1=1.75, kind="seg", rise=0.38, depth=d, fill="none")
    m.box(-h, h, -d, d, LOW, FOOT, "foot", skip="BT")
    for w in (wf, bk):
        m.wall(w, FOOT, 2.40, "precast", [Op(h, **op)])
    m.box(-h, h, -d - 0.05, d + 0.05, 2.40, 2.54, "precast", skip="WE")
    m.box(-h + 0.05, h - 0.05, -d - 0.42, -d, 0.36, 0.50, "precast", skip="N")
    m.box(-h + 0.15, h - 0.15, -d - 0.34, -d, LOW, 0.36, "gate_brick", skip="NTB")
    if lod == 0:
        for w in (wf, bk):
            joint(m, w, 2.05)
    return m


# ------------------------------------------------------------------------------------------------------- lettering
def words_wide(m, wf):
    letter(m, wf, wf.L / 2, 2.09, "SAN JOSE STATE", 0.165)
    letter(m, wf, wf.L / 2, 1.80, "UNIVERSITY", 0.165)


def words_lucas(m, wf):
    words_wide(m, wf)
    z = ROW0 + ROW
    letter(m, wf, wf.L / 2, z + 0.30, "LUCAS", 0.14)
    letter(m, wf, wf.L / 2, z + 0.09, "GATE", 0.14)


def words_narrow(m, wf):
    for i, t in enumerate(("SAN JOSE", "STATE", "UNIVERSITY")):
        letter(m, wf, wf.L / 2, 2.18 - 0.20 * i, t, 0.115)


# ------------------------------------------------------------------------------------------------------- where they go
S, W, E, N = 31.0, -59.0, 121.0, 211.0         # rotationYDeg for a front that faces campus south, west, east, north


def offset(pos, rot, x, y):
    a = math.radians(rot)
    return (pos[0] + x * math.cos(a) - y * math.sin(a), pos[1] + x * math.sin(a) + y * math.cos(a))


def box_ring(pos, rot, x0, x1, y0, y1):
    out = []
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        e, n = offset(pos, rot, x, y)
        out.append([round(e, 2), round(-n, 2)])
    return out


PIER_B, PIER_Y = (1.20, 2.45), (1.20, 1.35)


def props(prop):
    g = kit.Ground()

    def level(points):                          # one height for a whole gate, so its courses line up
        return sum(g.at(g.raw, *p) for p in points) / len(points)
    out = []
    ht, hs = TALL["base"] / 2, SMALL["base"] / 2

    def tall(pid, name, file, p, rot, y):
        out.append(prop(pid, name, file, p, box_ring(p, rot, -ht, ht, -ht, ht), y=y, rot=rot, lod1=60))

    # Boccardo: front to 4th Street = campus west; the part's +X then points to campus south
    n_t, s_t = offset(BOCCARDO_POS, W, -BOCCARDO_HALF, 0), offset(BOCCARDO_POS, W, BOCCARDO_HALF, 0)
    y = level([n_t, s_t, offset(BOCCARDO_POS, W, -8.1, 0), offset(BOCCARDO_POS, W, 8.1, 0)])
    tall("gate_boccardo_tower_n", "Boccardo Gate", "gate_tower", n_t, W, y)
    tall("gate_boccardo_tower_s", "Boccardo Gate", "gate_tower", s_t, W, y)
    o = BOCCARDO_PIER_OUT - BOCCARDO_HALF
    for pid, t, s, f in (("n", n_t, -1, "gate_boccardo_wing_n"), ("s", s_t, 1, "gate_boccardo_wing_s")):
        xs = sorted((s * (o - PIER_B[0] - 0.06), s * (o + 0.06)))
        out.append(prop("gate_boccardo_wing_" + pid, "Boccardo Gate, half arch", f, t,
                        box_ring(t, W, xs[0], xs[1], -PIER_B[1] / 2 - 0.06, PIER_B[1] / 2 + 0.06), y=y, rot=W, lod1=60))
    # Lucas: front to 10th Street = campus east
    y = level(LUCAS_TOWERS)
    for i, p in enumerate(LUCAS_TOWERS):
        tall("gate_lucas_tower_%d" % (i + 1), "Lucas Gate", "gate_lucas_tower", p, E, y)
    # Boyce: front to San Fernando Street = campus north; the part's +X points to campus west
    y = level(BOYCE_TOWERS)
    half = math.dist(*BOYCE_TOWERS) / 2
    o = BOYCE_PIER_OUT - half
    for i, (p, s, f) in enumerate(((BOYCE_TOWERS[0], 1, "gate_boyce_wing_w"), (BOYCE_TOWERS[1], -1, "gate_boyce_wing_e"))):
        out.append(prop("gate_boyce_tower_%s" % "we"[i], "Boyce Gate", "gate_tower_small", p, box_ring(p, N, -hs, hs, -hs, hs), y=y, rot=N, lod1=60))
        xs = sorted((s * (o - PIER_Y[0] - 0.06), s * (o + 0.06)))
        out.append(prop("gate_boyce_wing_%s" % "we"[i], "Boyce Gate, half arch", f, p,
                        box_ring(p, N, xs[0], xs[1], -PIER_Y[1] / 2 - 0.06, PIER_Y[1] / 2 + 0.06), y=y, rot=N, lod1=60))
    # the gate at 7th and San Salvador
    y = level([NBG_TOWER])
    tall("gate_7th_tower", "7th Street Gate", "gate_tower", NBG_TOWER, S, y)
    hp = 0.565 + 0.06
    for i, p in enumerate(NBG_LINKED_POSTS + NBG_FREE_POSTS):
        out.append(prop("gate_7th_post_%d" % (i + 1), "7th Street Gate, post", "gate_ball_post", p, box_ring(p, S, -hp, hp, -hp, hp),
                        y=y if i < 2 else None, rot=S, lod1=60))
    for pid, rot, (x, yy) in (("n", W, (-0.68, 2.59)), ("e", S, (2.59, -0.68))):
        c = offset(NBG_TOWER, S, x, yy)
        out.append(prop("gate_7th_wall_" + pid, "7th Street Gate, wall", "gate_bank_wall", c, box_ring(c, rot, -WALL_L / 2, WALL_L / 2, -0.66, 0.29), y=y,
                        rot=rot, lod1=60))
    y = level(SWENSON_TOWERS)
    for i, p in enumerate(SWENSON_TOWERS):
        out.append(prop("gate_swenson_tower_%d" % (i + 1), "Swenson Gate", "gate_tower_short", p, box_ring(p, W, -hs, hs, -hs, hs), y=y, rot=W, lod1=60))
    out.append(prop("gate_ridder_tower", "Ridder Gate", "gate_tower_short", RIDDER_TOWER, box_ring(RIDDER_TOWER, N, -hs, hs, -hs, hs), rot=N, lod1=60))
    out.append(prop("gate_rotary_post", "Rotary Gate", "gate_ball_post", ROTARY_POST, box_ring(ROTARY_POST, N, -hp, hp, -hp, hp), rot=N, lod1=60))
    return out


def run():
    kit.scene.reset()
    lib = kit.library()
    surfaces.add_gate(lib)
    th, sh = TALL["w"] / 2, SMALL["w"] / 2

    def emit(name, build, tris=15000):
        kit.emit(name, build, lib, frame=FLAT, max_tris=tris, lod1_tris=500)
    emit("gate_tower", tower("gate_tower", TALL, 8, words_wide))
    emit("gate_lucas_tower", tower("gate_lucas_tower", TALL, 8, words_lucas))
    emit("gate_tower_small", tower("gate_tower_small", SMALL, 4, words_narrow))
    emit("gate_tower_short", tower("gate_tower_short", SHORT, 3, words_narrow))
    o = BOCCARDO_PIER_OUT - BOCCARDO_HALF
    for s, k in ((-1, "n"), (1, "s")):
        emit("gate_boccardo_wing_" + k, wing("gate_boccardo_wing_" + k, s, th, o, PIER_B, 2.0, 5.17, 3.9, ("BOCCARDO", "GATE")))
    half = math.dist(*BOYCE_TOWERS) / 2
    for s, k in ((1, "w"), (-1, "e")):
        emit("gate_boyce_wing_" + k, wing("gate_boyce_wing_" + k, s, sh, BOYCE_PIER_OUT - half, PIER_Y, 1.05, 4.72, 3.8, ("BOYCE", "GATE")))
    emit("gate_ball_post", post)
    emit("gate_bank_wall", link_wall)
    kit.save("gates")


def shots():
    """Boccardo gate and the 7th Street gate put together from their parts."""
    coll = kit.scene.collection("preview_gates")
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = True

    def put(name, x, y, rot, dx=0.0, dy=0.0):
        a = math.radians(rot)
        o = bpy.data.objects.new("preview_" + name, bpy.data.objects[name].data)
        o.location = (dx + x, dy + y, 0)
        o.rotation_euler = (0, 0, a)
        coll.objects.link(o)
    for s in (-1, 1):
        put("gate_tower", s * BOCCARDO_HALF, 0, 0)
        put("gate_boccardo_wing_" + ("n" if s < 0 else "s"), s * BOCCARDO_HALF, 0, 0)
    dx = 60.0
    put("gate_tower", 0, 0, 0, dx)
    put("gate_ball_post", 4.65, -0.68, 0, dx)
    put("gate_ball_post", -0.7, 4.66, 0, dx)
    put("gate_ball_post", -6.0, 5.0, 0, dx)
    put("gate_bank_wall", 2.59, -0.68, 0, dx)
    put("gate_bank_wall", -0.68, 2.59, -90, dx)
    dx = 100.0
    for s in (-1, 1):
        put("gate_tower_small", s * 5.03, 0, 0, dx)
        put("gate_boyce_wing_" + ("e" if s < 0 else "w"), s * 5.03, 0, 0, dx)
    put("gate_lucas_tower", -30.0, 0, 0, 0)
    put("gate_tower_short", -60.0, 0, 0, 0)

    def g(x, y):                                    # shots() takes campus-grid coordinates
        return kit.FRAME.blender_to_grid(x, y)

    def cam(eye, at, lens):
        return ((*g(*eye[:2]), eye[2]), (*g(*at[:2]), at[2]), lens)
    kit.shots("gates", {"boccardo_front": cam((-2.0, -27.0, 1.7), (0, 0, 4.4), 38), "boccardo_quarter": cam((-15.0, -14.0, 1.7), (-1, 0, 4.2), 28),
                        "boccardo_back": cam((12.0, 18.0, 1.7), (0, 0, 4.2), 30), "seventh": cam((54.0, -17.0, 1.7), (60.5, 0, 4.2), 32),
                        "boyce": cam((98.0, -16.0, 1.7), (100, 0, 3.0), 28), "detail": cam((-7.5, -7.5, 1.7), (-5.0, 0, 1.9), 30),
                        "lucas": cam((-33.0, -11.0, 1.7), (-30.0, 0, 4.0), 24),
                        "short": cam((-62.0, -8.0, 1.7), (-60.0, 0, 3.2), 26)}, ground="#8d877d")
