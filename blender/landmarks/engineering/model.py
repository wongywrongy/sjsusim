"""The Engineering building zone by zone. build(lod) returns the finished mesh; collision() and doors() describe it for the game."""
import math

import dims as D
import kit as K
from kit import Mesh, Op, WF, curtain, door, flat, frame62, quad, roof, storefront, unit, walls, window62
from dims import ZB

INF = [2.15, 6.15, 10.05]
VS = "sssvvsssvv"                                   # ten rows of the south front, bottom to top: solid x3, clear x2, twice


# ==================================================================================================== 1962 wings
def north_wing(m):
    f = WF((D.N_EAST, D.N_FACE), (D.TOWER[1], D.N_FACE))
    es = [D.N_EAST - u for u in reversed(D.EDGES_E)]
    frame62(m, f, es)                                                                   # three bays east of the tower
    f = WF((D.TOWER[0], D.N_FACE), (D.N_WEST, D.N_FACE))
    frame62(m, f, [D.TOWER[0] - u for u in D.EDGES_W], open_=(5,), doors={9: (1.1, 1.0, 1)})
    # yard side of the same wing
    u0, u1 = D.W_YARD, 3.72
    f = WF((u0, D.N_YARD), (u1, D.N_YARD))
    es = sorted([0.0, u1 - u0] + [u - u0 for u in D.EDGES_W if u0 + 2 < u < u1 - 1])
    frame62(m, f, es, open_=(4,), doors={1: (3.2, 1.9, 2), 5: (1.4, 1.0, 1)})
    # ends
    top = D.EDGE62
    m.wall(WF((D.N_WEST, D.N_FACE), (D.N_WEST, 51.05)), ZB, top, "cream")

    e = WF((D.N_EAST, 41.2), (D.N_EAST, D.N_FACE))                                      # east end: plain stucco with small groups of windows
    ops = []
    for z0, z1 in ((6.3, 8.2), (10.2, 12.1)):
        ops += [Op(13.1, 3.6, z0, z1, fill="none", depth=0.16), Op(3.2, 2.4, z0, z1, fill="none", depth=0.16)]
    m.wall(e, 0.95, top, "cream", ops, s0=0.0)
    quad(m, e, 0, e.L, ZB, 0.95, "maroon", 0.0)
    for o in ops:
        window62(m, e, o.a, o.b, o.z0, o.z1, -0.06, 4 if o.w > 3 else 2)
    door(m, e, 6.8, 1.95, 2.3, 0.06, mat="door", solid=True, louvre=False)
    m.wbox(e, 5.4, 8.2, -0.02, 0.75, 4.32, 4.46, "cream", skip="K")                      # its little canopy [L]
    if m.lod == 0:
        quad(m, e, 11.2, 15.0, 2.0, 3.3, "louvredk", 0.012)
        for k in range(9):
            m.wbox(e, 11.2, 15.0, 0.0, 0.05, 2.05 + 0.14 * k, 2.10 + 0.14 * k, "louvre", skip="K")
    walls(m, [(47.94, 34.7), (47.94, 41.2)], ZB, top, "cream")
    walls(m, [(47.94, 41.2), (D.N_EAST, 41.2)], ZB, top, "cream")


def drive_through(m):
    u0, u1 = D.DRIVE
    a, b = u0 + 0.02, u1 - 0.02
    for wf in (WF((a, D.N_YARD), (a, D.N_FACE)), WF((b, D.N_FACE), (b, D.N_YARD))):
        quad(m, wf, 0, wf.L, 0.95, D.DRIVE_TOP, "cream")
        quad(m, wf, 0, wf.L, ZB, 0.95, "maroon")
        if m.lod == 0:
            for k in range(1, 5):                                                       # structure showing on the walls and ceiling
                s = wf.L * k / 5
                m.wbox(wf, s - 0.18, s + 0.18, 0, 0.12, ZB, D.DRIVE_TOP, "cream", skip="KTB")
            door(m, wf, wf.L * 0.5, 1.0, 2.15, 0.06, leaves=1, mat="door", solid=True)
            m.wbox(wf, 0.3, wf.L - 0.3, 0.12, 0.22, 3.55, 3.65, "alu", skip="")
            m.wbox(wf, 2.0, 2.4, -0.01, 0.12, 1.2, 1.8, "door", skip="K")
    flat(m, u0, u1, D.N_YARD + D.DEPTH62, D.N_FACE - D.DEPTH62, D.DRIVE_TOP, "cream", up=False)
    if m.lod == 0:
        for k in range(1, 5):
            v = D.N_YARD + (D.N_FACE - D.N_YARD) * k / 5
            m.box(a, b, v - 0.18, v + 0.18, D.DRIVE_TOP - 0.35, D.DRIVE_TOP + 0.01, "cream", skip="TEW")
        for k in range(4):
            v = D.N_YARD + (D.N_FACE - D.N_YARD) * (k + 0.5) / 4 + 0.6
            m.box(-7.94, -6.74, v - 0.09, v + 0.09, D.DRIVE_TOP - 0.10, D.DRIVE_TOP + 0.01, "lamp", skip="T")


def tower(m):
    u0, u1, vf, top = D.TOWER
    m.box(u0, u1, vf - 0.42, vf, ZB, top, "brick", skip="B")
    a, b, vb = u0 + 0.16, u1 - 0.16, vf - 0.40
    vs, ve = 58.05, vf - 0.42                                                           # window strip on both flanks, beside the brick
    zt = top - 0.18
    for wf, sgn in ((WF((b, 55.5), (b, vb)), 1), (WF((a, vb), (a, 55.5)), -1)):
        s = (lambda v: v - 55.5) if sgn > 0 else (lambda v: vb - v)
        s0, s1 = sorted((s(vs), s(ve)))
        o0, o1 = sorted((s(55.5), s(vs)))
        quad(m, wf, o0, o1, ZB, zt, "cream")
        m.wbox(wf, *(sorted((s(vs), s(vs - 0.001)))), -0.2, 0, ZB, zt, "cream", skip="FKTB")
        cuts = [(ZB, 4.1, 0), (4.1, 7.3, 1), (7.3, 8.5, 0), (8.5, 11.6, 1), (11.6, 12.8, 0), (12.8, zt - 0.3, 1), (zt - 0.3, zt, 0)]
        for z0, z1, win in cuts:
            if win:
                quad(m, wf, s0, s1, z0, z1, "glass", -0.2)
                for k in range(1, 3):
                    K.bar_h(m, wf, s0, s1, z0 + (z1 - z0) * k / 3, 0.05, -0.2, -0.13, "sash")
                for z in (z0, z1):
                    K.bar_h(m, wf, s0, s1, z, 0.07, -0.2, -0.12, "sash")
            else:
                quad(m, wf, s0, s1, z0, z1, "taupe", -0.17)
        K.bar_v(m, wf, (s0 + s1) / 2, 0.07, 0.3, zt - 0.3, -0.2, -0.11, "sash")
        if sgn < 0:
            door(m, wf, (s0 + s1) / 2 , 1.0, 2.15, -0.05, leaves=1, mat="door", solid=True)
        if m.lod == 0:                                                                  # reveal at the cream jamb
            x = s(vs)
            m.poly([wf.P(x, ZB, 0), wf.P(x, zt, 0), wf.P(x, zt, -0.2), wf.P(x, ZB, -0.2)], "cream", tuple(c * (1 if s(ve) > x else -1) for c in wf.d3()))
    flat(m, a, b, 55.5, vb, zt, "roof")
    walls(m, [(b, 55.5), (a, 55.5)][::-1], D.ROOF62, zt, "cream")
    # letters: north-facing, so they read from the east end of the face
    n = WF((u1, vf), (u0, vf))
    for k, w in enumerate(D.LETTERS):
        K.text(m, n, 1.35, 3.78 - 0.47 * k, w, 0.265, "letterw", 0.0, 0.05)


