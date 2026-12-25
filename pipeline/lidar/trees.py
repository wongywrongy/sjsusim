"""Trees from the lidar canopy height model (CHM), plus species from the city inventory.

Method
  1. CHM: highest vegetation-class return (ASPRS 3 to 5) above the ground, per 0.5 m cell. Because
     only vegetation returns count, poles, wires and vehicles (unclassified) and roofs (building
     class) are not in it. Cells inside OSM footprints (grown by one cell) and cells where building
     returns dominate are set to zero, so a tree never stands in a building and a crown stops at
     the wall.
  2. Tree tops: local maxima of the lightly smoothed CHM (sigma 0.6 m) in a 1.5 m window. Two tops
     closer than 2.5 to 7 m (more for taller trees) with no real valley between them (less than
     1 m, or 8% of the height) are one crown: the lower one is dropped.
  3. Crowns: watershed of the inverted CHM from the tops, cut at 35% of the tree height and at a
     maximum radius. Crown radius = radius of the circle with the crown's area.
  4. Rejected: lower than 3 m, crown under 3 m2 (poles and stray returns), thin lines (wires,
     hedge lines, wall edges), small crowns hugging a wall, small blobs on a mapped street lamp.
  5. Species guess from the shape and from the vertical distribution of the returns in the crown
     (second pass over the points): bare trunk with a small crown on top = palm, tall cone with
     foliage all the way down = redwood, the rest broadleaf by height.
  6. City of San José street-tree inventory (when data/raw/sanjose_street_trees.geojson exists):
     gives the species of street trees, and splits a lidar crown that covers several inventory
     trees into those trees.
  7. Narrow bodies (find_columns): a columnar cypress is so dense that the survey left its returns
     unclassified, and a thin palm has a crown under 3 m2, so steps 1 to 4 see neither. A second
     search takes unclassified and vegetation returns together, outside buildings and outside the
     crowns already found, and lists the tall narrow bodies with a guess from the way their returns
     are spread: all the way up (cypress) or in a tuft on a bare trunk (palm).
     The list is NOT added to the trees. Checked on the 2026 aerial photos, a utility pole with its
     crossarms and wires gives the same picture as a palm, and outside the campus nine of ten
     guesses are poles. It goes to data/derived/narrow_trees.json for a person to check; the trees
     confirmed by eye are in data/fixes/trees.json, which build.py adds.
"""
import json
import math

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from . import common
from .common import coords, osm, rules

MIN_TREE_H = 3.0          # m
MAX_TREE_H = 55.0         # m; anything taller is not a tree here
CANOPY_MIN = 2.0          # m; lower cells are never crown
MIN_CROWN_AREA = 3.0      # m2
CROWN_CUT = 0.35          # crown cells are at least this share of the tree height
SIGMA = 1.2               # cells (0.6 m)
TOP_WINDOW = 1.5          # m, half window of the local-maximum search
NBINS = 10
# species from the shape: share of the crown's vegetation returns (above 2 m) below 60% of the tree
# height ("mid") and in the top 20% ("top")
PALM_MID_MAX = 0.08       # fan palm: bare trunk
PALM_TOP_MIN = 0.65       # ... with the foliage in a tuft at the top
DATE_MID_MAX = 0.04       # date palm: the same, stricter (see shape_species)
DATE_TOP_MIN = 0.72
REDWOOD_MID_MIN = 0.45    # foliage all the way down
REDWOOD_TOP_MAX = 0.22    # ... and little of it at the pointed top
# narrow trees (find_columns)
COLUMN_FLOOR = 4.0        # m; cells this high form the body of a candidate
COLUMN_MIN_H = 8.0        # m; lower narrow things are shrubs, signs and vehicles
COLUMN_MAX_H = 36.0       # m; the tallest fan palms here are 32 m, a crane mast is taller
COLUMN_MAX_BODY = 60.0    # m2; a wider body is a structure or a whole grove
COLUMN_MIN_AREA = 2.0     # m2 above half the height: a pole or a lamp head is one or two cells
COLUMN_MAX_AREA = 30.0
COLUMN_MAX_ELONG = 2.2    # longer than this is a wire, a wall edge or a sign
COLUMN_MIN_RETURNS = 40   # returns above 2 m
COLUMN_MIN_FILLED = 7     # cypress: of the 8 tenths of its height above 20%, this many hold returns
CITY_FILE = common.ROOT / "data" / "raw" / "sanjose_street_trees.geojson"
FT = 0.3048


