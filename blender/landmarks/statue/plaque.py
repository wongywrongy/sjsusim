"""The round plaque on the lawn in front of the Olympic Black Power Statue: its own small model, so it stands on its own ground.

    node tools/blender.mjs blender/landmarks/statue/plaque.py       writes public/models/landmarks/statue_plaque.glb

build.py does not build this one. Frame: origin in the middle of the pad on the ground; readers stand at +Y and look toward the statue.
Sizes and layout were measured by hand from two photographs; the words are the ones on the real plaque.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))

import numpy as np  # noqa: E402

import bake  # noqa: E402
import glyphs as gl  # noqa: E402
import meshing  # noqa: E402
import podium  # noqa: E402
from bake import hexlin  # noqa: E402
from decor import mix, smooth  # noqa: E402
from mosaic import F32, wave  # noqa: E402
from paint import S_unit  # noqa: E402

PAD, PAD_TOP, SKIRT = 0.405, 0.055, 0.30
DRUM_R, DRUM_H = 0.300, 0.246
NECK_R = 0.232
DISC_R, DISC_T, DISC_Z, TILT = 0.315, 0.020, PAD_TOP + 0.44, math.radians(20.3)
SEG = 64

# text: (words, height of the line's middle, width, capital height), in disc radii
LINES = [
    ("At the México City 1968 Olympic Games,", 0.433, 1.088, 0.050),
    ("San José State University Student-Athletes", 0.357, 1.075, 0.050),
    ("Tommie Smith and John Carlos", 0.234, 1.114, 0.067),
    ("Stood for", 0.137, 0.221, 0.045),
    ("Justice, Dignity, Equality and Peace.", 0.044, 1.296, 0.067),
    ("Hereby the University and Associated Students", -0.143, 1.220, 0.052),
    ("Commemorate Their Legacy.", -0.219, 0.743, 0.052),
    ("October 16, 2005", -0.415, 0.511, 0.052),
]
# laurel, right half: (foot, tip) of each leaf in disc radii; the left half mirrors it
_px = lambda x, y: ((x - 401) / 358, (345 - y) / 342)
LEAVES = [(_px(*a), _px(*b)) for a, b in (
    ((585, 545), (627, 447)), ((585, 545), (702, 460)), ((640, 478), (655, 378)), ((640, 478), (718, 390)),
    ((667, 407), (662, 307)), ((667, 407), (727, 290)), ((695, 328), (652, 265)), ((695, 328), (712, 232)),
    ((684, 268), (633, 215)), ((684, 268), (690, 182)), ((664, 213), (598, 180)), ((664, 213), (640, 135)), ((632, 170), (598, 133)))]
STEM = [_px(*p) for p in ((627, 570), (560, 557), (500, 555), (440, 575), (390, 607), (343, 648))]
STEM_W = [0.004, 0.034, 0.040, 0.026, 0.016, 0.014]

EX = np.array([-1.0, 0, 0])                                   # to the reader's right
EY = np.array([0.0, -math.cos(TILT), math.sin(TILT)])         # up the text
EN = np.array([0.0, math.sin(TILT), math.cos(TILT)])


def lathe(profile, cap_top=True, n=SEG):
    """(r, z) from the bottom up -> closed side, optional flat top."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    V = np.concatenate([np.stack([r * np.cos(a), r * np.sin(a), np.full(n, z)], 1) for r, z in profile])
    T = []
    for k in range(len(profile) - 1):
        for i in range(n):
            j = (i + 1) % n
            T += [(k * n + i, k * n + j, (k + 1) * n + j), (k * n + i, (k + 1) * n + j, (k + 1) * n + i)]
    if cap_top:
        b = (len(profile) - 1) * n
        T += [(b, b + i, b + i + 1) for i in range(1, n - 1)]
    return V, np.array(T, np.int32)


