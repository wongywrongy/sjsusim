"""Bark pictures, one square layer per kind: color with cavity shade as alpha, and (normal x, normal y, roughness, cavity).

One picture covers a strip of trunk twice as high as wide (about 1.1 x 2.2 m), so its pixels are twice as high as wide too:
that way bark and leaves share one texture array.
"""
from pathlib import Path

import numpy as np

from .core import linear_to_srgb, rng, smooth, srgb_to_linear, value_noise
from .images import blur, read_rgba, shrink

SOURCES = Path(__file__).resolve().parents[1] / "sources" / "bark"
W, H = 2048, 2048
ORDER = ["sycamore", "fissured", "zelkova", "oak", "smooth", "redwood", "cypress", "pine", "palm", "date", "foot", "boots"]

# file, wanted average color (sRGB 0..255), contrast, saturation
BARK = {
    "sycamore": ("japanese_sycamore", (126, 120, 104), 1.0, 1.0),
    "fissured": ("bark_willow_02", (112, 100, 86), 0.95, 0.9),
    "zelkova": ("japanese_zelkova_bark", (128, 110, 92), 1.0, 0.8),
    "oak": ("jolcham_oak_bark_01", (92, 86, 76), 0.8, 0.55),
    "smooth": ("chinese_hackberry_bark", (186, 162, 136), 0.65, 0.9),
    "redwood": ("metasequoia_bark", (118, 82, 62), 0.9, 0.85),
    "cypress": ("chinese_cedar_bark", (104, 86, 70), 0.9, 0.8),
    "pine": ("knotted_pine_bark", (106, 98, 88), 0.9, 0.6),
    "palm": ("palm_tree_bark", (102, 90, 78), 1.0, 0.8),
    "date": ("palm_bark", (108, 92, 74), 0.9, 0.8),
    # Paseo de Cesar Chavez: the smooth dark lower trunk, and the leaf bases above it
    "foot": ("palm_bark", (66, 52, 43), 1.25, 1.0),
    "boots": ("palm_bark", (108, 88, 70), 0.9, 1.0),
}


def fit_layer(im):
    """The sources are stored at half height. Those that cover only half the length are stacked twice."""
    assert im.shape[1] == W, im.shape
    return im if im.shape[0] == H else np.concatenate([im, im])


def grade(rgb, target, contrast, saturation):
    goal = srgb_to_linear(np.array(target) / 255)
    mean = rgb.mean((0, 1))
    rel = np.clip(rgb / mean, 0.03, 8) ** contrast
    lum = rel.mean(-1, keepdims=True)
    rel = lum + (rel - lum) * saturation
    return np.clip(rel / rel.mean((0, 1)) * goal, 0.004, 0.85)


BOOTS = (8, 26)  # leaf bases per layer, around and along: 1.3 m x 2.6 m. palm.py maps its modelled ones onto these


def date_scars(color, data, across=7, rows=30, deep=1.0):
    """The diamond scars that leaf stalks leave on a palm trunk, wound around it. Date palms: 1.4 m around, 2.8 m along."""
    kx, ky = W / 512, H / 1024  # everything below is in steps of 2.7 mm
    y, x = np.mgrid[0:H, 0:W].astype(float)
    x, y = x / kx, y / ky
    p = np.stack([x.ravel() / 40, y.ravel() / 40, np.zeros(H * W)], 1)
    wob = value_noise(p, 5, 2).reshape(H, W)
    u, v = (x + 5 * wob) / 512 * across, (y + 4 * wob) / 1024 * rows
    best = np.full((H, W), -9.0)
    cy = np.zeros((H, W))
    pick = np.zeros((H, W))
    r = rng("date scars")
    tone = r.normal(0, 1, (rows + 2, across + 2))
    for dr in (-1, 0, 1):
        row = np.floor(v) + dr
        shift = np.mod(row, 2) * 0.5
        for dc in (-1, 0, 1):
            col = np.floor(u - shift) + dc
            fx, fy = u - shift - col - 0.5, v - row - 0.5
            d = 1 - np.abs(fx) / 0.52 - np.abs(fy) / 1.02
            hit = d > best
            best = np.where(hit, d, best)
            cy = np.where(hit, fy, cy)
            pick = np.where(hit, tone[np.mod(row, rows).astype(int), np.mod(col, across).astype(int)], pick)
    inside = smooth(0.03, 0.20, best)
    height = inside * (0.55 - 0.45 * cy) + 0.05 * wob  # each stub leans out at its lower edge
    height = blur(height, 2)
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 9 * kx
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 9 * ky
    n = np.stack([-gx, gy], -1)
    data[..., :2] = np.clip(data[..., :2] * 0.7 + n * 0.8, -0.95, 0.95)
    data[..., 3] *= 0.45 + 0.55 * smooth(0.0, 0.3, best)
    shade = (0.42 / deep + (1.14 - 0.42 / deep) * inside) * (1 + 0.13 * deep * pick * inside)
    if deep > 1:  # a fan palm's stubs are split at the top and bleached at the edges
        shade *= 1 + 0.35 * smooth(0.0, -0.45, cy) * inside
    color *= shade[..., None]
    color *= 1 + 0.18 * inside[..., None] * np.array([1.0, 0.72, 0.35])
    return color, data


def layer(name):
    """(color sRGB rgb + cavity, data) as (H, W, 4) arrays. data = normal x, normal y in -1..1 (x right, y up), roughness, cavity."""
    file, target, contrast, sat = BARK[name]
    rgb = srgb_to_linear(read_rgba(SOURCES / f"{file}_color.jpg")[..., :3].astype(np.float64))
    nrm = read_rgba(SOURCES / f"{file}_normal.jpg")[..., :3].astype(np.float64) * 2 - 1
    arm = read_rgba(SOURCES / f"{file}_arm.jpg")[..., :3].astype(np.float64)
    color = grade(fit_layer(rgb), target, contrast, sat)
    data = np.dstack([fit_layer(nrm)[..., :2], fit_layer(arm)[..., 1:2], fit_layer(arm)[..., 0:1]])
    if name == "date":
        color, data = date_scars(color, data)
    if name == "boots":
        color, data = date_scars(color, data, *BOOTS, 2.0)
    return np.dstack([linear_to_srgb(color), np.clip(data[..., 3], 0, 1)]), data