def canopy(grid, R, ground, labels):
    """-> (chm raw, chm smoothed, blocked mask)."""
    veg = R["n_veg"] > 0
    chm = np.where(veg, R["z_veg"].astype(np.float64) - ground, 0.0)
    chm[(chm < 0) | (chm > MAX_TREE_H)] = 0.0
    zb = np.where(R["n_bld"] > 0, R["z_bld"].astype(np.float64) - ground, 0.0)
    lidar_bld = (R["n_bld"] >= 3) & (R["n_bld"] >= R["n_veg"]) & (zb > 2.0)
    blocked = ndimage.binary_dilation(labels > 0, iterations=1) | lidar_bld
    chm[blocked] = 0.0
    # close one-cell pits (cells inside a crown where no vegetation return was the highest)
    closed = ndimage.grey_closing(chm, size=(3, 3))
    chm = np.where((chm == 0.0) & ~blocked, closed, chm)
    chm_s = ndimage.gaussian_filter(chm, sigma=SIGMA, mode="nearest")
    return chm, chm_s, blocked


def find_tops(chm_s, cell):
    """Local maxima of the smoothed CHM in a 1.5 m window -> arrays (iz, ix), highest first.

    The window is small on purpose: palms stand 5 m apart and must all be found. Bumps inside
    one broad crown are removed afterwards by merge_tops, which looks for a real valley.
    """
    k = 2 * int(round(TOP_WINDOW / cell)) + 1
    mx = ndimage.maximum_filter(chm_s, size=k, mode="nearest")
    cand = (chm_s >= mx) & (chm_s >= MIN_TREE_H - 0.4)
    lab, n = ndimage.label(cand, structure=np.ones((3, 3)))
    if n == 0:
        return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)
    com = ndimage.center_of_mass(cand, lab, index=np.arange(1, n + 1))
    iz = np.array([int(round(c[0])) for c in com])
    ix = np.array([int(round(c[1])) for c in com])
    order = np.lexsort((ix, iz, -chm_s[iz, ix]))
    return iz[order], ix[order]


def merge_tops(iz, ix, chm_s, cell):
    """Drop a lower top when the CHM between it and a higher top nearby has no real valley."""
    n = iz.size
    if n == 0:
        return iz, ix
    h = chm_s[iz, ix]
    pts = np.column_stack([ix * cell, iz * cell])
    tree = cKDTree(pts)
    keep = np.ones(n, dtype=bool)
    for i in range(n):                      # descending height
        if not keep[i]:
            continue
        limit = min(7.0, max(2.5, 0.25 * h[i] + 1.5))
        for j in tree.query_ball_point(pts[i], limit):
            if j <= i or not keep[j]:
                continue
            d = math.hypot(pts[i, 0] - pts[j, 0], pts[i, 1] - pts[j, 1])
            steps = max(2, int(d / (0.5 * cell)))
            t = np.linspace(0.0, 1.0, steps + 1)
            sz = np.round(iz[i] + (iz[j] - iz[i]) * t).astype(np.int64)
            sx = np.round(ix[i] + (ix[j] - ix[i]) * t).astype(np.int64)
            saddle = float(chm_s[sz, sx].min())
            if h[j] - saddle < max(1.0, 0.08 * h[j]):
                keep[j] = False
    return iz[keep], ix[keep]


def crowns(chm_s, tiz, tix, cell):
    """Watershed crowns -> label raster (0 = none, k = tree k, 1-based in the order of the tops)."""
    n = tiz.size
    hmax = float(chm_s.max()) + 1.0
    inv = np.clip((hmax - chm_s) / 0.05, 0, 65535).astype(np.uint16)
    markers = np.zeros(chm_s.shape, dtype=np.int32)
    markers[chm_s < CANOPY_MIN] = -1
    markers[tiz, tix] = np.arange(1, n + 1, dtype=np.int32)
    lab = ndimage.watershed_ift(inv, markers, structure=np.ones((3, 3), dtype=bool))
    lab[lab < 0] = 0
    hs = chm_s[tiz, tix]
    zz, xx = np.nonzero(lab)
    k = lab[zz, xx] - 1
    dist = np.hypot((xx - tix[k]) * cell, (zz - tiz[k]) * cell)
    rmax = np.clip(0.55 * hs[k] + 2.5, 3.0, 14.0)
    cut = np.maximum(CANOPY_MIN, CROWN_CUT * hs[k])
    drop = (chm_s[zz, xx] < cut) | (dist > rmax)
    lab[zz[drop], xx[drop]] = 0
    return lab


