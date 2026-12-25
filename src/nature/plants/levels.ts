/**
 * Which plants are drawn, and how: near model, middle model or picture. Pure TypeScript.
 *
 * Everything follows from distance alone, with no memory: around each border both levels are drawn, in complementary
 * dither patterns, so nothing pops while walking and a standing picture is always the same. If a view would cost more
 * than its triangles, all borders move in together (`scale`).
 */
import { InstanceList, pack } from '../trees/lod';
import { CLIMBER, HEDGE, KINDS, LOOKS, type PlantTable, SHAPES } from './data';

export interface LevelPlan {
  /** Triangles in one picture, without shadows and bark. */
  triangles: number;
  /** Meters up to which there are near models, 0 = none; middle models of a plant one meter high; everything. */
  near: number;
  mid: number;
  reach: number;
  /** Low cover is drawn up to here; further out the bark under it is painted green. */
  cover: number;
  /** Plants up to here throw shadows, 0 = none. */
  shadow: number;
}

/** Width of a border, as a share of its distance. */
export const BAND = 0.22;
const CELL = 12;
/** Tallest plant, for the box of a cell. */
const TOP = 3.4;

export interface PlantLists {
  /** Per shape. */
  near: InstanceList[];
  mid: InstanceList[];
  far: InstanceList;
}

export const plantLists = (): PlantLists => ({ near: SHAPES.map(() => new InstanceList()), mid: SHAPES.map(() => new InstanceList()), far: new InstanceList() });

const SHAPE_OF = KINDS.map((k) => SHAPES.indexOf(LOOKS[k].shape));
/** Low things that end in green paint instead of a picture. */
const LOW = KINDS.map((k) => LOOKS[k].shape === 'patch' && k !== 'climber');
/** No picture either: these keep their middle model to the end. */
const SOLID = KINDS.map((_, i) => i === HEDGE || i === CLIMBER);

export class PlantPicker {
  scale = 1;
  triangles = 0;
  drawn = { near: 0, mid: 0, far: 0 };
  private readonly cells: { cx: number; cz: number; from: number; to: number; y0: number; y1: number }[] = [];
  private readonly order: Uint32Array;
  private readonly seen: Uint32Array;
  private readonly far: Float32Array;

  constructor(private readonly t: PlantTable, private readonly cost: { near: readonly number[]; mid: readonly number[] }, readonly plan: LevelPlan) {
    this.order = new Uint32Array(t.count);
    this.seen = new Uint32Array(t.count);
    this.far = new Float32Array(t.count);
    const by = new Map<string, number[]>();
    for (let i = 0; i < t.count; i++) {
      const key = `${Math.floor(t.x[i]! / CELL)},${Math.floor(t.z[i]! / CELL)}`;
      const list = by.get(key);
      if (list) list.push(i);
      else by.set(key, [i]);
    }
    let at = 0;
    for (const [key, list] of by) {
      const [cx, cz] = key.split(',').map((v) => (Number(v) + 0.5) * CELL) as [number, number];
      this.order.set(list, at);
      this.cells.push({ cx, cz, from: at, to: at + list.length, y0: 0, y1: 0 });
      at += list.length;
    }
    this.settle();
  }

  /** Call when the heights in the table have changed. */
  settle(): void {
    for (const c of this.cells) {
      c.y0 = Infinity;
      c.y1 = -Infinity;
      for (let k = c.from; k < c.to; k++) {
        const y = this.t.y[this.order[k]!]!;
        c.y0 = Math.min(c.y0, y);
        c.y1 = Math.max(c.y1, y + TOP);
      }
    }
  }

  /** Size of a plant in the terms of a level border: a high shrub keeps its model longer than a tuft. */
  private midOf(i: number): number {
    const k = this.t.kind[i]!;
    if (LOW[k]) return this.plan.cover;
    if (SOLID[k]) return this.plan.reach * 0.8;
    return this.plan.mid * Math.min(1.5, 0.5 + 0.5 * this.t.h[i]!);
  }

  private costAt(n: number, scale: number): number {
    const { near } = this.plan;
    let sum = 0;
    for (let k = 0; k < n; k++) {
      const i = this.seen[k]!;
      const d = this.far[k]!;
      const s = SHAPE_OF[this.t.kind[i]!]!;
      const a = near * scale;
      const b = this.midOf(i) * scale;
      if (d < a * (1 + BAND)) sum += this.cost.near[s]!;
      if (d > a && d < b * (1 + BAND)) sum += this.cost.mid[s]!;
      if (d > b) sum += 2;
    }
    return sum;
  }

