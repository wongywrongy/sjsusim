/** The small interface for getting on and off, and bikes that stand around. */
import { describe, expect, it } from 'vitest';
import { registerMode, stepPlayer } from '../player/sim';
import { type PlayerState, clonePlayerState, createPlayerState, emptyCommand } from '../player/state';
import { getOff, getOn, leaveBehind, parkNear, restWheel } from './physics';
import { DEG, Probe, makeWorld, random, rider, run } from './testing';
import { RIDE } from './tuning';
import { registerVehicle, switchVehicle, vehicleOf } from './vehicle';

const walker = (over: Partial<PlayerState> = {}) => createPlayerState({ yaw: 0, ...over });

describe('one key for everything that can be driven', () => {
  it('gets on, and off again', () => {
    const w = makeWorld();
    const s = walker();
    expect(vehicleOf(s)).toBeNull();
    expect(switchVehicle(s, w, 'ride')).toBe('on');
    expect(vehicleOf(s)?.mode).toBe('ride');
    expect(switchVehicle(s, w, 'ride')).toBe('off');
    expect(s.mode).toBe('walk');
  });

  it('says no, and changes nothing, where the bike does not fit or while flying', () => {
    const w = makeWorld();
    // A shaft a person can stand in.
    for (const [a, b] of [[[-0.45, -0.45], [0.45, -0.45]], [[0.45, -0.45], [0.45, 0.45]], [[0.45, 0.45], [-0.45, 0.45]], [[-0.45, 0.45], [-0.45, -0.45]]] as const) w.collision.addWall([...a], [...b]);
    const s = walker();
    const before = JSON.stringify(s);
    expect(switchVehicle(s, w, 'ride')).toBeNull();
    expect(JSON.stringify(s)).toBe(before);
    const f = walker({ mode: 'fly' });
    expect(switchVehicle(f, makeWorld(), 'ride')).toBeNull();
    expect(f.mode).toBe('fly');
    expect(switchVehicle(walker(), makeWorld(), 'hovercraft')).toBeNull();
  });

  it('works for a vehicle this folder knows nothing about', () => {
    registerMode({
      id: 'test-cart',
      step(s, _cmd, _world, dt) {
        s.x += dt;
      },
    });
    registerVehicle({
      mode: 'test-cart',
      getOn(b) {
        b.mode = 'test-cart';
        return true;
      },
      getOff(b) {
        b.mode = 'walk';
      },
    });
    const w = makeWorld();
    const s = walker();
    expect(switchVehicle(s, w, 'test-cart')).toBe('on');
    stepPlayer(s, emptyCommand(), w);
    // The bike's key gets out of it: first off, then on.
    expect(switchVehicle(s, w, 'ride')).toBe('off');
    expect(switchVehicle(s, w, 'ride')).toBe('on');
  });

  it('two riders on two bikes do not know about each other', () => {
    const w = makeWorld((x) => 0.1 * Math.sin(x));
    const alone = rider(w, 0, 100, 0.3, 5);
    const a = clonePlayerState(alone);
    const b = rider(w, 30, 100, -0.4, 9);
    b.ride = { ...b.ride!, id: 'bike-2' };
    for (let i = 0; i < 300; i++) {
      stepPlayer(alone, { ...emptyCommand(0.3), moveZ: 1, moveX: i % 90 < 30 ? 1 : 0 }, w);
      stepPlayer(b, { ...emptyCommand(1), moveZ: 1, run: true }, w);
      stepPlayer(a, { ...emptyCommand(0.3), moveZ: 1, moveX: i % 90 < 30 ? 1 : 0 }, w);
    }
    expect(a).toEqual(alone);
    expect(b.ride!.id).toBe('bike-2');
  });
});

describe('a bike to find', () => {
  it('stands beside the start, on its wheels, clear of walls, and is the one that is then ridden', () => {
    const w = makeWorld((x, z) => 0.03 * x + 0.02 * z);
    const s = walker({ x: 5, z: 5, y: w.groundAt(5, 5), yaw: 40 * DEG });
    expect(parkNear(s, w)).toBe(true);
    const at = s.ride!.rest!;
    expect(s.mode).toBe('walk');
    expect(Math.hypot(at.x - 5, at.z - 5)).toBeLessThan(3);
    expect(at.rearY).toBeCloseTo(restWheel(w, at.x, at.z, Math.sin(at.heading), -Math.cos(at.heading), { y: 0, ahead: 0, behind: 0 }).y, 9);
    expect(s.ride!.events).toEqual([]);
    expect(JSON.parse(JSON.stringify(s))).toEqual(s);
    run(s, w, 1, { moveZ: 1 });
    expect(s.ride!.rest).toEqual(at); // walking about does not move it
    const { id } = s.ride!;
    expect(getOn(s, w)).toBe(true);
    expect(s.ride!.id).toBe(id);
    expect(s.ride!.rest).toBeNull();
  });

  it('is not put into a wall or over a drop', () => {
    const w = makeWorld((x) => (x > 0.6 ? -2 : 0));
    const s = walker();
    expect(parkNear(s, w)).toBe(false);
    expect(s.ride).toBeUndefined();
    const v = makeWorld();
    v.collision.addWall([-5, -2.6], [5, -2.6]);
    expect(parkNear(walker(), v)).toBe(false);
  });
});

