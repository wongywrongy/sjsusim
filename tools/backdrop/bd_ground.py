"""Ground of the surrounding city: a coarse height grid and one colour map.

Heights: USGS 3DEP bare earth on a 40 m grid with the freeway banks taken out (the freeway is geometry of its own, and
the streets that pass under it must stay low).

Colours: public-domain USGS aerial imagery, taken down to believable reflectance, with the OpenStreetMap streets painted
on top so the network reads clearly. The map is stretched: about 2 m per pixel up to 450 m from the detailed area, 4 m
beyond. Close to the detailed area the picture is cleaned: crowns, roofs, shadows and cars are filled in from the open
ground around them, because the real trees and houses stand there as geometry.
"""
import numpy as np
import shapely
from scipy import ndimage
from shapely.ops import unary_union

import bd_common as bd
import bd_trees
from bd_common import CITY, INNER

# ---------- heights ----------

CELL = 40.0
GRID_X0, GRID_Z0 = -2720.0, -3000.0
GRID_N = 148


class HeightGrid:
    """Bilinear over the shipped grid, so the build and the game agree on every height."""

    def __init__(self, dm):
        self.dm = dm  # int16, decimeters, [iz, ix]

    def at(self, x, z):
        fx = (np.asarray(x, dtype=np.float64) - GRID_X0) / CELL
        fz = (np.asarray(z, dtype=np.float64) - GRID_Z0) / CELL
        return bd.bilinear(self.dm.astype(np.float64), fx, fz) / 10.0


def height_grid(dem, freeway):
    fine = 10.0
    n = int(GRID_N * CELL / fine)
    ax = GRID_X0 - CELL / 2 + fine / 2 + fine * np.arange(n)
    az = GRID_Z0 - CELL / 2 + fine / 2 + fine * np.arange(n)
    gx, gz = np.meshgrid(ax, az)
    y = dem.at(gx, gz)
    bank = unary_union([ls.buffer(w / 2 + 16) for ls, w in freeway])
    shapely.prepare(bank)
    keep = (~shapely.contains_xy(bank, gx, gz)).astype(np.float64)
    fill = np.zeros_like(y)
    have = np.zeros_like(y)
    for sigma in (4.0, 9.0, 20.0):  # nearest trustworthy ground wins, wider search only where nothing is close
        w = ndimage.gaussian_filter(keep, sigma)
        v = ndimage.gaussian_filter(y * keep, sigma)
        use = (have == 0) & (w > 0.02)
        fill[use] = v[use] / w[use]
        have[use] = 1
    y = np.where(keep > 0, y, np.where(have > 0, fill, y))
    y = ndimage.gaussian_filter(y, 1.6)
    k = int(CELL / fine)
    coarse = y.reshape(GRID_N, k, GRID_N, k).mean(axis=(1, 3))
    return HeightGrid(np.round(coarse * 10).astype(np.int16))


# ---------- colour map ----------

MAP_SIZE = 1792
CLEAN = (190.0, 380.0)  # meters from the detailed area: fully cleaned up to the first, untouched from the second
NEAR = 450.0          # meters around the detailed area that get the sharper half of the map
NEAR_SHARE = 0.55


def warp_axis(c0, c1, i0, i1):
    """World break points and their texture coordinates: piecewise linear, sharper in the middle."""
    a, b = i0 - NEAR, i1 + NEAR
    rest = 1.0 - NEAR_SHARE
    left = rest * (a - c0) / ((a - c0) + (c1 - b))
    return [c0, a, b, c1], [0.0, left, left + NEAR_SHARE, 1.0]


WARP_X = warp_axis(CITY[0], CITY[2], INNER[0], INNER[2])
WARP_Z = warp_axis(CITY[1], CITY[3], INNER[1], INNER[3])

# Linear reflectance. ASPHALT and CONCRETE follow LOOKS in src/nature/ground/surfaces.ts so that a street keeps its
# colour across the edge of the detailed area.
ASPHALT = np.array([0.098, 0.098, 0.102])
CONCRETE = np.array([0.30, 0.292, 0.268])


def albedo(srgb01):
    """Aerial picture -> reflectance: haze off, brightness down to real materials.

    Colour balance: in these tiles bright concrete is neutral, but asphalt and other darker greys lean green (measured on
    the mapped streets: r/g 0.90, b/g 0.87), so the correction fades out toward the bright end.
    """
    lin = bd.srgb_to_linear(srgb01)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722])
    t = np.clip((lum - 0.2) / 0.25, 0, 1)[..., None]
    lin = lin * (np.array([1.065, 0.965, 1.035]) * (1 - t) + np.array([1.015, 0.985, 0.985]) * t)
    return np.clip((lin - 0.012) * 0.56, 0.012, 0.6)


