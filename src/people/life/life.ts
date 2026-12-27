/**
 * The people inside a place, now. scene.ts has worked out who does what all day; this finds everybody's place, turn and
 * move at a moment. Where somebody is depends on the time only, so a jump in time and a long wait lead to the same room.
 * Plain data, stepped at 60 Hz, never reads the camera or a clock.
 *
 * Effort goes by distance to the nearest player: A, the nearest twelve, look at players and step aside; B, the next
 * fifty; C, the rest nearby, are placed less often; D, nobody near: only a line in the schedule.
 */
import type { Someone } from '../crowd/sim';
import { chance, pickBy, word } from './chance';
import type { MoveFile, Thing } from './moves';
import { type Over, type Told, over } from './over';
import { type Way, along, wayOf } from './room';
import { type Act, EASE, type Outside, type Play, type Visit } from './scene';
import type { Mix } from './zones';

export interface Actor {
  /** Place in the list; a new person may get the place of one who has left. */
  slot: number;
  /** Counts who had the place. 0: nobody. */
  turn: number;
  /** False once they have left. */
  here: boolean;
  /** The person: looks come from this. */
  who: number;
  visit: Visit;
  act: number;
  x: number;
  y: number;
  z: number;
  px: number;
  py: number;
  pz: number;
  heading: number;
  /** Indoors, 0 or 1. */
  inside: boolean;
  /** Metres walked, for the legs. */
  walked: number;
  /** Names in moves.json: now, before, how far from one to the other. */
  move: string;
  was: string;
  mix: number;
  /** Seconds ahead of the clock: everybody is somewhere else in the same move. */
  phase: number;
  thing: string | null;
  /** 1: on the table, 0: carried, in between while sitting down. */
  put: number;
  seen: number;
  /** 0 to 2: how near. 3: too far to be seen, on their way across campus. */
  level: 0 | 1 | 2 | 3;
  /** Height of the seat they are on over an ordinary chair's, else 0. */
  lift: number;
  /** Index of the player they look at, or -1. */
  sees: number;
  /** A kind of moment from the zones, and a seeded number that changes with every one: for whoever gives them words. */
  say: string | null;
  sayNo: number;
  /** Worn all the time. */
  has: string | null;
  /** Whom the zone has them look at, and whom they talk to just now (speech.ts): x, z. */
  gaze: readonly [number, number] | null;
  hears: readonly [number, number] | null;

  // How the present act goes.
  way: Way | null;
  out: number;
  x0: number;
  z0: number;
  x1: number;
  z1: number;
  y0: number;
  y1: number;
  h0: number;
  h1: number;
  changed: number;
  fade: number;
  until: number;
  aside: number;
  toAside: number;
  /** Nothing about them changes before this time: nothing to work out. */
  rest: number;
  /** When their visit is over. */
  end: number;
  /** Turned to a friend: radians to the right of where the place faces. */
  face: number;
  /** Interrupted (over.ts), and how many seconds behind their day that has left them. */
  over: Over | null;
  late: number;
}

/** Ways outside. Without it people come and go at the doors. */
export interface Trails {
  /** x, z pairs from a door elsewhere to a door of this building, or null. */
  path(o: Outside, lean: number, comes?: boolean): number[] | null;
  floorAt(x: number, z: number, y: number): number;
}

/** The last so many metres of a way. */
function cut(list: number[] | null, most = Infinity): number[] | null {
  if (!list || most === Infinity) return list;
  let left = most;
  for (let i = list.length - 4; i >= 0; i -= 2) {
    const [x, z, a, b] = [list[i]!, list[i + 1]!, list[i + 2]!, list[i + 3]!];
    const d = Math.hypot(a - x, b - z);
    if (d >= left) return [a + ((x - a) * left) / d, b + ((z - b) * left) / d, ...list.slice(i + 2)];
    left -= d;
  }
  return list;
}
const wrap = (a: number) => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
const soft = (t: number) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
/** People are worked out only while a player is this near. */
const NEAR = 120;
/** Nobody is drawn farther than this, on any setting. */
const FAR = 100;
/** Who is late does everything this much faster until they are not. */
const HURRY = 0.25;
const K = { move: word('move'), beat: word('beat'), look: word('look'), length: word('length') };

