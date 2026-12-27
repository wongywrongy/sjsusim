/**
 * What a player can do to the people around them (docs/LIFE.md, section 9): one key, one thing at a time. The first press
 * takes what fits best, every further press the next one, and a moment after the last press it happens. Everything is a
 * short interruption (over.ts); nobody is hurt and nobody remembers.
 *
 * Knocks, falls and pushes happen on open ground only: never in a building, on a roof, a terrace or a stair, and nowhere
 * in the King Library (section 8). `Input.ground` says so, and whoever fills it in must not be generous.
 * Pure: runs in step(), seeded, plain data.
 */
import { chance } from './chance';
import type { Told } from './over';
import type { Soul } from './souls';

export type Kind = 'bonk' | 'picture' | 'clap' | 'ticket' | 'phone' | 'exit' | 'fall';
export interface AnticFile {
  ask: string;
  again: string;
  names: Record<Kind, string>;
  bonked: string[];
  bonkedOfficer: string;
  bonkTicket: string;
  picture: string[];
  posed: string[];
  clapped: string[];
  given: string[];
  givenNote: string;
  givenOfficer: string;
  giftTicket: string;
  phone: [you: string, them: string][];
  exit: string[];
  left: string[];
  stayed: string[];
  fell: string[];
  dance: string[];
  bell: string[];
}
export interface AnticInput {
  x: number;
  z: number;
  /** Compass, radians. */
  yaw: number;
  /** Metres per second. */
  speed: number;
  mode: 'walk' | 'ride' | 'other';
  /** Open ground outdoors, on foot: the only place for anything that knocks somebody over. */
  ground: boolean;
  /** They see through their own eyes. */
  eyes: boolean;
  /** Another prompt has the key. */
  busy: boolean;
}
export interface AnticOutput {
  near(r: number): Soul[];
  find(id: string): Soul | null;
  /** What the key does now, or null. */
  prompt(label: string | null): void;
  say(who: Soul, text: string): void;
  message(text: string, seconds: number): void;
  /** A flat and empty place to fall over toward, from there. */
  flat(x: number, z: number, dx: number, dz: number): boolean;
  /** The syllabus comes down; the camera flashes; the player goes down. */
  swing(): void;
  flash(): void;
  fall(): void;
  /** Tickets the player has, one of them given away, one more. */
  tickets(): number;
  handOver(): string | null;
  ticket(reason: string): void;
  gentle(): boolean;
  count(what: 'bonks' | 'near'): void;
}
type Later = { t: number } & ({ do: 'say'; id: string; text: string } | { do: 'tell'; id: string; told: Told } | { do: 'message'; text: string } | { do: 'flash' } | { do: 'count' } | { do: 'exit'; x: number; z: number; ids: string[] });

const REACH = 2.3;
const AHEAD = Math.cos((50 * Math.PI) / 180);
/** Seconds after the last press, between two bonks, and between anything else. */
export const WAIT = 0.9, COOL = 7;
const REST = 1.5;
const QUIET = 600;
const POSES = ['pose_v', 'flex', 'pose_hips', 'cheer', 'pose_model', 'pose_blink', 'arms_folded'] as const;
const SEATED = ['sit_cheer', 'sit', 'sit_clap'] as const;
const OUT: Omit<Told, 'tip'> = { move: 'out_cold', sit: 'sleep', seconds: 2.3 };

export class Antics {
  t = 0;
  /** Chosen, and when it happens. */
  armed: Kind | null = null;
  private due = 0;
  private target: string | null = null;
  private pressed = false;
  private tick = 0;
  private n = 0;
  private cool = 0;
  private rest = 0;
  private later: Later[] = [];
  /** Who lies there, since when and which way: for the birds. */
  down: { id: string; t: number; long: number; tip: readonly [number, number] }[] = [];
  private readonly used: Partial<Record<string, number>> = {};
  /** Line -> when it was said last. */
  private readonly heard: Record<string, number> = {};
  private walked: { id: string; t: number } | null = null;
  private peace = 0;
  private bell = 0;
  private label: string | null = null;

