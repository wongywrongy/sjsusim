/**
 * The cars of South Garage in the running game: every one belongs to somebody who comes and goes (plan.ts), those near the
 * player drive (sim.ts), and the streets draw them all (src/streets, hostCars). Also what stops a walker at them.
 *
 *   public/data/garage/traffic.json      how full it is by the hour, who comes with what, streets in and out: an estimate to replace
 *   public/data/garage/south-bays.json   how each size of car gets into each bay (written by ways.test.ts)
 *
 * The state is plain data (`sim`), moved in step(); update() only places cars between two states.
 */
import type { RoadGraph } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { dealCar } from '../../cars/catalog';
import type { CollisionWorld } from '../../player/collision';
import { type Guests, type ParkedCar, hostCars } from '../../streets';
import { carHeight, carOutline } from '../../streets/cars/layout';
import { chance, word } from '../../people/life/chance';
import type { ScheduleFile } from '../../people/life/day';
import { type GarageData, toGrid, toWorld } from '../files';
import { type Spot, link } from './link';
import { Plan, type Stay, type TrafficFile, commuters } from './plan';
import { type Mover, type Someone, Traffic, blinks } from './sim';
import { type BayTable, Ways, sizeOf } from './ways';

/** Seconds between two states. */
const TICK = 0.1;
/** Seconds a change nobody can see may wait before the list of cars is made again. */
const LAZY = 4, /** With nobody near. */ FAR = 30;
const NEAR_WALLS = 14;
const DRIVING = 'garage:driving', STANDING = 'garage:cars';
const K = { seed: word('garage car'), dust: word('garage dust'), blink: word('garage blink') };

interface Pose { x: number; y: number; z: number; yaw: number; slope: [number, number]; roll: number; steer: number }

class Shown {
  readonly was: Pose;
  readonly is: Pose;
  constructor(readonly car: ParkedCar, p: Pose) {
    this.was = { ...p };
    this.is = { ...p };
  }
}

export class GarageTraffic implements Guests {
  readonly building: string;
  cars: readonly ParkedCar[] = [];
  version = 0;
  readonly moved: ParkedCar[] = [];
  sim: Traffic | null = null;
  private ways: Ways | null = null;
  private data: GarageData | null = null;
  private readonly known = new Map<string, ParkedCar>();
  private readonly shown = new Map<string, Shown>();
  private readonly flashes = new Map<string, number>();
  /** Cars that got their last pose or light since the last frame. */
  private last: ParkedCar[] = [];
  private stop: (() => void) | null = null;
  private hours = Number.NaN;
  private now = 0;
  private wait = 0;
  private listed = -1;
  private since = 0;
  private solid = false;
  private busy = false;
  private gone = false;
  private readonly walkers: Spot[] = [];
  /** Milliseconds a state takes, smoothed. */
  ms = 0;

  constructor(private readonly app: AppContext, private readonly def: { name: string; id: string }) {
    this.building = def.id;
  }

  private async load(): Promise<void> {
    const { assets } = this.app, days = link.days!;
    const [data, file, table, roads, schedule] = await Promise.all([
      assets.json<GarageData>(`data/garage/${this.def.name}.json`), assets.json<TrafficFile>('data/garage/traffic.json'), assets.json<BayTable>(`data/garage/${this.def.name}-bays.json`),
      assets.json<RoadGraph>('data/nav/roads.json'), assets.json<ScheduleFile>('data/people/schedule.json'),
    ]);
    const rest = () => new Promise<void>((r) => setTimeout(r, 0));
    await rest();
    const ways = new Ways(data, roads, file.streets, table);
    await rest();
    const people = commuters(days, data.building, file.seed);
    await rest();
    const plan = new Plan(file, ways, people, schedule.classes);
    if (this.gone) return;
    this.data = data;
    this.ways = ways;
    this.sim = new Traffic(ways, plan);
    link.traffic = { sim: this.sim, ways, data, flash: (id) => void this.flashes.set(id, 0) };
    this.seat();
    this.stop = hostCars(this);
  }

