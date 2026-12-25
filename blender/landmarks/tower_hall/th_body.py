"""Tower Hall: everything except the tower. Grid frame (u, v, z); see build.py for every dimension (p = build.P()).

Wall frames (geo.WF) have the outside on the right: a wall facing west runs north -> south, one facing north runs
east -> west, one facing east runs south -> north, one facing south runs west -> east. Roof eaves run the same way
(the roof rises to the left).
"""
import math

from lib import geo

import th_geo as tg
import th_tex as tx

ZSPLIT = 4.70        # two-storey walls are built as a ground-floor panel and an upper panel (openings may not overlap)


def derive(p):
    """Levels and lines that follow from the parameters."""
    p.GF_N = p.GF_AXIS + p.GF_HALF
    p.GF_S = p.GF_AXIS - p.GF_HALF
    p.GF_EAVE_Z = p.GF_RIDGE_Z - p.GF_SLOPE * p.GF_HALF
    p.LINK_RUN = (p.DECK_Z - p.LINK_EAVE_Z) / p.LINK_SLOPE
    p.LINK_TOP_U = p.LINK_EAVE_U + p.LINK_RUN
    p.PA_RUN = (p.DECK_Z - p.PA_EAVE_Z) / p.PA_SLOPE
    p.PA_TOP_U = p.PA_EAVE_U + p.PA_RUN
    p.PA_WALL_U = p.PA_EAVE_U + 0.05                    # the wall under plane A stands flush with its eave
    p.SW_RUN = (p.DECK_Z - p.SW_EAVE_Z) / p.SW_SLOPE
    p.SW_TOP_V = p.SW_S_EAVE + p.SW_RUN
    p.SE_HIP_TOP_U = p.SW_E_EAVE - p.SW_RUN
    p.NR_RUN = (p.DECK_Z - p.NR_EAVE_Z) / p.NR_SLOPE
    p.N_TOP_V = p.NR_N_EAVE - p.NR_RUN
    p.NE_HIP_TOP_U = p.NR_E_EAVE - p.NR_RUN
    p.ST_RIDGE_V = (p.ST_EAVE_N + p.ST_EAVE_S) / 2.0
    p.ST_HALF = (p.ST_EAVE_N - p.ST_EAVE_S) / 2.0
    p.ST_SLOPE = (p.ST_RIDGE_Z - p.ST_EAVE_Z) / p.ST_HALF
    p.SWB_SLOPE = (p.SWB_TOP_Z - p.SWB_EAVE_Z) / (p.SWB_TOP_U - p.SWB_EAVE_U)


def build(m, p):
    derive(p)
    west_front(m, p)
    gable_front(m, p)
    turret(m, p)
    sw_block(m, p)
    south_wing(m, p)
    north_range(m, p)
    aisles(m, p)
    auditorium(m, p)
    stage(m, p)
    deck(m, p)


# ------------------------------------------------------------------------------------------------ helpers
def wtop(p, z, slope, over):
    """Top of a wall standing `over` meters inside an eave at height z."""
    return z + slope * over - p.EAVE_DROP


def tile_roof(m, p, p0, p1, z, slope, run, lo=None, hi=None, over=0.0, eave=True):
    m.roof(p0, p1, z, slope, run, "roof", lo=lo, hi=hi, pitch=p.TILE_PITCH, tex=p.ROOF_TEX, eave=eave)
    if over > 0.05:
        tg.soffit(m, p0, p1, z, slope, over, "wood", drop=p.EAVE_DROP)


def hip_tiles(m, p, lo, hi):
    m.ridge_tiles((lo[0], lo[1], lo[2] + 0.03), (hi[0], hi[1], hi[2] + 0.03), "roof", r=0.10, tex=p.ROOF_TEX)


def plinth(m, p, wf, s0=0.0, s1=None, gaps=(), out=0.03):
    """The brick plinth with its cream cap along a body wall. gaps: [(s0, s1)] left open (doors, steps)."""
    s1 = wf.L if s1 is None else s1
    cuts = [s0]
    for a, b in sorted(gaps):
        cuts += [a, b]
    cuts.append(s1)
    for i in range(0, len(cuts), 2):
        a, b = cuts[i], cuts[i + 1]
        if b - a < 0.05:
            continue
        m.wall_band(wf, a, b, p.BOTTOM, p.BODY_PLINTH, "brick", out=out, bottom=False, top=False)
        m.wall_band(wf, a, b, p.BODY_PLINTH, p.BODY_PLINTH + 0.10, "trim", out=out + 0.03)
        if m.lod == 0 and b - a > 1.2:
            tg.wall_strip(m, wf, a + 0.1, b - 0.1, p.BODY_PLINTH - 0.62, p.BODY_PLINTH - 0.08, tx.TILES, out=out + 0.012)


def buttress(m, p, wf, s, top, w=0.80, foot=0.95):
    """A battered buttress standing against a wall."""
    prof = [(0.0, p.BOTTOM), (foot, p.BOTTOM), (foot * 0.55, top - 1.6), (0.28, top - 0.35), (0.0, top)]
    m.wprofile(wf, prof, s - w / 2.0, s + w / 2.0, "stucco")
    m.wall_band(wf, s - w / 2.0 - 0.02, s + w / 2.0 + 0.02, p.BOTTOM, p.BODY_PLINTH, "brick", out=0.03, base=foot,
                bottom=False)
    # what a body bumps into: the buttress as thick as it is a meter above the lawn
    out = foot - 0.45 * foot * (p.GRADE_Z + 1.0 - p.BOTTOM) / (top - 1.6 - p.BOTTOM)
    note(m, "blocks", ring=[wf.P(s - w / 2.0, 0.0, 0.0)[:2], wf.P(s + w / 2.0, 0.0, 0.0)[:2],
                            wf.P(s + w / 2.0, 0.0, out)[:2], wf.P(s - w / 2.0, 0.0, out)[:2]], lo=p.BOTTOM, hi=top)


def rect_win(s, w, z0, z1, **kw):
    kw.setdefault("depth", 0.18)
    kw.setdefault("frame", 0.05)
    kw.setdefault("bars", (1, 2))
    return geo.Op(s, w, z0, z1, **kw)


def note(m, kind, **item):
    """Remember something people stand on or bump into outdoors, for structure.json: grid (u, v), model z.
    kind: floors | walls | blocks | aprons."""
    m.__dict__.setdefault("th_structure", {"floors": [], "walls": [], "blocks": [], "aprons": []})[kind].append(item)


def stoop(m, p, wf, s, w, sill=None, tag=""):
    """A doorstep slab and one lower step in front of a door at grade; both run down below the ground, so they
    show as much as the falling ground leaves of them."""
    z = (p.DOOR_SILL if sill is None else sill) - 0.012
    d, tread, riser = p.STOOP
    s0, s1 = s - w / 2.0 - 0.25, s + w / 2.0 + 0.25

    def q(sx, o):
        return wf.P(sx, 0.0, o)[:2]

    note(m, "floors", id="doorstep_" + tag, ring=[q(s0, 0.0), q(s1, 0.0), q(s1, d), q(s0, d)], y=z)
    note(m, "floors", id="doorstep_" + tag + "_lower", ring=[q(s0, d), q(s1, d), q(s1, d + tread), q(s0, d + tread)],
         y=z - riser)
    note(m, "aprons", id=tag, ring=[q(s0 - 0.3, 0.0), q(s1 + 0.3, 0.0), q(s1 + 0.3, d + tread + 0.3),
                                    q(s0 - 0.3, d + tread + 0.3)], y=z)
    if m.lod:
        return
    m.wbox(wf, s0, s1, 0.0, d, p.BOTTOM, z, "deck", skip="KB")
    m.wbox(wf, s0, s1, d, d + tread, p.BOTTOM, z - riser, "deck", skip="KB")


def frieze(m, p, wf, top, s0=0.1, s1=None, strip=None, h=0.55):
    """The patterned tile band under an eave."""
    s1 = wf.L - 0.1 if s1 is None else s1
    m.strip_band(wf, s0, s1, top - h - 0.10, top - 0.10, "trim", tx.LATTICE if strip is None else strip, out=0.03,
                 strips=tx.STRIPS)


