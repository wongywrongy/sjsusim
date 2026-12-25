"""Procedural textures and materials of the Engineering building. Everything is numpy from fixed seeds; nothing comes from photographs.

Surfaces with a texture get their own material; every flat colour shares one small palette image, so the building stays within
ten draw calls. The far model uses the palette only.
"""
import os

import numpy as np

from lib import mats, texgen as T

# flat colours: name -> (sRGB, roughness, metallic)
PAL = {
    "white":     ("#e3e2dc", 0.55, 0.0),    # columns, spandrels, fascia panels
    "white2":    ("#cfcec8", 0.60, 0.0),    # soffits, panel joints
    "frame":     ("#dcdcd2", 0.45, 0.0),    # 1988 glazing bars
    "sash":      ("#e6e3da", 0.50, 0.0),    # 1962 window frames
    "alu":       ("#a7abab", 0.38, 0.6),
    "steel":     ("#c4c8ca", 0.22, 0.95),   # exhaust pipes
    "maroonpt":  ("#5a2028", 0.50, 0.0),
    "joint":     ("#8f877d", 0.90, 0.0),
    "louvre":    ("#8d8a82", 0.60, 0.0),
    "louvredk":  ("#4b4a47", 0.75, 0.0),
    "dark":      ("#17191a", 0.85, 0.0),
    "door":      ("#6d7170", 0.50, 0.1),
    "doorw":     ("#d9d6cc", 0.50, 0.0),
    "blind":     ("#a9ada6", 0.30, 0.0),    # roller blinds behind glass
    "curtain":   ("#6fa39b", 0.22, 0.0),    # drawn curtains behind the green glass
    "spandrel":  ("#5f7f88", 0.16, 0.25),   # solid glazing rows
    "letter":    ("#c9cac8", 0.35, 0.5),
    "letterw":   ("#e9e7e1", 0.50, 0.0),
    "lamp":      ("#f3ead2", 0.40, 0.0),
    # stand-ins for the textured surfaces in the far model
    "tile":      ("#b3a598", 0.60, 0.0),
    "tilelt":    ("#c5b8aa", 0.60, 0.0),
    "brick":     ("#8a4c3e", 0.88, 0.0),
    "cream":     ("#d2c9b9", 0.90, 0.0),
    "taupe":     ("#847b6c", 0.90, 0.0),
    "maroon":    ("#4e2730", 0.90, 0.0),
    "roof":      ("#a5a29a", 0.95, 0.0),
    "glass":     ("#1d2a30", 0.08, 0.85),
    "teal":      ("#2f5c60", 0.08, 0.80),
}
CELLS = 6
INDEX = {k: i for i, k in enumerate(PAL)}
TEXTURED = ("tile", "tilelt", "brick", "cream", "taupe", "maroon", "roof")
GLASS = ("glass", "teal")

TILE_M = 4.4                # one texture = 22 x 22 tiles of 0.2 m = half a storey's joints
SIZE = {"tile": (TILE_M, TILE_M), "tilelt": (TILE_M, TILE_M), "cream": (3.0, 3.0), "taupe": (3.0, 3.0), "maroon": (3.0, 3.0), "roof": (4.0, 4.0)}