describe('somebody else moves the rider', () => {
  it('leaves the bike where it was last ridden after a teleport', () => {
    const w = makeWorld();
    const s = rider(w, 0, 100, 0, 6);
    run(s, w, 1, { moveZ: 1 });
    const last = clonePlayerState(s);
    s.x = 80;
    s.z = -50;
    s.vx = s.vz = 0;
    s.mode = 'walk';
    leaveBehind(s, last, w);
    expect(Math.hypot(s.ride!.rest!.x - last.x, s.ride!.rest!.z - last.z)).toBeLessThan(1);
    expect(s.x).toBe(80);
    const same = s.ride;
    leaveBehind(s, last, w); // once is enough
    expect(s.ride).toBe(same);
  });

  it('does nothing while riding, or after a proper getting off', () => {
    const w = makeWorld();
    const s = rider(w, 0, 0, 0, 3);
    const ride = s.ride;
    leaveBehind(s, clonePlayerState(s), w);
    expect(s.ride).toBe(ride);
    const last = clonePlayerState(s);
    getOff(s, w);
    const left = s.ride;
    leaveBehind(s, last, w);
    expect(s.ride).toBe(left);
  });
});

describe('walls and narrow places', () => {
  it.each([[0.02, -80], [0.27, -80], [0.02, -65]])('turns the long way round when the short way leads through the wall (%s m off it, looking to %s)', (gap, look) => {
    const w = makeWorld();
    w.collision.addWall([-20, 0], [20, 0]);
    const probe = new Probe(w);
    // Along the wall, which is on the left; looking back over the left shoulder.
    const s = rider(w, 0, RIDE.bodyRadius + gap, 90 * DEG, 0);
    s.ride!.wallTime = 0; // it has just come along it
    const from = { x: s.x, z: s.z };
    let seen = 0;
    run(s, w, 4, (p) => {
      seen = Math.max(seen, p.ride!.swing);
      return { moveZ: 1, yaw: look * DEG };
    }, probe);
    expect(seen).toBe(1); // to the right, away from the wall
    expect(s.mode).toBe('ride');
    expect(from.x - s.x).toBeGreaterThan(6);
  });

  it('backs out of a slot to turn round', () => {
    const w = makeWorld();
    // 1 m wide and 3 m deep, open to the south.
    w.collision.addWall([-0.5, 0], [-0.5, 3]);
    w.collision.addWall([0.5, 0], [0.5, 3]);
    w.collision.addWall([-0.5, 0], [0.5, 0]);
    const probe = new Probe(w);
    const s = rider(w, 0, 8, 0, 5);
    run(s, w, 2, { moveZ: 1, yaw: 0 }, probe);
    expect(s.ride!.fz).toBeLessThan(0.6);
    run(s, w, 9, { moveZ: 1, yaw: 180 * DEG }, probe);
    expect(s.z).toBeGreaterThan(10);
  });

  it('leaves the bike where only a walker gets round the corner', () => {
    const w = makeWorld();
    // A passage 0.76 m wide with a right angle in it: too tight for a bike's length.
    const [a, b] = [0.38, 6];
    w.collision.addWall([-a, b], [-a, -a]);
    w.collision.addWall([-a, -a], [b, -a]);
    w.collision.addWall([a, b], [a, a]);
    w.collision.addWall([a, a], [b, a]);
    const probe = new Probe(w);
    const s = rider(w, 0, 5, 0, 3);
    run(s, w, 2.5, { moveZ: 1, yaw: 0 }, probe);
    expect(s.mode).toBe('ride');
    run(s, w, 2.5, { moveZ: 1, yaw: 40 * DEG }, probe);
    expect(s.mode).toBe('walk');
    expect(s.ride!.events.at(-1)).toMatchObject({ kind: 'dismount', reason: 'blocked' });
    run(s, w, 4, { moveZ: 1, yaw: 90 * DEG }, probe);
    expect(s.x).toBeGreaterThan(5);
  });

  it('stays on the bike when it just stands against a wall', () => {
    const rnd = random(5);
    for (let k = 0; k < 40; k++) {
      const w = makeWorld();
      const angle = rnd() * 6.28;
      w.collision.addWall([-20 * Math.cos(angle), -20 * Math.sin(angle)], [20 * Math.cos(angle), 20 * Math.sin(angle)]);
      const nx = -Math.sin(angle);
      const nz = Math.cos(angle);
      const s = rider(w, nx * 4, nz * 4, Math.atan2(-nx, nz), 6);
      run(s, w, 6, { moveZ: 1, yaw: Math.atan2(-nx, nz) + (rnd() - 0.5) * 0.3 }, new Probe(w));
      expect(s.mode).toBe('ride');
    }
  });
});
