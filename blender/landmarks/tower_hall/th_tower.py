"""Tower Hall: the tower. Grid frame (u, v, z); see build.py for every dimension (p = build.P())."""
import math

from lib import geo

import th_geo as tg
import th_tex as tx


def build(m, p):
    Wf = geo.WF((p.T_W, p.T_N), (p.T_W, p.T_S))     # west face, s runs north -> south
    Nf = geo.WF((p.T_E, p.T_N), (p.T_W, p.T_N))     # north face, s runs east -> west
    Sf = geo.WF((p.T_W, p.T_S), (p.T_E, p.T_S))     # south face, s runs west -> east
    Ef = geo.WF((p.T_E, p.T_S), (p.T_E, p.T_N))     # east face, s runs south -> north
    west_face(m, p, Wf)
    gable_face(m, p, Nf, True)
    gable_face(m, p, Sf, False)
    east_face(m, p, Ef)
    corner_masses(m, p)
    roof(m, p, Wf)


# ------------------------------------------------------------------------------------------------ piers
def pier(m, p, wf, s0, s1, out, out_up, tip, stripes=None):
    """One pier on a wall frame: lower block, horn console, rounded upper shaft and its flared cap."""
    zA = p.HORN_Z0
    zB = p.HORN_Z1 - 0.15
    m.wbox(wf, s0, s1, 0.0, out, p.PIER_Z0, zA, "stucco", skip="KBT")
    n = 6 if m.lod == 0 else 2
    curve = [(out + (tip - out) * (1.0 - math.cos(t * math.pi / 2.0)), zA + (zB - zA) * math.sin(t * math.pi / 2.0))
             for t in [k / n for k in range(n + 1)]]
    # the lower pier ends in a sloped shoulder; the horn is a thin scroll bracket on its axis
    sc = (s0 + s1) / 2.0
    m.wprofile(wf, [(0.0, zA), (out, zA), (out_up, p.HORN_Z1), (0.0, p.HORN_Z1)], s0, s1, "stucco")
    fin = 0.20
    m.wprofile(wf, [(0.0, zA - 0.25)] + [(o, z - 0.25 * (1.0 - (o - out) / (tip - out))) for o, z in curve] +
               [(tip, p.HORN_Z1 - 0.12), (out_up, p.HORN_Z1 - 0.02), (0.0, p.HORN_Z1 - 0.02)], sc - fin, sc + fin, "stucco")
    # upper shaft: narrower, with a rounded front
    w = (s1 - s0) * 0.80
    a = w / 2.0
    b = min(a, out_up * 0.85)
    base = out_up - b
    seg = 8 if m.lod == 0 else 2
    outline = [(sc - a, 0.0)] + [(sc - a * math.cos(math.pi * k / seg), base + b * math.sin(math.pi * k / seg))
                                 for k in range(seg + 1)] + [(sc + a, 0.0)]

    def ring(z, f=1.0, grow=0.0):
        pts = []
        for (s, o) in outline:
            pts.append(wf.P(sc + (s - sc) * f, z, o * f + grow))
        if geo.newell(pts)[2] < 0:
            pts = pts[::-1]
        return pts

    z_cap = p.PIN_Z - 0.30
    rings = [ring(p.HORN_Z1), ring(z_cap)]
    if m.lod == 0:
        rings += [ring(p.PIN_Z - 0.04, 1.28), ring(p.PIN_Z + 0.10, 1.28), ring(p.PIN_TOP - 0.06, 1.0), ring(p.PIN_TOP, 0.45)]
    else:
        rings += [ring(p.PIN_Z, 1.25), ring(p.PIN_TOP, 0.6)]
    m.loft(rings, "stucco", smooth=False, cap1="stucco")
    if stripes and m.lod == 0:
        z0, z1 = stripes
        h = (z1 - z0) / 5.0
        for k in (0, 2, 4):
            m.wall_band(wf, sc - a * 0.5, sc + a * 0.5, z0 + k * h, z0 + (k + 1) * h, "brick", out=0.02, base=out_up,
                        ends=False, top=False, bottom=False)


