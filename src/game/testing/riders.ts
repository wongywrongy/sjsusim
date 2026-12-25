/**
 * Test riders on the real bike. Each only returns a PlayerCommand, the same thing a keyboard makes, and moves through
 * stepPlayer, so what they can do is what a player can do.
 *
 *   good       knows campus: rides the planned line, passes lamps close, brakes for corners, sprints where the light allows;
 *              each seed takes the corners a little differently: practice() is the best of a few tries
 *   lazy       always the nearest dark lamp, never sprints
 *   newcomer   goes for dark lamps it can SEE, else for a quarter still dark on the map; steers late and a bit off,
 *              sprints on a whim, stops to look around, plans nothing
 *   walker     the lazy one, on foot at a run
 *   wander     turns at random at every junction and never looks for lamps
 */
import type { XZ } from '../../../shared/types';
import { type PlayerWorld, stepPlayer } from '../../player/sim';
import { FIXED_DT, type PlayerCommand, type PlayerState, createPlayerState, emptyCommand, wrapAngle } from '../../player/state';
import '../../ride/physics';
import { isRiding, rideSpeed } from '../../ride/state';
import { random } from '../../ride/testing';
import { RIDE } from '../../ride/tuning';
import { switchVehicle } from '../../ride/vehicle';
import { type Field, RIDER } from '../field';
import { dist, nearestNode, polylineLength, segmentClear } from '../graph';
import { type Body, type Run, type RunEvent, TUNE, burn, createRun, stepRun } from '../rules';
import { type LampWays, type Plan, lights, way } from './planner';

export type RiderId = 'good' | 'lazy' | 'newcomer' | 'walker' | 'wander';
export const ME = 'me';
/** How the good rider takes corners, try by try: how far ahead they look, s, and how much pace they carry in. */
const TRIES: [look: number, care: number][] = [[0.42, 1], [0.36, 0.92], [0.42, 0.85], [0.32, 0.8], [0.48, 0.9], [0.36, 0.74]];

const bearing = (dx: number, dz: number) => Math.atan2(dx, -dz);
export const bodyOf = (s: PlayerState): Body => ({ x: s.x, z: s.z, speed: Math.hypot(s.vx, s.vz) });

/** Keeps a rider on a polyline: a marker runs along it with the rider, and the rider aims a little ahead of it. */
class Follower {
  line: XZ[] = [];
  private i = 0;
  private t = 0;
  private still = 0;

