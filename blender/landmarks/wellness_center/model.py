"""Shape of the Student Wellness Center in its grid: u = out of the main front (bearing 59), v = along it to the north
(bearing 329), z = meters above baseY. Walls stand on the mapped outline, heights come from lidar, facade parts from the
architect's photos. Left of the front (seen from the walk) is south, -v."""
import kit
from lib.geo import WF

OSM_ID = 411545037
NAME = "wellness_center"

BOT = -0.9                                   # all walls go this far down
ROOF, TOP, TOWER = 13.7, 14.75, 17.5
W0, W1, NS = -16.4, -13.25, 0.15             # west walls and where they step
S0, N1, N0 = -28.1, 26.95, 29.85             # south wall, north wall of the upper floors, north edge of the low part
MID, CREAM, GT, PF = 12.08, 15.36, 15.65, 16.6      # planes of the front: glass middle, cream part, grey tower, portal
T0, T1, TS, TN = 0.9, 8.8, -31.9, -27.6      # south tower: u, v
GLASS = 11.0                                 # set-back glass of the ground floor
BOXF, BOXS, BOXN = 13.78, -31.23, -18.42     # glass box
V_RET = -28.4
GV0, GV1, PV0, PV1 = -2.65, 1.85, 1.85, 9.8  # grey tower and portal along v
J0, JH = 0.6, 1.2                            # panel courses of the grey towers
FINS = [10.42 + 2.9 * k for k in range(6)]
FLOOR = 0.05
DOORS = []                                   # (name, u, v, outward, width, floor, head)

GUESSED = ["back (239), north end (329) and west half of the south end: same cream wall with slots, fins and crimson band",
           "service doors at the back", "rooms behind the glass", "roof equipment (position from lidar, shape simple)",
           "low part along the north end taken as solid"]


def pan(m, wf, s0, s1, z0, z1, mat, pw=2.4, ph=JH, js=None, jz=J0, out=0.0):
    """Flat panels: joints every pw from js and every ph from jz."""
    if s1 - s0 < 1e-4 or z1 - z0 < 1e-4:
        return
    with m.pmap(wf, pw, ph, s0 if js is None else js, jz, mat):
        m.s.poly([wf.P(s0, z0, out), wf.P(s1, z0, out), wf.P(s1, z1, out), wf.P(s0, z1, out)], mat, wf.n3())


def pbox(m, u0, u1, v0, v1, z0, z1, mat, skip="", pw=2.4, ph=None, top=None, bottom=None):
    """Box of panels, one course high unless ph is given."""
    ph = ph or (z1 - z0)
    for k, a, b in (("S", (u0, v0), (u1, v0)), ("E", (u1, v0), (u1, v1)), ("N", (u1, v1), (u0, v1)), ("W", (u0, v1), (u0, v0))):
        if k not in skip:
            wf = WF(a, b)
            pan(m, wf, 0, wf.L, z0, z1, mat, wf.L / max(1, round(wf.L / pw)), ph, jz=z0)
    for k, z, up in (("T", z1, True), ("B", z0, False)):
        if k not in skip:
            mt = (top if up else bottom) or mat
            along = u1 - u0 > v1 - v0
            L = max(u1 - u0, v1 - v0)
            with m.hmap((u0, v0) if along else (u1, v0), 0.0 if along else 1.5707963, L / max(1, round(L / pw)), max(0.3, min(u1 - u0, v1 - v0)), mt):
                m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z, mt, up)


def holes_wall(m, wf, s0, s1, z0, z1, mat, holes, pw, ph, jz):
    """Panel wall with rectangular openings (s0, s1, z0, z1)."""
    with m.pmap(wf, pw, ph, s0, jz, mat):
        m._row(wf, s0, s1, z0, z1, mat, holes, None)


def recess(m, wf, a, b, z0, z1, d, reveal, glass="glass_solid", frame="metal", mull=(), trans=()):
    """Opening with reveals, dark glass and a slim frame."""
    S = m.s
    if m.lod:
        S.poly([wf.P(a, z0), wf.P(b, z0), wf.P(b, z1), wf.P(a, z1)], glass, wf.n3())
        return
    S.poly([wf.P(a, z0, -d), wf.P(b, z0, -d), wf.P(b, z1, -d), wf.P(a, z1, -d)], glass, wf.n3())
    n, t = wf.n3(), wf.d3()
    S.poly([wf.P(a, z0), wf.P(a, z1), wf.P(a, z1, -d), wf.P(a, z0, -d)], reveal, t)
    S.poly([wf.P(b, z0), wf.P(b, z1), wf.P(b, z1, -d), wf.P(b, z0, -d)], reveal, (-t[0], -t[1], 0))
    S.poly([wf.P(a, z0), wf.P(b, z0), wf.P(b, z0, -d), wf.P(a, z0, -d)], reveal, (0, 0, 1))
    S.poly([wf.P(a, z1), wf.P(b, z1), wf.P(b, z1, -d), wf.P(a, z1, -d)], reveal, (0, 0, -1))
    f = 0.05
    for x in (a, *mull, b):
        x0 = min(max(x - f / 2, a), b - f)
        S.wbox(wf, x0, x0 + f, -d, -d + 0.05, z0, z1, frame, skip="KTB")
    for z in (z0, *trans, z1 - f):
        S.wbox(wf, a, b, -d, -d + 0.045, z, z + f, frame, skip="KLR")


