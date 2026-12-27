/** Ways outside for people of a Life: from a door elsewhere on campus along the walkways to a door of their building. */
import type { WorldQuery } from '../../../shared/types';
import type { Edge, WalkFile, WalkGraph } from '../crowd/graph';
import type { Trails } from './life';
import type { Outdoors, Outside } from './scene';

/** A walkway and which way along it, from `from` metres on. */
interface Leg {
  edge: number;
  dir: 1 | -1;
  from: number;
}

/** Metres between somebody who stands in a scene and the middle of whoever walks by. */
export const CLEAR = 0.6;

/** Metres of walkway before and after such a place in which people move over. */
const BESIDE = 2;

/** Cuts walkways beside these places, so that keepClear makes only that stretch narrower. New file, same way everywhere. */
export function cutNear(file: WalkFile, spots: readonly (readonly [number, number])[], r = CLEAR): WalkFile {
  const nodes = [...file.nodes], edges: WalkFile['edges'] = [];
  for (const e of file.edges) {
    const at = [0];
    for (let i = 1; i < e.points.length; i++) at.push(at[i - 1]! + Math.hypot(e.points[i]![0] - e.points[i - 1]![0], e.points[i]![1] - e.points[i - 1]![1]));
    const long = at[at.length - 1]!;
    const parts: [number, number][] = [];
    if (e.kind === 'path' || e.kind === 'open')
      for (const [x, z] of spots)
        for (let i = 1; i < at.length; i++) {
          const [ax, az] = e.points[i - 1]!, [bx, bz] = e.points[i]!, l = at[i]! - at[i - 1]!;
          if (l < 1e-6) continue;
          const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / (l * l)));
          if (Math.hypot(ax + (bx - ax) * t - x, az + (bz - az) * t - z) > (e.width || 1.8) / 2 + r) continue;
          parts.push([at[i - 1]! + l * t - r - BESIDE, at[i - 1]! + l * t + r + BESIDE]);
        }
    // Ends of the stretches, none closer to another or to the end of the walkway than a few steps.
    const cuts: number[] = [];
    let end = -Infinity;
    for (const [a, b] of parts.sort((p, q) => p[0] - q[0])) {
      if (a - end > 2) cuts.push(end, a);
      end = Math.max(end, b);
    }
    cuts.push(end);
    const good = cuts.filter((s) => s > 1.5 && s < long - 1.5);
    if (!good.length) {
      edges.push(e);
      continue;
    }
    const point = (s: number): [number, number] => {
      let i = 1;
      while (i < at.length - 1 && at[i]! < s) i++;
      const t = (s - at[i - 1]!) / (at[i]! - at[i - 1]! || 1), [a, b] = [e.points[i - 1]!, e.points[i]!];
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    };
    const stops = [0, ...good, long];
    let from = e.a;
    for (let k = 1; k < stops.length; k++) {
      const [s0, s1] = [stops[k - 1]!, stops[k]!], last = k === stops.length - 1;
      const to = last ? e.b : `${e.id}/${k}`;
      const p1 = point(s1);
      if (!last) nodes.push({ id: to, x: p1[0], z: p1[1] });
      edges.push({ ...e, id: `${e.id}/${k}`, a: from, b: to, points: [point(s0), ...e.points.filter((_, i) => at[i]! > s0 + 1e-6 && at[i]! < s1 - 1e-6), p1] });
      from = to;
    }
  }
  return { nodes, edges };
}

/** Lanes stop short of these places, over the whole length of a walkway: who walks there never goes through who stands there. */
export function keepClear(graph: WalkGraph, spots: readonly (readonly [number, number])[], r = CLEAR): number {
  const p = new Float64Array(4);
  let changed = 0;
  for (const e of graph.edges) {
    if (e.shut) continue;
    const reach = e.width / 2 + r + 0.5;
    const near = spots.filter(([x, z]) => {
      for (let i = 2; i < e.points.length; i += 2) {
        const [ax, az, bx, bz] = [e.points[i - 2]!, e.points[i - 1]!, e.points[i]!, e.points[i + 1]!];
        if (x > Math.min(ax, bx) - reach && x < Math.max(ax, bx) + reach && z > Math.min(az, bz) - reach && z < Math.max(az, bz) + reach) return true;
      }
      return false;
    });
    if (!near.length) continue;
    const clear = (off: number) => {
      const n = Math.ceil(e.length / 0.1);
      for (let k = 0; k <= n; k++) {
        graph.place(e, (e.length * k) / n, off, p);
        for (const [x, z] of near) if (Math.hypot(p[0]! - x, p[1]! - z) < r) return false;
      }
      return true;
    };
    // From the middle outward, as far as it goes.
    const mid = Math.max(e.lo, Math.min(e.hi, 0));
    const side = (end: number) => {
      const n = Math.ceil(Math.abs(end - mid) / 0.05);
      let good = mid;
      for (let k = 1; k <= n; k++) {
        const off = mid + ((end - mid) * k) / n;
        if (!clear(off)) return good;
        good = off;
      }
      return good;
    };
    const [lo, hi] = [side(e.lo), side(e.hi)];
    if (lo !== e.lo || hi !== e.hi) changed++;
    [e.lo, e.hi] = [lo, hi];
  }
  return changed;
}

export class CampusTrails implements Trails, Outdoors {
  private readonly far = new Map<string, number>();
  private readonly by = new Map<string, { edge: number; s: number } | null>();
  private readonly p = new Float64Array(4);
  private readonly body = { x: 0, y: 0, z: 0, radius: 0.12, height: 1.6, stepUp: 0.45 };

