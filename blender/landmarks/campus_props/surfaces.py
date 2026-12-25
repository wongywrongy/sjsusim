"""Generated textures of the campus props. All from lib/texgen (our own noise and patterns), nothing from photos."""
import math

import numpy as np

import kit
from kit import texgen

rgb = texgen.rgb


def ribbed_tile():
    """Glazed green wall tile of the arch: long tiles (1 x 0.35 m) in running bond, fine level ribs, dark joints."""
    ts = texgen.tiles(512, nx=2, ny=6, tile=(0.99, 0.342), joint=0.010, colors=("#376f56", "#316851", "#3d775d", "#346d55"),
                      grout="#1f3a30", seed=21, offset=0.5, bevel=0.006, relief=0.004, roughness=0.34, tone=0.03, speckle=0.15)
    h = ts.base.shape[0]
    y = (np.arange(h) + 0.5) / h * ts.meters[1]
    rib = 0.5 - 0.5 * np.cos(2 * math.pi * y / (ts.meters[1] / 36))
    ts.height = ts.height + 0.0035 * rib[:, None]
    ts.base = np.clip(ts.base * (0.90 + 0.10 * rib[:, None, None]), 0, 1)
    return ts


# mural atlas: name -> (x0, y0, x1, y1) in 0..1 of the image, y up; and the size of the panel in meters
MURALS = {"west_l": ((0.00, 0.0, 0.25, 0.625), (1.23, 2.70)), "west_r": ((0.25, 0.0, 0.50, 0.625), (1.23, 2.70)),
          "east_l": ((0.50, 0.0, 0.75, 0.625), (1.23, 2.70)), "east_r": ((0.75, 0.0, 1.00, 0.625), (1.23, 2.70)),
          "jamb": ((0.00, 0.64, 1.00, 1.0), (4.60, 1.95))}
# calm fields only: (bottom, middle, top) colour. The pictures and portraits of the real murals are the artist's
# and are deliberately not shown here.
FIELDS = {"west_l": ("#7d5439", "#a27550", "#c6a27e"), "west_r": ("#785037", "#9e714d", "#c4a07c"),
          "east_l": ("#6a412d", "#8d5f44", "#b58b67"), "east_r": ("#704732", "#936549", "#ba916d"),
          "jamb": ("#5d7486", "#6f8798", "#8a9da8")}


def mosaic(size=1024):
    """Glass mosaic for the niches and the inner jamb: tesserae of about 2.2 cm in slow colour fields."""
    n = size
    img = np.full((n, n, 3), 0.6)
    height = np.zeros((n, n))
    rough = np.full((n, n), 0.45)
    rng = np.random.default_rng(77)
    for name, ((x0, y0, x1, y1), (w, h)) in MURALS.items():
        px0, px1 = int(round(x0 * n)), int(round(x1 * n))
        py0, py1 = int(round((1 - y1) * n)), int(round((1 - y0) * n))
        H, W = py1 - py0, px1 - px0
        X = (np.arange(W) + 0.5) / W * w
        Y = (1 - (np.arange(H) + 0.5) / H) * h
        X, Y = np.meshgrid(X, Y)
        t = 0.030
        # rows bend a little, the way tesserae are laid along a drawing
        yy = Y + 0.05 * np.sin(X * 2.1 + len(name)) * np.sin(Y * 1.7)
        ix, iy, lx, ly = texgen.cells(X, yy, t, t, offset=0.5)
        ident = (ix * 7919 + iy * 104729) % 8192
        tone = rng.normal(0.0, 1.0, 8192)[ident]
        hue = rng.normal(0.0, 1.0, 8192)[ident]
        cloud = texgen.blur(rng.random((H, W)), (W / 7, H / 10))
        cloud = (cloud - cloud.mean()) / (cloud.std() + 1e-9)
        k = np.clip(Y / h + 0.10 * cloud, 0, 1)
        a, b, c = (np.array(rgb(q)) for q in FIELDS[name])
        col = np.where(k[..., None] < 0.5, a + (b - a) * (k[..., None] * 2), b + (c - b) * (k[..., None] * 2 - 1))
        col = col * (1 + 0.085 * tone[..., None]) + np.array([0.022, 0.0, -0.022]) * hue[..., None]
        d = texgen.sd_box(lx, ly, t / 2 - 0.0022, t / 2 - 0.0022)
        m = texgen.cover(d, w / W)[..., None]
        grout = np.array(rgb("#8d8171")) if name != "jamb" else np.array(rgb("#7d8890"))
        img[py0:py1, px0:px1] = grout * (1 - m) + col * m
        height[py0:py1, px0:px1] = 0.0012 * m[..., 0]
    return texgen.TexSet(img, height, rough, (4.92, 4.92))


def mural_uv(name, fx, fy):
    """UV of the point at fractions (fx, fy) of a mural panel."""
    x0, y0, x1, y1 = MURALS[name][0]
    pad = 0.004
    return (x0 + pad + (x1 - x0 - 2 * pad) * fx, y0 + pad + (y1 - y0 - 2 * pad) * fy)


