/**
 * What happens in a place all day, worked out ahead from who comes when (day.ts) and what the zones there ask of them
 * (zones.ts): who stands where in which line, who sits down where, who gives up. Only the events are played, a few
 * thousand for a day, no walking: so the room at 12:10 is the same whether somebody waited for it or jumped there.
 *
 * The result is a list of visits; a visit is a list of acts with times. life.ts turns acts into places and steps.
 * Pure and seeded. Seconds since midnight; [u, v] in the building's grid.
 */
import type { Space } from '../../interiors/space';
import type { UV } from '../../interiors/types';
import { place } from '../../interiors/frame';
import type { Dressed } from '../clothes';
import type { Frame } from '../../interiors/frame';
import type { Habits } from './cast';
import { between, chance, pickBy, word } from './chance';
import type { Days } from './day';
import { type Field, RoomMap } from './room';
import { type Mix, type Role, type Step, type Where, type Zone, type ZoneFile, type ZonePlace, rolesOf } from './zones';

export interface Act {
  t0: number;
  t1: number;
  /** stay: at a place. walk: along a way (life.ts works it out when it is needed). step: a straight bit. down, up: onto a seat, off it. */
  how: 'stay' | 'walk' | 'step' | 'down' | 'up';
  /** Where it ends, and the way one faces there (degrees in the building's grid). */
  u: number;
  v: number;
  yaw: number;
  /** Where it starts: walk, step, down, up. */
  u0: number;
  v0: number;
  /** walk: the field it follows, `back`: away from the field's place. */
  field?: Field;
  back?: boolean;
  /** walk with a field: corners between the end of the open floor and the place itself, the one next to the open floor first. */
  via?: UV[];
  /** walk: comes from, or goes to, a door elsewhere on campus. */
  from?: Outside;
  to?: Outside;
  moves?: Mix;
  /** Talks in turns with the others of the party. */
  turns?: boolean;
  /** Seat height over an ordinary chair's. */
  lift: number;
  /** On a seat, or on the way to or from it: the kind of its table. */
  seat?: string;
  /** Carried, or in front of one on the table. */
  thing: string | null;
  /** A kind of moment for whoever gives people their words. */
  say?: string;
  /** Worn or held all the time, apart from `thing`; how they walk, if not like everybody; whom they look at, [u, v]. */
  has?: string | null;
  gait?: string;
  look?: UV;
  /** walk without a field: the way itself, x and z in the world. */
  path?: number[];
  /** walk without a field, indoors: the corners between start and end. */
  course?: UV[];
}
/** Where a play takes place: how its [u, v] lie in the world, its ways and floors. */
export interface Stage {
  frame: Frame;
  /** People are worked out only when somebody is near this point. Without it: always, one by one by distance. */
  center: [number, number] | null;
  indoors: boolean;
  /** The building, indoors: several plays may share one. Metres from the center within which people are worked out, if not the usual. */
  building?: string;
  near?: number;
  /** Numbers of the light volumes it plays in, and of those one can see into them from. */
  zones?: ReadonlySet<number>;
  seenFrom?: ReadonlySet<number>;
  /** x, z pairs of a walk inside the place. */
  way(act: Act, lean: number): number[];
  /** Floor under a standing place, and under somebody who walks there. */
  level(u: number, v: number): number;
  floorAt(x: number, z: number, y: number): number;
  /** Number of the light volume of a room, counted from 1. 0: outdoors, or in no room. */
  zoneAt(x: number, y: number, z: number): number;
  /** The light at a door. */
  lobby: number;
}
export interface Play {
  visits: Visit[];
  left: Left[];
  /** Told what to do while it happens, not in advance: nobody has to catch up with a plan. */
  live?: boolean;
  /** Things on the move just now. */
  loose?(t: number): readonly Left[];
  stage: Stage;
  /** Whom everybody who stays in a zone turns to just now, x and z. Asked a few times a second. */
  notice?(t: number, players: readonly { x: number; y?: number; z: number }[]): { zone: string; x: number; z: number } | null;
}
export interface Outside {
  /** Index into Days.places, -1: nowhere in particular. */
  place: number;
  /** A door of the building, or a point outdoors, x and z. */
  door: string;
  spot?: [number, number];
  /** Only so many metres of the way, next to this end of it. */
  most?: number;
}
export interface Visit extends Dressed {
  id: number;
  zone: string;
  role: string;
  /** What they are known for (lines.json), 'student' for most. Says nothing about looks. */
  type: string;
  /** Others of the same number came together. */
  party: number;
  /** Place in the party, 0 first. */
  nth: number;
  of: number;
  pace: number;
  /** Which side of a way they keep to, -1 to 1. */
  lean: number;
  acts: Act[];
  end: 'going' | 'served' | 'left' | 'done';
}
/** Something left on a table. */
export interface Left {
  u: number;
  v: number;
  yaw: number;
  lift: number;
  thing: string;
  from: number;
  to: number;
}

/** Ways outside, between a door elsewhere on campus and a door of this building. Without it people appear at the door. */
export interface Outdoors {
  meters(o: Outside): number;
}

export const CHAIR = 0.45;
/** Between the two ends of a walk somebody gets going and stops: seconds on top of meters by pace. */
export const EASE = 0.45;
const STEP_PACE = 0.72;
const DOWN = 1.9, UP = 1.7;

