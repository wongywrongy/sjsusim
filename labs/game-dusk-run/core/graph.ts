/**
 * The real footpath network as a graph: every walkable way in paths.json, cut where a rider would not fit.
 * Pure TypeScript. Used to lay lamps along real paths and to route the test bots.
 */
import type { PathFeature, XZ } from '../../../shared/types';
import type { CollisionWorld } from '../../../src/player/collision';

const WALKABLE = new Set(['footway', 'pedestrian', 'cycleway', 'path', 'service', 'living_street', 'residential', 'tertiary']);

export interface PathGraph {
  x: number[];
  z: number[];
  /** Per node: neighbour indices and lengths. */
  next: { to: number; len: number }[][];
}

/** Room for a circle of radius r all along a straight segment. */
export function segmentClear(col: CollisionWorld, a: XZ, b: XZ, r: number): boolean {
  const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.75));
  for (let k = 0; k <= n; k++) if (!col.isFree(a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n, r)) return false;
  return true;
}

export function buildGraph(paths: PathFeature[], col: CollisionWorld, box: { minX: number; maxX: number; minZ: number; maxZ: number }, radius = 0.7): PathGraph {
  const g: PathGraph = { x: [], z: [], next: [] };
  const index = new Map<string, number>();
  const node = (p: XZ): number => {
    const k = `${p[0]},${p[1]}`;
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
  const inside = (p: XZ) => p[0] >= box.minX && p[0] <= box.maxX && p[1] >= box.minZ && p[1] <= box.maxZ;
  for (const p of paths) {
    if (!WALKABLE.has(p.kind) || p.tags.indoor === 'yes' || (p.tags.level && p.tags.level !== '0') || p.tags.tunnel) continue;
    for (let i = 1; i < p.points.length; i++) {
      const a = p.points[i - 1]!;
      const b = p.points[i]!;
      if (!inside(a) || !inside(b) || !segmentClear(col, a, b, radius)) continue;
      const u = node(a);
      const v = node(b);
      if (u === v) continue;
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      g.next[u]!.push({ to: v, len });
      g.next[v]!.push({ to: u, len });
    }
  }
  return keepBiggest(g);
}

/** Drop the odd islands (a ring round a fountain, a courtyard) so any two nodes left are connected. */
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

export function nearestNode(g: PathGraph, x: number, z: number): number {
  let best = -1;
  let bestD = Infinity;
  for (let i = 0; i < g.x.length; i++) {
    if (g.next[i]!.length === 0) continue;
    const d = (g.x[i]! - x) ** 2 + (g.z[i]! - z) ** 2;
    if (d < bestD) {
      bestD = d;
      best = i;
    }
  }
  return best;
}

/** Shortest route over the graph as node indices, or null. `cost` can make some nodes dearer. */
export function route(g: PathGraph, from: number, to: number, cost?: (node: number) => number): number[] | null {
  const dist = new Map<number, number>([[from, 0]]);
  const prev = new Map<number, number>();
  const done = new Set<number>();
  const h = (i: number) => Math.hypot(g.x[i]! - g.x[to]!, g.z[i]! - g.z[to]!);
  // Small graph: a binary heap keeps this quick enough to call every bot decision.
  const heap: [number, number][] = [[h(from), from]];
  const up = (i: number) => {
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (heap[p]![0] <= heap[i]![0]) break;
      [heap[p], heap[i]] = [heap[i]!, heap[p]!];
      i = p;
    }
  };
  const down = (i: number) => {
    for (;;) {
      const l = 2 * i + 1;
      if (l >= heap.length) break;
      const c = l + 1 < heap.length && heap[l + 1]![0] < heap[l]![0] ? l + 1 : l;
      if (heap[i]![0] <= heap[c]![0]) break;
      [heap[c], heap[i]] = [heap[i]!, heap[c]!];
      i = c;
    }
  };
  while (heap.length) {
    const top = heap[0]!;
    const last = heap.pop()!;
    if (heap.length) {
      heap[0] = last;
      down(0);
    }
    const u = top[1];
    if (done.has(u)) continue;
    if (u === to) {
      const out = [to];
      let c = to;
      while (c !== from) out.push((c = prev.get(c)!));
      return out.reverse();
    }
    done.add(u);
    for (const e of g.next[u]!) {
      if (done.has(e.to)) continue;
      const d = dist.get(u)! + e.len * (cost ? cost(e.to) : 1);
      if (d < (dist.get(e.to) ?? Infinity)) {
        dist.set(e.to, d);
        prev.set(e.to, u);
        heap.push([d + h(e.to), e.to]);
        up(heap.length - 1);
      }
    }
  }
  return null;
}

/** The polyline through a list of approximate points, following real paths between them. */
export function trace(g: PathGraph, via: XZ[]): XZ[] {
  const out: XZ[] = [];
  let at = nearestNode(g, via[0]![0], via[0]![1]);
  out.push([g.x[at]!, g.z[at]!]);
  for (let i = 1; i < via.length; i++) {
    const to = nearestNode(g, via[i]![0], via[i]![1]);
    const r = route(g, at, to);
    if (!r) throw new Error(`no footpath from (${g.x[at]}, ${g.z[at]}) to (${g.x[to]}, ${g.z[to]})`);
    for (let k = 1; k < r.length; k++) out.push([g.x[r[k]!]!, g.z[r[k]!]!]);
    at = to;
  }
  return out;
}

export function polylineLength(p: XZ[]): number {
  let l = 0;
  for (let i = 1; i < p.length; i++) l += Math.hypot(p[i]![0] - p[i - 1]![0], p[i]![1] - p[i - 1]![1]);
  return l;
}

/** Cut the corners off a routed polyline wherever there is room, so it has no spikes. First and last points stay. */
export function straighten(col: CollisionWorld, p: XZ[], r: number, reach = 90): XZ[] {
  if (p.length < 3) return p;
  const out: XZ[] = [p[0]!];
  let i = 0;
  while (i < p.length - 1) {
    let next = i + 1;
    for (let j = p.length - 1; j > i + 1; j--) {
      if (Math.hypot(p[j]![0] - p[i]![0], p[j]![1] - p[i]![1]) < reach && segmentClear(col, p[i]!, p[j]!, r)) {
        next = j;
        break;
      }
    }
    out.push(p[next]!);
    i = next;
  }
  return out;
}
