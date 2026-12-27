"""Builds the palms of the new kind: renders full-detail fronds into a sheet, hangs them on the trunks of the first build,
and takes the distant pictures from the result.

    node tools/blender.mjs --gpu blender/nature/trees/palms/build.py                      all of them (about 4 minutes)
    ... -- --only fan_palm,date_palm_0   these species or shapes

Raw results go to .tmp/trees/<species>/. Then: node blender/nature/trees/pack_new.mjs
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE.parent, HERE.parent / "plane", HERE):
    sys.path.insert(0, str(p))
import bpy  # noqa: E402,F401
import numpy as np  # noqa: E402

import bark_fan  # noqa: E402
import fronds  # noqa: E402
import high  # noqa: E402
import pictures  # noqa: E402
import shape  # noqa: E402
from spec import PALMS, SHEET  # noqa: E402
from treegen import glb  # noqa: E402
from treegen.bark import layer  # noqa: E402
from treegen.core import linear_to_srgb, rng, srgb_to_linear, unit  # noqa: E402
from treegen.images import to8, write_png  # noqa: E402
from treegen.mesh import Mesh, bend_normals  # noqa: E402
from treegen.model import leaf_cloud, natural  # noqa: E402
from treegen.sprites import measure  # noqa: E402
from treegen.view import basis  # noqa: E402

SIZE = pictures.SIZE
OUT = ROOT / ".tmp" / "trees"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = next((ARGS[i + 1].split(",") for i, a in enumerate(ARGS) if a == "--only"), None)
T0 = time.time()
FLAT = np.eye(3)
DRY, WOOD = 1.5, 1.15    # brightness of dead leaves and bark in the distant pictures, measured against the middle model


def log(*a):
    print(f"[palms] {time.time() - T0:5.1f} s", *a, flush=True)


def wants(kind, i=None):
    return not ONLY or kind in ONLY or (i is not None and f"{kind}_{i}" in ONLY) or (i is None and any(o.rsplit("_", 1)[0] == kind for o in ONLY))


def sheet(name):
    """Renders one sheet of fronds: color + coverage, data, and where each frond is, as palm.py wants it."""
    color, data = np.zeros((SIZE, SIZE, 4)), np.zeros((SIZE, SIZE, 4))
    data[..., :2] = 0.5
    info = []
    raw = OUT / "palms"
    raw.mkdir(parents=True, exist_ok=True)
    for m, window, cell, ao in SHEET[name](fronds):
        high.clear_objects()
        mats = high.materials(bpy.data.images[0])
        high.add_object("frond", m, mats["wood"], {"albedo": m["albedo"]})
        w, h = [int(round(c * SIZE)) for c in cell[2:]]
        rgb, a, n, shade, _ = pictures.picture(mats, FLAT, window, w, h, ao)
        # one leaf lets about 0.55 through; where folds lie behind each other, less
        pictures.paste_cell(color, data, cell, rgb, a, n, shade, np.clip(0.25 + 0.40 * shade, 0, 1))
        info.append({**measure(a, window), "cell": list(cell)})
    if name == "palmfan":
        w = SIZE * 96 // 2048
        c, d = fronds.stalk(w, SIZE // 2)
        color[SIZE // 2:, SIZE // 2:SIZE // 2 + w] = np.dstack([linear_to_srgb(c), np.ones(c.shape[:2])])
        d[..., :2] = d[..., :2] * 0.5 + 0.5
        data[SIZE // 2:, SIZE // 2:SIZE // 2 + w] = d
        info[-1]["stalk"] = [0.5, 0.5, (w - 4) / SIZE, 0.5]
    pictures.save(raw, f"leaf_{name}", color, data)
    (raw / f"{name}.json").write_text(json.dumps(info))
    log("sheet", name)


def bark():
    c, d = bark_fan.paint()
    raw = OUT / "palms"
    write_png(raw / "bark_palmbark.png", to8(np.dstack([c[..., :3], np.full(c.shape[:2], 254 / 255)])))
    half = d.reshape(1024, 2, 1024, 2, 4).mean((1, 3))
    half[..., :2] = half[..., :2] * 0.5 + 0.5
    write_png(raw / "bark_palmbark_data.png", to8(half))
    mean = {"palmbark": srgb_to_linear(c[..., :3]).mean((0, 1)).tolist()}
    for k in ("boots", "date"):
        mean[k] = srgb_to_linear(layer(k)[0][..., :3]).mean((0, 1)).tolist()
    (raw / "bark.json").write_text(json.dumps(mean))
    log("bark", {k: np.round(linear_to_srgb(np.array(v)) * 255).tolist() for k, v in mean.items()})


def atlas(name):
    img = bpy.data.images.load(str(OUT / "palms" / f"leaf_{name}.png"), check_existing=False)
    img.colorspace_settings.name = "sRGB"
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def distant(raw, spec, a, sheet_image, mean):
    high.clear_objects()
    mats = high.materials(sheet_image)
    mats["leaf"]["pale"] = 0
    leaf = a["data"][a["tri"][:, 0], 0] > 0.5
    P = a["pos"]
    for name, use in (("leaf", leaf), ("wood", ~leaf)):
        ids, tri = np.unique(a["tri"][use], return_inverse=True)
        tri = tri.reshape(-1, 3)
        q = {k: a[k][ids] for k in ("pos", "nrm", "uv", "data", "vis")}
        m = dict(pos=q["pos"], tri=tri)
        if name == "leaf":
            m["uv"] = np.stack([q["uv"][:, 0], 1 - q["uv"][:, 1]], 1)
            out = unit(q["vis"][:, :3] + 0.02 * np.array([0, 0, 1.0]))
            albedo = np.repeat(0.84 + 0.32 * q["data"][:, 3:], 3, 1)
            sn = unit(q["nrm"] * 0.55 + out * 0.45)
            # dead leaves and bark get no gain in the game (its shader knows them by their color): they get it here
            dry = (q["uv"][:, 0] > 0.5) & (q["uv"][:, 1] > 0.5) if spec["sheet"] == "palmfan" else q["uv"][:, 0] > 0.75
            albedo = albedo * np.where(dry, DRY, 1)[:, None]
        else:
            second = q["data"][:, 0] > 0.15
            albedo = np.where(second[:, None], mean[spec.get("second", spec["bark"])], mean[spec["bark"]]) * (0.5 + q["data"][:, 3:]) * WOOD
            sn = q["nrm"]
        high.add_object(name, m, mats[name], {"albedo": albedo, "snrm": sn, "vis": np.repeat(q["vis"][:, 3:], 3, 1)})
    L, W = P[np.unique(a["tri"][leaf])], P[np.unique(a["tri"][~leaf])]
    neck = spec["trunk"] if "trunk" in spec else max(spec["heights"])
    low = max(0.0, float(np.percentile(L[:, 2], 0.2)) - 0.04)
    got = pictures.sides(raw, spec["name"], mats, P[P[:, 2] > -0.02], 0.5 * (low + float(L[:, 2].max())))
    cut = [low, min(float((L @ np.array(basis(j * 90.0, pictures.RISE))[1]).min()) for j in range(4)) - 0.03]
    below = W[(W[:, 2] < low + 0.3) & (W[:, 2] > -0.02)] if low > 0 else W
    strip = float(np.hypot(below[:, 0], below[:, 1]).max()) * 1.04 / got["rows"][0][0]
    got["palm"] = dict(neck=round(neck, 3), cut=[round(v, 3) for v in cut], strip=round(min(1.0, strip), 4))
    return got


def main():
    high.start(48)
    bpy.data.images.new("none", 4, 4)
    names = sorted({s["sheet"] for k, s in PALMS.items() if wants(k)})
    for name in names:
        sheet(name)
    bark()
    mean = {k: np.array(v) for k, v in json.loads((OUT / "palms" / "bark.json").read_text()).items()}
    for kind, s in PALMS.items():
        info = json.loads((OUT / "palms" / f"{s['sheet']}.json").read_text()) if wants(kind) else None
        for i, v in enumerate(s["variants"]):
            if not wants(kind, i) and not (ONLY and kind in ONLY):
                continue
            raw = OUT / kind
            raw.mkdir(parents=True, exist_ok=True)
            spec = {**{k: x for k, x in s.items() if k != "variants"}, **v, "name": f"{kind}_{i}"}
            lods = []
            for level in range(3):
                m = Mesh()
                shape.MAKE[spec["make"]](m, spec, rng("tree", kind, i), info, level)
                lods.append(m.arrays())
            vol = leaf_cloud(lods[0], 0.5)
            for a in lods:
                a["vis"] = vol.visibility_at(a["pos"], dirs=96)
                bend_normals(a, None, 0.35)
            mid = lods[2]["data"] = lods[2]["data"].copy()
            mid[:, 0] = np.where(mid[:, 0] > 0.5, 0.75, mid[:, 0])    # the shader tells near and middle leaves apart by this
            glb.write(raw / f"{spec['name']}.glb", list(zip(("hi", "near", "mid"), lods)), spec["name"])
            size = natural(spec, lods[0])
            far = distant(raw, spec, lods[0], atlas(s["sheet"]), mean)
            meta = dict(name=spec["name"], kind=kind, dbh=round(2 * spec["girth"][0][1], 3), triangles=[len(a["tri"]) for a in lods], second="second" in spec, new=far, **{k: round(x, 3) for k, x in size.items()})
            (raw / f"{spec['name']}.json").write_text(json.dumps(meta, sort_keys=True))
            log(spec["name"], meta["triangles"], {k: round(x, 2) for k, x in size.items()}, far.get("palm"))


main()
