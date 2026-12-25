"""Point caches -> working rasters on the 0.5 m world grid (one pass over the points).

ASPRS classes found in these tiles: 1 unclassified, 2 ground, 3/4/5 low/medium/high vegetation,
6 building, 7 low noise, 17 bridge deck, 18 high noise. Noise (7, 18) is never used.
"""
import numpy as np
from scipy import ndimage

from . import common

NOISE = (7, 18)
NODATA = np.float32(-9999.0)
#: an unclassified return this far above the ground with no building within 3 m is a crane, not a surface
CRANE_MIN = 40.0


def accumulate(points, grid, shift=(0.0, 0.0), log=print):
    """-> dict of rasters [iz, ix]. `shift` (dx, dz) in meters is added to the lidar x, z first."""
    n = grid.width * grid.depth
    out = {
        "g_sum": np.zeros(n, dtype=np.float64), "g_cnt": np.zeros(n, dtype=np.uint32),
        "z_all": np.full(n, -np.inf, dtype=np.float32),      # highest return of any class (surface)
        "z_bld": np.full(n, -np.inf, dtype=np.float32),      # highest building-class return
        "z_veg": np.full(n, -np.inf, dtype=np.float32),      # highest vegetation return (classes 3-5)
        "z_oth": np.full(n, -np.inf, dtype=np.float32),      # highest unclassified return (class 1)
        "n_all": np.zeros(n, dtype=np.uint16), "n_bld": np.zeros(n, dtype=np.uint16),
        "n_veg": np.zeros(n, dtype=np.uint16), "n_hveg": np.zeros(n, dtype=np.uint16),
        "n_oth": np.zeros(n, dtype=np.uint16), "n_multi": np.zeros(n, dtype=np.uint16),
    }
    total = 0
    for s in points.slices():
        x = s["x"] + np.float32(shift[0])
        z = s["z"] + np.float32(shift[1])
        ix, iz, ok = grid.index(x, z)
        c = s["c"]
        ok &= (c != 7) & (c != 18)
        idx = (iz[ok].astype(np.int64) * grid.width + ix[ok])
        y = s["y"][ok]
        c = c[ok]
        nr = s["nr"][ok]
        total += int(idx.size)
        np.maximum.at(out["z_all"], idx, y)
        _count(out["n_all"], idx)
        m = c == 2
        np.add.at(out["g_sum"], idx[m], y[m].astype(np.float64))
        _count32(out["g_cnt"], idx[m])
        m = c == 6
        np.maximum.at(out["z_bld"], idx[m], y[m])
        _count(out["n_bld"], idx[m])
        m = (c >= 3) & (c <= 5)
        np.maximum.at(out["z_veg"], idx[m], y[m])
        _count(out["n_veg"], idx[m])
        _count(out["n_hveg"], idx[c == 5])
        m = c == 1
        np.maximum.at(out["z_oth"], idx[m], y[m])
        _count(out["n_oth"], idx[m])
        _count(out["n_multi"], idx[nr >= 2])
    log("  rasterized %d points onto %d x %d cells of %.2f m" % (total, grid.width, grid.depth, grid.cell))
    return {k: v.reshape(grid.shape) for k, v in out.items()}


def building_cells(points, grid, shift=(0.0, 0.0)):
    """Building-class (6) returns per cell only: enough for the alignment search."""
    n = np.zeros(grid.width * grid.depth, dtype=np.uint16)
    for s in points.slices():
        m = s["c"] == 6
        ix, iz, ok = grid.index(s["x"][m] + np.float32(shift[0]), s["z"][m] + np.float32(shift[1]))
        _count(n, iz[ok].astype(np.int64) * grid.width + ix[ok])
    return n.reshape(grid.shape)


def _count(arr, idx):
    if idx.size:
        b = np.bincount(idx, minlength=arr.size)
        np.add(arr, np.minimum(b, 65535 - arr.astype(np.int64)).astype(arr.dtype), out=arr)


def _count32(arr, idx):
    if idx.size:
        arr += np.bincount(idx, minlength=arr.size).astype(arr.dtype)


def fill_holes(values, valid, relax=40):
    """Fill invalid cells smoothly (pull-push).

    Pull: average the valid cells into ever coarser grids until nothing is empty. Push: walk
    back down and give every empty cell the bilinearly interpolated value of the coarser grid.
    A hole of any size is then bridged by a smooth surface that meets its rim; a few Jacobi
    relaxation passes over the filled cells (valid cells held fixed) remove the last blockiness.
    """
    v = np.where(valid, values, 0.0).astype(np.float64)
    if valid.all():
        return v
    w = valid.astype(np.float64)
    levels = [(v, w)]
    while (w == 0).any() and min(v.shape) > 1:
        H, W = v.shape
        H2, W2 = (H + 1) // 2, (W + 1) // 2
        vp = np.zeros((H2 * 2, W2 * 2))
        wp = np.zeros((H2 * 2, W2 * 2))
        vp[:H, :W] = v * w
        wp[:H, :W] = w
        vs = vp.reshape(H2, 2, W2, 2).sum(axis=(1, 3))
        ws = wp.reshape(H2, 2, W2, 2).sum(axis=(1, 3))
        v = np.where(ws > 0, vs / np.maximum(ws, 1e-12), 0.0)
        w = (ws > 0).astype(np.float64)
        levels.append((v, w))
    coarse = levels[-1][0]
    if (levels[-1][1] == 0).any():
        have = levels[-1][1] > 0
        coarse = np.where(have, coarse, coarse[have].mean() if have.any() else 0.0)
    for k in range(len(levels) - 2, -1, -1):
        v, w = levels[k]
        up = ndimage.zoom(coarse, 2, order=1, mode="nearest", grid_mode=True)[:v.shape[0], :v.shape[1]]
        coarse = np.where(w > 0, v, up)
    out = coarse
    hole = ~valid
    k = np.array([[0.0, 0.25, 0.0], [0.25, 0.0, 0.25], [0.0, 0.25, 0.0]])
    for _ in range(relax):
        sm = ndimage.convolve(out, k, mode="nearest")
        out[hole] = sm[hole]
    return out


