"""Mesh kit of the King Library: lib.geo.Mesh plus the pieces this building repeats. No bpy here.

Colours without a texture are swatches in two small palette images, so any mix of them costs one draw call:
    paint   opaque: metals, frames, roofs, letters, and everything behind the glass. Roughness and metalness per swatch;
            only the lamp swatches glow (emissive map), so the game can dim or raise them with one number.
    glass   alpha blended: glass in a few tints, plus solid frame colours, so a door leaf is a single draw call.
Textured: precast (one storey by two panels, joints line up with the window heads and sills) and block.
"""
import math

import params as P
from lib import geo
from lib.geo import WF, dot, length, mul, newell

# name: (colour, roughness, metalness, glow)
PAINT = {
    "metal": ("#776d66", 0.52, 0.20, 0), "bronze": ("#6c5f52", 0.62, 0.05, 0), "joint": ("#3a3430", 0.80, 0.0, 0),
    "trim": ("#d9dede", 0.38, 0.35, 0), "white": ("#f0f0ec", 0.60, 0.0, 0), "alu": ("#b4babd", 0.36, 0.75, 0),
    "dark": ("#2c2f31", 0.50, 0.30, 0), "coping": ("#3d3a36", 0.55, 0.30, 0), "soffit": ("#a9a294", 0.90, 0.0, 0),
    "roof": ("#c9c7c0", 0.95, 0.0, 0), "panel": ("#c6c8c6", 0.60, 0.10, 0), "solar": ("#18202c", 0.18, 0.40, 0),
    "plaque": ("#5d4a35", 0.42, 0.70, 0), "tan": ("#c9a77c", 0.85, 0.0, 0), "steel": ("#a8adb0", 0.28, 0.90, 0),
    "far_slab": ("#33444f", 0.14, 0.70, 0), "far_dark": ("#24292c", 0.30, 0.40, 0), "far_curt": ("#5b7880", 0.12, 0.70, 0),
    "far_street": ("#1b2d2b", 0.16, 0.45, 0), "far_ribbon": ("#62808f", 0.12, 0.70, 0), "far_block": ("#6e3c30", 0.95, 0.0, 0),
    "in_floor": ("#6a665e", 0.70, 0.0, 0), "in_ceil": ("#9b9b97", 0.95, 0.0, 0), "in_edge": ("#8f918f", 0.80, 0.0, 0),
    "in_core": ("#7b7468", 0.90, 0.0, 0), "in_shelf": ("#4b392a", 0.85, 0.0, 0), "in_book": ("#5a4a45", 0.90, 0.0, 0),
    "in_wood": ("#9a6a3c", 0.55, 0.0, 0), "in_blind": ("#aeb4b6", 0.90, 0.0, 0), "in_col": ("#c3beb3", 0.80, 0.0, 0),
    "lamp": ("#fff1d8", 0.80, 0.0, 1.0), "lamp_dim": ("#e9dcc4", 0.80, 0.0, 0.45),
}
# name: (colour, opacity, roughness, metalness)
GLASS = {
    "g_slab": ("#41535f", 0.78, 0.05, 0.80), "g_clere": ("#2a3338", 0.74, 0.08, 0.45),
    "g_ribbon": ("#6d8896", 0.55, 0.05, 0.75), "g_curt": ("#6f8d92", 0.56, 0.05, 0.78),
    "g_street": ("#1d3a36", 0.58, 0.06, 0.40), "g_roof": ("#93a8a6", 0.50, 0.10, 0.50), "g_clear": ("#3d5450", 0.44, 0.05, 0.40),
    "g_fin": ("#2f7a70", 0.50, 0.08, 0.10),
    "f_white": ("#eceeec", 1.0, 0.45, 0.15), "f_alu": ("#c3c8ca", 1.0, 0.34, 0.70), "f_steel": ("#7f8c8c", 1.0, 0.40, 0.60), "f_dark": ("#2c2f31", 1.0, 0.50, 0.30),
}
FAR = {"g_slab": "far_slab", "g_clere": "far_dark", "g_ribbon": "far_ribbon", "g_curt": "far_curt", "g_street": "far_street",
       "g_roof": "far_curt", "g_clear": "far_street", "g_fin": "far_street", "f_white": "white", "f_alu": "alu", "f_steel": "alu", "f_dark": "dark"}
CELLS = 8          # swatches per palette side
PANEL = 4.90       # width of a precast panel [photo]
BLOCK_TILE = (3.2, 1.6)


