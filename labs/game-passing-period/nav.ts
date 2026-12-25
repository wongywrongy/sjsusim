/**
 * Ways across campus, measured on the same collision world the player walks in. Pure TypeScript.
 *
 *   Nav          the open ground as a grid: shortest route between two points, cutting any lawn that is open
 *   PathGraph    the mapped footpaths only: what somebody does who follows the pavement. The crowd uses it too.
 *
 * Routes are polylines pulled tight around corners, so their length is what a player really runs.
 */
import type { PathFeature, XZ } from '../../shared/types';
import type { CollisionWorld } from '../../src/player/collision';

const AREA = { minX: -300, minZ: -430, maxX: 640, maxZ: 430 };
/** Clearance kept from walls, a little more than the player's 0.35 m radius. */
const CLEAR = 0.5;

export function lengthOf(line: XZ[]): number {
  let d = 0;
  for (let i = 1; i < line.length; i++) d += Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]);
  return d;
}

/** Points every `step` meters along a polyline, ends included. */
export function resample(line: XZ[], step: number): XZ[] {
  if (line.length < 2) return [...line];
  const out: XZ[] = [line[0]!];
  let carry = 0;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1]!;
    const [bx, bz] = line[i]!;
    const d = Math.hypot(bx - ax, bz - az);
    let t = step - carry;
    for (; t < d; t += step) out.push([ax + ((bx - ax) * t) / d, az + ((bz - az) * t) / d]);
    carry = d - (t - step);
  }
  out.push(line.at(-1)!);
  return out;
}

/** A small binary heap of (priority, node). */
class Heap {
  private p: number[] = [];
  private v: number[] = [];
  get size(): number {
    return this.p.length;
  }
  push(priority: number, value: number): void {
    const { p, v } = this;
    let i = p.length;
    p.push(priority);
    v.push(value);
    while (i > 0) {
      const up = (i - 1) >> 1;
      if (p[up]! <= priority) break;
      p[i] = p[up]!;
      v[i] = v[up]!;
      i = up;
    }
    p[i] = priority;
    v[i] = value;
  }
  pop(): number {
    const { p, v } = this;
    const top = v[0]!;
    const lp = p.pop()!;
    const lv = v.pop()!;
    const n = p.length;
    if (n > 0) {
      let i = 0;
      for (;;) {
        let c = 2 * i + 1;
        if (c >= n) break;
        if (c + 1 < n && p[c + 1]! < p[c]!) c++;
        if (p[c]! >= lp) break;
        p[i] = p[c]!;
        v[i] = v[c]!;
        i = c;
      }
      p[i] = lp;
      v[i] = lv;
    }
    return top;
  }
}

export class Nav {
  readonly width: number;
  readonly depth: number;
  /** 0 = not looked at yet, 1 = open, 2 = blocked. Filled in as routes need it, so starting the game costs nothing. */
  private readonly state: Uint8Array;

  constructor(
    readonly world: CollisionWorld,
    readonly cell = 2,
  ) {
    this.width = Math.ceil((AREA.maxX - AREA.minX) / cell);
    this.depth = Math.ceil((AREA.maxZ - AREA.minZ) / cell);
    this.state = new Uint8Array(this.width * this.depth);
  }

  open(i: number): boolean {
    let s = this.state[i]!;
    if (s === 0) {
      const [x, z] = this.center(i);
      s = this.world.isFree(x, z, CLEAR) ? 1 : 2;
      this.state[i] = s;
    }
    return s === 1;
  }

  center(i: number): XZ {
    const c = this.cell;
    return [AREA.minX + ((i % this.width) + 0.5) * c, AREA.minZ + (Math.floor(i / this.width) + 0.5) * c];
  }

  private index(x: number, z: number): number {
    const ix = Math.max(0, Math.min(this.width - 1, Math.floor((x - AREA.minX) / this.cell)));
    const iz = Math.max(0, Math.min(this.depth - 1, Math.floor((z - AREA.minZ) / this.cell)));
    return iz * this.width + ix;
  }

