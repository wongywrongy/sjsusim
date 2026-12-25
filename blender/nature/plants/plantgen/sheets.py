"""The three pictures every plant shares, each 2048 x 2048 (color + coverage, and normal x, y, occlusion, light through).

    0 twigs     2 x 2 twigs of 0.42 m, stem at the bottom center: small dark leaves | white blossom
                                                                   large glossy leaves | ivy
                Same frame for all four, so one mesh becomes another species by moving its texture coordinates.
    1 parts     4 x 4 places of 512: whole plants for the distance, blades, blossoms, bird of paradise, fan leaf
    2 mat       a closed cover of small leaves, 1.2 m, repeating: the inside of shrubs and hedges
"""
import numpy as np
from treegen.core import linear_to_srgb, rng, rotate, smooth, srgb_to_linear, unit
from treegen.images import read_rgba, shrink
from treegen.raster import Tris, draw
from treegen.sprites import along, bough, finish, grow_spray, leaf_mesh, load_leaves, ribbon_mesh, simple_leaf, stem_mesh, tints

SIZE = 2048
UNIT = SIZE // 1024  # the places below are written for a sheet of 1024
TWIG = 0.42  # meters shown by one twig picture
MAT = 1.2
WHITE = np.array([0.80, 0.79, 0.74])
Z = np.array([0.0, 0.0, 1.0])


def rgb(*c):
    return srgb_to_linear(np.array(c) / 255)


SPECIES = [
    dict(name="privet", files=[f"leafset018_{i}" for i in range(3)], target=(60, 82, 42), leaf=0.041, gap=0.0100, side=[15], angle=54, tilt=0.6, curl=16, fold=16, stem=0.003, stem_color=(0.10, 0.075, 0.045), opposite=True, contrast=0.6, reach=0.72, spread=0.2),
    dict(name="blossom", files=[f"leafset001_{i}" for i in range(6)], target=(66, 90, 44), leaf=0.047, gap=0.0110, side=[13], angle=55, tilt=0.6, curl=22, fold=14, stem=0.003, stem_color=(0.10, 0.09, 0.04), contrast=0.65, reach=0.68, flowers=8),
    dict(name="laurel", files=[f"leafset022_{i}" for i in (1, 2, 4, 5)], target=(58, 88, 40), leaf=0.088, gap=0.0150, side=[10], angle=52, tilt=0.6, curl=16, fold=18, stem=0.004, stem_color=(0.13, 0.10, 0.05), contrast=0.6, reach=0.62, spread=0.2),
    dict(name="ivy", files=[f"leafset010_{i}" for i in range(4)], target=(52, 78, 38), leaf=0.060, gap=0.0135, side=[12], angle=72, tilt=0.35, curl=10, fold=8, stem=0.003, stem_color=(0.11, 0.08, 0.05), contrast=0.6, reach=0.68, hang=0.25),
]


def blossom(t, r, at, face, radius, color, petals=5):
    """A small open flower: petals around a yellow middle."""
    face = unit(face)
    a = np.arange(petals) * 2 * np.pi / petals + r.uniform(0, 6)
    s = unit(np.cross(face, [0.3, 1.0, 0.1]))
    b = np.cross(face, s)
    d = s * np.cos(a)[:, None] + b * np.sin(a)[:, None] + face * 0.35
    ribbon_mesh(t, np.repeat(at[None], petals, 0) + face * 0.002, d, np.repeat(face[None], petals, 0), radius, radius * 0.95, 0.5, 0.1,
                color * np.exp(r.normal(0, 0.05, (petals, 1))), ((0, 0.25), (0.45, 1), (0.8, 0.85), (1, 0.25)))
    ribbon_mesh(t, at[None] + face * 0.006 - s * radius * 0.12, s[None], face[None], radius * 0.24, radius * 0.24, 0, 0, np.array([[0.55, 0.36, 0.05]]), ((0, 0.6), (0.5, 1), (1, 0.6)))