# -------------------------------------------------------------------------------------------- west front
def west_front(m, p):
    """One wall plane from the tower to the south-west turret: link bay, gable front with the portal, turret."""
    wf = geo.WF((p.FAC_U, p.T_S), (p.FAC_U, p.TUR_S))
    L = wf.L
    lod0 = m.lod == 0
    c = p.T_S - p.GF_AXIS                 # the axis of portal and gable
    sN = p.T_S - p.GF_N                   # link bay | gable front
    sT = p.T_S - p.TUR_N                  # gable front | turret
    zs = p.FIVE_SILL - 0.85               # between the portal rings and the five windows
    z_link = wtop(p, p.LINK_EAVE_Z, p.LINK_SLOPE, p.FAC_U - p.LINK_EAVE_U)
    z_tur = p.TUR_EAVE_Z - p.EAVE_DROP

    def zg(s):
        return p.GF_RIDGE_Z - p.GF_SLOPE * abs(s - c) - p.EAVE_DROP

    top = [(0.0, z_link), (sN - 0.001, z_link), (sN, zg(sN)), (c, zg(c)), (sT - 0.001, zg(sT)), (sT, z_tur), (L, z_tur)]
    # ground floor: grilled window in the link bay, the two flank arches, the portal
    gz0, gz1 = p.GRILLE_Z
    sg = p.T_S - (p.GRILLE_V[0] + p.GRILLE_V[1]) / 2.0
    low = [geo.Op(sg, p.GRILLE_V[1] - p.GRILLE_V[0], gz0, gz1, kind="pointed", rise=0.32, depth=0.24, bars=(3, 5),
                  frame=0.05, frame_mat="dark", tag="west_grille")]
    for sgn, nm in ((-1.0, "n"), (1.0, "s")):
        sc = c + sgn * p.FLANK_OFF
        for j, off in enumerate((-0.42, 0.42)):
            low.append(geo.Op(sc + off, 0.56, p.FLANK_SILL, p.FLANK_SPRING - 0.06, depth=0.18, bars=(0, 1), frame=0.04,
                              tag="west_flank_%s%d" % (nm, j + 1)))
    ph = p.LANDING_Z + p.PORTAL_JAMB + p.PORTAL_W / 2.0
    if lod0:
        low.append(geo.Op(c, p.PORTAL_W, p.LANDING_Z, ph, kind="arch", fill="none", depth=p.PORTAL_DEPTH, reveal="brick",
                          tag="portal_main"))
    else:
        low.append(geo.Op(c, p.PORTAL_W, p.LANDING_Z, ph, kind="arch", fill="door", bars=(2, 0),
                          transom=p.LANDING_Z + p.DOOR_H, tag="portal_main"))
    m.wall(wf, p.BOTTOM, zs, "stucco", low, name="west_low")
    # upper floor: three link windows, the five arches, the turret opening
    up = [geo.Op(p.T_S - v, p.LWIN_W, p.LWIN_Z[0], p.LWIN_Z[1], kind="pointed", rise=0.22, depth=0.20, bars=(1, 2),
                 frame=0.05) for v in p.LWIN_V]
    five = [c + k * p.FIVE_PITCH for k in (-2, -1, 0, 1, 2)]
    up += [geo.Op(s, p.FIVE_W, p.FIVE_SILL, p.FIVE_HEAD, kind="arch", depth=0.24, bars=(1, 3), frame=0.05, reveal="brick")
           for s in five]
    st = (sT + L) / 2.0
    up.append(geo.Op(st, 0.90, z_tur - 2.35, z_tur - 0.85, kind="arch", fill="dark", depth=0.35, reveal="brick",
                     tag="turret_w"))
    m.wall(wf, zs, zs, "stucco", up, top=top, name="west_up")

    # ---- the five arched windows: brick jambs and sills, brick arches under one linked checker hood
    r = p.FIVE_W / 2.0
    spring = p.FIVE_HEAD - r
    edges = [five[0] - r - 0.30] + [e for s in five for e in (s - r, s + r)] + [five[-1] + r + 0.30]
    for i in range(0, len(edges), 2):       # brick piers between the windows
        m.wall_band(wf, edges[i], edges[i + 1], p.FIVE_SILL, spring, "brick", out=0.02, top=False, bottom=False)
    m.wall_band(wf, edges[0] - 0.06, edges[-1] + 0.06, p.FIVE_SILL - 0.14, p.FIVE_SILL, "brick", out=0.07)
    hp = p.FIVE_PITCH / 2.0
    for i, s in enumerate(five):
        o = 0.02 + 0.010 * (i % 2)
        m.arch_ring(wf, s, spring, r, r + 0.18, "brick", out=o, tex=p.BRICK_TEX, rim=False)
        m.arch_ring(wf, s, spring, r + 0.18, hp, "trim", out=o + 0.004, strip=tx.CHECKER, strips=tx.STRIPS, rim=False)
        m.arch_ring(wf, s, spring, hp, hp + 0.10, "brick", out=o + 0.02, tex=p.BRICK_TEX, rim=lod0)
    # ---- flank arches: brick ring and tympanum with a tile disc over two small windows
    for sgn in (-1.0, 1.0):
        sc = c + sgn * p.FLANK_OFF
        R = p.FLANK_R
        tg.half_disc(m, wf, sc, p.FLANK_SPRING, R - 0.28, 0.015, "brick")
        m.arch_ring(wf, sc, p.FLANK_SPRING, R - 0.30, R, "brick", out=0.04, legs_to=p.FLANK_SILL - 0.10, tex=p.BRICK_TEX)
        tg.disc(m, wf, sc, p.FLANK_SPRING + (R - 0.30) * 0.46, 0.27, 0.03, "frame")
        if lod0:
            tg.disc(m, wf, sc, p.FLANK_SPRING + (R - 0.30) * 0.46, 0.13, 0.04, "brick")
        m.wall_band(wf, sc - R - 0.05, sc + R + 0.05, p.FLANK_SILL - 0.24, p.FLANK_SILL - 0.10, "brick", out=0.07)
        for a, b in ((sc - R + 0.30, sc - 0.70), (sc - 0.14, sc + 0.14), (sc + 0.70, sc + R - 0.30)):
            m.wall_band(wf, a, b, p.FLANK_SILL - 0.10, p.FLANK_SPRING, "brick", out=0.02, ends=False, top=False,
                        bottom=False)
    # ---- the portal: concentric rings of brick and tile whose legs run down to the landing
    r0 = p.PORTAL_W / 2.0
    spring = p.LANDING_Z + p.PORTAL_JAMB
    spec = [("brick", None, 0.05), ("trim", tx.TILES, 0.10), ("brick", None, 0.15), ("trim", tx.ZIGZAG, 0.19),
            ("brick", None, 0.25)]            # stepped orders: each ring stands prouder than the one inside it
    prev = 0.0
    for (mat, strip, out), w in zip(spec, p.PORTAL_RINGS):
        if strip is None:
            m.arch_ring(wf, c, spring, r0, r0 + w, "brick", out=out, legs_to=p.LANDING_Z, tex=p.BRICK_TEX, rim=False)
        else:
            m.arch_ring(wf, c, spring, r0, r0 + w, "trim", out=out, legs_to=p.LANDING_Z, strip=strip, strips=tx.STRIPS,
                        rim=False)
        tg.arch_step(m, wf, c, spring, r0, prev, out, "brick", legs_to=p.LANDING_Z)
        prev = out
        r0 += w
    m.arch_ring(wf, c, spring, r0, r0 + 0.001, "brick", out=prev, legs_to=p.LANDING_Z, tex=p.BRICK_TEX, rim=True)
    ring_out = r0
    if lod0:
        entrance(m, p, wf, c)
    steps(m, p, wf, c)
    # bronze plaque left of the portal
    m.wall_band(wf, c - ring_out - 0.85, c - ring_out - 0.25, p.LANDING_Z + 1.15, p.LANDING_Z + 1.85, "bronze", out=0.03)
    # ---- link bay: timber balcony, link windows' sills
    timber_balcony(m, p, wf)
    for v in p.LWIN_V:
        s = p.T_S - v
        m.wall_band(wf, s - p.LWIN_W / 2 - 0.08, s + p.LWIN_W / 2 + 0.08, p.LWIN_Z[0] - 0.10, p.LWIN_Z[0], "brick", out=0.05)
    m.wall_band(wf, sg - 0.70, sg + 0.70, gz0 - 0.12, gz0, "brick", out=0.06)
    # ---- turret: tile band under its eave, brick ring round the opening
    turret_dress(m, p, wf, sT + 0.02, L, st, z_tur, p.GF_EAVE_Z + 0.35)
    # ---- plinth (interrupted by the steps) and eave brackets of the link bay
    sw = p.STEPS_W / 2.0 + 0.45
    plinth(m, p, wf, 0.0, L, gaps=[(c - sw, c + sw)])
    tg.brackets(m, wf, [0.55 + (sN - 1.1) * i / 5.0 for i in range(6)], z_link, p.FAC_U - p.LINK_EAVE_U - 0.12, 0.62)
    return wf


