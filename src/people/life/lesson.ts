/**
 * Classes in session: the rooms of a building with tablet chairs fill before the hour, somebody teaches, people take
 * notes, doze, shop, put a hand up, and leave in a wave. Who comes is in everybody's plan (day.ts), the rooms are the
 * building's own file, the rest is public/data/people/classes.json: a new building or role is an entry there, never code.
 *
 * The result is the same list of visits as in scene.ts. Nobody walks through anybody: people keep a distance at the door,
 * the inner chairs of a row fill first and empty last. Pure and seeded.
 */
import type { Space } from '../../interiors/space';
import type { UV } from '../../interiors/types';
import { place } from '../../interiors/frame';
import { between, chance, pickBy, word } from './chance';
import type { Days } from './day';
import { type Field, RoomMap } from './room';
import { type Act, EASE, type Left, type Outdoors, type Outside, type Play, type Stage, type Visit, stageOf } from './scene';
import type { Mix } from './zones';

export interface Part {
  /** How many of them in a class, at most. */
  count: number;
  chance?: number;
  likes?: Record<string, number>;
  moves: Mix;
  thing?: string;
  say?: string;
}
export interface ClassFile {
  version: number;
  /** Building -> its file and the door people use. Rooms are found by their chairs. */
  buildings: { building: string; data: string; door: string }[];
  walk: string[];
  /** People in a class, seconds between two in a door, metres per second. */
  size: [number, number];
  apart: number;
  pace: number;
  /** Share of the rooms that are free for an hour, and what a few people do there. */
  free: { chance: number; people: [number, number]; minutes: [number, number]; moves: Mix; thing: string; type: string };
  before: Mix;
  after: Mix;
  /** Those with a part; everybody else is one of `others`, by weight. */
  parts: Record<string, Part>;
  others: { weight: number; moves: Mix; thing?: string }[];
  /** A hand goes up: how often in a class, seconds. */
  hand: { times: [number, number]; seconds: [number, number]; moves: Mix; say: string };
  teacher: { type: string; early: [number, number]; wait: Mix; talk: Mix; board: Mix; seconds: [number, number]; write: [number, number]; say: string };
  /** Who has nothing to say of their own says this in class. */
  type: string;
  subjects: { name: string; slides: string[][] }[];
}

interface Desk {
  u: number;
  v: number;
  yaw: number;
  /** Where one stands before sitting down, and the corners on the way there from the aisle, per side: first in the aisle. */
  stand: UV;
  ways: { via: UV[]; /** Desk one has to pass, or -1. */ past: number }[];
  row: number;
}
export interface ClassRoom {
  id: string;
  desks: Desk[];
  /** Behind the lectern, at the board, and which way the class sits. */
  lectern: { u: number; v: number; yaw: number };
  board: { u: number; v: number; yaw: number };
  /** Middle of the free half of the board, on the wall, and which way it looks. */
  screen: { u: number; v: number; yaw: number; h: number };
  door: UV;
}
/** One hour in one room. */
export interface Lesson {
  room: number;
  start: number;
  end: number;
  subject: number;
  people: number;
  /** Nobody teaches. */
  free: boolean;
}

const DOWN = 1.9, UP = 1.7;
const LANE = 0.52;
const K = Object.fromEntries(['room', 'size', 'free', 'drop', 'desk', 'part', 'other', 'hand', 'late', 'pack', 'talk', 'write', 'subject', 'early', 'lunch', 'lean', 'goes', 'side'].map((k) => [k, word(`class ${k}`)])) as Record<string, number>;

/** When somebody is somewhere else already: visits of other plays. */
export class Ledger {
  private readonly by = new Map<number, [number, number][]>();
  add(visits: readonly Visit[]): void {
    for (const v of visits) {
      const span: [number, number] = [v.acts[0]!.t0, v.acts[v.acts.length - 1]!.t1];
      const list = this.by.get(v.who);
      if (list) list.push(span);
      else this.by.set(v.who, [span]);
    }
  }
  book(who: number, from: number, to: number): void {
    const list = this.by.get(who);
    if (list) list.push([from, to]);
    else this.by.set(who, [[from, to]]);
  }
  busy(who: number, from: number, to: number): boolean {
    return this.by.get(who)?.some(([a, b]) => a < to && b > from) ?? false;
  }
}