def cleaned(tiles, covered, sd_at):
    """-> (reflectance picture without what stands on the ground, x0, z0, m per pixel x, z) for the area around the box."""
    h, w = covered.shape
    gx0, gz0, sx, sz = bd_trees.grid_of(tiles, w, h)
    m = CLEAN[1] + 30
    i0, i1 = int((INNER[0] - m - gx0) / sx), int((INNER[2] + m - gx0) / sx)
    j0, j1 = int((INNER[1] - m - gz0) / sz), int((INNER[3] + m - gz0) / sz)
    a = albedo(tiles.rgb[j0:j1, i0:i1] / 255.0).astype(np.float32)
    x = gx0 + (np.arange(i0, i1) + 0.5) * sx
    z = gz0 + (np.arange(j0, j1) + 0.5) * sz
    lum = a @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    street = sd_at(*np.meshgrid(x, z)) < 0.8
    open_ground = ~ndimage.binary_dilation(covered[j0:j1, i0:i1], iterations=2) & (lum > 0.052) & (lum < 0.3) & ~street
    keep = open_ground.astype(np.float32)
    fill = np.full_like(a, 0.0)
    have = np.zeros(lum.shape, dtype=np.float32)
    for sigma in (1.6, 4.0, 10.0, 28.0, 90.0):   # nearest open ground wins; wider only where nothing is close
        wgt = ndimage.gaussian_filter(keep, sigma)
        use = np.clip((wgt - 0.04) / 0.2, 0, 1) * (1 - have)
        for c in range(3):
            fill[..., c] += use * ndimage.gaussian_filter(a[..., c] * keep, sigma) / np.maximum(wgt, 1e-5)
        have += use
    fill /= np.maximum(have, 1e-3)[..., None]
    base = np.stack([ndimage.gaussian_filter(fill[..., c], 9.0) for c in range(3)], -1)
    return np.clip(base + (fill - base) * 0.75, 0.02, 0.45), float(x[0]), float(z[0]), sx, sz


def street_distance(streets, tx, tz):
    """Signed meters to the nearest street edge on the (warped) texel grid, clamped to +-20. Negative on the street."""
    out = np.full((len(tz), len(tx)), 20.0, dtype=np.float32)
    for s in streets:
        half = s["w"] / 2
        pts = s["pts"]
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            reach = half + 6
            i0, i1 = np.searchsorted(tx, [min(ax, bx) - reach, max(ax, bx) + reach])
            j0, j1 = np.searchsorted(tz, [min(az, bz) - reach, max(az, bz) + reach])
            if i0 >= i1 or j0 >= j1:
                continue
            px, pz = tx[i0:i1][None, :] - ax, tz[j0:j1][:, None] - az
            dx, dz = bx - ax, bz - az
            ll = dx * dx + dz * dz
            t = np.clip((px * dx + pz * dz) / ll, 0, 1) if ll > 0 else 0.0
            d = np.hypot(px - t * dx, pz - t * dz) - half
            out[j0:j1, i0:i1] = np.minimum(out[j0:j1, i0:i1], d)
    return out


def color_map(tiles, streets, covered, sd_at):
    """-> uint8 sRGB [MAP_SIZE, MAP_SIZE, 3]; row 0 is the north edge. `covered`: roofs and crowns in the picture."""
    clean, cx, cz, csx, csz = cleaned(tiles, covered, sd_at)
    tc = (np.arange(MAP_SIZE) + 0.5) / MAP_SIZE
    tx = np.interp(tc, WARP_X[1], WARP_X[0])
    tz = np.interp(tc, WARP_Z[1], WARP_Z[0])
    step = np.gradient(tx)[None, :] * 0.5 + np.gradient(tz)[:, None] * 0.5
    soft = np.stack([ndimage.gaussian_filter(tiles.rgb[..., k].astype(np.float32), 0.8) for k in range(3)], -1)
    sd = street_distance(streets, tx, tz)
    out = np.zeros((MAP_SIZE, MAP_SIZE, 3), dtype=np.uint8)
    for j0 in range(0, MAP_SIZE, 256):
        j1 = j0 + 256
        gx, gz = np.meshgrid(tx, tz[j0:j1])
        px, py = tiles.pixel(gx, gz)
        sharp = bilinear3(tiles.rgb, px - 0.5, py - 0.5)
        blur = bilinear3(soft, px - 0.5, py - 0.5)
        far = np.clip((step[j0:j1] - 1.9) / 1.4, 0, 1)[..., None]
        a = albedo((sharp * (1 - far) + blur * far) / 255.0)
        t = np.clip((bd.dist_to_inner(gx, gz) - CLEAN[0]) / (CLEAN[1] - CLEAN[0]), 0, 1)[..., None]
        if t.min() < 1:
            c = bilinear3(clean, (gx - cx) / csx, (gz - cz) / csz)
            a = c * (1 - t) + a * t
        st = step[j0:j1][..., None]
        d = sd[j0:j1][..., None]
        walk = np.clip((3.0 - d) / st, 0, 1) * np.clip(d / st + 0.5, 0, 1) * np.clip(1.3 - 0.25 * st, 0, 1)
        a = a * (1 - 0.4 * walk) + CONCRETE * 0.4 * walk
        road = np.clip(0.5 - d / st, 0, 1)
        lum = a.mean(-1, keepdims=True)
        paved = ASPHALT * (0.86 + 0.9 * np.clip(lum, 0, 0.3))
        a = a * (1 - 0.86 * road) + paved * 0.86 * road
        out[j0:j1] = np.round(bd.linear_to_srgb(a) * 255).astype(np.uint8)
    return out


def bilinear3(a, fx, fy):
    return bd.bilinear(a, fx, fy).astype(np.float32)
