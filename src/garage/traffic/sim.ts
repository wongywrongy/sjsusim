/**
 * The cars of a garage that move, at most twelve, and which bays are taken. Everything else follows from the day's plan
 * (plan.ts): a car nobody can see is where it has to be by then, without having driven there.
 *
 * Why nothing ever overlaps: a car only drives along poses it has claimed, and a claim is only given if it touches no other
 * claim. Claims end where a car may wait without being in anybody's way (Path.hold), so over a deck, into a bay and out of
 * it a car goes at one go. Who has waited longer goes first. Plain data, seeded, never reads the camera.
 * Times are seconds since midnight, places are on the garage's grid.
 */
import { chance, word } from '../../people/life/chance';
import type { Plan, Stay } from './plan';
import { type Bay, type Box, PART, type Path, type Size, type Street, type Ways, boxAt, joined, meet, reversed, sizeOf } from './ways';

export interface Someone { u: number; v: number; /** Feet above the anchor. */ z: number }
export interface Parked { stay: Stay; bay: Bay; u: number; v: number; a: number; since: number }
interface Claim { box: Box; z: number; at: number }
export interface Mover {
  id: string;
  stay: Stay;
  size: Size;
  way: 'in' | 'out';
  street: number;
  bay: Bay;
  path: Path;
  /** The last place on the path where it can wait: from there it goes into its bay at one go, or back again. */
  last: number;
  /** Fastest at each pose, so that it can slow down in time. */
  top: Float32Array;
  /** Along the path: meters, and the pose before. */
  s: number;
  i: number;
  speed: number;
  /** Rear axle and heading now, level, height. */
  u: number; v: number; a: number; k: number; z: number;
  /** Last pose it may drive to, and all it has claimed up to there. */
  to: number;
  claims: Claim[];
  /** What it waits for, and since when. */
  wish: Claim[] | null;
  asked: number;
  /** Seconds without getting on, and whether a person is why. */
  stuck: number;
  person: boolean;
  /** Cannot get on because of somebody on foot: those behind have to let it back out. */
  jam: boolean;
  /** Backed out into somebody's way and pulls in again. */
  home: boolean;
  /** Up to this pose it squeezes past somebody. */
  close: number;
  /** Stands a moment: before it changes gear, before it starts. */
  pause: number;
  turned: number;
  steer: number;
  roll: number;
  braking: boolean;
  /** Seconds until somebody looks again whether it has to be played. */
  look: number;
  detours: number;
  started: number;
}
export type Happening = { kind: 'parked' | 'left' | 'gone' | 'settled' | /** Pulled into its bay again. */ 'back'; stay: Stay; bay: Bay };

export const MOST = 12;
/** Places kept for cars whose bay a player can see: those cannot appear or go away by themselves. */
const KEPT = 4;
const SPEED = { street: 6.5, gate: 1.7, aisle: 3.4, deck: 2.7, bay: 1.5, back: 1, far: 1.7 } as const;
const [FASTER, SLOWER, STOP] = [1.3, 1.5, 2.4];
/** Seconds blocked before a car does something about it. */
export const PATIENCE = 20;
const SHUT = 90;
/** Levels are 3 m apart. */
const SAME = 1.6;
const K = { luck: word('garage luck'), start: word('garage start') };

export class Traffic {
  readonly parked = new Map<number, Parked>();
  readonly cars: Mover[] = [];
  /** How often somebody drove around, back or another way. */
  detours = 0;
  /** What happened in the last step. */
  readonly news: Happening[] = [];
  /** Stays whose person is not in the car yet. */
  readonly held = new Set<string>();
  now = Number.NaN;
  /** Changes whenever a car is parked, leaves its bay or is gone. */
  version = 0;
  private arrive = 0;
  private leave = 0;
  private readonly coming: Stay[] = [];
  private readonly going: Stay[] = [];
  private readonly bayOf = new Map<string, number>();
  private readonly shut = new Map<number, number>();
  private readonly jams = new Map<number, number>();
  private readonly streets: readonly Street[];
  private people: readonly Someone[] = [];
  private eye: Someone | null = null;
  private tick = 0;
  /** Counts the steps: `news` belongs to the last one. */
  get steps(): number {
    return this.tick;
  }
  /** Is a player near enough to see any of it? */
  get watched(): boolean {
    return !!this.eye;
  }
  /** For tests. */
  onStuck?: (m: Mover) => void;

  constructor(readonly ways: Ways, readonly plan: Plan, private readonly most = MOST) {
    this.streets = ways.streets;
  }

  // ---------- what one can see ----------

  /** The player, or nobody if they are too far away to see any of it. */
  private near(p: Someone | null): Someone | null {
    const [u0, u1, v0, v1] = this.ways.d.bounds;
    return p && Math.hypot(Math.max(0, u0 - p.u, p.u - u1), Math.max(0, v0 - p.v, p.v - v1)) < 170 ? p : null;
  }

