"""Roof colors, measured from the city's aerial photos.

    build(area="campus", box=None, out_file=data/derived/roof_colors.json)

For every building of public/data/manifest.json with its center in `box` (min_x, min_z, max_x, max_z, game meters):

    "<id>": {"srgb": "#rrggbb", "linear": [r, g, b], "confidence": "high" | "low", "share": 0..1, "year": 2026}

The color is the surface's own (albedo), not the picture's: tone.py scales every year to our concrete. `srgb` and
`linear` are the same color. `share` is how much of the lit roof has it. A roof is "high" when enough of it lies in open
sun and one color rules; the rest (in shade, under trees, tall and leaning, a patchwork) is "low" and better ignored.

How: the footprint, drawn in by 1 m plus an eighth of the height because tall buildings lean outward in the photos; out
go shaded pixels and leaves; of what is left, the most common brightness, and the middle color of the pixels near it.
Solar panels are the usual second peak. They are left out when enough roof shows beside them.
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from .photos import ROOT, Photos, folder
from .tone import gain, peak, to_linear, to_srgb

STEP = 0.15
YEARS = (2026, 2024, 2025)
SHADE = {2026: 92, 2025: 105, 2024: 105, 2022: 125}   # mean of R, G, B below which a light roof is in shadow


def _mask(entry, x0, z0, w, h):
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for part in entry["footprint"]:
        d.polygon([((x - x0) / STEP, (z - z0) / STEP) for x, z in part["outer"]], fill=1)
        for hole in part.get("holes") or ():
            d.polygon([((x - x0) / STEP, (z - z0) / STEP) for x, z in hole], fill=0)
    return np.asarray(im) > 0


def _measure(photos, entry):
    pts = np.array([p for part in entry["footprint"] for p in part["outer"]])
    x0, z0 = pts.min(0) - 1
    x1, z1 = pts.max(0) + 1
    rgb, have = photos.crop(x0, z0, x1, z1, STEP)
    if not have.any():
        return None
    inside = _mask(entry, x0, z0, rgb.shape[1], rgb.shape[0])
    deep = ndimage.distance_transform_edt(np.pad(inside, 1))[1:-1, 1:-1] * STEP
    height = entry.get("height") or 5
    rim = min(1 + height / 8, 0.6 * float(deep.max()))
    a = rgb[(deep >= rim) & have].astype(np.float32)
    if len(a) < 200:
        return None
    lum = a.mean(1)
    leaves = (a[:, 1] > a[:, 0] * 1.04) & (a[:, 1] > a[:, 2] * 1.12)
    panels = (a[:, 2] > a[:, 0] * 0.98) & (lum < 110)
    lit = (lum > SHADE[photos.year]) & ~leaves
    if (lit & ~panels).sum() > 0.2 * len(a):
        lit &= ~panels
    dark = False
    if lit.mean() < 0.25:
        # a dark roof (tar, dark shingle) looks like shade: take it when nearly nothing on it is brighter
        lit = ~leaves & (lum > 40)
        dark = True
        if lit.mean() < 0.3:
            return None
    p, share = peak(lum[lit], 0)
    if p is None:
        return None
    near = lit & (np.abs(lum - p) < 14)
    linear = to_linear(np.median(a[near], 0)) * gain(photos.year)
    sure = not dark and share >= 0.4 and lit.mean() >= 0.35 and height <= 45
    return {"linear": linear, "share": share, "lit": float(lit.mean()), "sure": sure}


def build(area="campus", box=None, out_file=None, manifest=None, log=print):
    manifest = Path(manifest or ROOT / "public" / "data" / "manifest.json")
    out_file = Path(out_file or ROOT / "data" / "derived" / "roof_colors.json")
    entries = json.loads(manifest.read_text(encoding="utf-8"))["buildings"]
    if box:
        entries = [e for e in entries if box[0] <= e["anchor"][0] <= box[2] and box[1] <= e["anchor"][2] <= box[3]]
    entries.sort(key=lambda e: (math.floor(e["anchor"][2] / 120), e["anchor"][0]))   # tile by tile, one tile in memory
    best = {}
    for year in YEARS:
        if not folder(area, year).exists():
            continue
        photos = Photos(area, year)
        for e in entries:
            if best.get(e["id"], {}).get("sure"):
                continue
            m = _measure(photos, e)
            if m and (e["id"] not in best or m["sure"]):
                best[e["id"]] = {**m, "year": year}
        log(f"  {year}: {sum(b['sure'] for b in best.values())} sure of {len(entries)}")
    out = {}
    for key in sorted(best):
        b = best[key]
        srgb = np.rint(to_srgb(b["linear"])).astype(int)
        out[key] = {"srgb": "#%02x%02x%02x" % tuple(srgb), "linear": [round(float(v), 3) for v in np.clip(b["linear"], 0, 1)],
                    "confidence": "high" if b["sure"] else "low", "share": round(b["share"], 2), "year": b["year"]}
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    log(f"  {out_file}: {len(out)} roofs, {sum(v['confidence'] == 'high' for v in out.values())} high")
    return out
