"""Paints every texture of the model with numpy. No photo or downloaded image goes in; all of it is seeded noise and
simple shapes, laid out to match measurements in params.py. build.py runs this first, so one command makes everything.

Files (in textures/, all regenerated):
  concrete_color.png  2048   the atlas described in kit.py: one full formwork lift, a tie-free strip, a stained top band
  concrete_normal.png 1024   tie holes, panel seams, pits
  tile_color.png      1024   16 rolls x 16 courses; courses 0-7 plain clay, 8-15 the paler replacement tiles
  tile_normal.png      512   the lips of the courses (the rolls are modeled)
  trim_color.png      1024   the sheet described in kit.py: swatches, zinc, collector panels, painted reflections
  trim_orm.png         512   roughness (G) and metalness (B)
  *_s.png                    small versions for the far model, with the tile rolls painted in

The mirror glass and dark windows carry a painted reflection. The game has no environment map, so a real mirror would
render black. The south glass leans forward by 29 degrees, so anyone on the ground always sees the plaza in it, never the
sky. That is why a fixed picture holds up while the visitor walks.
"""
import os

import numpy as np

import params as P
from kit import ATLAS_W, PLAIN, SMOOTH, TRIM, WEATHER, lin

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
F32 = np.float32


# ------------------------------------------------------------------------------------------------- helpers
def lattice(w, h, nx, ny, seed):
    """Periodic value noise in -1..1 with nx by ny cells over a w by h image (row 0 = bottom)."""
    nx, ny = max(1, int(nx)), max(1, int(ny))
    g = (np.random.default_rng(seed).random((ny, nx)) * 2.0 - 1.0).astype(F32)

    def axis(m, n):
        t = (np.arange(m) + 0.5) / m * n
        i = np.floor(t).astype(int)
        f = t - i
        return i % n, (i + 1) % n, (f * f * f * (f * (f * 6 - 15) + 10)).astype(F32)

    x0, x1, fx = axis(w, nx)
    y0, y1, fy = axis(h, ny)
    a = g[:, x0] * (1 - fx) + g[:, x1] * fx
    return a[y0] * (1 - fy)[:, None] + a[y1] * fy[:, None]


def fbm(w, h, nx, ny, seed, octaves=4, gain=0.5):
    out, amp, tot = np.zeros((h, w), F32), 1.0, 0.0
    for o in range(octaves):
        out += amp * lattice(w, h, nx * 2 ** o, ny * 2 ** o, seed * 101 + o)
        tot += amp
        amp *= gain
    return out / tot


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def to_srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)


def half(img):
    """Average 2 x 2 pixels."""
    return (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2]) / 4.0


def save(name, img):
    """img: h x w x 3 (or h x w), 0..1, row 0 at the bottom, already in the file's encoding."""
    import bpy
    if img.ndim == 2:
        img = np.repeat(img[:, :, None], 3, axis=2)
    h, w, _ = img.shape
    px = np.ones((h, w, 4), F32)
    px[:, :, :3] = np.round(np.clip(img, 0, 1) * 255.0) / 255.0
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, name)
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if "color" in name else "Non-Color"
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return path


def normal_from(height, dx, dy, k=1.0):
    """Tangent-space normal map from a height field in meters (periodic in x). dx, dy: meters per pixel."""
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * dx) * k
    gy = np.gradient(height, axis=0) / dy * k
    n = np.stack([-gx, -gy, np.ones_like(height)], 2)
    n /= np.sqrt((n * n).sum(2, keepdims=True))
    return n * 0.5 + 0.5


