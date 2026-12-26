/**
 * The corner's ground (shared/corner.ts), ahead of time: the campus chunks that touch the corner, with the heights
 * pipeline/wear/surface.py measured inside its box. Outside it every triangle is the shipped one (stitch-ground.ts). The game loads
 * these chunks in place of the ordinary ones when the corner is on.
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
import { GROUND_DIR, GROUND_INDEX, packChunk, packGrid, unpackChunk, type GroundIndex, type GroundIndexChunk } from '../../../src/nature/ground/pack';
import { GroundQuery, type GroundHit } from '../../../src/nature/ground/query';
import { LOOKS, SURF } from '../../../src/nature/ground/surfaces';
import type { Zone } from '../../../src/nature/ground/zones';
import { WEAR_GROUND, type WearGround } from '../../../src/nature/wear/files';
import { fixedPlaces, groundInput, json, pub, root } from './ground-input';
import { simplifyChunk } from './simplify-ground';
import { chunkOf, convex, cut, meet, openEdges, settle, share, triangles } from './stitch-ground';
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
const pieces = [convex([[CORNER.minX, CORNER.minZ], [CORNER.maxX, CORNER.minZ], [CORNER.maxX, CORNER.maxZ], [CORNER.minX, CORNER.maxZ]])];
// beds that reach past the border keep their own height up to the wall round them, face included
for (const r of sealed) if (r.some(([x, z]) => x < CORNER.minX || x > CORNER.maxX || z < CORNER.minZ || z > CORNER.maxZ)) pieces.push(convex(r, 0.02));
const seam = { most: 0, alone: 0, open: 0, length: 0 };
for (const full of built.mesh.chunks) {
  if (!touches(full)) continue;
  const old = shipped.find((c) => c.ix === full.ix && c.iz === full.iz)!;
  const grid = packGrid(index, full.ix, full.iz);
  const near = (p: ArrayLike<number>): [number, number, number] => [grid.x0 + Math.round((p[0]! - grid.x0) / grid.step) * grid.step, grid.yBase + Math.round((p[1]! - grid.yBase) / grid.yStep) * grid.yStep, grid.z0 + Math.round((p[2]! - grid.z0) / grid.step) * grid.step];
  const { outside } = cut(triangles(old), pieces);
  const { inside } = cut(triangles(full), pieces);
  settle(outside, pieces, near);
  settle(inside, pieces, near);
  const { most, alone } = meet(inside, outside, pieces);
  settle(inside, pieces, near);
  // first the shipped corners into the new edges: merging leaves the edge alone, so both sides end up with the same ones
  const fine = await simplifyChunk(chunkOf(full, share(inside, outside, pieces, 0.04), (p) => [p[0], p[1], p[2]]), CORNER_ERROR, fixed);
  const kept = triangles(fine);
  const c = chunkOf(full, [...share(outside, [...kept, ...outside], pieces), ...kept], near);
  const gaps = openEdges(c, pieces);
  seam.most = Math.max(seam.most, most);
  seam.alone += alone;
  seam.open += gaps.open;
  seam.length += gaps.length;
  const raw = packChunk(c, grid);
  const packed = deflateSync(raw, { level: 9, mem: 9 });
  const info: GroundIndexChunk = { ix: c.ix, iz: c.iz, file: `c${c.ix}_${c.iz}.bin`, bytes: packed.byteLength, raw: raw.byteLength, vertices: c.positions.length / 3, triangles: c.indices.length / 3, min: c.min, max: c.max };
  files.set(info.file, packed);
  out.push(info);
  fresh.push(unpackChunk(inflateSync(packed), info, grid));
}
console.log(`[wear] seam: new corners moved by at most ${(seam.most * 1000).toFixed(1)} mm to meet the shipped ground, ${seam.alone} met nothing; ${seam.open} open edges, ${seam.length.toFixed(2)} m`);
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
// a cut triangle lies in the plane it had, to the rounding of the file
if (moved > 0.003) throw new Error('the corner changes the ground outside its box');
if (seam.length > 0.5) throw new Error('the corner does not close with the ground round it');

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