  constructor(
    private readonly file: AnticFile,
    private readonly out: AnticOutput,
    private readonly seed: number,
  ) {}

  /** The key went down. */
  press(): void {
    this.pressed = true;
  }

  /** The next of a list: none comes back before all the others. */
  private next<T>(name: string, list: readonly T[]): T {
    const n = this.used[name] ?? Math.floor(chance(this.seed, name.length, name.charCodeAt(0)) * list.length);
    this.used[name] = n + 1;
    return list[n % list.length]!;
  }
  /** Something for somebody else to say: '' when all of it has been heard in the last ten minutes. */
  private line(name: string, list: readonly string[]): string {
    const text = this.next(name, list);
    if (this.t - (this.heard[text] ?? -QUIET) < QUIET) return '';
    this.heard[text] = this.t;
    return text;
  }
  private show(label: string | null): void {
    if (label === this.label) return;
    this.label = label;
    this.out.prompt(label);
  }

  /** What one can do with these people here. */
  options(me: AnticInput, target: Soul): Kind[] {
    const list: Kind[] = [];
    if (me.ground && !this.out.gentle() && this.t >= this.cool && !target.seated) list.push('bonk');
    list.push('picture', 'clap');
    if (this.out.tickets() > 0) list.push('ticket');
    list.push('phone', 'exit');
    if (me.ground && me.eyes) list.push('fall');
    return list;
  }

  private ahead(me: AnticInput): Soul | null {
    const [sin, cos] = [Math.sin(me.yaw), Math.cos(me.yaw)];
    for (const s of this.out.near(REACH)) {
      const [dx, dz] = [s.x - me.x, s.z - me.z], d = Math.hypot(dx, dz);
      if (s.free && (d < 0.5 || (dx * sin - dz * cos) / d > AHEAD)) return s;
    }
    return null;
  }

  step(dt: number, me: AnticInput): void {
    this.t += dt;
    const pressed = this.pressed;
    this.pressed = false;
    this.queue(me);
    if (this.tick++ % 6 === 0) {
      this.behind(me, dt * 6);
      this.pass(me);
      if (!this.armed) this.target = me.mode === 'walk' && !me.busy && this.t >= this.rest ? (this.ahead(me)?.id ?? null) : null;
    }
    const soul = this.target ? this.out.find(this.target) : null;
    if (!soul || me.mode !== 'walk' || me.busy || Math.hypot(soul.x - me.x, soul.z - me.z) > REACH + 1.2) {
      this.armed = this.target = null;
      return this.show(null);
    }
    const can = this.options(me, soul);
    if (pressed) {
      this.armed = this.armed ? can[(can.indexOf(this.armed) + 1) % can.length]! : can[0]!;
      this.due = this.t + WAIT;
    } else if (this.armed && !can.includes(this.armed)) this.armed = null;
    if (this.armed && this.t >= this.due) {
      const kind = this.armed;
      this.armed = this.target = null;
      this.rest = this.t + REST;
      this.show(null);
      this.n++;
      return this[kind](me, soul);
    }
    const { names, ask, again } = this.file;
    this.show(this.armed ? `${names[this.armed]} (${again.replace('{next}', names[can[(can.indexOf(this.armed) + 1) % can.length]!])})` : ask);
  }

