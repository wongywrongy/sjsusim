"""Builds the London plane: grows it, bakes its pictures from the full-detail tree, writes the game versions.

    node tools/blender.mjs --gpu blender/nature/trees/plane/build.py            everything (about 3 minutes)
    ... -- --only plane_0,plane_4     these shapes (pictures of the others are kept)
    ... -- --no-sheets                keep the twig, bough and bark sheets of the last run

Raw results go to .tmp/trees/plane/. Then: node blender/nature/trees/plane/pack.mjs   (game files, trees_new.json)
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import bpy  # noqa: E402,F401
import numpy as np  # noqa: E402

import bark_plane  # noqa: E402
import cards  # noqa: E402
import grow  # noqa: E402
import high  # noqa: E402
from treegen import glb  # noqa: E402
from treegen.core import linear_to_srgb, rng, unit  # noqa: E402
from treegen.images import bleed, to8, write_png  # noqa: E402
from treegen.view import basis  # noqa: E402

RAW = ROOT / ".tmp" / "trees" / "plane"
RAW.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = next((ARGS[i + 1].split(",") for i, a in enumerate(ARGS) if a == "--only"), None)
SIZE = 2048
BARK = np.array([0.236, 0.212, 0.150])      # mean albedo of the bark picture, linear; replaced below when it is painted
T0 = time.time()


def log(*a):
    print(f"[plane] {time.time() - T0:5.1f} s", *a, flush=True)


def window_of(pos, axes, pad=0.012):
    x, y = pos @ axes[0], pos @ axes[1]
    return (x.min() - pad, y.min() - pad, x.max() + pad, y.max() + pad)


def straight(im):
    a = np.clip(im[..., 3], 0, 1)
    return im[..., :3] / np.maximum(a, 1e-4)[..., None], a


def picture(mats, axes, window, w, h, ao):
    """Color, coverage, facing, shade, light passing through, as float arrays."""
    high.aim(axes, window)
    got = {}
    for p in ("color", "normal", "shade"):
        high.set_pass(mats, p, axes, ao=ao)
        got[p], a = straight(high.shoot(w, h, window))
        if p == "color":
            cover = a
    high.set_pass(mats, "through", axes)
    through = high.shoot(w, h, window)[..., 0]
    # one leaf lets 0.5 through in this pass, two 0.25: a second leaf behind takes most of the glow away
    empty = 1 - cover
    inside = np.clip((through - empty) / np.maximum(cover, 0.05), 0, 0.5)
    return got["color"], cover, got["normal"] * 2 - 1, got["shade"][..., 0], np.clip(inside * 1.75, 0, 1)


def paste_cell(color, data, cell, rgb, a, n, shade, thin):
    u, v, w, h = [int(round(c * SIZE)) for c in cell]
    at = (slice(v, v + h), slice(u, u + w))
    rgb = bleed(np.where(a[..., None] > 0.02, rgb, 0), a)
    color[at] = np.dstack([linear_to_srgb(np.clip(rgb, 0, 1)), a])
    d = np.dstack([n[..., 0], n[..., 1], shade, thin])
    d = bleed(np.where(a[..., None] > 0.02, d, 0), a)
    d[..., :2] = d[..., :2] * 0.5 + 0.5
    data[at] = d


def calm(L, share=0.4):
    """Some turned leaves back to green: in a small picture a yellow leaf catches the eye more than in a large one."""
    back = (L["hue"] > 0.5) & (rng("plane calm", 1).random(len(L["hue"])) < share)
    return {**L, "hue": np.where(back, 0.04, L["hue"])}


def sheets(twigs, boughs, parts, atlas, shape):
    """The near sheet (8 twigs) and the middle sheet (5 boughs from 3 sides). Returns where everything is."""
    mats = high.materials(atlas)
    info = {"twig": [], "bough": []}
    color, data = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 4))
    data[..., :2] = 0.5
    wood_color = [0.11, 0.115, 0.055]           # young shoots
    for k, t in enumerate(twigs):
        high.clear_objects()
        m = high.leaf_mesh(t, shape, 10)
        high.add_object("leaves", m, mats["leaf"], {"albedo": high.leaf_colors(t)[m["leaf"]]})
        s = high.stem_mesh(t["stems"])
        high.add_object("stems", s, mats["wood"], {"albedo": np.tile(wood_color, (len(s["pos"]), 1))})
        axes = cards.VIEWS[0]
        win = window_of(np.concatenate([m["pos"], s["pos"]]), axes)
        cell = ((k % 4) / 4, (k // 4) / 2, 1 / 4, 1 / 2)
        got = picture(mats, axes, win, SIZE // 4, SIZE // 2, 0.10)
        paste_cell(color, data, cell, *got)
        info["twig"].append(dict(window=win, cell=cell, outline=cards.tight(got[1], 5).tolist(), depth=float(np.mean(m["pos"] @ axes[2])), cover=float(got[1].mean())))
    save("leaf_planetwig", color, data)
    log("twig sheet")
    color, data = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 4))
    data[..., :2] = 0.5
    for k, b in enumerate(boughs):
        high.clear_objects()
        m = high.leaf_mesh(parts[k], shape, 6)
        high.add_object("leaves", m, mats["leaf"], {"albedo": high.leaf_colors(calm(parts[k]))[m["leaf"]]})
        stems = list(b["stems"])
        for i in range(len(b["foot"])):
            for p, r0, r1 in twigs[b["kind"][i]]["stems"]:
                stems.append((b["foot"][i] + b["scale"][i] * p @ b["frame"][i].T, r0, r1))
        s = high.stem_mesh(stems)
        high.add_object("stems", s, mats["wood"], {"albedo": np.tile(np.array(wood_color) * 1.2, (len(s["pos"]), 1))})
        for v, axes in enumerate(cards.VIEWS):
            j = k * 3 + v
            win = window_of(np.concatenate([m["pos"], s["pos"]]), axes, 0.02)
            cell = ((j % 4) / 4, (j // 4) / 4, 1 / 4, 1 / 4)
            got = picture(mats, axes, win, SIZE // 4, SIZE // 4, 0.35)
            paste_cell(color, data, cell, *got)
            info["bough"].append(dict(window=win, cell=cell, outline=cards.tight(got[1], 7, 0.12).tolist(), depth=float(np.mean(m["pos"] @ axes[2])), cover=float(got[1].mean())))
    save("leaf_planebough", color, data)
    log("bough sheet")
    return info


def save(name, color, data):
    write_png(RAW / f"{name}.png", to8(color))
    small = data.reshape(SIZE // 2, 2, SIZE // 2, 2, 4).mean((1, 3))
    write_png(RAW / f"{name}_data.png", to8(small))


# ---------- distant pictures ----------

CELL = (256, 512)
LEVEL, RAISED, RISE = 12, 4, 45.0
SHADE_RISES = ((0.0, 256, 256), (35.0, 128, 256), (70.0, 128, 256))


def soft(a, r):
    """Blurred over about r pixels, three box filters."""
    for _ in range(3):
        for ax in (0, 1):
            p = np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in (0, 1)], mode="edge").cumsum(ax)
            n = 2 * r + 1
            a = (np.take(p, range(n, p.shape[ax]), ax) - np.take(p, range(0, p.shape[ax] - n), ax)) / n
    return a


def distant(spec, lines, b, boughs, L, vol, atlas, shape):
    """12 sides at eye level and 4 from above, each with color, facing, depth and light: 8 x 2 cells of 256 x 512.
    And the outlines that cast the shadows, in the layout all trees share (4 sides from 3 heights)."""
    high.clear_objects()
    mats = high.materials(atlas)
    m = high.leaf_mesh(L, shape, 3)
    vis = vol.visibility_at(m["pos"][::4], dirs=64)
    vis = np.repeat(vis, 4, 0)[:len(m["pos"])]
    out = unit(vis[:, :3] + 0.02 * np.array([0, 0, 1.0]))
    n = m["nrm"] * np.where(np.sum(m["nrm"] * out, 1, keepdims=True) < 0, -1, 1)
    sn = unit(n * 0.38 + out * 0.62)
    high.add_object("leaves", m, mats["leaf"], {"albedo": high.leaf_colors(calm(L))[m["leaf"]], "snrm": sn, "vis": np.repeat(vis[:, 3:], 3, 1)})
    around = cards.foot_shape(spec["name"], spec["dbh"])
    stems = [(ln["pts"], ln["rad"]) for ln in lines]
    for i in range(len(b["foot"])):
        p, r0, r1 = boughs[b["kind"][i]]["stems"][0]
        stems.append((b["foot"][i] + b["scale"][i] * p @ b["frame"][i].T, r0 * b["scale"][i], r1))
    w = high.stem_mesh(stems, 10)
    # the trunk widens at its foot, as in cards.wood
    low = w["pos"][:, 2] < 1.5
    k = len(lines[0]["pts"]) * 10
    trunk = np.zeros(len(low), bool)
    trunk[:k] = True
    low &= trunk
    th = np.arctan2(w["pos"][low, 1], w["pos"][low, 0])
    grow_by = np.array([around(np.array([t]), np.array([z]))[0, 0] for t, z in zip(th, w["pos"][low, 2])])
    w["pos"][low, :2] *= grow_by[:, None]
    wv = vol.visibility_at(w["pos"], dirs=64)
    high.add_object("wood", w, mats["wood"], {"albedo": np.tile(BARK, (len(w["pos"]), 1)), "snrm": w["nrm"], "vis": np.repeat(wv[:, 3:], 3, 1)})
    P = np.concatenate([m["pos"], w["pos"]])
    half = float(np.hypot(P[:, 0], P[:, 1]).max()) * 1.01
    top = float(P[:, 2].max()) + 0.05
    W, H = CELL
    pad = 5
    rows = []
    color, data = np.zeros((H * 2, W * 8, 4)), np.zeros((H * 2, W * 8, 4))
    mid = 0.5 * (spec["base"] + spec["height"])
    for j in range(LEVEL + RAISED):
        az, el = (j * 360 / LEVEL, 0.0) if j < LEVEL else ((j - LEVEL) * 360 / RAISED, RISE)
        axes = np.array(basis(az, el))
        y = P @ axes[1]
        y0, y1 = (-0.02, top) if el == 0 else (float(-half * np.sin(np.radians(el))), float(max(y.max(), half * np.sin(np.radians(el)))) + 0.05)
        gx, gy = 2 * half / (W - 2 * pad), (y1 - y0) / (H - 2 * pad)
        win = (-half - pad * gx, y0 - pad * gy, half + pad * gx, y1 + pad * gy)
        if j in (0, LEVEL):
            rows.append([round(v, 4) for v in (win[2], win[1], win[3])])
        near = float(np.array([0, 0, mid]) @ axes[2])
        high.aim(axes, win)
        got = {}
        for p in ("color", "snormal", "shade", "vis", "depth"):
            high.set_pass(mats, p, axes, ao=0.45, depth=(near - half, near + half))
            got[p], a = straight(high.shoot(W, H, win))
            if p == "color":
                cover = a
        if el == 0:                                       # nothing below the ground
            yy = win[3] - (np.arange(H) + 0.5) / H * (win[3] - win[1])
            cover = cover * (yy > -0.03)[:, None]
        rgb = got["color"] * (0.32 + 0.68 * got["shade"][..., :1])
        at = (slice(j // 8 * H, (j // 8 + 1) * H), slice(j % 8 * W, (j % 8 + 1) * W))
        rgb = bleed(np.where(cover[..., None] > 0.02, rgb, 0), cover)
        color[at] = np.dstack([linear_to_srgb(np.clip(rgb, 0, 1)), cover])
        nn = got["snormal"] * 2 - 1
        d = np.dstack([nn[..., 0], nn[..., 1], got["depth"][..., 0], got["vis"][..., 0]])
        d = bleed(np.where(cover[..., None] > 0.02, d, 0), cover)
        d[..., 2] = soft(d[..., 2], 13)                    # the shift needs the form of the crown, not of each leaf
        d[..., :2] = np.dstack([soft(d[..., 0], 2), soft(d[..., 1], 2)])
        d[..., :2] = d[..., :2] * 0.5 + 0.5
        data[at] = d
    name = spec["name"]
    write_png(RAW / f"far_{name}.png", to8(color))
    small = data.reshape(H, 2, W * 4, 2, 4).mean((1, 3))
    write_png(RAW / f"far_{name}_data.png", to8(small))
    # shadows
    strips = []
    frames = []
    high.set_pass(mats, "color", np.eye(3))
    rad = np.hypot(P[:, 0], P[:, 1])
    for el, w_, h_ in SHADE_RISES:
        e = np.radians(el)
        y0 = float((P[:, 2] * np.cos(e) - rad * np.sin(e)).min())
        y1 = float((P[:, 2] * np.cos(e) + rad * np.sin(e)).max()) + 0.02
        gx, gy = 2 * half / (w_ - 4), (y1 - y0) / (h_ - 4)
        win = (-half - 2 * gx, y0 - 2 * gy, half + 2 * gx, y1 + 2 * gy)
        frames.append([round(v, 4) for v in (win[2], win[1], win[3])])
        for s in range(4):
            axes = np.array(basis(s * 45.0, el))
            high.aim(axes, win)
            strips.append(np.clip(high.shoot(w_, h_, win)[..., 3], 0, 1))
    write_png(RAW / f"shade_{name}.png", to8(np.repeat(np.hstack(strips)[..., None], 3, 2)))
    log("distant pictures", name)
    return dict(half=round(half, 4), rows=rows, mid=round(mid, 4), shade=frames)


def main():
    global BARK
    twigs, boughs, parts = grow.grown()
    high.start(48)
    atlas, shape = high.leaf_atlas()
    keep = RAW / "sheets.json"
    if "--no-sheets" in ARGS and keep.exists():
        info = json.loads(keep.read_text())
    else:
        c, d = bark_plane.paint()
        write_png(RAW / "bark_planebark.png", to8(np.dstack([c[..., :3], np.full(c.shape[:2], 254 / 255)])))
        half = d.reshape(1024, 2, 1024, 2, 4).mean((1, 3))
        half[..., :2] = half[..., :2] * 0.5 + 0.5
        write_png(RAW / "bark_planebark_data.png", to8(half))
        log("bark")
        info = sheets(twigs, boughs, parts, atlas, shape)
        from treegen.core import srgb_to_linear
        info["bark"] = srgb_to_linear(c[..., :3]).mean((0, 1)).tolist()
        keep.write_text(json.dumps(info))
    for s in info["twig"] + info["bough"]:
        s["outline"] = np.array(s["outline"])
    BARK = np.array(info["bark"])
    for spec in grow.SHAPES:
        if ONLY and spec["name"] not in ONLY:
            continue
        lines, b = grow.tree(spec, parts)
        L = grow.leaves_of_tree(b, parts)
        (near, mid), vol = cards.build(spec, lines, b, twigs, boughs, L, info)
        glb.write(RAW / f"{spec['name']}.glb", [("hi", near), ("near", near), ("mid", mid)], spec["name"])
        P, leaf = near["pos"], near["data"][:, 0] > 0.5
        size = dict(height=float(np.percentile(P[leaf, 2], 99.7)), radius=float(np.percentile(np.hypot(P[leaf, 0], P[leaf, 1]), 97)), base=float(np.percentile(P[leaf, 2], 1.0)))
        far = distant(spec, lines, b, boughs, L, vol, atlas, shape) if "--no-far" not in ARGS else json.loads((RAW / f"{spec['name']}.json").read_text())["new"]
        meta = dict(name=spec["name"], kind="plane", dbh=spec["dbh"], triangles=[len(near["tri"]), len(near["tri"]), len(mid["tri"])], leaves=len(L["foot"]), new=far, **{k: round(v, 3) for k, v in size.items()})
        (RAW / f"{spec['name']}.json").write_text(json.dumps(meta, sort_keys=True))
        log(spec["name"], meta["triangles"], {k: round(v, 2) for k, v in size.items()})


main()
