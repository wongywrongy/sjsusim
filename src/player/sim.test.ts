import { describe, expect, it } from 'vitest';
import { Heightfield } from '../app/heightfield';
import { CollisionWorld } from './collision';
import { type PlayerWorld, placeOnGround, registerMode, setMode, stepPlayer } from './sim';
import { PLAYER, type PlayerCommand, type PlayerState, createPlayerState, emptyCommand } from './state';

const deg = Math.PI / 180;

function flatWorld(): PlayerWorld {
  return { groundAt: () => 0, collision: new CollisionWorld(), bounds: { minX: -500, minZ: -500, maxX: 500, maxZ: 500 } };
}

/** A hill: heights rise 1 m per 4 m toward the east, with an 8 m drop at x = 40. */
function hillWorld(): PlayerWorld & { hf: Heightfield } {
  const w = 101;
  const h = new Float32Array(w * w);
  for (let iz = 0; iz < w; iz++) for (let ix = 0; ix < w; ix++) h[iz * w + ix] = ix < 90 ? ix * 0.25 : ix * 0.25 - 8;
  const hf = new Heightfield({ minX: -50, minZ: -50, cell: 1, width: w, depth: w, minY: 0, maxY: 25, source: 'lidar' }, h);
  return { hf, groundAt: hf.heightAt, collision: new CollisionWorld(), bounds: { minX: -49, minZ: -49, maxX: 49, maxZ: 49 } };
}

const cmd = (over: Partial<PlayerCommand> = {}): PlayerCommand => ({ ...emptyCommand(), ...over });
const run = (s: PlayerState, c: PlayerCommand, world: PlayerWorld, steps: number, each?: (s: PlayerState) => void) => {
  for (let i = 0; i < steps; i++) {
    stepPlayer(s, c, world);
    each?.(s);
  }
  return s;
};
const speed = (s: PlayerState) => Math.hypot(s.vx, s.vz);

describe('walking', () => {
  it('accelerates smoothly to walking speed and no further', () => {
    const world = flatWorld();
    const s = createPlayerState();
    stepPlayer(s, cmd({ moveZ: 1 }), world);
    expect(speed(s)).toBeGreaterThan(0);
    expect(speed(s)).toBeLessThan(PLAYER.walkSpeed * 0.25); // no instant start
    let prev = speed(s);
    run(s, cmd({ moveZ: 1 }), world, 60, (st) => {
      expect(speed(st)).toBeGreaterThanOrEqual(prev - 1e-9); // monotonic, no overshoot
      expect(speed(st)).toBeLessThanOrEqual(PLAYER.walkSpeed + 1e-9);
      prev = speed(st);
    });
    expect(speed(s)).toBeGreaterThan(PLAYER.walkSpeed * 0.99);
  });

  it('runs faster with the run key and glides to a stop when keys are released', () => {
    const world = flatWorld();
    const s = createPlayerState();
    run(s, cmd({ moveZ: 1, run: true }), world, 90);
    expect(speed(s)).toBeGreaterThan(PLAYER.runSpeed * 0.99);
    stepPlayer(s, cmd(), world);
    expect(speed(s)).toBeGreaterThan(PLAYER.runSpeed * 0.5); // not an instant stop
    run(s, cmd(), world, 60);
    expect(speed(s)).toBe(0);
  });

  it('moves where the view points: yaw 0 is north (-Z), yaw 90 is east (+X)', () => {
    const world = flatWorld();
    const north = run(createPlayerState(), cmd({ moveZ: 1, yaw: 0 }), world, 120);
    expect(north.z).toBeLessThan(-3);
    expect(Math.abs(north.x)).toBeLessThan(1e-9);
    const east = run(createPlayerState(), cmd({ moveZ: 1, yaw: 90 * deg }), world, 120);
    expect(east.x).toBeGreaterThan(3);
    expect(Math.abs(east.z)).toBeLessThan(1e-9);
    const strafe = run(createPlayerState(), cmd({ moveX: 1, yaw: 0 }), world, 120); // facing north, right is east
    expect(strafe.x).toBeGreaterThan(3);
  });

  it('does not go faster diagonally, and honours a half-tilted stick', () => {
    const world = flatWorld();
    const diag = run(createPlayerState(), cmd({ moveZ: 1, moveX: 1 }), world, 120);
    expect(speed(diag)).toBeLessThanOrEqual(PLAYER.walkSpeed + 1e-9);
    const half = run(createPlayerState(), cmd({ moveZ: 0.5 }), world, 120);
    expect(speed(half)).toBeCloseTo(PLAYER.walkSpeed * 0.5, 2);
  });

  it('follows the ground up and down a slope and never sinks below it', () => {
    const world = hillWorld();
    const s = createPlayerState({ x: -40, z: 0 });
    placeOnGround(s, -40, 0, world);
    for (const c of [cmd({ moveZ: 1, yaw: 90 * deg, run: true }), cmd({ moveZ: 1, yaw: 270 * deg, run: true })]) {
      run(s, c, world, 420, (st) => {
        const g = world.groundAt(st.x, st.z);
        expect(st.y).toBeGreaterThanOrEqual(g - 1e-9);
        if (st.grounded) expect(st.y).toBeCloseTo(g, 9);
      });
    }
  });

  it('falls off a ledge and lands instead of snapping down', () => {
    const world = hillWorld();
    const s = createPlayerState();
    placeOnGround(s, 30, 0, world);
    let airborne = 0;
    run(s, cmd({ moveZ: 1, yaw: 90 * deg, run: true }), world, 300, (st) => {
      if (!st.grounded) airborne++;
      expect(st.y).toBeGreaterThanOrEqual(world.groundAt(st.x, st.z) - 1e-9);
    });
    expect(airborne).toBeGreaterThan(10); // the drop takes time to fall
    expect(s.grounded).toBe(true);
    expect(s.x).toBeGreaterThan(40);
  });

  it('jumps and lands', () => {
    const world = flatWorld();
    const s = createPlayerState();
    stepPlayer(s, cmd({ jump: true }), world);
    expect(s.grounded).toBe(false);
    let peak = 0;
    run(s, cmd(), world, 120, (st) => {
      peak = Math.max(peak, st.y);
      expect(st.y).toBeGreaterThanOrEqual(0);
    });
    expect(peak).toBeGreaterThan(0.4);
    expect(peak).toBeLessThan(1.0);
    expect(s.grounded).toBe(true);
    expect(s.y).toBe(0);
  });

  it('stays inside the world bounds', () => {
    const world = flatWorld();
    const s = createPlayerState({ x: 495, z: 0 });
    run(s, cmd({ moveZ: 1, yaw: 90 * deg, run: true }), world, 600);
    expect(s.x).toBeLessThanOrEqual(500);
    expect(s.x).toBeGreaterThan(499.9);
  });
});