  private get walls(): CollisionWorld | undefined {
    return (this.app as { world?: { collision?: CollisionWorld } }).world?.collision;
  }

  // ---------- the state ----------

  private seat(): void {
    this.hours = this.app.time.hours;
    this.now = this.hours * 3600;
    this.sim!.seat(this.now, this.player());
    this.shown.clear();
    this.last = [];
    this.flashes.clear();
    this.list();
    this.wall(null);
  }
  private player(): Someone | null {
    const p = this.app.controller?.state;
    if (!p) return null;
    const [u, v, z] = toGrid(this.data!, p.x, p.y, p.z);
    return { u, v, z };
  }

  step(dt: number): void {
    if (!this.sim) {
      if (link.days && !this.busy) {
        this.busy = true;
        void this.app.track(this.load()).catch((e: unknown) => console.warn('[garage] nobody drives here:', e));
      }
      return;
    }
    const { hours } = this.app.time;
    if (hours !== this.hours) {
      this.hours = hours;
      if (!(Math.abs(hours * 3600 - this.now) < 90)) return this.seat();
    }
    this.now += dt;
    if (this.now >= 86400) {
      this.now -= 86400;
      this.sim.seat(this.now, this.player());
      this.shown.clear();
      this.list();
      this.wall(null);
    }
    this.wait += dt;
    if (this.wait < TICK) return;
    this.wait -= TICK;
    const from = performance.now();
    this.tick();
    this.ms += (performance.now() - from - this.ms) * 0.02;
  }

  private tick(): void {
    const sim = this.sim!, d = this.data!, me = this.player();
    const people: Someone[] = me ? [me] : [];
    if (sim.cars.length && link.walkers) {
      this.walkers.length = 0;
      link.walkers(this.walkers, d.anchor[0], d.anchor[2], 130);
      for (const p of this.walkers) {
        const [u, v, z] = toGrid(d, p.x, p.y, p.z);
        people.push({ u, v, z });
      }
    }
    sim.step(TICK, this.now, me, people);
    const here = new Set<string>();
    for (const m of sim.cars) {
      here.add(m.id);
      const pose = this.pose(m), s = this.shown.get(m.id);
      if (s) Object.assign(s.was, s.is), Object.assign(s.is, pose);
      else this.shown.set(m.id, new Shown(this.carOf(m.stay), pose));
      this.lights(m, this.carOf(m.stay));
    }
    for (const n of sim.news) {
      if (n.kind === 'left') this.wall(n.stay.id);
      if (n.kind === 'gone') this.known.delete(n.stay.id);
      if (n.kind === 'parked' || n.kind === 'back') {
        const c = this.carOf(n.stay);
        c.car!.lights = { head: false, tail: false, brake: false };
      }
    }
    for (const id of this.shown.keys()) if (!here.has(id)) this.shown.delete(id);
    for (const [id, t] of this.flashes) {
      const c = this.known.get(id), on = t < 0.25 || (t > 0.5 && t < 0.75);
      if (c?.car && !here.has(id)) Object.assign(c.car.lights, { left: on, right: on }), this.last.push(c);
      if (t > 1 || !c) this.flashes.delete(id);
      else this.flashes.set(id, t + TICK);
    }
    // what somebody sees at once, all else together
    this.since += TICK;
    if (sim.version !== this.listed && (this.since > (sim.watched ? LAZY : FAR) || sim.news.some((n) => n.kind !== 'settled'))) this.list();
    this.block();
  }