  set(line: XZ[]): void {
    this.line = line.filter((p, i) => i === 0 || dist(p, line[i - 1]!) > 0.05);
    this.i = this.t = this.still = 0;
  }
  private seg(i: number) {
    const [ax, az] = this.line[i]!;
    const [bx, bz] = this.line[i + 1]!;
    return { ax, az, ex: bx - ax, ez: bz - az, len: Math.hypot(bx - ax, bz - az) };
  }
  private advance(s: PlayerState, dt: number, speed: number): void {
    const [i0, t0] = [this.i, this.t];
    while (this.i < this.line.length - 1) {
      const g = this.seg(this.i);
      this.t = Math.max(this.t, Math.min(1, ((s.x - g.ax) * g.ex + (s.z - g.az) * g.ez) / (g.len * g.len)));
      const end = Math.hypot(g.ax + g.ex - s.x, g.az + g.ez - s.z);
      if (this.i >= this.line.length - 2 || (this.t < 1 && end > 1.2 + speed * 0.18)) break;
      this.i++;
      this.t = 0;
    }
    // Circling a point it can't hit: call it hit.
    this.still = this.i === i0 && this.i < this.line.length - 1 && (this.t - t0) * this.seg(this.i).len < 0.01 ? this.still + dt : 0;
    if (this.still > 4 && this.i < this.line.length - 2) {
      this.i++;
      this.t = this.still = 0;
    }
  }
  private at(ahead: number): XZ {
    let t = this.t;
    for (let i = this.i; i < this.line.length - 1; i++) {
      const g = this.seg(i);
      const left = g.len * (1 - t);
      if (ahead <= left || i === this.line.length - 2) {
        const k = Math.min(1, t + ahead / (g.len || 1));
        return [g.ax + g.ex * k, g.az + g.ez * k];
      }
      ahead -= left;
      t = 0;
    }
    return this.line[this.line.length - 1] ?? [0, 0];
  }
  left(): number {
    let l = 0;
    for (let i = this.i; i < this.line.length - 1; i++) l += this.seg(i).len * (i === this.i ? 1 - this.t : 1);
    return l;
  }
  /** What is still ahead, from the marker on. */
  rest(): XZ[] {
    if (this.i >= this.line.length - 1) return this.line.slice(-1);
    const g = this.seg(this.i);
    return [[g.ax + g.ex * this.t, g.az + g.ez * this.t], ...this.line.slice(this.i + 1)];
  }
  /** Highest speed from which every corner ahead can still be made with the brakes and the grip the bike has. */
  private limit(speed: number, care: number): number {
    let v = Infinity;
    let d = this.i < this.line.length - 1 ? this.seg(this.i).len * (1 - this.t) : 0;
    const brake = RIDE.brake * 0.6;
    for (let i = this.i; i < this.line.length - 2 && d < (speed * speed) / (2 * brake) + 12; i++) {
      const a = this.seg(i);
      const b = this.seg(i + 1);
      const bend = Math.abs(wrapAngle(bearing(b.ex, b.ez) - bearing(a.ex, a.ez)));
      // The circle that leaves the corner by at most 1.4 m, taken at three quarters of the grip.
      const r = Math.max(RIDE.minRadius, 1.4 / (1 / Math.cos(Math.min(3, bend) / 2) - 1 + 1e-6));
      const corner = Math.sqrt(RIDE.carve * RIDE.gravity * 0.75 * r) * care;
      v = Math.min(v, Math.sqrt(corner * corner + 2 * brake * Math.max(0, d - 1)));
      d += b.len;
    }
    return v;
  }
  steer(s: PlayerState, dt: number, look: number, care: number): { yaw: number; safe: number } {
    const speed = Math.hypot(s.vx, s.vz);
    if (this.line.length < 2) return { yaw: s.yaw, safe: 0 };
    this.advance(s, dt, speed);
    const [x, z] = this.at(1.8 + speed * look);
    return { yaw: bearing(x - s.x, z - s.z), safe: this.limit(speed, care) };
  }
}

export interface Rider {
  id: RiderId;
  command(s: PlayerState, run: Run, dt: number): PlayerCommand;
}