# -------------------------------------------------------------------------------------- base buttresses
def corner_masses(m, p):
    """The battered masses at the two west corners and the single buttresses at the east end of the north face."""
    cw = p.BUTT_CORNER
    bw, bn, bat = p.BUTT_OUT_W, p.BUTT_OUT_NS, p.BUTT_BATTER
    inner_u = p.T_W - bw + cw            # how far a corner mass reaches along the north / south face
    for north in (True, False):
        sgn = 1.0 if north else -1.0
        face_v = p.T_N if north else p.T_S
        inner_v = face_v + sgn * (bn - cw)       # how far it reaches along the west face

        def rect(ow, on, z):
            u0 = p.T_W - ow
            v_out = face_v + sgn * on
            lo_v, hi_v = min(inner_v, v_out), max(inner_v, v_out)
            return [(u0, lo_v, z), (inner_u, lo_v, z), (inner_u, hi_v, z), (u0, hi_v, z)]

        m.loft([rect(bw + bat, bn + bat, p.PLINTH_CAP), rect(bw, bn, p.BUTT_Z1),
                rect(p.WPIER_OUT, p.NPIER_OUT, p.PIER_Z0)], "stucco", cap1="stucco")
        plinth(m, p, rect(bw + bat + 0.05, bn + bat + 0.05, 0.0))
        # belt and hanging triangle on the west and on the north / south side of the mass
        zb0, zb1 = p.BELT

        def off(z, o_top):                       # projection of the battered face at height z, plus a hair
            t = (p.BUTT_Z1 - z) / (p.BUTT_Z1 - p.PLINTH_CAP)
            return o_top + bat * t + 0.025

        wfw = geo.WF((p.T_W, max(inner_v, face_v + sgn * bn)), (p.T_W, min(inner_v, face_v + sgn * bn)))
        belt(m, p, wfw, 0.0, wfw.L, lambda z: off(z, bw), zb0, zb1)
        if north:
            wfn = geo.WF((inner_u, face_v), (p.T_W - bw, face_v))
        else:
            wfn = geo.WF((p.T_W - bw, face_v), (inner_u, face_v))
        belt(m, p, wfn, 0.0, wfn.L, lambda z: off(z, bn), zb0, zb1)
    # east end of the north face (the south one is inside the building)
    u0, u1 = p.T_E - p.BUTT_E_W, p.T_E

    def rect_e(on, z):
        return [(u0, p.T_N, z), (u1, p.T_N, z), (u1, p.T_N + on, z), (u0, p.T_N + on, z)]

    m.loft([rect_e(bn + bat, p.PLINTH_CAP), rect_e(bn, p.BUTT_Z1), rect_e(p.NPIER_OUT, p.PIER_Z0)], "stucco", cap1="stucco")
    plinth(m, p, rect_e(bn + bat + 0.05, 0.0))
    wfe = geo.WF((u1, p.T_N), (u0, p.T_N))
    belt(m, p, wfe, 0.0, wfe.L, lambda z: p.BUTT_OUT_NS + bat * (p.BUTT_Z1 - z) / (p.BUTT_Z1 - p.PLINTH_CAP) + 0.025,
         p.BELT[0], p.BELT[1], triangle=False)


def plinth(m, p, rect):
    """Brick plinth block with a tile course and a cream cap under a buttress. rect: 4 corners (u, v, _)."""
    us = [q[0] for q in rect]
    vs = [q[1] for q in rect]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    m.box(u0, u1, v0, v1, p.BOTTOM, p.PLINTH_Z, "brick", skip="TB")
    m.box(u0 - 0.04, u1 + 0.04, v0 - 0.04, v1 + 0.04, p.PLINTH_Z, p.PLINTH_CAP, "trim", skip="")
    if m.lod == 0:
        ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        z0, z1 = p.PLINTH_Z - 0.72, p.PLINTH_Z - 0.10
        for i in range(4):
            a, b = ring[i], ring[(i + 1) % 4]
            wf = geo.WF(a, b)
            if wf.L > 1.0:
                tg.wall_strip(m, wf, 0.12, wf.L - 0.12, z0, z1, tx.TILES, out=0.02)


def belt(m, p, wf, s0, s1, off, z0, z1, triangle=True):
    """The tile belt across a battered buttress face and the brick triangle hanging from it."""
    pts = [wf.P(s0, z0, off(z0)), wf.P(s1, z0, off(z0)), wf.P(s1, z1, off(z1)), wf.P(s0, z1, off(z1))]
    tg.band_quad(m, pts, tx.LATTICE, s1 - s0, z1 - z0, n=wf.n3())
    if triangle and m.lod == 0:
        c = (s0 + s1) / 2.0
        w = min(0.55, (s1 - s0) * 0.3)
        zt = p.BELT_TRI
        m.poly([wf.P(c - w, z0, off(z0)), wf.P(c, zt, off(zt)), wf.P(c + w, z0, off(z0))], "brick", wf.n3())