/** Rows of tablet chairs, and the ways between them. */
export function roomsWithDesks(space: Space, map: RoomMap): ClassRoom[] {
  const { data } = space;
  const out: ClassRoom[] = [];
  for (const r of data.rooms) {
    const us = r.ring.map((p) => p[0]), vs = r.ring.map((p) => p[1]);
    const [u0, u1, v0, v1] = [Math.min(...us), Math.max(...us), Math.min(...vs), Math.max(...vs)];
    const inside = (p: readonly number[]) => p[0]! > u0 && p[0]! < u1 && p[1]! > v0 && p[1]! < v1 && Math.abs(p[2]! - r.lo) < 0.3;
    const rows = ((data.props.desk_tablet ?? []) as number[][]).filter(inside);
    const stand = ((data.props.lectern ?? []) as number[][]).find(inside);
    if (rows.length < 6 || !stand) continue;
    // Along u they look at the board; `w` is that way.
    const w = Math.cos((rows[0]![3]! * Math.PI) / 180) > 0 ? 1 : -1;
    const mid = (v0 + v1) / 2, wall = stand[0]! + w * 1.35;
    const front = Math.max(...rows.map((p) => p[0]! * w));
    const seats = rows.map((p) => ({ u: p[0]!, v: p[1]!, yaw: p[3]!, row: Math.round((front - p[0]! * w) / 1.04) }));
    const desks: Desk[] = seats.map((s) => {
      const half = s.v > mid ? 1 : -1;
      const lane = s.u + w * LANE;
      const mates = seats.filter((o) => o.row === s.row && (o.v > mid ? 1 : -1) === half);
      const way = (aisle: number) => {
        const to = Math.sign(aisle - s.v);
        const past = mates.filter((o) => (o.v - s.v) * to > 0.3).sort((a, b) => Math.abs(a.v - s.v) - Math.abs(b.v - s.v));
        return { via: [[lane - w * 0.18, aisle], [lane, aisle - to * 0.2]] as UV[], past: past.length ? seats.indexOf(past[0]!) : -1, many: past.length };
      };
      const ways = [way(mid), way(half > 0 ? v1 - 0.42 : v0 + 0.42)].filter((o) => o.many < 2 && map.free(...o.via[0]!)).map(({ via, past }) => ({ via, past }));
      return { u: s.u, v: s.v, yaw: s.yaw, row: s.row, stand: [lane, s.v], ways };
    });
    const serve = place(stand[0]!, stand[1]!, stand[3]!, -0.6, 0);
    const away = Math.sign(stand[1]! - mid) || 1;
    const into = data.doors.filter((d) => d.kind !== 'shut' && !d.outside).map((d): UV => [(d.a[0] + d.b[0]) / 2, (d.a[1] + d.b[1]) / 2]).filter(([u, v]) => u > u0 && u < u1 && Math.min(Math.abs(v - v0), Math.abs(v - v1)) < 0.4)[0];
    if (!into) continue;
    const yaw = w > 0 ? 0 : 180;
    out.push({
      id: r.id, desks: desks.filter((d) => d.ways.length), lectern: { u: serve[0], v: serve[1], yaw: stand[3]! }, board: { u: wall - w * 0.46, v: mid + away * 0.95, yaw },
      screen: { u: wall - w * 0.03, v: mid - away * 0.92, yaw: yaw + 180, h: r.lo + 1.53 }, door: into,
    });
  }
  return out;
}

