/** The bike on small worlds with known shapes. The real campus is ridden in labs/ride/campus.suite.ts. */
import { describe, expect, it } from 'vitest';
import type { XZ } from '../../shared/types';
import { setMode, stepPlayer } from '../player/sim';
import { FIXED_DT, PLAYER, type PlayerState, createPlayerState, emptyCommand, wrapAngle } from '../player/state';
import { findStairs, getOff, getOn, restWheel } from './physics';
import { type RideEvent, rideSpeed } from './state';
import { DEG, Probe, energy, makeWorld, random, rider, run } from './testing';
import { RIDE } from './tuning';

const NORTH = 0;
const EAST = 90 * DEG;
const go = { moveZ: 1 };

/** All events of a run, in order, without repeats. */
function eventsOf(s: PlayerState, seen: RideEvent[]): void {
  const last = seen[seen.length - 1]?.n ?? 0;
  for (const e of s.ride?.events ?? []) if (e.n > last) seen.push(e);
}

/** Seconds of pedalling from a standstill until this speed. */
function timeTo(speed: number, sprint = false): number {
  const w = makeWorld();
  const s = rider(w, 0, 150, NORTH);
  for (let i = 0; i < 60 * 40; i++) {
    stepPlayer(s, { ...emptyCommand(), moveZ: 1, run: sprint }, w);
    if (rideSpeed(s) >= speed) return i / 60;
  }
  return Infinity;
}

describe('pace', () => {
  it('cruises at 8 m/s, sprints at 11, and is clearly faster than running', () => {
    const w = makeWorld();
    w.bounds = { minX: -2000, minZ: -2000, maxX: 2000, maxZ: 2000 };
    const cruise = rideSpeed(run(rider(w, 0, 0, NORTH), w, 60, go));
    const sprint = rideSpeed(run(rider(w, 0, 0, NORTH), w, 60, { moveZ: 1, run: true }));
    expect(cruise).toBeGreaterThan(7.8);
    expect(cruise).toBeLessThan(8.3);
    expect(sprint).toBeGreaterThan(10.8);
    expect(sprint).toBeLessThan(11.4);
    expect(cruise).toBeGreaterThan(PLAYER.runSpeed * 1.3);
  });

  it('gets going quickly', () => {
    expect(timeTo(3)).toBeLessThan(1.1);
    expect(timeTo(6)).toBeLessThan(3.2);
    expect(timeTo(7.5)).toBeLessThan(6);
    expect(timeTo(10, true)).toBeLessThan(10);
  });

  it('coasts far on concrete, less on brick, and grass pulls it to a stop', () => {
    const coast = (surface: 'concrete' | 'brick' | 'grass' | 'mulch') => {
      const w = makeWorld(undefined, surface);
      const s = rider(w, 0, 190, NORTH, 8);
      run(s, w, 12, {});
      return { way: 190 - s.z, speed: rideSpeed(s) };
    };
    const concrete = coast('concrete');
    expect(concrete.way).toBeGreaterThan(70);
    expect(concrete.speed).toBeGreaterThan(4.5);
    expect(coast('brick').way).toBeLessThan(concrete.way - 1);
    const grass = coast('grass');
    expect(grass.speed).toBe(0);
    expect(grass.way).toBeGreaterThan(12);
    expect(grass.way).toBeLessThan(30);
    expect(coast('mulch').way).toBeLessThan(grass.way);
  });

  it('pedals slower on grass than a runner runs', () => {
    const w = makeWorld(undefined, 'grass');
    const v = rideSpeed(run(rider(w, 0, 150, NORTH), w, 25, go));
    expect(v).toBeGreaterThan(4);
    expect(v).toBeLessThan(PLAYER.runSpeed);
  });

  it('brakes hard, holds still, then backs up slowly if you keep braking', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 8);
    let stop = -1;
    run(s, w, 5, (p, t) => {
      if (stop < 0 && rideSpeed(p) === 0) stop = t;
      return { moveZ: -1 };
    });
    expect(stop).toBeGreaterThan(1.2);
    expect(stop).toBeLessThan(1.6);
    expect(rideSpeed(s)).toBeCloseTo(-RIDE.paddleSpeed, 1);
    run(s, w, 1, {});
    expect(rideSpeed(s)).toBe(0);
  });
});