def ground_surface(r, building_mask, log=print):
    """Ground-class cell means -> a clean, hole-free ground raster (NAVD88 m, float64).

    * cells inside building footprints are ignored (parking decks reached by ramps are
      sometimes classified as ground), so the terrain bridges under every building;
    * spikes are removed: a cell more than 0.4 m off the median of its 2.5 m neighbourhood;
    * holes are filled smoothly; the result gets a light Gaussian blur (sigma 0.5 m).
    """
    cnt = r["g_cnt"]
    valid = (cnt > 0) & ~building_mask
    g = np.where(valid, r["g_sum"] / np.maximum(cnt, 1), 0.0)
    # despike against a local median computed from valid cells only
    filled = fill_holes(g, valid, relax=0)
    med = ndimage.median_filter(filled, size=5, mode="nearest")
    spikes = valid & (np.abs(g - med) > 0.4)
    valid &= ~spikes
    g = fill_holes(g, valid)
    g = ndimage.gaussian_filter(g, sigma=1.0, mode="nearest")
    log("  ground: %.1f%% of cells have ground returns, %d spike cells removed"
        % (100.0 * valid.mean(), int(spikes.sum())))
    return g, valid


def surface_height(r, ground):
    """Highest return above the ground per cell, gaps closed. float32 meters, >= 0."""
    z = r["z_all"].astype(np.float64)
    have = np.isfinite(z)
    h = np.where(have, z - ground, np.nan)
    # construction cranes: unclassified returns high in the air with no building near them.
    # Such a cell falls back to the highest building or vegetation return, else to the ground.
    oth_top = have & (r["n_oth"] > 0) & (r["z_oth"] >= r["z_all"]) & (h > CRANE_MIN)
    if oth_top.any():
        near_building = ndimage.binary_dilation(r["n_bld"] > 0, iterations=6)
        crane = oth_top & ~near_building
        lower = np.maximum(np.where(r["n_bld"] > 0, r["z_bld"], -np.inf), np.where(r["n_veg"] > 0, r["z_veg"], -np.inf)).astype(np.float64)
        h[crane] = np.where(np.isfinite(lower[crane]), lower[crane] - ground[crane], 0.0)
    # close small gaps (cells with no return) with the median of the 3x3 neighbourhood, twice
    for _ in range(2):
        gap = np.isnan(h)
        if not gap.any():
            break
        h[gap] = _nanmedian3(h)[gap]
    h = np.nan_to_num(h, nan=0.0)
    return np.clip(h, 0.0, None).astype(np.float32), have


def top_class(r):
    """What the highest return of each cell is: 0 no return, 1 unclassified, 2 ground (or the few
    bridge-deck returns), 5 vegetation (ASPRS 3 to 5), 6 building. uint8."""
    z = r["z_all"]
    out = np.zeros(z.shape, dtype=np.uint8)
    have = np.isfinite(z)
    out[have] = 2
    for code, key, cnt in ((1, "z_oth", "n_oth"), (5, "z_veg", "n_veg"), (6, "z_bld", "n_bld")):
        m = have & (r[cnt] > 0) & (r[key] >= z)
        out[m] = code
    return out


def _nanmedian3(h):
    """nanmedian over 3x3 windows, vectorized (stack of the 9 shifts)."""
    p = np.pad(h, 1, mode="edge")
    stack = np.stack([p[i:i + h.shape[0], j:j + h.shape[1]] for i in range(3) for j in range(3)])
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=RuntimeWarning)
            return np.nanmedian(stack, axis=0)


def rasterize_polygons(grid, items, value_dtype=np.int32):
    """items: list of polygons-lists ([{outer, holes}], ...). -> label raster, 0 = nothing, i+1 = item i."""
    import shapely
    labels = np.zeros(grid.shape, dtype=value_dtype)
    xs = grid.xs()
    zs = grid.zs()
    for i, polys in enumerate(items):
        for p in polys:
            geom = shapely.Polygon(p["outer"], p.get("holes") or None)
            x0, z0, x1, z1 = geom.bounds
            ix0 = max(0, int(np.floor((x0 - grid.min_x) / grid.cell)))
            ix1 = min(grid.width - 1, int(np.ceil((x1 - grid.min_x) / grid.cell)))
            iz0 = max(0, int(np.floor((z0 - grid.min_z) / grid.cell)))
            iz1 = min(grid.depth - 1, int(np.ceil((z1 - grid.min_z) / grid.cell)))
            if ix1 < ix0 or iz1 < iz0:
                continue
            X, Z = np.meshgrid(xs[ix0:ix1 + 1], zs[iz0:iz1 + 1])
            inside = shapely.contains_xy(geom, X, Z)
            sub = labels[iz0:iz1 + 1, ix0:ix1 + 1]
            sub[inside] = i + 1
    return labels
