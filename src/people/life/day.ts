/**
 * The day everybody has. A person is a number; type, pace and plan are worked out from it (chance.ts), so `at(who, t)` answers
 * where somebody is at any time without playing what came before. Pure. Data: public/data/people/schedule.json.
 * Times are seconds since midnight.
 */
import { between, chance, pickBy, word } from './chance';

type Weights = Record<string, number>;
export interface ScheduleFile {
  version: number;
  seed: number;
  people: number;
  classes: { starts: number[]; minutes: number; outWithin: number; first: number[]; next: number; count: number[]; at: string[] };
  gaps: {
    early: { chance: number; minutes: [number, number] };
    after: { chance: number; minutes: [number, number] };
    do: { what: string; weight: number; at: Weights; minutes?: [number, number]; stops?: [number, number] }[];
  };
  lunch: { hours: [number, number]; hungry: [number, number][]; chance: number; minutes: [number, number]; at: Weights };
  night: { chance: number; until: [number, number]; at: Weights };
  home: Weights;
  /** Type (public/data/people/lines.json) -> share. Never tied to a look. */
  types: Weights;
}

/** Somebody is at a place from one time to another. In between two of them they are on the way. */
export interface Block {
  what: string;
  /** Index into the places, or -1: outdoors. */
  place: number;
  /** When they mean to be there, and when they leave. */
  from: number;
  to: number;
}
export interface Place {
  building: string;
  x: number;
  z: number;
}
/** `block` now; on the way when `t` is past its end: then `next` is where to. */
export interface Whereabouts {
  block: Block;
  next: Block | null;
}

const H = 3600;
const W = Object.fromEntries(['type', 'pace', 'home', 'count', 'first', 'next', 'room', 'out', 'late', 'early', 'after', 'gap', 'where', 'lunch', 'meal', 'long', 'night', 'hungry', 'stop'].map((k) => [k, word(k)])) as Record<string, number>;

/** A line through points [x, y]. */
export function line(points: readonly (readonly [number, number])[], x: number): number {
  let i = 0;
  while (i < points.length - 1 && points[i + 1]![0] <= x) i++;
  const [x0, y0] = points[i]!, [x1, y1] = points[Math.min(points.length - 1, i + 1)]!;
  return x1 > x0 ? y0 + (y1 - y0) * Math.max(0, Math.min(1, (x - x0) / (x1 - x0))) : y0;
}

export class Days {
  private readonly types: [string, number][];
  private readonly by = new Map<string, number[]>();

  constructor(
    readonly file: ScheduleFile,
    /** Doors people go to; several may belong to one building. */
    readonly places: readonly Place[],
    /** Plans change from day to day, people do not. */
    readonly day = 0,
  ) {
    this.types = Object.entries(file.types);
    places.forEach((p, i) => this.by.set(p.building, [...(this.by.get(p.building) ?? []), i]));
  }

  get people(): number {
    return this.file.people;
  }
  typeOf(who: number): string {
    return pickBy(this.types, (t) => t[1], chance(this.file.seed, who, W.type!))![0];
  }
  /** m/s when nothing is in the way. */
  paceOf(who: number): number {
    return 1.12 + 0.42 * chance(this.file.seed, who, W.pace!);
  }

  private place(at: Weights, t: number): number {
    if (at['*']) return Math.floor(t * this.places.length);
    const known = Object.entries(at).filter(([b]) => b === '' || this.by.has(b));
    const b = pickBy(known, (e) => e[1], t);
    if (!b || b[0] === '') return -1;
    const doors = this.by.get(b[0])!;
    return doors[Math.floor(((t * 977) % 1) * doors.length)]!;
  }

  /** Seconds a walk from one place to another takes, roughly. */
  private walk(a: number, b: number): number {
    if (a < 0 || b < 0) return 150;
    const [p, q] = [this.places[a]!, this.places[b]!];
    return 20 + (Math.hypot(p.x - q.x, p.z - q.z) * 1.3) / 1.3;
  }