describe('carving', () => {
  it('leans into a turn as much as physics asks for, never more than the limit', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 8);
    const probe = new Probe(w);
    run(s, w, 2, { moveZ: 1, moveX: 1 }, probe);
    const v = rideSpeed(s);
    const r = s.ride!;
    const turn = r.keyTurn + r.viewTurn;
    expect(turn).toBeCloseTo((RIDE.carve * RIDE.gravity) / v, 1);
    expect(r.lean).toBeCloseTo(Math.atan((v * turn) / RIDE.gravity), 2);
    expect(probe.maxLeanDeg).toBeGreaterThan(33);
    expect(probe.maxLeanDeg).toBeLessThanOrEqual(40);
  });

  it('turns left and right alike', () => {
    const w = makeWorld();
    const end = (k: number) => {
      const s = rider(w, 0, 0, NORTH, 6);
      run(s, w, 1.5, { moveZ: 1, moveX: k });
      return s;
    };
    const a = end(1);
    const b = end(-1);
    expect(a.x).toBeCloseTo(-b.x, 9);
    expect(a.z).toBeCloseTo(b.z, 9);
    expect(a.ride!.lean).toBeCloseTo(-b.ride!.lean, 9);
  });

  it('goes where you look while pedalling, without weaving', () => {
    const w = makeWorld();
    for (const deg of [10, 45, 90, -120]) {
      const s = rider(w, 0, 0, NORTH, 7);
      let past = 0;
      run(s, w, 6, (p) => {
        past = Math.max(past, -Math.sign(deg) * wrapAngle(deg * DEG - p.ride!.heading));
        return { moveZ: 1, yaw: deg * DEG };
      });
      expect(Math.abs(wrapAngle(s.ride!.heading - deg * DEG)) / DEG, `${deg}`).toBeLessThan(0.3);
      expect(past / DEG, `overshoot at ${deg}`).toBeLessThan(2.5);
    }
  });

  it('hands off, runs straight while you look around', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 7);
    run(s, w, 0.5, go);
    run(s, w, 3, (_, t) => ({ yaw: Math.sin(t * 2) * 2 }));
    expect(Math.abs(s.ride!.heading)).toBeLessThan(1e-9);
    expect(Math.abs(s.x)).toBeLessThan(1e-9);
  });

  it('finishes the turn it was asked for when you stop pedalling halfway', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 7);
    run(s, w, 0.4, { moveZ: 1, yaw: 60 * DEG });
    expect(s.ride!.heading / DEG).toBeLessThan(40);
    run(s, w, 3, { yaw: 60 * DEG });
    expect(s.ride!.heading / DEG).toBeGreaterThan(58);
    expect(s.ride!.heading / DEG).toBeLessThan(62);
  });

  it('turns on the spot when standing still, in under two seconds for half a turn', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH);
    run(s, w, 1.8, { moveX: 1 });
    expect(Math.abs(s.ride!.heading) > 150 * DEG || s.ride!.heading < 0).toBe(true);
    expect(Math.hypot(s.x, s.z)).toBeLessThan(1e-9);
    expect(rideSpeed(s)).toBe(0);
  });

  it('makes a U-turn inside a 12 m wide paseo by looking back', () => {
    const w = makeWorld();
    w.collision.addWall([-6, -200], [-6, 200]);
    w.collision.addWall([6, -200], [6, 200]);
    const s = rider(w, -3, 0, NORTH, 8);
    const seen: RideEvent[] = [];
    run(s, w, 5, (p) => {
      eventsOf(p, seen);
      return { moveZ: 1, yaw: 175 * DEG };
    }, new Probe(w));
    expect(Math.abs(wrapAngle(s.ride!.heading - 175 * DEG)) / DEG).toBeLessThan(3);
    expect(seen.filter((e) => e.kind === 'crash')).toEqual([]);
  });
});

