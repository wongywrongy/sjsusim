/**
 * Riders for tuning and for scripted sessions. Each one only returns a PlayerCommand, the same thing a keyboard makes,
 * so what they can do is what a player can do.
 *
 *   good       knows the campus: a planned order of lamps (line.ts), passes them close, eases off before corners
 *   lazy       always the nearest dark lamp, down the middle of the path
 *   newcomer   first time here: goes for dark lamps it can SEE, else for a quarter that is still dark on the map;
 *              steers late and a bit off, passes lamps at any distance, stops to look around, plans nothing
 *   wander     rolls into campus, then turns at random at every junction and never looks for lamps
 */
import type { XZ } from '../../../shared/types';
import type { PlayerWorld } from '../../../src/player/sim';
import { pointInRing } from '../../../src/player/collision';
import { type PlayerCommand, emptyCommand, wrapAngle } from '../../../src/player/state';
import { type Field, distToRings } from './campus';
import { nearestNode, route, segmentClear, straighten } from './graph';
import { GOOD_LINE } from './line';
import { type Run, TUNE } from './rules';

export type BotId = 'good' | 'lazy' | 'newcomer' | 'wander';
export interface Bot {
  id: BotId;
  command(r: Run, dt: number): PlayerCommand;
}

const bearing = (dx: number, dz: number) => Math.atan2(dx, -dz);

export function seeded(seed: number): () => number {
  let s = (seed * 2654435761) >>> 0 || 1;
  return () => {
    s ^= s << 13;
    s >>>= 0;
    s ^= s >>> 17;
    s ^= s << 5;
    s >>>= 0;
    return s / 4294967296;
  };
}

/** Keeps a rider on a polyline: a marker runs along it with the rider, and the rider aims a little ahead of it. */
class Follower {
  line: XZ[] = [];
  private i = 0;
  private t = 0;
  private still = 0;

  set(line: XZ[]): void {
    this.line = line.filter((p, i) => i === 0 || Math.hypot(p[0] - line[i - 1]![0], p[1] - line[i - 1]![1]) > 0.05);
    this.i = 0;
    this.t = 0;
    this.still = 0;
  }

  private seg(i: number): { ax: number; az: number; ex: number; ez: number; len: number } {
    const [ax, az] = this.line[i]!;
    const [bx, bz] = this.line[i + 1]!;
    return { ax, az, ex: bx - ax, ez: bz - az, len: Math.hypot(bx - ax, bz - az) };
  }

  /** Move the marker to the nearest point of the stretch being ridden; a corner counts as taken once it is close. */
  private advance(r: Run, dt: number): void {
    const i0 = this.i;
    const t0 = this.t;
    while (this.i < this.line.length - 1) {
      const s = this.seg(this.i);
      const t = Math.max(this.t, Math.min(1, ((r.x - s.ax) * s.ex + (r.z - s.az) * s.ez) / (s.len * s.len)));
      this.t = t;
      const endD = Math.hypot(s.ax + s.ex - r.x, s.az + s.ez - r.z);
      if (this.i < this.line.length - 2 && (t >= 1 || endD < 1.4 + r.speed * 0.16)) {
        this.i++;
        this.t = 0;
      } else break;
    }
    // Circling a point it can't hit: call it hit.
    this.still = this.i === i0 && this.t - t0 < 0.002 ? this.still + dt : 0;
    if (this.still > 1.6 && this.i < this.line.length - 2) {
      this.i++;
      this.t = 0;
      this.still = 0;
    }
  }

  /** The point `ahead` meters further along; never past a corner that turns back on itself. */
  private at(ahead: number, wholeWay = false): XZ {
    let i = this.i;
    let t = this.t;
    while (i < this.line.length - 1) {
      const s = this.seg(i);
      const left = s.len * (1 - t);
      const last = i === this.line.length - 2;
      let sharp = false;
      if (!last && !wholeWay) {
        const n = this.seg(i + 1);
        sharp = (s.ex * n.ex + s.ez * n.ez) / (s.len * n.len || 1) < -0.35;
      }
      if (ahead <= left || last || sharp) {
        const k = Math.min(1, t + ahead / (s.len || 1));
        return [s.ax + s.ex * k, s.az + s.ez * k];
      }
      ahead -= left;
      i++;
      t = 0;
    }
    return this.line[this.line.length - 1] ?? [0, 0];
  }