def twigs():
    color, data, info = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 4)), []
    window = (-TWIG / 2, -0.012, TWIG / 2, TWIG - 0.012)
    for i, s in enumerate(SPECIES):
        r = rng("plants twig", s["name"])
        s = dict(s, place=simple_leaf)
        s["tex"], s["aspect"] = load_leaves(s["files"], s["target"], s["contrast"], 0.85)
        t = Tris()
        pts = bough(r, 0.35, 0.10)
        grow_spray(t, r, s, pts, 1, {"leaves": 0})
        for k in range(s.get("flowers", 0)):  # in loose heads at the ends
            c = np.array([[0.0, 0.33], [-0.12, 0.24], [0.13, 0.25], [0.05, 0.16]])[k % 4] + r.normal(0, 0.024, 2)
            blossom(t, r, np.array([c[0], c[1], 0.055 + 0.01 * r.random()]), unit(np.array([0, 0.1, 1.0]) + r.normal(0, 0.35, 3)), r.uniform(0.019, 0.026), WHITE)
        c, a, d = finish(t, s["tex"], window, SIZE // 2, SIZE // 2, 0.07)
        y, x = divmod(i, 2)
        put(color, data, x * SIZE // 2, y * SIZE // 2, c, a, d)
        info.append(float((a > 0.5).mean()))
        print(f"[plants] twig {s['name']}: {info[-1]:.2f} covered", flush=True)
    return color, data


def put(color, data, x, y, c, a, d):
    h, w = a.shape
    color[y:y + h, x:x + w] = np.dstack([linear_to_srgb(np.clip(c, 0, 1)), a])
    d = d.copy()
    d[..., :2] = d[..., :2] * 0.5 + 0.5
    data[y:y + h, x:x + w] = d


def mat():
    """Leaves strewn over a square that repeats, several deep."""
    r = rng("plants mat")
    tex, aspect = load_leaves([f"leafset018_{i}" for i in range(3)], (62, 84, 44), 0.6, 0.85)
    n = 5200
    p = np.stack([r.uniform(0, MAT, n), r.uniform(0, MAT, n), np.sort(r.uniform(0, 0.07, n))], 1)
    a = r.uniform(0, 2 * np.pi, n)
    d = np.stack([np.cos(a), np.sin(a), r.normal(0.1, 0.35, n)], 1)
    up = Z + r.normal(0, 0.45, (n, 3))
    size = r.uniform(0.032, 0.052, n)
    tone = tints(r, n, 0.2, 0.10, 0.04) * np.interp(p[:, 2], [0, 0.07], [0.55, 1.05])[:, None]
    k = r.integers(0, 3, n)
    t = Tris()
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            q = p + [ox * MAT, oy * MAT, 0]
            near = np.all((q[:, :2] > -0.08) & (q[:, :2] < MAT + 0.08), 1)
            if near.any():
                leaf_mesh(t, q[near], d[near], up[near], size[near], aspect[k[near]], 0.25, 0.3, k[near], tone[near])
    ground = np.array([[[-1, -1, -0.05], [3, -1, -0.05], [-1, 3, -0.05]]], float)
    t.add(ground, np.tile(Z, (1, 3, 1)), np.zeros((1, 3, 2)), -1, rgb(24, 28, 16)[None])
    c, a, dd = finish(t, tex, (0, 0, MAT, MAT), SIZE, SIZE, 0.045)
    dd[..., 3] = np.clip(dd[..., 3], 0, 0.5)
    color, data = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 4))
    put(color, data, 0, 0, c, np.ones_like(a), dd)
    return color, data


# ---------- single parts ----------
# name: x, y, width, height on sheet 1, for a sheet of 1024
PLACES = {
    "far_privet": (0, 0, 256, 256), "far_blossom": (256, 0, 256, 256), "far_laurel": (512, 0, 256, 256), "far_rose": (768, 0, 256, 256),
    "far_agapanthus": (0, 256, 256, 256), "far_grass": (256, 256, 256, 256), "far_paradise": (512, 256, 256, 256), "umbel": (768, 256, 256, 256),
    "paddle": (0, 512, 256, 512), "blade": (256, 512, 128, 256), "reed": (384, 512, 128, 256), "crane": (512, 512, 256, 256),
    "fan": (768, 512, 256, 256), "far_box": (256, 768, 256, 256), "far_ball": (512, 768, 256, 256), "far_fan": (768, 768, 256, 256),
}


def place(name):
    """In pixels."""
    return tuple(v * UNIT for v in PLACES[name])


def cell(name):
    x, y, w, h = place(name)
    return (x + 1.5) / SIZE, (y + 1.5) / SIZE, (w - 3) / SIZE, (h - 3) / SIZE