describe('getting on and off', () => {
  it('keeps the running speed, on the same spot, in the same step', () => {
    const w = makeWorld();
    const s = createPlayerState({ yaw: EAST });
    run(s, w, 1.5, { moveZ: 1, run: true, yaw: EAST });
    const { x, z, vx } = s;
    expect(vx).toBeGreaterThan(5.9);
    expect(getOn(s, w)).toBe(true);
    expect([s.x, s.z]).toEqual([x, z]);
    expect(rideSpeed(s)).toBeCloseTo(vx, 9);
    expect(s.mode).toBe('ride');
    run(s, w, 0.5, { moveZ: 1, yaw: EAST });
    expect(rideSpeed(s)).toBeGreaterThan(vx);
  });

  it('runs out the speed after hopping off instead of stopping dead', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 8);
    getOff(s, w);
    expect(s.mode).toBe('runout');
    expect(Math.hypot(s.vx, s.vz)).toBeCloseTo(8, 9);
    let worst = 0;
    let before = 8;
    run(s, w, 2, (p) => {
      const v = Math.hypot(p.vx, p.vz);
      if (p.mode === 'runout') worst = Math.max(worst, (before - v) * 60);
      before = v;
      return {};
    });
    expect(worst).toBeLessThan(RIDE.runOut + 0.1);
    expect(s.mode).toBe('walk');
    expect(-s.z).toBeGreaterThan(3);
    expect(-s.z).toBeLessThan(6);
  });

  it('hands over to running at running speed', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, NORTH, 8);
    getOff(s, w);
    let slowest = 9;
    run(s, w, 2, (p) => {
      slowest = Math.min(slowest, Math.hypot(p.vx, p.vz));
      return { moveZ: 1, run: true };
    });
    expect(s.mode).toBe('walk');
    expect(slowest).toBeGreaterThan(5.9);
  });

  it('gets on beside a wall by turning the bike to where it fits, and refuses in a gap that is too tight', () => {
    const w = makeWorld();
    w.collision.addWall([-10, -0.5], [10, -0.5]);
    const s = createPlayerState({ yaw: NORTH });
    expect(getOn(s, w)).toBe(true);
    expect(Math.abs(s.ride!.heading) / DEG).toBeGreaterThan(60);
    new Probe(w).check(s, 'beside the wall');

    const box = makeWorld();
    const c = 0.45;
    const ring: XZ[] = [[-c, -c], [c, -c], [c, c], [-c, c]];
    ring.forEach((p, i) => box.collision.addWall(p, ring[(i + 1) % 4]!));
    const t = createPlayerState();
    expect(getOn(t, box)).toBe(false);
    expect(t.mode).toBe('walk');
    setMode(t, 'ride', box);
    expect(t.mode).toBe('walk');
  });

  it('leaves the bike standing beside the player, outside walls', () => {
    const w = makeWorld();
    w.collision.addWall([0.6, -50], [0.6, 50]);
    const s = rider(w, 0, 0, NORTH, 4);
    getOff(s, w);
    const rest = s.ride!.rest!;
    expect(rest.x).toBeLessThan(0);
    expect(w.collision.isFree(rest.x, rest.z, 0.2)).toBe(true);
    expect(rest.z).toBeLessThan(0);
  });

  it('gets on in the middle of a jump and lands riding', () => {
    const w = makeWorld();
    const s = createPlayerState({ yaw: NORTH });
    run(s, w, 1, { moveZ: 1, run: true });
    run(s, w, 0.15, { moveZ: 1, run: true, jump: true });
    expect(s.grounded).toBe(false);
    const y = s.y;
    expect(getOn(s, w)).toBe(true);
    expect(s.y).toBe(y);
    run(s, w, 1.5, go, new Probe(w));
    expect(s.grounded).toBe(true);
    expect(s.y).toBe(0);
  });
});

