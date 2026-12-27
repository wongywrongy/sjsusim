/**
 * What happens on campus now and then (docs/LIFE.md, section 9): one thing every ten to fifteen minutes, near the player,
 * never the same twice in a row. Free food, a grade site that is down, a fire alarm in the middle of a midterm, a squirrel
 * with taste, a class that is cancelled, a proposal at the wrong fountain, one goose.
 *
 * Nobody runs in a building or on an upper floor: what moves people happens on open ground outdoors.
 * Runs in step(), seeded, plain data; it is told what is near and says what should happen.
 */
import { chance } from './chance';
import type { Left } from './scene';
import type { Soul } from './souls';
import type { Extra, Spot } from './troupe';
import { bearing } from './troupe';
import type { Mix } from './zones';

export type Happening = 'food' | 'outage' | 'alarm' | 'squirrel' | 'cancelled' | 'proposal' | 'goose';
export interface EventFile {
  first: [number, number];
  gap: [number, number];
  food: { call: string[]; over: string[]; lines: string[] };
  outage: { call: string[]; back: string[]; joy: string[]; fear: string[] };
  alarm: { call: string[]; over: string[]; lines: string[] };
  squirrel: { lines: string[] };
  cancelled: { teacher: string[]; lines: string[] };
  proposal: { ask: string[]; stranger: string[]; text: string[]; leave: string[]; after: string[]; fountains: { id: string; x: number; z: number; r: number }[] };
  goose: { call: string[]; honk: string[]; lines: string[]; over: string[] };
}
export interface EventInput {
  x: number;
  y: number;
  z: number;
  hours: number;
  /** Outdoors on open ground. */
  open: boolean;
  /** In a class that has just begun: who teaches, and who sits there. */
  lesson: { id: string; teacher: Soul; pupils: Soul[] } | null;
}
export interface EventWorld {
  message(text: string, seconds: number): void;
  say(who: Soul, text: string): void;
  near(r: number): Soul[];
  find(id: string): Soul | null;
  free(x: number, z: number): boolean;
  clear(a: Spot, b: Spot): boolean;
  /** Room for a table beside a walkway near the player, and the walkway's node. */
  table(): { node: number; at: Spot; faces: number; place: string } | null;
  /** A door near the player, and a place in front of it where everybody waits. */
  door(): { door: number; node: number; at: Spot; place: string } | null;
  gather(node: number, x: number, z: number, r: number, most: number, hurry: number): number;
  emerge(door: number, hurry: number): void;
  disperse(door?: number): void;
  hurry(r: number, by: number, seconds: number): void;
  /** One of the two who play this. */
  enter(i: number, at: Spot, faces: number, moves: Mix): Extra;
  /** Somebody of theirs says something. */
  tell(who: Extra, text: string): void;
  honk(at: { x: number; y: number; z: number }, text: string): void;
  floor(x: number, z: number): number;
  count(what: 'events' | 'steals'): void;
}
/** An animal, or something it carries: where it is now. */
interface Beast {
  shape: string;
  x: number;
  z: number;
  /** Compass degrees. */
  yaw: number;
  lift: number;
}

const ALL: Happening[] = ['cancelled', 'proposal', 'food', 'outage', 'alarm', 'squirrel', 'goose'];
const RAD = Math.PI / 180;
const QUIET = 600;

export class Happenings {
  t = 0;
  /** What goes on, and for how long already. */
  now: Happening | null = null;
  s = 0;
  /** What there was, newest last. */
  readonly had: Happening[] = [];
  readonly beasts: Beast[] = [];
  /** The table, while it stands there. */
  table: Left | null = null;
  private due: number;
  private n = 0;
  private stage = 0;
  private said = 0;
  private who: string | null = null;
  private door = -1;
  private place = '';
  private spot: Spot = [0, 0];
  private to: Spot = [0, 0];
  private pair: Extra[] = [];
  /** Line -> when it was said last. */
  private readonly heard: Record<string, number> = {};
  private readonly used: Partial<Record<string, number>> = {};

  constructor(
    private readonly file: EventFile,
    private readonly world: EventWorld,
    private readonly seed: number,
  ) {
    this.due = this.between(file.first, 1);
  }

  private between([a, b]: [number, number], k: number): number {
    return a + (b - a) * chance(this.seed, this.n, 700 + k);
  }
  private next(name: string, list: readonly string[]): string {
    const n = this.used[name] ?? Math.floor(chance(this.seed, name.length, name.charCodeAt(1)) * list.length);
    this.used[name] = n + 1;
    return list[n % list.length]!;
  }

