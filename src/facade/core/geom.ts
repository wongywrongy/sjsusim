/**
 * 2D helpers on the ground plane. Points are [x, z] in the world frame: +X east, -Z north.
 * "Counter-clockwise seen from above" therefore means the plain shoelace sum over (x, z)
 * is NEGATIVE. For such a ring, walking a -> b, the solid is on the left seen from above
 * and the outward normal of the edge is (-dz, dx).
 */
import earcut from 'earcut';

export type P2 = readonly [number, number];

export interface Poly {
  outer: P2[];
  holes: P2[][];
}

/** Signed area, positive when the ring is counter-clockwise seen from above (+Y). */
export function areaUp(ring: readonly P2[]): number {
  let s = 0;
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const a = ring[i] as P2;
    const b = ring[(i + 1) % n] as P2;
    s += a[0] * b[1] - b[0] * a[1];
  }
  return -0.5 * s;
}

/** Area centroid of a ring (falls back to the vertex mean for a ring without area). */
export function ringCentroid(ring: readonly P2[]): P2 {
  let a = 0;
  let cx = 0;
  let cz = 0;
  let mx = 0;
  let mz = 0;
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const p = ring[i] as P2;
    const q = ring[(i + 1) % n] as P2;
    const k = p[0] * q[1] - q[0] * p[1];
    a += k;
    cx += (p[0] + q[0]) * k;
    cz += (p[1] + q[1]) * k;
    mx += p[0];
    mz += p[1];
  }
  if (Math.abs(a) < 1e-9) return [mx / Math.max(1, n), mz / Math.max(1, n)];
  return [cx / (3 * a), cz / (3 * a)];
}

export function polyArea(p: Poly): number {
  let a = Math.abs(areaUp(p.outer));
  for (const h of p.holes) a -= Math.abs(areaUp(h));
  return a;
}

export function orient(ring: readonly P2[], ccwUp: boolean): P2[] {
  const out = ring.slice();
  if (areaUp(out) > 0 !== ccwUp) out.reverse();
  return out;
}

export function dist(a: P2, b: P2): number {
  return Math.hypot(b[0] - a[0], b[1] - a[1]);
}

/** Distance from p to the segment ab. */
export function distPointSeg(px: number, pz: number, ax: number, az: number, bx: number, bz: number): number {
  const dx = bx - ax;
  const dz = bz - az;
  const l2 = dx * dx + dz * dz;
  let t = l2 > 1e-18 ? ((px - ax) * dx + (pz - az) * dz) / l2 : 0;
  t = t < 0 ? 0 : t > 1 ? 1 : t;
  return Math.hypot(px - (ax + dx * t), pz - (az + dz * t));
}