export function createRider(id: RiderId, field: Field, ways: LampWays, seed = 1, plan?: Plan): Rider {
  const f = new Follower();
  const rnd = random(seed * 7919 + 13);
  const { lamps, graph: g, collision: col } = field;
  const goal = field.goal.door;
  const lit = (run: Run, i: number) => run.lamps[lamps[i]!.id] !== undefined;
  const here = (s: PlayerState): XZ => [s.x, s.z];
  const noise = (): ((n: number) => number) | undefined => {
    const salt = Math.floor(rnd() * 1e6);
    return id === 'newcomer' ? (n) => 1 + 0.5 * (((n * 7919 + salt) % 97) / 97) : undefined;
  };
  const nearest = (s: PlayerState, ok: (i: number) => boolean): number => {
    let best = -1;
    let bestD = Infinity;
    lamps.forEach((l, i) => {
      const d = Math.hypot(l.x - s.x, l.z - s.z);
      if (d < bestD && ok(i)) {
        bestD = d;
        best = i;
      }
    });
    return best;
  };
  const asleep = (run: Run, i: number) => !lit(run, i) && field.quartersOf[i]!.some((q) => run.quarters[field.quarters[q]!.id]!.at < 0);

  // A lamp the light just failed to reach is left alone for a while, and so is one nobody can get at.
  const avoid = new Map<number, number>();
  const open = (run: Run, i: number) => (avoid.get(i) ?? -1) <= run.time;
  let stuck = 0;
  let hadLight = true;
  let wasDark = false;
  let want = -2;
  /** Lamps in a row that no quarter needed: after a few, even a newcomer looks at the map. */
  let astray = 0;
  let homeward = false;
  // hands
  let yaw = NaN;
  let off = 0;
  let offTo = 0;
  let offIn = 0;
  let pause = 0;
  let whim = false;
  let whimIn = 0;
  // Pushing at a post or a hedge: after a moment anybody steps back and to one side, then to the other.
  let pushing = 0;
  /** Ground really covered, m/s: between a post and a hedge a body keeps some speed and gets nowhere. */
  let pace = 9;
  let was: XZ | null = null;
  let aside = 0;
  let side = 1;
  let from = -1;
  let at = -1;

  /** Next lamp on the way to the nearest one that is wanted, going from lamp to lamp. */
  const along = (s: PlayerState, ok: (i: number) => boolean): number => {
    const start = nearest(s, (i) => segmentClear(col, here(s), lamps[i]!.pass, RIDER * 0.8));
    const at = start >= 0 ? start : nearest(s, () => true);
    const { dist: d } = ways.from(at);
    let best = -1;
    lamps.forEach((_, i) => {
      if (ok(i) && (best < 0 || d[i]! < d[best]!)) best = i;
    });
    if (best < 0) return -1;
    const row = ways.between(at, best);
    // Lamps already beside the rider are behind them.
    return row.find((i) => Math.hypot(lamps[i]!.x - s.x, lamps[i]!.z - s.z) > TUNE.reach) ?? best;
  };
  const go = (s: PlayerState, to: XZ) => f.set(way(field, here(s), to, RIDER, noise()));
  const beside = (i: number): XZ => {
    const p = lamps[i]!.pass;
    if (id !== 'newcomer') return p;
    // Anywhere between brushing the post and well across the walk.
    const k = rnd() * 2.6;
    const l = lamps[i]!;
    const d = Math.hypot(p[0] - l.x, p[1] - l.z) || 1;
    const q: XZ = [p[0] + ((p[0] - l.x) / d) * k, p[1] + ((p[1] - l.z) / d) * k];
    return segmentClear(col, p, q, RIDER) ? q : p;
  };

  function choose(s: PlayerState, run: Run, light: number): void {
    homeward = false;
    if (light <= 0) {
      want = nearest(s, (i) => lit(run, i));
      if (want >= 0) go(s, lamps[want]!.pass);
      return;
    }
    if (run.called) {
      homeward = true;
      go(s, goal);
      return;
    }
    if (id === 'newcomer') {
      let best = Infinity;
      want = -1;
      const v = Math.hypot(s.vx, s.vz) > 1 ? bearing(s.vx, s.vz) : s.yaw;
      lamps.forEach((l, i) => {
        const d = Math.hypot(l.x - s.x, l.z - s.z);
        if (d > 90 || lit(run, i) || !open(run, i) || (astray >= 3 && !asleep(run, i))) return;
        const turn = Math.abs(wrapAngle(bearing(l.x - s.x, l.z - s.z) - v));
        const c = d * (1 + 1.1 * turn) * (0.85 + 0.3 * rnd()) * (asleep(run, i) ? 1 : 2.4);
        if (turn < 1.7 && c < best && segmentClear(col, here(s), l.pass, 0.05)) {
          best = c;
          want = i;
        }
      });
      if (want < 0) {
        // Nothing in sight: stop, look at the map, make for the nearest quarter that is still dark.
        pause = 0.4 + rnd() * 1.2;
        want = along(s, (i) => asleep(run, i) && rnd() < 0.7);
      } else astray = asleep(run, want) ? 0 : astray + 1;
    } else want = along(s, (i) => asleep(run, i));
    go(s, want >= 0 ? beside(want) : goal);
  }

  if (plan) f.set(plan.line);
  let planned = plan !== undefined;
  /** What was left of the plan when the light went out. */
  let later: XZ[] | null = null;
  /** Meters of line from here to the next lamp's reach. The good rider knows where the lamps are. */
  let spans: [number, number][] = [];
  let spansOf: XZ[] | null = null;
  let whole = 0;
  const toLamp = (): number => {
    if (spansOf !== f.line) {
      spansOf = f.line;
      spans = lights(field, f.line).spans;
      whole = polylineLength(f.line);
    }
    const at = whole - f.left();
    let best = 200;
    for (const [a, b] of spans) if (b > at) best = Math.min(best, Math.max(0, a - at));
    return best;
  };
  return {
    id,
    command(s, run, dt) {
      const cmd = emptyCommand(s.yaw);
      const me = run.carriers[ME]!;
      const speed = Math.hypot(s.vx, s.vz);
      pace += ((was ? Math.hypot(s.x - was[0], s.z - was[1]) / dt : 9) - pace) * Math.min(1, dt * 4);
      was = here(s);
      stuck = pace < 0.7 && pause <= 0 ? stuck + dt : 0;
      if (hadLight && me.light <= 0 && want >= 0) avoid.set(want, run.time + 60);
      const lost = hadLight && me.light <= 0;
      hadLight = me.light > 0;

      if (id === 'wander') {
        if (at < 0 || f.left() < 2.5 || stuck > 2) {
          if (at < 0 || stuck > 2) at = nearestNode(g, s.x, s.z);
          const line: XZ[] = [here(s), [g.x[at]!, g.z[at]!]];
          for (let k = 0; k < 6; k++) {
            const next = g.next[at]!.filter((e) => e.to !== from);
            const e = next[Math.floor(rnd() * next.length)] ?? g.next[at]![0]!;
            from = at;
            at = e.to;
            line.push([g.x[at]!, g.z[at]!]);
          }
          f.set(line);
          stuck = 0;
        }
      } else if (planned) {
        // The plan holds until the line is ridden. If the light is lost: fetch it, come back, ride on.
        if (lost) {
          later = f.rest();
          choose(s, run, 0);
        } else if (later && me.light > 0) {
          f.set([...way(field, here(s), later[0]!), ...later.slice(1)]);
          later = null;
        } else if (stuck > 2.5) {
          const rest = f.rest();
          f.set([...way(field, here(s), rest[1] ?? rest[0]!), ...rest.slice(2)]);
          stuck = 0;
        } else if (f.left() < 2) planned = false;
      }
      if (id !== 'wander' && !planned) {
        const beside = want >= 0 && Math.hypot(lamps[want]!.x - s.x, lamps[want]!.z - s.z) < TUNE.reach && (me.light <= 0 || lit(run, want));
        const relit = me.light > 0 && wasDark;
        wasDark = me.light <= 0;
        if (want === -2 || lost || relit || beside || stuck > 2.5 || f.left() < 1.5 || (run.called && !homeward)) {
          if (stuck > 2.5 && want >= 0) avoid.set(want, run.time + 40);
          stuck = 0;
          choose(s, run, me.light);
        }
      }

      const clumsy = id === 'newcomer';
      const [look, care] = clumsy ? [0.5, 1.12] : TRIES[id === 'good' ? (seed - 1) % TRIES.length : 0]!;
      const { yaw: aim, safe } = f.steer(s, dt, look, care);
      if (clumsy) {
        offIn -= dt;
        if (offIn <= 0) {
          offIn = 0.5 + rnd() * 1.2;
          offTo = (rnd() - 0.5) * 0.24;
        }
        off += (offTo - off) * Math.min(1, dt * 3);
        // Late hands: the view follows what the rider wants with a lag.
        yaw = Number.isNaN(yaw) ? aim : wrapAngle(yaw + wrapAngle(aim + off - yaw) * Math.min(1, dt * 6));
        whimIn -= dt;
        if (whimIn <= 0) {
          whimIn = 2 + rnd() * 5;
          whim = rnd() < 0.4;
        }
      } else yaw = aim;
      cmd.yaw = yaw;
      pause -= dt;
      aside -= dt;
      pushing = pace < 0.7 && pause <= 0 && aside <= 0 ? pushing + dt : 0;
      if (pushing > 1.6) {
        aside = 0.9 + 0.5 * rnd();
        side = -side;
        pushing = 0;
      }
      if (aside > 0) {
        cmd.yaw = wrapAngle(yaw + side * 2);
        cmd.moveZ = 1;
        return cmd;
      }
      cmd.moveZ = pause > 0 ? 0 : speed > safe + 0.8 ? -1 : speed > safe ? 0 : 1;
      if (id === 'walker') cmd.run = true;
      else if (id === 'good') {
        // Sprint where the light in hand reaches the next lamp on the line even at full speed.
        cmd.run = safe > RIDE.cruise.to + 1 && (run.called || me.light - 0.12 > (burn(RIDE.sprint.to) * toLamp()) / RIDE.sprint.to);
      } else if (clumsy) cmd.run = whim && me.light > 0.35;
      return cmd;
    },
  };
}