/** What is wrong with the file, in words. */
export function checkClasses(f: ClassFile, moves: Record<string, { seat?: boolean }>, things: readonly string[], types: readonly string[]): string[] {
  const bad: string[] = [];
  const look = (at: string, m: Mix, seat: boolean) => {
    for (const k of Object.keys(m)) if (!moves[k]) bad.push(`${at}: no move "${k}"`);
      else if (!!moves[k]!.seat !== seat) bad.push(`${at}: "${k}" does not go with ${seat ? 'a seat' : 'standing'}`);
  };
  const thing = (at: string, t?: string) => void (t && !things.includes(t) && bad.push(`${at}: no thing "${t}"`));
  look('before', f.before, true);
  look('after', f.after, true);
  look('free', f.free.moves, true);
  thing('free', f.free.thing);
  look('hand', f.hand.moves, true);
  for (const [k, p] of Object.entries(f.parts)) {
    look(k, p.moves, true);
    thing(k, p.thing);
  }
  for (const o of f.others) {
    look('others', o.moves, true);
    thing('others', o.thing);
  }
  for (const m of [f.teacher.wait, f.teacher.talk, f.teacher.board]) look('teacher', m, false);
  for (const t of [f.type, f.teacher.type, f.free.type]) if (!types.includes(t)) bad.push(`no type "${t}"`);
  if (!f.subjects.length || f.subjects.some((s) => !s.slides.length)) bad.push('subjects need slides');
  return bad;
}

interface Pupil {
  who: number;
  /** At the door of the building, by plan: comes, goes. */
  come: number;
  go: number;
  from: number;
  to: number;
}

export class Lessons implements Play {
  readonly visits: Visit[] = [];
  readonly left: Left[] = [];
  readonly stage: Stage;
  readonly rooms: ClassRoom[];
  readonly lessons: Lesson[] = [];
  readonly map: RoomMap;
  private readonly door: Field;
  /** Somebody comes in late: heads turn. */
  private readonly late: { zone: string; t0: number; t1: number; at: UV }[] = [];
  /** Who came in while others were listening: the room each player is in, until when they are looked at. Plain data. */
  private readonly seen: { room: string; until: number }[] = [];

  constructor(
    readonly space: Space,
    private readonly file: ClassFile,
    readonly entry: ClassFile['buildings'][number],
    private readonly days: Days,
    private readonly outdoors: Outdoors | null,
    private readonly ledger: Ledger,
    /** First number for those who teach: nobody's plan has them. */
    private readonly staff: number,
  ) {
    const { data } = space;
    const known = data.rooms.map((r) => r.id).filter((id) => file.walk.includes(id));
    const door = data.doors.find((d) => d.id === entry.door);
    if (!door) throw new Error(`people: no door ${entry.door} in ${entry.data}`);
    this.map = new RoomMap(space, known, [], [entry.door, ...data.doors.filter((d) => !d.outside && d.kind !== 'shut').map((d) => d.id)]);
    this.stage = { ...stageOf(space, this.map, 'lobby'), near: 75 };
    this.door = this.map.field('door', (door.a[0] + door.b[0]) / 2, (door.a[1] + door.b[1]) / 2);
    this.rooms = roomsWithDesks(space, this.map);
  }

