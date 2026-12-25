/**
 * What a rider who knows campus would do: a short tour that joins every quarter and ends at the goal, worked out from
 * the lamps and walks as they are now. No stored line, so a change of the map changes the line and the times expected of it.
 */
import type { XZ } from '../../../shared/types';
import { type Field, RIDER, lampDistances } from '../field';
import { dist, nearestNode, polylineLength, reach, route, segmentClear, straighten } from '../graph';
import { TUNE, carries } from '../rules';
import { random } from '../../ride/testing';
import { RIDE } from '../../ride/tuning';

export interface Plan {
  /** Lamps aimed at, in order. */
  order: number[];
  /** The way through them, home to goal. */
  line: XZ[];
  length: number;
  /** Longest dark stretch on it, m, and lamps it leaves to be found on the way. */
  gap: number;
  missing: number;
}

/**
 * From open ground that no walk crosses (behind a garden wall, inside a hedge) to a spot that sees a walk: looked for step
 * by step like water runs, as a person looks around. Null if the place is closed all around.
 */
function wayOut(field: Field, p: XZ): { line: XZ[]; node: number } | null {
  const { collision: col, graph: g } = field;
  const STEP = 0.7;
  const thin = RIDER * 0.8;
  const about = Array.from(g.x.keys()).filter((i) => Math.hypot(g.x[i]! - p[0], g.z[i]! - p[1]) < 60);
  const from = new Map<string, string | null>([['0,0', null]]);
  const at = (k: string): XZ => {
    const [i, j] = k.split(',').map(Number);
    return [p[0] + i! * STEP, p[1] + j! * STEP];
  };
  for (const k of from.keys()) {
    const q = at(k);
    const node = about.find((i) => Math.hypot(g.x[i]! - q[0], g.z[i]! - q[1]) < 9 && segmentClear(col, q, [g.x[i]!, g.z[i]!], thin));
    if (node !== undefined) {
      const line: XZ[] = [];
      for (let c: string | null = k; c; c = from.get(c) ?? null) line.unshift(at(c));
      return { line, node };
    }
    const [i, j] = k.split(',').map(Number);
    for (const [u, v] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
      const n = `${i! + u},${j! + v}`;
      if (!from.has(n) && Math.hypot(i! + u, j! + v) * STEP < 50 && segmentClear(col, q, at(n), thin)) from.set(n, k);
    }
  }
  return null;
}

/** A ridable way between two points: straight where there is room, along the walks where there isn't. */
export function way(field: Field, a: XZ, b: XZ, room = RIDER, cost?: (node: number) => number): XZ[] {
  const { collision: col, graph: g } = field;
  if (dist(a, b) < 45 && segmentClear(col, a, b, room)) return [a, b];
  const near = (p: XZ): { line: XZ[]; node: number } => {
    const node = nearestNode(g, p[0], p[1], (i, d) => d < 50 && segmentClear(col, p, [g.x[i]!, g.z[i]!], RIDER * 0.85));
    return node >= 0 ? { line: [p], node } : (wayOut(field, p) ?? { line: [p], node: nearestNode(g, p[0], p[1]) });
  };
  const [on, off] = [near(a), near(b)];
  return straighten(col, [...on.line, ...(route(g, on.node, off.node, cost) ?? []), ...off.line.reverse()], room);
}

/** Lamp to lamp in hops a light survives: what the row of lanterns ahead looks like to somebody riding it. */
export class LampWays {
  readonly d: Float64Array[];
  private readonly trees = new Map<number, { dist: Float64Array; prev: Int32Array }>();