def slab_text(m, wf, s, z, text, h, mat, out, thick=0.03):
    """Plain metal letters from Blender's built-in font, starting at s, baseline z, capital height h."""
    if m.lod:
        return
    import bpy
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.size, cu.resolution_u, cu.space_character = text, h / 0.729, 2, 1.06
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    pts = [(v.co.x + s, v.co.y + z) for v in me.vertices]
    edges = {}
    for p in me.polygons:
        q = list(p.vertices)
        flip = p.normal.z < 0
        q = q[::-1] if flip else q
        m.s.poly([wf.P(*pts[i], out + thick) for i in q], mat, wf.n3())
        for a, b in zip(q, q[1:] + q[:1]):
            edges[(a, b)] = edges.get((a, b), 0) + 1
    for (a, b) in edges:
        if (b, a) not in edges:
            (x0, y0), (x1, y1) = pts[a], pts[b]
            d = wf.d
            nn = (d[0] * (y1 - y0), d[1] * (y1 - y0), -(x1 - x0))
            m.s.poly([wf.P(x0, y0, out - 0.02), wf.P(x1, y1, out - 0.02), wf.P(x1, y1, out + thick), wf.P(x0, y0, out + thick)], mat, nn)
    w = max(p[0] for p in pts) - s
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return w


def parapet(m, wf, s0, s1, z, back=True, cap=True):
    """Dark cap on a wall top and the inside of the parapet down to the roof."""
    S = m.s
    if cap:
        S.wbox(wf, s0, s1, -0.36, 0.05, z - 0.02, z + 0.07, "cap", skip="" if m.lod == 0 else "KLRB")
    if back:
        S.poly([wf.P(s0, ROOF - 0.05, -0.32), wf.P(s1, ROOF - 0.05, -0.32), wf.P(s1, z, -0.32), wf.P(s0, z, -0.32)], "roof", (-wf.n[0], -wf.n[1], 0))


# -------------------------------------------------------------------------------------------------------- the parts
def south_tower(m):
    s = WF((T0, TS), (T1, TS))
    c = (0.0, 2.3, 3.0, 5.4, T1 - T0)                                  # C | slot | B | A
    dark = {0: [(4.2, 6.6), (13.8, 15.0)], 2: [(1.8, 5.4), (11.4, 15.0)], 3: [(4.2, 5.4), (11.4, 12.6)]}
    for k in (0, 2, 3):
        column(m, s, c[k], c[k + 1], BOT, TOWER, dark[k])
    column(m, s, c[1], c[2], BOT, 1.8, [])
    column(m, s, c[1], c[2], 13.8, TOWER, [])
    recess(m, s, c[1], c[2], 1.8, 13.8, 0.12, "metal", mull=(), trans=(4.2, 5.4, 8.6, 9.8, 12.6))
    if not m.lod:
        for a, b in ((4.25, 5.4), (8.65, 9.8), (12.65, 13.75)):         # solid pieces of the slot
            pan(m, s, c[1] + 0.05, c[2] - 0.05, a, b, "grey", 1.0, 3.0, out=-0.08)
    e = WF((T1, TS), (T1, TN))
    d0, d1, dh = 2.0, 3.95, 2.45
    for a, b, dk in ((0.0, 2.0, [(4.2, 5.4), (11.4, 12.6)]), (d1, e.L, [])):
        column(m, e, a, b, BOT, TOWER, dk)
    column(m, e, d0, d1, 2.95, TOWER, [])
    pan(m, e, d0, d1, BOT, FLOOR, "grey", 2.0)
    pan(m, e, d0, d1, dh, 2.95, "crimson", 3.0, 3.0, jz=0)
    m.door_unit(e, d0, d1, FLOOR, dh, "WC_Door_Tower", leaves=2, mat="metal", glass="glass")
    if not m.lod:
        with m.s.on("WC_Inside"):
            m.s.poly([e.P(d0, 0, -2.0), e.P(d1, 0, -2.0), e.P(d1, 3, -2.0), e.P(d0, 3, -2.0)], "in_wall", e.n3())
            m.s.poly([e.P(d0, FLOOR), e.P(d1, FLOOR), e.P(d1, FLOOR, -2), e.P(d0, FLOOR, -2)], "in_floor", (0, 0, 1))
            m.s.poly([e.P(d0, dh), e.P(d1, dh), e.P(d1, dh, -2), e.P(d0, dh, -2)], "in_ceiling", (0, 0, -1))
            for x, sg in ((d0, 1), (d1, -1)):
                m.s.poly([e.P(x, 0), e.P(x, 0, -2), e.P(x, 3, -2), e.P(x, 3)], "in_wall", (0, sg, 0))
    DOORS.append(("stair door in the south tower", *e.P((d0 + d1) / 2, 0)[:2], (1, 0), d1 - d0, FLOOR, dh))
    w = WF((T0, TN), (T0, TS))
    column(m, w, 0.0, w.L, BOT, TOWER, [(4.2, 6.6), (13.8, 15.0)])
    n = WF((T1, TN), (T0, TN))
    column(m, n, 0.0, n.L, ROOF - 0.1, TOWER, [])
    ring = [(T0, TS), (T1, TS), (T1, TN), (T0, TN)]
    for f in (s, e, n, w):
        m.s.wbox(f, 0, f.L, -0.3, 0.06, TOWER - 0.02, TOWER + 0.07, "cap")
    m.flat(ring, TOWER - 0.05, "roof")


