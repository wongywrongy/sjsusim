"""What shows behind the glass: floor plates, ceilings with light strips, cores, shelves, blinds. One object, `interior_hint`,
to be hidden when a real interior stands here. None of it is measured; it only follows the floor levels in params.py."""
import math
import random

import params as P
from kit import WF, offset_path, quad

T = P.SLAB_THICK
LAMP = 0.02


def plate(h, ring, z, inset=0.5, top="in_floor", under="in_ceil", thick=T):
    r = offset_path(ring, -inset, True) if inset else ring
    h.prism(r, z - thick, z, "in_edge", top=top, bottom=under)


def within(ring, inset=0.6):
    """Test for footprints: are all these points indoors, clear of the outer walls?"""
    r = offset_path(ring, -inset, True)

    def ok(pts):
        for u, v in pts:
            hit = False
            for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
                if (y0 > v) != (y1 > v) and u < x0 + (x1 - x0) * (v - y0) / (y1 - y0):
                    hit = not hit
            if not hit:
                return False
        return True
    return ok


ANY = lambda pts: True


def lamps(h, wf, s0, s1, z, depths=(2.1, 4.9), step=2.45, length=1.25, w=0.26, mat="lamp", ok=ANY):
    n = max(1, int((s1 - s0) / step))
    for i in range(n):
        s = s0 + (s1 - s0) * (i + 0.5) / n
        for d in depths:
            if not ok([wf.P(s - length / 2, 0, -d)[:2], wf.P(s + length / 2, 0, -d - w)[:2]]):
                continue
            h.poly([wf.P(s - length / 2, z, -d), wf.P(s + length / 2, z, -d), wf.P(s + length / 2, z, -d - w), wf.P(s - length / 2, z, -d - w)],
                   mat, (0, 0, -1))


def shelves(h, wf, s0, s1, z, rng, near=1.7, step=3.1, ok=ANY):
    """Book stacks and tables standing at right angles to the windows."""
    n = int((s1 - s0) / step)
    for i in range(n):
        s = s0 + (s1 - s0) * (i + 0.5) / max(1, n)
        k, ln = rng.random(), 3.6 + 1.6 * rng.random()
        if not ok([wf.P(s + a, 0, -b)[:2] for a in (-0.8, 0.8) for b in (near, near + (ln if k < 0.60 else 1.6))]):
            continue
        if k < 0.60:
            h.wbox(wf, s - 0.24, s + 0.24, -near - ln, -near, z, z + 2.05, "in_book", skip="KB", top="in_shelf")
            h.wbox(wf, s - 0.26, s + 0.26, -near, -near + 0.03, z, z + 2.12, "in_shelf", skip="KB")
        elif k < 0.82:
            h.wbox(wf, s - 0.8, s + 0.8, -near - 1.6, -near, z + 0.68, z + 0.74, "in_wood", skip="K")
            h.wbox(wf, s - 0.7, s - 0.62, -near - 1.5, -near - 0.1, z, z + 0.68, "in_wood", skip="KTB")
            h.wbox(wf, s + 0.62, s + 0.7, -near - 1.5, -near - 0.1, z, z + 0.68, "in_wood", skip="KTB")