export class Life {
  readonly actors: Actor[] = [];
  /** Seconds since midnight. */
  now = Number.NaN;
  private hours = Number.NaN;
  private tick = 0;
  private next = 0;
  /** Somebody is near enough to see it. */
  awake = false;
  /** Was in the picture: for whoever draws it (view.ts). */
  shown = false;
  private readonly live: Actor[] = [];
  private readonly free: number[] = [];
  private readonly p = new Float64Array(4);
  /** Numbers of who is active, however far the players are. */
  get people(): readonly Actor[] {
    return this.live;
  }

  constructor(
    readonly scene: Play,
    private readonly moves: MoveFile,
    private readonly trails: Trails | null,
    private readonly seed: number,
    readonly most = 700,
    /** Number of the first place: several of these share one list in the picture. */
    readonly first = 0,
    /** Farther than this they are only kept up now and then: a little more than how far they are drawn. */
    private readonly far = FAR,
  ) {}

  private yaw(deg: number): number {
    return wrap((this.scene.stage.frame.bearing(deg) * Math.PI) / 180);
  }

  /** Everybody to where they are at a time. */
  seat(t: number): void {
    for (const a of this.live) this.drop(a);
    this.live.length = 0;
    this.now = t;
    const { visits } = this.scene;
    this.next = 0;
    while (this.next < visits.length && visits[this.next]!.acts[0]!.t0 <= t) this.come(visits[this.next++]!, t);
    for (const a of this.live) {
      this.place(a, t, 0);
      a.seen = 1;
      a.px = a.x;
      a.py = a.y;
      a.pz = a.z;
      a.mix = 1;
    }
  }

  private come(visit: Visit, t: number): void {
    if (visit.acts[visit.acts.length - 1]!.t1 <= t || this.live.length >= this.most) return;
    const slot = this.free.pop() ?? this.first + this.actors.length;
    const old = this.actors[slot - this.first];
    const a: Actor = {
      slot, turn: (old?.turn ?? 0) + 1, here: true, who: visit.who, visit, act: -1, x: 0, y: 0, z: 0, px: 0, py: 0, pz: 0, heading: 0, inside: true, walked: 0, move: 'stand', was: 'stand', mix: 1, phase: 97 * chance(this.seed, visit.who, K.beat),
      thing: null, put: 0, seen: visit.acts[0]!.t0 < t - 1 || visit.role !== 'guest' ? 1 : 0, level: 2, lift: 0, sees: -1, say: null, sayNo: 0, has: null, gaze: null, hears: null,
      way: null, out: 0, x0: 0, z0: 0, x1: 0, z1: 0, y0: 0, y1: 0, h0: 0, h1: 0, changed: t - 9, fade: 0.35, until: 0, aside: 0, toAside: 0, rest: 0, end: visit.acts[visit.acts.length - 1]!.t1, face: 0, over: null, late: 0,
    };
    this.actors[slot - this.first] = a;
    this.live.push(a);
  }
  private drop(a: Actor): void {
    a.here = false;
    a.seen = 0;
    this.free.push(a.slot);
  }

