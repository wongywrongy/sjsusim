"""Tower Hall against its sources: the OSM outline, the county lidar, and itself.

    PYTHONUTF8=1 python blender/landmarks/tower_hall/verify.py          (plain Python with numpy; no Blender)

It builds the near model's geometry exactly as build.py does (the same code, without Blender) and reports
  1. outline   how far the model's plan silhouette (roof edges, as OSM maps them) lies from OSM way 25774628,
               and how far the wall outline of override.json lies inside it;
  2. heights   the model's roof surface against lidar (dsm_height + ground) on a 0.5 m lattice, with the best plan
               shift, and named probes (tower ridge, auditorium roof, gable ridge ...);
  3. digest    a hash of all vertices, faces, materials and both UV sets: the same on every run, in any process.
Exit code 1 if a limit is broken. Numbers that are known exceptions are named, not hidden.
"""
import hashlib
import importlib.util
import math
import os
import struct
import sys
import warnings

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
_spec = importlib.util.spec_from_file_location("th_build", os.path.join(HERE, "build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)
from lib import footprint, lidar  # noqa: E402

CELL = 0.125                      # plan raster of the model, meters
U0, V0, U1, V1 = -32.0, -28.0, 32.0, 28.0
TOL = 0.5                         # the brief: footprint and heights within about half a meter

# Where the model knowingly leaves the OSM outline, in the building's grid: (name, u0, u1, v0, v1, why)
OUTLINE_EXCEPTIONS = (
    ("tower buttresses", -26.0, -11.5, 10.5, 23.5, "OSM draws the tower shaft; the battered corner buttresses stand outside it (lidar)"),
    ("entrance steps", -26.0, -19.0, -6.0, 4.5, "steps and cheek walls, not part of a building outline"),
    ("west front eaves", -22.0, -15.0, -17.5, 12.0, "gable verge, turret and link eaves overhang the wall OSM follows here"),
    ("stage lean-to (north-east)", 18.0, 28.5, 5.5, 10.5, "lidar shows a lean-to roof where OSM cuts the corner"),
    ("stage end eaves", 18.0, 28.5, -12.5, 10.5, "lidar eaves 0.2-0.7 m outside OSM"),
    ("south wing eaves", -15.0, 0.0, -22.5, -12.0, "lidar eaves 0.2-0.7 m outside OSM"),
    ("north range eaves", -14.0, 0.5, 11.0, 23.5, "lidar eaves 0.2-0.7 m outside OSM"),
    ("doorsteps", -3.0, 28.5, -17.5, 16.0, "low slabs in front of the exit doors"),
)

# Named height probes: (name, (u0, u1, v0, v1), statistic). The same statistic is taken of model and lidar.
PROBES = (
    ("tower ridge and gable copings", (-22.7, -12.9, 13.4, 20.2), "max"),
    ("tower roof, upper half", (-21.0, -14.5, 15.0, 18.6), "p90"),
    ("auditorium flat roof", (-6.0, 15.0, -8.0, 6.0), "median"),
    ("lobby roof deck", (-16.0, -10.5, -5.5, 4.5), "median"),
    ("gable front ridge", (-18.5, -11.5, -1.9, 0.1), "p90"),
    ("stage ridge", (20.0, 25.0, -1.9, 0.1), "p90"),
    ("south wing flat roof", (-10.0, -5.0, -15.5, -13.0), "median"),
    ("north aisle roof, mid slope", (0.0, 16.0, 12.5, 13.5), "median"),
    ("south aisle roof, mid slope", (0.0, 16.0, -15.5, -14.5), "median"),
    ("corner turret roof", (-19.2, -17.0, -9.3, -6.7), "max"),
)


def top_raster(m, cell=CELL, zmin=None):
    """Highest surface of the mesh over each lattice point of the grid frame (NaN = nothing there)."""
    nu, nv = int(round((U1 - U0) / cell)) + 1, int(round((V1 - V0) / cell)) + 1
    top = np.full((nv, nu), np.nan)
    V = np.asarray(m.verts, dtype=np.float64)
    for f in m.faces:
        p = V[list(f)]
        if zmin is not None and p[:, 2].max() < zmin:
            continue
        for k in range(1, len(f) - 1):
            a, b, c = p[0], p[k], p[k + 1]
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            i0 = max(0, int(math.ceil((min(a[0], b[0], c[0]) - U0) / cell - 1e-9)))
            i1 = min(nu - 1, int(math.floor((max(a[0], b[0], c[0]) - U0) / cell + 1e-9)))
            j0 = max(0, int(math.ceil((min(a[1], b[1], c[1]) - V0) / cell - 1e-9)))
            j1 = min(nv - 1, int(math.floor((max(a[1], b[1], c[1]) - V0) / cell + 1e-9)))
            if i1 < i0 or j1 < j0:
                continue
            UU, VV = np.meshgrid(U0 + np.arange(i0, i1 + 1) * cell, V0 + np.arange(j0, j1 + 1) * cell)
            w0 = ((b[1] - c[1]) * (UU - c[0]) + (c[0] - b[0]) * (VV - c[1])) / d
            w1 = ((c[1] - a[1]) * (UU - c[0]) + (a[0] - c[0]) * (VV - c[1])) / d
            w2 = 1.0 - w0 - w1
            z = w0 * a[2] + w1 * b[2] + w2 * c[2]
            sub = top[j0:j1 + 1, i0:i1 + 1]
            upd = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7) & ~(sub >= z)
            sub[upd] = z[upd]
    return top


def ring_samples(ring, step=0.25):
    out = []
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step)))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return np.array(out)