def entrance(m):
    """San Fernando Street: flat canopy, glazed vestibule, maroon post, brick garden wall."""
    u0, u1, v0, v1, z0, z1 = D.CANOPY
    m.box(u0, u1, v0, v1, z0, z1, "cream", skip="")
    if m.lod == 0:
        m.box(u0 + 0.12, u1 - 0.12, v0, v1 - 0.12, z1 - 0.005, z1 + 0.01, "roof", skip="WESNB")
        for u in (34.0, 36.6):
            m.box(u - 0.6, u + 0.6, 60.55, 60.75, z0 - 0.02, z0 + 0.01, "lamp", skip="T")
    a, b, vf = D.VEST
    m.wbox(WF((b, vf), (a, vf)), 0, b - a, -0.02, 0, ZB, 0.02, "white2", skip="KB")
    storefront(m, WF((b, vf), (a, vf)), 0, b - a, 0.0, z0, 2, rails=(1.02, 2.2), frame="sash")
    storefront(m, WF((b, D.N_FACE - 0.9), (b, vf)), 0, vf - D.N_FACE + 0.9, 0.0, z0, 2, rails=(1.02, 2.2), frame="sash", doors=(0, 1))
    storefront(m, WF((a, vf), (a, D.TOWER[2] - 0.5)), 0, vf - D.TOWER[2] + 0.5, 0.0, z0, 1, rails=(1.02, 2.2), frame="sash")
    p = (32.15, 61.2)
    m.box(p[0] - 0.06, p[0] + 0.06, p[1] - 0.06, p[1] + 0.06, ZB, z0 + 0.02, "maroonpt", skip="TB")
    w0, w1, a0, a1, zt = D.GARDEN_WALL
    m.box(w0, w1, a0, a1, ZB, zt + (0.0), "brick", skip="B")


def west_wing(m):
    top = D.EDGE62
    n = WF((D.N_WEST, 51.05), (-56.55, 51.05))
    m.wall(n, ZB, top, "cream")
    door(m, n, 2.38, 1.8, 2.75, 0.06, mat="sash", transom=2.15)
    w = WF((-56.55, 51.05), (-56.55, 40.45))                                            # stair at the corner: plain, one tall window
    m.wall(w, ZB, top, "cream", [Op(2.2, 1.5, 3.6, 12.2, fill="none", depth=0.2)])
    curtain(m, w, 1.45, 2.95, 3.6, 12.2, 2, "vvsvvvsvvv", heavy=2, out=-0.1, depth=0.08, glass="glass", solid="taupe", frame="sash", drapes=0)
    door(m, w, 8.55, 2.0, 2.75, 0.06, mat="sash", transom=2.15)
    m.wbox(w, 7.3, 9.8, -0.02, 1.2, 2.95, 3.12, "cream", skip="K")
    walls(m, [(-56.55, 40.45), (D.W_FACE, 40.45)], ZB, top, "cream")
    f = WF((D.W_FACE, 40.45), (D.W_FACE, -19.12))                                       # 7th Street [E] rhythm of the street side, flat [L]
    es = [0.6 + D.BAY * k for k in range(10)]
    frame62(m, f, es, depth=0.34, sills=(1.42, 6.0, 9.95), up=0.30, doors=None)
    quad(m, f, 0, 0.6, ZB, top, "cream")
    quad(m, f, es[-1], f.L, ZB, top, "cream")
    door(m, f, 56.02 + 1.4, 1.8, 2.75, 0.06, mat="sash", transom=2.15)
    walls(m, [(D.W_FACE, -19.12), (-57.24, -19.12), (-57.24, -26.76)], ZB, top, "cream")
    s = WF((-57.24, -26.76), (D.W_YARD, -26.76))
    m.wall(s, ZB, top, "cream", [Op(2.4, 1.5, 3.6, 12.2, fill="none", depth=0.2)])
    curtain(m, s, 1.65, 3.15, 3.6, 12.2, 2, "vvsvvvsvvv", heavy=2, out=-0.1, depth=0.08, glass="glass", solid="taupe", frame="sash", drapes=0)
    door(m, s, 57.24 - 51.05, 1.8, 2.75, 0.06, mat="sash", transom=2.15)
    if m.lod == 0:
        for z0, z1 in ((2.2, 4.2), (6.2, 8.2), (10.1, 12.1)):
            window62(m, s, 14.5, 19.0, z0, z1, 0.09, 3)
    y = WF((D.W_YARD, -26.76), (D.W_YARD, D.N_YARD))
    es = [y.L * k / 9 for k in range(10)]
    frame62(m, y, es, doors={1: (3.4, 1.9, 2), 6: (1.2, 1.0, 1)})


def middle_wing(m):
    top = D.EDGE62
    f = WF((3.72, D.N_YARD), (3.72, 10.17))
    frame62(m, f, [f.L * k / 3 for k in range(4)], doors={1: (1.0, 1.9, 2)})
    s = WF((3.72, 10.17), (16.9, 10.17))
    ops = [Op(x, 3.2, z0, z1, fill="none", depth=0.14) for z0, z1 in ((9.95, 12.1),) for x in (4.0, 9.2)] if m.lod == 0 else []
    m.wall(s, ZB, top, "cream", ops)
    for o in ops:
        window62(m, s, o.a, o.b, o.z0, o.z1, -0.05, 3)
    w = WF((16.9, 10.17), (16.9, -15.4))
    frame62(m, w, [w.L * k / 4 for k in range(5)], depth=0.3, floors=(1, 2), up=0.3)
    walls(m, [(16.9, -15.4), (20.0, -15.4)], 4.5, top, "cream")
    # low laboratory block in the yard
    a = WF((4.33, 10.17), (4.33, -20.65))
    m.wall(a, ZB, 6.1, "cream")
    b = WF((4.33, -20.65), (20.0, -20.65))
    m.wall(b, ZB, 6.1, "cream")
    if m.lod == 0:
        for wf, xs in ((a, (3.6, 9.6, 15.6, 21.6, 27.6)), (b, (3.2, 9.0))):
            for i, x in enumerate(xs):
                if i % 2 == 0:                                                          # roll-up door
                    m.wbox(wf, x - 1.65, x + 1.65, 0, 0.10, ZB, 3.35, "door", skip="KB")
                    quad(m, wf, x - 1.5, x + 1.5, ZB, 3.2, "louvre", 0.115)
                    for k in range(12):
                        m.wbox(wf, x - 1.5, x + 1.5, 0.11, 0.135, 0.12 + 0.26 * k, 0.17 + 0.26 * k, "louvredk", skip="KLR")
                else:
                    window62(m, wf, x - 1.8, x + 1.8, 2.2, 4.1, 0.09, 3)
            m.wbox(wf, 0, wf.L, 0, 0.06, 4.55, 4.75, "cream", skip="KLR")
        door(m, a, 12.6, 1.0, 2.15, 0.07, leaves=1, mat="door", solid=True)
    roof(m, [(4.33, -20.65), (20.0, -20.65), (20.0, -15.4), (16.9, -15.4), (16.9, 10.17), (4.33, 10.17)], 4.63, 6.1, 0.22)
    m.box(4.7, 13.0, 5.3, 10.17, 4.6, 6.8, "cream", skip="BN", top="roof")


