"""Small shared helpers: seeded randomness, vectors, color. Blender axes: +X east, +Y north, +Z up, meters."""
import zlib

import numpy as np

UP = np.array([0.0, 0.0, 1.0])
GOLDEN = np.pi * (3 - np.sqrt(5))


def rng(*key):
    """A generator that depends only on its name, so every run gives the same tree."""
    return np.random.default_rng(zlib.crc32("/".join(str(k) for k in key).encode()))


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def rotate(v, axis, angle):
    """Rotate v (n,3) about unit axis (n,3 or 3) by angle (n or scalar)."""
    v, axis = np.asarray(v, float), np.asarray(axis, float)
    a = np.asarray(angle, float)[..., None]
    return v * np.cos(a) + np.cross(axis, v) * np.sin(a) + axis * np.sum(axis * v, -1, keepdims=True) * (1 - np.cos(a))


def side_of(d, up=UP):
    """A unit vector at right angles to d, horizontal where that is possible."""
    d = np.asarray(d, float)
    s = np.cross(d, np.broadcast_to(up, d.shape))
    n = np.linalg.norm(s, axis=-1, keepdims=True)
    alt = np.cross(d, np.broadcast_to([1.0, 0.0, 0.0], d.shape))
    return unit(np.where(n < 1e-3, alt, s))


def random_dirs(r, n):
    v = r.normal(size=(n, 3))
    return unit(v)


def sphere_dirs(n):
    """n evenly spread directions."""
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    a = i * GOLDEN * 1.0
    s = np.sqrt(1 - z * z)
    return np.stack([s * np.cos(a), s * np.sin(a), z], 1)


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def value_noise(p, seed, octaves=3):
    """Cheap smooth noise in about [-1, 1] at points p (n,3); one lattice cell per unit."""
    p = np.asarray(p, float)
    out, amp, total = np.zeros(len(p)), 1.0, 0.0
    for o in range(octaves):
        q = p * 2**o + 37.7 * o + (seed % 1013) * 0.731
        i = np.floor(q).astype(np.int64)
        f = q - i
        f = f * f * (3 - 2 * f)
        acc = np.zeros(len(p))
        for c in range(8):
            d = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
            k = i + d
            h = (k[:, 0] * 374761393 + k[:, 1] * 668265263 + k[:, 2] * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
            h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
            h = (h ^ (h >> 16)) & 0xFFFF
            w = np.prod(np.where(d == 1, f, 1 - f), axis=1)
            acc += w * (h / 32767.5 - 1)
        out += amp * acc
        total += amp
        amp *= 0.5
    return out / total
