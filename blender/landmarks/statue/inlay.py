"""Surface of the medal stand: weathered cast concrete with tile numerals, the five rings, and the panel for Peter Norman."""
import math

import numpy as np

import glyphs as gl
import measure as M
import mosaic as mo
from bake import hexlin
from decor import CREAM, mix, smooth
from mosaic import F32, wave
from paint import S_unit, tilt

Q, G = M.PODIUM, M.SLAB_TOP
CONCRETE = hexlin("aeaba4")
RINGS = [("2f66ad", -1.0, 0.0), ("1b1c20", 0.0, 0.0), ("bf2a33", 1.0, 0.0), ("dba033", -0.5, -1.0), ("4f9a68", 0.5, -1.0)]
R_MID, R_HALF = 0.131, 0.0145
STAND_TEXT = ["FELLOW ATHLETE", "AUSTRALIAN", "PETER NORMAN", "STOOD HERE", "IN SOLIDARITY", "", "TAKE A STAND"]  # what the real panel says
PANEL = dict(y=(1.43, 2.43), half=0.325, rows=[0.152, 0.152, 0.152, 0.152, 0.152, 0.088, 0.152])


def rings(a, b):
    """a to the right, b up, from the middle of the upper row. Returns ring number (-1 none), distance to its edge, angle."""
    who, edge, ang = np.full(len(a), -1), np.full(len(a), 1.0, F32), np.zeros(len(a), F32)
    for k, (_, i, j) in enumerate(RINGS):
        x, y = a - F32(i * Q["rsp"]), b - F32(j * Q["rdz"])
        r = np.hypot(x, y)
        d = np.abs(r - F32(R_MID)) - F32(R_HALF)
        t = np.arctan2(y, x)
        # each lower ring passes over one crossing and under the next
        over = np.ones(len(a), bool) if k < 3 else (np.sin(2 * t + 0.35) > 0)
        m = (d < 0) & ((who < 0) | over)
        near = np.abs(d)
        edge = np.where(m, -d, np.where((who >= 0) & ~m, np.minimum(edge, near), np.minimum(edge, near)))
        who, ang = np.where(m, k, who), np.where(m, t, ang)
    return who, edge, ang


def concrete(P, N):
    """Cast blocks: mottled, dark runs under the edges, dirt low down, faint lime bloom."""
    z = P[:, 2] - F32(G)
    up = np.clip(N[:, 2], 0, 1)
    side = 1 - up
    c = CONCRETE[None] * (1 + 0.06 * wave(P, 0.9, 41) + 0.05 * wave(P, 0.24, 42) + 0.035 * wave(P, 0.05, 43) + 0.02 * wave(P, 0.017, 48))[:, None]
    top = np.where(np.abs(P[:, 1]) < 1.21, Q["h1"], Q["hs"]).astype(F32)
    top = np.where(z < 0.01, 0.0, top)
    q = P * np.array([1, 1, 0.10], F32)
    run = np.clip(0.55 * wave(q, 0.045, 51) + 0.45 * wave(q, 0.019, 52) + 0.35 * wave(P, 0.5, 53), 0, 1) * np.exp(-np.clip(top - z, 0, 9) / F32(0.26)) * side
    low = np.exp(-np.clip(z, 0, 9) / F32(0.07)) * (0.55 + 0.45 * wave(P, 0.10, 54)) * side * (z > 0)
    blotch = np.clip(wave(P, 0.33, 55) * 0.8 + wave(P, 0.085, 56) * 0.6 - 0.45, 0, 1)
    flat = np.clip(0.42 + 0.42 * wave(P, 0.30, 57) + 0.22 * wave(P, 0.07, 58), 0, 1) * up * (z > 0.02)
    slab = np.clip(0.30 + 0.45 * wave(P, 0.22, 59) + 0.3 * wave(P, 0.06, 60), 0, 1) * (z <= 0.02)
    dark = np.clip(0.75 * run + 0.55 * np.clip(low, 0, 1) + 0.40 * blotch + 0.42 * flat + 0.45 * slab, 0, 0.85)
    c = mix(c, hexlin("5f5850")[None], dark)
    lime = np.clip(wave(P, 0.14, 61) * 0.7 + wave(P, 0.05, 62) * 0.5 - 0.72, 0, 1)
    c = mix(c, hexlin("cbc8c0")[None], 0.55 * lime)
    # under the hanging block it is always dark and damp
    gap = (z < Q["z1b"] + 0.03) & (z > 0.004) & (np.abs(P[:, 1]) < 1.02) & (np.abs(P[:, 0]) < Q["wsB"] + 0.02)
    c = np.where(gap[:, None], c * 0.42, c)
    n = N + 0.075 * np.stack([wave(P, 0.02, 44), wave(P, 0.02, 45), wave(P, 0.02, 46)], 1) + 0.050 * np.stack([wave(P, 0.009, 63), wave(P, 0.009, 64), wave(P, 0.009, 65)], 1)
    r = np.clip(0.80 + 0.06 * wave(P, 0.1, 47) + 0.05 * dark, 0, 1)
    return c.astype(F32), r.astype(F32), S_unit(n).astype(F32)


def tiles(P, N, sel, c, r, n, col, e, ident, grout=0.0022, bevel=0.005, gloss=0.17):
    """Lay glazed pieces into the concrete where sel is true. e: distance to the nearest joint or edge."""
    k = np.nonzero(sel)[0]
    if not len(k):
        return
    d = N[k] * 0 + S_unit(np.cross(N[k], np.roll(N[k], 1, 1) + 0.3))
    a, b, m, t = mo.finish(col[k].astype(F32), gloss + 0.08 * mo.hash01(ident[k], 5), tilt(N[k], ident[k], 1.0), N[k], P[k], e[k], d * 0, grout, bevel, ident[k])
    pale = hexlin("a49e92")[None]
    a = mix(a, np.repeat(pale, len(k), 0), 1 - t)
    c[k], r[k], n[k] = a, b, m


