"""Finds walls that face the wrong way and holes, without a browser: looks round from inside every room and reports each
surface whose back is seen (it is invisible in the game) and each direction in which nothing is hit. Furniture is left out.

  from interiors.kit.look import look;  look(B)      prints one line per problem, in the building's grid"""
import math

import numpy as np

from .surfaces import NAMES


def triangles(B, small=0.02):
    P, S, Z = [], [], []
    for zi, (z, m) in enumerate(B.zones.items()):
        b = m.b["solid"]
        if not b.count:
            continue
        p, i, t = np.concatenate(b.p), np.concatenate(b.i), np.concatenate(b.t)[:, 3]
        P.append(p[i])
        S.append(t[i[:, 0]] & 127)
        Z.append(np.full(len(i), zi))
    P, S, Z = np.concatenate(P), np.concatenate(S), np.concatenate(Z)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    k = a > small
    return P[k].astype(np.float32), (n[k] / (2 * a[k, None])).astype(np.float32), S[k], Z[k]


def inside(ring, u, v):
    c = False
    for i, (x0, y0) in enumerate(ring):
        x1, y1 = ring[i - 1]
        if (y0 > v) != (y1 > v) and u < (x1 - x0) * (v - y0) / (y1 - y0) + x0:
            c = not c
    return c


def points(ring, step=4.0, most=10):
    us, vs = [p[0] for p in ring], [p[1] for p in ring]
    nu, nv = max(1, round((max(us) - min(us)) / step)), max(1, round((max(vs) - min(vs)) / step))
    q = [(min(us) + (max(us) - min(us)) * (i + 0.5) / nu, min(vs) + (max(vs) - min(vs)) * (j + 0.5) / nv) for i in range(nu) for j in range(nv)]
    q = [p for p in q if inside(ring, *p)]
    return q[:: max(1, math.ceil(len(q) / most))]


def look(B, rooms=None, rays=140, least=3, quiet=False):
    P, N, S, Z = triangles(B)
    A, E1, E2 = P[:, 0], P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    k = np.arange(rays) + 0.5
    ph, th = np.arccos(1 - 2 * k / rays), math.pi * (1 + 5 ** 0.5) * k
    D = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1).astype(np.float32)
    zones = list(B.zones)
    back, hole = {}, {}
    for r in B.rooms:
        if (rooms and r["id"] not in rooms) or r["hi"] - r["lo"] < 1.9:
            continue
        for u, v in points(r["ring"]):
            if any(b["lo"] < r["lo"] + 1.6 < b["hi"] and inside(b["ring"], u, v) for b in B.blocks):
                continue
            found = []
            o = np.array([u, v, r["lo"] + 1.6], np.float32)
            T = o - A
            Q = np.cross(T, E1)
            e2q = (E2 * Q).sum(1)
            for a in range(0, rays, 20):
                d = D[a:a + 20]
                H = np.cross(d[:, None], E2[None])                  # rays x triangles
                det = (H * E1[None]).sum(2)
                det = np.where(np.abs(det) < 1e-9, 1e-9, det)
                x = (H * T[None]).sum(2) / det
                y = (d @ Q.T) / det
                t = e2q[None] / det
                t = np.where((x >= -1e-4) & (y >= -1e-4) & (x + y <= 1.0002) & (t > 1e-3), t, np.inf)
                j = t.argmin(1)
                for q in range(len(d)):
                    s = t[q, j[q]]
                    if not np.isfinite(s):
                        found.append((hole, r["id"], (u, v, d[q])))
                    elif float(N[j[q]] @ d[q]) > 0.01:
                        p, n = o + d[q] * s, N[j[q]]
                        key = (zones[Z[j[q]]], NAMES[S[j[q]]], tuple(np.round(n, 1)), round(float(n @ p), 1))
                        found.append((back, key, (r["id"], p)))
            if sum(f[0] is back for f in found) < rays * 0.3:       # more: the point itself is inside a shaft or a pier
                for f in found:
                    f[0].setdefault(f[1], []).append(f[2])
    lines = []
    for (z, s, n, _), hits in sorted(back.items(), key=lambda q: -len(q[1])):
        if len(hits) < least:
            continue
        p = hits[0][1]
        lines.append("BACK  %-10s %-10s seen from %-14s %3d rays  at u %.1f v %.1f h %.1f, faces %s" % (z, s, hits[0][0], len(hits), *p, tuple(float(x) for x in n)))
    for r, hits in hole.items():
        d = sum(q[2] for q in hits) / len(hits)
        lines.append("OPEN  room %-14s %3d rays leave the building, e.g. from u %.1f v %.1f along (%.2f %.2f %.2f)" % (r, len(hits), hits[0][0], hits[0][1], *hits[0][2]))
    if not quiet:
        print("\n".join(lines) or "every wall faces its room")
    return lines
