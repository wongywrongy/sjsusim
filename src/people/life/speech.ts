/**
 * Who near a player says what (talk.ts, public/data/people/lines.json). One voice at a time, only close by, with pauses;
 * two who have something to say to each other come first. Runs in step(), seeded, on a clock of its own: when somebody sets
 * the time of day, what was heard stays heard. Never more than a glance at the list a few times a second.
 */
import type { Someone } from '../crowd/sim';
import { type Heard, type TalkFile, between, pick } from '../talk';
import { chance } from './chance';
import type { Actor, Life } from './life';

/** Whoever can be heard: an Actor, somebody of the crowd, a goose. */
export type Speaker = Pick<Actor, 'who' | 'here' | 'turn' | 'x' | 'y' | 'z' | 'px' | 'py' | 'pz' | 'put' | 'hears'>;

interface Beat {
  /** Index into `cast`. */
  who: number;
  text: string;
  t0: number;
  t1: number;
}
/** Over somebody's head: starts when one meets them, stops at a word. It has never passed 0:08. */
export interface Meter {
  actor: Actor;
  from: number;
  stop: number;
  until: number;
}

/** Metres: who may start to talk to a player, how far one still hears it, and how close two have to be. */
const NEAR = 5.5;
export const HEARD = 9;
const PAIR = 4.2;
/** Whoever talks to a whole room is heard all over it. */
const ROOM = 8.5;
const LOUD = ['teach', 'question', 'loud'];
/** Seconds somebody is quiet after a line, and an engineer after they were met. */
const REST = 24;
const MEET = 600;
const WORD = /\bengineers?\b/;

/** Long enough to read. */
export const secondsOf = (text: string): number => Math.min(5.6, Math.max(1.7, 1.1 + 0.055 * text.length));

export class Speech {
  /** Seconds this has been running. Line ids -> when they were heard: plain data. */
  now = 0;
  readonly heard: Heard = {};
  meter: Meter | null = null;
  /** Ids of what was said, in order: for tests. */
  readonly said: string[] = [];
  private beats: Beat[] = [];
  private cast: Speaker[] = [];
  private turns: number[] = [];
  private next = 3;
  private tick = 0;
  private readonly quiet = new Map<number, number>();
  private readonly met = new Map<number, number>();
  private readonly near: { a: Actor; d: number }[] = [];

  constructor(
    private readonly file: TalkFile,
    private readonly seed: number,
  ) {}

  /** What is being said now, or null. */
  get line(): { actor: Speaker; text: string } | null {
    const b = this.beats.find((o) => this.now >= o.t0 && this.now < o.t1);
    return b ? { actor: this.cast[b.who]!, text: b.text } : null;
  }

  private there(i: number): boolean {
    const a = this.cast[i]!;
    return a.here && a.turn === this.turns[i];
  }

  step(dt: number, lives: readonly Life[], player: (Someone & { y: number }) | undefined): void {
    this.now += dt;
    if (this.tick++ % 15) return;
    const t = this.now;
    if (this.meter && (t > this.meter.until || !this.meter.actor.here)) this.meter = null;
    if (this.beats.length) {
      const over = t >= this.beats[this.beats.length - 1]!.t1;
      const lost = !player || this.cast.some((a, i) => !this.there(i) || Math.hypot(a.x - player.x, a.z - player.z) > HEARD + 1);
      if (over || lost) this.stop(over ? 5 + 9 * chance(this.seed, this.said.length, 5) : 2);
      return;
    }
    if (!player) return;
    // Walls: whoever is in a building is heard inside it, and those outdoors outdoors.
    const room = lives.find((l) => l.awake && l.scene.stage.indoors && l.scene.stage.zoneAt(player.x, player.y + 0.9, player.z) > 0) ?? null;
    const { near } = this;
    near.length = 0;
    for (const l of lives) {
      if (!l.awake || (l.scene.stage.indoors && l.scene.stage.building !== room?.scene.stage.building)) continue;
      for (const a of l.people) {
        const loud = a.say !== null && LOUD.includes(a.say);
        if ((a.level !== 0 && !loud) || a.seen < 0.9 || a.inside !== (room !== null) || !this.file.types[a.visit.type]) continue;
        const d = Math.hypot(a.x - player.x, a.z - player.z);
        if (d < (loud ? ROOM : NEAR) && Math.abs(a.y - player.y) < 1.6) near.push({ a, d });
      }
    }
    if (!near.length) return;
    near.sort((p, q) => p.d - q.d || p.a.who - q.a.who);
    // Some moments do not wait.
    const asks = near.find((n) => n.a.say === 'question' && (this.quiet.get(n.a.who) ?? 0) <= t);
    if (asks && this.together(asks.a, 'teach')) return;
    const up = near.find((n) => n.a.say === 'hand_up' && (this.quiet.get(n.a.who) ?? 0) <= t);
    if (up) {
      if (!this.together(up.a)) this.alone(up.a);
      return;
    }
    const eng = near.find((n) => n.a.visit.type === 'engineering' && n.d < 4.5 && t - (this.met.get(n.a.who) ?? -MEET) >= MEET);
    if (eng && this.meet(eng.a)) return;
    if (t < this.next) return;
    for (const { a } of near) if ((this.quiet.get(a.who) ?? 0) <= t && this.together(a)) return;
    for (const { a } of near) if ((this.quiet.get(a.who) ?? 0) <= t && this.alone(a)) return;
    this.next = t + 2;
  }