# -------------------------------------------------------------------------------------------- west face
def hood_front(p, s, c, half):
    """Height of the front edge of the eyebrow hood at wall coordinate s."""
    t = max(-1.0, min(1.0, (s - c) / half))
    return p.HOOD_END + (p.HOOD_CREST - p.HOOD_END) * math.cos(t * math.pi / 2.0)


def hood_depth(p, zf):
    """Plan distance from the hood's front edge back to where it meets the main roof."""
    return (zf - p.T_EAVE_W + p.T_SLOPE * p.HOOD_OUT) / (p.T_SLOPE - p.HOOD_RISE)


def west_face(m, p, wf):
    L = wf.L
    c = L / 2.0
    pw = p.WPIER_W
    b0, b1 = pw + 0.07, L - pw - 0.07                    # the bay between the corner masses
    zA = 4.90 + p.DZ
    slits = [c - p.BAY_PITCH, c, c + p.BAY_PITCH]
    w = p.BAY_SLIT_W
    # brick bay: two tiers of slit windows with tile panels between
    ops = [geo.Op(s, w, p.BAY_T1[0], p.BAY_T1[1], depth=0.30, bars=(1, 3), frame=0.05) for s in slits]
    m.wall(wf, p.BOTTOM, zA, "brick", ops, s0=b0, s1=b1, name="tower_w_low")
    ops = [geo.Op(s, w, p.BAY_T2[0], p.BAY_APEX, kind="pointed", rise=p.BAY_APEX - p.BAY_T2[1], depth=0.30,
                  bars=(1, 3), frame=0.05, reveal="brick") for s in slits]
    m.wall(wf, zA, p.HORN_Z1, "stucco", ops, s0=pw, s1=L - pw, name="tower_w_mid")
    edges = [b0] + [e for s in slits for e in (s - w / 2.0, s + w / 2.0)] + [b1]
    for i in range(0, len(edges), 2):
        m.wall_band(wf, edges[i], edges[i + 1], zA, p.BAY_T2[1], "brick", out=0.02, ends=False, bottom=False, top=False)
    for s in slits:
        tg.wall_strip(m, wf, s - w / 2.0, s + w / 2.0, p.BAY_PANEL[0], p.BAY_PANEL[1], tx.PANEL, out=0.035, vertical=True)
    m.wall_band(wf, b0, b1, p.PLINTH_Z, p.PLINTH_CAP, "trim", out=0.07, ends=False)
    if m.lod == 0:
        tg.wall_strip(m, wf, b0, b1, p.PLINTH_Z - 0.72, p.PLINTH_Z - 0.10, tx.TILES, out=0.02)
    # upper wall, full width, up to the underside of the eyebrow hood
    s0h, s1h = wf.s_of((p.T_W, p.HOOD_V1)), wf.s_of((p.T_W, p.HOOD_V0))
    ch, half = (s0h + s1h) / 2.0, (s1h - s0h) / 2.0

    def under(s):
        return hood_front(p, s, ch, half) + p.HOOD_RISE * p.HOOD_OUT - 0.17

    zr = p.T_EAVE_W + 0.45
    n = 12 if m.lod == 0 else 4
    hs = [s0h + (s1h - s0h) * k / n for k in range(n + 1)]
    top = [(0.0, zr), (s0h - 0.001, zr)] + [(s, under(s)) for s in hs] + [(s1h + 0.001, zr), (L, zr)]
    f0, f1 = c - 1.02, c + 1.02                         # the brick field around the twin windows

    def part_top(a, b):
        return [(a, geo.interp(top, a))] + [q for q in top if a < q[0] < b] + [(b, geo.interp(top, b))]

    m.wall(wf, p.HORN_Z1, zr, "stucco", s0=0.0, s1=f0, top=part_top(0.0, f0), name="tower_w_up_n")
    m.wall(wf, p.HORN_Z1, p.ORIEL_TOP, "stucco", s0=f0, s1=f1, name="tower_w_up_c0")
    ops = [geo.Op(c + sg * p.TWIN_OFF, p.TWIN_W, p.TWIN_SILL, p.TWIN_HEAD, kind="arch", depth=0.18, bars=(1, 3),
                  frame=0.045) for sg in (-1.0, 1.0)]
    m.wall(wf, p.ORIEL_TOP, zr, "brick", ops, s0=f0, s1=f1, top=part_top(f0, f1), name="tower_w_twin")
    m.wall(wf, p.HORN_Z1, zr, "stucco", s0=f1, s1=L, top=part_top(f1, L), name="tower_w_up_s")
    tg.disc(m, wf, c, (p.TWIN_HEAD + p.TYMP_TOP) / 2.0 + 0.05, 0.24, 0.02, "frame")
    if m.lod == 0:
        m.arch_ring(wf, c, p.TWIN_HEAD + 0.06, p.TYMP_TOP - p.TWIN_HEAD - 0.20, p.TYMP_TOP - p.TWIN_HEAD - 0.06, "trim",
                    out=0.03, strip=tx.SOLDIER, strips=tx.STRIPS)
    for a, b in ((pw, f0), (f1, L - pw)):
        m.strip_band(wf, a, b, p.ULAT[0], p.ULAT[1], "trim", tx.LATTICE, out=0.03, strips=tx.STRIPS)
    for a, b in ((pw, c - p.ORIEL_W / 2.0), (c + p.ORIEL_W / 2.0, L - pw)):
        m.strip_band(wf, a, b, p.ODIA[0], p.ODIA[1], "trim", tx.DIAMONDS, out=0.03, strips=tx.STRIPS, phase=a + 0.1)
    pier(m, p, wf, 0.0, pw, p.WPIER_OUT, p.WPIER_UP, p.WHORN_OUT, stripes=p.ULAT)
    pier(m, p, wf, L - pw, L, p.WPIER_OUT, p.WPIER_UP, p.WHORN_OUT, stripes=p.ULAT)
    oriel(m, p, wf, c)
    hood(m, p, wf, s0h, s1h)