  constructor(
    private readonly graph: WalkGraph,
    private readonly goals: readonly number[],
    /** For every goal the next edge from everywhere. */
    private readonly ways: readonly Int16Array[],
    private readonly query: WorldQuery,
    private readonly groundAt: (x: number, z: number) => number,
  ) {}

  /** Edges from the door of this building outward, up to the last street with a light: people come from beyond it. */
  private edges(o: Outside): Leg[] {
    const { graph } = this;
    const out: Leg[] = [];
    let node = graph.index.get(`door:${o.door}`);
    if (o.spot && o.place >= 0) {
      // From somewhere on a walkway: first to that end of it that is on the way.
      const near = this.reach(o.spot);
      if (!near) return out;
      const e = graph.edges[near.edge]!, next = this.ways[o.place]!;
      const dir: 1 | -1 = next[e.a] === near.edge ? 1 : next[e.b] === near.edge ? -1 : near.s > e.length / 2 ? 1 : -1;
      out.push({ edge: near.edge, dir, from: dir > 0 ? near.s : e.length - near.s });
      node = dir > 0 ? e.b : e.a;
    }
    if (node === undefined || o.place < 0) return out;
    const goal = this.goals[o.place]!, next = this.ways[o.place]!;
    for (let i = 0; i < 400 && node !== goal; i++) {
      const k: number = next[node!]!;
      if (k < 0) break;
      const e: Edge = graph.edges[k]!;
      if (e.kind === 'crossing' && e.junction && e.phase >= 0) break;
      const dir: 1 | -1 = e.a === node ? 1 : -1;
      out.push({ edge: k, dir, from: 0 });
      node = dir > 0 ? e.b : e.a;
    }
    return out;
  }

  /** The walkway next to a point, and how far along it that is. */
  private reach(spot: readonly [number, number]): { edge: number; s: number } | null {
    const id = `${spot[0]},${spot[1]}`;
    let best = this.by.get(id);
    if (best !== undefined) return best;
    best = null;
    let far = 14;
    this.graph.edges.forEach((e, edge) => {
      if (e.shut || !['path', 'open', 'sidewalk'].includes(e.kind)) return;
      for (let i = 1; i < e.at.length; i++) {
        const [ax, az, bx, bz] = [e.points[i * 2 - 2]!, e.points[i * 2 - 1]!, e.points[i * 2]!, e.points[i * 2 + 1]!];
        const [dx, dz] = [bx - ax, bz - az];
        const t = Math.max(0, Math.min(1, ((spot[0] - ax) * dx + (spot[1] - az) * dz) / (dx * dx + dz * dz || 1)));
        const d = Math.hypot(ax + dx * t - spot[0], az + dz * t - spot[1]);
        if (d < far) [far, best] = [d, { edge, s: e.at[i - 1]! + (e.at[i]! - e.at[i - 1]!) * t }];
      }
    });
    this.by.set(id, best);
    return best;
  }

  /** Can somebody stand there? */
  free(x: number, z: number): boolean {
    const y = this.floorAt(x, z, Number.NaN);
    return this.query.isFree({ x, y: y + 0.03, z, radius: 0.22, height: 1.6, stepUp: 0.4 });
  }

  meters(o: Outside): number {
    const id = `${o.place}|${o.spot ?? o.door}`;
    let d = this.far.get(id);
    if (d === undefined) this.far.set(id, (d = this.edges(o).reduce((n, e) => n + this.graph.edges[e.edge]!.length - e.from, 0)));
    return d;
  }

  path(o: Outside, lean: number, comes = false): number[] | null {
    const pts: number[] = [];
    const list = this.edges(o);
    if (o.spot) pts.push(o.spot[0], o.spot[1]);
    list.forEach(({ edge, dir, from }, i) => {
      const e = this.graph.edges[edge]!;
      const mid = Math.max(e.lo, Math.min(e.hi, 0));
      // Everybody keeps to their own right, those who come and those who go: their own place in it.
      const side = 0.5 + 0.5 * lean;
      const off = dir > 0 !== comes ? mid + (e.hi - mid) * side : mid + (e.lo - mid) * side;
      const n = Math.max(1, Math.round((e.length - from) / 1.2));
      for (let k = i ? 1 : 0; k <= n; k++) {
        const s = from + ((e.length - from) * k) / n;
        this.graph.place(e, dir > 0 ? s : e.length - s, i === 0 && k < 2 && !o.spot ? 0 : off, this.p);
        pts.push(this.p[0]!, this.p[1]!);
      }
    });
    if (pts.length < 4) return null;
    // Corners are cut, not turned.
    const n = pts.length / 2;
    for (let round = 0; round < 3; round++)
      for (let i = 1; i < n - 1; i++) for (let c = 0; c < 2; c++) pts[i * 2 + c] = (pts[i * 2 - 2 + c]! + 2 * pts[i * 2 + c]! + pts[i * 2 + 2 + c]!) / 4;
    const back: number[] = [];
    for (let i = pts.length - 2; i >= 0; i -= 2) back.push(pts[i]!, pts[i + 1]!);
    return back;
  }

  floorAt(x: number, z: number, y: number): number {
    const b = this.body;
    b.x = x;
    b.z = z;
    b.y = Number.isFinite(y) ? y : this.groundAt(x, z) + 0.2;
    return this.query.floorAt(b);
  }
}
