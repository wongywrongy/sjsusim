"""Download the facade kit's CC0 textures from Poly Haven and convert them for the game.

    python -I -X utf8 labs/facade/tools/fetch_textures.py            # download what is missing, convert all
    python -I -X utf8 labs/facade/tools/fetch_textures.py --offline  # convert from the files already downloaded

Run it with -I: the downloaded images are untrusted input (and -I ignores PYTHONUTF8, hence -X utf8).
Needs Pillow and numpy. Nothing here is paid or needs an account.

Per texture set it writes into public/textures/facade/ (encode.mjs, next to this file, does the compressing):
    <name>_first_512.ktx2, <name>_first_1024.ktx2   base colour, small files: what stands on the walls first
    <name>_color_1024.ktx2, <name>_color_2048.ktx2  the same at full quality (2048 px only for `sharp` sets)
    <name>_nr_1024.ktx2,    <name>_nr_2048.ktx2     normal x, y (OpenGL, green up) in R, G and roughness in B
All of them upside down, because a compressed picture cannot be turned when it is uploaded.
and it regenerates src/facade/textures.ts (the table the material library reads) and credits/facade.md.

What the conversion does besides resizing:
  - flattens the low frequencies of the colour (stains and gradients a meter across), because those are what
    the eye catches when a 3 m tile repeats along a 60 m wall; the shader puts tone variation back in world
    space, where it never repeats;
  - measures the mean linear colour, so the shader can divide it out and tint the texture to any wall colour.

Downloads go to .tmp/facade/tex-src/<asset>/ (one folder per asset, nothing else in it).
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / ".tmp" / "facade" / "tex-src"
PNG = ROOT / ".tmp" / "facade" / "png"
OUT = ROOT / "public" / "textures" / "facade"
TABLE = ROOT / "src" / "facade" / "textures.ts"
CREDITS = ROOT / "credits" / "facade.md"
LAYERS = ROOT / ".tmp" / "detail" / "layers"
AGENT = "texture-fetch/1.0 (python-urllib)"
API = "https://api.polyhaven.com"

# family -> Poly Haven asset. `stochastic`: the surface has no regular pattern, so the shader may blend a second,
# transposed look at it to hide the repeat. Bricks, shingles and tiles keep their courses, so they must not.
# `sharp`: also at 2048 px. Only where that shows at 2 m: stucco's grain does, brick and concrete look the same, roofs are never that close.
SETS = [
    {"family": "brick", "layers": "brick", "file": "brick", "stochastic": False},  # our own bake: 6.8 cm courses, clean joints
    {"family": "concrete", "asset": "concrete_wall_008", "file": "concrete", "stochastic": True, "flatten": 0.9},
    {"family": "stucco", "asset": "white_stucco", "file": "stucco", "sharp": True, "stochastic": True, "flatten": 0.9},
    {"family": "shingle", "asset": "roof_slates_03", "file": "shingle", "stochastic": False, "flatten": 0.85},
    {"family": "tile", "asset": "clay_roof_tiles_02", "file": "tile", "stochastic": False, "flatten": 0.7},
]
MAPS = {"diff": ("Diffuse", "diff"), "nor_gl": ("nor_gl",), "rough": ("Rough", "rough")}
# suffix of the downloaded file -> size at Poly Haven
SIZES = {"": "1k", "_2k": "2k"}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=120) as res:  # noqa: S310 (fixed https hosts)
        return res.read()


def download(asset: str) -> Path:
    folder = SRC / asset
    folder.mkdir(parents=True, exist_ok=True)
    info_path = folder / "info.json"
    if not info_path.exists():
        info_path.write_bytes(get(f"{API}/info/{asset}"))
    files_path = folder / "files.json"
    if not files_path.exists():
        files_path.write_bytes(get(f"{API}/files/{asset}"))
    files = json.loads(files_path.read_text(encoding="utf-8"))
    lower = {k.lower(): v for k, v in files.items()}
    for (short, keys), (suffix, res) in ((m, s) for m in MAPS.items() for s in SIZES.items()):
        dst = folder / f"{short}{suffix}.jpg"
        if dst.exists():
            continue
        entry = next((lower[k.lower()] for k in keys if k.lower() in lower), None)
        if entry is None:
            raise SystemExit(f"{asset}: no {short} map in the file list")
        url = entry[res]["jpg"]["url"]
        if not url.startswith("https://dl.polyhaven.org/"):
            raise SystemExit(f"{asset}: unexpected download host in {url}")
        dst.write_bytes(get(url))
        print(f"  downloaded {asset}/{dst.name}  {dst.stat().st_size / 1024:.0f} KB")
    return folder


def to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def periodic_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur that wraps around, which is the right thing for a tiling texture."""
    h, w = img.shape[:2]
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    kernel = np.exp(-2.0 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    out = np.empty_like(img)
    for ch in range(img.shape[2]):
        out[..., ch] = np.real(np.fft.ifft2(np.fft.fft2(img[..., ch]) * kernel))
    return out


def resize(img: Image.Image, size: int) -> Image.Image:
    return img if img.size == (size, size) else img.resize((size, size), Image.Resampling.LANCZOS)


def save_png(img: Image.Image, path: Path) -> None:
    """Leaves an unchanged file alone, so encode.mjs, which takes minutes, only does what is new."""
    data = io.BytesIO()
    img.save(data, "PNG")
    if not path.exists() or path.read_bytes() != data.getvalue():
        path.write_bytes(data.getvalue())


def convert_own(spec: dict) -> dict:
    """A shared sheet of ours (blender/detail/sheets.py), in the channels this kit reads. Its own shade goes into the colour."""
    name, size = spec["file"], 1024
    info = json.loads((LAYERS / f"{spec['layers']}.json").read_text(encoding="utf-8"))
    a, b = (np.asarray(Image.open(LAYERS / f"{spec['layers']}_{side}.png").convert("RGBA"), dtype=np.float64) / 255.0 for side in "ab")
    half = lambda q: q.reshape(size, q.shape[0] // size, size, q.shape[1] // size, -1).mean(axis=(1, 3))
    lin = half(to_linear(a[..., :3]) * b[..., 3:])
    nr = half(b[..., :3])
    for kind, picture in (("color", to_srgb(lin)), ("nr", nr)):
        image = Image.fromarray(np.round(picture * 255.0).astype(np.uint8))
        save_png(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM), PNG / f"{name}_{kind}_{size}.png")
    mean = lin.reshape(-1, 3).mean(axis=0)
    print(f"  {name:9s} {info['meters'][0]:5.2f} m  mean {mean.round(4).tolist()}  (our own sheet)")
    return {
        "family": spec["family"], "file": name, "asset": None, "meters": info["meters"][0], "mean": [round(float(v), 4) for v in mean],
        "stochastic": spec["stochastic"], "rough": round(float(nr[..., 2].mean()), 3), "sharp": False,
    }


def convert(spec: dict, folder: Path) -> dict:
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    meters = round(float(info["dimensions"][0]) / 1000.0, 3)
    name = spec["file"]

    mean = None
    for size, suffix in ((1024, ""), (2048, "_2k")):
        if size == 2048 and not spec.get("sharp"):
            for kind in ("color", "nr"):
                (PNG / f"{name}_{kind}_{size}.png").unlink(missing_ok=True)
            continue
        diff = np.asarray(resize(Image.open(folder / f"diff{suffix}.jpg").convert("RGB"), size), dtype=np.float64) / 255.0
        lin = to_linear(diff)
        mean0 = lin.reshape(-1, 3).mean(axis=0)
        low = np.maximum(periodic_blur(lin, size / 10.0), 1e-4)
        lin = lin * (mean0[None, None, :] / low) ** spec["flatten"]
        # One mean for all sizes, or a wall would change its shade when a sharper picture comes in.
        own = lin.reshape(-1, 3).mean(axis=0)
        mean = own if mean is None else mean
        lin *= mean / own
        color = Image.fromarray(np.round(to_srgb(lin) * 255.0).astype(np.uint8))
        r, g, _ = resize(Image.open(folder / f"nor_gl{suffix}.jpg").convert("RGB"), size).split()
        packed = Image.merge("RGB", (r, g, resize(Image.open(folder / f"rough{suffix}.jpg").convert("L"), size)))
        for kind, picture in (("color", color), ("nr", packed)):
            save_png(picture.transpose(Image.Transpose.FLIP_TOP_BOTTOM), PNG / f"{name}_{kind}_{size}.png")
        if size == 1024:
            rough = float(np.asarray(packed, dtype=np.float64)[..., 2].mean() / 255.0)
    print(f"  {name:9s} {meters:5.2f} m  mean {mean.round(4).tolist()}")
    return {
        "family": spec["family"], "file": name, "asset": spec["asset"], "title": info["name"], "authors": sorted(info.get("authors", {}).keys()),
        "meters": meters, "mean": [round(float(v), 4) for v in mean], "stochastic": spec["stochastic"], "rough": round(rough, 3), "sharp": bool(spec.get("sharp")),
    }


def write_table(rows: list[dict]) -> None:
    lines = [
        "/**",
        " * Texture sets of the facade material library. GENERATED by labs/facade/tools/fetch_textures.py: do not edit.",
        " * Files live in public/textures/facade/: <file>_first_<512|1024>.ktx2, <file>_color_<1024|2048>.ktx2 and",
        " * <file>_nr_<1024|2048>.ktx2 (normal x, y in R, G; roughness in B). 2048 only where `sharp`. All CC0, see credits/facade.md.",
        " */",
        "import type { Family } from './core/palette';",
        "",
        "export interface TextureSet {",
        "  /** File name stem under public/textures/facade/. */",
        "  file: string;",
        "  /** Real-world size of one repeat, meters. */",
        "  meters: number;",
        "  /** Mean linear colour of the base colour map; the shader divides it out so the wall tint decides the colour. */",
        "  mean: [number, number, number];",
        "  /** Mean roughness: what stands in for the normal + roughness map until it is there. */",
        "  rough: number;",
        "  /** Has a packed normal + roughness map. */",
        "  nr: boolean;",
        "  /** No regular pattern: the shader may blend in a second, transposed sample to hide the repeat. */",
        "  stochastic: boolean;",
        "  /** Also there at 2048 px: it shows at 2 m. */",
        "  sharp: boolean;",
        "}",
        "",
        "export const TEXTURE_SETS: Partial<Record<Family, TextureSet>> = {",
    ]
    for r in rows:
        lines.append(
            f"  {r['family']}: {{ file: '{r['file']}', meters: {r['meters']}, mean: [{r['mean'][0]}, {r['mean'][1]}, {r['mean'][2]}], rough: {r['rough']}, nr: true, "
            f"stochastic: {'true' if r['stochastic'] else 'false'}, sharp: {'true' if r['sharp'] else 'false'} }},"
        )
    lines += ["};", ""]
    TABLE.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_credits(rows: list[dict]) -> None:
    lines = [
        "# Facade kit credits",
        "",
        "GENERATED by `labs/facade/tools/fetch_textures.py`; edit the table in that script, not this file.",
        "",
        "## Textures (`public/textures/facade/`)",
        "",
        "All from Poly Haven, license CC0 1.0 (public domain), https://polyhaven.com/license. Each was downloaded at 1K",
        "and 2K, colour-flattened and repacked (normal + roughness in one file) by the script above.",
        "",
        "| Files | Name | Author | License | URL |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        if r["asset"] is None:
            continue
        lines.append(f"| `{r['file']}_*.ktx2` | {r['title']} | {', '.join(r['authors'])} | CC0 1.0 | https://polyhaven.com/a/{r['asset']} |")
    lines += [
        "",
        "## Everything else",
        "",
        "The brick (`brick_*.ktx2`) is our own bake, `blender/detail/sheets.py`.",
        "Lap siding, ribbed metal, roof gravel, glass, the rooms behind the glass and the inside of the parking decks are",
        "drawn by shader code written for this project (`src/facade/materials.ts`). No other third-party assets.",
        "",
    ]
    CREDITS.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> None:
    offline = "--offline" in sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    PNG.mkdir(parents=True, exist_ok=True)
    rows = []
    for spec in SETS:
        if "layers" in spec:
            rows.append(convert_own(spec))
            continue
        folder = SRC / spec["asset"]
        if not offline:
            folder = download(spec["asset"])
        rows.append(convert(spec, folder))
    write_table(rows)
    write_credits(rows)
    subprocess.run(["node", str(Path(__file__).with_name("encode.mjs")), str(PNG), str(OUT)], check=True, cwd=ROOT)


if __name__ == "__main__":
    main()