  left(): number {
    let l = 0;
    for (let i = this.i; i < this.line.length - 1; i++) l += this.seg(i).len * (i === this.i ? 1 - this.t : 1);
    return l;
  }

  steer(r: Run, skill: { look: number; ease: number }, dt: number): { yaw: number; push: number } {
    if (this.line.length < 2) return { yaw: r.heading, push: 0 };
    this.advance(r, dt);
    const [tx, tz] = this.at(2.4 + r.speed * skill.look);
    const yaw = bearing(tx - r.x, tz - r.z);
    // Look further ahead for a corner and arrive at a speed the wheels can hold.
    let push = 1;
    if (skill.ease > 0 && r.speed > 5) {
      const reachD = (r.speed * r.speed) / (2 * TUNE.brake) + r.speed * 0.3;
      const [px, pz] = this.at(reachD, true);
      const [qx, qz] = this.at(reachD + 7, true);
      const bend = Math.hypot(qx - px, qz - pz) < 1 ? 0 : Math.abs(wrapAngle(bearing(qx - px, qz - pz) - r.heading));
      const safe = bend < 0.35 ? 99 : 15.5 - 7.2 * Math.min(1.35, bend) * skill.ease;
      if (r.speed > safe + 1) push = -0.6;
      else if (r.speed > safe) push = 0;
    }
    return { yaw, push };
  }
}

/** A drivable polyline through points: straight where there is room, along footpaths where there isn't. */
export function connect(points: XZ[], field: Field, world: PlayerWorld): XZ[] {
  const g = field.graph;
  const out: XZ[] = [points[0]!];
  for (let i = 1; i < points.length; i++) {
    const a = out[out.length - 1]!;
    const b = points[i]!;
    if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 60 && segmentClear(world.collision, a, b, TUNE.radius + 0.35)) {
      out.push(b);
      continue;
    }
    const way = route(g, nearestNode(g, a[0], a[1]), nearestNode(g, b[0], b[1])) ?? [];
    out.push(...straighten(world.collision, [a, ...way.map((n): XZ => [g.x[n]!, g.z[n]!]), b], TUNE.radius + 0.35).slice(1));
  }
  return out;
}

/** The rideable line through the lamps of a plan. Points are matched to the nearest lamp, so small map changes don't break it. */
export function planLine(plan: XZ[], field: Field, world: PlayerWorld): XZ[] {
  const pts: XZ[] = [[field.start.x, field.start.z]];
  field.lamps.forEach((l) => l.osm && pts.push(pass(l, field, world)));
  for (const [x, z] of plan) {
    let best = field.lamps[0]!;
    for (const l of field.lamps) if (Math.hypot(l.x - x, l.z - z) < Math.hypot(best.x - x, best.z - z)) best = l;
    pts.push(pass(best, field, world));
  }
  pts.push(towerDoor(field, world));
  return connect(pts, field, world);
}

/** Free ground in front of Tower Hall's lawn face. */
export function towerDoor(field: Field, world: PlayerWorld): XZ {
  let best: XZ = [-34, 2];
  let bestD = Infinity;
  for (let a = 0; a < 48; a++) {
    for (const rad of [16, 20, 24, 30]) {
      const x = field.tower.x + Math.sin((a / 48) * 2 * Math.PI) * rad;
      const z = field.tower.z - Math.cos((a / 48) * 2 * Math.PI) * rad;
      const d = distToRings([field.tower.ring], x, z);
      if (d > 2 && d < 6 && world.collision.isFree(x, z, 1.2) && Math.hypot(x + 36, z - 0) < bestD) {
        bestD = Math.hypot(x + 36, z - 0);
        best = [x, z];
      }
    }
  }
  return best;
}

/** Where a good rider passes a lamp: an arm's length off the post, on the path side. `off` = further out, up to the middle. */
function pass(l: { x: number; z: number }, field: Field, world: PlayerWorld, off = 1.15): XZ {
  const g = field.graph;
  const n = nearestNode(g, l.x, l.z);
  let bx = g.x[n]!;
  let bz = g.z[n]!;
  let best = Infinity;
  for (const e of g.next[n]!) {
    const ex = g.x[e.to]! - g.x[n]!;
    const ez = g.z[e.to]! - g.z[n]!;
    const t = Math.max(0, Math.min(1, ((l.x - g.x[n]!) * ex + (l.z - g.z[n]!) * ez) / (ex * ex + ez * ez || 1)));
    const d = Math.hypot(g.x[n]! + ex * t - l.x, g.z[n]! + ez * t - l.z);
    if (d < best) {
      best = d;
      bx = g.x[n]! + ex * t;
      bz = g.z[n]! + ez * t;
    }
  }
  const d = Math.hypot(bx - l.x, bz - l.z);
  if (d < 0.3) return [l.x + 0.9, l.z];
  const k = Math.min(off, d) / d;
  const p: XZ = [l.x + (bx - l.x) * k, l.z + (bz - l.z) * k];
  return world.collision.isFree(p[0], p[1], TUNE.radius + 0.1) ? p : [bx, bz];
}

