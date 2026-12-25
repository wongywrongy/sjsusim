"""Spartan Memorial (w25780815): low chapel of buff ledgestone piers, dark wood and tall panes under one clay roof.

    node tools/blender.mjs blender/landmarks/spartan_memorial/build.py [-- --lod1 | --views a,b | --no-preview]

Writes spartan_memorial.blend, override.json, budgets.json, public/models/landmarks/spartan_memorial{,_lod1}.glb.
Grid frame: u bearing 51 deg, v bearing 321 deg, z above baseY 0.31. The front looks west (-u).
Measured (outline, lidar, 2026 aerial): roof edges, ridge 4.88, slope, where the entrance walk arrives.
From archive photos (before the 2023 renovation): piers, panes, doors, leaded glass in the north gable.
Guessed: south gable, wood bay beside the entrance, wall lines 0.95 m behind the roof edge. No plaques or names.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.abspath(os.path.join(HERE, "..", "..")), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np  # noqa: E402

import kit  # noqa: E402
from kit import barge, flat, pane, quad, ridge, tiles  # noqa: E402
from lib import geo, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

NAME, BID, BASE = "spartan_memorial", "w25780815", 0.31
LOW = -0.9
UR, ZR, K = -0.25, 4.88, 0.303                    # ridge line, its height, roof slope
VS, VN = -10.9, 10.8                              # gable walls
W1, W2, E1, E2 = -5.9, -6.75, 5.65, 7.15          # wall planes: west, west front part, east, east part with the back door
CW, CE = -1.6, 4.6                                # where the wide parts begin
D0, D1 = -9.7, -5.85                              # entrance recess
FL = 0.1
CLAY = ("#7a6454", "#806a5a", "#705a4b", "#695447", "#857060", "#756051")


def zr(u):
    return ZR - K * abs(u - UR)


def ledgestone(seed=3, size=768, meters=1.8):
    """Split stone in uneven courses, buff and grey."""
    rng = np.random.default_rng(seed)
    img, h = np.zeros((size, size, 3)), np.zeros((size, size))
    cols = [np.array(T.rgb(c)) for c in ("#b9a585", "#ad9a7d", "#c4b293", "#a08f77", "#b3a48c", "#97897a", "#bfa67f")]
    y = 0
    while y < size:
        t = int(rng.uniform(0.06, 0.15) / meters * size)
        if size - y - t < 0.05 / meters * size:
            t = size - y
        x, off = 0, int(rng.integers(0, size))
        while x < size:
            w = int(rng.uniform(0.18, 0.55) / meters * size)
            if size - x - w < 0.12 / meters * size:
                w = size - x
            c = cols[int(rng.integers(0, len(cols)))] * rng.uniform(0.88, 1.08)
            xs = (np.arange(x, x + w) + off) % size
            ys = np.arange(y, y + t)
            e = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1])[None, :], np.minimum(np.arange(t), np.arange(t)[::-1])[:, None])
            edge = np.clip(e / 4.0, 0, 1)
            img[np.ix_(ys, xs)] = c[None, None, :] * (0.55 + 0.45 * edge[..., None])
            h[np.ix_(ys, xs)] = rng.uniform(0.006, 0.02) * edge
            x += w
        y += t
    n = T.fbm(size, 24, 4, seed + 1) - 0.5
    return T.TexSet(np.clip(img * (1 + 0.28 * n[..., None]), 0, 1), h + 0.008 * n, 0.9, (meters, meters))


def leaded(seed=9, w=512, h=1024):
    """Four tall panes of abstract leaded glass, side by side: irregular lead lines, quiet colours, no figures."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3))
    cols = [np.array(T.rgb(c)) for c in ("#2d3b46", "#3d4a4a", "#54492f", "#6a5a35", "#2b3440", "#463a3a", "#4b5a5c", "#7a6b4a", "#33414f")]
    k = w // 4
    Y, X = np.mgrid[0:h, 0:k]
    for p in range(4):
        n = 95
        sx, sy = rng.uniform(0, k, n), rng.uniform(0, h, n)
        ax = rng.uniform(0.6, 1.5, n)
        d = np.stack([np.maximum(np.abs(X - a) * f, np.abs(Y - b) / f) + 0.3 * (np.abs(X - a) + np.abs(Y - b)) for a, b, f in zip(sx, sy, ax)])
        o = np.argsort(d, axis=0)
        d1, d2 = np.take_along_axis(d, o[:1], 0)[0], np.take_along_axis(d, o[1:2], 0)[0]
        tone = np.array([cols[int(rng.integers(0, len(cols)))] * rng.uniform(0.85, 1.25) for _ in range(n)])
        pic = tone[o[0]]
        pic[(d2 - d1) < 3.2] = np.array(T.rgb("#15161a"))
        img[:, p * k:(p + 1) * k] = pic
    return T.TexSet(np.clip(img, 0, 1), np.zeros((h, w)), 0.2, (1.0, 1.0))


