/**
 * Where cars drive in a garage: aisles along the arrows, two lanes over the decks at both ends, the gates, and the street
 * lanes of public/data/nav/ in front of them. A trip is one list of poses (`Path`) worked out before the car moves; the same
 * list read from its end is how a car backs out. Pure, no clock. Grid: u, v in meters (../files.ts), headings in radians
 * from u to v.
 */
import type { RoadGraph } from '../../../shared/types';
import { type CarType, TYPES } from '../../cars/catalog';
import { type GarageData, toGrid } from '../files';

export type P2 = readonly [u: number, v: number];
/** `base`: axle to axle, in the middle of the car. */
export interface Size { length: number; width: number; base: number }
export const sizeOf = (type: CarType): Size => ({ length: TYPES[type].length, width: TYPES[type].width, base: TYPES[type].length * 0.575 });
/**
 * The largest car of each kind of bay: pickups and minivans only fit at the ends, where a whole deck is free to turn on; in
 * the aisle with the short bays there is only room for compacts. Whoever parks has to get in beside one of these.
 */
const LARGEST = { end: sizeOf('pickup'), wide: sizeOf('muscle_coupe'), narrow: sizeOf('compact_crossover'), short: sizeOf('hot_hatch') };

export interface Bay {
  /** Index in Ways.bays. */
  at: number;
  /** Building, level and the number the parked cars use (src/streets/garage-spots.json). */
  id: string;
  level: number;
  row: number;
  /** Middle of the open end, and the way in. */
  u: number; v: number;
  du: number; dv: number;
  deep: number;
  /** Free space in front of the nose, and how far a car stands beside the middle: columns. */
  gap: number;
  aside: number;
  /** Index in Ways.aisles, or -1: driven into from the deck at an end. */
  aisle: number;
  kind: keyof typeof LARGEST;
  /** End of the garage it is at: -1 west, 1 east, 0 along an aisle. */
  end: -1 | 0 | 1;
}
export interface Aisle { level: number; v: number; dir: 1 | -1; north: boolean }
/** What a pose is part of: a street, the way through a gate, an aisle, a deck, in or out of a bay. */
export const PART = { street: 0, gate: 1, aisle: 2, deck: 3, bay: 4 } as const;

/** Poses of the middle of the rear axle. */
export interface Path {
  n: number;
  s: Float64Array;
  u: Float64Array; v: Float64Array;
  /** Where the car looks. */
  a: Float64Array;
  /** Level, -1 outside. */
  k: Int8Array;
  part: Uint8Array;
  /** 1 forward, -1 backward. */
  gear: Int8Array;
  /** 1: a car may stand here and is in nobody's way. */
  hold: Uint8Array;
  /** 1 / radius, left is positive. */
  bend: Float32Array;
  /** Index in Ways.aisles of an aisle pose, else -1. */
  aisle: Int16Array;
  /** Signals on the way: the last pose before the line, whose signal, and which of its phases lets this lane go. */
  lights?: Light[];
}
export interface Light { at: number; junction: string; phase: number }
interface Vertex { u: number; v: number; k: number; part: number; aisle?: number; r?: number }
/** How to get into a bay: across which lane, how tight, driving which way. */
export interface Fit { lane: number; r: number; dir: 1 | -1; /** Turns in this much too far (radians) and straightens up `late` meters before the end. */ over: number; late: number }
/** Where in its bay a car stands: to the side, toward the back, turned. */
export interface Lean { side: number; fore: number; turn: number }
/**
 * What each bay is like and how each length of car gets in, worked out once (public/data/garage/south-bays.json, written and
 * checked by ways.test.ts). A bay: kind, gap, aside, then for each length the number of a fit, -1: cannot get in. At an end two for
 * each length: driving to larger v, and to smaller.
 */
export interface BayTable { lengths: number[]; kinds: string[]; fits: [lane: number, r: number, dir: number, over: number, late: number][]; bays: number[][]; /** Bays at corners that have to stay empty, or nobody gets past. */ empty: number[] }
export interface Street { id: string; way: 'in' | 'out'; gate: string; lanes: string[]; via?: P2[]; weight: number }

const STEP = 0.4;
/** How far beside the middle of the north gate cars drive out: past the tails in the last bays. */
const ASTRIDE = 1.6;
/** Radius of a turn from an aisle onto a deck, and the smallest one a car can do. */
const TURN = 5.5;
/** Up to here in an aisle there is no room to change over to the line that leads into a bay. */
const EARLY = -24.5;
export const TIGHT = 3.8;
/** Lanes over the decks: |u|. Traffic keeps right. */
const INNER = 47.2, OUTER = 51.5;
/** Nose and tail of a car that waits in an aisle are within this |u|. */
const ROOM = 44.3;
/** Free space in front of a nose, more where a column or the outer wall is in the way. */
const GAPS = [0.1, 0.16, 0.22, 0.28, 0.34, 0.4, 0.46, 0.55, 0.65, 0.8];
/** How far to the side of the middle a car stands because of a column. */
const ASIDE = [0, 0.05, -0.05, 0.1, -0.1, 0.15, -0.15, 0.2, -0.2, 0.25, -0.25, 0.3, -0.3];
/** How far a tail may stick out of a bay along an aisle. */
const STICK = 0.55;
const PLACES = GAPS.flatMap((gap) => ASIDE.map((aside) => ({ gap, aside }))).sort((a, b) => a.gap + 0.7 * Math.abs(a.aside) - b.gap - 0.7 * Math.abs(b.aside));
/** Ways to end the turn into a bay: straight in, or too far round and back. */
const SWINGS = [[0, 0], [0.12, 0.8], [0.12, 1.6], [0.22, 0.8], [0.22, 1.4], [0.22, 2.2], [0.35, 1.2], [0.35, 2]] as const;

const angle = (a: number) => a - 2 * Math.PI * Math.round(a / (2 * Math.PI));

/** Two turned rectangles: middle, half length, half width, heading. `cut`: a car, its corners are round (cars/layout.ts, carOutline). */
export interface Box { u: number; v: number; l: number; w: number; a: number; cut?: boolean }
const ROUND = 0.17;
export function meet(p: Box, q: Box): boolean {
  if (!cross(p, q)) return false;
  if (!p.cut && !q.cut) return true;
  // a car is a long narrow box and a short wide one
  for (const a of p.cut ? [{ ...p, w: p.w - ROUND }, { ...p, l: p.l - ROUND }] : [p]) for (const b of q.cut ? [{ ...q, w: q.w - ROUND }, { ...q, l: q.l - ROUND }] : [q]) if (cross(a, b)) return true;
  return false;
}
function cross(p: Box, q: Box): boolean {
  const du = q.u - p.u, dv = q.v - p.v;
  const r = p.l + p.w + q.l + q.w;
  if (du * du + dv * dv > r * r) return false;
  const pc = Math.cos(p.a), ps = Math.sin(p.a), qc = Math.cos(q.a), qs = Math.sin(q.a);
  const c = Math.abs(pc * qc + ps * qs), s = Math.abs(pc * qs - ps * qc);
  return Math.abs(du * pc + dv * ps) < p.l + q.l * c + q.w * s && Math.abs(dv * pc - du * ps) < p.w + q.l * s + q.w * c
    && Math.abs(du * qc + dv * qs) < q.l + p.l * c + p.w * s && Math.abs(dv * qc - du * qs) < q.w + p.l * s + p.w * c;
}
/** The car when its rear axle is here. */
export const boxAt = (u: number, v: number, a: number, size: Size, side = 0, ends = 0): Box => ({ u: u + (Math.cos(a) * size.base) / 2, v: v + (Math.sin(a) * size.base) / 2, l: size.length / 2 + ends, w: size.width / 2 + side, a, cut: true });

