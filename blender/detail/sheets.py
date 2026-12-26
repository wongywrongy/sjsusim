"""The shared detail sheets: real geometry for brick, stucco, concrete, metal panel, trim, windows, doors, vents and roof tile.

    node tools/blender.mjs --gpu blender/detail/sheets.py -- brick board trim ...      (no name: all of them)
        --size 2048   --samples 192   --cpu   (to try something: --cpu --size 256 --samples 16)

Writes .tmp/detail/layers/<name>_a.png (colour, worn edges and dirt), <name>_b.png (normal x y, roughness, ambient shade)
and <name>.json. Then:  node blender/detail/pack.mjs   makes the KTX2 files the game loads.

    A  R G B colour as sRGB (neutral where a building brings its own tint)   A  0.5 nothing, up: edge worn bare, down: dirt
    B  R G normal, V up   B roughness   A ambient shade of the relief itself
No photographs: everything here is modeled or computed from a fixed seed.
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import Source, blur, fractal, noise, paths, render, slope, srgb, step  # noqa: E402
from lib import texgen  # noqa: E402

FIELD = 1024            # points along a side of a computed surface


def rgb(hexa):
    return np.array([int(hexa[i:i + 2], 16) / 255.0 for i in (1, 3, 5)])


def rects(S, **r):
    """Named rectangles in meters from the lower left -> {name: {m: [w, h], uv: [u0, v0, u1, v1]}}."""
    return {k: {"m": [round(x1 - x0, 4), round(y1 - y0, 4)], "uv": [round(x0 / S, 5), round(y0 / S, 5), round(x1 / S, 5), round(y1 / S, 5)]} for k, (x0, x1, y0, y1) in r.items()}


def scatter(nx, ny, shares, rng):
    """Kinds for nx x ny pieces, (ny, nx): the first kind fills, every other gets its share, spread out so that no knot of
    odd pieces gives the repeat away. shares: one number per kind, the first is ignored."""
    out = np.zeros((ny, nx), int)
    for kind in range(len(shares) - 1, 0, -1):               # the rarest last in the list, placed first
        mine = []
        for _ in range(int(round(shares[kind] * nx * ny))):
            free = np.argwhere(out == 0)
            c = free[rng.integers(len(free), size=6)]
            if mine:
                d = np.abs(c[:, None] - np.array(mine)[None])
                d = np.minimum(d, [ny, nx] - d)
                c = c[np.argmax((d ** 2).sum(-1).min(1))][None]
            mine.append(tuple(c[0]))
            out[tuple(c[0])] = kind
    return out


# -------------------------------------------------------------------------------------------------------- walls that tile
def brick():
    """Running bond, 16 bricks by 48 courses of modular brick with raked joints; every brick a little out of true."""
    s = Source(3.2512, bevel=0.0022, ao=0.03)
    r = np.random.default_rng(11)
    #        dull red, a shade browner, a shade lighter, dusty, brown, dark
    tones = ["#8a5341", "#825143", "#905c49", "#936651", "#765146", "#644740"]
    kinds = scatter(16, 48, [0, .24, .2, .09, .09, .04], r)
    w, h = s.S / 16, s.S / 48
    for j in range(48):
        for i in range(16):
            x, y = (i + 0.5 * (j % 2)) * w, j * h
            g = 0.0048
            dz = r.normal(0, 0.0009)
            c = np.clip(rgb(tones[kinds[j, i]]) * (1 + r.normal(0, .025)) + r.normal(0, .004, 3), 0, 1)
            s.box(x + g + r.normal(0, .0007), x + w - g + r.normal(0, .0007), y + g + r.normal(0, .0005), y + h - g + r.normal(0, .0005), -0.03, 0.0065 + dz,
                  c, r.uniform(.78, .92), turn=r.normal(0, .18), tilt=(r.normal(0, .004), r.normal(0, .012)), rag=0.0005)
    n = 512
    q = np.random.default_rng(12)
    s.field(0.0012 * fractal(n, q, 6, 3), rgb("#8d8377") * (1 + 0.05 * fractal(n, q, 5, 3))[..., None], np.full((n, n), .95))

    def finish(m, n, rng):
        k = n / 2048
        face = step(0.002, 0.0045, m["height"])
        grit, pit = noise(n, rng, 1.2 * k), noise(n, rng, 3.2 * k)
        chip = step(0.35, 0.9, m["edge"]) * step(0.9, 1.8, fractal(n, rng, 16 * k, 3))
        h = face * (0.00022 * grit - 0.0007 * step(1.5, 2.6, pit) - 0.0016 * chip) + (1 - face) * 0.0003 * grit
        # Nothing here is wider than a brick or two: wide stains would show the repeat, the wall's own shader brings those.
        fire = noise(n, rng, 26 * k) + 3 * (m["ident"] - 0.5)                                # one end burnt darker in the kiln
        t = 1 + face * (0.04 * fractal(n, rng, 12 * k, 3) + 0.03 * grit - 0.10 * step(1.0, 2.2, fire)) - 0.2 * step(1.5, 2.6, pit) * face
        col = m["col"] * t[..., None]
        col = col * (1 - 0.35 * chip[..., None]) + rgb("#a5806f") ** 2.2 * 0.35 * chip[..., None]
        smear = face * (1 - step(0.55, 0.95, m["ao"])) * step(0.2, 1.4, fractal(n, rng, 14 * k, 3)) * 0.35        # mortar dragged over the edge
        col = col * (1 - smear[..., None]) + rgb("#8c8277") ** 2.2 * smear[..., None]
        return h, col, m["rough"] + 0.05 * grit, m["edge"] * 0.4 + chip * 0.5, 0
    return s, finish, dict(meters=[s.S, s.S], tint=False)


def stucco():
    """Sand-float finish: trowel sweeps, sand, hairline cracks."""
    s = Source(3.0, bevel=0.001, ao=0.02)
    r = np.random.default_rng(21)
    n = FIELD
    sweep = fractal(n, r, 34, 4)
    sand = noise(n, r, 1.3)
    s.field(0.0011 * sweep + 0.0006 * sand, np.ones((n, n, 1)) * rgb("#d9d5cb") * (1 + 0.012 * sweep + 0.01 * sand)[..., None], 0.9 + 0.02 * sweep)

    def finish(m, n, rng):
        k = n / 2048
        grain = noise(n, rng, 1.5 * k) + 0.7 * noise(n, rng, 3.2 * k)
        d1, d2, _ = texgen.worley(n, 7, 5)
        wob = d2 - d1 + 0.05 * noise(n, rng, 20 * k)
        crack = (1 - step(0.0, 0.006, np.abs(wob))) * step(0.9, 1.5, fractal(n, rng, 220 * k, 3))
        t = 1 + 0.02 * grain + 0.02 * fractal(n, rng, 260 * k, 4) - 0.3 * crack
        return 0.00028 * grain - 0.0006 * crack, m["col"] * t[..., None], m["rough"] + 0.02 * grain, np.zeros((n, n)), crack * 0.6
    return s, finish, dict(meters=[3.0, 3.0], tint=True)


def board():
    """Concrete cast against rough boards that stood upright: board marks, fins where grout ran between them, wood grain,
    staggered ends, form ties with their plugs, rock pockets."""
    s = Source(4.0, bevel=0.002, ao=0.05)
    n = 2048 if BIG else FIELD
    r = np.random.default_rng(31)
    px = 4.0 / n
    x = (np.arange(n) + 0.5) * px
    v = 4.0 - (np.arange(n) + 0.5) * px                    # V up
    h, tone = np.zeros((n, n)), np.ones((n, n))
    grain = noise(n, r, 2.0 * n / 1024, 26.0)
    grain2 = noise(n, r, 5.0 * n / 1024, 12.0)
    e = [0.0]
    while e[-1] < 4.0 - 0.20:
        e.append(e[-1] + r.uniform(0.095, 0.165))
    e[-1] = 4.0
    fin = 0.5 + 0.5 * np.tanh(1.6 * noise(n, r, 26 * n / 1024, 5.0))
    for a, b in zip(e[:-1], e[1:]):
        k = (x >= a) & (x < b)
        c = (x[k] - (a + b) / 2) / (b - a) * 2
        h[:, k] += r.normal(0, 0.0016) + r.normal(0, 0.0012) * c + r.uniform(-.0008, .0014) * c ** 2
        tone[:, k] *= r.normal(1.0, 0.022)
        cut = r.uniform(0, 4)
        d = np.abs((v - cut + 2) % 4 - 2)
        h[:, k] += (np.exp(-(d / 0.0035) ** 2) * 0.0024 + np.where(((v - cut) % 4) < 2, 0.0007, -0.0007))[:, None]
        tone[:, k] *= np.where(((v - cut) % 4) < 2, 1.02, 0.985)[:, None]
    for a in e[:-1]:
        d = np.abs((x - a + 2) % 4 - 2)
        line = np.exp(-(d / 0.0032) ** 2)[None, :]
        h += line * (0.0052 * fin - 0.0022)
        tone *= 1 - 0.20 * line * (1 - fin)
    h += 0.00055 * grain + 0.0005 * grain2 + 0.0014 * noise(n, r, 60 * n / 1024)
    # rock pockets and air holes
    pock = step(2.0, 2.9, noise(n, r, 5 * n / 1024)) * step(0.2, 1.3, fractal(n, r, 90 * n / 1024, 3))
    h -= 0.0045 * pock
    tone *= 1 - 0.16 * pock
    # form ties: a cone, and the plug that never quite matches
    yy, xx = np.meshgrid(v, x, indexing="ij")
    tie = np.zeros((n, n))
    for cx in (0.62, 1.83, 3.05):
        for cy in (0.61, 1.83, 3.05):
            q = np.hypot(xx - cx - r.normal(0, .02), yy - cy - r.normal(0, .02))
            hole = 1 - step(0.0155, 0.0185, q)
            h = h * (1 - hole) + (h.mean() - 0.009) * hole
            tie = np.maximum(tie, hole)
            tone *= 1 - 0.10 * (np.exp(-((q - 0.021) / 0.006) ** 2))
            run = np.exp(-((xx - cx) / 0.011) ** 2) * step(0, 0.02, cy - yy) * (1 - step(0.05, r.uniform(.3, .8), cy - yy))
            tone *= 1 - 0.13 * run
    pour = np.exp(-((np.minimum(v, 4 - v)) / 0.006) ** 2)[:, None]
    h -= 0.004 * pour
    tone *= 1 - 0.22 * pour
    run = noise(n, r, 9 * n / 1024, 22.0)                  # where water has run for fifty years
    big = fractal(n, r, 170 * n / 1024, 4, aniso=1.7)
    tone *= 1 + 0.022 * big - 0.05 * step(0.4, 2.0, run) + 0.012 * grain
    col = np.clip(rgb("#aaa69d") * tone[..., None] * (1 + np.array([0.003, 0.0, -0.007]) * noise(n, r, 120 * n / 1024)[..., None]), 0, 1)
    col = col * (1 - 0.35 * tie[..., None]) + rgb("#8d8980") * 0.35 * tie[..., None]
    s.field(h, col, np.clip(0.87 + 0.03 * grain - 0.05 * step(0.6, 1.8, big), 0, 1))

    def finish(m, n, rng):
        k = n / 2048
        g = noise(n, rng, 1.2 * k)
        fine = noise(n, rng, 2.2 * k, 14.0)
        pit = step(2.3, 3.0, noise(n, rng, 2.0 * k))
        return 0.00016 * g + 0.0003 * fine - 0.0012 * pit, m["col"] * (1 + 0.02 * g + 0.02 * fine - 0.3 * pit)[..., None], m["rough"] + 0.03 * g, np.zeros((n, n)), 0.4 * pit
    return s, finish, dict(meters=[4.0, 4.0], tint=True)


def precast():
    """Smooth cast concrete, lightly sandblasted: sand and small stones at the skin, air holes, a mottled tone."""
    s = Source(4.8, bevel=0.002, ao=0.03)
    n = 2048 if BIG else FIELD
    r = np.random.default_rng(41)
    k = n / 1024
    soft = fractal(n, r, 60 * k, 4)
    bug = step(2.45, 3.0, noise(n, r, 1.9 * k)) + 0.8 * step(2.9, 3.4, noise(n, r, 3.4 * k))
    mott = fractal(n, r, 70 * k, 4, 0.62)
    h = 0.0008 * soft + 0.0004 * noise(n, r, 1.3 * k) - 0.0035 * bug
    tone = 1 + 0.016 * mott - 0.22 * bug
    s.field(h, np.clip(rgb("#b9b5ab") * tone[..., None], 0, 1), 0.84 + 0.02 * mott)

    def finish(m, n, rng):
        k = n / 2048
        d1, d2, who = texgen.worley(n, 420, 6)
        lot = np.random.default_rng(3).random(420 * 420)[who]
        stone = (1 - step(0.18, 0.34, d1)) * step(0.62, 0.66, lot)
        g = noise(n, rng, 1.1 * k)
        shade = (np.random.default_rng(4).random(420 * 420)[who] - 0.5) * 0.36
        t = 1 + 0.03 * g + stone * shade
        return 0.00016 * g + 0.0004 * stone, m["col"] * t[..., None], m["rough"] + 0.03 * g - 0.16 * stone, np.zeros((n, n)), 0
    return s, finish, dict(meters=[4.8, 4.8], tint=True)


def panel():
    """Aluminium composite panels, 4 x 4 to a sheet, folded edges and open joints with a gasket at the back. One panel of
    this sheet is one panel of the building: lay it by panel, not by meters (1.50 x 1.125 m as drawn)."""
    s = Source(6.0, bevel=0.003, ao=0.05)
    r = np.random.default_rng(51)
    s.plate(-0.030, "#2b2e30", 0.9)
    w = 1.5
    gap = 0.008
    for i in range(4):
        for j in range(4):
            v = 0.90 + r.normal(0, 0.012)
            c = np.array([v, v * 1.004, v * 1.006]) * 0.94
            s.box(i * w + gap, (i + 1) * w - gap, j * w + gap, (j + 1) * w - gap, -0.028, r.normal(0, 0.0007), c, 0.42 + r.normal(0, 0.02), tilt=(r.normal(0, .0009), r.normal(0, .0009)))
    for i in range(4):                                       # the gasket's lip down in the joint
        s.box(i * w - 0.0025, i * w + 0.0025, 0, 6, -0.030, -0.018, "#17191a", 0.7, bevel=0.001)
        s.box(0, 6, i * w - 0.0025, i * w + 0.0025, -0.030, -0.018, "#17191a", 0.7, bevel=0.001)

    def finish(m, n, rng):
        k = n / 2048
        face = step(-0.006, -0.002, m["height"])
        x = (np.arange(n) + 0.5) / n * 4 % 1
        rim = np.minimum.outer(np.minimum(x, 1 - x), np.minimum(x, 1 - x))
        inside = step(0.0, 0.12, rim)
        oil = noise(n, rng, 120 * k) * 0.0011 + noise(n, rng, 55 * k) * 0.0003      # the slight waves of thin sheet
        peel = noise(n, rng, 2.0 * k)
        dirt = (1 - step(0.004, 0.05, rim)) * step(-0.3, 1.5, fractal(n, rng, 40 * k, 4)) * face
        t = 1 + 0.006 * fractal(n, rng, 300 * k, 3) - 0.10 * dirt
        return face * (oil * inside + 0.000012 * peel), m["col"] * t[..., None], m["rough"] + 0.035 * fractal(n, rng, 90 * k, 4) + 0.12 * dirt, m["edge"] * 0.4 * face, dirt
    return s, finish, dict(meters=[6.0, 4.5], tint=True, panels=[4, 4])


def rooftile():
    """Mission tile in one piece (roll and pan), 20 rolls by 16 courses: a roll every 0.24 m with its crest at (n + 0.5) x 0.24,
    a course every 0.33 m, V up the slope. The roofs with real rolls (blender/landmarks) use the same grid."""
    P, E, HIGH, STEP = 0.24, 0.33, 0.055, 0.012
    s = Source(20 * P, bevel=0.002, ao=0.16, high=16 * E)
    r = np.random.default_rng(61)
    #        dull red, deeper red, brown red, brown, warm (what all of it was before), pale, dark
    tones = ["#905342", "#874b3c", "#804f40", "#785244", "#9b5f4a", "#996654", "#66483e"]
    kinds = scatter(20, 16, [0, .2, .18, .11, .13, .03, .04], r)
    s.plate(-0.05, "#2a2320", 0.95)
    # Across one tile, from the middle of its pan's left edge to the right foot of its roll (x from the crest, height).
    roll = [(-0.070 * math.cos(g), HIGH * math.sin(g) ** 0.85) for g in np.linspace(0.12, math.pi, 17)]
    pan = [(x, 0.012 * ((x + P / 2) / 0.05) ** 2) for x in np.linspace(-P / 2 - 0.056, -0.074, 9)]
    line = pan + roll
    m = len(line)
    for j in range(16):
        for i in range(20):
            x0, y0, y1 = (i + 0.5) * P + r.normal(0, .0022), j * E + r.normal(0, .004), (j + 1) * E + 0.035
            sk, lift, lean = r.normal(0, .0025), r.normal(0, .0012), r.normal(0, .006)
            c = np.clip(rgb(tones[kinds[j, i]]) * (1 + r.normal(0, .04)) + r.normal(0, .004, 3), 0, 1)
            rough, ident = r.uniform(.8, .92), r.random()
            head = -STEP * (y1 - y0) / E
            v = [(x0 + x, y0, z + lift + x * lean) for x, z in line]                                  # lower end, top face
            v += [(x0 + sk + x * 0.985, y1, z + lift + head + x * lean) for x, z in line]             # upper end, under the next course
            v += [(x0 + x, y0 - 0.0035, z + lift + x * lean - STEP) for x, z in line]                 # the cut end, leaning a little so it is seen
            s.add(v, [(k, k + 1, m + k + 1, m + k) for k in range(m - 1)], c, rough, 0, 0, True, ident)
            s.add(v, [(2 * m + k, 2 * m + k + 1, k + 1, k) for k in range(m - 1)], c * 0.8, rough, 0, 0, False, ident)

    def finish(m, n, rng):
        k = n / 2048
        u, v = (np.arange(n) + 0.5) / n * 20 % 1, (1 - (np.arange(n) + 0.5) / n) * 16 % 1       # 0..1 over a roll, over a course
        low = np.tile(0.5 + 0.5 * np.cos(2 * math.pi * u), (n, 1))                               # 1 in the pan, 0 on the crest
        foot = np.tile(v[:, None], (1, n))                                                      # 0 at the tile's lower end
        g, id2 = noise(n, rng, 1.3 * k), m["ident"] * 7.13 % 1
        cloud = fractal(n, rng, 22 * k, 4)
        fire = step(0.2, 1.6, cloud + 2.4 * (id2 - 0.62))                                        # smoke marks: some tiles, not all
        dust = step(-0.4, 1.8, fractal(n, rng, 14 * k, 4) + 1.4 * (0.45 - low)) * (1 - 0.6 * foot)  # crest and lower end bleach
        wash = low ** 1.5 * (0.55 + 0.45 * step(-0.8, 1.6, fractal(n, rng, 10 * k, 4, aniso=5))) + 0.7 * (1 - step(0.35, 0.8, m["ao"]))   # dirt lies in the pan
        moss = step(1.5, 2.6, fractal(n, rng, 9 * k, 3)) * step(0.15, 0.7, 1 - m["ao"] + 0.5 * low)
        spot = step(2.1, 2.9, noise(n, rng, 4.5 * k))                                            # lichen
        t = 1 + 0.05 * cloud + 0.035 * g - 0.20 * fire
        col = m["col"] * t[..., None]
        for much, tone in ((0.15 * dust, "#ad9080"), (0.50 * np.clip(wash, 0, 1), "#463a33"), (0.45 * moss, "#4a4a38"), (0.35 * spot, "#a9a391")):
            col = col * (1 - much[..., None]) + rgb(tone) ** 2.2 * much[..., None]
        return 0.0002 * g + 0.0002 * noise(n, rng, 7 * k), col, m["rough"] + 0.04 * g, 0.35 * m["edge"], np.clip(0.6 * wash + moss, 0, 1)
    return s, finish, dict(meters=[round(s.S, 4), round(s.V, 4)], tint=False, grid=dict(roll=P, course=E, crest=0.5, high=HIGH, step=STEP))


# ----------------------------------------------------------------------------------------------------- sheets of parts
def runs(src, rng, k, reach):
    """Water carries dirt straight down from where it hangs: `src` (0..1 per pixel) smeared toward the foot, every column its
    own length, most columns none."""
    n = len(src)
    some = step(0.5, 1.6, np.tile(noise(n, rng, 5 * k)[:1], (n, 1)) + 0.6 * np.tile(noise(n, rng, 1.5 * k)[:1], (n, 1)))
    keep = np.exp(-1.0 / (reach * n * (0.25 + 0.75 * rng.random(n))))
    out, now = np.zeros_like(src), np.zeros(n)
    for j in range(n):                                       # row 0 is the top
        now = np.maximum(now * keep, src[j] * some[j])
        out[j] = now
    return blur(out, 0.8 * k)


def metal_finish(brush=0.0, drips=True, hands=()):
    """Age with a cause: dust lies on what faces up and in the corner above it, runs go down from lower edges, paint is worn
    at edges and round what hands touch: `hands` (x, y, half width, half height) as shares of the sheet."""
    def finish(m, n, rng):
        k = n / 2048
        met = step(0.3, 0.7, m["metal"])
        lines = noise(n, rng, 1.1 * k, 0.02)                  # brushed along U
        g = noise(n, rng, 1.3 * k)
        smear = fractal(n, rng, 60 * k, 4)
        glass = (1 - step(0.12, 0.2, m["rough"]))
        wall = step(0.84, 0.88, m["rough"]) * (1 - met) * (m["col"].mean(-1) > 0.3)
        part = (1 - glass) * (1 - wall)
        up, h = m["normal"][..., 1], m["height"]
        under = np.roll(h, -max(1, int(2 * k)), 0) - h        # what is just below stands out: a ledge that catches dust
        ledge = np.clip(step(0.25, 0.8, up) + step(0.004, 0.02, under), 0, 1)
        dust = blur(ledge, 1.6 * k) * part * (0.55 + 0.45 * step(-1, 1, smear))
        over = step(0.004, 0.02, np.roll(h, max(1, int(2 * k)), 0) - h)      # the lower edge of something above
        run = runs(over * (1 - glass), rng, k, 0.035) * (1 - glass) * (0.5 + 0.5 * part) if drips else 0 * h
        hand = np.zeros((n, n))
        y, x = np.meshgrid(1 - (np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n, indexing="ij")
        for hx, hy, hw, hh in hands:
            hand = np.maximum(hand, np.exp(-((x - hx) / hw) ** 2 - ((y - hy) / hh) ** 2))
        hand *= part
        proud = m["edge"] * step(0.0003, 0.0016, h - blur(h, 5 * k)) * part      # only edges that stand out can be knocked
        chip = step(0.3, 0.7, proud) * step(0.9 - 0.9 * hand, 1.7 - 0.9 * hand, fractal(n, rng, 10 * k, 3)) * (1 - met) * (m["col"].mean(-1) > 0.05)
        dirt = np.clip(dust * 0.7 + run * 0.8, 0, 1)
        rough = m["rough"] + (1 - glass) * (0.03 * lines * met + 0.12 * dirt - 0.10 * hand) + glass * 0.012
        t = 1 + (1 - glass) * (0.004 * smear + 0.008 * g) - 0.20 * dust - 0.13 * run - 0.05 * hand * step(-0.5, 1, smear)
        col = m["col"] * (t[..., None] * (1 - dirt[..., None] * [0.0, 0.015, 0.05]))
        col = col * (1 - 0.55 * chip[..., None]) + 0.55 * chip[..., None] * [0.36, 0.35, 0.33]
        return (1 - glass) * (0.000010 * g + met * brush * 0.000014 * lines), col, rough, proud * 0.4 + 0.5 * chip + 0.35 * hand, dirt * 0.8
    return finish


ALU, DARK, RUB = "#b9bdbf", "#4a5052", "#191b1c"


def trim():
    """Strips that repeat along U every 2 m, stacked along V."""
    S = 2.0
    s = Source(S, tiles=False, bevel=0.0014, ao=0.03)      # every strip runs on past both ends, so U repeats
    at, y = {}, 0.0

    def strip(name, h):
        nonlocal y
        at[name] = (0.0, S, y, y + h)
        y += h
        return y - h, y
    r = np.random.default_rng(71)
    # cast abrasive stair nosing: seven ribs with grit between, screws every 0.4 m
    a, b = strip("nosing", 0.10)
    s.box(-.1, S + .1, a - .01, b + .01, -.02, 0, "#6b6d6c", .75, .5, bevel=0)
    for i in range(7):
        c = a + 0.012 + i * 0.0127
        s.box(-.1, S + .1, c - .0032, c + .0032, 0, .0026, "#8f9291", .42, .85, bevel=.0011)
    for i in range(5):
        s.disc(0.2 + .4 * i, a + 0.05, .0085, 0, .0012, "#7d807f", .5, .8)
        s.screw(0.2 + .4 * i, a + 0.05, .001, .0062)
    # pressure cap of a curtain wall between two gaskets
    a, b = strip("mullion", 0.12)
    s.box(-.1, S + .1, a - .01, b + .01, -.03, -.022, RUB, .8, bevel=0)
    c = (a + b) / 2
    s.box(-.1, S + .1, c - .0325, c + .0325, -.02, 0, ALU, .36, .55, bevel=.003)
    for q in (-1, 1):
        s.box(-.1, S + .1, min(c + q * .0335, c + q * .0415), max(c + q * .0335, c + q * .0415), -.026, -.007, RUB, .78, bevel=.002)
        s.box(-.1, S + .1, min(c + q * .0445, c + q * .0600), max(c + q * .0445, c + q * .0600), -.026, -.014, "#20262a", .16, bevel=.0005)
    # sheet metal coping: drip, standing face, a cover plate over the joint
    a, b = strip("coping", 0.30)
    s.profile([(a - .002, -.02), (a + .006, .012), (a + .014, .012), (a + .02, .0), (b - .03, .0), (b - .02, .006), (b + .002, .006)], -.1, S + .1, "#c3c7c8", .4, .4, bevel=.002)
    s.box(.92, 1.08, a + .010, b - .024, 0, .0022, "#bfc3c4", .4, .4, bevel=.0009)
    for x in (.945, 1.055):
        for q in (.06, .15, .24):
            s.disc(x, a + q, .0055, .002, .0042, "#a9adae", .45, .7, bevel=.0012)
    # precast sill with its drip groove
    a, b = strip("sill", 0.16)
    s.profile([(a - .002, -.03), (a + .012, -.03), (a + .012, -.004), (a + .022, .004), (a + .032, -.006), (a + .040, .004), (b - .02, .004), (b - .006, -.02), (b + .002, -.02)], -.1, S + .1, "#b9b5ab", .85, 0, bevel=.003)
    # sealant joint, tooled hollow
    a, b = strip("sealant", 0.06)
    s.box(-.1, S + .1, a - .01, a + .021, -.02, 0, "#b9b5ab", .85, bevel=.003)
    s.box(-.1, S + .1, b - .021, b + .01, -.02, 0, "#b9b5ab", .85, bevel=.003)
    s.profile([(a + .02, -.003)] + [(a + .021 + .018 * t, -.003 - .0045 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 9)] + [(b - .02, -.003)], -.1, S + .1, "#8f8b82", .6, 0, smooth=True, bevel=0)
    # kick plate
    a, b = strip("kick", 0.25)
    s.plate(-.012, RUB, .8, y0=a, y1=b)
    for i in range(-1, 3):
        s.box(i + .004, i + .996, a + .006, b - .006, -.01, 0, ALU, .34, .75, bevel=.001)
        for x in np.linspace(i + .03, i + .97, 6):
            for q in (a + .022, b - .022):
                s.screw(x, q, .0, .0046)
    # brushed tube, unrolled, with a welded collar
    a, b = strip("rail", 0.16)
    s.box(-.1, S + .1, a - .01, b + .01, -.02, 0, "#c6c9ca", .28, .9, bevel=0)
    s.profile([(0.995, 0), (0.998, .0011), (1.0, .0016), (1.002, .0011), (1.005, 0)], a, b, "#b2b5b6", .4, .9, smooth=True, bevel=0, along="y")
    # saddle threshold with ribs
    a, b = strip("threshold", 0.14)
    s.profile([(a - .002, -.012), (a + .004, -.012), (a + .034, 0), (b - .034, 0), (b - .004, -.012), (b + .002, -.012)], -.1, S + .1, "#a9adae", .4, .85)
    for i in range(9):
        c = a + .040 + i * .0075
        s.box(-.1, S + .1, c - .0018, c + .0018, 0, .0016, "#b6babb", .33, .9, bevel=.0007)
    for i in range(5):
        for q in (a + .022, b - .022):
            s.screw(.2 + .4 * i, q, -.0045, .0055)
    # half-round gutter on straps
    a, b = strip("gutter", 0.20)
    s.plate(-.09, "#55524c", .9, y0=a, y1=b)
    R = .062
    s.profile([(a + .10 + R * math.cos(t), -.06 + R * math.sin(t)) for t in np.linspace(math.pi, 0, 17)], -.1, S + .1, "#8d8478", .45, .3, smooth=True, bevel=0)
    s.tube((-.1, a + .10 - R, -.056), (S + .1, a + .10 - R, -.056), .008, "#8d8478", .45, .3)
    for x in (.5, 1.5):
        s.profile([(a + .10 + (R + .003) * math.cos(t), -.06 + (R + .003) * math.sin(t)) for t in np.linspace(math.pi, 0, 17)], x - .015, x + .015, "#7f766b", .45, .4, smooth=True, bevel=0)
    # corrugated downspout
    a, b = strip("downspout", 0.12)
    s.plate(-.08, "#55524c", .9, y0=a, y1=b)
    q = [(a + .010, -.08)] + [(a + .012 + .096 * t, -.004 + .004 * math.cos(t * 2 * math.pi * 4)) for t in np.linspace(0, 1, 41)] + [(b - .010, -.08)]
    s.profile(q, -.1, S + .1, "#9a9287", .42, .35, bevel=0)
    s.box(.96, 1.04, a + .006, b - .006, -.05, .004, "#8f877c", .42, .4)
    # plaster cornice
    a, b = strip("cornice", 0.27)
    q = [(a, -.06), (a + .03, -.06), (a + .03, -.05)] + [(a + .03 + .05 * math.sin(t), -.05 + .03 * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, 7)]
    q += [(a + .10, -.02), (a + .10, -.008), (a + .165, -.008), (a + .165, .004)] + [(a + .165 + .06 * t, .004 + .022 * math.sin(t * math.pi / 2)) for t in np.linspace(0, 1, 7)] + [(b - .02, .026), (b - .02, .03), (b + .002, .03)]
    s.profile(q, -.1, S + .1, "#d9d5cb", .85, 0, bevel=.0015)
    # step flashing under a coping
    a, b = strip("flashing", 0.12)
    s.profile([(a - .002, -.012), (a + .008, -.004), (a + .012, 0), (a + .07, 0), (a + .074, .005), (b + .002, .005)], -.1, S + .1, "#9da1a2", .45, .6, bevel=.001)
    for i in range(8):
        s.screw(.125 + .25 * i, b - .025, .005, .0046)
    assert abs(y - S) < 1e-6, y
    return s, metal_finish(1.0, drips=False), dict(meters=[S, S], tint=True, repeat="u", rects=rects(S, **at))


def casement(s, x0, x1, y0, y1, bars=(), rails=(), col=DARK, wall="#cfcac0", sill=True, glass="#2a3338"):
    """A window in its reveal: stop, frame, sash, glazing bead, glass, bars."""
    f = .045
    s.frame(x0, x1, y0, y1, .03, -.12, -.02, wall, .88, bevel=.003)
    s.frame(x0 + .03, x1 - .03, y0 + .03, y1 - .03, f, -.12, -.045, col, .4, .4)
    s.frame(x0 + .03 + f, x1 - .03 - f, y0 + .03 + f, y1 - .03 - f, .012, -.12, -.058, RUB, .75)
    g = (x0 + .03 + f, x1 - .03 - f, y0 + .03 + f, y1 - .03 - f)
    s.box(*g, -.12, -.075, glass, .05, bevel=0)
    for t in bars:
        c = g[0] + (g[1] - g[0]) * t
        s.box(c - .022, c + .022, g[2], g[3], -.12, -.048, col, .4, .4)
        for q in (-1, 1):
            s.box(c + q * .026 - .004, c + q * .026 + .004, g[2], g[3], -.12, -.060, RUB, .75, bevel=.001)
    for t in rails:
        c = g[2] + (g[3] - g[2]) * t
        s.box(g[0], g[1], c - .022, c + .022, -.12, -.0472, col, .4, .4)
        for q in (-1, 1):
            s.box(g[0], g[1], c + q * .026 - .004, c + q * .026 + .004, -.12, -.060, RUB, .75, bevel=.001)
    if sill:
        s.box(x0 - .02, x1 + .02, y0 - .005, y0 + .05, -.10, .018, "#bdb8ad", .82, bevel=.004)
    return g


def windows():
    S = 2.4
    s = Source(S, tiles=False, bevel=0.002, ao=0.10)
    s.plate(0 - .13, "#cfcac0", .9)
    at = dict(double_hung=(0, 1.2, 0, 1.6), storefront=(1.2, 2.4, 0, 1.6), strip=(0, 1.2, 1.6, 2.4), awning=(1.2, 2.4, 1.6, 2.4))
    for x0, x1, y0, y1 in at.values():
        s.frame(x0, x1, y0, y1, .05, -.12, 0, "#cfcac0", .9, bevel=.003)
    # double hung: the lower sash stands in front, meeting rail with a lock
    g = casement(s, .05, 1.15, .05, 1.55, rails=(.5,), col="#d8d6cd")
    s.frame(g[0], g[1], g[2], (g[2] + g[3]) / 2 + .025, .05, -.12, -.052, "#d8d6cd", .5)
    s.box(.56, .64, .815, .84, -.055, -.03, "#8a7a55", .35, .9)
    # shopfront bay
    casement(s, 1.25, 2.35, .05, 1.55, bars=(.5,), rails=(.28,), sill=False)
    # sliding strip and the awning window with its stay
    casement(s, .05, 1.15, 1.65, 2.35, bars=(.33, .67))
    g = casement(s, 1.25, 2.35, 1.65, 2.35)
    s.frame(g[0], g[1], g[2], g[3], .04, -.12, -.050, DARK, .4, .4)
    s.box(1.77, 1.83, g[2] + .005, g[2] + .03, -.052, -.022, "#a9adae", .35, .9)
    return s, metal_finish(), dict(meters=[S, S], tint=False, rects=rects(S, **at))


def pull(s, x, y0, y1, z=0.0):
    for y in (y0 + .03, y1 - .03):
        s.tube((x, y, z - .01), (x, y, z + .055), .009, "#c9cccd", .25, .95)
        s.disc(x, y, .018, z - .001, z + .004, "#b8bbbc", .3, .9)
    s.tube((x, y0, z + .06), (x, y1, z + .06), .0125, "#ced1d2", .22, .95)


def hinge(s, x, y, z=0.0):
    for k, (a, b) in enumerate(((-.055, -.034), (-.033, -.012), (-.011, .011), (.012, .033), (.034, .055))):
        s.tube((x, y + a, z + .006), (x, y + b, z + .006), .0072, "#aeb1b2", .35, .9)
    for q in (-1, 1):
        s.tube((x, y + q * .055, z + .006), (x, y + q * .060, z + .006), .0085, "#aeb1b2", .35, .9)


def door_frame(s, x0, x1, y0, y1, col, w=.05):
    for a, b, c, d in ((x0, x0 + w, y0, y1), (x1 - w, x1, y0, y1), (x0 + w, x1 - w, y1 - w, y1)):
        s.box(a, b, c, d, -.10, .012, col, .42, .3, bevel=.003)
    return x0 + w + .003, x1 - w - .003, y0 + .008, y1 - w - .003


def doors():
    """Three doors of 1.0 x 2.2 m in their frames; loose parts beside and above them."""
    S = 3.2
    s = Source(S, tiles=False, bevel=0.002, ao=0.08)
    s.plate(-.10, "#202325", .9)
    at = dict(steel=(0, 1, 0, 2.2), glazed=(1, 2, 0, 2.2), louvered=(2, 3, 0, 2.2))
    # steel service door: wired vision light, lever, kick plate, closer
    a, b, c, d = door_frame(s, 0, 1, 0, 2.2, "#7a8287")
    s.box(a, b, c, d, -.06, -.012, "#8a9297", .48, .1)
    s.frame(.62, .82, 1.35, 1.95, .02, -.03, -.004, "#7a8287", .42, .2)
    s.box(.64, .80, 1.37, 1.93, -.03, -.0105, "#2c3539", .06, bevel=0)
    s.box(.09, .91, .05, .28, -.012, -.0105, "#b9bdbe", .3, .85, bevel=.0004)
    for x in np.linspace(.11, .89, 5):
        for y in (.065, .265):
            s.screw(x, y, -.0105, .004)
    for y in (.25, 1.05, 1.95):
        hinge(s, .052, y, -.004)
    s.box(.84, .895, .93, 1.13, -.012, -.006, "#b4b7b8", .3, .9)
    s.disc(.868, 1.06, .014, -.006, .012, "#b9bcbd", .25, .95)
    s.tube((.868, 1.06, .03), (.755, 1.06, .034), .0085, "#c4c7c8", .22, .95)
    s.disc(.868, .975, .011, -.006, .0, "#b08d4f", .3, .95)
    s.box(.10, .36, 2.05, 2.115, -.012, .03, "#9ea2a3", .4, .6, bevel=.006)
    s.tube((.23, 2.04, .02), (.46, 2.13, .02), .006, "#9ea2a3", .35, .8)
    # glazed aluminium door: stiles, rails, beads, pull handle
    a, b, c, d = door_frame(s, 1, 2, 0, 2.2, ALU)
    s.box(a, b, c, d, -.06, -.03, "#263035", .05, bevel=0)
    for q in ((a, a + .09, c, d), (b - .09, b, c, d), (a + .09, b - .09, c, c + .25), (a + .09, b - .09, d - .11, d), (a + .09, b - .09, 1.0, 1.09)):
        s.box(*q, -.055, -.010, ALU, .36, .55, bevel=.003)
    for lo, hi in ((c + .25, 1.0), (1.09, d - .11)):
        s.frame(a + .09, b - .09, lo, hi, .008, -.05, -.020, RUB, .75, bevel=.001)
    pull(s, b - .045, .82, 1.27, -.01)
    s.disc(b - .045, .74, .016, -.012, -.004, "#b9bcbd", .3, .9)
    for y in (.20, 2.02):
        s.box(a - .012, a + .02, y - .03, y + .03, -.03, .004, "#a9adae", .35, .8)
    # louvered plant room door
    a, b, c, d = door_frame(s, 2, 3, 0, 2.2, "#6b665c")
    for q in ((a, a + .11, c, d), (b - .11, b, c, d), (a + .11, b - .11, c, c + .2), (a + .11, b - .11, d - .12, d), (a + .11, b - .11, 1.02, 1.14)):
        s.box(*q, -.06, -.012, "#7a7468", .5, .1)
    for lo, hi in ((c + .2, 1.02), (1.14, d - .12)):
        k = int(round((hi - lo) / .05))
        for i in range(k):
            y = lo + (hi - lo) * i / k
            s.profile([(y - .012, -.014), (y - .010, -.012), (y + .045, -.055), (y + .043, -.058)], a + .11, b - .11, "#7a7468", .5, .1, bevel=0)
    for y in (.25, 1.1, 1.95):
        hinge(s, 2.052, y, -.004)
    s.disc(2.895, 1.0, .03, -.012, .0, "#a98c56", .35, .9)
    s.disc(2.895, 1.0, .026, .0, .045, "#b0935c", .28, .95, bevel=.01)
    # beside the doors, 0.2 m wide: a pull handle, a hinge, a card reader, a push plate
    M = "#b9bdbf"
    parts = dict(pull=(3.0, 3.2, 0, .6), hinge=(3.0, 3.2, .6, .8), reader=(3.0, 3.2, .8, 1.1), plate=(3.0, 3.2, 1.1, 1.5), lever=(3.0, 3.2, 1.5, 1.8), operator=(3.0, 3.2, 1.8, 2.2))
    s.box(3.0, 3.2, 0, 2.2, -.06, -.0, M, .4, .4, bevel=0)
    pull(s, 3.1, .07, .53, 0)
    s.box(3.03, 3.17, .64, .76, -.01, .002, "#aeb1b2", .35, .9)
    hinge(s, 3.1, .70, .0)
    for x in (3.055, 3.145):
        for y in (.665, .735):
            s.screw(x, y, .002, .0045)
    s.box(3.055, 3.145, .87, 1.03, -.01, .022, "#22262a", .45, bevel=.005)
    s.disc(3.1, 1.0, .004, .021, .0225, "#3bbf6a", .3)
    s.box(3.05, 3.15, 1.15, 1.45, -.01, .0016, "#c4c7c8", .26, .95, bevel=.0008)
    s.disc(3.1, 1.65, .026, -.001, .008, "#b4b7b8", .3, .9)
    s.tube((3.1, 1.65, .03), (3.17, 1.65, .034), .009, "#c4c7c8", .22, .95)
    s.disc(3.1, 2.0, .057, -.001, .012, "#c4c7c8", .28, .9)
    s.disc(3.1, 2.0, .049, .012, .015, "#2d62a8", .4)
    # above: threshold, panic bar, transom, door closer
    s.box(0, 2.08, 2.2, 2.63, -.10, -.03, "#8a9297", .5, .1, bevel=0)
    s.box(.06, .94, 2.42, 2.50, -.03, .02, "#a4a8a9", .35, .7, bevel=.006)
    s.box(.10, .66, 2.435, 2.485, .02, .045, "#c4c7c8", .26, .9, bevel=.008)
    for x in (.09, .91):
        s.box(x - .035, x + .035, 2.405, 2.515, -.03, .03, "#8f9394", .4, .6, bevel=.004)
    parts["panic_bar"] = (0, 1, 2.35, 2.57)
    s.box(1.10, 1.42, 2.40, 2.47, -.03, .03, "#a4a8a9", .4, .6, bevel=.008)
    s.tube((1.27, 2.39, .015), (1.56, 2.52, .015), .008, "#a4a8a9", .35, .85)
    s.tube((1.56, 2.52, .015), (1.42, 2.57, .015), .008, "#a4a8a9", .35, .85)
    parts["closer"] = (1, 1.7, 2.35, 2.6)
    g = casement(s, 0.02, 2.0, 2.65, 3.15, bars=(.5,), wall=ALU, col=ALU, sill=False)
    parts["transom"] = (0.02, 2.0, 2.65, 3.15)
    casement(s, 2.1, 3.15, 2.25, 3.15, wall=ALU, col=ALU, sill=False)
    parts["sidelight"] = (2.1, 3.15, 2.25, 3.15)
    hands = [(x / S, y / S, w / S, h / S) for x, y, w, h in ((.84, 1.02, .07, .14), (1.90, 1.05, .06, .30), (2.88, 1.02, .07, .12), (3.1, .3, .06, .24), (3.1, 1.3, .06, .13), (3.12, 1.65, .06, .05), (.38, 2.46, .30, .04))]
    return s, metal_finish(hands=hands), dict(meters=[S, S], tint=False, rects=rects(S, **at, **parts))


def louver(s, x0, x1, y0, y1, step_, col, w=.03, depth=.045):
    o = depth + .004                                     # the slats stand in front of the dark back
    s.frame(x0, x1, y0, y1, w, -.02, o + .006, col, .45, .3)
    k = int(round((y1 - y0 - 2 * w) / step_))
    for i in range(k):
        y = y0 + w + (y1 - y0 - 2 * w) * i / k
        s.profile([(y - .006, o - .008), (y - .004, o), (y, o), (y + step_ * .8, o - depth), (y + step_ * .78, o - depth - .002)], x0 + w, x1 - w, col, .45, .3, bevel=.0008)


def vents():
    S = 2.0
    s = Source(S, tiles=False, bevel=0.0018, ao=0.07)
    s.plate(0, "#cfcac0", .9)
    W = "#cfcac0"
    del W
    at = dict(louver_wide=(0, 1.2, 0, .7), louver_square=(1.2, 2.0, 0, .7), grille=(0, .7, .7, 1.1), hatch=(.7, 1.3, .7, 1.3), panel_box=(1.3, 1.7, .7, 1.3), hose_bib=(1.7, 2.0, .7, 1.0),
              dryer=(1.7, 2.0, 1.0, 1.3), bulkhead=(0, .35, 1.1, 1.5), weep=(.35, .7, 1.1, 1.3), round=(0, .5, 1.5, 2.0), strobe=(.35, .7, 1.3, 1.5), conduit=(.5, 1.2, 1.5, 2.0), intercom=(1.2, 1.55, 1.3, 2.0), hood=(1.55, 2.0, 1.3, 2.0))

    def dark(x0, x1, y0, y1):
        s.box(x0, x1, y0, y1, -.10, .0006, "#1c2021", .9, bevel=0)
    dark(.08, 1.12, .08, .62)
    louver(s, .06, 1.14, .06, .64, .05, "#a3a69f")
    dark(1.28, 1.92, .05, .65)
    louver(s, 1.26, 1.94, .03, .67, .036, "#8a8f90", .025, .03)
    dark(.06, .64, .76, 1.04)
    s.frame(.05, .65, .75, 1.05, .025, -.02, .010, "#d6d5cf", .5)
    for x in np.arange(.085, .62, .018):
        s.box(x, x + .006, .775, 1.025, -.02, .008, "#d6d5cf", .5, bevel=.001)
    for x, y in ((.062, .9), (.638, .9)):
        s.screw(x, y, .010, .004)
    s.frame(.75, 1.25, .75, 1.25, .03, -.01, .008, "#b3b6b3", .5, .2)
    s.box(.782, 1.218, .782, 1.218, -.01, .005, "#bcbfbc", .5, .2)
    s.disc(1.18, 1.0, .013, .004, .009, "#8f9394", .4, .9)
    for y in (.86, 1.14):
        hinge(s, .784, y, .004)
    s.box(1.35, 1.65, .77, 1.23, 0, .07, "#8f9698", .5, .3, bevel=.006)
    s.box(1.365, 1.635, .785, 1.215, .07, .078, "#989fa1", .5, .3, bevel=.003)
    s.box(1.60, 1.625, .97, 1.03, .078, .09, "#6d7274", .4, .7)
    s.tube((1.42, .70, .035), (1.42, .77, .035), .017, "#a4a8a9", .4, .8)
    s.box(1.76, 1.94, .76, .94, -.01, .006, "#a99f8d", .5, .5)
    dark(1.785, 1.915, .785, .915)
    s.tube((1.85, .86, -.0), (1.85, .86, .03), .016, "#b08d4f", .35, .95)
    s.tube((1.85, .86, .02), (1.85, .815, .035), .012, "#b08d4f", .35, .95)
    s.disc(1.85, .885, .022, .03, .036, "#a33a2c", .4, .2)
    s.disc(1.85, 1.15, .085, 0, .012, "#d6d5cf", .5)
    for i in range(4):
        s.box(1.785, 1.915, 1.10 + i * .028, 1.122 + i * .028, .01, .022, "#d6d5cf", .5, bevel=.003, tilt=(0, -.25))
    s.box(.06, .29, 1.17, 1.43, 0, .015, "#3c4143", .45, .5, bevel=.005)
    s.disc(.175, 1.30, .085, .015, .055, "#d9d7cc", .25, 0, bevel=.012, r1=.07)
    for q in (-.045, 0, .045):
        s.tube((.085, 1.30 + q, .058), (.265, 1.30 + q, .058), .004, "#3c4143", .45, .6)
    for i in range(6):
        dark(.40 + i * .045, .422 + i * .045, 1.16, 1.24)
    s.frame(.385, .665, 1.145, 1.255, .009, -.01, .004, "#b3b6b3", .5, .2)
    s.disc(.25, 1.75, .19, -.01, .014, "#a3a69f", .45, .3, n=48)
    s.disc(.25, 1.75, .165, .0, .0146, "#1c2021", .9, bevel=0, n=48)
    for i in range(-5, 6):
        y = 1.75 + i * .029
        w = math.sqrt(max(0, .163 ** 2 - (y - 1.75) ** 2))
        if w > .02:
            s.box(.25 - w, .25 + w, y - .010, y + .008, .008, .02, "#a3a69f", .45, .3, bevel=.0015, tilt=(0, -.4))
    s.box(.45, .60, 1.34, 1.46, 0, .035, "#c9372c", .4, bevel=.006)
    s.box(.475, .575, 1.375, 1.425, .035, .05, "#e8e8e4", .12, bevel=.006)
    for x in (.62, .70, 1.04):
        s.tube((x, 1.45, .02), (x, 2.05, .02), .0135, "#a4a8a9", .42, .75)
        for y in (1.62, 1.88):
            s.box(x - .035, x + .035, y - .009, y + .009, 0, .036, "#8f9394", .42, .8, bevel=.003)
            s.screw(x - .027, y, .036, .004)
    s.box(.80, .93, 1.68, 1.81, 0, .05, "#a4a8a9", .45, .6, bevel=.004)
    s.tube((.71, 1.745, .025), (.80, 1.745, .025), .0135, "#a4a8a9", .42, .75)
    s.tube((.93, 1.745, .025), (1.04, 1.745, .025), .0135, "#a4a8a9", .42, .75)
    for x, y in ((.813, 1.693), (.917, 1.797)):
        s.screw(x, y, .05, .004)
    s.box(1.29, 1.46, 1.45, 1.85, 0, .03, "#aeb1b2", .3, .9, bevel=.004)
    for i in range(7):
        s.box(1.325, 1.425, 1.70 + i * .014, 1.705 + i * .014, .029, .0304, "#15181a", .9, bevel=0)
    s.disc(1.375, 1.60, .014, .03, .036, "#c9372c", .4)
    s.disc(1.375, 1.53, .012, .03, .033, "#d9dcdc", .2, .9)
    s.box(1.62, 1.93, 1.50, 1.80, 0, .02, "#8a8f90", .45, .4)
    s.profile([(1.46, .10), (1.475, .115), (1.62, .11), (1.80, .02)], 1.63, 1.92, "#949a9b", .45, .4, bevel=.002)
    return s, metal_finish(), dict(meters=[S, S], tint=False, rects=rects(S, **at))


SHEETS = dict(board=board, precast=precast, panel=panel, trim=trim, doors=doors, windows=windows, vents=vents, brick=brick, stucco=stucco, rooftile=rooftile)
BIG = True


def make(name, n, use_gpu, samples):
    t = time.time()
    src, finish, info = SHEETS[name]()
    m = render(src, n, use_gpu, samples, name)
    rng = np.random.default_rng([97, len(name), sum(map(ord, name))])
    h, col, rough, worn, dirt = finish(m, n, rng)
    px = src.S / n
    du, dv = slope(h, px, src.V / n)
    nx, ny, nz = (m["normal"][..., i] for i in range(3))
    nz = np.maximum(nz, 0.08)
    gx, gy = nx / nz - du, ny / nz - dv
    # fine height also shades its own hollows a little
    hollow = np.clip((blur(h, 5) - h) / 0.0016, 0, 1)
    ao = np.clip(m["ao"], 0, 1) * (1 - 0.45 * hollow)
    k = 1 / np.sqrt(gx * gx + gy * gy + 1)
    A = np.dstack([srgb(col), np.clip(0.5 + 0.5 * worn - 0.5 * dirt, 0, 1)])
    B = np.dstack([gx * k * 0.5 + 0.5, gy * k * 0.5 + 0.5, np.clip(rough, 0.03, 1), ao])
    out = paths.scratch("detail", "layers")
    os.makedirs(out, exist_ok=True)
    texgen.write_png(os.path.join(out, name + "_a.png"), A)
    texgen.write_png(os.path.join(out, name + "_b.png"), B)
    info.update(name=name, mean=[round(float(v), 4) for v in srgb(col.reshape(-1, 3).mean(0))], meanRough=round(float(rough.mean()), 4), relief=round(float(np.sqrt((gx ** 2 + gy ** 2).mean())), 4))
    with open(os.path.join(out, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1, sort_keys=True)
    print("[detail] %s %d px in %.0f s, colour %s, roughness %.2f, slope %.3f, shade %.2f" % (name, n, time.time() - t, info["mean"], info["meanRough"], info["relief"], ao.mean()))


def main():
    global BIG
    a = paths.script_args()
    val = lambda k, d: a[a.index(k) + 1] if k in a else d
    n, samples = int(val("--size", 2048)), int(val("--samples", 192))
    BIG = n > 1024
    names = [x for x in a if x in SHEETS] or list(SHEETS)
    for x in names:
        make(x, n, "--cpu" not in a, samples)


main()