  /** The open cell nearest to a point that can be reached from it in a straight line. */
  private entry(x: number, z: number): number {
    const at = this.index(x, z);
    let best = -1;
    let bestD = Infinity;
    for (let r = 0; r <= 4 && best < 0; r++) {
      for (let dz = -r; dz <= r; dz++) {
        for (let dx = -r; dx <= r; dx++) {
          if (Math.max(Math.abs(dx), Math.abs(dz)) !== r) continue;
          const ix = (at % this.width) + dx;
          const iz = Math.floor(at / this.width) + dz;
          if (ix < 0 || iz < 0 || ix >= this.width || iz >= this.depth) continue;
          const i = iz * this.width + ix;
          if (!this.open(i)) continue;
          const [cx, cz] = this.center(i);
          const d = Math.hypot(cx - x, cz - z);
          if (d < bestD && this.clear(x, z, cx, cz, 0.36)) {
            bestD = d;
            best = i;
          }
        }
      }
    }
    return best;
  }

  /** Can somebody walk straight from a to b? */
  clear(ax: number, az: number, bx: number, bz: number, radius = CLEAR - 0.05): boolean {
    const d = Math.hypot(bx - ax, bz - az);
    const n = Math.max(1, Math.ceil(d / 0.4));
    for (let k = 0; k <= n; k++) {
      const t = k / n;
      if (!this.world.isFree(ax + (bx - ax) * t, az + (bz - az) * t, radius)) return false;
    }
    return true;
  }

  /** Shortest walkable route, or null if there is none. */
  route(from: XZ, to: XZ): XZ[] | null {
    return this.search(from, [to])?.line ?? null;
  }

  /** Shortest route to whichever of the targets is quickest to reach. */
  search(from: XZ, targets: XZ[]): { line: XZ[]; target: number; length: number } | null {
    const start = this.entry(from[0], from[1]);
    const goals = new Map<number, number>();
    targets.forEach((t, k) => {
      const g = this.entry(t[0], t[1]);
      if (g >= 0 && !goals.has(g)) goals.set(g, k);
    });
    if (start < 0 || goals.size === 0) return null;
    const goalXZ = [...goals.keys()].map((g) => this.center(g));
    const cost = new Float32Array(this.width * this.depth).fill(Infinity);
    const prev = new Int32Array(cost.length).fill(-1);
    const heap = new Heap();
    const h = (i: number) => {
      const [x, z] = this.center(i);
      let best = Infinity;
      for (const [gx, gz] of goalXZ) best = Math.min(best, Math.hypot(gx - x, gz - z));
      return best;
    };
    cost[start] = 0;
    heap.push(h(start), start);
    const done = new Uint8Array(cost.length);
    let end = -1;
    while (heap.size) {
      const i = heap.pop();
      if (done[i]) continue;
      done[i] = 1;
      if (goals.has(i)) {
        end = i;
        break;
      }
      this.eachStep(i, (j, d) => {
        const c = cost[i]! + d;
        if (!done[j] && c < cost[j]!) {
          cost[j] = c;
          prev[j] = i;
          heap.push(c + h(j), j);
        }
      });
    }
    if (end < 0) return null;
    const target = goals.get(end)!;
    const line: XZ[] = [targets[target]!];
    for (let i = end; i >= 0; i = prev[i]!) line.push(this.center(i));
    line.push(from);
    line.reverse();
    const tight = this.tighten(line);
    return { line: tight, target, length: lengthOf(tight) };
  }