def oriel(m, p, wf, c):
    W, F, O = p.ORIEL_W, p.ORIEL_FRONT, p.ORIEL_OUT
    cant = (W - F) / 2.0
    outline = [(c - W / 2, 0.0), (c - W / 2, O - cant), (c - F / 2, O), (c + F / 2, O), (c + W / 2, O - cant), (c + W / 2, 0.0)]

    def ring(f=1.0, grow=0.0):
        pts = [wf.P(c + (s - c) * f, 0.0, o * f)[:2] for s, o in outline]
        if geo.newell([(q[0], q[1], 0.0) for q in pts])[2] < 0:
            pts = pts[::-1]
        return pts

    z0, z1 = p.ORIEL_Z0, p.ORIEL_TOP
    m.prism(ring(), z0, z1, "trim", top="trim", bottom="trim")
    m.prism(ring(1.03), z1 - 0.14, z1 + 0.03, "trim", top="trim", bottom="trim")       # rail
    m.prism(ring(1.03), z0 - 0.02, z0 + 0.14, "trim", top="trim", bottom="trim")       # base moulding
    steps = [(0.84, 0.36), (0.66, 0.36), (0.46, 0.38), (0.26, 0.45)] if m.lod == 0 else [(0.7, 0.75), (0.35, 0.80)]
    zt = z0 - 0.02
    total = sum(h for _, h in steps)
    k = (zt - p.ORIEL_FOOT) / total
    for f, h in steps:
        zb = zt - h * k
        m.prism(ring(f), zb, zt, "trim", bottom="trim")
        zt = zb
    # tile panels: lattice on the front, a white diamond on each canted side
    pz0, pz1 = z0 + 0.22, z1 - 0.22
    tg.wall_strip(m, wf, c - F / 2 + 0.12, c + F / 2 - 0.12, pz0, pz1, tx.LATTICE, out=O + 0.02)
    for sg in (-1.0, 1.0):
        a = (c + sg * (W / 2), O - cant)
        b = (c + sg * (F / 2), O)
        pa, pb = wf.P(a[0], 0.0, a[1]), wf.P(b[0], 0.0, b[1])
        cw = geo.WF(pa[:2], pb[:2]) if sg < 0 else geo.WF(pb[:2], pa[:2])
        m.poly([cw.P(0.06, pz0, 0.02), cw.P(cw.L - 0.06, pz0, 0.02), cw.P(cw.L - 0.06, pz1, 0.02), cw.P(0.06, pz1, 0.02)],
               "brick", cw.n3())
        zc, hw, hh = (pz0 + pz1) / 2.0, (cw.L - 0.12) * 0.36, (pz1 - pz0) * 0.36
        m.poly([cw.P(cw.L / 2 - hw, zc, 0.035), cw.P(cw.L / 2, zc - hh, 0.035), cw.P(cw.L / 2 + hw, zc, 0.035),
                cw.P(cw.L / 2, zc + hh, 0.035)], "frame", cw.n3())