  /** The same for what somebody else says: '' when all of it has been heard in the last ten minutes. */
  private line(name: string, list: readonly string[]): string {
    const text = this.next(name, list);
    if (this.t - (this.heard[text] ?? -QUIET) < QUIET) return '';
    this.heard[text] = this.t;
    return text;
  }

  /** The clock was set: everybody is somewhere else. */
  lost(): void {
    if (this.now) this.over(false);
  }
  private over(counts = true): void {
    if (this.now === 'food' || this.now === 'alarm') this.world.disperse(this.now === 'alarm' ? this.door : -1);
    if (counts) this.world.count('events');
    this.now = null;
    this.beasts.length = 0;
    this.table = null;
    this.pair = [];
    this.due = this.t + this.between(this.file.gap, 2);
  }

  /** What could happen here and now. */
  private fits(what: Happening, me: EventInput): boolean {
    const day = me.hours > 8.5 && me.hours < 18.5;
    if (what === 'cancelled') return me.lesson !== null && me.lesson.pupils.length > 4;
    if (what === 'outage') return this.world.near(30).length > 4;
    if (!me.open || !day) return false;
    if (what === 'proposal') return this.file.proposal.fountains.some((f) => Math.hypot(f.x - me.x, f.z - me.z) < f.r + 40);
    if (what === 'squirrel') return this.eater() !== null;
    return true;
  }

  step(dt: number, me: EventInput): void {
    const was = Math.floor(this.t * 2);
    this.t += dt;
    if (this.now) {
      this.s += dt;
      return this[this.now](dt, me);
    }
    if (this.t < this.due || Math.floor(this.t * 2) === was) return;
    // What has not been for longest, and one of the first three of those that fit.
    const list = ALL.filter((k) => k !== this.had[this.had.length - 1] && this.fits(k, me)).sort((a, b) => this.had.lastIndexOf(a) - this.had.lastIndexOf(b));
    if (!list.length) return void (this.due = this.t + 8);
    const rare = list.find((k) => (k === 'cancelled' || k === 'proposal') && !this.had.includes(k));
    if (!this.start(rare ?? list[Math.floor(chance(this.seed, this.n, 703) * Math.min(3, list.length))]!, me)) this.due = this.t + 8;
  }

  /** Now. False: there is no room for it here. */
  start(what: Happening, me: EventInput): boolean {
    if (this.now) this.over(false);
    this.n++;
    this.s = this.stage = this.said = 0;
    this.who = null;
    if (!this.begin(what, me)) return false;
    this.now = what;
    this.had.push(what);
    if (this.had.length > 20) this.had.shift();
    return true;
  }
  private begin(what: Happening, me: EventInput): boolean {
    const { file, world } = this;
    if (what === 'food') {
      const t = world.table();
      if (!t) return false;
      this.spot = t.at;
      this.place = t.place;
      this.table = { u: t.at[0], v: -t.at[1], yaw: 90 - t.faces, lift: 0, thing: 'pizza_table', from: 0, to: 86400 };
      if (world.gather(t.node, t.at[0], t.at[1], 80, 34, 2.3) < 3) {
        world.disperse();
        this.table = null;
        return false;
      }
      world.message(this.next('food', file.food.call).replace('{place}', t.place), 6);
      return true;
    }
    if (what === 'outage') {
      world.message(this.next('canvoid', file.outage.call), 5);
      this.everybody(me, 26, 'cheer', 'sit_cheer', 6);
      return true;
    }
    if (what === 'alarm') {
      const d = world.door();
      if (!d) return false;
      [this.door, this.spot, this.place] = [d.door, d.at, d.place];
      world.gather(d.node, d.at[0], d.at[1], 1, 0, 1);
      world.message(this.next('alarm', file.alarm.call).replace('{place}', d.place), 6);
      return true;
    }
    if (what === 'squirrel') {
      const s = this.eater();
      if (!s) return false;
      const [sin, cos] = [Math.sin(s.heading), Math.cos(s.heading)];
      // From somewhere at their side, and away again past them.
      for (const by of [90, -90, 60, -60, 130, -130]) {
        const a = s.heading + by * RAD, from: Spot = [s.x + Math.sin(a) * 9, s.z - Math.cos(a) * 9], to: Spot = [s.x - Math.sin(a) * 15, s.z + Math.cos(a) * 15];
        if (!world.clear(from, [s.x + sin * 0.3, s.z - cos * 0.3]) || !world.clear([s.x, s.z], to)) continue;
        if (!s.tell({ move: 'burrito_eat', sit: 'eat', seconds: 4.7 })) return false;
        this.who = s.id;
        this.spot = from;
        this.to = to;
        return true;
      }
      return false;
    }
    if (what === 'cancelled') return me.lesson !== null;
    if (what === 'proposal') return this.kneel(me);
    // One goose.
    const first = Math.floor(chance(this.seed, this.n, 709) * 16);
    for (const r of [15, 11, 8])
      for (let k = 0; k < 16; k++) {
        const a = (((first + k * 5) % 16) / 16) * Math.PI * 2, at: Spot = [me.x + Math.sin(a) * r, me.z - Math.cos(a) * r];
        if (!world.clear(at, [me.x, me.z])) continue;
        this.beasts.push({ shape: 'goose', x: at[0], z: at[1], yaw: bearing(at, [me.x, me.z]), lift: 0 });
        world.message(this.next('goose', file.goose.call), 5);
        return true;
      }
    return false;
  }