  private random(k: number): number {
    return chance(this.seed, this.said.length + Math.floor(this.now), k);
  }

  /** `a` and somebody beside them. */
  private together(a: Actor, only?: string): boolean {
    const mine: { b: Actor; id: string }[] = [];
    const list = [];
    for (const { a: b } of this.near) {
      const loud = a.visit.zone === b.visit.zone && ((a.say === 'question' && b.say === 'teach') || (a.say === 'teach' && b.say === 'question'));
      if (b === a || (only && b.say !== only) || (!loud && ((this.quiet.get(b.who) ?? 0) > this.now || Math.hypot(a.x - b.x, a.z - b.z) > PAIR))) continue;
      // In class only who put a hand up talks to whoever teaches.
      if (!loud && (a.say === 'teach' || b.say === 'teach')) continue;
      for (const e of between(this.file, a.visit.type, b.visit.type)) {
        mine.push({ b, id: e.id });
        list.push(e);
      }
    }
    const e = pick(list, this.heard, this.now, this.file.quietMinutes * 60, this.random(1));
    if (!e) return false;
    const { b } = mine.find((o) => o.id === e.id)!;
    const cast = a.visit.type === e.a ? [a, b] : [b, a];
    this.say(e.id, cast, e.say.map((s) => ({ who: s.who === 'a' ? 0 : 1, text: s.text })));
    return true;
  }

  private alone(a: Actor, only?: RegExp, wait = 0): boolean {
    const type = this.file.types[a.visit.type]!;
    const cast = [a];
    if (a.visit.type === 'couple') {
      // By turns, or not at all.
      const other = this.near.find((n) => n.a !== a && n.a.visit.party === a.visit.party && n.a.visit.type === 'couple')?.a;
      if (!other) return false;
      cast.push(other);
    }
    const lines = only ? type.lines.filter((l) => only.test(l.say.join(' '))) : a.say === 'hand_up' ? type.lines.slice(0, 1) : type.lines;
    const l = pick(lines, this.heard, this.now, this.file.quietMinutes * 60, this.random(2));
    if (!l) return false;
    this.say(l.id, cast, l.say.map((text, i) => ({ who: i % cast.length, text })), wait);
    return true;
  }

  /** The timer runs from the moment one meets them to the word. */
  private meet(a: Actor): boolean {
    const wait = 1.2 + 2 * this.random(3);
    if (!this.alone(a, WORD, wait)) return false;
    this.met.set(a.who, this.now);
    const b = this.beats.find((o) => WORD.test(o.text))!;
    const stop = Math.min(this.now + 8, b.t0 + (b.t1 - b.t0) * 0.45);
    this.meter = { actor: a, from: this.now, stop, until: stop + 3.5 };
    return true;
  }

  private say(id: string, cast: Speaker[], list: { who: number; text: string }[], wait = 0): void {
    let t = this.now + wait;
    this.said.push(id);
    this.cast = cast;
    this.turns = cast.map((a) => a.turn);
    this.beats = list.map(({ who, text }) => {
      const t0 = t;
      t += secondsOf(text) + 0.25;
      return { who, text, t0, t1: t - 0.25 };
    });
    for (const a of cast) this.quiet.set(a.who, t + REST);
    if (cast.length > 1) for (const [i, a] of cast.entries()) a.hears = [cast[1 - i]!.x, cast[1 - i]!.z];
  }

  /** Somebody says this, now, whatever else was going on. */
  tell(a: Speaker, text: string): void {
    this.stop(0);
    this.say(`told:${text}`, [a], [{ who: 0, text }]);
  }

  private stop(pause: number): void {
    for (const a of this.cast) a.hears = null;
    this.beats = [];
    this.cast = [];
    this.next = this.now + pause;
  }
}