def entrance(m, p, wf, c):
    """The door screen at the back of the portal recess: timber frame in the shell, two leaves, two sidelights and
    the fan as separate objects, and a dark box behind them that an interior hides. Everything except that box
    and the leaves stays inside the wall thickness (PORTAL_DEPTH = WALL_T), clear of the lobby."""
    D = p.PORTAL_DEPTH
    z0 = p.LANDING_Z
    spring = z0 + p.PORTAL_JAMB
    R = p.PORTAL_W / 2.0
    zt = z0 + p.DOOR_H
    hw = p.DOOR_W / 2.0
    fr, pw, tr = 0.12, 0.10, 0.12
    ri = R - fr
    of, og = -D + 0.10, -D + 0.035            # front of the timber frame, plane of the glass

    def half_at(z):
        return ri if z <= spring else math.sqrt(max(0.0, ri * ri - (z - spring) ** 2))

    m.arch_ring(wf, c, spring, ri, R, "door", out=-D + 0.07, legs_to=z0, uv="box", rim=False)
    tg.arch_step(m, wf, c, spring, ri, -D, -D + 0.07, "door", legs_to=z0)
    for sgn in (-1.0, 1.0):
        a, b = sorted((c + sgn * hw, c + sgn * (hw + pw)))
        m.wbox(wf, a, b, -D, of, z0, zt, "door", skip="KBT")
    xt = half_at(zt + tr)
    m.wbox(wf, c - xt, c + xt, -D, of, zt, zt + tr, "door", skip="KLR")
    for nm, a, b, hinge in (("door_main_L", c - hw, c, "L"), ("door_main_R", c, c + hw, "R")):
        m.door_leaf(wf, a, b, z0 + 0.01, zt, nm, out=-D + 0.05, thick=0.05, hinge=hinge, mat="door", glass="glass_s",
                    glazed=(0.40, 0.90), stile=0.13)
    zsl = z0 + 0.62
    x_in = hw + pw
    for sgn, nm in ((-1.0, "L"), (1.0, "R")):
        pts = [(x_in, zsl), (ri, zsl), (ri, spring)]
        for k in range(1, 6):
            z = spring + (zt - spring) * k / 5.0
            pts.append((half_at(z), z))
        pts.append((x_in, zt))
        m.glass_pane(wf, [(c + sgn * x, z) for x, z in pts], "glass_entry_main_side_" + nm, out=og)
        a, b = sorted((c + sgn * x_in, c + sgn * ri))
        m.wbox(wf, a, b, -D, -D + 0.06, z0, zsl, "door", skip="KBLR")
    zf = zt + tr
    h = zf - spring
    a0 = math.asin(min(1.0, h / ri))
    n = 12
    fan = [(c + ri * math.cos(a0 + (math.pi - 2 * a0) * k / n), spring + ri * math.sin(a0 + (math.pi - 2 * a0) * k / n))
           for k in range(n + 1)]
    m.glass_pane(wf, fan, "glass_entry_main_fan", out=og)
    nrm = wf.n3()
    for deg in (30.0, 60.0, 90.0, 120.0, 150.0):
        t = math.radians(deg)
        d = -h * math.sin(t) + math.sqrt(max(0.0, ri * ri - (h * math.cos(t)) ** 2))
        ex, ez = math.cos(t), math.sin(t)
        px, pz = -ez * 0.025, ex * 0.025
        q = [(c + px, zf + pz), (c - px, zf - pz), (c + ex * d - px, zf + ez * d - pz), (c + ex * d + px, zf + ez * d + pz)]
        m.poly([wf.P(x, max(z, zf), og + 0.02) for x, z in q], "door", nrm)
    tg.half_disc(m, wf, c, zf, 0.22, og + 0.03, "door")
    # the dark box behind the screen (its faces look back out at the viewer); the interior hides it by name
    with m.part("recess_entry_main", wf.P(c, z0, -D - 0.10)):
        s0, s1 = c - R - 0.35, c + R + 0.35
        o0, o1 = -D - 2.6, -D - 0.06
        z1 = spring + R + 0.35
        d3 = wf.d3()
        m.poly([wf.P(s0, z0, o0), wf.P(s1, z0, o0), wf.P(s1, z1, o0), wf.P(s0, z1, o0)], "dark", nrm)
        m.poly([wf.P(s0, z0, o0), wf.P(s0, z0, o1), wf.P(s0, z1, o1), wf.P(s0, z1, o0)], "dark", d3)
        m.poly([wf.P(s1, z0, o0), wf.P(s1, z0, o1), wf.P(s1, z1, o1), wf.P(s1, z1, o0)], "dark", geo.mul(d3, -1.0))
        m.poly([wf.P(s0, z0, o0), wf.P(s1, z0, o0), wf.P(s1, z0, o1), wf.P(s0, z0, o1)], "dark", (0, 0, 1))
        m.poly([wf.P(s0, z1, o0), wf.P(s1, z1, o0), wf.P(s1, z1, o1), wf.P(s0, z1, o1)], "dark", (0, 0, -1))


def steps(m, p, wf, c):
    """Landing, the brick flight down to the lawn and the low cheek walls."""
    sw = p.STEPS_W / 2.0
    a, b = c - sw, c + sw
    D = p.LANDING_D
    m.wbox(wf, a, b, 0.0, D, p.BOTTOM, p.LANDING_Z, "brick", skip="KBF")
    sf = wf.shifted(D)
    m.stairs(sf, a, b, p.GRADE_Z, p.LANDING_Z, p.STEPS_N, p.STEP_RUN, "brick", down_to=p.BOTTOM)
    front = (p.STEPS_N - 1) * p.STEP_RUN
    m.poly([sf.P(a, p.BOTTOM, front), sf.P(b, p.BOTTOM, front), sf.P(b, p.GRADE_Z, front), sf.P(a, p.GRADE_Z, front)],
           "brick", wf.n3())
    zt0, zt1 = p.LANDING_Z + 0.34, p.GRADE_Z + 0.46
    oe = D + front + 0.30
    # what a body meets here, for structure.json: the landing, the doorway through the wall, the flight as one slope
    # along the nosings (so the lowest riser is a step up from the lawn), the cheek walls and the handrails
    rise = (p.LANDING_Z - p.GRADE_Z) / p.STEPS_N
    inn = p.PORTAL_DEPTH - 0.05
    hw = p.PORTAL_W / 2.0

    def q(sx, o):
        return wf.P(sx, 0.0, o)[:2]

    note(m, "floors", id="entrance_landing", ring=[q(a, 0.0), q(b, 0.0), q(b, D), q(a, D)], y=p.LANDING_Z)
    note(m, "floors", id="entrance_doorway", ring=[q(c - hw, -inn), q(c + hw, -inn), q(c + hw, 0.0), q(c - hw, 0.0)],
         y=p.LANDING_Z)
    note(m, "floors", id="entrance_steps", ring=[q(a, D), q(b, D), q(b, D + front), q(a, D + front)],
         slope=(q(c, D), p.LANDING_Z, q(c, D + front), p.GRADE_Z + rise), riser=rise)
    for s0, s1 in ((a - 0.42, a), (b, b + 0.42)):
        note(m, "blocks", ring=[q(s0, 0.0), q(s1, 0.0), q(s1, oe), q(s0, oe)], lo=p.BOTTOM, hi=zt0)
    for sx in (a + 0.10, c, b - 0.10):
        note(m, "walls", a=q(sx, D - 0.15), b=q(sx, D + front + 0.05), lo=p.GRADE_Z, hi=p.LANDING_Z + 0.90)
    for s0, s1 in ((a - 0.42, a), (b, b + 0.42)):
        m.wbox(wf, s0, s1, 0.0, D, p.BOTTOM, zt0, "brick", skip="KBF", top="trim")
        lo4 = [wf.P(s0, p.BOTTOM, D), wf.P(s0, p.BOTTOM, oe), wf.P(s1, p.BOTTOM, oe), wf.P(s1, p.BOTTOM, D)]
        hi4 = [wf.P(s0, zt0, D), wf.P(s0, zt1, oe), wf.P(s1, zt1, oe), wf.P(s1, zt0, D)]
        tg.hexa(m, lo4, hi4, "brick", skip="B3", top="trim")
        if m.lod == 0:
            for sx, flip in ((s0, True), (s1, False)):
                side = geo.WF(wf.P(sx, 0, 0.15)[:2], wf.P(sx, 0, D - 0.1)[:2])
                if not flip:
                    side = geo.WF(side.p1, side.p0)
                tg.wall_strip(m, side, 0.0, side.L, p.LANDING_Z - 0.50, p.LANDING_Z + 0.10, tx.TILES, out=0.012)
    if m.lod == 0:   # three handrails
        for s in (a + 0.10, c, b - 0.10):
            top0 = wf.P(s, p.LANDING_Z + 0.90, D - 0.15)
            top1 = wf.P(s, p.GRADE_Z + 0.95, D + front + 0.05)
            m.cyl(top0, top1, 0.022, "dark", n=6)
            for q, zb in ((top0, p.LANDING_Z), (top1, p.GRADE_Z - 0.2)):
                m.cyl((q[0], q[1], zb), q, 0.02, "dark", n=6)


