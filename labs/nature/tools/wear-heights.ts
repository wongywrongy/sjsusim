/**
 * Height and surface class of the finished corner ground at every 5 cm, for the masks and the decals (pipeline/wear/).
 *
 *   npx tsx labs/nature/tools/wear-heights.ts      writes data/cache/wear_heights.f32 and wear_surf.u8
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { inflateSync } from 'three/addons/libs/fflate.module.js';
import { CORNER } from '../../../shared/corner';
import { GROUND_DIR, GROUND_INDEX, packGrid, unpackChunk, type GroundIndex } from '../../../src/nature/ground/pack';
import { GroundQuery, type GroundHit } from '../../../src/nature/ground/query';
import { WEAR_DIR, WEAR_GROUND, type WearGround } from '../../../src/nature/wear/files';
import { json, pub, root } from './ground-input';

const index = json<GroundIndex>(GROUND_INDEX);
const wear = json<WearGround>(WEAR_GROUND);
const own = new Set(wear.chunks.map((c) => `${c.ix},${c.iz}`));
const chunks = [...index.chunks.filter((c) => !own.has(`${c.ix},${c.iz}`)).map((c) => ({ c, dir: GROUND_DIR })), ...wear.chunks.map((c) => ({ c, dir: WEAR_DIR }))]
  .map(({ c, dir }) => unpackChunk(inflateSync(readFileSync(join(pub, dir, c.file))), c, packGrid(index, c.ix, c.iz)));
const q = new GroundQuery({ chunks, bounds: index.bounds, chunkSize: index.chunkSize, triangles: 0, vertices: 0, trianglesBySurf: new Uint32Array(256), flights: [], unrestored: 0 }, { heightAt: () => 0 }, index.gridAngle);
const STEP = 0.05;
const margin = 2;
const w = Math.round((CORNER.maxX - CORNER.minX + 2 * margin) / STEP);
const d = Math.round((CORNER.maxZ - CORNER.minZ + 2 * margin) / STEP);
const y = new Float32Array(w * d);
const s = new Uint8Array(w * d);
const hit = {} as GroundHit;
for (let j = 0; j < d; j++) {
  for (let i = 0; i < w; i++) {
    const x = CORNER.minX - margin + (i + 0.5) * STEP;
    const z = CORNER.minZ - margin + (j + 0.5) * STEP;
    s[j * w + i] = q.sample(x, z, hit) ? hit.surf : 255;
    y[j * w + i] = q.heightAt(x, z);
  }
}
writeFileSync(join(root, 'data/cache/wear_heights.f32'), y);
writeFileSync(join(root, 'data/cache/wear_surf.u8'), s);
console.log(`[wear] heights ${w} x ${d}`);
