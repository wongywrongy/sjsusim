/**
 * Whoever has just parked in the garage, or is on the way back to their car: out of the car, lock it, along the row to the
 * stairs, and the other way round. The cars are the garage's (src/garage/traffic); this only watches what happens there and
 * keeps a car waiting until its driver is in it. Like the troupe (troupe.ts) they are visits, written while they are played,
 * so life.ts moves them. Plain data, never reads the camera.
 *
 * Some of them are late, some have forgotten where the car is, some have lunch in it (plan.ts, `habit`). And an officer walks the
 * rows of the deck the player is on and leaves tickets behind the wipers.
 *
 * Decks lie over each other, so [u, v] of a visit also says which one: u is x plus DECK for each level.
 */
import { Frame } from '../../interiors/frame';
import { toGrid, toWorld } from '../../garage/files';
import { beside as behindDoor } from '../../garage/traffic/door';
import { type Running, link } from '../../garage/traffic/link';
import { type Stay, leanIn } from '../../garage/traffic/plan';
import type { Bay } from '../../garage/traffic/ways';
import { sizeOf } from '../../garage/traffic/ways';
import type { Dressed } from '../clothes';
import { between, chance, word } from './chance';
import type { Life, Trails } from './life';
import { type Act, EASE, type Left, type Play, type Stage, type Visit } from './scene';
import type { Mix } from './zones';

/** Room for them in the picture. */
export const DRIVERS = 14;
const DECK = 10000;
/** Beside the middle of an aisle one walks on the side of one's own car, clear of those that drive. */
const SIDE = 1.85;
/** Along the ends of the rows, on the decks at both ends. */
const ENDS = 45.4, FAR_ENDS = 54;
const K = { pace: word('driver pace'), out: word('driver out'), sit: word('driver sit'), lost: word('driver lost'), round: word('garage officer') };
/** Seconds before they drive off that somebody comes back to the car: to have lunch in it, for a long call, or to leave. */
const EARLY = { lunch: 1500, phone: 540, usual: 75 } as const;
/** An officer: seconds between two rounds, cars a round, seconds at a car. */
const ROUND = { wait: [70, 200], cars: 5, writes: [7, 12] } as const;
const OFFICER = 3e6, TICKETS = 40;

class Decks extends Frame {
  override point(u: number, v: number): [number, number] {
    return [u - DECK * Math.round(u / DECK), -v];
  }
}
interface Driver { visit: Visit; stay: Stay; way: 'off' | 'back' | 'wrong'; at: number; /** When the car blinks, and when a line is due. */ locks: number; /** When the door opens, and for how long. */ opens: number; hold: number; says: { kind: string; at: number } | null }
interface Officer { visit: Visit; tickets: { at: number; stay: Stay }[] }

export class Drivers implements Play {
  readonly visits: Visit[] = [];
  readonly left: Left[] = [];
  readonly live = true;
  readonly stage: Stage;
  /** Floors for life.ts: the deck nearest to where somebody is. */
  readonly trails: Trails;
  private readonly list: Driver[] = [];
  private life: Life | null = null;
  private n = 0;
  private last = Number.NaN;
  private soon = 0;
  private from: Running | null = null;
  /** When everybody comes back to their car, by time. */
  private returns: { at: number; stay: Stay }[] = [];
  /** In the car for a while before they get out. */
  private sitting: { at: number; stay: Stay; bay: Bay }[] = [];
  private officer: Officer | null = null;
  private round = 0;
  private readonly papers = new Map<string, Left>();

