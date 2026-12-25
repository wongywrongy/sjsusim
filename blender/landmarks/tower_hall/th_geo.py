"""Tower Hall geometry helpers that are not general enough for blender/lib. No bpy: importable in plain Python."""
import math

from lib import geo

import th_tex


def swatches(m, names, atlas="trim"):
    """Faces whose material is one of `names` (flat colours) are moved onto the atlas material and get the UV of
    their colour swatch, so they share one draw call. `names`: {material name: swatch name}."""
    target = m.slot(atlas)
    by_slot = {m.slot(k): th_tex.swatch_uv(v) for k, v in names.items() if k in m._slot}
    for fi in range(len(m.faces)):
        uv = by_slot.get(m.fmat[fi])
        if uv is None:
            continue
        if m.fmat[fi] == target and m.fuv[fi] is not None:
            continue                     # a face of the atlas material with its own UVs: a patterned strip
        m.fmat[fi] = target
        m.fuv[fi] = [uv] * len(m.faces[fi])
    # drop the now unused slots so that to_object() does not ask for their materials
    used = sorted({s for s in m.fmat})
    remap = {s: i for i, s in enumerate(used)}
    m.mats = [m.mats[s] for s in used]
    m._slot = {name: i for i, name in enumerate(m.mats)}
    m.fmat = [remap[s] for s in m.fmat]


def rename_material(m, old, new):
    """Give every face of material `old` the material `new` (keeps its UVs)."""
    if old not in m._slot:
        return
    a, b = m.slot(old), m.slot(new)
    m.fmat = [b if s == a else s for s in m.fmat]


def strip_v(strip, pad=0.0015):
    """(v_bottom, v_top) of an atlas strip."""
    return 1.0 - (strip + 1) / th_tex.STRIPS + pad, 1.0 - strip / th_tex.STRIPS - pad


def band_quad(m, pts, strip, length, height, mat="trim", n=None, phase=0.0, vertical=False):
    """One quad textured from an atlas strip. pts = 4 corners: bottom start, bottom end, top end, top start of
    the band's run. `length` and `height` are its real size in meters (the strip is 8 times as long as high).
    vertical=True: the band runs up the quad instead (start = bottom edge), for tall narrow panels."""
    vb, vt = strip_v(strip)
    per = th_tex.STRIPS * height
    u0, u1 = phase / per, (phase + length) / per
    if vertical:
        uv = [(u0, vt), (u0, vb), (u1, vb), (u1, vt)]
    else:
        uv = [(u0, vb), (u1, vb), (u1, vt), (u0, vt)]
    m.poly(pts, mat, n, uv=uv)


def wall_strip(m, wf, s0, s1, z0, z1, strip, out=0.03, phase=0.0, vertical=False, mat="trim"):
    """A flat atlas-strip panel on a wall (no edge faces). vertical=True: the strip runs up the panel."""
    pts = [wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)]
    if vertical:
        band_quad(m, pts, strip, z1 - z0, s1 - s0, mat, wf.n3(), phase, True)
    else:
        band_quad(m, pts, strip, s1 - s0, z1 - z0, mat, wf.n3(), phase)


def hexa(m, lo4, hi4, mat, skip="", top=None, bottom=None):
    """A box between two quads: lo4 = 4 bottom corners counter-clockwise seen from above, hi4 the 4 corners above
    them. skip: side indices as digits ("0" = side from corner 0 to 1 ...), "T", "B"."""
    c = [sum(p[i] for p in lo4 + hi4) / 8.0 for i in range(3)]
    for i in range(4):
        if str(i) in skip:
            continue
        j = (i + 1) % 4
        q = [lo4[i], lo4[j], hi4[j], hi4[i]]
        mid = [sum(p[k] for p in q) / 4.0 for k in range(3)]
        m.poly(q, mat, geo.sub(mid, c))
    if "T" not in skip:
        mid = [sum(p[k] for p in hi4) / 4.0 for k in range(3)]
        m.poly(hi4, top or mat, geo.sub(mid, c))
    if "B" not in skip:
        mid = [sum(p[k] for p in lo4) / 4.0 for k in range(3)]
        m.poly(lo4[::-1], bottom or mat, geo.sub(mid, c))


def rake_box(m, wf, s0, z0, s1, z1, o0, o1, thick, mat, drop=0.0):
    """A straight coping on a wall plane following a rake from (s0, z0) to (s1, z1): `thick` high (vertically),
    from o0 to o1 across the wall. drop: lower both ends by this much first."""
    a0, a1 = wf.P(s0, z0 - drop, o0), wf.P(s0, z0 - drop, o1)
    b0, b1 = wf.P(s1, z1 - drop, o0), wf.P(s1, z1 - drop, o1)
    up = (0.0, 0.0, thick)
    lo = [a0, a1, b1, b0]
    hexa(m, lo, [geo.add(p, up) for p in lo], mat)


def soffit(m, p0, p1, z, slope, depth, mat="wood", drop=0.10, fascia=0.16, fascia_mat=None):
    """Underside of an overhanging eave whose edge runs p0 -> p1 (same convention as Mesh.roof: the roof rises
    to the left). A plane `drop` under the tile bed from the eave back `depth` meters in plan, plus a fascia
    board along the eave edge."""
    du, dv = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(du, dv)
    al = (du / L, dv / L)
    up = (-al[1], al[0])

    def P(a, b, dz=0.0):
        return (p0[0] + al[0] * a + up[0] * b, p0[1] + al[1] * a + up[1] * b, z + slope * b + dz)

    m.poly([P(0, 0, -drop), P(0, depth, -drop), P(L, depth, -drop), P(L, 0, -drop)], mat, (0, 0, -1))
    fm = fascia_mat or mat
    m.poly([P(0, 0, -drop - fascia * 0.4), P(L, 0, -drop - fascia * 0.4), P(L, 0, 0.02), P(0, 0, 0.02)], fm,
           (-up[0], -up[1], 0.0))