def specs():
    tile = dict(colors=CLAY, weather=0.3)
    return {
        "stone": dict(tex=ledgestone(), rough=0.92, normal=1.2),
        "wood": dict(tex=T.wood(512, (1.2, 1.2), 7, "#4b3725", 6), rough=0.75, normal=0.8, far="timber"),
        "timber": dict(color="#452f1f", rough=0.7),
        "glass": dict(tex=kit.glass_atlas(), rough=0.12, metal=0.3),
        "leaded_glass": dict(tex=leaded(), rough=0.25, metal=0.1, far="glass", extras={"rooms": False}),     # keeps its picture: not clear glass
        "tile": dict(tex=T.barrel_tile(512, profile=0.0, **tile), rough=0.9, normal=0.9, far="tile_flat"),
        "tile_flat": dict(tex=T.barrel_tile(512, profile=1.0, **tile), rough=0.9),
        "step": dict(tex=T.concrete(512, 3.0, "#b1aca0", 9, mottle=0.08, pits=0.4), rough=0.9, normal=0.6, far="stone"),
    }


def pier(m, wf, s, w=0.75, out=0.32, top=2.8, back=-0.1):
    m.wbox(wf, s - w / 2, s + w / 2, back, out, LOW, top, "stone", skip="KTB")


def bay(m, wf, s0, s1, top, vs):
    """Three tall panes between dark posts over a low wood panel."""
    quad(m, wf, s0, s1, LOW, 0.72, "wood")
    n = 3
    w = (s1 - s0) / n
    for i in range(n):
        pane(m, wf, s0 + w * i, s0 + w * (i + 1), 0.72, top, vs[i], -0.08 if not m.lod else 0.0)
    if m.lod:
        return
    for i in range(n + 1):
        s = min(max(s0 + w * i, s0 + 0.05), s1 - 0.05)
        m.wbox(wf, s - 0.05, s + 0.05, -0.08, 0.07, LOW, top, "timber", skip="KTB")
    m.wbox(wf, s0, s1, -0.08, 0.10, 0.68, 0.78, "timber", skip="KLR")
    m.wbox(wf, s0, s1, -0.08, 0.05, top - 0.12, top, "timber", skip="KLR")


def rafters(m, u_wall, u_edge, v0, v1):
    """Exposed rafter tails under the eaves."""
    if m.lod:
        return
    n = max(1, round((v1 - v0) / 0.81))
    sg = 1 if u_edge > u_wall else -1
    ue = u_edge - sg * 0.12
    for i in range(n + 1):
        v = v0 + (v1 - v0) * i / n
        za, zb = zr(u_wall - sg * 0.1) - 0.13, zr(ue) - 0.13
        a, b = v - 0.045, v + 0.045
        u0 = u_wall - sg * 0.1
        for y, d in ((a, -1), (b, 1)):
            m.poly([(u0, y, za - 0.17), (ue, y, zb - 0.13), (ue, y, zb), (u0, y, za)], "timber", (0, d, 0))
        m.poly([(u0, a, za - 0.17), (ue, a, zb - 0.13), (ue, b, zb - 0.13), (u0, b, za - 0.17)], "timber", (0, 0, -1))
        m.poly([(ue, a, zb - 0.13), (ue, b, zb - 0.13), (ue, b, zb), (ue, a, zb)], "timber", (sg, 0, 0))


def roof(m):
    # west plane: eave along u -7.7, stepped back to -6.85 north of the entrance part
    tiles(m, (-7.7, 11.6), (-7.7, -11.7), zr(-7.7), K, UR + 7.7, lo=[(0, 0.85), (13.2, 0.85), (13.201, 0), (23.3, 0)], soffit="wood")
    tiles(m, (8.1, -11.7), (8.1, 11.6), zr(8.1), K, 8.1 - UR, lo=[(0, 1.5), (16.3, 1.5), (16.301, 0), (23.3, 0)], soffit="wood")
    ridge(m, (UR, -11.7, ZR), (UR, 0, ZR), r=0.13)
    ridge(m, (UR, 11.6, ZR), (UR, 0, ZR), r=0.13)
    for v, sg, a, b in ((-11.7, -1, -7.7, 6.6), (11.6, 1, -6.85, 8.1)):
        for u in (a, b):
            barge(m, (u, v, zr(u) - 0.04), (UR, v, ZR - 0.04), "timber", h=0.24, t=0.07, side=(0, sg))
    rafters(m, W1, -6.85, CW + 0.35, 11.3)
    rafters(m, W2, -7.7, -11.4, CW - 0.1)
    rafters(m, E1, 6.6, -11.4, CE - 0.35)
    rafters(m, E2, 8.1, CE + 0.1, 11.3)


