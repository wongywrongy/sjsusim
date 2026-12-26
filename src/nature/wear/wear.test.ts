import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CORNER } from '../../../shared/corner';
import type { StructuresFile } from '../../../shared/types';
import { checkStructures, StructureFloors } from '../../player/structures';
import { groundWear } from '../ground/layer';
import { withLayers } from '../ground/material';
import atlas from './atlas.json';
import { decalGeometry, type DecalList } from './decals';
import { WEAR_DEFINE, WEAR_LATE, WEAR_MAIN, WEAR_PARS } from './shader';
import { levelTreads } from './steps';

const read = <T>(path: string): T => JSON.parse(readFileSync(new URL(`../../../public/data/${path}`, import.meta.url), 'utf8')) as T;
const wear = { define: WEAR_DEFINE, uniforms: {}, pars: WEAR_PARS, main: WEAR_MAIN, late: WEAR_LATE };

describe('the ground without the corner', () => {
  it('has nothing of the wear in it', () => {
    expect(groundWear.layer).toBeNull(); // nothing sets it but the system that index.ts makes while the corner is on
    const plain = withLayers([]);
    expect(plain.late).toBe('');
    expect(plain.pars + plain.surface).not.toMatch(/uWear|G_WEAR|wearDetail/);
  });

  it('gets it whole, after the photo layer and before the colour is handed over', () => {
    const plain = withLayers([]);
    const both = withLayers([{ define: 'PHOTO_LAYER', uniforms: {}, pars: 'PHOTO PARS', main: 'PHOTO MAIN' }, wear]);
    const at = (s: string): number => both.surface.indexOf(s);
    expect(at('PHOTO MAIN')).toBeGreaterThan(0);
    expect(at(WEAR_MAIN)).toBeGreaterThan(at('PHOTO MAIN'));
    expect(at('diffuseColor.rgb = gAlbedo;')).toBeGreaterThan(at(WEAR_MAIN));
    // with the two blocks cut out it is the plain ground again
    expect(both.surface.replace(/#ifdef (PHOTO_LAYER|G_WEAR)\n[\s\S]*?\n#endif\n(?=#ifdef G_WEAR|diffuseColor)/g, '')).toBe(plain.surface);
  });
});

describe('the south steps', () => {
  const { file } = checkStructures(read<unknown>('structures.json'));
  const flat = levelTreads(file);
  const of = (f: StructuresFile, building: string) => f.structures.find((s) => s.building === building)!;

  it('are level treads, and nothing else changes', () => {
    const before = of(file, CORNER.building);
    const after = of(flat, CORNER.building);
    const treads = after.floors.filter((f) => f.id.startsWith('south steps'));
    expect(treads).toHaveLength(6); // heights as drawn, measured along the flight in the game
    expect(treads.map((t) => t.y!.toFixed(3))).toEqual(['0.240', '0.130', '0.020', '-0.090', '-0.200', '-0.310']);
    expect(after.floors.filter((f) => !f.id.startsWith('south steps'))).toEqual(before.floors.filter((f) => f.id !== 'south steps'));
    expect(flat.structures.filter((s) => s.building !== CORNER.building)).toEqual(file.structures.filter((s) => s.building !== CORNER.building));
  });

  it('leave no gap from the terrace to the foot', () => {
    const floors = new StructureFloors();
    for (const f of of(flat, CORNER.building).floors) floors.add(f);
    const [x0, z0, , x1, z1] = of(file, CORNER.building).floors.find((f) => f.id === 'south steps')!.slope!;
    let last = Infinity;
    for (let t = 0.001; t < 1; t += 0.004) {
      const y = floors.floorAt(x0 + (x1 - x0) * t - 2, z0 + (z1 - z0) * t + 1.185, 1)!;
      expect(y).not.toBeNull();
      expect(last === Infinity ? 0 : last - y).toBeLessThan(0.12);
      expect(y).toBeLessThanOrEqual(last + 0.01);
      last = y;
    }
  });
});

describe('marks and litter', () => {
  const list = read<DecalList>('nature/wear/decals.json');

  it('lie inside the corner and are on the sheet', () => {
    expect(list.kind.length).toBeGreaterThan(1000);
    for (const column of [list.x, list.z, list.turn, list.size, list.tone, list.alpha]) expect(column).toHaveLength(list.kind.length);
    expect(list.kinds.every((k) => k in atlas.items)).toBe(true);
    expect(list.x.every((x) => x / 100 > CORNER.minX && x / 100 < CORNER.maxX)).toBe(true);
    expect(list.z.every((z) => z / 100 > CORNER.minZ && z / 100 < CORNER.maxZ)).toBe(true);
  });

  it('follow the ground, and never climb a wall beside them', () => {
    const wall = (x: number): number => (x > 200 ? 0.55 : 0) + 0.02 * x;
    const g = decalGeometry(list, wall);
    const p = g.getAttribute('position');
    expect(g.index!.count / 3).toBeLessThan(10_000);
    let k = 0;
    for (let i = 0; i < p.count; i++) if (Math.abs(p.getY(i) - wall(p.getX(i))) > 0.04) k++;
    expect(k).toBeLessThan(p.count * 0.02); // those that reach past the wall's foot stay low
    const one: DecalList = { kinds: ['pile_a'], kind: [0], x: [19990], z: [-10000], turn: [0], size: [100], tone: [100], alpha: [100] };
    const q = decalGeometry(one, wall).getAttribute('position');
    for (let i = 0; i < q.count; i++) expect(q.getY(i)).toBeLessThan(0.02 * q.getX(i) + 0.01);
  });
});