/** Back into the saddle after a fall; and out of it for a moment when wedged somewhere the bike cannot turn, as the R key does. */
export class Saddle {
  private afoot = 0;
  private wedged = 0;
  /** Call once per step. */
  keep(s: PlayerState, world: PlayerWorld): void {
    if (isRiding(s)) {
      this.afoot = 0;
      this.wedged = Math.hypot(s.vx, s.vz) < 0.3 ? this.wedged + 1 : 0;
      if (this.wedged > 300) switchVehicle(s, world, 'ride');
      return;
    }
    this.wedged = 0;
    this.afoot++;
    if (this.afoot > 90 && this.afoot % 30 === 0) switchVehicle(s, world, 'ride');
  }
}

export interface Outcome {
  run: Run;
  state: PlayerState;
  events: RunEvent[];
  /** Times each quarter was joined. */
  joins: number[];
  outs: { t: number; x: number; z: number }[];
  bumps: { t: number; x: number; z: number; strength: number }[];
  offs: number;
  track: number[];
}

/** One whole ride. `limit` in seconds of the simulation. */
export function play(id: RiderId, seed: number, field: Field, world: PlayerWorld, ways: LampWays, limit: number, plan?: Plan): Outcome {
  const [x, z] = field.lamps[field.home]!.pass;
  const next = plan?.line[1] ?? field.goal.door;
  const s = createPlayerState({ x, z, y: world.groundAt(x, z), yaw: bearing(next[0] - x, next[1] - z) });
  const wheels = id !== 'walker';
  if (wheels) switchVehicle(s, world, 'ride');
  const run = createRun(field, ME, bodyOf(s));
  const rider = createRider(id, field, ways, seed, id === 'good' ? plan : undefined);
  const out: Outcome = { run, state: s, events: [], joins: [], outs: [], bumps: [], offs: 0, track: [] };
  let heard = s.ride?.events.at(-1)?.n ?? 0;
  const saddle = new Saddle();
  for (let i = 0; i < limit * 60 && run.done < 0; i++) {
    stepPlayer(s, rider.command(s, run, FIXED_DT), world, FIXED_DT);
    for (const e of s.ride?.events ?? []) {
      if (e.n <= heard) continue;
      heard = e.n;
      if (e.kind === 'crash') out.bumps.push({ t: run.time, x: s.x, z: s.z, strength: e.strength });
      if (e.kind === 'dismount') out.offs++;
    }
    if (wheels) saddle.keep(s, world);
    for (const e of stepRun(run, { [ME]: bodyOf(s) }, field, FIXED_DT)) {
      out.events.push(e);
      if (e.type === 'join') out.joins.push(run.time);
      if (e.type === 'out') out.outs.push({ t: run.time, x: s.x, z: s.z });
    }
    if (i % 12 === 0) out.track.push(Math.round(s.x * 10) / 10, Math.round(s.z * 10) / 10);
  }
  return out;
}

/** What somebody rides who has done it a few times: the best of the good rider's tries, fewest lines first, then time. */
export function practice(field: Field, world: PlayerWorld, ways: LampWays, limit: number, plan: Plan): { best: Outcome; seed: number; all: Outcome[] } {
  const all = TRIES.map((_, i) => play('good', i + 1, field, world, ways, limit, plan));
  const rank = (o: Outcome) => (o.run.done < 0 ? 1e6 : 0) + o.run.lines * 1e4 + o.run.done;
  const best = all.reduce((a, b) => (rank(b) < rank(a) ? b : a));
  return { best, seed: all.indexOf(best) + 1, all };
}

export { rideSpeed, polylineLength, TUNE };
