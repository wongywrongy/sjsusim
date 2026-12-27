"""Builds the London plane: grows it, bakes its pictures from the full-detail tree, writes the game versions.

    node tools/blender.mjs --gpu blender/nature/trees/plane/build.py            everything (about 3 minutes)
    ... -- --only plane_0,plane_4     these shapes (pictures of the others are kept)
    ... -- --no-sheets                keep the twig, bough and bark sheets of the last run

Raw results go to .tmp/trees/plane/. Then: node blender/nature/trees/pack_new.mjs   (game files and trees.json)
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
import pictures  # noqa: E402
from treegen import glb  # noqa: E402
from pictures import SIZE, paste_cell, picture, save, window_of  # noqa: E402
from treegen.core import rng, unit  # noqa: E402
from treegen.images import to8, write_png  # noqa: E402

RAW = ROOT / ".tmp" / "trees" / "plane"
RAW.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = next((ARGS[i + 1].split(",") for i, a in enumerate(ARGS) if a == "--only"), None)
BARK = np.array([0.236, 0.212, 0.150])      # mean albedo of the bark picture, linear; replaced below when it is painted
T0 = time.time()


def log(*a):
    print(f"[plane] {time.time() - T0:5.1f} s", *a, flush=True)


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
    save(RAW, "leaf_planetwig", color, data)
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
    save(RAW, "leaf_planebough", color, data)
    log("bough sheet")
    return info


# ---------- distant pictures ----------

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
    got = pictures.sides(RAW, spec["name"], mats, np.concatenate([m["pos"], w["pos"]]), 0.5 * (spec["base"] + spec["height"]))
    log("distant pictures", spec["name"])
    return got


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