def column(m, wf, s0, s1, z0, z1, dark):
    """One panel column of a grey tower with darker courses."""
    zs = sorted({z0, z1} | {z for d in dark for z in d})
    for a, b in zip(zs[:-1], zs[1:]):
        dk = any(d[0] <= (a + b) / 2 <= d[1] for d in dark)
        pan(m, wf, s0, s1, a, b, "slate" if dk else "grey", s1 - s0, JH, js=s0)


def storefront(m, v0, v1, u, gaps=(), step=1.25, z1=3.62, top_band=(2.78, 3.08)):
    """Ground floor glass with a crimson strip under a row of small panes."""
    p = [(u, v0), (u, v1)]
    wf = WF(*p)
    m.curtain(p, FLOOR, top_band[0], step=step, transoms=(0.75,), mat="metal", gaps=[(a - v0, b - v0, top_band[0]) for a, b in gaps])
    m.curtain(p, top_band[1], z1, step=step, mat="metal", base=0.06)
    m.s.wbox(wf, 0, wf.L, -0.05, 0.07, top_band[0], top_band[1], "crimson_f")
    pan(m, wf, 0, wf.L, BOT, FLOOR, "grey", 2.4)


def ground_front(m):
    # glass set back under the box and the crimson band
    m.curtain([(T1, TN), (GLASS, TN)], FLOOR, 2.78, step=1.1, transoms=(0.75,), mat="metal")
    m.curtain([(T1, TN), (GLASS, TN)], 3.08, 3.62, step=1.1, mat="metal", base=0.06)
    r = WF((T1, TN), (GLASS, TN))
    m.s.wbox(r, 0, r.L, -0.05, 0.07, 2.78, 3.08, "crimson_f")
    pan(m, r, 0, r.L, BOT, FLOOR, "grey", 2.4)
    d0, d1 = -22.8, -20.65
    storefront(m, TN, GV0, GLASS, gaps=[(d0, d1)])
    wf = WF((GLASS, TN), (GLASS, GV0))
    m.door_unit(wf, d0 - TN, d1 - TN, FLOOR, 2.78, "WC_Door_South", leaves=2, mat="metal", glass="glass")
    DOORS.append(("south door under the glass box", GLASS, (d0 + d1) / 2, (1, 0), d1 - d0, FLOOR, 2.75))
    for v in (-27.3, -19.5, -11.5):
        pbox(m, 11.22, 11.72, v - 0.25, v + 0.25, BOT, 3.6, "grey", skip="TB", pw=0.5, ph=2.4)
    # crimson band at the second floor, running through under the box
    b = WF((MID + 0.1, V_RET), (MID + 0.1, GV0))
    pan(m, b, 0, b.L, 3.6, 4.5, "crimson", 3.9, 0.9, jz=3.6)
    pan(m, WF((T1, V_RET), (MID + 0.1, V_RET)), 0, MID + 0.1 - T1, 3.6, 4.5, "crimson", 3.9, 0.9, jz=3.6)
    with m.hmap((T1, V_RET), 1.5707963, 3.9, 3.4, "crimson"):
        m.flat([(T1, V_RET), (MID + 0.1, V_RET), (MID + 0.1, GV0), (T1, GV0)], 3.6, "crimson", up=False)
    m.flat([(MID - 0.2, V_RET), (MID + 0.1, V_RET), (MID + 0.1, GV0), (MID - 0.2, GV0)], 4.5, "metal")


def box(m):
    """Glass box in a crimson frame on the second floor, roof terrace and canopy above it."""
    B0, B1, G0, G1 = 3.75, 8.95, 4.5, 8.2
    F, S, N = BOXF, BOXS, BOXN
    gl = 0.08                                                           # the glass stands this far behind the frame
    pbox(m, T1, F, S, N, B0, G0, "crimson", skip="W", pw=4.0)
    pbox(m, T1, F, S, N, G1, B1, "crimson", skip="WTN", pw=4.0)
    pan(m, WF((F, N), (MID, N)), 0, F - MID, G0, B1, "crimson", 2.0, 1.45, jz=G0)      # north cheek
    fr = WF((F, S), (F, N))
    pan(m, fr, fr.L - 0.62, fr.L, G0, G1, "crimson", 0.62, 1.24, jz=G0)                # right jamb
    pbox(m, F - 0.4, F - 0.01, N - 0.62, N - 0.02, G0, G1, "crimson", skip="ENTB", pw=1)
    pbox(m, T1, T1 + 0.5, S, S + 0.3, G0, G1, "crimson", skip="WTB", pw=1, ph=1.24)    # left jamb at the tower
    g = [(T1 + 0.5, S + gl), (F - gl, S + gl), (F - gl, N - 0.62)]
    m.curtain(g[:2], G0, G1, step=1.12, transoms=(5.45,), mat="metal", head=0.07, last=False)
    m.curtain(g[1:], G0, G1, step=1.15, transoms=(5.45,), mat="metal", head=0.07)
    # terrace
    with m.hmap((T1, S), 0.0, 1.2, 1.2, "pave"):
        m.flat([(T1, S), (F, S), (F, N), (T1, N)], B1, "pave")
    rail = [(T1, S + 0.08), (F - 0.08, S + 0.08), (F - 0.08, N - 0.08), (MID, N - 0.08)]
    if m.lod:
        for a, b in zip(rail[:-1], rail[1:]):
            m.s.wbox(WF(a, b), 0, WF(a, b).L, -0.01, 0.01, B1, B1 + 1.05, "glass_solid", skip="LRTB")
    else:
        for a, b in zip(rail[:-1], rail[1:]):
            m.railing([a, b], B1, h=1.07, gap=1.7, mat="steel", posts=False)
            m.s.wbox(WF(a, b), 0, WF(a, b).L, -0.03, 0.03, B1 - 0.02, B1 + 0.12, "steel", skip="B")
    # canopy
    c = (T1, 13.6, -31.0, -19.3)
    pbox(m, *c, 12.25, 12.75, "crimson", skip="W", pw=4.0)
    if not m.lod:
        for u, v in [(u, v) for v in (-29.8, -26.6, -23.4, -20.4) for u in (12.85,)] + [(10.6, -29.8)] + [(13.0, v) for v in (-29.6, -26.0, -22.5)]:
            z = 12.25 if (u, v) in [(12.85, -29.8), (12.85, -26.6), (12.85, -23.4), (12.85, -20.4), (10.6, -29.8)] else 3.75
            m.s.box(u - 0.11, u + 0.11, v - 0.11, v + 0.11, z - 0.012, z + 0.05, "lamp", skip="T")