interface Seat {
  id: string;
  u: number;
  v: number;
  at: UV;
  yaw: number;
  lift: number;
  table: string;
  kind: string;
  /** Something stands there already: whoever sits down has it. */
  laid: string | null;
  /** Free again from this time on. */
  free: number;
  by: number;
}
/** What stands on tables and chairs in the building's file, and what it says about the seat. */
const LAID: [RegExp, 'taken' | 'coat' | 'laptop' | 'tray' | 'mess'][] = [[/^fc_(backpack|tote|n_save)/, 'taken'], [/^fc_jacket/, 'coat'], [/^fc_laptop/, 'laptop'], [/^fc_(tray_(bowl|burger)|clam)/, 'tray'], [/^fc_(tray_done|cup|books|notebook)/, 'mess']];
interface Counter {
  id: string;
  /** 0 is the front, where one orders. */
  spots: { u: number; v: number; yaw: number }[];
  q: Going[];
  pickup: { id: string; u: number; v: number; yaw: number; free: number }[];
  /** Places to stand until the food is there. */
  nooks: { u: number; v: number; yaw: number; free: number }[];
  /** Mean seconds an order takes, for guesses. */
  pace: number;
}
interface Going extends Visit {
  z: Zone;
  steps: Step[];
  n: number;
  u: number;
  v: number;
  yaw: number;
  hub: Field | null;
  seat: Seat | null;
  thing: string | null;
  sat: boolean;
  /** When the feet stand still again. */
  settled: number;
  /** Has to be gone by then. */
  by: number;
  origin: Outside;
  goal: number;
  counter: Counter | null;
  been: string[];
  /** Times they sat down to wait for shorter lines. */
  waits: number;
  has: string | null;
  /** A seat that stays theirs, and what they left there. */
  kept: Seat | null;
  put: Left | null;
  partyEnd: { left: number; end: number };
}

const near = (a: number, b: number, c: number, d: number) => Math.hypot(a - c, b - d);
const K = Object.fromEntries(['step', 'stall', 'seat', 'lean', 'thing', 'nook', 'order', 'cook', 'stay', 'lag', 'door', 'party', 'every', 'pick', 'left', 'patient', 'share', 'gap'].map((k) => [k, word(k)])) as Record<string, number>;

export class Scene implements Play {
  readonly stage: Stage;
  readonly visits: Visit[] = [];
  readonly left: Left[] = [];
  readonly map: RoomMap;
  readonly counters = new Map<string, Counter>();
  readonly seats: Seat[] = [];
  /** For the report. */
  readonly count = { served: 0, gaveUp: 0, noSeat: 0, longest: 0 };
  private readonly heap: { t: number; k: number; run: () => void }[] = [];
  private seq = 0;
  private readonly zones: Zone[];
  private readonly services: { id: string; kind: string; u: number; v: number; yaw: number; good: boolean; free: number }[];
  private readonly doors: { id: string; u: number; v: number; yaw: number }[];

  constructor(
    readonly space: Space,
    readonly file: ZoneFile,
    readonly placeId: string,
    private readonly days: Days,
    private readonly outdoors: Outdoors | null,
    /** What types do in a line or at a table instead of what everybody does. */
    private readonly habits: Habits = {},
  ) {
    const { data } = space;
    const where: ZonePlace = file.places[placeId]!;
    this.zones = file.zones.filter((z) => z.place === placeId);
    const used = new Set(this.zones.map((z) => z.stall));
    const lines = data.spots.filter((s) => s.kind === 'queue' || s.kind === 'order').map((s): UV => [s.p[0], s.p[1]]);
    this.map = new RoomMap(space, where.rooms, lines, where.doors);
    this.stage = stageOf(space, this.map, where.rooms[0]!);
    this.doors = data.doors.filter((d) => where.doors.includes(d.id)).map((d) => ({ id: d.id, u: (d.a[0] + d.b[0]) / 2, v: (d.a[1] + d.b[1]) / 2, yaw: (Math.atan2(d.out[1], d.out[0]) * 180) / Math.PI }));
    this.services = (data.services ?? []).filter((s) => where.rooms.includes(s.room)).map((s) => ({ id: s.id, kind: s.kind, u: s.p[0], v: s.p[1], yaw: s.yawDeg, good: s.good === true, free: 0 }));
    const spot = new Map(data.spots.map((s) => [s.id, s]));
    for (const st of data.stalls ?? []) {
      if (!used.has(st.id)) continue;
      const front = spot.get(st.order)!;
      const z = this.zones.find((o) => o.stall === st.id && o.order)!;
      const queue = data.spots.filter((s) => s.kind === 'queue' && s.of === st.order).sort((a, b) => a.n! - b.n!);
      const most = Math.min(st.line, file.kinds[z.kind ?? '']?.most ?? st.line);
      const spots = [front, ...queue.slice(0, most - 1)].map((s) => ({ u: s.p[0], v: s.p[1], yaw: s.yawDeg }));
      const apart = st.pickup.map((id) => spot.get(id)!).filter((o) => spots.every((q) => near(o.p[0], o.p[1], q.u, q.v) > 0.5));
      const pickup = (apart.length ? apart : st.pickup.map((id) => spot.get(id)!)).map((s) => ({ id: s.id, u: s.p[0], v: s.p[1], yaw: s.yawDeg, free: 0 }));
      this.counters.set(st.id, { id: st.id, spots, q: [], pickup, nooks: [], pace: z ? between(z.order!, 0.5) + 4 : 30 });
    }
    for (const c of this.counters.values()) c.nooks = this.nooks(c);
    // Chairs somebody has put a bag on are taken. Nobody sits down to somebody else's tray, but who has it may be there.
    const things: [number, number, number, string][] = [];
    for (const [item, rows] of Object.entries(data.props)) {
      const what = LAID.find(([name]) => name.test(item))?.[1];
      if (what) for (const row of rows as number[][]) things.push([row[0]!, row[1]!, what === 'taken' ? 0.33 : 0.24, what]);
    }
    const tables = new Map((data.tables ?? []).map((t) => [t.id, t]));
    for (const s of data.spots) {
      if (s.kind !== 'seat' || !s.of || !s.at || !where.rooms.includes(s.room)) continue;
      const table = tables.get(s.of);
      if (!table) continue;
      const tray = place(s.at[0], s.at[1], s.yawDeg, 0.55, 0);
      const there = things.filter(([u, v, r, what]) => (what !== 'taken' && near(u, v, tray[0], tray[1]) < r) || (what !== 'coat' && near(u, v, s.at![0], s.at![1]) < r)).map((o) => o[3]);
      if (there.includes('taken')) continue;
      this.seats.push({ id: s.id, u: s.p[0], v: s.p[1], at: s.at, yaw: s.yawDeg, lift: (s.seat ?? CHAIR) - CHAIR, table: s.of, kind: table.kind, laid: ['laptop', 'tray', 'mess'].find((o) => there.includes(o)) ?? null, free: 0, by: -1 });
    }
  }