def _center(i):
    return ((i % CELLS + 0.5) / CELLS, 1.0 - (i // CELLS + 0.5) / CELLS)


SWATCH = {n: ("paint", _center(i)) for i, n in enumerate(PAINT)}
SWATCH.update({n: ("glass", _center(i)) for i, n in enumerate(GLASS)})


class Part(geo.Mesh):
    """A mesh object. `o` = where the panel texture starts along the current wall; `panel` = panel width there."""

    def __init__(self, name, lod=0):
        super().__init__(name, lod)
        self.o = (0.0, 0.0)
        self.panel = PANEL
        self.flat = (1.0, 0.0)     # direction of the texture on floors

    def face(self, idx, mat, smooth=False, uv=None, isl=None):
        if mat == "block" and self.lod:
            mat = "far_block"
        sw = SWATCH.get(mat)
        if sw:
            uv, mat = [sw[1]] * len(idx), sw[0]
        elif uv is None:
            uv = self.tile_uv([self.verts[i] for i in idx], mat)
            mat = "precast" if mat == "plain" else mat
        super().face(idx, mat, smooth, uv, isl)

    def tile_uv(self, pts, mat):
        """Real-size texture coordinates that follow the wall's own direction (the walls stand at two angles)."""
        n = newell(pts)
        ln = length(n)
        o = self.o
        if abs(n[2]) > 0.7 * ln:
            a = [(p[0] - o[0]) * self.flat[0] + (p[1] - o[1]) * self.flat[1] for p in pts]
            b = [-(p[0] - o[0]) * self.flat[1] + (p[1] - o[1]) * self.flat[0] for p in pts]
        else:
            h = math.hypot(n[0], n[1])
            ex, ey = -n[1] / h, n[0] / h
            a = [(p[0] - o[0]) * ex + (p[1] - o[1]) * ey for p in pts]
            b = [p[2] for p in pts]
        if mat == "block":
            return [(x / BLOCK_TILE[0], y / BLOCK_TILE[1]) for x, y in zip(a, b)]
        w = 2.0 * self.panel
        if mat == "plain":                      # reveals, sills, steps: stay between two horizontal joints
            lo = min(b)
            return [(x / w, 0.36 + (y - lo) / 4.4) for x, y in zip(a, b)]
        if abs(n[2]) > 0.7 * ln:
            return [(x / w, y / 4.4) for x, y in zip(a, b)]
        return [(x / w, P.storey(y)) for x, y in zip(a, b)]


class Ctx:
    """What the builders write to. m = building, g = fixed glass, h = what shows behind the glass, k = campus canopy."""

    def __init__(self, lod=0):
        self.lod = lod
        self.m = Part("king_library" if lod == 0 else "king_library_lod1", lod)
        self.g = Part("king_library_glass", lod) if lod == 0 else self.m
        self.h = Part("interior_hint", lod)
        self.k = Part("king_library_canopy" if lod == 0 else "king_library_canopy_lod1", lod)   # its own OSM entry, own GLB
        self.parts = {}        # separately named objects: door_*, glass_entry_*
        self.hinge = {}        # object name -> (u, v, z, direction of the leaf) for doors
        self.fronts = []       # every glazed area, for dims.json
        self.doors = []        # every door, for dims.json

    def part(self, name):
        if self.lod > 0:
            return self.m
        if name not in self.parts:
            self.parts[name] = Part(name, 0)
        return self.parts[name]

    def front(self, kind, wf, s0, s1, z0, z1, floor=None, name=None, obj=None):
        self.fronts.append(dict(kind=kind, a=wf.P(s0, 0)[:2], b=wf.P(s1, 0)[:2], z0=z0, z1=z1, out=wf.n, floor=floor,
                                name=name, object=obj))


# ------------------------------------------------------------------------------------------------ flat pieces
def quad(m, wf, s0, s1, z0, z1, out, mat, back=False):
    if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
        return
    m.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, mul(wf.n3(), -1.0) if back else wf.n3())


def level(m, wf, s0, s1, o0, o1, z, mat, up=True):
    """Horizontal strip between two depths (sill, soffit)."""
    m.poly([wf.P(s0, z, o0), wf.P(s1, z, o0), wf.P(s1, z, o1), wf.P(s0, z, o1)], mat, (0, 0, 1 if up else -1))


def cheek(m, wf, s, o0, o1, z0, z1, mat, right=True):
    """Vertical strip across the wall (jamb). right=True faces along +s."""
    m.poly([wf.P(s, z0, o0), wf.P(s, z0, o1), wf.P(s, z1, o1), wf.P(s, z1, o0)], mat, mul(wf.d3(), 1.0 if right else -1.0))


def pane(c, wf, s0, s1, z0, z1, out, kind, m=None, both=False):
    """Glass. LOD 1 paints it opaque into the building mesh."""
    if c.lod == 0:
        quad(m or c.g, wf, s0, s1, z0, z1, out, kind)
        if both:
            quad(m or c.g, wf, s0, s1, z0, z1, out - 0.012, kind, back=True)
    else:
        quad(c.m, wf, s0, s1, z0, z1, out, FAR[kind])


def striped(c, wf, s0, s1, z0, z1, lines, half, kind, frame, out=0.0, top=None):
    """Far model: glass and its horizontal bars side by side in one plane (bars on top would flicker from afar).
    top(s): sloping upper edge, straight from s0 to s1."""
    t0, t1 = (top(s0), top(s1)) if top else (z1, z1)
    cuts = [z0]
    for z in sorted(lines):
        if cuts[-1] + 0.05 < z - half and z + half < max(t0, t1) - 0.05:
            cuts += [z - half, z + half]
    cuts.append(max(t0, t1))
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        pts = [(s0, a), (s1, a), (s1, b), (s0, b)]
        if min(t0, t1) < b:                                     # cut by the sloping edge
            h = lambda s: t0 + (t1 - t0) * (s - s0) / (s1 - s0)
            out_, n = [], len(pts)
            for j in range(n):
                p, q = pts[j], pts[(j + 1) % n]
                dp, dq = h(p[0]) - p[1], h(q[0]) - q[1]
                if dp >= -1e-9:
                    out_.append(p)
                if dp * dq < -1e-12:
                    f = dp / (dp - dq)
                    out_.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
            pts = [p for j, p in enumerate(out_) if math.dist(p, out_[j - 1]) > 1e-4]
        if len(pts) >= 3:
            c.m.poly([wf.P(s, z, out) for s, z in pts], frame if i % 2 else FAR[kind], wf.n3())


def bar_v(m, wf, s, w, o0, o1, z0, z1, mat, skip="KTB"):
    m.wbox(wf, s - w / 2, s + w / 2, o0, o1, z0, z1, mat, skip=skip)


def bar_h(m, wf, s0, s1, z, h, o0, o1, mat, skip="KLR"):
    m.wbox(wf, s0, s1, o0, o1, z - h / 2, z + h / 2, mat, skip=skip)


def wall(m, wf, s0, s1, z0, z1, holes=(), mat="precast", out=0.0):
    """Wall panel with rectangular holes [(s0, s1, z0, z1)], cut into as few quads as a column sweep gives."""
    xs = sorted({round(x, 5) for x in [s0, s1] + [min(max(e, s0), s1) for h in holes for e in h[:2]]})
    cols = []
    for a, b in zip(xs, xs[1:]):
        if b - a < 1e-4:
            continue
        mid, free = (a + b) / 2, [(z0, z1)]
        for ha, hb, za, zb in holes:
            if ha < mid < hb:
                nxt = []
                for p, q in free:
                    if zb <= p + 1e-5 or za >= q - 1e-5:
                        nxt.append((p, q))
                        continue
                    if za - p > 1e-4:
                        nxt.append((p, za))
                    if q - zb > 1e-4:
                        nxt.append((zb, q))
                free = nxt
        cols.append([a, b, {(round(p, 5), round(q, 5)) for p, q in free}])
    for i, (a, b, free) in enumerate(cols):
        for iv in sorted(free):
            end, j = b, i + 1
            while j < len(cols) and iv in cols[j][2]:
                cols[j][2].discard(iv)
                end = cols[j][1]
                j += 1
            quad(m, wf, a, end, iv[0], iv[1], out, mat)


PROUD = 0.012          # how far flat lines stand in front of what they are drawn on; less flickers in the game's depth buffer


def band(m, wf, s0, s1, z0, z1, mat="metal", out=0.03, step=None, ends=True):
    """Flat metal course, with a joint every `step` meters."""
    m.wall_band(wf, s0, s1, z0, z1, mat, out=out, ends=ends)
    if step and m.lod == 0:
        n = max(1, int(round((s1 - s0) / step)))
        for i in range(1, n):
            s = s0 + (s1 - s0) * i / n
            quad(m, wf, s - 0.008, s + 0.008, z0 + 0.01, z1 - 0.01, out + PROUD, "joint")


def offset_path(pts, d, closed=False, end0=None, end1=None):
    """Mitred parallel of a polyline at distance d to its right (outside). end0/end1: (p, q) line that cuts the ends."""
    n = len(pts)
    segs = []
    for i in range(n if closed else n - 1):
        a, b = pts[i], pts[(i + 1) % n]
        t = P.unit(a, b)
        segs.append(((a[0] + t[1] * d, a[1] - t[0] * d), (b[0] + t[1] * d, b[1] - t[0] * d)))

    def meet(s, r):
        (x1, y1), (x2, y2) = s
        (x3, y3), (x4, y4) = r
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-9:
            return x2, y2
        p, q = x1 * y2 - y1 * x2, x3 * y4 - y3 * x4
        return (p * (x3 - x4) - (x1 - x2) * q) / den, (p * (y3 - y4) - (y1 - y2) * q) / den

    out = []
    for i in range(n):
        if closed or 0 < i < n - 1:
            out.append(meet(segs[i - 1], segs[i % len(segs)]))
        elif i == 0:
            out.append(meet(segs[0], end0) if end0 else segs[0][0])
        else:
            out.append(meet(segs[-1], end1) if end1 else segs[-1][1])
    return out


def sweep(m, path, profile, mats, closed=False, end0=None, end1=None, caps=True):
    """Run a profile [(out, z), ...] along a plan polyline with mitred corners. mats: one name or one per profile edge.
    The profile goes from its lower outside edge up and over (outside on the right of travel)."""
    rails = [[(q[0], q[1], z) for q in offset_path(path, o, closed, end0, end1)] for o, z in profile]
    n = len(path)
    for k in range(len(profile) - 1):
        mat = mats if isinstance(mats, str) else mats[k]
        if mat is None:
            continue
        do, dz = profile[k + 1][0] - profile[k][0], profile[k + 1][1] - profile[k][1]
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            t = P.unit(path[i], path[j])
            hint = (t[1] * dz, -t[0] * dz, -do)
            m.poly([rails[k][i], rails[k][j], rails[k + 1][j], rails[k + 1][i]], mat, hint)
    if caps and not closed:
        mat = mats if isinstance(mats, str) else next(x for x in mats if x)
        t0, t1 = P.unit(path[0], path[1]), P.unit(path[-2], path[-1])
        m.poly([r[0] for r in rails], mat, (-t0[0], -t0[1], 0))
        m.poly([r[-1] for r in rails], mat, (t1[0], t1[1], 0))


def coping(m, path, top, roof, lip=0.10, thick=None, closed=False, mat="coping"):
    """Thin projecting cap of a parapet and the parapet's inner face down to the roof."""
    t = P.PARAPET_T if thick is None else thick
    h = P.COPING_H
    sweep(m, path, [(0.0, top - h), (lip, top - h), (lip, top), (-t, top), (-t, roof)], [mat, mat, mat, "soffit"], closed, caps=False)


# ------------------------------------------------------------------------------------------- the slab window
def runs_of(n, deep):
    out, i = [], 0
    for a, b in sorted(deep):
        if a > i:
            out.append((i, a, False))
        out.append((a, b, True))
        i = b
    if i < n:
        out.append((i, n, False))
    return out


LOWER_SET, CLERE_SET, BAND_OUT = 0.07, 0.45, 0.03


def group_holes(f, s0, s1, n, deep):
    w = (s1 - s0) / n
    return [(s0 + a * w, s0 + b * w, f + (P.DEEP if d else P.SHALLOW), f + P.HEAD) for a, b, d in runs_of(n, deep)]


def window_group(c, wf, k, s0, s1, n, pier, shade, deep):
    """One storey of the building's signature window: a stepped glass strip, a metal band with a louvred sunshade,
    and a recessed clerestory above it."""
    m, f, w = c.m, P.FLOOR[k], (s1 - s0) / n
    b0, b1, hd = f + P.BAND0, f + P.BAND1, f + P.HEAD
    runs = runs_of(n, deep)
    clere = [(s0, s1)] if not pier else [(s0, pier[0]), (pier[1], s1)]
    c.front("slot window", wf, s0, s1, f + P.SHALLOW, hd, k)
    if c.lod:
        for a, b, d in runs:
            pane(c, wf, s0 + a * w, s0 + b * w, f + (P.DEEP if d else P.SHALLOW), b0, 0.0, "g_slab")
        quad(m, wf, s0, s1, b0, b1, 0.0, "metal")
        for a, b in clere:
            pane(c, wf, a, b, b1, hd, 0.0, "g_clere")
        if pier:
            quad(m, wf, pier[0], pier[1], b1, hd, 0.0, "metal")
        if shade > 0:
            m.wbox(wf, s0 - 0.1, s1 + 0.1, 0.0, shade, f + P.SHADE_Z - 0.08, f + P.SHADE_Z, "metal", skip="K")
        return
    d1, d2, bo = -LOWER_SET, -CLERE_SET, BAND_OUT
    sill = [f + (P.DEEP if d else P.SHALLOW) for a, b, d in runs]
    for (a, b, d), z in zip(runs, sill):
        x0, x1 = s0 + a * w, s0 + b * w
        pane(c, wf, x0, x1, z, b0, d1, "g_slab")
        level(m, wf, x0, x1, 0.0, d1, z, "plain")
        m.wbox(wf, x0, x1, d1, d1 + 0.05, z, z + 0.05, "trim", skip="KBLR")
    for i in range(1, len(runs)):
        x, lo, hi = s0 + runs[i][0] * w, min(sill[i - 1], sill[i]), max(sill[i - 1], sill[i])
        cheek(m, wf, x, 0.0, d1, lo, hi, "plain", right=sill[i] < sill[i - 1])
        sg = 0.05 if sill[i] < sill[i - 1] else -0.05
        m.wbox(wf, min(x, x + sg), max(x, x + sg), d1, d1 + 0.05, lo + 0.05, hi + 0.05, "trim", skip="KB")
    cheek(m, wf, s0, 0.0, d1, sill[0], b0, "plain", True)
    cheek(m, wf, s1, 0.0, d1, sill[-1], b0, "plain", False)
    per = []
    for (a, b, d), z in zip(runs, sill):
        per += [z] * (b - a)
    for i in range(n + 1):
        z = min(per[max(0, i - 1)], per[min(n - 1, i)])
        x = min(max(s0 + i * w, s0 + 0.025), s1 - 0.025)
        bar_v(m, wf, x, 0.05, d1, d1 + 0.045, z + 0.05, b0, "trim" if i in (0, n) else "dark")
    # the band, its top running back as the sill of the clerestory
    quad(m, wf, s0, s1, b0, b1, bo, "metal")
    level(m, wf, s0, s1, bo, d1, b0, "metal", up=False)
    level(m, wf, s0, s1, bo, d2, b1, "metal")
    cheek(m, wf, s0, 0.0, bo, b0, b1, "metal", False)
    cheek(m, wf, s1, 0.0, bo, b0, b1, "metal", True)
    for i in range(1, n):
        quad(m, wf, s0 + i * w - 0.008, s0 + i * w + 0.008, b0, b1, bo + PROUD, "joint")
    for a, b in clere:
        pane(c, wf, a, b, b1, hd, d2, "g_clere")
        level(m, wf, a, b, 0.0, d2, hd, "soffit", up=False)
        quad(m, wf, a, b, hd - 0.05, hd, d2 + 0.015, "dark")
    cheek(m, wf, s0, 0.0, d2, b1, hd, "plain", True)
    cheek(m, wf, s1, 0.0, d2, b1, hd, "plain", False)
    for i in range(1, n):
        x = s0 + i * w
        if not pier or not pier[0] - 0.1 < x < pier[1] + 0.1:
            bar_v(m, wf, x, 0.045, d2, d2 + 0.05, b1, hd, "dark")
    if pier:
        m.wbox(wf, pier[0], pier[1], d2, bo, b1, hd, "metal", skip="KTB")
    if shade > 0:
        sunshade(m, wf, s0, s1, f + P.SHADE_Z, shade, n)


def sunshade(m, wf, s0, s1, z, p, n):
    """Louvred metal shelf: an outrigger at every window module, thin blades between, a front rail."""
    w = (s1 - s0) / n
    for i in range(n + 1):
        x = s0 + i * w
        a, b = x - 0.018, x + 0.018
        lo, hi = [(BAND_OUT, z - 0.13), (p - 0.03, z - 0.055), (p - 0.03, z), (BAND_OUT, z)], None
        for s, sg in ((a, -1.0), (b, 1.0)):
            m.poly([wf.P(s, q[1], q[0]) for q in lo], "metal", mul(wf.d3(), sg))
        m.poly([wf.P(a, lo[0][1], lo[0][0]), wf.P(b, lo[0][1], lo[0][0]), wf.P(b, lo[1][1], lo[1][0]), wf.P(a, lo[1][1], lo[1][0])],
               "metal", (0, 0, -1))
    k = max(3, int(round((p - 0.10) / 0.115)))
    for i in range(k):
        o = BAND_OUT + 0.05 + (p - 0.12 - BAND_OUT) * i / k
        m.poly([wf.P(s0, z - 0.012, o), wf.P(s1, z - 0.012, o), wf.P(s1, z - 0.034, o + 0.072), wf.P(s0, z - 0.034, o + 0.072)], "alu", (0, 0, 1))
        m.poly([wf.P(s0, z - 0.020, o), wf.P(s1, z - 0.020, o), wf.P(s1, z - 0.042, o + 0.072), wf.P(s0, z - 0.042, o + 0.072)], "alu", (0, 0, -1))
    m.wbox(wf, s0 - 0.04, s1 + 0.04, p - 0.035, p, z - 0.06, z + 0.006, "metal")


def small_window(c, wf, k, s0, s1, where):
    """Little square windows above (u) and below (l) the band."""
    f = P.FLOOR[k]
    rows = ([(f + P.BAND1, f + P.BAND1 + 0.70)] if "u" in where else []) + ([(f + P.SHALLOW, f + P.BAND0)] if "l" in where else [])
    for z0, z1 in rows:
        c.front("small window", wf, s0, s1, z0, z1, k)
        recess(c, wf, s0, s1, z0, z1, 0.14 if c.lod == 0 else 0.0, "g_clere")
    return [(s0, s1, a, b) for a, b in rows]


def recess(c, wf, s0, s1, z0, z1, d, kind, mat="plain"):
    """Plain window: four reveals and a pane."""
    pane(c, wf, s0, s1, z0, z1, -d, kind)
    if d <= 0:
        return
    m = c.m
    level(m, wf, s0, s1, 0.0, -d, z0, mat)
    level(m, wf, s0, s1, 0.0, -d, z1, mat, up=False)
    cheek(m, wf, s0, 0.0, -d, z0, z1, mat, True)
    cheek(m, wf, s1, 0.0, -d, z0, z1, mat, False)


def ribbon(c, wf, s0, s1, open0=False, open1=False, z0=None, z1=None, step=1.24, kind="g_ribbon"):
    """Floor 4: one sheet of glass, almost flush. open0/open1: the glass runs on around that corner."""
    z0, z1 = P.RIBBON0 if z0 is None else z0, P.RIBBON1 if z1 is None else z1
    m = c.m
    c.front("ribbon window", wf, s0, s1, z0, z1, 4)
    if c.lod:
        pane(c, wf, s0, s1, z0, z1, 0.0, kind)
        return
    d = 0.03
    pane(c, wf, s0, s1, z0, z1, -d, kind)
    level(m, wf, s0, s1, 0.02, -d, z0, "trim")
    level(m, wf, s0, s1, 0.02, -d, z1, "trim", up=False)
    for z in (z0 - 0.03, z1 + 0.03):
        bar_h(m, wf, s0, s1, z, 0.06, 0.0, 0.02, "trim")
    for s, o in ((s0, open0), (s1, open1)):
        if not o:
            bar_v(m, wf, s, 0.06, -d, 0.02, z0 - 0.06, z1 + 0.06, "trim", skip="KTB")
    n = max(1, int(round((s1 - s0) / step)))
    for i in range(0 if open0 else 1, n + (1 if open1 else 0)):
        bar_v(m, wf, min(max(s0 + (s1 - s0) * i / n, s0 + 0.02), s1 - 0.02), 0.04, -d, 0.015, z0, z1, "dark")


def slab_face(c, name, top, skip_below=(), ground=()):
    """A whole face of a tall slab from params.FACES. skip_below: [(s0, s1, z)] parts that start higher because a low
    block stands in front of them. ground: holes (s0, s1, z0, z1) in the ground storey."""
    F = P.FACES[name]
    wf = WF(F["p0"], F["p1"])
    m, L = c.m, wf.L
    m.o, m.panel = wf.P(F.get("phase", 0.0), 0)[:2], F.get("panel", PANEL)
    ks = [k for k in range(2, 9) if P.FLOOR[k] > F["bottom"] - 1.2]
    if F["bottom"] < 0:
        holes = list(ground) + [(a, b, WALL_LO, z) for a, b, z in skip_below]
        wall(m, wf, 0, L, WALL_LO, P.FLOOR[2], holes)
    for k in ks:
        f = P.FLOOR[k]
        za = min(f, F["bottom"]) if k == ks[0] and F["bottom"] > 0 else f
        zb = top if k == 8 else P.FLOOR[k + 1]
        holes = [(a, b, za, z) for a, b, z in skip_below if z > za]
        table = F["groups"] if k > 4 or "low_groups" not in F else F["low_groups"]
        if k in F["floors"]:
            for g, (s0, s1, n, pier, shade) in table.items():
                deep = F["deep"].get((k, g), [])
                if any(a <= s0 and s1 <= b and z >= zb - 0.5 for a, b, z in skip_below):
                    continue
                holes += group_holes(f, s0, s1, n, deep)
                window_group(c, wf, k, s0, s1, n, pier, shade, deep)
            for s0, s1 in F["band"] if k > 4 or "low_band" not in F else F["low_band"]:
                for a, b in cut(s0, s1, [g[:2] for g in table.values()]):
                    band(m, wf, a, b, f + P.BAND0, f + P.BAND1, step=1.24)
        elif k == 4:
            for s0, s1 in F["ribbon"]:
                holes.append((s0, s1, P.RIBBON0, P.RIBBON1))
                ribbon(c, wf, s0, s1, open0=s0 < 0.01, open1=s1 > L - 0.01)
            for s0, s1 in F.get("band4", ()):
                band(m, wf, s0, s1, f + P.BAND0, f + P.BAND1, step=1.24)
        for s0, s1, where in F.get("small", ()):
            if not any(a <= s0 and s1 <= b and z >= zb - 0.5 for a, b, z in skip_below):
                holes += small_window(c, wf, k, s0, s1, where)
        wall(m, wf, 0, L, za, zb, holes)
    return wf


WALL_LO = P.WALL_BOTTOM


def cut(s0, s1, blocks):
    """[s0, s1] minus the given ranges."""
    out, a = [], s0
    for b0, b1 in sorted(blocks):
        if b1 <= a or b0 >= s1:
            continue
        if b0 - a > 0.02:
            out.append((a, b0))
        a = max(a, b1)
    if s1 - a > 0.02:
        out.append((a, s1))
    return out


# --------------------------------------------------------------------------------------- punched windows
def punched(c, wf, k, s0, w, kind, z0=None, z1=None):
    """Window of the low blocks: cream bars divide narrow ones in two, wide ones in three (floor 4) or four."""
    f = P.FLOOR[k]
    z0, z1 = f + P.PUNCH_SILL if z0 is None else z0, f + P.PUNCH_HEAD if z1 is None else z1
    b0, b1 = z0 + (P.PUNCH_BAR0 - P.PUNCH_SILL), z0 + (P.PUNCH_BAR1 - P.PUNCH_SILL)
    s1, m, d = s0 + w, c.m, (0.24 if c.lod == 0 else 0.0)
    c.front("punched window", wf, s0, s1, z0, z1, k)
    mid = (s0 + s1) / 2
    post = P.WIDE_PIER / 2
    if c.lod:
        for a, b, ya, yb in (((s0, s1, z0, b0), (s0, s1, b1, z1)) if kind != "wide" else
                             ((s0, mid - post, z0, b0), (mid + post, s1, z0, b0)) + (((s0, s1, b1, z1),) if k == 4 else ((s0, mid - post, b1, z1), (mid + post, s1, b1, z1)))):
            pane(c, wf, a, b, ya, yb, 0.0, "g_slab")
        quad(m, wf, s0, s1, b0, b1, 0.0, "plain")
        if kind == "wide":
            quad(m, wf, mid - post, mid + post, z0, b0, 0.0, "plain")
            if k != 4:
                quad(m, wf, mid - post, mid + post, b1, z1, 0.0, "plain")
        return (s0, s1, z0, z1)
    recess(c, wf, s0, s1, z0, z1, d, "g_slab")
    o0, o1 = -d, -0.05
    m.wbox(wf, s0, s1, o0, o1, b0, b1, "plain", skip="KLR")
    if kind == "wide":
        m.wbox(wf, mid - post, mid + post, o0, o1, z0, b0, "plain", skip="KTB")
        if k != 4:
            m.wbox(wf, mid - post, mid + post, o0, o1, b1, z1, "plain", skip="KTB")
    # dark frames around each pane
    cols = [(s0, mid - post), (mid + post, s1)] if kind == "wide" else [(s0, s1)]
    lights = [(a, b, z0, b0) for a, b in cols] + [(a, b, b1, z1) for a, b in (cols if k != 4 else [(s0, s1)])]
    for a, b, y0, y1 in lights:
        t, o = 0.045, -d + 0.02
        quad(m, wf, a, b, y0, y0 + t, o, "dark")
        quad(m, wf, a, b, y1 - t, y1, o, "dark")
        quad(m, wf, a, a + t, y0 + t, y1 - t, o, "dark")
        quad(m, wf, b - t, b, y0 + t, y1 - t, o, "dark")
    return (s0, s1, z0, z1)


def low_face(c, name, z_lo, top, keep=None):
    """A face of a 4-storey block with its two sizes of window, from z_lo up. keep(s0, s1): draw this window?"""
    F = P.LOW_WINDOWS[name]
    wf = WF(F["p0"], F["p1"])
    m = c.m
    m.o, m.panel = wf.P(F.get("phase", 0.0), 0)[:2], F.get("panel", PANEL)
    wins = [(s, P.NARROW, "narrow") for s in F["narrow"]] + [(s, P.WIDE, "wide") for s in F["wide"]]
    wins = [w for w in wins if w[0] + w[1] < wf.L - 0.1 and (keep is None or keep(w[0], w[0] + w[1]))]
    levels = [z for z in (P.FLOOR[2], P.FLOOR[3], P.FLOOR[4]) if z > z_lo + 0.3]
    edges = [z_lo] + levels + [top]
    for za, zb in zip(edges, edges[1:]):
        k = {P.FLOOR[2]: 2, P.FLOOR[3]: 3, P.FLOOR[4]: 4}.get(za, 1)
        holes = []
        if k in F["floors"]:
            holes = [punched(c, wf, k, s, w, kind) for s, w, kind in wins]
        elif za == z_lo and za < P.FLOOR[3] and zb == P.FLOOR[3] and 2 in F["floors"]:
            holes = [punched(c, wf, 2, s, w, kind) for s, w, kind in wins]
        if k == 1 and F.get("tall") and zb == P.FLOOR[2]:
            for s, w, kind in wins:
                if kind == "narrow":
                    c.front("slender window", wf, s, s + w, P.TALL_SILL, P.TALL_HEAD, 1)
                    recess(c, wf, s, s + w, P.TALL_SILL, P.TALL_HEAD, 0.24 if c.lod == 0 else 0.0, "g_slab")
                    holes.append((s, s + w, P.TALL_SILL, P.TALL_HEAD))
                    if c.lod == 0:
                        bar_h(m, wf, s, s + w, 2.9, 0.06, -0.24, -0.18, "dark")
        wall(m, wf, 0, wf.L, za, zb, holes)
    return wf


# ------------------------------------------------------------------------------------------ curtain walls
def floor_lines(z0, z1, extra=2):
    """Heights of the horizontal mullions between z0 and z1."""
    f = [P.FLOOR[k] for k in range(2, 9)]
    f = [f[0] - 4.4] + f + [f[-1] + 4.4 * (i + 1) for i in range(extra)]
    return [a + d for a in f for d in P.CURTAIN_LINES if z0 + 0.15 < a + d < z1 - 0.15]


def curtain(c, wf, s0, s1, z0, z1, step=1.25, kind="g_curt", lines=None, ztop=None, set_back=0.0, name=None, m=None, g=None,
            frame="trim", vert="dark", light=False, floor=None):
    """Glazed wall: thin dark uprights, light horizontal rails. ztop(s): sloping head. light=True: few bars (seen from
    the air only)."""
    m = m or c.m
    top = ztop or (lambda s: z1)
    zmax = max(top(s0), top(s1))
    lines = floor_lines(z0, zmax) if lines is None else lines
    c.front("curtain wall", wf, s0, s1, z0, round(min(top(s0), top(s1)), 3), floor, name)
    o = -set_back
    if c.lod == 0:
        (g or c.g).poly([wf.P(s0, z0, o), wf.P(s1, z0, o), wf.P(s1, top(s1), o), wf.P(s0, top(s0), o)], kind, wf.n3())
    else:
        striped(c, wf, s0, s1, z0, z1, [] if light else lines, 0.05, kind, frame, o, top)
        return
    n = max(1, int(round((s1 - s0) / step)))
    if not light:
        for i in range(1, n):
            s = s0 + (s1 - s0) * i / n
            bar_v(m, wf, s, 0.045, o, o + 0.045, z0, top(s), vert)
    slope = (top(s1) - top(s0)) / (s1 - s0)

    def span(z):
        """Part of the rail below the head."""
        if z <= min(top(s0), top(s1)):
            return s0, s1
        x = s0 + (z - top(s0)) / slope
        return (s0, x) if slope < 0 else (x, s1)

    for z in lines:
        a, b = span(z)
        if b - a > 0.2:
            bar_h(m, wf, a, b, z, 0.075, o, o + 0.085, frame)
    for s in (s0 + 0.045, s1 - 0.045):
        bar_v(m, wf, s, 0.09, o, o + 0.075, z0, top(min(max(s, s0), s1)), frame)
    bar_h(m, wf, s0, s1, z0 + 0.045, 0.09, o, o + 0.08, frame)