  async play(rest: () => Promise<void> = async () => {}): Promise<void> {
    const { days, file } = this;
    const { starts, minutes } = days.file.classes, { seed } = days.file;
    const by = starts.map((): Pupil[] => []);
    for (let who = 0; who < days.people; who++) {
      if (who % 400 === 0) await rest();
      const plan = days.plan(who);
      plan.forEach((b, i) => {
        if (b.what !== 'class' || days.places[b.place]?.building !== this.entry.building) return;
        const s = starts.findIndex((h) => Math.abs(b.from - h * 3600) < 900);
        if (s < 0 || this.ledger.busy(who, b.from + 90, b.to - 60)) return;
        by[s]!.push({ who, come: b.from, go: b.to, from: plan[i - 1]!.place, to: plan[i + 1]?.place ?? -1 });
      });
    }
    const key = word(this.entry.building) + days.day * 7919;
    for (const [s, hour] of starts.entries()) {
      const start = hour * 3600, end = start + minutes * 60;
      const all = by[s]!.sort((a, b) => a.come - b.come || a.who - b.who);
      // One of the rooms may have no class.
      const none = chance(seed, key + s, K.free!) < file.free.chance ? Math.floor(chance(seed, key + s, K.free! + 1) * this.rooms.length) : -1;
      const open = this.rooms.map((_, i) => i).filter((i) => i !== none);
      const most = this.rooms.map((r, i) => Math.min(r.desks.length, Math.round(between(file.size, chance(seed, key + s * 31 + i, K.size!)))));
      const lists = this.rooms.map((): Pupil[] => []);
      for (const p of all) {
        const free = open.filter((i) => lists[i]!.length < most[i]!);
        if (free.length) lists[free[Math.floor(chance(seed, p.who, K.room! + s) * free.length)]!]!.push(p);
      }
      for (const [i, room] of this.rooms.entries()) {
        const list = lists[i]!, k = key + s * 31 + i;
        const subject = Math.floor(chance(seed, k, K.subject!) * file.subjects.length);
        if (list.length < 5) {
          this.lessons.push({ room: i, start, end, subject, people: 0, free: true });
          this.lunch(room, start, end, k);
          continue;
        }
        this.lessons.push({ room: i, start, end, subject, people: list.length, free: false });
        this.teach(room, i, start, end, k, s);
        this.sit(room, list, start, end, k);
      }
      this.gate(start, end);
      await rest();
    }
    this.visits.sort((a, b) => a.acts[0]!.t0 - b.acts[0]!.t0 || a.id - b.id);
  }

  // ---------- acts ----------

  private visit(who: number, room: ClassRoom, role: string, type: string, acts: Act[], desk?: Desk): void {
    const at = `${this.entry.building}.${room.id}`, from = acts[0]!.t0;
    // Beside, before and behind each other: nobody within a few seats has the same clothes.
    const cell = (v: number) => Math.floor(v / 2.2);
    const among = [{ key: at, from, to: from + 5400, loose: true }, ...(desk ? [0, 1].flatMap((a) => [0, 1].map((b) => ({ key: `${at}:${cell(desk.u + a * 1.1)}:${cell(desk.v + b * 1.1)}:${a}${b}`, from, to: from + 5400 }))) : [])];
    const { seed } = this.days.file;
    this.visits.push({
      id: this.staff * 100 + this.visits.length, who, zone: `${this.entry.building}.${room.id}`, role, type, party: 2e6 + this.staff * 100 + this.visits.length, nth: 0, of: 2, pace: this.file.pace, lean: (chance(seed, who, K.lean!) - 0.5) * 0.7, wear: null,
      acts, end: 'done', dress: 20000 + who, among,
    });
  }
  /** Seconds between the door of the building and a place in it. */
  private inside(via: UV[], to: UV): number {
    let long = this.map.meters(this.door, via[0]![0], via[0]![1]);
    const all = [...via, to];
    for (let i = 1; i < all.length; i++) long += Math.hypot(all[i]![0] - all[i - 1]![0], all[i]![1] - all[i - 1]![1]);
    return long / this.file.pace;
  }
  private outside(o: Outside): number {
    return Math.min(o.most ?? Infinity, this.outdoors?.meters(o) ?? 0) / this.file.pace;
  }
  /** In from outside: `at` is when they are there. */
  private enter(at: number, u: number, v: number, yaw: number, via: UV[], from: Outside): Act {
    const long = this.inside(via, [u, v]) + this.outside(from) + EASE;
    return { t0: at - long, t1: at, how: 'walk', u, v, yaw, u0: this.door.u, v0: this.door.v, field: this.door, back: true, via, from, lift: 0, thing: null };
  }
  private leave(at: number, u: number, v: number, via: UV[], to: Outside): Act {
    const long = this.inside(via, [u, v]) + this.outside(to) + EASE;
    return { t0: at, t1: at + long, how: 'walk', u: this.door.u, v: this.door.v, yaw: -90, u0: u, v0: v, field: this.door, back: false, via, to, lift: 0, thing: null };
  }
  private road(who: number, place: number, t: number): Outside {
    // Somebody else shows them out there: they are only seen from the door on.
    const there = place >= 0 && !this.ledger.busy(who, t - 20, t + 20);
    return { place: there ? place : -1, door: this.entry.door, most: 70 };
  }