  /** Where one can wait near a pick-up: in the open, not in a line, not in each other's way. */
  private nooks(c: Counter): Counter['nooks'] {
    const { map } = this;
    const pu = c.pickup.reduce((s, p) => s + p.u, 0) / c.pickup.length, pv = c.pickup.reduce((s, p) => s + p.v, 0) / c.pickup.length;
    const all: { u: number; v: number; d: number }[] = [];
    for (let du = -3.6; du <= 3.6; du += 0.3)
      for (let dv = -3.6; dv <= 3.6; dv += 0.3) {
        const [u, v] = [pu + du, pv + dv];
        const d = Math.hypot(du, dv);
        if (this.doors.some((o) => near(o.u, o.v, u, v) < 2.6) || !map.level(u, v)) continue;
        if (d > 3.6 || !map.free(u, v) || map.inLine(u, v) || !this.clear(u, v, pu, pv)) continue;
        if (c.pickup.some((p) => near(p.u, p.v, u, v) < 0.85)) continue;
        if ([...this.counters.values()].some((o) => [...o.pickup, ...o.spots].some((p) => near(p.u, p.v, u, v) < 0.7) || o.nooks.some((p) => near(p.u, p.v, u, v) < 0.75))) continue;
        all.push({ u, v, d });
      }
    all.sort((a, b) => a.d - b.d || a.u - b.u || a.v - b.v);
    const out: Counter['nooks'] = [];
    for (const a of all) {
      if (out.length >= 14) break;
      if (out.some((o) => near(o.u, o.v, a.u, a.v) < 0.75)) continue;
      const k = out.length;
      out.push({ u: a.u + (chance(3, k, 1) - 0.5) * 0.08, v: a.v + (chance(3, k, 2) - 0.5) * 0.08, yaw: (Math.atan2(pv + 1.2 - a.v, pu - a.u) * 180) / Math.PI + (chance(3, k, 3) - 0.5) * 50, free: 0 });
    }
    return out;
  }

  /** Nothing solid between two points. */
  private clear(u0: number, v0: number, u1: number, v1: number): boolean {
    const n = Math.ceil(near(u0, v0, u1, v1) / 0.12);
    for (let i = 1; i < n; i++) if (!this.map.free(u0 + ((u1 - u0) * i) / n, v0 + ((v1 - v0) * i) / n)) return false;
    return true;
  }

  // ---------- the day ----------

  /** Work out a day. Stops for a breath whenever `rest` says so. */
  async play(rest: () => Promise<void> = async () => {}): Promise<void> {
    for (const d of this.doors) {
      this.map.field(`door:${d.id}`, d.u, d.v);
      await rest();
    }
    await this.come(rest);
    let n = 0;
    while (this.heap.length) {
      this.pop().run();
      if (++n % 20 === 0) await rest();
    }
    for (const v of this.visits) for (const a of v.acts) if (a.t1 === Infinity) a.t1 = 86400;
    this.visits.splice(0, this.visits.length, ...this.visits.filter((v) => v.acts.length));
    this.visits.sort((a, b) => a.acts[0]!.t0 - b.acts[0]!.t0 || a.id - b.id);
    this.left.sort((a, b) => a.from - b.from);
  }

  private at(t: number, run: () => void): void {
    const { heap } = this;
    const e = { t, k: this.seq++, run };
    let i = heap.length;
    heap.push(e);
    while (i > 0) {
      const up = (i - 1) >> 1;
      if (heap[up]!.t < t || (heap[up]!.t === t && heap[up]!.k < e.k)) break;
      heap[i] = heap[up]!;
      i = up;
    }
    heap[i] = e;
  }
  private pop(): { t: number; run: () => void } {
    const { heap } = this;
    const top = heap[0]!, last = heap.pop()!;
    if (heap.length) {
      let i = 0;
      const less = (a: typeof last, b: typeof last) => a.t < b.t || (a.t === b.t && a.k < b.k);
      for (;;) {
        let c = i * 2 + 1;
        if (c >= heap.length) break;
        if (c + 1 < heap.length && less(heap[c + 1]!, heap[c]!)) c++;
        if (!less(heap[c]!, last)) break;
        heap[i] = heap[c]!;
        i = c;
      }
      heap[i] = last;
    }
    return top;
  }

