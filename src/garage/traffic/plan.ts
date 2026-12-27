/**
 * A garage's day, worked out once: every car belongs to a person who comes, parks in one bay and leaves again. Who stands
 * where at any time is looked up in it (`at`), so nothing has to be played while nobody is near. How full it is follows the
 * curve in public/data/garage/traffic.json. Pure. Times are seconds since midnight.
 */
import type { CarType } from '../../cars/catalog';
import { between, chance, pickBy, word } from '../../people/life/chance';
import { type Block, line } from '../../people/life/day';
import { type Bay, type Lean, type Street, type Ways, sizeOf } from './ways';

export interface TrafficFile {
  version: number;
  garage: string;
  seed: number;
  /** [hour, share of all bays that are taken]. */
  full: [number, number][];
  classes: { weightOfNext: number[]; early: [number, number]; after: [number, number]; work: number };
  floors: { up: number; near: number; luck: number };
  types: Record<Bay['kind'], Record<string, number>>;
  streets: Street[];
}
/** Somebody of the campus who comes by car: when they have to be out of it, and when they are back. */
export interface Commuter { who: number; from: number; to: number }
export interface Stay {
  id: string;
  /** Number of the person: one of the people of the campus (day.ts), or more of the same kind from EXTRA on. */
  who: number;
  type: CarType;
  /** Index of the bay in Ways.bays. */
  bay: number;
  /** Parked from, to. All day: -Infinity, Infinity. */
  from: number;
  to: number;
  /** Streets it comes from and leaves by: indexes in Ways.streets. */
  way: [number, number];
  lean: Lean;
}
export const EXTRA = 1_000_000;
const H = 3600;
/** Seconds between two people in the same bay, at least. */
const APART = 300;
const BIN = 300;
const K = Object.fromEntries(['time', 'next', 'after', 'long', 'work', 'luck', 'type', 'in', 'out', 'side', 'fore', 'turn', 'walk', 'leave'].map((k) => [k, word(k)])) as Record<string, number>;

/** Everybody whose day begins and ends at this garage. `plan`: Days.plan. */
export function commuters(days: { people: number; plan(who: number): Block[]; places: readonly { building: string }[] }, building: string, seed: number): Commuter[] {
  const out: Commuter[] = [];
  for (let who = 0; who < days.people; who++) {
    const plan = days.plan(who), first = plan[0]!, last = plan[plan.length - 1]!;
    if (first.place < 0 || days.places[first.place]!.building !== building) continue;
    // down the stairs before the day begins, and up again
    out.push({ who, from: first.to - 60 * between([2, 7], chance(seed, who, K.walk!)), to: last.from + 60 * between([1, 5], chance(seed, who, K.walk! + 1)) });
  }
  return out;
}

export class Plan {
  /** By arrival. */
  readonly stays: Stay[] = [];
  /** By departure. */
  readonly leaving: Stay[];
  /** Bays nobody can drive into: under the roof a car stands there and never moves. */
  readonly still: Stay[] = [];