  /** Could the player see a car here? Like sight() of the parked cars, a little more. */
  sees(k: number, u: number, v: number, z: number): boolean {
    const p = this.eye;
    if (!p) return false;
    const [u0, u1, v0, v1] = this.ways.d.bounds, d = Math.hypot(u - p.u, v - p.v), over = p.z + 1.6 - z;
    const inside = p.u > u0 && p.u < u1 && p.v > v0 && p.v < v1;
    if (inside && k >= 0) return over > -1.6 && over < 3.7 && d < 90;
    if (k < 0) return d < (inside ? 60 : 110);
    const edge = Math.min(u - u0, u1 - u, v - v0, v1 - v);
    return d < 100 && (edge < 8 || (k === this.ways.d.levels.length - 1 && over > 0));
  }
  /** Where somebody's car is parked. */
  bayAt(stay: string): Bay | null {
    const at = this.bayOf.get(stay);
    return at === undefined ? null : this.ways.bays[at]!;
  }
  seesBay(b: Bay): boolean {
    return this.sees(b.level, b.u + b.du * 2.3, b.v + b.dv * 2.3, this.ways.height(b.level, b.u, b.v));
  }
  /** First pose of a path from `from` on that can be seen, or -1. */
  private firstSeen(p: Path, from = 0): number {
    for (let i = from; i < p.n; i += 10) if (this.sees(p.k[i]!, p.u[i]!, p.v[i]!, this.ways.height(p.k[i]!, p.u[i]!, p.v[i]!))) return i;
    const e = p.n - 1;
    return this.sees(p.k[e]!, p.u[e]!, p.v[e]!, this.ways.height(p.k[e]!, p.u[e]!, p.v[e]!)) ? e : -1;
  }

  // ---------- the day ----------

  /** Everything as the plan has it at a time, and those on their way somewhere along it. */
  seat(t: number, eye: Someone | null): void {
    this.now = t;
    this.eye = this.near(eye);
    this.cars.length = this.coming.length = this.going.length = 0;
    this.parked.clear();
    this.bayOf.clear();
    this.shut.clear();
    this.jams.clear();
    this.held.clear();
    this.later.clear();
    this.busy.clear();
    this.news.length = 0;
    for (const s of this.plan.at(t)) this.put(s, this.ways.bays[s.bay]!, t - 600);
    const { stays, leaving } = this.plan;
    for (this.arrive = 0; this.arrive < stays.length && stays[this.arrive]!.from <= t; this.arrive++);
    for (this.leave = 0; this.leave < leaving.length && leaving[this.leave]!.to <= t; this.leave++);
    if (this.eye) {
      // who is under way now
      for (const s of stays.slice(this.arrive, this.arrive + 60)) {
        if (this.cars.length >= this.most - KEPT || s.from - this.trip(s) > t) continue;
        const m = this.start(s, 'in', (t - s.from + this.trip(s)) / this.trip(s));
        if (m) this.coming.push(s), this.busy.add(s.id);
      }
    }
    this.version++;
  }
  private readonly busy = new Set<string>();
  /** When to look again whether a trip can be played: working out the way costs a little. */
  private readonly later = new Map<string, number>();
  private may(s: Stay, way: 'in' | 'out'): boolean {
    if (!this.eye || (this.later.get(s.id) ?? 0) > this.now) return false;
    if (this.start(s, way)) return this.later.delete(s.id), true;
    this.later.set(s.id, this.now + 4 + 2 * chance(s.who, this.tick, K.luck));
    return false;
  }

  /** Seconds from the street to the bay, about. */
  private trip(s: Stay): number {
    return 45 + 62 * this.ways.bays[s.bay]!.level;
  }
  private put(stay: Stay, bay: Bay, since: number): void {
    this.parked.set(bay.at, { stay, bay, ...this.ways.parked(bay, sizeOf(stay.type), stay.lean), since });
    this.bayOf.set(stay.id, bay.at);
    this.version++;
  }
  private take(stay: Stay): Bay | null {
    const at = this.bayOf.get(stay.id);
    if (at === undefined) return null;
    this.parked.delete(at);
    this.bayOf.delete(stay.id);
    this.version++;
    return this.ways.bays[at]!;
  }

  /** `t`: the time now. `eye`: the player, null when nobody is near. */
  step(dt: number, t: number, eye: Someone | null, people: readonly Someone[]): void {
    this.now = t;
    this.eye = this.near(eye);
    this.people = people;
    this.news.length = 0;
    this.tick++;
    const { stays, leaving } = this.plan;
    while (this.arrive < stays.length && stays[this.arrive]!.from - this.trip(stays[this.arrive]!) <= t) {
      const s = stays[this.arrive++]!;
      if (this.busy.delete(s.id)) continue;
      this.coming.push(s);
    }
    while (this.leave < leaving.length && leaving[this.leave]!.to <= t) this.going.push(leaving[this.leave++]!);
    if (this.tick % 5 === 0) this.dispatch();
    for (let i = this.cars.length - 1; i >= 0; i--) this.drive(this.cars[i]!, dt);
  }