def crown_stats(lab, n, chm, chm_s, blocked, tiz, tix, grid):
    """Per-tree geometry from the crown cells."""
    cell = grid.cell
    zz, xx = np.nonzero(lab)
    k = lab[zz, xx] - 1
    x = grid.min_x + xx * cell
    z = grid.min_z + zz * cell
    cnt = np.bincount(k, minlength=n).astype(np.float64)
    safe = np.maximum(cnt, 1.0)
    mx = np.bincount(k, weights=x, minlength=n) / safe
    mz = np.bincount(k, weights=z, minlength=n) / safe
    dx, dz = x - mx[k], z - mz[k]
    sxx = np.bincount(k, weights=dx * dx, minlength=n) / safe
    szz = np.bincount(k, weights=dz * dz, minlength=n) / safe
    sxz = np.bincount(k, weights=dx * dz, minlength=n) / safe
    tr, det = sxx + szz, sxx * szz - sxz * sxz
    disc = np.sqrt(np.maximum(tr * tr / 4.0 - det, 0.0))
    l1, l2 = tr / 2.0 + disc, np.maximum(tr / 2.0 - disc, 1e-6)
    # height: highest vegetation return within 0.75 m of the top, not more than 3 m above the smoothed top
    mx3 = ndimage.maximum_filter(chm, size=3, mode="nearest")
    hs = chm_s[tiz, tix]
    H = np.minimum(mx3[tiz, tix], hs + 3.0)
    # trunk position: centroid of the upper crown (cells above 75% of the smoothed top), else the top itself
    w = np.maximum(chm_s[zz, xx] - 0.75 * hs[k], 0.0)
    ws = np.bincount(k, weights=w, minlength=n)
    px = np.where(ws > 0, np.bincount(k, weights=w * x, minlength=n) / np.maximum(ws, 1e-9), grid.min_x + tix * cell)
    pz = np.where(ws > 0, np.bincount(k, weights=w * z, minlength=n) / np.maximum(ws, 1e-9), grid.min_z + tiz * cell)
    tx, tz = grid.min_x + tix * cell, grid.min_z + tiz * cell
    pix = np.clip(np.round((px - grid.min_x) / cell).astype(np.int64), 0, grid.width - 1)
    piz = np.clip(np.round((pz - grid.min_z) / cell).astype(np.int64), 0, grid.depth - 1)
    area = cnt * cell * cell
    radius = np.sqrt(area / math.pi)
    bad = blocked[piz, pix] | (lab[piz, pix] != np.arange(1, n + 1)) | (np.hypot(px - tx, pz - tz) > 0.6 * np.maximum(radius, 1.0))
    px = np.where(bad, tx, px)
    pz = np.where(bad, tz, pz)
    # share of the crown that touches a building
    near_b = ndimage.binary_dilation(blocked, iterations=2)
    wall = np.bincount(k, weights=near_b[zz, xx].astype(np.float64), minlength=n) / safe
    # how fast the canopy falls away from the top: mean smoothed CHM on a ring 2 m out, relative to the top
    ring = _ring_mean(chm_s, tiz, tix, 2.0, cell)
    return {"area": area, "radius": radius, "elong": np.sqrt(l1 / l2), "width": 4.0 * np.sqrt(l2), "H": H, "hs": hs,
            "x": px, "z": pz, "wall": wall, "drop2": 1.0 - ring / np.maximum(hs, 1e-6)}


def _ring_mean(a, iz, ix, radius_m, cell):
    r = radius_m / cell
    acc = np.zeros(iz.size)
    nang = 16
    H, W = a.shape
    for t in range(nang):
        ang = 2.0 * math.pi * t / nang
        sz = np.clip(np.round(iz + r * math.sin(ang)).astype(np.int64), 0, H - 1)
        sx = np.clip(np.round(ix + r * math.cos(ang)).astype(np.int64), 0, W - 1)
        acc += a[sz, sx]
    return acc / nang


def vertical_profiles(points, grid, lab, ground, H, shift, unclassified=False):
    """Second pass over the points: per tree, vegetation returns above 2 m in NBINS bins of height / tree height.

    `unclassified`: count unclassified returns (class 1) as well.
    """
    n = H.size
    hist = np.zeros(n * NBINS, dtype=np.int64)
    flat_lab = lab.ravel()
    flat_g = ground.ravel()
    for s in points.slices():
        c = s["c"]
        m = (c >= 3) & (c <= 5)
        if unclassified:
            m |= c == 1
        if not m.any():
            continue
        ix, iz, ok = grid.index(s["x"][m] + np.float32(shift[0]), s["z"][m] + np.float32(shift[1]))
        idx = iz[ok].astype(np.int64) * grid.width + ix[ok]
        k = flat_lab[idx]
        sel = k > 0
        if not sel.any():
            continue
        k = k[sel] - 1
        h = s["y"][m][ok][sel].astype(np.float64) - flat_g[idx[sel]]
        good = h >= 2.0
        k, h = k[good], h[good]
        b = np.clip((h / np.maximum(H[k], 1e-6) * NBINS).astype(np.int64), 0, NBINS - 1)
        hist += np.bincount(k * NBINS + b, minlength=n * NBINS)
    return hist.reshape(n, NBINS)