  /** All cars there are now. */
  private list(): void {
    const sim = this.sim!, out: ParkedCar[] = [], here = new Set<string>();
    for (const p of sim.parked.values()) {
      const c = this.carOf(p.stay);
      const size = sizeOf(p.stay.type), k = p.bay.level, [u, v] = [p.u + (Math.cos(p.a) * size.base) / 2, p.v + (Math.sin(p.a) * size.base) / 2];
      this.place(c, u, v, p.a, this.data!.anchor[1] + this.ways!.height(k, u, v), this.gradient(k, u, v), k);
      out.push(c);
      here.add(p.stay.id);
      if (this.solid && !this.rings.has(p.stay.id)) this.ring(p.stay.id, c);
    }
    for (const id of this.rings) if (!here.has(id)) this.wall(id);
    for (const m of sim.cars) {
      const c = this.carOf(m.stay);
      if (!this.shown.has(m.id)) {
        const pose = this.pose(m);
        this.shown.set(m.id, new Shown(c, pose));
        this.put(c, pose);
        this.lights(m, c);
      }
      out.push(c);
      here.add(m.id);
    }
    for (const id of this.known.keys()) if (!here.has(id)) this.known.delete(id);
    this.cars = out;
    this.version++;
    this.listed = sim.version;
    this.since = 0;
  }

  /** The car of somebody: always the same one. */
  private carOf(s: Stay): ParkedCar {
    let c = this.known.get(s.id);
    if (!c) {
      const id = `car:${s.id}`, seed = this.sim!.plan.file.seed, d = chance(seed, s.who, K.dust);
      const dirt = d < 0.12 ? 0.75 + d * 2 : 0.12 + 0.55 * d * d + 0.1 * d;
      const car = { ...dealCar(id, Math.floor(chance(seed, s.who, K.seed) * 2 ** 32), s.type), dirt };
      c = { id, spot: this.ways!.bays[s.bay]!.id, shape: s.type, car, color: car.paint, metallic: car.metallic, dirt, x: 0, y: 0, z: 0, yaw: 0, slope: [0, 0] };
      this.known.set(s.id, c);
    }
    return c;
  }
  private place(c: ParkedCar, u: number, v: number, a: number, y: number, slope: [number, number], k: number): void {
    const [x, z] = toWorld(this.data!, u, v);
    c.x = x;
    c.y = y;
    c.z = z;
    c.yaw = Math.PI - this.data!.turn + a;
    c.slope = slope;
    this.deck(c, u, v, k);
  }
  private deck(c: ParkedCar, u: number, v: number, k: number): void {
    const [u0, u1, v0, v1] = this.data!.bounds, top = this.data!.levels.length - 1;
    if (k < 0) c.garage = undefined;
    else c.garage = { id: this.building, level: k, roof: k === top, edge: Math.max(0, Math.min(u - u0, u1 - u, v - v0, v1 - v)) };
  }
  /** Rise of a deck to the east and to the south. */
  private gradient(k: number, u: number, v: number): [number, number] {
    const g = Math.abs(u) < 44.9 ? this.ways!.height(k, u + 0.05, v) * 10 - this.ways!.height(k, u - 0.05, v) * 10 : 0, { turn } = this.data!;
    return [g * Math.sin(turn), -g * Math.cos(turn)];
  }

