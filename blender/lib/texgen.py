"""Procedural PBR textures with numpy: tileable, deterministic, at real-world scale. No bpy, no PIL, no photos.

    ts = texgen.brick(size=1024, seed=2)             # a TexSet: base colour, height, roughness, size in meters
    files = texgen.save_set(ts, folder, "brick")     # brick_base.png, brick_normal.png (and brick_orm.png)
    lib.add_set("brick", files)                      # mats.Library: material + texture size for the UVs

Every generator takes `size` (pixels: int or (w, h)) and `seed` and returns the same pixels for the same arguments.
Images are arrays [row, column] with row 0 at the TOP of the picture; colours are sRGB 0..1 floats; Blender's
UV v = 1 is the top row. `meters` is the real size one copy of the image covers; all of them wrap seamlessly.

Generators: stucco, brick, barrel_tile, concrete, tiles, wood, metal, gravel, plain.
Tools for your own patterns: grid, value_noise, fbm, worley, blur, smoothstep, cells, sd_box, sd_diamond,
sd_circle, cover, paint, normal_map, write_png.

Keep big, low-contrast variation small (it is what shows as tiling) and let one image cover several meters.
"""
import os
import struct
import zlib

import numpy as np


# --------------------------------------------------------------------------------------------- basics
def _wh(size):
    if isinstance(size, (tuple, list)):
        return int(size[0]), int(size[1])
    return int(size), int(size)


def _mm(meters):
    if isinstance(meters, (tuple, list)):
        return float(meters[0]), float(meters[1])
    return float(meters), float(meters)


def rgb(c):
    """'#a39f8f' or (r, g, b) in 0..1 or 0..255 -> sRGB floats 0..1."""
    if isinstance(c, str):
        s = c.lstrip("#")
        return tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    c = tuple(float(x) for x in c[:3])
    return tuple(x / 255.0 for x in c) if max(c) > 1.0 else c


def to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-12) ** (1 / 2.4) - 0.055)


def grid(size):
    """(U, V) arrays of pixel centers: u 0..1 to the right, v 0..1 UP (row 0 is v = 1)."""
    w, h = _wh(size)
    u = (np.arange(w) + 0.5) / w
    v = 1.0 - (np.arange(h) + 0.5) / h
    return np.meshgrid(u, v)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(size, cells, seed=0):
    """Tileable smooth noise 0..1 with `cells` lattice cells across (int or (cx, cy))."""
    w, h = _wh(size)
    cx, cy = (cells, cells) if isinstance(cells, (int, np.integer)) else cells
    cx, cy = max(1, min(int(cx), w)), max(1, min(int(cy), h))
    g = np.random.default_rng(seed).random((cy, cx))
    ys = (np.arange(h) + 0.5) / h * cy
    xs = (np.arange(w) + 0.5) / w * cx
    y0 = np.floor(ys).astype(np.int64)
    x0 = np.floor(xs).astype(np.int64)
    fy = ys - y0
    fx = xs - x0
    fy = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    fx = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    y1, x1 = (y0 + 1) % cy, (x0 + 1) % cx
    y0, x0 = y0 % cy, x0 % cx
    fx = fx[None, :]
    fy = fy[:, None]
    top = g[np.ix_(y0, x0)] * (1 - fx) + g[np.ix_(y0, x1)] * fx
    bot = g[np.ix_(y1, x0)] * (1 - fx) + g[np.ix_(y1, x1)] * fx
    return top * (1 - fy) + bot * fy


def fbm(size, cells=4, octaves=5, seed=0, gain=0.5):
    """Tileable fractal noise 0..1: `octaves` layers of value noise, each twice as fine."""
    w, h = _wh(size)
    cx, cy = (cells, cells) if isinstance(cells, (int, np.integer)) else cells
    total = np.zeros((h, w))
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        total += amp * value_noise(size, (cx * 2 ** o, cy * 2 ** o), seed + 1013 * o)
        norm += amp
        amp *= gain
    return total / norm


