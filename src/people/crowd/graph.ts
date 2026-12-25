/** The walkways as a graph that people find their way on. Data: public/data/nav/walk.json. No three.js. */
import type { WorldQuery } from '../../../shared/types';

export interface WalkFile {
  nodes: { id: string; x: number; z: number; door?: string }[];
  edges: { id: string; a: string; b: string; kind: string; points: [number, number][]; width: number; junction?: string }[];
}

export interface Edge {
  id: string;
  a: number;
  b: number;
  kind: string;
  width: number;
  /** x, z pairs, and how far along each of them is. */
  points: Float64Array;
  at: Float64Array;
  length: number;
  /** Free to walk on, meters to the right of the middle line (seen from a to b). Narrower than the walkway where something stands on it. */
  lo: number;
  hi: number;
  /** Something is in the way over the whole width. */
  shut: boolean;
  junction: string | null;
  /** Phase of the junction's signal in which people cross here, or -1. */
  phase: number;
}

const BODY = 0.3;

export class WalkGraph {
  readonly edges: Edge[] = [];
  readonly index = new Map<string, number>();
  readonly x: Float64Array;
  readonly z: Float64Array;
  /** Edges at each node. */
  readonly out: number[][];
  readonly isDoor: Uint8Array;

  constructor(file: WalkFile) {
    const n = file.nodes.length;
    this.x = new Float64Array(n);
    this.z = new Float64Array(n);
    this.isDoor = new Uint8Array(n);
    this.out = Array.from({ length: n }, () => []);
    file.nodes.forEach((p, i) => {
      this.index.set(p.id, i);
      this.x[i] = p.x;
      this.z[i] = p.z;
      this.isDoor[i] = p.door ? 1 : 0;
    });
    for (const e of file.edges) {
      const a = this.index.get(e.a), b = this.index.get(e.b);
      if (a === undefined || b === undefined || e.points.length < 2) continue;
      const points = Float64Array.from(e.points.flat());
      const at = new Float64Array(e.points.length);
      for (let i = 1; i < at.length; i++) at[i] = at[i - 1]! + Math.hypot(points[i * 2]! - points[i * 2 - 2]!, points[i * 2 + 1]! - points[i * 2 - 1]!);
      const length = at[at.length - 1]!;
      if (length < 0.05) continue;
      const half = Math.max(0, Math.min(2.2, (e.width || 1.8) / 2 - BODY));
      this.out[a]!.push(this.edges.length);
      this.out[b]!.push(this.edges.length);
      this.edges.push({ id: e.id, a, b, kind: e.kind, width: e.width, points, at, length, lo: -half, hi: half, shut: false, junction: e.junction ?? null, phase: -1 });
    }
  }

  /** Point `s` meters along an edge, moved `off` to the right of a-to-b. out: x, z, then the direction a-to-b. */
  place(e: Edge, s: number, off: number, out: Float64Array): void {
    const { at, points } = e;
    let i = 1;
    while (i < at.length - 1 && at[i]! < s) i++;
    const from = at[i - 1]!, long = at[i]! - from || 1;
    const t = Math.max(0, Math.min(1, (s - from) / long));
    const x0 = points[i * 2 - 2]!, z0 = points[i * 2 - 1]!, x1 = points[i * 2]!, z1 = points[i * 2 + 1]!;
    const dx = (x1 - x0) / long, dz = (z1 - z0) / long;
    out[0] = x0 + (x1 - x0) * t - dz * off;
    out[1] = z0 + (z1 - z0) * t + dx * off;
    out[2] = dx;
    out[3] = dz;
  }

  /** Find out where on an edge a person fits between walls, trees, hedges and furniture. */
  measure(e: Edge, query: WorldQuery, groundAt: (x: number, z: number) => number): void {
    const half = e.hi;
    const steps = Math.max(1, Math.round(half / 0.3));
    const lanes = steps * 2 + 1;
    const free = new Uint8Array(lanes).fill(1);
    const p = new Float64Array(4);
    // At a door the wall itself is near: the last meter is the door's business.
    const from = this.isDoor[e.a] ? 1.2 : 0.2, to = e.length - (this.isDoor[e.b] ? 1.2 : 0.2);
    const m = { x: 0, y: 0, z: 0, radius: BODY, height: 1.75, stepUp: 0.4 };
    for (let s = from; s <= to; s += 0.7)
      for (let k = 0; k < lanes; k++) {
        if (!free[k]) continue;
        this.place(e, s, ((k - steps) / steps) * half, p);
        m.x = p[0]!;
        m.z = p[1]!;
        m.y = groundAt(m.x, m.z) + 0.05;
        m.y = Math.max(m.y, query.floorAt(m)) + 0.02;
        if (!query.isFree(m)) free[k] = 0;
      }
    // The widest free strip.
    let best = 0, at = -1;
    for (let k = 0, run = 0; k < lanes; k++) {
      run = free[k] ? run + 1 : 0;
      if (run > best) [best, at] = [run, k];
    }
    if (best === 0) {
      e.shut = true;
      e.lo = e.hi = 0;
      return;
    }
    e.hi = ((at - steps) / steps) * half;
    e.lo = ((at - best + 1 - steps) / steps) * half;
  }

  private cost(e: Edge): number {
    const k = e.kind === 'crossing' ? 1.4 : e.kind === 'sidewalk' ? 1.15 : e.kind === 'steps' ? 1.2 : 1;
    return e.shut ? e.length * 30 + 400 : e.length * k + (e.kind === 'crossing' ? 12 : 0);
  }

  /** For every node the edge to take toward `to`, or -1. */
  routes(to: number): Int16Array {
    const n = this.x.length;
    const far = new Float64Array(n).fill(Infinity);
    const next = new Int16Array(n).fill(-1);
    const heap: [number, number][] = [[0, to]];
    far[to] = 0;
    while (heap.length) {
      const [d, u] = heap[0]!;
      const last = heap.pop()!;
      if (heap.length) {
        let i = 0;
        for (;;) {
          let c = i * 2 + 1;
          if (c >= heap.length) break;
          if (c + 1 < heap.length && heap[c + 1]![0] < heap[c]![0]) c++;
          if (heap[c]![0] >= last[0]) break;
          heap[i] = heap[c]!;
          i = c;
        }
        heap[i] = last;
      }
      if (d > far[u]!) continue;
      // Nobody takes a short cut through somebody else's door.
      if (u !== to && this.isDoor[u]) continue;
      for (const k of this.out[u]!) {
        const e = this.edges[k]!;
        const v = e.a === u ? e.b : e.a;
        const nd = d + this.cost(e);
        if (nd >= far[v]!) continue;
        far[v] = nd;
        next[v] = k;
        let i = heap.length;
        heap.push([nd, v]);
        while (i > 0) {
          const up = (i - 1) >> 1;
          if (heap[up]![0] <= nd) break;
          heap[i] = heap[up]!;
          i = up;
        }
        heap[i] = [nd, v];
      }
    }
    return next;
  }
}
