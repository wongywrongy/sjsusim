"""How well do the volumes in the manifest match the lidar roof surface?

    python pipeline/run.py --fit        (also runs at the end of --lidar)

Reads public/data/manifest.json and the rasters in data/derived/ and writes
data/derived/reports/volume-fit.md. It measures the game file itself, after overrides, so it is the
check to rerun whenever heights or parts change. Needs the pipeline virtualenv (numpy, shapely).

For every building whose height comes from lidar, every 0.5 m cell inside the footprint whose
surface is building class is compared with the volume stored for that spot:

- ground parts (`minHeight` under 0.5 m) covering 80% of the footprint or more replace the footprint:
  the volume top is the highest part over the cell. This is the rule of src/app/extrude.ts,
  src/facade/core/plan.ts and src/light/heightmap.ts.
- otherwise the footprint at `height`, with the parts on top of it.
- a pitched roof is not checked plane by plane: any surface between the wall top and the ridge
  counts as matched. That holds for a building with `roof.ridgeHeight` and, in the first view only,
  for a part with a pitched `roof` (drawn up to the building's ridge, as the facade kit does).

The error of a cell is how far the lidar surface lies above the volume top or below the wall top.
"""
import json
import sys

import numpy as np
import shapely

from . import common

TOLERANCE = 1.5         # m
PITCHED = ("gabled", "hipped", "shed", "pyramidal")
MIN_CELLS = 20
REPORT = "volume-fit.md"


def poly(fp):
    return shapely.Polygon(fp["outer"], fp.get("holes") or None)


def measure(entries, rasters, y0, part_roofs=True, sources=("lidar",)):
    """-> one row per measured building. part_roofs=False: parts are flat boxes (their `roof` is ignored).

    Buildings that were not finished on the day of the flight are never measured.
    """
    ground, dsm, cls, cell, min_x, min_z = rasters
    rows = []
    for e in entries:
        if e["heightSource"] not in sources or (e.get("qa") or {}).get("builtAfterLidar"):
            continue
        F = shapely.union_all([poly(p) for p in e["footprint"]])
        if not F.is_valid:
            F = F.buffer(0)
        x0, z0, x1, z1 = F.bounds
        ix0 = max(int(np.floor((x0 - min_x) / cell)), 0)
        ix1 = min(int(np.ceil((x1 - min_x) / cell)), ground.shape[1] - 1)
        iz0 = max(int(np.floor((z0 - min_z) / cell)), 0)
        iz1 = min(int(np.ceil((z1 - min_z) / cell)), ground.shape[0] - 1)
        if ix1 < ix0 or iz1 < iz0:
            continue
        X, Z = np.meshgrid(min_x + np.arange(ix0, ix1 + 1) * cell, min_z + np.arange(iz0, iz1 + 1) * cell)
        win = (slice(iz0, iz1 + 1), slice(ix0, ix1 + 1))
        ok = shapely.contains_xy(F, X, Z) & (cls[win] == 6)
        if ok.sum() < MIN_CELLS:
            continue
        surf = dsm[win].astype(np.float64) + ground[win] - y0 - e["baseY"]
        parts = e.get("parts") or []
        ground_parts = [p for p in parts if p["minHeight"] < 0.5]
        cover = sum(poly(p["footprint"]).area for p in ground_parts) / F.area if ground_parts else 0.0
        ridge = e["roof"].get("ridgeHeight")
        if cover >= 0.8:
            kind = "parts"
            top = np.full(surf.shape, -np.inf)
            low = np.full(surf.shape, np.inf)
        else:
            kind = "pitched" if ridge is not None else "box"
            top = np.full(surf.shape, ridge if ridge is not None else e["height"], dtype=np.float64)
            low = np.full(surf.shape, e["height"], dtype=np.float64)
        for p in parts:
            pm = shapely.contains_xy(poly(p["footprint"]), X, Z)
            hi = p["height"]
            if part_roofs and p.get("roof") in PITCHED:
                over = (ridge - p["height"]) if ridge is not None else 0.0
                hi = p["height"] + (over if 0.3 < over < 8 else 4.0)
            better = pm & (hi > top)
            low[better] = p["height"]
            top[better] = hi
        missing = ~np.isfinite(top)
        top[missing] = e["height"]
        low[missing] = e["height"]
        s, hi_m, lo_m = surf[ok], top[ok], low[ok]
        err = np.where(s > hi_m, s - hi_m, np.where(s < lo_m, s - lo_m, 0.0))     # lidar minus volume
        rows.append({
            "id": e["id"], "name": e["name"] or "(%s)" % e["kind"], "tier": e["tier"],
            "campus": bool(e["campus"] or e["tier"] != "backdrop"), "kind": kind, "roof": e["roof"]["shape"],
            "area": float(F.area), "parts": len(parts), "height": e["height"],
            "within": float((np.abs(err) <= TOLERANCE).mean()),
            "tooLow": float((err > TOLERANCE).mean()),        # the roof is higher than the stored volume
            "tooHigh": float((err < -TOLERANCE).mean()),      # the stored volume is higher than the roof
            "mae": float(np.abs(err).mean()),
        })
    return rows