  /** Who comes, and what for: from everybody's plan. */
  private async come(rest: () => Promise<void>): Promise<void> {
    const { days } = this;
    const where = this.file.places[this.placeId]!;
    interface Guest {
      who: number;
      what: string;
      /** Leaves the last place. */
      t: number;
      by: number;
      from: number;
      goal: number;
      taken: boolean;
    }
    const guests: Guest[] = [];
    for (let who = 0; who < days.people; who++) {
      const plan = days.plan(who);
      for (let i = 1; i < plan.length - 1; i++) {
        const b = plan[i]!;
        if (b.place < 0 || days.places[b.place]!.building !== where.building) continue;
        const same = plan[i - 1]!.place >= 0 && days.places[plan[i - 1]!.place]?.building === where.building;
        guests.push({ who, what: b.what, t: plan[i - 1]!.to, by: b.to, from: same ? -1 : plan[i - 1]!.place, goal: plan[i + 1]!.place, taken: false });
      }
      if (who % 200 === 0) await rest();
    }
    guests.sort((a, b) => a.t - b.t || a.who - b.who);
    const seed = days.file.seed;
    const go = (z: Zone, name: string, r: Role, list: Guest[]) => {
      const party = this.visits.length;
      const t = Math.max(...list.map((g) => g.t));
      const pace = Math.min(...list.map((g) => days.paceOf(g.who)));
      const end = { left: list.length, end: 0 };
      list.forEach((g, i) => {
        g.taken = true;
        const lean = list.length > 1 ? [-1, 1, 0.1, -0.6][i % 4]! : (chance(seed, g.who, K.lean!) - 0.5) * 1.5;
        this.start(z, name, r, { who: g.who, party, nth: i, of: list.length, pace, lean, t: t + (i > 1 ? 1.1 : 0.15 * i), by: Math.max(...list.map((q) => q.by)), from: list[0]!.from, goal: list[0]!.goal, end });
      });
    };
    // Zones that ask for somebody now and then.
    for (const z of this.zones) {
      if (!z.every) continue;
      for (const [name, r] of Object.entries(rolesOf(this.file, z))) {
        let t = z.hours[0] * 3600, n = 0;
        while ((t += 60 * between(z.every, chance(seed, word(z.id), K.every! + n))) < z.hours[1] * 3600) {
          n++;
          const wide = r.only ? 2700 : 900;
          const free = guests.filter((g) => !g.taken && z.for.includes(g.what) && g.t > t - wide && g.t < t + wide && g.by - g.t > 900 && (!r.only || days.typeOf(g.who) === r.only));
          const got: Guest[] = [];
          while (got.length < r.count && free.length) {
            const g = pickBy(free, (q) => (r.likes?.[days.typeOf(q.who)] ?? 1) / (got.length && got[0]!.from !== q.from ? 6 : 1), chance(seed, word(z.id) + n, K.pick! + got.length))!;
            free.splice(free.indexOf(g), 1);
            got.push(g);
          }
          if (got.length === r.count) go(z, name, r, got);
        }
      }
      await rest();
    }
    // Counters: people of the same class who leave together eat together.
    const open = this.zones.filter((z) => !z.every);
    for (let i = 0; i < guests.length; i++) {
      const g = guests[i]!;
      if (g.taken) continue;
      const z = open.find((o) => o.for.includes(g.what) && (o.stall || chance(seed, g.who, K.share! + i) < (o.share ?? 1)) && g.t > o.hours[0] * 3600 - 600 && g.t < o.hours[1] * 3600);
      if (!z) continue;
      const [name, r] = Object.entries(rolesOf(this.file, z))[0]!;
      const list = [g];
      const size = z.stall && g.from >= 0 ? 1 + Math.floor(chance(seed, g.who, K.party!) ** 1.3 * 3.99) : 1;
      for (let k = i + 1; k < guests.length && list.length < size && guests[k]!.t < g.t + 45; k++) if (!guests[k]!.taken && guests[k]!.from === g.from && guests[k]!.what === g.what) list.push(guests[k]!);
      go(z, name, r, list);
    }
    // Behind the counters: people who are not in anybody's plan.
    let staff = days.people;
    for (const z of this.zones)
      for (const [name, r] of Object.entries(rolesOf(this.file, z))) {
        if (r.steps[0]?.do !== 'post') continue;
        const st = this.space.data.stalls!.find((s) => s.id === z.stall)!;
        const before = Object.values(rolesOf(this.file, z)).slice(0, Object.keys(rolesOf(this.file, z)).indexOf(name)).reduce((n, o) => n + o.count, 0);
        const spots = st.staff.map((id) => this.space.data.spots.find((o) => o.id === id)!).filter((s, i, all) => !all.slice(0, i).some((o) => near(o.p[0], o.p[1], s.p[0], s.p[1]) < 0.6));
        for (const s of spots.slice(before, before + r.count)) {
          const act: Act = { t0: z.hours[0] * 3600, t1: z.hours[1] * 3600, how: 'stay', u: s.p[0], v: s.p[1], yaw: s.yawDeg, u0: s.p[0], v0: s.p[1], moves: r.steps[0].moves, lift: 0, thing: null };
          this.visits.push({ id: this.visits.length, who: staff++, zone: z.id, role: name, type: 'student', party: -1, nth: 0, of: 1, pace: 1.2, lean: 0, wear: r.wear ?? null, acts: [act], end: 'done', among: [{ key: `staff:${z.stall}`, from: 0, to: 86400 }], dress: 0 });
        }
      }
  }

  private start(z: Zone, role: string, r: Role, g: { who: number; party: number; nth: number; of: number; pace: number; lean: number; t: number; by: number; from: number; goal: number; end: Going['partyEnd'] }): void {
    // The door that is on the way.
    let door = this.doors[0]!, best = Infinity;
    const mid = this.map.space.data.stalls?.[4]?.p ?? [this.doors[0]!.u, this.doors[0]!.v];
    for (const d of this.doors) {
      const far = (this.outdoors?.meters({ place: g.from, door: d.id }) ?? 0) + this.map.meters(this.map.field(`door:${d.id}`, d.u, d.v), mid[0]!, mid[1]! - 6) + 12 * chance(this.days.file.seed, g.party, K.door! + word(d.id));
      if (far < best) [best, door] = [far, d];
    }
    const v: Going = {
      id: this.visits.length, who: g.who, zone: z.id, role, type: this.days.typeOf(g.who), party: g.party, nth: g.nth, of: g.of, pace: g.pace, lean: g.lean, wear: r.wear ?? null, acts: [], end: 'going', among: [], dress: 0,
      z, steps: r.steps, n: 0, u: door.u, v: door.v, yaw: 0, hub: this.map.field(`door:${door.id}`, door.u, door.v), seat: null, thing: null, sat: false, settled: g.t, by: g.by,
      origin: { place: g.from, door: door.id }, goal: g.goal, counter: null, been: [], waits: 0, has: this.habits[this.days.typeOf(g.who)]?.has ?? null, kept: null, put: null, partyEnd: g.end,
    };
    this.visits.push(v);
    this.at(g.t, () => this.next(v, g.t));
  }