def cell_uv(name):
    i = INDEX[name]
    return ((i % CELLS + 0.5) / CELLS, 1.0 - (i // CELLS + 0.5) / CELLS)


def _tile(size=1024):
    """Glazed 0.2 m wall tiles with pale grout; a wider pale joint every 2.2 m up and every 4.4 m along (joint at z = 1.3 + 2.2 k)."""
    ts = T.tiles(size, 22, 22, tile=(0.194, 0.194), joint=0.006, colors=("#cdbfb1", "#c8baac", "#d1c4b6", "#cabdb0"), grout="#d9d0c3",
                 seed=41, bevel=0.003, relief=0.0016, roughness=0.42, tone=0.018, speckle=0.35)
    U, V = T.grid(size)
    x, z = U * TILE_M, V * TILE_M
    px = TILE_M / size

    def line(d, w):
        return np.clip((w / 2 + 0.6 * px - d) / (1.2 * px), 0.0, 1.0)

    zz = np.abs((z - 1.3 + 1.1) % 2.2 - 1.1)
    xx = np.minimum(x, TILE_M - x)
    m = np.maximum(line(zz, 0.022), line(xx, 0.018))
    base = ts.base * (1.0 - m[..., None]) + np.array(T.rgb("#e2dacd")) * m[..., None]
    shade = np.exp(-np.abs(zz - 0.02) / 0.012) * 0.10 * (1.0 - m)
    base *= 1.0 - shade[..., None]
    height = ts.height * (1.0 - m) - 0.0012 * m
    rough = np.where(m > 0.5, 0.85, ts.rough)
    return T.TexSet(base, height, rough, (TILE_M, TILE_M))


def _palette(folder):
    n = 16
    base = np.zeros((CELLS * n, CELLS * n, 3))
    orm = np.zeros_like(base)
    for k, (c, r, m) in PAL.items():
        i = INDEX[k]
        a, b = (i // CELLS) * n, (i % CELLS) * n
        base[a:a + n, b:b + n] = T.rgb(c)
        orm[a:a + n, b:b + n] = (1.0, r, m)
    return T.write_png(os.path.join(folder, "palette_base.png"), base), T.write_png(os.path.join(folder, "palette_orm.png"), orm)


def make(folder, keep=False):
    """Write the images (unless keep) and return {name: files}."""
    p = lambda *a: os.path.join(folder, "_".join(a) + ".png")  # noqa: E731
    if not keep or not os.path.exists(p("palette", "base")):
        T.save_set(_tile(), folder, "tile")
        T.save_set(T.brick(1024, 10, 30, brick=(0.292, 0.066), joint=0.012, colors=("#99523f", "#8c4838", "#a35c47", "#80402f", "#9a5a48"), mortar="#c3b6a6",
                           seed=42, tone=0.07), folder, "brick")
        T.save_set(T.stucco(512, 3.0, "#ffffff", 43, grain=1.0, dash=0.25, mottle=0.035, relief=0.0014), folder, "stucco")
        T.save_set(T.gravel(512, 4.0, "#aaa79f", 44, stone=0.03, tone=0.10), folder, "roof", normal=False)
        _palette(folder)
    out = {k: {"base": p(k, "base"), "normal": p(k, "normal")} for k in ("tile", "brick", "stucco")}
    out["roof"] = {"base": p("roof", "base"), "normal": None}
    out["palette"] = {"base": p("palette", "base"), "orm": p("palette", "orm")}
    return out


BRICK_M = (10 * 0.304, 30 * 0.078)
SIZE["brick"] = BRICK_M


def materials(files, far=False):
    sfx = "_far" if far else ""
    out = {"paint": mats.pbr("eng_paint" + sfx, base=files["palette"]["base"], orm=files["palette"]["orm"])}
    if far:
        return out
    s = files["stucco"]
    out["tile"] = mats.pbr("eng_tile", base=files["tile"]["base"], normal=files["tile"]["normal"], tint="#e4dfd9", roughness=0.50)
    out["tilelt"] = mats.pbr("eng_tile_light", base=files["tile"]["base"], normal=files["tile"]["normal"], roughness=0.55)
    out["brick"] = mats.pbr("eng_brick", base=files["brick"]["base"], normal=files["brick"]["normal"], roughness=0.9)
    for k in ("cream", "taupe", "maroon"):
        out[k] = mats.pbr("eng_" + k, base=s["base"], normal=s["normal"], tint=PAL[k][0], roughness=0.9)
    out["roof"] = mats.pbr("eng_roof", base=files["roof"]["base"], roughness=0.95)
    out["glass"] = mats.glass("eng_glass", *PAL["glass"])
    out["teal"] = mats.glass("eng_glass_green", *PAL["teal"])
    return out