  private queue(me: AnticInput): void {
    if (!this.later.length) return;
    const now = this.later.filter((l) => l.t <= this.t);
    if (!now.length) return;
    this.later = this.later.filter((l) => l.t > this.t);
    for (const l of now) {
      if (l.do === 'message') this.out.message(l.text, 4.5);
      else if (l.do === 'flash') this.out.flash();
      else if (l.do === 'count') this.out.count('bonks');
      else if (l.do === 'exit') {
        // Did they mean it?
        const gone = Math.hypot(me.x - l.x, me.z - l.z) > 5;
        const who = l.ids.map((id) => this.out.find(id)).find((s) => s);
        const text = who ? this.line(gone ? 'left' : 'stayed', gone ? this.file.left : this.file.stayed) : '';
        if (who && text) this.out.say(who, text);
      } else {
        const s = this.out.find(l.id);
        if (s) if (l.do === 'say') {
          if (l.text) this.out.say(s, l.text);
        } else if (s.tell(l.told) && l.told.tip && !s.seated) this.down = [...this.down.filter((d) => this.t - d.t < d.long), { id: s.id, t: this.t, long: l.told.seconds, tip: l.told.tip }];
      }
    }
  }
  private soon(l: Later): void {
    this.later.push(l);
  }
  private pick(k: number, s: Soul): number {
    return chance(this.seed, s.who, this.n * 16 + k);
  }

  // ---------- one after the other ----------

  /** Which way somebody can fall, away from the player if there is room: null if there is none. */
  private way(me: { x: number; z: number }, s: Soul): readonly [number, number] | null {
    const a = Math.atan2(s.x - me.x, -(s.z - me.z));
    for (const by of [0, 0.6, -0.6, 1.2, -1.2, 1.9, -1.9]) {
      const [dx, dz] = [Math.sin(a + by), -Math.cos(a + by)];
      if (this.out.flat(s.x, s.z, dx, dz)) return [dx, dz];
    }
    return null;
  }
  private bonk(me: AnticInput, s: Soul): void {
    const { file, out, t } = this;
    this.cool = t + COOL;
    out.swing();
    const tip = this.way(me, s);
    this.soon({ t: t + 0.16, do: 'tell', id: s.id, told: tip ? { ...OUT, tip } : { move: 'panic', sit: 'sit_panic', seconds: 1.8, look: [me.x, me.z] } });
    this.soon({ t: t + 0.16, do: 'count' });
    const officer = s.type === 'officer';
    this.soon({ t: t + 2.6, do: 'say', id: s.id, text: officer ? file.bonkedOfficer : this.line('bonked', file.bonked) });
    if (officer) out.ticket(file.bonkTicket);
  }
  private picture(me: AnticInput): void {
    const { file, out, t } = this;
    const list = out.near(7).filter((s) => s.free).slice(0, 14);
    let n = 0, blinked = 0;
    out.message(this.next('picture', file.picture), 3);
    for (const s of list) {
      const move = POSES[Math.floor(this.pick(1, s) * POSES.length)]!;
      if (!s.tell({ move, sit: SEATED[Math.floor(this.pick(2, s) * SEATED.length)]!, seconds: 3.6 + this.pick(3, s), look: [me.x, me.z] })) continue;
      n++;
      if (move === 'pose_blink' && !s.seated) blinked++;
    }
    this.soon({ t: t + 2.3, do: 'flash' });
    const said = blinked ? file.posed[1]! : this.next('posed', file.posed.filter((_, i) => i !== 1));
    this.soon({ t: t + 3, do: 'message', text: said.replace('{n}', String(n)).replace('{m}', String(blinked)) });
  }
  private clap(me: AnticInput, first: Soul): void {
    const { t } = this;
    const list = this.out.near(8).filter((s) => s.free && s.id !== first.id).slice(0, 12);
    // One. Then another one. Then everybody.
    [first, ...list].forEach((s, i) => this.soon({ t: t + 0.2 + (i ? 1.4 + 2.6 * Math.sqrt(i / 12) : 0), do: 'tell', id: s.id, told: { move: 'clap', sit: 'sit_clap', seconds: (i ? 6.4 - 2.6 * Math.sqrt(i / 12) : 7.6) + this.pick(1, s), look: [me.x, me.z] } }));
    const last = list[0] ?? first;
    this.soon({ t: t + 4.6, do: 'say', id: last.id, text: this.line('clapped', this.file.clapped) });
    this.soon({ t: t + 9.2, do: 'tell', id: first.id, told: { move: 'bow', sit: 'sit_cheer', seconds: 2.9, look: [me.x, me.z] } });
  }
  private ticket(me: AnticInput, s: Soul): void {
    const { file, out, t } = this;
    s.tell({ move: 'shrug', sit: 'sit', seconds: 3.4, look: [me.x, me.z] });
    if (s.type === 'officer') {
      this.soon({ t: t + 0.5, do: 'say', id: s.id, text: file.givenOfficer });
      return out.ticket(file.giftTicket);
    }
    const reason = out.handOver();
    if (reason) out.message(file.givenNote.replace('{reason}', reason), 4.5);
    this.soon({ t: t + 0.7, do: 'say', id: s.id, text: this.line('given', file.given) });
  }
  private stares(me: AnticInput, r: number, seconds: number): Soul[] {
    const list = this.out.near(r).filter((s) => s.free).slice(0, 10);
    for (const s of list) s.tell({ move: 'stare', sit: 'sit', seconds: seconds + this.pick(4, s), look: [me.x, me.z] });
    return list;
  }
  private phone(me: AnticInput, s: Soul): void {
    const [you, them] = this.next('phone', this.file.phone);
    this.out.message(you, 3.4);
    this.stares(me, 5, 4.2);
    this.soon({ t: this.t + 2.2, do: 'say', id: s.id, text: them });
  }
  private exit(me: AnticInput, s: Soul): void {
    this.out.message(this.next('exit', this.file.exit), 3.4);
    const list = this.stares(me, 8, 6);
    this.soon({ t: this.t + 5, do: 'exit', x: me.x, z: me.z, ids: [s.id, ...list.map((o) => o.id)] });
  }
  private fall(me: AnticInput, s: Soul): void {
    this.out.fall();
    this.stares(me, 7, 4);
    this.soon({ t: this.t + 1.3, do: 'say', id: s.id, text: this.line('fell', this.file.fell) });
  }