  constructor(private readonly deal: (people: Dressed[]) => void, private readonly typeOf: (who: number) => string, private readonly groundAt: (x: number, z: number) => number, private readonly seed: number) {
    const floorAt = (x: number, z: number, y: number): number => {
      const run = link.traffic;
      if (!run) return this.groundAt(x, z);
      const [u, v] = toGrid(run.data, x, 0, z);
      let best = this.groundAt(x, z);
      for (let k = 0; k < run.data.levels.length; k++) {
        const h = run.data.anchor[1] + run.ways.height(k, u, v);
        if (k === 0 || Math.abs(h - y) < Math.abs(best - y)) best = h;
      }
      return best;
    };
    this.trails = { path: () => null, floorAt };
    this.stage = {
      frame: new Decks(0, 0, 0), center: null, indoors: false, lobby: 0, zoneAt: () => 0,
      level: (u, v) => {
        const run = link.traffic, k = Math.round(u / DECK), [x, z] = [u - DECK * k, -v];
        if (!run) return this.groundAt(x, z);
        const [gu, gv] = toGrid(run.data, x, 0, z);
        return run.data.anchor[1] + run.ways.height(k, gu, gv);
      },
      floorAt,
      way: (a) => a.path ?? [a.u0 - DECK * Math.round(a.u0 / DECK), -a.v0, a.u - DECK * Math.round(a.u / DECK), -a.v],
    };
  }
  join(life: Life): void {
    this.life = life;
  }

  /** From the driver's door to the stairs: corners in the garage's grid, and which way one faces at the car. */
  private way(run: Running, stay: Stay, bay: Bay): { points: [number, number][]; faces: number } {
    const p = run.ways.parked(bay, sizeOf(stay.type), leanIn(stay, bay)), size = sizeOf(stay.type), [c, s] = [Math.cos(p.a), Math.sin(p.a)];
    const beside = size.width / 2 + 0.3, tail = (size.base - size.length) / 2 - 0.35;
    const at = (along: number, left: number): [number, number] => [p.u + c * along - s * left, p.v + s * along + c * left];
    const north = bay.v > 0 ? 1 : -1, stairs = run.data.towers.map((t) => [(t[0] + t[1]) / 2, t[2] > 0 ? t[2] - 0.4 : t[3] + 0.4] as [number, number]).filter((t) => t[1] * north > 0);
    const points = [at(size.base / 2 + behindDoor(stay.type), beside), at(tail, beside)];
    const end = bay.end || (Math.abs(bay.u) > 4 ? Math.sign(bay.u) : 1);
    const door = stairs.find((t) => t[0] * end > 0) ?? stairs[0]!;
    if (bay.end) points.push([end * FAR_ENDS, points[1]![1]], [end * FAR_ENDS, north * 41.5]);
    else {
      const lane = run.ways.aisles[bay.aisle]!.v, v = lane + Math.sign(bay.v - lane) * SIDE;
      // back out of the row as far as the line beside the aisle
      points.push([points[1]![0] - c * Math.abs((points[1]![1] - v) / (s || 1)), v], [end * ENDS, v], [end * ENDS, north * 41.5]);
    }
    points.push([door[0], door[1]]);
    return { points, faces: p.a };
  }