  /** Everybody near does this, one a moment after the other. */
  private everybody(me: EventInput, r: number, move: string, sit: string, seconds: number, look = false): void {
    for (const s of this.world.near(r)) if (s.free) s.tell({ move, sit, seconds: seconds + 1.5 * chance(this.seed, s.who, this.n), look: look ? [me.x, me.z] : null });
  }
  /** Somebody near a place has something to say about it. */
  private talk(list: readonly string[], name: string, every: number, at: Spot | null, r = 7): void {
    if (this.s < this.said) return;
    this.said = this.s + 0.5;
    const s = this.world.near(9).find((o) => o.free && o.type !== 'officer' && (!at || Math.hypot(o.x - at[0], o.z - at[1]) < r));
    if (!s) return;
    const text = this.line(name, list);
    if (text) this.world.say(s, text);
    this.said = this.s + every;
  }

  private food(_dt: number, me: EventInput): void {
    const { file, s } = this;
    if (s > 9) this.talk(file.food.lines, 'food lines', 6, this.spot);
    if (s < 58) return;
    if (Math.hypot(me.x - this.spot[0], me.z - this.spot[1]) < 70) this.world.message(this.next('food over', file.food.over), 5);
    this.over();
  }

  private outage(_dt: number, me: EventInput): void {
    const { file, s, world } = this;
    if (this.stage === 0) {
      this.talk(file.outage.joy, 'joy', 4, null);
      if (s < 11) return;
      this.stage = 1;
      this.said = s + 1.6;
      world.message(this.next('back', file.outage.back), 6);
      this.everybody(me, 26, 'panic', 'sit_panic', 3.2);
    } else if (this.stage === 1) {
      this.talk(file.outage.fear, 'fear', 5, null);
      if (s < 15) return;
      this.stage = 2;
      if (me.open) world.hurry(60, 2.1, 16);
    } else if (s > 30) this.over();
    else this.talk(file.outage.fear, 'fear', 5, null);
  }

  private alarm(_dt: number, _me: EventInput): void {
    const { file, s, world } = this;
    // Two abreast, for as long as a midterm is.
    if (this.stage < 30 && s > this.stage * 0.62) {
      this.stage++;
      world.emerge(this.door, 1.35);
    }
    if (s > 10) this.talk(file.alarm.lines, 'alarm lines', 6, this.spot, 9);
    if (s < 62) return;
    world.message(this.next('all clear', file.alarm.over), 5);
    this.over();
  }

