/**
 * The cars of South Garage in the running game: every one belongs to somebody who comes and goes (plan.ts), those near the
 * player drive (sim.ts), and the streets draw them all (src/streets, hostCars). Also what stops a walker at them.
 *
 *   public/data/garage/traffic.json      how full it is by the hour, who comes with what, streets in and out: an estimate to replace
 *   public/data/garage/south-bays.json   how each size of car gets into each bay (written by ways.test.ts)
 *
 * The state is plain data (`sim`), moved in step(); update() only places cars between two states.
 */
import { Matrix4 } from 'three';
import type { RoadGraph } from '../../../shared/types';
import type { AppContext } from '../../app/context';
import { dealCar } from '../../cars/catalog';
import type { CollisionWorld } from '../../player/collision';
import { type Guests, type ParkedCar, hostCars } from '../../streets';
import { currentSignals } from '../../streets/signals';
import { carHeight, carOutline } from '../../streets/cars/layout';
import { chance, word } from '../../people/life/chance';
import { RIDERS } from '../../people/life/riders';
import type { ScheduleFile } from '../../people/life/day';
import { type GarageData, toGrid, toWorld } from '../files';
import { doorRoom } from './door';
import { type Inside, type Spot, type Voice, link } from './link';
import { Plan, type Stay, type TrafficFile, commuters } from './plan';
import { type Mover, type Someone, Traffic, blinks } from './sim';
import { type Look, Seated, type Sitter } from './seated';
import { type BayTable, PART, Ways, sizeOf } from './ways';