def named(u, v):
    for name, u0, u1, v0, v1, _why in OUTLINE_EXCEPTIONS:
        if u0 <= u <= u1 and v0 <= v <= v1:
            return name
    return None


def outline(m):
    """OSM ring against the model's silhouette from above (everything above the plinth)."""
    ok = True
    top = top_raster(m, zmin=1.5)
    cov = ~np.isnan(top)
    edge = cov & ~(np.roll(cov, 1, 0) & np.roll(cov, -1, 0) & np.roll(cov, 1, 1) & np.roll(cov, -1, 1))
    ej, ei = np.nonzero(edge)
    eu, ev = U0 + ei * CELL, V0 + ej * CELL
    ring = [tuple(q) for q in build.B["ring_grid"]]
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    pts = ring_samples(ring)
    d = np.array([np.sqrt(((eu - u) ** 2 + (ev - v) ** 2).min()) for u, v in pts])
    names = [named(u, v) for u, v in pts]
    plain = np.array([n is None for n in names])
    far = d > TOL
    print("[outline] OSM way %d: %d points along %.0f m of outline, model silhouette (roof edge) to OSM:"
          % (build.WAY, len(pts), len(pts) * 0.25))
    print("          median %.2f m, 90%% within %.2f m, worst %.2f m; %.0f%% within %.1f m"
          % (np.median(d), np.percentile(d, 90), d.max(), 100.0 * np.mean(~far), TOL))
    seen = {}
    for (u, v), dist, n in zip(pts, d, names):
        if dist > TOL:
            key = n or "UNNAMED"
            cur = seen.setdefault(key, [0, 0.0, (u, v)])
            cur[0] += 1
            if dist > cur[1]:
                cur[1], cur[2] = dist, (u, v)
    why = {e[0]: e[5] for e in OUTLINE_EXCEPTIONS}
    for key, (n, worst, (u, v)) in sorted(seen.items()):
        print("          %-28s %5.1f m of outline beyond %.1f m, worst %.2f m at u %.1f v %.1f  %s"
              % (key, n * 0.25, TOL, worst, u, v, why.get(key, "")))
    if far[plain].any():
        ok = False
        print("[outline] FAIL: %.1f m of outline is more than %.1f m off outside the named exceptions"
              % (far[plain].sum() * 0.25, TOL))
    else:
        print("[outline] PASS: within %.1f m everywhere outside the named exceptions" % TOL)
    # the collision outline: walls, inside the roof edge
    walls = build.wall_outline()[0]
    wd = np.array([footprint.dist_point_ring(u, v, ring) for u, v in ring_samples(walls)])
    print("[outline] collision outline (walls) to OSM: median %.2f m, worst %.2f m (walls stand inside the eaves OSM maps)"
          % (np.median(wd), wd.max()))
    return ok


def lidar_surface(step=0.5):
    us, vs, h = lidar.sample_grid(build.FRAME, U0, U1, V0, V1, step=step, name="dsm_height")
    _, _, g = lidar.sample_grid(build.FRAME, U0, U1, V0, V1, step=step, name="ground")
    return us, vs, np.asarray(h, dtype=np.float64) + np.asarray(g, dtype=np.float64) - build.Y0 - build.BASE_Y