def shape_species(H, radius, drop2, prof):
    """Species guess from the shape alone. -> (key, features dict)."""
    total = float(prof.sum())
    if total < 8:
        return rules.broadleaf_key(H), {"mid": None, "top": None}
    mid = float(prof[:6].sum()) / total       # returns below 60% of the tree height (and above 2 m)
    top = float(prof[8:].sum()) / total       # returns in the top 20%
    feats = {"mid": round(mid, 3), "top": round(top, 3)}
    if mid <= PALM_MID_MAX and top >= PALM_TOP_MIN and H >= 9.0 and radius <= 3.3:
        return "palm_fan", feats
    # umbrella-shaped broadleaf trees (elms, zelkovas, eucalypts) also have a bare trunk under a wide
    # crown, so a date palm is only guessed when the signature is very clean
    if mid <= DATE_MID_MAX and top >= DATE_TOP_MIN and 8.0 <= H <= 20.0 and 3.3 < radius <= 5.5:
        return "palm_date", feats
    if (H >= 15.0 and 2.0 <= radius <= 0.27 * H and drop2 >= 0.15 and mid >= REDWOOD_MID_MIN
            and top <= REDWOOD_TOP_MAX):
        return "redwood", feats
    return rules.broadleaf_key(H), feats


def find_columns(points, grid, R, ground, blocked, lab, shift, log=print):
    """Tall narrow trees that the crown search cannot see -> (list of tree dicts, report dict). See step 7 above."""
    cell = grid.cell
    h_oth = np.where(R["n_oth"] > 0, R["z_oth"].astype(np.float64) - ground, 0.0)
    h_veg = np.where(R["n_veg"] > 0, R["z_veg"].astype(np.float64) - ground, 0.0)
    hm = np.maximum(h_oth, h_veg)
    hm[hm < 0] = 0.0
    hm[blocked] = 0.0
    hm[ndimage.binary_dilation(lab > 0, iterations=2)] = 0.0          # crowns already found, grown by 1 m
    body = hm >= COLUMN_FLOOR
    comp, n = ndimage.label(body, structure=np.ones((3, 3)))
    rep = {"bodies": int(n), "tallAndSmall": 0, "kept": 0, "listed": 0, "rejected": {}, "method": {
        "minHeight": COLUMN_MIN_H, "maxHeight": COLUMN_MAX_H, "areaAboveHalfHeight": [COLUMN_MIN_AREA, COLUMN_MAX_AREA],
        "maxElongation": COLUMN_MAX_ELONG, "minReturns": COLUMN_MIN_RETURNS, "minFilledTenths": COLUMN_MIN_FILLED}}
    if n == 0:
        return [], rep
    idx = np.arange(1, n + 1)
    peak = ndimage.maximum(hm, comp, idx)
    size = ndimage.sum(body, comp, idx) * cell * cell
    objs = ndimage.find_objects(comp)
    zb = np.where(R["n_bld"] > 0, R["z_bld"].astype(np.float64) - ground, 0.0)
    near_wall = ndimage.binary_dilation(blocked, iterations=3)
    returns = R["n_oth"].astype(np.int64) + R["n_veg"]
    cands = []
    for k in np.nonzero((peak >= COLUMN_MIN_H) & (size <= COLUMN_MAX_BODY))[0]:
        sl = objs[k]
        m = comp[sl] == k + 1
        h = hm[sl][m]
        top = np.sort(h)[-2] if h.size >= 4 else float(h.max())        # one stray high return is not the top
        half = m & (hm[sl] >= 0.5 * top)
        zz, xx = np.nonzero(half)
        area = zz.size * cell * cell
        x = grid.min_x + (sl[1].start + xx) * cell
        z = grid.min_z + (sl[0].start + zz) * cell
        w = np.maximum(hm[sl][half] - 0.75 * top, 0.0)
        if w.sum() <= 0:
            w = np.ones(zz.size)
        px, pz = float((w * x).sum() / w.sum()), float((w * z).sum() / w.sum())
        dx, dz = x - x.mean(), z - z.mean()
        sxx, szz, sxz = float((dx * dx).mean()), float((dz * dz).mean()), float((dx * dz).mean())
        tr, det = sxx + szz, sxx * szz - sxz * sxz
        disc = math.sqrt(max(tr * tr / 4.0 - det, 0.0))
        elong = math.sqrt((tr / 2.0 + disc) / max(tr / 2.0 - disc, 0.02))
        # a building within 2 m: the body has to stand clear above it, or it is the edge of that building
        z0, z1 = max(sl[0].start - 4, 0), sl[0].stop + 4
        x0, x1 = max(sl[1].start - 4, 0), sl[1].stop + 4
        cands.append({"k": int(k), "x": px, "z": pz, "H": float(top), "area": area, "elong": elong, "body": float(size[k]),
                      "wall": float(near_wall[sl][m].mean()), "building": float(zb[z0:z1, x0:x1].max()),
                      "returns": int(returns[sl][m].sum())})
    rep["tallAndSmall"] = len(cands)
    if not cands:
        return [], rep
    clab = np.zeros(comp.shape, dtype=np.int32)
    new_id = np.zeros(n + 1, dtype=np.int32)
    new_id[[c["k"] + 1 for c in cands]] = np.arange(1, len(cands) + 1)
    clab = new_id[comp]
    prof = vertical_profiles(points, grid, clab, ground, np.array([c["H"] for c in cands]), shift, unclassified=True)
    out = []
    for c, pr in zip(cands, prof):
        total = float(pr.sum())
        share = pr / max(total, 1.0)
        c["filled"] = int((share[2:] >= 0.03).sum())
        c["mid"], c["top"] = round(float(share[:6].sum()), 3), round(float(share[8:].sum()), 3)
        c["points"] = int(total)
        radius = math.sqrt(c["area"] / math.pi)
        why = None
        if c["H"] > COLUMN_MAX_H:
            why = "taller than %.0f m" % COLUMN_MAX_H
        elif c["area"] < COLUMN_MIN_AREA:
            why = "under %.0f m2 above half its height (pole, lamp)" % COLUMN_MIN_AREA
        elif c["area"] > COLUMN_MAX_AREA:
            why = "wider than a narrow tree"
        elif c["elong"] > COLUMN_MAX_ELONG:
            why = "long, not round (wire, wall edge, sign)"
        elif c["wall"] > 0.3 and c["H"] < c["building"] + 3.0:
            why = "at a wall and no higher than the building"
        elif total < COLUMN_MIN_RETURNS:
            why = "fewer than %d returns" % COLUMN_MIN_RETURNS
        elif c["mid"] <= PALM_MID_MAX and c["top"] >= PALM_TOP_MIN and c["H"] >= 9.0 and radius <= 3.3:
            c["species"] = "palm_fan"
        elif c["filled"] >= COLUMN_MIN_FILLED and radius <= max(1.6, 0.14 * c["H"]) and c["H"] <= 30.0:
            c["species"] = "cypress"
        else:
            why = "returns not spread like a cypress or a palm"
        c["why"] = why
        if why:
            rep["rejected"][why] = rep["rejected"].get(why, 0) + 1
            continue
        out.append(c)
    rep["kept"] = len(out)
    rep["bySpecies"] = _count(c["species"] for c in out)
    # the list for a person to check: everything that is not a pole, a lamp or a crane, with the guess or the doubt
    thin = ("under %.0f m2 above half its height (pole, lamp)" % COLUMN_MIN_AREA, "taller than %.0f m" % COLUMN_MAX_H)
    listed = [{"x": common.r(c["x"], 2), "z": common.r(c["z"], 2), "height": common.r(c["H"], 1),
               "crownRadius": common.r(max(0.8, math.sqrt(c["area"] / math.pi)), 1),
               "guess": c.get("species") if not c["why"] else None, "doubt": c["why"]}
              for c in cands if c["why"] not in thin]
    listed.sort(key=lambda t: (t["x"], t["z"], t["height"]))
    rep["listed"] = len(listed)
    rep["use"] = "listed in data/derived/narrow_trees.json for a check by eye, not added to the trees"
    # every candidate with its measures and the reason it was dropped, for a look by eye
    common.write_json(common.SCRATCH / "narrow_tree_candidates.json",
                      [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in c.items()} for c in sorted(cands, key=lambda c: -c["H"])])
    log("  narrow trees: %d bodies, %d tall and small, %d kept %s; rejected %s"
        % (n, len(cands), len(out), rep["bySpecies"], rep["rejected"]))
    return listed, rep