  step(dt: number, hours: number, players: readonly Someone[]): void {
    this.tick++;
    if (hours !== this.hours) {
      // The clock was set. A clock that runs along with this one changes nothing.
      this.hours = hours;
      if (!(Math.abs(hours * 3600 - this.now) < 90)) this.seat(hours * 3600);
    }
    this.now += dt;
    if (this.now >= 86400) this.seat(this.now - 86400);
    const { visits } = this.scene;
    const { center, near = NEAR } = this.scene.stage;
    const was = this.awake;
    if (!center || players.some((p) => this.inSight(p, center, near + (was ? 6 : 0)))) this.last = this.tick;
    // A moment longer, so that a door is not a switch.
    this.awake = this.tick - this.last < (was ? 180 : 1);
    // Nobody to see it: nothing to do. When somebody comes, everybody is where they have to be by then.
    if (!this.awake) return;
    if (!was) this.seat(this.now);
    const t = this.now;
    while (this.next < visits.length && visits[this.next]!.acts[0]!.t0 <= t) this.come(visits[this.next++]!, t);
    if (this.tick % 15 === 1 || !was) {
      this.rank(players);
      this.turn(t, players);
    }
    for (let i = this.live.length - 1; i >= 0; i--) {
      const a = this.live[i]!;
      if (a.over && this.held(a, dt)) continue;
      if (a.late > 0) a.late = Math.max(0, a.late - dt * HURRY);
      const t = this.now - a.late;
      if (t < a.rest) {
        // Most of a full room sits or stands.
        if (a.level === 0) this.mind(a, players, dt);
        continue;
      }
      if (a.level === 3 && (this.tick + a.slot) % 8) continue;
      if (a.end <= t) {
        this.gone(i);
        continue;
      }
      a.px = a.x;
      a.py = a.y;
      a.pz = a.z;
      const fresh = a.act < 0;
      this.place(a, t, dt);
      if (fresh) [a.px, a.py, a.pz] = [a.x, a.y, a.z];
      if (a.level === 0) this.mind(a, players, dt);
    }
  }
  private last = -1e9;
  /** Could a player see this place? From another building nobody can; inside this one it depends on the room. */
  private inSight(p: Someone, center: readonly [number, number], near: number): boolean {
    const { building, seenFrom, indoors } = this.scene.stage;
    if (indoors && p.room) return p.room.building === building && (!seenFrom || seenFrom.has(p.room.zone));
    return Math.hypot(p.x - center[0], p.z - center[1]) < near;
  }
  /** Heads go round to whoever comes in late. */
  private turn(t: number, players: readonly Someone[]): void {
    const to = this.scene.notice?.(t, players) ?? null;
    if (!to && !this.turned) return;
    for (const a of this.live) {
      const act = a.visit.acts[a.act];
      if (!act || act.how !== 'stay') continue;
      if (to?.zone === a.visit.zone) a.gaze = [to.x, to.z];
      else if (a.visit.zone === this.turned) a.gaze = act.look ? this.scene.stage.frame.point(act.look[0], act.look[1]) : null;
    }
    this.turned = to?.zone ?? null;
  }
  private turned: string | null = null;
  /** Somebody has been told something else (troupe.ts). */
  changed(visit: Visit): void {
    const a = this.live.find((o) => o.visit === visit);
    if (!a) return;
    a.end = visit.acts[visit.acts.length - 1]!.t1;
    a.rest = 0;
  }
  /** Stop, and do this for a moment. False: not now. */
  interrupt(a: Actor, told: Told): boolean {
    const act = a.visit.acts[a.act];
    if (!act || !a.here || a.over || a.seen < 0.9 || act.how === 'down' || act.how === 'up') return false;
    const seated = a.put > 0.5;
    const move = seated ? told.sit : told.move;
    if (!this.moves.moves[move]) return false;
    a.over = over(seated ? { ...told, tip: null, sway: false } : told, a.move);
    this.to(a, move, told.tip ? 0.12 : 0.35);
    a.hears = told.tip ? null : (told.look ?? null);
    return true;
  }
  /** True while it lasts: the day of this one stands still. */
  private held(a: Actor, dt: number): boolean {
    const o = a.over!;
    o.t += dt;
    a.px = a.x;
    a.py = a.y;
    a.pz = a.z;
    if (o.t >= o.long) {
      a.over = null;
      a.hears = null;
      a.rest = 0;
      this.to(a, o.back, 0.5);
      return false;
    }
    if (this.scene.live) {
      const { acts } = a.visit;
      for (let i = a.act; i < acts.length; i++) {
        acts[i]!.t0 += dt;
        acts[i]!.t1 += dt;
      }
      a.end = acts[acts.length - 1]!.t1;
    } else a.late += dt;
    a.mix = soft((this.now - a.changed) / a.fade);
    if (o.look && !o.tip && a.put < 0.5) a.heading = wrap(a.heading + wrap(Math.atan2(o.look[0] - a.x, -(o.look[1] - a.z)) - a.heading) * (1 - Math.exp(-dt / 0.18)));
    return true;
  }
  private gone(i: number): void {
    this.drop(this.live[i]!);
    this.live[i] = this.live[this.live.length - 1]!;
    this.live.pop();
  }

  private readonly order: { a: Actor; d: number }[] = [];
  private rank(players: readonly Someone[]): void {
    const { order } = this;
    order.length = 0;
    for (const a of this.live) {
      let d = Infinity;
      for (const p of players) d = Math.min(d, (p.x - a.x) ** 2 + (p.z - a.z) ** 2);
      order.push({ a, d });
    }
    order.sort((a, b) => a.d - b.d);
    order.forEach((o, i) => {
      o.a.level = o.d > this.far * this.far ? 3 : i < 12 ? 0 : i < 62 ? 1 : 2;
      if (i >= 12) {
        o.a.sees = -1;
        o.a.toAside = 0;
      }
    });
  }

