"""Download the facade kit's CC0 textures from Poly Haven and convert them for the game.

    python -I -X utf8 labs/facade/tools/fetch_textures.py            # download what is missing, convert all
    python -I -X utf8 labs/facade/tools/fetch_textures.py --offline  # convert from the files already downloaded

Run it with -I: the downloaded images are untrusted input (and -I ignores PYTHONUTF8, hence -X utf8).
Needs Pillow and numpy. Nothing here is paid or needs an account.

Per texture set it writes into public/textures/facade/:
    <name>_1024_color.jpg, <name>_512_color.jpg   base colour, sRGB
    <name>_1024_nr.jpg,    <name>_512_nr.jpg      normal x, y (OpenGL, green up) in R, G and roughness in B
and it regenerates src/facade/textures.ts (the table the material library reads) and credits/facade.md.

What the conversion does besides resizing:
  - flattens the low frequencies of the colour (stains and gradients a meter across), because those are what
    the eye catches when a 3 m tile repeats along a 60 m wall; the shader puts tone variation back in world
    space, where it never repeats;
  - measures the mean linear colour, so the shader can divide it out and tint the texture to any wall colour.

Downloads go to .tmp/facade/tex-src/<asset>/ (one folder per asset, nothing else in it).
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / ".tmp" / "facade" / "tex-src"
OUT = ROOT / "public" / "textures" / "facade"
TABLE = ROOT / "src" / "facade" / "textures.ts"
CREDITS = ROOT / "credits" / "facade.md"
AGENT = "texture-fetch/1.0 (python-urllib)"
API = "https://api.polyhaven.com"

# family -> Poly Haven asset. `stochastic`: the surface has no regular pattern, so the shader may blend a second,
# transposed look at it to hide the repeat. Bricks, shingles and tiles keep their courses, so they must not.
SETS = [
    {"family": "brick", "asset": "brick_wall_006", "file": "brick", "stochastic": False, "flatten": 0.85},
    {"family": "concrete", "asset": "concrete_wall_008", "file": "concrete", "stochastic": True, "flatten": 0.9},
    {"family": "stucco", "asset": "white_stucco", "file": "stucco", "stochastic": True, "flatten": 0.9},
    {"family": "shingle", "asset": "roof_slates_03", "file": "shingle", "stochastic": False, "flatten": 0.85},
    {"family": "tile", "asset": "clay_roof_tiles_02", "file": "tile", "stochastic": False, "flatten": 0.7},
]
MAPS = {"diff": ("Diffuse", "diff"), "nor_gl": ("nor_gl",), "rough": ("Rough", "rough")}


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
    for short, keys in MAPS.items():
        dst = folder / f"{short}.jpg"
        if dst.exists():
            continue
        entry = next((lower[k.lower()] for k in keys if k.lower() in lower), None)
        if entry is None:
            raise SystemExit(f"{asset}: no {short} map in the file list")
        url = entry["1k"]["jpg"]["url"]
        if not url.startswith("https://dl.polyhaven.org/"):
            raise SystemExit(f"{asset}: unexpected download host in {url}")
        dst.write_bytes(get(url))
        print(f"  downloaded {asset}/{short}.jpg  {dst.stat().st_size / 1024:.0f} KB")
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


def save_jpeg(arr: np.ndarray, path: Path, quality: int, subsampling: int) -> int:
    Image.fromarray(arr, "RGB").save(path, "JPEG", quality=quality, subsampling=subsampling, optimize=True, progressive=True)
    return path.stat().st_size


def resize(img: Image.Image, size: int) -> Image.Image:
    return img if img.size == (size, size) else img.resize((size, size), Image.Resampling.LANCZOS)


def convert(spec: dict, folder: Path) -> dict:
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    meters = round(float(info["dimensions"][0]) / 1000.0, 3)
    name = spec["file"]

    diff = np.asarray(resize(Image.open(folder / "diff.jpg").convert("RGB"), 1024), dtype=np.float64) / 255.0
    lin = to_linear(diff)
    mean0 = lin.reshape(-1, 3).mean(axis=0)
    low = np.maximum(periodic_blur(lin, 1024 / 10.0), 1e-4)
    lin = lin * (mean0[None, None, :] / low) ** spec["flatten"]
    mean = lin.reshape(-1, 3).mean(axis=0)
    color = Image.fromarray(np.round(to_srgb(lin) * 255.0).astype(np.uint8), "RGB")

    nor = resize(Image.open(folder / "nor_gl.jpg").convert("RGB"), 1024)
    rough = resize(Image.open(folder / "rough.jpg").convert("L"), 1024)
    r, g, _ = nor.split()
    packed = Image.merge("RGB", (r, g, rough))
    rough_mean = float(np.asarray(rough, dtype=np.float64).mean() / 255.0)

    sizes = {}
    for size in (1024, 512):
        sizes[f"{size}_color"] = save_jpeg(np.asarray(resize(color, size)), OUT / f"{name}_{size}_color.jpg", 84, 2)
        # 4:4:4 and a high quality: the channels are data, and chroma subsampling would smear normals into roughness
        sizes[f"{size}_nr"] = save_jpeg(np.asarray(resize(packed, size)), OUT / f"{name}_{size}_nr.jpg", 90, 0)
    print(f"  {name:9s} {meters:5.2f} m  mean {mean.round(4).tolist()}  rough {rough_mean:.2f}  " + "  ".join(f"{k} {v / 1024:.0f} KB" for k, v in sizes.items()))
    return {
        "family": spec["family"], "file": name, "asset": spec["asset"], "title": info["name"], "authors": sorted(info.get("authors", {}).keys()),
        "meters": meters, "mean": [round(float(v), 4) for v in mean], "stochastic": spec["stochastic"], "bytes": sizes,
    }


def write_table(rows: list[dict]) -> None:
    lines = [
        "/**",
        " * Texture sets of the facade material library. GENERATED by labs/facade/tools/fetch_textures.py: do not edit.",
        " * Files live in public/textures/facade/ as <file>_<1024|512>_color.jpg and <file>_<1024|512>_nr.jpg",
        " * (normal x, y in R, G; roughness in B). All CC0, credited in credits/facade.md.",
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
        "  /** Has a packed normal + roughness map. */",
        "  nr: boolean;",
        "  /** No regular pattern: the shader may blend in a second, transposed sample to hide the repeat. */",
        "  stochastic: boolean;",
        "  /** Download size of each file, bytes. */",
        "  bytes: { color1024: number; color512: number; nr1024: number; nr512: number };",
        "}",
        "",
        "export const TEXTURE_SETS: Partial<Record<Family, TextureSet>> = {",
    ]
    for r in rows:
        b = r["bytes"]
        lines.append(
            f"  {r['family']}: {{ file: '{r['file']}', meters: {r['meters']}, mean: [{r['mean'][0]}, {r['mean'][1]}, {r['mean'][2]}], nr: true, "
            f"stochastic: {'true' if r['stochastic'] else 'false'}, bytes: {{ color1024: {b['1024_color']}, color512: {b['512_color']}, nr1024: {b['1024_nr']}, nr512: {b['512_nr']} }} }},"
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
        "All from Poly Haven, license CC0 1.0 (public domain), https://polyhaven.com/license. Each was downloaded at 1K,",
        "resized to 1024 and 512 px, colour-flattened and repacked (normal + roughness in one file) by the script above.",
        "",
        "| Files | Name | Author | License | URL |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| `{r['file']}_*_color.jpg`, `{r['file']}_*_nr.jpg` | {r['title']} | {', '.join(r['authors'])} | CC0 1.0 | https://polyhaven.com/a/{r['asset']} |")
    lines += [
        "",
        "## Everything else",
        "",
        "Lap siding, ribbed metal, roof gravel, glass, the rooms behind the glass and the inside of the parking decks are",
        "drawn by shader code written for this project (`src/facade/materials.ts`). No other third-party assets.",
        "",
    ]
    CREDITS.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> None:
    offline = "--offline" in sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for spec in SETS:
        folder = SRC / spec["asset"]
        if not offline:
            folder = download(spec["asset"])
        rows.append(convert(spec, folder))
    write_table(rows)
    write_credits(rows)
    total = sum(sum(r["bytes"].values()) for r in rows)
    medium = sum(r["bytes"]["1024_color"] + r["bytes"]["512_nr"] for r in rows)
    low = sum(r["bytes"]["512_color"] for r in rows)
    high = sum(r["bytes"]["1024_color"] + r["bytes"]["1024_nr"] for r in rows)
    print(f"wrote {len(rows)} sets, {total / 1048576:.2f} MB on disk; download per quality: low {low / 1048576:.2f} MB, medium {medium / 1048576:.2f} MB, high {high / 1048576:.2f} MB")


if __name__ == "__main__":
    main()
