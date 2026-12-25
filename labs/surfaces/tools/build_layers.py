"""Make the layers of the shared detail texture: CC0 sets from Poly Haven, plus layers computed here.

    python -I -X utf8 labs/surfaces/tools/build_layers.py            # download what is missing, build all layers
    python -I -X utf8 labs/surfaces/tools/build_layers.py --offline  # build from the files already downloaded
    node labs/surfaces/tools/pack.mjs                                # then: layers -> one KTX2 array per quality level

Run it with -I: the downloaded images are untrusted input (and -I ignores PYTHONUTF8, hence -X utf8).
Needs Pillow and numpy. Nothing here is paid or needs an account.

Every layer is a square RGBA picture, 2048 px, with row 0 at the BOTTOM (v up), written to .tmp/surfaces/layers/:

  wear      R blotches 1 to 10 m across, G streaks (narrow across, long down the wall), B grime 0.1 to 1.6 m,
            A mottling 0.4 to 3 m. Each channel is spread evenly over 0..1, so a threshold of 0.8 covers a fifth
            of the wall. Computed here from seeded noise; 16 m across.
  <class>_d R, G normal x, y (green = up the wall), B height, A roughness around 0.5 (the set's own mean taken out).
  <class>_c R, G, B colour relative to the set's mean (0.5 = the mean), A small hollows (0.5 = flat). High only.

The colour, height and roughness lose their low frequencies (stains and waves a meter across), because those are what
the eye catches when a 2 m tile repeats along a 60 m wall. The shader puts variation back from the wear layer, in world
space and at 16 m.

Downloads go to .tmp/surfaces/tex-src/<asset>/ (one folder per asset, nothing else in it).
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / ".tmp" / "surfaces" / "tex-src"
OUT = ROOT / ".tmp" / "surfaces" / "layers"
AGENT = "texture-fetch/1.0 (python-urllib)"
API = "https://api.polyhaven.com"
SIZE = 2048
WEAR_METERS = 16.0

# name -> Poly Haven asset. `colour`: also make the colour layer for the high level.
SETS = [
    {"name": "stucco", "asset": "white_stucco", "colour": True},
    {"name": "concrete", "asset": "concrete_wall_009", "colour": True},
    {"name": "precast", "asset": "granular_concrete", "colour": True},
    {"name": "brick", "asset": "brick_wall_006", "colour": False},
    {"name": "tile", "asset": "clay_roof_tiles_02", "colour": False},
    {"name": "flatroof", "asset": "tarred_gravel", "colour": True},
]
# file name on disk -> (keys in the file list, format)
MAPS = {"nor_gl.png": (("nor_gl",), "png"), "disp.png": (("Displacement", "disp"), "png"), "rough.jpg": (("Rough", "rough"), "jpg"), "diff.jpg": (("Diffuse", "diff"), "jpg")}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=300) as res:  # noqa: S310 (fixed https hosts)
        return res.read()


def download(asset: str, offline: bool) -> Path:
    folder = SRC / asset
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("info", "files"):
        path = folder / f"{name}.json"
        if not path.exists():
            if offline:
                raise SystemExit(f"{asset}: {name}.json is missing and --offline was given")
            path.write_bytes(get(f"{API}/{name}/{asset}"))
    files = {k.lower(): v for k, v in json.loads((folder / "files.json").read_text(encoding="utf-8")).items()}
    for file, (keys, fmt) in MAPS.items():
        dst = folder / file
        if dst.exists():
            continue
        if offline:
            raise SystemExit(f"{asset}: {file} is missing and --offline was given")
        entry = next((files[k.lower()] for k in keys if k.lower() in files), None)
        if entry is None:
            raise SystemExit(f"{asset}: no {file} in the file list")
        url = entry["2k"][fmt]["url"]
        if not url.startswith("https://dl.polyhaven.org/"):
            raise SystemExit(f"{asset}: unexpected download host in {url}")
        dst.write_bytes(get(url))
        print(f"  downloaded {asset}/{file}  {dst.stat().st_size / 1e6:.1f} MB", flush=True)
    return folder


def to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def freqs(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Cycles per tile along v (rows) and u (columns)."""
    f = np.fft.fftfreq(n) * n
    return f[:, None], f[None, :]