def timber_balcony(m, p, wf):
    s0, s1 = sorted((p.T_S - p.TBAL_V[0], p.T_S - p.TBAL_V[1]))
    O = p.TBAL_OUT
    zf, zr = p.TBAL_FLOOR, p.TBAL_RAIL
    m.wbox(wf, s0, s1, 0.0, O, zf - 0.12, zf, "wood", skip="K")
    m.wbox(wf, s0, s1, O - 0.09, O, zr - 0.09, zr, "wood")
    for s in (s0, s1 - 0.09):
        m.wbox(wf, s, s + 0.09, 0.0, O - 0.09, zr - 0.09, zr, "wood", skip="KF")
    if m.lod > 0:
        m.wbox(wf, s0, s1, O - 0.05, O - 0.02, zf, zr - 0.09, "wood", skip="KTBLR")
        return
    n = 5
    for i in range(n):
        s = s0 + (s1 - s0 - 0.10) * i / (n - 1)
        m.wbox(wf, s, s + 0.10, O - 0.10, O, zf, zr - 0.09, "wood", skip="TB")
    k = int((s1 - s0) / 0.16)
    for i in range(1, k):
        s = s0 + (s1 - s0) * i / k
        m.wbox(wf, s - 0.02, s + 0.02, O - 0.065, O - 0.025, zf, zr - 0.09, "wood", skip="TB")
    for s in (s0 + 0.02, s1 - 0.06):
        for j in range(1, 6):
            o = (O - 0.1) * j / 6.0
            m.wbox(wf, s, s + 0.04, o - 0.02, o + 0.02, zf, zr - 0.09, "wood", skip="TB")
    tg.brackets(m, wf, [s0 + 0.12, (s0 + s1) / 2.0, s1 - 0.12], zf - 0.12, O - 0.06, 0.55)


# ------------------------------------------------------------------------------------------- gable front
def gable_front(m, p):
    """The false-front tile roof over the west gable: two planes with a deep verge, and the link bay's slope."""
    ze, zr = p.GF_EAVE_Z, p.GF_RIDGE_Z
    bu, vu = p.GF_BACK_U, p.GF_VERGE_U
    tile_roof(m, p, (bu, p.GF_N), (vu, p.GF_N), ze, p.GF_SLOPE, p.GF_HALF)
    a1 = p.FAC_U - vu
    b1 = p.TUR_N - p.GF_S
    tile_roof(m, p, (vu, p.GF_S), (bu, p.GF_S), ze, p.GF_SLOPE, p.GF_HALF,
              lo=[(0.0, 0.0), (a1 - 0.002, 0.0), (a1, b1), (bu - vu, b1)])
    m.ridge_tiles((bu, p.GF_AXIS, zr + 0.03), (vu, p.GF_AXIS, zr + 0.03), "roof", tex=p.ROOF_TEX)
    d = p.EAVE_DROP
    for v_e in (p.GF_N, p.GF_S):
        m.ridge_tiles((vu + 0.06, v_e, ze + 0.05), (vu + 0.06, p.GF_AXIS, zr + 0.05), "roof", r=0.10, tex=p.ROOF_TEX)
        m.poly([(vu, v_e, ze - d), (p.FAC_U, v_e, ze - d), (p.FAC_U, p.GF_AXIS, zr - d), (vu, p.GF_AXIS, zr - d)],
               "wood", (0, 0, -1))
    vf = geo.WF((vu, p.GF_N), (vu, p.GF_S))
    tg.rake_box(m, vf, 0.0, ze, p.GF_HALF, zr, -0.07, 0.02, 0.24, "wood", drop=0.26)
    tg.rake_box(m, vf, p.GF_HALF, zr, 2 * p.GF_HALF, ze, -0.07, 0.02, 0.24, "wood", drop=0.26)
    if m.lod == 0:   # beam ends under the verge
        ff = geo.WF((p.FAC_U, p.GF_N), (p.FAC_U, p.GF_S))
        for k in (-2, -1, 0, 1, 2):
            s = p.GF_HALF + k * (p.GF_HALF - 0.35) / 2.0
            zt = zr - p.GF_SLOPE * abs(s - p.GF_HALF) - d
            m.wbox(ff, s - 0.09, s + 0.09, 0.0, p.FAC_U - vu - 0.05, zt - 0.22, zt, "wood", skip="KT")
    # the back of the false front, above the flat roof
    zN, zT = ze - d, zr - p.GF_SLOPE * (p.GF_AXIS - p.TUR_N) - d
    zb = min(zN, zT) - 0.2
    m.poly([(bu, p.TUR_N, zb), (bu, p.GF_N, zb), (bu, p.GF_N, zN), (bu, p.GF_AXIS, zr - d), (bu, p.TUR_N, zT)],
           "stucco", (1, 0, 0))
    # link bay roof and the cheeks where it meets the gable front
    over = p.FAC_U - p.LINK_EAVE_U
    tile_roof(m, p, (p.LINK_EAVE_U, p.T_S), (p.LINK_EAVE_U, p.GF_N), p.LINK_EAVE_Z, p.LINK_SLOPE, p.LINK_RUN, over=over)

    def zl(u):
        return p.LINK_EAVE_Z + p.LINK_SLOPE * (u - p.LINK_EAVE_U)

    ux = p.LINK_EAVE_U + (ze - p.LINK_EAVE_Z) / p.LINK_SLOPE          # where the link roof passes the gable eave
    m.poly([(vu, p.GF_N, zl(vu) - 0.15), (ux, p.GF_N, ze), (vu, p.GF_N, ze)], "stucco", (0, 1, 0))
    m.poly([(ux, p.GF_N, ze), (bu, p.GF_N, ze + p.GF_SLOPE * 0.01), (bu, p.GF_N, zl(bu))], "stucco", (0, -1, 0))


