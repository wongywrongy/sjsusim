import { describe, expect, it } from 'vitest';
import { FURNITURE_KINDS } from './items';
import { FAR, FOOTPRINTS, HIDDEN, MAX_SINK, MAX_SLOPE, NEAR, footprintRing, lodBands, nextLevel, standOn, toWorld, writeMatrix } from './layout';
import { directionOf } from './place';

const BENCH = FOOTPRINTS.bench;

/** What the 4x4 does to a point of the model. */
function through(m: Float32Array, x: number, y: number, z: number): [number, number, number] {
  return [m[0]! * x + m[4]! * y + m[8]! * z + m[12]!, m[1]! * x + m[5]! * y + m[9]! * z + m[13]!, m[2]! * x + m[6]! * y + m[10]! * z + m[14]!];
}

describe('turning a model to its bearing', () => {
  it('points the front (+Z) along the bearing: north is -Z, east is +X', () => {
    const at = { x: 0, z: 0, bearing: 0 };
    for (const [bearing, x, z] of [[0, 0, -1], [90, 1, 0], [180, 0, 1], [270, -1, 0]] as const) {
      const p = toWorld({ ...at, bearing }, 0, 1);
      expect(p[0]).toBeCloseTo(x, 9);
      expect(p[1]).toBeCloseTo(z, 9);
    }
    for (const bearing of [0, 33.3, 149.3, 284.7, 359.99]) {
      const [dx, dz] = directionOf(bearing);
      const p = toWorld({ x: 5, z: -7, bearing }, 0, 2);
      expect(p[0] - 5).toBeCloseTo(dx * 2, 9);
      expect(p[1] + 7).toBeCloseTo(dz * 2, 9);
    }
  });

  it('keeps the model unmirrored: facing south, its +X is east', () => {
    // bearing 180 is rotation.y = 0: the model frame is the world frame
    const p = toWorld({ x: 0, z: 0, bearing: 180 }, 1, 0);
    expect(p[0]).toBeCloseTo(1, 9);
    expect(p[1]).toBeCloseTo(0, 9);
    // facing north, a half turn: +X is west
    const q = toWorld({ x: 0, z: 0, bearing: 0 }, 1, 0);
    expect(q[0]).toBeCloseTo(-1, 9);
    expect(q[1]).toBeCloseTo(0, 9);
  });

  it('draws with the matrix exactly what the outline is made of', () => {
    const m = new Float32Array(16);
    for (const bearing of [0, 58.6, 90, 187, 329.1]) {
      const item = { x: 12.5, z: -40.25, bearing };
      writeMatrix(m, 0, item.x, 3.5, item.z, bearing);
      for (const [lx, lz] of [[0.907, 0.33], [-0.907, -0.33], [0.2, -0.7]] as const) {
        const w = through(m, lx, 0.4, lz);
        const p = toWorld(item, lx, lz);
        expect(w[0]).toBeCloseTo(p[0], 5);
        expect(w[1]).toBeCloseTo(3.9, 5);
        expect(w[2]).toBeCloseTo(p[1], 5);
      }
      // a rigid turn about +Y: lengths kept, determinant +1
      const det = m[0]! * m[10]! - m[8]! * m[2]!;
      expect(det).toBeCloseTo(1, 6);
    }
  });
});