  /** Everything a person does today, in order. The first and the last block are home: the whole night. */
  plan(who: number): Block[] {
    const { file } = this;
    const seed = file.seed + this.day * 7919;
    const c = (k: string, n = 0) => chance(seed, who, W[k]! + n * 131);
    const home = this.place(file.home, chance(file.seed, who, W.home!));
    const out: Block[] = [{ what: 'home', place: home, from: 0, to: 0 }];
    const k = file.classes;

    // Classes: one after the other, with holes.
    const want = k.count.indexOf(pickBy(k.count, (x) => x, c('count'))!);
    const slots: number[] = [];
    if (want > 0) {
      let s = pickBy(k.first.map((w, i) => [i, w] as const), (e) => e[1], c('first'))![0];
      while (s < k.starts.length && slots.length < want) {
        if (!slots.length || c('next', s) < k.next) slots.push(s);
        s++;
      }
    }
    let fed = c('lunch') > file.lunch.chance;
    let n = 0;
    const last = () => out[out.length - 1]!;
    /** Fill a hole that begins when somebody is free at `a` and must be gone by `b`. */
    const fill = (a: number, b: number) => {
      let t = a;
      for (let i = 0; i < 4 && b - t > 20 * 60; i++, n++) {
        const from = last().place;
        const h = t / H;
        const lunch = !fed && h > file.lunch.hours[0] && h < file.lunch.hours[1] && c('hungry', n) < line(file.lunch.hungry, h);
        // Hungry later: something else first, and not for long.
        const soon = !fed && !lunch && h < file.lunch.hours[0] ? file.lunch.hours[0] * H + 5400 * c('meal', n) : Infinity;
        if (lunch) {
          fed = true;
          const place = this.place(file.lunch.at, c('where', n));
          const come = t + this.walk(from, place);
          const go = Math.max(come, Math.min(come + 60 * between(file.lunch.minutes, c('long', n)), b));
          out.push({ what: 'lunch', place, from: come, to: go });
          t = go;
          continue;
        }
        const g = pickBy(file.gaps.do, (d) => d.weight, c('gap', n))!;
        if (g.stops) {
          // From door to door: something to hand in, somebody to see.
          const stops = Math.round(between(g.stops, c('stop', n)));
          for (let q = 0; q < stops; q++) {
            const place = this.place(g.at, c('where', n * 16 + q + 400));
            const come = t + this.walk(last().place, place);
            const go = come + 60 * between(g.minutes ?? [1, 3], c('long', n * 16 + q + 400));
            if (go > b) break;
            out.push({ what: g.what, place, from: come, to: go });
            t = go;
          }
          continue;
        }
        const place = this.place(g.at, c('where', n));
        const come = t + this.walk(from, place);
        const long = g.minutes ? 60 * between(g.minutes, c('long', n)) : 60 * (25 + 70 * c('long', n));
        const go = Math.min(come + long, b, Math.max(come + 600, soon));
        if (go - come < 300) break;
        out.push({ what: g.what, place, from: come, to: go });
        t = go;
      }
    };
    const teach = (s: number) => this.place(Object.fromEntries(k.at.map((b) => [b, 1])), c('room', s));
    if (slots.length) {
      const at = k.starts[slots[0]!]! * H;
      const early = c('early') < file.gaps.early.chance ? 60 * between(file.gaps.early.minutes, c('early', 1)) : 0;
      const first = teach(slots[0]!);
      if (early > 0) {
        last().to = at - early - this.walk(home, first);
        fill(last().to, at - this.walk(home, first) - 240);
      }
      slots.forEach((s, i) => {
        const start = k.starts[s]! * H, room = i ? teach(s) : first;
        // Most come in the last minutes, some too late.
        const come = start - 420 + 520 * c('late', s) ** 0.7;
        const free = i ? last().to : 0;
        if (i && come - this.walk(last().place, room) - free > 25 * 60) fill(free, come - this.walk(last().place, room));
        last().to = Math.max(last().from, come - this.walk(last().place, room));
        // Doors open, a wave comes out.
        const end = start + k.minutes * 60;
        out.push({ what: 'class', place: room, from: Math.max(come, last().to), to: end + 60 * k.outWithin * c('out', s) ** 1.6 });
      });
      if (c('after') < file.gaps.after.chance || (!fed && last().to / H > file.lunch.hours[0] && last().to / H < file.lunch.hours[1])) fill(last().to, last().to + 60 * (30 + between(file.gaps.after.minutes, c('after', 1))));
    } else {
      // No class today, but here anyway, for a while.
      const come = (9.5 + 5 * c('first')) * H;
      last().to = come;
      fill(come, come + 60 * (60 + 120 * c('after', 1)));
    }
    if (c('night') < file.night.chance) {
      const until = between(file.night.until, c('night', 1)) * H;
      const place = this.place(file.night.at, c('night', 2));
      const come = last().to + this.walk(last().place, place);
      if (until - come > 1800) out.push({ what: 'evening', place, from: come, to: until });
    }
    out.push({ what: 'home', place: home, from: last().to + this.walk(last().place, home), to: 24 * H });
    return out;
  }

  /** Where somebody is at a time, by plan. */
  at(who: number, t: number, plan = this.plan(who)): Whereabouts {
    let i = 0;
    while (i < plan.length - 1 && plan[i + 1]!.from <= t) i++;
    return { block: plan[i]!, next: t > plan[i]!.to ? (plan[i + 1] ?? null) : null };
  }
}