def middle(m):
    """Two floors of glass with crimson bands between the box and the grey tower, cream wall above."""
    L2, L3 = (4.5, 7.95), (8.85, 12.05)
    p = [(MID, BOXN), (MID, GV0)]
    m.curtain(p, *L2, step=1.25, transoms=(5.45,), mat="metal", head=0.07)
    wf = WF((MID, V_RET), (MID, GV0))
    m.curtain([(T1, V_RET), (MID, V_RET)], *L3, step=1.1, transoms=(9.85,), mat="metal", head=0.07, last=False)
    m.curtain([(MID, V_RET), (MID, GV0)], *L3, step=1.17, transoms=(9.85,), mat="metal", head=0.07)
    s0 = BOXN - V_RET
    b = WF((MID + 0.1, V_RET), (MID + 0.1, GV0))
    pan(m, b, s0, b.L, L2[1], L3[0], "crimson", 3.9, 0.9, jz=L2[1])
    m.flat([(MID - 0.2, BOXN), (MID + 0.1, BOXN), (MID + 0.1, GV0), (MID - 0.2, GV0)], L3[0], "metal")
    m.flat([(MID - 0.2, BOXN), (MID + 0.1, BOXN), (MID + 0.1, GV0), (MID - 0.2, GV0)], L2[1], "crimson", up=False)
    pan(m, b, 0, b.L, L3[1], 12.4, "crimson", 3.9, 0.9, jz=L3[1] - 0.2)
    m.flat([(MID - 0.2, V_RET), (MID + 0.1, V_RET), (MID + 0.1, GV0), (MID - 0.2, GV0)], L3[1], "crimson", up=False)
    m.flat([(MID - 0.05, V_RET), (MID + 0.1, V_RET), (MID + 0.1, GV0), (MID - 0.05, GV0)], 12.4, "crimson")
    r = WF((T1, V_RET), (MID, V_RET))
    pan(m, r, 0, r.L, L3[1], 12.4, "crimson", 3.9, 0.9, jz=L3[1] - 0.2)
    for f in (r, wf):
        cream_top(m, f, 0, f.L, 12.4)
        parapet(m, f, 0, f.L, TOP)
    # terrace door drawn into the glass wall
    if not m.lod:
        a = -21.9 - V_RET
        m.leaf(wf, a, a + 1.0, L3[0] + 0.12, 11.1, 0.07, mat="door_metal", glass="glass")


def cream_top(m, wf, s0, s1, z0):
    """Cream wall up to the darker textured strip under the roof edge."""
    pan(m, wf, s0, s1, z0, 13.85, "cream", 2.9, 4.0, jz=z0 - 2)
    pan(m, wf, s0, s1, 13.85, TOP, "cream_d", 2.9, 0.45, jz=13.85)
    if not m.lod:
        m.s.poly([wf.P(s0, 13.83, 0.012), wf.P(s1, 13.83, 0.012), wf.P(s1, 13.87, 0.012), wf.P(s0, 13.87, 0.012)], "joint", wf.n3())


def grey_tower(m):
    f = WF((GT, GV0), (GT, GV1))
    h = f.L / 2
    column(m, f, 0, h, BOT, TOP, [(9.0, 11.4)])
    column(m, f, h, f.L, BOT, TOP, [(BOT, 4.2), (11.4, 12.6)])
    s = WF((GLASS, GV0), (GT, GV0))
    column(m, s, 0, s.L / 2, BOT, TOP, [(9.0, 10.2)])
    column(m, s, s.L / 2, s.L, BOT, TOP, [(9.0, 10.2)])
    parapet(m, f, 0, f.L, TOP)
    parapet(m, s, MID - GLASS, s.L, TOP)


