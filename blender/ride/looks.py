"""What the bike's materials look like: one painter per rectangle of the atlas. Procedural, no photos, no brands.

Painters get the rectangle's size in pixels and return a kit.Look. Row 0 is the top of the picture (t = 1).
"""
import math

import numpy as np

from kit import Look, TAU
from lib import texgen

rgb = texgen.rgb
fbm = texgen.fbm
step = texgen.smoothstep

BLUE = rgb("#173f7d")
GOLD = rgb("#d8a740")
CREAM = rgb("#e6dcc2")
# The dial reads 0 to 30 mph over this many degrees, starting at the lower left. build_bike.py stores both on the needle bone.
DIAL_MPH = 30
DIAL_SWEEP = 250.0


def st(w, h):
    """s to the right, t upward, at pixel centers."""
    return np.meshgrid((np.arange(w) + 0.5) / w, 1.0 - (np.arange(h) + 0.5) / h)


def flat(colour, w, h):
    return np.broadcast_to(np.asarray(colour, dtype=np.float64), (h, w, 3)).copy()


def mix(img, colour, mask):
    m = np.clip(mask, 0.0, 1.0)[..., None]
    return img * (1.0 - m) + np.asarray(colour, dtype=np.float64) * m


def shade(img, amount):
    return np.clip(img * (1.0 + amount[..., None]), 0.0, 1.0)


# ---------- paint ----------
def paint(w, h):
    n = fbm((w, h), 3, 4, seed=11) - 0.5
    img = shade(flat(BLUE, w, h), 0.10 * n)
    return Look(img, (0.12, 0.12), rough=0.27 + 0.10 * (fbm((w, h), 5, 3, seed=12) - 0.5))


def fender(w, h):
    """Blue with a thin gold line along each edge. t runs across the fender."""
    look = paint(w, h)
    _, t = st(w, h)
    line = sum(1.0 - step(0.010, 0.022, np.abs(t - c)) for c in (0.12, 0.88))
    return Look(mix(look.rgb, GOLD, line), (0.05, 0.06), rough=look.rough)


def cream(w, h):
    n = fbm((w, h), 3, 3, seed=21) - 0.5
    return Look(shade(flat(CREAM, w, h), 0.05 * n), rough=0.3)


# ---------- metals ----------
def alloy(w, h):
    streak = fbm((w, h), (2, 24), 4, seed=31) - 0.5
    cloud = fbm((w, h), 3, 3, seed=32) - 0.5
    return Look(shade(flat(rgb("#c3c5c7"), w, h), 0.10 * streak + 0.05 * cloud), (0.1, 0.1), rough=0.34 + 0.22 * streak, metal=1.0)


def chrome(w, h):
    return Look(flat(rgb("#dcdee0"), w, h), rough=0.14, metal=1.0)


def steel(w, h):
    n = fbm((w, h), 6, 4, seed=33) - 0.5
    return Look(shade(flat(rgb("#6d6963"), w, h), 0.35 * n), rough=0.46 + 0.2 * n, metal=0.95)


def brass(w, h):
    n = fbm((w, h), 4, 4, seed=34) - 0.5
    return Look(shade(flat(rgb("#c99f4b"), w, h), 0.14 * n), rough=0.20 + 0.16 * (n + 0.5), metal=1.0)


def rim(w, h):
    """Polished alloy with a duller brake track. t runs from one tire edge over the inside to the other."""
    _, t = st(w, h)
    n = fbm((w, h), (4, 2), 3, seed=35) - 0.5
    track = 1.0 - step(0.10, 0.17, np.minimum(t, 1.0 - t))
    img = mix(shade(flat(rgb("#cfd1d2"), w, h), 0.06 * n), rgb("#a4a5a6"), 0.7 * track)
    return Look(img, rough=0.24 + 0.2 * track + 0.1 * n, metal=1.0)


