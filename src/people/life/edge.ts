/**
 * The edge of the map (docs/LIFE.md, section 5). First the streetlights, then a friend's text, then three people with a
 * bicycle that looks familiar. A cartoon knock on the head, a dark screen with birds, and one wakes up on Tower Lawn with
 * a flyer, nothing lost, back in control within four seconds. A different line every time.
 * Pure: it is told where the player is and says what should be on the screen. Runs in step(), seeded.
 */
import type { Mix } from './zones';
import { chance } from './chance';
import { type Extra, type Member, type Spot, type Troupe, bearing } from './troupe';

export interface EdgeFile {
  crew: string;
  /** Metres to the fence round the world at which each thing happens. */
  lights: number;
  text: number;
  meet: number;
  /** What the lights do, what friends write, what the crew says before and after, what the flyer says. */
  dark: string[];
  texts: string[];
  pitch: string[];
  bonk: string[];
  flyers: [title: string, small: string][];
  leave: string[];
}
export interface EdgeInput {
  x: number;
  z: number;
  /** Metres to the fence. */
  far: number;
  /** On foot or on a bike outdoors, and not beside a building of the campus. */
  open: boolean;
  riding: boolean;
}
export type Mood = 'calm' | 'lights' | 'text' | 'crew' | 'pitch' | 'dark' | 'after';
export interface EdgeOutput {
  message(text: string, seconds: number): void;
  /** Somebody says a line of their own, now. */
  say(who: Extra, text: string): void;
  /** Control goes away, and comes back. */
  hold(on: boolean): void;
  wake(): void;
  count(): void;
  /** They only came to talk. */
  gentle?(): boolean;
}

/** Seconds from the knock: dark, moved to the lawn, eyes open, free again. */
export const DARK = { moved: 0.9, open: 2.5, over: 3.6 } as const;
const PATIENCE = 26;
const AGAIN = 25;
const STAND: Mix = { arms_folded: 2, wait: 1 }, BIKE: Mix = { stand_bike: 1 };
const manner = (i: number): Mix => (i ? STAND : BIKE);

export class Edge {
  mood: Mood = 'calm';
  /** Seconds in this mood. */
  t = 0;
  private crew: Extra[] = [];
  private goal: Spot = [0, 0];
  private moved = false;
  private look = 0;

  constructor(
    private readonly file: EdgeFile,
    private readonly troupe: Troupe,
    private readonly members: readonly Member[],
    private readonly out: EdgeOutput,
    private readonly seed: number,
    /** How often they have met: which lines are next. */
    public met = 0,
  ) {}

  /** What the blackout shows: null while there is none. */
  get dark(): { t: number; line: string; flyer: [string, string] } | null {
    if (this.mood !== 'dark') return null;
    return { t: this.t, line: this.line(this.file.bonk, -1), flyer: this.flyer };
  }
  get flyer(): [string, string] {
    return this.file.flyers[(this.met - 1 + this.file.flyers.length) % this.file.flyers.length]!;
  }
  private line(list: readonly string[], back = 0): string {
    return list[(this.met + back + list.length) % list.length]!;
  }
  private go(mood: Mood): void {
    this.mood = mood;
    this.t = 0;
  }
  /** Everybody lost: the clock was set. A knock that has begun is finished all the same. */
  lost(): void {
    this.crew = [];
    if (this.mood === 'crew' || this.mood === 'pitch') this.go('text');
  }

  step(dt: number, me: EdgeInput): void {
    this.t += dt;
    const { file, out, t } = this;
    const near = me.open && Number.isFinite(me.far);
    switch (this.mood) {
      case 'calm':
        if (near && me.far < file.lights && t > 4) {
          out.message(this.line(file.dark), 5);
          this.go('lights');
        }
        return;
      case 'lights':
      case 'text':
        if (!near || me.far > file.lights + 16) {
          if (t > 8) this.go('calm');
        } else if (this.mood === 'lights' && me.far < file.text && t > 5) {
          out.message(this.line(file.texts), 6);
          this.go('text');
        } else if (this.mood === 'text' && me.far < file.meet && t > 4 && Math.floor(t) !== Math.floor(t - dt) && this.arrive(me)) this.go('crew');
        return;
      case 'crew':
        this.follow(me);
        return;
      case 'pitch':
        if (!this.crew[0]?.actor) this.lost();
        else if (Math.hypot(this.crew[0]!.at[0] - me.x, this.crew[0]!.at[1] - me.z) > 4.5) this.go('crew');
        else if (t > 2.6 && out.gentle?.()) {
          out.say(this.crew[0]!, this.line(file.leave));
          this.met++;
          this.away();
          this.go('after');
        } else if (t > 2.6) {
          this.met++;
          out.count();
          out.hold(true);
          this.moved = false;
          this.go('dark');
        }
        return;
      case 'dark':
        if (!this.moved && t >= DARK.moved) {
          this.moved = true;
          out.wake();
          this.away();
        }
        if (t >= DARK.over) {
          if (!this.moved) out.wake();
          out.hold(false);
          this.go('after');
        }
        return;
      case 'after':
        if (t > AGAIN) this.go('calm');
    }
  }