def heights(m):
    ok = True
    if not (lidar.available("dsm_height") and lidar.available("ground")):
        print("[heights] SKIPPED: data/derived/dsm_height.npy or ground.npy is missing")
        return False
    top = top_raster(m)
    k = int(round(0.5 / CELL))
    # lidar keeps the highest return within a quarter meter of each node: take the model the same way
    pad = np.pad(top, 2, constant_values=np.nan)
    stack = [pad[2 + dj:2 + dj + top.shape[0], 2 + di:2 + di + top.shape[1]] for dj in (-2, 0, 2) for di in (-2, 0, 2)]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)      # lattice points with no model: all NaN
        hi = np.nanmax(np.stack(stack), axis=0)
        lo = np.nanmin(np.stack(stack), axis=0)
    us, vs, lz = lidar_surface()
    mz, steep = hi[::k, ::k], (hi - lo)[::k, ::k]
    inside = ~np.isnan(mz) & (mz > 2.0)

    def stats(du, dv):
        j, i = int(round(dv / 0.5)), int(round(du / 0.5))
        a = mz[max(0, -j):mz.shape[0] - max(0, j), max(0, -i):mz.shape[1] - max(0, i)]
        s = steep[max(0, -j):mz.shape[0] - max(0, j), max(0, -i):mz.shape[1] - max(0, i)]
        b = lz[max(0, j):lz.shape[0] - max(0, -j), max(0, i):lz.shape[1] - max(0, -i)]
        sel = ~np.isnan(a) & (a > 2.0) & ~np.isnan(b)
        return a - b, sel, s

    diff, sel, st = stats(0.0, 0.0)
    calm = sel & (st < 0.6)                       # away from eaves, parapets and wall lines
    dd, dc = diff[sel], diff[calm]
    print("[heights] model roof against lidar on a 0.5 m lattice: %d nodes over the building, %d away from edges"
          % (sel.sum(), calm.sum()))
    print("          away from edges: median %+.2f m, median |d| %.2f m, %.0f%% within %.1f m, %.0f%% within 1 m"
          % (np.median(dc), np.median(np.abs(dc)), 100 * np.mean(np.abs(dc) <= TOL), TOL, 100 * np.mean(np.abs(dc) <= 1.0)))
    print("          all nodes:       median %+.2f m, median |d| %.2f m, %.0f%% within %.1f m (edges: a 0.5 m cell holds roof and ground)"
          % (np.median(dd), np.median(np.abs(dd)), 100 * np.mean(np.abs(dd) <= TOL), TOL))
    best = min(((float(np.median(np.abs(stats(du, dv)[0][stats(du, dv)[1]]))), du, dv)
                for du in (-1.0, -0.5, 0.0, 0.5, 1.0) for dv in (-1.0, -0.5, 0.0, 0.5, 1.0)))
    print("          best plan shift of the lidar: u %+.1f v %+.1f m (median |d| %.2f m there, %.2f m unshifted)"
          % (best[1], best[2], best[0], float(np.median(np.abs(dd)))))
    if abs(np.median(dc)) > 0.25 or np.mean(np.abs(dc) <= TOL) < 0.80:
        ok = False
        print("[heights] FAIL: roof surfaces away from edges are off by more than the limit")
    UU, VV = np.meshgrid(us, vs)
    fn = {"max": np.nanmax, "median": np.nanmedian, "p90": lambda a: np.nanpercentile(a, 90)}
    worst = 0.0
    for name, (u0, u1, v0, v1), how in PROBES:
        box = (UU >= u0) & (UU <= u1) & (VV >= v0) & (VV <= v1) & inside
        if not box.any():
            print("          probe %-32s no nodes" % name)
            continue
        a, b = float(fn[how](mz[box])), float(fn[how](lz[box]))
        worst = max(worst, abs(a - b))
        print("          probe %-32s %-6s model %6.2f  lidar %6.2f  %+.2f m%s"
              % (name, how, a, b, a - b, "" if abs(a - b) <= TOL else "   <-- more than %.1f m" % TOL))
    print("[heights] %s: named probes within %.2f m" % ("PASS" if worst <= TOL and ok else "CHECK", worst))
    return ok and worst <= TOL


def digest(m):
    h = hashlib.sha256()
    for x, y, z in m.verts:
        h.update(struct.pack("<3f", x, y, z))
    for i, f in enumerate(m.faces):
        h.update(struct.pack("<%di" % len(f), *f))
        h.update(m.mats[m.fmat[i]].encode("utf-8"))
        h.update(m.parts[m.fpart[i]]["name"].encode("utf-8"))
        for uv in (m.fuv[i] or ()):
            h.update(struct.pack("<2f", float(uv[0]), float(uv[1])))
    return h.hexdigest()


def main():
    m0 = build.make_mesh(0)
    a = outline(m0)
    b = heights(m0)
    d0, d1 = digest(m0), digest(build.make_mesh(1))
    again = digest(build.make_mesh(0))
    print("[digest] near %s  far %s  (a second build in this process: %s)"
          % (d0[:16], d1[:16], "same" if again == d0 else "DIFFERENT"))
    c = again == d0
    print("[verify] %s" % ("PASS" if a and b and c else "FAIL"))
    return 0 if a and b and c else 1


if __name__ == "__main__":
    sys.exit(main())