def panels(m, wf, s0, s1, z0, h):
    """One leaf of the front door: dark wood, three raised squares."""
    m.wbox(wf, s0 + 0.01, s1 - 0.01, 0.0, 0.05, z0, z0 + h, "timber", skip="KB")
    if m.lod:
        return
    c, r = (s0 + s1) / 2, 0.22
    for i in range(3):
        z = z0 + h * (0.2 + 0.3 * i)
        for q, o in ((r, 0.075), (r * 0.62, 0.095)):
            m.wbox(wf, c - q, c + q, 0.05, o, z - q, z + q, "timber", skip="K")


def west(m):
    n = WF((W1, VN), (W1, CW))                                   # s runs from the north end to the entrance part
    top = zr(W1) - 0.2
    L, k = n.L, 4
    p = (L - 0.375) / k
    vs = ((6, 0, 6), (0, 6, 2), (6, 6, 0), (2, 0, 6))
    for i in range(k):
        a = 0.375 + p * i
        pier(m, n, a, top=top)
        bay(m, n, a + 0.375, a + p - 0.375 if i < k - 1 else L, top, vs[i])
    quad(m, n, 0, L, top, zr(W1), "timber", 0.02)
    # entrance part
    f = WF((W2, CW), (W2, VS))
    top2 = zr(W2) - 0.2
    quad(m, WF((W1, CW), (W2, CW)), 0, 0.85, LOW, zr(W2), "wood")
    pier(m, f, 0.4, top=top2)
    s0, s1 = CW - D1, CW - D0                                    # recess along the wall
    bay(m, f, 0.775, s0 - 0.75, top2, (0, 6, 2))
    pier(m, f, s0 - 0.375, top=top2)
    pier(m, f, s1 + 0.375, top=top2)
    quad(m, f, s1 + 0.75, f.L, LOW, top2, "wood")
    m.wbox(f, 0, f.L, -0.1, 0.1, top2, zr(W2) - 0.05, "timber", skip="KB")
    d = 0.8
    b = f.shifted(-d)
    quad(m, b, s0 - 0.01, s1 + 0.01, LOW, zr(W2) + K * d - 0.1, "wood")
    for q, s in ((WF((W2, D1), (W2 + d, D1)), 0), (WF((W2 + d, D0), (W2, D0)), 0)):
        quad(m, q, 0, d, LOW, zr(W2), "stone")
    m.box(W2 - 0.9, W2 + d, D0, D1, LOW, FL, "step", skip="BE")
    c = (s0 + s1) / 2
    for i in (-1, 1):
        panels(m, b, c + min(0, i) * 0.98, c + max(0, i) * 0.98, FL + 0.02, 2.12)
    if not m.lod:
        for s in (c - 1.06, c + 1.06):
            m.wbox(b, s - 0.06, s + 0.06, 0.0, 0.09, FL, FL + 2.24, "timber", skip="KB")
        m.wbox(b, c - 1.12, c + 1.12, 0.0, 0.09, FL + 2.14, FL + 2.26, "timber", skip="KB")
        for s in (c - 0.1, c + 0.1):
            p = b.P(s, FL + 1.0, 0.1)
            m.cyl((p[0], p[1], FL + 0.95), (p[0], p[1], FL + 1.2), 0.018, "step", n=6)


def east(m):
    f = WF((E1, VS), (E1, CE))
    top, L, k = zr(E1) - 0.2, CE - VS, 5
    p = (L - 0.375) / k
    vs = ((6, 6, 0), (0, 6, 6), (6, 0, 2), (6, 2, 0), (0, 6, 6))
    for i in range(k):
        a = 0.375 + p * i
        pier(m, f, a, top=top)
        bay(m, f, a + 0.375, a + p - 0.375 if i < k - 1 else L, top, vs[i])
    quad(m, f, 0, L, top, zr(E1), "timber", 0.02)
    g = WF((E2, CE), (E2, VN))
    top2 = zr(E2) - 0.12
    quad(m, WF((E1, CE), (E2, CE)), 0, E2 - E1, LOW, zr(E2), "wood")
    quad(m, g, 0, g.L, LOW, zr(E2), "wood")
    pier(m, g, 0.45, top=top2)
    pier(m, g, g.L - 0.375, top=top2)
    m.wbox(g, 1.15, 2.1, 0.0, 0.05, 0.14, 2.2, "timber", skip="KB")
    if not m.lod:
        for a, b, z0, z1 in ((1.05, 1.15, 0.14, 2.3), (2.1, 2.2, 0.14, 2.3), (1.15, 2.1, 2.2, 2.3)):
            m.wbox(g, a, b, 0.0, 0.08, z0, z1, "timber", skip="KB")
        q = g.P(2.0, 1.1, 0.07)
        m.cyl((q[0], q[1], 1.05), (q[0] + 0.05, q[1], 1.05), 0.03, "step", n=8, caps=True)
        m.wbox(g, 0.75, 2.6, 0.0, 1.1, LOW, 0.13, "step", skip="KB")