def hood(m, p, wf, s0h, s1h):
    """The eyebrow dormer hood: a tile surface whose front edge is a flat arch, running back into the main roof."""
    ch, half = (s0h + s1h) / 2.0, (s1h - s0h) / 2.0
    pitch, amp = p.TILE_PITCH, 0.055
    wavy = m.lod == 0
    tex = p.ROOF_TEX
    k = math.sqrt(1.0 + p.HOOD_RISE ** 2)
    if wavy:
        cols = int(math.ceil((s1h - s0h) / pitch))
        samples = []
        for cidx in range(cols + 1):
            for j in range(4):
                s = s0h + (cidx + j / 4.0) * pitch
                if s < s1h - 1e-6:
                    samples.append((s, j == 0))
        samples.append((s1h, True))
    else:
        samples = [(s0h + (s1h - s0h) * i / 6.0, True) for i in range(7)]
    key = m.island()
    ekey = m.island()
    prev = None
    for s, valley in samples:
        zf = hood_front(p, s, ch, half)
        d = hood_depth(p, zf)
        wv = amp * abs(math.sin(math.pi * (s - s0h) / pitch)) if wavy else 0.0
        F = wf.P(s, zf + wv, p.HOOD_OUT)
        Bk = wf.P(s, zf + p.HOOD_RISE * d + wv, p.HOOD_OUT - d)
        cur = {"s": s, "d": d, "F": F, "w": wv, "zf": zf}
        cur["L"] = (m.vert(F), m.vert(Bk))
        cur["R"] = (m.vert(F), m.vert(Bk)) if (valley or not wavy) else cur["L"]
        if prev is not None:
            A, Bv = prev["R"], cur["L"]
            # counter-clockwise seen from above: wf runs north -> south with the outside (west) on the right
            idx = [A[0], Bv[0], Bv[1], A[1]]
            xy = [(prev["s"], 0.0), (s, 0.0), (s, d * k), (prev["s"], prev["d"] * k)]
            pts = [m.verts[i] for i in idx]
            if geo.newell(pts)[2] < 0:
                idx, xy = idx[::-1], xy[::-1]
            m.face(idx, "roof", wavy, [(x / tex[0], y / tex[1]) for x, y in xy], (key, xy))
            if wavy:
                q = [wf.P(prev["s"], prev["zf"] + prev["w"], p.HOOD_OUT), wf.P(prev["s"], prev["zf"] - 0.07, p.HOOD_OUT),
                     wf.P(s, zf - 0.07, p.HOOD_OUT), wf.P(s, zf + wv, p.HOOD_OUT)]
                m.poly(q, "roof", wf.n3(), uv=[(prev["s"] / tex[0], 0.0), (prev["s"] / tex[0], 0.02), (s / tex[0], 0.02), (s / tex[0], 0.0)],
                       isl=(ekey, [(prev["s"], 0.07 + prev["w"]), (prev["s"], 0.0), (s, 0.0), (s, 0.07 + wv)]))
        prev = cur
    # fascia and soffit under the front edge, bargeboards at the two ends
    n = 12 if m.lod == 0 else 4
    ss = [s0h + (s1h - s0h) * i / n for i in range(n + 1)]
    for i in range(n):
        a, b = ss[i], ss[i + 1]
        za, zb = hood_front(p, a, ch, half) - 0.07, hood_front(p, b, ch, half) - 0.07
        m.poly([wf.P(a, za - 0.20, p.HOOD_OUT - 0.02), wf.P(b, zb - 0.20, p.HOOD_OUT - 0.02), wf.P(b, zb, p.HOOD_OUT - 0.02),
                wf.P(a, za, p.HOOD_OUT - 0.02)], "wood", wf.n3())
        ua, ub = za + p.HOOD_RISE * p.HOOD_OUT - 0.10, zb + p.HOOD_RISE * p.HOOD_OUT - 0.10
        m.poly([wf.P(a, za - 0.20, p.HOOD_OUT - 0.02), wf.P(a, ua, 0.0), wf.P(b, ub, 0.0), wf.P(b, zb - 0.20, p.HOOD_OUT - 0.02)],
               "wood", (0, 0, -1))
    for s, sg in ((s0h, -1.0), (s1h, 1.0)):
        zf = hood_front(p, s, ch, half)
        d = hood_depth(p, zf)
        top_f, top_b = wf.P(s, zf, p.HOOD_OUT), wf.P(s, zf + p.HOOD_RISE * d, p.HOOD_OUT - d)
        m.poly([top_f, top_b, geo.add(top_b, (0, 0, -0.30)), geo.add(top_f, (0, 0, -0.30))], "wood", geo.mul(wf.d3(), sg))


