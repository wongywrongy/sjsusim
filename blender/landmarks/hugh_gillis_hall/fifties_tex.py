"""Textures of the two 1950s halls (Hugh Gillis Hall, Dudley Moorhead Hall), drawn with numpy, no photographs.

Neutral light sets that build.py tints per material, so several colours share one image:
    stucco   the plaster grain of Dwight Bentel Hall (same generator, same 4.2 m), light grey
    smooth   floated cement: slabs, louvres, steps, roofs, white facing panels
    block    painted concrete block with faint joints
    panel    red-brown facing panels with white joints, 4 x 3 panels per image (UVs count panels, not meters)
    atlas    window panes with blinds, ceiling lights and stair screens, plus flat colour swatches
"""
import os

import numpy as np

from lib import texgen as tg

A = 1024                       # atlas size
PW, PH = 240, 340              # one pane picture
PICS = ["dark1", "dark2", "light1", "vblind", "vopen", "hblind", "hhalf", "shade", "screen", "stair", "door", "far"]
#            colour     rough  metal
SWATCHES = {
    "white": ("#dfe2e1", 0.60, 0.0), "alu": ("#a9adac", 0.42, 0.35), "steel": ("#8f9593", 0.40, 0.6), "redframe": ("#66382e", 0.55, 0.0), "reddoor": ("#7e3a2c", 0.50, 0.0),
    "greydoor": ("#8f9596", 0.50, 0.1), "kick": ("#6f7576", 0.45, 0.3), "bronze": ("#4b4133", 0.45, 0.7), "letter": ("#cfd1cf", 0.45, 0.15), "dark": ("#100f0e", 1.0, 0.0),
    "coping": ("#6b6c69", 0.65, 0.2), "lamp": ("#e8dfc6", 0.35, 0.0), "lampbody": ("#4a463d", 0.6, 0.2), "rail": ("#4d4742", 0.45, 0.6), "terrazzo": ("#a08a80", 0.75, 0.0),
    "signbrown": ("#6b523d", 0.55, 0.2), "grille": ("#7d7467", 0.7, 0.1), "unit": ("#b9b5a8", 0.6, 0.1), "soffit": ("#bdb5a6", 0.9, 0.0), "redwall": ("#5a3a36", 0.7, 0.0),
    "ochreS": ("#997b58", 0.95, 0.0), "blueplate": ("#2b5fa6", 0.5, 0.0), "roofS": ("#c9c9c5", 0.9, 0.0), "whitewall": ("#dcdfdd", 0.9, 0.0), "creamS": ("#cbc3b2", 0.9, 0.0)}
SX, SY, SN, SS = 966, 0, 1, 40


def _uv(x, y):
    return x / A, 1.0 - y / A


def swatch_uvs():
    return {n: _uv(SX + 28, SY + (i + 0.5) * SS) for i, n in enumerate(SWATCHES)}