def summary(rows):
    if not rows:
        return None
    a = np.array([r["area"] for r in rows])
    w = np.array([r["within"] for r in rows])
    m = np.array([r["mae"] for r in rows])
    return {"n": len(rows), "within": float((a * w).sum() / a.sum()), "mae": float((a * m).sum() / a.sum()),
            "median": float(np.median(w))}


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |")
    return out


def pct(v):
    return "%d%%" % int(round(100.0 * v))


def numeric_id(bid):
    return (bid[0], int(bid[1:]))


def report(drawn, flat, overridden=(), overridden_flat=()):
    flat_by = {r["id"]: r for r in list(flat) + list(overridden_flat)}
    L = ["# Volume fit: the manifest against the lidar roof", "",
         "Generated by `python pipeline/run.py --fit` (also at the end of `--lidar`). It measures "
         "`public/data/manifest.json` as it was on that run, overrides included; rerun it after changing heights or parts.", "",
         "Every 0.5 m cell of building-class lidar surface inside a footprint is compared with the top of the volume the "
         "manifest stores there: the highest part over the cell where ground parts cover the footprint, else the footprint at "
         "`height`. Under a pitched roof any surface between the wall top and the ridge counts as matched, so this checks "
         "eaves, ridges and roof levels, not the roof planes.", "",
         "- *within*: share of the roof area whose stored top is within %.1f m of the lidar surface." % TOLERANCE,
         "- *too low* / *too high*: share where the stored volume is more than %.1f m below / above the roof." % TOLERANCE,
         "- *error*: mean absolute difference in meters (0 inside the wall-top-to-ridge band).",
         "- A sloping roof on a flat-roofed building is stored as steps 2.5 m high, which lie within 1.25 m of the slope by "
         "construction. *within* therefore flatters such roofs; *error* is the plainer number.", "",
         "Two views. **Roofs drawn**: a part with a pitched `roof` rises to the building's ridge, as the facade kit draws it. "
         "**Flat boxes**: every part is a flat box at its `height`, as the placeholder boxes, the light heightmap and "
         "`tools/qa/compare_source.py` read it.", ""]
    groups = [("campus and landmark buildings", lambda r: r["campus"]),
              ("all buildings with a lidar height", lambda r: True),
              ("buildings whose parts replace the footprint", lambda r: r["kind"] == "parts")]
    rows = []
    for label, sel in groups:
        a, b = summary([r for r in drawn if sel(r)]), summary([r for r in flat if sel(r)])
        if a and b:
            rows.append([label, a["n"], pct(a["within"]), "%.2f" % a["mae"], pct(b["within"]), "%.2f" % b["mae"]])
    L += table(["group", "buildings", "within, roofs drawn", "error (m)", "within, flat boxes", "error (m)"], rows)
    L += ["", "Shares and errors are weighted by footprint area.", ""]

    def lines(sel):
        out = []
        for r in sel:
            f = flat_by.get(r["id"], r)
            out.append([r["id"], r["name"], r["roof"], {"parts": "parts", "pitched": "one pitched roof", "box": "one box"}[r["kind"]],
                        "%d" % round(r["area"]), r["parts"], "%.1f" % r["height"], pct(r["within"]), pct(r["tooLow"]), pct(r["tooHigh"]),
                        "%.2f" % r["mae"], pct(f["within"])])
        return out
    head = ["id", "name", "roof", "stored as", "area (m2)", "parts", "`height`", "within", "too low", "too high", "error (m)", "within, flat boxes"]
    order = lambda r: (round(r["within"], 4), numeric_id(r["id"]))
    campus = sorted((r for r in drawn if r["campus"]), key=order)
    L += ["## Campus and landmark buildings (%d), worst first" % len(campus), ""]
    L += table(head, lines(campus))
    other = sorted((r for r in drawn if not r["campus"] and r["area"] >= 300), key=order)[:25]
    L += ["", "## Other buildings of 300 m2 or more: the 25 worst", ""]
    L += table(head, lines(other))
    worse = sorted((r for r in drawn if flat_by[r["id"]]["within"] < r["within"] - 0.05), key=lambda r: numeric_id(r["id"]))
    if worse:
        L += ["", "## Buildings that look worse as flat boxes", "",
              "Their parts carry a pitched `roof` and stand at the eave. A reader that ignores `parts[].roof` sees them "
              "too low: " + ", ".join("%s %s (%s against %s)" % (r["id"], r["name"], pct(flat_by[r["id"]]["within"]), pct(r["within"]))
                                      for r in worse) + "."]
    if overridden:
        L += ["", "## Heights set by an override (%d), not in the totals above" % len(overridden), "",
              "`data/overrides/buildings.json` gives these a `height`. An override that sets `height` without `parts` "
              "drops the lidar roof levels (see pipeline/README.md), so such a building is one box here.", ""]
        L += table(head, lines(sorted(overridden, key=order)))
    return "\n".join(L).rstrip("\n") + "\n"