  private odds(v: Going, k: string, n = v.n): number {
    return chance(this.days.file.seed + this.days.day * 7919, v.who, K[k]! + n * 101);
  }

  // ---------- acts ----------

  /** Whatever is going on ends now. */
  private close(v: Going, t: number): void {
    const a = v.acts[v.acts.length - 1];
    if (a && a.t1 > t) a.t1 = t;
  }
  private add(v: Going, a: Act): void {
    if (v.has) a.has = v.has;
    v.acts.push(a);
  }
  private stay(v: Going, t: number, moves: Mix, more: Partial<Act> = {}): Act {
    if (more.say) moves = this.habits[v.type]?.moves?.[more.say] ?? moves;
    this.close(v, t);
    const a: Act = { t0: t, t1: Infinity, how: 'stay', u: v.u, v: v.v, yaw: v.yaw, u0: v.u, v0: v.v, moves, lift: v.seat?.lift ?? 0, thing: v.thing, ...(v.seat ? { seat: v.seat.kind } : {}), ...more };
    this.add(v, a);
    return a;
  }
  /** A walk from where somebody is to a place. Returns when they are there. `until`: not before. */
  private walk(v: Going, t: number, u: number, w: number, yaw: number, hub: Field | null, until = 0): number {
    if (v.seat) t = this.rise(v, t);
    const f = hub ?? v.hub ?? this.map.field(`at:${u.toFixed(2)},${w.toFixed(2)}`, u, w);
    const back = !hub && v.hub !== null;
    let long = back ? this.map.meters(f, u, w) : this.map.meters(f, v.u, v.v);
    if (!Number.isFinite(long)) long = near(v.u, v.v, u, w);
    const a: Act = { t0: t, t1: 0, how: 'walk', u, v: w, yaw, u0: v.u, v0: v.v, field: f, back, lift: 0, thing: v.thing };
    if (!v.acts.length) {
      a.from = v.origin;
      long += this.outdoors?.meters(v.origin) ?? 0;
    }
    this.close(v, t);
    a.t1 = Math.max(t + long / v.pace + EASE, until);
    this.add(v, a);
    [v.u, v.v, v.yaw, v.hub] = [u, w, yaw, hub];
    return (v.settled = a.t1);
  }
  private step(v: Going, t: number, u: number, w: number, yaw: number): number {
    this.close(v, t);
    const end = t + near(v.u, v.v, u, w) / STEP_PACE + EASE;
    this.add(v, { t0: t, t1: end, how: 'step', u, v: w, yaw, u0: v.u, v0: v.v, lift: 0, thing: v.thing });
    [v.u, v.v, v.yaw, v.hub] = [u, w, yaw, null];
    return (v.settled = end);
  }
  /** To a seat, and down. */
  private take(v: Going, t: number, seat: Seat): number {
    seat.free = Infinity;
    seat.by = v.party;
    const there = this.walk(v, t, seat.u, seat.v, seat.yaw, null);
    const end = there + DOWN;
    this.add(v, { t0: there, t1: end, how: 'down', u: seat.at[0], v: seat.at[1], yaw: seat.yaw, u0: seat.u, v0: seat.v, lift: seat.lift, thing: v.thing, seat: seat.kind });
    v.among.push({ key: `table:${seat.table}`, from: there, to: Infinity });
    v.seat = seat;
    [v.u, v.v] = seat.at;
    v.hub = null;
    v.settled = end;
    return end;
  }
  private rise(v: Going, t: number): number {
    const s = v.seat!;
    this.close(v, t);
    this.add(v, { t0: t, t1: t + UP, how: 'up', u: s.u, v: s.v, yaw: s.yaw, u0: s.at[0], v0: s.at[1], lift: s.lift, thing: v.thing, seat: s.kind });
    v.among[v.among.length - 1]!.to = t + UP;
    if (v.kept !== s) s.free = Math.max(s.free === Infinity ? 0 : s.free, t + UP + 4);
    v.seat = null;
    [v.u, v.v] = [s.u, s.v];
    return t + UP;
  }

  // ---------- steps ----------

  private next(v: Going, t: number): void {
    for (;;) {
      const s = v.steps[v.n++];
      if (!s) return this.leave(v, t);
      if (s.when === 'sat' && !v.sat) continue;
      if (s.when === 'stood' && v.sat) continue;
      if (s.chance !== undefined && this.odds(v, 'step') >= s.chance) continue;
      const on = this.act(v, s, t);
      if (on === null) return;
      t = on;
      if (on !== v.settled && on > v.settled) v.settled = on;
      const then = t;
      // Others may change the room until then.
      this.at(then, () => this.next(v, then));
      return;
    }
  }