export class Ways {
  readonly bays: Bay[] = [];
  readonly aisles: Aisle[] = [];
  readonly byId = new Map<string, Bay>();
  /** Columns, walls beside the gates, lamp posts: nothing that a car could drive through. By level. */
  readonly solid: Box[][];
  readonly empty = new Set<number>();
  private strict = true;
  private readonly rows: Bay[][] = [];
  private readonly fits = new Map<string, Fit | null>();
  private readonly posts: Box[];
  private readonly floors: { z: number[] }[][];
  private readonly lanes = new Map<string, P2[]>();
  private readonly crossings = new Map<string, { from: P2; to: P2; junction: string; phase: number }>();

  constructor(readonly d: GarageData, roads: Pick<RoadGraph, 'lanes'> & Partial<Pick<RoadGraph, 'turns' | 'junctions'>>, readonly streets: readonly Street[], private readonly table: BayTable | null = null) {
    // west, east height of both halves of every level
    this.posts = d.posts.map((p): Box => ({ u: p.u, v: p.v, l: 0.35, w: 0.35, a: 0 }));
    this.floors = d.levels.map((_, k) => [0, 1].map((north) => {
      const ramp = d.floors.find((f) => f.level === k && f.kind === 'ramp' && f.u[0] === -45 && (f.v[0] + f.v[1] > 0) === !!north)!;
      return { z: [...ramp.z] };
    }));
    const along = d.rows.filter((r) => r.step[0] !== 0), ends = d.rows.filter((r) => r.step[0] === 0);
    d.levels.forEach((_, level) => {
      const mine = along.filter((r) => r.level === level).sort((a, b) => b.from[1] - a.from[1]);
      for (let i = 0; i < mine.length; i += 2) {
        const v = (mine[i]!.from[1] + mine[i + 1]!.from[1]) / 2;
        const arrow = d.arrows.find((a) => a.to[0] !== 0 && Math.abs(a.v - v) < 1.5)!;
        this.aisles.push({ level, v: this.beside(level, v), dir: arrow.to[0] > 0 ? 1 : -1, north: v > 0 });
        const pair = [mine[i]!, mine[i + 1]!], short = (r: GarageData['rows'][number]) => Math.hypot(...r.into) < 4.3;
        for (const r of pair) this.row(r, this.aisles.length - 1, 0, short(r) ? 'short' : pair.some(short) ? 'narrow' : 'wide');
      }
      for (const r of ends.filter((e) => e.level === level)) this.row(r, -1, r.into[0] > 0 ? 1 : -1, 'end');
    });
    this.solid = d.levels.map((_, k) => [
      ...d.columns.filter((c) => c.level === k).map((c): Box => ({ u: c.u, v: c.v, l: c.a / 2, w: c.b / 2, a: 0 })),
      ...(k === d.levels.length - 1 ? this.posts : []),
      ...this.outside(k),
    ]);
    for (const at of table?.empty ?? []) this.empty.add(at);
    if (table) table.bays.forEach((t, i) => Object.assign(this.bays[i]!, { kind: table.kinds[t[0]], gap: t[1], aside: t[2] }));
    else for (const b of this.bays) {
      // the largest kind of car whose tail stays near the line
      const kinds = b.kind === 'end' ? ['end'] as const : b.kind === 'wide' ? ['wide', 'narrow', 'short'] as const : b.kind === 'narrow' ? ['narrow', 'short'] as const : ['short'] as const;
      for (const kind of kinds) {
        const s = { ...LARGEST[kind], width: 2.02 };
        const at = PLACES.find((g) => {
          const p = this.parked({ ...b, ...g }, s, { side: 0, fore: 0, turn: 0 }), box = boxAt(p.u, p.v, p.a, s, 0.05, 0.05);
          return !this.solid[b.level]!.some((o) => meet(box, o));
        }) ?? PLACES[PLACES.length - 1]!;
        Object.assign(b, at, { kind });
        if (s.length + at.gap - b.deep <= STICK) break;
      }
    }
    const used = new Set(streets.flatMap((s) => s.lanes));
    for (const l of roads.lanes) if (used.has(l.id)) this.lanes.set(l.id, l.points.map((p): P2 => { const [u, v] = toGrid(d, p[0], 0, p[1]!); return [u, v]; }));
    const signals = new Set(roads.junctions?.filter((j) => j.control === 'signal').map((j) => j.id));
    for (const s of streets) s.lanes.forEach((id, i) => {
      const next = s.lanes[i + 1], t = next && roads.turns?.find((x) => x.from === id && x.to === next), a = this.lanes.get(id), b = next && this.lanes.get(next);
      if (a && b) this.crossings.set(`${id}>${next}`, { from: a[a.length - 1]!, to: b[0]!, junction: t && signals.has(t.junction) ? t.junction : '', phase: t ? t.phase ?? -1 : -1 });
    });
    for (const id of used) if (!this.lanes.has(id)) throw new Error(`garage traffic: no lane ${id} in the road graph`);
  }

