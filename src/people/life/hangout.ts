/**
 * Places people go to for an hour, not for a counter: lanes and pool tables, reading desks, study rooms, and the regulars
 * who are always there. A party takes a whole place, so nobody ever sits down at a stranger's table; which place, and how
 * many are in use at an hour, is in public/data/people/hangouts.json. New places and regulars are entries there.
 *
 * Every place has its own party after party, worked out ahead like in scene.ts: a list of visits. Pure and seeded.
 */
import type { Space } from '../../interiors/space';
import type { UV } from '../../interiors/types';
import { place as local } from '../../interiors/frame';
import { inRing } from '../../interiors/floors';
import type { Among } from '../clothes';
import { between, chance, pickBy, word } from './chance';
import { type Days, line } from './day';
import type { Ledger } from './lesson';
import { type Field, RoomMap } from './room';
import { type Act, EASE, type Left, type Outdoors, type Outside, type Play, type Stage, type Visit, stageOf } from './scene';
import type { Mix } from './zones';

/** A line at a counter: whoever pays for the party stands in it first. */
export interface LineFile {
  /** Spots of the building's file, or [u, v, yaw]; the front first. */
  spots: (string | [number, number, number])[];
  seconds: [number, number];
  moves: Mix;
  front: Mix;
  /** What they carry from there. */
  gives?: Record<string, number>;
}
export interface SetFile {
  /** sit: that is all. bowl, pool: by turns. stand: at given spots. browse: from one given spot to another, then to the till. */
  play: 'sit' | 'bowl' | 'pool' | 'stand' | 'browse';
  rooms: string[];
  /** Furniture that makes one place, and the seats that belong to it when they are this near. No table: every seat is a place. */
  tables?: string[];
  seats?: string[];
  reach?: number;
  /** browse: how many spots one looks at, and how many of them buy something. */
  stops?: [number, number];
  buy?: number;
  /** stand, browse: [u, v, yaw]. */
  spots?: [number, number, number][];
  way: string;
  hours: [number, number];
  /** Share of the places in use by hour. */
  load: [number, number][];
  /** Weights of a party of 1, 2, 3... */
  party: number[];
  minutes: [number, number];
  /** Fills from here on, and how much that counts against keeping away from others. */
  near?: UV;
  apart?: number;
  line?: string;
  moves: Mix;
  /** By share: what one has in front of them, and what they do then. */
  things?: { thing: string | null; weight: number; moves?: Mix }[];
  turns?: boolean;
  say?: string;
  type?: string;
}
export interface Regular {
  type: string;
  way: string;
  hours: [number, number];
  /** [u, v, yaw] on foot, or the seat of this furniture next to a point. */
  at?: [number, number, number];
  seat?: { item: string; near: UV };
  /** Round and round, minutes each. */
  steps: { moves: Mix; for: [number, number]; at?: [number, number, number]; say?: string }[];
  thing?: string;
  has?: string;
  /** Behind a counter with no way through: there from the first to the last minute. */
  post?: boolean;
  /** Came together: twins of one entry count as a party. */
  party?: string;
}
export interface HangoutPlace {
  building: string;
  data: string;
  rooms: string[];
  doors: string[];
  /** Where people come in and leave: a point inside, and the building's door if it leads outdoors. */
  ways: Record<string, { at: UV; door?: string }>;
  lines?: Record<string, LineFile>;
  sets: Record<string, SetFile>;
  regulars?: Record<string, Regular>;
  /** Always there. */
  props?: { thing: string; at: [number, number, number]; up?: number }[];
}
export interface HangoutFile {
  version: number;
  apart: number;
  places: Record<string, HangoutPlace>;
}

interface Seat {
  u: number;
  v: number;
  /** Where one stands before sitting down. */
  stand: UV;
  yaw: number;
  lift: number;
  item: string;
}
/** What one party has to itself. */
interface Spot {
  id: string;
  set: string;
  u: number;
  v: number;
  yaw: number;
  seats: Seat[];
  free: number;
}
/** A ball on its way. */
interface Roll {
  left: Left;
  a: UV;
  b: UV;
}

const DOWN = 1.9, UP = 1.7;
const CHAIR = 0.45;
const STROLL = 1.15;
const K = Object.fromEntries(['party', 'who', 'long', 'pick', 'lag', 'thing', 'lean', 'step', 'serve', 'turn', 'shot', 'gap', 'pace', 'gives', 'seat', 'goes'].map((k) => [k, word(`hang ${k}`)])) as Record<string, number>;
const far = (a: UV, b: UV) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const length = (list: readonly UV[]) => list.reduce((n, p, i) => (i ? n + far(list[i - 1]!, p) : 0), 0);

/** Nearest a way comes to a point. */
export function closest(way: readonly UV[], p: UV): number {
  let best = Infinity;
  for (let i = 1; i < way.length; i++) {
    const [a, b] = [way[i - 1]!, way[i]!];
    const [du, dv] = [b[0] - a[0], b[1] - a[1]];
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * du + (p[1] - a[1]) * dv) / (du * du + dv * dv || 1)));
    best = Math.min(best, Math.hypot(p[0] - a[0] - du * t, p[1] - a[1] - dv * t));
  }
  return best;
}