  /** Desks people take, in the order they fill: the middle of three chairs before the ones beside it. */
  private order(room: ClassRoom, n: number, key: number): { desk: number; way: number }[] {
    const { seed } = this.days.file;
    const inner = (i: number) => room.desks[i]!.ways.every((w) => w.past >= 0);
    const c = (i: number, k: number) => chance(seed, key * 37 + i, k);
    // Nobody likes the first row. Middle chairs stay free before those at the aisle do.
    const taken = room.desks.map((_, i) => i).sort((a, b) => this.rank(room, a) + c(a, K.drop!) - this.rank(room, b) - c(b, K.drop!)).slice(0, n);
    const has = new Set(taken);
    const when = new Map(taken.map((i) => [i, c(i, K.desk!) + 0.12 * room.desks[i]!.row * -1]));
    for (const i of taken) {
      if (!inner(i)) continue;
      const beside = room.desks[i]!.ways.map((w) => w.past).filter((o) => has.has(o));
      if (beside.length === room.desks[i]!.ways.length) when.set(i, Math.min(when.get(i)!, ...beside.map((o) => when.get(o)! - 1e-3)));
    }
    return taken.sort((a, b) => when.get(a)! - when.get(b)!).map((desk) => {
      const { ways } = room.desks[desk]!;
      const free = ways.map((w, k) => [k, w] as const).filter(([, w]) => w.past < 0 || !has.has(w.past) || when.get(w.past)! > when.get(desk)!);
      const best = (free.length ? free : ways.map((w, k) => [k, w] as const)).sort((a, b) => Number(a[1].past >= 0) - Number(b[1].past >= 0) || this.inside(a[1].via, room.desks[desk]!.stand) - this.inside(b[1].via, room.desks[desk]!.stand))[0]!;
      return { desk, way: best[0] };
    });
  }
  private rank(room: ClassRoom, i: number): number {
    const d = room.desks[i]!;
    return (d.row === 0 ? 0.9 : 0) + (d.ways.every((w) => w.past >= 0) ? 0.35 : 0);
  }