describe('curbs, steps and slopes', () => {
  const curbUp = () => makeWorld((_, z) => (z < 0 ? 0.14 : 0));
  const curbDown = () => makeWorld((_, z) => (z < 0 ? 0 : 0.14));

  it('a wheel meets a curb before its axle does, and rolls over the edge smoothly', () => {
    const w = curbUp();
    const at = (z: number) => restWheel(w, 0, z, 0, -1, { y: 0, ahead: 0, behind: 0 }).y;
    expect(at(0.3)).toBe(0);
    expect(at(0.15)).toBeGreaterThan(0.08);
    expect(at(0.15)).toBeLessThan(0.13);
    expect(at(0)).toBeCloseTo(0.14, 2);
    let before = at(0.29);
    for (let z = 0.29; z > 0; z -= 0.005) {
      expect(at(z)).toBeGreaterThanOrEqual(before - 0.004);
      expect(at(z) - before).toBeLessThan(0.02);
      before = at(z);
    }
  });

  it.each([1.5, 3, 5, 8, 11])('rides up a curb at %s m/s: slower, on the bike, on top', (speed) => {
    const w = curbUp();
    const s = rider(w, 0, 4, NORTH, speed);
    const probe = new Probe(w);
    const seen: RideEvent[] = [];
    let high = 0;
    run(s, w, 3, (p) => {
      eventsOf(p, seen);
      high = Math.max(high, p.y);
      return go;
    }, probe);
    expect(s.mode).toBe('ride');
    expect(s.z).toBeLessThan(-3);
    expect(s.y).toBeCloseTo(0.14, 3);
    expect(seen.some((e) => e.kind === 'bump')).toBe(true);
    expect(high).toBeLessThan(0.14 + 0.14);
  });

  it('a curb costs speed when coasting, but not much at riding speed', () => {
    const w = curbUp();
    const s = rider(w, 0, 3, NORTH, 8);
    run(s, w, 1, {});
    expect(rideSpeed(s)).toBeLessThan(7.4);
    expect(rideSpeed(s)).toBeGreaterThan(6);
  });

  it('coasting too slowly, it stops at the curb; pedalling from there gets over it', () => {
    const w = curbUp();
    const s = rider(w, 0, 2.5, NORTH, 1.2);
    run(s, w, 4, {}, new Probe(w));
    expect(rideSpeed(s)).toBe(0);
    expect(s.z).toBeGreaterThan(0.5);
    run(s, w, 3, go, new Probe(w));
    expect(s.mode).toBe('ride');
    expect(s.z).toBeLessThan(-1);
  });

  it.each([1, 4, 8])('rolls down a curb at %s m/s and keeps its speed', (speed) => {
    const w = curbDown();
    const s = rider(w, 0, 2, NORTH, speed);
    const probe = new Probe(w);
    run(s, w, 3 / speed + 0.8, go, probe);
    expect(s.mode).toBe('ride');
    expect(s.y).toBe(0);
    expect(s.ride!.frontY).toBe(0);
    expect(rideSpeed(s)).toBeGreaterThan(speed * 0.95);
  });

  it('a hop clears a curb without losing speed', () => {
    const w = curbUp();
    const s = rider(w, 0, 4, NORTH, 7);
    run(s, w, 1.2, (p) => ({ jump: p.z < 2.0 }));
    expect(s.z).toBeLessThan(-3);
    expect(rideSpeed(s)).toBeGreaterThan(6.4);
  });

  // 12 steps of 16 cm on 30 cm treads, going up to the north from z = 0.
  const flight = (z: number) => 0.16 * Math.max(0, Math.min(12, Math.ceil(-z / 0.3)));

  it('sees a flight of stairs coming', () => {
    const w = makeWorld((_, z) => flight(z));
    expect(findStairs(w, 0, 5, 0, -1, 8).up).toBeCloseTo(5.1, 1);
    expect(findStairs(w, 0, 5, 0, -1, 3).up).toBe(-1);
    expect(findStairs(w, 0, -6, 0, 1, 8).down).toBeCloseTo(2.7, 1);
    expect(findStairs(curbUp(), 0, 5, 0, -1, 8)).toEqual({ up: -1, down: -1 });
  });

  it.each([2, 5, 8, 11])('at stairs going up it slows from %s m/s, the rider steps off and walks up', (speed) => {
    const w = makeWorld((_, z) => flight(z));
    const s = rider(w, 0, 16, NORTH, speed);
    const seen: RideEvent[] = [];
    let hardest = 0;
    let before = speed;
    run(s, w, 9, (p) => {
      eventsOf(p, seen);
      const v = Math.hypot(p.vx, p.vz);
      if (p.mode === 'ride') hardest = Math.max(hardest, (before - v) * 60);
      before = v;
      return { moveZ: 1, run: speed > 8 };
    }, new Probe(w));
    const off = seen.find((e) => e.kind === 'dismount');
    expect(off?.reason).toBe('stairs');
    expect(off!.speed).toBeLessThan(3.3);
    expect(hardest).toBeLessThan(6.5);
    expect(seen.some((e) => e.kind === 'crash')).toBe(false);
    expect(s.mode).toBe('walk');
    expect(s.y).toBeCloseTo(12 * 0.16, 6);
    expect(s.ride!.rest!.z).toBeGreaterThan(-0.4);
  });

  it.each([1, 4, 8])('rolls down stairs from %s m/s at a safe pace and rides on', (speed) => {
    const w = makeWorld((_, z) => flight(-z - 5) - 0);
    // Heights rise to the south from z = -5 on, so riding north goes down.
    const s = rider(w, 0, 4, NORTH, speed);
    expect(s.y).toBeCloseTo(12 * 0.16, 6);
    let fastest = 0;
    run(s, w, 7, (p) => {
      if (p.y > 0.2 && p.y < 1.7) fastest = Math.max(fastest, rideSpeed(p));
      return go;
    }, new Probe(w));
    expect(s.mode).toBe('ride');
    expect(s.y).toBe(0);
    expect(fastest).toBeLessThan(RIDE.stairSpeed + 0.8);
  });

  it('treats a high ledge as a wall, then lets the rider climb it on foot', () => {
    const w = makeWorld((_, z) => (z < 0 ? 0.6 : 0));
    const s = rider(w, 0, 8, NORTH, 8);
    const seen: RideEvent[] = [];
    run(s, w, 4, (p) => {
      eventsOf(p, seen);
      return go;
    }, new Probe(w));
    expect(seen.some((e) => e.kind === 'crash')).toBe(true);
    expect(seen.find((e) => e.kind === 'dismount')?.reason).toBe('blocked');
    expect(s.y).toBe(0.6);
  });

  it('can turn away from a ledge while still pedalling', () => {
    const w = makeWorld((_, z) => (z < 0 ? 0.6 : 0));
    const s = rider(w, 0, 1.6, NORTH);
    let away = 0;
    run(s, w, 3, (p) => {
      away = Math.max(away, Math.hypot(p.x, p.z - 1.6));
      return { moveZ: 1, moveX: 1, yaw: NORTH };
    });
    expect(s.mode).toBe('ride');
    expect(away).toBeGreaterThan(2);
  });

  it('drops off a 1.5 m wall, lands and rides on', () => {
    const w = makeWorld((_, z) => (z < 0 ? 0 : 1.5));
    const s = rider(w, 0, 5, NORTH, 6);
    const seen: RideEvent[] = [];
    run(s, w, 3, (p) => {
      eventsOf(p, seen);
      return go;
    }, new Probe(w));
    expect(s.mode).toBe('ride');
    expect(s.y).toBe(0);
    expect(seen.filter((e) => e.kind === 'land').length).toBeGreaterThanOrEqual(1);
    expect(Math.max(...seen.filter((e) => e.kind === 'land').map((e) => e.strength))).toBeGreaterThan(4);
  });

  it('gains speed downhill, loses it uphill, and stays put when let go on a slope', () => {
    const w = makeWorld((_, z) => z * 0.06);
    const down = rider(w, 0, 100, NORTH, 4);
    run(down, w, 6, {});
    expect(rideSpeed(down)).toBeGreaterThan(6.5);
    const up = rider(w, 0, -100, 180 * DEG, 6);
    run(up, w, 3, {});
    expect(rideSpeed(up)).toBeLessThan(4.4);
    run(up, w, 12, {});
    expect(rideSpeed(up)).toBe(0);
    const held = up.z;
    run(up, w, 5, {});
    expect(up.z).toBe(held);
    run(up, w, 20, { ...go, yaw: 180 * DEG });
    expect(rideSpeed(up)).toBeGreaterThan(4);
  });

  it('gives up on a slope that is too steep and hops off', () => {
    const w = makeWorld((_, z) => Math.max(0, -z) * 0.7);
    const s = rider(w, 0, 6, NORTH, 6);
    run(s, w, 6, go, new Probe(w));
    expect(s.mode).toBe('walk');
    expect(s.ride!.events.some((e) => e.kind === 'dismount' && e.reason === 'blocked')).toBe(true);
    expect(s.y).toBeGreaterThan(2);
  });

  it('turns on the spot on a slope without rolling off', () => {
    const w = makeWorld((x, z) => x * 0.08 + z * 0.05);
    const s = rider(w, 0, 0, NORTH);
    run(s, w, 4, { moveX: 1 }, new Probe(w));
    expect(Math.hypot(s.x, s.z)).toBeLessThan(1e-9);
  });
});