def parts(color, data):
    r = rng("plants parts")
    # Agapanthus head: an open ball of small trumpets on thin stalks, painted white; the game gives it its color
    t = Tris()
    n = 38
    i = np.arange(n) + 0.5
    ph, th = np.arccos(1 - 1.75 * i / n), np.pi * (1 + 5**0.5) * i
    axis = np.stack([np.sin(ph) * np.cos(th), np.cos(ph), np.sin(ph) * np.sin(th)], 1)
    mid = np.array([0, 0.055, 0])
    for a in axis[np.argsort(axis[:, 2])]:
        tip = mid + a * 0.064 * r.uniform(0.72, 1.12)
        stem_mesh(t, np.array([mid, (mid + tip) / 2, tip]), 0.0009, 0.0008, rgb(96, 120, 70))
        blossom(t, r, tip, a + r.normal(0, 0.35, 3), r.uniform(0.011, 0.016), WHITE * r.uniform(0.72, 1.0), 6)
    stem_mesh(t, np.array([[0, -0.03, 0], [0, 0.01, 0], [0, 0.055, 0]]), 0.004, 0.003, rgb(84, 112, 56))
    put(color, data, *place("umbel")[:2], *finish(t, [], (-0.085, -0.03, 0.085, 0.14), *place("umbel")[2:], 0.05))

    # Paddle leaf of the bird of paradise: ribs run from the middle outwards, a few tears at the edge
    t = Tris()
    L, W = 0.52, 0.17
    m = 74
    s = np.repeat(np.linspace(0.01, 0.985, m), 2)
    side = np.tile([1.0, -1.0], m)
    half = W / 2 * np.interp(s, [0, 0.06, 0.25, 0.5, 0.8, 1], [0.25, 0.62, 0.98, 1, 0.66, 0.08])
    tone = rgb(70, 98, 58) * tints(r, m, 0.05, 0.03, 0)[np.repeat(np.arange(m), 2)] * (1 + 0.05 * (np.repeat(np.arange(m), 2) % 2))[:, None]
    d = np.stack([side, np.full(2 * m, 0.42), np.zeros(2 * m)], 1)
    ribbon_mesh(t, np.stack([np.zeros(2 * m), s * L, np.zeros(2 * m)], 1), d, np.stack([-side * 0.35, np.zeros(2 * m), np.ones(2 * m)], 1), half * 1.09, 0.0125, 0, 0.12, tone, ((0, 1), (0.9, 1), (1, 0.7)))
    stem_mesh(t, np.array([[0, -0.02, 0.004], [0, L * 0.5, 0.004], [0, L * 0.97, 0.004]]), 0.005, 0.0015, rgb(130, 146, 84))
    put(color, data, *place("paddle")[:2], *finish(t, [], (-0.13, -0.01, 0.13, 0.51), *place("paddle")[2:], 0.05, 0.6))

    # Bird of paradise flower: green beak, orange sepals, a blue tongue
    t = Tris()
    beak = np.array([[0, 0, 0]]) + 0.0
    stem_mesh(t, np.array([[0, -0.02, 0], [0.0, 0.07, 0], [0.012, 0.10, 0]]), 0.007, 0.007, rgb(92, 122, 66))
    ribbon_mesh(t, beak + [0.0, 0.10, 0.004], np.array([[1.0, 0.22, 0]]), Z[None], 0.17, 0.034, 0.1, 0.4, rgb(112, 92, 74)[None], ((0, 0.8), (0.3, 1), (1, 0.02)))
    for ang, ln in ((74, 0.12), (52, 0.125), (96, 0.10), (36, 0.11), (62, 0.09)):
        ribbon_mesh(t, np.array([[0.022, 0.112, 0.008 + 0.001 * ang / 90]]), np.array([[np.cos(np.radians(ang)), np.sin(np.radians(ang)), 0.1]]), Z[None], ln, 0.030, 0.12, 0.5, rgb(236, 132, 24)[None], ((0, 0.4), (0.4, 1), (0.75, 0.7), (1, 0.03)))
    ribbon_mesh(t, np.array([[0.028, 0.112, 0.02]]), np.array([[0.8, 0.55, 0.1]]), Z[None], 0.09, 0.014, 0, 0.4, rgb(44, 52, 150)[None], ((0, 0.6), (0.7, 1), (1, 0.05)))
    put(color, data, *place("crane")[:2], *finish(t, [], (-0.05, -0.01, 0.20, 0.24), *place("crane")[2:], 0.03))

    # Fan leaf: stiff folded fingers around a point, grown together for the first half
    t = Tris()
    n = 34
    a = np.radians(np.linspace(-118, 118, n))
    ln = 0.485 * np.interp(np.abs(a), [0, 1.2, 2.06], [1.0, 0.97, 0.74]) * r.uniform(0.94, 1.03, n)
    d = np.stack([np.sin(a), np.cos(a), 0 * a], 1)
    face = np.stack([np.where(np.arange(n) % 2, 0.30, -0.30) * np.cos(a), np.where(np.arange(n) % 2, -0.30, 0.30) * np.sin(a), np.ones(n)], 1)
    tone = rgb(88, 114, 66) * tints(r, n, 0.10, 0.06, 0)
    ribbon_mesh(t, d * 0.004 + [0, 0, 0.004], d, face, ln, 0.0345, 0.0, 0.32, tone, ((0, 0.10), (0.46, 1), (0.72, 0.66), (1, 0.04)))
    ribbon_mesh(t, d * (ln * 0.86)[:, None] + [0, 0, 0.006], d, face, ln * 0.14, 0.0085, 0, 0.3, rgb(150, 132, 84) * np.ones((n, 1)), ((0, 0.6), (0.4, 0.8), (1, 0.05)))
    put(color, data, *place("fan")[:2], *finish(t, [], (-0.5, -0.22, 0.5, 0.78), *place("fan")[2:], 0.03, 0.55))

    # Strappy leaves: the mesh gives the outline, so these are opaque strips. blade = agapanthus, reed = grass
    for name, c, streaks in (("blade", (74, 104, 48), 0.05), ("reed", (112, 122, 66), 0.14)):
        x, y, w, h = place(name)
        u = np.linspace(-1, 1, w)[None, :]
        v = np.linspace(1, 0, h)[:, None]  # 1 = tip
        grain = np.cumsum(r.normal(0, 1, w))
        grain = grain - np.linspace(grain[0], grain[-1], w)
        lum = 1 + streaks * grain / max(1e-6, grain.std()) * 0.7 - 0.22 * np.exp(-(u / 0.10) ** 2) * 1 + 0.10 * np.abs(u)
        base = rgb(*c)[None, None] * (lum * np.interp(v, [0, 0.25, 0.85, 1], [1.35, 1, 0.95, 0.9]))[..., None]
        dry = smooth(0.90, 1.0, v)[..., None] * (0.7 if name == "reed" else 0.35)
        base = base * (1 - dry) + rgb(158, 130, 84) * dry
        nx = np.broadcast_to(-0.55 * np.sign(u) * (1 - np.abs(u)) ** 0.5 * np.exp(-(u / 0.5) ** 2), (h, w))
        d = np.dstack([nx, np.zeros((h, w)), np.broadcast_to(np.interp(v, [0, 0.2, 1], [0.45, 0.85, 1]), (h, w)), np.full((h, w), 0.55)])
        put(color, data, x, y, np.broadcast_to(base, (h, w, 3)), np.ones((h, w)), d)