describe('state as data', () => {
  it('is deterministic and survives JSON', () => {
    const world = hillWorld();
    world.collision.addRing('b', [[5, -5], [15, -5], [15, 5], [5, 5]]);
    const script = (i: number): PlayerCommand => cmd({ moveZ: 1, moveX: Math.sin(i / 40), yaw: (60 + 50 * Math.sin(i / 90)) * deg, run: i % 200 > 100, jump: i % 170 === 0 });
    const a = createPlayerState();
    const b = createPlayerState();
    placeOnGround(a, -20, 2, world);
    placeOnGround(b, -20, 2, world);
    for (let i = 0; i < 300; i++) {
      stepPlayer(a, script(i), world);
      stepPlayer(b, script(i), world);
    }
    expect(b).toEqual(a);
    // Serialise mid-walk, carry on from the copy: identical to carrying on from the original.
    const copy = JSON.parse(JSON.stringify(a)) as PlayerState;
    for (let i = 300; i < 600; i++) {
      stepPlayer(a, script(i), world);
      stepPlayer(copy, script(i), world);
    }
    expect(copy).toEqual(a);
    expect(a.tick).toBe(600);
  });
});

describe('movement modes', () => {
  it('flies freely, ignores walls, and still never goes underground', () => {
    const world = hillWorld();
    world.collision.addRing('b', [[5, -5], [15, -5], [15, 5], [5, 5]]);
    const s = createPlayerState({ x: 0, y: 30, z: 0 });
    setMode(s, 'fly', world);
    run(s, cmd({ moveZ: 1, yaw: 90 * deg }), world, 60);
    expect(s.x).toBeGreaterThan(8); // straight through the building footprint, by design
    expect(s.y).toBeCloseTo(30, 6);
    run(s, cmd({ moveZ: 1, yaw: 90 * deg, pitch: -89 * deg, run: true }), world, 240, (st) => {
      expect(st.y).toBeGreaterThanOrEqual(world.groundAt(st.x, st.z) - 1e-9);
    });
  });

  it('puts the player outside walls when switching from flying to walking over a building', () => {
    const world = flatWorld();
    world.collision.addRing('b', [[-10, -10], [10, -10], [10, 10], [-10, 10]]);
    const s = createPlayerState({ x: 0, y: 40, z: 0, mode: 'fly' });
    setMode(s, 'walk', world);
    expect(world.collision.isFree(s.x, s.z, PLAYER.radius)).toBe(true);
    run(s, cmd(), world, 600);
    expect(s.grounded).toBe(true);
    expect(s.y).toBe(0);
    expect(world.collision.solidAt(s.x, s.z)).toBeNull();
  });

  it('lets another track register a faster mode', () => {
    const world = flatWorld();
    registerMode({
      id: 'test-glide',
      step(s, c, w, dt) {
        const r = w.collision.move(s.x, s.z, Math.sin(c.yaw) * 12 * dt, -Math.cos(c.yaw) * 12 * dt, PLAYER.radius);
        s.x = r.x;
        s.z = r.z;
        s.y = w.groundAt(s.x, s.z);
      },
    });
    const s = createPlayerState();
    setMode(s, 'test-glide', world);
    run(s, cmd({ yaw: 0 }), world, 60);
    expect(s.z).toBeCloseTo(-12, 6);
    expect(() => setMode(s, 'nope', world)).toThrow();
  });
});