  // ---------- without a key ----------

  /** A metre behind somebody for too long: they turn round to let you pass, on the side you chose. */
  private behind(me: AnticInput, dt: number): void {
    if (me.mode !== 'walk' || !me.ground || me.speed < 0.6 || this.t < this.peace) {
      this.walked = null;
      return;
    }
    const s = this.out.near(1.9).find((o) => {
      const [dx, dz] = [o.x - me.x, o.z - me.z], d = Math.hypot(dx, dz) || 1;
      return o.id[0] === 'p' && o.free && o.speed > 0.5 && (dx * Math.sin(o.heading) - dz * Math.cos(o.heading)) / d > 0.8;
    });
    if (!s) return void (this.walked && (this.walked.t -= dt) <= 0 && (this.walked = null));
    if (this.walked?.id !== s.id) this.walked = { id: s.id, t: 0 };
    if ((this.walked.t += dt) < 4.5) return;
    this.walked = null;
    this.peace = this.t + 40;
    s.tell({ move: 'stand', sit: 'sit', seconds: 5, look: [me.x, me.z], sway: true });
    this.soon({ t: this.t + 1.6, do: 'say', id: s.id, text: this.line('dance', this.file.dance) });
  }

  /** Past somebody on a bike, too fast and too near. */
  private pass(me: AnticInput): void {
    if (me.mode !== 'ride' || me.speed < 4 || this.t < this.bell) return;
    const s = this.out.near(1.15).find((o) => o.free && !o.seated);
    if (!s) return;
    this.bell = this.t + 4;
    this.out.count('near');
    s.tell({ move: 'panic', sit: 'sit_panic', seconds: 1.5, look: [me.x, me.z] });
    this.soon({ t: this.t + 0.4, do: 'say', id: s.id, text: this.line('bell', this.file.bell) });
  }
}
