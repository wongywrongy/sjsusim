/**
 * People who come when something happens instead of by the schedule: the ones at the edge of the map, parking officers.
 * They are visits like all others (scene.ts), only written while they are played, so life.ts moves them and the picture
 * draws them with everybody else. Plain data, no clock of its own, never reads the camera.
 */
import type { Dressed, Wear } from '../clothes';
import type { Ground } from './cast';
import type { Actor, Life } from './life';
import { Frame } from '../../interiors/frame';
import { type Act, EASE, type Left, type Play, type Stage, type Visit } from './scene';
import type { Mix } from './zones';

export interface Member {
  /** A number nobody else has: looks come from it. */
  who: number;
  type: string;
  wear: Wear | null;
  dress: number;
}
export type Spot = readonly [x: number, z: number];

const RAD = Math.PI / 180;
/** Compass degrees from one place to another. */
export const bearing = (a: Spot, b: Spot): number => Math.atan2(b[0] - a[0], -(b[1] - a[1])) / RAD;
const yawOf = (deg: number) => 90 - deg;
/** Seconds to come into the picture. */
const APPEAR = 0.6;

export class Troupe implements Play {
  readonly visits: Visit[] = [];
  readonly left: Left[] = [];
  readonly live = true;
  /** Animals, and what they have taken: whoever lets them out says where they are (events.ts). */
  loose: (t: number) => readonly Left[] = () => [];
  readonly stage: Stage;
  private life: Life | null = null;
  private n = 0;
  private last = Number.NaN;

  constructor(private readonly ground: Ground) {
    this.stage = {
      frame: new Frame(0, 0, 0), center: null, indoors: false, lobby: 0, zoneAt: () => 0,
      level: (u, v) => ground.floorAt(u, -v, Number.NaN),
      floorAt: (x, z, y) => ground.floorAt(x, z, y),
      way: (a) => a.path ?? [a.u0, -a.v0, a.u, -a.v],
    };
  }

  /** Who plays them now. */
  join(life: Life): void {
    this.life = life;
  }
  get now(): number {
    return this.life?.now ?? Number.NaN;
  }

  /** After the clock was set, or once all have gone, the list starts again. Returns true if somebody was lost by it. */
  tidy(dt: number): boolean {
    const { life, last } = this;
    if (!life) return false;
    const { now } = life;
    this.last = now;
    const jumped = Number.isFinite(last) && Math.abs(now - last - dt) > 2;
    if (!this.visits.length || (!jumped && life.people.length)) return false;
    if (!jumped && this.visits.some((v) => v.acts[0]!.t0 >= last)) return false;
    this.visits.length = 0;
    life.seat(now);
    return jumped;
  }

  /** Can one walk straight from here to there? */
  clear(a: Spot, b: Spot, end = 0): boolean {
    const far = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.ceil((far - end) / 0.45));
    let y = this.ground.floorAt(a[0], a[1], Number.NaN);
    for (let i = 0; i <= n; i++) {
      const k = far > 0 ? (((far - end) / far) * i) / n : 0;
      const [x, z] = [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
      const h = this.ground.floorAt(x, z, y);
      if (Math.abs(h - y) > 0.45 || !this.ground.free(x, z)) return false;
      y = h;
    }
    return true;
  }

  /** Somebody new, on their feet at a place. */
  enter(m: Member, at: Spot, faces: number, group: string, options: { moves?: Mix; has?: string | null; thing?: string | null; pace?: number } = {}): Extra {
    const t = this.now;
    const visit: Visit = {
      id: 3e6 + this.n++, who: m.who, zone: group, role: 'guest', type: m.type, party: 3e6 + this.n, nth: 0, of: 2, pace: options.pace ?? 1.5, lean: 0, wear: m.wear, dress: m.dress, end: 'done', among: [],
      acts: [{ t0: t, t1: t + APPEAR, how: 'stay', u: at[0], v: -at[1], u0: at[0], v0: -at[1], yaw: yawOf(faces), lift: 0, thing: options.thing ?? null, moves: options.moves ?? { wait: 1 }, ...(options.has ? { has: options.has } : {}) }],
    };
    this.visits.push(visit);
    return new Extra(this, visit, options.has ?? null, options.thing ?? null);
  }