  /** Who starts now, and who is simply there or gone. */
  private dispatch(): void {
    const { now } = this;
    for (let i = 0; i < this.going.length; i++) {
      const s = this.going[i]!, at = this.bayOf.get(s.id);
      if (at === undefined) {
        // still on the way in, or never came
        if (!this.cars.some((c) => c.stay === s) && !this.coming.includes(s)) this.going.splice(i--, 1);
        continue;
      }
      if (now - this.parked.get(at)!.since < 90 || this.held.has(s.id)) continue;
      const seen = this.seesBay(this.ways.bays[at]!);
      if (this.cars.length < (seen ? this.most : this.most - KEPT) && this.may(s, 'out')) this.going.splice(i--, 1);
      else if (!seen) {
        const bay = this.take(s)!;
        this.news.push({ kind: 'settled', stay: s, bay });
        this.later.delete(s.id);
        this.going.splice(i--, 1);
      }
    }
    for (let i = 0; i < this.coming.length; i++) {
      const s = this.coming[i]!;
      if (this.cars.some((c) => c.stay === s)) {
        this.coming.splice(i--, 1);
        continue;
      }
      let bay = this.ways.bays[s.bay]!;
      const seen = this.seesBay(bay);
      if (this.cars.length < (seen ? this.most : this.most - KEPT) && this.may(s, 'in')) this.coming.splice(i--, 1);
      else if (s.from <= now && !seen) {
        if (this.taken(bay)) {
          const other = this.another(s, sizeOf(s.type), true);
          if (!other) {
            this.coming.splice(i--, 1);
            continue;
          }
          bay = other;
        }
        this.put(s, bay, now);
        this.news.push({ kind: 'settled', stay: s, bay });
        this.coming.splice(i--, 1);
      }
    }
  }
  private taken(b: Bay): boolean {
    return this.parked.has(b.at) || this.cars.some((c) => c.bay === b);
  }
  /** Another free bay, as near to the one that was meant as possible. */
  private another(s: Stay, size: Size, hidden = false, ok: (b: Bay) => boolean = () => true): Bay | null {
    const like = this.ways.bays[s.bay]!, z = this.ways.height(like.level, like.u, like.v);
    let best: Bay | null = null, least = Infinity;
    for (const b of this.ways.bays) {
      if (this.parked.has(b.at) || (hidden && this.seesBay(b))) continue;
      const c = 12 * Math.abs(this.ways.height(b.level, b.u, b.v) - z) + Math.abs(b.u - like.u) + Math.abs(b.v - like.v) + 40 * chance(s.who, b.at, K.luck);
      if (c < least && !this.taken(b) && this.ways.takes(b, size) && ok(b)) (best = b), (least = c);
    }
    return best;
  }

  /** Puts a car on the road, in its bay or in the street, or where it comes into view. `far`: share of the trip done already. */
  private start(s: Stay, way: 'in' | 'out', far = 0): Mover | null {
    const size = sizeOf(s.type), { ways } = this, shut = this.closed();
    let bay = ways.bays[way === 'in' ? s.bay : this.bayOf.get(s.id)!]!, path: Path | null = null, street = -1;
    if (way === 'in' && this.taken(bay)) {
      const b = this.another(s, size);
      if (!b) return null;
      bay = b;
    }
    // the street that was meant, or another that leads there; not one that begins before the player's eyes
    const mine = s.way[way === 'in' ? 0 : 1], order = [mine, ...this.streets.map((_, i) => i).filter((i) => i !== mine && this.streets[i]!.way === way)];
    for (const i of order) {
      const p = way === 'in' ? ways.wayIn(this.streets[i]!, bay, size, s.lean, shut) : ways.wayOut(bay, this.streets[i]!, size, s.lean, shut);
      if (!p) continue;
      if (way === 'in' && this.eye && Math.hypot(p.u[0]! - this.eye.u, p.v[0]! - this.eye.v) < 38) continue;
      (path = p), (street = i);
      break;
    }
    if (!path) return null;
    const seen = this.firstSeen(path);
    if (seen < 0) return null;
    let from = 0;
    if (far > 0) {
      const at = path.s[path.n - 1]! * Math.min(0.9, far);
      for (let i = 0; i < path.n && path.s[i]! < at; i++) if (path.hold[i]) from = i;
    } else {
      const at = path.s[seen]! - 12;
      for (let i = 0; i < path.n && path.s[i]! < at; i++) if (path.hold[i] && !this.sees(path.k[i]!, path.u[i]!, path.v[i]!, ways.height(path.k[i]!, path.u[i]!, path.v[i]!))) from = i;
    }
    if (from && way === 'out' && this.seesBay(bay)) from = 0;
    const m: Mover = {
      id: s.id, stay: s, size, way, street, bay, path, last: lastHold(path), top: tops(path), s: path.s[from]!, i: from, speed: 0, u: 0, v: 0, a: 0, k: 0, z: 0, to: from, claims: [], wish: null, asked: 0,
      stuck: 0, person: false, jam: false, home: false, close: 0, pause: way === 'out' && !from ? 1.5 + 2 * chance(s.who, 1, K.start) : 0, turned: -1, steer: 0, roll: 0, braking: false, look: 2, detours: 0, started: this.now,
    };
    if (from || way === 'in') m.speed = Math.min(2, m.top[from]!);
    this.pose(m);
    m.claims = this.claim(m, from, from);
    if (this.blocked(m, m.claims)) return null;
    if (way === 'out' && !from && this.clear(m, 14) < 13) return null;
    if (way === 'out') {
      this.take(s);
      this.news.push({ kind: 'left', stay: s, bay });
    }
    this.cars.push(m);
    return m;
  }
  /** Aisles to keep out of. `jams`: only those where somebody on foot stands in the way, not those with a queue. */
  private closed(jams = false): ReadonlySet<number> {
    for (const map of [this.shut, this.jams]) for (const [a, until] of map) if (until < this.now) map.delete(a);
    return new Set((jams ? this.jams : this.shut).keys());
  }

  // ---------- claims ----------