def lamp_points():
    return [(p["x"], p["z"]) for p in osm.load_points() if p["tags"].get("highway") == "street_lamp"]


def load_city(shift):
    """City inventory -> list of dicts in the world frame, or None when the file is missing."""
    if not CITY_FILE.exists():
        return None
    data = json.loads(CITY_FILE.read_text(encoding="utf-8"))
    out = []
    for f in data["features"]:
        p = f["properties"]
        g = f.get("geometry")
        if not g:
            continue
        lon, lat = g["coordinates"][:2]
        x, z = coords.to_local(lat, lon)
        name = (p.get("NAMESCIENTIFIC") or "").strip()
        cond = (p.get("CONDITION") or "").lower()
        alive = (p.get("VACANTSITE") != "Yes" and name.lower() not in rules.TREE_NOT_A_TREE
                 and not name.lower().startswith("vacant") and not cond.startswith("dead"))
        out.append({"id": int(p["OBJECTID"]), "x": float(x) + shift[0], "z": float(z) + shift[1], "name": name,
                    "alive": alive, "key": rules.tree_species_key(name) if alive else None,
                    "heightFt": p.get("HEIGHT") or 0, "crownFt": p.get("DIAMETER") or 0,
                    "installed": p.get("INSTALLDATE")})
    out.sort(key=lambda t: t["id"])
    return out