  constructor(
    private readonly field: Field,
    /** Longest hop, pass to pass, m. */
    readonly most: number,
  ) {
    this.d = lampDistances(field);
  }
  /** Shortest ways over lamps from one lamp to all others. */
  from(a: number): { dist: Float64Array; prev: Int32Array } {
    let t = this.trees.get(a);
    if (t) return t;
    const n = this.field.lamps.length;
    t = { dist: new Float64Array(n).fill(Infinity), prev: new Int32Array(n).fill(-1) };
    const open = new Set(this.field.lamps.keys());
    t.dist[a] = 0;
    while (open.size) {
      let u = -1;
      for (const i of open) if (u < 0 || t.dist[i]! < t.dist[u]!) u = i;
      open.delete(u);
      if (t.dist[u] === Infinity) break;
      for (const v of open) {
        const w = this.d[u]![v]!;
        if (w <= this.most && t.dist[u]! + w < t.dist[v]!) {
          t.dist[v] = t.dist[u]! + w;
          t.prev[v] = u;
        }
      }
    }
    this.trees.set(a, t);
    return t;
  }
  /** The lamps on the way from a to b, both included. */
  between(a: number, b: number): number[] {
    const { prev } = this.from(a);
    const out: number[] = [];
    for (let i = b; i >= 0; i = prev[i]!) out.push(i);
    return out.reverse();
  }
}

/** Lamps a rider lights on this line, the stretches of it inside a lamp's reach, and the longest one outside, m. */
export function lights(field: Field, line: XZ[]): { got: Set<number>; gap: number; spans: [number, number][] } {
  const got = new Set<number>();
  const spans: [number, number][] = [];
  field.lamps.forEach((l, i) => {
    let along = 0;
    for (let k = 1; k < line.length; k++) {
      const [a, b] = [line[k - 1]!, line[k]!];
      const len2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 || 1e-9;
      const t = Math.max(0, Math.min(1, ((l.x - a[0]) * (b[0] - a[0]) + (l.z - a[1]) * (b[1] - a[1])) / len2));
      const len = Math.sqrt(len2);
      const d = Math.hypot(a[0] + (b[0] - a[0]) * t - l.x, a[1] + (b[1] - a[1]) * t - l.z);
      const most = TUNE.reach - 0.8;
      if (d < most) {
        got.add(i);
        const half = Math.sqrt(most * most - d * d);
        spans.push([along + t * len - half, along + t * len + half]);
      }
      along += len;
    }
  });
  let gap = 0;
  let to = 0;
  for (const [a, b] of spans.sort((p, q) => p[0] - q[0])) {
    gap = Math.max(gap, a - to);
    to = Math.max(to, b);
  }
  return { got, gap: Math.max(gap, polylineLength(line) - to), spans };
}