# ---------------------------------------------------------------------------------- north and south faces
def gable_face(m, p, wf, north):
    L = wf.L
    tagn = "tower_n" if north else "tower_s"

    def X(x):                                  # distance from the west end -> wall coordinate
        return L - x if north else x

    def rng(x0, x1):
        a, b = X(x0), X(x1)
        return (a, b) if a < b else (b, a)

    xr = p.T_RIDGE_U - p.T_W                   # the gable axis
    ww, we = p.NPIER_WW, p.NPIER_WE
    zA = 4.90 + p.DZ
    w = p.BAY_SLIT_W
    xm0 = p.BUTT_CORNER - p.BUTT_OUT_W         # east edge of the west corner mass
    slits = [xr - p.BAY_PITCH, xr, xr + p.BAY_PITCH]
    if north:
        xm1 = L - p.BUTT_E_W
        xb0, xb1 = xr - 2.12, xr + 2.12
        a, b = rng(xm0, xb0)
        m.wall(wf, p.BOTTOM, zA, "stucco", s0=a, s1=b, name=tagn + "_low_w")
        a, b = rng(xb1, xm1)
        m.wall(wf, p.BOTTOM, zA, "stucco", s0=a, s1=b, name=tagn + "_low_e")
        a, b = rng(xb0, xb1)
        ops = [geo.Op(X(x), w, p.BAY_T1[0], p.BAY_T1[1], depth=0.30, bars=(1, 3), frame=0.05) for x in slits]
        m.wall(wf, p.BOTTOM, zA, "brick", ops, s0=a, s1=b, name=tagn + "_low")
        ops = [geo.Op(X(x), w, p.BAY_T2[0], p.BAY_APEX, kind="pointed", rise=p.BAY_APEX - p.BAY_T2[1], depth=0.30,
                      bars=(1, 3), frame=0.05, reveal="brick") for x in slits]
        a, b = rng(ww, L - we)
        m.wall(wf, zA, p.HORN_Z1, "stucco", ops, s0=a, s1=b, name=tagn + "_mid")
        edges = [xb0] + [e for x in slits for e in (x - w / 2.0, x + w / 2.0)] + [xb1]
        for i in range(0, len(edges), 2):
            a, b = rng(edges[i], edges[i + 1])
            m.wall_band(wf, a, b, zA, p.BAY_T2[1], "brick", out=0.02, ends=False, bottom=False, top=False)
        for x in slits:
            a, b = rng(x - w / 2.0, x + w / 2.0)
            tg.wall_strip(m, wf, a, b, p.BAY_PANEL[0], p.BAY_PANEL[1], tx.PANEL, out=0.035, vertical=True)
        a, b = rng(xm0, xm1)
        m.wall_band(wf, a, b, p.PLINTH_Z, p.PLINTH_CAP, "trim", out=0.07, ends=False)
        m.wall_band(wf, a, b, p.BOTTOM, p.PLINTH_Z, "brick", out=0.03, ends=False, bottom=False, top=False)
        if m.lod == 0:
            tg.wall_strip(m, wf, a, b, p.PLINTH_Z - 0.72, p.PLINTH_Z - 0.10, tx.TILES, out=0.045)
    else:
        # only the strip west of the west front is outdoors down to the ground
        a, b = rng(xm0, p.FAC_U - p.T_W + 0.3)
        m.wall(wf, p.BOTTOM, zA, "stucco", s0=a, s1=b, name=tagn + "_low")
        a, b = rng(ww, L - we)
        m.wall(wf, zA, p.HORN_Z1, "stucco", s0=a, s1=b, name=tagn + "_mid")
    # upper wall: slots under the balcony, then the gable with its three windows
    zc = p.BAL_Z1 - p.BAL_H - 0.15
    wins = [xr - p.GWIN_PITCH, xr, xr + p.GWIN_PITCH]
    ops = [geo.Op(X(x), p.GSLIT_W, p.GSLIT[0], p.GSLIT[1], fill="dark", depth=0.12) for x in wins]
    m.wall(wf, p.HORN_Z1, zc, "stucco", ops, name=tagn + "_slots")

    def rake(x):
        return p.T_APEX_Z - 0.15 - p.T_SLOPE * abs(x - xr)

    top = sorted([(X(0.0), rake(0.0)), (X(xr), rake(xr)), (X(L), rake(L))])
    sill = p.BAL_Z1 - 0.35
    ops = [geo.Op(X(x), p.GWIN_W, sill, p.GWIN_HEAD + (0.12 if i == 1 else 0.0), kind="arch", depth=0.16, bars=(1, 3),
                  frame=0.045, reveal="brick") for i, x in enumerate(wins)]
    m.wall(wf, zc, zc, "stucco", ops, top=top, name=tagn + "_gable")
    gw = p.GWIN_W
    if m.lod == 0:
        edges = [wins[0] - gw / 2 - 0.22] + [e for x in wins for e in (x - gw / 2, x + gw / 2)] + [wins[2] + gw / 2 + 0.22]
        for i in range(0, len(edges), 2):
            a, b = rng(edges[i], edges[i + 1])
            m.wall_band(wf, a, b, p.BAL_Z1 + 0.02, p.GWIN_HEAD - gw / 2, "brick", out=0.02, ends=False, bottom=False)
        for i, x in enumerate(wins):
            head = p.GWIN_HEAD + (0.12 if i == 1 else 0.0)
            m.arch_ring(wf, X(x), head - gw / 2, gw / 2, gw / 2 + 0.13, "trim", out=0.025 + 0.008 * i, strip=tx.SOLDIER,
                        strips=tx.STRIPS, rim=False)
            m.arch_ring(wf, X(x), head - gw / 2, gw / 2 + 0.27, gw / 2 + 0.37, "trim", out=0.03 + 0.008 * i,
                        strip=tx.SOLDIER, strips=tx.STRIPS)
    # checker band parallel to the rakes
    inset, bwid = p.RAKE_BAND
    for x_lo in (0.0, L):
        (sa, za), (sb, zb) = (X(x_lo), rake(x_lo)), (X(xr), rake(xr))
        length = math.hypot(sb - sa, zb - za)
        d = ((sb - sa) / length, (zb - za) / length)
        nrm = (d[1], -d[0]) if d[1] * (sb - sa) > 0 else (-d[1], d[0])     # toward the inside of the gable (down)
        if nrm[1] > 0:
            nrm = (-nrm[0], -nrm[1])
        t0, t1 = 0.14 * length, 0.90 * length

        def pt(t, k):
            return wf.P(sa + d[0] * t + nrm[0] * k, za + d[1] * t + nrm[1] * k, 0.02)

        tg.band_quad(m, [pt(t0, inset + bwid), pt(t1, inset + bwid), pt(t1, inset), pt(t0, inset)], tx.CHECKER, t1 - t0,
                     bwid, n=wf.n3())
        # coping on the gable wall and the parapet face toward the roof
        tg.rake_box(m, wf, sa, za, sb, zb, -p.T_GABLE_T - 0.05, 0.07, 0.15, "stucco")
        m.poly([wf.P(sa, za - 0.50, -p.T_GABLE_T), wf.P(sb, zb - 0.50, -p.T_GABLE_T), wf.P(sb, zb, -p.T_GABLE_T),
                wf.P(sa, za, -p.T_GABLE_T)], "stucco", geo.mul(wf.n3(), -1.0))
    # balcony
    xa, xb = xr - p.BAL_LEN / 2.0, xr + p.BAL_LEN / 2.0
    a, b = rng(xa, xb)
    zf = p.BAL_Z1 - p.BAL_H
    O = p.BAL_OUT
    m.wbox(wf, a, b, 0.0, O, zf - 0.15, zf, "trim", skip="K")
    m.wbox(wf, a, b, O - 0.20, O, zf, p.BAL_Z1, "brick", skip="B", top="trim")
    m.wbox(wf, a, a + 0.20, 0.0, O - 0.20, zf, p.BAL_Z1, "brick", skip="BFK", top="trim")
    m.wbox(wf, b - 0.20, b, 0.0, O - 0.20, zf, p.BAL_Z1, "brick", skip="BFK", top="trim")
    tg.wall_strip(m, wf, a + 0.12, b - 0.12, zf + 0.22, p.BAL_Z1 - 0.20, tx.LATTICE, out=O + 0.02)
    tg.disc(m, wf, X(xr), (zf + p.BAL_Z1) / 2.0 + 0.01, 0.21, O + 0.035, "frame")
    if m.lod == 0:
        for i in range(5):
            x = xa + 0.30 + (p.BAL_LEN - 0.60) * i / 4.0
            sa2, sb2 = rng(x - 0.16, x + 0.16)
            zt, zb2 = zf - 0.15, zf - 0.15 - 0.80
            n = 5
            curve = [(0.14 + (O - 0.14) * (1.0 - math.cos(t * math.pi / 2.0)), zb2 + (zt - 0.10 - zb2) * math.sin(t * math.pi / 2.0))
                     for t in [k / n for k in range(n + 1)]]
            m.wprofile(wf, [(0.0, zb2), (0.14, zb2)] + curve[1:] + [(O, zt), (0.0, zt)], sa2, sb2, "stucco")
    # lattice band from the balcony to the piers
    z0, z1 = zf + 0.05, p.BAL_Z1 - 0.05
    for x0, x1 in ((ww, xa), (xb, L - we)):
        a, b = rng(x0, x1)
        m.strip_band(wf, a, b, z0, z1, "trim", tx.LATTICE, out=0.03, strips=tx.STRIPS)
    # piers
    a, b = rng(0.0, ww)
    pier(m, p, wf, a, b, p.NPIER_OUT, p.NPIER_UP, p.NHORN_OUT, stripes=(z0, z1))
    a, b = rng(L - we, L)
    pier(m, p, wf, a, b, p.NPIER_OUT, p.NPIER_UP, p.NHORN_OUT, stripes=(z0, z1))


