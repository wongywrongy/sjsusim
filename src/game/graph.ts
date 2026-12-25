/**
 * The walkways of public/data/nav/walk.json as a graph for wheels: no stairs, nothing too narrow to ride through.
 * Pure TypeScript. The game uses it to know which lamps can be reached, the test riders to find their way.
 */
import type { WalkGraph, XZ } from '../../shared/types';
import type { CollisionWorld } from '../player/collision';

export interface PathGraph {
  x: number[];
  z: number[];
  /** Per node: neighbours and lengths. */
  next: { to: number; len: number }[][];
}

export const dist = (a: XZ, b: XZ): number => Math.hypot(b[0] - a[0], b[1] - a[1]);

/** Room for a circle of radius r all along a straight segment. */
export function segmentClear(col: CollisionWorld, a: XZ, b: XZ, r: number): boolean {
  const n = Math.max(1, Math.ceil(dist(a, b) / 0.6));
  for (let k = 0; k <= n; k++) if (!col.isFree(a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n, r)) return false;
  return true;
}

/** `radius`: half the width a rider needs. Where a walk is blocked the line steps aside by up to 2 m, as people do. */
export function buildGraph(walk: WalkGraph, col: CollisionWorld, radius: number): PathGraph {
  const g: PathGraph = { x: [], z: [], next: [] };
  const index = new Map<string, number>();
  const node = (p: XZ): number => {
    const k = `${p[0].toFixed(2)},${p[1].toFixed(2)}`;
    let i = index.get(k);
    if (i === undefined) {
      i = g.x.length;
      index.set(k, i);
      g.x.push(p[0]);
      g.z.push(p[1]);
      g.next.push([]);
    }
    return i;
  };
  const link = (a: XZ, b: XZ) => {
    const u = node(a);
    const v = node(b);
    if (u === v) return;
    g.next[u]!.push({ to: v, len: dist(a, b) });
    g.next[v]!.push({ to: u, len: dist(a, b) });
  };
  /** The nearest free spot straight across the line. */
  const aside = (p: XZ, nx: number, nz: number): XZ | null => {
    for (const o of [0, 0.4, -0.4, 0.8, -0.8, 1.2, -1.2, 1.6, -1.6, 2, -2]) if (col.isFree(p[0] + nx * o, p[1] + nz * o, radius)) return [p[0] + nx * o, p[1] + nz * o];
    return null;
  };
  for (const e of walk.edges) {
    if (e.kind === 'steps') continue;
    for (let i = 1; i < e.points.length; i++) {
      const a = e.points[i - 1]!;
      const b = e.points[i]!;
      const len = dist(a, b);
      if (len < 1e-6) continue;
      if (segmentClear(col, a, b, radius)) {
        link(a, b);
        continue;
      }
      // Something stands on it: follow it in short pieces round whatever it is.
      const n = Math.max(1, Math.ceil(len / 1.5));
      const [nx, nz] = [-(b[1] - a[1]) / len, (b[0] - a[0]) / len];
      let last: XZ | null = null;
      for (let k = 0; k <= n; k++) {
        const on: XZ = [a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n];
        const p = aside(on, nx, nz);
        // The ends keep their place in the graph even if the rider passes beside them.
        const at: XZ | null = p && (k === 0 || k === n) ? on : p;
        if (last && at && p && segmentClear(col, last, p, radius * 0.9)) link(last, at);
        last = at;
      }
    }
  }
  return keepBiggest(g);
}

/** Drop the islands, so that any two nodes left are connected. */
function keepBiggest(g: PathGraph): PathGraph {
  const seen = new Int32Array(g.x.length).fill(-1);
  let best: number[] = [];
  for (let i = 0; i < g.x.length; i++) {
    if (seen[i]! >= 0) continue;
    const part = [i];
    seen[i] = i;
    for (let k = 0; k < part.length; k++)
      for (const e of g.next[part[k]!]!)
        if (seen[e.to]! < 0) {
          seen[e.to] = i;
          part.push(e.to);
        }
    if (part.length > best.length) best = part;
  }
  best.sort((a, b) => a - b);
  const to = new Map(best.map((n, i) => [n, i]));
  return { x: best.map((n) => g.x[n]!), z: best.map((n) => g.z[n]!), next: best.map((n) => g.next[n]!.map((e) => ({ to: to.get(e.to)!, len: e.len }))) };
}