  // ---------- one person ----------

  private place(a: Actor, t: number, dt: number): void {
    const { acts } = a.visit;
    if (a.act < 0 || t >= acts[a.act]!.t1) {
      const fresh = a.act < 0;
      do a.act++;
      while (a.act < acts.length - 1 && t >= acts[a.act]!.t1);
      this.begin(a, acts[a.act]!, t, fresh);
    }
    const act = acts[a.act]!;
    let turnTo = a.h1 + a.face;
    if (act.how === 'stay') {
      if (t >= a.until) this.pick(a, act, t);
    } else if (act.how === 'walk') {
      const s = this.progress(act, t, a.way!.length);
      along(a.way!, s, this.p);
      const left = a.way!.length - s;
      const side = a.aside * Math.min(1, s / 0.8, left / 1.2);
      const x = this.p[0]! + Math.cos(a.heading) * side, z = this.p[1]! + Math.sin(a.heading) * side;
      a.walked = s;
      a.x = x;
      a.z = z;
      turnTo = Math.atan2(this.p[2]!, -this.p[3]!);
      if (!act.to) turnTo += wrap(a.h1 - turnTo) * soft(1 - left / 0.5);
      a.inside = this.scene.stage.indoors && (act.from ? s > a.out : act.to ? s < a.out : true);
      if (dt === 0 || (this.tick + a.slot) % ((a.level === 3 ? 16 : a.level === 2 ? 8 : 3) * (a.inside ? 1 : 2)) === 0) a.y1 = this.floor(a);
      a.y = dt === 0 ? a.y1 : a.y + (a.y1 - a.y) * Math.min(1, dt / 0.09);
      // Out of a door, or in at one.
      if (act.from) a.seen = Math.max(a.seen, soft(s / 0.8));
      if (act.to) a.seen = Math.min(1, soft(left / 0.8));
      // Sent off before they were all there (troupe.ts).
      if (!act.from && !act.to) a.seen = Math.min(1, a.seen + dt * 2);
    } else if (act.how === 'step') {
      const long = Math.hypot(a.x1 - a.x0, a.z1 - a.z0);
      const s = this.progress(act, t, long);
      const k = long > 0 ? s / long : 1;
      a.walked = s;
      a.x = a.x0 + (a.x1 - a.x0) * k;
      a.z = a.z0 + (a.z1 - a.z0) * k;
      a.y = a.y0 + (a.y1 - a.y0) * k;
      // A shuffle keeps facing ahead; a longer way is walked face first.
      const ahead = Math.atan2(a.x1 - a.x0, -(a.z1 - a.z0));
      turnTo = long > 0.95 ? ahead + wrap(a.h1 - ahead) * soft(1 - (long - s) / 0.45) : a.h0 + wrap(a.h1 - a.h0) * k;
    } else {
      // Round the side of the chair, then down; and back.
      const k0 = (t - act.t0) / (act.t1 - act.t0);
      const k = act.how === 'down' ? k0 : 1 - k0;
      const [px, pz, sx, sz] = act.how === 'down' ? [a.x0, a.z0, a.x1, a.z1] : [a.x1, a.z1, a.x0, a.z0];
      const go = soft(k / 0.7);
      const h = act.how === 'down' ? a.h1 : a.h0;
      const bulge = act.seat === 'bench' || act.seat === 'desk' ? 0 : Math.sin(Math.PI * Math.min(1, go)) * 0.28 * (a.who % 2 ? 1 : -1);
      a.x = px + (sx - px) * go + Math.cos(h) * bulge;
      a.z = pz + (sz - pz) * go + Math.sin(h) * bulge;
      a.y = a.y0 + (a.y1 - a.y0) * (act.how === 'down' ? soft((k - 0.35) / 0.65) : 1 - soft((k - 0.35) / 0.65));
      a.put = soft((k - 0.25) / 0.6);
      turnTo = h;
      a.mix = soft(act.how === 'down' ? (k0 - 0.3) / 0.7 : k0 / 0.7);
      a.heading = dt === 0 ? h : wrap(a.heading + wrap(h - a.heading) * (1 - Math.exp(-dt / 0.15)));
      return;
    }
    a.mix = soft((this.now - a.changed) / a.fade);
    a.heading = dt === 0 ? wrap(turnTo) : wrap(a.heading + wrap(turnTo - a.heading) * (1 - Math.exp(-dt / (act.how === 'stay' ? 0.4 : 0.13))));
    if (act.how !== 'stay') return;
    a.seen = Math.min(1, a.seen + dt * 2);
    if (dt > 0 && a.seen === 1 && a.mix === 1 && Math.abs(wrap(turnTo - a.heading)) < 0.004 && a.px === a.x && a.py === a.y && a.pz === a.z) a.rest = Math.min(a.until, act.t1);
  }