  /** Somebody on their feet, in the picture, not too near. */
  private eater(): Soul | null {
    return this.world.near(15).find((s) => s.free && !s.seated && s.y > -50 && s.type !== 'officer' && s.type !== 'worker' && s.id[0] === 'p') ?? null;
  }
  private squirrel(_dt: number, me: EventInput): void {
    const { s, world, beasts } = this;
    const v = this.who ? world.find(this.who) : null;
    if (!v && this.stage < 2) return this.over(false);
    const hand: Spot = v ? [v.x + Math.sin(v.heading) * 0.3, v.z - Math.cos(v.heading) * 0.3] : this.spot;
    beasts.length = 0;
    const run = (from: Spot, to: Spot, k: number): Beast => ({ shape: 'squirrel', x: from[0] + (to[0] - from[0]) * k, z: from[1] + (to[1] - from[1]) * k, yaw: bearing(from, to), lift: 0.05 * Math.abs(Math.sin(k * 34)) });
    if (s < 4.2) {
      const near = Math.max(0, Math.min(1, (s - 1.6) / 2.2)), up = Math.max(0, Math.min(1, (s - 3.8) / 0.4));
      const q = run(this.spot, hand, near);
      // From the ground to the burrito in one jump.
      q.lift += up * 1.12;
      beasts.push(q, { shape: 'burrito', x: hand[0], z: hand[1], yaw: 0, lift: 1.27 });
      return;
    }
    if (this.stage === 0) {
      this.stage = 1;
      world.count('steals');
    }
    const k = (s - 4.2) / 3.1;
    if (k < 1) {
      const q = run(hand, this.to, k);
      q.lift += 1.12 * Math.max(0, 1 - k * 7) ** 0.5;
      beasts.push(q, { shape: 'burrito', x: q.x + Math.sin(q.yaw * RAD) * 0.17, z: q.z - Math.cos(q.yaw * RAD) * 0.17, yaw: q.yaw, lift: q.lift + 0.13 });
    }
    if (this.stage === 1 && s > 4.8 && v) {
      this.stage = 2;
      v.tell({ move: 'panic', sit: 'sit_panic', seconds: 2.6, look: this.to });
      if (Math.hypot(v.x - me.x, v.z - me.z) < 16) world.say(v, this.next('burrito', this.file.squirrel.lines));
    }
    if (s > 10) this.over();
  }

  private cancelled(_dt: number, me: EventInput): void {
    const { file, s, world } = this, l = me.lesson;
    if (!l) return this.over(this.stage > 1);
    if (this.stage === 0) {
      this.stage = 1;
      world.say(l.teacher, this.next('cancelled', file.cancelled.teacher));
    } else if (this.stage === 1 && s > 4) {
      this.stage = 2;
      for (const p of l.pupils) if (p.free) p.tell({ move: 'sigh', sit: chance(this.seed, p.who, 711) < 0.5 ? 'sit_sulk' : 'sit_panic', seconds: 5 + 3 * chance(this.seed, p.who, 712) });
      this.said = s + 1.2;
    } else if (this.stage === 2 && s > this.said) {
      const p = l.pupils.filter((o) => Math.hypot(o.x - me.x, o.z - me.z) < 8);
      if (p.length) world.say(p[Math.floor(chance(this.seed, this.n, Math.floor(s)) * p.length)]!, this.next('cancelled lines', file.cancelled.lines));
      this.said = s + 5;
    }
    if (s > 24) this.over();
  }

