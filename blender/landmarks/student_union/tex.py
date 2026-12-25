"""Procedural textures for the Student Union, made with numpy from a fixed seed. Nothing comes from photographs.

make_all(folder) writes PNG files and returns {name: path}. All tiles repeat in both directions except the screen atlas,
whose cells are addressed one by one.
"""
import os

import numpy as np


# ---------------------------------------------------------------------------------------------------- periodic noise
def noise(h, w, rng, scale, aniso=1.0):
    """Tileable smooth noise, mean 0, standard deviation 1. scale = feature size in pixels, aniso > 1 stretches along y."""
    spec = np.fft.rfft2(rng.standard_normal((h, w)))
    fy = np.fft.fftfreq(h)[:, None] * scale * aniso
    fx = np.fft.rfftfreq(w)[None, :] * scale
    out = np.fft.irfft2(spec * np.exp(-2.0 * (fx * fx + fy * fy)), s=(h, w))
    out -= out.mean()
    return out / (out.std() + 1e-12)


def fractal(h, w, rng, scale, octaves=4, gain=0.55, aniso=1.0):
    out = np.zeros((h, w))
    a = 1.0
    for _ in range(octaves):
        out += a * noise(h, w, rng, scale, aniso)
        scale *= 0.5
        a *= gain
    return out / out.std()


def normal_from_height(hm, strength):
    """Tangent-space normal map (OpenGL, +Y up the image) from a tileable height map in pixels."""
    dx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) * 0.5 * strength
    dy = (np.roll(hm, -1, 0) - np.roll(hm, 1, 0)) * 0.5 * strength   # row index grows downward
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def srgb(hexa):
    return np.array([int(hexa[i:i + 2], 16) / 255.0 for i in (1, 3, 5)])


def tint(base, val):
    """base sRGB color times a brightness field."""
    return np.clip(base[None, None, :] * val[..., None], 0.0, 1.0)