  private sit(room: ClassRoom, list: Pupil[], start: number, end: number, key: number): void {
    const { file, days } = this;
    const { seed } = days.file;
    const seats = this.order(room, list.length, key);
    // Parts first, then everybody else is an ordinary student.
    const parts = new Map<number, [string, Part]>();
    for (const [name, p] of Object.entries(file.parts))
      for (let n = 0; n < p.count; n++) {
        if (chance(seed, key, K.part! + word(name) + n) >= (p.chance ?? 1)) continue;
        // Not in the first row.
        const free = list.map((_, i) => i).filter((i) => !parts.has(i) && room.desks[seats[i]!.desk]!.row > 0);
        const i = pickBy(free, (o) => p.likes?.[days.typeOf(list[o]!.who)] ?? 1, chance(seed, key, K.part! + word(name) + n + 50));
        if (i !== null) parts.set(i, [name, p]);
      }
    const hands = new Map<number, [number, number][]>();
    const times = Math.round(between(file.hand.times, chance(seed, key, K.hand!)));
    for (let n = 0; n < times; n++) {
      const free = list.map((_, i) => i).filter((i) => !parts.has(i) && !hands.has(i));
      const i = free[Math.floor(chance(seed, key, K.hand! + 10 + n) * free.length)];
      if (i === undefined) break;
      const t = start + 420 + ((end - start - 700) * (n + chance(seed, key, K.hand! + 20 + n))) / times;
      hands.set(i, [[t, t + between(file.hand.seconds, chance(seed, key, K.hand! + 30 + n))]]);
    }
    const ups: number[] = [];
    list.forEach((p, i) => {
      const seat = seats[i]!, desk = room.desks[seat.desk]!, way = desk.ways[seat.way]!;
      const [name, part] = parts.get(i) ?? ['student', null];
      const other = pickBy(file.others, (o) => o.weight, chance(seed, p.who, K.other! + start))!;
      const own = days.typeOf(p.who);
      const type = own === 'student' || part?.say ? file.type : own;
      const come = this.enter(p.come + this.inside(way.via, desk.stand), desk.stand[0], desk.stand[1], desk.yaw, way.via, this.road(p.who, p.from, p.come));
      const acts: Act[] = [come];
      const at = { u: desk.u, v: desk.v, yaw: desk.yaw, u0: desk.u, v0: desk.v, lift: 0, seat: 'desk' };
      acts.push({ ...at, t0: come.t1, t1: come.t1 + DOWN, how: 'down', u0: desk.stand[0], v0: desk.stand[1], thing: null });
      let t = come.t1 + DOWN;
      const stay = (to: number, moves: Mix, thing: string | null, say?: string) => {
        if (to <= t + 0.05) return;
        acts.push({ ...at, t0: t, t1: to, how: 'stay', moves, thing, ...(say ? { say } : {}) });
        t = to;
      };
      const begins = start + 40 * chance(seed, p.who, K.late! + start);
      stay(begins, file.before, null, 'class');
      const packs = end - 5 + 9 * chance(seed, p.who, K.pack! + start);
      const thing = (part ? part.thing : other.thing) ?? null, moves = part?.moves ?? other.moves;
      for (const [a, b] of hands.get(i) ?? []) {
        if (a < t + 20) continue;
        stay(a, moves, thing, 'class');
        stay(b, file.hand.moves, thing, file.hand.say);
      }
      stay(packs, moves, thing, part?.say ?? 'class');
      // Who has a class right after this one would stay until then: they wait outside.
      const go = Math.min(p.go, end + 60 * days.file.classes.outWithin * chance(seed, p.who, K.goes! + start));
      ups[i] = Math.max(packs + 0.6, go - this.inside(way.via, desk.stand) - EASE - UP);
      this.visit(p.who, room, name, type, acts, desk);
      if (p.come > start + 5) this.late.push({ zone: `${this.entry.building}.${room.id}`, t0: come.t1 - this.inside(way.via, desk.stand) * 0.62, t1: come.t1 - 0.5, at: room.door });
    });
    // Out: whoever sits at the aisle first. Those in the middle go the way that is free sooner.
    const of = new Map(seats.map((q, i) => [q.desk, i]));
    list.forEach((p, i) => {
      const desk = room.desks[seats[i]!.desk]!;
      const free = desk.ways.map((w, k) => {
        const o = w.past >= 0 ? of.get(w.past) : undefined;
        return { k, o, t: o === undefined ? 0 : ups[o]! + UP + 1.2 };
      }).sort((a, b) => a.t - b.t || this.inside(desk.ways[a.k]!.via, desk.stand) - this.inside(desk.ways[b.k]!.via, desk.stand))[0]!;
      this.pending.push({ visit: this.visits[this.visits.length - list.length + i]!, desk, way: desk.ways[free.k]!, up: Math.max(ups[i]!, free.t), to: this.road(p.who, p.to, p.go), after: free.o === undefined ? null : this.visits[this.visits.length - list.length + free.o]! });
    });
  }

  /** Those who still have to get out, for the door of the building: both rooms use it. */
  private readonly pending: { visit: Visit; desk: Desk; way: Desk['ways'][number]; up: number; to: Outside; /** Has to be up first. */ after: Visit | null }[] = [];