/** One person of a party, written down act by act. */
class Track {
  readonly acts: Act[] = [];
  t = 0;
  u = 0;
  v = 0;
  yaw = 0;
  seat: Seat | null = null;
  thing: string | null = null;
  constructor(
    readonly who: number,
    public pace: number,
    readonly has: string | null,
  ) {}
  add(a: Partial<Act> & Pick<Act, 't1' | 'how'>): void {
    this.acts.push({ t0: this.t, u: this.u, v: this.v, yaw: this.yaw, u0: this.u, v0: this.v, lift: 0, thing: this.thing, ...(this.has ? { has: this.has } : {}), ...a });
    const b = this.acts[this.acts.length - 1]!;
    [this.t, this.u, this.v, this.yaw] = [b.t1, b.u, b.v, b.yaw];
  }
  /** Stays until then; nothing if that is over already. */
  stay(until: number, moves: Mix, more: Partial<Act> = {}): void {
    if (until - this.t < 0.02) return;
    const last = this.acts[this.acts.length - 1];
    // The same goes on: no new act for that.
    if (last?.how === 'stay' && last.moves === moves && last.say === more.say && !more.look && !last.look) return void (last.t1 = this.t = until);
    this.add({ how: 'stay', t1: until, moves, ...(this.seat ? { seat: this.seat.item, lift: this.seat.lift } : {}), ...more });
  }
  down(s: Seat): void {
    this.add({ how: 'down', t1: this.t + DOWN, u: s.u, v: s.v, yaw: s.yaw, lift: s.lift, seat: s.item });
    this.seat = s;
  }
  up(): void {
    const s = this.seat!;
    this.add({ how: 'up', t1: this.t + UP, u: s.stand[0], v: s.stand[1], yaw: s.yaw, lift: s.lift, seat: s.item });
    this.seat = null;
  }
  /** Along corners inside the room. */
  go(course: UV[], yaw: number, gait?: string): void {
    const end = course[course.length - 1]!;
    const long = length([[this.u, this.v], ...course]);
    if (long < 0.02) return;
    this.add({ how: 'walk', t1: this.t + long / STROLL + EASE, u: end[0], v: end[1], yaw, course: course.slice(0, -1), ...(gait ? { gait } : {}) });
  }
}

export function checkHangouts(f: HangoutFile, moves: Record<string, { seat?: boolean }>, things: readonly string[], types: readonly string[]): string[] {
  const bad: string[] = [];
  for (const [id, p] of Object.entries(f.places)) {
    const known = (at: string, m: Mix, seat?: boolean) => {
      for (const k of Object.keys(m)) if (!moves[k]) bad.push(`${id}.${at}: no move "${k}"`);
        else if (seat !== undefined && !!moves[k]!.seat !== seat) bad.push(`${id}.${at}: "${k}" does not go with ${seat ? 'a seat' : 'standing'}`);
    };
    const thing = (at: string, t?: string | null) => void (t && !things.includes(t) && bad.push(`${id}.${at}: no thing "${t}"`));
    for (const [k, s] of Object.entries(p.sets)) {
      known(k, s.moves, s.play === 'sit' || s.play === 'bowl');
      if (!p.ways[s.way]) bad.push(`${id}.${k}: no way "${s.way}"`);
      if (s.line && !p.lines?.[s.line]) bad.push(`${id}.${k}: no line "${s.line}"`);
      for (const r of s.rooms) if (!p.rooms.includes(r)) bad.push(`${id}.${k}: room "${r}" is not one of the place`);
      if (s.type && !types.includes(s.type)) bad.push(`${id}.${k}: no type "${s.type}"`);
      for (const o of s.things ?? []) {
        thing(k, o.thing);
        if (o.moves) known(k, o.moves, true);
      }
    }
    for (const [k, l] of Object.entries(p.lines ?? {})) {
      known(k, l.moves, false);
      known(k, l.front, false);
      for (const t of Object.keys(l.gives ?? {})) thing(k, t);
    }
    for (const [k, r] of Object.entries(p.regulars ?? {})) {
      if (!types.includes(r.type)) bad.push(`${id}.${k}: no type "${r.type}"`);
      if (!p.ways[r.way]) bad.push(`${id}.${k}: no way "${r.way}"`);
      if (!r.at === !r.seat) bad.push(`${id}.${k}: needs a place to stand or a seat`);
      thing(k, r.thing);
      thing(k, r.has);
      for (const s of r.steps) known(k, s.moves, !!r.seat);
    }
    for (const o of p.props ?? []) thing('props', o.thing);
  }
  return bad;
}

export class Hangouts implements Play {
  readonly visits: Visit[] = [];
  readonly left: Left[] = [];
  readonly stage: Stage;
  readonly map: RoomMap;
  readonly spots: Spot[] = [];
  /** Furniture nobody can get to, by kind: for the report. */
  readonly shut: Record<string, number> = {};
  readonly place: HangoutPlace;
  private readonly rolls: Roll[] = [];
  private readonly ways = new Map<string, Field>();
  /** When somebody is in a way. */
  private readonly passing = new Map<string, number[]>();
  /** When each one of a line is done, in order. */
  private readonly served = new Map<string, number[]>();
  private readonly idle: { who: number; from: number; to: number }[] = [];
  private extra = 0;

  constructor(
    readonly space: Space,
    private readonly file: HangoutFile,
    readonly id: string,
    private readonly days: Days,
    private readonly outdoors: Outdoors | null,
    private readonly ledger: Ledger,
    /** First number for people who are in nobody's plan. */
    private readonly staff: number,
  ) {
    const p = (this.place = file.places[id]!);
    const { data } = space;
    const spot = new Map(data.spots.map((s) => [s.id, s]));
    const standing: UV[] = Object.values(p.lines ?? {}).flatMap((l) => l.spots.map((s): UV => (typeof s === 'string' ? [spot.get(s)!.p[0], spot.get(s)!.p[1]] : [s[0], s[1]])));
    for (const s of Object.values(p.sets)) for (const [u, v] of s.spots ?? []) standing.push([u, v]);
    for (const r of Object.values(p.regulars ?? {})) for (const a of [r.at, ...r.steps.map((o) => o.at)]) if (a) standing.push([a[0], a[1]]);
    this.map = new RoomMap(space, p.rooms, standing, p.doors);
    this.stage = stageOf(space, this.map, p.rooms[0]!);
    // From outdoors nobody sees them.
    this.stage.near = Object.values(p.ways).some((w) => w.door) ? 60 : 0;
    for (const o of p.props ?? []) this.left.push({ u: o.at[0], v: o.at[1], yaw: o.at[2], lift: o.up ?? 0, thing: o.thing, from: 0, to: 86400 });
  }

