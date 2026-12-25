import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { AreaFeature, Manifest, PathFeature, TreeRecord, XZ } from '../../../shared/types';
import { CLEAR_WALK, Walks, Walls } from './around';
import { insideRing, lowestLeaf, placeTrees, type VariantSize } from './placement';

const block = (x0: number, z0: number, x1: number, z1: number): XZ[] => [[x0, z0], [x1, z0], [x1, z1], [x0, z1]];
const tree = (x: number, z: number, height = 12, crownRadius = 4): TreeRecord => ({ x, y: 0, z, height, crownRadius, species: 'plane', source: 'lidar' });
const PLANE: VariantSize = { kind: 'plane', height: 13, radius: 4, base: 3, reach: [0.4, 0.4], low: [3, -0.6] };

describe('crowns and walls', () => {
  const walls = new Walls([{ footprint: [{ outer: block(0, 0, 20, 20) }], baseY: 0, height: 15 }]);
  it('lean and narrow until they are outside, without moving the trunk or its thickness', () => {
    const [t] = placeTrees([tree(-2, 10)], [PLANE], { walls }).trees;
    const [free] = placeTrees([tree(-2, 10)], [PLANE]).trees;
    expect([t!.x, t!.z, t!.fit.girth]).toEqual([-2, 10, free!.fit.girth]);
    expect(t!.lean[0]).toBeLessThan(0);
    expect(-(t!.x + t!.lean[0])).toBeGreaterThanOrEqual(t!.radius);
    expect(t!.radius).toBeGreaterThan(2);
  });
  it('are left alone in the open and over a low roof', () => {
    expect(placeTrees([tree(-9, 10)], [PLANE], { walls }).trees[0]).toEqual(placeTrees([tree(-9, 10)], [PLANE]).trees[0]);
    const low = new Walls([{ footprint: [{ outer: block(0, 0, 20, 20) }], baseY: 0, height: 3.5 }]);
    const [t] = placeTrees([tree(-2, 10)], [PLANE], { walls: low }).trees;
    expect(t!.radius).toBe(4);
    expect(lowestLeaf(PLANE, t!.fit)).toBeGreaterThan(3.5);
  });
  it('do not stand inside a building, but may stand in its courtyard', () => {
    expect(placeTrees([tree(10, 10)], [PLANE], { walls }).trees).toHaveLength(0);
    const ring = new Walls([{ footprint: [{ outer: block(0, 0, 40, 40), holes: [block(12, 12, 28, 28)] }], baseY: 0, height: 15 }]);
    expect(placeTrees([tree(20, 20)], [PLANE], { walls: ring }).trees[0]!.radius).toBe(4);
  });
});

it('raises crowns over walks', () => {
  const lawn = { id: 'g', kind: 'grass', polygon: { outer: block(-50, -50, 50, 50) }, tags: {} } as AreaFeature;
  const walks = new Walks([lawn], [{ width: 3, points: [[0, -50], [0, 50]] }]);
  const small = (x: number) => placeTrees([tree(x, 0, 7, 2.5)], [PLANE], { walks }).trees[0]!;
  expect(lowestLeaf(PLANE, small(1).fit)).toBeGreaterThan(CLEAR_WALK - 0.02);
  expect(lowestLeaf(PLANE, small(20).fit)).toBeLessThan(CLEAR_WALK);
});

const read = <T>(file: string): T => JSON.parse(readFileSync(new URL(`../../../public/${file}`, import.meta.url), 'utf8')) as T;
const has = ['data/trees.json', 'data/manifest.json', 'data/areas.json', 'data/paths.json', 'models/nature/trees/trees.json'].every((f) => existsSync(new URL(`../../../public/${f}`, import.meta.url)));

describe.runIf(has)('the whole map', () => {
  const records = read<TreeRecord[]>('data/trees.json');
  const areas = read<AreaFeature[]>('data/areas.json');
  const buildings = read<Manifest>('data/manifest.json').buildings;
  const { variants } = read<{ variants: VariantSize[] }>('models/nature/trees/trees.json');
  const campus = areas.find((a) => a.kind === 'campus')!.polygon.outer;
  const walls = new Walls(buildings);
  const walks = new Walks(areas, read<PathFeature[]>('data/paths.json'));
  const onCampus = (x: number, z: number) => insideRing(campus, x, z);
  const placed = placeTrees(records, variants, { onCampus, walls, walks });

  it('has no crown inside a building', () => {
    const bad = placed.trees.filter((t) => {
      const v = variants[t.variant]!;
      const from = t.y + Math.max(v.kind.includes('palm') ? t.base : lowestLeaf(v, t.fit), 0);
      return walls.distance(t.x + t.lean[0], t.z + t.lean[1], from + 0.2, t.radius + 1) < t.radius * 0.98;
    });
    const inCampus = bad.filter((t) => onCampus(t.x, t.z));
    console.log(`${placed.trees.length} trees, ${placed.leaning} moved or narrowed for a wall, ${placed.inside} not drawn (inside a building), still touching: ${bad.length} (${inCampus.length} on campus)`,
      bad.slice(0, 12).map((t) => `${variants[t.variant]!.kind} ${t.x.toFixed(1)},${t.z.toFixed(1)} h${t.height.toFixed(0)} r${t.radius.toFixed(1)}`).join('; '));
    expect(inCampus.length).toBeLessThanOrEqual(3);
    expect(bad.length / placed.trees.length).toBeLessThan(0.01);
  });
  it('has nobody walk into leaves', () => {
    const low = placed.trees.filter((t) => {
      const v = variants[t.variant]!;
      return onCampus(t.x, t.z) && t.height > 4.5 && !v.kind.includes('palm') && !['redwood', 'cedar', 'cypress'].includes(v.kind) && walks.clearance(t.x, t.z, t.radius) >= CLEAR_WALK && lowestLeaf(v, t.fit) < 2.3;
    });
    console.log(`campus trees over walks with leaves under 2.3 m: ${low.length}`, low.slice(0, 8).map((t) => `${variants[t.variant]!.kind} ${t.x.toFixed(1)},${t.z.toFixed(1)} h${t.height.toFixed(1)} low ${lowestLeaf(variants[t.variant]!, t.fit).toFixed(2)}`).join('; '));
    expect(low.length).toBeLessThan(12);
  });
  it('leaves every trunk where it stands and as thick as the collision has it', () => {
    const plain = new Map(placeTrees(records, variants, { onCampus }).trees.map((t) => [t.record, t]));
    for (const t of placed.trees) expect([t.x, t.z, t.variant, t.fit.girth]).toEqual([plain.get(t.record)!.x, plain.get(t.record)!.z, plain.get(t.record)!.variant, plain.get(t.record)!.fit.girth]);
  });
});