  private row(r: GarageData['rows'][number], aisle: number, end: Bay['end'], kind: Bay['kind']): void {
    const deep = Math.hypot(...r.into), list: Bay[] = [];
    r.spots.forEach((n, i) => {
      if (n < 0) return;
      const b: Bay = {
        at: this.bays.length, id: `${this.d.building}.${r.level}.${n}`, level: r.level, row: this.rows.length, aisle, end, kind, deep, gap: 0, aside: 0,
        u: r.from[0] + r.step[0] * (i + 0.5), v: r.from[1] + r.step[1] * (i + 0.5), du: r.into[0] / deep, dv: r.into[1] / deep,
      };
      this.bays.push(b);
      this.byId.set(b.id, b);
      list.push(b);
    });
    this.rows.push(list);
  }
  /** The driving line of an aisle: the middle, or past the lamp posts that stand in it on the roof. */
  private beside(level: number, v: number): number {
    for (let o = 0; o < 1.4; o += 0.05) for (const x of [v + o, v - o]) if (this.open(level, x, 1.5)) return x;
    return v;
  }
  private open(level: number, v: number, room = 1.12): boolean {
    return level < this.d.levels.length - 1 || this.posts.every((p) => Math.abs(p.u) > 46 || Math.abs(p.v - v) > p.w + room);
  }
  /** Does a trip touch a lamp post on the roof, or bend more than a car can? Then there is no such way. */
  private past(p: Path | null, size: Size, own?: Bay): Path | null {
    const top = this.d.levels.length - 1;
    if (p?.bend.some((x) => Math.abs(x) > 1 / (TIGHT - 0.1))) return null;
    for (let i = 0; p && i < p.n; i++) if (p.k[i] === top && p.part[i] !== PART.bay) {
      const box = boxAt(p.u[i]!, p.v[i]!, p.a[i]!, size, 0.08, 0.08);
      if (this.posts.some((o) => meet(box, o))) return null;
    }
    if (p && own !== undefined && this.strict && this.touches(p, size, 0.02, own).size) return null;
    return p;
  }
  /** The outer walls and the gap between the two halves. */
  private outside(k: number): Box[] {
    const [u0, u1, v0, v1] = this.d.bounds, out: Box[] = [], T = 0.03;
    const wall = (a: P2, b: P2) => out.push({ u: (a[0] + b[0]) / 2, v: (a[1] + b[1]) / 2, l: Math.hypot(b[0] - a[0], b[1] - a[1]) / 2, w: T, a: Math.atan2(b[1] - a[1], b[0] - a[0]) });
    const side = (a: P2, b: P2, gates: { at: number; width: number }[]) => {
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]), p = (t: number): P2 => [a[0] + ((b[0] - a[0]) * t) / L, a[1] + ((b[1] - a[1]) * t) / L];
      let from = 0;
      for (const g of gates) wall(p(from), p(g.at - g.width / 2)), (from = g.at + g.width / 2);
      wall(p(from), p(L));
    };
    const gate = (f: (g: GarageData['gates'][number]) => number | null) => (k ? [] : this.d.gates.flatMap((g) => { const at = f(g); return at === null ? [] : [{ at, width: g.width }]; }));
    side([u0, v0], [u1, v0], gate((g) => (g.out[1] < 0 ? g.u - u0 : null)));
    side([u0, v1], [u1, v1], gate((g) => (g.out[1] > 0 ? g.u - u0 : null)));
    side([u0, v0], [u0, v1], gate((g) => (g.out[0] < 0 ? g.v - v0 : null)));
    side([u1, v0], [u1, v1], gate((g) => (g.out[0] > 0 ? g.v - v0 : null)));
    wall([-45, 0], [45, 0]);
    return out;
  }

  /** Height of the floor above the anchor. Outside: about the street's. */
  height(k: number, u: number, v: number): number {
    if (k < 0) return u < -66 ? (1.9 - 1.24 * Math.min(1, (-66 - u) / 7)) * Math.max(0, Math.min(1, (v + 58) / 14)) : 0;
    const [w, e] = this.floors[k]![v > 0 ? 1 : 0]!.z as [number, number];
    return w + (e - w) * Math.max(0, Math.min(1, (u + 45) / 90));
  }

  // ---------- in and out of a bay ----------

  /** Where the rear axle is when the car is parked, and where it looks. */
  parked(b: Bay, size: Size, lean: Lean): { u: number; v: number; a: number } {
    const c = b.deep - b.gap - size.length / 2 - lean.fore, a = Math.atan2(b.dv, b.du) + lean.turn;
    const side = lean.side + b.aside, u = b.u + b.du * c - b.dv * side, v = b.v + b.dv * c + b.du * side;
    return { u: u - (Math.cos(a) * size.base) / 2, v: v - (Math.sin(a) * size.base) / 2, a };
  }
  /** The largest car that parks here. */
  private standing(b: Bay): Box {
    const s = { ...LARGEST[b.kind], width: b.end ? 2.02 : 1.99 }, p = this.parked(b, s, { side: 0, fore: 0, turn: 0 });
    return boxAt(p.u, p.v, p.a, s, 0.06, 0.05);
  }
  private cells: ({ box: Box; z: number; bay: Bay | null }[] | undefined)[] | null = null;
  /** Aisles in whose middle nobody touches anybody. */
  private wide: boolean[] = [];
  private cell(u: number, v: number): number {
    return Math.floor((u - this.d.bounds[0]) / 4) + 64 * Math.floor((v - this.d.bounds[2]) / 4);
  }
  /** Bays (null: columns, walls) that a car touches on its way, but for the last meters into its own. */
  touches(p: Path, size: Size, margin = 0.05, own: Bay | null = null): Set<Bay | null> {
    const out = new Set<Bay | null>(), [u0, u1, v0, v1] = this.d.bounds;
    if (!this.cells) {
      const cells: NonNullable<Ways['cells']> = (this.cells = []);
      // in every cell where the middle of a car may be that touches it
      const put = (box: Box, z: number, bay: Bay | null) => {
        const r = Math.hypot(box.l, box.w) + 3;
        for (let u = Math.max(u0, box.u - r); u < Math.min(u1, box.u + r + 4); u += 4) for (let v = Math.max(v0, box.v - r); v < Math.min(v1, box.v + r + 4); v += 4) (cells[this.cell(u, v)] ??= []).push({ box, z, bay });
      };
      for (const b of this.bays) put(this.standing(b), this.height(b.level, b.u + b.du * 2, b.v + b.dv * 2), b);
      this.solid.forEach((l, k) => l.forEach((o) => { if (Math.abs(o.a) < 0.01 && o.l < 3) put(o, this.height(k, o.u, o.v), null); }));
      this.wide = this.aisles.map((a, i) => !this.touches(this.trace([this.inAisle(i, -44 * a.dir), this.inAisle(i, 44 * a.dir)]), { ...LARGEST.end, width: 2.02 }, 0.08).size);
    }
    for (let i = 0; i < p.n; i++) {
      if (p.k[i]! < 0 || p.part[i] === PART.bay) continue;
      if (p.aisle[i]! >= 0 && this.wide[p.aisle[i]!] && Math.abs(p.v[i]! - this.aisles[p.aisle[i]!]!.v) < 0.01 && Math.abs(Math.sin(p.a[i]!)) < 0.01) continue;
      const box = boxAt(p.u[i]!, p.v[i]!, p.a[i]!, size, margin, margin);
      if (box.u < u0 || box.u > u1 || box.v < v0 || box.v > v1) continue;
      const z = this.height(p.k[i]!, box.u, box.v);
      for (const o of this.cells[this.cell(box.u, box.v)] ?? []) {
        if (Math.abs(o.z - z) > 1.6 || (o.bay && (o.bay === own || this.empty.has(o.bay.at))) || out.has(o.bay)) continue;
        if (meet(box, o.box)) out.add(o.bay);
      }
    }
    return out;
  }
  /** Of several ways around a corner the first that touches nobody, or the one that touches the fewest. */
  private best(key: string, before: Vertex, after: (list: Vertex[]) => Vertex, lists: Vertex[][]): Vertex[] {
    let n = this.around.get(key);
    if (n === undefined) {
      let least = Infinity;
      n = 0;
      for (let i = 0; i < lists.length && least; i++) {
        const l = lists[i]!, p = this.trace([before, ...l, after(l)]);
        if (!this.past(p, LARGEST.wide)) continue;
        const hits = this.touches(p, LARGEST.end, 0.04).size + 2 * this.touches(p, LARGEST.wide, 0.08).size;
        if (hits < least) (least = hits), (n = i);
      }
      this.around.set(key, n);
      if (least) this.tight.push(`${key}: ${least}`);
    }
    return lists[n]!;
  }
  /** Corners where somebody still touches somebody. */
  readonly tight: string[] = [];
  /** Into an aisle at u, a little beside its middle if that helps, and back to the middle. */
  private turnIn(to: number, u: number, lane: number, r: number, o: number): Vertex[] {
    const d = this.aisles[to]!.dir;
    return o ? [{ ...this.inAisle(to, u, lane + o), r }, { ...this.inAisle(to, u + d * (r + 3), lane + o), r: 14 }, { ...this.inAisle(to, u + d * (r + 7), lane), r: 14 }] : [{ ...this.inAisle(to, u, lane), r }];
  }

  /** Is the bay long enough, and can one get in? A tail may stick out a little. */
  takes(b: Bay, size: Size): boolean {
    return size.length <= LARGEST[b.kind].length && (b.end ? this.fit(b, size, 1) !== null || this.fit(b, size, -1) !== null : this.fit(b, size) !== null);
  }
  /** The widest turn into a bay that touches nothing, whoever parks around it. `dir`: which way one drives over the deck at an end. */
  fit(b: Bay, size: Size, dir: 1 | -1 = b.end ? 1 : this.aisles[b.aisle]!.dir): Fit | null {
    const known = this.table?.lengths.indexOf(size.length) ?? -1;
    if (known >= 0) {
      const n = this.table!.bays[b.at]![3 + (b.end ? 2 * known + (dir > 0 ? 0 : 1) : known)]!, t = this.table!.fits[n];
      return t ? { lane: b.end ? t[0] : this.aisles[b.aisle]!.v + t[0], r: t[1], dir: t[2] as 1 | -1, over: t[3], late: t[4] } : null;
    }
    const key = `${b.at}|${size.length}|${size.width}|${dir}`;
    let f = this.fits.get(key);
    if (f === undefined) this.fits.set(key, (f = this.tryBay(b, size, dir)));
    return f;
  }
  private tryBay(b: Bay, size: Size, dir: 1 | -1): Fit | null {
    const row = this.rows[b.row]!, i = row.indexOf(b), near: Box[] = [...this.solid[b.level]!];
    // in the west the lowest and the highest half end at a step
    if (b.end < 0 && (b.v > 0 ? b.level === 0 : b.level === this.d.levels.length - 1)) near.push({ u: -55.5, v: 0, l: 10.5, w: 0.15, a: 0 });
    const still = (o: Bay) => near.push(this.standing(o));
    for (let j = Math.max(0, i - 4); j <= Math.min(row.length - 1, i + 4); j++) if (j !== i) still(row[j]!);
    for (const r of this.rows) if (r !== row && r[0]!.level === b.level) for (const o of r) if (Math.hypot(o.u - b.u, o.v - b.v) < 15) still(o);
    const mine = near.filter((o) => Math.hypot(o.u - b.u, o.v - b.v) < 16 + o.l);
    const end = this.parked(b, size, { side: 0, fore: 0, turn: 0 });
    const lanes: Fit[] = [];
    const radii = [7, 6.4, 5.8, 5.3, 4.8, 4.4, 4.1, TIGHT];
    if (b.aisle >= 0) {
      const a = this.aisles[b.aisle]!, away = b.v > a.v ? -1 : 1;
      for (const r of radii) for (const o of [0, 0.3, 0.6, 0.85, 1.1, 1.3]) lanes.push({ lane: a.v + away * o, r, dir: a.dir, over: 0, late: 0 });
      // rather a tighter turn than far beside the middle
      lanes.sort((p, q) => Math.abs(p.lane - a.v) - 0.35 * p.r - Math.abs(q.lane - a.v) + 0.35 * q.r);
      for (const r of [5.3, 4.4, TIGHT]) for (const o of [0, 0.4, 0.8, 1.2]) for (const [over, late] of SWINGS.slice(1, 6)) lanes.push({ lane: a.v + away * o, r, dir: a.dir, over, late });
    } else for (const r of radii) for (const u of [51.5, 50.8, 50, 49, 48, 47.2, 46.6, 52.2, 53]) for (const [over, late] of SWINGS) lanes.push({ lane: b.end * u, r, dir, over, late });
    for (const margin of [0.16, 0.1, 0.05]) for (const f of lanes) {
      if (b.aisle >= 0 && !this.open(b.level, f.lane)) continue;
      const p = this.entry(b, f, end);
      if (p && this.clear(p, size, mine, margin) && (b.aisle < 0 || this.nears(b, f, p, size))) return f;
    }
    return null;
  }
  /** Does a car that stands far beside the middle of its bay, over the line to `free`, get in without touching anybody? */
  roomy(b: Bay, size: Size, lean: Lean, free: Bay): boolean {
    const f = this.fit(b, size), p = f && this.entry(b, f, this.parked(b, size, lean));
    if (!p) return false;
    const near = this.bays.filter((o) => o !== b && o !== free && o.level === b.level && Math.abs(o.u - b.u) < 14 && Math.abs(o.v - b.v) < 16).map((o) => this.standing(o));
    return this.clear(p, size, [...near, ...this.solid[b.level]!.filter((o) => Math.hypot(o.u - b.u, o.v - b.v) < 16 + o.l)], 0.05);
  }
  /** Can one change from the middle of the aisle to the line that leads in, and back to it on the way out? */
  private nears(b: Bay, f: Fit, p: Path, size: Size): boolean {
    const a = this.aisles[b.aisle]!, u = p.u[0]!;
    if (Math.abs(f.lane - a.v) < 0.01) return true;
    const at = (x: number, v: number) => ({ ...this.inAisle(b.aisle, u + a.dir * x, v), r: 20 });
    const from = u * a.dir < EARLY ? 0 : -9, to = Math.min(9.6, 40 - u * a.dir);
    return (from > -3 || !this.touches(this.trace([at(from - 2, a.v), at(from, a.v), at(-0.6, f.lane), at(0.5, f.lane)]), size, 0.03, b).size)
      && (to < 3 || !this.touches(this.trace([at(0, f.lane), at(0.6, f.lane), at(to, a.v), at(to + 2, a.v)]), size, 0.03, b).size);
  }
  /** The level of the deck in front of a bay: in the west it goes on one level apart. */
  private over(b: Bay, v: number): number {
    return b.end >= 0 || v > 0 === b.v > 0 ? b.level : Math.max(0, b.level + (v > 0 ? 1 : -1));
  }
  /** Corners from the lane into the bay, the last one parked, and how long before the first one the turn begins. */
  private corners(b: Bay, f: Fit, end: { u: number; v: number; a: number }): { list: Vertex[]; need: number } | null {
    const along = b.end === 0, from = along ? (f.dir > 0 ? 0 : Math.PI) : (Math.PI / 2) * f.dir;
    const side = Math.sign(angle(end.a - from)), a = end.a + side * f.over;
    const [u, v] = [end.u - Math.cos(end.a) * f.late, end.v - Math.sin(end.a) * f.late];
    const c = Math.cos(a), s = Math.sin(a), t = along ? (v - f.lane) / s : (u - f.lane) / c;
    if (!(t > 0)) return null;
    const x: P2 = along ? [u - c * t, f.lane] : [f.lane, v - s * t];
    const need = f.r * Math.tan(Math.abs(angle(a - from)) / 2), back = f.r * Math.tan(f.over / 2);
    if (need + back > t || back > f.late + 1e-9) return null;
    const list: Vertex[] = [{ u: x[0], v: x[1], k: this.over(b, x[1]), part: PART.bay, r: f.r }];
    if (f.over) list.push({ u, v, k: b.level, part: PART.bay, r: f.r });
    list.push({ u: end.u, v: end.v, k: b.level, part: PART.bay });
    return { list, need };
  }
  /** Poses from the lane into the bay. */
  private entry(b: Bay, f: Fit, end: { u: number; v: number; a: number }): Path | null {
    const w = this.corners(b, f, end);
    if (!w) return null;
    const x = w.list[0]!, lead = w.need + 0.4;
    return this.trace([b.end ? { ...x, v: x.v - f.dir * lead, k: this.over(b, x.v - f.dir * lead) } : { ...x, u: x.u - f.dir * lead }, ...w.list]);
  }
  /** The table for the next time. */
  survey(sizes: readonly Size[]): BayTable {
    const kinds = Object.keys(LARGEST), fits = new Map<string, number>(), list: BayTable['fits'] = [];
    const bays = this.bays.map((b) => [kinds.indexOf(b.kind), b.gap, b.aside, ...sizes.flatMap((s) => (b.end ? [1, -1] as const : [this.aisles[b.aisle]!.dir]).map((dir) => {
      const f = s.length <= LARGEST[b.kind].length ? this.fit(b, s, dir) : null;
      if (!f) return -1;
      const t: BayTable['fits'][number] = [Math.round((f.lane - (b.aisle >= 0 ? this.aisles[b.aisle]!.v : 0)) * 1000) / 1000, f.r, f.dir, f.over, f.late], k = t.join();
      if (!fits.has(k)) fits.set(k, list.push(t) - 1);
      return fits.get(k)!;
    }))]);
    const lean = { side: 0, fore: 0, turn: 0 };
    // whoever stands where many have to turn stands in the way
    const bad: { at: number; hits: number[] }[] = [];
    this.strict = false;
    for (const b of this.bays) for (const z of [sizes.filter((s) => s.length <= LARGEST[b.kind].length && this.takes(b, s)).sort((p, q) => q.length - p.length)[0]]) if (z) for (const s of this.streets) {
      const p = s.way === 'in' ? this.wayIn(s, b, z, lean) : this.wayOut(b, s, z, lean), hits = p ? [...this.touches(p, z, 0.02, b)].flatMap((o) => (o ? [o.at] : [])) : [];
      if (hits.length) bad.push({ at: b.at, hits });
    }
    this.strict = true;
    for (;;) {
      const count = new Map<number, Set<number>>();
      for (const t of bad) if (t.hits.some((h) => !this.empty.has(h))) for (const h of t.hits) if (!this.empty.has(h)) (count.get(h) ?? count.set(h, new Set()).get(h)!).add(t.at);
      const [most] = [...count].sort((p, q) => q[1].size - p[1].size || p[0] - q[0]);
      if (!most || most[1].size < 2) break;
      this.empty.add(most[0]);
    }
    for (const at of this.empty) bays[at]!.fill(-1, 3);
    // a turn is worth nothing where no aisle leads to it
    for (const b of this.bays) sizes.forEach((z, i) => {
      if (!this.takes(b, z) || (this.streets.some((t) => t.way === 'in' && this.wayIn(t, b, z, lean)) && this.streets.some((t) => t.way === 'out' && this.wayOut(b, t, z, lean)))) return;
      if (b.end) bays[b.at]![3 + 2 * i] = bays[b.at]![4 + 2 * i] = -1;
      else bays[b.at]![3 + i] = -1;
    });
    return { lengths: sizes.map((s) => s.length), kinds, fits: list, bays, empty: [...this.empty].sort((p, q) => p - q) };
  }
  clear(p: Path, size: Size, solid: readonly Box[], margin: number): boolean {
    for (let i = 0; i < p.n; i++) {
      const b = boxAt(p.u[i]!, p.v[i]!, p.a[i]!, size, margin, margin);
      for (const o of solid) if (meet(b, o)) return false;
    }
    return true;
  }

  // ---------- trips ----------

  private deckOf(a: Aisle, dir: number): string {
    // two halves meet in the west one level apart
    return dir > 0 ? `E${a.level}` : `W${a.north ? a.level : a.level + 1}`;
  }
  /** Lane over a deck, driving to larger or smaller v. */
  private laneOver(end: number, dir: number): number {
    return end * (end > 0 === dir > 0 ? OUTER : INNER);
  }

  /**
   * The shortest list of aisles from one of `starts` (aisle, cost so far) until `done` gives a cost. `shut`: aisles nobody
   * gets through at the moment.
   */
  private search(starts: [number, number][], done: (aisle: number) => number | null, shut: ReadonlySet<number>): number[] | null {
    const cost = new Map<number, number>(), from = new Map<number, number>(), closed = new Set<number>();
    for (const [a, c] of starts) if (!shut.has(a) && c < (cost.get(a) ?? Infinity)) cost.set(a, c);
    let best = Infinity, last = -1;
    for (;;) {
      let at = -1, c = Infinity;
      for (const [a, x] of cost) if (!closed.has(a) && x < c) (at = a), (c = x);
      if (at < 0 || c >= best) break;
      closed.add(at);
      const over = done(at);
      if (over !== null && c + over < best) (best = c + over), (last = at);
      const a = this.aisles[at]!, deck = this.deckOf(a, a.dir);
      this.aisles.forEach((b, i) => {
        if (closed.has(i) || shut.has(i) || this.deckOf(b, -b.dir) !== deck) return;
        const x = c + 90 + Math.abs(a.v - b.v);
        if (x < (cost.get(i) ?? Infinity)) cost.set(i, x), from.set(i, at);
      });
    }
    if (last < 0) return null;
    const out = [last];
    while (from.has(out[0]!)) out.unshift(from.get(out[0]!)!);
    return out;
  }
  private inAisle(i: number, u: number, lane = this.aisles[i]!.v): Vertex {
    return { u, v: lane, k: this.aisles[i]!.level, part: PART.aisle, aisle: i };
  }
  /** Corners from one aisle to the next. `wide`: over the outer lane, to have room for the first bays of the next aisle. */
  private cross(from: number, to: number, laneFrom: number, laneTo: number, wide = false): Vertex[] {
    const a = this.aisles[from]!, b = this.aisles[to]!, u = wide ? a.dir * OUTER : this.laneOver(a.dir, Math.sign(b.v - a.v));
    const lists: Vertex[][] = [], us = wide ? [u, a.dir * 53, a.dir * 50.5] : [u, u + a.dir * 0.8, u - a.dir * 0.8, a.dir * OUTER, a.dir * INNER, a.dir * 53, a.dir * 49.5];
    const mid = Math.abs(laneTo - b.v) < 0.01;
    for (const x of us) for (const [r1, r2] of [[TURN, TURN], [4.6, 4.6], [TURN, 4.6], [4.6, TURN], [6.5, 6.5], [4.1, 4.1]] as const) for (const o of mid ? [0, 0.4, -0.4, 0.8, -0.8, 1.2, -1.2] : [0]) lists.push([{ u: x, v: laneFrom, k: a.level, part: PART.deck, r: r1 }, ...this.turnIn(to, x, laneTo, r2, o)]);
    return this.best(`${from}|${to}|${laneFrom}|${laneTo}|${u}|${lists.length}`, this.inAisle(from, u - a.dir * 16, laneFrom), () => this.inAisle(to, u + b.dir * 20, laneTo), lists);
  }
  private readonly around = new Map<string, number>();
  /** In front of a gate that is a way in and out: whoever waits there would be in the way of the other. */
  private shared(u: number, v: number): boolean {
    return this.d.gates.some((g) => Math.abs(g.u - u) + Math.abs(g.v - v) < 22 && this.streets.some((s) => s.gate === g.id && s.way === 'in') && this.streets.some((s) => s.gate === g.id && s.way === 'out'));
  }
  private gate(id: string) {
    return this.d.gates.find((g) => g.id === id)!;
  }
  /** A street's lanes as corners, and the way between them and a gate: turns off where the gate's line crosses the lanes. */
  private road(s: Street): Vertex[] {
    let r = this.roads.get(s.id);
    if (!r) this.roads.set(s.id, (r = this.along(s)));
    return r;
  }
  private readonly roads = new Map<string, Vertex[]>();
  private along(s: Street): Vertex[] {
    const g = this.gate(s.gate), out: Vertex[] = [], [gu, gv] = g.out, into = s.way === 'in';
    const put = (p: P2, r = 9) => out.push({ u: p[0], v: p[1], k: -1, part: PART.street, r });
    let all = s.lanes.flatMap((id) => this.lanes.get(id)!);
    if (s.via) {
      const v = s.via, end = into ? v[0]! : v[v.length - 1]!, far = all.filter((p) => Math.hypot(p[0] - end[0], p[1] - end[1]) > 7);
      all = into ? [...far, ...v] : [...v, ...far];
    }
    else {
      let x: P2 | null = null, at = 0;
      for (let i = 0; i + 1 < all.length && !x; i++) {
        const j = into ? all.length - 2 - i : i, p = all[j]!, q = all[j + 1]!, [du, dv] = [q[0] - p[0], q[1] - p[1]], d = du * gv - dv * gu;
        if (Math.abs(d) < 0.3 * Math.hypot(du, dv)) continue;
        const t = ((g.u - p[0]) * gv - (g.v - p[1]) * gu) / d, far = 16 / Math.hypot(du, dv);
        if (t > (j ? -0.01 : -far) && t < (j + 2 < all.length ? 1.01 : 1 + far)) (x = [p[0] + du * t, p[1] + dv * t]), (at = j);
      }
      if (!x) throw new Error(`garage traffic: ${s.id} never passes ${s.gate}`);
      const c = x, near = (p: P2) => Math.hypot(p[0] - c[0], p[1] - c[1]) < 9;
      all = into ? [...all.slice(0, at + 1).filter((p, i) => !i || !near(p)), c] : [c, ...all.slice(at + 1).filter((p, i, l) => i === l.length - 1 || !near(p))];
    }
    if (into) all.forEach((p, i) => put(p, i === all.length - 1 || s.via ? 6.5 : 9));
    else all.forEach((p, i) => put(p, i && !s.via ? 9 : gu < 0 ? 5 : 6));
    return out;
  }

  /** From a street into a bay. `shut` as in search(). Null: no way at the moment. */
  wayIn(street: Street, b: Bay, size: Size, lean: Lean, shut: ReadonlySet<number> = NONE): Path | null {
    return this.shorter(b, (dir) => this.past(this.into(street, b, size, lean, shut, dir), size, b));
  }
  private shorter(b: Bay, way: (dir?: 1 | -1) => Path | null): Path | null {
    if (!b.end) return way();
    const [p, q] = [way(1), way(-1)];
    return p && q ? (p.s[p.n - 1]! <= q.s[q.n - 1]! ? p : q) : p ?? q;
  }
  private into(street: Street, b: Bay, size: Size, lean: Lean, shut: ReadonlySet<number>, dir?: 1 | -1): Path | null {
    const g = this.gate(street.gate), v0 = this.road(street);
    const goal = this.goal(b, size, lean, dir);
    if (!goal) return null;
    if (Math.abs(g.out[0]) > 0) {
      // onto the deck: like an aisle that ends there
      const deck = g.out[0] > 0 ? 'E0' : 'W1', end = g.out[0] > 0 ? 1 : -1;
      if (b.end === end && this.bayDeck(b) === deck && (goal.f.dir > 0 ? b.v - g.v : g.v - b.v) > TURN + goal.need) return this.trace([...v0, { u: goal.f.lane, v: g.v, k: b.level, part: PART.deck, r: TURN }, ...goal.tail]);
      const list = this.search(this.aisles.flatMap((a, i): [number, number][] => (this.deckOf(a, -a.dir) === deck ? [[i, Math.abs(a.v - g.v)]] : [])), goal.from, shut);
      if (!list) return null;
      const a = this.aisles[list[0]!]!, near = Math.abs(a.v - g.v) < 2 * TURN, lane = list.length === 1 && this.soon(goal) ? end * OUTER : this.laneOver(end, Math.sign(a.v - g.v));
      const into: Vertex[] = near ? [{ u: g.u - end * 9, v: g.v, k: 0, part: PART.deck, r: 9 }, { ...this.inAisle(list[0]!, end * 47, this.first(list, goal)), r: 9 }]
        : [{ u: lane, v: g.v, k: 0, part: PART.deck, r: TURN }, { ...this.inAisle(list[0]!, lane, this.first(list, goal)), r: TURN }];
      return this.trace([...v0, ...into, ...this.through(list, goal)]);
    }
    // from the side straight into an aisle
    const i = this.aisles.findIndex((a) => a.level === 0 && Math.abs(a.v - g.v) < 9);
    const list = this.search([[i, 45 + g.u * this.aisles[i]!.dir]], (a) => (a === i && b.aisle === i && (b.u - g.u) * this.aisles[i]!.dir < 14 ? null : goal.from(a)), shut);
    if (!list) return null;
    return this.trace([...v0, { ...this.inAisle(i, g.u, this.first(list, goal)), r: TURN }, ...this.through(list, goal)]);
  }

  /** From a bay out to a street: back out first. */
  wayOut(b: Bay, street: Street, size: Size, lean: Lean, shut: ReadonlySet<number> = NONE): Path | null {
    return this.shorter(b, (dir) => this.past(this.outOf(b, street, size, lean, shut, dir), size, b));
  }
  private outOf(b: Bay, street: Street, size: Size, lean: Lean, shut: ReadonlySet<number>, dir?: 1 | -1): Path | null {
    const f = this.fit(b, size, dir);
    const end = this.parked(b, size, lean), into = f && this.entry(b, f, end);
    if (!f || !into) return null;
    const back = reversed(into), u = into.u[0]!, v = into.v[0]!;
    const start: Vertex = b.aisle >= 0 ? this.inAisle(b.aisle, u, f.lane) : { u: f.lane, v, k: this.over(b, v), part: PART.deck };
    let on: Vertex[] | null;
    if (b.aisle >= 0) on = this.onward(start, b.aisle, u, street, shut, true);
    else {
      const deck = this.bayDeck(b), g = this.gate(street.gate), ahead = (to: number) => (to - v) * f.dir;
      if (deck === 'E0' && street.gate === 'gate-north' && f.dir > 0 && ahead(30) > 1) on = [start, ...this.toGate(f.lane, street)];
      else if (deck === 'W1' && street.gate === 'gate-west' && ahead(g.v) > TURN + 0.5) on = [start, { u: f.lane, v: g.v, k: 0, part: PART.deck, r: TURN }, ...this.road(street)];
      else {
        const list = this.search(this.aisles.flatMap((a, i): [number, number][] => (this.deckOf(a, -a.dir) === deck && ahead(a.v) > TURN + 0.5 ? [[i, ahead(a.v)]] : [])), this.leaving(street), shut);
        on = list && [start, { ...this.inAisle(list[0]!, f.lane), r: TURN }, ...this.rest(list, street)];
      }
    }
    return on && joined([back, this.trace(on)]);
  }

  /** From somewhere in an aisle to a bay or a street. */
  wayOn(aisle: number, u: number, lane: number, to: { street: Street; size: Size } | { bay: Bay; size: Size; lean: Lean }, shut: ReadonlySet<number> = NONE): Path | null {
    return 'street' in to ? this.past(this.on(aisle, u, lane, to, shut), to.size, this.bays[0]) : this.shorter(to.bay, (dir) => this.past(this.on(aisle, u, lane, to, shut, dir), to.size, to.bay));
  }
  private on(aisle: number, u: number, lane: number, to: { street: Street; size: Size } | { bay: Bay; size: Size; lean: Lean }, shut: ReadonlySet<number>, way?: 1 | -1): Path | null {
    const start = this.inAisle(aisle, u, lane);
    if ('street' in to) {
      const on = this.onward(start, aisle, u, to.street, shut, false);
      return on && this.trace(on);
    }
    const goal = this.goal(to.bay, to.size, to.lean, way), dir = this.aisles[aisle]!.dir;
    if (!goal) return null;
    const list = this.search([[aisle, 0]], (a) => (a === aisle && to.bay.aisle === a && (to.bay.u - u) * dir < 12 ? null : goal.from(a)), without(shut, aisle));
    if (!list || (list.length > 1 && shut.has(list[1]!))) return null;
    // back to the middle first: beside it there is no room all along the aisle
    const mid = this.aisles[aisle]!.v, room = 40 - u * dir;
    if (list.length > 1 && Math.abs(lane - mid) > 0.01 && room > 4) return this.trace([start, { ...this.inAisle(aisle, u + dir * 0.6, lane), r: 20 }, { ...this.inAisle(aisle, u + dir * (0.6 + Math.min(9, room - 1)), mid), r: 20 }, ...this.through(list, goal, mid)]);
    return this.trace([start, ...this.through(list, goal, lane)]);
  }

  /** Ways that lead to a place in an aisle, from where a car can still take another aisle: whoever cannot go on backs up along one. */
  before(aisle: number, u: number, lane: number, size: Size, shut: ReadonlySet<number> = NONE): { path: Path; aisle: number }[] {
    const b = this.aisles[aisle]!, off = Math.abs(lane - b.v) > 0.01, out: { path: Path; aisle: number }[] = [];
    if (u * b.dir < (off ? -28 : -38)) return out;
    const end: Vertex[] = off ? [{ ...this.inAisle(aisle, u - b.dir * 9.6), r: 20 }, { ...this.inAisle(aisle, u - b.dir * 0.6, lane), r: 20 }, this.inAisle(aisle, u, lane)] : [this.inAisle(aisle, u)];
    this.aisles.forEach((a, i) => {
      if (i === aisle || shut.has(i) || this.deckOf(a, a.dir) !== this.deckOf(b, -b.dir)) return;
      // it has to be able to wait there, and to turn off again
      const path = this.past(this.trace([this.inAisle(i, a.dir * 34), ...this.cross(i, aisle, a.v, b.v), ...end]), size, this.bays[0]);
      if (path?.hold[0]) out.push({ path, aisle: i });
    });
    return out.sort((p, q) => p.path.s[p.path.n - 1]! - q.path.s[q.path.n - 1]!);
  }

  private onward(start: Vertex, aisle: number, u: number, street: Street, shut: ReadonlySet<number>, short: boolean): Vertex[] | null {
    const dir = this.aisles[aisle]!.dir, g = this.gate(street.gate);
    const over = this.leaving(street);
    // the gate in this very aisle may already lie behind
    const past = g.out[1] < 0 && (g.u - u) * dir < (short ? TURN + 1 : 12);
    const list = this.search([[aisle, 0]], (a) => (a === aisle && past ? null : over(a)), without(shut, aisle));
    if (!list) return null;
    // back to the middle, if the aisle goes on long enough
    const a = this.aisles[aisle]!, end = list.length === 1 && g.out[1] < 0 ? g.u - dir * (TURN + 0.5) : dir * 40, room = (end - u) * dir - 0.6, long = Math.min(9, room);
    if (Math.abs(start.v - a.v) < 0.01 || room < 3) return [start, ...this.rest(list, street, start.v)];
    return [start, { ...this.inAisle(aisle, u + dir * 0.6, start.v), r: 20 }, { ...this.inAisle(aisle, u + dir * (0.6 + long), a.v), r: 20 }, ...this.rest(list, street)];
  }
  private leaving(street: Street): (aisle: number) => number | null {
    const g = this.gate(street.gate);
    return (i) => {
      const a = this.aisles[i]!;
      if (g.out[1] < 0) return a.level === 0 && Math.abs(a.v - g.v) < 9 ? 45 - g.u * a.dir : null;
      return this.deckOf(a, a.dir) === (g.id === 'gate-west' ? 'W1' : 'E0') ? 90 + Math.abs(a.v - g.v) : null;
    };
  }
  /** Onto the outer lane and out through the north gate. */
  private toGate(lane: number, street: Street): Vertex[] {
    const g = this.gate(street.gate);
    return [{ u: lane, v: 30, k: 0, part: PART.deck, r: 6 }, { u: g.u - ASTRIDE, v: 38, k: 0, part: PART.deck, r: 6 }, ...this.road(street)];
  }
  /** All corners after the first aisle of `list`, up to the street. */
  private rest(list: number[], street: Street, lane = this.aisles[list[0]!]!.v): Vertex[] {
    const out: Vertex[] = [], g = this.gate(street.gate);
    list.forEach((a, n) => {
      const from = n ? this.aisles[a]!.v : lane;
      if (n + 1 < list.length) return void out.push(...this.cross(a, list[n + 1]!, from, this.aisles[list[n + 1]!]!.v));
      const x = this.aisles[a]!, road = this.road(street);
      if (g.out[1] < 0) out.push({ u: g.u, v: from, k: 0, part: PART.deck, r: TURN });
      else if (g.id === 'gate-west') out.push({ u: this.laneOver(-1, Math.sign(g.v - x.v)), v: from, k: x.level, part: PART.deck, r: TURN }, { u: this.laneOver(-1, Math.sign(g.v - x.v)), v: g.v, k: 0, part: PART.deck, r: TURN });
      else if (x.v > 30) out.push({ u: g.u - ASTRIDE, v: from, k: 0, part: PART.deck, r: TURN });
      else return void out.push({ u: OUTER, v: from, k: 0, part: PART.deck, r: TURN }, ...this.toGate(OUTER, street));
      out.push(...road);
    });
    return out;
  }

  private bayDeck(b: Bay): string {
    return b.end > 0 ? `E${b.level}` : `W${b.v > 0 ? b.level : b.level + 1}`;
  }
  private goal(b: Bay, size: Size, lean: Lean, dir?: 1 | -1) {
    const f = this.fit(b, size, dir), w = f && this.corners(b, f, this.parked(b, size, lean));
    if (!f || !w) return null;
    const { need } = w;
    const deck = this.bayDeck(b);
    return {
      f, need, bay: b,
      tail: w.list,
      from: (i: number): number | null => {
        const a = this.aisles[i]!;
        if (b.aisle >= 0) return i === b.aisle ? 45 + b.u * a.dir : null;
        const d = (b.v - a.v) * f.dir;
        return this.deckOf(a, a.dir) === deck && d > TURN + need ? 90 + d : null;
      },
    };
  }
  /** Which line to take in the first aisle: the one that leads into the bay if it is in this aisle. */
  private first(list: number[], goal: NonNullable<ReturnType<Ways['goal']>>): number {
    return list.length === 1 && this.soon(goal, true) ? goal.f.lane : this.aisles[list[0]!]!.v;
  }
  /** Is this among the first bays of its aisle? `early`: so near its beginning that one turns onto the right line at once. */
  private soon(goal: NonNullable<ReturnType<Ways['goal']>>, early = false): boolean {
    const { aisle } = goal.bay;
    return aisle >= 0 && (goal.tail[0]!.u * this.aisles[aisle]!.dir) - goal.need < (early ? EARLY : TURN - INNER + 0.2);
  }
  private through(list: number[], goal: NonNullable<ReturnType<Ways['goal']>>, lane = this.first(list, goal)): Vertex[] {
    const out: Vertex[] = [], b = goal.bay;
    list.forEach((a, n) => {
      const from = n ? this.first(list.slice(n), goal) : lane;
      if (n + 1 < list.length) return void out.push(...this.cross(a, list[n + 1]!, from, this.first(list.slice(n + 1), goal), n + 2 === list.length && this.soon(goal)));
      if (b.aisle < 0) out.push({ u: goal.f.lane, v: from, k: this.aisles[a]!.level, part: PART.deck, r: TURN });
      else if (Math.abs(from - goal.f.lane) > 0.01) {
        // change over to the line that leads in
        const x = goal.tail[0]!, d = this.aisles[a]!.dir;
        const back = out[out.length - 1], room = (x.u - (back && back.aisle === a ? back.u : n ? -d * 41 : -d * 47)) * d - goal.need, long = Math.max(3, Math.min(9, room - 2.5));
        out.push({ ...this.inAisle(a, x.u - d * (goal.need + 1.2 + long), from), r: 20 }, { ...this.inAisle(a, x.u - d * (goal.need + 1.2), goal.f.lane), r: 20 });
      }
      out.push(...goal.tail);
    });
    return out;
  }

  /** Lines and arcs through corners, as poses. A corner's `part` begins there; its arc belongs to the deck or the bay it leads to. */
  private trace(vs: Vertex[]): Path {
    const list = vs.filter((p, i) => !i || Math.hypot(p.u - vs[i - 1]!.u, p.v - vs[i - 1]!.v) > 0.05), n = list.length;
    const dir = list.map((p, i) => { const q = list[Math.min(n - 1, i + 1)]!, o = list[Math.min(n - 2, i)]!; return Math.atan2(q.v - o.v, q.u - o.u); });
    const long = list.map((p, i) => (i + 1 < n ? Math.hypot(list[i + 1]!.u - p.u, list[i + 1]!.v - p.v) : 0));
    // how much of the lines before and after a corner its arc takes
    const cut = list.map((p, i) => (i && i + 1 < n ? (p.r ?? TURN) * Math.tan(Math.abs(angle(dir[i]! - dir[i - 1]!)) / 2) : 0));
    for (let round = 0; round < 3; round++) for (let i = 0; i + 1 < n; i++) {
      const over = cut[i]! + cut[i + 1]!;
      if (over <= long[i]!) continue;
      const half = long[i]! / 2;
      if (list[i]!.part === PART.bay && list[i + 1]!.part !== PART.bay) cut[i + 1] = Math.max(0, long[i]! - cut[i]!);
      else if (list[i + 1]!.part === PART.bay && list[i]!.part !== PART.bay) cut[i] = Math.max(0, long[i]! - cut[i + 1]!);
      else if (cut[i]! < half) cut[i + 1] = long[i]! - cut[i]!;
      else if (cut[i + 1]! < half) cut[i] = long[i]! - cut[i + 1]!;
      else cut[i] = cut[i + 1] = half;
    }
    const U: number[] = [], V: number[] = [], A: number[] = [], K: number[] = [], Q: number[] = [], B: number[] = [], I: number[] = [], S: number[] = [];
    const put = (u: number, v: number, a: number, k: number, part: number, bend: number, aisle: number) => {
      if (U.length) S.push(S[S.length - 1]! + Math.hypot(u - U[U.length - 1]!, v - V[V.length - 1]!));
      else S.push(0);
      U.push(u), V.push(v), A.push(a), K.push(k), Q.push(part), B.push(bend), I.push(aisle);
    };
    /** The level on the way over a deck where two halves meet, and none outside. */
    const [u0, u1, v0, v1] = this.d.bounds;
    const levelAt = (u: number, v: number, p: Vertex, q: Vertex) => {
      if (u < u0 || u > u1 || v < v0 || v > v1) return -1;
      const x = p.k < 0 ? q : p;
      return u > -45 || x.u > -45 || v > 0 === x.v > 0 ? Math.max(0, x.k) : v > 0 ? x.k + 1 : x.k - 1;
    };
    for (let i = 0; i + 1 < n; i++) {
      const p = list[i]!, q = list[i + 1]!, a = dir[i]!, c = Math.cos(a), s = Math.sin(a), from = cut[i]!, to = long[i]! - cut[i + 1]!;
      const m = Math.max(1, Math.ceil((to - from) / (p.part === PART.street && p.k < 0 && q.k < 0 ? 2 * STEP : STEP)));
      const aisle = p.part === PART.aisle ? p.aisle! : -1;
      for (let j = i && from > 0 ? 1 : 0; j <= m; j++) {
        if (to - from < 1e-6 && j) break;
        const t = from + ((to - from) * j) / m, u = p.u + c * t, v = p.v + s * t;
        put(u, v, a, levelAt(u, v, p, q), p.part, 0, aisle);
      }
      const next = i + 2 < n ? angle(dir[i + 1]! - a) : 0;
      if (cut[i + 1]! <= 0.01 || Math.abs(next) < 1e-6) {
        if (Math.abs(next) > 0.01) B[B.length - 1] = 9; // no room to turn: nobody can drive this
        continue;
      }
      const r = cut[i + 1]! / Math.tan(Math.abs(next) / 2), side = Math.sign(next), arc = r * Math.abs(next), e = Math.max(2, Math.ceil(arc / STEP));
      const x = p.u + c * to - s * side * r, y = p.v + s * to + c * side * r;
      const part = q.part === PART.aisle ? (p.part === PART.aisle ? PART.aisle : p.part) : q.part;
      for (let j = 1; j <= e; j++) {
        const h = a + (next * j) / e, u = x + Math.sin(h) * side * r, v = y - Math.cos(h) * side * r;
        put(u, v, h, levelAt(u, v, q, p), part, side / r, -1);
      }
    }
    const N = U.length, hold = new Uint8Array(N);
    for (let i = 0; i < N; i++) if (K[i]! <= 0 && Q[i] !== PART.bay && this.d.gates.some((g) => Math.abs(g.out[0] * (U[i]! - g.u) + g.out[1] * (V[i]! - g.v)) < 6 && Math.abs(g.out[1] * (U[i]! - g.u) - g.out[0] * (V[i]! - g.v)) < g.width / 2)) (Q[i] = PART.gate), (I[i] = -1);
    const [near, far] = [1.25, 4.6]; // tail and nose from the rear axle, a pickup's
    const { cross, lights } = this.junctions(U, V, S, Q, near, far);
    for (let i = 0; i < N; i++) {
      if (B[i]) continue;
      if (Q[i] === PART.aisle) {
        const d = this.aisles[I[i]!]!.dir;
        hold[i] = U[i]! * d - near > -ROOM && U[i]! * d + far < ROOM ? 1 : 0;
      } else if (Q[i] === PART.street || Q[i] === PART.gate) {
        if (K[i]! >= 0 || cross[i] || this.shared(U[i]!, V[i]!)) continue;
        // not with the nose in a turn
        let ok = 1;
        for (let j = i; j < N && S[j]! - S[i]! < far + 0.5; j++) if (Math.abs(B[j]!) > 0.08 || Q[j]! > PART.gate) ok = 0;
        hold[i] = ok;
      }
    }
    return { n: N, s: Float64Array.from(S), u: Float64Array.from(U), v: Float64Array.from(V), a: Float64Array.from(A), k: Int8Array.from(K), part: Uint8Array.from(Q), gear: new Int8Array(N).fill(1), hold, bend: Float32Array.from(B), aisle: Int16Array.from(I), lights };
  }
  /** Which poses are over a junction, and where to wait for its signal. */
  private junctions(U: number[], V: number[], S: number[], Q: number[], near: number, far: number): { cross: Uint8Array; lights: Light[] } {
    const cross = new Uint8Array(U.length), lights: Light[] = [];
    const nearest = (p: P2) => {
      let at = -1, least = 3;
      for (let i = 0; i < U.length; i++) if (Q[i] === PART.street) {
        const d = Math.hypot(U[i]! - p[0], V[i]! - p[1]);
        if (d < least) (least = d), (at = i);
      }
      return at;
    };
    for (const c of this.crossings.values()) {
      if (Math.hypot(c.to[0] - c.from[0], c.to[1] - c.from[1]) < 6) continue;
      const a = nearest(c.from), b = nearest(c.to);
      if (a < 0 || b <= a) continue;
      for (let i = 0; i < U.length; i++) if (S[i]! + far > S[a]! && S[i]! - near < S[b]!) cross[i] = 1;
      if (!c.junction) continue;
      let at = a;
      while (at > 0 && S[at]! + far + 0.4 > S[a]!) at--;
      if (at > 0) lights.push({ at, junction: c.junction, phase: c.phase });
    }
    return { cross, lights: lights.sort((p, q) => p.at - q.at) };
  }
}
const NONE: ReadonlySet<number> = new Set();
const without = (s: ReadonlySet<number>, x: number): ReadonlySet<number> => (s.has(x) ? new Set([...s].filter((y) => y !== x)) : s);