  // ---------- places ----------

  private seatsOf(items: readonly string[], rooms: readonly string[]): Seat[] {
    const { data, kit } = this.space;
    const out: Seat[] = [];
    const inside = data.rooms.filter((r) => rooms.includes(r.id));
    for (const item of items)
      for (const row of (data.props[item] ?? []) as number[][]) {
        const [u, v, y, yaw] = row as [number, number, number, number];
        if (!inside.some((r) => y > r.lo - 0.35 && y < r.lo + 0.6 && inRing(r.ring, u, v))) continue;
        for (const s of kit?.items[item]?.spots ?? []) {
          if (s.kind !== 'seat') continue;
          // Some desks have their chair with them; otherwise the row is the seat and the spot is where one gets up to.
          const own = s.p[0] < -0.3;
          const at = own ? local(u, v, yaw, s.p[0], s.p[1]) : ([u, v] as const);
          const marks: UV[] = !own && Math.hypot(s.p[0], s.p[1]) > 0.3 ? [[s.p[0], s.p[1]]] : [[0.05, 0.5], [0.05, -0.5], [-0.55, 0]];
          const stands = marks.map(([a, b]): UV => {
            const q = local(at[0], at[1], yaw, a, b);
            return [q[0], q[1]];
          });
          out.push({ u: at[0], v: at[1], stand: stands.find((q) => this.map.free(q[0], q[1])) ?? stands[0]!, yaw: yaw + s.yawDeg, lift: (s.seat ?? CHAIR) - CHAIR, item });
          break;
        }
      }
    return out;
  }

  private find(name: string, s: SetFile, door: Field): void {
    const { map } = this;
    const reach = (q: Seat) => {
      const ok = map.cell(q.stand[0], q.stand[1], 0.45) >= 0 && Number.isFinite(map.meters(door, q.stand[0], q.stand[1]));
      if (!ok) this.shut[q.item] = (this.shut[q.item] ?? 0) + 1;
      return ok;
    };
    if (s.play === 'stand' || s.play === 'browse') {
      for (const [i, [u, v, yaw]] of (s.spots ?? []).entries()) if (Number.isFinite(map.meters(door, u, v))) this.spots.push({ id: `${name}.${i}`, set: name, u, v, yaw, seats: [], free: 0 });
      return;
    }
    const seats = this.seatsOf(s.seats ?? [], s.rooms).filter(reach);
    if (!s.tables) {
      for (const [i, q] of seats.entries()) this.spots.push({ id: `${name}.${i}`, set: name, u: q.u, v: q.v, yaw: q.yaw, seats: [q], free: 0 });
      return;
    }
    const { data } = this.space;
    const inside = data.rooms.filter((r) => s.rooms.includes(r.id));
    const tables = s.tables.flatMap((t) => ((data.props[t] ?? []) as number[][]).filter((q) => inside.some((r) => q[2]! > r.lo - 0.35 && q[2]! < r.lo + 0.6 && inRing(r.ring, q[0]!, q[1]!))));
    const mine = tables.map((): Seat[] => []);
    for (const q of seats) {
      const [i, d] = tables.reduce(([b, e], t, k) => (Math.hypot(t[0]! - q.u, t[1]! - q.v) < e ? [k, Math.hypot(t[0]! - q.u, t[1]! - q.v)] : [b, e]), [-1, s.reach ?? 1.6]);
      if (i >= 0 && d <= (s.reach ?? 1.6)) mine[i]!.push(q);
    }
    tables.forEach((t, i) => {
      if (s.play === 'pool' || mine[i]!.length) this.spots.push({ id: `${name}.${i}`, set: name, u: t[0]!, v: t[1]!, yaw: t[3]!, seats: mine[i]!, free: 0 });
    });
  }

  // ---------- the day ----------

  async play(rest: () => Promise<void> = async () => {}): Promise<void> {
    const { days, place: p } = this;
    for (const [k, w] of Object.entries(p.ways)) {
      this.ways.set(k, this.map.field(`way:${k}`, w.at[0], w.at[1]));
      await rest();
    }
    for (const [k, s] of Object.entries(p.sets)) {
      this.find(k, s, this.ways.get(s.way)!);
      await rest();
    }
    // Whoever has nothing else to do then, or is in this building by plan.
    for (let who = 0; who < days.people; who++) {
      for (const b of days.plan(who)) if (b.what === 'out' || (b.what !== 'class' && b.place >= 0 && days.places[b.place]!.building === p.building)) this.idle.push({ who, from: b.from, to: b.to });
      if (who % 200 === 0) await rest();
    }
    const { seed } = days.file;
    let n = 0;
    for (const [k, r] of Object.entries(p.regulars ?? {})) this.regular(k, r);
    // Every two minutes a look at each set: too few there, so somebody comes.
    for (let t = 7 * 3600; t < 22 * 3600; t += 120) {
      for (const [k, s] of Object.entries(p.sets)) {
        if (t < s.hours[0] * 3600 || t > s.hours[1] * 3600 - 60 * s.minutes[0]) continue;
        const all = this.spots.filter((o) => o.set === k);
        const want = line(s.load, t / 3600) * all.length;
        const used = all.filter((o) => o.free > t).length;
        if (used >= want || chance(seed, word(k) + t, K.gap! + days.day) > 0.3 + 0.5 * Math.min(1, want - used)) continue;
        const free = all.filter((o) => o.free <= t);
        const spot = this.best(s, free, all, t, word(k) + t);
        if (spot && s.play === 'browse') this.browse(k, s, spot, t + 110 * chance(seed, word(k) + t, K.lag!), word(k) * 3 + t);
        else if (spot) this.party(k, s, spot, t + 110 * chance(seed, word(k) + t, K.lag!), word(k) * 3 + t);
        n++;
      }
      if (n % 5 === 0) await rest();
    }
    this.visits.sort((a, b) => a.acts[0]!.t0 - b.acts[0]!.t0 || a.id - b.id);
    this.left.sort((a, b) => a.from - b.from);
    this.rolls.sort((a, b) => a.left.from - b.left.from);
  }

