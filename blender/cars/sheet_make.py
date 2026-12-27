"""The shared picture sheet of all cars: ten layers of 1024 px, drawn from height maps. Plain Python with Pillow.

    python blender/cars/sheet_make.py            -> .tmp/cars/sheet/{color,relief}.png, layers stacked from top to bottom
color: multiplies the material's own color, middle gray (0.5 linear) leaves it alone; signs are plain color.
relief: normal x, normal y, roughness (128 leaves the material's own).
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), ".tmp", "cars", "sheet")
S = 1024
RNG = np.random.default_rng(11)


def noise(cells, seed=0, octaves=4):
    """Tileable noise, 0..1."""
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(S) * S
    k = np.hypot(*np.meshgrid(f, f))
    out = np.zeros((S, S))
    for o in range(octaves):
        c = cells * 2 ** o
        a = np.fft.fft2(r.normal(size=(S, S))) * np.exp(-((k - c) / (0.45 * c)) ** 2)
        x = np.real(np.fft.ifft2(a))
        out += x / x.std() * 0.55 ** o
    out -= out.min()
    return out / out.max()


def blur(h, r):
    f = np.fft.fftfreq(S)
    k = np.exp(-2 * (np.pi * r) ** 2 * (f[:, None] ** 2 + f[None] ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(h) * k))


def layer(height, size, albedo=None, rough=0.5, shade=1.0):
    """height in meters, size: meters the tile covers (x, y). Returns linear color factor and relief."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * size[0] / S)
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * size[1] / S)
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)                     # y up in the picture
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # what lies lower than its surroundings sees less sky
    ao = np.zeros((S, S))
    for r in (4, 10, 24, 50):
        d = (blur(height, r) - height) / (r * size[0] / S)
        ao += np.clip(d, 0, 1.2)
    ao = np.exp(-0.9 * shade * ao)
    a = np.full((S, S, 3), 0.5) if albedo is None else (np.repeat(albedo[..., None], 3, -1) if albedo.ndim == 2 else albedo)
    rel = np.stack([n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, np.broadcast_to(rough, (S, S))], -1)
    return a * ao[..., None], rel


def drawn(fn, ss=2):
    im = Image.new("L", (S * ss, S * ss), 0)
    fn(ImageDraw.Draw(im), S * ss)
    return np.asarray(im.resize((S, S), Image.LANCZOS), float) / 255


