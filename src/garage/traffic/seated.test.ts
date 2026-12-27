import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import { TYPES } from '../../cars/catalog';
import { sitterShape } from './seated';

it('every type of car has its driver on its own seat', () => {
  for (const [type, { file, seat }] of Object.entries(TYPES)) {
    const b = readFileSync(`public/models/cars/${file}.glb`), json = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString()) as { nodes: { name?: string; translation?: number[] }[] };
    const at = json.nodes.find((n) => n.name === 'seat_L')!.translation!;
    at.forEach((x, i) => expect(Math.abs(x - seat[i]!), `${type} ${i}`).toBeLessThan(0.02));
  }
});
it('a sitter is light and fits under a roof', () => {
  const g = sitterShape();
  g.computeBoundingBox();
  expect(g.index!.count / 3).toBeLessThan(900);
  expect(g.boundingBox!.max.y).toBeLessThan(0.93);
  expect(g.boundingBox!.min.y).toBeGreaterThan(-0.12);
});
