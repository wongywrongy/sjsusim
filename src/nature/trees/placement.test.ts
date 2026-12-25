import { describe, expect, it } from 'vitest';
import type { TreeRecord } from '../../../shared/types';
import { fitTo, genericKinds, insideRing, KINDS, placeTrees, plausibleSize, type VariantSize } from './placement';

const tree = (x: number, z: number, height: number, crownRadius: number, species?: string): TreeRecord => ({ x, y: 1, z, height, crownRadius, source: 'lidar', ...(species && { species }) });
const model = (kind: VariantSize['kind'], height: number, radius: number, base: number, reach: [number, number] = [0.4, 0.4]): VariantSize => ({ kind, height, radius, base, reach });
const MODELS = [
  model('plane', 13, 4, 3), model('plane', 17, 4.5, 4), model('elm', 11, 3.4, 2.5), model('oak', 10, 4.4, 2.2), model('crape', 6, 2, 1.6), model('mulberry', 8.6, 3.5, 2.2),
  model('magnolia', 10, 2.8, 2), model('pistache', 9, 3.4, 2.2), model('redwood', 20, 3.2, 1.2), model('cedar', 16, 4, 1), model('cypress', 15, 1, 0.3),
  model('fan_palm', 25, 2.2, 20, [2, 1.6]), model('fan_palm', 12, 2.2, 8, [2, 1.6]), model('date_palm', 12, 4.2, 6, [4, 2]), model('clump_palm', 3.4, 1.8, 0.6, [1, 0.8]),
];

describe('placeTrees', () => {
  const field: TreeRecord[] = [];
  for (let i = 0; i < 300; i++) field.push(tree((i % 20) * 11, Math.floor(i / 20) * 13, 4 + (i % 17), 1 + (i % 7) * 0.7));

  it('puts one tree on every record, where the record says, and nowhere else', () => {
    const { trees } = placeTrees(field, MODELS);
    expect(trees).toHaveLength(field.length);
    trees.forEach((t, i) => expect([t.x, t.y, t.z]).toEqual([field[i]!.x, field[i]!.y, field[i]!.z]));
  });
  it('gives the same trees for the same records', () => {
    expect(placeTrees(field, MODELS)).toEqual(placeTrees(structuredClone(field), MODELS));
  });
  it('does not change a tree when a far-away one is added', () => {
    const more = placeTrees([...field, tree(5000, 5000, 9, 3)], MODELS).trees;
    expect(more.slice(0, field.length)).toEqual(placeTrees(field, MODELS).trees);
  });
  it('stands trees on the drawn ground', () => {
    const { trees } = placeTrees(field.slice(0, 3), MODELS, { groundAt: (x) => x / 10 });
    expect(trees.map((t) => t.y)).toEqual([0, 1.1, 2.2]);
  });
  it('keeps the measured height', () => {
    for (const t of placeTrees(field, MODELS).trees) expect(t.height).toBeCloseTo(field[t.record]!.height, 5);
  });
  it('uses the named species', () => {
    const named = [tree(0, 0, 12, 4, 'plane'), tree(50, 0, 20, 3, 'redwood'), tree(100, 0, 10, 4, 'palm_date'), tree(150, 0, 24, 2, 'palm_fan'), tree(200, 0, 3.5, 1.5, 'palm_fan')];
    const kinds = placeTrees(named, MODELS).trees.map((t) => MODELS[t.variant]!.kind);
    expect(kinds).toEqual(['plane', 'redwood', 'date_palm', 'fan_palm', 'clump_palm']);
  });
  it('names the trees known from photographs, but never adds one', () => {
    const lawn = [tree(-43.11, 34.14, 19.3, 4.1, 'broadleaf_large'), tree(-50.47, 21.96, 19.3, 4, 'palm_fan'), tree(24.5, 24, 16, 4.9)];
    const kinds = placeTrees(lawn, MODELS).trees.map((t) => MODELS[t.variant]!.kind);
    expect(kinds).toEqual(['date_palm', 'fan_palm', 'cedar']);
    expect(placeTrees([], MODELS).trees).toHaveLength(0);
  });
  it('skips records without a usable size or place', () => {
    expect(placeTrees([tree(0, 0, 0, 2), tree(Number.NaN, 0, 8, 2)], MODELS).trees).toHaveLength(0);
  });
});