  constructor(readonly file: TrafficFile, private readonly ways: Ways, people: readonly Commuter[], classes: { starts: readonly number[]; minutes: number }) {
    const { seed } = file, { bays } = ways, inside = file.streets.flatMap((s, i) => (s.way === 'in' ? [i] : [])), outside = file.streets.flatMap((s, i) => (s.way === 'out' ? [i] : []));
    const c = (k: string, who: number, n = 0) => chance(seed, who, K[k]! + n * 7);
    const free = new Float64Array(bays.length).fill(-1e9);
    const types = new Map<Bay, [CarType, number][]>();
    const fitting = (b: Bay) => {
      let t = types.get(b);
      if (!t) types.set(b, (t = (Object.entries(file.types[b.kind]) as [CarType, number][]).filter(([k]) => ways.takes(b, sizeOf(k)))));
      return t;
    };
    const lean = (who: number, b: Bay): Lean => (b.end ? { side: 0.1 * (c('side', who) - 0.5), fore: 0.06 * c('fore', who), turn: 0.01 * (c('turn', who) - 0.5) }
      : { side: 0.1 * (c('side', who) - 0.5), fore: 0.06 * c('fore', who), turn: 0.012 * (c('turn', who) - 0.5) });
    const usable: Bay[] = [];
    for (const b of bays) {
      if (fitting(b).length) usable.push(b);
      else if (b.level < ways.d.levels.length - 1 && !ways.empty.has(b.at)) this.still.push({ id: `stay:still.${b.at}`, who: EXTRA * 2 + b.at, type: b.kind === 'end' ? 'compact_sedan' : 'hot_hatch', bay: b.at, from: -Infinity, to: Infinity, way: [0, 0], lean: { side: 0, fore: 0, turn: 0 } });
    }
    // what makes a bay good: few ramps, near the stairs; the rest is luck
    const stairs = ways.d.towers.map((t) => [(t[0]! + t[1]!) / 2, (t[2]! + t[3]!) / 2] as const);
    const cost = usable.map((b) => (file.floors.up * ways.height(b.level, b.u, b.v)) / 3 + (file.floors.near * Math.min(...stairs.map(([u, v]) => Math.hypot(u - b.u, v - b.v)))) / 40);
    const park = (who: number, from: number, to: number): Stay | null => {
      let best = -1, least = Infinity;
      const luck = Math.floor(c('luck', who) * 1e6);
      for (let i = 0; i < usable.length; i++) {
        if (free[usable[i]!.at]! > from - APART || cost[i]! >= least) continue;
        const x = cost[i]! + file.floors.luck * ((((i * 7919 + luck) * 2654435761) >>> 0) / 4294967296);
        if (x < least) (least = x), (best = i);
      }
      if (best < 0) return null;
      const b = usable[best]!;
      const s: Stay = {
        id: `stay:${who}`, who, type: pickBy(fitting(b), (t) => t[1], c('type', who))![0], bay: b.at, from, to, lean: lean(who, b),
        way: [pickBy(inside, (i) => file.streets[i]!.weight, c('in', who))!, pickBy(outside, (i) => file.streets[i]!.weight, c('out', who))!],
      };
      free[b.at] = to;
      this.stays.push(s);
      return s;
    };

    // Those who are there all night, then everybody in the order they come.
    const all = bays.length, share = (t: number) => line(file.full, t / H) * all;
    let extra = EXTRA;
    for (let n = Math.round(share(0)) - this.still.length; n > 0; n--) park(extra++, -Infinity, Infinity);
    const known = [...people].filter((p) => p.to - p.from > 600).sort((a, b) => a.from - b.from || a.who - b.who);
    const present: Stay[] = [], night = this.stays.length + this.still.length;
    const starts = classes.starts.map((s) => s * H);
    let at = 0;
    for (let t = 5 * H; t < 24 * H; t += BIN) {
      const end = t + BIN, coming: { who: number; from: number; to: number }[] = [];
      while (at < known.length && known[at]!.from < end) coming.push(known[at++]!);
      for (let i = present.length - 1; i >= 0; i--) if (present[i]!.to <= end) present.splice(i, 1);
      // more of them go home than the plan says, or more people come, until the curve is met
      const want = Math.round(share(end) - night - present.length - coming.length);
      if (want < 0) {
        const go = present.filter((s) => s.who >= EXTRA && s.from < t - 1800).sort((a, b) => a.to - b.to || a.who - b.who).slice(0, -want);
        for (const s of go) {
          s.to = t + BIN * c('leave', s.who);
          free[s.bay] = s.to;
          present.splice(present.indexOf(s), 1);
        }
      }
      for (let n = 0; n < want; n++) {
        const who = extra++, from = t + BIN * c('time', who), slot = starts.findIndex((s) => s > from + 60 * file.classes.early[0]);
        let to: number;
        if (slot < 0 || c('work', who) < file.classes.work) to = from + H * between(from < 10 * H ? [5, 9] : [0.75, 3.5], c('long', who));
        else {
          const last = slot + Math.max(0, file.classes.weightOfNext.indexOf(pickBy(file.classes.weightOfNext, (x) => x, c('next', who))!));
          to = starts[Math.min(starts.length - 1, last)]! + 60 * (classes.minutes + between(file.classes.after, c('after', who)));
        }
        coming.push({ who, from, to });
      }
      coming.sort((a, b) => a.from - b.from || a.who - b.who);
      for (const p of coming) {
        const s = park(p.who, p.from, Math.min(p.to, 24 * H - 600));
        if (s && s.to > end) present.push(s);
      }
    }
    this.stays.sort((a, b) => a.from - b.from || a.who - b.who);
    this.leaving = [...this.stays].sort((a, b) => a.to - b.to || a.who - b.who);
  }

  /** Who stands in the garage at a time. */
  at(t: number): Stay[] {
    return [...this.still, ...this.stays.filter((s) => s.from <= t && s.to > t)];
  }
}
