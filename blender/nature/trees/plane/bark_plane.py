"""Bark of the London plane: old gray and olive plates that peel off in hand-size pieces and leave cream, tan and pale
green behind. Drawn here from noise that repeats without a seam; the fine grain comes from the CC0 scan "Japanese
Sycamore" (Poly Haven), whose own plates are too small and too even. One picture is 1.1 m around and 2.2 m along."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from treegen.core import linear_to_srgb, rng, smooth, srgb_to_linear  # noqa: E402
from treegen.images import read_rgba  # noqa: E402

SOURCES = Path(__file__).resolve().parents[1] / "sources" / "bark"
N = 2048
WIDE, LONG = 1.1, 2.2


def noise(key, size, tall=1.35, band=0.55):
    """Smooth noise with blobs of about `size` meters, a little taller than wide, mean 0, deviation 1, no seams."""
    r = rng("plane bark", key)
    fx = np.fft.fftfreq(N, WIDE / N)[None, :N // 2 + 1] * 1.0
    fx = np.abs(np.fft.rfftfreq(N, WIDE / N))[None]
    fy = np.fft.fftfreq(N, LONG / N)[:, None]
    f = np.hypot(fx, fy * tall) * size
    keep = np.exp(-((f - 0.5) / (band * 0.5)) ** 2)
    keep[0, 0] = 0
    z = np.fft.irfft2(np.fft.rfft2(r.normal(size=(N, N))) * keep, s=(N, N))
    return (z / z.std()).astype(np.float32)


def shift(im, dx, dy):
    """Moves pixels by meters, nearest pixel, around the edges."""
    y, x = np.mgrid[0:N, 0:N]
    return im[(y + (dy / LONG * N).round().astype(int)) % N, (x + (dx / WIDE * N).round().astype(int)) % N]


def blur(im, meters):
    fx, fy = np.fft.rfftfreq(N, WIDE / N)[None], np.fft.fftfreq(N, LONG / N)[:, None]
    return np.fft.irfft2(np.fft.rfft2(im) * np.exp(-2 * (np.pi * meters) ** 2 * (fx**2 + fy**2)), s=(N, N))


def paint():
    """(color sRGB, cavity) and (normal x, normal y, roughness, cavity), as treegen/bark.layer gives them."""
    scan = srgb_to_linear(read_rgba(SOURCES / "japanese_sycamore_color.jpg")[..., :3].astype(np.float64)).mean(-1)
    if scan.shape[0] != N:
        scan = np.concatenate([scan, scan])
    grain = np.log(np.maximum(scan, 1e-3))
    grain = grain - blur(grain, 0.012)
    grain = np.clip(grain / grain.std(), -2.5, 2.5)

    wx, wy = 0.010 * noise("wx", 0.045), 0.012 * noise("wy", 0.05)
    # three rounds of peeling, each its own set of patches, the youngest on top of the list
    old = shift(0.8 * noise("old", 0.125, 1.5) + 0.62 * noise("old0", 0.30, 1.7) + 0.42 * noise("old2", 0.045, 1.2), wx, wy)
    mid = shift(0.8 * noise("mid", 0.110, 1.6) + 0.5 * noise("mid0", 0.24, 1.6) + 0.42 * noise("mid2", 0.04, 1.2), wy, wx)
    new = shift(noise("new", 0.085, 1.7) + 0.30 * noise("new2", 0.045, 1.2), -wx, wy)
    tone = noise("tone", 0.30)
    lin = lambda c: srgb_to_linear(np.array(c) / 255)
    olive, gray, tan, cream, green = lin((112, 108, 91)), lin((140, 137, 126)), lin((157, 145, 123)), lin((192, 185, 162)), lin((152, 153, 130))
    height = np.zeros((N, N))
    e = 0.035  # how sharp a plate's edge is
    lay = lambda f, at: smooth(at - e, at + e, f)
    a, b, c = lay(old, 0.05), lay(mid, 0.35), lay(new, 0.95)
    # colors change more softly than the relief: a fresh patch darkens from its rim, an old plate thins towards its edge
    wide = lambda f, at: 0.45 * smooth(at - e, at + e, f) + 0.55 * smooth(at - 0.45, at + 0.45, f)
    A, B, C = wide(old, 0.05), wide(mid, 0.35), wide(new, 0.95)
    color = gray * (1 + 0.10 * tone[..., None]) + (green - gray) * smooth(0.2, 1.4, noise("algae", 0.22))[..., None] * 0.7
    color = color + (cream - color) * (B * smooth(-0.6, 1.0, noise("fresh", 0.35)))[..., None]
    color = color + (tan - color) * C[..., None]
    old_color = olive * (1 + 0.16 * noise("oldtone", 0.09)[..., None]) + (gray * 0.80 - olive) * smooth(0.1, 1.3, noise("oldgray", 0.18))[..., None]
    color = color + (old_color - color) * A[..., None]
    height = 0.0022 * a - 0.0008 * b * (1 - a) - 0.0010 * c * (1 - a)
    # flakes about to fall: a thin dark line under the rim of the old plates
    rim = np.clip(blur(a, 0.0035) - a, 0, 1) * 2
    height += 0.00022 * grain * (0.45 + 1.1 * a) + 0.0006 * noise("flake", 0.02) * a
    # knots and small pits
    pits = smooth(2.1, 2.9, noise("pits", 0.028, 1.0))
    height -= 0.0016 * pits
    cavity = np.clip(1 - 0.75 * rim - 0.5 * pits - 0.10 * np.clip(-grain, 0, 3) * (0.4 + 0.8 * a), 0.15, 1)
    color = color * (1 + grain * (0.05 + 0.10 * a))[..., None] * (0.55 + 0.45 * cavity)[..., None]
    px, py = WIDE / N, LONG / N
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px)
    gy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (2 * py)   # y up
    gx, gy = blur(gx, 0.0006), blur(gy, 0.0008)
    k = 1 / np.sqrt(1 + gx**2 + gy**2)
    rough = np.clip(0.62 + 0.24 * a + 0.03 * grain, 0.4, 0.98)
    return np.dstack([linear_to_srgb(np.clip(color, 0.004, 0.85)), cavity]), np.dstack([-gx * k, -gy * k, rough, cavity])


if __name__ == "__main__":
    from PIL import Image
    c, d = paint()
    im = Image.fromarray((np.clip(c[..., :3], 0, 1) * 255).astype("u1")).resize((700, 1400))
    dd = Image.fromarray((np.clip(np.dstack([d[..., 0] * .5 + .5, d[..., 1] * .5 + .5, d[..., 2]]), 0, 1) * 255).astype("u1")).resize((700, 1400))
    o = Image.new("RGB", (1400, 1400)); o.paste(im, (0, 0)); o.paste(dd, (700, 0)); o.save(".tmp/trees/bark_plane.png")
    print(c[..., :3].mean((0, 1)) * 255)