def link(m):
    """Covered walk between the 7th Street wing and the south wing."""
    a, b, v0, v1 = -50.0, -47.09, D.S_YARD, -26.76
    for wf in (WF((a, v1), (a, v0)), WF((b, v0), (b, v1))):
        quad(m, wf, 0, wf.L, 3.2, 13.0, "cream")
        if m.lod == 0:
            for z0 in (4.6, 9.0):
                window62(m, wf, 0.45, wf.L - 0.45, z0, z0 + 2.1, 0.09, 2)
    flat(m, a, b, v0, v1, 3.2, "cream", up=False)
    flat(m, a, b, v0, v1, 13.0, "roof")
    wf = WF((b - 0.25, v0), (b - 0.25, v1))
    storefront(m, wf, 0, wf.L, 0.0, 3.2, 2, frame="sash", doors=(1,))
    wf = WF((b - 0.36, v1), (b - 0.36, v0))
    storefront(m, wf, 0, wf.L, 0.0, 3.2, 2, frame="sash", doors=(0,))
    if m.lod == 0:
        m.box(-48.9, -48.1, -28.1, -27.9, 3.18, 3.21, "lamp", skip="T")


RING62 = [(D.N_EAST, D.N_FACE), (D.N_WEST, D.N_FACE), (D.N_WEST, 51.05), (-56.55, 51.05), (-56.55, 40.45), (D.W_FACE, 40.45), (D.W_FACE, -19.12),
          (-57.24, -19.12), (-57.24, -26.76), (D.W_YARD, -26.76), (D.W_YARD, D.N_YARD), (3.72, D.N_YARD), (3.72, 10.17), (16.9, 10.17), (16.9, -15.4),
          (20.0, -15.4), (20.0, -7.0), (26.0, -7.0), (26.0, -3.0), (35.6, -3.0), (35.6, 34.7), (47.94, 34.7), (47.94, 41.2), (D.N_EAST, 41.2)]


def roofs62(m):
    roof(m, RING62, D.ROOF62, D.EDGE62, 0.45)
    u0, u1, v0, v1, z = D.PENT
    m.box(u0, u1, v0, v1, 13.0, z, "cream", skip="B", top="roof")
    if m.lod == 0:
        for wf in (WF((u0, v0), (u1, v0)), WF((u1, v1), (u0, v1))):
            for k in range(5):
                quad(m, wf, 2.0 + 7.2 * k, 5.6 + 7.2 * k, 14.0, 16.0, "louvredk", 0.012)
                for j in range(8):
                    m.wbox(wf, 2.0 + 7.2 * k, 5.6 + 7.2 * k, 0.01, 0.06, 14.05 + 0.25 * j, 14.13 + 0.25 * j, "louvre", skip="K")
    for q in ((-46.5, -43.0, 14.0, 18.0, 15.0), (-42.5, -40.5, -9.0, -7.0, 15.2), (6.0, 11.0, 42.0, 45.0, 14.3), (38.0, 40.5, 42.8, 45.2, 15.4),
              (6.2, 9.6, 20.5, 25.0, 14.9), (30.5, 33.0, 31.5, 35.0, 14.6), (-20.0, -17.0, 47.0, 50.0, 14.5), (22.0, 25.0, 20.0, 23.0, 14.4)):
        unit(m, q[0], q[1], q[2], q[3], D.ROOF62, q[4])


# ==================================================================================================== 1988 wing
def south_front(m):
    f = WF((-57.82, D.S_FACE), (16.95, D.S_FACE))
    S = lambda u: u + 57.82  # noqa: E731
    g0, g1 = D.S_GRID
    z0, z1 = D.S_GRID_Z
    top = D.S_PAR
    # tiled west end with square windows [P] top one, [E] the two below it
    ops = [Op(S(-49.15), 1.7, a, b, fill="none", depth=0.18) for a, b in D.STAIR_WIN]
    m.wall(f, ZB, top, "tile", ops, s0=0, s1=S(-47.4))
    for o in ops:
        square_window(m, f, o)
    quad(m, f, S(-47.4), f.L, z1, top, "tile")
    # the big glass grid: three panes to a column bay, ten rows
    curtain(m, f, S(g0), S(g1), z0, z1, 39, VS, drapes=0.30)
    # white band, soffit, second floor
    quad(m, f, S(g0), S(g1), 7.0, z0, "white", 0.03)
    flat(m, g0, g1, D.S_FACE - 0.03, D.S_2ND, 7.0, "white2", up=False)
    b = WF((g0, D.S_2ND), (16.95, D.S_2ND))
    L = b.L
    n = 39
    pitch = (g1 - g0) / n
    quad(m, b, 0, L, 3.3, 5.2, "white")
    quad(m, b, 0, L, 5.2, 7.0, "glass", -0.08)
    if m.lod == 0:
        for i in range(n):
            if m.rng.random() < 0.22:
                quad(m, b, i * pitch, (i + 1) * pitch, 5.2 if m.rng.random() < 0.4 else 6.0, 7.0, "curtain", -0.068)
        m.poly([b.P(0, 5.2, 0), b.P(L, 5.2, 0), b.P(L, 5.2, -0.08), b.P(0, 5.2, -0.08)], "white", (0, 0, 1))
        for i in range(n + 1):
            quad(m, b, i * pitch - 0.012, i * pitch + 0.012, 3.3, 5.2, "joint", 0.004)
        for u in D.COLS_S:
            quad(m, f, S(u) - 0.012, S(u) + 0.012, 7.0, z0 - 0.06, "joint", 0.035)
    for i in range(n + 1):
        K.bar_v(m, b, min(max(i * pitch, 0.04), L), 0.07, 5.2, 7.0, -0.08, 0.0, "frame")
    for z in (5.24, 6.94):
        K.bar_h(m, b, 0, L, z, 0.08, -0.08, 0.01, "frame")
    flat(m, g0, 16.95, D.S_2ND, D.S_GROUND, 3.3, "white2", up=False)
    # ground floor behind the columns
    g = WF((g0, D.S_GROUND), (16.95, D.S_GROUND))
    storefront(m, g, 0, g1 - g0, 0.0, 3.3, 39, doors=(19, 37), heavy=3)
    quad(m, g, g1 - g0, g.L, ZB, 3.3, "tile")
    walls(m, [(g0, D.S_2ND), (g0, D.S_GROUND)], ZB, 3.3, "tile")
    walls(m, [(16.95, D.S_GROUND), (16.95, D.S_FACE)], ZB, z1, "tile")
    # slots at both ends of the grid
    walls(m, [(-47.4, D.S_FACE), (-47.4, D.S_2ND)], ZB, z1, "tile")
    walls(m, [(g0, D.S_2ND), (g0, D.S_FACE)], 7.0, z1, "tile")
    walls(m, [(g1, D.S_FACE), (g1, D.S_2ND)], 7.0, z1, "tile")
    s = WF((-47.4, D.S_2ND), (g0, D.S_2ND))
    curtain(m, s, 0, s.L, 2.9, z1, 2, "vv" + "s" + "vvvv" + "s" + "vvvv" + "s" + "vvv", heavy=2, drapes=0, out=0.0)
    storefront(m, s, 0, s.L, 0.0, 2.9, 1, rails=(), doors=(0,), out=0.0)
    quad(m, WF((g1, D.S_2ND), (16.95, D.S_2ND)), 0, 16.95 - g1, 7.0, z1, "tile")
    flat(m, -47.4, g0, D.S_FACE, D.S_2ND, z1, "white2", up=False)
    flat(m, g1, 16.95, D.S_FACE, D.S_2ND, z1, "white2", up=False)
    # columns
    for u in D.COLS_S:
        m.cyl((u, D.S_COL, ZB), (u, D.S_COL, 7.02), 0.31, "white", n=20 if m.lod == 0 else 6)
        if m.lod == 0:
            m.box(u - 0.16, u + 0.16, D.S_COL + 0.2, D.S_2ND + 0.02, 3.62, 4.75, "white", skip="N")