def periodic_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur that wraps around, which is the right thing for a tiling texture. `sigma` in pixels."""
    fv, fu = freqs(img.shape[0])
    kernel = np.exp(-2.0 * (np.pi * sigma / img.shape[0]) ** 2 * (fu * fu + fv * fv))
    if img.ndim == 2:
        return np.real(np.fft.ifft2(np.fft.fft2(img) * kernel))
    return np.stack([np.real(np.fft.ifft2(np.fft.fft2(img[..., c]) * kernel)) for c in range(img.shape[2])], axis=-1)


def even(a: np.ndarray) -> np.ndarray:
    """Spread the values evenly over 0..1 (rank of each pixel)."""
    order = np.argsort(a, axis=None, kind="stable")
    out = np.empty(a.size, dtype=np.float64)
    out[order] = np.linspace(0.0, 1.0, a.size)
    return out.reshape(a.shape)


def noise(rng: np.random.Generator, n: int, lo: float, hi: float, beta: float, long_v: float = 0.0) -> np.ndarray:
    """
    Tiling noise with waves between `lo` and `hi` cycles per tile and a 1/f^beta spectrum.
    `long_v` > 0: `lo`..`hi` count across the wall only, and down the wall nothing changes faster than `long_v` cycles.
    """
    fv, fu = freqs(n)
    spectrum = np.fft.fft2(rng.standard_normal((n, n)))
    f = np.abs(fu) if long_v > 0 else np.sqrt(fu * fu + fv * fv)
    f = np.broadcast_to(f, (n, n))
    band = 1.0 / (1.0 + (lo / np.maximum(f, 1e-6)) ** 8) / (1.0 + (f / hi) ** 8)
    amp = band * np.maximum(f, 0.5) ** (-beta / 2.0)
    if long_v > 0:
        amp = amp * np.exp(-0.5 * (fv / long_v) ** 2)
    return np.real(np.fft.ifft2(spectrum * amp))


def normal_from_height(h: np.ndarray, slope: float) -> tuple[np.ndarray, np.ndarray]:
    """Rows run up the wall here, so +v is the next row. Returns x and y of the normal, in -1..1."""
    du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * slope
    dv = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * slope
    inv = 1.0 / np.sqrt(du * du + dv * dv + 1.0)
    return -du * inv, -dv * inv


def to_byte(a: np.ndarray) -> np.ndarray:
    return np.round(np.clip(a, 0.0, 1.0) * 255.0).astype(np.uint8)


def save(name: str, r: np.ndarray, g: np.ndarray, b: np.ndarray, a: np.ndarray) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.dstack([to_byte(r), to_byte(g), to_byte(b), to_byte(a)]), "RGBA").save(OUT / f"{name}.png", compress_level=3)
    print(f"  {name}.png", flush=True)


def stretch(h: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(h, [0.5, 99.5])
    return np.clip((h - lo) / max(hi - lo, 1e-9), 0.0, 1.0)


def load(path: Path, mode: str) -> np.ndarray:
    """A picture as floats 0..1, resized to SIZE, with row 0 at the bottom."""
    img = Image.open(path)
    if img.mode in ("I;16", "I;16B", "I"):
        arr = np.asarray(img, dtype=np.float64) / 65535.0
        img = Image.fromarray(arr.astype(np.float32), "F")
        if img.size != (SIZE, SIZE):
            img = img.resize((SIZE, SIZE), Image.Resampling.BOX)
        out = np.asarray(img, dtype=np.float64)
    else:
        img = img.convert(mode)
        if img.size != (SIZE, SIZE):
            img = img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        out = np.asarray(img, dtype=np.float64) / 255.0
    return np.flipud(out)


def wear(rng: np.random.Generator) -> None:
    n = SIZE
    blotch = even(noise(rng, n, 1.5, 12.0, 2.5))
    # Streaks: 5 cm to 1.3 m across, and nothing changes faster down the wall than once in about 5 m.
    streak = even(noise(rng, n, 12.0, 300.0, 1.3, long_v=3.0) + 0.35 * noise(rng, n, 40.0, 400.0, 0.6, long_v=6.0))
    grime = even(noise(rng, n, 10.0, 160.0, 1.6))
    mottle = even(noise(rng, n, 5.0, 40.0, 2.0))
    save("wear", blotch, streak, grime, mottle)


def from_set(spec: dict, folder: Path) -> dict:
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    meters = round(float(info["dimensions"][0]) / 1000.0, 3)
    nor = load(folder / "nor_gl.png", "RGB")
    # The picture was turned upside down with the rest, so "up" in its green channel now points along +v: nothing to change.
    height = load(folder / "disp.png", "L")
    height = stretch(height - 0.85 * periodic_blur(height, SIZE / 8.0))
    rough = load(folder / "rough.jpg", "L")
    rough_mean = float(rough.mean())
    rough = rough - 0.8 * periodic_blur(rough, SIZE / 8.0)
    rough = 0.5 + (rough - rough.mean())
    save(f"{spec['name']}_d", nor[..., 0], nor[..., 1], height, rough)
    if spec["colour"]:
        lin = to_linear(load(folder / "diff.jpg", "RGB"))
        mean = lin.reshape(-1, 3).mean(axis=0)
        low = np.maximum(periodic_blur(lin, SIZE / 10.0), 1e-4)
        lin = lin * (mean[None, None, :] / low) ** 0.9
        ratio = lin / lin.reshape(-1, 3).mean(axis=0)[None, None, :]
        hollow = 0.5 + 2.5 * (height - periodic_blur(height, 5.0))
        save(f"{spec['name']}_c", 0.5 * ratio[..., 0], 0.5 * ratio[..., 1], 0.5 * ratio[..., 2], hollow)
    authors = ", ".join(info.get("authors", {}).keys())
    return {"name": spec["name"], "meters": meters, "colour": bool(spec["colour"]), "roughness": round(rough_mean, 3), "source": {"asset": spec["asset"], "title": info.get("name", spec["asset"]), "authors": authors, "license": "CC0 1.0", "url": f"https://polyhaven.com/a/{spec['asset']}"}}


def computed(rng: np.random.Generator) -> list[dict]:
    n = SIZE
    # Painted sheet metal and trim, 1 m across: the faint orange peel of sprayed paint, and a little roller texture.
    peel = noise(rng, n, 90.0, 420.0, 1.0)
    peel = peel / peel.std()
    h = 0.5 + 0.12 * peel
    nx, ny = normal_from_height(h, 2.2)
    save("metal_d", 0.5 + 0.5 * nx, 0.5 + 0.5 * ny, h, 0.5 + 0.1 * even(noise(rng, n, 4.0, 60.0, 1.5)) - 0.05)
    # Sawn boards, 1.2 m across, grain along u. No gaps between boards: whoever draws the boards draws those.
    fibre = np.rot90(noise(rng, n, 40.0, 500.0, 1.0, long_v=5.0))
    rings = np.rot90(noise(rng, n, 8.0, 60.0, 1.6, long_v=1.5))
    g = 0.7 * fibre / fibre.std() + 0.5 * rings / rings.std()
    h = stretch(g)
    nx, ny = normal_from_height(h, 5.0)
    save("wood_d", 0.5 + 0.5 * nx, 0.5 + 0.5 * ny, h, 0.5 + 0.25 * (0.5 - h))
    made = {"asset": None, "title": "computed in labs/surfaces/tools/build_layers.py", "authors": "this project", "license": "own work", "url": None}
    return [{"name": "metal", "meters": 1.0, "colour": False, "roughness": 0.5, "source": made}, {"name": "wood", "meters": 1.2, "colour": False, "roughness": 0.6, "source": made}]


def main() -> None:
    offline = "--offline" in sys.argv
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")), None)
    rng = np.random.default_rng(20261225)
    old = json.loads((OUT / "layers.json").read_text(encoding="utf-8")) if (OUT / "layers.json").exists() else {"sets": []}
    done = {s["name"]: s for s in old.get("sets", [])}
    if only is None or "wear" in only:
        print("wear", flush=True)
        wear(rng)
    for spec in SETS:
        if only is not None and spec["name"] not in only:
            continue
        print(spec["name"], flush=True)
        done[spec["name"]] = from_set(spec, download(spec["asset"], offline))
    if only is None or "computed" in only:
        print("computed", flush=True)
        for s in computed(np.random.default_rng(7)):
            done[s["name"]] = s
    order = [s["name"] for s in SETS] + ["metal", "wood"]
    sets = [done[n] for n in order if n in done]
    (OUT / "layers.json").write_text(json.dumps({"size": SIZE, "wearMeters": WEAR_METERS, "sets": sets}, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(sets)} sets -> {OUT}")


if __name__ == "__main__":
    main()
