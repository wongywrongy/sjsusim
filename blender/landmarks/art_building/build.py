"""Art Building (w25774609): terracotta-red classroom block of 1959 around a court that opens to the student union.

    node tools/blender.mjs blender/landmarks/art_building/build.py [-- --lod1 | --views a,b | --no-preview]

Writes art_building.blend, override.json, budgets.json, public/models/landmarks/art_building{,_lod1}.glb.
Grid frame: u = toward 10th Street (59 deg), v = toward the student union (329 deg), z above baseY 0.11.
Measured (outline, lidar, 2026 aerial): all walls, roof heights, ledges, canopy, solar fields, planter ring, benches.
From photos: court walls with louvers, brick panel, white windows, metal wing ends.
Guessed: 7th Street side and service lane side (same windows as the court), low south-east part, floor of the penthouse.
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
from kit import block, doors, facade, flat, quad, rect, spread  # noqa: E402
from lib import geo, texgen as T  # noqa: E402
from lib.geo import WF  # noqa: E402

NAME, BID, BASE = "art_building", "w25774609", 0.11
LOW = -1.0
ROWS = ((1.1, 3.1), (4.9, 6.9), (8.6, 10.6))      # sill and head of the three floors
RING = (4.6, 25.7, 4.1)                           # planter in the court: centre, radius


def specs():
    return {
        "terra": dict(tex=T.stucco(1024, 4.0, "#965545", 41, dash=0.25, grain=0.7, mottle=0.05, relief=0.0025), rough=0.93, normal=0.8),
        "brick": dict(tex=T.brick(1024, 12, 36, colors=("#9a5743", "#a5614b", "#8e4e3c", "#ab6a52", "#94533f"), mortar="#a58f80", seed=6), rough=0.9, normal=0.8, far="terra"),
        "frame": dict(color="#dcdad3", rough=0.5, far="roof"),
        "glass": dict(tex=kit.glass_atlas(), rough=0.1, metal=0.35),
        "sheet": dict(tex=T.metal(512, (2.4, 2.4), "#8d99a3", 7, seams=8, seam_width=0.04, brushed=0.15, metallic=0.0), rough=0.5, normal=0.9, metal=0.2),
        "louver": dict(color="#a2a6a8", rough=0.45, metal=0.35, far="sheet"),
        "step": dict(tex=T.concrete(1024, 3.0, "#b3aea2", 9, mottle=0.08, pits=0.5), rough=0.9, normal=0.8, far="roof"),
        "roof": dict(tex=T.concrete(512, 6.0, "#d2d2cd", 14, mottle=0.08, pits=0.0), rough=0.9),
        "gravel": dict(tex=T.gravel(512, 4.0, "#7a776c", 8), rough=0.97, far="sheet"),
        "dark": dict(color="#2b3036", rough=0.35, metal=0.3, far="glass"),
    }


def wf_n(u0, u1, v):
    return WF((u1, v), (u0, v))


def wf_s(u0, u1, v):
    return WF((u0, v), (u1, v))


def wf_e(u, v0, v1):
    return WF((u, v0), (u, v1))


def wf_w(u, v0, v1):
    return WF((u, v1), (u, v0))


def wide(L, rng, rows=ROWS, h=None, skip=(), a=0.0):
    """Floors of wide white windows: 4 m glass in a 5.2 m bay."""
    out = []
    for j, (z0, z1) in enumerate(rows):
        wins = [(s, 4.0, v) for i, (s, w, v) in enumerate(spread(L, 5.0, 4.0, rng, a=a, vs=(0, 0, 5, 1, 0, 2))) if (i, j) not in skip]
        out.append((z0, z1 if h is None else z0 + h, wins, dict(bars=(4, 1), d=0.16, t=0.07)))
    return out


def single(L, rng, rows, skip=()):
    out = []
    for j, z in enumerate(rows):
        out.append((z, z + 1.65, [(s, w, v) for i, (s, w, v) in enumerate(spread(L, 4.0, 1.15, rng)) if (i, j) not in skip], dict(bars=(0, 1), d=0.14)))
    return out


def sunshade(m, wf, s0, s1, z0, z1, out=0.75):
    """Band of horizontal grey slats that stands in front of a window row."""
    if m.lod:
        m.wbox(wf, s0, s1, 0.0, out, z0, z1, "louver", skip="K")
        return
    n = 7
    h = (z1 - z0) / n
    for i in range(n):
        o = out - 0.10 * (n - 1 - i) / (n - 1)
        a = wf.P(0, 0, 0)
        z = z0 + h * i
        m.poly([wf.P(s0, z, o), wf.P(s1, z, o), wf.P(s1, z + h * 0.8, o - 0.10), wf.P(s0, z + h * 0.8, o - 0.10)], "louver", geo.add(wf.n3(), (0, 0, 0.5)))
        m.poly([wf.P(s0, z, o), wf.P(s1, z, o), wf.P(s1, z, o - 0.10), wf.P(s0, z, o - 0.10)], "louver", (0, 0, -1))
        m.poly([wf.P(s0, z, o - 0.02), wf.P(s1, z, o - 0.02), wf.P(s1, z + h * 0.8, o - 0.12), wf.P(s0, z + h * 0.8, o - 0.12)], "louver", geo.mul(wf.n3(), -1))
    k = max(1, round((s1 - s0) / 2.6))
    for i in range(k + 1):
        s = s0 + (s1 - s0) * i / k
        m.wbox(wf, s - 0.03, s + 0.03, 0.0, out - 0.14, z1 - 0.12, z1 - 0.04, "louver", skip="K")
        m.wbox(wf, s - 0.03, s + 0.03, out - 0.2, out - 0.13, z0, z1 - 0.04, "louver")


def metal_end(m, wf, top, edge=0.55):
    """Blank wing end: upright metal sheets in a terracotta frame."""
    L = wf.L
    m.wbox(wf, 0, edge, -0.3, 0.25, LOW, top, "terra", skip="KB")
    m.wbox(wf, L - edge, L, -0.3, 0.25, LOW, top, "terra", skip="KB")
    m.wbox(wf, edge, L - edge, -0.3, 0.25, top - 0.55, top, "terra", skip="KLR")
    quad(m, wf, edge, L - edge, LOW, 0.35, "step", 0.05)
    quad(m, wf, edge, L - edge, 0.35, top - 0.55, "sheet", 0.0)
    if not m.lod:
        n = round((L - 2 * edge) / 0.6)
        for i in range(1, n):
            s = edge + (L - 2 * edge) * i / n
            m.wbox(wf, s - 0.025, s + 0.025, 0.0, 0.05, 0.35, top - 0.55, "sheet", skip="KTB")
        m.wbox(wf, edge, L - edge, 0.0, 0.07, 0.33, 0.42, "louver", skip="KLR")


def model(m, st):
    rng = np.random.default_rng(12)
    u0, u1 = -40.92, 38.13
    # west wing: court side to the east, street side to the west
    block(m, u0, -22.33, -4.3, 32.8, 12.12, 12.55, "terra", LOW, skip="NSEW", coping="terra", roof_mat="roof")
    ew = wf_e(-22.33, -4.6, 32.8)
    facade(m, ew, LOW, 12.55, "terra", wide(ew.L, rng, a=0.3))
    ww = wf_w(u0, -20.8, 32.8)
    facade(m, ww, LOW, 11.2, "terra", wide(ww.L, rng, h=1.75))
    quad(m, wf_w(u0, -4.3, 32.8), 0, 37.1, 11.2, 12.55, "terra")
    metal_end(m, wf_n(u0, -22.33, 32.8), 12.6)
    m.box(-42.0, u0, -20.6, 32.6, 10.9, 11.2, "terra", skip="E")
    # south-west block, one floor taller
    block(m, u0, -26.0, -20.8, -4.3, 15.0, 15.2, "terra", 11.2, skip="", coping="terra")
    s = wf_s(u0, 19.7, -20.8)
    facade(m, s, LOW, 11.2, "terra", wide(s.L, rng, skip=((4, 0), (8, 0))))
    # south wing with the back wall of the court
    block(m, -26.0, 19.7, -20.8, -4.6, 11.9, 12.6, "terra", 11.2, skip="NWE", coping="terra", roof_mat="gravel")
    n = wf_n(-22.33, 19.7, -4.6)
    facade(m, n, LOW, 12.6, "terra", wide(n.L, rng, skip=((0, 0),)))
    doors(m, n, 2.4, 1.9, 0.1, 2.15, 2, transom=0.55)
    if not m.lod:
        for d in (23.0, 41.5):                                   # service doors on the lane
            doors(m, s, d, 1.9 if d > 30 else 1.2, 0.1, 2.15, 2 if d > 30 else 1, mat="louver", solid=True)
            m.wbox(s, d - 1.3, d + 1.3, 0.0, 1.0, -0.6, 0.08, "step", skip="KB")
    m.box(-18.0, 20.0, -22.25, -20.8, 10.72, 10.95, "terra", skip="N")
    # canopy over the court door
    m.box(13.0, 19.6, -4.6, 2.0, 3.2, 3.5, "terra", skip="S", bottom="frame")
    for u, v in POSTS:
        m.box(u - 0.09, u + 0.09, v - 0.09, v + 0.09, LOW, 3.2, "louver", skip="TB")
    m.box(13.0, 19.6, -4.6, 2.0, LOW, 0.09, "step", skip="BS")
    # east part, three floors
    e = wf_e(u1, -20.8, 7.0)
    block(m, 19.7, u1, -20.8, 7.0, 11.96, 12.59, "terra", 7.8, skip="EWS", coping="terra", roof_mat="gravel")
    facade(m, e, LOW, 12.59, "terra", single(e.L, rng, (1.1, 4.9, 8.6), skip=((1, 0), (2, 0))))
    es = wf_s(19.7, u1, -20.8)
    facade(m, es, LOW, 12.59, "terra", wide(es.L, rng, rows=ROWS[1:]))
    quad(m, wf_w(19.7, -20.8, -4.6), 0, 16.2, 11.9, 12.59, "terra")
    b = wf_w(19.7, -4.6, 7.0)
    quad(m, b, 0, b.L, LOW, 12.59, "brick", 0.02)
    m.wbox(b, -0.02, 0.4, -0.02, 0.1, 8.0, 12.6, "terra", skip="KB")
    ds = 7.8                                                     # 9th Street door at v -13
    doors(m, e, ds, 1.9, 0.1, 2.15, 2, transom=0.55)
    m.wbox(e, ds - 1.8, ds + 1.8, 0.0, 1.5, 3.05, 3.25, "terra", skip="K")
    m.wbox(e, ds - 1.5, ds + 1.5, 0.0, 1.6, LOW, 0.09, "step", skip="KB")
    # north-east wing, two floors, louvers on the court side
    block(m, 19.7, u1, 7.0, 32.7, 7.95, 8.25, "terra", LOW, skip="NSEW", coping="terra", roof_mat="roof")
    ne = wf_e(u1, 7.0, 32.7)
    facade(m, ne, LOW, 8.25, "terra", single(ne.L, rng, (1.1, 4.9)))
    c = wf_w(19.7, 7.0, 32.7)
    facade(m, c, LOW, 8.25, "terra", [(1.15, 2.75, spread(c.L, 5.0, 4.4, rng, a=0.5, vs=(0, 0, 5, 1)), dict(bars=(4, 1), d=0.14, t=0.07)),
                                     (4.85, 6.45, spread(c.L, 5.0, 4.4, rng, a=0.5, vs=(0, 5, 0, 2)), dict(bars=(4, 1), d=0.14, t=0.07))])
    for z in (2.85, 6.55):
        sunshade(m, c, 0.4, c.L - 0.1, z, z + 0.95)
    metal_end(m, wf_n(19.7, u1, 32.7), 8.3)
    # low south-east part
    block(m, 27.35, 38.18, -31.78, -20.8, 4.85, 5.0, "terra", LOW, skip="N", coping="terra",
          rows={"E": [(2.6, 3.7, spread(10.98, 3.6, 2.2, rng), dict(bars=(2, 0)))], "S": [(2.6, 3.7, [(7.6, 2.2, 0)], dict(bars=(2, 0)))]})
    sd = wf_s(27.35, 38.18, -31.78)
    m.wbox(sd, 1.6, 4.8, 0.0, 0.05, -0.05, 3.1, "louver", skip="KB")
    if not m.lod:
        for i in range(1, 9):
            m.wbox(sd, 1.6, 4.8, 0.05, 0.07, 3.1 * i / 9 - 0.02, 3.1 * i / 9 + 0.02, "louver", skip="K")
    roof_gear(m)
    court(m)


def roof_gear(m):
    m.box(20.0, 25.0, -18.5, -13.0, 11.9, 15.15, "terra", skip="B", top="gravel")
    m.box(30.5, 34.0, 2.5, 5.0, 11.9, 13.0, "terra", skip="B")
    for a, b, c, d, z in ((-36.8, -26.2, 3.4, 17.0, 12.12), (-36.8, -32.6, 17.0, 18.3, 12.12), (-20.6, -12.4, -17.2, -11.0, 11.9), (-6.8, -0.6, -17.9, -9.0, 11.9), (-0.6, 5.8, -12.8, -9.0, 11.9), (6.4, 18.6, -17.9, -9.0, 11.9)):
        if m.lod:
            m.poly([(a, c, z + 0.2), (b, c, z + 0.2), (b, d, z + 0.2), (a, d, z + 0.2)], "glass", (0, 0, 1), uv=kit.pane_uv(7))
            continue
        n = max(1, round((d - c) / 1.25))
        h = (d - c) / n
        for i in range(n):
            m.box(a, b, c + h * i, c + h * i + h - 0.16, z - 0.02, z + 0.22, "dark", skip="B")
    if m.lod:
        return
    for u, v, z in ((-1.8, -7.6, 11.9), (7.4, -7.6, 11.9), (12.8, -7.6, 11.9), (20.6, -7.6, 11.96), (24.8, -7.6, 11.96), (36.4, -8.2, 11.96), (36.4, -16.4, 11.96), (-24.4, 25.0, 12.12), (-24.4, 17.6, 12.12), (-24.4, 6.8, 12.12), (-26.4, 12.0, 12.12)):
        m.lathe((u, v), [(0.12, z - 0.02), (0.12, z + 0.4), (0.38, z + 0.5), (0.38, z + 0.72), (0.05, z + 0.9)], "louver", n=8)
    for u, v in ((-18.0, -6.5), (-14.0, -6.5)):
        m.box(u - 0.8, u + 0.8, v - 0.6, v + 0.6, 11.88, 13.0, "louver", skip="B")
    m.box(-34.4, -31.6, -16.8, -13.4, 14.98, 15.9, "louver", skip="B")
    m.box(-9.5, -9.0, -20.5, -4.9, 11.88, 12.62, "frame", skip="B")


def court(m):
    cu, cv, r = RING
    m.lathe((cu, cv), [(r, -0.6), (r, 0.5), (r - 0.28, 0.5), (r - 0.28, -0.3)], "step", n=16 if m.lod else 40, smooth=False)
    if m.lod:
        return
    for a, b in BENCHES:
        m.wbox(WF(a, b), 0, math.dist(a, b), -0.24, 0.24, -0.5, 0.42, "step", skip="B")


POSTS = ((13.25, 1.75), (19.3, 1.75), (13.25, -2.2))
BENCHES = [((-12.4, 16.0), (-7.4, 13.7)), ((-6.2, 9.5), (-2.0, 7.4)), ((-3.4, 28.2), (1.2, 33.6))]


def around(a, b, w=0.24):
    q = WF(a, b)
    return [q.P(0, 0, w)[:2], q.P(q.L, 0, w)[:2], q.P(q.L, 0, -w)[:2], q.P(0, 0, -w)[:2]]


SOLID = [(-40.92, -22.33, -20.8, 32.85), (-22.33, 19.7, -20.8, -4.6), (19.7, 38.15, -20.8, 32.75), (27.35, 38.2, -31.8, -20.8),
         [(RING[0] + RING[2] * math.cos(math.tau * i / 12), RING[1] + RING[2] * math.sin(math.tau * i / 12)) for i in range(12)]] + [around(a, b) for a, b in BENCHES] + [(u - 0.1, u + 0.1, v - 0.1, v + 0.1) for u, v in POSTS]
VIEWS = {   # eye u, v, height; look at u, v, height; lens; sun azimuth, elevation
    "a_court": (-3, 34, 1.7, 8, -4, 4.5, 20, 330, 50),
    "b_court_door": (9, 9, 1.7, 17.5, -4, 2.4, 24, 330, 50),
    "c_open_side": (0, 42, 1.9, -30, 30, 5, 20, 330, 45),
    "d_east": (62, -34, 1.9, 36, 2, 5, 24, 100, 45),
    "e_south": (-18, -27, 1.9, 8, -21, 4, 20, 170, 50),
    "f_west": (-52, -34, 1.9, -41, -4, 6, 20, 250, 45),
    "g_above_n": (-35, 85, 60, 0, 0, 0, 28, 330, 50),
    "h_above_s": (40, -90, 60, 0, 0, 0, 28, 160, 50),
}

if __name__ == "__main__":
    kit.finish(HERE, NAME, BID, BASE, specs(), model, SOLID, VIEWS)