def gables(m):
    # north: four leaded panes that step up to the ridge, over a stone planter
    n = WF((E2, VN), (W1, VN))
    r = E2 - UR
    top = [(0, zr(E2) - 0.1), (r, ZR - 0.1), (n.L, zr(W1) - 0.1)]
    m.wall(n, LOW, ZR, "wood", top=top)
    w, g = 0.66, 0.15
    s0 = r - (4 * w + 3 * g) / 2
    for i in range(4):
        a, b = s0 + (w + g) * i, s0 + (w + g) * i + w
        za, zb = (zr(E2 - q) - 0.42 for q in (a, b))
        t0, t1 = i / 4 + 0.003, (i + 1) / 4 - 0.003
        m.poly([n.P(a, 0.62, 0.02), n.P(b, 0.62, 0.02), n.P(b, zb, 0.02), n.P(a, za, 0.02)], "leaded_glass", n.n3(), uv=kit.pane_uv(7) if m.lod else [(t0, 0.003), (t1, 0.003), (t1, 0.997), (t0, 0.99)])
    if not m.lod:
        for i in range(5):
            s = s0 - g / 2 + (w + g) * i
            z = zr(E2 - s) - 0.3
            m.wbox(n, s - g / 2, s + g / 2, 0.0, 0.16, LOW, z, "timber", skip="KB")
        for sa, sb in ((s0 - g, r), (r, s0 + 4 * w + 4 * g)):   # head boards under the slope
            za, zb = zr(E2 - sa) - 0.42, zr(E2 - sb) - 0.42
            m.poly([n.P(sa, za, 0.1), n.P(sb, zb, 0.1), n.P(sb, zb + 0.16, 0.1), n.P(sa, za + 0.16, 0.1)], "timber", n.n3())
            m.poly([n.P(sa, za, 0.0), n.P(sb, zb, 0.0), n.P(sb, zb, 0.1), n.P(sa, za, 0.1)], "timber", (0, 0, -1))
    a, b = r - 2.0, r + 2.0
    m.wbox(n, a, b, 0.55, 0.8, LOW, 0.55, "stone", skip="B")
    for s, t in ((a, a + 0.25), (b - 0.25, b)):
        m.wbox(n, s, t, 0.0, 0.55, LOW, 0.55, "stone", skip="BKF")
    # south: plain boards, slatted opening beside the entrance pier
    s = WF((W2, VS), (E1, VS))
    r = UR - W2
    m.wall(s, LOW, ZR, "wood", top=[(0, zr(W2) - 0.1), (r, ZR - 0.1), (s.L, zr(E1) - 0.1)])
    pier(m, s, 0.375, w=0.75, out=0.12, top=zr(W2) - 0.1)
    if not m.lod:
        for i in range(9):
            q = 0.95 + 0.2 * i
            m.wbox(s, q - 0.03, q + 0.03, 0.0, 0.12, LOW, zr(W2) - 0.05, "timber", skip="KB")
        m.wbox(s, 0.8, 2.7, 0.0, 0.13, zr(W2) - 0.15, zr(W2), "timber", skip="K")


def model(m, st):
    roof(m)
    west(m)
    east(m)
    gables(m)


SOLID = [(W1, E1, VS, VN), (W2 - 0.3, W1, D1, CW), (W2 - 0.3, W1, VS, D0), (E1, E2 + 0.3, CE, VN), (UR - 2.0, UR + 2.0, VN, VN + 0.8)]
VIEWS = {   # eye u, v, height; look at u, v, height; lens; sun azimuth, elevation
    "a_front": (-17, -14, 1.7, -6, -3, 1.8, 22, 250, 40),
    "b_front_door": (-14.5, -9, 1.7, -6.5, -7.5, 1.6, 24, 250, 40),
    "c_north_gable": (4, 22, 1.7, -0.3, 10.8, 2.0, 26, 20, 40),
    "d_east": (21, 14, 1.7, 5, 1, 1.8, 26, 90, 40),
    "e_south": (10, -25, 1.7, -1, -9, 2.0, 26, 160, 45),
    "f_above": (-24, -28, 20, 0, 0, 1, 28, 200, 50),
}

if __name__ == "__main__":
    kit.finish(HERE, NAME, BID, BASE, specs(), model, SOLID, VIEWS)
