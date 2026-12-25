import { describe, expect, it } from 'vitest';
import type { XZ } from '../../shared/types';
import { CollisionWorld, EPS, collisionFromBuildings } from './collision';

const R = 0.35;
const box = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];

/** Drive a circle with constant velocity for a number of 60 Hz steps, asserting the invariant on every step. */
function drive(world: CollisionWorld, x: number, z: number, vx: number, vz: number, steps: number) {
  expect(world.isFree(x, z, R), `start (${x}, ${z}) must be free`).toBe(true);
  let hits = 0;
  for (let i = 0; i < steps; i++) {
    const r = world.move(x, z, vx / 60, vz / 60, R);
    x = r.x;
    z = r.z;
    if (r.hit) hits++;
    expect(world.solidAt(x, z), `inside a solid at step ${i} (${x}, ${z})`).toBeNull();
    expect(world.distanceToWalls(x, z, R + 1), `too close to a wall at step ${i} (${x}, ${z})`).toBeGreaterThanOrEqual(R - EPS);
  }
  return { x, z, hits };
}

describe('CollisionWorld', () => {
  it('stops a circle one radius short of a wall', () => {
    const w = new CollisionWorld();
    w.addRing('a', box(-5, -5, 5, 5));
    const end = drive(w, 0, 20, 0, -6, 600); // running north into the south wall for ten seconds
    expect(end.z).toBeGreaterThanOrEqual(5 + R - EPS);
    expect(end.z).toBeLessThan(5 + R + 0.01);
    expect(end.x).toBeCloseTo(0, 6);
    expect(end.hits).toBeGreaterThan(400);
  });

  it('slides along a wall instead of sticking', () => {
    const w = new CollisionWorld();
    w.addRing('a', box(-50, -5, 50, 5));
    const end = drive(w, -20, 8, 4, -4, 300); // diagonal into the wall
    expect(end.z).toBeCloseTo(5 + R, 2);
    expect(end.x).toBeGreaterThan(-20 + 15); // kept nearly all of its sideways speed for 5 s
  });

  it('slides around an outside corner', () => {
    const w = new CollisionWorld();
    w.addRing('a', box(-5, -5, 5, 5));
    const end = drive(w, 4.9, 12, 0.6, -5, 600); // clips the south-east corner, then carries on north
    expect(end.z).toBeLessThan(-20);
    expect(end.x).toBeGreaterThan(5);
  });

  it('gives the same answer for clockwise and counter-clockwise rings', () => {
    const cw = new CollisionWorld();
    cw.addRing('a', box(-5, -5, 5, 5));
    const ccw = new CollisionWorld();
    ccw.addRing('a', box(-5, -5, 5, 5).reverse());
    for (const [x, z] of [[0, 0], [4.99, 4.99], [5.2, 0], [0, -5.4], [9, 9]] as XZ[]) {
      expect(ccw.solidAt(x, z)).toBe(cw.solidAt(x, z));
      expect(ccw.isFree(x, z, R)).toBe(cw.isFree(x, z, R));
    }
    expect(cw.solidAt(0, 0)).toBe('a');
    expect(cw.solidAt(9, 9)).toBeNull();
  });

  it('treats a courtyard as open ground with walls', () => {
    const w = new CollisionWorld();
    w.addPolygon('quad', { outer: box(-20, -20, 20, 20), holes: [box(-8, -8, 8, 8).reverse()] });
    expect(w.solidAt(0, 0)).toBeNull();
    expect(w.solidAt(15, 0)).toBe('quad');
    expect(w.isFree(0, 0, R)).toBe(true);
    for (const [vx, vz] of [[6, 0], [-6, 0], [0, 6], [0, -6], [4, 4], [-5, 2]]) {
      const end = drive(w, 0, 0, vx!, vz!, 600);
      expect(Math.max(Math.abs(end.x), Math.abs(end.z))).toBeLessThanOrEqual(8 - R + EPS);
    }
  });

  it('never squeezes into an acute wedge', () => {
    const w = new CollisionWorld();
    // Two long thin buildings meeting at about 17 degrees, open toward +x.
    w.addRing('n', [[0, 0], [40, -6.2], [40, -6]]);
    w.addRing('s', [[0, 0], [40, 6], [40, 6.2]]);
    for (const vz of [0, 0.3, -0.3, 1.5, -1.5]) drive(w, 30, 0, -6, vz, 600);
    const end = drive(w, 30, 0, -6, 0, 600);
    expect(end.x).toBeGreaterThan(2); // stopped where the wedge is one player wide
  });

  it('blocks a gap narrower than the player and allows a wider one', () => {
    const narrow = new CollisionWorld();
    narrow.addRing('w', box(-10, -5, -0.3, 5));
    narrow.addRing('e', box(0.3, -5, 10, 5)); // 0.6 m gap, the player is 0.7 m wide
    expect(drive(narrow, 0, 12, 0, -6, 600).z).toBeGreaterThan(5);
    expect(drive(narrow, 0.05, 12, 0, -6, 600).z).toBeGreaterThan(5);

    const wide = new CollisionWorld();
    wide.addRing('w', box(-10, -5, -0.5, 5));
    wide.addRing('e', box(0.5, -5, 10, 5)); // 1.0 m gap
    expect(drive(wide, 0.1, 12, 0, -6, 600).z).toBeLessThan(-20);
  });

  it('cannot be tunnelled through, however long the move', () => {
    const w = new CollisionWorld();
    w.addRing('thin', box(-30, -0.05, 30, 0.05)); // a 10 cm wall
    const r = w.move(0, 10, 0, -500, R);
    expect(r.z).toBeGreaterThanOrEqual(0.05 + R - EPS);
    expect(r.hit).toBe(true);
    const fence = new CollisionWorld();
    fence.addWall([-30, 0], [30, 0]); // zero thickness
    expect(fence.move(3, 10, 2, -500, R).z).toBeGreaterThanOrEqual(R - EPS);
  });

  it('finds the nearest free spot from inside a building', () => {
    const w = new CollisionWorld();
    w.addRing('a', box(-5, -5, 5, 5));
    const spot = w.nearestFree(4, 0, R)!;
    expect(w.isFree(spot.x, spot.z, R)).toBe(true);
    expect(Math.hypot(spot.x - 4, spot.z)).toBeLessThan(2.5);
    expect(w.nearestFree(50, 50, R)).toEqual({ x: 50, z: 50 });
  });

  it('honours all three manifest collision types', () => {
    const w = collisionFromBuildings([
      { id: 'foot', footprint: [{ outer: box(0, 0, 10, 10) }, { outer: box(20, 0, 30, 10) }], collision: { type: 'footprint' } },
      { id: 'poly', footprint: [{ outer: box(100, 0, 110, 10) }], collision: { type: 'polygons', polygons: [box(100, 0, 104, 10)] } },
      { id: 'canopy', footprint: [{ outer: box(200, 0, 210, 10) }], collision: { type: 'none' } },
    ]);
    expect(w.solidAt(5, 5)).toBe('foot');
    expect(w.solidAt(25, 5)).toBe('foot');
    expect(w.solidAt(102, 5)).toBe('poly');
    expect(w.solidAt(108, 5)).toBeNull(); // only the listed polygon collides, not the whole footprint
    expect(w.solidAt(205, 5)).toBeNull();
    expect(w.solidCount).toBe(3);
  });

  it('survives closed rings, duplicate points and degenerate input', () => {
    const w = new CollisionWorld();
    w.addRing('closed', [[0, 0], [10, 0], [10, 0], [10, 10], [0, 10], [0, 0]]);
    w.addRing('line', [[50, 50], [60, 60]]);
    w.addRing('zero', [[70, 70], [70, 70], [70, 70]]);
    expect(w.solidAt(5, 5)).toBe('closed');
    expect(w.solidCount).toBe(1);
    expect(w.wallCount).toBe(4);
  });
});