  /** They come from the side of the fence, the one with the bike ahead. False: no room for them here. */
  private arrive(me: EdgeInput): boolean {
    const { troupe, members, seed } = this;
    const here: Spot = [me.x, me.z];
    const first = Math.floor(chance(seed, this.met, 71) * 24);
    for (const r of [17, 13, 10])
      for (let k = 0; k < 24; k++) {
        const a = ((first + k * 7) % 24) * (Math.PI / 12);
        const at: Spot = [me.x + Math.sin(a) * r, me.z - Math.cos(a) * r];
        if (!troupe.clear(at, here, 1.4)) continue;
        const to = bearing(at, here), side: Spot = [Math.cos(to * (Math.PI / 180)), Math.sin(to * (Math.PI / 180))], back: Spot = [-Math.sin(to * (Math.PI / 180)), Math.cos(to * (Math.PI / 180))];
        const place = (s: number, b: number): Spot => [at[0] + side[0] * s + back[0] * b, at[1] + side[1] * s + back[1] * b];
        const spots = [at, place(1.1, 1.3), place(-1.1, 1.6)];
        this.crew = spots.flatMap((p, i) => (i && !troupe.clear(at, p) ? [] : [troupe.enter(members[i]!, p, to, 'edge', { moves: manner(i), thing: i ? null : 'bike', pace: 1.75 })]));
        this.goal = [Number.NaN, 0];
        return true;
      }
    return false;
  }

  private follow(me: EdgeInput): void {
    const { crew, file, troupe } = this;
    const lead = crew[0];
    // Gone while a menu was open.
    if (!lead?.actor) {
      this.crew = [];
      return this.go('text');
    }
    const here: Spot = [me.x, me.z], [x, z] = lead.at, d = Math.hypot(x - me.x, z - me.z);
    if (this.t > PATIENCE || me.far > file.lights || !me.open || d > 45) {
      if (d < 20) this.out.say(lead, this.line(file.leave));
      this.away();
      return this.go('lights');
    }
    if (d < (me.riding ? 4 : 2.1)) {
      const to = bearing(lead.at, here);
      crew.forEach((c, i) => c.stay(12, manner(i), to, { now: true, look: here }));
      this.out.say(lead, this.line(file.pitch));
      return this.go('pitch');
    }
    if ((this.look -= 1) > 0 && Number.isFinite(this.goal[0])) return;
    this.look = 20;
    if (Math.hypot(this.goal[0] - me.x, this.goal[1] - me.z) < 0.8) return;
    this.goal = here;
    crew.forEach((c, i) => {
      const from = c.at, far = Math.hypot(here[0] - from[0], here[1] - from[1]), stop = 1.6 + (i ? 0.9 : 0);
      if (far <= stop) return;
      const k = (far - stop) / far, side = i === 1 ? 0.8 : i === 2 ? -0.8 : 0;
      const [nx, nz] = [(here[0] - from[0]) / far, (here[1] - from[1]) / far];
      const to: Spot = [from[0] + nx * (far - stop) - nz * side, from[1] + nz * (far - stop) + nx * side];
      const goal: Spot = troupe.clear(from, to) ? to : [from[0] + (here[0] - from[0]) * k, from[1] + (here[1] - from[1]) * k];
      if (troupe.clear(from, goal)) c.walk(goal, bearing(from, here), true).stay(30, manner(i), bearing(from, here), { look: here });
    });
  }

  private away(): void {
    for (const c of this.crew) {
      const [x, z] = c.at, turn = c.actor ? (c.actor.heading * 180) / Math.PI + 180 : 0;
      let gone = false;
      for (const by of [0, 35, -35, 80, -80, 130, -130]) {
        const a = ((turn + by) * Math.PI) / 180, to: Spot = [x + Math.sin(a) * 11, z - Math.cos(a) * 11];
        if (!this.troupe.clear([x, z], to)) continue;
        c.walk(to, null, true, true);
        gone = true;
        break;
      }
      // Nowhere to go: one step, and they have never been here.
      if (!gone) c.walk([x + 0.3, z], null, true, true);
    }
    this.crew = [];
  }
}
