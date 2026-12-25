import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import type { PathFeature, PointFeature } from '../../../shared/types';
import { scaleMatrix, writeMatrix } from './layout';
import { isMast, lensOf, MAST, streetItems } from './street';

const point = (id: string, kind: string, x: number, z: number, tags: Record<string, string> = {}): PointFeature => ({ id, kind, x, y: 0, z, tags });
const street = { id: 'w1', kind: 'residential', width: 8, points: [[-50, 20], [50, 20]], tags: {} } as unknown as PathFeature;

describe('street lights and parking meters', () => {
  it('puts the lens where the Light track lights from: foot + arm along the bearing, at the tagged height', () => {
    const [it] = streetItems([point('a', 'street_light', 10, 5, { bearing: '90', height: '9.9', arm: '1.8', lamp_mount: 'bent_mast' })], []);
    expect(it!.kind).toBe('street_light');
    const lens = lensOf(it!);
    expect(lens.x).toBeCloseTo(10 + 1.8, 6);
    expect(lens.z).toBeCloseTo(5, 6);
    expect(lens.height).toBeCloseTo(9.9, 6);
    // and the drawn matrix carries the model's lens (0, MAST.height, MAST.arm) to that point
    const m = new Float32Array(16);
    writeMatrix(m, 0, it!.x, 0, it!.z, it!.bearing);
    scaleMatrix(m, 0, ...it!.scale!);
    expect(m[4]! * MAST.height + m[8]! * MAST.arm + m[12]!).toBeCloseTo(lens.x, 5);
    expect(m[5]! * MAST.height + m[9]! * MAST.arm + m[13]!).toBeCloseTo(9.9, 5);
    expect(m[6]! * MAST.height + m[10]! * MAST.arm + m[14]!).toBeCloseTo(lens.z, 5);
  });

  it('turns a light without a bearing to the nearest street, and gives it the usual size', () => {
    const [it] = streetItems([point('a', 'street_light', 0, 0)], [street]);
    expect(it!.bearing).toBeCloseTo(180, 6); // the street lies to the south (+Z)
    expect(lensOf(it!).z).toBeCloseTo(1.9, 6);
    expect(lensOf(it!).height).toBeCloseTo(8.6, 6);
  });

  it('turns a meter with its display to the pavement, and gives two heads to a pole with two meters', () => {
    const items = streetItems([point('m1', 'parking_meter', 0, 0, { bearing: '59' }), point('m2', 'parking_meter', 3, 0, { bearing: '300', meters: '2' }), point('v', 'vending_machine', 6, 0)], []);
    expect(items.map((i) => [i.id, i.kind, i.bearing])).toEqual([['m1', 'parking_meter', 239], ['m2', 'parking_meter_twin', 120]]);
  });

  it('takes no campus lamp post for a mast', () => {
    expect(isMast(point('n1', 'street_lamp', 0, 0, { highway: 'street_lamp', lamp_mount: 'straight_mast' }))).toBe(false);
    expect(isMast(point('n2', 'street_lamp', 0, 0, { highway: 'street_lamp', lamp_mount: 'bent_mast' }))).toBe(true);
  });
});

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const POINTS = join(ROOT, 'public', 'data', 'points.json');

describe.skipIf(!existsSync(POINTS))('the shipped street lights', () => {
  it('all stand, with a sensible size, one per point', () => {
    const points = JSON.parse(readFileSync(POINTS, 'utf8')) as PointFeature[];
    const paths = JSON.parse(readFileSync(join(ROOT, 'public', 'data', 'paths.json'), 'utf8')) as PathFeature[];
    const items = streetItems(points, paths);
    const masts = items.filter((i) => i.kind === 'street_light');
    expect(masts.length).toBe(points.filter(isMast).length);
    expect(new Set(items.map((i) => i.id)).size).toBe(items.length);
    for (const m of masts) {
      const lens = lensOf(m);
      expect(lens.height, m.id).toBeGreaterThanOrEqual(4);
      expect(lens.height, m.id).toBeLessThan(16);
      expect(Math.hypot(lens.x - m.x, lens.z - m.z), m.id).toBeLessThan(4);
      expect(Number.isFinite(m.bearing), m.id).toBe(true);
    }
  });
});