def square_window(m, wf, o):
    """1.7 m square light with a thin metal frame, 18 cm back in the tile."""
    g = -0.16
    quad(m, wf, o.a, o.b, o.z0, o.z1, "teal", g)
    if m.lod == 0:
        if m.rng.random() < 0.7:
            quad(m, wf, o.a, o.a + o.w * m.rng.choice((0.4, 1.0)), o.z0, o.z1, "curtain", g + 0.01)
        for s in (o.a + 0.03, o.b - 0.03):
            m.wbox(wf, s - 0.03, s + 0.03, g, g + 0.06, o.z0, o.z1, "frame", skip="KTB")
        for z in (o.z0 + 0.03, o.z1 - 0.03):
            m.wbox(wf, o.a, o.b, g, g + 0.055, z - 0.03, z + 0.03, "frame", skip="KLR")


def big_bay(m, wf, s0, s1, name_door):
    """Three-storey window in the middle of the west and east ends."""
    z1 = 16.9
    m.wall(wf, ZB, D.S_PAR, "tile", [Op((s0 + s1) / 2, s1 - s0, ZB + 0.02, z1, fill="none", depth=0.35)])
    n = 3 * max(1, round((s1 - s0) / 4.5))
    curtain(m, wf, s0, s1, 3.7, z1, n, "vv" + "sssvv" + "sssvv" + "sss", out=-0.25)
    storefront(m, wf, s0, s1, 0.0, 3.7, n, out=-0.25, doors=(name_door,), rails=(0.95, 2.35), heavy=3)


def south_wing_rest(m):
    top = D.S_PAR
    walls(m, [(-58.46, -52.09), (-57.82, -52.09), (-57.82, D.S_FACE)], ZB, top, "tile")
    walls(m, [(-57.75, D.S_YARD), (-57.75, -30.92), (-58.46, -30.9)], ZB, top, "tile")
    big_bay(m, WF((-58.46, -30.9), (-58.46, -52.09)), 6.1, 15.1, 5)
    walls(m, [(49.33, -48.27), (51.5, -48.27)], ZB, top, "tile")
    big_bay(m, WF((51.5, -48.27), (51.5, D.S_YARD)), 3.8, 15.8, 4)
    # yard side
    f = WF((51.5, D.S_YARD), (-57.75, D.S_YARD))
    S = lambda u: 51.5 - u  # noqa: E731
    quad(m, f, 0, 0.6, ZB, D.E_ROOF - 0.1, "tile")                                      # the step in the east side
    quad(m, f, 0, S(20.0), D.E_ROOF - 0.1, top, "tile")
    a, b = S(19.4), S(-44.5)
    z0, z1 = 4.0, 12.3
    quad(m, f, S(20.0), a, 4.0, z1, "tile")
    quad(m, f, b, S(-57.75), ZB, z1, "tile")
    cols = [15.3 - D.COL_PITCH * k for k in range(13)]
    ops = [Op(S(u) + 2.3, 2.3, 14.95, 16.6, fill="none", depth=0.14) for u in cols]
    m.wall(f, z1, top, "tile", ops, s0=S(20.0), s1=f.L)
    for o in ops:
        quad(m, f, o.a, o.b, o.z0, o.z1, "teal", -0.12 if m.lod == 0 else 0.0)
        if m.lod == 0:
            for x in (o.a + 0.03, o.s, o.b - 0.03):
                K.bar_v(m, f, x, 0.06, o.z0, o.z1, -0.12, -0.06, "frame")
            m.wbox(f, o.a - 0.1, o.b + 0.1, -0.02, 0.14, o.z0 - 0.10, o.z0, "white2", skip="K")
    curtain(m, f, a, b, z0, z1, 42, "sssvvssvv", drapes=0.3)
    m.wbox(f, a, b, -0.02, 0.28, z1 - 0.02, z1 + 0.12, "white2", skip="K")
    # ground floor set back 0.6 m behind plain piers
    k = f.shifted(-0.6)
    flat(m, -44.5, 20.0, D.S_YARD - 0.6, D.S_YARD, z0, "white2", up=False)
    walls(m, [(-44.5, D.S_YARD), (-44.5, D.S_YARD - 0.6)], ZB, z0, "tile")
    step = (b - S(20.0)) / 14
    for i in range(14):
        s0, s1 = S(20.0) + step * i, S(20.0) + step * (i + 1)
        if i in (2, 6, 11):
            storefront(m, k, s0, s1, 0.0, z0, 3, doors=(1,), rails=(0.95, 2.35))
        elif i in (4, 9):
            quad(m, k, s0, s1, ZB, z0, "white")
            quad(m, k, s0 + 0.5, s1 - 0.5, 0.3, 3.4, "louvredk", 0.012)
            if m.lod == 0:
                for q in range(16):
                    m.wbox(k, s0 + 0.5, s1 - 0.5, 0.0, 0.07, 0.35 + 0.19 * q, 0.42 + 0.19 * q, "louvre", skip="K")
        else:
            quad(m, k, s0, s1, ZB, 2.0, "white")
            quad(m, k, s0, s1, 2.0, z0, "glass", 0.0)
            for q in range(4):
                K.bar_v(m, k, min(max(s0 + step * q / 3, s0 + 0.04), s1 - 0.04), 0.07, 2.0, z0, 0.0, 0.06, "frame")
            K.bar_h(m, k, s0, s1, 2.03, 0.07, 0.0, 0.07, "frame")
        m.wbox(f, s0 - 0.22, s0 + 0.22, -0.62, 0.0, ZB, z0 + 0.02, "tile", skip="KTB")
    door(m, f, S(-48.6), 1.8, 2.75, 0.06, mat="frame", transom=2.2)
    if m.lod == 0:
        for z in (6.0, 10.4):
            o = Op(S(-54.0), 1.7, z, z + 1.7)
            quad(m, f, o.a, o.b, o.z0, o.z1, "teal", 0.012)
            for x in (o.a, o.b):
                m.wbox(f, x - 0.03, x + 0.03, 0, 0.05, o.z0, o.z1, "frame", skip="K")
            for q in (o.z0, o.z1):
                m.wbox(f, o.a, o.b, 0, 0.045, q - 0.03, q + 0.03, "frame", skip="K")


def louvred_disc(m, wf, s, z, r):
    """Round louvred vent on a roof screen."""
    n = 28 if m.lod == 0 else 10
    ring = [(s + r * math.cos(K.geo.TAU * i / n), z + r * math.sin(K.geo.TAU * i / n)) for i in range(n)]
    m.poly([wf.P(x, y, 0.02) for x, y in ring], "louvredk", wf.n3())
    if m.lod:
        return
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        q = lambda x, y, k: (s + (x - s) * k, z + (y - z) * k)  # noqa: E731
        a, b, c, d = (x0, y0), (x1, y1), q(x1, y1, 1.07), q(x0, y0, 1.07)
        m.poly([wf.P(*a, 0.07), wf.P(*b, 0.07), wf.P(*c, 0.07), wf.P(*d, 0.07)], "white2", wf.n3())
        m.poly([wf.P(*d, 0.07), wf.P(*c, 0.07), wf.P(*c, -0.01), wf.P(*d, -0.01)], "white2")
    for i in range(11):
        y = z - r + 2 * r * (i + 0.5) / 11
        h = math.sqrt(max(0.0, r * r - (y - z) ** 2)) - 0.02
        if h > 0.1:
            m.wbox(wf, s - h, s + h, 0.0, 0.10, y - 0.035, y + 0.035, "louvre", skip="K")


