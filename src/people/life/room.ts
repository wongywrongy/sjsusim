/**
 * Finding the way inside a building. A grid over the rooms somebody may cross, made from the building's own data (floors,
 * walls, furniture), and for every place many people go to or come from a field of distances. Pure: no three.js, no GLB.
 *
 * Lines in front of counters are walked around where that is possible, and crossed where it is not.
 */
import { inRing } from '../../interiors/floors';
import { place } from '../../interiors/frame';
import type { Space } from '../../interiors/space';
import type { UV } from '../../interiors/types';

const CELL = 0.25;
/** Half the width of somebody who squeezes past a chair, and the room people like to keep. */
const BODY = 0.24;
const EASY = 0.6;
const LINE = 0.42;

/** A way somebody walks: x, z pairs in the world, and how far along each of them is. */
export interface Way {
  points: Float64Array;
  at: Float64Array;
  length: number;
}
export function wayOf(list: readonly number[]): Way {
  const pts: number[] = [];
  for (let i = 0; i < list.length; i += 2) {
    const n = pts.length;
    if (n && Math.hypot(list[i]! - pts[n - 2]!, list[i + 1]! - pts[n - 1]!) < 1e-3) continue;
    pts.push(list[i]!, list[i + 1]!);
  }
  if (pts.length === 2) pts.push(pts[0]! + 1e-3, pts[1]!);
  const points = Float64Array.from(pts);
  const at = new Float64Array(points.length / 2);
  for (let i = 1; i < at.length; i++) at[i] = at[i - 1]! + Math.hypot(points[i * 2]! - points[i * 2 - 2]!, points[i * 2 + 1]! - points[i * 2 - 1]!);
  return { points, at, length: at[at.length - 1]! };
}

/** out: x, z, and the direction there. */
export function along(w: Way, s: number, out: Float64Array): void {
  const { at, points } = w;
  let lo = 1, hi = at.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (at[mid]! < s) lo = mid + 1;
    else hi = mid;
  }
  const from = at[lo - 1]!, long = at[lo]! - from || 1;
  const t = Math.max(0, Math.min(1, (s - from) / long));
  const x0 = points[lo * 2 - 2]!, z0 = points[lo * 2 - 1]!, x1 = points[lo * 2]!, z1 = points[lo * 2 + 1]!;
  out[0] = x0 + (x1 - x0) * t;
  out[1] = z0 + (z1 - z0) * t;
  out[2] = (x1 - x0) / long;
  out[3] = (z1 - z0) / long;
}

export interface Field {
  u: number;
  v: number;
  /** Cost to get there from every cell, Infinity where there is no way; the meters of that way; the next cell. */
  cost: Float32Array;
  far: Float32Array;
  next: Int32Array;
}

export class RoomMap {
  readonly nu: number;
  readonly nv: number;
  readonly u0: number;
  readonly v0: number;
  /** Floor height per cell, NaN where nobody can be. */
  readonly floor: Float32Array;
  /** What a meter costs there: 1 in the open, more beside things and in lines. */
  private readonly price: Float32Array;
  private readonly line: Uint8Array;
  private readonly fields = new Map<string, Field>();