  /** Nearest to where it is nicest, and not next to others. */
  private best(s: SetFile, free: Spot[], all: Spot[], t: number, key: number): Spot | null {
    const taken = all.filter((o) => o.free > t);
    let best: Spot | null = null, least = Infinity;
    for (const o of free) {
      let cost = 1.5 * chance(this.days.file.seed, key + word(o.id), K.pick!);
      if (s.near) cost += far(s.near, [o.u, o.v]) * 0.35;
      if (s.apart) for (const q of taken) cost += s.apart / Math.max(0.5, far([q.u, q.v], [o.u, o.v]));
      if (cost < least) [least, best] = [cost, o];
    }
    return best;
  }

  /** The moment nearest after `t` when nobody else is in this way. */
  private pass(way: string, t: number): number {
    let list = this.passing.get(way);
    if (!list) this.passing.set(way, (list = []));
    const { apart } = this.file;
    let i = list.findIndex((o) => o > t - apart);
    if (i < 0) i = list.length;
    while (i < list.length && list[i]! - t < apart) {
      t = Math.max(t, list[i]! + apart);
      i++;
    }
    list.splice(i, 0, t);
    return t;
  }

  private someone(from: number, to: number, key: number): number {
    const { idle } = this;
    const first = Math.floor(chance(this.days.file.seed, key, K.who!) * idle.length);
    for (let i = 0; i < Math.min(idle.length, 500); i++) {
      const b = idle[(first + i * 41) % idle.length]!;
      if (b.from > from + 300 || b.to < to - 300 || this.ledger.busy(b.who, from - 500, to + 500)) continue;
      this.ledger.book(b.who, from - 500, to + 500);
      return b.who;
    }
    // Not everybody here goes to school here.
    return this.staff + 100 + this.extra++;
  }

  /** Everybody keeps to the right. */
  private visit(tr: Track, key: string, role: string, type: string, party: number, nth: number, of: number, among: Among[]): void {
    const { seed } = this.days.file;
    this.visits.push({
      id: this.staff * 100 + this.visits.length, who: tr.who, zone: key, role, type, party: this.staff * 100 + party, nth, of, pace: tr.pace, lean: 0.35 + 0.65 * chance(seed, tr.who, K.lean!), wear: null, acts: tr.acts, end: 'done', dress: 20000 + tr.who, among,
    });
  }
  private track(who: number, has: string | null = null): Track {
    return new Track(who, 1.05 + 0.3 * chance(this.days.file.seed, who, K.pace!), has);
  }

  /** In by a way, at `t` or a little later, and over to a point. */
  private enter(tr: Track, way: string, t: number, to: UV, yaw: number): void {
    const f = this.ways.get(way)!, door = this.place.ways[way]!.door;
    const from: Outside = { place: door ? this.road(tr.who) : -1, door: door ?? '', most: door ? 45 : 0 };
    const out = Math.min(from.most!, door ? (this.outdoors?.meters(from) ?? 0) : 0) / tr.pace;
    const at = this.pass(way, t);
    tr.t = at - out;
    tr.add({ how: 'walk', t1: at + this.map.meters(f, to[0], to[1]) / tr.pace + EASE, u: to[0], v: to[1], yaw, u0: f.u, v0: f.v, field: f, back: true, from });
  }
  private leave(tr: Track, way: string): void {
    const f = this.ways.get(way)!, door = this.place.ways[way]!.door;
    const to: Outside = { place: door ? this.road(tr.who) : -1, door: door ?? '', most: door ? 45 : 0 };
    const long = this.map.meters(f, tr.u, tr.v) / tr.pace + EASE;
    const go = this.pass(way, tr.t + long) - long;
    if (go > tr.t + 0.02) tr.add({ how: 'stay', t1: go, moves: WAIT });
    const out = Math.min(to.most!, door ? (this.outdoors?.meters(to) ?? 0) : 0) / tr.pace;
    tr.add({ how: 'walk', t1: tr.t + long + out, u: f.u, v: f.v, yaw: tr.yaw, field: f, back: false, to });
  }
  private road(who: number): number {
    return Math.floor(chance(this.days.file.seed, who, K.goes!) * this.days.places.length);
  }