def pictures():
    out = {}
    for i, n in enumerate(PICS):
        x, y = (i % 4) * PW, (i // 4) * PH
        a, b = _uv(x + 2, y + PH - 2), _uv(x + PW - 2, y + 2)
        out[n] = (a[0], a[1], b[0], b[1])
    return out


def _pane(name, seed):
    """Base colour, roughness and metal of one pane, 1.2 x 1.7 m."""
    x, y = np.meshgrid((np.arange(PW) + 0.5) / PW * 1.2, (PH - np.arange(PH) - 0.5) / PH * 1.7)
    n1 = tg.fbm((PW, PH), 3, 3, seed)
    rgb = np.ones((PH, PW, 3)) * np.array(tg.rgb("#232c31")) * (0.75 + 0.5 * n1[:, :, None])
    rgb *= (0.70 + 0.45 * (y / 1.7))[:, :, None]
    metal = np.full((PH, PW), 0.55)
    rough = np.full((PH, PW), 0.06)
    px = 1.2 / PW

    def box(x0, x1, y0, y1, col, k=1.0):
        m = np.clip((x - x0) / px + .5, 0, 1) * np.clip((x1 - x) / px + .5, 0, 1) * np.clip((y - y0) / px + .5, 0, 1) * np.clip((y1 - y) / px + .5, 0, 1) * k
        rgb[:] = rgb * (1 - m[:, :, None]) + np.array(tg.rgb(col)) * m[:, :, None]
        metal[:] = metal * (1 - m)
        return m

    def light(x0, y0, x1, y1, w):
        t = np.clip(((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
        d = np.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0))
        m = (np.clip((w - d) / px + .5, 0, 1) * 0.8 + 0.16 * np.exp(-(d / (4 * w)) ** 2))[:, :, None]
        rgb[:] = rgb * (1 - m) + np.array(tg.rgb("#e9dfb4")) * m

    def slats(vertical, z0, col, pitch, gap, seed2):
        q = (x if vertical else y) / pitch
        f = q - np.floor(q)
        tone = 0.86 + 0.20 * np.random.default_rng(seed2).random(200)[np.floor(q).astype(int) % 200]
        m = (f < 1 - gap) * (y > z0)
        c = np.array(tg.rgb(col))[None, None, :] * (tone * (0.80 + 0.28 * np.sin(np.pi * np.clip(f / (1 - gap), 0, 1))))[:, :, None] * (0.86 + 0.14 * y / 1.7)[:, :, None]
        rgb[:] = np.where(m[:, :, None], c, rgb)
        metal[:] = np.where(m, 0.0, metal)
        rough[:] = np.where(m, 0.16, rough)

    if name == "dark2":
        box(0.0, 1.2, 0.0, 0.42, "#39372f", 0.8)
        box(0.15, 0.50, 0.42, 0.70, "#4d4a42", 0.8)
    if name == "light1":
        light(0.15, 1.42, 0.95, 1.55, 0.030)
        light(0.45, 1.18, 0.95, 1.25, 0.018)
        box(0.0, 1.2, 0.0, 0.30, "#3d3a34", 0.7)
    if name == "vblind":
        slats(True, -1, "#b9b5a3", 0.088, 0.03, seed)
    if name == "vopen":
        slats(True, -1, "#aeaa98", 0.088, 0.42, seed)
    if name == "hblind":
        slats(False, -1, "#aeaca0", 0.032, 0.16, seed)
    if name == "hhalf":
        slats(False, 0.78, "#b2b0a4", 0.032, 0.16, seed)
        box(0.0, 1.2, 0.745, 0.785, "#c9c6ba")
    if name == "shade":
        box(0.0, 1.2, 0.62, 1.7, "#b7b09b")
        box(0.0, 1.2, 0.60, 0.63, "#8b8674")
    if name == "stair":
        light(0.10, 1.30, 0.80, 1.52, 0.035)
        box(0.0, 1.2, 0.0, 0.16, "#8d8576", 0.8)
        box(0.72, 1.2, 0.16, 1.7, "#5c564a", 0.55)
    if name == "screen":           # stair railing: overlapping squares of flat bar
        bars = np.zeros_like(x)
        p = 0.24
        for ox, oy in ((0, 0), (p / 2, p / 2)):
            lx = np.abs((x + ox) / p - np.round((x + ox) / p)) * p
            ly = np.abs((y + oy) / p - np.round((y + oy) / p)) * p
            d = np.abs(np.maximum(lx, ly) - 0.078)
            bars = np.maximum(bars, np.clip((0.0085 - d) / px + .5, 0, 1))
        rgb[:] = rgb * (1 - bars[:, :, None]) + np.array(tg.rgb("#c3c2b8")) * bars[:, :, None]
        metal[:] = metal * (1 - bars)
        box(0.0, 1.2, 1.655, 1.7, "#b9b8ae")
    if name == "door":
        box(0.0, 1.2, 0.0, 0.5, "#4a463c", 0.6)
        light(0.55, 1.35, 0.62, 1.62, 0.03)
    if name == "far":              # two panes with their frame, for the far model
        slats(True, 0.55, "#8f8c80", 0.09, 0.03, seed)
        rgb[:] *= np.where(x < 0.6, 1.0, 0.62)[:, :, None]
        for a in (0.0, 0.6, 1.2):
            box(a - 0.035, a + 0.035, 0, 1.7, "#a9adac")
        for a in (0.0, 0.5, 1.7):
            box(0, 1.2, a - 0.035, a + 0.035, "#a9adac")
    return np.clip(rgb, 0, 1), rough, metal


def atlas():
    base, rough, metal = np.zeros((A, A, 3)), np.full((A, A), 0.8), np.zeros((A, A))
    for i, n in enumerate(PICS):
        x, y = (i % 4) * PW, (i // 4) * PH
        b, r, m = _pane(n, 60 + i)
        base[y:y + PH, x:x + PW], rough[y:y + PH, x:x + PW], metal[y:y + PH, x:x + PW] = b, r, m
    for i, (c, r, m) in enumerate(SWATCHES.values()):
        y = SY + i * SS
        base[y:y + SS, SX:], rough[y:y + SS, SX:], metal[y:y + SS, SX:] = tg.rgb(c), r, m
    return base, np.dstack([np.ones_like(rough), rough, metal])


def panels(seed=71):
    """4 x 3 facing panels, each 1.2 x 1.7 m: red-brown, faintly uneven, white joints."""
    w, h = 1024, 1024
    U, V = tg.grid((w, h))
    X, Y = U * 4.8, V * 5.1
    ix, iy, lx, ly = tg.cells(X, Y, 1.2, 1.7)
    rng = np.random.default_rng(seed)
    tone = (0.93 + 0.14 * rng.random(12))[(ix % 4 + 4 * (iy % 3)).astype(int)]
    fine, blot = tg.fbm((w, h), 200, 2, seed + 1), tg.fbm((w, h), 6, 4, seed + 2)
    base = np.array(tg.rgb("#5a3a36"))[None, None, :] * (tone * (0.95 + 0.06 * fine + 0.10 * (blot - 0.5)))[:, :, None]
    d = np.minimum(0.6 - np.abs(lx), 0.85 - np.abs(ly))
    j = 1 - tg.smoothstep(0.008, 0.014, d)
    base = base * (1 - j[:, :, None]) + np.array(tg.rgb("#c9c2ba")) * j[:, :, None]
    return tg.TexSet(np.clip(base, 0, 1), 0.0010 * fine - 0.003 * j, 0.62 + 0.25 * j, (1.0, 1.0))


def half(a, k=2):
    h, w = a.shape[:2]
    return a.reshape(h // k, k, w // k, k, *a.shape[2:]).mean(axis=(1, 3))


def make(folder):
    os.makedirs(folder, exist_ok=True)
    p = lambda n: os.path.join(folder, n)                      # noqa: E731
    b, o = atlas()
    tg.write_png(p("atlas_base.png"), b)
    tg.write_png(p("atlas_orm.png"), half(o))
    st = tg.stucco(size=1024, meters=4.2, color="#f2f2f2", seed=41, dash=0.55, grain=0.8, mottle=0.05, relief=0.006, roughness=0.95)
    tg.save_set(st, folder, "stucco")
    tg.write_png(p("stucco_normal.png"), half(st.normal()))
    sm = tg.concrete(size=512, meters=3.0, color="#f0f0f0", seed=47, mottle=0.06, pits=0.25)
    tg.save_set(sm, folder, "smooth")
    bl = tg.concrete(size=512, meters=(3.2, 3.2), color="#f0f0f0", seed=49, mottle=0.05, pits=0.3, joints=(0.4, 0.2), joint_width=0.008)
    bl.base = np.clip(bl.base + (np.array(tg.rgb("#f0f0f0")) - bl.base) * 0.62, 0, 1)      # painted over: joints stay faint
    tg.save_set(bl, folder, "block")
    tg.save_set(panels(), folder, "panel")


METERS = {"stucco": (4.2, 4.2), "smooth": (3.0, 3.0), "block": (3.2, 3.2), "panel": (4.8, 5.1)}
ROUGH = {"stucco": 0.94, "smooth": 0.86, "block": 0.9, "panel": 0.6}


def files(folder, name, far=False):
    p = lambda n: os.path.join(folder, n)                      # noqa: E731
    if name == "atlas":
        return {"base": p("atlas_base.png"), "orm": p("atlas_orm.png")}
    return {"base": p(name + "_base.png"), "normal": None if far else p(name + "_normal.png"), "roughness": ROUGH[name]}