def load(root=common.ROOT, derived=common.DERIVED):
    entries = json.loads((root / "public" / "data" / "manifest.json").read_text(encoding="utf-8"))["buildings"]
    side = json.loads((derived / "ground.json").read_text(encoding="utf-8"))
    rasters = (np.load(derived / "ground.npy"), np.load(derived / "dsm_height.npy"), np.load(derived / "dsm_class.npy"),
               float(side["cell"]), float(side["minX"]), float(side["minZ"]))
    return entries, rasters


def main(argv=None, log=print):
    entries, rasters = load()
    y0 = common.coords.Y0
    drawn = measure(entries, rasters, y0, part_roofs=True)
    flat = measure(entries, rasters, y0, part_roofs=False)
    common.REPORTS.mkdir(parents=True, exist_ok=True)
    over = measure(entries, rasters, y0, part_roofs=True, sources=("override",))
    over_flat = measure(entries, rasters, y0, part_roofs=False, sources=("override",))
    with open(common.REPORTS / REPORT, "w", encoding="utf-8", newline="\n") as f:
        f.write(report(drawn, flat, over, over_flat))
    for r in over:
        log("volume fit, height by override: %s %s, %s, %.0f%% within %.1f m, mean error %.2f m"
            % (r["id"], r["name"], {"parts": "parts", "pitched": "one pitched roof", "box": "one box"}[r["kind"]],
               100 * r["within"], TOLERANCE, r["mae"]))
    for label, rows in (("roofs drawn", drawn), ("flat boxes", flat)):
        s = summary([r for r in rows if r["campus"]])
        t = summary(rows)
        if s and t:
            log("volume fit, %s: campus and landmark %d buildings, %.1f%% of the roof within %.1f m, mean error %.2f m; "
                "all %d measured, %.1f%%, %.2f m" % (label, s["n"], 100 * s["within"], TOLERANCE, s["mae"], t["n"], 100 * t["within"], t["mae"]))
    log("wrote %s" % (common.REPORTS / REPORT).relative_to(common.ROOT).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