def shapes():
    z0, z1 = PAD_TOP - 0.004, PAD_TOP + DRUM_H
    out = {"q_pad": podium.triangulate(*podium.frustum(PAD, -PAD, PAD, PAD, -PAD, PAD, -SKIRT, PAD_TOP, 0.008, bottom=False))}
    out["q_drum"] = lathe([(DRUM_R + 0.012, z0), (DRUM_R, z0 + 0.014), (DRUM_R, z1 - 0.008), (DRUM_R - 0.003, z1 - 0.002), (DRUM_R - 0.009, z1)])
    V, T = lathe([(NECK_R, z1 - 0.004), (NECK_R, z1 + 0.1)], cap_top=False)
    up = V[:, 2] > z1 + 0.05
    V[up, 2] = DISC_Z - 0.010 - V[up, 1] * math.tan(TILT)       # cut along the disc
    out["q_neck"] = (V, T)
    r, t = DISC_R, DISC_T
    V, T = lathe([(r - 0.004, -t), (r, -t + 0.004), (r, -0.004), (r - 0.004, 0.0)])
    under = np.array([(0, i + 1, i) for i in range(1, SEG - 1)], np.int32)
    V = np.array([0, 0, DISC_Z]) + V[:, :1] * -EX + V[:, 1:2] * -EY + V[:, 2:] * EN
    out["q_disc"] = (V, np.vstack([T, under]))
    return out


def leaf(a, b, foot, tip, fat=0.145):
    """Signed distance (about) to a pointed leaf."""
    f, t = np.array(foot), np.array(tip)
    L = np.hypot(*(t - f)); u = (t - f) / L
    s = ((a - F32(f[0])) * F32(u[0]) + (b - F32(f[1])) * F32(u[1])) / F32(L)
    w = (a - F32(f[0])) * F32(-u[1]) + (b - F32(f[1])) * F32(u[0])
    k = np.clip(s, 0, 1)
    half = fat * L * np.clip(np.sin(np.pi * k ** 0.80), 0, 1) ** 0.85
    return np.maximum(np.abs(w) - half.astype(F32), np.maximum(-s, s - 1) * F32(L))


def relief(a, b):
    """Signed distance in disc radii to everything that stands out: rim, laurel, letters."""
    d = np.maximum(0.962 - np.hypot(a, b), -1.0)
    m = np.abs(a)
    i = np.nonzero((m > 0.45) & (b > -0.65) & (b < 0.68))[0]
    if len(i):
        e = np.full(len(i), 9.0, F32)
        for f, t in LEAVES:
            e = np.minimum(e, leaf(m[i], b[i], f, t))
        d[i] = np.minimum(d[i], e)
    i = np.nonzero((b < -0.55) & (b > -0.95) & (m < 0.72))[0]
    if len(i):
        e = np.full(len(i), 9.0, F32)
        for s in (1, -1):
            x, y = a[i] * F32(s), b[i]
            for (p, q, w0, w1) in zip(STEM[:-1], STEM[1:], STEM_W[:-1], STEM_W[1:]):
                ex, ey = q[0] - p[0], q[1] - p[1]
                t = np.clip(((x - F32(p[0])) * F32(ex) + (y - F32(p[1])) * F32(ey)) / F32(ex * ex + ey * ey), 0, 1)
                e = np.minimum(e, np.hypot(x - F32(p[0]) - t * F32(ex), y - F32(p[1]) - t * F32(ey)) - (F32(w0) + t * F32(w1 - w0)))
        d[i] = np.minimum(d[i], e)
    for s, mid, wide, cap in LINES:
        i = np.nonzero((np.abs(b - mid) < cap * 1.1) & (m < wide / 2 + 0.05))[0]
        if len(i):
            sx = wide / gl.roman_width(s)                       # letters are fitted to the measured line width
            e = gl.roman(s, (a[i] + F32(wide / 2)) / F32(sx), (b[i] - F32(mid)) / F32(cap) + F32(0.42), 0.078)
            d[i] = np.minimum(d[i], e * F32(min(sx, cap)))
    return d