  /** Nobody in anybody's way at the door: moves who comes in ahead, and who goes out back, until there is room between them. */
  private gate(start: number, end: number): void {
    const { apart } = this.file;
    // In: their place is `inside` after the door. The last one keeps their time, those before come sooner.
    const come = this.visits.filter((v) => v.acts[0]!.t1 > start - 1500 && v.acts[0]!.t1 < end && v.acts[0]!.from).map((v) => ({ v, t: v.acts[0]!.t1 - this.inside(v.acts[0]!.via!, [v.acts[0]!.u, v.acts[0]!.v]) }));
    come.sort((a, b) => a.t - b.t);
    for (let i = come.length - 2; i >= 0; i--) {
      const by = come[i]!.t - (come[i + 1]!.t - apart);
      if (by <= 0) continue;
      come[i]!.t -= by;
      const [walk, down, next] = come[i]!.v.acts;
      walk!.t0 -= by;
      walk!.t1 -= by;
      if (!down) continue;
      down.t0 -= by;
      if (down.how === 'down') {
        down.t1 -= by;
        if (next) next.t0 -= by;
      }
    }
    const go = this.pending.splice(0).map((p) => ({ ...p, t: p.up + UP + EASE + this.inside(p.way.via, p.desk.stand) }));
    go.sort((a, b) => a.t - b.t);
    let last = -Infinity;
    const ups = new Map<Visit, number>();
    for (const g of go) {
      const by = Math.max(0, last + apart - g.t, (g.after ? ups.get(g.after)! + UP + 1.2 : 0) - g.up);
      last = g.t + by;
      ups.set(g.visit, g.up + by);
      const { acts } = g.visit, { desk } = g;
      const t = g.up + by, rest = acts[acts.length - 1]!;
      acts.push({ t0: rest.t1, t1: t, how: 'stay', u: desk.u, v: desk.v, yaw: desk.yaw, u0: desk.u, v0: desk.v, moves: this.file.after, lift: 0, seat: 'desk', thing: null });
      acts.push({ t0: t, t1: t + UP, how: 'up', u: desk.stand[0], v: desk.stand[1], yaw: desk.yaw, u0: desk.u, v0: desk.v, lift: 0, seat: 'desk', thing: null });
      acts.push(this.leave(t + UP, desk.stand[0], desk.stand[1], g.way.via, g.to));
    }
  }

  private teach(room: ClassRoom, no: number, start: number, end: number, key: number, slot: number): void {
    const { teacher } = this.file, { seed } = this.days.file;
    const who = this.staff + no * 16 + slot;
    const c = (k: string, n = 0) => chance(seed, key, K[k]! + n);
    const { lectern: l, board: b } = room;
    const road = this.road(who, Math.floor(c('goes') * this.days.places.length), 0);
    const come = this.enter(start - 60 * between(teacher.early, c('early')), l.u, l.v, l.yaw, [[l.u, l.v]], road);
    const acts: Act[] = [come];
    const at = { u: l.u, v: l.v, yaw: l.yaw, u0: l.u, v0: l.v, lift: 0, thing: null };
    acts.push({ ...at, t0: come.t1, t1: start, how: 'stay', moves: teacher.wait });
    const far = Math.hypot(b.u - l.u, b.v - l.v) / 0.7 + EASE;
    for (let t = start, n = 0; t < end; n++) {
      const talks = Math.min(end, t + between(teacher.seconds, c('talk', n)));
      acts.push({ ...at, t0: t, t1: talks, how: 'stay', moves: teacher.talk, say: teacher.say });
      t = talks;
      const back = t + far * 2 + between(teacher.write, c('write', n));
      if (back > end - 20) {
        if (t < end) acts[acts.length - 1]!.t1 = t = end;
        break;
      }
      acts.push({ t0: t, t1: t + far, how: 'step', u: b.u, v: b.v, yaw: b.yaw, u0: l.u, v0: l.v, lift: 0, thing: null });
      acts.push({ t0: t + far, t1: back - far, how: 'stay', u: b.u, v: b.v, yaw: b.yaw, u0: b.u, v0: b.v, moves: teacher.board, lift: 0, thing: null });
      acts.push({ ...at, t0: back - far, t1: back, how: 'step', u0: b.u, v0: b.v, yaw: l.yaw });
      t = back;
    }
    // After everybody else.
    const packs = end + 290 + 60 * c('pack');
    acts.push({ ...at, t0: end, t1: packs, how: 'stay', moves: teacher.wait });
    acts.push(this.leave(packs, l.u, l.v, [[l.u, l.v]], road));
    this.visit(who, room, 'teacher', teacher.type, acts);
  }

