import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { deckHeights, type GarageData, levelAt, levelsSeen, seenBits, toGrid, toWorld } from './files';

const d = JSON.parse(readFileSync('public/data/garage/south.json', 'utf8')) as GarageData;
const built = JSON.parse(readFileSync('public/data/structures.json', 'utf8')) as { structures: { building: string; floors: { ring: [number, number][]; y?: number; slope?: [number, number, number, number, number, number] }[] }[] };

describe('garage data', () => {
  it('goes from grid to world and back', () => {
    const [x, z] = toWorld(d, 12.5, -30.25);
    const back = toGrid(d, x, d.anchor[1] + 3, z);
    [12.5, -30.25, 3].forEach((q, i) => expect(back[i]).toBeCloseTo(q, 6));
  });

  it('has its decks where people stand on them', () => {
    const floors = built.structures.filter((s) => s.building === d.building).flatMap((s) => s.floors);
    const heights = floors.filter((f) => f.y !== undefined).map((f) => f.y! - d.anchor[1]);
    for (const f of d.floors) if (f.kind === 'deck') expect(Math.min(...heights.map((h) => Math.abs(h - f.z[0])))).toBeLessThan(0.02);
  });

  it('gives every bay one id, and stands it on its level', () => {
    const ids = d.rows.flatMap((r) => r.spots.map((_, i) => `${r.id}.${i}`));
    expect(new Set(ids).size).toBe(ids.length);
    for (const r of d.rows) {
      const [u, v] = [0, 1].map((k) => r.from[k]! + r.step[k]! * 0.5 + r.into[k]! * 0.5) as [number, number];
      const z = deckHeights(d, u, v)[r.level]!;
      expect(levelAt(d, u, v, z), r.id).toBe(r.level);
    }
  });

  it('always draws the level you stand on, and everything from outside', () => {
    const bits = seenBits(d);
    const all = (1 << d.levels.length) - 1;
    expect(levelsSeen(d, bits, 500, 0, 1)).toBe(all);
    for (let k = 0; k < d.levels.length; k++) expect((levelsSeen(d, bits, 55, 20, deckHeights(d, 55, 20)[k]! + 1.6) >> k) & 1).toBe(1);
  });

  it('has its car openings on the edge of the deck', () => {
    const [u0, u1, v0, v1] = d.bounds;
    expect(d.gates.length).toBe(4);
    for (const q of d.gates) expect(Math.min(Math.abs(q.u - u0), Math.abs(q.u - u1), Math.abs(q.v - v0), Math.abs(q.v - v1)), q.id).toBeLessThan(0.01);
  });
});