export function pointInRing(x: number, z: number, ring: readonly P2[]): boolean {
  let inside = false;
  const n = ring.length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const a = ring[i] as P2;
    const b = ring[j] as P2;
    if (a[1] > z !== b[1] > z && x < ((b[0] - a[0]) * (z - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

export function pointInPoly(x: number, z: number, p: Poly): boolean {
  if (!pointInRing(x, z, p.outer)) return false;
  for (const h of p.holes) if (pointInRing(x, z, h)) return false;
  return true;
}

/** Smallest distance from a point to any edge of the polygon (outer ring and holes). */
export function distToPolyEdges(x: number, z: number, p: Poly): number {
  let best = Infinity;
  const rings = [p.outer, ...p.holes];
  for (const ring of rings) {
    const n = ring.length;
    for (let i = 0; i < n; i++) {
      const a = ring[i] as P2;
      const b = ring[(i + 1) % n] as P2;
      const d = distPointSeg(x, z, a[0], a[1], b[0], b[1]);
      if (d < best) best = d;
    }
  }
  return best;
}

// ---------- cleaning ----------

function dedupe(ring: readonly P2[], eps: number): P2[] {
  const out: P2[] = [];
  for (const p of ring) {
    const last = out[out.length - 1];
    if (!last || dist(last, p) > eps) out.push([p[0], p[1]]);
  }
  while (out.length > 1 && dist(out[0] as P2, out[out.length - 1] as P2) <= eps) out.pop();
  return out;
}

/** Douglas-Peucker on an open chain; keeps both ends. */
function simplifyChain(pts: readonly P2[], tol: number): P2[] {
  const n = pts.length;
  if (n <= 2) return pts.slice();
  const keep = new Uint8Array(n);
  keep[0] = 1;
  keep[n - 1] = 1;
  const stack: [number, number][] = [[0, n - 1]];
  while (stack.length) {
    const [i0, i1] = stack.pop() as [number, number];
    const a = pts[i0] as P2;
    const b = pts[i1] as P2;
    let worst = -1;
    let worstD = tol;
    for (let i = i0 + 1; i < i1; i++) {
      const p = pts[i] as P2;
      const d = distPointSeg(p[0], p[1], a[0], a[1], b[0], b[1]);
      if (d > worstD) {
        worstD = d;
        worst = i;
      }
    }
    if (worst >= 0) {
      keep[worst] = 1;
      stack.push([i0, worst], [worst, i1]);
    }
  }
  const out: P2[] = [];
  for (let i = 0; i < n; i++) if (keep[i]) out.push(pts[i] as P2);
  return out;
}

/**
 * Footprint ring -> a ring the generator can trust: no closing vertex, no duplicates,
 * no vertices within `tol` of the line through their neighbours, no zero-width spikes.
 * Returns null when nothing usable is left. Orientation is preserved.
 */
export function cleanRing(ring: readonly P2[], tol = 0.04): P2[] | null {
  let pts = dedupe(ring, 0.03);
  if (pts.length < 3) return null;

  // Split the closed ring at its two mutually farthest vertices, so the simplification has stable anchors.
  let i0 = 0;
  let i1 = 0;
  let far = -1;
  const p0 = pts[0] as P2;
  for (let i = 1; i < pts.length; i++) {
    const d = dist(p0, pts[i] as P2);
    if (d > far) {
      far = d;
      i1 = i;
    }
  }
  far = -1;
  const pf = pts[i1] as P2;
  for (let i = 0; i < pts.length; i++) {
    const d = dist(pf, pts[i] as P2);
    if (d > far) {
      far = d;
      i0 = i;
    }
  }
  if (i0 === i1) return null;
  const lo = Math.min(i0, i1);
  const hi = Math.max(i0, i1);
  const chainA = pts.slice(lo, hi + 1);
  const chainB = pts.slice(hi).concat(pts.slice(0, lo + 1));
  const a = simplifyChain(chainA, tol);
  const b = simplifyChain(chainB, tol);
  pts = a.slice(0, -1).concat(b.slice(0, -1));

  // The two anchors themselves may sit on a straight line; also drop spikes. Repeat until stable.
  for (let guard = 0; guard < 8; guard++) {
    let changed = false;
    for (let i = 0; i < pts.length && pts.length > 3; i++) {
      const n = pts.length;
      const prev = pts[(i + n - 1) % n] as P2;
      const cur = pts[i] as P2;
      const next = pts[(i + 1) % n] as P2;
      const ax = prev[0] - cur[0];
      const az = prev[1] - cur[1];
      const bx = next[0] - cur[0];
      const bz = next[1] - cur[1];
      const la = Math.hypot(ax, az);
      const lb = Math.hypot(bx, bz);
      const cos = (ax * bx + az * bz) / (la * lb);
      const spike = cos > 0.9994; // the two edges fold back on each other (under 2 degrees)
      const straight = cos < 0 && distPointSeg(cur[0], cur[1], prev[0], prev[1], next[0], next[1]) < tol;
      if (spike || straight) {
        pts.splice(i, 1);
        i--;
        changed = true;
      }
    }
    pts = dedupe(pts, 0.03);
    if (!changed) break;
  }
  if (pts.length < 3 || Math.abs(areaUp(pts)) < 0.2) return null;
  return pts;
}

// ---------- hull and bounding rectangle ----------

export function convexHull(points: readonly P2[]): P2[] {
  const pts = points.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (pts.length <= 2) return pts;
  const cross = (o: P2, a: P2, b: P2) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lower: P2[] = [];
  for (const p of pts) {
    while (lower.length >= 2 && cross(lower[lower.length - 2] as P2, lower[lower.length - 1] as P2, p) <= 0) lower.pop();
    lower.push(p);
  }
  const upper: P2[] = [];
  for (let i = pts.length - 1; i >= 0; i--) {
    const p = pts[i] as P2;
    while (upper.length >= 2 && cross(upper[upper.length - 2] as P2, upper[upper.length - 1] as P2, p) <= 0) upper.pop();
    upper.push(p);
  }
  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

export interface Rect {
  /** Center. */
  cx: number;
  cz: number;
  /** Unit vector along the long side. */
  ux: number;
  uz: number;
  /** Unit vector along the short side: (-uz, ux). */
  vx: number;
  vz: number;
  /** Half lengths along u (long) and v (short). */
  hu: number;
  hv: number;
}

/** Bounding rectangle of the points with its long side along the unit direction (ux, uz). */
export function rectAlong(points: readonly P2[], ux: number, uz: number): Rect {
  let u0 = Infinity;
  let u1 = -Infinity;
  let v0 = Infinity;
  let v1 = -Infinity;
  for (const p of points) {
    const u = p[0] * ux + p[1] * uz;
    const v = -p[0] * uz + p[1] * ux;
    if (u < u0) u0 = u;
    if (u > u1) u1 = u;
    if (v < v0) v0 = v;
    if (v > v1) v1 = v;
  }
  const uc = (u0 + u1) / 2;
  const vc = (v0 + v1) / 2;
  return { cx: uc * ux - vc * uz, cz: uc * uz + vc * ux, ux, uz, vx: -uz, vz: ux, hu: (u1 - u0) / 2, hv: (v1 - v0) / 2 };
}

/** Minimum-area bounding rectangle. `u` is the long side. */
export function minAreaRect(points: readonly P2[]): Rect {
  const hull = convexHull(points);
  let best: Rect | null = null;
  let bestArea = Infinity;
  const n = hull.length;
  for (let i = 0; i < n; i++) {
    const a = hull[i] as P2;
    const b = hull[(i + 1) % n] as P2;
    const len = dist(a, b);
    if (len < 1e-9) continue;
    const r = rectAlong(hull, (b[0] - a[0]) / len, (b[1] - a[1]) / len);
    const area = r.hu * r.hv;
    if (area < bestArea - 1e-9) {
      bestArea = area;
      best = r;
    }
  }
  if (!best) best = rectAlong(points, 1, 0);
  if (best.hv > best.hu) best = { cx: best.cx, cz: best.cz, ux: best.vx, uz: best.vz, vx: -best.vz, vz: best.vx, hu: best.hv, hv: best.hu };
  // Canonical direction so the result does not depend on hull start: u points to +x (or +z when vertical).
  if (best.ux < -1e-9 || (Math.abs(best.ux) <= 1e-9 && best.uz < 0)) {
    best = { ...best, ux: -best.ux, uz: -best.uz, vx: -best.vx, vz: -best.vz };
  }
  return best;
}

// ---------- offsets ----------

/** Unit outward normal of edge a -> b on a ring that is counter-clockwise seen from above. */
export function edgeNormal(a: P2, b: P2): [number, number] {
  const dx = b[0] - a[0];
  const dz = b[1] - a[1];
  const l = Math.hypot(dx, dz) || 1;
  return [-dz / l, dx / l];
}

/**
 * Per-vertex miter directions m such that p + d*m lies on both neighbouring edges moved outward by d.
 * Clamped so needle corners do not shoot off; with the clamp the offset is slightly short there.
 */
export function miterDirs(ring: readonly P2[], limit = 2.5): [number, number][] {
  const n = ring.length;
  const out: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const prev = ring[(i + n - 1) % n] as P2;
    const cur = ring[i] as P2;
    const next = ring[(i + 1) % n] as P2;
    const n0 = edgeNormal(prev, cur);
    const n1 = edgeNormal(cur, next);
    const k = 1 + n0[0] * n1[0] + n0[1] * n1[1];
    let mx: number;
    let mz: number;
    if (k < 1e-6) {
      mx = n0[0];
      mz = n0[1];
    } else {
      mx = (n0[0] + n1[0]) / k;
      mz = (n0[1] + n1[1]) / k;
    }
    const len = Math.hypot(mx, mz);
    if (len > limit) {
      mx *= limit / len;
      mz *= limit / len;
    }
    out.push([mx, mz]);
  }
  return out;
}

export function offsetRing(ring: readonly P2[], d: number, dirs?: [number, number][]): P2[] {
  const m = dirs ?? miterDirs(ring);
  return ring.map((p, i) => [p[0] + (m[i] as [number, number])[0] * d, p[1] + (m[i] as [number, number])[1] * d] as P2);
}

/**
 * Turn at vertex i of a ring oriented for the solid (outer CCW-up, holes CW-up):
 * > 0 for an outside (convex) corner of the solid, < 0 for an inside corner. Value is sin of the turn.
 */
export function cornerTurn(ring: readonly P2[], i: number): number {
  const n = ring.length;
  const prev = ring[(i + n - 1) % n] as P2;
  const cur = ring[i] as P2;
  const next = ring[(i + 1) % n] as P2;
  const ax = cur[0] - prev[0];
  const az = cur[1] - prev[1];
  const bx = next[0] - cur[0];
  const bz = next[1] - cur[1];
  const la = Math.hypot(ax, az) || 1;
  const lb = Math.hypot(bx, bz) || 1;
  return -(ax * bz - az * bx) / (la * lb);
}

// ---------- triangulation ----------

/** Triangles as index triplets into [outer..., hole0..., hole1...]. Wound counter-clockwise seen from above. */
export function triangulate(poly: Poly): { points: P2[]; tris: number[] } {
  const points: P2[] = [];
  const flat: number[] = [];
  const holeIdx: number[] = [];
  for (const p of poly.outer) {
    points.push(p);
    flat.push(p[0], p[1]);
  }
  for (const h of poly.holes) {
    holeIdx.push(points.length);
    for (const p of h) {
      points.push(p);
      flat.push(p[0], p[1]);
    }
  }
  const raw = earcut(flat, holeIdx.length ? holeIdx : null, 2);
  const tris: number[] = [];
  for (let i = 0; i + 2 < raw.length; i += 3) {
    const a = raw[i] as number;
    const b = raw[i + 1] as number;
    const c = raw[i + 2] as number;
    const pa = points[a] as P2;
    const pb = points[b] as P2;
    const pc = points[c] as P2;
    // (x, z) cross > 0 is clockwise seen from above; flip those so every triangle faces +Y.
    const cr = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]);
    if (Math.abs(cr) < 1e-9) continue;
    if (cr > 0) tris.push(a, c, b);
    else tris.push(a, b, c);
  }
  return { points, tris };
}

/** Do the (non-degenerate) segments ab and cd run along the same line, in opposite directions, and overlap? */
export function oppositeOverlap(a: P2, b: P2, c: P2, d: P2, tol = 0.08): { t0: number; t1: number } | null {
  const dx = b[0] - a[0];
  const dz = b[1] - a[1];
  const len = Math.hypot(dx, dz);
  if (len < 1e-6) return null;
  const ux = dx / len;
  const uz = dz / len;
  const ex = d[0] - c[0];
  const ez = d[1] - c[1];
  const el = Math.hypot(ex, ez);
  if (el < 1e-6) return null;
  if ((ex * ux + ez * uz) / el > -0.995) return null;
  const off = (p: P2) => Math.abs(-(p[0] - a[0]) * uz + (p[1] - a[1]) * ux);
  if (off(c) > tol || off(d) > tol) return null;
  const tc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uz;
  const td = (d[0] - a[0]) * ux + (d[1] - a[1]) * uz;
  const t0 = Math.max(0, Math.min(tc, td));
  const t1 = Math.min(len, Math.max(tc, td));
  if (t1 - t0 < 0.05) return null;
  return { t0, t1 };
}