describe('outlines', () => {
  const span = (ring: [number, number][], axis: 0 | 1): number => Math.max(...ring.map((p) => p[axis])) - Math.min(...ring.map((p) => p[axis]));

  it('lays a bench that faces east along north-south', () => {
    const ring = footprintRing({ x: 10, z: 20, bearing: 90 }, BENCH);
    expect(ring).toHaveLength(4);
    expect(span(ring, 0)).toBeCloseTo(BENCH.maxZ - BENCH.minZ, 6); // 0.66 m deep, east-west
    expect(span(ring, 1)).toBeCloseTo(BENCH.maxX - BENCH.minX, 6); // 1.81 m long, north-south
    // the backrest side (-Z of the model) is to the west of a bench that looks east
    const back = toWorld({ x: 10, z: 20, bearing: 90 }, 0, BENCH.minZ);
    expect(back[0]).toBeLessThan(10);
  });

  it('lays a bench that faces south along east-west, around its middle', () => {
    const ring = footprintRing({ x: -3, z: 4, bearing: 180 }, BENCH);
    expect(span(ring, 0)).toBeCloseTo(1.814, 6);
    expect(span(ring, 1)).toBeCloseTo(0.6594, 6);
    const cx = ring.reduce((a, p) => a + p[0], 0) / 4;
    expect(cx).toBeCloseTo(-3, 6);
  });

  it('keeps its area whatever the bearing', () => {
    const area = (r: [number, number][]): number => Math.abs(r.reduce((a, p, i) => a + p[0] * r[(i + 1) % r.length]![1] - r[(i + 1) % r.length]![0] * p[1], 0)) / 2;
    for (const kind of FURNITURE_KINDS) {
      const box = FOOTPRINTS[kind];
      const want = (box.maxX - box.minX) * (box.maxZ - box.minZ);
      expect(want).toBeGreaterThan(1e-3); // CollisionWorld drops rings without area
      for (const bearing of [0, 30.71, 149.29, 271]) expect(area(footprintRing({ x: 1, z: 2, bearing }, box))).toBeCloseTo(want, 6);
    }
  });
});