# ------------------------------------------------------------------------------------------------- concrete
def stamp(k, ht, cx, cy, r, dark, depth, ay=1.0):
    """Round hole: dark inside, a paler lower lip where light catches it."""
    h, w = k.shape
    m = int(r * 3 + 3)
    ys = np.arange(max(0, int(cy) - m), min(h, int(cy) + m + 1))
    xs = np.arange(int(cx) - m, int(cx) + m + 1)
    dy, dx = np.meshgrid((ys - cy) * ay, xs - cx, indexing="ij")
    d = np.sqrt(dx * dx + dy * dy)
    ins = 1.0 - smooth(r - 0.9, r + 0.7, d)
    lip = np.exp(-((d - r - 0.6) / 1.1) ** 2) * np.clip(-dy / max(r, 1), 0, 1)
    halo = np.exp(-(d / (r * 1.9)) ** 2)
    ix = np.ix_(ys, xs % w)
    shade = dark + (1 - dark) * 0.35 * np.clip(-dy / max(r, 1), 0, 1)
    k[ix] = k[ix] * (1 - 0.07 * halo) * (1 - ins * (1 - shade)) + 0.05 * lip
    ht[ix] -= depth * ins


def formwork(w, h, height, seed, ties=(), seams=True, sheet_rows=()):
    """One piece of board-marked wall: brightness k, warmth t and relief in meters. ties: heights of the tie rows."""
    rng = np.random.default_rng(seed)
    sx, sy = w / ATLAS_W, h / height
    k = np.ones((h, w), F32)
    k += 0.115 * fbm(w, h, 5, max(2, height * 0.9), seed + 1)                  # blotches
    k += 0.125 * fbm(w, h, 2, max(2, height * 2.6), seed + 2, 4, 0.6)          # layers of the pour, wide and low
    k += 0.085 * fbm(w, h, 20, max(2, height * 4), seed + 3)
    k += 0.034 * fbm(w, h, 150, max(2, height * 1.2), seed + 4, 2)             # faint upright grain of the plywood
    k += 0.050 * fbm(w, h, 260, max(2, height * 34), seed + 5, 2)
    k += 0.050 * (rng.random((h, w)) - 0.5) * smooth(-0.6, 0.6, fbm(w, h, 40, max(2, height * 6), seed + 13))    # sand
    bloom = smooth(0.18, 0.55, fbm(w, h, 9, max(2, height * 1.6), seed + 6))   # pale lime bloom
    k += 0.060 * bloom
    gray = smooth(0.05, 0.5, fbm(w, h, 4, max(2, height * 1.1), seed + 7))     # cooler gray areas
    k -= 0.085 * gray
    warm = 0.5 + 0.5 * fbm(w, h, 6, max(2, height * 1.4), seed + 8) - 0.55 * gray
    ht = 0.0011 * fbm(w, h, 12, max(2, height * 2.0), seed + 9) + 0.00022 * fbm(w, h, 330, max(2, height * 45), seed + 10, 2)
    yy, xx = (np.arange(h) + 0.5) / sy, (np.arange(w) + 0.5) / sx
    if seams:
        rows = [0.0] + sorted(sheet_rows) + [height]
        for i in range(6):                                                    # 4 ft sheets: own tone, a thin seam between
            for j in range(len(rows) - 1):
                a, b = int(i * w / 6), int((i + 1) * w / 6)
                c, d = int(rows[j] * sy), int(rows[j + 1] * sy)
                k[c:d, a:b] *= 1.0 + 0.030 * (rng.random() - 0.5) * 2
        wob = 0.5 + 0.9 * fbm(1, h, 1, height * 2.2, seed + 11)[:, 0]
        for i in range(6):
            x0 = i * w / 6.0
            d = (np.arange(w) - x0 + w / 2) % w - w / 2
            line = np.exp(-(d / 1.15) ** 2)[None, :] * np.clip(np.roll(wob, i * 211), 0.05, 1)[:, None]
            fin = np.exp(-((d - 3.2) / 1.5) ** 2)[None, :] * np.clip(np.roll(wob, i * 97 + 400), 0, 1)[:, None]
            k *= 1.0 - 0.17 * line
            k += 0.045 * fin
            ht += 0.0011 * fin - 0.0009 * line
        for y0 in sheet_rows:
            d = np.arange(h) - y0 * sy
            line = np.exp(-(d / 1.1) ** 2)[:, None] * np.clip(0.35 + fbm(w, 1, 9, 1, seed + 12)[0], 0, 1)[None, :]
            k *= 1.0 - 0.10 * line
            ht -= 0.0007 * line
    n = int(20 * ATLAS_W * height)                                            # pits
    for _ in range(n):
        r = 0.7 + 1.3 * rng.random() ** 2.2
        stamp(k, ht, rng.random() * w, rng.random() * h, r, 0.60 + 0.25 * rng.random(), 0.0012, sx / sy)
    for i in range(8):                                                        # tie holes, some of them patched flush
        for y0 in ties:
            cx, cy = (i + 0.5) * w / 8 + 2.2 * (rng.random() - 0.5), y0 * sy + 2.0 * (rng.random() - 0.5)
            q, streak, run = rng.random(), rng.random(), rng.random()
            if q < 0.70:
                stamp(k, ht, cx, cy, 3.7, 0.36, 0.0075, sx / sy)
            else:
                stamp(k, ht, cx, cy, 4.4, 0.80, 0.0009, sx / sy)
            if streak < 0.45:                                                 # water mark below the hole
                L = (0.10 + 0.55 * run) * sy
                y1 = int(cy)
                y0p = max(0, int(cy - L))
                xs = np.arange(int(cx) - 9, int(cx) + 10)
                prof = np.exp(-((xs - cx) / 3.6) ** 2)
                fade = (np.arange(y0p, y1) - (cy - L)) / L
                k[np.ix_(np.arange(y0p, y1), xs % w)] *= 1.0 - 0.10 * np.clip(fade, 0, 1)[:, None] * prof[None, :]
    return k, warm, ht, xx, yy


