"""Trees of the surrounding city: the street-tree inventory plus the crowns that can be seen in the aerial imagery.

Every tree stands where one really is: either the City of San Jose lists it, or the picture shows a green crown there.
A tree is a point, a height, a crown radius, one of four shapes and a tint.
"""
import csv
import math

import numpy as np
from scipy import ndimage

import bd_common as bd
from bd_common import CITY, INNER, coords

# Keep in step with the atlas order in src/backdrop/trees.ts.
ROUND, TALL, PALM, SPIRE = 0, 1, 2, 3

SHAPE_BY_NAME = [
    ("washingtonia", PALM), ("phoenix", PALM), ("syagrus", PALM), ("trachycarpus", PALM), ("palm", PALM),
    ("archontophoenix", PALM), ("brahea", PALM), ("butia", PALM), ("chamaerops", PALM), ("livistona", PALM),
    ("cupressus", SPIRE), ("sequoia", SPIRE), ("cedrus", SPIRE), ("abies", SPIRE), ("picea", SPIRE), ("juniperus", SPIRE),
    ("calocedrus", SPIRE), ("metasequoia", SPIRE), ("thuja", SPIRE), ("pinus", TALL), ("pyrus", TALL), ("ginkgo", TALL),
    ("liquidambar", TALL), ("populus", TALL), ("eucalyptus", TALL), ("lophostemon", TALL), ("podocarpus", TALL), ("fraxinus", TALL),
]