def brackets(m, wf, positions, z_top, depth, height, width=0.14, mat="wood"):
    """Timber eave brackets on a wall: a sloping strut with its beam, one per position along the wall."""
    if m.lod > 0:
        return
    for s in positions:
        prof = [(0.0, z_top - height), (0.10, z_top - height), (depth, z_top - 0.16), (depth, z_top), (0.0, z_top)]
        m.wprofile(wf, prof, s - width / 2.0, s + width / 2.0, mat)


def gable_end(m, wf, s0, s1, z0, apex_s, apex_z, mat, zb=None):
    """A triangular (or five-sided, with zb = bottom of the rectangle below) wall panel on a wall frame."""
    pts = [wf.P(s0, z0), wf.P(s1, z0), wf.P(apex_s, apex_z)]
    if zb is not None and zb < z0:
        pts = [wf.P(s0, zb), wf.P(s1, zb), wf.P(s1, z0), wf.P(apex_s, apex_z), wf.P(s0, z0)]
    m.poly(pts, mat, wf.n3())


def disc(m, wf, s, z, r, out, mat, n=16):
    """A flat round medallion on a wall."""
    seg = n if m.lod == 0 else 8
    m.poly([wf.P(s + r * math.cos(geo.TAU * k / seg), z + r * math.sin(geo.TAU * k / seg), out) for k in range(seg)],
           mat, wf.n3())


def half_disc(m, wf, s, z, r, out, mat, uv_tex=None):
    """A semicircular tympanum on a wall, springing at height z."""
    seg = m.arc_seg
    pts = [wf.P(s + r * math.cos(math.pi * k / seg), z + r * math.sin(math.pi * k / seg), out) for k in range(seg + 1)]
    m.poly(pts, mat, wf.n3())


def spandrels(m, wf, c, spring, r, top, mat, out, half=None):
    """The two corner pieces between an arch of radius r (springing at `spring`, centre s = c) and the rectangle
    c +- half (default r) x spring..top around it."""
    half = r if half is None else half
    seg = max(2, m.arc_seg // 2)
    for sgn in (-1.0, 1.0):
        pts = [(c + sgn * half, spring)] if half > r + 1e-6 else []
        pts += [(c + sgn * r * math.cos(math.pi / 2 * k / seg), spring + r * math.sin(math.pi / 2 * k / seg))
                for k in range(seg + 1)]
        pts += [(c, top), (c + sgn * half, top)]
        m.poly([wf.P(s, z, out) for s, z in pts], mat, wf.n3())


def arch_step(m, wf, c, spring, r, o0, o1, mat, legs_to=None):
    """The inward-facing step between two arch orders: a band of radius r from out = o0 to out = o1."""
    seg = m.arc_seg
    for i in range(seg):
        t0, t1 = math.pi * i / seg, math.pi * (i + 1) / seg
        tm = (t0 + t1) / 2.0
        a = (c + r * math.cos(t0), spring + r * math.sin(t0))
        b = (c + r * math.cos(t1), spring + r * math.sin(t1))
        hint = geo.add(geo.mul(wf.d3(), -math.cos(tm)), (0.0, 0.0, -math.sin(tm)))
        m.poly([wf.P(a[0], a[1], o0), wf.P(b[0], b[1], o0), wf.P(b[0], b[1], o1), wf.P(a[0], a[1], o1)], mat, hint)
    if legs_to is not None and legs_to < spring - 1e-6:
        for sgn in (-1.0, 1.0):
            x = c + sgn * r
            m.poly([wf.P(x, legs_to, o0), wf.P(x, spring, o0), wf.P(x, spring, o1), wf.P(x, legs_to, o1)], mat,
                   geo.mul(wf.d3(), -sgn))


def hip_roof(m, u0, u1, v0, v1, z_eave, z_ridge, mat, tex, ridge_along="v", tiles=True):
    """A hipped tile roof over the rectangle u0..u1 x v0..v1 (eave line), with a short ridge along the longer side
    (or a pyramid when square). Returns nothing."""
    du, dv = u1 - u0, v1 - v0
    half = min(du, dv) / 2.0
    slope = (z_ridge - z_eave) / half
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        m.roof(a, b, z_eave, slope, half, mat, hi=[(0.0, 0.0), (half, half), (L - half, half), (L, 0.0)], tex=tex)
    cu, cv = (u0 + u1) / 2.0, (v0 + v1) / 2.0
    if du > dv:
        ends = [(u0 + half, cv), (u1 - half, cv)]
    else:
        ends = [(cu, v0 + half), (cu, v1 - half)]
    if tiles:
        zr = z_ridge + 0.03
        for i, c in enumerate(ring):
            e = min(ends, key=lambda q: math.hypot(q[0] - c[0], q[1] - c[1]))
            m.ridge_tiles((c[0], c[1], z_eave + 0.03), (e[0], e[1], zr), mat, r=0.10, tex=tex)
        if math.hypot(ends[1][0] - ends[0][0], ends[1][1] - ends[0][1]) > 0.2:
            m.ridge_tiles((ends[0][0], ends[0][1], zr), (ends[1][0], ends[1][1], zr), mat, r=0.10, tex=tex)