def chain(w, h):
    """Two links, seen from the side. s runs around the section, t along the chain."""
    _, t = st(w, h)
    pin = np.cos(t * TAU)  # +1 at the pins, -1 in the middle of a link
    z = 0.0009 * step(-0.6, 0.7, pin)
    img = mix(flat(rgb("#4b4740"), w, h), rgb("#7a756c"), step(-0.3, 0.8, pin))
    n = fbm((w, h), 4, 3, seed=36) - 0.5
    return Look(shade(img, 0.3 * n), (0.03, 0.0254), height=z, rough=0.42, metal=0.9)


# ---------- rubber and plastic ----------
def black(w, h):
    n = fbm((w, h), 8, 4, seed=41) - 0.5
    return Look(shade(flat(rgb("#1b1c1e"), w, h), 0.3 * n), (0.06, 0.06), height=0.00012 * n, rough=0.58 + 0.12 * n)


def tread(w, h):
    """Pedal rubber: ribs across."""
    _, t = st(w, h)
    rib = 0.5 + 0.5 * np.cos(t * 9 * TAU)
    z = 0.0018 * step(0.2, 0.6, rib)
    img = mix(flat(rgb("#0f0f10"), w, h), rgb("#262627"), step(0.2, 0.6, rib))
    return Look(img, (0.09, 0.07), height=z, rough=0.82)


def tire(w, h):
    """One tile of the tire from rim to rim: tan wall, black tread with blocks. The tile is mirrored along the wheel."""
    s, t = st(w, h)
    across = np.abs(t - 0.5) * 2.0  # 0 in the middle of the tread, 1 at the rim
    n = fbm((w, h), (4, 12), 4, seed=51) - 0.5
    wall = step(0.44, 0.475, across)
    img = mix(shade(flat(rgb("#242527"), w, h), 0.35 * n), shade(flat(rgb("#b98e5c"), w, h), 0.22 * n), wall)
    img = mix(img, rgb("#2a2826"), step(0.93, 0.96, across))  # the bead
    # A center rib and two rows of blocks, cut by slanted grooves.
    groove = 1.0 - step(0.012, 0.028, np.abs(across - 0.10))
    groove = np.maximum(groove, 1.0 - step(0.012, 0.028, np.abs(across - 0.27)))
    slant = np.abs(((s + across * 0.55) % 0.5) - 0.25)
    groove = np.maximum(groove, (1.0 - step(0.022, 0.05, slant)) * step(0.10, 0.12, across) * (1.0 - step(0.42, 0.44, across)))
    img = mix(img, rgb("#101011"), 0.8 * groove * (1.0 - wall))
    dust = step(0.0, 0.40, 0.40 - across) * (1.0 - groove)
    img = mix(img, rgb("#6f6a62"), 0.20 * dust * (0.6 + n))
    z = -0.0016 * groove * (1.0 - wall) + 0.00008 * n
    return Look(img, (0.038, 0.10), height=z, rough=0.86 - 0.12 * wall)


# ---------- leather ----------
def grain(w, h, cells, seed):
    d1, d2, _ = texgen.worley((w, h), cells, seed=seed)
    return step(0.02, 0.35, d2 - d1)


def grip(w, h):
    """Tan leather tape wound around the bar. s runs around, t along the grip."""
    s, t = st(w, h)
    f = (t * 6.0 + s) % 1.0
    edge = np.minimum(f, 1.0 - f)
    n = fbm((w, h), 6, 4, seed=61) - 0.5
    cloud = fbm((w, h), 2, 3, seed=62) - 0.5
    g = grain(w, h, (46, 54), 63)
    img = shade(flat(rgb("#8f5f38"), w, h), 0.28 * n + 0.22 * cloud - 0.10 * (1.0 - g))
    img = mix(img, rgb("#3c2413"), 0.85 * (1.0 - step(0.015, 0.085, edge)))
    img = shade(img, 0.10 * step(0.15, 0.4, edge))
    z = 0.0011 * step(0.0, 0.16, edge) + 0.00016 * g
    return Look(img, (0.104, 0.13), height=z, rough=0.60 - 0.10 * step(0.2, 0.45, edge) + 0.10 * n)