  private party(name: string, s: SetFile, spot: Spot, t: number, key: number): void {
    const { days } = this, { seed } = days.file;
    const c = (k: string, n = 0) => chance(seed, key, K[k]! + n * 57);
    const most = s.play === 'pool' ? 4 : Math.max(1, spot.seats.length);
    const size = Math.min(most, 1 + s.party.indexOf(pickBy(s.party.slice(0, most), (w) => w, c('party')) ?? s.party[0]!));
    const until = Math.min(s.hours[1] * 3600 - 60, t + 60 * between(s.minutes, c('long')));
    const list = Array.from({ length: size }, (_, i) => this.track(this.someone(t, until, key * 7 + i)));
    // Together they go as fast as the slowest of them.
    const pace = Math.min(...list.map((tr) => tr.pace));
    for (const tr of list) tr.pace = pace;
    const party = this.visits.length;
    // Seats beside each other, or across.
    const seats = [...spot.seats];
    if (seats.length > size) {
      const first = seats[Math.floor(c('seat') * seats.length)]!;
      seats.sort((a, b) => far([a.u, a.v], [first.u, first.v]) - far([b.u, b.v], [first.u, first.v]));
    }
    const homes = s.play === 'pool' ? this.around(spot, WAITS, 12).filter(([u, v]) => !this.clash(spot, [[u, v], [u, v]], t, until + 60)).slice(0, 4) : [];
    if (s.play === 'pool' && homes.length < size) return;
    for (const [u, v] of homes.slice(0, size)) this.claims.push({ spot: spot.id, u: spot.u, v: spot.v, way: [[u, v], [u, v]], t0: t, t1: until + 60 });
    const start: number[] = [];
    list.forEach((tr, i) => {
      const seat = s.play === 'pool' ? null : seats[i % Math.max(1, seats.length)]!;
      const at: UV = s.play === 'pool' ? [homes[i]![0], homes[i]![1]] : seat ? seat.stand : [spot.u, spot.v];
      const yaw = s.play === 'pool' ? homes[i]![2] : (seat?.yaw ?? spot.yaw);
      const l = i === 0 && s.line ? this.place.lines![s.line]! : null;
      if (l) this.queue(tr, s.way, s.line!, l, t + 1.2 * i, key, at, yaw);
      else this.enter(tr, s.way, t + 1.2 * i + 0.6 * c('lag', i), at, yaw);
      if (seat) tr.down(seat);
      start[i] = tr.t;
    });
    const what = list.map((_, i) => pickBy(s.things ?? [], (o) => o.weight, c('thing', i)));
    const more = s.say ? { say: s.say, ...(s.turns ? { turns: true } : {}) } : {};
    const doing = (i: number): Mix => what[i]?.moves ?? s.moves;
    list.forEach((tr, i) => {
      // What came from the counter stays on the table; everything else comes out of the bag.
      if (!tr.thing && what[i]?.thing) tr.thing = what[i]!.thing;
    });
    const others = (m: Mix) => ({ moves: m, more: { ...more } as Partial<Act> });
    if (s.play === 'bowl' && size > 1) this.bowl(spot, list, start, until, s, key);
    else if (s.play === 'pool') this.pool(spot, list, homes, start, until, s, key);
    else
      list.forEach((tr, i) => {
        const o = others(doing(i));
        tr.stay(Math.max(until, tr.t + 60) + (size > 1 ? 1.4 * i : 0), o.moves, o.more);
      });
    // Together, one behind the other.
    let end = 0;
    list.forEach((tr, i) => {
      if (tr.seat) {
        if (tr.thing) tr.thing = null;
        tr.up();
      }
      this.leave(tr, s.way);
      end = Math.max(end, tr.t);
      const type = s.type && (i === 0 || c('step', i) < 0.7) ? s.type : days.typeOf(tr.who);
      this.visit(tr, `${this.id}.${name}`, 'guest', type, party, i, size, [
        { key: `${this.id}:${spot.id}`, from: t - 60, to: tr.t },
        { key: `${this.id}:${name}`, from: t, to: tr.t, loose: true },
      ]);
    });
    // Somebody has to be gone before the next ones come.
    spot.free = Math.max(...list.map((tr) => tr.acts[tr.acts.length - 1]!.t0)) + 25;
  }

  // ---------- lines ----------

  /** Through a line: up to the end of it, on whenever the first one is done, then over to `at` if there is one. Whoever is here already walks there. */
  private queue(tr: Track, way: string, id: string, l: LineFile, t: number, key: number, at: UV | null, yaw = 0): void {
    const { seed } = this.days.file;
    const spots = l.spots.map((q) => {
      if (typeof q !== 'string') return { at: [q[0], q[1]] as UV, yaw: q[2] };
      const o = this.space.data.spots.find((p) => p.id === q)!;
      return { at: [o.p[0], o.p[1]] as UV, yaw: o.yawDeg };
    });
    const here = tr.acts.length > 0;
    const to = (k: number) => this.map.field(`line:${id}:${k}`, spots[k]!.at[0], spots[k]!.at[1]);
    let done = this.served.get(id);
    if (!done) this.served.set(id, (done = []));
    const f = this.ways.get(way)!;
    const walk = (k: number) => (here ? this.map.meters(to(k), tr.u, tr.v) : this.map.meters(f, spots[k]!.at[0], spots[k]!.at[1])) / tr.pace + EASE;
    // No room in the line: they take their time.
    if (done.length >= spots.length) t = Math.max(t, done[done.length - spots.length]! + 3 - walk(spots.length - 1));
    const last = this.joined.get(id) ?? 0;
    const ahead = (when: number) => done.filter((d) => d > when);
    let k = Math.min(spots.length - 1, ahead(t + walk(0)).length);
    t = Math.max(t, last + 1.6 - walk(k));
    k = Math.min(spots.length - 1, ahead(t + walk(k)).length);
    if (here) {
      if (t > tr.t + 0.02) tr.add({ how: 'stay', t1: t, moves: WAIT });
      this.walk(tr, to(k), spots[k]!.at, spots[k]!.yaw);
    } else this.enter(tr, way, t, spots[k]!.at, spots[k]!.yaw);
    this.joined.set(id, tr.t);
    // Whoever left while this one was on the way: the gap closes.
    for (;;) {
      const front = ahead(tr.t)[0];
      if (k === 0) break;
      const now = ahead(tr.t).length;
      if (now >= k) tr.stay(front! + 0.5 + 0.35 * k + 0.4 * chance(seed, tr.who, K.lag! + k), l.moves, { say: 'line' });
      k--;
      tr.add({ how: 'step', t1: tr.t + far([tr.u, tr.v], spots[k]!.at) / 0.72 + EASE, u: spots[k]!.at[0], v: spots[k]!.at[1], yaw: spots[k]!.yaw });
    }
    const end = Math.max(tr.t, (done[done.length - 1] ?? 0) + 1) + between(l.seconds, chance(seed, key, K.serve!));
    tr.stay(end, l.front, { say: 'order' });
    done.push(end);
    if (l.gives) tr.thing = pickBy(Object.entries(l.gives), (g) => g[1], chance(seed, key, K.gives!))?.[0] ?? null;
    if (!at) return;
    // Not the way everybody comes: a field of its own, from the front of the line.
    const own = this.map.field(`line:${id}`, spots[0]!.at[0], spots[0]!.at[1]);
    tr.add({ how: 'walk', t1: tr.t + this.map.meters(own, at[0], at[1]) / tr.pace + EASE, u: at[0], v: at[1], yaw, field: own, back: true });
  }
  private readonly joined = new Map<string, number>();
  /** Over to where a field leads. */
  private walk(tr: Track, f: Field, to: UV, yaw: number): void {
    const long = this.map.meters(f, tr.u, tr.v);
    if (long < 0.05) return;
    tr.add({ how: 'walk', t1: tr.t + long / tr.pace + EASE, u: to[0], v: to[1], yaw, field: f, back: false });
  }