  constructor(
    readonly space: Space,
    /** Rooms people walk through. */
    readonly rooms: readonly string[],
    /** Places in line: [u, v]. */
    lines: readonly UV[],
    /** Doors to the outside that are used. */
    doors: readonly string[],
  ) {
    const { data, kit, frame, floors } = space;
    const mine = data.rooms.filter((r) => rooms.includes(r.id));
    const open = data.doors.filter((d) => doors.includes(d.id));
    let [u0, v0, u1, v1] = [Infinity, Infinity, -Infinity, -Infinity];
    const reach = (u: number, v: number, m: number) => ([u0, v0, u1, v1] = [Math.min(u0, u - m), Math.min(v0, v - m), Math.max(u1, u + m), Math.max(v1, v + m)]);
    for (const r of mine) for (const [u, v] of r.ring) reach(u, v, 0.5);
    for (const d of open) reach((d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2, 2);
    this.u0 = u0;
    this.v0 = v0;
    const nu = (this.nu = Math.ceil((u1 - u0) / CELL) + 1), nv = (this.nv = Math.ceil((v1 - v0) / CELL) + 1);
    const n = nu * nv;
    this.floor = new Float32Array(n).fill(Number.NaN);
    this.price = new Float32Array(n).fill(1);
    this.line = new Uint8Array(n);
    const lo = Math.min(...mine.map((r) => r.lo)), hi = Math.max(...mine.map((r) => r.lo));
    for (let k = 0; k < nv; k++)
      for (let i = 0; i < nu; i++) {
        const u = u0 + i * CELL, v = v0 + k * CELL;
        const inside = mine.some((r) => inRing(r.ring, u, v)) || open.some((d) => Math.hypot((d.a[0] + d.b[0]) / 2 - u, (d.a[1] + d.b[1]) / 2 - v) < 1.6);
        if (!inside) continue;
        const [x, z] = frame.point(u, v);
        const h = floors.floorAt(x, z, hi + 0.3);
        // Some rooms say they begin a little below their floor; the lowest floor there is the one people walk on.
        if (h !== null && h > lo - 0.6 && h < hi + 0.9) this.floor[k * nu + i] = h;
      }

    // How close the next solid thing is, up to EASY.
    const near = new Float32Array(n).fill(EASY);
    const mark = (a: number, b: number, c: number, d: number, low: number, high: number, dist: (u: number, v: number) => number) => {
      for (let k = Math.max(0, Math.floor((b - EASY - v0) / CELL)); k <= Math.min(nv - 1, Math.ceil((d + EASY - v0) / CELL)); k++)
        for (let i = Math.max(0, Math.floor((a - EASY - u0) / CELL)); i <= Math.min(nu - 1, Math.ceil((c + EASY - u0) / CELL)); i++) {
          const o = k * nu + i, h = this.floor[o]!;
          if (!(low < h + 1.6 && high > h + 0.2)) continue;
          near[o] = Math.min(near[o]!, dist(u0 + i * CELL, v0 + k * CELL));
        }
    };
    const segment = (a: UV, b: UV) => {
      const [du, dv] = [b[0] - a[0], b[1] - a[1]];
      const l2 = du * du + dv * dv || 1;
      return (u: number, v: number) => {
        const t = Math.max(0, Math.min(1, ((u - a[0]) * du + (v - a[1]) * dv) / l2));
        return Math.hypot(u - a[0] - du * t, v - a[1] - dv * t);
      };
    };
    const wall = (a: UV, b: UV, low: number, high: number) => mark(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1]), low, high, segment(a, b));
    const ringed = (ring: UV[], low: number, high: number) => {
      const edges = ring.map((a, i) => segment(a, ring[(i + 1) % ring.length]!));
      const us = ring.map((p) => p[0]), vs = ring.map((p) => p[1]);
      mark(Math.min(...us), Math.min(...vs), Math.max(...us), Math.max(...vs), low, high, (u, v) => (inRing(ring, u, v) ? 0 : Math.min(...edges.map((f) => f(u, v)))));
    };
    for (const [a, b, c, d, low, high] of data.walls) wall([a, b], [c, d], low, high);
    for (const d of data.doors) if (d.kind === 'shut') wall(d.a, d.b, d.h, d.h + d.height);
    for (const b of data.blocks) ringed(b.ring, b.lo, b.hi);
    for (const [item, rows] of Object.entries(data.props))
      for (const [x0, y0, x1, y1, low, high] of kit?.items[item]?.solid ?? [])
        for (const [u, v, h, yaw] of rows) {
          if (u < u0 - 3 || u > u1 + 3 || v < v0 - 3 || v > v1 + 3) continue;
          ringed(([[x0, y0], [x1, y0], [x1, y1], [x0, y1]] as const).map(([x, y]) => place(u, v, yaw, x, y)), h + low, h + high);
        }
    for (let o = 0; o < n; o++) {
      if (near[o]! < BODY) this.floor[o] = Number.NaN;
      this.price[o] = 1 + 1.6 * Math.max(0, 1 - near[o]! / EASY);
    }
    for (const [u, v] of lines)
      for (let k = Math.floor((v - LINE - v0) / CELL); k <= Math.ceil((v + LINE - v0) / CELL); k++)
        for (let i = Math.floor((u - LINE - u0) / CELL); i <= Math.ceil((u + LINE - u0) / CELL); i++) {
          const o = k * nu + i;
          if (i < 0 || k < 0 || i >= nu || k >= nv || this.line[o] || Math.hypot(u0 + i * CELL - u, v0 + k * CELL - v) > LINE) continue;
          this.line[o] = 1;
          this.price[o] = this.price[o]! + 6;
        }
  }

  /** Nearest cell somebody can stand in, or -1. */
  cell(u: number, v: number, reach = 1.2): number {
    const ci = Math.round((u - this.u0) / CELL), ck = Math.round((v - this.v0) / CELL);
    const r = Math.ceil(reach / CELL);
    let best = -1, far = Infinity;
    for (let k = Math.max(0, ck - r); k <= Math.min(this.nv - 1, ck + r); k++)
      for (let i = Math.max(0, ci - r); i <= Math.min(this.nu - 1, ci + r); i++) {
        const d = Math.hypot(this.u0 + i * CELL - u, this.v0 + k * CELL - v);
        if (d < far && this.floor[k * this.nu + i]! > -99) [best, far] = [k * this.nu + i, d];
      }
    return best;
  }

  free(u: number, v: number): boolean {
    const i = Math.round((u - this.u0) / CELL), k = Math.round((v - this.v0) / CELL);
    return i >= 0 && k >= 0 && i < this.nu && k < this.nv && this.floor[k * this.nu + i]! > -99;
  }
  /** No steps or slope right here: nobody stands about on those. */
  level(u: number, v: number): boolean {
    const i = Math.round((u - this.u0) / CELL), k = Math.round((v - this.v0) / CELL);
    const h = this.floor[k * this.nu + i]!;
    for (const [di, dk] of [[3, 0], [-3, 0], [0, 3], [0, -3]] as const) if (Math.abs((this.floor[(k + dk) * this.nu + i + di] ?? h) - h) > 0.03) return false;
    return true;
  }
  /** Where a line stands, or could. */
  inLine(u: number, v: number): boolean {
    const i = Math.round((u - this.u0) / CELL), k = Math.round((v - this.v0) / CELL);
    return this.line[k * this.nu + i] === 1;
  }

  /** Distances to a place, worked out once. */
  field(id: string, u: number, v: number): Field {
    const known = this.fields.get(id);
    if (known) return known;
    const { nu, nv, floor, price } = this;
    const n = nu * nv;
    const f: Field = { u, v, cost: new Float32Array(n).fill(Infinity), far: new Float32Array(n).fill(Infinity), next: new Int32Array(n).fill(-1) };
    const start = this.cell(u, v);
    if (start >= 0) {
      const heap: number[] = [start], keys: number[] = [0];
      f.cost[start] = f.far[start] = 0;
      const steps = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]] as const;
      while (heap.length) {
        const o = heap[0]!, d = keys[0]!;
        const lastO = heap.pop()!, lastK = keys.pop()!;
        if (heap.length) {
          let i = 0;
          for (;;) {
            let c = i * 2 + 1;
            if (c >= heap.length) break;
            if (c + 1 < heap.length && keys[c + 1]! < keys[c]!) c++;
            if (keys[c]! >= lastK) break;
            heap[i] = heap[c]!;
            keys[i] = keys[c]!;
            i = c;
          }
          heap[i] = lastO;
          keys[i] = lastK;
        }
        if (d > f.cost[o]! + 1e-4) continue;
        const i = o % nu, k = (o - i) / nu, h = floor[o]!;
        for (const [di, dk] of steps) {
          const a = i + di, b = k + dk;
          if (a < 0 || b < 0 || a >= nu || b >= nv) continue;
          const q = b * nu + a;
          if (!(Math.abs(floor[q]! - h) < 0.3)) continue;
          const slant = di !== 0 && dk !== 0;
          if (slant && !(floor[k * nu + a]! > -99 && floor[b * nu + i]! > -99)) continue;
          const long = slant ? CELL * Math.SQRT2 : CELL;
          const c = Math.fround(d + (long * (price[o]! + price[q]!)) / 2);
          if (c >= f.cost[q]!) continue;
          f.cost[q] = c;
          f.far[q] = f.far[o]! + long;
          f.next[q] = o;
          let j = heap.length;
          heap.push(q);
          keys.push(c);
          while (j > 0) {
            const up = (j - 1) >> 1;
            if (keys[up]! <= c) break;
            heap[j] = heap[up]!;
            keys[j] = keys[up]!;
            j = up;
          }
          heap[j] = q;
          keys[j] = c;
        }
      }
    }
    this.fields.set(id, f);
    return f;
  }

  /** Meters from a point to the place of a field, near enough for a plan. Infinity: no way. */
  meters(f: Field, u: number, v: number): number {
    const o = this.cell(u, v);
    // The grid walks in eight directions only: straight lines are a little shorter.
    return o < 0 ? Infinity : f.far[o]! * 0.95 + 0.1;
  }

  /** Can somebody walk straight from a to b, without squeezing through more line than the grid way did? */
  private straight(a: UV, b: UV): boolean {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const n = Math.ceil(d / 0.1);
    let last = Number.NaN;
    for (let i = 0; i <= n; i++) {
      const u = a[0] + ((b[0] - a[0]) * i) / n, v = a[1] + ((b[1] - a[1]) * i) / n;
      const o = Math.round((v - this.v0) / CELL) * this.nu + Math.round((u - this.u0) / CELL);
      const h = this.floor[o]!;
      if (!(h > -99) || this.line[o] || Math.abs(h - last) > 0.3) return false;
      last = h;
    }
    return true;
  }

  /**
   * The way from a point to the place of a field (`back`: from that place to the point), in world coordinates. `lean`,
   * -1 to 1: which side of the way this person keeps to, so that many do not walk in one track.
   */
  way(f: Field, u: number, v: number, back: boolean, lean: number): number[] {
    const raw: UV[] = [[u, v]];
    let o = this.cell(u, v);
    while (o >= 0) {
      const i = o % this.nu;
      raw.push([this.u0 + i * CELL, this.v0 + ((o - i) / this.nu) * CELL]);
      o = f.next[o]!;
    }
    raw.push([f.u, f.v]);
    // Pull the string tight.
    const tight: UV[] = [raw[0]!];
    for (let i = 0; i < raw.length - 1; ) {
      let j = i + 1;
      for (let hop = Math.min(raw.length - 1, i + 60); hop > i + 1; hop--)
        if (this.straight(raw[i]!, raw[hop]!)) {
          j = hop;
          break;
        }
      tight.push(raw[j]!);
      i = j;
    }
    // Even steps, then round corners.
    const even: UV[] = [];
    for (let i = 1; i < tight.length; i++) {
      const [a, b] = [tight[i - 1]!, tight[i]!];
      const n = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.3));
      for (let k = 0; k < n; k++) even.push([a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n]);
    }
    even.push(tight[tight.length - 1]!);
    const n = even.length;
    if (Math.abs(lean) > 0.01)
      for (let i = 2; i < n - 2; i++) {
        const [a, b] = [even[i - 1]!, even[i + 1]!];
        const d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const side = lean * 0.45 * Math.min(1, i / 6, (n - 1 - i) / 6) * (back ? -1 : 1);
        const p: UV = [even[i]![0] + ((b[1] - a[1]) / d) * side, even[i]![1] - ((b[0] - a[0]) / d) * side];
        if (this.free(p[0], p[1]) && !this.inLine(p[0], p[1])) even[i] = p;
      }
    for (let round = 0; round < 6; round++)
      for (let i = 1; i < n - 1; i++) {
        const p: UV = [(even[i - 1]![0] + even[i]![0] * 2 + even[i + 1]![0]) / 4, (even[i - 1]![1] + even[i]![1] * 2 + even[i + 1]![1]) / 4];
        if (this.free(p[0], p[1])) even[i] = p;
      }
    if (back) even.reverse();
    return even.flatMap(([a, b]) => this.space.frame.point(a, b));
  }
}