def drips(w, h, sy, depth_top, seed, amount, reach):
    """Grime running down from an edge `depth_top` meters below the top of the piece: 0..1, strongest at the edge."""
    d = (h - 0.5 - np.arange(h)) / sy - depth_top                              # meters below the edge
    broad = 0.5 + 0.5 * fbm(w, 1, 7, 1, seed, 3)[0]
    fine = 0.5 + 0.5 * fbm(w, 1, 70, 1, seed + 1, 3, 0.7)[0]
    run = np.clip(0.55 * broad + 0.75 * fine - 0.30, 0.0, 1.0)
    L = reach * (0.10 + 1.25 * run ** 2.2)
    a = np.clip(0.25 + 1.1 * run, 0, 1)
    dd = np.maximum(d, 0.0)[:, None]
    s = a[None, :] * np.exp(-(dd / L[None, :]) ** 1.25)
    s *= 1.0 + 0.30 * fbm(w, h, 60, max(2, h / sy * 3), seed + 2, 3)
    s[d < 0] = 0.0
    return np.clip(s * amount, 0.0, 1.0)


def concrete():
    N = 2048
    img, relief = np.zeros((N, N, 3), F32), np.zeros((N, N), F32)
    base = np.array(lin("#cfcbbb"), F32)
    grime = np.array(lin("#57564c"), F32) / base                               # what the darkest runs turn into

    def put(y0, k, warm, ht, dirt=None):
        h = k.shape[0]
        tint = np.stack([1 + 0.012 * warm, np.ones_like(warm), 1 - 0.040 * warm], 2)
        c = base[None, None, :] * k[:, :, None] * tint
        if dirt is not None:
            c = c * (1 - dirt[:, :, None]) + c * grime[None, None, :] * dirt[:, :, None]
        img[y0:y0 + h] = c
        relief[y0:y0 + h] = ht

    # one lift, 4.10 m. Its upper edge is the upper reveal, the lower reveal runs 0.60 m below it.
    h = int(round(PLAIN[1] * N))
    ties = [P.LIFT - t for t in P.TIE_ROWS]
    k, warm, ht, _, _ = formwork(N, h, P.LIFT, 11, ties, True, (P.LIFT - 0.60 - 2.44,))
    sy = h / P.LIFT
    d = 0.30 * drips(N, h, sy, 0.0, 21, 0.8, 0.30) + 0.36 * drips(N, h, sy, 0.60, 22, 0.8, 0.55)
    lime = drips(N, h, sy, 0.60, 23, 1.0, 0.75) * smooth(0.55, 0.85, 0.5 + 0.5 * fbm(N, 1, 24, 1, 24)[0])[None, :]
    k = k + 0.13 * lime
    # the two reveals: 45 mm wide, 28 mm deep, shadow under the upper lip, worn light edge below, dirt around them
    yy = (np.arange(h) + 0.5) / sy
    for top in (P.LIFT, P.LIFT - 0.60 + P.REVEAL_H / 2):
        q = (top - yy) / P.REVEAL_H                                            # 0 at the upper lip, 1 at the lower one
        ins = smooth(-0.06, 0.04, q) * smooth(1.06, 0.94, q)
        shade = np.interp(q, [0.0, 0.30, 0.80, 1.0], [0.20, 0.26, 0.42, 0.62])
        dirt = 0.17 * np.exp(-((q - 0.5) / 2.0) ** 2)
        lipl = 0.07 * np.exp(-((q - 1.22) / 0.16) ** 2)
        wear = 1.0 + 0.10 * fbm(N, h, 90, 60, 26, 2)
        k = k * (1 - dirt)[:, None]
        k = k * (1 - ins * (1 - shade))[:, None] * np.where(ins[:, None] > 0.5, wear, 1.0) + lipl[:, None]
        ht = ht * (1 - ins)[:, None] - (P.REVEAL_D * 0.5 * ins)[:, None]
    put(0, k, warm, ht, np.clip(d, 0, 0.5))
    img[h:h + 5] = img[h - 1]
    # the strip for beams, columns, sills and soffits
    y0, y1 = int(round(SMOOTH[0] * N)), int(round(SMOOTH[1] * N))
    k, warm, ht, _, _ = formwork(N, y1 - y0, SMOOTH[2], 31, (), False)
    put(y0, k, warm, ht)
    img[y0 - 5:y0] = img[y0]
    img[y1:y1 + 5] = img[y1 - 1]
    # the band under a parapet top: tie rows continue the grid of the lift below it
    y0 = int(round(WEATHER[0] * N))
    h = N - y0
    ties = [WEATHER[2] - (0.126 + P.TIE_V * i) for i in range(9)]
    k, warm, ht, _, yy = formwork(N, h, WEATHER[2], 41, ties, True, (1.40,))
    sy = h / WEATHER[2]
    soft = 0.34 * np.exp(-(WEATHER[2] - yy) / 0.33)[:, None] * (0.75 + 0.5 * fbm(N, h, 6, 5, 44))
    d = np.clip(soft + 0.95 * drips(N, h, sy, 0.0, 42, 0.95, 0.75) + 0.30 * drips(N, h, sy, 0.0, 43, 0.9, 2.0), 0, 0.93)
    put(y0, k, warm, ht, d)
    img[y0 - 5:y0] = img[y0]

    save("concrete_color.png", to_srgb(img))
    save("concrete_color_s.png", to_srgb(half(img)))
    dx, dy = ATLAS_W / N, P.LIFT / (PLAIN[1] * N)
    save("concrete_normal.png", np.clip(normal_from(half(relief), dx * 2, dy * 2), 0, 1))