  /** Alone from shelf to shelf, to the till with something or out without. */
  private browse(name: string, s: SetFile, spot: Spot, t: number, key: number): void {
    const { seed } = this.days.file;
    const c = (k: string, n = 0) => chance(seed, key, K[k]! + n * 57);
    const until = Math.min(s.hours[1] * 3600 - 60, t + 60 * between(s.minutes, c('long')));
    const tr = this.track(this.someone(t, until, key * 7));
    // One pace for all of them: nobody walks through somebody slower on the long way out.
    tr.pace = 1.2;
    const more = s.say ? { say: s.say } : {};
    const field = (o: Spot) => this.map.field(`at:${o.id}`, o.u, o.v);
    const stops = Math.round(between(s.stops ?? [2, 4], c('turn')));
    const among: Among[] = [{ key: `${this.id}:${name}`, from: t, to: until, loose: true }];
    this.enter(tr, s.way, t, [spot.u, spot.v], spot.yaw);
    let at = spot;
    for (let n = 0; n < stops; n++) {
      const from = tr.t;
      tr.stay(tr.t + ((until - t) / stops) * (0.6 + 0.6 * c('step', n)), s.moves, more);
      at.free = tr.t + 6;
      among.push({ key: `${this.id}:${at.id}`, from: from - 5, to: tr.t });
      if (n === stops - 1) break;
      const open = this.spots.filter((o) => o.set === name && o !== at && o.free < tr.t);
      if (!open.length) break;
      // Mostly what is close by.
      open.sort((a, b) => far([a.u, a.v], [at.u, at.v]) - far([b.u, b.v], [at.u, at.v]));
      at = open[Math.floor(c('pick', n) ** 1.6 * open.length)]!;
      this.walk(tr, field(at), [at.u, at.v], at.yaw);
      at.free = tr.t + 600;
    }
    if (s.line && c('goes') < (s.buy ?? 0.6)) this.queue(tr, s.way, s.line, this.place.lines![s.line]!, tr.t, key, null);
    this.leave(tr, s.way);
    among[0]!.to = tr.t;
    this.visit(tr, `${this.id}.${name}`, 'guest', s.type && c('party') < 0.75 ? s.type : this.days.typeOf(tr.who), this.visits.length, 0, 1, among);
  }

  // ---------- turns ----------

  /** Who has which piece of floor for a while, between places that are close to each other. */
  private readonly claims: { spot: string; u: number; v: number; way: UV[]; t0: number; t1: number }[] = [];
  private clash(spot: Spot, way: UV[], t0: number, t1: number): boolean {
    const dense: UV[] = [way[0]!];
    for (let i = 1; i < way.length; i++) {
      const [a, b] = [way[i - 1]!, way[i]!], n = Math.max(1, Math.ceil(far(a, b) / 0.3));
      for (let k = 1; k <= n; k++) dense.push([a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n]);
    }
    return this.claims.some((c) => c.spot !== spot.id && c.t0 < t1 && c.t1 > t0 && Math.abs(c.u - spot.u) < 6 && Math.abs(c.v - spot.v) < 6 && dense.some((p) => closest(c.way, p) < 0.5));
  }
  private claim(spot: Spot, way: UV[], t0: number, t1: number): void {
    this.claims.push({ spot: spot.id, u: spot.u, v: spot.v, way, t0, t1 });
  }