  private claim(m: Mover, from: number, to: number): Claim[] {
    const { path: p } = m, out: Claim[] = [];
    for (let i = from; ; i = Math.min(to, i + 2)) {
      const bay = p.part[i] === PART.bay;
      out.push({ box: boxAt(p.u[i]!, p.v[i]!, p.a[i]!, m.size, bay ? 0.05 : 0.14, bay ? 0.04 : 0.45), z: this.ways.height(p.k[i]!, p.u[i]!, p.v[i]!), at: i });
      if (i >= to) return out;
    }
  }
  private touch(a: readonly Claim[], b: readonly Claim[]): boolean {
    // no two cars are longer than 7 m together from middle to middle
    for (const x of a) for (const y of b) if (Math.abs(x.box.u - y.box.u) < 7 && Math.abs(x.box.v - y.box.v) < 7 && Math.abs(x.z - y.z) < SAME && meet(x.box, y.box)) return true;
    return false;
  }
  /** For tests: whom does it wait for? */
  waits(m: Mover): string[] {
    const w = m.wish;
    return w ? this.cars.flatMap((o) => (o === m ? [] : this.touch(w, o.claims) ? [`${o.id} is there`] : this.first(o, m) && this.touch(w, o.wish!) && !this.behind(o, m) ? [`${o.id} was first`] : [])) : [];
  }
  /** Is somebody there already, or has somebody waited longer for it who is not waiting for this very car? */
  private blocked(m: Mover, want: readonly Claim[]): boolean {
    for (const o of this.cars) if (o !== m && this.touch(want, o.claims)) return true;
    for (const o of this.cars) if (o !== m && this.first(o, m) && this.touch(want, o.wish!) && !this.behind(o, m)) return true;
    return false;
  }
  private first(o: Mover, m: Mover): boolean {
    return !!o.wish && (o.asked < m.asked || !m.asked) && this.now - o.asked > 2;
  }
  /** Does `o` wait for `m`, or for somebody who does? Then it is no use to let it go first. */
  private behind(o: Mover, m: Mover): boolean {
    const seen = new Set([o]), list = [o];
    for (const x of list) {
      if (!x.wish) continue;
      for (const y of this.cars) {
        if (y === x || (seen.has(y) && y !== m) || !(this.touch(x.wish, y.claims) || (y !== m && this.first(y, x) && this.touch(x.wish, y.wish!)))) continue;
        if (y === m) return true;
        seen.add(y);
        list.push(y);
      }
    }
    return false;
  }
  /** Claims the road ahead, as far as it will need it. */
  private extend(m: Mover): void {
    const { path: p } = m, need = m.s + (m.speed * m.speed) / (2 * SLOWER) + 5;
    while (m.to < p.n - 1 && p.s[m.to]! < need) {
      let next = m.to + 1;
      while (next < p.n - 1 && !p.hold[next]) next++;
      const want = this.claim(m, m.to + 1, next);
      if (this.blocked(m, want)) {
        if (!m.asked) m.asked = this.now;
        m.wish = want;
        return;
      }
      m.claims.push(...want);
      m.to = next;
    }
    m.wish = null;
    m.asked = 0;
  }

  // ---------- driving ----------

  private pose(m: Mover): void {
    const { path: p } = m;
    while (m.i < p.n - 2 && p.s[m.i + 1]! <= m.s) m.i++;
    const i = m.i, j = Math.min(p.n - 1, i + 1), d = p.s[j]! - p.s[i]!, f = d > 1e-9 ? Math.max(0, Math.min(1, (m.s - p.s[i]!) / d)) : 0;
    m.u = p.u[i]! + (p.u[j]! - p.u[i]!) * f;
    m.v = p.v[i]! + (p.v[j]! - p.v[i]!) * f;
    const turn = p.a[j]! - p.a[i]!;
    m.a = p.a[i]! + (turn - 2 * Math.PI * Math.round(turn / (2 * Math.PI))) * f;
    m.k = p.k[f > 0.5 ? j : i]!;
    const zi = this.ways.height(p.k[i]!, p.u[i]!, p.v[i]!);
    m.z = zi + (this.ways.height(p.k[j]!, p.u[j]!, p.v[j]!) - zi) * f;
  }

  /** Meters until the car would touch somebody on foot. */
  private clear(m: Mover, least = 3.5): number {
    const { path: p } = m, far = least + (m.speed * m.speed) / (2 * STOP), near = this.people.filter((q) => Math.abs(q.z - m.z) < SAME && Math.hypot(q.u - m.u, q.v - m.v) < far + 6);
    if (!near.length) return Infinity;
    const here = m.i < m.close ? boxAt(m.u, m.v, m.a, m.size, 0.13, 0.16) : boxAt(m.u, m.v, m.a, m.size, 0.3, 0.3), dir = p.gear[m.i]!;
    const inside = (b: Box, q: Someone) => { const c = Math.cos(b.a), s = Math.sin(b.a), x = (q.u - b.u) * c + (q.v - b.v) * s, y = (q.v - b.v) * c - (q.u - b.u) * s; return Math.abs(x) < b.l && Math.abs(y) < b.w ? x : null; };
    // whoever stands at its side or behind it is no reason to stop
    const list = near.filter((q) => { const x = inside(here, q); return x === null || x * dir > here.l * 0.6; });
    for (let i = m.i; i < p.n && p.s[i]! - m.s < far; i++) {
      const b = i < m.close ? boxAt(p.u[i]!, p.v[i]!, p.a[i]!, m.size, 0.13, 0.16) : boxAt(p.u[i]!, p.v[i]!, p.a[i]!, m.size, 0.32, 0.5);
      if (list.some((q) => inside(b, q) !== null)) return Math.max(0, p.s[i]! - m.s - 0.7);
    }
    return Infinity;
  }

