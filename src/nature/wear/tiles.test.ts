import { existsSync, readFileSync } from 'node:fs';
import { inflateRawSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { readMarks, type CampusIndex } from './marks';
import { layerOf, NEAR, REGION, SIDE, tilesAround } from './tiles';

const data = new URL('../../../public/data/nature/wear/', import.meta.url);

describe('the wear tiles across campus', () => {
  it('give every tile round the player a layer of its own', () => {
    for (let a = -300; a < 600; a += 37.3) for (let b = -300; b < 500; b += 41.9) {
      const want = tilesAround(a, b);
      expect(new Set(want.map((t) => layerOf(t.i, t.j))).size).toBe(SIDE * SIDE);
    }
  });

  it('have faded out before the loaded ones end', () => {
    for (let a = 0; a < REGION.tile; a += 1.7) {
      const want = tilesAround(REGION.a0 + 240 + a, REGION.b0 + 240);
      const i = want.map((t) => t.i);
      const [from, to] = [REGION.a0 + Math.min(...i) * REGION.tile, REGION.a0 + (Math.max(...i) + 1) * REGION.tile];
      expect(Math.min(REGION.a0 + 240 + a - from, to - REGION.a0 - 240 - a)).toBeGreaterThanOrEqual(NEAR[1]);
    }
  });

  it('come with marks that lie on their own tile, and a picture each', () => {
    const index = JSON.parse(readFileSync(new URL('campus.json', data), 'utf8')) as CampusIndex;
    const raw = readFileSync(new URL('marks.bin', data));
    const turn = 0.5360212930899856;
    const lists = readMarks(new Uint8Array(inflateRawSync(raw)), index, turn);
    expect(lists.size).toBe(index.tiles.length);
    for (const [name, list] of lists) {
      expect(existsSync(new URL(`../../../public/textures/nature/wear/campus/${name}.ktx2`, import.meta.url)), name).toBe(true);
      const [i, j] = name.split('_').map(Number) as [number, number];
      list.x.forEach((x, k) => {
        const [px, pz] = [x / 100, list.z[k]! / 100];
        const a = px * Math.cos(turn) - pz * Math.sin(turn) - REGION.a0;
        const b = px * Math.sin(turn) + pz * Math.cos(turn) - REGION.b0;
        if (Math.floor(a / REGION.tile + 1e-6) !== i || Math.floor(b / REGION.tile + 1e-6) !== j) throw new Error(`${name}: mark ${k} is at ${a}, ${b}`);
        if (!index.kinds[list.kind[k]!]) throw new Error(`${name}: mark ${k} has no kind`);
      });
    }
  });
});
