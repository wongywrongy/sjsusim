/**
 * Whoever has just parked in the garage, or is on the way back to their car: out of the car, lock it, along the row to the
 * stairs, and the other way round. The cars are the garage's (src/garage/traffic); this only watches what happens there and
 * keeps a car waiting until its driver is in it. Like the troupe (troupe.ts) they are visits, written while they are played,
 * so life.ts moves them. Plain data, never reads the camera.
 *
 * Decks lie over each other, so [u, v] of a visit also says which one: u is x plus DECK for each level.
 */
import { Frame } from '../../interiors/frame';
import { toGrid, toWorld } from '../../garage/files';
import { type Running, link } from '../../garage/traffic/link';
import type { Stay } from '../../garage/traffic/plan';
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
const K = { pace: word('driver pace'), out: word('driver out') };

class Decks extends Frame {
  override point(u: number, v: number): [number, number] {
    return [u - DECK * Math.round(u / DECK), -v];
  }
}
interface Driver { visit: Visit; stay: Stay; way: 'off' | 'back'; at: number; locks: number }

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
    const p = run.ways.parked(bay, sizeOf(stay.type), stay.lean), size = sizeOf(stay.type), [c, s] = [Math.cos(p.a), Math.sin(p.a)];
    const beside = size.width / 2 + 0.3, tail = (size.base - size.length) / 2 - 0.35;
    const at = (along: number, left: number): [number, number] => [p.u + c * along - s * left, p.v + s * along + c * left];
    const north = bay.v > 0 ? 1 : -1, stairs = run.data.towers.map((t) => [(t[0] + t[1]) / 2, t[2] > 0 ? t[2] - 0.4 : t[3] + 0.4] as [number, number]).filter((t) => t[1] * north > 0);
    const points = [at(size.base * 0.6, beside), at(tail, beside)];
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

  private enter(run: Running, stay: Stay, bay: Bay, way: 'off' | 'back'): void {
    const now = this.life!.now, { points, faces } = this.way(run, stay, bay), k = bay.level;
    const list = (way === 'off' ? points : [...points].reverse()).map(([u, v]) => toWorld(run.data, u, v));
    const u = (x: number) => x + DECK * k;
    /** Degrees counter-clockwise from east. */
    const [ex, ez] = toWorld(run.data, 0, 0), [fx, fz] = toWorld(run.data, Math.cos(faces), Math.sin(faces));
    const yaw = (Math.atan2(-(fz - ez), fx - ex) * 180) / Math.PI;
    const pace = between([1.25, 1.65], chance(this.seed, stay.who, K.pace));
    const visit: Visit = { id: 4e6 + this.n++, who: stay.who, zone: 'garage', role: 'guest', type: this.typeOf(stay.who), party: 4e6 + this.n, nth: 0, of: 1, pace, lean: 0, wear: null, dress: 0, end: 'done', acts: [], among: [{ key: 'garage', from: now, to: now + 240 }] };
    this.deal([visit]);
    let t = now;
    const [a, b] = [list[0]!, list[list.length - 1]!];
    const stand = (at: [number, number], long: number, moves: Mix, turn: number): void => {
      visit.acts.push({ t0: t, t1: t + long, how: 'stay', u: u(at[0]), v: -at[1], u0: u(at[0]), v0: -at[1], yaw: turn, lift: 0, thing: null, moves });
      t += long;
    };
    let locks = Infinity;
    if (way === 'off') {
      t += between([2.5, 7], chance(this.seed, stay.who, K.out));
      stand(a, 1.3, { stand: 1 }, yaw);
      locks = t + 0.6;
      stand(a, 1.7, { keys: 1 }, yaw - 90);
    }
    const far = list.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - list[i - 1]![0], p[1] - list[i - 1]![1]) : 0), 0), [y, z] = [list[list.length - 2]!, b];
    const act: Act = {
      t0: t, t1: t + far / pace + EASE, how: 'walk', u: u(b[0]), v: -b[1], u0: u(a[0]), v0: -a[1], yaw: (Math.atan2(-(z[1] - y[1]), z[0] - y[0]) * 180) / Math.PI, lift: 0, thing: null, path: list.flat(), to: { place: -1, door: '' },
    };
    visit.acts.push(act);
    if (way === 'back') locks = act.t1 - 5;
    this.visits.push(visit);
    this.list.push({ visit, stay, way, at: act.t1, locks });
  }

  /** Seconds from the stairs to a car. */
  private long(run: Running, stay: Stay, bay: Bay): number {
    const { points } = this.way(run, stay, bay);
    return points.reduce((n, p, i) => (i ? n + Math.hypot(p[0] - points[i - 1]![0], p[1] - points[i - 1]![1]) : 0), 0) / between([1.25, 1.65], chance(this.seed, stay.who, K.pace)) + EASE;
  }

  step(dt: number): void {
    const run = link.traffic, { life } = this;
    if (!life || !Number.isFinite(life.now)) return;
    const { now } = life, jumped = run !== this.from || (Number.isFinite(this.last) && Math.abs(now - this.last - dt) > 2);
    this.last = now;
    if (jumped) {
      this.from = run;
      if (run) for (const d of this.list) run.sim.held.delete(d.stay.id);
      this.list.length = 0;
      if (this.visits.length) (this.visits.length = 0), life.seat(now);
      this.soon = run ? run.sim.plan.leaving.findIndex((s) => s.to > run.sim.now) : 0;
      if (this.soon < 0) this.soon = run!.sim.plan.leaving.length;
    }
    if (!run) return;
    const { sim } = run;
    if (sim.steps !== this.steps) {
      this.steps = sim.steps;
      for (const n of sim.news) if (n.kind === 'parked' && this.list.length < DRIVERS) this.enter(run, n.stay, n.bay, 'off');
      // those whose time has nearly come
      const { leaving } = sim.plan;
      while (this.soon < leaving.length && leaving[this.soon]!.to < sim.now + 75) {
        const s = leaving[this.soon++]!, bay = sim.bayAt(s.id);
        if (!bay || this.list.length >= DRIVERS || !sim.seesBay(bay) || this.list.some((d) => d.stay === s)) continue;
        const long = this.long(run, s, bay);
        if (long > 140) continue;
        sim.held.add(s.id);
        this.enter(run, s, bay, 'back');
      }
    }
    for (let i = this.list.length - 1; i >= 0; i--) {
      const d = this.list[i]!, end = d.visit.acts[d.visit.acts.length - 1]!.t1;
      // whoever was interrupted on the way is late (life.ts)
      if (now >= d.locks + (end - d.at)) (d.locks = Infinity), run.flash(d.stay.id);
      if (now < end + (d.way === 'back' ? 1.5 : 0)) continue;
      sim.held.delete(d.stay.id);
      this.list.splice(i, 1);
    }
    if (!this.list.length && this.visits.length && !life.people.length) (this.visits.length = 0), life.seat(now);
  }
  private steps = -1;
}