def worley(size, cells, seed=0, jitter=1.0):
    """Tileable cellular noise. Returns (d1, d2, ident): distance to the nearest and second nearest feature point in
    cell units, and the id of the nearest cell (for a colour per stone)."""
    w, h = _wh(size)
    cx, cy = (cells, cells) if isinstance(cells, (int, np.integer)) else cells
    cx, cy = max(1, int(cx)), max(1, int(cy))
    rng = np.random.default_rng(seed)
    px = rng.random((cy, cx))
    py = rng.random((cy, cx))
    ys = (np.arange(h) + 0.5) / h * cy
    xs = (np.arange(w) + 0.5) / w * cx
    iy = np.floor(ys).astype(np.int64)
    ix = np.floor(xs).astype(np.int64)
    d1 = np.full((h, w), 1e9)
    d2 = np.full((h, w), 1e9)
    ident = np.zeros((h, w), dtype=np.int64)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cyi, cxi = iy + dy, ix + dx
            wy, wx = cyi % cy, cxi % cx
            fx = cxi[None, :] + 0.5 + (px[np.ix_(wy, wx)] - 0.5) * jitter - xs[None, :]
            fy = cyi[:, None] + 0.5 + (py[np.ix_(wy, wx)] - 0.5) * jitter - ys[:, None]
            d = np.sqrt(fx * fx + fy * fy)
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            ident = np.where(closer, wy[:, None] * cx + wx[None, :], ident)
            d1 = np.where(closer, d, d1)
    return d1, d2, ident


def blur(a, sigma):
    """Gaussian blur that wraps around (keeps the image tileable). sigma in pixels: float or (sx, sy)."""
    a = np.asarray(a, dtype=np.float64)
    sx, sy = (sigma, sigma) if not isinstance(sigma, (tuple, list)) else sigma
    h, w = a.shape[:2]
    fx = np.fft.rfftfreq(w)
    fy = np.fft.fftfreq(h)
    g = np.exp(-2.0 * np.pi ** 2 * ((fx[None, :] * sx) ** 2 + (fy[:, None] * sy) ** 2))
    if a.ndim == 2:
        return np.fft.irfft2(np.fft.rfft2(a) * g, s=(h, w))
    return np.dstack([np.fft.irfft2(np.fft.rfft2(a[:, :, k]) * g, s=(h, w)) for k in range(a.shape[2])])


def cells(x, y, w, h, offset=0.0):
    """Split the plane into w x h cells. Returns (ix, iy, lx, ly): cell indices and coordinates inside the cell
    measured from its center. offset: shift of every other row, as a fraction of w (0.5 = running bond)."""
    iy = np.floor(y / h).astype(np.int64)
    xo = x + (iy % 2) * offset * w
    ix = np.floor(xo / w).astype(np.int64)
    return ix, iy, xo - (ix + 0.5) * w, y - (iy + 0.5) * h


def sd_box(x, y, hx, hy):
    """Signed distance to a rectangle of half size (hx, hy) around the origin: negative inside."""
    dx, dy = np.abs(x) - hx, np.abs(y) - hy
    return np.minimum(np.maximum(dx, dy), 0.0) + np.sqrt(np.maximum(dx, 0.0) ** 2 + np.maximum(dy, 0.0) ** 2)


def sd_diamond(x, y, hx, hy):
    """Signed distance (approximate) to a diamond with half diagonals (hx, hy): negative inside."""
    return (np.abs(x) / hx + np.abs(y) / hy - 1.0) * (hx * hy) / np.hypot(hx, hy)


def sd_circle(x, y, r):
    return np.hypot(x, y) - r


def cover(d, px):
    """Antialiased coverage 0..1 of a shape from its signed distance d, for a pixel `px` wide (same unit as d)."""
    return np.clip(0.5 - d / px, 0.0, 1.0)


def paint(img, color, mask):
    """Blend `color` (sRGB triple or HxWx3) over img (HxWx3) where mask (HxW, 0..1) is set. Returns img."""
    col = np.asarray(rgb(color) if isinstance(color, (str, tuple, list)) else color, dtype=np.float64)
    m = mask[:, :, None]
    img *= (1.0 - m)
    img += m * col
    return img


def normal_map(height, meters, strength=1.0):
    """Tangent-space normal map (OpenGL convention, +Y up, as glTF and Blender expect) from a height field in
    meters covering `meters` (w, h). Returns HxWx3 in 0..1."""
    h, w = height.shape
    mw, mh = _mm(meters)
    dhdu = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) / (2.0 * mw / w)
    dhdv = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)) / (2.0 * mh / h)
    nx, ny = -dhdu * strength, -dhdv * strength
    l = np.sqrt(nx * nx + ny * ny + 1.0)
    return np.dstack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, 1.0 / l * 0.5 + 0.5])