# ------------------------------------------------------------------------------------------------- clay tile
def tile():
    N, T = 1024, 16
    c = N // T
    rng = np.random.default_rng(77)
    xl = np.tile((np.arange(c) + 0.5) / c, T)[None, :]
    yl = np.tile((np.arange(c) + 0.5) / c, T)[:, None]
    roll = np.interp(xl[0], [0.0, 0.27, 0.40, 0.635, 0.87, 1.0], [0.0, 0.0, 0.66, 1.0, 0.66, 0.0])[None, :]
    ci = np.repeat(np.arange(T), c)

    def per_tile(a):
        return a[ci][:, ci]

    tone = per_tile(1.0 + 0.16 * (rng.random((T, T)) - 0.5) - 0.17 * (rng.random((T, T)) < 0.10))
    red = per_tile(rng.random((T, T)) - 0.5)
    pale = np.zeros((T, T))
    pale[:8] = (rng.random((8, T)) < 0.05) * 0.55
    pale[8:] = np.where(rng.random((8, T)) < 0.72, 0.60 + 0.40 * rng.random((8, T)), 0.12)
    pale = per_tile(pale) * (0.35 + 0.65 * roll) * np.clip(0.80 + 0.5 * fbm(N, N, 40, 40, 5, 3), 0, 1)
    clay, white = np.array(lin("#c18463"), F32), np.array(lin("#d8b9a4"), F32)
    img = clay[None, None, :] * (1 - pale[:, :, None]) + white[None, None, :] * pale[:, :, None]
    k = tone * (1 + 0.07 * fbm(N, N, 20, 20, 6, 4) + 0.05 * fbm(N, N, 200, 200, 7, 2))
    k = k * (1 - 0.16 * smooth(0.25, 0.6, fbm(N, N, 6, 10, 8, 3)))                                 # soot and lichen
    k = k * (0.70 + 0.30 * np.sqrt(np.maximum(roll, 0)))                                           # dust in the pans
    k = k * (1 - 0.66 * smooth(0.875, 0.985, yl)) * (1 + 0.10 * np.exp(-(yl / 0.045) ** 2))        # shadow under each lip
    img = img * k[:, :, None] * np.stack([1 + 0.03 * red, 1 - 0.03 * red, 1 - 0.09 * red], 2)
    save("tile_color.png", to_srgb(img))
    side = np.where(xl < 0.635, 1.0, 0.86)                                                         # far model: rolls painted
    far = img * ((0.60 + 0.42 * np.sqrt(np.maximum(roll, 0))) * side)[:, :, None]
    save("tile_color_s.png", to_srgb(half(far)))
    save("tile_flat_color.png", to_srgb(far))                                                      # the high roofs: rolls in the normal map
    M = N // 2
    y2 = np.tile((np.arange(c // 2) + 0.5) / (c // 2), T)[:, None]
    ht = np.repeat(0.016 * (1 - y2), M, 1) + 0.0012 * fbm(M, M, 60, 60, 9, 3)
    ht = (np.roll(ht, 1, 0) + 2 * ht + np.roll(ht, -1, 0)) / 4
    save("tile_normal.png", normal_from(ht, T * P.TILE_W / M, T * P.TILE_L / M))
    x2 = np.tile((np.arange(c // 2) + 0.5) / (c // 2), T)
    ht = ht + np.interp(x2, [0.0, 0.27, 0.40, 0.52, 0.635, 0.75, 0.87, 1.0], [0.0, 0.0, 0.046, 0.064, 0.070, 0.064, 0.046, 0.0])[None, :]
    save("tile_flat_normal.png", normal_from(ht, T * P.TILE_W / M, T * P.TILE_L / M))


# ------------------------------------------------------------------------------------------------- trim sheet
def reflection(kind, w, h):
    """What the leaning glass shows an eye at ground level: it looks 35 to 55 degrees down, onto the plaza 5 to 20 m in
    front of the building. The 1984 cover photo and the lawn photo show the same mix: tree canopies seen from above,
    a long planting bed, pale paving between them. (From a drone the third floor shows the entrance roof instead.)
    kind 0: planting bed and trees, 1: mostly paving, 2: dark canopy. One picture spans about 20 m of glass."""
    X, Y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    s = 700 + 40 * kind
    pave_hi, pave_lo = np.array(lin("#bdbfb0"), F32), np.array(lin("#979b86"), F32)
    t = smooth(-0.1, 1.1, Y + 0.45 * fbm(w, h, 7, 2, s))
    img = pave_lo * (1 - t)[:, :, None] + pave_hi * t[:, :, None]
    img *= (1 + 0.09 * fbm(w, h, 24, 4, s + 1) + 0.04 * fbm(w, h, 260, 30, s + 2, 2))[:, :, None]
    q = ((X * 9 + Y * 0.35 + 0.06 * fbm(w, h, 5, 2, s + 3)) % 1.0)                                  # paving joints
    img *= (1 - 0.13 * np.exp(-(np.minimum(q, 1 - q) / 0.010) ** 2))[:, :, None]
    shade = smooth(0.05, 0.35, fbm(w, h, 11, 2, s + 4, 3))                                          # tree shade on the paving
    img *= (1 - 0.55 * shade)[:, :, None]
    leaf = fbm(w, h, 150, 14, s + 5, 4, 0.75)
    lump = fbm(w, h, 34, 5, s + 6, 3, 0.6)
    mass = fbm(w, h, 6, 1, s + 7, 3, 0.55)                                                          # where the canopies are
    cover = [0.02, -0.27, 0.20][kind]
    m = smooth(-0.05, 0.05, mass + cover + 0.24 * lump + 0.20 * leaf)
    if kind == 0:                                                                                  # the bed runs along the glass
        mid = 0.46 + 0.16 * fbm(w, 1, 4, 1, s + 8, 2)[0][None, :]
        bed = smooth(0.25, 0.17, np.abs(Y - mid) + 0.10 * lump + 0.05 * leaf)
        m = np.maximum(m, bed * smooth(-0.35, -0.10, fbm(w, 1, 5, 1, s + 9, 2)[0])[None, :])
    lit = smooth(-0.15, 0.75, fbm(w, h, 60, 9, s + 10, 4, 0.7) + 0.35 * lump)
    dark, mid_g, gold = np.array(lin("#1d231a"), F32), np.array(lin("#48542f"), F32), np.array(lin("#8c8a4a"), F32)
    g = dark * (1 - lit)[:, :, None] + mid_g * lit[:, :, None]
    spark = (smooth(0.35, 0.8, leaf + 0.4 * lit) * [0.55, 0.45, 0.35][kind])[:, :, None]
    g = g * (1 - spark) + gold * spark
    return img * (1 - 0.97 * m)[:, :, None] + g * (0.97 * m)[:, :, None]


def trim():
    N = 1024
    img, orm = np.ones((N, N, 3), F32), np.ones((N, N, 3), F32)
    rough = dict(paint=0.55, satin=0.42, darkglass=0.09, matte=1.0, metal=0.42, collector=0.38, mirror0=0.08, mirror1=0.08, mirror2=0.08)
    orm[:, :, 2] = 0.0
    for name, (x0, y0, x1, y1) in TRIM.items():
        w, h = x1 - x0, y1 - y0
        orm[y0:y1, x0:x1, 1] = rough[name]
        if name == "darkglass":
            img[y0:y1, x0:x1] = lin("#30383b")
        elif name == "metal":
            k = 0.62 + 0.10 * fbm(w, h, 40, 8, 61, 3) + 0.06 * fbm(w, h, 10, 2, 62)
            img[y0:y1, x0:x1] = k[:, :, None] * np.array([1.0, 1.01, 1.03], F32)
        elif name == "collector":                       # four panels side by side; the lower part holds the dirt
            p = w // 4
            for i in range(4):
                yy, xx = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(p) + 0.5) / p, indexing="ij")
                low = smooth(0.62, 0.05, yy + 0.16 * fbm(p, h, 3, 3, 63 + i))
                run = 0.5 + 0.5 * fbm(p, h, 26, 2, 67 + i, 3)
                k = 0.90 + 0.05 * fbm(p, h, 4, 5, 71 + i) + 0.06 * (run - 0.5)
                clean, dirt = np.array([0.98, 1.0, 1.01], F32), np.array([0.84, 0.79, 0.73], F32)
                c = (clean * (1 - 0.62 * low)[:, :, None] + dirt * (0.62 * low)[:, :, None]) * k[:, :, None]
                rim = np.minimum(np.minimum(xx, 1 - xx) * 0.925, np.minimum(yy, 1 - yy) * 2.3)
                c *= (1 - 0.42 * smooth(0.040, 0.030, rim) * smooth(0.012, 0.024, rim))[:, :, None]
                img[y0:y1, x0 + i * p:x0 + (i + 1) * p] = c
        elif name.startswith("mirror"):
            img[y0:y1, x0:x1] = reflection(int(name[-1]), w, h)
    img[1022:] = img[1021]
    save("trim_color.png", to_srgb(img))
    save("trim_color_s.png", to_srgb(half(img)))
    small = half(orm)
    save("trim_orm.png", small)
    save("trim_orm_s.png", half(small))


def make():
    concrete()
    tile()
    trim()