  /**
   * Distances from one point to everywhere, for tables. Returns a function: meters to a point, or Infinity. Grid
   * distances (16 directions) run up to 3% longer than a pulled-tight route.
   */
  flood(from: XZ): (to: XZ) => number {
    const start = this.entry(from[0], from[1]);
    const cost = new Float32Array(this.width * this.depth).fill(Infinity);
    if (start >= 0) {
      const heap = new Heap();
      const done = new Uint8Array(cost.length);
      cost[start] = 0;
      heap.push(0, start);
      while (heap.size) {
        const i = heap.pop();
        if (done[i]) continue;
        done[i] = 1;
        this.eachStep(i, (j, d) => {
          const c = cost[i]! + d;
          if (!done[j] && c < cost[j]!) {
            cost[j] = c;
            heap.push(c, j);
          }
        });
      }
    }
    return (to) => {
      const e = this.entry(to[0], to[1]);
      return e < 0 ? Infinity : cost[e]!;
    };
  }

  /**
   * Every cell that can be stepped to from cell `i`, with the distance: the 8 neighbours and the 8 knight's moves, so
   * routes are close to straight before smoothing.
   */
  private eachStep(i: number, fn: (j: number, d: number) => void): void {
    const w = this.width;
    const ix = i % w;
    const iz = (i - ix) / w;
    for (let dz = -2; dz <= 2; dz++) {
      for (let dx = -2; dx <= 2; dx++) {
        const a = Math.abs(dx);
        const b = Math.abs(dz);
        if (a + b === 0 || a + b === 4 || (a === 2 && b === 0) || (a === 0 && b === 2)) continue;
        const nx = ix + dx;
        const nz = iz + dz;
        if (nx < 0 || nz < 0 || nx >= w || nz >= this.depth) continue;
        const j = nz * w + nx;
        if (!this.open(j)) continue;
        // Don't squeeze through corners.
        if (a === 1 && b === 1 && (!this.open(iz * w + nx) || !this.open(nz * w + ix))) continue;
        if (a + b === 3) {
          const sx = Math.sign(dx);
          const sz = Math.sign(dz);
          if (!this.open(a === 2 ? iz * w + ix + sx : (iz + sz) * w + ix) || !this.open((iz + sz) * w + ix + sx)) continue;
        }
        fn(j, Math.hypot(dx, dz) * this.cell);
      }
    }
  }

  /** Pull a route tight: skip every point the walker can see past. Two passes, the second from the far end. */
  private tighten(line: XZ[]): XZ[] {
    const pass = (pts: XZ[]): XZ[] => {
      const out: XZ[] = [pts[0]!];
      let i = 0;
      while (i < pts.length - 1) {
        let j = Math.min(pts.length - 1, i + 60);
        while (j > i + 1 && !this.clear(pts[i]![0], pts[i]![1], pts[j]![0], pts[j]![1], 0.42)) j--;
        out.push(pts[j]!);
        i = j;
      }
      return out;
    };
    const once = pass(line);
    const dense = resample(once, 3).reverse();
    return pass(dense).reverse();
  }
}

/** Kinds of mapped ways that people walk on. */
const WALK = new Set(['footway', 'pedestrian', 'path', 'steps', 'cycleway']);

/** The mapped footpaths as a graph. Pieces inside buildings or in tunnels are left out: the collision world has no hole there. */
export class PathGraph {
  private readonly nodes: XZ[] = [];
  private readonly edges: { to: number; d: number }[][] = [];
  private readonly cells = new Map<string, number[]>();