export function nearestNode(g: PathGraph, x: number, z: number, ok?: (i: number, d: number) => boolean): number {
  let best = -1;
  let bestD = Infinity;
  for (let i = 0; i < g.x.length; i++) {
    const d = Math.hypot(g.x[i]! - x, g.z[i]! - z);
    if (d < bestD && (!ok || ok(i, d))) {
      bestD = d;
      best = i;
    }
  }
  return best;
}

/** The nearest point on any walkway within `range` for which `ok` holds. */
export function nearestOnPath(g: PathGraph, x: number, z: number, range: number, ok: (p: XZ) => boolean): XZ | null {
  let best: XZ | null = null;
  let bestD = range;
  for (let u = 0; u < g.x.length; u++) {
    for (const e of g.next[u]!) {
      if (e.to < u) continue;
      const [ax, az, bx, bz] = [g.x[u]!, g.z[u]!, g.x[e.to]!, g.z[e.to]!];
      if (Math.min(ax, bx) > x + bestD || Math.max(ax, bx) < x - bestD || Math.min(az, bz) > z + bestD || Math.max(az, bz) < z - bestD) continue;
      const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / (e.len * e.len || 1)));
      const p: XZ = [ax + (bx - ax) * t, az + (bz - az) * t];
      const d = Math.hypot(p[0] - x, p[1] - z);
      if (d < bestD && ok(p)) {
        bestD = d;
        best = p;
      }
    }
  }
  return best;
}

/** Distances from one node to all (or up to `limit` meters, or until `until` is reached), and the way back. */
export function reach(g: PathGraph, from: number, cost?: (node: number) => number, until = -1, limit = Infinity): { dist: Float64Array; prev: Int32Array } {
  const d = new Float64Array(g.x.length).fill(Infinity);
  const prev = new Int32Array(g.x.length).fill(-1);
  const heap: [number, number][] = [[0, from]];
  d[from] = 0;
  while (heap.length) {
    const top = heap[0]!;
    const last = heap.pop()!;
    if (heap.length) {
      heap[0] = last;
      for (let i = 0; ; ) {
        const l = 2 * i + 1;
        if (l >= heap.length) break;
        const c = l + 1 < heap.length && heap[l + 1]![0] < heap[l]![0] ? l + 1 : l;
        if (heap[i]![0] <= heap[c]![0]) break;
        [heap[c], heap[i]] = [heap[i]!, heap[c]!];
        i = c;
      }
    }
    const [du, u] = top;
    if (du > d[u]!) continue;
    if (u === until || du > limit) break;
    for (const e of g.next[u]!) {
      const v = du + e.len * (cost ? cost(e.to) : 1);
      if (v >= d[e.to]!) continue;
      d[e.to] = v;
      prev[e.to] = u;
      heap.push([v, e.to]);
      for (let i = heap.length - 1; i > 0; ) {
        const p = (i - 1) >> 1;
        if (heap[p]![0] <= heap[i]![0]) break;
        [heap[p], heap[i]] = [heap[i]!, heap[p]!];
        i = p;
      }
    }
  }
  return { dist: d, prev };
}

/** Shortest way over the graph as points, or null. */
export function route(g: PathGraph, from: number, to: number, cost?: (node: number) => number): XZ[] | null {
  const { dist: d, prev } = reach(g, from, cost, to);
  if (d[to] === Infinity) return null;
  const out: XZ[] = [];
  for (let i = to; i >= 0; i = prev[i]!) out.push([g.x[i]!, g.z[i]!]);
  return out.reverse();
}

export function polylineLength(p: XZ[]): number {
  let l = 0;
  for (let i = 1; i < p.length; i++) l += dist(p[i - 1]!, p[i]!);
  return l;
}

/** Cut the corners off a polyline wherever there is room, so it has no spikes. First and last points stay. */
export function straighten(col: CollisionWorld, p: XZ[], r: number, far = 60): XZ[] {
  if (p.length < 3) return p;
  const out: XZ[] = [p[0]!];
  let i = 0;
  while (i < p.length - 1) {
    let next = i + 1;
    for (let j = Math.min(p.length - 1, i + 40); j > i + 1; j--) {
      if (dist(p[j]!, p[i]!) < far && segmentClear(col, p[i]!, p[j]!, r)) {
        next = j;
        break;
      }
    }
    out.push(p[next]!);
    i = next;
  }
  return out;
}