# ------------------------------------------------------------------------------------------------ turret
def turret(m, p):
    """South-west turret: three more walls and a hipped tile roof (its west wall is part of the west front)."""
    zt = p.TUR_EAVE_Z - p.EAVE_DROP

    def arch(tag):
        return geo.Op(0.0, 0.90, zt - 2.35, zt - 0.85, kind="arch", fill="dark", depth=0.35, reveal="brick", tag=tag)

    walls = [("turret_s", geo.WF((p.FAC_U, p.TUR_S), (p.TUR_E, p.TUR_S)), p.SWB_EAVE_Z - 0.3),
             ("turret_e", geo.WF((p.TUR_E, p.TUR_S), (p.TUR_E, p.TUR_N)), p.DECK_Z - 0.3),
             ("turret_n", geo.WF((p.TUR_E, p.TUR_N), (p.FAC_U, p.TUR_N)), p.GF_EAVE_Z)]
    zb = p.GF_EAVE_Z + 0.35                    # brick and tile above this level
    for name, wf, z0 in walls:
        op = arch(name)
        op.s = wf.L / 2.0
        m.wall(wf, z0, zt, "stucco", [op] if zt - 2.6 > z0 else [], name=name)
        if zt - 2.6 > z0:
            turret_dress(m, p, wf, 0.0, wf.L, wf.L / 2.0, zt, max(zb, z0))
    u0, u1, v0, v1 = p.TUR_ROOF
    tg.hip_roof(m, u0, u1, v0, v1, p.TUR_EAVE_Z, p.TUR_RIDGE_Z, "roof", p.ROOF_TEX)
    z = p.TUR_EAVE_Z - 0.08
    m.poly([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], "wood", (0, 0, -1))


def turret_dress(m, p, wf, s0, s1, c, zt, zb):
    """Brick and tile facing of one turret wall between s0 and s1: brick field from zb, an arched opening at c in a
    brick ring, a band of white diamonds under the eave."""
    z_band = zt - 0.62
    z_sill, z_head = zt - 2.35, zt - 0.85
    r = 0.45
    spring = z_head - r
    ro = z_band - spring                      # the ring reaches the band
    kw = dict(out=0.02, top=False, bottom=False, ends=False)
    m.wall_band(wf, s0, c - ro, zb, z_band, "brick", **kw)
    m.wall_band(wf, c + ro, s1, zb, z_band, "brick", **kw)
    if z_sill > zb + 0.02:
        m.wall_band(wf, c - ro, c + ro, zb, z_sill, "brick", **kw)
    m.arch_ring(wf, c, spring, r, ro, "brick", out=0.02, legs_to=z_sill, tex=p.BRICK_TEX, rim=False)
    tg.spandrels(m, wf, c, spring, ro, z_band, "brick", 0.02)
    m.strip_band(wf, s0, s1, z_band, zt - 0.06, "trim", tx.DIAMONDS, out=0.035, strips=tx.STRIPS)
    m.wall_band(wf, c - r - 0.12, c + r + 0.12, z_sill - 0.10, z_sill, "trim", out=0.07)


# ------------------------------------------------------------------------- south-west block, south wing
def sw_block(m, p):
    """The lean-to south of the turret and the big west-facing tile slope ("plane A") behind it."""
    B = p.BOTTOM
    over = p.SWB_WALL_U - p.SWB_EAVE_U
    zw = wtop(p, p.SWB_EAVE_Z, p.SWB_SLOPE, over)
    # lean-to: west wall with three arched windows, south wall with a sloped coping
    wf = geo.WF((p.SWB_WALL_U, p.TUR_S), (p.SWB_WALL_U, p.SWB_S))
    ops = [geo.Op(wf.L / 2.0 + k * 1.25, 0.75, 1.55 + p.GRADE_Z, 3.25 + p.GRADE_Z, kind="arch", depth=0.2, bars=(1, 2),
                  frame=0.05, reveal="brick") for k in (-1, 0, 1)]
    m.wall(wf, B, zw, "stucco", ops, name="swblock_w")
    plinth(m, p, wf)
    m.poly([(p.SWB_WALL_U, p.TUR_S, B), (p.FAC_U, p.TUR_S, B), (p.FAC_U, p.TUR_S, zw), (p.SWB_WALL_U, p.TUR_S, zw)],
           "stucco", (0, 1, 0))
    sf = geo.WF((p.SWB_WALL_U, p.SWB_S), (p.PA_WALL_U, p.SWB_S))
    z1 = zw + p.SWB_SLOPE * sf.L + 0.45
    ops = [geo.Op(sf.L / 2.0, 0.70, 1.6 + p.GRADE_Z, 3.0 + p.GRADE_Z, kind="pointed", rise=0.25, depth=0.2, bars=(1, 2),
                  frame=0.05)]
    m.wall(sf, B, B, "stucco", ops, top=[(0.0, zw + 0.45), (sf.L, z1)], name="swblock_s")
    tg.rake_box(m, sf, -0.06, zw + 0.45 - 0.02, sf.L, z1, -0.30, 0.06, 0.12, "trim")
    m.poly([sf.P(0.0, zw - 0.3, -0.30), sf.P(sf.L, z1 - 0.75, -0.30), sf.P(sf.L, z1, -0.30), sf.P(0.0, zw + 0.45, -0.30)],
           "stucco", (0, 1, 0))
    plinth(m, p, sf)
    tile_roof(m, p, (p.SWB_EAVE_U, p.TUR_S), (p.SWB_EAVE_U, p.SWB_S - 0.30), p.SWB_EAVE_Z, p.SWB_SLOPE,
              p.PA_WALL_U - p.SWB_EAVE_U, over=over)
    # the wall behind, from the ground (south of the lean-to) up to the eave of plane A
    af = geo.WF((p.PA_WALL_U, p.TUR_S), (p.PA_WALL_U, p.PA_S))
    za = p.PA_EAVE_Z - p.EAVE_DROP
    m.wall(af, B, za, "stucco", name="planea_w")
    plinth(m, p, af, s0=p.TUR_S - p.SWB_S)
    # south-facing return to the south wing, under plane A
    rf = geo.WF((p.PA_WALL_U, p.PA_S), (p.SW_W_WALL, p.PA_S))
    zr1 = za + p.PA_SLOPE * rf.L
    m.wall(rf, B, B, "stucco", [rect_win(rf.L / 2.0, 0.9, 1.5 + p.GRADE_Z, 3.2 + p.GRADE_Z)],
           top=[(0.0, za), (rf.L, zr1)], name="planea_s")
    plinth(m, p, rf)
    # plane A itself, continuing south as the west slope of the south wing (hipped at its south end)
    L = p.TUR_S - p.SW_S_EAVE
    a1 = p.TUR_S - p.PA_S
    b1 = p.SW_W_EAVE - p.PA_EAVE_U
    kh = p.SW_SLOPE / p.PA_SLOPE
    hip = (p.PA_RUN - b1) / kh
    tile_roof(m, p, (p.PA_EAVE_U, p.TUR_S), (p.PA_EAVE_U, p.SW_S_EAVE), p.PA_EAVE_Z, p.PA_SLOPE, p.PA_RUN,
              lo=[(0.0, 0.0), (a1 - 0.002, 0.0), (a1, b1), (L, b1)], hi=[(0.0, p.PA_RUN), (L - hip, p.PA_RUN), (L, b1)])
    tg.soffit(m, (p.SW_W_EAVE, p.PA_S), (p.SW_W_EAVE, p.SW_S_EAVE), p.PA_EAVE_Z + p.PA_SLOPE * b1, p.PA_SLOPE,
              p.SW_W_WALL - p.SW_W_EAVE, "wood", drop=p.EAVE_DROP)