def portal(m):
    z0, z1, H = 4.55, 13.5, 16.25
    f = WF((PF, PV0), (PF, PV1))
    # left jamb: broad on the south side, narrow in front
    pan(m, WF((GT, PV0), (PF, PV0)), 0, PF - GT, BOT, H, "crimson", 1.6, 3.4, jz=-0.1)
    pan(m, WF((11.0, PV0), (GT, PV0)), 0, GT - 11.0, ROOF - 0.1, H, "crimson", 1.6, 2.75, jz=z1)
    pan(m, f, 0, 0.68, BOT, z1, "crimson", 0.68, 3.4, jz=-0.1)
    pan(m, WF((PF, PV0 + 0.68), (15.1, PV0 + 0.68)), 0, PF - 15.1, BOT, z1, "crimson", 1.5, 3.4, jz=-0.1)
    # right jamb: a thin fin
    pan(m, f, f.L - 0.26, f.L, BOT, z1, "crimson", 0.26, 3.4, jz=-0.1)
    pan(m, WF((PF, PV1), (CREAM - 0.3, PV1)), 0, PF - CREAM + 0.3, BOT, H, "crimson", 1.6, 3.4, jz=-0.1)
    pan(m, WF((15.1, PV1 - 0.26), (PF, PV1 - 0.26)), 0, PF - 15.1, BOT, z1, "crimson", 1.6, 3.4, jz=-0.1)
    pan(m, WF((CREAM - 0.3, PV1), (11.0, PV1)), 0, CREAM - 0.3 - 11.0, ROOF - 0.1, H, "crimson", 1.6, 2.75, jz=z1)
    # head
    pan(m, f, 0, f.L, z1, H, "crimson", f.L / 5, 2.75, jz=z1)
    b = WF((11.0, PV1), (11.0, PV0))
    pan(m, b, 0, b.L, ROOF - 0.1, H, "crimson", b.L / 5, 2.75, jz=z1)
    m.flat([(11, PV0), (PF, PV0), (PF, PV1), (11, PV1)], H, "crimson")
    m.flat([(15.1, PV0 + 0.68), (PF, PV0 + 0.68), (PF, PV1 - 0.26), (15.1, PV1 - 0.26)], z1, "crimson", up=False)
    g = [(15.2, PV0 + 0.68), (15.2, PV1 - 0.26)]
    m.curtain(g, z0, z1, step=1.0, transoms=(5.5, 7.95, 9.1, 11.6), mat="metal", head=0.07)
    # entrance: panel door, fixed glass, double door, fixed glass
    w = WF(*g)
    m.curtain(g, 3.1, 3.72, step=1.4, mat="metal", base=0.06)
    m.s.wbox(w, 0, w.L, -0.05, 0.08, 2.85, 3.1, "crimson_f")
    a, d0, d1 = 1.5, 3.75, 5.95
    m.curtain([(15.2, g[0][1] + a), g[1]], FLOOR, 2.85, step=1.1, transoms=(), mat="metal", gaps=[(d0 - a, d1 - a, 2.85)])
    S = m.s
    S.wbox(w, 0, a, -0.05, 0.03, FLOOR, 2.85, "in_ceiling" if m.lod else "door_metal")
    if not m.lod:
        S.wbox(w, 0.62, 0.66, 0.0, 0.10, 0.95, 1.6, "cap")
    pan(m, w, 0, w.L, BOT, FLOOR, "grey", 2.4)
    m.door_unit(w, d0, d1, FLOOR, 2.85, "WC_Door_Main", leaves=2, mat="metal", glass="glass", rail=0, header=0.12)
    DOORS.append(("main entrance", 15.2, g[0][1] + (d0 + d1) / 2, (1, 0), d1 - d0, FLOOR, 2.72))
    # canopy over the entrance with the name
    c = (15.1, 18.9, PV0, 14.2)
    pbox(m, PF, 18.9, PV0, 14.2, 3.72, 4.55, "crimson", skip="W", pw=3.1, top="roof")
    pbox(m, 15.1, PF, PV0 + 0.68, PV1 - 0.26, 3.72, 4.55, "crimson", skip="WNSE", pw=3.1, top="roof")
    pbox(m, CREAM - 0.1, PF, PV1, 14.2, 3.72, 4.55, "crimson", skip="WSNE", pw=3.1, top="roof")
    front = WF((18.9, PV0), (18.9, 14.2))
    slab_text(m, front, 0.45, 4.0, "STUDENT WELLNESS CENTER", 0.29, "sign", 0.0)
    if not m.lod:
        for v in (3.6, 6.0, 8.4, 11.0, 13.2):
            m.s.box(17.6, 17.82, v - 0.11, v + 0.11, 3.708, 3.77, "lamp", skip="T")


def fin(m, wf, s, z0, z1, d=0.85, t=0.15):
    pan(m, wf, 0, 0, 0, 0, "grey")
    S = m.s
    for x, sg in ((s - t / 2, -1), (s + t / 2, 1)):
        S.poly([wf.P(x, z0), wf.P(x, z0, d), wf.P(x, z1, d), wf.P(x, z1)], "column", (wf.d[0] * sg, wf.d[1] * sg, 0))
    S.wbox(wf, s - t / 2 - 0.01, s + t / 2 + 0.01, d, d + 0.05, z0 - 0.01, z1 + 0.01, "crimson_f", skip="" if not m.lod else "KTB")
    S.poly([wf.P(s - t / 2, z1), wf.P(s + t / 2, z1), wf.P(s + t / 2, z1, d), wf.P(s - t / 2, z1, d)], "column", (0, 0, 1))
    S.poly([wf.P(s - t / 2, z0), wf.P(s + t / 2, z0), wf.P(s + t / 2, z0, d), wf.P(s - t / 2, z0, d)], "column", (0, 0, -1))