  /** Does a step. The time it is over, or null when something else will say so. */
  private act(v: Going, s: Step, t: number): number | null {
    const say = s.say ? { say: s.say } : {};
    switch (s.do) {
      case 'line': {
        this.choose(v, t, s, 0);
        return null;
      }
      case 'order': {
        const long = between(v.z.order!, this.odds(v, 'order'));
        this.stay(v, t, s.moves, say);
        const end = t + long;
        this.at(end, () => {
          const c = v.counter!;
          c.q.shift();
          this.shift(c, 0, end);
          this.next(v, end);
        });
        return null;
      }
      case 'collect': {
        const c = v.counter!;
        const ready = t + between(v.z.cook!, this.odds(v, 'cook') ** 1.4);
        // The spot in front is for the next one: stand aside.
        const nook = c.nooks.filter((n) => n.free <= t).sort((a, b) => near(a.u, a.v, v.u, v.v) - near(b.u, b.v, v.u, v.v) + 0)[Math.floor(this.odds(v, 'nook') * Math.min(4, c.nooks.filter((n) => n.free <= t).length))];
        let now = t;
        const pick = [...c.pickup].sort((a, b) => a.free - b.free)[0]!;
        if (nook) {
          now = this.step(v, t, nook.u, nook.v, nook.yaw);
          this.stay(v, now, s.moves, say);
        } else {
          // No room to wait: at the counter itself, one after the other.
          now = Math.max(t, pick.free + 0.5);
          if (now > t) this.stay(v, t, s.moves, say);
        }
        const go = Math.max(ready, now + 1.5, pick.free + 0.5);
        const there = this.step(v, go, pick.u, pick.v, pick.yaw);
        if (nook) nook.free = go + 1.5;
        this.stay(v, there, { take: 1 });
        const end = there + 2.2;
        pick.free = end + 0.8;
        for (const a of v.among) a.to = Math.min(a.to, end);
        const sits = v.steps.findIndex((o, i) => i >= v.n && o.do === 'sit');
        const stays = sits >= 0 && (v.steps[sits]!.chance === undefined || chance(this.days.file.seed + this.days.day * 7919, v.who, K.step! + (sits + 1) * 101) < v.steps[sits]!.chance!);
        const got = pickBy(Object.entries(v.z.gives!), (g) => g[1], this.odds(v, 'thing'))![0];
        v.thing = got === 'tray' && !stays ? 'bag' : got;
        v.hub = this.map.field(`pickup:${pick.id}`, pick.u, pick.v);
        v.end = 'served';
        this.count.served++;
        return end;
      }
      case 'sit': {
        if (s.again && v.kept) {
          const mine = v.kept;
          v.kept = null;
          return this.take(v, t, mine);
        }
        const seat = this.seatFor(v, s, t);
        if (!seat) {
          this.count.noSeat++;
          if (v.thing === 'tray') v.thing = 'bag';
          return t;
        }
        v.sat = true;
        if (s.keep) v.kept = seat;
        return this.take(v, t, seat);
      }
      case 'stay': {
        const range: [number, number] = s.minutes ? [s.minutes[0] * 60, s.minutes[1] * 60] : s.seconds!;
        let end = t + between(range, this.odds(v, 'stay'));
        // The next class does not wait.
        if (s.minutes) end = Math.max(t + Math.min(240, range[0]), Math.min(end, v.by - 60));
        this.stay(v, t, s.moves, { ...say, ...(s.turns ? { turns: true } : {}) });
        const last = v.of > 1 && v.sat && !v.steps.slice(v.n).some((o) => o.do === 'stay');
        if (!last) return end;
        // Who came together leaves together.
        const p = v.partyEnd;
        this.at(end, () => {
          p.left--;
          p.end = Math.max(p.end, end);
          const wait = (now: number, tries: number) => {
            if (p.left > 0 && tries < 40) this.at(now + 20, () => wait(now + 20, tries + 1));
            else {
              const go = now + 0.8 + 1.7 * v.nth;
              this.at(go, () => this.next(v, go));
            }
          };
          wait(end, 0);
        });
        return null;
      }
      case 'go': {
        const to = this.find(v, s.to, t);
        if (!to) return t;
        v.been.push(to.id);
        const hub = this.map.field(`use:${to.id}`, to.u, to.v);
        const long = this.map.meters(hub, v.seat ? v.seat.u : v.u, v.seat ? v.seat.v : v.v) / v.pace + (v.seat ? UP : 0);
        // Somebody is still there: take one's time.
        const go = Math.max(t, to.free - long);
        const there = this.walk(v, go, to.u, to.v, to.yaw, hub);
        const then = v.steps[v.n];
        to.free = there + (then?.do === 'stay' ? between(then.minutes ? [then.minutes[0] * 60, then.minutes[1] * 60] : then.seconds!, this.odds(v, 'stay', v.n + 1)) : 2.4) + 1;
        return there;
      }
      case 'take':
        v.thing = s.thing;
        return t;
      case 'drop': {
        if (!v.thing) return t;
        if (v.seat) {
          // Left on the table, for somebody else to clear.
          if (v.thing === 'tray') {
            const to = t + 60 * (3 + 9 * this.odds(v, 'left'));
            const at = v.seat;
            this.left.push({ u: at.at[0], v: at.at[1], yaw: at.yaw, lift: at.lift, thing: v.thing, from: t, to });
            at.free = to;
          }
          v.thing = null;
          return t;
        }
        this.stay(v, t, { take: 1 });
        v.thing = null;
        return t + 1.6;
      }
      case 'put': {
        if (!v.seat || !v.has) return t;
        const { at, yaw, lift } = v.seat;
        this.left.push((v.put = { u: at[0], v: at[1], yaw, lift, thing: v.has, from: t, to: 86400 }));
        v.has = s.keeps ?? null;
        return t;
      }
      case 'fetch':
        this.fetch(v, t);
        return t;
      case 'post':
        return null;
    }
  }

  private fetch(v: Going, t: number): void {
    if (!v.put) return;
    v.put.to = t;
    v.has = v.put.thing;
    v.put = null;
  }

  private leave(v: Going, t: number): void {
    if (v.end === 'going') v.end = 'done';
    this.fetch(v, t);
    if (v.kept) {
      if (v.kept !== v.seat) v.kept.free = t;
      v.kept = null;
    }
    let door = this.doors[0]!, best = Infinity;
    for (const d of this.doors) {
      const far = (this.outdoors?.meters({ place: v.goal, door: d.id }) ?? 0) + this.map.meters(this.map.field(`door:${d.id}`, d.u, d.v), v.seat?.u ?? v.u, v.seat?.v ?? v.v);
      if (far < best) [best, door] = [far, d];
    }
    if (!v.acts.length) return;
    if (v.thing === 'tray') v.thing = null;
    const end = this.walk(v, t, door.u, door.v, door.yaw, this.map.field(`door:${door.id}`, door.u, door.v));
    const a = v.acts[v.acts.length - 1]!;
    a.to = { place: v.goal, door: door.id };
    a.t1 = end + (this.outdoors?.meters(a.to) ?? 0) / v.pace;
    if (v.partyEnd.left > 0 && v.sat === false) v.partyEnd.left--;
  }