def south_wing(m, p):
    """The two-storey block at the south-west: walls on three sides, tile slopes rising to the flat roof."""
    B = p.BOTTOM
    g = p.GRADE_Z
    zw_w = wtop(p, p.PA_EAVE_Z + p.PA_SLOPE * (p.SW_W_EAVE - p.PA_EAVE_U), p.PA_SLOPE, p.SW_W_WALL - p.SW_W_EAVE)
    zw_s = wtop(p, p.SW_EAVE_Z, p.SW_SLOPE, p.SW_S_WALL - p.SW_S_EAVE)
    zw_e = wtop(p, p.SW_EAVE_Z, p.SW_SLOPE, p.SW_E_EAVE - p.SW_E_WALL)
    wf = geo.WF((p.SW_W_WALL, p.PA_S), (p.SW_W_WALL, p.SW_S_WALL))
    m.wall(wf, B, ZSPLIT, "stucco", [rect_win(wf.L / 2.0, 1.0, 1.5 + g, 3.4 + g)], name="swing_w_g")
    m.wall(wf, ZSPLIT, zw_w, "stucco", [rect_win(wf.L / 2.0, 1.0, 5.5 + g, 7.4 + g)], name="swing_w_u")
    plinth(m, p, wf)
    sf = geo.WF((p.SW_W_WALL, p.SW_S_WALL), (p.SW_E_WALL, p.SW_S_WALL))
    xs = [sf.L * (i + 0.5) / 4.0 for i in range(4)]
    m.wall(sf, B, ZSPLIT, "stucco", [rect_win(s, 1.15, 1.5 + g, 3.5 + g) for s in xs], name="swing_s_g")
    m.wall(sf, ZSPLIT, zw_s, "stucco", [rect_win(s, 1.15, 5.5 + g, 7.5 + g) for s in xs], name="swing_s_u")
    plinth(m, p, sf)
    frieze(m, p, sf, zw_s)
    ef = geo.WF((p.SW_E_WALL, p.SW_S_WALL), (p.SW_E_WALL, p.SA_WALL))
    m.wall(ef, B, ZSPLIT, "stucco", [geo.Op(ef.L / 2.0, 1.2, p.SWING_DOOR_SILL, 2.3 + g, fill="door", bars=(1, 0),
                                            depth=0.2, tag="door_swing_e")], name="swing_e_g")
    stoop(m, p, ef, ef.L / 2.0, 1.2, p.SWING_DOOR_SILL, tag="door_swing_e")
    m.wall(ef, ZSPLIT, zw_e, "stucco", [rect_win(ef.L / 2.0, 1.0, 5.5 + g, 7.4 + g)], name="swing_e_u")
    plinth(m, p, ef, gaps=[(ef.L / 2.0 - 0.6, ef.L / 2.0 + 0.6)])
    # south slope (hipped both ends) and the east hip
    r = p.SW_RUN
    kh = p.SW_SLOPE / p.PA_SLOPE
    L = p.SW_E_EAVE - p.SW_W_EAVE
    tile_roof(m, p, (p.SW_W_EAVE, p.SW_S_EAVE), (p.SW_E_EAVE, p.SW_S_EAVE), p.SW_EAVE_Z, p.SW_SLOPE, r,
              hi=[(0.0, 0.0), (r * kh, r), (L - r, r), (L, 0.0)], over=p.SW_S_WALL - p.SW_S_EAVE)
    L = p.SA_EAVE - p.SW_S_EAVE
    tile_roof(m, p, (p.SW_E_EAVE, p.SW_S_EAVE), (p.SW_E_EAVE, p.SA_EAVE), p.SW_EAVE_Z, p.SW_SLOPE, r,
              hi=[(0.0, 0.0), (min(r, L), min(r, L)), (L, r)], over=p.SW_E_EAVE - p.SW_E_WALL)
    hip_tiles(m, p, (p.SW_W_EAVE, p.SW_S_EAVE, p.SW_EAVE_Z), (p.PA_TOP_U, p.SW_TOP_V, p.DECK_Z))
    hip_tiles(m, p, (p.SW_E_EAVE, p.SW_S_EAVE, p.SW_EAVE_Z), (p.SE_HIP_TOP_U, p.SW_TOP_V, p.DECK_Z))


# ------------------------------------------------------------------------------------------- north range
def north_range(m, p):
    """The two-storey range east of the tower: north and east walls, tile slopes on both."""
    B = p.BOTTOM
    g = p.GRADE_Z
    zn = wtop(p, p.NR_EAVE_Z, p.NR_SLOPE, p.NR_N_EAVE - p.NR_N_WALL)
    ze = wtop(p, p.NR_EAVE_Z, p.NR_SLOPE, p.NR_E_EAVE - p.NR_E_WALL)
    nf = geo.WF((p.NR_E_WALL, p.NR_N_WALL), (p.T_E, p.NR_N_WALL))
    L = nf.L
    low = [rect_win(s, 1.10, 1.5 + g, 3.5 + g) for s in (L * 0.17, L * 0.40, L * 0.63, L * 0.86)]
    m.wall(nf, B, ZSPLIT, "stucco", low, name="nrange_n_g")
    up = [geo.Op(L * 0.20, 2.30, 5.25 + g, 8.30 + g, kind="arch", depth=0.22, bars=(3, 4), frame=0.06, reveal="brick")]
    up += [rect_win(s, 1.0, 5.5 + g, 7.5 + g) for s in (L * 0.50, L * 0.69, L * 0.88)]
    m.wall(nf, ZSPLIT, zn, "stucco", up, name="nrange_n_u")
    plinth(m, p, nf)
    frieze(m, p, nf, zn)
    ef = geo.WF((p.NR_E_WALL, p.NA_WALL), (p.NR_E_WALL, p.NR_N_WALL))
    sd = ef.L * 0.62
    m.wall(ef, B, ZSPLIT, "stucco", [geo.Op(sd, 1.5, p.DOOR_SILL, 2.4 + g, fill="door", bars=(2, 0), depth=0.2,
                                            tag="door_nrange_e")], name="nrange_e_g")
    stoop(m, p, ef, sd, 1.5, tag="door_nrange_e")
    m.wall(ef, ZSPLIT, ze, "stucco", [rect_win(sd, 1.0, 5.5 + g, 7.5 + g)], name="nrange_e_u")
    plinth(m, p, ef, gaps=[(sd - 0.75, sd + 0.75)])
    r = p.NR_RUN
    L = p.NR_E_EAVE - p.T_E
    tile_roof(m, p, (p.NR_E_EAVE, p.NR_N_EAVE), (p.T_E, p.NR_N_EAVE), p.NR_EAVE_Z, p.NR_SLOPE, r,
              hi=[(0.0, 0.0), (r, r), (L, r)], over=p.NR_N_EAVE - p.NR_N_WALL)
    L = p.NR_N_EAVE - p.NA_EAVE
    tile_roof(m, p, (p.NR_E_EAVE, p.NA_EAVE), (p.NR_E_EAVE, p.NR_N_EAVE), p.NR_EAVE_Z, p.NR_SLOPE, r,
              hi=[(0.0, r), (L - r, r), (L, 0.0)], over=p.NR_E_EAVE - p.NR_E_WALL)
    hip_tiles(m, p, (p.NR_E_EAVE, p.NR_N_EAVE, p.NR_EAVE_Z), (p.NE_HIP_TOP_U, p.N_TOP_V, p.DECK_Z))


# ------------------------------------------------------------------------------------- auditorium aisles
def flank(m, p, wf, u_of, zw, name):
    """One auditorium flank wall: a tall round-arched window over an exit door in each bay, battered buttresses
    between the bays, a tile band under the deep eave."""
    g = p.GRADE_Z
    wins = sorted(u_of(u) for u in p.FLANK_WIN_U)
    wins = [s for s in wins if 1.3 < s < wf.L - 1.3]
    zsplit = p.FLANK_WIN_Z[0] - 0.22
    doors = [geo.Op(s, p.FLANK_DOOR[0], p.DOOR_SILL, g + p.FLANK_DOOR[1], fill="door", bars=(2, 0), depth=0.22,
                    tag="door_%s_%d" % (name, i + 1)) for i, s in enumerate(wins)]
    m.wall(wf, p.BOTTOM, zsplit, "stucco", doors, name=name + "_g")
    for i, s in enumerate(wins):
        stoop(m, p, wf, s, p.FLANK_DOOR[0], tag="door_%s_%d" % (name, i + 1))
    ops = [geo.Op(s, p.FLANK_WIN_W, p.FLANK_WIN_Z[0], p.FLANK_WIN_Z[1], kind="arch", depth=0.26, bars=(3, 6), frame=0.06,
                  reveal="brick") for s in wins]
    m.wall(wf, zsplit, zw, "stucco", ops, name=name + "_u")
    r = p.FLANK_WIN_W / 2.0
    for s in wins:
        m.wall_band(wf, s - r - 0.25, s + r + 0.25, p.FLANK_WIN_Z[0] - 0.14, p.FLANK_WIN_Z[0], "brick", out=0.07)
        if m.lod == 0:
            m.arch_ring(wf, s, p.FLANK_WIN_Z[1] - r, r, r + 0.22, "brick", out=0.03, tex=p.BRICK_TEX)
    plinth(m, p, wf, gaps=[(s - p.FLANK_DOOR[0] / 2.0 - 0.02, s + p.FLANK_DOOR[0] / 2.0 + 0.02) for s in wins])
    frieze(m, p, wf, zw, h=0.60)
    for u in p.FLANK_BUTT_U:
        s = u_of(u)
        if 0.45 < s < wf.L - 0.45:
            buttress(m, p, wf, s, p.FLANK_WIN_Z[1] + 0.9)


