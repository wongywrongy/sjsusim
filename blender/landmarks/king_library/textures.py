"""Images of the King Library, all computed with numpy: precast panels, split-face block, two swatch palettes.

    precast   one storey (4.4 m) by two panels (2 x 4.90 m). Horizontal joints at 0.62 m and 3.60 m above the floor, where
              the photos show them: at the sill of the stepped windows and at the window heads.
    block     red-brown split-face masonry, 0.40 x 0.20 m units.
    paint     palette of the opaque flat colours (kit.PAINT) with roughness, metalness and glow.
    glass     palette of the glass tints and door frames (kit.GLASS) with opacity.
"""
import os

import numpy as np

import kit
from lib import texgen as tg

PRECAST_M = (2 * kit.PANEL, 4.40)
JOINT = 0.016
SW = 16                                 # pixels per swatch: one WebP block, so neighbours never bleed


def precast(size=(2048, 1024), seed=21):
    mw, mh = PRECAST_M
    U, V = tg.grid(size)
    px = mw / size[0]
    c = np.array(tg.rgb("#ddd5c8"))
    macro = tg.fbm(size, (4, 2), 4, seed) - 0.5
    mid = tg.fbm(size, (40, 18), 3, seed + 7) - 0.5
    fine = tg.fbm(size, (size[0] // 4, size[1] // 4), 2, seed + 19) - 0.5
    grit = tg.smoothstep(0.62, 0.86, tg.fbm(size, (size[0] // 3, size[1] // 3), 2, seed + 31))      # dark sand grains
    shade = 1.0 + 0.022 * macro + 0.020 * mid + 0.075 * fine - 0.10 * grit + np.where(U < 0.5, 0.006, -0.006)
    height = 0.0007 * fine + 0.0004 * mid
    y = V * mh
    d = np.full_like(U, 9.0)
    for u in (0.0, 0.5, 1.0):
        d = np.minimum(d, np.abs(U - u) * mw)
    for z in (0.62, 3.60):
        d = np.minimum(d, np.abs(y - z))
        shade *= 1.0 - 0.018 * np.exp(-np.clip(z - y, 0.0, 9.0) / 0.16) * (y < z)       # faint run-off under a joint
    j = 1.0 - tg.smoothstep(JOINT / 2 - 0.4 * px, JOINT / 2 + 0.9 * px, d)
    shade *= 1.0 - 0.42 * j
    height = height - 0.007 * j
    return tg.TexSet(c[None, None, :] * shade[:, :, None], height, 0.86, PRECAST_M)


def block(size=(1024, 512), seed=31):
    mw, mh = kit.BLOCK_TILE
    U, V = tg.grid(size)
    ix, iy, lx, ly = tg.cells(U * mw, V * mh, 0.40, 0.20, 0.5)
    nx, ny = int(round(mw / 0.40)), int(round(mh / 0.20))
    rng = np.random.default_rng(seed)
    tone = rng.normal(0.0, 1.0, (ny, nx))[iy % ny, ix % nx]
    hue = rng.normal(0.0, 1.0, (ny, nx))[iy % ny, ix % nx]
    rough = tg.fbm(size, (36, 18), 5, seed + 3) - 0.5
    fine = tg.fbm(size, (size[0] // 5, size[1] // 5), 2, seed + 5) - 0.5
    d = -tg.sd_box(lx, ly, 0.195, 0.095)
    px = mw / size[0]
    face = tg.smoothstep(0.0, 2.5 * px, d)
    c = np.array(tg.rgb("#713e31"))[None, None, :] * (1.0 + 0.07 * tone + 0.42 * rough + 0.22 * fine)[:, :, None]
    c = c * np.dstack([1.0 + 0.02 * hue, np.ones_like(hue), 1.0 - 0.03 * hue])
    mortar = np.array(tg.rgb("#77675b"))[None, None, :] * (1.0 + 0.2 * fine)[:, :, None]
    base = mortar * (1.0 - face[:, :, None]) + c * face[:, :, None]
    height = (0.020 * rough + 0.004 * fine) * face + 0.012 * tg.smoothstep(0.0, 0.03, d)
    return tg.TexSet(base, height, 0.94, kit.BLOCK_TILE)


def palette(table, kind):
    """-> {"base": HxWx3 or 4, "orm": HxWx3, "glow": HxWx3}; the colour of every swatch in table order."""
    n = kit.CELLS * SW
    base = np.zeros((n, n, 4))
    orm = np.zeros((n, n, 3))
    glow = np.zeros((n, n, 3))
    base[:, :] = (0.5, 0.5, 0.5, 1.0)
    orm[:, :] = (1.0, 0.8, 0.0)
    for i, (name, row) in enumerate(table.items()):
        r, q = i // kit.CELLS, i % kit.CELLS
        at = (slice(r * SW, r * SW + SW), slice(q * SW, q * SW + SW))
        if kind == "paint":
            col, rough, metal, g = row
            alpha = 1.0
            glow[at] = tuple(x * g for x in tg.rgb(col))
        else:
            col, alpha, rough, metal = row
        base[at] = (*tg.rgb(col), alpha)
        orm[at] = (1.0, rough, metal)
    return {"base": base if kind == "glass" else base[:, :, :3], "orm": orm, "glow": glow}


def write(folder):
    """Write every image; returns the file table materials.py wants. Same bytes every run."""
    f = {}
    ts = precast()
    f["precast"] = {"base": tg.write_png(os.path.join(folder, "precast_base.png"), ts.base),
                    "normal": tg.write_png(os.path.join(folder, "precast_normal.png"), precast((1024, 512)).normal(1.0))}
    f["precast_far"] = {"base": tg.write_png(os.path.join(folder, "precast_far_base.png"), precast((1024, 512)).base)}
    tb = block()
    f["block"] = {"base": tg.write_png(os.path.join(folder, "block_base.png"), tb.base),
                  "normal": tg.write_png(os.path.join(folder, "block_normal.png"), tb.normal(1.0))}
    for name, table in (("paint", kit.PAINT), ("glass", kit.GLASS)):
        p = palette(table, name)
        f[name] = {"base": tg.write_png(os.path.join(folder, name + "_base.png"), p["base"]),
                   "orm": tg.write_png(os.path.join(folder, name + "_orm.png"), p["orm"])}
        if name == "paint":
            f[name]["glow"] = tg.write_png(os.path.join(folder, "paint_glow.png"), p["glow"])
    return f