  /** Where a car on the move is drawn: on both its axles. */
  private pose(m: Mover): Pose {
    const d = this.data!, [c, s] = [Math.cos(m.a), Math.sin(m.a)], [u0, u1, v0, v1] = d.bounds;
    const at = (u: number, v: number): number => {
      const [x, z] = toWorld(d, u, v);
      if (u < u0 || u > u1 || v < v0 || v > v1) return this.app.groundAt(x, z);
      // the level of the other axle, over the joint of the two halves too
      let k = Math.max(0, m.k);
      if (u < -45 && v > 0 !== m.v > 0) k += v > 0 ? 1 : -1;
      return d.anchor[1] + this.ways!.height(Math.max(0, Math.min(d.levels.length - 1, k)), u, v);
    };
    const { base, width } = m.size, w = width / 2 - 0.15;
    const back = at(m.u, m.v), front = at(m.u + c * base, m.v + s * base);
    const [mu, mv] = [m.u + (c * base) / 2, m.v + (s * base) / 2];
    const side = (at(mu - s * w, mv + c * w) - at(mu + s * w, mv - c * w)) / (2 * w);
    const [x, z] = toWorld(d, mu, mv), yaw = Math.PI - d.turn + m.a, rise = (front - back) / base;
    // ahead (sin yaw, cos yaw), left (cos yaw, -sin yaw)
    const [sy, cy] = [Math.sin(yaw), Math.cos(yaw)];
    return { x, y: (back + front) / 2, z, yaw, slope: [rise * sy + side * cy, rise * cy - side * sy], roll: m.roll, steer: m.steer };
  }
  private put(c: ParkedCar, p: Pose): void {
    c.x = p.x;
    c.y = p.y;
    c.z = p.z;
    c.yaw = p.yaw;
    c.slope = p.slope;
    c.car!.roll = p.roll;
    c.car!.steer = p.steer;
  }
  private lights(m: Mover, c: ParkedCar): void {
    const dark = this.app.time.night > 0.25 || (m.k >= 0 && m.k < this.data!.levels.length - 1), b = blinks(m);
    const on = b !== 0 && (this.now * 1.45 + chance(1, m.stay.who, K.blink)) % 1 < 0.5;
    c.car!.lights = { head: dark, tail: dark, brake: m.braking, left: on && b > 0, right: on && b < 0, reverse: m.path.gear[m.i]! < 0 };
    this.deck(c, m.u, m.v, m.k);
  }

  // ---------- the picture ----------

  update(alpha: number): void {
    this.moved.length = 0;
    if (!this.sim) return;
    const f = Math.min(1, (this.wait + alpha / 60) / TICK);
    for (const { car, was, is } of this.shown.values()) {
      const mix = (a: number, b: number) => a + (b - a) * f, turn = is.yaw - was.yaw;
      this.put(car, {
        x: mix(was.x, is.x), y: mix(was.y, is.y), z: mix(was.z, is.z), yaw: was.yaw + (turn - 2 * Math.PI * Math.round(turn / (2 * Math.PI))) * f,
        slope: [mix(was.slope[0], is.slope[0]), mix(was.slope[1], is.slope[1])], roll: mix(was.roll, is.roll), steer: mix(was.steer, is.steer),
      });
      this.moved.push(car);
    }
    for (const c of this.last) if (!this.moved.includes(c)) this.moved.push(c);
    this.last = [];
  }

  // ---------- what stops a walker ----------

  private readonly rings = new Set<string>();
  private ring(id: string, c: ParkedCar): void {
    this.walls?.group(STANDING).addRing(id, carOutline(c), carHeight(c));
    this.rings.add(id);
  }
  /** One that is gone, or (null) all of them again. */
  private wall(id: string | null): void {
    const { walls } = this;
    if (!walls) return;
    if (id !== null) {
      if (this.rings.delete(id)) walls.group(STANDING).setOpen(id, true);
      return;
    }
    walls.removeGroup(STANDING);
    this.rings.clear();
    this.solid = true;
    for (const p of this.sim!.parked.values()) this.ring(p.stay.id, this.carOf(p.stay));
  }
  /** Cars that drive by. */
  private block(): void {
    const { walls } = this, me = this.app.controller?.state;
    if (!walls || !me) return;
    const near = [...this.shown.values()].filter((s) => Math.hypot(s.is.x - me.x, s.is.z - me.z) < NEAR_WALLS);
    if (!near.length && !this.driving) return;
    walls.removeGroup(DRIVING);
    this.driving = near.length > 0;
    for (const s of near) {
      const c = { ...s.car, x: s.is.x, y: s.is.y, z: s.is.z, yaw: s.is.yaw };
      walls.group(DRIVING).addRing(c.id, carOutline(c), carHeight(c));
    }
  }
  private driving = false;

  dispose(): void {
    this.gone = true;
    this.stop?.();
    this.stop = null;
    if (link.traffic?.sim === this.sim) link.traffic = null;
    this.walls?.removeGroup(STANDING);
    this.walls?.removeGroup(DRIVING);
    this.sim = null;
  }
}