def font(size, bold=True):
    import matplotlib
    d = os.path.join(os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf")
    return ImageFont.truetype(os.path.join(d, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), int(size))


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def sidewall():
    """A quarter of the way around; top is the tread side."""
    y, x = np.mgrid[0:S, 0:S] / S

    def text(d, s):
        # letters are drawn narrow: the tile is 0.47 m long and 0.09 m high
        im = Image.new("L", (int(s * 4.6), int(s * 0.36)), 0)
        q = ImageDraw.Draw(im)
        q.text((s * 0.10, 0), "MORROW", font=font(s * 0.30), fill=255)
        q.text((s * 1.75, s * 0.02), "GRIPLINE 4", font=font(s * 0.23, False), fill=255)
        q.text((s * 3.35, s * 0.05), "235/45 R18 94W", font=font(s * 0.13), fill=200)
        d._image.paste(im.resize((s, int(s * 0.36)), Image.LANCZOS), (0, int(s * 0.36)))
    t = drawn(text)
    h = 0.0009 * t
    for c, w, a in ((0.10, 0.010, 0.0016), (0.17, 0.006, 0.0008), (0.80, 0.008, 0.0012), (0.90, 0.014, 0.0018)):
        h += a * np.exp(-((y - c) / w) ** 2)
    ribs = (np.sin(2 * np.pi * x * 72) > 0) * ((y > 0.20) & (y < 0.27))
    h += 0.0006 * ribs + 0.0002 * noise(60, 3)
    return layer(h, (0.47, 0.09), 0.46 + 0.10 * t + 0.10 * noise(5, 4), 0.5 - 0.06 * t)


def tread():
    """Across: 0.165 m, around: 0.17 m, repeats 12 times."""
    y, x = np.mgrid[0:S, 0:S] / S

    def cuts(d, s):
        for c, w in ((0.215, 0.052), (0.42, 0.060), (0.64, 0.060), (0.835, 0.040)):
            d.rectangle([s * (c - w / 2), 0, s * (c + w / 2), s], fill=255)
        for k in range(-1, 5):
            y0 = s * k / 4
            d.line([(0, y0 + s * 0.03), (s * 0.20, y0 + s * 0.12)], fill=255, width=int(s * 0.026))
            d.line([(s * 0.86, y0 + s * 0.17), (s, y0 + s * 0.10)], fill=255, width=int(s * 0.026))
            d.line([(s * 0.25, y0 + s * 0.02), (s * 0.40, y0 + s * 0.13)], fill=170, width=int(s * 0.012))
            d.line([(s * 0.47, y0 + s * 0.16), (s * 0.60, y0 + s * 0.05)], fill=170, width=int(s * 0.012))
            d.line([(s * 0.68, y0 + s * 0.03), (s * 0.80, y0 + s * 0.15)], fill=170, width=int(s * 0.012))
    g = blur(drawn(cuts), 2)
    h = -0.0065 * g + 0.0002 * noise(70, 5)
    return layer(h, (0.165, 0.17), 0.52 - 0.32 * g + 0.10 * (noise(6, 6) - 0.5) * (1 - g), 0.5 + 0.08 * (1 - g), 1.3)


def mesh():
    """Honeycomb with deep holes, a tile of 0.055 m: 4 cells across."""
    y, x = np.mgrid[0:S, 0:S] / S
    n = 4
    near = np.full((2, S, S), 9.0)                                  # distance to the nearest and the next center
    for j in range(-1, n + 2):
        for i in range(-1, n + 2):
            r = np.hypot(x * n - (i + 0.5 * (j % 2)), y * n - j)
            near = np.sort(np.concatenate([near, r[None]]), 0)[:2]
    hole = np.clip((near[1] - near[0] - 0.13) / 0.07, 0, 1)
    hole = blur(hole, 2)
    return layer(-0.006 * hole, (0.055, 0.055), 0.55 * (1 - hole) + 0.015, 0.5 - 0.15 * (1 - hole), 1.0)


def facets():
    """Small pyramids, as behind lamp covers and in reflectors."""
    y, x = np.mgrid[0:S, 0:S] / S
    n = 10
    a, b = (x * n) % 1 - 0.5, (y * n) % 1 - 0.5
    h = 0.0045 * (0.5 - np.maximum(np.abs(a), np.abs(b)))
    c, r = layer(blur(h, 0.8), (0.11, 0.11), np.full((S, S), 0.62), 0.32, 0.3)
    return c, r


def cloth():
    """Twill, 0.12 m, with a quilting seam every 0.06 m."""
    y, x = np.mgrid[0:S, 0:S] / S
    n = 64
    a = np.sin(2 * np.pi * (x * n + np.floor(y * n * 2) * 0.25))
    b = np.sin(2 * np.pi * y * n * 2)
    h = 0.00022 * (np.clip(a, 0, 1) * (0.5 + 0.5 * np.abs(b)))
    s = np.minimum(np.abs((y * 2) % 1 - 0.5), 1) * 0.06
    seam = np.exp(-(s / 0.0016) ** 2)
    stitch = seam * (np.sin(2 * np.pi * x * 30) > -0.2)
    h = h - 0.0022 * np.exp(-(s / 0.0060) ** 2) + 0.0005 * stitch
    return layer(h, (0.12, 0.12), 0.40 + 0.22 * np.clip(a, 0, 1) * np.abs(b) + 0.22 * stitch + 0.12 * (noise(8, 8) - 0.5), 0.5)


def grain():
    """Molded plastic, 0.12 m."""
    a, b = noise(46, 9, 2), noise(90, 10, 2)
    h = 0.00016 * np.clip((a - 0.45) * 4, 0, 1) + 0.00005 * b
    return layer(h, (0.12, 0.12), 0.48 + 0.06 * (noise(5, 12) - 0.5), 0.5 + 0.06 * (a - 0.5))


def rotor():
    """A sixth of a brake disc; y from the hub (top) to the edge."""
    y, x = np.mgrid[0:S, 0:S] / S

    def holes(d, s):
        for r, off in ((0.22, 0.10), (0.42, 0.28), (0.62, 0.46), (0.82, 0.64)):
            for k in range(3):
                cx = ((off + k / 3) % 1) * s
                w = 0.020 / (0.6 + 0.6 * r)
                for q in (-s, 0, s):
                    d.ellipse([cx + q - s * w, s * (r - 0.035), cx + q + s * w, s * (r + 0.035)], fill=255)
    o = drawn(holes)
    ring = np.random.default_rng(5).normal(size=S)
    ring = np.convolve(np.tile(ring, 3), np.hanning(7) / 3.5, "same")[S:2 * S][:, None]
    h = 0.00003 * ring - 0.0016 * blur(o, 1.5)
    edge = np.clip((0.06 - y) / 0.05, 0, 1) + np.clip((y - 0.95) / 0.04, 0, 1)
    rust = noise(7, 14) * edge
    a = np.repeat((0.5 + 0.05 * ring - 0.42 * o)[..., None], 3, -1) * (1 - rust[..., None]) + rust[..., None] * np.array([0.20, 0.10, 0.055])
    return layer(h, (0.13, 0.08), np.clip(a, 0.01, 1), 0.5 + 0.25 * rust, 0.6)


def signs():
    im = Image.new("RGB", (S, S), (20, 20, 21))
    d = ImageDraw.Draw(im)
    h = Image.new("L", (S, S), 0)
    e = ImageDraw.Draw(h)
    # four plates of an invented place, 256 x 128 each: a dark band with a lighthouse at the left, the number on sand
    sand, pine, brick = (226, 216, 190), (22, 62, 54), (188, 84, 48)
    for k, (t, bg, ink) in enumerate((("4 KRO 71", sand, pine), ("7 HAZ 02", sand, pine), ("1 LVN 63", sand, pine), ("OK FINE", pine, sand))):
        x, y = (k % 2) * 256, (k // 2) * 128
        d.rectangle([x, y, x + 255, y + 127], fill=bg)
        d.rectangle([x, y, x + 47, y + 127], fill=pine if k < 3 else brick)
        cx = x + 24
        d.polygon([(cx - 9, y + 88), (cx - 5, y + 48), (cx + 5, y + 48), (cx + 9, y + 88)], fill=sand)
        d.rectangle([cx - 7, y + 36, cx + 7, y + 45], fill=sand)
        d.polygon([(cx - 8, y + 34), (cx, y + 25), (cx + 8, y + 34)], fill=brick if k < 3 else pine)
        d.rectangle([cx - 7, y + 62, cx + 7, y + 69], fill=pine if k < 3 else brick)
        d.rectangle([x + 48, y + 104, x + 255, y + 127], fill=brick)
        d.text((x + 152, y + 115), "PORT MERIDIAN", font=font(15), fill=sand, anchor="mm")
        f = font(47)
        w = d.textlength(t, font=f)
        lay = Image.new("L", (int(w) + 8, 60), 0)
        ImageDraw.Draw(lay).text((4, 30), t, font=f, fill=255, anchor="lm")
        lay = lay.resize((186, 74), Image.LANCZOS)
        im.paste(ink, (x + 59, y + 18), lay)
        h.paste(255, (x + 59, y + 18), lay)
        for cx, cy in ((58, 12), (246, 12), (58, 96), (246, 96)):
            d.ellipse([x + cx - 4, y + cy - 4, x + cx + 4, y + cy + 4], fill=(70, 70, 72))
    # instrument cluster
    x, y, w, g = 512, 0, 512, 256
    d.rectangle([x, y, x + w - 1, y + g - 1], fill=(5, 5, 6))
    for cx, r, top, lab in ((x + 130, 100, 9, "x1000"), (x + 382, 100, 16, "mph")):
        cy = y + 132
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(9, 9, 10), outline=(80, 82, 86), width=3)
        for i in range(top + 1):
            a = np.radians(225 - 270 * i / top)
            c, s = np.cos(a), -np.sin(a)
            d.line([(cx + c * r * 0.92, cy + s * r * 0.92), (cx + c * r * 0.78, cy + s * r * 0.78)], fill=(225, 60, 45) if top == 9 and i > 7 else (225, 228, 230), width=3)
            if top == 9 or i % 2 == 0:
                d.text((cx + c * r * 0.62, cy + s * r * 0.62), str(i if top == 9 else i * 10), font=font(15), fill=(225, 228, 230), anchor="mm")
        a = np.radians(225)
        d.line([(cx, cy), (cx + np.cos(a) * r * 0.8, cy - np.sin(a) * r * 0.8)], fill=(255, 84, 40), width=5)
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(30, 30, 32))
        d.text((cx, cy + 52), lab, font=font(12, False), fill=(160, 164, 168), anchor="mm")
    # center screen
    x, y = 0, 256
    d.rectangle([x, y, x + 511, y + 255], fill=(8, 10, 14))
    d.rectangle([x + 10, y + 10, x + 300, y + 245], fill=(16, 26, 34))
    r = np.random.default_rng(3)
    for _ in range(16):
        a, b = r.integers(10, 300, 2), r.integers(266, 500, 2)
        d.line([(a[0], b[0]), (a[1], b[0]), (a[1], b[1])], fill=(48, 72, 84), width=int(r.integers(2, 6)))
    d.line([(40, y + 220), (120, y + 180), (160, y + 90), (270, y + 60)], fill=(70, 170, 255), width=8)
    for i, t in enumerate(("Now playing", "Side B, track 4", "72 F     19:42")):
        d.text((x + 316, y + 34 + i * 34), t, font=font(20 if i else 17, i > 0), fill=(214, 220, 226))
    d.rounded_rectangle([x + 316, y + 170, x + 496, y + 180], 5, fill=(50, 56, 64))
    d.rounded_rectangle([x + 316, y + 170, x + 410, y + 180], 5, fill=(255, 122, 60))
    # stickers, four sets: 256 x 128, two of 128 x 128, 256 x 64. The first car of a set shows the wide one
    sets = (((512, 256), ("IT'S NOT EVEN", "TUNED YET"), "LVL 3", "ROOF\nCLUB", "my other car is a bike"),
            ((512, 576), ("I BRAKE FOR", "TACO TRUCKS"), "0-60\nmaybe", "NO\nLOW\nBALLS", "still paying for this"),
            ((0, 768), ("PASSED ON THE", "THIRD TRY"), "LOUD\nIS FAST", "TEAM\nSTOCK", "honk if parts fall off"),
            ((512, 768), ("THIS IS MY", "GAS MONEY"), "CLUTCH\nIS FINE", "LOT 7\nLEGEND", "please merge, I am begging you"))
    inks = (((244, 242, 234), (196, 40, 32), (20, 22, 26)), ((20, 70, 120), (244, 242, 234), (250, 196, 40)), ((250, 196, 40), (24, 24, 28), (24, 24, 28)), ((24, 24, 28), (244, 242, 234), (90, 210, 160)))
    for ((x, y), wide, disc, square, thin), (bg, top, low) in zip(sets, inks):
        d.rectangle([x, y, x + 255, y + 127], fill=bg)
        d.text((x + 128, y + 46), wide[0], font=font(28), fill=top, anchor="mm")
        d.text((x + 128, y + 84), wide[1], font=font(34 if len(wide[1]) < 10 else 30), fill=low, anchor="mm")
        d.rectangle([x + 256, y, x + 383, y + 127], fill=(250, 196, 40))
        d.ellipse([x + 268, y + 12, x + 371, y + 115], fill=(24, 24, 28))
        d.text((x + 320, y + 64), disc, font=font(26 if len(disc) < 6 else 19), fill=(250, 196, 40), anchor="mm", align="center")
        d.rectangle([x + 384, y, x + 511, y + 127], fill=(30, 110, 90))
        d.text((x + 448, y + 64), square, font=font(26), fill=(240, 240, 230), anchor="mm", align="center")
        d.rectangle([x, y + 128, x + 255, y + 191], fill=(24, 34, 74))
        d.text((x + 128, y + 160), thin, font=font(18 if len(thin) < 24 else 14), fill=(240, 240, 240), anchor="mm")
    # the inner side of a hood, for the lighter levels: a gray pad with two ribs, dark round the edge
    d.rectangle([256, 576, 511, 767], fill=(52, 52, 54))
    for x in (318, 450):
        d.rectangle([x - 7, 576, x + 7, 767], fill=(112, 113, 116))
        d.rectangle([x + 8, 576, x + 11, 767], fill=(26, 26, 27))
    d.rectangle([256, 742, 511, 767], fill=(34, 34, 35))
    d.rectangle([256, 576, 511, 590], fill=(34, 34, 35))
    # tape, silver with creases
    y0 = 512
    r = np.random.default_rng(8)
    band = np.clip(150 + 16 * np.convolve(r.normal(size=S), np.hanning(25) / 6, "same")[None] + 10 * r.normal(size=(64, 1)) + 5 * r.normal(size=(64, S)), 90, 215).astype(np.uint8)
    im.paste(Image.fromarray(np.stack([band, band, (band * 1.01).clip(0, 255).astype(np.uint8)], -1)), (0, y0))
    h.paste(Image.fromarray(np.clip((band.astype(float) - 110) * 1.6, 0, 255).astype(np.uint8)), (0, y0))
    # air vent
    x, y = 0, 576
    d.rectangle([x, y, x + 255, y + 127], fill=(8, 8, 8))
    for i in range(5):
        d.rectangle([x + 8, y + 10 + i * 23, x + 247, y + 20 + i * 23], fill=(46, 46, 48))
        e.rectangle([x + 8, y + 10 + i * 23, x + 247, y + 20 + i * 23], fill=200)
    hh = blur(np.asarray(h, float) / 255 * 0.0008, 1.0)
    c, rel = layer(hh, (0.6, 0.6), None, 0.5, 0)
    a = np.asarray(im, float) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    _ = c
    return lin, rel