# -------------------------------------------------------------------------------------------- east face
def east_face(m, p, wf):
    L = wf.L
    c = L / 2.0
    ops = [geo.Op(c + k * 1.5, p.GSLIT_W, p.ESLIT[0], p.ESLIT[1], fill="dark", depth=0.12) for k in (-1, 0, 1)]
    m.wall(wf, 8.6 + p.DZ, p.T_EAVE_E - 0.02, "stucco", ops, name="tower_e")


# ------------------------------------------------------------------------------------------------- roof
def roof(m, p, wf):
    gt = p.T_GABLE_T
    tex = p.ROOF_TEX
    L = (p.T_N - gt) - (p.T_S + gt)
    # west slope, cut away under the eyebrow hood
    s0h, s1h = wf.s_of((p.T_W, p.HOOD_V1)), wf.s_of((p.T_W, p.HOOD_V0))
    ch, half = (s0h + s1h) / 2.0, (s1h - s0h) / 2.0
    n = 12 if m.lod == 0 else 4
    lo = [(0.0, 0.0), (s0h - gt - 0.002, 0.0)]
    for i in range(n + 1):
        s = s0h + (s1h - s0h) * i / n
        lo.append((s - gt, max(0.0, hood_depth(p, hood_front(p, s, ch, half)) - p.HOOD_OUT)))
    lo += [(s1h - gt + 0.002, 0.0), (L, 0.0)]
    m.roof((p.T_W, p.T_N - gt), (p.T_W, p.T_S + gt), p.T_EAVE_W, p.T_SLOPE, p.T_RIDGE_U - p.T_W, "roof", lo=lo,
           pitch=p.TILE_PITCH, tex=tex, eave=False)
    m.roof((p.T_E, p.T_S + gt), (p.T_E, p.T_N - gt), p.T_EAVE_E, p.T_SLOPE, p.T_E - p.T_RIDGE_U, "roof",
           pitch=p.TILE_PITCH, tex=tex)
    m.ridge_tiles((p.T_RIDGE_U, p.T_S + gt, p.T_RIDGE_Z + 0.03), (p.T_RIDGE_U, p.T_N - gt, p.T_RIDGE_Z + 0.03), "roof", tex=tex)