describe('walls', () => {
  const wall = () => {
    const w = makeWorld();
    w.collision.addRing('block', [[-40, -20], [40, -20], [40, -10], [-40, -10]]);
    return w;
  };

  it('hits a wall head-on at full speed: stops, bounces a little, stays on the bike and can ride away', () => {
    const w = wall();
    const probe = new Probe(w);
    const s = rider(w, 0, 10, NORTH, 11);
    const seen: RideEvent[] = [];
    let back = 0;
    run(s, w, 4, (p) => {
      eventsOf(p, seen);
      back = Math.min(back, rideSpeed(p));
      return { moveZ: 1, run: true };
    }, probe);
    const crash = seen.filter((e) => e.kind === 'crash');
    expect(crash.length).toBe(1);
    expect(crash[0]!.strength).toBeGreaterThan(9);
    expect(back).toBeLessThan(0);
    expect(back).toBeGreaterThan(-RIDE.maxBounce - 0.01);
    expect(s.mode).toBe('ride');
    // Look away and pedal: gone.
    run(s, w, 3, { ...go, yaw: 150 * DEG }, probe);
    expect(s.z).toBeGreaterThan(-3);
    expect(rideSpeed(s)).toBeGreaterThan(3);
  });

  it.each([10, 20, 35])('glances off at %s degrees, follows the wall and keeps most of its speed', (deg) => {
    const w = wall();
    const probe = new Probe(w);
    const heading = 90 * DEG - deg * DEG;
    const s = rider(w, -30, -9.2 + Math.tan(deg * DEG) * 12, heading, 8);
    // Like the game: the view turns along with what the wall does to the bike.
    let slowest = 9;
    run(s, w, 2.4, (p) => {
      slowest = Math.min(slowest, rideSpeed(p));
      return { yaw: heading + p.ride!.knocked };
    }, probe);
    expect(s.mode).toBe('ride');
    expect(slowest).toBeGreaterThan(8 * Math.cos(deg * DEG) ** 2 - 1.6);
    expect(Math.abs(wrapAngle(s.ride!.heading - EAST)) / DEG).toBeLessThan(25);
    expect(probe.minWall).toBeGreaterThan(0.349);
  });

  it('keeps going when pressed into a wall at an angle, never slower than a walk', () => {
    const w = wall();
    const s = rider(w, -30, -6, 60 * DEG, 8);
    run(s, w, 5, { ...go, yaw: 60 * DEG }, new Probe(w));
    expect(s.mode).toBe('ride');
    expect(rideSpeed(s)).toBeGreaterThan(PLAYER.walkSpeed);
    expect(s.x).toBeGreaterThan(-10);
  });

  it('gets out of a corner', () => {
    const w = makeWorld();
    w.collision.addWall([-20, -5], [5, -5]);
    w.collision.addWall([5, -5], [5, 20]);
    const s = rider(w, 0, 0, 45 * DEG, 8);
    const probe = new Probe(w);
    run(s, w, 2, { ...go, yaw: 45 * DEG }, probe);
    expect(s.mode).toBe('ride');
    run(s, w, 4, { ...go, yaw: -135 * DEG }, probe);
    expect(Math.hypot(s.x - 5, s.z + 5)).toBeGreaterThan(5);
  });

  it('backs out of a dead end too narrow to turn in', () => {
    const w = makeWorld();
    w.collision.addWall([-0.42, -6], [-0.42, 4]);
    w.collision.addWall([0.42, -6], [0.42, 4]);
    w.collision.addWall([-0.42, -6], [0.42, -6]);
    const s = rider(w, 0, 3, NORTH, 3);
    const probe = new Probe(w);
    run(s, w, 5, go, probe);
    expect(s.z).toBeLessThan(-3.5);
    run(s, w, 13, { moveZ: -1 }, probe);
    expect(s.z).toBeGreaterThan(5);
  });

  it('rides through any gap a walker fits through', () => {
    const w = makeWorld();
    w.collision.addWall([-20, 0], [-0.37, 0]);
    w.collision.addWall([0.37, 0], [20, 0]);
    const s = rider(w, 0, 6, NORTH, 7);
    run(s, w, 2, go, new Probe(w));
    expect(s.z).toBeLessThan(-4);
    expect(s.ride!.events.some((e) => e.kind === 'crash')).toBe(false);
  });

  it('cuts a building corner without the frame going through it', () => {
    const w = makeWorld();
    w.collision.addRing('block', [[0, -30], [30, -30], [30, 0], [0, 0]]);
    const s = rider(w, -0.9, 6, NORTH, 4);
    run(s, w, 5, (p) => ({ ...go, moveX: p.z < 0.2 ? 1 : 0 }), new Probe(w));
    expect(s.mode).toBe('ride');
  });

  it('stops at the edge of the map', () => {
    const w = makeWorld();
    const s = rider(w, 0, -190, NORTH, 8);
    run(s, w, 5, go, new Probe(w));
    expect(s.ride!.fz).toBeGreaterThanOrEqual(-200);
    run(s, w, 6, { ...go, yaw: 180 * DEG });
    expect(s.z).toBeGreaterThan(-190);
  });
});