export function planLine(field: Field, tries = 300): Plan {
  // Longer than this between two lamps is no way for somebody who knows the place.
  const safe = carries(0.8, RIDE.cruise.to);
  const lampWays = new LampWays(field, safe + 6);
  const D = lampWays.d;
  const { quarters, quartersOf, home } = field;
  const goal = field.goal.door;
  const goalNode = nearestNode(field.graph, goal[0], goal[1]);
  const home2 = reach(field.graph, goalNode).dist;
  const last = field.lamps.map((l) => home2[l.node]!);
  const ways = new Map<number, { line: XZ[]; on: Set<number>; gap: number }>();
  const trees: { prev: Int32Array }[] = [];
  const N = field.lamps.length + 1;
  const leg = (a: number, b: number) => {
    const k = a * N + b + 1;
    let w = ways.get(k);
    if (!w) {
      const to = b < 0 ? goal : field.lamps[b]!.pass;
      const from = field.lamps[a]!.pass;
      let line: XZ[] = [from, to];
      if (dist(from, to) > 45 || !segmentClear(field.collision, from, to, RIDER)) {
        const { prev } = trees[a] ?? (trees[a] = reach(field.graph, field.lamps[a]!.node));
        const back: XZ[] = [];
        for (let i = b < 0 ? goalNode : field.lamps[b]!.node; i >= 0; i = prev[i]!) back.push([field.graph.x[i]!, field.graph.z[i]!]);
        line = straighten(field.collision, [from, ...back.reverse(), to], RIDER);
      }
      let { got, gap } = lights(field, line);
      if (gap > safe && b >= 0) {
        // Too dark a way: along the lamps instead.
        const stops = lampWays.between(a, b);
        if (stops[0] === a) {
          line = stops.slice(1).reduce<XZ[]>((l, i) => [...l, ...way(field, l[l.length - 1]!, field.lamps[i]!.pass).slice(1)], [from]);
          ({ got, gap } = lights(field, line));
        }
      }
      ways.set(k, (w = { line, on: got, gap }));
    }
    return w;
  };
  const d = (a: number, b: number) => (b < 0 ? last[a]! : D[a]![b]!);
  /** Lamps lit per quarter, those passed on the way included. */
  const missing = (order: number[]) => {
    const got = new Set<number>([home]);
    let at = home;
    for (const b of [...order, -1]) {
      for (const i of leg(at, b).on) got.add(i);
      at = b;
    }
    const n = quarters.map(() => 0);
    for (const i of got) for (const q of quartersOf[i]!) n[q]!++;
    return quarters.reduce((m, q, i) => m + Math.max(0, q.need - n[i]!), 0);
  };
  /** Length, plus what turns cost: turning back on the spot loses about as much as 35 m. */
  const cost = (order: number[]) => {
    let s = 0;
    let at = home;
    let was: XZ | null = null;
    for (const b of [...order, -1]) {
      const { line } = leg(at, b);
      for (let i = 1; i < line.length; i++) {
        const e: XZ = [line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]];
        const len = Math.hypot(e[0], e[1]);
        if (len < 0.5) continue;
        s += len;
        if (was) s += 35 * (Math.acos(Math.max(-1, Math.min(1, (was[0] * e[0] + was[1] * e[1]) / (len * Math.hypot(was[0], was[1]))))) / Math.PI) ** 2;
        was = e;
      }
      at = b;
    }
    return s;
  };

  // Start: round the quarters lamp by lamp, always the cheapest one to add.
  let order: number[] = [];
  while (missing(order) > 0) {
    const got = new Set([home, ...order]);
    let best = { i: -1, at: 0, c: Infinity };
    const n = quarters.map((q) => q.need - q.lamps.filter((l) => got.has(l)).length);
    for (let i = 0; i < field.lamps.length; i++) {
      if (got.has(i)) continue;
      const helps = quartersOf[i]!.filter((q) => n[q]! > 0).length;
      if (!helps) continue;
      for (let k = 0; k <= order.length; k++) {
        const a = k ? order[k - 1]! : home;
        const b = k < order.length ? order[k]! : -1;
        const c = (d(a, i) + d(i, b) - d(a, b) + 3) / helps;
        if (c < best.c) best = { i, at: k, c };
      }
    }
    if (best.i < 0) break;
    order.splice(best.at, 0, best.i);
  }
  // Then small changes, kept when the line gets shorter and still joins everything. Turns cost time, so fewer aims win ties.
  const rnd = random(5);
  const pick = (n: number) => Math.floor(rnd() * n);
  const dark = (o: number[]) => [...o, -1].reduce((s, b, k) => s + Math.max(0, leg(k ? o[k - 1]! : home, b).gap - safe), 0);
  const value = (o: number[]) => cost(o) + o.length * 2 + missing(o) * 700 + dark(o) * 20;
  let now = value(order);
  for (let k = 0; k < tries * 10; k++) {
    const next = [...order];
    const m = rnd();
    if (m < 0.45) next.splice(pick(next.length), 1 + pick(3));
    else if (m < 0.7) {
      const a = pick(next.length);
      const b = Math.min(next.length, a + 2 + pick(12));
      next.splice(a, b - a, ...next.slice(a, b).reverse());
    } else if (m < 0.9) {
      const part = next.splice(pick(next.length), 1 + pick(8));
      if (rnd() < 0.5) part.reverse();
      next.splice(pick(next.length + 1), 0, ...part);
    } else {
      const j = next[pick(next.length)] ?? home;
      const close = field.lamps.map((_, i) => i).filter((i) => i !== home && !next.includes(i) && D[j]![i]! < 45);
      if (!close.length) continue;
      next.splice(next.indexOf(j) + pick(2), 0, close[pick(close.length)]!);
    }
    const v = value(next);
    if (v < now) {
      now = v;
      order = next;
    }
  }
  const line: XZ[] = [field.lamps[home]!.pass];
  let at = home;
  for (const b of [...order, -1]) {
    line.push(...leg(at, b).line.slice(1));
    at = b;
  }
  return { order, line, length: polylineLength(line), gap: lights(field, line).gap, missing: missing(order) };
}
