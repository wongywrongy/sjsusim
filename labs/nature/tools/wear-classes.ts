/**
 * Which surface class the shipped ground has at every 5 cm of the corner, for the python steps (pipeline/wear/).
 *
 *   npx tsx labs/nature/tools/wear-classes.ts      writes data/cache/wear_classes.bin
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { inflateSync } from 'three/addons/libs/fflate.module.js';
import { CORNER } from '../../../shared/corner';
import { GROUND_DIR, GROUND_INDEX, packGrid, unpackChunk, type GroundIndex } from '../../../src/nature/ground/pack';
import { GroundQuery, type GroundHit } from '../../../src/nature/ground/query';
import { json, pub, root } from './ground-input';

const index = json<GroundIndex>(GROUND_INDEX);
const chunks = index.chunks.map((c) => unpackChunk(inflateSync(readFileSync(join(pub, GROUND_DIR, c.file))), c, packGrid(index, c.ix, c.iz)));
const q = new GroundQuery({ chunks, bounds: index.bounds, chunkSize: index.chunkSize, triangles: 0, vertices: 0, trianglesBySurf: new Uint32Array(256), flights: [], unrestored: 0 }, { heightAt: () => 0 }, index.gridAngle);
const STEP = 0.05;
const margin = 2;
const w = Math.round((CORNER.maxX - CORNER.minX + 2 * margin) / STEP);
const d = Math.round((CORNER.maxZ - CORNER.minZ + 2 * margin) / STEP);
const out = new Uint8Array(w * d);
const hit = {} as GroundHit;
for (let j = 0; j < d; j++) for (let i = 0; i < w; i++) out[j * w + i] = q.sample(CORNER.minX - margin + (i + 0.5) * STEP, CORNER.minZ - margin + (j + 0.5) * STEP, hit) ? hit.surf : 255;
mkdirSync(join(root, 'data/cache'), { recursive: true });
writeFileSync(join(root, 'data/cache/wear_classes.bin'), out);
console.log(`[wear] classes ${w} x ${d}, grid bearing ${((index.gridAngle * 180) / Math.PI).toFixed(2)} degrees`);