  // ---------- lines ----------

  /** Which counter: how good it is, how long the line looks. Friends go where the first one goes. */
  private choose(v: Going, t: number, s: Step & { do: 'line' }, tries: number, not: string[] = []): void {
    const lead = v.nth > 0 ? (this.visits[v.party] as Going) : null;
    let c = lead?.counter && !not.includes(lead.counter.id) ? lead.counter : null;
    let z = lead && c ? lead.z : v.z;
    const what = v.z.for;
    if (!c) {
      const open = this.zones.filter((o) => o.stall && o.pull && o.for.some((f) => what.includes(f)) && !not.includes(o.stall) && t > o.hours[0] * 3600 - 300 && t < o.hours[1] * 3600 - 900);
      const at = pickBy(open, (o) => {
        const k = this.counters.get(o.stall!)!;
        if (k.q.length > k.spots.length - 1) return 0;
        return o.pull! * Math.exp((-k.q.length * k.pace) / (420 + 500 * this.odds(v, 'patient', 0)));
      }, this.odds(v, 'stall', tries));
      if (!at) {
        // Every line is full: some sit down until it is shorter, the others have a look and go.
        const rest = v.waits < 2 && t < v.by - 1500 && this.odds(v, 'pick', v.waits) < 0.6 ? this.seatFor(v, { do: 'sit' }, t) : null;
        if (rest) {
          v.waits++;
          const down = this.take(v, t, rest);
          this.stay(v, down, { sit_phone: 3, sit: 2, sit_talk: 1 });
          const end = down + 60 * (2 + 4 * this.odds(v, 'stay', v.waits));
          this.at(end, () => this.choose(v, end, s, tries + 1));
          return;
        }
        this.count.gaveUp++;
        v.end = 'left';
        if (v.partyEnd.left > 0) v.partyEnd.left--;
        v.n = v.steps.length;
        if (v.acts.length) return this.leave(v, t);
        const any = [...this.counters.values()][Math.floor(this.odds(v, 'nook') * this.counters.size)]!;
        const free = any.nooks.filter((n) => n.free <= t);
        const nook = free[Math.floor(this.odds(v, 'pick') * free.length)];
        if (!nook) return;
        const there = this.walk(v, t, nook.u, nook.v, nook.yaw, null);
        nook.free = there + 12;
        this.stay(v, there, { look_up: 1 });
        this.at(there + 8, () => this.leave(v, there + 8));
        return;
      }
      z = at;
      c = this.counters.get(at.stall!)!;
    }
    v.z = z;
    v.zone = z.id;
    v.counter = c;
    // When they will be at the end of the line; who is there by then decides where that is.
    const guess = c.spots[Math.min(c.spots.length - 1, c.q.length)]!;
    const f = v.hub ?? this.map.field(`pickup:${c.pickup[0]!.id}`, c.pickup[0]!.u, c.pickup[0]!.v);
    const long = this.map.meters(f, guess.u, guess.v) + (v.acts.length ? 0 : (this.outdoors?.meters(v.origin) ?? 0));
    const there = t + (Number.isFinite(long) ? long : 10) / v.pace + EASE;
    const counter = c;
    this.at(there, () => this.join(v, counter, t, there, s, tries, not));
  }

  private join(v: Going, c: Counter, from: number, t: number, s: Step & { do: 'line' }, tries: number, not: string[]): void {
    const n = c.q.length;
    if (n >= c.spots.length) return this.choose(v, from, s, tries + 1, [...not, c.id]);
    const spot = this.inLine(c, n, v);
    const ahead = c.q[n - 1];
    const there = this.walk(v, from, spot.u, spot.v, spot.yaw, null, Math.max(t, ahead ? ahead.settled + 0.4 : 0));
    v.hub = null;
    c.q.push(v);
    v.among.push({ key: 'lines', from: there, to: Infinity, loose: true }, { key: `line:${c.id}`, from: there, to: Infinity });
    this.count.longest = Math.max(this.count.longest, c.q.length);
    this.stay(v, there, s.moves, s.say ? { say: s.say } : {});
    if (n === 0) return this.front(v, there);
    // Nobody waits for ever.
    const last = there + 60 * (14 + 22 * this.odds(v, 'patient', 0));
    this.at(last, () => {
      const i = c.q.indexOf(v);
      if (v.counter !== c || i < 3) return;
      c.q.splice(i, 1);
      for (const a of v.among) a.to = Math.min(a.to, last);
      this.shift(c, i, last);
      this.count.gaveUp++;
      v.end = 'left';
      if (v.partyEnd.left > 0) v.partyEnd.left--;
      v.n = v.steps.length;
      this.leave(v, Math.max(last, v.settled));
    });
  }

  /** Nobody stands on a dot: some leave more room than others, a bit to a side, not quite straight. Always the same for one person. */
  private inLine(c: Counter, n: number, v: Going): { u: number; v: number; yaw: number } {
    const s = c.spots[n]!;
    if (n === 0) return s;
    const { seed } = this.days.file;
    const [a, b] = [(chance(seed, v.who, K.gap!) - 0.5) * 0.4, (chance(seed, v.who, K.gap! + 1) - 0.5) * 0.2];
    const yaw = s.yaw + (chance(seed, v.who, K.gap! + 2) - 0.5) * 30;
    // Along the line: toward the one ahead, not the way the counter faces.
    const o = c.spots[n - 1]!;
    const long = Math.max(0.1, near(s.u, s.v, o.u, o.v));
    const [du, dv] = [(o.u - s.u) / long, (o.v - s.v) / long];
    const [p, q] = [c.q[n - 1], c.q[n + 1]];
    for (let k = a; k > -0.31; k -= 0.06) {
      const at = { u: s.u + du * k - dv * b, v: s.v + dv * k + du * b, yaw };
      if (this.map.free(at.u, at.v) && !(p && near(p.u, p.v, at.u, at.v) < 0.57) && !(q && near(q.u, q.v, at.u, at.v) < 0.57)) return at;
    }
    return { u: s.u, v: s.v, yaw };
  }

