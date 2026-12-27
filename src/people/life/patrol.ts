/**
 * Parking enforcement (docs/LIFE.md, section 6): officers in a uniform of our own who care about nothing but parking. They
 * go along the rows of parked cars near a player and leave tickets, they ticket whoever stands still for two minutes, a
 * bike on a lawn, and each other. Never a chase and never force: whoever walks away has walked away.
 * Pure: told where the player is and which cars stand where. Runs in step(), seeded.
 */
import type { Left } from './scene';
import type { Mix } from './zones';
import { chance } from './chance';
import { type Extra, type Member, type Spot, type Troupe, bearing } from './troupe';

export interface PatrolFile {
  /** Seconds of standing still, and of peace after that ticket. */
  still: number;
  peace: number;
  /** Seconds at one car. */
  writes: [number, number];
  /** Said to somebody who stands still, to the owner of a bike on a lawn, and to a back that walks off. */
  stopped: string[];
  bike: string[];
  leaving: string[];
  /** For what: in this order, worse and worse. The last ones come round again. */
  reasons: string[];
  again: number;
}
/** A parked car, as far as anybody here cares. */
export interface Car {
  id: string;
  x: number;
  y: number;
  z: number;
  yaw: number;
}
export interface PatrolInput {
  x: number;
  z: number;
  /** Outdoors and on foot. */
  open: boolean;
  /** Where their bike lies on a lawn, if it does. */
  bike: Spot | null;
}
export interface PatrolOutput {
  say(who: Extra, text: string): void;
  ticket(reason: string): void;
}

const WRITE: Mix = { notes: 1 }, WAIT: Mix = { arms_folded: 1, wait: 1 };
const NEAR = 24, FAR = 58;
/** Metres beside the middle of a car, and in front of it, where one writes. */
const BESIDE = 1.5, AHEAD = 0.9;

interface Beat {
  who: Extra;
  member: number;
  car: Car | null;
  /** When the one they are at is done. */
  until: number;
  cars: number;
}

export class Patrol {
  /** Runs by itself: seconds. */
  t = 0;
  /** Cars with a ticket behind the wiper, newest last. */
  readonly done: string[] = [];
  private beats: Beat[] = [];
  private next = 6;
  private stood = 0;
  private at: Spot = [Number.NaN, 0];
  private peace = 0;
  private errand: { who: Extra; member: number; to: Spot; kind: 'still' | 'bike'; said: number } | null = null;
  private wrong: Spot | null = null;

  constructor(
    private readonly file: PatrolFile,
    private readonly troupe: Troupe,
    private readonly members: readonly Member[],
    private readonly out: PatrolOutput,
    private readonly seed: number,
    /** Tickets the player has. */
    public count = 0,
  ) {}

  /** The reason for ticket number n. */
  reason(n: number): string {
    const { reasons, again } = this.file;
    return reasons[n < reasons.length ? n : reasons.length - again + ((n - reasons.length) % again)]!;
  }
  /** Everybody lost: the clock was set. */
  lost(): void {
    this.beats = [];
    this.errand = null;
  }

  step(dt: number, me: PatrolInput, cars: readonly Car[]): void {
    const was = Math.floor(this.t * 4);
    this.t += dt;
    const moved = Math.hypot(me.x - this.at[0], me.z - this.at[1]);
    if (!(moved < 0.5)) {
      this.at = [me.x, me.z];
      this.stood = 0;
    } else if (me.open) this.stood += dt;
    // Four times a second is plenty.
    if (Math.floor(this.t * 4) === was) return;
    this.rounds(me, cars);
    this.run(me);
  }

  // ---------- along the cars ----------