  private drive(m: Mover, dt: number): void {
    const { path: p } = m;
    if ((m.look -= dt) <= 0) {
      m.look = 2;
      if (this.over(m)) return;
      this.elsewhere(m);
    }
    if ((this.tick + m.stay.who) % (m.wish ? 5 : 2) === 0) this.extend(m);
    // changing gear: stand first
    let limit = p.s[m.to]!;
    const change = m.turned < 0 ? this.gear(p, m.i) : -1;
    if (change >= 0) limit = Math.min(limit, p.s[change]!);
    const free = this.clear(m);
    let want = Math.min(m.top[m.i]!, Math.sqrt(2 * SLOWER * Math.max(0, limit - m.s)) + (limit - m.s > 0.02 ? 0.12 : 0), Math.sqrt(2 * STOP * Math.min(1e3, free)));
    if (m.pause > 0) (m.pause -= dt), (want = 0);
    const was = m.speed;
    m.speed = Math.max(0, m.speed + Math.max(-4 * dt, Math.min(FASTER * dt, want - m.speed)));
    if (free < 0.02) m.speed = 0;
    m.braking = want < was - 0.05 || m.speed < 0.05;
    const go = Math.min(m.speed * dt, Math.max(0, limit - m.s));
    m.s += go;
    m.roll += (go * p.gear[m.i]!) / 0.33;
    const bend = Math.atan(m.size.base * p.bend[Math.min(p.n - 1, m.i + 1)]!);
    m.steer += Math.max(-1.4 * dt, Math.min(1.4 * dt, bend - m.steer));
    this.pose(m);
    while (m.claims.length > 1 && m.claims[1]!.at <= (m.way === 'in' ? Math.min(m.i, m.last) : m.i)) m.claims.shift();
    if (change >= 0 && m.s >= p.s[change]! - 0.03 && m.speed < 0.3) {
      m.speed = 0;
      m.pause = 0.7;
      m.s = p.s[change]!;
      m.i = change;
      m.turned = change;
    }
    if (m.turned >= 0 && m.i > m.turned) m.turned = -1;
    if (m.s >= p.s[p.n - 1]! - 0.02) return this.finish(m);
    if (m.speed > 0.15 || m.pause > 0) {
      if (m.speed > 0.4) (m.stuck = 0), (m.jam = false);
    } else {
      m.stuck += dt;
      m.person = free < 1;
      if (m.stuck > PATIENCE || (m.stuck > 6 && (this.tick + m.stay.who) % 20 === 0 && this.behindJam(m))) this.detour(m);
    }
  }
  /** Index where the gear changes next, or -1. */
  private gear(p: Path, i: number): number {
    const g = p.gear[i]!;
    for (let j = i; j < p.n - 1 && p.s[j]! - p.s[i]! < 12; j++) if (p.gear[j + 1] !== g) return j;
    return -1;
  }

  /** Nobody sees it any more, nor will: it is where it was going. */
  private over(m: Mover): boolean {
    if (this.sees(m.k, m.u, m.v, m.z) || this.firstSeen(m.path, m.i) >= 0 || (m.way === 'in' && this.seesBay(m.bay))) return false;
    this.finish(m, true);
    return true;
  }
  private finish(m: Mover, early = false): void {
    this.cars.splice(this.cars.indexOf(m), 1);
    if (m.home) {
      // tries again in a while
      this.put(m.stay, m.bay, this.now - 60);
      this.going.push(m.stay);
      this.news.push({ kind: 'back', stay: m.stay, bay: m.bay });
      return;
    }
    if (m.way === 'in') this.put(m.stay, m.bay, this.now);
    this.version++;
    this.news.push({ kind: early ? 'settled' : m.way === 'in' ? 'parked' : 'gone', stay: m.stay, bay: m.bay });
  }

  // ---------- when it goes no further ----------