def slots(m, wf, s0, s1, fins, z0=4.5, long_from=0, extra=()):
    """Cream wall of two floors with narrow slots on both sides of upright fins. extra: more openings (s0, s1, z0, z1)."""
    hi, lo = (9.35, 12.3), (5.55, 7.85)
    holes = [(f - 0.62, f + 0.62, *hi) for f in fins] + [(f - 0.70, f - 0.02, *lo) for f in fins[long_from:]] + list(extra)
    holes_wall(m, wf, s0, s1, z0, 13.85, "cream", holes, 2.9, 1.55, 4.6)
    pan(m, wf, s0, s1, 13.85, TOP, "cream_d", 2.9, 0.45, jz=13.85)
    for i, f in enumerate(fins):
        recess(m, wf, f - 0.62, f + 0.62, *hi, 0.16, "cream_d")
        if i >= long_from:
            recess(m, wf, f - 0.70, f - 0.02, *lo, 0.16, "cream_d")
        fin(m, wf, f, z0 if i >= long_from else 8.1, 12.45)
    if not m.lod:                                                        # light reveals between the wall panels
        def line(a, b, za, zb):
            m.s.poly([wf.P(a, za, 0.012), wf.P(b, za, 0.012), wf.P(b, zb, 0.012), wf.P(a, zb, 0.012)], "joint", wf.n3())
        for z in (8.35, 9.33, 12.32, 13.85):
            cuts = sorted([(f - 0.09, f + 0.09) for f in fins] + [(e[0], e[1]) for e in extra if e[2] < z < e[3]])
            x = s0
            for a, b in cuts + [(s1, s1)]:
                if a - x > 0.05:
                    line(x, min(a, s1), z - 0.018, z + 0.018)
                x = max(x, b)
        for i, f in enumerate(fins):
            if f + 1.45 < s1 - 0.3 and not any(e[0] - 0.1 < f + 1.45 < e[1] + 0.1 for e in extra):
                line(f + 1.43, f + 1.466, z0, 13.85)
    parapet(m, wf, s0, s1, TOP)


def cream_front(m):
    wf = WF((CREAM, PV1), (CREAM, N1))
    sf = (0.04, 3.85, 4.7, 7.95)                                         # large window next to the portal
    slots(m, wf, 0, wf.L, [f - PV1 for f in FINS], long_from=2, extra=[sf])
    recess(m, wf, *sf, 0.14, "metal", mull=[0.04 + 0.762 * k for k in range(1, 5)], trans=(5.6,))
    v1 = 24.9
    storefront(m, PV1, v1, 14.7, step=1.26)
    for v in (14.3, 19.6):
        pbox(m, 14.9, 15.3, v - 0.25, v + 0.25, BOT, 3.72, "grey", skip="TB", pw=0.5, ph=2.4)
    # crimson band over the ground floor, around the corner and along the low north part
    F, n = 16.25, N0
    pan(m, WF((F, 14.2), (F, n)), 0, n - 14.2, 3.72, 4.55, "crimson", 3.1, 0.83, jz=3.72)
    with m.hmap((14.6, PV1), 1.5707963, 3.1, 2.0, "crimson"):
        m.flat([(14.6, PV1), (F, PV1), (F, n), (14.6, n)], 3.72, "crimson", up=False)
    m.flat([(CREAM - 0.1, 14.2), (F, 14.2), (F, N1), (CREAM - 0.1, N1)], 4.55, "roof")


def north(m):
    wf = WF((CREAM, N1), (W1, N1))
    slots(m, wf, 0, wf.L, [2.6 + 2.9 * k for k in range(9)])
    f = 16.25
    pan(m, WF((f, N0), (W1, N0)), 0, f - W1, 3.72, 4.55, "crimson", 3.1, 0.83, jz=3.72)
    m.flat([(W1, N1 - 0.1), (f, N1 - 0.1), (f, N0), (W1, N0)], 4.55, "roof")
    m.flat([(W1, N0 - 0.4), (f, N0 - 0.4), (f, N0), (W1, N0)], 3.72, "crimson", up=False)
    w = N0 - 0.3
    pan(m, WF((15.95, 24.9), (15.95, w)), 0, w - 24.9, BOT, 3.72, "grey", 2.35)
    pan(m, WF((14.7, 24.9), (15.95, 24.9)), 0, 1.25, BOT, 3.72, "grey", 1.25)
    g = WF((15.95, w), (W1, w))
    holes = [(6.0 + 5.8 * k, 7.6 + 5.8 * k, 1.8, 3.0) for k in range(4)]
    holes_wall(m, g, 0, g.L, BOT, 3.72, "grey", holes, 2.4, JH, J0)
    for h in holes:
        recess(m, g, *h, 0.12, "metal", mull=[(h[0] + h[1]) / 2])
    pan(m, WF((W1, N0), (W1, N1)), 0, N0 - N1, 3.72, 4.55, "crimson", 2.9, 0.83, jz=3.72)