# ------------------------------------------------------------------------------------------------------------- tiles
def panel(rng, n=1024, cells=4):
    """cells x cells flat metal panels with thin open joints. One cell = one panel."""
    c = n // cells
    val = 1.0 + 0.006 * fractal(n, n, rng, 180, 3) + 0.0035 * noise(n, n, rng, 2.0)
    hm = np.zeros((n, n))
    pillow = noise(n, n, rng, 90)
    yy, xx = np.mgrid[0:n, 0:n]
    ex = np.minimum(xx % c, c - 1 - xx % c)
    ey = np.minimum(yy % c, c - 1 - yy % c)
    e = np.minimum(ex, ey).astype(float)
    tone = rng.uniform(0.982, 1.012, (cells, cells))
    val *= tone[yy // c, xx // c]
    joint = np.clip(1.0 - (e - 0.6) / 1.2, 0.0, 1.0)          # about 2 pixels on each side of the line
    halo = np.exp(-e / 5.0) * 0.05
    val = val * (1.0 - halo) * (1.0 - 0.66 * joint)
    hm += -2.6 * np.exp(-e / 1.6) + 0.55 * pillow * np.clip(e / 30.0, 0, 1)
    return tint(srgb("#e9ebeb"), val), normal_from_height(hm, 0.55)


def screen_atlas(rng, w=1024, h=1024, cols=4, rows=4, nx=13, ny=12):
    """16 perforated panels, 13 x 12 round holes each, sizes following pixelated clouds. Alpha 0 in the holes.

    Rows 0 and 1 of cells are drawn for panels 1.50 x 1.125 m (west wing), rows 2 and 3 for 1.167 x 1.125 m (tower and
    east wing), so the holes are round on both.
    """
    cw, ch = w // cols, h // rows
    alpha = np.ones((h, w))
    ss = 3
    for r in range(rows):
        pw = 1.50 if r < rows // 2 else 1.167
        ph = 1.125
        for c in range(cols):
            f = noise(ny * 4, nx * 4, rng, 4.4)[ny:2 * ny, nx:2 * nx]
            g = noise(ny * 4, nx * 4, rng, 2.2)[ny:2 * ny, nx:2 * nx]
            m = f + 0.62 * g + rng.normal(0.42, 0.20)
            t = np.clip((m + 0.75) / 1.55, 0.0, 1.0)
            t = np.round(t * 6) / 6                            # the sizes come in steps
            px, py = pw / (nx + 0.75), ph / (ny + 0.75)        # hole pitch in metres, with a solid rim
            rad = min(px, py) * (0.10 + 0.365 * t)
            rad = np.where((t < 0.09) & (rng.random((ny, nx)) < 0.55), 0.0, rad)
            yy, xx = np.mgrid[0:ch * ss, 0:cw * ss]
            X = (xx + 0.5) / (cw * ss) * pw
            Y = (yy + 0.5) / (ch * ss) * ph
            i = np.clip(np.floor((X - 0.375 * px) / px), 0, nx - 1).astype(int)
            j = np.clip(np.floor((Y - 0.375 * py) / py), 0, ny - 1).astype(int)
            dx = X - (0.375 + i + 0.5) * px
            dy = Y - (0.375 + j + 0.5) * py
            hole = (dx * dx + dy * dy) < rad[j, i] ** 2
            cov = 1.0 - hole.reshape(ch, ss, cw, ss).mean((1, 3))
            alpha[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cov
    yy, xx = np.mgrid[0:h, 0:w]
    ex = np.minimum(xx % cw, cw - 1 - xx % cw)
    ey = np.minimum(yy % ch, ch - 1 - yy % ch)
    e = np.minimum(ex, ey).astype(float)
    joint = np.clip(1.0 - (e - 0.5) / 1.0, 0.0, 1.0)
    val = (1.0 + 0.008 * fractal(h, w, rng, 120, 3)) * (1.0 - 0.62 * joint)
    rgb = tint(srgb("#d6d8d8"), val)
    dark = srgb("#39413f")
    k = np.clip(alpha * 1.6 - 0.6, 0.0, 1.0)[..., None]        # the rim of a hole is shaded, its middle dark
    rgb = rgb * k + dark[None, None, :] * (1.0 - k)
    return np.dstack([rgb, np.clip(alpha, 0.0, 1.0)])


def concrete_board(rng, n=1024, tile=4.0):
    """1969 board-formed concrete: boards stand upright (they run along +V), weathered warm grey."""
    px = n / tile
    edges = [0]
    while edges[-1] < n - 0.09 * px:
        edges.append(edges[-1] + int(rng.uniform(0.085, 0.165) * px))
    edges[-1] = n
    val = np.ones((n, n))
    hm = np.zeros((n, n))
    grain = noise(n, n, rng, 1.6, aniso=22.0)
    grain2 = noise(n, n, rng, 4.0, aniso=14.0)
    xx = np.arange(n)
    for a, b in zip(edges[:-1], edges[1:]):
        val[:, a:b] *= rng.uniform(0.972, 1.022)
        hm[:, a:b] += rng.uniform(-0.8, 0.8)
        cut = int(rng.integers(0, n))                          # boards end somewhere
        val[cut:cut + 2, a:b] *= 0.93
        hm[cut:cut + 2, a:b] -= 0.8
        d = np.minimum(np.abs(xx - a), np.abs(xx - b))
        line = np.exp(-(d / 1.3) ** 2)
        val *= 1.0 - 0.060 * line[None, :]
        hm -= 1.3 * line[None, :]
    val *= 1.0 + 0.010 * grain + 0.008 * grain2 + 0.012 * noise(n, n, rng, 2.2)
    stain = fractal(n, n, rng, 210, 4, aniso=1.6)
    val *= 1.0 + 0.040 * stain
    pores = noise(n, n, rng, 1.1)
    p = np.clip((pores - 2.55) / 0.8, 0, 1)
    val *= 1.0 - 0.35 * p
    hm -= 1.6 * p
    hm += 0.22 * grain + 0.16 * grain2
    warm = noise(n, n, rng, 150)
    col = tint(srgb("#a39e94"), val)
    col[..., 2] *= 1.0 - 0.012 * warm
    col[..., 0] *= 1.0 + 0.008 * warm
    return np.clip(col, 0, 1), normal_from_height(hm, 0.62)


def concrete_smooth(rng, n=1024):
    """New smooth concrete: mottled, fine pores. Also used, scaled up, for the roofs."""
    m = fractal(n, n, rng, 190, 5, gain=0.6)
    f = noise(n, n, rng, 1.3)
    val = 1.0 + 0.030 * m + 0.010 * f
    p = np.clip((noise(n, n, rng, 1.4) - 2.7) / 0.8, 0, 1)
    val *= 1.0 - 0.28 * p
    hm = 0.35 * f - 1.2 * p + 0.5 * noise(n, n, rng, 30)
    return tint(srgb("#b8b5ad"), val), normal_from_height(hm, 0.5)


def halve(a):
    h, w = a.shape[0] // 2, a.shape[1] // 2
    return a.reshape(h, 2, w, 2, -1).mean((1, 3))


def palette(flat, cells):
    """Colour + alpha, and roughness (G) + metallic (B), one 8 x 8 pixel cell per name in `flat`."""
    px = 8
    base = np.ones((cells * px, cells * px, 4))
    orm = np.ones((cells * px, cells * px, 3))
    for i, (hexa, rough, metal, alpha) in enumerate(flat.values()):
        r, c = i // cells * px, i % cells * px
        base[r:r + px, c:c + px, :3] = srgb(hexa)
        base[r:r + px, c:c + px, 3] = alpha
        orm[r:r + px, c:c + px] = (1.0, rough, metal)
    return base, orm


# ----------------------------------------------------------------------------------------------------------- writing
def _save(name, arr, folder, data=False):
    import bpy
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[..., :arr.shape[2]] = arr
    path = os.path.join(folder, name + ".png")
    im = bpy.data.images.new("tmp_" + name, w, h, alpha=arr.shape[2] == 4, float_buffer=False)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    im.alpha_mode = "CHANNEL_PACKED" if arr.shape[2] == 4 else "NONE"
    q = np.round(rgba[::-1] * 255.0) / 255.0                  # Blender stores rows from the bottom
    im.pixels.foreach_set(q.astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return path


def make_all(folder, seed, flat, cells):
    os.makedirs(folder, exist_ok=True)
    out = {}

    def put(name, arr, data=False):
        out[name] = _save(name, arr, folder, data)

    b, n = panel(np.random.default_rng([seed, 1]))
    put("su_panel_base", b)
    put("su_panel_normal", halve(n), True)
    put("su_screen_base", screen_atlas(np.random.default_rng([seed, 2])))
    b, n = concrete_board(np.random.default_rng([seed, 3]))
    b2, n2 = concrete_smooth(np.random.default_rng([seed, 4]))
    put("su_concrete_base", np.vstack([b, b2]))                 # board-formed on top, smooth below
    n = np.vstack([n, n2])
    put("su_concrete_normal", n.reshape(n.shape[0] // 2, 2, n.shape[1], 3).mean(1), True)    # half height is enough
    b, n = palette(flat, cells)
    put("su_palette_base", b)
    put("su_palette_orm", n, True)
    return out
