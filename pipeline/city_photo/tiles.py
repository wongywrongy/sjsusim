"""The photo layer of the ground: how much lighter, darker or warmer the real ground is than our own material, everywhere.

    build(area="campus", box=None, out_textures=None, out_data=None)

A tile does not hold the photo. It holds the photo divided by the usual color of that surface (lit concrete, lit lawn,
lit asphalt, measured per year), so 1 means "as our own material" and the game only multiplies. Shadows, tree crowns,
leaning buildings, cars and people are cut out first; other years fill the holes where they show the ground in open
sun, then the surroundings of the same surface, then plain 1. So nothing dark or light is baked in that is not on the
ground, and where nothing is known our own material stays as it is.

Stored value: sqrt(ratio / 4), so 0.5 is neutral. The grid is fixed in world meters: tile (i, j) covers
x 63 i .. 63 (i + 1), z 63 j .. 63 (j + 1), plus a border of 0.5 m on every side so neighbors filter alike.

    <out_textures>/<level>/<i>_<j>.ktx2     level 1: 512 px (0.125 m), level 0: 1024 px (0.0625 m), only inside `fine`
    <out_textures>/far.ktx2                 the whole box at 0.5 m per pixel
    <out_data>/index.json                   grid, list of tiles, far picture, surface tints for the view from the air

Needs what our ground is made of, as a picture: `npx tsx labs/photo/tools/surface.ts` (data/cache/city_photo/).
Pictures in between lie in data/cache/city_photo/tiles_<area>/ and never leave the cache. One tile at a time in memory.
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from .photos import ROOT, Photos, folder
from .tone import gain, to_linear

CACHE = ROOT / "data" / "cache" / "city_photo"
YEARS = (2026, 2025, 2024, 2022)
TRUST = {2026: 1.0, 2025: 0.35, 2024: 0.35, 2022: 0.2}
SIZE = 63.0        # meters of ground per tile
RIM = 0.5          # meters of border on each side
MARGIN = 9.0       # extra meters worked on around a tile, so filters see what lies beside it
STEP = 0.0625      # meters per pixel while working
FAR = 0.5          # meters per pixel of the far picture
RANGE = 4.0        # the largest ratio a texel can hold

# Surfaces that look alike in the photo share one reference and may fill each other's holes.
GROUP = {"concrete": 1, "plates": 1, "curb": 1, "steps": 1, "road": 2, "parking": 2, "asphalt": 2, "lawn": 3, "base": 4, "garden": 4,
         "treeWell": 4, "soil": 5, "urban": 6, "yard": 7, "pavers": 8, "court": 9}
# How each surface takes the photo: exponent, smallest and largest ratio, blur in meters, shadow below this share of the reference.
RULE = {"concrete": (1.0, 0.55, 1.45, 0, 0.62), "plates": (1.0, 0.55, 1.45, 0, 0.62), "curb": (0.6, 0.7, 1.3, 0.3, 0.62), "steps": (0.5, 0.7, 1.3, 0.3, 0.62),
        "road": (0.9, 0.7, 1.4, 1.2, 0.58), "parking": (1.35, 0.55, 3.6, 0, 0.55), "asphalt": (1.2, 0.6, 2.4, 0, 0.55),
        "lawn": (1.0, 0.45, 2.0, 0, 0.5), "base": (0.8, 0.5, 2.0, 0.25, 0.4), "garden": (0.8, 0.5, 2.0, 0.25, 0.4), "treeWell": (0.6, 0.6, 1.6, 0.4, 0.4),
        "soil": (1.0, 0.5, 1.6, 0, 0.55), "pavers": (0.8, 0.6, 1.5, 0, 0.55), "court": (0.7, 0.6, 1.6, 0, 0.5),
        "urban": (1.0, 0.3, 3.2, 0, 0.0), "yard": (1.0, 0.3, 3.2, 0, 0.0)}
OPEN = ("urban", "yard")   # not mapped in detail: here the photo's own color counts, not its deviation from one surface


def _blur(a, meters, step):
    """Gaussian blur. Wide ones run on a smaller copy: same result to the eye, a fraction of the time."""
    s = 1
    while meters / step / s > 5:
        s *= 2
    if s == 1:
        return ndimage.gaussian_filter(a, [meters / step] * 2 + [0] * (a.ndim - 2), truncate=3)
    h, w = a.shape[:2]
    ph, pw = -h % s, -w % s
    b = np.pad(a, [(0, ph), (0, pw)] + [(0, 0)] * (a.ndim - 2), "edge") if ph or pw else a
    b = b.reshape(b.shape[0] // s, s, b.shape[1] // s, s, *a.shape[2:]).mean((1, 3), dtype=np.float32)
    b = ndimage.gaussian_filter(b, [meters / step / s] * 2 + [0] * (a.ndim - 2), truncate=3)
    b = ndimage.zoom(b, [s, s] + [1] * (a.ndim - 2), order=1, mode="nearest", grid_mode=True)
    return b[:h, :w]


def _grow(m, meters, step):
    return ndimage.distance_transform_cdt(~m, "chessboard") * step < meters if m.any() else m


def _depth(m, step):
    """Meters to the nearest pixel outside the mask."""
    return ndimage.distance_transform_cdt(m, "chessboard") * step


class Ground:
    """What our ground is made of, and what stands on it: class ids, heights above the ground, footprints, crowns."""

    def __init__(self, cache, data):
        m = json.loads((cache / "surface.json").read_text(encoding="utf-8"))
        self.names, self.linear = m["names"], m["linear"]
        self.min, self.cell = (m["minX"], m["minZ"]), m["cell"]
        self.surf = np.fromfile(cache / "surface.u8", np.uint8).reshape(m["height"], m["width"])
        self.box = (m["minX"], m["minZ"], m["minX"] + m["width"] * m["cell"], m["minZ"] + m["height"] * m["cell"])
        self.tall = None
        d = ROOT / "data" / "derived"
        if (d / "dsm_height.npy").exists():
            t = json.loads((d / "dsm_height.json").read_text(encoding="utf-8"))
            kind = np.load(d / "dsm_class.npy", mmap_mode="r")
            high = np.load(d / "dsm_height.npy", mmap_mode="r")
            self.tall = (np.asarray(high) > 1.3) & (np.asarray(kind) != 2)
            # single cells are lamp posts and wires; cars of 2020 are class 1 and mostly gone
            self.tall = ndimage.binary_opening(self.tall, np.ones((3, 3)))
            self.tall_at = (t["minX"], t["minZ"], t["cell"])
        self.buildings = [(np.array([p for q in b["footprint"] for p in q["outer"]]), b["footprint"], b.get("height") or 5)
                          for b in json.loads((data / "manifest.json").read_text(encoding="utf-8"))["buildings"]]
        self.trees = [(t["x"], t["z"], t["crownRadius"], t["height"]) for t in json.loads((data / "trees.json").read_text(encoding="utf-8"))]
        fixes = ROOT / "data" / "overrides" / "ground.json"
        fixes = json.loads(fixes.read_text(encoding="utf-8")) if fixes.exists() else {}
        self.changed = [(c["ring"], c["since"]) for c in fixes.get("changed", [])]

    def changed_here(self, x0, z0, w, h, step):
        """[(mask, year)]: ground that was something else before that year."""
        out = []
        for ring, since in self.changed:
            im = Image.new("L", (w, h), 0)
            ImageDraw.Draw(im).polygon([((x - x0) / step, (z - z0) / step) for x, z in ring], fill=1)
            m = np.asarray(im) > 0
            if m.any():
                out.append((m, since))
        return out

    def classes(self, x0, z0, w, h, step):
        c = np.floor((x0 + (np.arange(w) + 0.5) * step - self.min[0]) / self.cell).astype(int)
        r = np.floor((z0 + (np.arange(h) + 0.5) * step - self.min[1]) / self.cell).astype(int)
        ok = ((r >= 0) & (r < self.surf.shape[0]))[:, None] & ((c >= 0) & (c < self.surf.shape[1]))[None]
        out = self.surf[np.clip(r, 0, self.surf.shape[0] - 1)][:, np.clip(c, 0, self.surf.shape[1] - 1)]
        return np.where(ok, out, 255)

    def covered(self, x0, z0, w, h, step):
        """Pixels where a roof, a crown or something else tall hides the ground, or leans over it."""
        im = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(im)
        x1, z1 = x0 + w * step, z0 + h * step
        p = lambda x, z: ((x - x0) / step, (z - z0) / step)
        for pts, foot, high in self.buildings:
            lean = min(4.0, 0.4 + 0.06 * high)
            lo, hi = pts.min(0) - lean, pts.max(0) + lean
            if hi[0] < x0 or lo[0] > x1 or hi[1] < z0 or lo[1] > z1:
                continue
            for q in foot:
                ring = [p(*c) for c in q["outer"]]
                d.polygon(ring, fill=1)
                d.line(ring + ring[:1], fill=1, width=max(1, round(2 * lean / step)), joint="curve")
        for x, z, r, high in self.trees:
            r = r * 1.1 + 0.4 + 0.02 * high
            if x + r > x0 and x - r < x1 and z + r > z0 and z - r < z1:
                a, b = p(x - r, z - r), p(x + r, z + r)
                d.ellipse((*a, *b), fill=1)
        out = np.asarray(im) > 0
        if self.tall is not None:
            tx, tz, cell = self.tall_at
            c = np.rint((x0 + (np.arange(w) + 0.5) * step - tx) / cell).astype(int)
            r = np.rint((z0 + (np.arange(h) + 0.5) * step - tz) / cell).astype(int)
            c, r = np.clip(c, 0, self.tall.shape[1] - 1), np.clip(r, 0, self.tall.shape[0] - 1)
            grown = ndimage.binary_dilation(self.tall[r.min():r.max() + 1, c.min():c.max() + 1], iterations=1)
            out = out | grown[r - r.min()][:, c - c.min()]
        return out


def references(area, ground, log=print):
    """{year: {surface: [r, g, b]}}: the linear photo color of each surface in open sun. Kept in the cache."""
    path = CACHE / f"references_{area}.json"
    if path.exists():
        return {int(y): v for y, v in json.loads(path.read_text(encoding="utf-8")).items()}
    step = 0.25
    x0, z0, x1, z1 = ground.box
    out = {}
    for year in YEARS:
        if not folder(area, year).exists():
            continue
        photos = Photos(area, year)
        picks = {n: [] for n in GROUP}
        for zs in np.arange(z0, z1, 120):
            h = round(min(120, z1 - zs) / step)
            w = round((x1 - x0) / step)
            rgb, have = photos.crop(x0, zs, x0 + w * step, zs + h * step, step)
            cls = ground.classes(x0, zs, w, h, step)
            free = have & ~ground.covered(x0, zs, w, h, step)
            for i, n in enumerate(ground.names):
                if n not in picks or n in OPEN:
                    continue
                m = ndimage.binary_erosion(cls == i, iterations=3 if n in ("lawn", "road", "parking", "concrete", "plates") else 1) & free
                if m.any():
                    a = rgb[m]
                    picks[n].append(a[:: max(1, len(a) // 20000)])
        ref = {}
        for n, parts in picks.items():
            if not parts:
                continue
            a = to_linear(np.concatenate(parts))
            lum = a.mean(1)
            # lit and shaded ground are two humps on a log scale: split where the two halves are most alike inside
            v = np.log(np.maximum(lum, 1e-3))
            cuts = np.linspace(*np.percentile(v, [5, 95]), 40)[1:-1]
            cost = [v[v < c].var() * (v < c).mean() + v[v >= c].var() * (v >= c).mean() for c in cuts]
            lit = v >= cuts[int(np.argmin(cost))]
            ref[n] = [round(float(c), 4) for c in np.median(a[lit], 0)]
        out[year] = ref
        log(f"  {year}: " + ", ".join(f"{n} {'/'.join(f'{c:.2f}' for c in v)}" for n, v in ref.items()))
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


def _tile(ground, photos, refs, x0, z0, w, h, step):
    """Ratio picture (h, w, 3), float32, 1 = our own material."""
    cls = ground.classes(x0, z0, w, h, step)
    names = ground.names
    group = np.zeros(256, np.uint8)
    table = np.zeros((5, 256), np.float32)
    table[0], table[1], table[2] = 1, 1, 1
    for i, n in enumerate(names):
        group[i] = GROUP.get(n, 0)
        if n in RULE:
            table[:, i] = RULE[n]
    grp = group[cls]
    if not grp.any():
        return None
    hidden = ground.covered(x0, z0, w, h, step) | (grp == 0)
    # Half a step of class cell and a little misfit: right at a border the photo may show the neighbor's color.
    g = grp.astype(np.int16)
    edge = np.zeros(g.shape, bool)
    edge[:, 1:] |= g[:, 1:] != g[:, :-1]
    edge[1:] |= g[1:] != g[:-1]
    far_from_edge = ndimage.distance_transform_cdt(~edge, "chessboard") * step
    hidden |= (far_from_edge < 0.3) & ~np.isin(grp, (6, 7))
    shade_at = table[4][cls]
    open_land = np.isin(cls, [names.index(n) for n in OPEN if n in names])
    lots = np.isin(cls, [i for i, n in enumerate(names) if n in ("parking", "asphalt")])

    changed = ground.changed_here(x0, z0, w, h, step)
    logs, weights = [], []
    for year, ph in photos.items():
        rgb, have = ph.crop(x0, z0, x0 + w * step, z0 + h * step, step)
        if not have.any():
            continue
        ref = np.ones((256, 3), np.float32)
        for i, n in enumerate(names):
            if n in OPEN:
                ref[i] = np.array(ground.linear[n]) / gain(year)
            elif n in refs[year]:
                ref[i] = refs[year][n]
        lin = to_linear(rgb)
        r = lin / ref[cls]
        soft3 = _blur(r, 0.2, step)
        soft = soft3.mean(2)
        off = hidden | ~have | (rgb.min(2) > 250)
        blue = soft3[..., 2] / np.maximum(soft3[..., 0], 1e-3)
        shade = (soft < shade_at) | ((blue > 1.35) & (soft < 0.9) & ~open_land)
        # Open land has no reference to be darker than: shade there is simply dark.
        shade |= open_land & (_blur(lin.mean(2), 0.25, step) < 0.32 * float(np.mean(refs[year].get("concrete", (0.4,)))))
        shade = ndimage.binary_opening(shade, np.ones((3, 3)))
        # Shadows of trunks, posts and wires: narrow dark bands on an otherwise even surface.
        k = max(1, round(0.25 / step))
        small = soft[::k, ::k]
        dip = ndimage.grey_closing(small, size=(9, 9)) - small
        dip = np.repeat(np.repeat(dip, k, 0), k, 1)[:h, :w]
        shade |= (dip > 0.16) & np.isin(grp, (1, 3))
        # Cars and people: blobs far from the surface's color, wider than a painted line.
        lim = np.where(lots, 1.35, 1.5)
        blob = ndimage.binary_opening((soft > lim) & ~open_land & (grp != 4), np.ones((5, 5)) if step > 0.1 else np.ones((9, 9)))
        blob = _grow(blob, 0.5, step)
        lit = ~off & ~_grow(shade, 0.7, step) & ~blob
        for t in changed:
            if year < t[1]:
                lit &= ~t[0]
                off = off | t[0]
        l3 = np.log(np.clip(r, 0.02, 8)).astype(np.float32)
        logs.append(l3)
        weights.append((np.clip(_depth(lit, step) / 0.6, 0, 1) * TRUST[year]).astype(np.float32))
        # In shade the light is blue and weak but even: there each spot is compared with the same surface around it.
        dark = shade & ~off & ~blob & ~open_land & np.isin(grp, (1, 2, 3, 5, 9))
        dark &= _depth(dark, step) > 0.6
        if dark.mean() > 0.002:
            fine3 = _blur(l3, 0.1, step)
            rel = np.zeros_like(l3)
            for q in np.unique(grp[dark]):
                m = dark & (grp == q)
                under = _blur(m.astype(np.float32), 2.5, step)
                rel[m] = (fine3 - _blur(fine3 * m[..., None], 2.5, step) / np.maximum(under, 1e-3)[..., None])[m]
            tone = rel.mean(2, keepdims=True)
            rel = np.clip(tone, -0.4, 0.4) + 0.3 * (rel - tone)   # brightness is sound in shade, color mostly noise
            weights.append((np.clip(_depth(dark, step) / 0.6, 0, 1) * 0.4 * TRUST[year]).astype(np.float32))
            logs.append(rel)
    if not logs:
        return None
    logs, weights = np.stack(logs), np.stack(weights)
    # Years that disagree with the middle one at a spot (a parked car, a new patch of shade) lose their say.
    seen = (weights > 0.05).sum(0)
    lum = np.where(weights > 0.05, logs.mean(3), np.nan)
    if (seen >= 3).any():
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mid = np.nanmedian(lum, 0)
        weights *= np.where(seen >= 3, np.exp(-np.nan_to_num(lum - mid) ** 2 / (2 * 0.22 ** 2)), 1)
    total = weights.sum(0)
    value = (logs * weights[..., None]).sum(0) / np.maximum(total, 1e-4)[..., None]
    known = np.clip(total / 0.3, 0, 1)
    del logs, weights
    # Fill what no year shows: from the same surface nearby, less and less sure with distance, then plain 1.
    out = value * known[..., None]
    left = 1 - known
    for meters, keep in ((0.5, 0.9), (1.5, 0.75), (5.0, 0.55)):
        for q in np.unique(grp[::4, ::4]):
            if q == 0:
                continue
            m = (grp == q) & (total > 0.05)
            if not m.any():
                continue
            k = (m * known).astype(np.float32)
            top = _blur(value * k[..., None], meters, step)
            under = _blur(k, meters, step)
            here = (grp == q) & (left > 1e-3)
            sure = np.clip(under[here] / 0.25, 0, 1)
            take = left[here] * sure
            out[here] += (top[here] / np.maximum(under[here], 1e-4)[:, None]) * keep * take[:, None]
            left[here] -= take
    del value
    # Each surface takes its own amount, some only the soft part of it.
    soft_by = table[3][cls]
    for meters in sorted(set(np.unique(soft_by)) - {0.0}):
        m = soft_by == meters
        k = _blur(m.astype(np.float32), float(meters), step)
        b = _blur(out * m[..., None], float(meters), step) / np.maximum(k, 1e-3)[..., None]
        out[m] = b[m]
    out *= table[0][cls][..., None]
    lum = out.mean(2)
    lo, hi = np.log(table[1][cls]), np.log(table[2][cls])
    out += (np.clip(lum, lo, hi) - lum)[..., None]
    # Color casts stay small on paving; the photo's haze and compression shift them more than the ground does.
    cast = out - out.mean(2, keepdims=True)
    limit = np.where(open_land, 0.7, np.where(grp == 4, 0.3, np.where(grp == 3, 0.17, 0.1)))[..., None]
    out = out.mean(2, keepdims=True) + np.clip(cast, -limit, limit)
    out[grp == 0] = 0
    return np.exp(out)


def _encode(ratio):
    return np.rint(255 * np.sqrt(np.clip(ratio, 0, RANGE) / RANGE)).astype(np.uint8)


def _half(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def build(area="campus", box=None, out_textures=None, out_data=None, fine=None, data=None, only=None, encode=True, log=print):
    """`box`: what the layer covers (default: all of our ground). `fine`: where the 0.0625 m tiles exist (default: campus)."""
    out_textures = Path(out_textures or ROOT / "public" / "textures" / "city" / area)
    out_data = Path(out_data or ROOT / "public" / "data" / "city_photo" / area)
    data = Path(data or ROOT / "public" / "data")
    ground = Ground(CACHE, data)
    refs = references(area, ground, log)
    photos = {y: Photos(area, y) for y in YEARS if y in refs}
    bx = box or ground.box
    bx = (max(bx[0], ground.box[0]), max(bx[1], ground.box[1]), min(bx[2], ground.box[2]), min(bx[3], ground.box[3]))
    if fine is None:
        ring = next((f["polygon"]["outer"] for f in json.loads((data / "areas.json").read_text(encoding="utf-8")) if f["kind"] == "campus"), None)
        r = np.array(ring) if ring else np.array([[bx[0], bx[1]], [bx[2], bx[3]]])
        fine = (*(r.min(0) - 30), *(r.max(0) + 30))
        fine_ring = r
    else:
        fine_ring = np.array([[fine[0], fine[1]], [fine[2], fine[1]], [fine[2], fine[3]], [fine[0], fine[3]]])
    work = CACHE / f"tiles_{area}"
    for lv in (0, 1):
        (work / str(lv)).mkdir(parents=True, exist_ok=True)
    fx0, fz0 = math.floor(bx[0] / 2) * 2, math.floor(bx[1] / 2) * 2
    fw, fh = math.ceil((bx[2] - fx0) / 2) * 4, math.ceil((bx[3] - fz0) / 2) * 4
    far_file = work / "far.npy"
    far = np.load(far_file) if only and far_file.exists() else np.full((fh, fw, 3), 1.0, np.float32)
    n = round((SIZE + 2 * RIM) / STEP)
    listed = {}
    for j in range(math.floor(bx[1] / SIZE), math.ceil(bx[3] / SIZE)):
        for i in range(math.floor(bx[0] / SIZE), math.ceil(bx[2] / SIZE)):
            x0, z0 = i * SIZE - RIM, j * SIZE - RIM
            if only and (i, j) not in only:
                continue
            close = _near_ring(np.array([x0 + SIZE / 2, z0 + SIZE / 2]), fine_ring, 50)
            step = STEP if close else 2 * STEP
            pad, m = round(MARGIN / step), round((SIZE + 2 * RIM) / step)
            r = _tile(ground, photos, refs, x0 - MARGIN, z0 - MARGIN, m + 2 * pad, m + 2 * pad, step)
            if r is None:
                continue
            r = r[pad:pad + m, pad:pad + m]
            near = _encode(_half(r) if close else r)
            if (np.abs(near.astype(int) - 128) > 2).mean() < 0.002:
                continue
            Image.fromarray(near).save(work / "1" / f"{i}_{j}.png")
            listed[(i, j)] = [1]
            if close:
                Image.fromarray(_encode(r)).save(work / "0" / f"{i}_{j}.png")
                listed[(i, j)].append(0)
            # its share of the far picture: whole 0.5 m cells without the border
            rim = round(RIM / step)
            core = r[rim:-rim, rim:-rim]
            k = round(FAR / step)
            q = core.reshape(core.shape[0] // k, k, core.shape[1] // k, k, 3).mean((1, 3))
            cx, cz = round((i * SIZE - fx0) / FAR), round((j * SIZE - fz0) / FAR)
            a0, b0 = max(0, -cx), max(0, -cz)
            sub = q[b0:fh - cz, a0:fw - cx]
            if sub.size:
                far[cz + b0:cz + b0 + sub.shape[0], cx + a0:cx + a0 + sub.shape[1]] = sub
        log(f"  row {j}: {len(listed)} tiles so far")
    np.save(far_file, far)
    Image.fromarray(_encode(far)).save(work / "far.png")
    tint = {}
    year = max(refs)
    for name, c in refs[year].items():
        own = np.array(ground.linear[name])
        # from the air the surface goes to the photo's color, but never further than a factor of 1.6
        tint[name] = [round(float(v), 3) for v in np.clip(np.array(c) * gain(year) / own, 1 / 1.6, 1.6)]
    if only:
        old = work / "listed.json"
        if old.exists():
            for key, lv in json.loads(old.read_text(encoding="utf-8")).items():
                listed.setdefault(tuple(int(v) for v in key.split("_")), lv)
    (work / "listed.json").write_text(json.dumps({f"{i}_{j}": lv for (i, j), lv in sorted(listed.items())}) + "\n", encoding="utf-8")
    index = {"version": 1, "size": SIZE, "rim": RIM, "range": RANGE, "px": {"0": n, "1": n // 2},
             "far": {"file": "far.ktx2", "minX": fx0, "minZ": fz0, "width": fw, "height": fh, "mPerPx": FAR},
             "tiles": {str(lv): [f"{i}_{j}" for (i, j), has in sorted(listed.items()) if lv in has] for lv in (0, 1)}, "tint": tint}
    if encode:
        _pack(work, out_textures, index, log)
        out_data.mkdir(parents=True, exist_ok=True)
        (out_data / "index.json").write_text(json.dumps(index, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        log(f"  {out_data / 'index.json'}: {len(index['tiles']['1'])} tiles, {len(index['tiles']['0'])} of them also fine")
    return index


def _near_ring(c, ring, reach):
    """True when a point lies in the ring or within `reach` meters of it."""
    a, b = ring, np.roll(ring, -1, 0)
    d = b - a
    t = np.clip(((c - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
    if np.hypot(*(a + d * t[:, None] - c).T).min() <= reach:
        return True
    cross = (a[:, 1] > c[1]) != (b[:, 1] > c[1])
    x = a[:, 0] + (c[1] - a[:, 1]) * d[:, 0] / np.where(d[:, 1] == 0, 1e-9, d[:, 1])
    return bool((cross & (c[0] < x)).sum() % 2)


def _pack(work, out, index, log):
    """PNG to KTX2 (UASTC: smooth tones stay smooth, 1 byte per pixel on the graphics card)."""
    out.mkdir(parents=True, exist_ok=True)
    keep = {"far.ktx2"}
    for lv, names in index["tiles"].items():
        keep |= {f"{lv}/{n}.ktx2" for n in names}
    for f in out.rglob("*.ktx2"):
        if f.relative_to(out).as_posix() not in keep:
            f.unlink()
    node = shutil.which("node") or "node"
    subprocess.run([node, str(Path(__file__).with_name("pack.mjs")), str(work), str(out), json.dumps(sorted(keep))], check=True, cwd=ROOT)