  /** Somebody is gone from place `i`: the others move up, one after the other, not all at once. */
  private shift(c: Counter, i: number, t: number): void {
    let before = t + 0.35;
    for (let k = i; k < c.q.length; k++) {
      const v = c.q[k]!;
      const spot = this.inLine(c, k, v);
      const go = Math.max(before + 0.25 + 0.55 * chance(this.days.file.seed, v.who, K.lag! + Math.round(t)), v.settled);
      const was = v.acts[v.acts.length - 1]!;
      const end = this.step(v, go, spot.u, spot.v, spot.yaw);
      this.stay(v, end, was.moves ?? { wait: 1 }, was.say ? { say: was.say } : {});
      before = go;
      if (k === 0) this.front(v, end);
    }
  }
  private front(v: Going, t: number): void {
    this.at(t, () => this.next(v, t));
  }

  // ---------- seats and things ----------

  private seatFor(v: Going, s: Step & { do: 'sit' }, t: number): Seat | null {
    // A friend has a table already?
    const mine = this.seats.filter((q) => q.by === v.party && q.free === Infinity);
    const tables = new Map<string, Seat[]>();
    for (const q of this.seats) if (!s.kinds || s.kinds.includes(q.kind)) tables.set(q.table, [...(tables.get(q.table) ?? []), q]);
    const from = v.hub ?? this.map.field(`door:${this.doors[0]!.id}`, this.doors[0]!.u, this.doors[0]!.v);
    const want = v.of - v.nth, laid = s.laid ?? null;
    let best: Seat | null = null, least = Infinity;
    for (const [id, list] of tables) {
      const free = list.filter((q) => q.free <= t + 5 && q.laid === laid);
      if (!free.length) continue;
      const friends = mine.some((q) => q.table === id);
      const strangers = list.filter((q) => q.free === Infinity && q.by !== v.party).length;
      if (s.empty && strangers && !friends) continue;
      const far = this.map.meters(from, list[0]!.u, list[0]!.v);
      if (!Number.isFinite(far)) continue;
      let cost = (s.far ? -far : far) * 0.6 + strangers * (list.length > 6 ? 2.5 : 7) + 12 * chance(this.days.file.seed, v.party, K.seat! + word(id));
      if (friends) cost -= 100;
      else if (free.length < want) cost += 40;
      if (cost >= least) continue;
      least = cost;
      // Across from a friend, or beside; away from strangers.
      const taken = list.filter((q) => q.free === Infinity);
      best = [...free].sort((a, b) => this.seatCost(a, taken, v.party) - this.seatCost(b, taken, v.party) || (a.id < b.id ? -1 : 1))[0]!;
    }
    return best;
  }
  private seatCost(q: Seat, taken: Seat[], party: number): number {
    return taken.reduce((n, o) => n + (o.by === party ? near(q.at[0], q.at[1], o.at[0], o.at[1]) : 4 / Math.max(0.4, near(q.at[0], q.at[1], o.at[0], o.at[1]))), 0);
  }

  private find(v: Going, to: Where, t: number): { id: string; u: number; v: number; yaw: number; free: number } | null {
    if ('spot' in to) {
      const s = this.space.data.spots.find((o) => o.id === to.spot);
      return s ? { id: s.id, u: s.p[0], v: s.p[1], yaw: s.yawDeg, free: 0 } : null;
    }
    const [u, w] = v.seat ? [v.seat.u, v.seat.v] : [v.u, v.v];
    let best = null, least = Infinity;
    for (const s of this.services) {
      if (s.kind !== to.service || (to.good !== undefined && s.good !== to.good) || (to.next && v.been.includes(s.id))) continue;
      const far = this.map.meters(this.map.field(`use:${s.id}`, s.u, s.v), u, w);
      const cost = far + Math.max(0, s.free - t) * 1.2;
      if (cost < least) [best, least] = [s, cost];
    }
    return best;
  }
}

export function stageOf(space: Space, map: RoomMap, lobby: string): Stage {
  const { frame, floors, data } = space;
  const light = (room: { zone?: string } | null | undefined) => data.zones.findIndex((o) => o.id === room?.zone) + 1;
  const zones = new Set(data.rooms.filter((r) => map.rooms.includes(r.id)).map(light).filter((n) => n > 0));
  return {
    frame, indoors: true, center: frame.point(map.u0 + map.nu * 0.125, map.v0 + map.nv * 0.125), lobby: light(data.rooms.find((r) => r.id === lobby)),
    building: data.id, zones, seenFrom: new Set(data.zones.flatMap((z, i) => (zones.has(i + 1) || z.sees.some((o) => zones.has(data.zones.findIndex((q) => q.id === o) + 1)) ? [i + 1] : []))),
    way(a, lean) {
      if (a.course) return [[a.u0, a.v0] as UV, ...a.course, [a.u, a.v] as UV].flatMap(([p, q]) => [...frame.point(p, q)]);
      const [u, v] = a.via?.[0] ?? (a.back ? [a.u, a.v] : [a.u0, a.v0]);
      const open = map.way(a.field!, u, v, a.back === true, lean);
      if (!a.via) return open;
      const rest = a.via.slice(1).flatMap(([p, q]) => [frame.point(p, q)]);
      return a.back ? [...open, ...rest.flat(), ...frame.point(a.u, a.v)] : [...frame.point(a.u0, a.v0), ...rest.reverse().flat(), ...open];
    },
    level(u, v) {
      const cell = map.cell(u, v);
      const h = cell < 0 ? 0 : map.floor[cell]!;
      const [x, z] = frame.point(u, v);
      return floors.floorAt(x, z, h + 0.35) ?? h;
    },
    floorAt: (x, z, y) => floors.floorAt(x, z, y + 0.5) ?? y,
    zoneAt: (x, y, z) => light(space.roomAt(x, y, z)),
  };
}