def shade(part, P, N):
    n = len(P)
    metal = np.zeros(n, F32)
    if part in ("q_pad", "q_drum"):
        c = hexlin("a9a69e")[None] * (1 + 0.07 * wave(P, 0.30, 41) + 0.06 * wave(P, 0.08, 42) + 0.04 * wave(P, 0.02, 43))[:, None]
        q = P * np.array([1, 1, 0.12], F32)
        run = np.clip(0.6 * wave(q, 0.05, 51) + 0.5 * wave(q, 0.02, 52), 0, 1) * (1 - np.clip(N[:, 2], 0, 1))
        blot = np.clip(0.3 + 0.7 * wave(P, 0.16, 55) + 0.4 * wave(P, 0.04, 56), 0, 1)
        damp = np.exp(-np.abs(np.hypot(P[:, 0], P[:, 1]) - F32(DRUM_R)) / F32(0.03)) * (P[:, 2] < PAD_TOP + 0.05)
        c = mix(c, hexlin("665f55")[None], np.clip(0.6 * run + 0.40 * blot + 0.35 * damp, 0, 0.8))
        nn = N + 0.07 * np.stack([wave(P, 0.02, 44), wave(P, 0.02, 45), wave(P, 0.02, 46)], 1) + 0.05 * np.stack([wave(P, 0.008, 63), wave(P, 0.008, 64), wave(P, 0.008, 65)], 1)
        return c.astype(F32), np.full(n, 0.84, F32), metal, S_unit(nn).astype(F32)
    field, worn = hexlin("45413e"), hexlin("b18f6b")
    c = field[None] * (1 + 0.14 * wave(P, 0.10, 71) + 0.10 * wave(P, 0.02, 72))[:, None]
    rough, nn = np.full(n, 0.52, F32), N.astype(F32).copy()
    metal[:] = 0.30
    if part == "q_disc":
        D = P - np.array([0, 0, DISC_Z], F32)
        i = np.nonzero(N @ EN.astype(F32) > 0.6)[0]
        a, b = (D[i] @ EX.astype(F32)) / F32(DISC_R), (D[i] @ EY.astype(F32)) / F32(DISC_R)
        d = relief(a, b)
        h = 0.0025
        up = lambda v: smooth(v, 0.0045)
        ga, gb = (up(relief(a + F32(h), b)) - up(relief(a - F32(h), b))) / F32(2 * h), (up(relief(a, b + F32(h))) - up(relief(a, b - F32(h)))) / F32(2 * h)
        slope = F32(0.0085)                                     # relief height in disc radii, about 2.7 mm
        nn[i] = S_unit(N[i] - slope * (ga[:, None] * EX.astype(F32) + gb[:, None] * EY.astype(F32)) + 0.05 * np.stack([wave(P[i], 0.006, 81), wave(P[i], 0.006, 82), wave(P[i], 0.006, 83)], 1))
        k = up(d)
        fade = np.clip(0.88 + 0.22 * wave(P[i], 0.05, 73), 0.55, 1)
        c[i] = mix(c[i], worn[None], k * fade)
        rough[i] = rough[i] - 0.14 * k
    return c.astype(F32), rough, metal, nn


def make(tex, size=1024):
    """Build the object with its material. Returns the Blender object."""
    six = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]
    m, names, first = meshing.Model(), [], []
    for name, (V, T) in shapes().items():
        N, _ = meshing.face_normals(V, T)
        dens = np.where(N @ EN > 0.98, 3.4, 0.7) if name == "q_disc" else np.full(len(T), 0.9 if name != "q_neck" else 0.5)
        m.add(name, V, T, meshing.charts(V, T, six, smooth=0, min_area=0.0), dens, 35)
        names.append(name); first += [len(names) - 1] * len(T)
    o = m.build("statue_plaque", size, margin_px=4)
    P3, N3, U3 = m.corners()
    at = bake.Atlas(P3, N3, U3, size, 3)
    own = np.array(first, np.int32)

    def look(tri, P, N):
        out = [np.empty((len(P), 3), F32), np.empty(len(P), F32), np.empty(len(P), F32), np.empty((len(P), 3), F32)]
        for i, name in enumerate(names):
            k = np.nonzero(own[tri] == i)[0]
            if len(k):
                for dst, src in zip(out, shade(name, P[k], N[k])):
                    dst[k] = src
        return out

    maps = at.run(look)
    assert all(np.isfinite(maps[k]).all() for k in ("color", "rough", "metal", "normal")), "bad values in the plaque's maps"
    o.data.materials.append(bake.material("statue_plaque", *bake.maps_to_images(maps, "statue_plaque", tex, (size, size, size // 4))))
    o.data.materials[0].use_backface_culling = True
    meshing.lightmap_uv([o])
    print("[plaque] %d triangles, atlas %.0f%% full, %d overlapping texels" % (len(own), at.coverage() * 100, at.overlap), flush=True)
    return o


def export(o, quality=93):
    from lib import gltf, paths
    path = os.path.join(paths.MODELS_LANDMARKS, "statue_plaque.glb")
    gltf.export_glb(path, [o], compression="meshopt", image_format="WEBP", image_quality=quality)
    rep = gltf.inspect(path)
    print(gltf.summary(rep)); print("[plaque] bounding box matches within %.4f m" % gltf.check_bbox(rep, gltf.expected_game_bbox([o])))


if __name__ == "__main__":
    from lib import scene
    scene.reset()
    export(make(os.path.join(HERE, "textures")))
