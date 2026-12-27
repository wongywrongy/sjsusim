/**
 * Joins what a player can do to people (antics.ts), sitting in on a class (sitin.ts) and campus events (events.ts) to the
 * game: the key, the words, the camera, the crowd and what is remembered. Decides nothing funny itself.
 */
import { Matrix4 } from 'three';
import type { XZ } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { registerMode } from '../../player/sim';
import type { PlayerState } from '../../player/state';
import { counters } from '../../ui/counters';
import { hud } from '../../ui/hud';
import { settings } from '../../ui/settings';
import type { Crowd, Someone } from '../crowd/sim';
import type { CrowdView } from '../crowd/view';
import { type AnticFile, Antics } from './antics';
import { type EventFile, type EventInput, type Happening, Happenings } from './events';
import type { Lessons } from './lesson';
import type { Life } from './life';
import { type ClassTalk, SitIn, freeDesk, teacherIn } from './sitin';
import { Souls } from './souls';
import type { Speaker, Speech } from './speech';
import { awayFrom } from './street';
import type { Things } from './things';
import type { CampusTrails } from './trails';
import { type Member, type Spot, type Troupe, bearing } from './troupe';

export interface FunFile {
  version: number;
  antics: AnticFile;
  class: ClassTalk;
  events: EventFile;
}
interface Sitting extends PlayerState {
  /** They want to get up. */
  up?: boolean;
}
/** On a chair: looks round, goes nowhere until they push a stick. */
registerMode({
  id: 'sit',
  step(s, cmd) {
    s.yaw = cmd.yaw;
    s.pitch = cmd.pitch;
    s.vx = s.vy = s.vz = 0;
    if (cmd.jump || Math.abs(cmd.moveX) + Math.abs(cmd.moveZ) > 0.4) (s as Sitting).up = true;
  },
});

/** Eyes on a chair, and flat on the ground, below where they usually are. */
const SAT = 0.45, LAIN = 1.3;
/** Seconds: down, lying, up. */
const DOWN = 0.45, LIE = 2.1, UP = 2.9;
const SWING = 0.42;
/** Nothing of this near the library: not its name, not its door, no crowd running by. */
const LIBRARY = 'w25774796';

export interface FunWorld {
  ctx: AppContext;
  crowd: Crowd;
  view: CrowdView;
  lives: readonly Life[];
  trails: CampusTrails;
  troupe: Troupe;
  /** The two at the fountain. */
  pair: readonly Member[];
  speech(): Speech | null;
  lessons(): readonly { play: Lessons; life: Life }[];
  /** Building of a door, by its place in the list of goals; buildings with classes. */
  buildingOf(goal: number): string | undefined;
  classes: ReadonlySet<string>;
}

export class Fun {
  readonly souls: Souls;
  readonly antics: Antics;
  readonly events: Happenings;
  private readonly names: { id: string; name: string; ring: readonly XZ[]; x: number; z: number; r: number }[];
  private me: Someone & { y: number } = { x: 0, y: 0, z: 0 };
  private off: (() => void) | null = null;
  private offSit: (() => void) | null = null;
  private sit: (SitIn & { back: [number, number, number]; play: Lessons }) | null = null;
  private pressed = false;
  private fallen: { t: number; y: number; pitch: number } | null = null;
  private swung = -9;
  private flashed = -9;
  private time = 0;
  private tick = 0;
  private hours = Number.NaN;
  private lesson: EventInput['lesson'] = null;
  private readonly white = document.createElement('div');