def south_roof(m):
    ring = [(-58.46, -52.09), (-57.82, -52.09), (-57.82, D.S_FACE), (16.95, D.S_FACE), (16.95, -49.0), (36.05, -49.0), (36.05, D.GAP_V), (39.4, D.GAP_V),
            (39.4, -48.27), (51.5, -48.27), (51.5, D.S_YARD), (-57.75, D.S_YARD), (-57.75, -30.92), (-58.46, -30.9)]
    roof(m, ring, D.S_ROOF, D.S_PAR, 0.32, inner="tile", cap="white2")
    z0, z1, lid = D.S_ROOF - 0.05, 23.3, 22.2
    t = 0.25
    # screens: long back wall, west wall, front wall and three pods with round vents
    m.box(-53.7, 9.5, -31.35, -31.1, z0, z1, "cream", skip="B")
    m.box(-53.7, -53.45, -40.2, -31.1, z0, z1, "cream", skip="B")
    pods = [(-53.7, -44.0), (-26.3, -16.5), (0.8, 10.6)]
    for i, (a, b) in enumerate(pods):
        v0 = -48.0
        m.box(a, b, v0, -40.2, z0, z1, "cream", skip="BT")
        roof(m, [(a, v0), (b, v0), (b, -40.2), (a, -40.2)], lid, z1, t, mat="louvredk")
        f = WF((a, v0), (b, v0))
        for s in (f.L / 2 - 2.65, f.L / 2 + 2.65):
            louvred_disc(m, f, s, 21.0, 1.3)
    for a, b in ((-44.0, -26.3), (-16.5, 0.8)):
        m.box(a, b, -40.45, -40.2, z0, z1, "cream", skip="B")
        # sloped skylights at the foot of the screen
        p = [(a + 0.8, -43.1, 18.6), (b - 0.8, -43.1, 18.6), (b - 0.8, -40.44, 21.6), (a + 0.8, -40.44, 21.6)]
        m.poly(p, "teal", (0, -1, 1))
        for q, n in ((0, (-1, 0, 0)), (1, (1, 0, 0))):
            x = p[q][0]
            m.poly([(x, -43.1, z0), (x, -40.44, z0), (x, -40.44, 21.6), (x, -43.1, 18.6)], "white2", n)
        quad(m, WF((a + 0.8, -43.1), (b - 0.8, -43.1)), 0, b - a - 1.6, z0, 18.6, "white2")
        if m.lod == 0:
            nb = int((b - a - 1.6) / 1.5)
            for k in range(nb + 1):
                x = a + 0.8 + (b - a - 1.6) * k / nb
                m.poly([(x - 0.04, -43.1, 18.63), (x + 0.04, -43.1, 18.63), (x + 0.04, -40.44, 21.63), (x - 0.04, -40.44, 21.63)], "frame", (0, -1, 1))
    K.lean_to(m, ((11.3, -43.9), (16.6, -43.9), 18.75), ((11.3, -40.5), (16.6, -40.5), 21.9), z0)
    for a, b, z in ((-51.9, -44.4, lid), (-42.5, -37.0, 23.2), (-33.0, -25.0, 19.3), (-22.5, -16.0, lid), (-10.0, -2.0, 19.4), (2.5, 9.4, lid)):
        unit(m, a, b, -37.0, -33.4, D.S_ROOF, z)
    for a, b, c, d, z in ((40.0, 46.0, -45.0, -41.0, 21.0), (46.5, 49.5, -36.0, -33.0, 19.9), (-57.0, -55.0, -40.0, -36.0, 19.8)):
        unit(m, a, b, c, d, D.S_ROOF, z)


def east_wing(m):
    top, roofz = D.E_PAR, D.E_ROOF
    z0, z1 = D.E_GRID_Z
    f = WF((D.E_FACE, -21.07), (D.E_FACE, 34.7))
    S = lambda v: v + 21.07  # noqa: E731
    quad(m, f, 0, f.L, z1, top, "tile")
    a, b = S(-20.4), S(34.1)
    curtain(m, f, a, b, z0, z1, 36, "sssvvssvv", drapes=0.3)
    quad(m, f, 0, a, z0, z1, "tile")
    quad(m, f, b, f.L, z0, z1, "tile")
    m.wbox(f, a, b, -0.02, 0.30, z1 - 0.02, z1 + 0.13, "white2", skip="K")
    g = f.shifted(-0.75)
    m.poly([f.P(0, z0, 0), f.P(f.L, z0, 0), f.P(f.L, z0, -0.75), f.P(0, z0, -0.75)], "white2", (0, 0, -1))
    m.wbox(f, 0, f.L, -0.03, 0.02, z0 - 0.02, z0 + 0.30, "white", skip="K")
    edges = [0.0] + sorted(S(v) for v in D.E_COLS) + [f.L]
    edges = [e for i, e in enumerate(edges) if i == 0 or e - edges[i - 1] > 1.0]
    for i, (p, q) in enumerate(zip(edges[:-1], edges[1:])):
        if i in (1, 4):
            storefront(m, g, p, q, 0.0, z0, 6, doors=(3,), rails=(0.95, 2.35), heavy=3)
        elif i == 3:
            quad(m, g, p, q, ZB, z0, "white")
            for r in (p + 1.0, p + 5.0):
                m.wbox(g, r, r + 3.3, 0, 0.10, ZB, 3.3, "door", skip="KB")
                quad(m, g, r + 0.12, r + 3.18, ZB, 3.2, "louvre", 0.115)
                if m.lod == 0:
                    for k in range(12):
                        m.wbox(g, r + 0.12, r + 3.18, 0.11, 0.135, 0.12 + 0.26 * k, 0.17 + 0.26 * k, "louvredk", skip="KLR")
        else:
            quad(m, g, p, q, ZB, 2.0, "white")
            quad(m, g, p, q, 2.0, z0, "glass")
            n = max(2, round((q - p) / 1.53))
            for k in range(n + 1):
                K.bar_v(m, g, min(max(p + (q - p) * k / n, p + 0.04), q - 0.04), 0.07, 2.0, z0, 0.0, 0.06, "frame")
            K.bar_h(m, g, p, q, 2.03, 0.07, 0.0, 0.07, "frame")
    for e in edges:
        s0, s1 = max(0.0, e - 0.28), min(f.L, e + 0.28)
        m.wbox(f, s0, s1, -0.77, 0.0, ZB, z0, "tile", skip="KTB")
    # link to the south wing, 0.6 m back
    r = WF((50.9, D.S_YARD), (50.9, -21.07))
    quad(m, r, 0, r.L, z1, top, "tile")
    curtain(m, r, 0.3, r.L, z0, z1, 5, "sssvvssvv", drapes=0.3)
    quad(m, r, 0, 0.3, z0, z1, "tile")
    quad(m, r, 0, r.L, ZB, z0, "tile")
    door(m, r, 5.9, 1.9, 2.3, 0.06, mat="door", solid=True, louvre=True)
    walls(m, [(50.9, -21.07), (51.5, -21.07)], ZB, top, "tile")
    # north end, inner sides
    n = WF((51.5, 34.7), (35.6, 34.7))
    quad(m, n, 0, 51.5 - 47.94, ZB, top, "tile")
    quad(m, n, 51.5 - 47.94, n.L, 13.0, top, "tile")
    walls(m, [(35.6, 34.7), (35.6, -3.0), (26.0, -3.0), (26.0, -7.0), (20.0, -7.0), (20.0, -15.4)], 13.0, top, "tile")
    w = WF((20.0, -15.4), (20.0, D.S_YARD))
    quad(m, w, 0, 20.65 - 15.4, 4.5, top, "tile")
    s0 = 20.65 - 15.4
    quad(m, w, s0, w.L, z1, top, "tile")
    quad(m, w, s0, w.L, ZB, 4.0, "tile")
    quad(m, w, s0, s0 + 0.5, 4.0, z1, "tile")
    curtain(m, w, s0 + 0.5, w.L, 4.0, z1, 5, "sssvvssvv", drapes=0.3)
    door(m, w, s0 + 4.2, 1.9, 2.3, 0.06, mat="door", solid=True, louvre=True)
    ring = [(51.5, 34.7), (35.6, 34.7), (35.6, -3.0), (26.0, -3.0), (26.0, -7.0), (20.0, -7.0), (20.0, D.S_YARD), (50.9, D.S_YARD), (50.9, -21.07), (51.5, -21.07)]
    roof(m, ring, roofz, top, 0.30, inner="tile", cap="white2")
    for a, b, c, d, z, lid in ((35.5, 45.0, 20.7, 30.6, 19.0, 17.0), (36.6, 45.0, 1.6, 12.6, 19.0, 17.0), (33.4, 45.2, -16.4, -6.6, 18.9, 17.6)):
        m.box(a, b, c, d, roofz - 0.05, z, "cream", skip="BT")
        roof(m, [(a, c), (b, c), (b, d), (a, d)], lid, z, 0.22, mat="louvredk")
        if m.lod == 0:
            for wf in (WF((b, c), (b, d)), WF((a, d), (a, c))):
                quad(m, wf, 1.0, wf.L - 1.0, 15.0, 17.6, "louvredk", 0.012)
                for k in range(10):
                    m.wbox(wf, 1.0, wf.L - 1.0, 0.0, 0.07, 15.05 + 0.26 * k, 15.15 + 0.26 * k, "louvre", skip="K")
    m.box(25.5, 33.4, -16.4, -16.15, roofz - 0.05, 18.9, "cream", skip="B")
    # skylights: along the seam with the 1962 roof, and a ring [L][P: city photo 2026]
    K.lean_to(m, ((32.7, -2.4), (32.7, 33.4), 13.2), ((35.58, -2.4), (35.58, 33.4), 14.75), 12.95)
    for q in ((23.8, 25.2, -26.4, -16.9), (27.8, 29.2, -26.4, -16.9), (25.2, 27.8, -18.3, -16.9), (25.2, 27.8, -26.4, -25.0)):
        m.box(*q, roofz - 0.05, 14.95, "white2", skip="B", top="teal")
    for q in ((28.5, 30.5, -13.5, -7.6, 16.3), (37.5, 39.0, -21.5, -19.0, 17.0), (43.0, 45.5, -24.0, -20.0, 16.5)):
        unit(m, q[0], q[1], q[2], q[3], roofz, q[4])