  constructor(
    paths: PathFeature[],
    readonly nav: Nav,
  ) {
    const ids = new Map<string, number>();
    const node = (p: XZ): number => {
      const key = `${p[0].toFixed(1)},${p[1].toFixed(1)}`;
      let i = ids.get(key);
      if (i === undefined) {
        i = this.nodes.length;
        ids.set(key, i);
        this.nodes.push(p);
        this.edges.push([]);
        const c = this.cellKey(p[0], p[1]);
        const list = this.cells.get(c);
        if (list) list.push(i);
        else this.cells.set(c, [i]);
      }
      return i;
    };
    for (const p of paths) {
      if (!WALK.has(p.kind) || p.tags.tunnel || p.tags.indoor || p.tags.access === 'private') continue;
      const line = resample(p.points, 12);
      for (let k = 1; k < line.length; k++) {
        const [ax, az] = line[k - 1]!;
        const [bx, bz] = line[k]!;
        if (Math.min(ax, bx) < AREA.minX || Math.max(ax, bx) > AREA.maxX || Math.min(az, bz) < AREA.minZ || Math.max(az, bz) > AREA.maxZ) continue;
        if (!nav.clear(ax, az, bx, bz, 0.4)) continue;
        const a = node(line[k - 1]!);
        const b = node(line[k]!);
        const d = Math.hypot(bx - ax, bz - az);
        this.edges[a]!.push({ to: b, d });
        this.edges[b]!.push({ to: a, d });
      }
    }
    // Paths that nearly touch (a kerb crossing, a plaza edge) are one network to a walker.
    for (let i = 0; i < this.nodes.length; i++) {
      const [x, z] = this.nodes[i]!;
      for (const j of this.near(x, z, 5)) {
        if (j <= i || this.edges[i]!.some((e) => e.to === j)) continue;
        const [bx, bz] = this.nodes[j]!;
        if (!nav.clear(x, z, bx, bz, 0.4)) continue;
        const d = Math.hypot(bx - x, bz - z) + 0.5;
        this.edges[i]!.push({ to: j, d });
        this.edges[j]!.push({ to: i, d });
      }
    }
  }

  get size(): number {
    return this.nodes.length;
  }

  private cellKey(x: number, z: number): string {
    return `${Math.floor(x / 16)},${Math.floor(z / 16)}`;
  }

  private near(x: number, z: number, r: number): number[] {
    const out: number[] = [];
    const k = Math.ceil(r / 16);
    const cx = Math.floor(x / 16);
    const cz = Math.floor(z / 16);
    for (let dx = -k; dx <= k; dx++)
      for (let dz = -k; dz <= k; dz++)
        for (const i of this.cells.get(`${cx + dx},${cz + dz}`) ?? []) if (Math.hypot(this.nodes[i]![0] - x, this.nodes[i]![1] - z) <= r) out.push(i);
    return out;
  }

  /** Nodes a walker can step onto from a point, with the distance to each. */
  private onto(p: XZ): { i: number; d: number }[] {
    for (const r of [12, 25, 45]) {
      const list = this.near(p[0], p[1], r)
        .map((i) => ({ i, d: Math.hypot(this.nodes[i]![0] - p[0], this.nodes[i]![1] - p[1]) }))
        .sort((a, b) => a.d - b.d)
        .filter(({ i }) => this.nav.clear(p[0], p[1], this.nodes[i]![0], this.nodes[i]![1], 0.36))
        .slice(0, 6);
      if (list.length) return list;
    }
    return [];
  }

  /** Shortest route that stays on the mapped paths, apart from the first and last few steps. */
  route(from: XZ, to: XZ): XZ[] | null {
    const starts = this.onto(from);
    const ends = new Map(this.onto(to).map((e) => [e.i, e.d]));
    if (!starts.length || !ends.size) return null;
    const cost = new Float64Array(this.nodes.length).fill(Infinity);
    const prev = new Int32Array(this.nodes.length).fill(-1);
    const heap = new Heap();
    for (const s of starts) {
      cost[s.i] = s.d;
      heap.push(s.d, s.i);
    }
    let best = Infinity;
    let end = -1;
    const done = new Uint8Array(this.nodes.length);
    while (heap.size) {
      const i = heap.pop();
      if (done[i]) continue;
      done[i] = 1;
      if (cost[i]! >= best) break;
      const tail = ends.get(i);
      if (tail !== undefined && cost[i]! + tail < best) {
        best = cost[i]! + tail;
        end = i;
      }
      for (const e of this.edges[i]!) {
        const c = cost[i]! + e.d;
        if (c < cost[e.to]!) {
          cost[e.to] = c;
          prev[e.to] = i;
          heap.push(c, e.to);
        }
      }
    }
    if (end < 0) return null;
    const line: XZ[] = [to];
    for (let i = end; i >= 0; i = prev[i]!) line.push(this.nodes[i]!);
    line.push(from);
    return line.reverse();
  }
}