describe('energy never appears from nowhere', () => {
  const cases: [string, (x: number, z: number) => number][] = [
    ['flat', () => 0],
    ['hills', (x, z) => 0.8 * Math.sin(x / 7) * Math.cos(z / 9) + 0.3 * Math.sin(z / 2.5)],
    ['curbs', (x, z) => (Math.floor(x / 5) + Math.floor(z / 4)) % 2 === 0 ? 0.14 : 0],
    ['stairs and a drop', (_, z) => 0.16 * Math.max(0, Math.min(12, Math.ceil(z / 0.3))) + (z > 20 ? -1.2 : 0)],
    ['rough', (x, z) => 0.05 * Math.sin(x * 3.1) * Math.sin(z * 2.7) + 0.02 * Math.sin(x * 9) * Math.cos(z * 11)],
  ];
  it.each(cases)('coasting, braking, steering and crashing on %s', (_, height) => {
    const rnd = random(7);
    for (let k = 0; k < 60; k++) {
      const w = makeWorld(height);
      for (let i = 0; i < 14; i++) {
        const [x, z, a] = [(rnd() - 0.5) * 50, (rnd() - 0.5) * 50, rnd() * Math.PI];
        w.collision.addWall([x, z], [x + 6 * Math.cos(a), z + 6 * Math.sin(a)]);
      }
      const spot = w.collision.nearestFree((rnd() - 0.5) * 20, (rnd() - 0.5) * 20, 1.6)!;
      const s = rider(w, spot.x, spot.z, rnd() * 6.28, rnd() * 12);
      let e = energy(s);
      let steer = 0;
      for (let i = 0; i < 400; i++) {
        if (i % 40 === 0) steer = rnd() * 2 - 1;
        const brake = rnd() < 0.1 ? -0.5 : 0;
        // Steering at a standstill is the rider walking the bike round, which may lift it: that is work, not a leak.
        const rolling = rideSpeed(s) > 1;
        const cmd = { ...emptyCommand(s.yaw), moveX: rolling ? steer : 0, moveZ: rolling ? brake : 0 };
        stepPlayer(s, cmd, w);
        if (s.mode !== 'ride') break;
        const now = energy(s);
        const feet = rideSpeed(s) === 0 && (cmd.moveX !== 0 || cmd.moveZ !== 0);
        if (!feet && now > e + 1e-9) throw new Error(`run ${k}, step ${i}: ${e.toFixed(6)} -> ${now.toFixed(6)} J/kg at ${rideSpeed(s).toFixed(2)} m/s, wheels ${JSON.stringify([s.ride!.rearY, s.ride!.rearV, s.ride!.frontY, s.ride!.frontV])}`);
        e = now;
      }
    }
  });

  it('pedalling adds no more than the rider\'s power', () => {
    const w = makeWorld((x, z) => 0.5 * Math.sin(x / 9) + 0.4 * Math.cos(z / 8));
    const s = rider(w, 0, 0, NORTH, 3);
    let e = energy(s);
    for (let i = 0; i < 1200; i++) {
      stepPlayer(s, { ...emptyCommand(Math.sin(i / 150) * 3), moveZ: 1, run: true }, w);
      const now = energy(s);
      expect(now - e).toBeLessThan(((RIDE.sprint.burst * 1.02) / RIDE.mass) * FIXED_DT + 1e-9);
      e = now;
    }
  });
});

