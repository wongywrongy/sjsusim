"""Builds every plant model and texture of the game: shrubs, clipped hedge, ground cover, strappy plants, bird of paradise.

    node tools/blender.mjs blender/nature/plants/build.py               everything (about a minute)
    node tools/blender.mjs blender/nature/plants/build.py -- --meshes   only the shapes, with the pictures of the last run

Writes public/models/nature/plants/ and public/textures/nature/plants/. Same input, same bytes. Leaf photographs:
blender/nature/trees/sources/leaves (ambientCG, CC0). Where the plants stand: place/place.py.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

from plantgen import shapes, sheets  # noqa: E402
from treegen import glb  # noqa: E402
from treegen.images import read_rgba, shrink, to8, write_png  # noqa: E402

RAW = ROOT / ".tmp" / "plants" / "build"
GROUND = [ROOT / "public" / "textures" / "nature" / "ground" / f"{n}.webp" for n in ("mulch_albedo_512", "concrete_albedo_1k")]

# Whole plants for the distance: shape, species (place on sheet 0), flowers, half width and height shown, in natural size.
FAR = {
    "privet": ("bush", 0, True, 0.78, 1.25), "blossom": ("bush", 1, True, 0.78, 1.25), "laurel": ("arch", 2, True, 0.86, 1.70), "rose": ("arch", 1, True, 0.86, 1.70),
    "agapanthus": ("tuft", 0, True, 0.62, 1.00), "grass": ("tuft", 0, False, 0.62, 0.72), "paradise": ("paradise", 0, True, 0.85, 1.50),
    "ball": ("ball", 0, True, 0.66, 1.10), "box": ("ball", 1, True, 0.86, 1.10), "fan": ("fanpalm", 0, True, 1.45, 2.10),
}


def save(name, color, data):
    write_png(RAW / f"{name}.png", to8(color))
    write_png(RAW / f"{name}_data.png", to8(shrink(data, 2)))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    RAW.mkdir(parents=True, exist_ok=True)
    if "--meshes" in argv:
        twig, mat, part = (read_rgba(RAW / f"{n}.png").astype(float) for n in ("twigs", "mat", "parts"))
        part_data = read_rgba(RAW / "parts_data.png").astype(float).repeat(2, 0).repeat(2, 1)
    else:
        twig, twig_data = sheets.twigs()
        save("twigs", twig, twig_data)
        mat, mat_data = sheets.mat()
        save("mat", mat, mat_data)
        part, part_data = (np.zeros((sheets.SIZE, sheets.SIZE, 4)) for _ in range(2))
        sheets.parts(part, part_data)
        print("[plants] pictures done", flush=True)
    built = {n: shapes.build(n) for n in shapes.SHAPES}
    small = [sheets.small(s) for s in (twig, part, mat)]
    for name, (shape, species, flowers, half, height) in FAR.items():
        a = built[shape][0]
        if name == "grass":  # the same tuft with straw-colored reeds
            a = {**a, "uv": a["uv"] + np.where((np.abs(a["data"][:, :1] - 0.75) < 0.05), [128 / 1024, 0], 0)}
        if name == "box":
            a = {**a, "pos": shapes.boxy(a["pos"])}
        c, cover, d = sheets.picture(a, small, {"shift": np.array([species % 2, species // 2]) * 0.5, "flowers": flowers}, height, half)
        sheets.put(part, part_data, *sheets.place(f"far_{name}")[:2], c, cover, d)
    save("parts", part, part_data)
    glb.write(RAW / "plants.glb", [(f"{n}:{lv}", a) for n, lods in built.items() for lv, a in zip(("near", "mid"), lods)], "plants")
    meta = {
        "species": [s["name"] for s in sheets.SPECIES], "matMeters": sheets.MAT,
        "shapes": {n: {"height": shapes.SHAPES[n][1], "radius": shapes.SHAPES[n][2], "triangles": [int(len(a["tri"])) for a in lods]} for n, lods in built.items()},
        "far": {n: {"at": [round(v, 5) for v in sheets.cell(f"far_{n}")], "half": f[3], "height": f[4]} for n, f in FAR.items()},
    }
    (RAW / "plants.json").write_text(json.dumps(meta, sort_keys=True), encoding="utf-8")
    for n, s in meta["shapes"].items():
        print(f"[plants] {n:9s} near {s['triangles'][0]:4d}  mid {s['triangles'][1]:3d} triangles", flush=True)
    for f in GROUND:
        f.read_bytes()  # opened here so that it travels to the second machine; pack.mjs uses it
    subprocess.run(["node", str(HERE / "pack.mjs"), str(RAW)], check=True, cwd=ROOT)


main()