def aisles(m, p):
    B = p.BOTTOM
    g = p.GRADE_Z
    ue = p.AUD_E + 0.25                       # tile verge beyond the east end walls
    # north aisle
    over = p.NA_EAVE - p.NA_WALL
    zw = wtop(p, p.NA_EAVE_Z, p.NA_SLOPE, over)
    nf = geo.WF((p.AUD_E, p.NA_WALL), (p.NR_E_WALL, p.NA_WALL))
    flank(m, p, nf, lambda u: p.AUD_E - u, zw, "naisle")
    run = p.NA_EAVE - p.AUD_N
    tile_roof(m, p, (ue, p.NA_EAVE), (p.NR_E_WALL, p.NA_EAVE), p.NA_EAVE_Z, p.NA_SLOPE, run, over=over)
    ztop = wtop(p, p.NA_EAVE_Z, p.NA_SLOPE, run)
    ef = geo.WF((p.AUD_E, p.AUD_N), (p.AUD_E, p.NA_WALL))
    m.wall(ef, B, B, "stucco", [geo.Op(ef.L / 2.0, 1.3, p.DOOR_SILL, 2.3 + g, fill="door", bars=(1, 0), depth=0.2,
                                       tag="door_naisle_e")], top=[(0.0, ztop), (ef.L, zw)], name="naisle_e")
    stoop(m, p, ef, ef.L / 2.0, 1.3, tag="door_naisle_e")
    m.poly([(p.AUD_E, p.NA_WALL, zw - 0.9), (p.AUD_E, p.NA_EAVE, p.NA_EAVE_Z - p.EAVE_DROP - 0.3),
            (p.AUD_E, p.NA_EAVE, p.NA_EAVE_Z - p.EAVE_DROP), (p.AUD_E, p.NA_WALL, zw)], "wood", (1, 0, 0))
    # its west end shows above the flat roof
    m.poly([(p.NR_E_WALL, p.AUD_N, p.DECK_Z - 0.1), (p.NR_E_WALL, p.NA_EAVE, p.DECK_Z - 0.1),
            (p.NR_E_WALL, p.NA_EAVE, p.NA_EAVE_Z), (p.NR_E_WALL, p.AUD_N, p.NA_EAVE_Z + p.NA_SLOPE * run)],
           "stucco", (-1, 0, 0))
    # south aisle
    over = p.SA_WALL - p.SA_EAVE
    zw = wtop(p, p.SA_EAVE_Z, p.SA_SLOPE, over)
    sf = geo.WF((p.SW_E_WALL, p.SA_WALL), (p.AUD_E, p.SA_WALL))
    flank(m, p, sf, lambda u: u - p.SW_E_WALL, zw, "saisle")
    run = p.AUD_S - p.SA_EAVE
    tile_roof(m, p, (p.SW_E_WALL, p.SA_EAVE), (ue, p.SA_EAVE), p.SA_EAVE_Z, p.SA_SLOPE, run, over=over)
    ztop = wtop(p, p.SA_EAVE_Z, p.SA_SLOPE, run)
    ef = geo.WF((p.AUD_E, p.SA_WALL), (p.AUD_E, p.AUD_S))
    m.wall(ef, B, B, "stucco", [geo.Op(ef.L / 2.0, 1.3, p.DOOR_SILL, 2.3 + g, fill="door", bars=(1, 0), depth=0.2,
                                       tag="door_saisle_e")], top=[(0.0, zw), (ef.L, ztop)], name="saisle_e")
    stoop(m, p, ef, ef.L / 2.0, 1.3, tag="door_saisle_e")
    m.poly([(p.AUD_E, p.SA_WALL, zw - 0.9), (p.AUD_E, p.SA_EAVE, p.SA_EAVE_Z - p.EAVE_DROP - 0.3),
            (p.AUD_E, p.SA_EAVE, p.SA_EAVE_Z - p.EAVE_DROP), (p.AUD_E, p.SA_WALL, zw)], "wood", (1, 0, 0))
    m.poly([(p.SW_E_WALL, p.AUD_S, p.DECK_Z - 0.1), (p.SW_E_WALL, p.SA_EAVE, p.DECK_Z - 0.1),
            (p.SW_E_WALL, p.SA_EAVE, p.SA_EAVE_Z), (p.SW_E_WALL, p.AUD_S, p.SA_EAVE_Z + p.SA_SLOPE * run)],
           "stucco", (-1, 0, 0))


def auditorium(m, p):
    """The hall's upper walls and flat roof with its parapet and three vents."""
    t = 0.30
    zi = p.INSIDE_Z          # below this the hall belongs to the interior model: the roofs hide it from outside
    m.box(p.AUD_W, p.AUD_E, p.AUD_S, p.AUD_N, zi, p.AUD_Z, "stucco", skip="BE", top="deck")
    m.poly([(p.AUD_E, p.AUD_S, p.BOTTOM), (p.AUD_E, p.AUD_N, p.BOTTOM), (p.AUD_E, p.AUD_N, p.AUD_Z),
            (p.AUD_E, p.AUD_S, p.AUD_Z)], "stucco", (1, 0, 0))
    z0, z1 = p.AUD_Z - 0.02, p.AUD_PARAPET
    m.box(p.AUD_W, p.AUD_E, p.AUD_S, p.AUD_S + t, z0, z1, "trim", skip="B")
    m.box(p.AUD_W, p.AUD_E, p.AUD_N - t, p.AUD_N, z0, z1, "trim", skip="B")
    m.box(p.AUD_W, p.AUD_W + t, p.AUD_S + t, p.AUD_N - t, z0, z1, "trim", skip="BSN")
    m.box(p.AUD_E - t, p.AUD_E, p.AUD_S + t, p.AUD_N - t, z0, z1, "trim", skip="BSN")
    for u in p.VENT_U:
        m.box(u - 0.8, u + 0.8, p.VENT_V - 0.8, p.VENT_V + 0.8, p.AUD_Z, p.VENT_Z, "trim", skip="B", top="deck")


