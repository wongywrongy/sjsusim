/**
 * The corner's ground (shared/corner.ts), ahead of time: the campus chunks that touch the corner, built again with the heights
 * pipeline/wear/surface.py measured. The game loads them in place of the ordinary ones when the corner is on.
 *
 *   npx tsx labs/nature/tools/build-wear.ts            write public/data/nature/wear/ground.json and its chunks
 *   npx tsx labs/nature/tools/build-wear.ts --check    build in memory and compare
 *
 * Run it after build-ground.ts, whenever that one has to run.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { deflateSync, inflateSync } from 'three/addons/libs/fflate.module.js';
import { CORNER } from '../../../shared/corner';
import type { XZ } from '../../../shared/types';
import { buildGround } from '../../../src/nature/ground/build';
import { GROUND_DIR, GROUND_INDEX, packChunk, packGrid, snapChunk, unpackChunk, type GroundIndex, type GroundIndexChunk } from '../../../src/nature/ground/pack';
import { GroundQuery, type GroundHit } from '../../../src/nature/ground/query';
import { LOOKS, SURF } from '../../../src/nature/ground/surfaces';
import type { Zone } from '../../../src/nature/ground/zones';
import { WEAR_GROUND, type WearGround } from '../../../src/nature/wear/files';
import { fixedPlaces, groundInput, json, pub, root } from './ground-input';
import { simplifyChunk } from './simplify-ground';
import { cornerZones, heightWeight, insideRing, type Lift } from './wear-zones';

/** Merging flat ground may move the corner's by this much, in meters: less than on the campus, for it is looked at up close. */
const CORNER_ERROR = 0.012;
const check = process.argv.includes('--check');
const index = json<GroundIndex>(GROUND_INDEX);
const { terrain, trees, plan } = groundInput();

// the ground as it is shipped: it says which class each place has, and what must not change outside the corner
const shipped = index.chunks.map((c) => unpackChunk(inflateSync(readFileSync(join(pub, GROUND_DIR, c.file))), c, packGrid(index, c.ix, c.iz)));
const asMesh = (chunks: typeof shipped) => ({ chunks, bounds: index.bounds, chunkSize: index.chunkSize, triangles: 0, vertices: 0, trianglesBySurf: new Uint32Array(256), flights: [], unrestored: 0 });
const before = new GroundQuery(asMesh(shipped), terrain, index.gridAngle);
const hit = {} as GroundHit;
const surfAt = (x: number, z: number): number => (before.sample(x, z, hit) ? hit.surf : 255);

/** Height of the drawn ground at walking level: where it was laid lower (streets) or built up (steps), the terrain it came from. */
const level = (x: number, z: number, under: number): number => (!before.sample(x, z, hit) || hit.surf === SURF.steps ? under : hit.y - LOOKS[hit.surf].yOffset);

let zones: Zone[] = [];
let lifts: Lift[] = [];
let sealed: XZ[][] = [];
const built = buildGround(plan.input, terrain, {
  ...plan.options,
  zones: (old) => {
    const z = cornerZones(root, old, (x, z) => level(x, z, old.heightAt(x, z)), trees, index.gridAngle, surfAt);
    zones = z.zones;
    lifts = z.lifts;
    sealed = z.sealed;
    return z;
  },
});

const touches = (c: { ix: number; iz: number }): boolean => {
  const x = index.bounds.minX + c.ix * index.chunkSize;
  const z = index.bounds.minZ + c.iz * index.chunkSize;
  return x < CORNER.maxX && x + index.chunkSize > CORNER.minX && z < CORNER.maxZ && z + index.chunkSize > CORNER.minZ;
};
const fixed = fixedPlaces();
const files = new Map<string, Uint8Array>();
const out: GroundIndexChunk[] = [];
const fresh = [];
for (const full of built.mesh.chunks) {
  if (!touches(full)) continue;
  const c = await simplifyChunk(full, CORNER_ERROR, fixed);
  const grid = packGrid(index, c.ix, c.iz);
  snapChunk(c, grid);
  const raw = packChunk(c, grid);
  const packed = deflateSync(raw, { level: 9, mem: 9 });
  const info: GroundIndexChunk = { ix: c.ix, iz: c.iz, file: `c${c.ix}_${c.iz}.bin`, bytes: packed.byteLength, raw: raw.byteLength, vertices: c.positions.length / 3, triangles: c.indices.length / 3, min: c.min, max: c.max };
  files.set(info.file, packed);
  out.push(info);
  fresh.push(unpackChunk(inflateSync(packed), info, grid));
}
const text = `${JSON.stringify({ source: index.source, chunks: out, lifts: lifts.map((l) => ({ ring: l.ring.map((p) => [Math.round(p[0] * 1000) / 1000, Math.round(p[1] * 1000) / 1000] as XZ), rise: Math.round(l.rise * 1000) / 1000 })) } satisfies WearGround)}\n`;

const was = index.chunks.filter(touches).reduce((s, c) => s + c.triangles, 0);
const now = out.reduce((s, c) => s + c.triangles, 0);
console.log(`[wear] ${out.map((c) => `${c.file} ${c.triangles} triangles, ${(c.bytes / 1024).toFixed(0)} kB`).join('; ')}: ${now - was} triangles and ${((out.reduce((s, c) => s + c.bytes, 0) - index.chunks.filter(touches).reduce((s, c) => s + c.bytes, 0)) / 1024).toFixed(0)} kB more than without the corner; ${zones.length} zones, ${lifts.length} lifted slabs; unrestored ${built.mesh.unrestored} (campus ${index.unrestored})`);

// outside the corner nothing may move, and inside it the mesh must follow the heights it was made from
const after = new GroundQuery(asMesh([...shipped.filter((c) => !touches(c)), ...fresh]), terrain, index.gridAngle);
let moved = 0;
for (let x = CORNER.minX - 40; x < CORNER.maxX + 40; x += 0.37) {
  for (let z = CORNER.minZ - 40; z < CORNER.maxZ + 40; z += 0.37) {
    if (heightWeight(x, z) > 0 || sealed.some((r) => insideRing(x, z, r))) continue;
    const d = Math.abs(after.heightAt(x, z) - before.heightAt(x, z));
    moved = Math.max(moved, d);
  }
}
console.log(`[wear] largest change of height outside the corner: ${(moved * 1000).toFixed(1)} mm`);
// The same heights, but other triangles where a large cell had to be cut to reach the corner: inside the campus mesh's own
// tolerance of 15 cm.
if (moved > 0.1) throw new Error('the corner changes the ground outside its box');

const dir = join(pub, WEAR_GROUND, '..');
files.set('ground.json', new TextEncoder().encode(text));
if (check) {
  const stale = [...files].filter(([n, b]) => !existsSync(join(dir, n)) || !Buffer.from(b).equals(readFileSync(join(dir, n)))).map(([n]) => n);
  if (stale.length) {
    console.error(`[wear] out of date: ${stale.join(', ')}. Run: npx tsx labs/nature/tools/build-wear.ts`);
    process.exit(1);
  }
  console.log('[wear] up to date');
} else {
  mkdirSync(dir, { recursive: true });
  for (const [n, b] of files) writeFileSync(join(dir, n), b);
}