def detect(points, grid, R, ground, labels, buildings, campus, shift, log=print):
    """-> (list of tree dicts {x, z, height, crownRadius, species, source}, report dict)."""
    import shapely
    cell = grid.cell
    chm, chm_s, blocked = canopy(grid, R, ground, labels)
    tiz, tix = find_tops(chm_s, cell)
    n_raw = int(tiz.size)
    tiz, tix = merge_tops(tiz, tix, chm_s, cell)
    n = int(tiz.size)
    lab = crowns(chm_s, tiz, tix, cell)
    st = crown_stats(lab, n, chm, chm_s, blocked, tiz, tix, grid)

    reasons = np.zeros(n, dtype=np.int8)          # 0 = keep
    names = {1: "lower than %.0f m" % MIN_TREE_H, 2: "crown under %.0f m2 (pole, stray returns)" % MIN_CROWN_AREA,
             3: "thin line (wire, hedge line, wall edge)", 4: "small crown hugging a building",
             5: "small blob on a mapped street lamp", 6: "taller than %.0f m" % MAX_TREE_H}
    reasons[st["H"] < MIN_TREE_H] = 1
    reasons[(reasons == 0) & (st["area"] < MIN_CROWN_AREA)] = 2
    reasons[(reasons == 0) & (st["elong"] > 3.5) & (st["width"] < 2.5)] = 3
    reasons[(reasons == 0) & (st["wall"] > 0.7) & (st["area"] < 12.0)] = 4
    lamps = lamp_points()
    if lamps:
        d, _ = cKDTree(np.array(lamps)).query(np.column_stack([st["x"], st["z"]]))
        reasons[(reasons == 0) & (d < 1.0) & (st["area"] < 6.0)] = 5
    reasons[(reasons == 0) & (st["H"] > MAX_TREE_H)] = 6
    keep = reasons == 0
    rejected = {names[c]: int((reasons == c).sum()) for c in names}

    # relabel the crown raster to the kept trees only
    new_id = np.zeros(n + 1, dtype=np.int32)
    new_id[1:][keep] = np.arange(1, int(keep.sum()) + 1)
    lab = new_id[lab]
    st = {k: v[keep] for k, v in st.items()}
    n = int(keep.sum())
    prof = vertical_profiles(points, grid, lab, ground, st["H"], shift)

    trees = []
    for i in range(n):
        key, feats = shape_species(float(st["H"][i]), float(st["radius"][i]), float(st["drop2"][i]), prof[i])
        trees.append({"x": float(st["x"][i]), "z": float(st["z"][i]), "height": float(st["H"][i]),
                      "crownRadius": float(st["radius"][i]), "species": key, "shape": key, "source": "lidar",
                      "area": float(st["area"][i]), "label": i + 1, "mid": feats["mid"], "top": feats["top"],
                      "drop2": float(st["drop2"][i])})
    report = {"topsFound": n_raw, "topsAfterMerging": int(tiz.size), "rejected": rejected, "lidarTrees": n,
              "method": {"minHeight": MIN_TREE_H, "minCrownArea": MIN_CROWN_AREA, "crownCut": CROWN_CUT,
                         "smoothingSigmaM": SIGMA * cell, "topWindowM": TOP_WINDOW}}

    city = load_city(shift)
    if city is not None:
        trees, report["city"] = merge_city(trees, city, lab, chm, chm_s, grid, log)
    else:
        report["city"] = None
    narrow, report["narrow"] = find_columns(points, grid, R, ground, blocked, lab, shift, log=log)

    campus_poly = shapely.Polygon(campus["outer"], campus.get("holes") or None)
    xs = np.array([t["x"] for t in trees])
    zs = np.array([t["z"] for t in trees])
    inside = shapely.contains_xy(campus_poly, xs, zs) if len(trees) else np.zeros(0, dtype=bool)
    in_box = (xs >= grid.min_x) & (xs <= grid.max_x) & (zs >= grid.min_z) & (zs <= grid.max_z)
    trees = [t for t, ok in zip(trees, in_box) if ok]
    inside = inside[in_box]
    for t, c in zip(trees, inside):
        t["campus"] = bool(c)
    report.update({
        "trees": len(trees), "inCampus": int(inside.sum()),
        "bySource": _count(t["source"] for t in trees),
        "bySpecies": _count(t["species"] for t in trees),
        "bySpeciesInCampus": _count(t["species"] for t in trees if t["campus"]),
        "heightPercentiles": _pct([t["height"] for t in trees]),
        "crownRadiusPercentiles": _pct([t["crownRadius"] for t in trees]),
        "canopyShareOfBox": round(float((chm_s >= CANOPY_MIN).mean()), 4),
    })
    log("  trees: %d (%d inside the campus outline); tops %d -> %d after merging; rejected %s"
        % (len(trees), report["inCampus"], n_raw, int(tiz.size), rejected))
    log("  by species: %s" % report["bySpecies"])
    detect.last = {"lab": lab, "chm": chm, "chm_s": chm_s, "blocked": blocked, "narrow": narrow}
    return trees, report