  /** Up, a ball, a few steps, and off it goes. The others watch, or say so. */
  private bowl(spot: Spot, list: Track[], start: number[], until: number, s: SetFile, key: number): void {
    const { seed } = this.days.file;
    const data = this.space.data;
    const pins = ((data.props.pin_set ?? []) as number[][]).filter((p) => Math.abs(p[0]! - spot.u) < 1.2).sort((a, b) => a[0]! - b[0]!);
    if (!pins.length) return;
    let t = Math.max(...start) + 6;
    const more = { say: 'table' } as const;
    for (let n = 0; ; n++) {
      const c = (k: number) => chance(seed, key + n, K.turn! + k);
      const tr = list[n % list.length]!;
      const pin = pins[Math.floor(n / list.length) % pins.length]!;
      const side = Math.sign(pin[0]! - spot.u);
      const seat = tr.seat!;
      // Round the end of the seats, to the side of the machine, then on to the line.
      const out: UV[] = [[spot.u + side * 1.6, seat.stand[1]], [spot.u + side * 1.6, spot.v - 1.7], [spot.u + side * 0.68, spot.v - 0.35]];
      if (seat.stand[1] > spot.v - 3.9) out.shift();
      const foul: UV = [pin[0]!, spot.v + FOUL];
      if (t + 34 > until) break;
      // The way between the seats belongs to the neighbours too.
      const lane: UV[] = [seat.stand, ...out];
      if (this.clash(spot, lane, t, t + 9) || this.clash(spot, lane, t + 13, t + 27)) {
        t += 5;
        continue;
      }
      this.claim(spot, lane, t, t + 9);
      const from = t;
      tr.stay(t, s.moves, more);
      tr.up();
      tr.go(out, side > 0 ? 180 : 0);
      tr.stay(tr.t + 1.5, PICK);
      tr.go([foul], 90, 'walk_ball');
      tr.stay(tr.t + 1.6 + 1.4 * c(1), HOLD);
      const off = tr.t + 0.75;
      tr.stay(tr.t + 1.5, THROW);
      const strike = c(2) < 0.22, gutter = c(2) > 0.85;
      const long = 2.6 + 0.8 * c(3);
      const wide = gutter ? (c(4) < 0.5 ? -0.55 : 0.55) : (c(4) - 0.5) * 0.24;
      this.rolls.push({ left: { u: foul[0], v: foul[1], yaw: 90, lift: 0, thing: 'bowl_ball', from: off, to: off + long }, a: [foul[0] - 0.12, foul[1] + 0.5], b: [pin[0]! + wide, pin[1]! - 0.35] });
      tr.stay(off + long + 0.3, WATCH);
      tr.stay(tr.t + (strike ? 2.6 : 1.4), strike ? CHEER : gutter ? SULK : WAIT, { say: strike ? 'strike' : gutter ? 'gutter' : 'table' });
      // The next one gets ready while this one comes back.
      this.claim(spot, lane, Math.max(from + 9, tr.t - 1), tr.t + 8);
      tr.go([...out.slice().reverse(), seat.stand], seat.yaw);
      tr.down(seat);
      t = tr.t + 3 + 9 * c(5);
    }
    list.forEach((tr, i) => tr.stay(Math.max(until, tr.t + 5) + 1.4 * i, s.moves, more));
  }

  /** Where one can stand round a table: metres from its edge. Free, and not in each other's way. */
  private around(spot: Spot, marks: readonly UV[], most: number, not: readonly UV[] = []): [number, number, number][] {
    const out: [number, number, number][] = [];
    for (const [a, b] of marks) {
      const [u, v] = local(spot.u, spot.v, spot.yaw, a, b);
      if (!this.map.free(u, v) || out.some((o) => far([o[0], o[1]], [u, v]) < 0.8) || not.some((o) => far(o, [u, v]) < 0.8)) continue;
      out.push([u, v, (Math.atan2(spot.v - v, spot.u - u) * 180) / Math.PI]);
      if (out.length === most) break;
    }
    return out;
  }
  private readonly shots = new Map<string, [number, number, number][]>();

  /** One bends over the table, the others stand round with their cues. */
  private pool(spot: Spot, list: Track[], homes: [number, number, number][], start: number[], until: number, s: SetFile, key: number): void {
    const { seed } = this.days.file;
    let aims = this.shots.get(spot.id);
    if (!aims) this.shots.set(spot.id, (aims = this.around(spot, AIMS, 6)));
    let t = Math.max(...start) + 5;
    const where = homes.slice(0, list.length).map((h): UV => [h[0], h[1]]);
    for (let n = 0; aims.length && t + 26 < until; n++) {
      const i = n % list.length, tr = list[i]!, home = homes[i]!;
      const c = (k: number) => chance(seed, key + n, K.shot! + k);
      const others = where.filter((_, k) => k !== i);
      tr.stay(t, s.moves, { say: 'table' });
      const again = c(1) < 0.3 ? 2 : 1;
      for (let q = 0; q < again; q++) {
        const open = aims.map((a) => ({ a, way: this.round(spot, [tr.u, tr.v], [a[0], a[1]], others) })).filter((o) => o.way && !this.clash(spot, [[tr.u, tr.v], ...o.way], tr.t, tr.t + 22));
        if (!open.length) break;
        const { a, way } = open[Math.floor(c(2 + q) * open.length)]!;
        const went = [[tr.u, tr.v] as UV, ...way!], from = tr.t;
        tr.go(way!, a[2], 'walk_cue');
        tr.stay(tr.t + 3 + 3 * c(4 + q), LOOKS);
        tr.stay(tr.t + 5 + 4 * c(6 + q), AIM);
        tr.stay(tr.t + 2.2, LOOKS, { say: 'shot' });
        this.claim(spot, went, from, tr.t);
      }
      const at: UV = [tr.u, tr.v];
      if (far(at, [home[0], home[1]]) > 0.05) {
        const back = this.round(spot, at, [home[0], home[1]], others) ?? [[home[0], home[1]] as UV];
        // Somebody of the next table is in the way: a moment.
        for (let w = 0; w < 8 && this.clash(spot, [at, ...back], tr.t, tr.t + 6); w++) tr.stay(tr.t + 2, LOOKS, { say: 'shot' });
        this.claim(spot, [at, ...back], tr.t, tr.t + 6);
        tr.go(back, home[2], 'walk_cue');
      }
      t = Math.max(t, tr.t) + 3 + 8 * c(9);
    }
    list.forEach((tr, i) => tr.stay(Math.max(until, tr.t + 4) + 1.4 * i, s.moves, { say: 'table' }));
  }