  /** planes: six (nx, ny, nz, d), inside where n . p + d >= 0. jump: the camera did not walk here. */
  pick(eye: readonly [number, number, number], planes: ArrayLike<number>, jump: boolean, out: PlantLists, dt = 1 / 60): void {
    const { t, plan } = this;
    let n = 0;
    for (const c of this.cells) {
      const dx = Math.max(0, Math.abs(c.cx - eye[0]) - CELL / 2);
      const dz = Math.max(0, Math.abs(c.cz - eye[2]) - CELL / 2);
      if (dx * dx + dz * dz > plan.reach * plan.reach) continue;
      const cy = (c.y0 + c.y1) / 2;
      const ey = (c.y1 - c.y0) / 2 + 0.5;
      let inside = true;
      for (let p = 0; p < 24 && inside; p += 4) {
        const nx = planes[p]!, ny = planes[p + 1]!, nz = planes[p + 2]!;
        inside = nx * c.cx + ny * cy + nz * c.cz + planes[p + 3]! + (Math.abs(nx) + Math.abs(nz)) * (CELL / 2 + 1) + Math.abs(ny) * ey >= 0;
      }
      if (!inside) continue;
      for (let k = c.from; k < c.to; k++) {
        const i = this.order[k]!;
        const x = t.x[i]!, z = t.z[i]!, h = t.h[i]!;
        const y = t.y[i]! + (t.kind[i] === CLIMBER ? t.extra[i]! : h / 2);
        const r = Math.max(h, t.w[i]!) * 0.62 + 0.2;
        const d = Math.hypot(x - eye[0], y - eye[1], z - eye[2]);
        if (d > plan.reach || (LOW[t.kind[i]!] && d > plan.cover * (1 + BAND))) continue;
        let on = true;
        for (let p = 0; p < 24 && on; p += 4) on = planes[p]! * x + planes[p + 1]! * y + planes[p + 2]! * z + planes[p + 3]! >= -r;
        if (!on) continue;
        this.seen[n] = i;
        this.far[n++] = d;
      }
    }
    let goal = 1;
    while (goal > 0.25 && this.costAt(n, goal) > plan.triangles) goal *= 0.93;
    const pace = 0.6 * dt;
    this.scale = jump ? goal : Math.min(this.scale + pace, Math.max(this.scale - pace * 2, goal));
    this.fill(n, out);
  }

  private fill(n: number, out: PlantLists): void {
    const { t, plan, scale } = this;
    for (const l of [...out.near, ...out.mid, out.far]) l.clear();
    const near = plan.near * scale;
    let sum = 0;
    const count = { near: 0, mid: 0, far: 0 };
    for (let k = 0; k < n; k++) {
      const i = this.seen[k]!;
      const d = this.far[k]!;
      const kind = t.kind[i]!;
      const s = SHAPE_OF[kind]!;
      const mid = this.midOf(i) * scale;
      const past = near > 0 ? (d / near - 1) / BAND : 1;
      const gone = (d / mid - 1) / BAND;
      if (past < 1) {
        out.near[s]!.push(pack(i, past > 0 ? past : 1, past > 0));
        sum += this.cost.near[s]!;
        count.near++;
      }
      if (past > 0 && gone < 1) {
        const f = gone > 0 ? gone : Math.min(1, past);
        out.mid[s]!.push(pack(i, f, gone > 0));
        sum += this.cost.mid[s]!;
        count.mid++;
      }
      if (gone > 0 && !LOW[kind] && !SOLID[kind]) {
        const end = (d / plan.reach - 0.8) / 0.2;
        out.far.push(pack(i, end > 0 ? end : Math.min(1, gone), end > 0));
        sum += 2;
        count.far++;
      }
    }
    for (const l of [...out.near, ...out.mid, out.far]) l.done();
    this.triangles = sum;
    this.drawn = count;
  }

  /** Who throws shadows: everything within `close` first, then up to the plan's distance. Returns how many are close. */
  shadows(x: number, z: number, close: number, out: InstanceList): number {
    const { t, plan } = this;
    out.clear();
    let first = 0;
    for (const ring of [0, 1]) {
      const a = ring ? close : 0;
      const b = ring ? plan.shadow : Math.min(close, plan.shadow);
      for (const c of this.cells) {
        if (Math.hypot(Math.max(0, Math.abs(c.cx - x) - CELL / 2), Math.max(0, Math.abs(c.cz - z) - CELL / 2)) > b) continue;
        for (let k = c.from; k < c.to; k++) {
          const i = this.order[k]!;
          const kind = t.kind[i]!;
          if (LOW[kind] || kind === CLIMBER) continue;
          const d = Math.hypot(t.x[i]! - x, t.z[i]! - z);
          if (d < b && d >= a) out.push(i);
        }
      }
      if (!ring) first = out.count;
    }
    out.done();
    return first;
  }
}