describe('determinism and plain data', () => {
  const world = () => {
    const w = makeWorld((x, z) => 0.4 * Math.sin(x / 6) * Math.cos(z / 5) + (z < -12 ? 0.14 : 0), (x) => (x > 8 ? 'grass' : 'brick'));
    w.collision.addRing('a', [[-6, -9], [4, -9], [4, -4], [-6, -4]]);
    w.collision.addRing('b', [[12, -20], [18, -20], [18, 10], [12, 10]]);
    return w;
  };
  /** A busy minute: carving, sprinting, hopping, braking, getting off and on again. */
  const script = (s: PlayerState, i: number) => {
    const t = i / 60;
    return { ...emptyCommand(Math.sin(t * 0.7) * 2.5, -0.1), moveX: Math.sin(t * 1.9) > 0.6 ? 1 : 0, moveZ: Math.sin(t * 0.9) > -0.6 ? 1 : -1, run: t % 9 > 6, jump: i % 170 < 5 };
  };
  const ride = (from: PlayerState, start: number, n: number, viaJson: boolean) => {
    const w = world();
    let s = from;
    for (let i = start; i < start + n; i++) {
      if (i % 700 === 699) getOff(s, w);
      if (i % 700 === 40) getOn(s, w);
      stepPlayer(s, script(s, i), w);
      if (viaJson && i % 37 === 0) s = JSON.parse(JSON.stringify(s)) as PlayerState;
    }
    return s;
  };

  it('gives the same ride twice, bit for bit', () => {
    const a = ride(createPlayerState({ z: 5 }), 0, 3600, false);
    const b = ride(createPlayerState({ z: 5 }), 0, 3600, false);
    expect(a).toEqual(b);
    expect(a.ride!.rolled).toBeGreaterThan(50);
  });

  it('survives JSON at any step, and a saved state continues the same way', () => {
    const plain = ride(createPlayerState({ z: 5 }), 0, 3600, false);
    expect(ride(createPlayerState({ z: 5 }), 0, 3600, true)).toEqual(plain);
    const half = ride(createPlayerState({ z: 5 }), 0, 1800, false);
    const saved = JSON.stringify(half);
    expect(ride(JSON.parse(saved) as PlayerState, 1800, 1800, false)).toEqual(plain);
  });

  it('never changes the ride of an earlier copy of the state', () => {
    const w = world();
    const s = rider(w, 0, 5, NORTH, 5);
    const copy = { ...s };
    const before = JSON.stringify(copy);
    run(s, w, 1, go);
    expect(JSON.stringify(copy)).toBe(before);
  });
});