  /** Blocked for twenty seconds: around whoever stands there, another way, or back. */
  private detour(m: Mover): void {
    this.onStuck?.(m);
    m.stuck = PATIENCE - 4;
    if (m.person && this.around(m)) return void this.count(m);
    const { path: p } = m, here = p.aisle[m.i]!;
    if (m.way === 'in' && m.i > m.last && m.last >= 0) {
      // somebody stands in the bay or in front of it: back out, and another one
      if (!m.person) return;
      const back = reversed(p, m.last, m.i), from = p.aisle[m.last]!;
      if (from < 0 ? this.atGate(m, back) : this.replace(m, back, from, m.bay) || this.replace(m, back, from, m.bay, undefined, -1, NONE)) this.count(m);
      return;
    }
    if (m.way === 'out' && p.gear[m.i]! < 0 && p.part[m.i] === PART.bay && p.part[0] === PART.bay) {
      if (m.person && this.pullIn(m)) this.count(m);
      return;
    }
    let next = m.i;
    while (next < p.n - 1 && (p.aisle[next]! < 0 || p.aisle[next] === here)) next++;
    const ahead = p.aisle[next]! === here ? -1 : p.aisle[next]!;
    if (m.person || this.behindJam(m)) {
      m.jam = true;
      if (here >= 0) {
        // another aisle after this one, a bay on this side of them, or back to where one can still choose
        const free = (q: Path) => this.open(m, q);
        if (ahead >= 0 && this.shutting(ahead, () => this.replace(m, null, here, null, free))) return void this.count(m);
        if (m.way === 'in' && this.replace(m, null, here, null, free, here)) return void this.count(m);
        this.shut.set(here, this.now + SHUT);
        this.jams.set(here, this.now + SHUT);
        if (this.backUp(m, here)) this.count(m);
        return;
      }
    } else {
      // the one in front may still find a way
      const first = this.cars.find((o) => o !== m && this.touch(m.wish ?? [], o.claims));
      if (first && first.stuck < PATIENCE - 6 && first.speed > 0.1) return;
    }
    if (ahead < 0) return;
    if (here >= 0) {
      this.shut.set(ahead, this.now + SHUT);
      if (this.replace(m, null, here)) this.count(m);
      return;
    }
    // back to where one could still choose
    for (let r = m.i; r >= 0; r--) if (p.hold[r] && p.aisle[r]! >= 0 && p.aisle[r] !== ahead && p.gear[r] === p.gear[m.i]) {
      this.shut.set(ahead, this.now + SHUT);
      if (this.replace(m, reversed(p, r, m.i), p.aisle[r]!)) this.count(m);
      return;
    }
  }
  /** Does it wait for one that has to back out because of somebody on foot? */
  private behindJam(m: Mover): boolean {
    return !!m.wish && this.cars.some((o) => o !== m && o.jam && this.touch(m.wish!, o.claims));
  }
  /** Tries something with an aisle shut; it stays shut if that worked. */
  private shutting(aisle: number, go: () => boolean): boolean {
    const was = this.shut.get(aisle);
    this.shut.set(aisle, this.now + SHUT);
    if (go()) return true;
    if (was === undefined) this.shut.delete(aisle);
    else this.shut.set(aisle, was);
    return false;
  }
  /** Is nobody on foot, and no car that has to back out, on the first part of a way? */
  private open(m: Mover, q: Path): boolean {
    const jam = this.cars.flatMap((o) => (o !== m && o.jam ? o.claims : []));
    for (let i = 0; i < q.n && q.s[i]! < 45; i += 2) {
      const box = boxAt(q.u[i]!, q.v[i]!, q.a[i]!, m.size, 0.32, 0.5), z = this.ways.height(q.k[i]!, q.u[i]!, q.v[i]!);
      if (this.people.some((x) => Math.abs(x.z - z) < SAME && Math.hypot(x.u - box.u, x.v - box.v) < 4 && meet(box, { u: x.u, v: x.v, l: 0.02, w: 0.02, a: 0 }))) return false;
      if (jam.length && this.touch([{ box, z, at: i }], jam)) return false;
    }
    return true;
  }
  /** Backward out of an aisle, onto the end of one that leads there, and another way from there on. */
  private backUp(m: Mover, here: number): boolean {
    const { path: p } = m, head = this.ways.aisles[here]!.dir > 0 ? 0 : Math.PI;
    let r = m.i;
    const straight = (i: number) => p.aisle[i] === here && !p.bend[i] && Math.abs(Math.sin(p.a[i]! - head)) < 0.02;
    while (r > 0 && !straight(r) && p.gear[r - 1] === p.gear[m.i]) r--;
    if (!straight(r) || p.gear[m.i] !== 1) return false;
    for (const w of this.ways.before(here, r === m.i ? m.u : p.u[r]!, p.v[r]!, m.size)) {
      const back = reversed(w.path), all = r < m.i ? joined([reversed(p, r, m.i), back]) : back;
      // a bay or street that needs none of the shut aisles, or at least none with somebody standing in it
      if (this.clearBack(m, all) && (this.replace(m, all, w.aisle) || this.replace(m, all, w.aisle, null, undefined, -1, this.closed(true)))) return true;
    }
    return false;
  }
  /**
   * May it drive all of this backward? Claimed as a whole: whoever came up behind it halfway would wait for it and it for them.
   * Until then it stays where it is, and goes on if the way ahead is free first.
   */
  private clearBack(m: Mover, back: Path): boolean {
    const want = this.claim({ ...m, path: back }, 0, back.n - 1);
    return !this.cars.some((o) => o !== m && this.touch(want, o.claims));
  }
  /** Back to where it waited in front of the gate, and another bay from there. */
  private atGate(m: Mover, back: Path): boolean {
    const { ways } = this, street = this.streets[m.street]!, u = back.u[back.n - 1]!, v = back.v[back.n - 1]!;
    let on: Path | null = null, tries = 0;
    const bay = this.another(m.stay, m.size, false, (b) => {
      if (b === m.bay || tries++ > 40) return false;
      const p = ways.wayIn(street, b, m.size, m.stay.lean, this.closed());
      if (!p) return false;
      for (let i = 0; i < p.n; i++) if (Math.hypot(p.u[i]! - u, p.v[i]! - v) < 0.05) return this.open(m, (on = cut(p, i)));
      return false;
    });
    if (!bay || !on) return false;
    const path = joined([back, on]);
    Object.assign(m, { path, last: lastHold(path), top: tops(path), s: 0, i: 0, speed: 0, to: back.n - 1, bay, turned: -1, wish: null, asked: 0, close: 0 });
    m.claims = this.claim(m, 0, back.n - 1);
    this.pose(m);
    return true;
  }
  /** Into its bay again, because somebody stands behind it. */
  private pullIn(m: Mover): boolean {
    const back = reversed(m.path, 0, m.i);
    back.gear.fill(1);
    if (this.touch(this.claim({ ...m, path: back }, 0, back.n - 1), this.cars.flatMap((o) => (o === m ? [] : o.claims)))) return false;
    Object.assign(m, { path: back, last: -1, top: tops(back), s: 0, i: 0, speed: 0, to: back.n - 1, turned: -1, wish: null, asked: 0, stuck: 0, pause: 0.7, way: 'in', home: true });
    m.claims = this.claim(m, 0, back.n - 1);
    this.pose(m);
    return true;
  }
  /** Before it turns into an aisle that nobody gets through at the moment: another way, while driving. */
  private elsewhere(m: Mover): void {
    if (!this.jams.size || m.home) return;
    const { path: p } = m, here = p.aisle[m.i]!, head = here < 0 ? 0 : this.ways.aisles[here]!.dir > 0 ? 0 : Math.PI;
    if (here < 0 || p.gear[m.i] !== 1 || Math.abs(Math.sin(m.a - head)) > 0.02 || p.aisle[m.to] !== here) return;
    for (let i = m.i; i < p.n; i++) if (p.aisle[i]! >= 0 && p.aisle[i] !== here) {
      if (this.closed(true).has(p.aisle[i]!) && (this.replace(m, null, here) || this.replace(m, null, here, null, undefined, -1, this.closed(true)))) this.count(m);
      return;
    }
  }
  private count(m: Mover): void {
    m.detours++;
    this.detours++;
  }
  /** Another way from here on, or from the end of `back`. Another bay if the old one cannot be reached. */
  private replace(m: Mover, back: Path | null, aisle: number, not: Bay | null = null, free: (q: Path) => boolean = () => true, only = -1, shut = this.closed()): boolean {
    const { ways } = this;
    const at = back ? { u: back.u[back.n - 1]!, v: back.v[back.n - 1]! } : { u: m.u, v: m.v };
    let on: Path | null = null, { bay, street } = m;
    if (m.way === 'out') {
      for (const i of [m.street, ...this.streets.map((_, i) => i)]) if (this.streets[i]!.way === 'out' && (on = ways.wayOn(aisle, at.u, at.v, { street: this.streets[i]!, size: m.size }, shut)) && free(on)) {
        street = i;
        break;
      } else on = null;
    } else {
      if (not !== bay && (only < 0 || bay.aisle === only)) on = ways.wayOn(aisle, at.u, at.v, { bay, size: m.size, lean: m.stay.lean }, shut);
      if (!on || !free(on)) {
        let tries = 0;
        on = null;
        const b = this.another(m.stay, m.size, false, (q) => q !== not && (only < 0 || q.aisle === only) && tries++ < 40 && !!(on = ways.wayOn(aisle, at.u, at.v, { bay: q, size: m.size, lean: m.stay.lean }, shut)) && free(on));
        if (!b) return false;
        bay = b;
        on = ways.wayOn(aisle, at.u, at.v, { bay, size: m.size, lean: m.stay.lean }, shut);
      }
    }
    if (!on) return false;
    const path = back ? joined([back, on]) : on, old = { ...m };
    const far = back ? back.n - 1 : 0;
    if (back && !this.clearBack(m, back)) return false;
    Object.assign(m, { path, last: lastHold(path), top: tops(path), s: 0, i: 0, speed: back ? 0 : m.speed, to: far, bay, street, turned: -1, wish: null, asked: 0, close: 0 });
    // keeps what it stands on; the rest is claimed again
    m.claims = this.claim(m, 0, far);
    if (Math.hypot(path.u[0]! - old.u, path.v[0]! - old.v) > 0.45) {
      Object.assign(m, old);
      return false;
    }
    this.pose(m);
    return true;
  }
  /** A bow around whoever stands in the way, on the side where there is room; first back a little to be able to turn. */
  private around(m: Mover): boolean {
    const { path: p } = m;
    if (p.gear[m.i] !== 1 || p.part[m.i] === PART.bay) return false;
    let at = -1, who: Someone | null = null;
    for (let i = m.i; i < p.n && p.s[i]! - m.s < 7 && !who; i++) {
      const b = boxAt(p.u[i]!, p.v[i]!, p.a[i]!, m.size, 0.35, 0.6);
      for (const q of this.people) if (Math.abs(q.z - m.z) < SAME && meet(b, { u: q.u, v: q.v, l: 0.05, w: 0.05, a: 0 })) (who = q), (at = i);
    }
    if (!who) return false;
    const c = Math.cos(p.a[at]!), s = Math.sin(p.a[at]!), ahead = (who.u - p.u[at]!) * c + (who.v - p.v[at]!) * s, side = (who.v - p.v[at]!) * c - (who.u - p.u[at]!) * s;
    // the rear axle where the nose is beside them, and where the tail is past
    const near = p.s[at]! + ahead - m.size.length * 0.8, far = p.s[at]! + ahead + 1.2, end = far + 7;
    let i0 = m.i;
    while (i0 > 0 && near - p.s[i0]! < 7 && p.gear[i0 - 1] === 1 && p.part[i0 - 1] !== PART.bay) i0--;
    const others = this.cars.flatMap((x) => (x === m ? [] : x.claims));
    let back: Claim[] = [];
    for (; ; i0 = Math.min(m.i, i0 + 2)) {
      back = this.claim(m, i0, m.i);
      if (!this.touch(back, others) && !this.people.some((q) => Math.abs(q.z - m.z) < SAME && back.some((b) => b.at < m.i - 1 && meet(b.box, { u: q.u, v: q.v, l: 0.4, w: 0.4, a: 0 })))) break;
      if (i0 >= m.i) return false;
    }
    const begin = p.s[i0]!, solid = this.beside(m);
    if (near - begin < 3.5) return false;
    const soft = (x: number) => { const y = Math.max(0, Math.min(1, x)); return y * y * (3 - 2 * y); };
    // with room to spare, or else very slowly and close
    for (const gap of [0.62, 0.48, 0.38]) for (const sign of side > 0 ? [-1, 1] : [1, -1]) {
      const o = side + sign * (m.size.width / 2 + gap), tight = gap < 0.6;
      const on: Path = cut(p, i0), shift = new Float64Array(on.n);
      let ok = Math.abs(o) < 2.6, stop = 0;
      for (let i = 0; i < on.n && ok; i++) {
        const x = p.s[i0 + i]!;
        if (x >= end) break;
        stop = i;
        if (on.part[i] === PART.bay) ok = false;
        shift[i] = o * (x < near ? soft((x - begin) / (near - begin)) : 1 - soft((x - far) / (end - far)));
        on.u[i] = p.u[i0 + i]! - Math.sin(p.a[i0 + i]!) * shift[i]!;
        on.v[i] = p.v[i0 + i]! + Math.cos(p.a[i0 + i]!) * shift[i]!;
        on.hold[i] = 0;
      }
      if (!ok || stop >= on.n - 2) continue;
      for (let i = 1; i <= stop; i++) {
        const turn = Math.atan2(shift[i + 1]! - shift[i - 1]!, p.s[i0 + i + 1]! - p.s[i0 + i - 1]!);
        on.a[i] = p.a[i0 + i]! + turn;
        on.bend[i] = (on.a[i]! - on.a[i - 1]!) / Math.max(0.1, p.s[i0 + i]! - p.s[i0 + i - 1]!);
      }
      for (let i = 1; i < on.n; i++) on.s[i] = on.s[i - 1]! + Math.hypot(on.u[i]! - on.u[i - 1]!, on.v[i]! - on.v[i - 1]!);
      for (let i = 0; i <= stop && ok; i++) {
        const b = boxAt(on.u[i]!, on.v[i]!, on.a[i]!, m.size, tight ? 0.03 : 0.06, 0.04), wide = boxAt(on.u[i]!, on.v[i]!, on.a[i]!, m.size, tight ? 0.17 : 0.36, tight ? 0.2 : 0.3);
        if (solid.some((q) => meet(b, q)) || this.people.some((q) => Math.abs(q.z - m.z) < SAME && meet(wide, { u: q.u, v: q.v, l: 0.02, w: 0.02, a: 0 }))) ok = false;
      }
      if (!ok) continue;
      const path = i0 < m.i ? joined([reversed(p, i0, m.i), on]) : on, far0 = i0 < m.i ? m.i - i0 : 0;
      const top = tops(path);
      for (let i = 0; i <= far0 + stop && i < path.n; i++) top[i] = Math.min(top[i]!, tight ? 0.7 : 1.3);
      Object.assign(m, { path, last: lastHold(path), top, s: 0, i: 0, to: far0, turned: -1, wish: null, asked: 0, speed: 0, stuck: 0, pause: 0.5, close: tight ? far0 + stop : 0 });
      this.pose(m);
      m.claims = this.claim(m, 0, far0);
      return true;
    }
    return false;
  }
  /** Everything that stands near a car: parked ones, columns, walls. */
  private beside(m: Mover): Box[] {
    const out: Box[] = m.k >= 0 ? [...this.ways.solid[m.k]!] : [];
    for (const q of this.parked.values()) if (Math.abs(q.u - m.u) < 22 && Math.abs(q.v - m.v) < 22 && Math.abs(this.ways.height(q.bay.level, q.u, q.v) - m.z) < SAME) out.push(boxAt(q.u, q.v, q.a, sizeOf(q.stay.type)));
    return out;
  }
}