  private rounds(me: PatrolInput, cars: readonly Car[]): void {
    this.beats = this.beats.filter((b) => !b.who.gone && b.who.actor);
    for (const b of this.beats) {
      if (this.t < b.until || !b.car) continue;
      this.put(b.car);
      const old = b.car, from = b.who.at;
      b.car = null;
      const next = b.cars < 7 ? this.pick(cars, (c) => Math.hypot(c.x - old.x, c.z - old.z) < 11, from, from) : null;
      if (!next) {
        this.off(b.who);
        continue;
      }
      b.car = next.car;
      b.cars++;
      b.who.walk(next.spot, next.faces).stay(300, WRITE, next.faces, { say: 'ticketing', look: [next.car.x, next.car.z] });
      b.until = this.t + Math.hypot(next.spot[0] - from[0], next.spot[1] - from[1]) / 1.3 + this.long(b.cars);
    }
    if (!me.open || this.t < this.next || this.beats.length > 1) return;
    this.next = this.t + 5;
    // Already there when somebody comes along: never out of nothing beside them.
    const start = this.pick(cars, (c) => {
      const d = Math.hypot(c.x - me.x, c.z - me.z);
      return d > NEAR && d < FAR && this.beats.every((b) => !b.car || Math.hypot(c.x - b.car.x, c.z - b.car.z) > 9);
    }, [me.x, me.z], null);
    if (!start) return;
    const member = this.free();
    if (member < 0) return;
    const who = this.troupe.enter(this.members[member]!, start.spot, start.faces, 'patrol', { moves: WRITE, has: 'sash', pace: 1.3 });
    who.stay(300, WRITE, start.faces, { say: 'ticketing', look: [start.car.x, start.car.z] });
    this.beats.push({ who, member, car: start.car, until: this.t + this.long(0), cars: 1 });
    this.next = this.t + (this.beats.length > 1 ? 60 : 20);
  }
  private long(k: number): number {
    const [a, b] = this.file.writes;
    return a + (b - a) * chance(this.seed, this.done.length + k * 97, 31);
  }
  private free(): number {
    const busy = new Set([...this.beats.map((b) => b.member), ...(this.errand ? [this.errand.member] : [])]);
    const first = Math.floor(chance(this.seed, Math.floor(this.t), 33) * this.members.length);
    for (let i = 0; i < this.members.length; i++) if (!busy.has((first + i) % this.members.length)) return (first + i) % this.members.length;
    return -1;
  }

  /** The nearest car without a ticket that has room beside it. `walks`: and a straight way there from here. */
  private pick(cars: readonly Car[], of: (c: Car) => boolean, near: Spot, walks: Spot | null): { car: Car; spot: Spot; faces: number } | null {
    const list = cars.filter((c) => of(c) && !this.done.includes(c.id) && !this.beats.some((b) => b.car === c));
    list.sort((a, b) => Math.hypot(a.x - near[0], a.z - near[1]) - Math.hypot(b.x - near[0], b.z - near[1]) || (a.id < b.id ? -1 : 1));
    for (const car of list.slice(0, 6)) {
      const [sin, cos] = [Math.sin(car.yaw), Math.cos(car.yaw)];
      for (const side of [1, -1]) {
        const spot: Spot = [car.x + sin * AHEAD + cos * BESIDE * side, car.z + cos * AHEAD - sin * BESIDE * side];
        if (!(walks ? this.troupe.clear(walks, spot) : this.troupe.clear(spot, spot))) continue;
        return { car, spot, faces: bearing(spot, [car.x + sin * AHEAD, car.z + cos * AHEAD]) };
      }
    }
    return null;
  }

  /** Behind the wiper. */
  private put(car: Car): void {
    this.done.push(car.id);
    const [x, z] = [car.x + Math.sin(car.yaw) * 0.82, car.z + Math.cos(car.yaw) * 0.82];
    const y = car.y + 1.12 - this.troupe.stage.level(x, -z);
    const paper: Left = { u: x, v: -z, yaw: 90 - bearing([car.x, car.z], [x, z]), lift: y, thing: 'ticket', from: 0, to: 86400 };
    this.troupe.left.push(paper);
    if (this.troupe.left.length > 40) this.troupe.left.shift();
    if (this.done.length > 60) this.done.shift();
  }

