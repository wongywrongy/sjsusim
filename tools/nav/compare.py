"""Draws the built graphs over the aerial evidence, to see with your own eyes what is wrong.

    python tools/nav/compare.py                         # the ten junctions of the README, photo and lidar side by side
    python tools/nav/compare.py 100 -300 60 out.png     # x z half-size [out] [photo|lidar|plain] [layers, "ltjwdp"]

Needs Pillow (and numpy for the lidar picture). Not part of the build. Pictures go to .tmp/nav/.
Photo: data/raw/nav_ortho.jpg (USDA NAIP, 2022, 0.6 m on the ground). Lidar: brightness of the 2020 laser returns,
where road paint shows up; make it first with "lidar_paint.py raster".
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[2]
NAV = ROOT / "public" / "data" / "nav"
OUT = ROOT / ".tmp" / "nav"
Image.MAX_IMAGE_PIXELS = None

JUNCTIONS = json.loads((ROOT / "tools" / "nav" / "junctions.json").read_text(encoding="utf-8"))
COLORS = {
    "car": (255, 214, 64), "bike": (80, 235, 120), "straight": (70, 190, 255), "left": (255, 120, 220), "right": (255, 160, 60), "uturn": (190, 130, 255),
    "sidewalk": (255, 255, 255), "path": (240, 240, 170), "crossing": (255, 60, 60), "steps": (180, 120, 60), "ramp": (120, 200, 200), "open": (170, 170, 255),
}


def font(px):
    try:
        return ImageFont.truetype("arial.ttf", px)
    except OSError:
        return ImageFont.load_default()


def background(kind, x0, z0, x1, z1, k):
    size = (int((x1 - x0) * k), int((z1 - z0) * k))
    if kind == "photo":
        meta = json.loads((ROOT / "data/raw/nav_ortho.json").read_text(encoding="utf-8"))
        im = background.cache.setdefault("photo", Image.open(ROOT / "data/raw/nav_ortho.jpg").convert("RGB"))
        g = meta["mPerPx"]
        box = [(x0 - meta["minX"]) / g, (z0 - meta["minZ"]) / g, (x1 - meta["minX"]) / g, (z1 - meta["minZ"]) / g]
        return ImageEnhance.Brightness(im.transform(size, Image.EXTENT, box, Image.BICUBIC)).enhance(0.8)
    if kind == "lidar":
        import numpy as np
        a = background.cache.setdefault("lidar", np.load(OUT / "intensity.npy", mmap_mode="r"))
        i0, j0 = int((x0 + 400) / 0.25), int((z0 + 597) / 0.25)
        i1, j1 = int((x1 + 400) / 0.25), int((z1 + 597) / 0.25)
        big = np.full((j1 - j0, i1 - i0), np.nan, dtype="float32")
        a0, b0 = max(0, j0), max(0, i0)
        part = a[a0:min(j1, a.shape[0]), b0:min(i1, a.shape[1])]
        big[a0 - j0:a0 - j0 + part.shape[0], b0 - i0:b0 - i0 + part.shape[1]] = part
        ok = big[~np.isnan(big)]
        lo, hi = (np.percentile(ok, 3), np.percentile(ok, 98.5)) if ok.size else (0, 1)
        g = np.nan_to_num(np.clip((big - lo) / max(1e-6, hi - lo), 0, 1), nan=0.15)
        return Image.fromarray((g * 215).astype("uint8")).convert("RGB").resize(size, Image.BICUBIC)
    return Image.new("RGB", size, (38, 42, 48))


background.cache = {}


def load():
    out = {}
    for n in ("roads", "walk", "doors"):
        p = NAV / (n + ".json")
        out[n] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    out["manifest"] = json.loads((ROOT / "public/data/manifest.json").read_text(encoding="utf-8"))["buildings"]
    return out


def arrow(d, a, b, color, size):
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    p = [(b[0] + size * math.cos(ang + s), b[1] + size * math.sin(ang + s)) for s in (0, 2.5, -2.5)]
    d.polygon(p, fill=color)


def draw(data, x, z, half, kind="photo", k=None, labels=True, layers="lntjwdp"):
    """layers: l lanes, n lane names, t turns, j junctions, w walkways, d doors, p parking."""
    k = k or min(14.0, 1100.0 / (2 * half))
    x0, z0, x1, z1 = x - half, z - half, x + half, z + half
    im = background(kind, x0, z0, x1, z1, k)
    d = ImageDraw.Draw(im, "RGBA")
    q = lambda p: ((p[0] - x0) * k, (p[1] - z0) * k)  # noqa: E731
    near = lambda pts: any(x0 - 5 < p[0] < x1 + 5 and z0 - 5 < p[1] < z1 + 5 for p in pts) or len(pts) == 2  # noqa: E731
    f = font(11)
    for b in data["manifest"]:
        for poly in b["footprint"]:
            if near(poly["outer"]):
                d.polygon([q(p) for p in poly["outer"]], outline=(255, 90, 90, 255), fill=(255, 90, 90, 40 if kind != "plain" else 70))
    R = data["roads"]
    if R:
        if "p" in layers:
            for s in R["parking"]:
                if not (x0 < s["x"] < x1 and z0 < s["z"] < z1):
                    continue
                a = math.radians(s["bearingDeg"])
                dx, dz = math.sin(a), -math.cos(a)
                h, w = (3.2, 1.1) if s["kind"] == "curb" else (2.6, 1.25)
                d.polygon([q((s["x"] + dx * i * h - dz * j * w, s["z"] + dz * i * h + dx * j * w)) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))], outline=(150, 220, 255, 200))
        if "l" in layers:
            for l in R["lanes"]:
                if not near(l["points"]):
                    continue
                c = COLORS[l["use"]]
                pts = [q(p) for p in l["points"]]
                d.line(pts, fill=c + (255,), width=max(1, int(k * 0.22)))
                L = sum(math.dist(l["points"][i], l["points"][i + 1]) for i in range(len(l["points"]) - 1))
                s, step = min(2.0, L * 0.6), 14.0
                while s < L:
                    t = s
                    for i in range(len(l["points"]) - 1):
                        a, b = l["points"][i], l["points"][i + 1]
                        g = math.dist(a, b)
                        if t <= g and g > 0:
                            p = (a[0] + (b[0] - a[0]) * t / g, a[1] + (b[1] - a[1]) * t / g)
                            arrow(d, q(a), q(p), c + (255,), k * 0.75)
                            break
                        t -= g
                    s += step
                if "n" in layers and labels and k > 7:
                    d.text(q(l["points"][-1]), l["id"].split(".")[-1][-3:], fill=(255, 255, 255, 230), font=f)
        if "t" in layers:
            for t in R["turns"]:
                if near(t["points"]):
                    d.line([q(p) for p in t["points"]], fill=COLORS[t["kind"]] + (190,), width=max(1, int(k * 0.12)))
        if "j" in layers:
            stops = {s for j in R["junctions"] for s in j.get("stops", [])}
            sig = {j["id"] for j in R["junctions"] if j["control"] == "signal"}
            for l in R["lanes"]:
                p = l["points"][-1]
                if l["use"] == "car" and x0 < p[0] < x1 and z0 < p[1] < z1:
                    c = (255, 40, 40) if l["id"] in stops else (60, 255, 120) if l.get("to") in sig else None
                    if c:
                        a, b = l["points"][-2], l["points"][-1]
                        g = math.dist(a, b) or 1
                        nx, nz = -(b[1] - a[1]) / g * l["width"] / 2, (b[0] - a[0]) / g * l["width"] / 2
                        d.line([q((p[0] + nx, p[1] + nz)), q((p[0] - nx, p[1] - nz))], fill=c + (255,), width=max(2, int(k * 0.35)))
            for j in R["junctions"]:
                if x0 < j["x"] < x1 and z0 < j["z"] < z1:
                    c = {"signal": (60, 255, 120), "stop": (255, 40, 40), "yield": (255, 200, 40), "none": (170, 170, 170)}[j["control"]]
                    px, pz = q((j["x"], j["z"]))
                    w = 5 if j["control"] != "none" else 3
                    d.ellipse([px - w, pz - w, px + w, pz + w], fill=c + (255,), outline=(0, 0, 0, 255))
                    if labels and k > 7:
                        d.text((px + 7, pz - 6), "%s %s" % (j["id"], j["control"]), fill=c + (255,), font=f)
    W = data["walk"]
    if W and "w" in layers:
        for e in W["edges"]:
            if near(e["points"]):
                c = COLORS[e["kind"]]
                if e.get("guessed") and e["kind"] != "open":
                    c = tuple(int(v * 0.75) for v in c)
                d.line([q(p) for p in e["points"]], fill=c + (255,), width=max(1, int(k * (0.3 if e["kind"] == "crossing" else 0.16))))
        if k > 5:
            for n in W["nodes"]:
                if x0 < n["x"] < x1 and z0 < n["z"] < z1:
                    a, b = q((n["x"], n["z"]))
                    d.ellipse([a - 2, b - 2, a + 2, b + 2], fill=(20, 20, 20, 255), outline=(255, 255, 255, 255))
    D = data["doors"]
    if D and "d" in layers:
        for o in D:
            if x0 < o["x"] < x1 and z0 < o["z"] < z1:
                a = math.radians(o["bearingDeg"])
                p, e = q((o["x"], o["z"])), q((o["x"] + 2.5 * math.sin(a), o["z"] - 2.5 * math.cos(a)))
                c = {"map": (60, 160, 255), "model": (255, 80, 255), "photo": (60, 255, 200), "guess": (160, 160, 160)}[o["source"]]
                d.line([p, e], fill=c + (255,), width=2)
                d.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=c + (255,), outline=(0, 0, 0, 255))
    d.line([(12, im.height - 14), (12 + 10 * k, im.height - 14)], fill=(255, 255, 255, 255), width=3)
    d.text((14, im.height - 30), "10 m", fill=(255, 255, 255, 255), font=f)
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    a = sys.argv[1:]
    if a:
        x, z, half = float(a[0]), float(a[1]), float(a[2])
        out = a[3] if len(a) > 3 else str(OUT / "compare.png")
        draw(data, x, z, half, a[4] if len(a) > 4 else "photo", layers=a[5] if len(a) > 5 else "lntjwdp").save(out)
        print(out)
        return
    for j in JUNCTIONS:
        both = [draw(data, j["x"], j["z"], j["half"], kind) for kind in ("photo", "lidar")]
        im = Image.new("RGB", (both[0].width * 2 + 8, both[0].height))
        im.paste(both[0], (0, 0))
        im.paste(both[1], (both[0].width + 8, 0))
        im.save(OUT / ("compare_%s.png" % j["id"]))
        print(OUT / ("compare_%s.png" % j["id"]))


if __name__ == "__main__":
    main()