def add_arch(lib):
    lib.add_set("plaster", kit.save_set(texgen.stucco(512, meters=3.0, color="#e6dfcd", seed=31, dash=0.18, mottle=0.03,
                                                         relief=0.002, roughness=0.9), "plaster", base=2))
    lib.add_set("green_tile", kit.save_set(ribbed_tile(), "green_tile", normal=2))
    lib.add_set("mosaic", kit.save_set(mosaic(), "mosaic", normal=0))


def add_paving(lib):
    """One pale slab texture for the plaza, tinted per field."""
    s = texgen.tiles(512, nx=8, ny=8, tile=(0.294, 0.294), joint=0.006, colors=("#f0ede5", "#ebe8e0", "#f4f1e9", "#e8e4dc"),
                     grout="#a39c90", seed=41, bevel=0.004, relief=0.002, roughness=0.8, tone=0.05, speckle=0.35)
    f = kit.save_set(s, "slab", normal=2)
    lib.add_set("slab_ochre", f, tint="#cdb277")
    lib.add_set("slab_turquoise", "slab_ochre", tint="#58ada6")
    lib.add_set("slab_cream", "slab_ochre", tint="#e2dac8")
    return lib


def add_stone(lib):
    """Pale sand coloured cast stone of the fountains."""
    lib.add_set("cast_stone", kit.save_set(texgen.concrete(512, meters=2.0, color="#d0c2a0", seed=51, mottle=0.10, pits=0.7,
                                                              relief=0.0012, roughness=0.8), "cast_stone", normal=2))


def add_cube(lib):
    """The seat cubes: twelve props with a texture each, so a small one without a normal map."""
    lib.add_set("cube_stone", kit.save_set(texgen.concrete(256, meters=1.0, color="#9f9488", seed=52, mottle=0.10, pits=0.7, relief=0.0012,
                                                           roughness=0.8), "cube_stone", normal=0))


def add_flagstone(lib):
    """Stamped slate-like slabs round the paseo fountain, grey with a little pink."""
    s = texgen.tiles(512, nx=5, ny=8, tile=(0.594, 0.3687), joint=0.0063, colors=("#8f8983", "#9a8c86", "#a3948b", "#857f7b", "#978a80"),
                     grout="#57524e", seed=61, offset=0.5, bevel=0.012, relief=0.004, roughness=0.78, tone=0.09, speckle=0.6)
    n = texgen.fbm(512, 9, 5, 62) - 0.5
    s.height = s.height + 0.006 * n
    s.base = np.clip(s.base * (1 + 0.18 * n[..., None]), 0, 1)
    lib.add_set("flagstone", kit.save_set(s, "flagstone", normal=2))


def add_lawn_pad(lib):
    """Concrete unit paving of the Tower Lawn fountain (laid in rings by the mesh UVs)."""
    s = texgen.tiles(512, nx=6, ny=8, tile=(0.294, 0.194), joint=0.006, colors=("#b9b4ab", "#aba69e", "#c4beb3", "#b1a89e"),
                     grout="#7c776f", seed=71, offset=0.5, bevel=0.006, relief=0.003, roughness=0.85, tone=0.05, speckle=0.5)
    lib.add_set("ring_paver", kit.save_set(s, "ring_paver", normal=2))


def add_gate(lib):
    lib.add_set("precast", kit.save_set(texgen.concrete(512, meters=3.0, color="#c3b5a4", seed=81, mottle=0.05, pits=0.5, relief=0.0014,
                                                           roughness=0.86), "precast", base=2, normal=0))
    lib.add_set("gate_brick", kit.save_set(texgen.brick(256, across=4, courses=12, colors=("#7d3a2f", "#70332a", "#884336", "#692f28",
                                                                                              "#813e33"),
                                                           mortar="#7f6257", seed=82), "gate_brick", normal=2))
    lib.glass("glass", color="#54646c", roughness=0.12)


def add_water(lib):
    """Still water: opaque, dark and smooth. The water system replaces it on the objects named water_..."""
    lib.flat("water", "#3f5a57", roughness=0.05)


def add_bowl(lib):
    """Pale green cast stone with run-off streaks, for the Silva bowl. u goes round, v up."""
    n = 256
    streak = texgen.fbm((n, n), (28, 2), 4, 91) - 0.5
    cloud = texgen.fbm((n, n), 4, 4, 92) - 0.5
    c = np.ones((n, n, 1)) * np.array(rgb("#bcc4a6"))
    c = c * (1 + 0.22 * streak[..., None] + 0.10 * cloud[..., None])
    c = texgen.paint(c, "#b59a68", np.clip(1.6 * (texgen.fbm((n, n), (17, 1), 3, 93) - 0.52), 0, 0.35))
    lib.add_set("bowl_stone", kit.save_set(texgen.TexSet(c, 0.0006 * streak, 0.6, (1.4, 0.8)), "bowl_stone", normal=2))