def city_offset(trees, city):
    """Systematic offset of the inventory positions against the lidar, from fan palms.

    A fan palm's crown top is its trunk, so palms that both sources agree on are tie points.
    Mutual nearest neighbours within 5 m, one pass (narrowing the window around a first
    estimate only confirms that estimate). The inventory also scatters by a meter or two from
    street to street, so this removes the common part only.
    -> ((dx, dz) to add to the inventory positions, number of tie points, MAD of the tie points)
    """
    lt = [t for t in trees if t["shape"] == "palm_fan"]
    cp = [c for c in city if c["alive"] and c["key"] == "palm_fan"]
    if len(lt) < 15 or len(cp) < 15:
        return (0.0, 0.0), 0, None
    L = np.array([(t["x"], t["z"]) for t in lt])
    C = np.array([(c["x"], c["z"]) for c in cp])
    d, j = cKDTree(L).query(C)
    _, back = cKDTree(C).query(L)
    ok = (d <= 5.0) & (back[j] == np.arange(len(C)))
    n = int(ok.sum())
    if n < 15:
        return (0.0, 0.0), n, None
    diff = L[j[ok]] - C[ok]
    off = np.median(diff, axis=0)
    mad = np.median(np.abs(diff - off), axis=0)
    return (round(float(off[0]), 2), round(float(off[1]), 2)), n, [round(float(mad[0]), 2), round(float(mad[1]), 2)]