def back(m):
    """West side and the west half of the south end: not photographed, built like the parts next to them."""
    for a, b, fins, doors in (((W1, N0 - 0.3), (W1, NS), [5.2 + 2.9 * k for k in range(8)], [(13.0, 15.0)]),
                              ((W0, NS), (W0, S0), [2.4 + 2.9 * k for k in range(9)], [(9.4, 11.4), (20.0, 21.1)]),
                              ((W0, S0), (T0, S0), [2.3 + 2.9 * k for k in range(5)], [])):
        wf = WF(a, b)
        up0 = N0 - 0.3 - N1 if a[0] == W1 else 0.0
        slots(m, wf, up0, wf.L, fins)
        holes = [(d[0], d[1], FLOOR, 2.4) for d in doors]
        wins = [(f - 0.55, f + 0.55, 1.2, 2.7) for f in fins if not any(d[0] - 0.8 < f < d[1] + 0.8 for d in doors)]
        holes_wall(m, wf, 0, wf.L, BOT, 4.5, "grey", holes + wins, 2.4, JH, J0)
        for h in wins:
            recess(m, wf, *h, 0.12, "metal")
        for h in holes:
            recess(m, wf, *h, 0.10, "metal", glass="column", frame="door_metal", mull=[(h[0] + h[1]) / 2] if h[1] - h[0] > 1.5 else [])
            c = wf.P((h[0] + h[1]) / 2, 0)
            DOORS.append(("service door, guessed", c[0], c[1], (-1, 0), h[1] - h[0], FLOOR, 2.4))
        o = 0.6 if b[0] == T0 else 0.22
        m.s.poly([wf.P(up0, 3.72, o), wf.P(wf.L, 3.72, o), wf.P(wf.L, 3.72, 0), wf.P(up0, 3.72, 0)], "crimson", (0, 0, -1))
        m.s.poly([wf.P(up0, 4.5, o), wf.P(wf.L, 4.5, o), wf.P(wf.L, 4.5, 0), wf.P(up0, 4.5, 0)], "roof", (0, 0, 1))
        pan(m, wf, up0, wf.L, 3.72, 4.5, "crimson", 3.1, 0.78, jz=3.72, out=o)
        for x, sg in ((up0, -1), (wf.L, 1)):
            m.s.poly([wf.P(x, 3.72, 0), wf.P(x, 3.72, o), wf.P(x, 4.5, o), wf.P(x, 4.5, 0)], "crimson", (wf.d[0] * sg, wf.d[1] * sg, 0))
    st = WF((W1, NS), (W0, NS))                                          # the step in the back wall
    pan(m, st, 0, st.L, BOT, 4.0, "grey", 1.6)
    holes_wall(m, st, 0, st.L, 4.0, 13.85, "cream", [], 2.9, 1.55, 4.6)
    pan(m, st, 0, st.L, 13.85, TOP, "cream_d", 2.9, 0.45, jz=13.85)
    parapet(m, st, 0, st.L, TOP)
    pbox(m, W0, W1, NS - 0.02, NS + 1.15, 4.0, 4.5, "crimson", skip="S", pw=3.2)


def roof(m):
    S = m.s
    ring = [(W0, S0), (T1, S0), (T1, V_RET), (MID, V_RET), (MID, GV0), (GT, GV0), (GT, GV1), (CREAM, GV1), (CREAM, N1), (W1, N1), (W1, NS), (W0, NS)]
    m.flat(ring, ROOF, "roof")
    u0, u1, v0, v1 = -7.0, 3.25, -23.5, 20.3                             # louvre screen
    for a, b in (((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1)), ((u0, v1), (u0, v0))):
        wf = WF(a, b)
        S.wbox(wf, -0.0, wf.L, -0.12, 0.0, ROOF - 0.02, 17.1, "screen", skip="LRB")
        if not m.lod:
            for z in (14.4, 15.1, 15.8, 16.5):
                S.poly([wf.P(0, z, 0.02), wf.P(wf.L, z, 0.02), wf.P(wf.L, z + 0.08, 0.02), wf.P(0, z + 0.08, 0.02)], "metal_dark", wf.n3())
    for a, b, c, d, z in ((-4.4, 0.5, 3.9, 9.6, 17.05), (-3.4, 0.4, 9.9, 13.1, 16.6), (-3.9, -0.5, 13.4, 16.2, 16.35), (-4.4, -0.9, -21.8, -14.2, 16.95), (-2.8, -1.2, -13.0, -8.0, 15.4)):
        S.box(a, b, c, d, ROOF - 0.02, z, "unit", skip="B")
    for a, b, c, d in ((-12.6, -8.9, -24.0, -5.0), (-11.2, -8.6, 3.0, 19.0), (10.6, 13.4, 12.5, 23.0)):
        S.box(a, b, c, d, ROOF - 0.02, ROOF + 0.35, "solar", skip="B")


def apron(m):
    """Paving under the overhangs, a few centimetres over the ground."""
    for u0, u1, v0, v1 in ((T1 - 0.1, 13.3, TS, TN), (GLASS - 0.1, 13.3, TN, GV0 + 0.02), (15.1, PF + 0.12, PV0 + 0.6, PV1 - 0.2), (14.6, 16.2, PV1 - 0.2, 24.92)):
        S = m.s
        with m.hmap((u0, v0), 0.0, 1.5, 1.5, "pave"):
            m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], FLOOR - 0.01, "pave")
        for a, b in (((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1))):
            pan(m, WF(a, b), 0, WF(a, b).L, BOT, FLOOR - 0.01, "pave", 1.5, 3.0, jz=-2.0)