/** Seconds between two states. */
const TICK = 0.1;
/** Seconds the driver's door takes to open or shut. */
const DOOR = 0.7;
/** Seconds a change nobody can see may wait before the list of cars is made again. */
const LAZY = 4, /** With nobody near. */ FAR = 30;
const NEAR_WALLS = 14;
/** Up to here one sees who sits in a car, meters. */
const CLEAR = 11.5;
/** From the top of a car's seat to the floor under a chair, where people of the campus have their origin. */
const CHAIR = new Matrix4().makeTranslation(0, -0.45, 0.02);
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
  private readonly inside = new Map<string, Inside>();
  /** Doors that stand open: was and is, how far they may, and how long they still stay. */
  private readonly doors = new Map<string, { was: number; is: number; most: number; hold: number; at: readonly [u: number, v: number, z: number] }>();
  private readonly heads = new Map<string, Sitter & { calls: number }>();
  private readonly seated = new Seated();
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
    this.sim.light = (junction, phase) => currentSignals()?.lightFor(junction, phase) ?? null;
    link.traffic = { sim: this.sim, ways, data, flash: (id) => void this.flashes.set(id, 0), door: this.door, inside: this.inside, says: this.says };
    this.seat();
    this.app.scene.add(this.seated.mesh);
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
    this.inside.clear();
    this.doors.clear();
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
    this.played += TICK;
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
    for (const v of this.voices.values()) this.speaks(v.id, v.voice);
    for (const n of sim.news) {
      if (n.kind === 'honk' || n.kind === 'waits' || n.kind === 'lost' || n.kind === 'roof') this.says(n.kind, n.stay.id);
      if (n.kind === 'parked' && (n.stay.habit === 'goes' || (n.stay.over !== undefined && n.bay.at === n.stay.bay))) this.says(n.stay.habit!, n.stay.id);
      if (n.kind === 'left') this.wall(n.stay.id), this.inside.delete(n.stay.id);
      if (n.kind === 'gone') this.known.delete(n.stay.id);
      if (n.kind === 'parked' || n.kind === 'back') {
        const c = this.carOf(n.stay);
        c.car!.lights = { head: false, tail: false, brake: false };
        // drivers.ts says when they get out
        if (!this.inside.has(n.stay.id)) this.inside.set(n.stay.id, { until: this.now + 5, phone: 0 });
      }
    }
    for (const id of this.shown.keys()) if (!here.has(id)) this.shown.delete(id);
    for (const [id, t] of this.flashes) {
      const c = this.known.get(id), on = t < 0.25 || (t > 0.5 && t < 0.75);
      if (c?.car && !here.has(id)) Object.assign(c.car.lights, { left: on, right: on }), this.last.push(c);
      if (t > 1 || !c) this.flashes.delete(id);
      else this.flashes.set(id, t + TICK);
    }
    for (const [id, o] of this.doors) {
      const c = this.known.get(id), step = (TICK / DOOR) * o.most;
      if (!c?.car || here.has(id) || (o.hold <= 0 && o.is <= 0)) {
        if (c?.car) (c.car.door = 0), this.last.push(c);
        this.doors.delete(id);
        continue;
      }
      // somebody drives in or out beside it
      if (sim.cars.some((m) => Math.hypot(m.u - o.at[0], m.v - o.at[1]) < 6.5 && Math.abs(m.z - o.at[2]) < 1.6 && m.path.part[m.i] === PART.bay)) o.hold = 0;
      o.was = o.is;
      o.is = o.hold > 0 ? Math.min(o.most, o.is + step) : Math.max(0, o.is - step);
      if (o.is === o.most) o.hold -= TICK;
    }
    // what somebody sees at once, all else together
    this.since += TICK;
    if (sim.version !== this.listed && (this.since > (sim.watched ? LAZY : FAR) || sim.news.some((n) => n.kind !== 'settled'))) this.list();
    this.block();
  }

  /** One at a time, and only as far as the car beside it leaves room. */
  private readonly door = (id: string, hold: number): void => {
    const me = this.app.controller?.state, c = this.known.get(id), bay = this.sim?.bayAt(id), p = bay && this.sim!.parked.get(bay.at);
    if (!me || !c || !p || this.doors.size || Math.hypot(c.x - me.x, c.z - me.z) > 14 || Math.abs(c.y - me.y) > 1.8) return;
    const most = doorRoom(this.ways!, p, this.sim!.parked.values());
    if (most > 0.1) this.doors.set(id, { was: 0, is: 0, most, hold, at: [p.u, p.v, this.ways!.height(p.bay.level, p.u, p.v)] });
  };

  // ---------- words over a car ----------

  private readonly voices = new Map<string, { id: string; voice: Voice }>();
  private readonly told = new Map<string, number>();
  private counted = 0;
  readonly says = (kind: string, from: string | Voice): void => {
    const lines = this.sim?.plan.file.says[kind], me = this.app.controller?.state;
    if (!lines || !me || !link.say) return;
    let v: Voice;
    if (typeof from === 'string') {
      const known = this.voices.get(from);
      v = known?.voice ?? { who: Number(from.slice(5)), here: true, turn: 0, x: 0, y: 0, z: 0, px: 0, py: 0, pz: 0, put: 0.55, hears: null };
      if (!this.speaks(from, v)) return;
      this.voices.set(from, { id: from, voice: v });
    } else v = from;
    if (Math.hypot(v.x - me.x, v.z - me.z) > 9 || Math.abs(v.y - me.y) > 1.8) return;
    // a car can only do one thing with its horn
    const rest = kind === 'honk' ? 60 : 600;
    for (let i = 0; i < lines.length; i++) {
      const at = (this.counted + i) % lines.length, id = `${kind}.${at}`;
      if (this.played - (this.told.get(id) ?? -1e9) < rest) continue;
      this.told.set(id, this.played);
      this.counted += i + 1;
      return link.say(v, lines[at]!);
    }
  };
  /** Seconds this has been running, whatever the time of day. */
  private played = 0;
  /** Keeps the words over the car while it moves. */
  private speaks(id: string, v: Voice): boolean {
    const c = this.known.get(id), s = this.shown.get(id);
    if (!c) return (v.here = false), this.voices.delete(id), false;
    const was = s?.was ?? c, is = s?.is ?? c;
    [v.px, v.py, v.pz, v.x, v.y, v.z] = [was.x, was.y, was.z, is.x, is.y, is.z];
    return true;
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
    for (const [id, o] of this.doors) {
      const c = this.known.get(id);
      if (c?.car && !this.moved.includes(c)) (c.car.door = o.was + (o.is - o.was) * f), this.moved.push(c);
    }
    for (const c of this.last) if (!this.moved.includes(c)) this.moved.push(c);
    this.last = [];
    this.people(1 / 60);
    this.clear();
  }

  /** Whoever sits in a car: those that drive, and some that are parked. */
  private people(dt: number): void {
    const { heads } = this, eye = this.app.camera.position, here = new Set<string>();
    const sit = (id: string, who: number, car: ParkedCar, turn: number, calls: number): void => {
      here.add(id);
      let h = heads.get(id);
      if (!h) heads.set(id, (h = { car, look: this.lookOf(who), turn, phone: calls, calls }));
      const ease = Math.min(1, dt * 5);
      h.car = car;
      h.turn += (turn - h.turn) * ease;
      h.phone += (calls - h.phone) * ease;
    };
    for (const m of this.sim!.cars) {
      const s = this.shown.get(m.id);
      // over the right shoulder in reverse, else into the turn
      if (s) sit(m.id, m.stay.who, s.car, m.path.gear[m.i]! < 0 ? -1.25 : Math.max(-0.7, Math.min(0.7, s.car.car!.steer! * 1.1)), 0);
    }
    for (const [id, p] of this.inside) {
      const c = this.known.get(id);
      if (!c || this.now > p.until) this.inside.delete(id);
      else if (!here.has(id) && Math.hypot(c.x - eye.x, c.z - eye.z) < 65) sit(id, Number(id.slice(5)), c, 0.25 * Math.sin(this.now * 0.7 + p.until), p.phone);
    }
    for (const id of heads.keys()) if (!here.has(id)) heads.delete(id);
    this.ride(eye, dt);
  }
  /** The nearest ones are real people, as far as there are places for them; the others are a simple shape. */
  private ride(eye: { x: number; y: number; z: number }, dt: number): void {
    const away = ({ car: c }: Sitter) => Math.hypot(c.x - eye.x, c.z - eye.z, c.y + 1.2 - eye.y);
    const near = [...this.heads].map(([id, h]) => ({ id, h, d: away(h) })).filter((x) => x.d < CLEAR + 1).sort((a, b) => a.d - b.d).slice(0, RIDERS);
    // each keeps the place it has
    for (const [i, s] of this.riding.entries()) if (!near.some((x) => x.id === s?.id)) this.riding[i] = null;
    for (const x of near) if (!this.riding.some((s) => s?.id === x.id)) this.riding[this.riding.indexOf(null)] = { id: x.id, at: new Matrix4() };
    const list = this.riding.map((s) => {
      const h = s && this.heads.get(s.id);
      return h ? { who: Number(s.id.slice(5)), at: Seated.seat(h.car, s.at).multiply(CHAIR), turn: h.turn, phone: h.phone } : null;
    });
    const real = link.ride?.(list, dt) ?? false;
    this.seated.update(this.heads.values(), eye, new Set(real ? near.map((x) => x.h) : []));
  }
  private readonly riding: ({ id: string; at: Matrix4 } | null)[] = Array.from({ length: RIDERS }, () => null);

  /** The car through whose glass one sees somebody: of all cars only one or two have clear glass, and next to the player those are parked ones. */
  private through: ParkedCar | null = null;
  /** The nearest car with somebody in it gets the near model too, the way one with an open door does (deal() in src/cars): its door is open by nothing one can see. */
  private clear(): void {
    const eye = this.app.camera.position, away = (c: ParkedCar) => Math.hypot(c.x - eye.x, c.z - eye.z, c.y + 1.2 - eye.y);
    let best: ParkedCar | null = null, least = CLEAR;
    if (!this.doors.size) for (const { car } of this.heads.values()) {
      const d = away(car) - (car === this.through ? 1.5 : 0);
      if (d < least) (best = car), (least = d);
    }
    if (best === this.through) return;
    for (const [c, door] of [[this.through, 0], [best, 1e-4]] as const) if (c?.car && !this.doors.has(c.id.slice(4))) {
      c.car.door = door;
      if (!this.moved.includes(c)) this.moved.push(c);
    }
    this.through = best;
  }
  private readonly looks = new Map<number, Look>();
  private lookOf(who: number): Look {
    let l = this.looks.get(who);
    if (!l) this.looks.set(who, (l = link.look?.(who) ?? { skin: 0xb08060, hair: 0x1e1816, top: 0x41566b }));
    return l;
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
    this.seated.dispose();
    link.ride?.(this.riding.map(() => null), 0);
    if (link.traffic?.sim === this.sim) link.traffic = null;
    this.walls?.removeGroup(STANDING);
    this.walls?.removeGroup(DRIVING);
    this.sim = null;
  }
}