def inventory():
    """[(x, z, height m, radius m, shape)] outside the detailed area."""
    out = []
    with open(bd.RAW / "backdrop_street_trees.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(line for line in f if not line.startswith("#")):
            if r["vacant"] == "Yes" or not r["lat"]:
                continue
            name = r["species"].lower()
            if "vacant" in name or "stump" in name or not name:
                continue
            x, z = coords.to_local(float(r["lat"]), float(r["lon"]))
            if not (CITY[0] < x < CITY[2] and CITY[1] < z < CITY[3]) or bd.dist_to_inner(x, z) <= 0.5:
                continue
            shape = next((s for k, s in SHAPE_BY_NAME if k in name), ROUND)
            key = r["objectid"]
            dbh = float(r["trunk_diameter_in"] or 0)
            ft = float(r["height_ft"] or 0)
            h = ft * 0.3048 if ft > 4 else 3.0 + 0.45 * dbh
            h = min(max(h, 3.0), 30.0) * (0.92 + 0.16 * bd.stable(key, "h"))
            if shape == PALM:
                rad = 2.0 + 0.5 * bd.stable(key, "r")
                h = max(h, 6.0)
            else:
                grown = 1.3 + 0.17 * min(dbh, 34)
                rad = min(max(grown, 1.6), 0.55 * h + 0.8) * (0.9 + 0.2 * bd.stable(key, "r"))
                rad *= {SPIRE: 0.62, TALL: 0.85}.get(shape, 1.0)
            out.append((x, z, h, rad, shape))
    return out


def canopy_mask(tiles, building_mask):
    """True where the picture shows tree crowns, not lawns or roofs."""
    lin = bd.srgb_to_linear(np.arange(256) / 255.0).astype(np.float32)
    rgb = lin[tiles.rgb]
    total = rgb.sum(-1) + 1e-3
    green = (2 * rgb[..., 1] - rgb[..., 0] - rgb[..., 2]) / total
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    green = ndimage.gaussian_filter(green, 0.7)
    lum = ndimage.gaussian_filter(lum, 0.7)
    rough = ndimage.generic_gradient_magnitude(lum, ndimage.sobel)
    rough = ndimage.gaussian_filter(rough, 2.0)
    # Lawns are green too, but bright and smooth.
    mask = (green > 0.085) & (lum < 0.17) & ~((rough < 0.035) & (lum > 0.075)) & ~building_mask
    return ndimage.binary_opening(mask, iterations=1)


def canopy(tiles, mask, sd_at, taken):
    """Crowns read off the picture. `sd_at` = signed distance to a street edge, `taken` = inventory positions."""
    depth = ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1].astype(np.float32)

    # Meters per pixel is the same everywhere to 0.1 percent; positions come from inverting the pixel grid once.
    h, w = mask.shape
    x0, z0, step_x, step_z = grid_of(tiles, w, h)
    iy, ix = np.nonzero(depth >= 0.9)
    x = x0 + (ix + 0.5) * step_x
    z = z0 + (iy + 0.5) * step_z
    ok = (x > CITY[0]) & (x < CITY[2]) & (z > CITY[1]) & (z < CITY[3]) & (bd.dist_to_inner(x, z) > 1.0)
    ix, iy, x, z = ix[ok], iy[ok], x[ok], z[ok]
    street = sd_at(x, z)
    ok = street > -1.5  # not in the middle of a carriageway
    ix, iy, x, z = ix[ok], iy[ok], x[ok], z[ok]
    rng = np.random.default_rng(20261224)
    r = np.clip(depth[iy, ix] * step_x * 1.12, 1.9, 5.6) * (0.85 + 0.3 * rng.random(len(x)))
    # Deepest first, so crowns land on the middle of what is seen; equal depths in a shuffled but repeatable order.
    order = np.lexsort((rng.random(len(x)), -np.round(depth[iy, ix] * 2)))
    cell = 6.0
    bins = {}

    def crowded(px, pz, rad, keep):
        cx, cz = int(px // cell), int(pz // cell)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for qx, qz, qr in bins.get((cx + a, cz + b), ()):
                    if (qx - px) ** 2 + (qz - pz) ** 2 < (keep * (rad + qr)) ** 2:
                        return True
        return False

    for px, pz, _, pr, _ in taken:
        bins.setdefault((int(px // cell), int(pz // cell)), []).append((px, pz, pr))
    out = []
    for k in order:
        px, pz, pr = float(x[k]), float(z[k]), float(r[k])
        if crowded(px, pz, pr, 0.72):
            continue
        bins.setdefault((int(px // cell), int(pz // cell)), []).append((px, pz, pr))
        u = rng.random()
        height = 2.6 + pr * (1.75 + 0.8 * u)
        shape = ROUND if u < 0.78 else TALL
        if shape == TALL:
            height *= 1.25
        out.append((px, pz, height, pr, shape))
    return out


def grid_of(tiles, w, h):
    """Local position of the picture's corner and its pixel size (Mercator is linear enough over 5 km)."""
    lon0 = tiles.ox / tiles.world * 360.0 - 180.0
    lon1 = (tiles.ox + w) / tiles.world * 360.0 - 180.0
    lat = lambda py: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (tiles.oy + py) / tiles.world))))  # noqa: E731
    x0, z0 = coords.to_local(lat(0), lon0)
    x1, z1 = coords.to_local(lat(h), lon1)
    return x0, z0, (x1 - x0) / w, (z1 - z0) / h


def tint(tiles, trees):
    """Two numbers per tree from the picture: how light and how yellow its crown is, 0..1."""
    x = np.array([t[0] for t in trees])
    z = np.array([t[1] for t in trees])
    soft = np.stack([ndimage.gaussian_filter(tiles.rgb[..., k].astype(np.float32), 1.0) for k in range(3)], -1)
    c = bd.srgb_to_linear(tiles.sample(x, z, soft) / 255.0)
    lum = c @ np.array([0.2126, 0.7152, 0.0722])
    warm = c[:, 0] / np.maximum(c[:, 1], 1e-3)
    return np.clip((lum - 0.03) / 0.16, 0, 1), np.clip((warm - 0.45) / 0.6, 0, 1)


def settle(trees, tiles, roofs, sd_at):
    """Trunks beside the street and off the roofs: listed positions and mapped street widths are each off by a meter or two."""
    x = np.array([t[0] for t in trees])
    z = np.array([t[1] for t in trees])
    for _ in range(4):
        d = sd_at(x, z)
        gx = sd_at(x + 1.5, z) - sd_at(x - 1.5, z)
        gz = sd_at(x, z + 1.5) - sd_at(x, z - 1.5)
        n = np.maximum(np.hypot(gx, gz), 1e-3)
        push = np.where(d < 1.1, np.minimum(1.2 - d, 2.5), 0.0)
        x = x + gx / n * push
        z = z + gz / n * push
    px, py = tiles.pixel(x, z)
    h, w = roofs.shape
    on_roof = roofs[np.clip(py.astype(int), 0, h - 1), np.clip(px.astype(int), 0, w - 1)]
    ok = (sd_at(x, z) > 0.5) & (bd.dist_to_inner(x, z) > 0.5) & ~on_roof
    return [(float(x[i]), float(z[i])) + trees[i][2:] for i in np.nonzero(ok)[0]]


def build_trees(tiles, mask, roofs, sd_at, report):
    listed = settle(inventory(), tiles, roofs, sd_at)
    seen = settle(canopy(tiles, mask, sd_at, listed), tiles, roofs, sd_at)
    trees = listed + seen
    light, warm = tint(tiles, trees)
    out = []
    for i, (x, z, h, r, shape) in enumerate(trees):
        d = float(bd.dist_to_inner(x, z))
        # Listed street trees line the views down the streets, so they go first among equals.
        rank = float(bd.apparent(2 * r * h * (1.5 if i < len(listed) else 1.0), x, z))
        out.append({"x": x, "z": z, "h": h, "r": r, "shape": shape, "light": float(light[i]), "warm": float(warm[i]), "rank": rank, "d": d})
    report["trees"] = {"cityInventory": len(listed), "seenInImagery": len(seen), "detailedAreaKeptClear": bool(all(t["d"] > 0 for t in out)),
                       "box": [coords.r(v, 1) for v in INNER]}
    return out