def png_bytes(a):
    """8-bit PNG file contents of an array HxW, HxWx3 or HxWx4 (floats 0..1 or uint8)."""
    a = np.asarray(a)
    if a.dtype != np.uint8:
        a = np.clip(np.rint(np.nan_to_num(a.astype(np.float64)) * 255.0), 0, 255).astype(np.uint8)
    if a.ndim == 2:
        a = a[:, :, None]
    h, w, ch = a.shape
    ctype = {1: 0, 2: 4, 3: 2, 4: 6}[ch]
    raw = np.zeros((h, 1 + w * ch), dtype=np.uint8)
    raw[:, 1:] = a.reshape(h, w * ch)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw.tobytes(), 6)) + chunk(b"IEND", b""))


def write_png(path, a):
    """Write an 8-bit PNG. The file is left untouched when it already holds the same bytes."""
    data = png_bytes(a)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    try:
        with open(path, "rb") as f:
            if f.read() == data:
                return path
    except OSError:
        pass
    with open(path, "wb") as f:
        f.write(data)
    return path


# -------------------------------------------------------------------------------------------- texture set
class TexSet:
    """base: HxWx3 sRGB 0..1. height: HxW in meters. rough, metal: HxW or a number. meters: (w, h) covered."""

    def __init__(self, base, height, rough, meters, metal=0.0, ao=None):
        self.base = np.clip(base, 0.0, 1.0)
        self.height = height
        self.rough = rough
        self.metal = metal
        self.ao = ao
        self.meters = _mm(meters)

    def _plane(self, v):
        h, w = self.base.shape[:2]
        return np.broadcast_to(np.asarray(v, dtype=np.float64), (h, w)) if np.ndim(v) < 2 else v

    def normal(self, strength=1.0):
        return normal_map(self.height, self.meters, strength)

    def orm(self):
        """Occlusion (R), roughness (G), metallic (B): the glTF packing."""
        ao = self._plane(1.0 if self.ao is None else self.ao)
        return np.dstack([ao, np.clip(self._plane(self.rough), 0.03, 1.0), np.clip(self._plane(self.metal), 0.0, 1.0)])


def save_set(ts, folder, name, normal=True, orm=False, normal_strength=1.0):
    """Write <name>_base.png (and _normal.png, _orm.png) into `folder`. Returns the dict mats.from_set() and
    mats.Library.add_set() take: {"name", "base", "normal", "orm", "meters", "roughness", "metallic"}."""
    out = {"name": name, "meters": ts.meters, "normal": None, "orm": None,
           "roughness": float(np.mean(ts.rough)), "metallic": float(np.mean(ts.metal))}
    out["base"] = write_png(os.path.join(folder, name + "_base.png"), ts.base)
    if normal:
        out["normal"] = write_png(os.path.join(folder, name + "_normal.png"), ts.normal(normal_strength))
    if orm:
        out["orm"] = write_png(os.path.join(folder, name + "_orm.png"), ts.orm())
    return out