def engine():
    """The two engine bays (engine.py bakes them): the front one above, the one behind the seats below. A few words, oil and dust."""
    col = np.zeros((S, S, 3))
    rough = np.full((S, S), 0.55)
    words = {"front": [((1694, 203), "FUSES, MAYBE", 30, (30, 30, 30), 0), ((1527, 1200), "HOT. REALLY.", 30, (30, 30, 30), 0), ((1871, 830), "12 VOLTS\nOF HOPE", 36, (30, 30, 30), 0), ((908, 640), "SIXTEEN POPS", 52, (235, 225, 205), 90)],
             "middle": [((1024, 598), "VERY FAST INDEED", 40, (30, 30, 30), 90)]}
    for i, kind in enumerate(("front", "middle")):
        im = Image.open(os.path.join(OUT, "..", "engine", kind + ".png")).convert("RGB")
        for at, t, size, ink, turn in words[kind]:
            f = font(size)
            b = ImageDraw.Draw(im).multiline_textbbox((0, 0), t, font=f)
            lay = Image.new("L", (b[2] + 8, b[3] + 8), 0)
            ImageDraw.Draw(lay).multiline_text((4, 2), t, font=f, fill=255, align="center")
            lay = lay.rotate(turn, expand=True)
            im.paste(ink, (at[0] - lay.width // 2, at[1] - lay.height // 2), lay)
        a = np.asarray(im.resize((S, S // 2), Image.LANCZOS), float) / 255
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        g = noise(6, 21 + i)[: S // 2], noise(40, 23 + i)[: S // 2]
        dirt = np.clip(1.5 * g[0] + 0.5 * g[1] - 0.85, 0, 1)[..., None]
        a = 0.86 * a * (1 - 0.45 * dirt) + 0.03 * dirt * np.array([1.0, 0.86, 0.68])
        col[i * S // 2:(i + 1) * S // 2] = a
        rough[i * S // 2:(i + 1) * S // 2] = 0.45 + 0.35 * dirt[..., 0]
    return col, np.stack([np.full((S, S), 0.5), np.full((S, S), 0.5), rough], -1)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    plain = (np.full((S, S, 3), 0.5), np.full((S, S, 3), 0.5))
    all_ = [plain, sidewall(), tread(), mesh(), facets(), cloth(), grain(), rotor(), signs(), engine()]
    col = np.concatenate([a for a, _ in all_])
    rel = np.concatenate([b for _, b in all_])
    Image.fromarray((srgb(col) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, "color.png"))
    Image.fromarray((np.clip(rel, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, "relief.png"))
    big = Image.new("RGB", (4 * 512, 3 * 512))
    c = Image.open(os.path.join(OUT, "color.png"))
    for i in range(len(all_)):
        big.paste(c.crop((0, i * S, S, (i + 1) * S)).resize((512, 512)), ((i % 4) * 512, (i // 4) * 512))
    big.save(os.path.join(OUT, "..", "sheet_overview.jpg"))
    print("layers", len(all_), file=sys.stderr)