def shade(P, N):
    c, r, n = concrete(P, N)
    z = P[:, 2] - F32(G)
    for s in (-1, 1):  # both long faces; "right" for the reader is -y on the west face, +y on the east face
        on = (N[:, 0] * s > 0.8) & (z > 0.05)
        i = np.nonzero(on)[0]
        if not len(i):
            continue
        a, b, p, q = P[i, 1] * F32(s), z[i], P[i], N[i]
        cc, rr, nn = c[i], r[i], n[i]
        # rings
        who, edge, ang = rings(a - F32(Q["rf"] * s), b - F32(Q["rz"]))
        seg = 11
        t = (ang / (2 * math.pi) + 0.5) * seg + 0.3 * np.maximum(who, 0)
        joint = np.abs(t - np.round(t)) * F32(2 * math.pi * R_MID / seg)
        col = np.array([hexlin(k[0]) for k in RINGS] + [CONCRETE])[who] * (0.9 + 0.2 * mo.hash01(np.round(t + 0.5).astype(int) + 20 * who, 3))[:, None]
        tiles(p, q, who >= 0, cc, rr, nn, col, np.minimum(edge, joint), who * 40 + np.floor(t).astype(np.int64), grout=0.0016)
        # numerals
        x1 = a - F32(Q["rf"] * s)
        d1 = np.maximum(np.abs(x1) - 0.018, np.maximum(F32(Q["n1b"]) - b, b - F32(Q["n1t"])))
        cut1 = np.abs(b - F32(Q["n1b"] + 0.155) - 0.6 * x1)
        black = np.repeat(hexlin("17181c")[None], len(i), 0)
        tiles(p, q, d1 < 0, cc, rr, nn, black, np.minimum(-d1, cut1), (b > Q["n1b"] + 0.155).astype(np.int64), grout=0.0018)
        for ch, y in (("2", 2.03), ("3", -2.04)):
            w, h, z0 = 0.172, 0.315, 0.108
            u, v = (a - F32(y * s)) / F32(w) + 0.5, (b - F32(z0)) / F32(h)
            m = (np.abs(u - 0.5) < 0.62) & (np.abs(v - 0.5) < 0.62)
            k = np.nonzero(m)[0]
            if not len(k):
                continue
            d = np.full(len(i), 1.0, F32)
            d[k] = gl.numeral(ch, u[k] * F32(gl.NUM[ch][0]), v[k]) * F32(h)
            fan = np.arctan2(v - 0.5, u - 0.35) * 1.15 + 6
            f = np.abs(fan - np.round(fan)) * np.maximum(np.hypot((u - 0.35) * w, (v - 0.5) * h), 0.02) / F32(1.15)
            tiles(p, q, d < 0, cc, rr, nn, black, np.minimum(-d, f), np.floor(fan + 0.5).astype(np.int64) + 10, grout=0.0018)
        c[i], r[i], n[i] = cc, rr, nn
    # the panel on the empty step: read from the north end
    y0, y1 = PANEL["y"]
    on = (N[:, 2] > 0.8) & (np.abs(z - F32(Q["hs"])) < 0.02) & (P[:, 1] > y0 - 0.02) & (P[:, 1] < y1 + 0.02) & (np.abs(P[:, 0]) < PANEL["half"] + 0.02)
    i = np.nonzero(on)[0]
    if len(i):
        a, b, p, q = -P[i, 0], P[i, 1] - F32(y0), P[i], N[i]     # a to the right, b toward the reader
        W = PANEL["half"]
        cuts = np.array([0.0] + list(np.cumsum(PANEL["rows"])), F32) * F32((y1 - y0) / sum(PANEL["rows"]))
        k = np.clip(np.searchsorted(cuts, b) - 1, 0, len(cuts) - 2)
        cw = 2 * W / 4
        j = np.clip(np.floor((a + W) / cw), 0, 3).astype(np.int64)
        edge = np.minimum(W - np.abs(a), np.minimum(b, F32(y1 - y0) - b))
        e = np.minimum(np.minimum((a + W) - j * cw, (j + 1) * cw - (a + W)), np.minimum(b - cuts[k], cuts[k + 1] - b))
        ident = k * 4 + j
        col = CREAM[None] * (0.95 + 0.08 * mo.hash01(ident, 7))[:, None]
        cap = 0.066
        for row, s in enumerate(STAND_TEXT):
            if not s:
                continue
            m = np.nonzero((k == row))[0]
            if not len(m):
                continue
            wide = gl.word_width(s, 0.15)
            base = (cuts[row] + cuts[row + 1]) / 2 + cap / 2
            x = a[m] / F32(cap) + F32(wide / 2)
            y = (F32(base) - b[m]) / F32(cap)
            col[m] = mix(col[m], hexlin("20264a")[None], smooth(gl.word(s, x, y, 0.095, 0.15) * F32(cap), 0.0010))
        cc, rr, nn = c[i], r[i], n[i]
        cc[(edge > -0.010) & (edge <= 0)] = hexlin("2a2927")
        tiles(p, q, edge > 0, cc, rr, nn, col, np.minimum(e, edge).astype(F32), ident, grout=0.0014, bevel=0.003, gloss=0.22)
        c[i], r[i], n[i] = cc, rr, nn
    return c, r, np.zeros(len(P), F32), n