# ------------------------------------------------------------------------------------------- stage house
def stage(m, p):
    B = p.BOTTOM
    g = p.GRADE_Z
    d = p.EAVE_DROP
    zs_n = wtop(p, p.ST_EAVE_Z, p.ST_SLOPE, p.ST_EAVE_N - p.ST_N)
    zs_s = wtop(p, p.ST_EAVE_Z, p.ST_SLOPE, p.ST_S - p.ST_EAVE_S)
    zln_w = wtop(p, p.LN_EAVE_Z, p.LN_SLOPE, p.LN_EAVE - p.LN_WALL)
    zln_t = wtop(p, p.LN_EAVE_Z, p.LN_SLOPE, p.LN_EAVE - p.ST_N)
    zls_w = wtop(p, p.LS_EAVE_Z, p.LS_SLOPE, p.LS_WALL - p.LS_EAVE)
    zls_t = wtop(p, p.LS_EAVE_Z, p.LS_SLOPE, p.ST_S - p.LS_EAVE)
    # east wall: the stage gable between the ends of the two lean-tos
    ef = geo.WF((p.ST_E, p.LS_WALL), (p.ST_E, p.LN_WALL))
    sa, sb = p.ST_S - p.LS_WALL, p.ST_N - p.LS_WALL
    sr = p.ST_RIDGE_V - p.LS_WALL
    top = [(0.0, zls_w), (sa - 0.001, zls_t), (sa, zs_s), (sr, p.ST_RIDGE_Z - d), (sb, zs_n), (sb + 0.001, zln_t),
           (ef.L, zln_w)]
    stoop(m, p, ef, sr, 2.6, tag="door_stage_e")
    ops = [geo.Op(sr, 2.6, p.DOOR_SILL, 3.3 + g, fill="door", bars=(2, 0), depth=0.25, tag="door_stage_e"),
           rect_win(sr - 3.6, 1.0, 1.6 + g, 3.2 + g), rect_win(sr + 3.6, 1.0, 1.6 + g, 3.2 + g)]
    m.wall(ef, B, ZSPLIT, "stucco", ops, name="stage_e_g")
    ops = [rect_win(sr + k * 2.4, 0.9, 5.6 + g, 7.2 + g) for k in (-1, 0, 1)]
    m.wall(ef, ZSPLIT, ZSPLIT, "stucco", ops, top=[(s, max(z, ZSPLIT)) for s, z in top], name="stage_e_u")
    plinth(m, p, ef, gaps=[(sr - 1.3, sr + 1.3)])
    # stage walls above the lean-tos
    m.wall(geo.WF((p.ST_E, p.ST_N), (p.AUD_E, p.ST_N)), zln_t - 0.3, zs_n, "stucco", name="stage_n")
    m.wall(geo.WF((p.AUD_E, p.ST_S), (p.ST_E, p.ST_S)), zls_t - 0.3, zs_s, "stucco", name="stage_s")
    # lean-to walls
    nf = geo.WF((p.ST_E, p.LN_WALL), (p.AUD_E, p.LN_WALL))
    m.wall(nf, B, zln_w, "stucco", [geo.Op(nf.L * 0.5, 1.1, p.DOOR_SILL, 2.2 + g, fill="door", bars=(1, 0), depth=0.2,
                                           tag="door_leanto_n")], name="leanto_n")
    stoop(m, p, nf, nf.L * 0.5, 1.1, tag="door_leanto_n")
    plinth(m, p, nf, gaps=[(nf.L * 0.5 - 0.6, nf.L * 0.5 + 0.6)])
    sf = geo.WF((p.AUD_E, p.LS_WALL), (p.ST_E, p.LS_WALL))
    m.wall(sf, B, zls_w, "stucco", [geo.Op(sf.L * 0.62, 1.1, p.DOOR_SILL, 2.2 + g, fill="door", bars=(1, 0), depth=0.2,
                                           tag="door_leanto_s")], name="leanto_s")
    stoop(m, p, sf, sf.L * 0.62, 1.1, tag="door_leanto_s")
    plinth(m, p, sf, gaps=[(sf.L * 0.62 - 0.6, sf.L * 0.62 + 0.6)])
    # roofs
    ue = p.ST_E + 0.30
    tile_roof(m, p, (ue, p.ST_EAVE_N), (p.AUD_E, p.ST_EAVE_N), p.ST_EAVE_Z, p.ST_SLOPE, p.ST_HALF,
              over=p.ST_EAVE_N - p.ST_N)
    a1 = p.SET_U[1] - p.AUD_E
    b1 = p.SET_V[1] - p.ST_EAVE_S
    tile_roof(m, p, (p.AUD_E, p.ST_EAVE_S), (ue, p.ST_EAVE_S), p.ST_EAVE_Z, p.ST_SLOPE, p.ST_HALF,
              lo=[(0.0, b1), (a1, b1), (a1 + 0.002, 0.0), (ue - p.AUD_E, 0.0)], over=p.ST_S - p.ST_EAVE_S)
    m.ridge_tiles((p.AUD_E, p.ST_RIDGE_V, p.ST_RIDGE_Z + 0.03), (ue, p.ST_RIDGE_V, p.ST_RIDGE_Z + 0.03), "roof",
                  tex=p.ROOF_TEX)
    vf = geo.WF((ue, p.ST_EAVE_S), (ue, p.ST_EAVE_N))
    tg.rake_box(m, vf, 0.0, p.ST_EAVE_Z, p.ST_HALF, p.ST_RIDGE_Z, -0.32, 0.02, 0.20, "wood", drop=0.22)
    tg.rake_box(m, vf, p.ST_HALF, p.ST_RIDGE_Z, 2 * p.ST_HALF, p.ST_EAVE_Z, -0.32, 0.02, 0.20, "wood", drop=0.22)
    u0, u1, v0, v1, zc = p.ST_CAP
    m.box(u0, u1, v0, v1, p.ST_RIDGE_Z - 1.2, zc, "stucco", skip="B", top="deck")
    ue = p.ST_E + 0.20
    tile_roof(m, p, (ue, p.LN_EAVE), (p.AUD_E, p.LN_EAVE), p.LN_EAVE_Z, p.LN_SLOPE, p.LN_EAVE - p.ST_N,
              over=p.LN_EAVE - p.LN_WALL)
    run = p.ST_S - p.LS_EAVE
    b1 = p.SET_V[0] - p.LS_EAVE
    tile_roof(m, p, (p.AUD_E, p.LS_EAVE), (ue, p.LS_EAVE), p.LS_EAVE_Z, p.LS_SLOPE, run,
              hi=[(0.0, b1), (a1, b1), (a1 + 0.002, run), (ue - p.AUD_E, run)], over=p.LS_WALL - p.LS_EAVE)
    # the chimney-like turret at the south-east corner of the hall
    zt = p.SET_EAVE_Z - d
    u0, u1 = p.SET_U
    v0, v1 = p.SET_V
    ring = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for i, nm in enumerate(("s", "e", "n", "w")):
        wf = geo.WF(ring[i], ring[(i + 1) % 4])
        ops = [geo.Op(wf.L / 2.0, 0.30, zt - 1.7, zt - 0.6, fill="dark", depth=0.15, tag="seturret_" + nm)]
        m.wall(wf, p.LS_EAVE_Z, zt, "stucco", ops, name="seturret_" + nm)
    r0, r1, r2, r3 = p.SET_ROOF
    tg.hip_roof(m, r0, r1, r2, r3, p.SET_EAVE_Z, p.SET_RIDGE_Z, "roof", p.ROOF_TEX)
    z = p.SET_EAVE_Z - 0.08
    m.poly([(r0, r2, z), (r1, r2, z), (r1, r3, z), (r0, r3, z)], "wood", (0, 0, -1))


# -------------------------------------------------------------------------------------------- flat roofs
def deck(m, p):
    """The flat roof behind the tile slopes: one prism whose sides close the gaps above the slopes."""
    ring = [(p.PA_TOP_U, p.SW_TOP_V), (p.SE_HIP_TOP_U, p.SW_TOP_V), (p.SE_HIP_TOP_U, p.SA_EAVE), (p.SW_E_WALL, p.SA_EAVE),
            (p.SW_E_WALL, p.AUD_S), (p.AUD_W, p.AUD_S), (p.AUD_W, p.AUD_N), (p.NR_E_WALL, p.AUD_N),
            (p.NR_E_WALL, p.NA_EAVE), (p.NE_HIP_TOP_U, p.NA_EAVE), (p.NE_HIP_TOP_U, p.N_TOP_V), (p.T_E, p.N_TOP_V),
            (p.T_E, p.T_S), (p.LINK_TOP_U, p.T_S), (p.LINK_TOP_U, p.GF_N), (p.GF_BACK_U, p.GF_N), (p.GF_BACK_U, p.TUR_N),
            (p.TUR_E, p.TUR_N), (p.TUR_E, p.TUR_S), (p.PA_TOP_U, p.TUR_S)]
    # Skirts only where a lower tile slope leaves a gap under the flat roof, and never below INSIDE_Z next to the
    # hall or the lobby (edge i runs from ring[i] to ring[i + 1]).
    every = set(range(len(ring)))
    m.prism(ring, p.INSIDE_Z, p.DECK_Z, "stucco", top="deck", skip=every - {3, 7, 14, 15})
    m.prism(ring, p.DECK_Z - 2.0, p.DECK_Z, "stucco", skip=every - {2, 8})
    m.prism(ring, p.PA_EAVE_Z - 0.15, p.DECK_Z, "stucco", skip=every - {18})
    # roof plant seen in the lidar
    for u0, u1, v0, v1, h in p.HVAC:
        m.box(u0, u1, v0, v1, p.DECK_Z, p.DECK_Z + h, "trim", skip="B", top="deck")