# ==================================================================================================== drum, stair block, pavilion
def drum(m):
    R, C = D.R, D.C
    n0, n1 = D.NOTCH
    hw = math.degrees(D.WIN_W / 2 / R)
    fine = 3.0 if m.lod == 0 else 11.0
    cuts = sorted({-90.0, 90.0, n0, n1} | {a + s * hw for a in D.WINDOWS for s in (-1, 1)})
    angs = [cuts[0]]
    for a, b in zip(cuts[:-1], cuts[1:]):
        angs += K.span(a, b, fine)[1:]
    zb, zt = D.DRUM_Z
    zs = [zb, *D.WIN_Z, D.NOTCH_Z, 19.5, zt]
    win = lambda a: any(abs(a - w) < hw for w in D.WINDOWS)  # noqa: E731

    def hole(a0, a1, z0, z1):
        mid = (a0 + a1) / 2
        return (win(mid) and z0 >= D.WIN_Z[0] - 1e-6 and z1 <= D.WIN_Z[1] + 1e-6) or (n0 < mid < n1 and z0 >= D.NOTCH_Z - 1e-6)

    K.arcwall(m, angs, zs, R, lambda z0, z1: "tilelt" if z0 >= 19.5 else "tile", hole)
    for w in D.WINDOWS:
        a, b = K.polar(w - hw, R), K.polar(w + hw, R)
        wf = WF(a, b)
        o = Op(wf.L / 2, wf.L, *D.WIN_Z)
        if m.lod == 0:
            for (p, q), nr in ((((0, o.z0), (0, o.z1)), wf.d3()), (((wf.L, o.z0), (wf.L, o.z1)), tuple(-c for c in wf.d3()))):
                m.poly([wf.P(p[0], p[1]), wf.P(q[0], q[1]), wf.P(q[0], q[1], -0.2), wf.P(p[0], p[1], -0.2)], "tile", nr)
            for z, up in ((o.z0, 1), (o.z1, -1)):
                m.poly([wf.P(0, z, 0.04), wf.P(wf.L, z, 0.04), wf.P(wf.L, z, -0.2), wf.P(0, z, -0.2)], "tile", (0, 0, up))
        square_window(m, wf, o)
    # the tall notch over the entrance
    ua, ub = D.C[0] + R * math.sin(math.radians(n0)), D.C[0] + R * math.sin(math.radians(n1))
    va, vb = K.polar(n0, R)[1], K.polar(n1, R)[1]
    steps = [(D.NOTCH_Z, 17.0, -61.3), (17.0, 19.5, -61.6), (19.5, zt, -62.1)]
    for z0, z1, v in steps:
        k = "tilelt" if z0 >= 19.5 else "tile"
        walls(m, [(ua, va), (ua, v)], z0, z1, k)
        walls(m, [(ub, v), (ub, vb)], z0, z1, k)
        f = WF((ua, v), (ub, v))
        if z0 == D.NOTCH_Z:
            curtain(m, f, 0, f.L, z0, z1, 8, "vvvvvv", heavy=4, thin=0.05, thick=0.12, drapes=0)
        else:
            quad(m, f, 0, f.L, z0, z1, k)
    arc = [K.polar(a, R) for a in angs if n0 - 1e-6 <= a <= n1 + 1e-6]
    m.poly([(*p, D.NOTCH_Z) for p in arc] + [(ub, -61.3, D.NOTCH_Z), (ua, -61.3, D.NOTCH_Z)], "tilelt", (0, 0, 1))
    flat(m, ua, ub, -61.6, -61.3, 17.0, "tile", up=False)
    flat(m, ua, ub, -62.1, -61.6, 19.5, "tilelt", up=False)
    # body behind it, above the south wing
    back = [(36.05, D.C[1]), (36.05, -31.3), (9.5, -31.3), (9.5, -39.8), (16.95, -39.8), (16.95, D.C[1])]
    walls(m, back, 18.3, 19.5, "tile")
    walls(m, back, 19.5, zt, "tilelt")
    walls(m, [(36.05, D.C[1]), (36.05, D.GAP_V)], ZB, 18.3, "tile")
    ring = [K.polar(a, R) for a in angs if a < n0 - 3.2] + [(ua, va), (ua, -62.1), (ub, -62.1), (ub, vb)] + [K.polar(a, R) for a in angs if a > n1 + 3.2] + back[1:-1]
    roof(m, ring, D.DRUM_ROOF, zt, 0.28, inner="tilelt", cap="white2")
    # gabled skylight and the low box in front of it [L][P: city photo 2026]
    zr = D.DRUM_ROOF - 0.05
    for low, sgn in ((22.9, 1), (30.4, -1)):
        K.lean_to(m, ((low, -51.3), (low, -43.1), 23.4), ((26.65, -51.3), (26.65, -43.1), 25.55), zr, bars=1.4, ends="teal")
    m.box(24.7, 30.4, -56.4, -51.3, zr, 23.4, "cream", skip="B", top="white2")
    # two polished exhaust pipes beside the drum [P]
    for u in (9.35, 10.05):
        z = 23.9
        m.cyl((u, -48.75, D.S_ROOF - 0.05), (u, -48.75, z), 0.24, "steel", n=14 if m.lod == 0 else 5)
        if m.lod == 0:
            m.lathe((u, -48.75), [(0.24, z), (0.20, z + 0.14), (0.10, z + 0.23), (0.0, z + 0.26)], "steel", n=14)
            m.cyl((u, -48.75, z - 0.05), (u, -47.9, z - 0.05), 0.2, "steel", n=12)

    # second floor: curved glass over white spandrels, then the lobby
    q0, q1, q2 = D.SPAN_Z
    rs = D.R_SPAN
    ar = K.span(-90, 90, 3.0 if m.lod == 0 else 12.0)
    K.arcwall(m, ar, [q0, q1], rs + 0.05, "white")
    K.panes(m, K.span(-90, 90, 12.0), q1, q2, rs - 0.008, "teal")
    K.arcwall(m, ar, [q2, zb], rs + 0.05, "tile")
    K.arcring(m, ar, rs, R, zb, "tile", False)
    K.arcring(m, ar, D.R_LOBBY - 0.1, rs + 0.05, q0, "white2", False)
    if m.lod == 0:
        K.arcring(m, ar, rs - 0.06, rs + 0.05, q1, "white", True)
        K.arcring(m, ar, rs - 0.06, rs + 0.05, q2, "tile", False)
        for a in range(-90, 90, 12):
            for f in (0.0, 0.5):
                if m.rng.random() < 0.4:
                    K.panes(m, [a, a + 12], q1 + (0.0 if m.rng.random() < 0.6 else 0.9), q2, rs - 0.008, "curtain", f, f + 0.5, out=0.012)
    for a in range(-90, 91, 12):
        if a % 36 != 18:
            K.post(m, a, rs - 0.06, rs + 0.03, 0.08, q1, q2, "frame")
            if m.lod == 0:
                K.post(m, a, rs + 0.04, rs + 0.054, 0.03, q0, q1, "joint")
    K.arcbar(m, ar, rs - 0.05, rs + 0.02, q1, q1 + 0.07, "frame")
    K.arcbar(m, ar, rs - 0.05, rs + 0.02, q2 - 0.07, q2, "frame")
    # lobby glass
    rl = D.R_LOBBY
    al = K.span(-90, 90, 4.0 if m.lod == 0 else 12.0)
    K.arcwall(m, al, [ZB, 0.16], rl + 0.05, "tile")
    K.panes(m, K.span(-90, 90, 12.0), 0.16, q0, rl - 0.008, "glass")
    if m.lod == 0:
        K.arcring(m, al, rl - 0.05, rl + 0.05, 0.16, "frame", True)
    doors = (0, 36)
    for a in range(-90, 91, 12):
        K.post(m, a, rl - 0.05, rl + 0.05, 0.08, 0.16, q0, "sash")
    for z in (0.18, 0.98, 2.32, q0 - 0.08):
        seg = al if z in (0.18, q0 - 0.08) else al
        K.arcbar(m, seg, rl - 0.05, rl + 0.04, z, z + 0.07, "sash")
    for a in doors:
        p, q = K.polar(a - 6, rl + 0.02), K.polar(a + 6, rl + 0.02)
        wf = WF(p, q)
        door(m, wf, wf.L / 2, wf.L - 0.04, q0 - 0.02, 0.14, leaves=2, mat="sash", transom=2.32)
        if m.lod == 0:
            for s in (0.0, wf.L):
                m.wbox(wf, s - 0.03, s + 0.03, -0.05, 0.13, ZB, q0, "sash", skip="KTB")
    # solid ends of the walk-round and the supports
    for a, b in (((16.95, C[1]), (C[0] - rl + 0.1, C[1])), ((C[0] + rl - 0.1, C[1]), (36.05, C[1]))):
        walls(m, [a, b], ZB, zb, "tile")
    for a in D.PILLARS:
        K.post(m, a, R - 1.15, R + 0.05, 1.2, ZB, zb, "tile", skip="TB")
        K.post(m, a, R - 0.4, R + 0.065, 1.2, zb, zb + 0.9, "tilelt", skip="KB")
        if m.lod == 0:
            K.post(m, a, R - 1.17, R + 0.07, 1.24, ZB, 0.2, "tilelt", skip="B")
    if m.lod == 0:                                                                      # handrail by the lobby [P]
        for z in (0.55, 0.98):
            pts = [K.polar(a, rl + 0.85) for a in K.span(-78, -52, 4.0)]
            for p, q in zip(pts[:-1], pts[1:]):
                m.cyl((*p, z), (*q, z), 0.025, "alu", n=6)
        for a in (-78, -65, -52):
            p = K.polar(a, rl + 0.85)
            m.cyl((*p, ZB), (*p, 0.99), 0.03, "alu", n=6)
        for a in K.span(-72, 72, 24):                                                   # lights in the soffit
            p = K.polar(a, 8.0)
            m.cyl((*p, q0 - 0.02), (*p, q0 + 0.02), 0.12, "lamp", n=10, caps=True)