export function createBot(id: BotId, field: Field, world: PlayerWorld, seed = 1, line: XZ[] = GOOD_LINE): Bot {
  const g = field.graph;
  const f = new Follower();
  const rnd = seeded(seed + 17);

  /** The nearest path node the rider can actually reach in a straight line, not one behind a wall. */
  const onto = (x: number, z: number): number => {
    let best = -1;
    let bestD = Infinity;
    for (let i = 0; i < g.x.length; i++) {
      const d = Math.hypot(g.x[i]! - x, g.z[i]! - z);
      if (d < bestD && d < 60 && segmentClear(world.collision, [x, z], [g.x[i]!, g.z[i]!], TUNE.radius + 0.05)) {
        bestD = d;
        best = i;
      }
    }
    return best >= 0 ? best : nearestNode(g, x, z);
  };
  /** Along the paths from the rider to a point. */
  const wayTo = (r: Run, x: number, z: number, noise = 0): XZ[] => {
    const here: XZ = [r.x, r.z];
    if (Math.hypot(x - r.x, z - r.z) < 34 && segmentClear(world.collision, here, [x, z], TUNE.radius + 0.3)) return [here, [x, z]];
    const from = onto(r.x, r.z);
    const to = onto(x, z);
    const salt = Math.floor(rnd() * 1e6);
    const way = route(g, from, to, noise ? (n) => 1 + noise * (((n * 7919 + salt) % 97) / 97) : undefined) ?? [from];
    return straighten(world.collision, [here, ...way.map((n): XZ => [g.x[n]!, g.z[n]!]), [x, z]], TUNE.radius + 0.3, 45);
  };
  const lengthOf = (line: XZ[]) => {
    let l = 0;
    for (let i = 1; i < line.length; i++) l += Math.hypot(line[i]![0] - line[i - 1]![0], line[i]![1] - line[i - 1]![1]);
    return l;
  };
  const nearestLit = (r: Run): number => {
    let best = -1;
    let bestD = Infinity;
    for (const i of r.order) {
      const d = Math.hypot(field.lamps[i]!.x - r.x, field.lamps[i]!.z - r.z);
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    }
    return best;
  };
  /** The nearest dark lamp of a quarter that still sleeps, or -1. */
  const nearestAsleep = (r: Run): number => {
    let best = -1;
    let bestD = Infinity;
    for (const q of field.quarters) {
      if (r.wokeAt[q]! >= 0) continue;
      for (const i of field.blocks[q]!.lamps) {
        const d = Math.hypot(field.lamps[i]!.x - r.x, field.lamps[i]!.z - r.z);
        if (r.lit[i] === -1 && d < bestD) {
          bestD = d;
          best = i;
        }
      }
    }
    return best;
  };
  const door = towerDoor(field, world);
  /** The middle of the path beside each lamp. */
  const middle = id === 'lazy' ? field.lamps.map((l) => pass(l, field, world, 4.8)) : [];

  // Shared: a lamp the light just failed to reach is left alone for a while.
  const avoid = new Map<number, number>();
  const tooFar = (r: Run, i: number) => (avoid.get(i) ?? -1) > r.time;

  // Shared: getting unstuck. A rider pressed against something for two seconds picks a new way.
  let stuck = 0;
  const isStuck = (r: Run, dt: number) => {
    stuck = r.started && r.speed < 1 ? stuck + dt : 0;
    if (stuck < 2) return false;
    stuck = 0;
    return true;
  };

  if (id === 'good') {
    const plan = planLine(line, field, world);
    f.set(plan);
    let rescue = false;
    return {
      id,
      command(r, dt) {
        const cmd = emptyCommand(r.aim);
        if (r.light <= 0 && !rescue) {
          const i = nearestLit(r);
          if (i >= 0) f.set(wayTo(r, field.lamps[i]!.x, field.lamps[i]!.z));
          rescue = true;
        } else if (rescue && r.light > 0) {
          rescue = false;
          // Pick the plan up again where the dark lamps start.
          let from = plan.length - 1;
          for (let k = 0; k < plan.length; k++) {
            if (field.lamps.some((l, i) => r.lit[i] === -1 && Math.hypot(l.x - plan[k]![0], l.z - plan[k]![1]) < 4)) {
              from = k;
              break;
            }
          }
          f.set([...wayTo(r, plan[from]![0], plan[from]![1]), ...plan.slice(from + 1)]);
        }
        if (isStuck(r, dt)) f.set(wayTo(r, door[0], door[1]));
        if (f.left() < 3 && r.done < 0) {
          // The line is ridden but a quarter still sleeps: fetch its nearest dark lamp, as anyone would, then go home.
          const i = r.called ? -1 : nearestAsleep(r);
          if (i >= 0) f.set(wayTo(r, field.lamps[i]!.x, field.lamps[i]!.z));
          else f.set(wayTo(r, door[0], door[1]));
        }
        const s = f.steer(r, { look: 0.42, ease: 1 }, dt);
        cmd.yaw = s.yaw;
        cmd.moveZ = s.push;
        return cmd;
      },
    };
  }

  if (id === 'lazy') {
    let goal = -2;
    let home = false;
    let wasLit = true;
    return {
      id,
      command(r, dt) {
        const cmd = emptyCommand(r.aim);
        if (wasLit && r.light <= 0 && goal >= 0) avoid.set(goal, r.time + 25);
        wasLit = r.light > 0;
        const done = !home && goal >= 0 && (r.light <= 0 ? false : r.lit[goal] !== -1);
        if (goal === -2 || done || f.left() < 2 || isStuck(r, dt) || (r.light <= 0 && goal >= 0 && r.lit[goal] === -1)) {
          if (r.called) {
            home = true;
            f.set(wayTo(r, door[0], door[1]));
          } else if (r.light <= 0) {
            goal = nearestLit(r);
            if (goal >= 0) f.set(wayTo(r, field.lamps[goal]!.x, field.lamps[goal]!.z));
          } else {
            goal = -1;
            let bestD = Infinity;
            let bestWay: XZ[] | null = null;
            const near = field.lamps
              .map((l, i) => ({ i, d: Math.hypot(l.x - r.x, l.z - r.z) }))
              .filter((c) => r.lit[c.i] === -1 && !tooFar(r, c.i))
              .sort((a, b) => a.d - b.d)
              .slice(0, 5);
            for (const c of near) {
              const way = wayTo(r, middle[c.i]![0], middle[c.i]![1]);
              const d = lengthOf(way);
              if (d < bestD) {
                bestD = d;
                goal = c.i;
                bestWay = way;
              }
            }
            f.set(bestWay ?? wayTo(r, door[0], door[1]));
          }
        }
        const s = f.steer(r, { look: 0.5, ease: 0.8 }, dt);
        cmd.yaw = s.yaw;
        cmd.moveZ = s.push;
        return cmd;
      },
    };
  }

  if (id === 'newcomer') {
    let goal = -2;
    let think = 0;
    let pause = 0;
    let off = 0;
    let offTo = 0;
    let offAt = 0;
    let yaw = field.start.yaw;
    let toTower = false;
    let wasLit = true;
    /** Beside a lamp, anywhere between brushing the post and the far side of the path. */
    const beside = (i: number): XZ => pass(field.lamps[i]!, field, world, 0.9 + rnd() * 4.6);
    const sees = (r: Run, x: number, z: number, range: number) => Math.hypot(x - r.x, z - r.z) < range && segmentClear(world.collision, [r.x, r.z], [x, z], 0.05);
    const choose = (r: Run): void => {
      toTower = false;
      if (r.light <= 0) {
        goal = nearestLit(r);
        if (goal >= 0) f.set(wayTo(r, ...beside(goal), 0.3));
        return;
      }
      if (r.called) {
        toTower = true;
        f.set(wayTo(r, door[0], door[1], 0.5));
        return;
      }
      goal = -1;
      let best = Infinity;
      for (let i = 0; i < field.lamps.length; i++) {
        if (r.lit[i] !== -1 || tooFar(r, i)) continue;
        const l = field.lamps[i]!;
        if (!sees(r, l.x, l.z, 120)) continue;
        const turn = Math.abs(wrapAngle(bearing(l.x - r.x, l.z - r.z) - r.heading));
        if (turn > 1.7) continue;
        const cost = Math.hypot(l.x - r.x, l.z - r.z) * (1 + 1.1 * turn) * (0.85 + 0.3 * rnd());
        if (cost < best) {
          best = cost;
          goal = i;
        }
      }
      if (goal < 0) {
        // Nothing in sight: stop a moment, look at the map, head for a dark lamp of the nearest sleeping quarter.
        pause = Math.max(pause, 0.4 + rnd() * 1.1);
        for (const q of field.quarters) {
          if (r.wokeAt[q]! >= 0) continue;
          for (const i of field.blocks[q]!.lamps) {
            if (r.lit[i] !== -1 || tooFar(r, i)) continue;
            const cost = Math.hypot(field.lamps[i]!.x - r.x, field.lamps[i]!.z - r.z) * (0.75 + 0.5 * rnd());
            if (cost < best) {
              best = cost;
              goal = i;
            }
          }
        }
      }
      if (goal >= 0) f.set(wayTo(r, ...beside(goal), 0.5));
      else f.set(wayTo(r, door[0], door[1], 0.5));
    };
    return {
      id,
      command(r, dt) {
        const cmd = emptyCommand(r.aim);
        if (wasLit && r.light <= 0 && goal >= 0) avoid.set(goal, r.time + 25);
        wasLit = r.light > 0;
        think -= dt;
        pause -= dt;
        offAt -= dt;
        if (offAt <= 0) {
          offAt = 0.5 + rnd() * 1.2;
          offTo = (rnd() - 0.5) * 0.3;
        }
        off += (offTo - off) * Math.min(1, dt * 3);
        const reached = !toTower && goal >= 0 && ((r.light > 0 && r.lit[goal] !== -1 && think <= 0) || (r.light <= 0 && r.lit[goal] === -1));
        if (goal === -2 || reached || isStuck(r, dt) || f.left() < 2 || (r.called && !toTower && r.light > 0)) {
          choose(r);
          think = 0.25;
        }
        const s = f.steer(r, { look: 0.55, ease: 0.55 }, dt);
        // Late hands: the view follows what the rider wants with a lag.
        yaw = wrapAngle(yaw + wrapAngle(s.yaw + off - yaw) * Math.min(1, dt * 5.5));
        cmd.yaw = yaw;
        cmd.moveZ = pause > 0 ? (r.speed > 3 ? 0 : 0) : s.push;
        return cmd;
      },
    };
  }

  // wander: only on campus, so the comparison is about aimlessness and not about leaving
  let at = -1;
  let from = -1;
  const gate = field.lamps.filter((l) => l.osm).pop() ?? field.start;
  return {
    id,
    command(r, dt) {
      const cmd = emptyCommand(r.aim);
      if (at < 0) {
        at = nearestNode(g, gate.x, gate.z);
        f.set(wayTo(r, g.x[at]!, g.z[at]!));
      } else if (isStuck(r, dt)) {
        at = onto(r.x, r.z);
        from = -1;
        f.set([[r.x, r.z], [g.x[at]!, g.z[at]!]]);
        cmd.moveZ = -1;
        return cmd;
      } else if (f.left() < 2.5) {
        const line: XZ[] = [[r.x, r.z], [g.x[at]!, g.z[at]!]];
        for (let k = 0; k < 6; k++) {
          const inside = g.next[at]!.filter((e) => pointInRing(field.outline, g.x[e.to]!, g.z[e.to]!));
          if (inside.length === 0) {
            // Off campus after all: back to the gate.
            at = nearestNode(g, gate.x, gate.z);
            line.splice(1, line.length, ...wayTo(r, g.x[at]!, g.z[at]!).slice(1));
            break;
          }
          const onward = inside.filter((e) => e.to !== from);
          const pick = onward.length ? onward[Math.floor(rnd() * onward.length)]! : inside[0]!;
          from = at;
          at = pick.to;
          line.push([g.x[at]!, g.z[at]!]);
        }
        f.set(line);
      }
      const s = f.steer(r, { look: 0.45, ease: 0.7 }, dt);
      cmd.yaw = s.yaw;
      cmd.moveZ = s.push;
      return cmd;
    },
  };
}