describe('a crowd of careless riders', () => {
  it('never ends up in a wall, under the ground or stuck', () => {
    const rnd = random(20260711);
    const w = makeWorld((x, z) => 0.5 * Math.sin(x / 8) * Math.cos(z / 11) + (Math.floor(x / 9) % 3 === 0 ? 0.14 : 0), (x, z) => (Math.sin(x / 5) * Math.sin(z / 7) > 0.3 ? 'grass' : 'concrete'));
    for (let i = 0; i < 90; i++) {
      const cx = (rnd() - 0.5) * 160;
      const cz = (rnd() - 0.5) * 160;
      const a = rnd() * Math.PI;
      const hw = 1 + rnd() * 7;
      const hd = 0.3 + rnd() * 5;
      const ring = ([[-hw, -hd], [hw, -hd], [hw, hd], [-hw, hd]] as XZ[]).map(([x, z]): XZ => [cx + x * Math.cos(a) - z * Math.sin(a), cz + x * Math.sin(a) + z * Math.cos(a)]);
      w.collision.addRing(`b${i}`, ring);
    }
    const probe = new Probe(w);
    let free = 0;
    for (let k = 0; k < 60; k++) {
      const spot = w.collision.nearestFree((rnd() - 0.5) * 150, (rnd() - 0.5) * 150, 0.36)!;
      const s = createPlayerState({ x: spot.x, z: spot.z, y: w.groundAt(spot.x, spot.z), yaw: rnd() * 6.28 });
      let cmd = { ...emptyCommand(s.yaw) };
      for (let i = 0; i < 60 * 25; i++) {
        if (i % 20 === 0) {
          cmd = { ...cmd, moveX: rnd() < 0.5 ? 0 : rnd() * 2 - 1, moveZ: rnd() < 0.8 ? 1 : rnd() * 2 - 1, run: rnd() < 0.5, jump: rnd() < 0.08 };
          if (rnd() < 0.4) cmd.yaw = rnd() * 6.28;
        }
        if (rnd() < 0.004) {
          if (s.mode === 'ride') getOff(s, w);
          else getOn(s, w);
        }
        if (i === 30) getOn(s, w);
        stepPlayer(s, cmd, w);
        probe.check(s, `rider ${k}`);
      }
      // Now try to get away: hop off if need be, and run for the open.
      if (s.mode === 'ride') getOff(s, w);
      const [x0, z0] = [s.x, s.z];
      let best = 0;
      for (let i = 0; i < 60 * 12; i++) {
        stepPlayer(s, { ...emptyCommand(Math.floor(i / 120) * 1.3 + k), moveZ: 1, run: true }, w);
        probe.check(s, `rider ${k} leaving`);
        best = Math.max(best, Math.hypot(s.x - x0, s.z - z0));
      }
      if (best > 3) free++;
    }
    expect(probe.riding).toBeGreaterThan(40_000);
    expect(free).toBe(60);
  });
});