const NONE: ReadonlySet<number> = new Set();
function lastHold(p: Path): number {
  for (let i = p.n - 1; i >= 0; i--) if (p.hold[i]) return i;
  return -1;
}

/** Fastest at each pose: by place, slower in turns, and early enough before what comes next. */
function tops(p: Path): Float32Array {
  const out = new Float32Array(p.n), names = ['street', 'gate', 'aisle', 'deck', 'bay'] as const;
  for (let i = p.n - 1; i >= 0; i--) {
    let v: number = p.gear[i]! < 0 ? (p.part[i] === PART.bay ? SPEED.back : SPEED.far) : SPEED[names[p.part[i]!]!];
    if (p.bend[i]) v = Math.min(v, Math.sqrt(1.5 / Math.abs(p.bend[i]!)));
    if (i === p.n - 1 && p.part[i] === PART.bay) v = 0.25;
    out[i] = i < p.n - 1 ? Math.min(v, Math.sqrt(out[i + 1]! ** 2 + 2 * SLOWER * (p.s[i + 1]! - p.s[i]!))) : v;
  }
  return out;
}

/** The rest of a path. */
function cut(p: Path, from: number): Path {
  const s = p.s.slice(from);
  for (let i = s.length - 1; i >= 0; i--) s[i]! -= s[0]!;
  return { n: p.n - from, s, u: p.u.slice(from), v: p.v.slice(from), a: p.a.slice(from), k: p.k.slice(from), part: p.part.slice(from), gear: p.gear.slice(from), hold: p.hold.slice(from), bend: p.bend.slice(from), aisle: p.aisle.slice(from) };
}

/** Which way it blinks: before it turns into a bay and out of a street, and while it backs out. -1 right, 1 left. */
export function blinks(m: Mover): -1 | 0 | 1 {
  const { path: p } = m;
  for (let i = m.i; i < p.n && p.s[i]! - m.s < 16; i++) if (Math.abs(p.bend[i]!) > 0.08) return p.bend[i]! > 0 ? 1 : -1;
  return 0;
}