  /** Metres done: get going, an even pace, stop. */
  private progress(act: Act, t: number, long: number): number {
    const all = act.t1 - act.t0, d = Math.max(0, Math.min(all, t - act.t0));
    const ease = Math.min(EASE, all / 2);
    const v = long / (all - ease);
    if (d < ease) return (v * d * d) / (2 * ease);
    if (d > all - ease) return long - (v * (all - d) ** 2) / (2 * ease);
    return v * (d - ease / 2);
  }

  private floor(a: Actor): number {
    if (!a.inside) return this.trails?.floorAt(a.x, a.z, a.y) ?? a.y;
    return this.scene.stage.floorAt(a.x, a.z, a.y);
  }

  private to(a: Actor, move: string, fade: number): void {
    if (move === a.move) return;
    a.was = a.move;
    a.move = move;
    a.changed = this.now;
    a.fade = fade;
  }

  private begin(a: Actor, act: Act, t: number, fresh: boolean): void {
    const { stage } = this.scene, { frame } = stage;
    [a.x0, a.z0] = frame.point(act.u0, act.v0);
    [a.x1, a.z1] = frame.point(act.u, act.v);
    const floor = stage.level(act.u, act.v);
    a.y1 = floor + (act.how === 'stay' || act.how === 'down' ? act.lift : 0);
    a.y0 = act.how === 'up' ? floor + act.lift : act.how === 'down' ? floor : stage.level(act.u0, act.v0);
    a.h1 = this.yaw(act.yaw);
    a.lift = act.how === 'walk' || act.how === 'step' ? 0 : act.lift;
    a.h0 = fresh ? a.h1 : a.heading;
    a.thing = act.thing;
    a.has = act.has ?? null;
    a.gaze = act.look ? frame.point(act.look[0], act.look[1]) : null;
    a.say = act.say ?? null;
    a.sayNo = act.say ? chance(this.seed, a.who, Math.round(act.t0)) : 0;
    a.rest = a.toAside = a.aside = a.face = 0;
    a.until = 0;
    const thing: Thing | undefined = act.thing ? this.moves.things[act.thing] : undefined;
    const before = a.visit.acts[a.act - 1];
    a.put = act.how === 'up' || (act.how === 'stay' && before?.how !== undefined && this.sits(a.visit, a.act)) ? 1 : 0;
    if (act.how === 'walk') {
      a.way = this.wayOf(a, act);
      a.inside = stage.indoors && !act.from;
      if (fresh) {
        a.y = act.from && a.out > 0 ? (this.trails?.floorAt(a.way.points[0]!, a.way.points[1]!, Number.NaN) ?? a.y0) : a.y0;
        a.y1 = a.y;
      }
      this.to(a, thing?.walk ?? act.gait ?? 'walk', 0.3);
    } else if (act.how === 'step') this.to(a, thing?.walk ?? act.gait ?? 'walk', 0.25);
    else if (act.how === 'down') {
      this.to(a, 'sit', 1);
    } else if (act.how === 'up') {
      this.to(a, thing?.stand ?? 'stand', 1);
    } else {
      [a.x, a.y, a.z] = [a.x1, a.y1, a.z1];
      a.inside = stage.indoors;
      this.pick(a, act, t);
      if (!a.put && a.move === 'stand' && thing?.stand) this.to(a, thing.stand, 0.3);
    }
    if (fresh) a.was = a.move;
  }

  /** Is this stay on a seat? */
  private sits(v: Visit, i: number): boolean {
    for (let k = i; k >= 0; k--) {
      const how = v.acts[k]!.how;
      if (how === 'down') return true;
      if (how !== 'stay') return false;
    }
    return false;
  }