  /** A free room: a few people eat lunch there, far apart. */
  private lunch(room: ClassRoom, start: number, end: number, key: number): void {
    const { free } = this.file, { days } = this;
    const { seed } = days.file;
    if (start < 10 * 3600 || start > 17 * 3600) return;
    const n = Math.round(between(free.people, chance(seed, key, K.lunch!)));
    const taken: Desk[] = [];
    for (let i = 0, tries = 0; i < n && tries < 400; tries++) {
      const who = Math.floor(chance(seed, key, K.lunch! + 100 + tries) * days.people);
      const come = start + 60 * (2 + 14 * chance(seed, who, K.lunch! + 1)), go = Math.min(end - 420, come + 60 * between(free.minutes, chance(seed, who, K.lunch! + 2)));
      const plan = days.plan(who);
      const block = plan.find((b) => b.from <= come - 200 && b.to >= go + 200);
      if (block?.what !== 'out' || this.ledger.busy(who, come - 300, go + 300)) continue;
      const desks = room.desks.filter((d) => d.row > 0 && d.ways.some((w) => w.past < 0) && taken.every((o) => Math.hypot(o.u - d.u, o.v - d.v) > 2));
      const desk = desks[Math.floor(chance(seed, who, K.desk!) * desks.length)];
      if (!desk) break;
      const way = desk.ways.find((w) => w.past < 0)!;
      taken.push(desk);
      i++;
      const road = this.road(who, Math.floor(chance(seed, who, K.goes!) * days.places.length), 0);
      const walk = this.enter(come, desk.stand[0], desk.stand[1], desk.yaw, way.via, road);
      const at = { u: desk.u, v: desk.v, yaw: desk.yaw, u0: desk.u, v0: desk.v, lift: 0, seat: 'desk', thing: null };
      const own = days.typeOf(who);
      this.visit(who, room, 'lunch', own === 'student' ? free.type : own, [
        walk,
        { ...at, t0: come, t1: come + DOWN, how: 'down', u0: desk.stand[0], v0: desk.stand[1] },
        { ...at, t0: come + DOWN, t1: go, how: 'stay', moves: free.moves, thing: free.thing, say: 'table' },
        { ...at, t0: go, t1: go + UP, how: 'up', u: desk.stand[0], v: desk.stand[1] },
        this.leave(go + UP, desk.stand[0], desk.stand[1], way.via, road),
      ], desk);
      this.ledger.book(who, come - 300, go + 300);
    }
  }

  // ---------- while it runs ----------

  /** The hour that goes on in a room. */
  now(room: number, t: number): Lesson | null {
    return this.lessons.find((l) => l.room === room && t >= l.start && t < l.end && !l.free) ?? null;
  }

  /** Everybody looks at a player for a moment. */
  stare(player: number, t: number, seconds = 4.5): void {
    const s = (this.seen[player] ??= { room: '', until: 0 });
    s.until = t + Math.min(4.9, seconds);
  }

  /** Whom a class turns to: somebody late, or a player who walks in. */
  notice(t: number, players: readonly { x: number; y?: number; z: number }[]): { zone: string; x: number; z: number } | null {
    for (const [i, p] of players.entries()) {
      const s = (this.seen[i] ??= { room: '', until: 0 });
      const id = p.y === undefined ? '' : (this.space.roomAt(p.x, p.y + 0.9, p.z)?.id ?? '');
      if (id !== s.room) {
        s.room = id;
        const no = this.rooms.findIndex((r) => r.id === id);
        s.until = no >= 0 && this.now(no, t) ? t + 4.5 : 0;
      }
      if (t < s.until && s.until - t < 5) return { zone: `${this.entry.building}.${s.room}`, x: p.x, z: p.z };
    }
    for (const l of this.late) {
      if (t < l.t0 || t > l.t1) continue;
      const [x, z] = this.space.frame.point(l.at[0], l.at[1]);
      return { zone: l.zone, x, z };
    }
    return null;
  }
}