  constructor(private readonly w: FunWorld, private readonly file: FunFile, seed: number) {
    const { ctx, crowd, trails, troupe } = w;
    this.souls = new Souls(crowd, w.lives, (p) => w.view.floorOf(p));
    this.names = ctx.manifest.buildings.filter((b) => b.campus && b.name).map((b) => {
      const ring = (b.footprint as unknown as { outer: XZ[] }[])[0]!.outer, xs = ring.map((p) => p[0]), zs = ring.map((p) => p[1]);
      const [x, z] = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...zs) + Math.max(...zs)) / 2];
      return { id: b.id, name: b.name!, ring, x, z, r: Math.max(...ring.map((p) => Math.hypot(p[0] - x, p[1] - z))) };
    });
    const near = (r: number) => this.souls.near(this.me, r);
    const say = (s: { speaker: Speaker }, text: string) => void w.speech()?.tell(s.speaker, text);
    const message = (text: string, seconds: number) => void hud.message(text, { seconds });
    this.antics = new Antics(file.antics, {
      near, say, message,
      find: (id) => this.souls.find(id),
      prompt: (label) => {
        if (label) this.off = hud.prompt({ id: 'people:do', label }, () => this.antics.press());
        else {
          this.off?.();
          this.off = null;
        }
      },
      flat: (x, z, dx, dz) => this.flat(x, z, dx, dz),
      swing: () => void (this.swung = this.time),
      flash: () => void (this.flashed = this.time),
      fall: () => this.fall(),
      tickets: () => counters.tickets.length,
      handOver: () => counters.handOver(),
      ticket: (reason) => void message(`Parking ticket no. ${counters.ticket(reason)}: ${reason}.`, 5),
      gentle: () => counters.gentle,
      count: (what) => void counters.add(what),
    }, seed);
    this.events = new Happenings(file.events, {
      message, near, say,
      find: (id) => this.souls.find(id),
      free: (x, z) => trails.free(x, z),
      clear: (a, b) => troupe.clear(a, b),
      table: () => this.table(),
      door: () => this.door(),
      gather: (...a) => crowd.gather(...a),
      emerge: (door, hurry) => void crowd.emerge(door, hurry),
      disperse: (door) => crowd.disperse(door),
      hurry: (r, by, seconds) => crowd.hurry(this.me.x, this.me.z, r, by, seconds),
      enter: (i, at, faces, moves) => troupe.enter(w.pair[i]!, at, faces, 'fountain', { moves }),
      tell: (e, text) => void (e.actor && w.speech()?.tell(e.actor, text)),
      honk: (at, text) => void w.speech()?.tell({ who: -99999, here: true, turn: 1, put: 2.2, hears: null, px: at.x, py: at.y, pz: at.z, ...at }, text),
      floor: (x, z) => trails.floorAt(x, z, Number.NaN),
      count: (what) => void counters.add(what),
    }, seed);
    troupe.loose = () => this.events.loose();
    this.white.style.cssText = 'position:fixed;inset:0;z-index:1;pointer-events:none;background:#fff;opacity:0;display:none';
    document.body.append(this.white);
  }

  // ---------- places ----------

  private flat(x: number, z: number, dx: number, dz: number): boolean {
    const { trails, ctx } = this.w;
    const y = trails.floorAt(x, z, Number.NaN);
    if (Math.abs(y - ctx.groundAt(x, z)) > 0.4) return false;
    return [0.5, 1, 1.5, 1.95].every((s) => Math.abs(trails.floorAt(x + dx * s, z + dz * s, y) - y) < 0.06 + 0.05 * s && trails.free(x + dx * s, z + dz * s));
  }
  private nearest(x: number, z: number): { id: string; name: string; d: number } | null {
    let best: { id: string; name: string; d: number } | null = null;
    for (const b of this.names) {
      if (Math.hypot(b.x - x, b.z - z) - b.r > (best?.d ?? 80)) continue;
      const d = awayFrom(b.ring, x, z);
      if (!best || d < best.d) best = { id: b.id, name: b.name, d };
    }
    return best;
  }
  private table(): ReturnType<ConstructorParameters<typeof Happenings>[1]['table']> {
    const { crowd: { graph, plan }, trails } = this.w, { x, z } = this.me, yaw = this.w.ctx.controller!.state.yaw;
    const p = new Float64Array(4);
    const list: { node: number; k: number }[] = [];
    for (let node = 0; node < graph.x.length; node++) {
      const [dx, dz] = [graph.x[node]! - x, graph.z[node]! - z], d = Math.hypot(dx, dz);
      if (d < 12 || d > 45 || graph.isDoor[node] || graph.out[node]!.some((k) => graph.edges[k]!.shut || !['path', 'open'].includes(graph.edges[k]!.kind))) continue;
      if (plan.quiet.some((q) => Math.hypot(q.x - graph.x[node]!, q.z - graph.z[node]!) < q.r + 6)) continue;
      list.push({ node, k: Math.abs(d - 19) + 14 * (1 - (dx * Math.sin(yaw) - dz * Math.cos(yaw)) / d) });
    }
    list.sort((a, b) => a.k - b.k || a.node - b.node);
    for (const { node } of list.slice(0, 14)) {
      const n: Spot = [graph.x[node]!, graph.z[node]!];
      for (const r of [2.6, 3.3, 4.2])
        for (let i = 0; i < 12; i++) {
          const a = (i / 12) * Math.PI * 2, at: Spot = [n[0] + Math.sin(a) * r, n[1] - Math.cos(a) * r], side: Spot = [Math.cos(a), Math.sin(a)];
          const y = trails.floorAt(at[0], at[1], Number.NaN);
          const spots: Spot[] = [-1, 0, 1].flatMap((s) => [-0.4, 0.4].map((f): Spot => [at[0] + side[0] * s * 0.85 + Math.sin(a) * f, at[1] + side[1] * s * 0.85 - Math.cos(a) * f]));
          if (!spots.every((q) => trails.free(...q) && Math.abs(trails.floorAt(q[0], q[1], y) - y) < 0.07)) continue;
          // Not where people walk.
          const lane = graph.out[node]!.some((k) => {
            const e = graph.edges[k]!;
            for (let s = 0; s < Math.min(6, e.length); s += 0.5) {
              graph.place(e, e.a === node ? s : e.length - s, 0, p);
              if (Math.hypot(p[0]! - at[0], p[1]! - at[1]) < 1.9) return true;
            }
            return false;
          });
          if (lane) continue;
          const by = this.nearest(...at);
          if (!by || by.id === LIBRARY) continue;
          return { node, at, faces: bearing(at, n), place: by.name };
        }
    }
    return null;
  }
  private door(): ReturnType<ConstructorParameters<typeof Happenings>[1]['door']> {
    const { crowd, classes, buildingOf } = this.w, { x, z } = this.me;
    const list: { i: number; d: number }[] = [];
    for (let i = 0; i < crowd.doors; i++) {
      const b = buildingOf(i), at = crowd.doorAt(i), d = Math.hypot(at.x - x, at.z - z);
      if (b && b !== LIBRARY && classes.has(b) && d > 8 && d < 60) list.push({ i, d });
    }
    list.sort((a, b) => a.d - b.d);
    for (const { i } of list) {
      const node = crowd.before(i, 13);
      const name = this.names.find((b) => b.id === buildingOf(i))?.name;
      if (node < 0 || !name) continue;
      const at = crowd.doorAt(i);
      // They look back at the door.
      return { door: i, node, at: [at.x, at.z], place: name };
    }
    return null;
  }

  // ---------- the player ----------

  private fall(): void {
    const s = this.w.ctx.controller?.state;
    if (!s || s.mode !== 'walk') return;
    this.fallen = { t: 0, y: s.y, pitch: s.pitch };
    s.mode = 'out';
  }
  private lying(dt: number): void {
    const f = this.fallen!, c = this.w.ctx.controller!;
    f.t += dt;
    const soft = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
    const k = f.t < DOWN ? (f.t / DOWN) ** 2.2 : 1 - soft((f.t - LIE) / (UP - LIE));
    c.state.y = f.y - LAIN * k;
    if (f.t < DOWN || f.t > LIE) c.input.setView(c.input.yaw, f.pitch + (1.15 - f.pitch) * k);
    if (f.t < UP && c.state.mode === 'out') return;
    c.state.y = f.y;
    if (c.state.mode === 'out') c.state.mode = 'walk';
    this.fallen = null;
  }

  private takeSeat(play: Lessons, desk: NonNullable<ReturnType<typeof freeDesk>>): void {
    const c = this.w.ctx.controller!, s = c.state as Sitting;
    this.sit = Object.assign(new SitIn(desk), { back: [s.x, s.y, s.z] as [number, number, number], play });
    s.mode = 'sit';
    s.up = false;
    [s.x, s.z] = [desk.x, desk.z];
    s.y -= SAT;
    c.input.setView((desk.faces * Math.PI) / 180, -0.05);
  }
  private getUp(): void {
    const s = this.w.ctx.controller?.state as Sitting | undefined;
    if (this.sit && s?.mode === 'sit') {
      [s.x, s.y, s.z] = this.sit.back;
      s.mode = 'walk';
      delete s.up;
    }
    this.sit = null;
    this.offer(null);
  }
  private offered: string | null = null;
  private offer(label: string | null): void {
    if (label === this.offered) return;
    this.offered = label;
    this.offSit?.();
    this.offSit = label ? hud.prompt({ id: 'people:class', label }, () => void (this.pressed = true)) : null;
  }
  /** In a room with a class: a free chair, then what one does on it. True: the key is taken. */
  private attend(dt: number, on: boolean): boolean {
    const { w, file, me, sit } = this, s = w.ctx.controller!.state as Sitting;
    const pressed = this.pressed;
    this.pressed = false;
    if (sit) {
      const entry = w.lessons().find((l) => l.play === sit.play), t = entry?.life.now ?? 0;
      if (s.mode !== 'sit' || s.up || !entry || !sit.play.now(sit.desk.room, t)) {
        this.getUp();
        return false;
      }
      if (sit.step(dt)) {
        counters.add('classes');
        hud.message(file.class.here[counters.of('classes') % file.class.here.length]!, { seconds: 5 });
      }
      this.offer(sit.ready ? file.class.answer : null);
      if (!pressed || !sit.ready) return true;
      const [you, them] = file.class.answers[(counters.of('classes') * 3 + sit.answers) % file.class.answers.length]!;
      sit.answer();
      hud.message(you, { seconds: 3.2 });
      sit.play.stare(0, t);
      this.reply = { t: this.time + 1.9, text: them, zone: `${sit.play.entry.building}.${sit.play.rooms[sit.desk.room]!.id}` };
      return true;
    }
    if (!on || !me.room || s.mode !== 'walk') {
      this.offer(null);
      return false;
    }
    if (this.tick % 12 === 0 || pressed) {
      this.desk = null;
      for (const l of w.lessons()) {
        if (l.play.entry.building !== me.room.building) continue;
        const desk = freeDesk(l.play, l.life.now, me.x, me.y, me.z);
        if (desk) this.desk = { desk, play: l.play };
      }
    }
    this.offer(this.desk ? file.class.sit : null);
    if (pressed && this.desk) this.takeSeat(this.desk.play, this.desk.desk);
    return this.desk !== null;
  }
  private desk: { desk: NonNullable<ReturnType<typeof freeDesk>>; play: Lessons } | null = null;
  private reply: { t: number; text: string; zone: string } | null = null;

  /** A class that began a moment ago, around the player. */
  private begun(): EventInput['lesson'] {
    const { me, w } = this;
    if (!me.room) return null;
    for (const { play, life } of w.lessons()) {
      if (play.entry.building !== me.room.building) continue;
      const id = play.space.roomAt(me.x, me.y + 0.9, me.z)?.id, no = play.rooms.findIndex((r) => r.id === id);
      const lesson = no < 0 ? null : play.now(no, life.now);
      if (!lesson || (this.events.now !== 'cancelled' && (life.now < lesson.start + 12 || life.now > lesson.start + 300))) continue;
      const here = life.people.filter((a) => a.visit.zone === `${play.entry.building}.${id}` && a.act >= 0);
      const teacher = teacherIn(life.people, `${play.entry.building}.${id}`);
      if (teacher) return { id: `${id}:${lesson.start}`, teacher: this.souls.actor(life, teacher), pupils: here.filter((a) => a.put > 0.9).map((a) => this.souls.actor(life, a)) };
    }
    return null;
  }

  /** `under`: beside or beneath a building's roof; `calm`: nothing else goes on with the player. */
  step(dt: number, player: Someone & { y: number }, o: { outdoors: boolean; under: boolean; calm: boolean }): void {
    const { ctx } = this.w, c = ctx.controller;
    this.me = player;
    this.time += dt;
    this.tick++;
    const { hours } = ctx.time;
    const gone = Math.abs(hours - this.hours);
    if (Math.min(gone, 24 - gone) > 0.03) this.events.lost();
    this.hours = hours;
    if (!c) return;
    const s = c.state;
    if (this.fallen) this.lying(dt);
    if (this.reply && this.time > this.reply.t) {
      const { text, zone } = this.reply;
      this.reply = null;
      for (const { life } of this.w.lessons()) {
        const a = teacherIn(life.people, zone);
        if (a) this.w.speech()?.tell(a, text);
      }
    }
    // Open ground, and nothing else: not a roof, not a terrace, not a step of the library.
    const ground = o.outdoors && !o.under && s.grounded && Math.abs(s.y - ctx.groundAt(s.x, s.z)) < 0.45;
    const others = hud['actions'].some(({ action }) => (action.input ?? 'use') === 'use' && !action.id.startsWith('people:'));
    const speed = Math.hypot(s.vx, s.vz);
    const taken = this.attend(dt, o.calm && !others);
    this.antics.step(dt, {
      x: s.x, z: s.z, yaw: s.yaw, speed, ground, busy: others || taken || !o.calm || speed > 3.4, eyes: !settings.get('thirdPerson'),
      mode: s.mode === 'walk' ? 'walk' : s.mode === 'ride' && o.outdoors ? 'ride' : 'other',
    });
    if (this.tick % 30 === 0) this.lesson = this.begun();
    this.events.step(dt, this.now(ground));
  }
  private now(open: boolean): EventInput {
    const { me, lesson } = this;
    return { x: me.x, y: me.y, z: me.z, hours: this.w.ctx.time.hours, open, lesson };
  }
  /** For pictures and tests by hand: this one, now. */
  start(what: Happening): boolean {
    this.lesson = this.begun();
    return this.events.start(what, this.now(true));
  }

  // ---------- the picture ----------

  update(): void {
    const k = this.time - this.flashed;
    const on = k >= 0 && k < 0.45;
    this.white.style.display = on ? 'block' : 'none';
    if (on) this.white.style.opacity = String(0.6 * (1 - k / 0.45) ** 2);
  }
  draw(things: Things): void {
    const { ctx } = this.w, k = (this.time - this.swung) / SWING;
    if (k >= 0 && k < 1) {
      // Up, then down a good deal faster.
      const a = k < 0.3 ? 0.5 + k * 2 : 1.1 - 2.6 * Math.min(1, (k - 0.3) / 0.25);
      if (settings.get('thirdPerson')) {
        const s = ctx.controller!.state;
        A.makeRotationY(-s.yaw).setPosition(s.x, s.y + 1.3, s.z);
      } else A.copy(ctx.camera.matrixWorld);
      B.makeRotationX(a).setPosition(0.2, -0.2 + 0.12 * Math.max(0, a), -0.5);
      things.add('syllabus', A.multiply(B), 0, 0);
    }
    for (const d of this.antics.down) {
      const s = this.souls.find(d.id), t = this.antics.t - d.t;
      if (!s || t < 0.5 || t > d.long - 0.6) continue;
      const [x, y, z] = [s.x + d.tip[0] * 1.62, s.y + 0.44, s.z + d.tip[1] * 1.62];
      for (let i = 0; i < 3; i++) {
        const a = t * 5.5 + (i * Math.PI * 2) / 3;
        A.makeRotationY(-a).setPosition(x + Math.cos(a) * 0.24, y + 0.03 * Math.sin(t * 9 + i * 2), z + Math.sin(a) * 0.24);
        things.add('bird', A, 0, i);
      }
    }
  }

  dispose(): void {
    this.off?.();
    this.getUp();
    const s = this.w.ctx.controller?.state;
    if (this.fallen && s) {
      s.y = this.fallen.y;
      if (s.mode === 'out') s.mode = 'walk';
    }
    this.white.remove();
  }
}
const A = new Matrix4(), B = new Matrix4();