def leather(w, h):
    """The saddle, one hide. s runs across it, t from the tail to the nose."""
    s, t = st(w, h)
    n = fbm((w, h), 5, 5, seed=71) - 0.5
    cloud = fbm((w, h), 2, 3, seed=72) - 0.5
    g = grain(w, h, (70, 84), 73)
    edge = np.minimum(s, 1.0 - s)
    img = shade(flat(rgb("#7b4b2a"), w, h), 0.26 * n + 0.30 * cloud - 0.10 * (1.0 - g))
    img = mix(img, rgb("#3a2212"), 0.55 * (1.0 - step(0.0, 0.10, edge)))
    seat = np.exp(-(((s - 0.5) / 0.26) ** 2 + ((t - 0.28) / 0.22) ** 2))
    img = shade(img, 0.14 * seat)  # polished by use
    return Look(img, (0.26, 0.28), height=0.00014 * g + 0.0003 * n, rough=0.52 - 0.14 * seat + 0.08 * n)


# ---------- lamps, reflectors ----------
def prisms(w, h, cells, depth, size):
    s, t = st(w, h)
    a = np.abs(((s * cells) % 1.0) - 0.5)
    b = np.abs(((t * cells) % 1.0) - 0.5)
    return depth * np.maximum(a, b) / 0.5 * size / cells


def reflector(colour, glow=None):
    def painter(w, h):
        z = prisms(w, h, 7, 0.35, 0.03)
        img = shade(flat(rgb(colour), w, h), 0.5 * (z / max(z.max(), 1e-9) - 0.5))
        light = None if glow is None else flat(glow, w, h) * (0.55 + 0.45 * (z / z.max()))[..., None]
        return Look(img, (0.03, 0.03), height=z, rough=0.12, glow=light)

    return painter


def lens(w, h):
    """Ribbed headlight glass, brighter in the middle."""
    s, t = st(w, h)
    r = np.hypot(s - 0.5, t - 0.5) * 2.0
    rib = 0.5 + 0.5 * np.cos(s * 13 * TAU)
    img = mix(shade(flat(rgb("#cfd8dc"), w, h), 0.16 * (rib - 0.5)), rgb("#8d989e"), step(0.55, 1.0, r))
    glow = flat((1.0, 0.90, 0.72), w, h) * (1.0 - 0.75 * step(0.15, 0.95, r))[..., None]
    return Look(img, (0.08, 0.08), height=0.0011 * rib, rough=0.08, metal=0.25, glow=glow)


# ---------- the speedometer ----------
GLYPHS = {
    "0": [[(0.5 + 0.34 * math.cos(a), 0.5 + 0.5 * math.sin(a)) for a in np.linspace(0, TAU, 25)]],
    "1": [[(0.25, 0.78), (0.55, 1.0), (0.55, 0.0)]],
    "2": [[(0.5 + 0.34 * math.cos(a), 0.70 + 0.30 * math.sin(a)) for a in np.linspace(math.pi * 0.95, -0.25 * math.pi, 14)] + [(0.14, 0.0), (0.86, 0.0)]],
    "3": [[(0.48 + 0.32 * math.cos(a), 0.745 + 0.255 * math.sin(a)) for a in np.linspace(math.pi * 0.8, -0.5 * math.pi, 14)]
          + [(0.48 + 0.36 * math.cos(a), 0.245 + 0.245 * math.sin(a)) for a in np.linspace(0.5 * math.pi, -0.8 * math.pi, 14)]],
    "m": [[(0.05, 0.0), (0.05, 0.62)], [(0.05, 0.42), (0.18, 0.62), (0.38, 0.62), (0.5, 0.42), (0.5, 0.0)], [(0.5, 0.42), (0.63, 0.62), (0.82, 0.62), (0.95, 0.42), (0.95, 0.0)]],
    "p": [[(0.15, 0.62), (0.15, -0.35)], [(0.15, 0.42), (0.32, 0.62), (0.62, 0.62), (0.8, 0.42), (0.8, 0.2), (0.62, 0.0), (0.32, 0.0), (0.15, 0.2)]],
    "h": [[(0.15, 1.0), (0.15, 0.0)], [(0.15, 0.40), (0.35, 0.62), (0.62, 0.62), (0.8, 0.42), (0.8, 0.0)]],
}