def hint(c, ground):
    h, rng = c.h, random.Random(1999)
    F = P.FLOOR
    # floor plates of the two slabs; the roof's underside closes floor 8
    # floor 2 keeps clear of the two-storey openings on the streets
    nb = WF(P.NB1, P.NB2)
    back = -P.ARCADE - 0.2
    low_ne = [p for p in P.TALL_NE if p not in (P.NW1, P.NW0)] + [(-40.0, 23.90), (-34.0, 10.0)]
    low_sf = [nb.P(nb.L, 0, back)[:2], P.BN2, P.NB0, nb.P(0.0, 0, back)[:2]]
    for k in range(2, 9):
        plate(h, P.TALL_SW, F[k])
        plate(h, P.TALL_NE if k > 2 else low_ne, F[k])
        if k <= 4:
            plate(h, P.SOUTH_BLOCK, F[k])
            plate(h, P.SF_BLOCK if k > 2 else low_sf, F[k], inset=0.5 if k > 2 else 0.0)
        if k in (3, 4):
            plate(h, P.CORNER_BLOCK, F[k])
    for ring in (P.TALL_SW, P.TALL_NE):
        r = offset_path(ring, -0.5, True)
        h.poly([(u, v, P.ROOF - 0.55) for u, v in r], "in_ceil", (0, 0, -1))
    for ring in (P.SOUTH_BLOCK, P.SF_BLOCK, P.CORNER_BLOCK):
        r = offset_path(ring, -0.5, True)
        h.poly([(u, v, P.LOW_ROOF - 0.55) for u, v in r], "in_ceil", (0, 0, -1))
    # cores: solid boxes in the middle of each slab, so nobody looks straight through the building
    for u0, u1, v0, v1 in ((-29.0, 28.5, -18.6, -12.6), (-34.0, 26.5, 9.2, 14.6)):
        h.box(u0, u1, v0, v1, P.WALL_BOTTOM, P.ROOF - 0.55, "in_core", skip="TB")
    for p, q in (((7.0, -29.6), (24.0, -30.6)), ((-35.0, 31.2), (-10.5, 26.4))):
        w = WF(p, q)
        levels = [P.WALL_BOTTOM, F[2], F[3], F[4], P.LOW_ROOF - 0.55]    # one piece per storey: its corners lie on the floors
        for z0, z1 in zip(levels, levels[1:]):
            h.wbox(w, 0, w.L, -0.15, 0.15, z0, z1, "in_core", skip="TB")
    for p, q in (((9.0, 17.0), (9.0, 9.0)), ((9.0, 9.0), (16.5, 9.0))):       # corner block, above the lobby
        w = WF(P.ab(*p), P.ab(*q))
        for z0, z1 in ((P.SOFFIT + 0.02, F[3]), (F[3], F[4]), (F[4], P.LOW_ROOF - 0.55)):
            h.wbox(w, 0, w.L, -0.15, 0.15, z0, z1, "in_core", skip="TB")
    # windows, face by face
    clear = {"SW": within(P.TALL_SW), "NE": within(P.TALL_NE)}
    for name, f in P.FACES.items():
        wf = WF(f["p0"], f["p1"])
        ok = clear["SW" if name in ("NW_S", "SW_W", "SW_E", "SE_S") else "NE"]
        for k in f["floors"] + ((4,) if f["ribbon"] else ()):
            z = F[k]
            if name == "NW_S" and k < 4:
                a, b = 6.4, wf.L - 1.2
            elif name == "SW_E" and k < 5:
                a, b = 24.0, wf.L - 1.2
            else:
                a, b = 1.2, wf.L - 1.2
            top = (F[k + 1] if k < 8 else P.ROOF + 0.2) - T - LAMP
            lamps(h, wf, a, b, top, ok=ok)
            if k == 4:
                for s0, s1 in f["ribbon"]:                      # pale blinds behind the ribbon glass [photo]
                    x = s0 + 0.1
                    while x < s1 - 1.0:
                        w = min(s1 - 0.1 - x, 1.24 * rng.randint(1, 3))
                        if rng.random() < 0.72:
                            quad(h, wf, x, x + w - 0.05, P.RIBBON0 - 0.1 + (0.0 if rng.random() < 0.7 else 0.8), F[5] - T, -0.49, "in_blind")
                        x += w
            else:
                shelves(h, wf, a, b, z, rng, ok=ok)
    # the kinked bumps and the glazed corners: columns and lamps behind the full-height glass
    for p, q in ((P.BS0, P.BST), (P.BN1, P.BN2), (P.BST, P.BS1), (P.R3, P.BN1), (P.NB2, P.NW1), (P.NW1, P.NW0)):
        wf = WF(p, q)
        if wf.L < 3.0:
            continue
        L = min(wf.L, P.BLANK_STRIP) if p == P.NW1 else wf.L
        for k in range(1, 9):
            top = (F[k + 1] if k < 8 else P.ROOF + 0.2) - T - LAMP
            if p in (P.NB2, P.NW1, P.BST) and k < 5:
                continue
            lamps(h, wf, 0.8, L - 0.8, top, depths=(1.6, 4.0), ok=lambda q: clear["SW"](q) or clear["NE"](q))
        for s in (L * 0.33, L * 0.75):
            a = wf.P(s, 0, -1.3)
            h.cyl((a[0], a[1], F[1]), (a[0], a[1], P.ROOF - 0.6), 0.28, "in_col", n=8)
    # notch: both slabs and the glass box end in balconies
    wf = WF(P.S1, (P.BRIDGE_U1, P.INNER_S))
    for k in range(3, 9):
        lamps(h, wf, 2.2, wf.L - 0.5, (F[k + 1] if k < 8 else P.ROOF + 0.2) - T - LAMP, depths=(1.8, 4.6))
    box = [(P.BRIDGE_U0 - 3.0, P.INNER_S), (P.BOX_U, P.INNER_S), (P.BOX_U, P.INNER_N), (P.BRIDGE_U0 - 3.0, P.INNER_N)]
    bx = WF(box[1], box[2])
    for k in (2, 3, 4):
        h.prism([(box[0][0], box[0][1]), (P.BOX_U - 0.45, box[1][1]), (P.BOX_U - 0.45, box[2][1]), (box[3][0], box[3][1])], F[k] - T, F[k], "in_edge",
                top="in_floor", bottom="in_ceil")
        lamps(h, bx, 0.7, bx.L - 0.7, F[k + 1] - T - LAMP, depths=(1.7, 4.2))
    h.poly([(box[0][0], box[0][1], F[5] - T), (P.BOX_U - 0.45, box[1][1], F[5] - T), (P.BOX_U - 0.45, box[2][1], F[5] - T), (box[3][0], box[3][1], F[5] - T)],
           "in_ceil", (0, 0, -1))
    top = [(P.BRIDGE_U0, P.INNER_S), (P.BRIDGE_U1 - 0.4, P.INNER_S), (P.BRIDGE_U1 - 0.4, P.INNER_N), (P.BRIDGE_U0, P.INNER_N)]
    h.poly([(u, v, P.ROOF + 0.2 - T) for u, v in top], "in_ceil", (0, 0, -1))
    for k in (5, 6, 7, 8):                                      # the bridge between the slabs
        h.box(P.BRIDGE_U0, P.BRIDGE_U1 - 0.4, P.INNER_S, P.INNER_N, F[k] - T, F[k], "in_edge", skip="SN", top="in_floor", bottom="in_ceil")
        lamps(h, WF((P.BRIDGE_U1, P.INNER_S), (P.BRIDGE_U1, P.INNER_N)), 0.7, 7.6, (F[k + 1] if k < 8 else P.ROOF + 0.2) - T - LAMP, depths=(1.4,))
    h.box(P.BRIDGE_U0 - 3.2, P.BRIDGE_U0 - 3.0, P.INNER_S, P.INNER_N, F[1], P.LOW_ROOF - 0.3, "in_core", skip="WTB")
    # under the sail: a tall room with galleries set back from the glass, over the city lobby
    face = WF(P.SAIL_A, P.SAIL_B).shifted(P.SAIL_OUT)
    a, b, d = P.SAIL_PLANE
    for k in (5, 6, 7, 8):
        back = 1.4 if k == 5 else 5.2
        ring = [face.P(0.35, 0, -back)[:2], face.P(face.L - 0.4, 0, -back)[:2], (-14.0, P.INNER_S), (-14.0, P.SAIL_V1)]
        h.prism(ring, F[k] - T, F[k], "in_edge", top="in_floor", bottom="in_ceil")
        g = WF(ring[0], ring[1])
        quad(h, g, 0, g.L, F[k], F[k] + 1.05, 0.0, "in_blind")
        if k > 5:                                               # lamps under this gallery
            lamps(h, g, 0.4, g.L - 0.4, F[k] - T - LAMP, depths=(1.2, 3.6))
    h.box(-13.8, -13.6, P.INNER_S, P.SAIL_V1, F[1], P.ROOF + 1.5, "in_core", skip="ETB")
    ring = [face.P(0.3, 0, -0.3)[:2], face.P(face.L - 0.3, 0, -0.3)[:2], (P.SAIL_U1, P.SAIL_V0 + 0.2), (P.SAIL_U1, P.SAIL_V1 - 0.2)]
    h.poly([(u, v, a * u + b * v + d - 0.45) for u, v in ring], "in_ceil", (0, 0, -1))
    # city lobby: high ceiling behind the glass, a gallery on floor 2 set well back, columns
    ab, n, e = P.ab, P.NOTCH, P.ARCADE
    back = [(-20.0, P.INNER_S), (-20.0, P.INNER_N)]
    lob = [ab(e, 24.0), ab(e, n), ab(n, n), ab(n, e), ab(22.0, e)]
    h.poly([(u, v, P.SOFFIT + 0.02) for u, v in lob + [(-36.0, -11.0), back[0], back[1], (-37.0, 6.0), (-45.0, 19.0)]], "in_ceil", (0, 0, -1))
    gal = [ab(11.0, 11.0), ab(21.5, 11.0), back[0], back[1], ab(11.0, 22.0)]
    h.prism(gal, F[2] - T, F[2], "in_edge", top="in_floor", bottom="in_ceil")
    for p, q in ((gal[0], gal[1]), (gal[4], gal[0])):
        w = WF(p, q)
        quad(h, w, 0, w.L, F[2], F[2] + 1.05, 0.0, "in_blind")
        lamps(h, w, 0.5, w.L - 0.5, F[2] - T - LAMP, depths=(1.0, 3.4))
    for (x0, y0), (x1, y1) in (((e, 23.0), (e, n + 0.5)), ((n + 0.5, e), (21.0, e))):
        w = WF(ab(x0, y0), ab(x1, y1))
        lamps(h, w, 0.4, w.L - 0.4, P.SOFFIT, depths=(1.4, 3.6), step=2.2, length=0.5, w=0.5, ok=within(lob + [(-36.0, -11.0), back[0], back[1], (-37.0, 6.0), (-45.0, 19.0)], 0.1))
    for q in (ab(6.0, 12.5), ab(6.0, 19.0), ab(12.5, 6.0), ab(18.5, 6.0), ab(9.6, 9.6)):
        h.cyl((q[0], q[1], F[1]), (q[0], q[1], P.SOFFIT), 0.32, "in_col", n=10)
    h.box(-20.2, -20.0, P.INNER_S, P.INNER_N, F[1], P.SOFFIT, "in_core", skip="ETB")
    # campus lobby: low ceiling, columns, a long desk
    z2 = F[2] - T - 0.35
    st = P.STORE_GLASS
    camp = [(P.BRIDGE_U0 - 3.0, P.INNER_S), (P.BOX_U, P.INNER_S)] + st + [(27.0, 23.4), (27.0, P.INNER_N), (P.BRIDGE_U0 - 3.0, P.INNER_N)]
    h.poly([(u, v, z2) for u, v in camp], "in_ceil", (0, 0, -1))
    for p, q in zip(st, st[1:]):
        w = WF(p, q)
        lamps(h, w, 0.4, w.L - 0.4, z2 - LAMP, depths=(1.4, 4.0), step=2.2, length=0.9)
    lamps(h, WF((P.BOX_U, P.INNER_S), (P.BOX_U, 3.38)), 0.6, 8.2, z2 - LAMP, depths=(1.4, 4.0, 7.0), step=2.0, length=0.9)
    # under the glass pyramid: the slab's white wall runs on indoors, and a parapet closes the canopy's edge
    C, A, B = P.CAMPUS_CORNER, P.CAMPUS_DOORS[0], P.CAMPUS_DOORS[1]
    w = WF(C, (P.BOX_U, P.INNER_S))
    quad(h, w, 0, w.L, P.WALL_BOTTOM, P.CANOPY_SOFFIT, 0.0, "in_col")
    w = WF(A, B)
    for x in (WF(C, A), w):
        quad(h, x, 0, x.L, P.CANOPY_SOFFIT, P.CANOPY_TOP, -0.05, "in_col", back=True)
    h.poly([(*C, P.CANOPY_TOP - 0.01), (*A, P.CANOPY_TOP - 0.01), (*B, P.CANOPY_TOP - 0.01), (43.3, 3.92, P.CANOPY_TOP - 0.01), (52.4, P.INNER_S, P.CANOPY_TOP - 0.01)], "in_col", (0, 0, 1))
    for u, v in ((38.2, 4.6), (35.5, 12.5), (34.4, 19.0), (37.4, -4.4)):
        h.cyl((u, v, F[1]), (u, v, z2), 0.26, "in_col", n=10)
    h.box(31.2, 32.0, 9.5, 17.0, F[1], F[1] + 1.1, "in_wood", skip="WB")
    h.box(26.8, 27.0, P.INNER_N, 23.4, F[1], z2, "in_core", skip="WTB")
    return h


def ground_floor(c, ground, drape):
    """Floor behind the ground-floor glass, level with the thresholds. Where the game's terrain is higher, the sheet lies on it."""
    at = lambda lo: (lambda u, v: max(lo - 0.012, ground(u, v) + 0.025))
    ab, n, e = P.ab, P.NOTCH, P.ARCADE
    city = [ab(e, 24.0), ab(e, n), ab(n, n), ab(n, e), ab(22.0, e), (-36.0, -11.0), (-20.0, P.INNER_S), (-20.0, P.INNER_N), (-37.0, 6.0), (-45.0, 19.0)]
    drape(c.h, city, at(P.PODIUM_GLASS_Z), 2.0, "in_floor")
    st = P.STORE_GLASS
    camp = [(P.BRIDGE_U0 - 3.0, P.INNER_S), P.CAMPUS_CORNER, P.CAMPUS_DOORS[0]] + st + [(27.0, 23.4), (27.0, P.INNER_N), (P.BRIDGE_U0 - 3.0, P.INNER_N)]
    drape(c.h, camp, at(P.CAMPUS_FLOOR), 2.0, "in_floor")