def rooms(m):
    """What shows through the glass: floors, ceilings, back walls, lights, a few seats."""
    if m.lod:
        return
    S = m.s
    B = 5.2                                                              # back wall
    with S.on("WC_Inside"):
        def room(u0, u1, v0, v1, z0, z1, accent=False):
            m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z0, "in_floor")
            m.flat([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], z1, "in_ceiling", up=False)
            S.poly([(u0, v0, z0), (u0, v1, z0), (u0, v1, z1), (u0, v0, z1)], "in_wall", (1, 0, 0))
            S.poly([(u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1)], "in_accent" if accent else "in_wall", (0, 1, 0))
            S.poly([(u0, v1, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1, z1)], "in_wall", (0, -1, 0))
            n = max(1, round((v1 - v0) / 3.0))
            for i in range(n):
                v = v0 + (v1 - v0) * (i + 0.5) / n
                for u in (u1 - 1.7, u1 - 4.2):
                    if u > u0 + 0.8:
                        m.flat([(u - 0.6, v - 0.08), (u + 0.6, v - 0.08), (u + 0.6, v + 0.08), (u - 0.6, v + 0.08)], z1 - 0.02, "in_light", up=False)

        def block(u0, u1, v0, v1, z0, z1, mat):
            S.box(u0, u1, v0, v1, z0, z1, mat, skip="B")
        g, e = GLASS - 0.06, 0.03
        room(B, g, TN + 0.06, GV0 - 0.02, e, 3.6)
        for v in (-24.5, -16.5, -8.5):
            block(B, B + 0.06, v - 1.5, v + 1.5, e, 2.4, "in_wood")
        block(7.2, 7.9, -17.8, -11.0, e, 1.1, "in_wood")                 # desk
        for v in (-26.3, -25.2, -24.1):
            block(8.8, 9.4, v - 0.3, v + 0.3, e, 0.45, "in_seat")
        room(T1 + 0.02, BOXF - 0.14, BOXS + 0.14, BOXN - 0.05, 4.52, 8.15, accent=True)
        for v in (-28.5, -25.0, -21.5):
            block(12.2, 12.8, v - 1.1, v + 1.1, 4.52, 4.95, "in_seat")
        for v in (-27.3, -21.0):
            block(11.3, 11.75, v - 0.22, v + 0.22, 4.52, 8.15, "in_ceiling")
        room(B, MID - 0.06, BOXN + 0.02, GV0 - 0.02, 4.52, 7.93)
        room(B, MID - 0.06, V_RET + 0.06, GV0 - 0.02, 8.87, 12.03)
        for z, lines in ((4.52, (-14.0, -9.5, -5.5)), (8.87, (-24.0, -17.0, -12.0, -7.0))):
            for v in lines:                                             # walls between offices
                block(B, MID - 1.6, v - 0.06, v + 0.06, z, z + 3.4 if z < 5 else z + 3.15, "in_wall")
        # blinds rolled up at the head of the glass
        for u, v0, v1, z in ((BOXF - 0.2, BOXS + 0.2, BOXN - 0.7, 8.15), (MID - 0.1, BOXN + 0.1, GV0 - 0.1, 7.93), (MID - 0.1, V_RET + 0.1, GV0 - 0.1, 12.03)):
            S.poly([(u, v0, z - 0.45), (u, v1, z - 0.45), (u, v1, z), (u, v0, z)], "in_blind", (1, 0, 0))
        # hall behind the portal, three floors high
        a, b, h = PV0 + 0.7, PV1 - 0.28, 15.14
        m.flat([(8.5, a), (h, a), (h, b), (8.5, b)], e, "in_floor")
        room(8.5, h, a, b, 4.6, 13.45)
        for z in (8.9,):
            S.box(8.5, 12.2, a, b, z - 0.35, z, "in_ceiling", skip="WSN")
            S.box(12.14, 12.2, a, b, z, z + 1.0, "in_blind", skip="WSN")
        S.poly([(8.5, a, 0), (8.5, b, 0), (8.5, b, 3.72), (8.5, a, 3.72)], "in_wall", (1, 0, 0))
        S.poly([(8.5, a, 0), (h, a, 0), (h, a, 3.72), (8.5, a, 3.72)], "in_accent", (0, 1, 0))
        S.poly([(8.5, b, 0), (h, b, 0), (h, b, 3.72), (8.5, b, 3.72)], "in_wall", (0, -1, 0))
        m.flat([(8.5, a), (h, a), (h, b), (8.5, b)], 3.71, "in_ceiling", up=False)
        for v in (4.2, 7.2):
            m.flat([(11, v - 0.1), (14.4, v - 0.1), (14.4, v + 0.1), (11, v + 0.1)], 3.69, "in_light", up=False)
        S.cyl((14.2, 3.4, 4.6), (14.2, 3.4, 13.45), 0.24, "in_ceiling", n=12)
        room(8.5, 14.64, PV1 + 0.02, 24.88, e, 3.6)
        block(8.6, 9.2, 13.0, 17.0, e, 2.6, "in_wood")


def build(m):
    DOORS.clear()
    for part in (south_tower, ground_front, box, middle, grey_tower, portal, cream_front, north, back, roof, apron, rooms):
        part(m)


def collision():
    """Solid outlines at ground level (u, v)."""
    c = [(11.22, 11.72, v - 0.25, v + 0.25) for v in (-27.3, -19.5, -11.5)] + [(14.9, 15.3, v - 0.25, v + 0.25) for v in (14.3, 19.6)]
    body = [(W0, S0), (T0, S0), (T0, TS), (T1, TS), (T1, TN), (GLASS, TN), (GLASS, GV0), (GT, GV0), (GT, PV0), (PF, PV0), (PF, PV0 + 0.68), (15.2, PV0 + 0.68),
            (15.2, PV1 - 0.26), (PF, PV1 - 0.26), (PF, PV1), (14.7, PV1), (14.7, 24.9), (15.95, 24.9), (15.95, N0 - 0.3), (W1, N0 - 0.3), (W1, NS), (W0, NS)]
    return [body] + [[(a, d0), (b, d0), (b, d1), (a, d1)] for a, b, d0, d1 in c]


def aprons():
    return [("south_apron", [(GLASS, TN), (T1, TN), (T1, TS), (13.3, TS), (13.3, GV0), (GLASS, GV0)]),
            ("entrance_apron", [(15.2, PV0 + 0.68), (PF + 0.12, PV0 + 0.68), (PF + 0.12, PV1 - 0.2), (16.2, PV1 - 0.2), (16.2, 24.9), (14.7, 24.9), (14.7, PV1), (15.2, PV1 - 0.26)])]