def stair_block(m):
    u0, u1, v0, v1, zr, zp = D.STAIR
    f = WF((u0, v0), (u1, v0))
    ops = [Op(1.85, 1.7, a, b, fill="none", depth=0.18) for a, b in D.STAIR_WIN]
    m.wall(f, ZB, zp, "tile", ops)
    for o in ops:
        square_window(m, f, o)
    walls(m, [(u1, v0), (u1, v1)], ZB, zp, "tile")
    walls(m, [(u1, v1), (u0, v1)], D.S_ROOF - 0.05, zp, "tile")
    walls(m, [(u0, v1), (u0, v0)], ZB, zp, "tile")
    roof(m, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], zr, zp, 0.3, inner="tile", cap="white2")
    for k, w in enumerate(D.LETTERS):
        K.text(m, f, 1.02, 3.92 - 0.44 * k, w, 0.26, "letter", 0.0, 0.05)
    # glass strip between the drum and the stair
    g = WF((36.05, D.GAP_V), (u0, D.GAP_V))
    curtain(m, g, 0, g.L, 2.95, 16.6, 2, "vsvvvvsvvvvsvvvs", heavy=2, drapes=0.15)
    storefront(m, g, 0, g.L, 0.0, 2.95, 2, rails=(0.95, 2.2), doors=(1,))
    quad(m, g, 0, g.L, 16.6, D.S_PAR, "tile")


def pavilion(m):
    P = D.PAV
    top = D.PAV_PAR
    back = D.S_2ND
    ring = [(P[0][0], back)] + P[1:-1] + [(P[-1][0], back)]
    walls(m, ring[:3], ZB, top, "tilelt")
    walls(m, [P[2], P[3]], ZB, top, "tilelt")
    if m.lod == 0:
        for wf in (WF(ring[0], ring[1]), WF(ring[1], ring[2])):                         # joint lines of the blank walls [P]
            for z in (1.3, 3.5):
                quad(m, wf, 0, wf.L, z - 0.02, z + 0.02, "joint", 0.004)
    # curved corner and east side: white panels over green glass
    pts = ring[3:]
    for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        wf = WF(a, b)
        quad(m, wf, 0, wf.L, 3.2, top, "white")
        quad(m, wf, 0, wf.L, ZB, 0.35, "tilelt")
        quad(m, wf, 0, wf.L, 0.35, 3.2, "teal", -0.08)
        n = max(1, round(wf.L / 1.4))
        if m.lod == 0:
            m.poly([wf.P(0, 0.35, 0), wf.P(wf.L, 0.35, 0), wf.P(wf.L, 0.35, -0.08), wf.P(0, 0.35, -0.08)], "frame", (0, 0, 1))
            m.poly([wf.P(0, 3.2, 0), wf.P(wf.L, 3.2, 0), wf.P(wf.L, 3.2, -0.08), wf.P(0, 3.2, -0.08)], "white2", (0, 0, -1))
        for k in range(n + 1):
            s = wf.L * k / n
            if i in (1, 2, 3, 4, 5) and k == 0 and i % 2 == 0:
                continue
            K.bar_v(m, wf, min(max(s, 0.03), wf.L - 0.03), 0.06, 0.35, 3.2, -0.08, 0.0, "frame")
            if m.lod == 0:
                quad(m, wf, min(max(s, 0.012), wf.L - 0.012) - 0.012, min(max(s, 0.012), wf.L - 0.012) + 0.012, 3.2, top, "joint", 0.004)
        for z in (0.39, 1.25, 3.16):
            K.bar_h(m, wf, 0, wf.L, z, 0.07, -0.08, -0.01, "frame")
        if wf.L > 3.0 and m.lod == 0:
            door(m, wf, wf.L * 0.5, 1.8, 2.6, 0.08, mat="frame", glass="teal", transom=2.2)
    roof(m, ring, D.PAV_ROOF, top, 0.25, inner="white", cap="white2")
    if m.lod == 0:                                                                      # handrail on the terrace's parapet
        r = K.inset(ring, 0.12)
        for a, b in zip(r[:-1], r[1:]):
            m.cyl((*a, top + 0.22), (*b, top + 0.22), 0.025, "alu", n=6)
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            for k in range(max(1, round(L / 2.4))):
                t = k / max(1, round(L / 2.4))
                p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                m.cyl((*p, top - 0.05), (*p, top + 0.22), 0.02, "alu", n=5)