def strokes(x, y, lines, width, soft):
    """Coverage of thick lines. lines: lists of points in the units of x and y."""
    d = np.full(x.shape, 9.0)
    for line in lines:
        for (ax, ay), (bx, by) in zip(line[:-1], line[1:]):
            ex, ey = bx - ax, by - ay
            k = np.clip(((x - ax) * ex + (y - ay) * ey) / max(ex * ex + ey * ey, 1e-12), 0.0, 1.0)
            d = np.minimum(d, np.hypot(x - ax - ex * k, y - ay - ey * k))
    return 1.0 - step(width / 2 - soft, width / 2 + soft, d)


def word(text, cx, cy, height, advance=0.80):
    """Outlines of a word centered on (cx, cy)."""
    wide = height * 0.62
    out = []
    for i, ch in enumerate(text):
        x0 = cx + (i - (len(text) - 1) / 2) * wide * advance / 0.62 - wide / 2
        out += [[(x0 + px * wide, cy + (py - 0.5) * height) for px, py in line] for line in GLYPHS[ch]]
    return out


def dial_angle(mph):
    """Radians from straight up, clockwise."""
    return math.radians(-DIAL_SWEEP / 2 + DIAL_SWEEP * mph / DIAL_MPH)


def dial(w, h):
    s, t = st(w, h)
    x, y = (s - 0.5) * 2.0, (t - 0.5) * 2.0
    r = np.hypot(x, y)
    soft = 1.6 / w
    img = mix(flat(rgb("#16181b"), w, h), rgb("#0c0d0f"), step(0.3, 1.0, r))
    ink = np.zeros((h, w))
    for mph in range(0, DIAL_MPH + 1):
        a = dial_angle(mph)
        long = mph % 10 == 0
        mid = mph % 5 == 0
        r0 = 0.74 if long else 0.79 if mid else 0.84
        tick = strokes(x, y, [[(r0 * math.sin(a), r0 * math.cos(a)), (0.93 * math.sin(a), 0.93 * math.cos(a))]], 0.045 if long else 0.032 if mid else 0.018, soft)
        ink = np.maximum(ink, tick * (1.0 if long else 0.85 if mid else 0.6))
        if long:
            ink = np.maximum(ink, strokes(x, y, word(str(mph), 0.55 * math.sin(a), 0.55 * math.cos(a), 0.25), 0.048, soft))
    ink = np.maximum(ink, 0.8 * strokes(x, y, word("mph", 0.0, -0.66, 0.17, 0.95), 0.032, soft))
    img = mix(img, rgb("#ece7da"), ink)
    glow = flat((0.55, 0.50, 0.38), w, h) * (0.16 * ink)[..., None]
    return Look(img, (0.06, 0.06), rough=0.42, glow=glow)


def needle(w, h):
    return Look(flat(rgb("#e4572a"), w, h), rough=0.4, glow=flat((0.35, 0.09, 0.03), w, h) * 0.5)


def fill(atlas):
    """Every rectangle, with its size in pixels in the full atlas."""
    for name, w, h, painter in (
        ("grip", 224, 288, grip),
        ("leather", 224, 256, leather),
        ("tire", 80, 300, tire),
        ("dial", 208, 208, dial),
        ("paint", 112, 112, paint),
        ("fender", 40, 208, fender),
        ("cream", 48, 48, cream),
        ("alloy", 112, 112, alloy),
        ("chrome", 40, 40, chrome),
        ("steel", 64, 64, steel),
        ("brass", 80, 80, brass),
        ("rim", 40, 112, rim),
        ("chain", 80, 40, chain),
        ("black", 80, 80, black),
        ("tread", 64, 80, tread),
        ("amber", 40, 40, reflector("#d2730f")),
        ("white", 40, 40, reflector("#cfd4d6")),
        ("red", 48, 48, reflector("#a81512", (1.0, 0.05, 0.03))),
        ("lens", 96, 96, lens),
        ("needle", 24, 24, needle),
    ):
        atlas.add(name, w, h, painter)
