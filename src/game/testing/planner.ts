/**
 * What a rider who knows campus would do: a short tour that joins every quarter and ends at the goal, worked out from
 * the lamps and walks as they are now. No stored line, so a change of the map changes the line and the times expected of it.
 */
import type { XZ } from '../../../shared/types';
import { type Field, RIDER, lampDistances } from '../field';
import { dist, nearestNode, polylineLength, route, segmentClear, straighten } from '../graph';
import { TUNE } from '../rules';
import { random } from '../../ride/testing';

export interface Plan {
  /** Lamps aimed at, in order. */
  order: number[];
  /** The way through them, home to goal. */
  line: XZ[];
  length: number;
}

/** A ridable way between two points: straight where there is room, along the walks where there isn't. */
export function way(field: Field, a: XZ, b: XZ, room = RIDER, cost?: (node: number) => number): XZ[] {
  const { collision: col, graph: g } = field;
  if (dist(a, b) < 45 && segmentClear(col, a, b, room)) return [a, b];
  const near = (p: XZ) => {
    const n = nearestNode(g, p[0], p[1], (i, d) => d < 50 && segmentClear(col, p, [g.x[i]!, g.z[i]!], RIDER * 0.85));
    return n >= 0 ? n : nearestNode(g, p[0], p[1]);
  };
  const r = route(g, near(a), near(b), cost) ?? [];
  return straighten(col, [a, ...r, b], room);
}

/** Lamps a rider lights on this line. */
function lights(field: Field, line: XZ[]): Set<number> {
  const got = new Set([field.home]);
  field.lamps.forEach((l, i) => {
    for (let k = 1; k < line.length && !got.has(i); k++) {
      const [a, b] = [line[k - 1]!, line[k]!];
      const len2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 || 1e-9;
      const t = Math.max(0, Math.min(1, ((l.x - a[0]) * (b[0] - a[0]) + (l.z - a[1]) * (b[1] - a[1])) / len2));
      if (Math.hypot(a[0] + (b[0] - a[0]) * t - l.x, a[1] + (b[1] - a[1]) * t - l.z) < TUNE.reach - 0.8) got.add(i);
    }
  });
  return got;
}

export function planLine(field: Field, tries = 400): Plan {
  const D = lampDistances(field);
  const { quarters, quartersOf, home } = field;
  const goal = field.goal.door;
  const goalNode = nearestNode(field.graph, goal[0], goal[1]);
  const last = field.lamps.map((l) => {
    const r = route(field.graph, l.node, goalNode);
    return r ? polylineLength(r) : Infinity;
  });
  const ways = new Map<number, { line: XZ[]; on: Set<number> }>();
  const N = field.lamps.length + 1;
  const leg = (a: number, b: number) => {
    const k = a * N + b + 1;
    let w = ways.get(k);
    if (!w) {
      const line = way(field, field.lamps[a]!.pass, b < 0 ? goal : field.lamps[b]!.pass);
      ways.set(k, (w = { line, on: lights(field, line) }));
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
  const cost = (order: number[]) => {
    let s = 0;
    let at = home;
    for (const b of [...order, -1]) {
      s += leg(at, b).line.length > 1 ? polylineLength(leg(at, b).line) : d(at, b);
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
  const value = (o: number[]) => cost(o) + o.length * 2 + missing(o) * 60;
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
  return { order, line, length: polylineLength(line) };
}