  /** At the fountain nearest to the player. It is the wrong one. */
  private kneel(me: EventInput): boolean {
    const { world } = this;
    const f = [...this.file.proposal.fountains].sort((a, b) => Math.hypot(a.x - me.x, a.z - me.z) - Math.hypot(b.x - me.x, b.z - me.z))[0]!;
    const to = bearing([f.x, f.z], [me.x, me.z]);
    for (const more of [1.6, 2.4, 3.4, 5])
      for (const by of [0, 25, -25, 50, -50, 80, -80, 120, -120, 180]) {
        const a = (to + by) * RAD, r = f.r + more, side: Spot = [Math.cos(a), Math.sin(a)];
        const one: Spot = [f.x + Math.sin(a) * r - side[0] * 0.65, f.z - Math.cos(a) * r - side[1] * 0.65], two: Spot = [one[0] + side[0] * 1.3, one[1] + side[1] * 1.3];
        if (Math.hypot(one[0] - me.x, one[1] - me.z) < 3 || !world.clear(one, two)) continue;
        this.pair = [world.enter(0, one, bearing(one, two), { kneel: 1 }), world.enter(1, two, bearing(two, one), { stand: 1 })];
        this.pair[0]!.stay(60, { kneel: 1 }, bearing(one, two), { look: two });
        this.pair[1]!.stay(60, { listen_stand: 1 }, bearing(two, one), { look: one });
        this.spot = one;
        return true;
      }
    return false;
  }
  private proposal(_dt: number, me: EventInput): void {
    const { file, s, world } = this, [a, b] = this.pair;
    if (!a?.actor || !b?.actor) return s > 1 ? this.over(this.stage > 2) : undefined;
    const d = Math.hypot(me.x - this.spot[0], me.z - this.spot[1]);
    // They wait for an audience.
    if (this.stage === 0) {
      if (s > 52) return this.leave(false);
      if (d > 11 || s < 1) return;
      this.stage = 1;
      this.said = s;
      return world.tell(a, this.next('ask', file.proposal.ask));
    }
    const t = s - this.said;
    if (this.stage === 1 && t > 3.6) {
      this.stage = 2;
      b.stay(30, { shrug: 1 }, bearing(b.at, a.at), { now: true, look: a.at });
      world.tell(b, this.next('stranger', file.proposal.stranger));
    } else if (this.stage === 2 && t > 7.6) {
      this.stage = 3;
      world.message(this.next('other', file.proposal.text), 5);
    } else if (this.stage === 3 && t > 9.4) {
      this.stage = 4;
      a.stay(0.9, { panic: 1 }, bearing(a.at, b.at), { now: true });
      world.tell(a, this.next('leave', file.proposal.leave));
      this.off(a, 'run', 3.1);
    } else if (this.stage === 4 && t > 13) {
      this.stage = 5;
      world.tell(b, this.next('after', file.proposal.after));
    } else if (this.stage === 5 && t > 17) this.leave(true);
  }
  private off(e: Extra, gait: string | null, pace: number): void {
    const [x, z] = e.at;
    e.visit.pace = pace;
    for (const r of [22, 14, 8])
      for (let k = 0; k < 12; k++) {
        const a = (((k * 5 + this.n) % 12) / 12) * Math.PI * 2, to: Spot = [x + Math.sin(a) * r, z - Math.cos(a) * r];
        if (!this.world.clear([x, z], to)) continue;
        e.walk(to, null, false, true);
        if (gait) e.visit.acts[e.visit.acts.length - 1]!.gait = gait;
        return;
      }
    e.walk([x + 0.3, z], null, false, true);
  }
  private leave(counts: boolean): void {
    for (const e of this.pair) if (e.actor && e.left > 25) {
      e.stay(0.1, { stand: 1 }, 0, { now: true });
      this.off(e, null, 1.5);
    }
    this.over(counts);
  }

  private goose(dt: number, me: EventInput): void {
    const { file, s, world } = this, g = this.beasts[0]!;
    const d = Math.hypot(me.x - g.x, me.z - g.z);
    const done = s > 48 || !me.open;
    const want = done ? bearing([me.x, me.z], [g.x, g.z]) : bearing([g.x, g.z], [me.x, me.z]);
    g.yaw += Math.max(-150 * dt, Math.min(150 * dt, ((((want - g.yaw) % 360) + 540) % 360) - 180));
    // It walks. It has all day. Close by it lowers its neck.
    const go = done ? 1.5 : d > 9 ? 1.6 : d > 1.7 ? 1.05 : 0;
    const [nx, nz] = [g.x + Math.sin(g.yaw * RAD) * go * dt, g.z - Math.cos(g.yaw * RAD) * go * dt];
    if (go && world.free(nx + Math.sin(g.yaw * RAD) * 0.2, nz - Math.cos(g.yaw * RAD) * 0.2)) [g.x, g.z] = [nx, nz];
    g.lift = go ? 0.012 * Math.abs(Math.sin(s * 7)) : 0;
    g.shape = !done && d < 3.6 ? 'goose_low' : 'goose';
    if (!done && d < 5 && s > this.said) {
      this.said = s + 4.5 + 2 * chance(this.seed, this.n, Math.floor(s));
      this.stage++;
      if (this.stage % 3) world.honk({ x: g.x, y: world.floor(g.x, g.z), z: g.z }, this.next('honk', file.goose.honk));
      else {
        const by = world.near(8).find((o) => o.free);
        if (by) world.say(by, this.next('goose lines', file.goose.lines));
      }
      // Nobody stands in its way.
      for (const o of world.near(9)) if (o.free && Math.hypot(o.x - g.x, o.z - g.z) < 3) o.tell({ move: 'panic', sit: 'sit_panic', seconds: 2.4, look: [g.x, g.z] });
    }
    if (done && s > 48 && this.stage < 100) {
      this.stage = 100;
      world.message(this.next('goose over', file.goose.over), 4);
    }
    if (s > 58 || (done && d > 26)) this.over(this.stage > 0);
  }

  /** For the picture. */
  loose(): Left[] {
    return [...(this.table ? [this.table] : []), ...this.beasts.map((b) => ({ u: b.x, v: -b.z, yaw: 90 - b.yaw, lift: b.lift, thing: b.shape, from: 0, to: 86400 }))];
  }
}