describe('standing on the ground', () => {
  const flat = (): number => 7;

  it('stands on flat ground at its height, upright', () => {
    for (const kind of FURNITURE_KINDS) {
      const s = standOn(flat, { x: 3, z: 4, bearing: 77 }, FOOTPRINTS[kind]);
      expect(s.y).toBeCloseTo(7, 9);
      expect(Math.abs(s.slopeX) + Math.abs(s.slopeZ) + s.gap).toBeCloseTo(0, 9);
    }
  });

  it('leans a bench onto a slope so that every foot touches', () => {
    // 3 % down to the east and 2 % down to the south
    const slope = (x: number, z: number): number => 10 - 0.03 * x - 0.02 * z;
    const m = new Float32Array(16);
    for (const bearing of [180, 90, 0, 33, 284.66]) {
      const item = { x: 4, z: -6, bearing };
      const s = standOn(slope, item, BENCH);
      expect(s.gap).toBe(0);
      expect(s.y).toBeCloseTo(slope(item.x, item.z), 9);
      writeMatrix(m, 0, item.x, s.y, item.z, bearing, s.slopeX, s.slopeZ);
      // the underside of each foot, and of anything else at height 0 in the model, lies on the ground
      for (const [lx, lz] of [[BENCH.minX, BENCH.minZ], [BENCH.maxX, BENCH.minZ], [BENCH.maxX, BENCH.maxZ], [BENCH.minX, BENCH.maxZ], [0.3, 0.1]] as const) {
        const w = through(m, lx, 0, lz);
        expect(w[1]).toBeCloseTo(slope(w[0], w[2]), 6);
        // and the footprint is where the outline says it is
        const p = toWorld(item, lx, lz);
        expect(w[0]).toBeCloseTo(p[0], 6);
        expect(w[2]).toBeCloseTo(p[1], 6);
      }
      // what is upright in the model stays upright
      const top = through(m, 0.5, 0.85, -0.3);
      const foot = through(m, 0.5, 0, -0.3);
      expect(top[0]).toBeCloseTo(foot[0], 6);
      expect(top[2]).toBeCloseTo(foot[2], 6);
      expect(top[1] - foot[1]).toBeCloseTo(0.85, 6);
    }
    // facing south the model's frame is the world's: the lean is the slope itself
    const south = standOn(slope, { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(south.slopeX).toBeCloseTo(-0.03, 9);
    expect(south.slopeZ).toBeCloseTo(-0.02, 9);
  });

  it('puts posts and bins plumb on the ground under their middle, slope or not', () => {
    const slope = (x: number, z: number): number => 0.2 * x - 0.1 * z;
    for (const kind of ['lamp_post', 'waste_bin', 'bollard'] as const) {
      expect(standOn(slope, { x: 5, z: 5, bearing: 12 }, FOOTPRINTS[kind])).toEqual({ y: 0.5, slopeX: 0, slopeZ: 0, gap: 0 });
    }
  });

  it('does not lean a bench over a curb: it stays level, the middle rules and the gap is told', () => {
    // a 15 cm drop 0.5 m east of the middle
    const curb = (x: number): number => (x > 0.5 ? -0.15 : 0);
    const s = standOn(curb, { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(s).toEqual({ y: 0, slopeX: 0, slopeZ: 0, gap: 0.15 });
    expect(s.gap).toBeGreaterThan(MAX_SINK);
    // a curb right through the middle, along the bench: two feet up, two down, and still no lean
    const along = standOn((_x: number, z: number): number => (z > 0.01 ? -0.15 : 0), { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(along).toEqual({ y: 0, slopeX: 0, slopeZ: 0, gap: 0.15 });
    // the same bench turned along the first curb has all four feet up on the walk
    const beside = standOn(curb, { x: 0, z: 0, bearing: 90 }, BENCH);
    expect(beside.y).toBeCloseTo(0, 9);
    expect(beside.gap).toBe(0);
    expect(Math.abs(beside.slopeX) + Math.abs(beside.slopeZ)).toBeCloseTo(0, 9);
  });

  it('leans over a low step as a real bench does, and stands level over a higher one', () => {
    // 5 cm under one end: both pairs of feet touch, the bench leans by 3 %
    const low = standOn((x: number): number => (x > 0.5 ? -0.05 : 0), { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(low.gap).toBe(0);
    expect(low.slopeX).toBeCloseTo(-0.05 / (2 * 0.907 * 0.9), 9);
    expect(low.y + low.slopeX * 0.907 * 0.9).toBeCloseTo(-0.05, 9);
    expect(low.y - low.slopeX * 0.907 * 0.9).toBeCloseTo(0, 9);
    // 7 cm: the ground under the middle is too far above the plane through the feet. Level, lowered to the lowest foot.
    const mid = standOn((x: number): number => (x > 0.5 ? -0.07 : 0), { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(mid).toEqual({ y: -0.07, slopeX: 0, slopeZ: 0, gap: 0 });
  });

  it('stands level on ground too steep to lean onto', () => {
    const steep = (x: number): number => -(MAX_SLOPE + 0.05) * x;
    const s = standOn(steep, { x: 0, z: 0, bearing: 180 }, BENCH);
    expect(s.slopeX).toBe(0);
    expect(s.slopeZ).toBe(0);
    expect(s.gap).toBeCloseTo((MAX_SLOPE + 0.05) * 0.907 * 0.9, 9);
  });
});

describe('levels of detail', () => {
  const b = lodBands(25, 250);
  const at = (m: number): number => m * m;

  it('starts from nothing by plain distance', () => {
    expect(nextLevel(HIDDEN, at(5), b)).toBe(NEAR);
    expect(nextLevel(HIDDEN, at(24), b)).toBe(FAR); // inside the band counts as far
    expect(nextLevel(HIDDEN, at(100), b)).toBe(FAR);
    expect(nextLevel(HIDDEN, at(245), b)).toBe(HIDDEN);
    expect(nextLevel(HIDDEN, at(400), b)).toBe(HIDDEN);
  });

  it('does not flicker around the lines', () => {
    let level = HIDDEN;
    const seen: number[] = [];
    for (const m of [30, 26, 24, 22, 24, 26, 27.4, 28, 26, 23, 22.4]) seen.push((level = nextLevel(level, at(m), b)));
    expect(seen).toEqual([FAR, FAR, FAR, NEAR, NEAR, NEAR, NEAR, FAR, FAR, FAR, NEAR]);
    level = FAR;
    const far: number[] = [];
    for (const m of [240, 255, 258, 250, 243, 242]) far.push((level = nextLevel(level, at(m), b)));
    expect(far).toEqual([FAR, FAR, HIDDEN, HIDDEN, HIDDEN, FAR]);
  });

  it('hides a near item at once when the eye jumps far away', () => {
    expect(nextLevel(NEAR, at(900), b)).toBe(HIDDEN);
    expect(nextLevel(NEAR, at(100), b)).toBe(FAR);
  });
});