/** The same poses from the last to the first: backwards. */
export function reversed(p: Path, from = 0, to = p.n - 1): Path {
  const n = to - from + 1, pick = <T extends Float64Array | Float32Array | Int8Array | Uint8Array | Int16Array>(a: T): T => a.slice(from, to + 1).reverse() as T;
  const s = new Float64Array(n);
  for (let i = 0; i < n; i++) s[i] = p.s[to]! - p.s[to - i]!;
  return { n, s, u: pick(p.u), v: pick(p.v), a: pick(p.a), k: pick(p.k), part: pick(p.part), gear: new Int8Array(n).fill(-1), hold: pick(p.hold), bend: pick(p.bend), aisle: pick(p.aisle) };
}
/** The first poses of a path. */
export function head(p: Path, to: number): Path {
  const n = to + 1;
  return { n, s: p.s.slice(0, n), u: p.u.slice(0, n), v: p.v.slice(0, n), a: p.a.slice(0, n), k: p.k.slice(0, n), part: p.part.slice(0, n), gear: p.gear.slice(0, n), hold: p.hold.slice(0, n), bend: p.bend.slice(0, n), aisle: p.aisle.slice(0, n), lights: p.lights?.filter((l) => l.at < n) };
}
/** One after the other. The end of one is the start of the next. */
export function joined(ps: readonly Path[]): Path {
  const n = ps.reduce((k, p) => k + p.n, 0);
  const out: Path = { n, s: new Float64Array(n), u: new Float64Array(n), v: new Float64Array(n), a: new Float64Array(n), k: new Int8Array(n), part: new Uint8Array(n), gear: new Int8Array(n), hold: new Uint8Array(n), bend: new Float32Array(n), aisle: new Int16Array(n) };
  let at = 0, far = 0;
  out.lights = [];
  for (const p of ps) {
    for (const l of p.lights ?? []) out.lights.push({ ...l, at: l.at + at });
    for (const key of ['u', 'v', 'a', 'k', 'part', 'gear', 'hold', 'bend', 'aisle'] as const) out[key].set(p[key], at);
    for (let i = 0; i < p.n; i++) out.s[at + i] = far + p.s[i]!;
    at += p.n;
    far += p.s[p.n - 1]!;
  }
  return out;
}