  /** `wrong`: a deck where the car is not. They look, press the key, and go back down the stairs. */
  private enter(run: Running, stay: Stay, bay: Bay, way: Driver['way']): void {
    const now = this.life!.now, { points, faces } = this.way(run, stay, bay), k = bay.level, late = stay.habit === 'late';
    const order = way === 'off' ? points : [...points].reverse();
    // as far as the row
    if (way === 'wrong') order.length -= 2;
    const list = order.map(([u, v]) => toWorld(run.data, u, v));
    const u = (x: number) => x + DECK * k;
    /** Degrees counter-clockwise from east. */
    const [ex, ez] = toWorld(run.data, 0, 0), [fx, fz] = toWorld(run.data, Math.cos(faces), Math.sin(faces));
    const yaw = (Math.atan2(-(fz - ez), fx - ex) * 180) / Math.PI;
    const pace = late ? 3.1 : this.pace(stay);
    const visit = this.visit(stay.who, this.typeOf(stay.who), pace);
    let t = now;
    const a = list[0]!, b = list[list.length - 1]!;
    const stand = (at: [number, number], long: number, moves: Mix, turn: number): void => {
      visit.acts.push({ t0: t, t1: t + long, how: 'stay', u: u(at[0]), v: -at[1], u0: u(at[0]), v0: -at[1], yaw: turn, lift: 0, thing: null, moves });
      t += long;
    };
    const walk = (way: [number, number][], end: Partial<Act> = {}): void => {
      const [p, q, o] = [way[0]!, way[way.length - 1]!, way[way.length - 2]!];
      const far = way.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - way[i - 1]![0], p[1] - way[i - 1]![1]) : 0), 0);
      visit.acts.push({
        t0: t, t1: t + far / pace + EASE, how: 'walk', u: u(q[0]), v: -q[1], u0: u(p[0]), v0: -p[1], yaw: (Math.atan2(-(q[1] - o[1]), q[0] - o[0]) * 180) / Math.PI, lift: 0, thing: null, path: way.flat(), ...(late ? { gait: 'run' } : {}), ...end,
      });
      t += far / pace + EASE;
    };
    const gone: Partial<Act> = { to: { place: -1, door: '' } };
    let locks = Infinity, opens = Infinity, hold = 0.7, says: Driver['says'] = null;
    if (way === 'off') {
      t += late ? 1.2 : between([2.5, 7], chance(this.seed, stay.who, K.out));
      run.inside.set(stay.id, { until: run.sim.now + t - now, phone: 0 });
      opens = t - 0.9;
      stand(a, late ? 0.6 : 1.9, { stand: 1 }, yaw);
      hold = late ? 0.7 : 1.3;
      locks = late ? t + 1.6 : t + 0.6;
      if (late) says = { kind: 'late', at: t + 0.4 };
      else stand(a, 1.7, { keys: 1 }, yaw - 90);
      walk(list, gone);
    } else if (way === 'wrong') {
      walk(list);
      says = { kind: 'wrong_floor', at: t + 3 };
      stand(b, 4.5, { keys: 1 }, yaw);
      stand(b, 3, { shrug: 1 }, yaw + 120);
      walk([...list].reverse(), gone);
    } else {
      // somewhere else in the row first
      const wrong = stay.habit === 'lost' && !bay.end ? this.elsewhere(run, stay, bay, order) : null;
      if (wrong) {
        const at = wrong.map(([u, v]) => toWorld(run.data, u, v)), n = at.length - 1;
        walk(at);
        says = { kind: 'lost_car', at: t + 1.5 };
        locks = t + 3.4;
        stand(at[n]!, 4.8, { keys: 1 }, yaw);
        stand(at[n]!, 1.6, { look_up: 1 }, yaw + 90);
        walk([at[n]!, ...list.slice(-3)], gone);
      } else walk(list, gone);
      if (locks === Infinity) locks = t - 5;
      opens = t - 0.6;
    }
    this.visits.push(visit);
    this.list.push({ visit, stay, way, at: t, locks, opens, hold, says });
  }
  private visit(who: number, type: string, pace: number, wear: Visit['wear'] = null): Visit {
    const now = this.life!.now;
    const visit: Visit = { id: 4e6 + this.n++, who, zone: 'garage', role: 'guest', type, party: 4e6 + this.n, nth: 0, of: 1, pace, lean: 0, wear, dress: 0, end: 'done', acts: [], among: [{ key: 'garage', from: now, to: now + 240 }] };
    this.deal([visit]);
    return visit;
  }
  private pace(stay: Stay): number {
    return between([1.25, 1.65], chance(this.seed, stay.who, K.pace));
  }
  /** From the stairs to a place in the row a few cars before or behind their own. */
  private elsewhere(run: Running, stay: Stay, bay: Bay, order: [number, number][]): [number, number][] | null {
    const row = order[order.length - 3]!, end = order[order.length - 4]!, off = between([8, 17], chance(this.seed, stay.who, K.lost));
    for (const u of chance(this.seed, stay.who, K.lost + 1) < 0.5 ? [bay.u + off, bay.u - off] : [bay.u - off, bay.u + off]) if (Math.abs(u) < 40) return [...order.slice(0, -4), end, [u, row[1]]];
    return null;
  }

  /** Seconds from the stairs to a car. */
  private long(run: Running, stay: Stay, bay: Bay): number {
    const { points } = this.way(run, stay, bay);
    return points.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - points[i - 1]![0], p[1] - points[i - 1]![1]) : 0), 0) / (stay.habit === 'late' ? 3.1 : this.pace(stay)) + EASE + (stay.habit === 'lost' ? 22 : 0);
  }

  step(dt: number): void {
    const run = link.traffic, { life } = this;
    if (!life || !Number.isFinite(life.now)) return;
    const { now } = life, jumped = run !== this.from || (Number.isFinite(this.last) && Math.abs(now - this.last - dt) > 2);
    this.last = now;
    if (jumped) {
      this.from = run;
      if (run) for (const d of this.list) run.sim.held.delete(d.stay.id);
      this.list.length = this.sitting.length = this.left.length = 0;
      this.papers.clear();
      this.officer = null;
      this.round = now + 25;
      if (this.visits.length) (this.visits.length = 0), life.seat(now);
      this.soon = 0;
      this.returns = [];
      if (run) {
        const t = run.sim.now;
        for (const stay of run.sim.plan.leaving) if (stay.to > t && stay.to < Infinity) this.returns.push({ at: stay.to - (stay.habit === 'lunch' ? EARLY.lunch : stay.habit === 'phone' ? EARLY.phone : EARLY.usual), stay });
        this.returns.sort((a, b) => a.at - b.at || a.stay.who - b.stay.who);
        // whoever has come back already sits there
        for (; this.returns[this.soon] && this.returns[this.soon]!.at < t; this.soon++) this.sit(run, this.returns[this.soon]!.stay);
      }
    }
    if (!run) return;
    const { sim } = run;
    if (sim.steps !== this.steps) {
      this.steps = sim.steps;
      for (const n of sim.news) {
        if (n.kind === 'left' || n.kind === 'settled' || n.kind === 'gone') this.unpaper(n.stay.id);
        if (n.kind !== 'parked') continue;
        const long = n.stay.habit === 'phone' ? 50 + 130 * chance(this.seed, n.stay.who, K.sit) : 0;
        if (long) {
          this.sitting.push({ at: now + long, stay: n.stay, bay: n.bay });
          run.inside.set(n.stay.id, { until: sim.now + long + 10, phone: 1 });
        } else if (this.list.length < DRIVERS - 1) this.enter(run, n.stay, n.bay, 'off');
      }
      for (let i = this.sitting.length - 1; i >= 0; i--) {
        const s = this.sitting[i]!;
        if (now < s.at) continue;
        this.sitting.splice(i, 1);
        if (this.list.length < DRIVERS - 1 && sim.bayAt(s.stay.id) === s.bay && sim.seesBay(s.bay)) this.enter(run, s.stay, s.bay, 'off');
        else run.inside.delete(s.stay.id);
      }
      // those whose time has nearly come
      while (this.soon < this.returns.length && this.returns[this.soon]!.at < sim.now) {
        const { stay: s } = this.returns[this.soon++]!, bay = sim.bayAt(s.id);
        if (!bay || this.list.some((d) => d.stay === s)) continue;
        const seen = sim.seesBay(bay);
        if (!seen && s.habit === 'lost') this.astray(run, s, bay);
        if (!seen || this.list.length >= DRIVERS - 1 || this.long(run, s, bay) > 140) {
          this.sit(run, s);
          continue;
        }
        sim.held.add(s.id);
        this.enter(run, s, bay, 'back');
      }
      if (this.tick++ % 10 === 0) this.walks(run);
    }
    for (let i = this.list.length - 1; i >= 0; i--) {
      const d = this.list[i]!, end = d.visit.acts[d.visit.acts.length - 1]!.t1, late = end - d.at;
      // whoever was interrupted on the way is late (life.ts)
      if (now >= d.locks + late) (d.locks = Infinity), run.flash(d.stay.id);
      if (now >= d.opens + late) (d.opens = Infinity), run.door(d.stay.id, d.hold);
      const actor = d.says || d.way === 'back' ? life.people.find((a) => a.visit === d.visit) : undefined;
      if (d.says && now >= d.says.at + late) {
        if (actor) run.says(d.says.kind, actor);
        d.says = null;
      }
      if (d.way === 'back' && actor) {
        const [u, v, z] = toGrid(run.data, actor.x, actor.y, actor.z);
        sim.heels.set(d.stay.id, { u, v, z });
      }
      if (now < end + (d.way === 'back' ? 1.5 : 0)) continue;
      if (d.way === 'back') this.sit(run, d.stay);
      this.list.splice(i, 1);
    }
    this.tours(run);
    if (!this.list.length && !this.officer && this.visits.length && !life.people.length) (this.visits.length = 0), life.seat(now);
  }
  /** In the car until it leaves. */
  private sit(run: Running, s: Stay): void {
    run.sim.held.delete(s.id);
    run.sim.heels.delete(s.id);
    run.inside.set(s.id, { until: s.to + 900, phone: s.habit === 'phone' || (s.habit === 'lunch' && s.who % 2) ? 1 : 0 });
  }
  /** On the wrong floor, where the player is: there is a bay just like theirs. */
  private astray(run: Running, s: Stay, bay: Bay): void {
    if (this.list.length >= DRIVERS - 1 || bay.end) return;
    const twin = run.ways.bays.find((b) => b.level !== bay.level && !b.end && Math.abs(b.u - bay.u) < 1.5 && Math.abs(b.v - bay.v) < 1.5 && run.sim.seesBay(b));
    if (twin) this.enter(run, s, twin, 'wrong');
  }

  // ---------- the officer ----------

  private unpaper(stay: string): void {
    const l = this.papers.get(stay);
    if (!l) return;
    this.papers.delete(stay);
    this.left.splice(this.left.indexOf(l), 1);
  }
  /** Somebody in a yellow vest comes up the stairs and goes along a row of the deck the player is on. */
  private walks(run: Running): void {
    const now = this.life!.now, { sim } = run, k = sim.deck();
    if (this.officer || k < 0 || now < this.round || this.list.length >= DRIVERS - 1) return;
    this.round = now + between(ROUND.wait, chance(this.seed, this.n, K.round));
    const rows = run.ways.aisles.flatMap((a, i) => (a.level === k ? [i] : [])).flatMap((aisle) => [1, -1].map((side) => ({ aisle, side })));
    const first = Math.floor(chance(this.seed, this.n, K.round + 1) * rows.length);
    for (let n = 0; n < rows.length; n++) {
      const { aisle, side } = rows[(first + n) % rows.length]!, lane = run.ways.aisles[aisle]!.v;
      const row = [...sim.parked.values()].filter((p) => p.bay.aisle === aisle && Math.sign(p.bay.v - lane) === side && !this.papers.has(p.stay.id) && !run.inside.has(p.stay.id) && !sim.held.has(p.stay.id) && p.stay.to > sim.now + 420);
      // across the line first, then whose permit has run out
      const bad = row.filter((p) => p.stay.over !== undefined && p.bay.at === p.stay.bay), rest = row.filter((p) => !bad.includes(p) && chance(this.seed, p.stay.who, K.round + 2) < 0.22);
      const list = [...bad, ...rest].slice(0, ROUND.cars);
      if (list.length < 3) continue;
      this.send(run, list.map((p) => ({ stay: p.stay, bay: p.bay })), k);
      return;
    }
  }
  private send(run: Running, list: { stay: Stay; bay: Bay }[], k: number): void {
    const now = this.life!.now, pace = 1.25, visit = this.visit(OFFICER + (this.n % 3), 'officer', pace, { top: 'c9d63a', plain: 'c9d63a' });
    const end = Math.sign(list.reduce((n, c) => n + c.bay.u, 0)) || 1;
    list.sort((a, b) => (b.bay.u - a.bay.u) * end);
    const u = (x: number) => x + DECK * k, tickets: Officer['tickets'] = [];
    let t = now, from: [number, number][] = [];
    const walk = (grid: [number, number][], last: Partial<Act> = {}): void => {
      const way = grid.map(([a, b]) => toWorld(run.data, a, b)), [p, q, o] = [way[0]!, way[way.length - 1]!, way[way.length - 2]!];
      const long = way.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - way[i - 1]![0], p[1] - way[i - 1]![1]) : 0), 0) / pace + EASE;
      visit.acts.push({ t0: t, t1: t + long, how: 'walk', u: u(q[0]), v: -q[1], u0: u(p[0]), v0: -p[1], yaw: (Math.atan2(-(q[1] - o[1]), q[0] - o[0]) * 180) / Math.PI, lift: 0, thing: null, has: 'sash', path: way.flat(), ...last });
      t += long;
    };
    list.forEach(({ stay, bay }, i) => {
      const { points } = this.way(run, stay, bay), [door, tail, lane] = [points[0]!, points[1]!, points[2]!];
      // from the stairs, or along the row from the car before
      walk(i ? [...from, lane, tail, door] : [...points].reverse());
      from = [door, tail, lane];
      const p = run.ways.parked(bay, sizeOf(stay.type), leanIn(stay, bay)), base = sizeOf(stay.type).base, [mx, mz] = toWorld(run.data, p.u + Math.cos(p.a) * base, p.v + Math.sin(p.a) * base), [x, z] = toWorld(run.data, ...door);
      const long = between(ROUND.writes, chance(this.seed, stay.who, K.round + 3)), yaw = (Math.atan2(-(mz - z), mx - x) * 180) / Math.PI;
      visit.acts.push({ t0: t, t1: t + long, how: 'stay', u: u(x), v: -z, u0: u(x), v0: -z, yaw, lift: 0, thing: null, has: 'sash', moves: { notes: 1 }, say: 'ticketing', look: [u(mx), -mz] });
      t += long;
      tickets.push({ at: t - 0.4, stay });
    });
    const last = list[list.length - 1]!, out = this.way(run, last.stay, last.bay).points;
    walk(out, { to: { place: -1, door: '' } });
    this.visits.push(visit);
    this.officer = { visit, tickets };
  }
  /** Papers behind wipers, at the right moment. */
  private tours(run: Running): void {
    const { officer } = this, now = this.life!.now;
    if (!officer) return;
    const { acts } = officer.visit, end = acts[acts.length - 1]!.t1;
    officer.tickets = officer.tickets.filter(({ at, stay }, i) => {
      // stopped by somebody on the way: the times of all that is left have moved
      const act = acts[acts.length - 2 - 2 * (officer.tickets.length - 1 - i)];
      if (now < (act ? act.t1 - 0.4 : at)) return true;
      const p = [...run.sim.parked.values()].find((x) => x.stay === stay);
      if (p) this.paper(run, stay, p);
      return false;
    });
    if (now > end) this.officer = null;
  }
  private paper(run: Running, stay: Stay, p: { u: number; v: number; a: number; bay: Bay }): void {
    const { base } = sizeOf(stay.type), at = base / 2 + 0.82, [x, z] = toWorld(run.data, p.u + Math.cos(p.a) * at, p.v + Math.sin(p.a) * at), [cx, cz] = toWorld(run.data, p.u, p.v);
    const l: Left = { u: x + DECK * p.bay.level, v: -z, yaw: (Math.atan2(-(z - cz), x - cx) * 180) / Math.PI, lift: 1.12, thing: 'ticket', from: 0, to: 86400 };
    this.papers.set(stay.id, l);
    this.left.push(l);
    if (this.left.length > TICKETS) this.unpaper(this.papers.keys().next().value!);
  }
  private tick = 0;
  private steps = -1;
}