# --------------------------------------------------------------------------------------------- generators
def stucco(size=1024, meters=4.0, color="#a39f8f", seed=1, grain=1.0, dash=0.6, mottle=0.04, relief=0.003,
           roughness=0.92):
    """Cement render. dash 0..1: pebble-dash / rough-cast bumps (0 = floated plaster); grain: sand texture;
    mottle: strength of the large soft colour variation (keep it low, it is what repeats)."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    px = mw / w
    c = np.array(rgb(color))
    stone = max(0.011, 2.6 * px)
    d1, _, ident = worley((w, h), (max(2, round(mw / stone)), max(2, round(mh / stone))), seed)
    peb = np.clip(1.0 - d1 * 1.35, 0.0, 1.0) ** 1.3
    fine = fbm((w, h), (max(2, w // 6), max(2, h // 6)), 3, seed + 11)
    mid = fbm((w, h), (max(2, round(mw / 0.12)), max(2, round(mh / 0.12))), 3, seed + 23)
    height = relief * (dash * peb + (1.0 - 0.6 * dash) * 0.7 * mid + 0.35 * grain * fine)
    macro = fbm((w, h), 3, 3, seed + 37) - 0.5
    stone_tone = (np.random.default_rng(seed + 5).random(int(ident.max()) + 1) - 0.5)[ident]
    hn = height / max(1e-9, height.max())
    shade = (1.0 + mottle * 2.0 * macro) * (0.90 + 0.13 * hn) * (1.0 + 0.05 * dash * stone_tone + 0.035 * grain * (fine - 0.5))
    base = c[None, None, :] * shade[:, :, None]
    rough = np.clip(roughness + 0.05 * (0.5 - hn), 0.0, 1.0)
    return TexSet(base, height, rough, (mw, mh))


def brick(size=1024, across=16, courses=48, brick=(0.194, 0.057), joint=0.0095,
          colors=("#874a3b", "#7b4034", "#93523f", "#703a31", "#8f4e3a"), mortar="#9b958a", seed=2, offset=0.5,
          relief=0.004, roughness=0.9, tone=0.07):
    """Brickwork. The image holds `across` bricks by `courses` courses (even), so it covers
    across * (length + joint) by courses * (height + joint) meters. offset: 0.5 running bond, 0 stack bond."""
    w, h = _wh(size)
    bw, bh = brick[0] + joint, brick[1] + joint
    mw, mh = across * bw, courses * bh
    px = mw / w
    U, V = grid((w, h))
    ix, iy, lx, ly = cells(U * mw, V * mh, bw, bh, offset)
    ident = (iy % courses) * across + (ix % across)
    d = -sd_box(lx, ly, brick[0] / 2.0, brick[1] / 2.0)            # > 0 inside the brick, meters
    m = smoothstep(-0.7 * px, 0.9 * px, d)
    rng = np.random.default_rng(seed)
    n = across * courses
    cols = np.array([rgb(c) for c in colors])
    pick = cols[rng.integers(0, len(cols), n)] * (1.0 + np.clip(rng.normal(0.0, tone, n), -2.5 * tone, 2.5 * tone))[:, None]
    proud = rng.random(n)
    fine = fbm((w, h), (max(2, w // 5), max(2, h // 5)), 3, seed + 3)
    blot = fbm((w, h), (max(2, round(mw / 0.05)), max(2, round(mh / 0.05))), 2, seed + 9)
    face = pick[ident] * (0.86 + 0.14 * smoothstep(0.0, 0.007, d))[:, :, None] * (1.0 + 0.10 * (fine - 0.5) + 0.10 * (blot - 0.5))[:, :, None]
    spots = smoothstep(0.80, 0.90, value_noise((w, h), (max(2, w // 3), max(2, h // 3)), seed + 17))
    face *= (1.0 - 0.25 * spots)[:, :, None]
    mort = np.array(rgb(mortar))[None, None, :] * (0.93 + 0.14 * fine)[:, :, None]
    base = mort * (1.0 - m[:, :, None]) + face * m[:, :, None]
    height = relief * (m * (0.78 + 0.22 * proud[ident]) + 0.10 * (fine - 0.5) * m + 0.05 * fine * (1.0 - m))
    rough = np.clip(roughness - 0.03 * m + 0.05 * (1.0 - m), 0.0, 1.0)
    return TexSet(base, height, rough, (mw, mh))


def barrel_tile(size=1024, cols=8, rows=6, pitch=0.24, exposure=0.33,
                colors=("#c4714f", "#bd6a4b", "#c97857", "#b4634a", "#c67b5b", "#ba6d50"), seed=3, profile=1.0,
                amp=0.055, relief=0.012, roughness=0.84, tone=0.045, stagger=0.12, weather=0.10):
    """Clay mission (barrel) tile roof: covers and pans in columns `pitch` wide, courses `exposure` long.
    The image covers cols * pitch by rows * exposure meters; v runs up the slope.

    profile=1: the height map carries the half-round shape, for flat roof planes (LOD 1, plain builders).
    profile=0: only the course steps and surface, for geo.Mesh.roof(corrugate=True), whose geometry is already
    round; the columns line up with the mesh when the roof's tex = (cols * pitch, rows * exposure)."""
    w, h = _wh(size)
    mw, mh = cols * pitch, rows * exposure
    U, V = grid((w, h))
    x, y = U * mw, V * mh
    col = np.floor(x / pitch).astype(np.int64) % cols
    arch = np.abs(np.sin(np.pi * x / pitch))                       # 0 in the pan, 1 on the crown of the cover
    rng = np.random.default_rng(seed)
    off = (rng.random(cols) - 0.5) * 2.0 * stagger * exposure
    yy = (y + off[col]) / exposure
    row = np.floor(yy).astype(np.int64) % rows
    t = yy - np.floor(yy)                                          # 0 at the butt (lower end) of a tile, 1 at its top
    pan = 1.0 - smoothstep(0.16, 0.42, arch)                       # 1 in the valley between two covers
    ident = np.where(pan > 0.5, cols * rows + col * rows + (row + rows // 2) % rows, col * rows + row)
    n = 2 * cols * rows
    cl = np.array([rgb(c) for c in colors])
    pick = cl[rng.integers(0, len(cl), n)] * (1.0 + np.clip(rng.normal(0.0, tone, n), -2.5 * tone, 2.5 * tone))[:, None]
    fine = fbm((w, h), (max(2, w // 6), max(2, h // 6)), 3, seed + 5)
    blot = fbm((w, h), 5, 3, seed + 13)
    shadow = smoothstep(0.90, 1.0, t)                              # under the butt of the tile above
    lip = 1.0 - smoothstep(0.0, 0.045, t)                          # the lit butt edge
    shade = (1.0 - 0.38 * shadow) * (1.0 + 0.10 * lip) * (1.0 - 0.30 * pan) * (1.0 + 0.10 * (fine - 0.5))
    shade *= 1.0 - weather * smoothstep(0.52, 0.80, blot)
    if profile > 0:
        shade *= 0.80 + 0.20 * arch                                # sides of the barrels turn away from the sky
    base = pick[ident] * shade[:, :, None]
    height = profile * amp * arch + relief * (1.0 - t) * (0.35 + 0.65 * arch) + 0.0012 * fine
    rough = np.clip(roughness + 0.06 * pan, 0.0, 1.0)
    return TexSet(base, height, rough, (mw, mh))


def concrete(size=1024, meters=4.0, color="#b3afa6", seed=4, mottle=0.05, pits=0.4, joints=None, joint_width=0.012,
             relief=0.0012, roughness=0.86, boards=0.0):
    """Cast concrete or smooth stone. joints: (dx, dy) spacing in meters of panel joints (snapped so they tile).
    pits: amount of small air holes. boards 0..1: board-formed streaks along u."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    px = mw / w
    c = np.array(rgb(color))
    macro = fbm((w, h), 3, 4, seed) - 0.5
    mid = fbm((w, h), (max(2, round(mw / 0.25)), max(2, round(mh / 0.25))), 3, seed + 7) - 0.5
    fine = fbm((w, h), (max(2, w // 4), max(2, h // 4)), 2, seed + 19) - 0.5
    shade = 1.0 + mottle * (1.4 * macro + 0.9 * mid) + 0.03 * fine
    height = relief * (0.5 + 0.6 * mid + 0.4 * fine)
    if boards > 0:
        streak = value_noise((w, h), (max(2, round(mw / 1.2)), max(2, round(mh / 0.012))), seed + 31) - 0.5
        board = value_noise((w, h), (1, max(2, round(mh / 0.14))), seed + 37) - 0.5
        shade += boards * (0.05 * streak + 0.05 * board)
        height += relief * boards * (0.8 * streak + 0.6 * board)
    if pits > 0:
        d1, _, _ = worley((w, h), (max(2, round(mw / 0.035)), max(2, round(mh / 0.035))), seed + 41)
        gate = value_noise((w, h), (max(2, round(mw / 0.3)), max(2, round(mh / 0.3))), seed + 43)
        hole = (1.0 - smoothstep(0.05, 0.05 + max(0.06, 1.5 * px / 0.035), d1)) * smoothstep(0.62, 0.82, gate) * pits
        shade *= 1.0 - 0.22 * hole
        height -= relief * 1.5 * hole
    if joints:
        U, V = grid((w, h))
        nx, ny = max(1, round(mw / joints[0])), max(1, round(mh / joints[1]))
        _, _, lx, ly = cells(U * mw, V * mh, mw / nx, mh / ny)
        d = np.minimum(mw / nx / 2.0 - np.abs(lx), mh / ny / 2.0 - np.abs(ly))      # distance to the joint line
        j = 1.0 - smoothstep(joint_width / 2.0 - 0.6 * px, joint_width / 2.0 + 0.9 * px, d)
        shade *= 1.0 - 0.45 * j
        height -= 0.004 * j
    base = c[None, None, :] * shade[:, :, None]
    return TexSet(base, height, np.clip(roughness + 0.08 * mid, 0.0, 1.0), (mw, mh))


def tiles(size=1024, nx=8, ny=8, tile=(0.30, 0.30), joint=0.006, colors=("#b9b2a2", "#b0a999", "#c2bbab"),
          grout="#77736a", seed=5, offset=0.0, bevel=0.004, relief=0.003, roughness=0.55, tone=0.04, speckle=0.3):
    """A grid of tiles, pavers, blocks or panels with joints: nx by ny of them, each `tile` meters plus the joint.
    offset 0.5 gives running bond (ny must then be even)."""
    w, h = _wh(size)
    tw, th = tile[0] + joint, tile[1] + joint
    mw, mh = nx * tw, ny * th
    px = mw / w
    U, V = grid((w, h))
    ix, iy, lx, ly = cells(U * mw, V * mh, tw, th, offset)
    ident = (iy % ny) * nx + (ix % nx)
    d = -sd_box(lx, ly, tile[0] / 2.0, tile[1] / 2.0)
    m = smoothstep(-0.7 * px, 0.9 * px, d)
    rng = np.random.default_rng(seed)
    n = nx * ny
    cl = np.array([rgb(c) for c in colors])
    pick = cl[rng.integers(0, len(cl), n)] * (1.0 + np.clip(rng.normal(0.0, tone, n), -2.5 * tone, 2.5 * tone))[:, None]
    fine = fbm((w, h), (max(2, w // 5), max(2, h // 5)), 3, seed + 3) - 0.5
    cloud = fbm((w, h), (max(2, round(mw / 0.2)), max(2, round(mh / 0.2))), 3, seed + 9) - 0.5
    face = pick[ident] * (1.0 + speckle * (0.12 * fine + 0.10 * cloud))[:, :, None]
    base = np.array(rgb(grout))[None, None, :] * (1.0 + 0.12 * fine)[:, :, None] * (1.0 - m[:, :, None]) + face * m[:, :, None]
    edge = smoothstep(0.0, max(bevel, 1.5 * px), d)
    height = relief * m * (0.25 + 0.75 * edge) + 0.0004 * fine
    rough = np.clip(roughness * m + 0.9 * (1.0 - m) + 0.06 * cloud, 0.0, 1.0)
    return TexSet(base, height, rough, (mw, mh))


def wood(size=1024, meters=(2.0, 2.0), planks=10, color="#6b3a30", seed=6, grain=1.0, gap=0.004, relief=0.0015,
         roughness=0.6, tone=0.07, vertical=True):
    """Boards: `planks` of them across the image, grain running up (vertical=True) or across."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    U, V = grid((w, h))
    a, b = (U, V) if vertical else (V, U)          # a: across the boards, b: along the grain
    am, bm = (mw, mh) if vertical else (mh, mw)
    pw = am / planks
    px = am / (w if vertical else h)
    ip = np.floor(a * planks).astype(np.int64) % planks
    la = a * am - (ip + 0.5) * pw
    rng = np.random.default_rng(seed)
    shift = rng.random(planks)
    tonev = 1.0 + np.clip(rng.normal(0.0, tone, planks), -2.5 * tone, 2.5 * tone)
    na = max(2, round(am / 0.004))
    nb = max(1, round(bm / 0.35))
    cells_g = (na, nb) if vertical else (nb, na)
    g1 = value_noise((w, h), cells_g, seed + 1)
    g2 = value_noise((w, h), (max(2, cells_g[0] // 3), cells_g[1]) if vertical else (cells_g[0], max(2, cells_g[1] // 3)), seed + 2)
    streak = 0.6 * g1 + 0.4 * g2 - 0.5 + 0.15 * np.sin(TAU * (b * 2.0 + shift[ip]))
    m = smoothstep(gap / 2.0 - 0.6 * px, gap / 2.0 + 0.9 * px, pw / 2.0 - np.abs(la))
    c = np.array(rgb(color))
    base = c[None, None, :] * (tonev[ip] * (1.0 + 0.22 * grain * streak) * (0.45 + 0.55 * m))[:, :, None]
    height = relief * (m * (0.7 + 0.3 * grain * streak))
    return TexSet(base, height, np.clip(roughness - 0.08 * streak, 0.0, 1.0), (mw, mh))


def metal(size=1024, meters=(2.4, 2.4), color="#8a8f91", seed=7, seams=6, seam_width=0.028, seam_height=0.022,
          brushed=0.4, roughness=0.42, metallic=1.0, tone=0.02):
    """Sheet metal: flat panels or a standing-seam roof (`seams` upright ribs across the image, 0 for none).
    metallic=0 with a paint colour gives coated panels."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    px = mw / w
    U, V = grid((w, h))
    c = np.array(rgb(color))
    rng = np.random.default_rng(seed)
    lines = value_noise((w, h), (max(2, w // 2), max(1, round(mh / 0.8))), seed + 1) - 0.5
    cloud = fbm((w, h), 4, 3, seed + 2) - 0.5
    shade = 1.0 + brushed * 0.06 * lines + 0.04 * cloud
    height = np.zeros((h, w))
    if seams > 0:
        pw = mw / seams
        ip = np.floor(U * seams).astype(np.int64) % seams
        la = U * mw - (ip + 0.5) * pw
        d = pw / 2.0 - np.abs(la)                                   # distance to the seam line
        rib = 1.0 - smoothstep(seam_width / 2.0 - 0.6 * px, seam_width / 2.0 + 1.2 * px, d)
        shade *= (1.0 + np.clip(rng.normal(0.0, tone, seams), -3 * tone, 3 * tone))[ip]
        shade *= 1.0 - 0.10 * rib
        height = seam_height * rib
    base = c[None, None, :] * shade[:, :, None]
    rough = np.clip(roughness + 0.10 * cloud + brushed * 0.05 * lines, 0.03, 1.0)
    return TexSet(base, height, rough, (mw, mh), metal=metallic)


def gravel(size=1024, meters=3.0, color="#9d998f", seed=8, stone=0.02, relief=0.006, roughness=0.95, tone=0.14):
    """Roof ballast, pea gravel or a rough aggregate surface: stones about `stone` meters across."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    px = mw / w
    st = max(stone, 3.0 * px)
    d1, d2, ident = worley((w, h), (max(2, round(mw / st)), max(2, round(mh / st))), seed)
    rng = np.random.default_rng(seed + 1)
    tv = 1.0 + np.clip(rng.normal(0.0, tone, int(ident.max()) + 1), -2.5 * tone, 2.5 * tone)
    edge = smoothstep(0.0, 0.25, d2 - d1)
    c = np.array(rgb(color))
    fine = fbm((w, h), (max(2, w // 4), max(2, h // 4)), 2, seed + 2) - 0.5
    base = c[None, None, :] * (tv[ident] * (0.62 + 0.38 * edge) * (1.0 + 0.08 * fine))[:, :, None]
    height = relief * edge * np.clip(1.0 - d1, 0.0, 1.0)
    return TexSet(base, height, roughness, (mw, mh))


def plain(size=256, meters=1.0, color="#e6e2d6", seed=9, noise=0.03, relief=0.0003, roughness=0.6, metallic=0.0):
    """A painted or coated surface: one colour with a little tooth."""
    w, h = _wh(size)
    mw, mh = _mm(meters)
    fine = fbm((w, h), (max(2, w // 4), max(2, h // 4)), 3, seed) - 0.5
    cloud = fbm((w, h), 3, 3, seed + 1) - 0.5
    c = np.array(rgb(color))
    base = c[None, None, :] * (1.0 + noise * (fine + cloud))[:, :, None]
    return TexSet(base, relief * (fine + 0.5), np.clip(roughness + 0.05 * cloud, 0.03, 1.0), (mw, mh), metal=metallic)


TAU = 2.0 * np.pi