  actor(visit: Visit): Actor | null {
    return this.life?.people.find((a) => a.visit === visit) ?? null;
  }
  changed(visit: Visit): void {
    this.life?.changed(visit);
  }
}

/** One of them, and what they are told to do next. */
export class Extra {
  constructor(
    private readonly troupe: Troupe,
    readonly visit: Visit,
    private readonly has: string | null,
    private thing: string | null,
  ) {}

  get actor(): Actor | null {
    return this.troupe.actor(this.visit);
  }
  /** Where they are now. */
  get at(): Spot {
    const a = this.actor, last = this.visit.acts[this.visit.acts.length - 1]!;
    return a && a.act >= 0 ? [a.x, a.z] : [last.u0, -last.v0];
  }
  /** Seconds until everything they were told is done. */
  get left(): number {
    return this.visit.acts[this.visit.acts.length - 1]!.t1 - this.troupe.now;
  }
  get gone(): boolean {
    return this.left <= 0;
  }

  /** Forget the rest: from here on something else. */
  private cut(): { t: number; at: Spot } {
    const { acts } = this.visit, t = this.troupe.now, { at } = this;
    while (acts.length > 1 && acts[acts.length - 1]!.t0 >= t) acts.pop();
    const last = acts[acts.length - 1]!;
    if (last.t1 > t) last.t1 = t;
    return { t, at };
  }
  private end(): { t: number; at: Spot } {
    const last = this.visit.acts[this.visit.acts.length - 1]!;
    return last.t1 <= this.troupe.now ? { t: this.troupe.now, at: this.at } : { t: last.t1, at: [last.u, -last.v] };
  }
  private add(act: Omit<Act, 'lift' | 'thing'>): this {
    this.visit.acts.push({ lift: 0, thing: this.thing, ...(this.has ? { has: this.has } : {}), ...act });
    this.troupe.changed(this.visit);
    return this;
  }

  /** Straight there. `now`: at once, else after everything before. */
  walk(to: Spot, faces: number | null, now = false, last = false): this {
    const { t, at } = now ? this.cut() : this.end();
    const far = Math.hypot(to[0] - at[0], to[1] - at[1]);
    const long = Math.max(0.3, far / this.visit.pace + EASE);
    return this.add({
      t0: t, t1: t + long, how: 'walk', u: to[0], v: -to[1], u0: at[0], v0: -at[1], yaw: yawOf(faces ?? bearing(at, to)), path: [at[0], at[1], to[0], to[1]],
      ...(last ? { to: { place: -1, door: '' } } : {}),
    });
  }
  stay(seconds: number, moves: Mix, faces: number, more: { say?: string; look?: Spot; now?: boolean } = {}): this {
    const { t, at } = more.now ? this.cut() : this.end();
    return this.add({
      t0: t, t1: t + seconds, how: 'stay', u: at[0], v: -at[1], u0: at[0], v0: -at[1], yaw: yawOf(faces), moves,
      ...(more.say ? { say: more.say } : {}), ...(more.look ? { look: [more.look[0], -more.look[1]] } : {}),
    });
  }
  /** Lets go of what they push or carry. */
  drop(): void {
    this.thing = null;
  }
}

/** Clothes for all of them, dealt once: nobody of a group has a twin in it. */
export function roster(list: readonly { who: number; type: string; group: string; wear: Wear | null }[], deal: (people: Dressed[]) => void): Member[] {
  const people = list.map((m) => ({ who: m.who, type: m.type, wear: m.wear, dress: 0, among: [{ key: `troupe:${m.group}`, from: 0, to: 86400 }] }));
  deal(people);
  return people.map(({ who, type, wear, dress }) => ({ who, type, wear, dress }));
}