  /** What next: a question to chance about this person and this stretch of time, so everybody changes at another moment. */
  private pick(a: Actor, act: Act, t: number): void {
    const long = 7 + 6 * chance(this.seed, a.who, K.length);
    const at = t + long * chance(this.seed, a.who, K.beat);
    const n = Math.floor(at / long);
    a.until = t + (n + 1) * long - at;
    const alone = a.visit.of < 2;
    const { moves } = this.moves;
    const list = Object.entries((act.moves ?? { stand: 1 }) as Mix).filter(([k]) => moves[k] && !(alone && moves[k]!.social));
    let m: string;
    if (act.turns && list.length > 1) {
      // One talks, the other listens, then the other way round.
      const now = Math.floor(t / 11);
      a.until = (now + 1) * 11 + chance(this.seed, a.who, now) * 0.8;
      m = list[(now + a.visit.nth) % Math.max(2, a.visit.of) === 0 ? 0 : 1]![0];
    } else m = pickBy(list, (e) => e[1], chance(this.seed, a.who, K.move + n))?.[0] ?? 'stand';
    // In a line the first of a party turns back to the others, they look past the shoulder in front of them.
    a.face = act.say === 'line' && moves[m]!.social ? (chance(this.seed, a.who, K.look) < 0.5 ? -1 : 1) * (a.visit.nth ? 0.3 : 1.25) : 0;
    this.to(a, m, moves[m]!.seat ? 0.7 : 0.55);
  }

  private wayOf(a: Actor, act: Act): Way {
    const { lean } = a.visit;
    const list = this.scene.stage.way(act, lean);
    a.out = 0;
    const o = act.from ?? act.to;
    const path = o && this.trails && o.most !== 0 ? cut(this.trails.path(o, lean, !!act.from), o.most) : null;
    if (o && path) {
      if (act.from) {
        a.out = wayOf(path).length;
        return wayOf([...path, ...list]);
      }
      a.out = wayOf(list).length;
      const back: number[] = [];
      for (let i = path.length - 2; i >= 0; i -= 2) back.push(path[i]!, path[i + 1]!);
      return wayOf([...list, ...back]);
    }
    return wayOf(list);
  }

  /** Look at a player who is close, and step out of the way. */
  private mind(a: Actor, players: readonly Someone[], dt: number): void {
    if ((this.tick + a.slot) % 6 === 0) {
      a.sees = -1;
      a.toAside = 0;
      const [sin, cos] = [Math.sin(a.heading), Math.cos(a.heading)];
      const walks = a.visit.acts[a.act]!.how === 'walk';
      const meet = (x: number, z: number, wide: number) => {
        const [dx, dz] = [x - a.x, z - a.z];
        const ahead = dx * sin - dz * cos, right = dx * cos + dz * sin;
        if (ahead < 0.05 || ahead > 2.2 || Math.abs(right) > wide) return;
        a.toAside += right > 0 ? right - wide : right + wide;
      };
      players.forEach((p, i) => {
        const [dx, dz] = [p.x - a.x, p.z - a.z];
        const d = Math.hypot(dx, dz);
        // Now and then, not all the time.
        if (d < 3 && (dx * sin - dz * cos) / Math.max(d, 1e-3) > 0.15 && chance(this.seed, a.who, K.look + Math.floor(this.now / 5)) < 0.35) a.sees = i;
        if (walks) meet(p.x, p.z, 0.75);
      });
      if (walks) for (const { a: b } of this.order) if (b !== a && b.level < 2 && Math.abs(b.x - a.x) < 2.2 && Math.abs(b.z - a.z) < 2.2) meet(b.x, b.z, 0.55);
      a.toAside = Math.max(-0.35, Math.min(0.35, a.toAside));
    }
    const want = a.toAside;
    a.aside += Math.max(-0.5 * dt, Math.min(0.5 * dt, want - a.aside));
  }

  /** Plain data, for a saved game or another player's screen: the rest follows from the seed. */
  save(): string {
    return JSON.stringify({ seed: this.seed, now: this.now, people: this.live.map((a) => ({ visit: a.visit.id, who: a.who, act: a.act, x: a.x, y: a.y, z: a.z, heading: a.heading, move: a.move })) });
  }
}