  /** Round the table from one point to another, the short way if nobody stands in it, or null. */
  private round(spot: Spot, from: UV, to: UV, others: readonly UV[]): UV[] | null {
    if (far(from, to) < 0.05) return null;
    const corners: UV[] = ([[1, 1], [1, -1], [-1, -1], [-1, 1]] as const).map(([a, b]) => {
      const p = local(spot.u, spot.v, spot.yaw, a * 1.8, b * 1.17);
      return [p[0], p[1]];
    });
    const near = (p: UV) => corners.map((q, i) => ({ i, d: far(p, q) })).sort((a, b) => a.d - b.d)[0]!.i;
    const wall = ([a, b]: [UV, UV]) => closest([a, b], [spot.u, spot.v]) > 0.95;
    const ways: UV[][] = wall([from, to]) ? [[to]] : [];
    for (const dir of [1, 3]) {
      const way: UV[] = [];
      for (let k = near(from); ; k = (k + dir) % 4) {
        way.push(corners[k]!);
        if (k === near(to)) break;
      }
      ways.push([...way, to]);
    }
    const ok = ways.filter((w) => [from, ...w].every((p, i, all) => i === 0 || this.open(all[i - 1]!, p)) && others.every((o) => closest([from, ...w], o) > 0.42));
    return ok.sort((a, b) => length([from, ...a]) - length([from, ...b]))[0] ?? null;
  }
  private open(a: UV, b: UV): boolean {
    const n = Math.ceil(far(a, b) / 0.15);
    for (let i = 1; i < n; i++) if (!this.map.free(a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n)) return false;
    return true;
  }

  // ---------- regulars ----------

  private regular(name: string, r: Regular): void {
    const { seed } = this.days.file;
    const names = Object.keys(this.place.regulars!);
    const nth = names.indexOf(name);
    const tr = this.track(this.staff + nth, r.has ?? null);
    const key = word(`${this.id}.${name}`) + this.days.day * 7919;
    let seat: Seat | null = null;
    if (r.seat) {
      const all = this.seatsOf([r.seat.item], this.place.rooms).filter((q) => Number.isFinite(this.map.meters(this.ways.get(r.way)!, q.stand[0], q.stand[1])));
      seat = all.sort((a, b) => far([a.u, a.v], r.seat!.near) - far([b.u, b.v], r.seat!.near))[0] ?? null;
      if (!seat) return;
      // The table is theirs.
      for (const o of this.spots) if (o.seats.some((q) => far([q.u, q.v], [seat!.u, seat!.v]) < 0.05)) o.free = r.hours[1] * 3600;
    }
    const at = seat ? { p: seat.stand, yaw: seat.yaw } : { p: [r.at![0], r.at![1]] as UV, yaw: r.at![2] };
    if (r.post) [tr.t, tr.u, tr.v, tr.yaw] = [r.hours[0] * 3600, at.p[0], at.p[1], at.yaw];
    else this.enter(tr, r.way, r.hours[0] * 3600 + 400 * chance(seed, key, K.lag!), at.p, at.yaw);
    if (seat) tr.down(seat);
    tr.thing = r.thing ?? null;
    const end = r.hours[1] * 3600 - 400 * chance(seed, key, K.lag! + 1);
    for (let n = 0; tr.t < end - 5; n++) {
      const s = r.steps[n % r.steps.length]!;
      const to = s.at ?? (r.at && r.steps.some((o) => o.at) ? r.at : null);
      if (to && far([tr.u, tr.v], [to[0], to[1]]) > 0.05) tr.go([[to[0], to[1]]], to[2]);
      tr.stay(Math.min(end, tr.t + 60 * between(s.for, chance(seed, key + n, K.step!))), s.moves, s.say ? { say: s.say } : {});
    }
    const mates = r.party ? names.filter((o) => this.place.regulars![o]!.party === r.party) : [name];
    tr.thing = null;
    if (seat) tr.up();
    if (!r.post) this.leave(tr, r.way);
    this.visit(tr, `${this.id}.${name}`, 'regular', r.type, 1e5 + names.indexOf(mates[0]!), mates.indexOf(name), mates.length, [{ key: `${this.id}:regulars`, from: 0, to: 86400 }]);
  }

  // ---------- while it runs ----------

  private readonly now: Left[] = [];
  /** Balls on their way just now. */
  loose(t: number): readonly Left[] {
    const { rolls, now } = this;
    now.length = 0;
    let [a, b] = [0, rolls.length];
    while (a < b) {
      const m = (a + b) >> 1;
      if (rolls[m]!.left.from < t - 4) a = m + 1;
      else b = m;
    }
    for (; a < rolls.length && rolls[a]!.left.from <= t; a++) {
      const { left: l, a: p, b: q } = rolls[a]!;
      if (l.to < t) continue;
      const k = (t - l.from) / (l.to - l.from);
      l.u = p[0] + (q[0] - p[0]) * k * k;
      l.v = p[1] + (q[1] - p[1]) * k;
      now.push(l);
    }
    return now;
  }
}

/** Metres from the ball machine to where one lets go. */
const FOUL = 2.35;
const WAIT: Mix = { wait: 1 }, PICK: Mix = { take: 1 }, HOLD: Mix = { bowl_hold: 1 }, THROW: Mix = { bowl_throw: 1 }, WATCH: Mix = { stare: 1 }, CHEER: Mix = { cheer: 1 }, SULK: Mix = { sigh: 1 };
const AIM: Mix = { pool_aim: 1 }, LOOKS: Mix = { cue_look: 1 };
/** From the middle of a pool table, along it and across. */
const WAITS: readonly UV[] = [[2.1, 1.45], [-2.1, -1.45], [2.1, -1.45], [-2.1, 1.45], [0, 1.75], [0, -1.75], [2.45, 0], [-2.45, 0], [1.1, 1.7], [-1.1, -1.7], [1.1, -1.7], [-1.1, 1.7]];
const AIMS: readonly UV[] = [[-0.95, 1.13], [0.95, -1.13], [-1.76, 0], [1.76, 0], [0, 1.13], [0, -1.13], [0.95, 1.13], [-0.95, -1.13]];