describe('genericKinds', () => {
  const nowhere = () => false;
  it('completes a palm row', () => {
    const row = [0, 8, 16, 24, 32].map((x, i) => tree(x, 0, 11 + 0.3 * i, 2.4, i % 2 ? 'broadleaf_medium' : 'palm_fan'));
    expect(genericKinds(row, nowhere)).toEqual([null, 'fan_palm', null, 'fan_palm', null]);
  });
  it('leaves a wide tree next to palms a broadleaf tree', () => {
    const row = [tree(0, 0, 11, 2.2, 'palm_fan'), tree(8, 0, 11, 5, 'broadleaf_medium'), tree(16, 0, 11, 2.2, 'palm_fan')];
    expect(genericKinds(row, nowhere)[1]).not.toBe('fan_palm');
  });
  it('takes a tall thin tree that stands alone for a palm, but not a piece of a grove', () => {
    expect(genericKinds([tree(0, 0, 20, 1.8, 'broadleaf_large')], nowhere)).toEqual(['fan_palm']);
    const grove = [tree(0, 0, 20, 1.8, 'broadleaf_large'), tree(3, 0, 19, 2.6, 'broadleaf_large'), tree(-3, 1, 21, 2.6, 'broadleaf_large')];
    expect(genericKinds(grove, nowhere)[0]).not.toBe('fan_palm');
  });
});

describe('fitTo', () => {
  /** Where the outermost and the highest leaf of a model end up, as in the vertex shader. */
  const drawn = (v: VariantSize, h: number, r: number) => {
    const f = fitTo(v, h, r);
    const [side, top] = v.reach;
    const wood = v.height - top;
    return { height: Math.min(wood, v.base) * f.trunk + Math.max(0, wood - v.base) * f.crown + top * f.leaf, radius: (v.radius - side) * f.side + side * f.leaf, ...f };
  };
  it('reaches the measured height and radius', () => {
    for (const v of MODELS) {
      for (const k of [0.75, 1, 1.4]) {
        const want = plausibleSize(v.kind, { height: v.height * k, crownRadius: v.radius * k });
        const got = drawn(v, want.height, want.radius);
        expect(Math.abs(got.height - want.height), `${v.kind} x${k}`).toBeLessThan(0.05 * want.height + 0.1);
        if (!v.kind.includes('palm')) expect(Math.abs(got.radius - want.radius), `${v.kind} x${k}`).toBeLessThan(0.05 * want.radius + 0.05);
      }
    }
  });
  it('changes nothing at the size of the model', () => {
    for (const v of MODELS.filter((m) => !m.kind.includes('palm'))) {
      const f = fitTo(v, v.height, v.radius);
      for (const k of [f.side, f.crown, f.leaf, f.girth]) expect(Math.abs(k - 1), v.kind).toBeLessThan(0.1);
    }
  });
  it('never turns a tree inside out', () => {
    for (const v of MODELS) {
      for (const h of [2, 5, 12, 30, 45]) {
        for (const r of [0.6, 2, 5, 11]) {
          const s = plausibleSize(v.kind, { height: h, crownRadius: r });
          for (const k of Object.values(fitTo(v, s.height, s.radius))) expect(k).toBeGreaterThanOrEqual(0);
        }
      }
    }
  });
});

it('knows every kind it can choose', () => {
  expect(new Set(KINDS).size).toBe(KINDS.length);
  const got = placeTrees(Array.from({ length: 400 }, (_, i) => tree(i * 31, (i % 13) * 47, 3 + (i % 25), 1 + (i % 9) * 0.6)), MODELS).kinds;
  for (const k of Object.keys(got)) expect(KINDS).toContain(k);
});

it('tests the campus outline', () => {
  const ring: [number, number][] = [[0, 0], [10, 0], [10, 10], [0, 10]];
  expect(insideRing(ring, 5, 5)).toBe(true);
  expect(insideRing(ring, 15, 5)).toBe(false);
});