  private off(who: Extra): void {
    const at = who.at, turn = ((who.actor?.heading ?? 0) * 180) / Math.PI;
    for (const by of [90, -90, 130, -130, 180, 50, -50, 0]) {
      const a = ((turn + by) * Math.PI) / 180, to: Spot = [at[0] + Math.sin(a) * 9, at[1] - Math.cos(a) * 9];
      if (this.troupe.clear(at, to)) return void who.walk(to, null, true, true);
    }
    who.walk([at[0] + 0.3, at[1]], null, true, true);
  }

  // ---------- to somebody ----------

  private run(me: PatrolInput): void {
    const { file, errand } = this;
    if (!errand) {
      if (this.t < this.peace) return;
      if (me.open && this.stood > file.still) this.send([me.x, me.z], 'still');
      else if (me.bike) {
        const d = Math.hypot(me.bike[0] - me.x, me.bike[1] - me.z);
        // Only once for the same place, and only behind their back.
        if (d > 30 && !(this.wrong && Math.hypot(this.wrong[0] - me.bike[0], this.wrong[1] - me.bike[1]) < 2)) this.send(me.bike, 'bike');
      }
      return;
    }
    const { who, to, kind } = errand, [x, z] = who.at, d = Math.hypot(x - me.x, z - me.z);
    if (!who.actor) {
      this.errand = null;
      return;
    }
    if (errand.said) {
      if (this.t < errand.said) return;
      this.count++;
      this.out.ticket(this.reason(this.count - 1));
      this.done.push(`you:${this.count}`);
      this.off(who);
      this.errand = null;
      this.peace = this.t + file.peace;
      this.stood = 0;
      return;
    }
    if (kind === 'still' && Math.hypot(me.x - to[0], me.z - to[1]) > 2.5) {
      // They have moved. That is legal.
      if (d < 9) this.out.say(who, file.leaving[this.count % file.leaving.length]!);
      this.off(who);
      this.errand = null;
      this.peace = this.t + 60;
      return;
    }
    if (kind === 'bike' && !me.bike) {
      this.off(who);
      this.errand = null;
      return;
    }
    if (d < (kind === 'still' ? 1.9 : 4.5) && who.left > 100) {
      who.stay(20, WRITE, bearing([x, z], [me.x, me.z]), { now: true, look: [me.x, me.z] });
      const list = kind === 'still' ? file.stopped : file.bike;
      this.out.say(who, list[this.count % list.length]!);
      errand.said = this.t + 3.4;
    }
  }

  private send(to: Spot, kind: 'still' | 'bike'): void {
    const member = this.free();
    this.peace = this.t + 5;
    if (member < 0) return;
    const first = Math.floor(chance(this.seed, Math.floor(this.t), 35) * 16);
    for (const r of kind === 'still' ? [16, 12, 9] : [1.5])
      for (let k = 0; k < 16; k++) {
        const a = ((first + k * 5) % 16) * (Math.PI / 8), at: Spot = [to[0] + Math.sin(a) * r, to[1] - Math.cos(a) * r];
        if (!this.troupe.clear(at, to, kind === 'still' ? 1.4 : 1.4)) continue;
        const faces = bearing(at, to);
        const who = this.troupe.enter(this.members[member]!, at, faces, 'patrol', { moves: kind === 'still' ? WAIT : WRITE, has: 'sash', pace: 1.3 });
        if (kind === 'still') who.walk([at[0] + ((to[0] - at[0]) * (r - 1.5)) / r, at[1] + ((to[1] - at[1]) * (r - 1.5)) / r], faces);
        else this.wrong = to;
        who.stay(kind === 'still' ? 200 : 900, WRITE, faces, { look: to });
        this.errand = { who, member, to, kind, said: 0 };
        return;
      }
  }
}