# ==================================================================================================== all of it
ZONES = (("north wing", north_wing), ("drive-through", drive_through), ("brick tower", tower), ("San Fernando entrance", entrance), ("7th Street wing", west_wing),
         ("middle wing", middle_wing), ("link", link), ("1962 roofs", roofs62), ("south front", south_front), ("south wing", south_wing_rest),
         ("south roof", south_roof), ("east wing", east_wing), ("drum", drum), ("stair block", stair_block), ("pavilion", pavilion))


def build(lod=0):
    m = Mesh(D.NAME + ("_lod1" if lod else ""), lod)
    for name, fn in ZONES:
        m.zone(name, fn)
    return m


def square(p, h, a=0.0):
    """Square of half width h around p, turned by a degrees."""
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [(p[0] + x * c - y * s, p[1] + x * s + y * c) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]


def collision():
    """Solid outlines at body height, grid coordinates. The yard, the drive-through, the south arcade and the walk round the drum stay open."""
    d0, d1 = D.DRIVE
    north_w = [(d0, D.N_FACE), (D.N_WEST, D.N_FACE), (D.N_WEST, 51.05), (-56.55, 51.05), (-56.55, 40.45), (D.W_FACE, 40.45), (D.W_FACE, -19.12), (-57.24, -19.12),
               (-57.24, -26.76), (D.W_YARD, -26.76), (D.W_YARD, D.N_YARD), (d0, D.N_YARD)]
    north_e = [(D.N_EAST, D.N_FACE), (d1, D.N_FACE), (d1, D.N_YARD), (3.72, D.N_YARD), (3.72, 10.17), (4.33, 10.17), (4.33, -20.65), (20.0, -20.65), (20.0, D.S_YARD),
               (51.5, D.S_YARD), (51.5, 34.7), (47.94, 34.7), (47.94, 41.2), (D.N_EAST, 41.2)]
    lobby = [K.polar(a, D.R_LOBBY + 0.1) for a in K.span(-90, 90, 12.0)]
    south = [(-57.75, D.S_YARD), (-57.75, -30.92), (-58.46, -30.9), (-58.46, -52.09), (-57.82, -52.09), (-57.82, D.S_FACE), (-47.4, D.S_FACE), (-47.4, D.S_2ND),
             (-44.5, D.S_2ND), (-44.5, D.S_GROUND), (-42.43, D.S_GROUND)] + D.PAV[1:-1] + [(-17.38, D.S_GROUND), (16.95, D.S_GROUND), (16.95, D.C[1])] + lobby + \
            [(36.05, D.C[1]), (36.05, D.GAP_V), (39.4, D.GAP_V), (39.4, -53.93), (49.33, -53.93), (49.33, -48.27), (51.5, -48.27), (51.5, D.S_YARD)]
    out = [("1962 wings west of the drive-through", north_w), ("1962 wings and east wing", north_e), ("south wing, pavilion, drum lobby, stair block", south),
           ("brick tower and vestibule", [(26.15, 57.0), (D.VEST[1], 57.0), (D.VEST[1], D.VEST[2]), (32.43, D.VEST[2]), (32.43, 59.9), (26.15, 59.9)]),
           ("garden wall", [(D.GARDEN_WALL[0], D.GARDEN_WALL[2]), (D.GARDEN_WALL[1], D.GARDEN_WALL[2]), (D.GARDEN_WALL[1], D.GARDEN_WALL[3]), (D.GARDEN_WALL[0], D.GARDEN_WALL[3])]),
           ("canopy post", square((32.15, 61.2), 0.08)), ("screen under the link", [(-47.5, -29.2), (-47.3, -29.2), (-47.3, -26.76), (-47.5, -26.76)])]
    out += [("column %.1f" % u, square((u, D.S_COL), 0.3)) for u in D.COLS_S if u > -17.38 or u < -42.43]
    out += [("drum support %d" % a, square(K.polar(a, D.R - 0.55), 0.62, a)) for a in D.PILLARS]
    arc = K.span(-78, -52, 13.0)
    out.append(("handrail by the lobby", [K.polar(a, D.R_LOBBY + 0.79) for a in arc] + [K.polar(a, D.R_LOBBY + 0.91) for a in reversed(arc)]))
    return out


def doors():
    """(name, u, v, outward direction, width, height, main, how sure)"""
    lob = lambda a: (*K.polar(a, D.R_LOBBY), (math.sin(math.radians(a)), -math.cos(math.radians(a))))  # noqa: E731
    pitch = (D.S_GRID[1] - D.S_GRID[0]) / 39
    return [("drum lobby", *lob(0), 1.4, 2.3, True, "photo and nav data"),
            ("drum lobby east", *lob(36), 1.4, 2.3, False, "photo"),
            ("San Fernando vestibule", D.VEST[1], 57.95, (1, 0), 3.3, 2.25, True, "photo"),
            ("south arcade", D.S_GRID[0] + pitch * 19.5, D.S_GROUND, (0, -1), 1.5, 2.25, True, "nav data"),
            ("south arcade by the drum", D.S_GRID[0] + pitch * 37.5, D.S_GROUND, (0, -1), 1.5, 2.25, False, "photo"),
            ("south slot", -45.95, D.S_2ND, (0, -1), 2.8, 2.25, False, "nav data"),
            ("drum and stair gap", 38.55, D.GAP_V, (0, -1), 1.6, 2.25, False, "photo"),
            ("7th Street south wing", -58.2, -30.9 - (6.1 + 9.0 * 5.5 / 6), (-1, 0), 1.4, 2.25, False, "nav data"),
            ("7th Street north corner", -55.48, 51.05, (0, 1), 1.8, 2.15, False, "nav data"),
            ("7th Street corner", -56.55, 42.5, (-1, 0), 2.0, 2.15, False, "nav data"),
            ("7th Street", D.W_FACE, -16.97, (-1, 0), 1.8, 2.15, False, "nav data, moved 1.4 m"),
            ("covered walk north", -51.05, -26.76, (0, -1), 1.8, 2.15, False, "nav data"),
            ("covered walk south", -48.6, D.S_YARD, (0, 1), 1.8, 2.2, False, "OSM path"),
            ("east service", D.N_EAST, 48.0, (1, 0), 1.95, 2.3, False, "lidar canopy")]
