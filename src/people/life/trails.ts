/** Ways outside for people of a Life: from a door elsewhere on campus along the walkways to a door of their building. */
import type { WorldQuery } from '../../../shared/types';
import type { Edge, WalkGraph } from '../crowd/graph';
import type { Trails } from './life';
import type { Outdoors, Outside } from './scene';

export class CampusTrails implements Trails, Outdoors {
  private readonly far = new Map<string, number>();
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
  private edges(o: Outside): { edge: number; dir: 1 | -1 }[] {
    const { graph } = this;
    const out: { edge: number; dir: 1 | -1 }[] = [];
    let node = graph.index.get(`door:${o.door}`);
    if (node === undefined || o.place < 0) return out;
    const goal = this.goals[o.place]!, next = this.ways[o.place]!;
    for (let i = 0; i < 400 && node !== goal; i++) {
      const k: number = next[node!]!;
      if (k < 0) break;
      const e: Edge = graph.edges[k]!;
      if (e.kind === 'crossing' && e.junction && e.phase >= 0) break;
      const dir: 1 | -1 = e.a === node ? 1 : -1;
      out.push({ edge: k, dir });
      node = dir > 0 ? e.b : e.a;
    }
    return out;
  }

  meters(o: Outside): number {
    const id = `${o.place}|${o.door}`;
    let d = this.far.get(id);
    if (d === undefined) this.far.set(id, (d = this.edges(o).reduce((n, e) => n + this.graph.edges[e.edge]!.length, 0)));
    return d;
  }

  path(o: Outside, lean: number): number[] | null {
    const pts: number[] = [];
    const list = this.edges(o);
    list.forEach(({ edge, dir }, i) => {
      const e = this.graph.edges[edge]!;
      const mid = Math.max(e.lo, Math.min(e.hi, 0));
      // One side of the way for everybody who goes in, or out: their own place in it.
      const side = 0.5 + 0.5 * lean;
      const off = dir > 0 ? mid + (e.hi - mid) * side : mid + (e.lo - mid) * side;
      const n = Math.max(1, Math.round(e.length / 1.2));
      for (let k = i ? 1 : 0; k <= n; k++) {
        const s = (e.length * k) / n;
        this.graph.place(e, dir > 0 ? s : e.length - s, i === 0 && k < 2 ? 0 : off, this.p);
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