def split_crown(cells_xz, cells_h, centers, iterations=6):
    """One lidar crown, several inventory trees: k-means over the crown cells, started at the
    inventory positions. -> list of (x, z, area in cells, height) per tree."""
    C = np.array(centers, dtype=np.float64)
    assign = np.zeros(len(cells_xz), dtype=np.int64)
    for _ in range(iterations):
        d = ((cells_xz[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
        assign = np.argmin(d, axis=1)
        for k in range(len(C)):
            m = assign == k
            if m.any():
                C[k] = cells_xz[m].mean(axis=0)
    out = []
    for k in range(len(C)):
        m = assign == k
        out.append((float(C[k, 0]), float(C[k, 1]), int(m.sum()), float(cells_h[m].max()) if m.any() else 0.0))
    return out


def merge_city(trees, city, lab, chm, chm_s, grid, log=print):
    """Species from the city inventory; one lidar crown over several inventory trees becomes those trees."""
    (odx, odz), n_tie, tie_mad = city_offset(trees, city)
    for c in city:
        c["x"] += odx
        c["z"] += odz
    cell = grid.cell
    alive = [c for c in city if c["alive"]]
    # the lidar crown each inventory tree stands in (or the nearest crown within 2.5 m)
    near = ndimage.distance_transform_edt(lab == 0, return_distances=True, return_indices=True)
    dist, (niz, nix) = near[0], near[1]
    by_label = {}
    no_canopy = []
    for c in alive:
        ix = int(round((c["x"] - grid.min_x) / cell))
        iz = int(round((c["z"] - grid.min_z) / cell))
        if not (0 <= ix < grid.width and 0 <= iz < grid.depth):
            continue
        if dist[iz, ix] * cell <= 2.5:
            by_label.setdefault(int(lab[niz[iz, ix], nix[iz, ix]]), []).append(c)
        else:
            no_canopy.append(c)
    objs = ndimage.find_objects(lab)
    out = []
    n_species = n_split = n_split_trees = 0
    agree = {}
    offsets = []
    for t in trees:
        cs = by_label.get(t["label"], [])
        if not cs:
            out.append(t)
            continue
        if len(cs) == 1:
            c = cs[0]
            offsets.append((t["x"] - c["x"], t["z"] - c["z"], t["shape"]))
            if c["key"]:
                agree[(c["key"], t["shape"])] = agree.get((c["key"], t["shape"]), 0) + 1
                t["species"] = c["key"]
                n_species += 1
            t["city"] = c["id"]
            out.append(t)
            continue
        # several inventory trees under one lidar crown: split the crown between them
        n_split += 1
        sl = objs[t["label"] - 1]
        m = lab[sl] == t["label"]
        zz, xx = np.nonzero(m)
        cells = np.column_stack([grid.min_x + (sl[1].start + xx) * cell, grid.min_z + (sl[0].start + zz) * cell])
        heights = chm[sl][m]
        for c, (px, pz, ncell, h) in zip(cs, split_crown(cells, heights, [(c["x"], c["z"]) for c in cs])):
            if ncell * cell * cell < 1.0:
                continue                      # no canopy left for this one: its neighbours cover the crown
            h = min(h, t["height"]) if h >= MIN_TREE_H else t["height"]
            area = ncell * cell * cell
            out.append({"x": px, "z": pz, "height": h, "crownRadius": max(1.0, math.sqrt(area / math.pi)),
                        "species": c["key"] or rules.broadleaf_key(h), "shape": t["shape"], "source": "city",
                        "area": area, "label": t["label"], "city": c["id"], "mid": t["mid"], "top": t["top"],
                        "drop2": t["drop2"]})
            n_split_trees += 1
    # inventory trees with no canopy in the 2020 lidar: keep only the ones planted after the flight
    n_new = 0
    for c in no_canopy:
        if c["installed"] and c["installed"] >= 1586908800000:       # 2020-04-15 in ms
            h = 4.0
            out.append({"x": c["x"], "z": c["z"], "height": h, "crownRadius": 1.0,
                        "species": c["key"] or rules.broadleaf_key(h), "shape": None, "source": "city", "area": 3.1,
                        "label": 0, "city": c["id"], "mid": None, "top": None, "drop2": 0.0})
            n_new += 1
    rep = {
        "file": CITY_FILE.name, "records": len(city), "living": len(alive),
        "positionCorrection": {"dx": odx, "dz": odz, "tiePoints": n_tie, "tiePointMad": tie_mad,
                               "method": "median lidar minus inventory over fan palms both sources agree on "
                                         "(mutual nearest neighbours within 5 m)"},
        "underALidarCrown": sum(len(v) for v in by_label.values()), "noCanopyInLidar": len(no_canopy),
        "addedPlantedAfterFlight": n_new, "lidarTreesGivenSpecies": n_species,
        "crownsSplit": n_split, "treesFromSplitCrowns": n_split_trees,
    }
    if offsets:
        o = np.array([(a, b) for a, b, _ in offsets])
        rep["residualLidarMinusCity"] = {"n": int(len(o)), "medianDx": round(float(np.median(o[:, 0])), 2),
                                       "medianDz": round(float(np.median(o[:, 1])), 2),
                                       "medianDistance": round(float(np.median(np.hypot(o[:, 0], o[:, 1]))), 2)}
    rep["shapeGuessVsInventory"] = {"%s|%s" % k: v for k, v in sorted(agree.items())}
    log("  city inventory: positions moved by (%+.2f, %+.2f) m (%d palm tie points); %d living trees in the box, %d under a lidar "
        "crown, %d lidar trees given a species, %d crowns split into %d trees"
        % (odx, odz, n_tie, len(alive), rep["underALidarCrown"], n_species, n_split, n_split_trees))
    return out, rep


def _count(it):
    c = {}
    for v in it:
        c[v] = c.get(v, 0) + 1
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0]))))


def _pct(v):
    if not v:
        return {}
    a = np.array(v)
    return {"p10": round(float(np.percentile(a, 10)), 1), "p50": round(float(np.percentile(a, 50)), 1),
            "p90": round(float(np.percentile(a, 90)), 1), "max": round(float(a.max()), 1)}


def write(path, trees):
    """One tree per line, sorted; only the fields build.py needs.

    The game numbers trees by their place in public/data/trees.json, so nothing may be added in the
    middle later: build.py puts additions (data/fixes/trees.json) after these.
    """
    rows = []
    for t in trees:
        row = {"x": common.r(t["x"], 2), "z": common.r(t["z"], 2), "height": common.r(t["height"], 1),
               "crownRadius": common.r(t["crownRadius"], 1), "species": t["species"], "source": t["source"]}
        rows.append(row)
    rows.sort(key=lambda t: (t["x"], t["z"], t["height"], t["species"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    body = ",\n".join(json.dumps(t, sort_keys=True, separators=(",", ":")) for t in rows)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + body + "\n]\n")
    return rows