def picture(arrays, sheets, kinds, height, half, through=0.6):
    """A whole plant from the side, 256 pixels. arrays: a mesh; sheets: small copies of the three sheets as linear color."""
    P, N, T, D = arrays["pos"], arrays["nrm"], arrays["tri"], arrays["data"]
    p = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)[T]
    n = np.stack([N[:, 0], N[:, 2], -N[:, 1]], 1)[T]
    uv = arrays["uv"][T].copy()
    kind = D[T[:, 0], 0]
    layer = np.where(kind < 0.25, 2, np.where(kind < 0.85, 1, 0))
    uv[layer == 0] += kinds["shift"]
    # leaves further in are darker: that is what the light data of the mesh says, and it must not go into the color twice
    uv = np.where((layer == 2)[:, None, None], uv - np.floor(uv.min(1, keepdims=True)), uv)
    uv[layer == 2] = np.clip(uv[layer == 2], 0, 1)
    uv[..., 1] = 1 - uv[..., 1]
    keep = ~((np.abs(kind - 0.62) < 0.04) & (not kinds.get("flowers", True)))
    tint = np.ones((len(T), 3)) * (0.86 + 0.28 * D[T[:, 0], 3:4])
    t = Tris()
    t.add(p[keep], n[keep], uv[keep], layer[keep], tint[keep])
    return finish(t, sheets, (-half, 0, half, height), 256 * UNIT, 256 * UNIT, 0.35, through)


def small(color):
    """A linear, half-size copy to paint the far pictures from."""
    lin = np.dstack([srgb_to_linear(color[..., :3]) * color[..., 3:], color[..., 3]])
    s = shrink(shrink(lin, 2), 2)
    s[..., :3] /= np.maximum(s[..., 3:], 1e-4)
    return s.astype(np.float32)


__all__ = ["twigs", "mat", "parts", "picture", "small", "cell", "place", "PLACES", "TWIG", "MAT", "SPECIES", "along", "rotate", "read_rgba", "draw"]
