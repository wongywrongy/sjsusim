/**
 * Build the ground once, ahead of time, so the game only has to load it.
 *
 *   npx tsx labs/nature/tools/build-ground.ts            build and write public/models/nature/ground/
 *   npx tsx labs/nature/tools/build-ground.ts --check    build in memory and compare with what is shipped (exit 1 if stale)
 *   npx tsx labs/nature/tools/build-ground.ts --measure  also time unpacking and say how many bytes a start needs
 *
 * Run it after anything the ground is made from has changed: the data files in GROUND_FILES
 * (src/nature/ground/input.ts), the manifest's footprints, the street outline (src/streets/surface.ts)
 * or the builder itself (src/nature/ground/, src/nature/terrain.ts). It belongs after the nav step of
 * `npm run data`.
 *
 * Same input, same bytes: chunks are written in a fixed order, nothing is timestamped, and deflate comes
 * from fflate, not from Node's zlib (which depends on the CPU).
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateSync, inflateSync } from 'three/addons/libs/fflate.module.js';
import type { AreaFeature, Manifest, PathFeature, RoadGraph, StructuresFile, TerrainMeta, TreeRecord } from '../../../shared/types';
import { buildGround } from '../../../src/nature/ground/build';
import type { StreetOutlines } from '../../../src/nature/ground/classify';
import { CONTEXT_FILE, CONTEXT_PLANES, contextPixels } from '../../../src/nature/ground/context';
import { bakeContext } from '../../../src/nature/ground/contextBake';
import { GROUND_FILES, groundPlan } from '../../../src/nature/ground/input';
import { GROUND_DIR, GROUND_FORMAT, GROUND_INDEX, packChunk, packFrame, packGrid, snapChunk, unpackChunk, type GroundIndex, type GroundIndexChunk } from '../../../src/nature/ground/pack';
import { GroundQuery } from '../../../src/nature/ground/query';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';
import { MEASURED, streetSurface } from '../../../src/streets/surface';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const pub = join(root, 'public');
const check = process.argv.includes('--check');
const measure = process.argv.includes('--measure');
const json = <T>(path: string): T => JSON.parse(readFileSync(join(pub, path), 'utf8')) as T;
const list = <T>(path: string, key: string): T[] => {
  const d = json<T[] | Record<string, T[]>>(path);
  return Array.isArray(d) ? d : (d[key] ?? []);
};
const sha = (bytes: Uint8Array | string): string => createHash('sha256').update(bytes).digest('hex');
const same = (a: ArrayLike<number>, b: ArrayLike<number>): boolean => {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
};

const t0 = performance.now();
const meta = json<TerrainMeta>(GROUND_FILES.terrainMeta);
const bin = readFileSync(join(pub, GROUND_FILES.terrain));
const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
const paths = list<PathFeature>(GROUND_FILES.paths, 'paths');
let streets: StreetOutlines | null = null;
if (existsSync(join(pub, GROUND_FILES.roads))) {
  const s = streetSurface(json<RoadGraph>(GROUND_FILES.roads), paths, MEASURED);
  streets = { roads: s.roads, ways: s.ways };
} else console.warn('[ground] no nav/roads.json: streets come from the widths in paths.json');
const trees = list<TreeRecord>(GROUND_FILES.trees, 'trees');
const structures = existsSync(join(pub, GROUND_FILES.structures)) ? json<StructuresFile>(GROUND_FILES.structures) : null;
const plan = groundPlan({
  areas: list<AreaFeature>(GROUND_FILES.areas, 'areas'),
  paths,
  footprints: json<Manifest>('data/manifest.json').buildings.flatMap((b) => b.footprint),
  trees,
  bounds: { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
  streets,
  patches: structures?.terrain ?? [],
  props: existsSync(join(pub, GROUND_FILES.props)) ? list<{ id: string; x: number; z: number }>(GROUND_FILES.props, 'props') : [],
});
const t1 = performance.now();
const built = buildGround(plan.input, terrain, plan.options);
const t2 = performance.now();
const mesh = built.mesh;

const frame = packFrame(mesh);
const maxY = Math.max(...mesh.chunks.map((c) => c.max[1]));
const inputs: Record<string, number> = {};
for (const path of Object.values(GROUND_FILES)) if (existsSync(join(pub, path))) inputs[path] = statSync(join(pub, path)).size;

const index: GroundIndex = {
  format: GROUND_FORMAT,
  source: '',
  inputs,
  ...frame,
  gridAngle: built.classified.gridAngle,
  triangles: mesh.triangles,
  vertices: mesh.vertices,
  trianglesBySurf: Array.from(mesh.trianglesBySurf),
  cells: built.cells,
  tolerance: built.tolerance,
  unrestored: mesh.unrestored,
  flights: mesh.flights,
  chunks: [],
};
if (maxY - index.yBase > 65535 * index.yStep) throw new Error(`ground reaches from ${index.yBase} to ${maxY} m: more than 16 bits of ${index.yStep} m`);

const files = new Map<string, Uint8Array>();
const hash = createHash('sha256');
const chunks = [...mesh.chunks].sort((a, b) => a.iz - b.iz || a.ix - b.ix);
for (const c of chunks) {
  for (let i = 3; i < c.normals.length; i += 4) if (c.normals[i] !== 0 || c.surf[i] !== 0) throw new Error(`chunk ${c.ix},${c.iz}: the fourth byte of a vertex is in use; pack.ts drops it`);
  const grid = packGrid(index, c.ix, c.iz);
  snapChunk(c, grid);
  const raw = packChunk(c, grid);
  const packed = deflateSync(raw, { level: 9, mem: 9 });
  const info: GroundIndexChunk = { ix: c.ix, iz: c.iz, file: `c${c.ix}_${c.iz}.bin`, bytes: packed.byteLength, raw: raw.byteLength, vertices: c.positions.length / 3, triangles: c.indices.length / 3, min: c.min, max: c.max };
  // what the game will read must be what was built, to the bit
  const back = unpackChunk(inflateSync(packed), info, grid);
  if (!same(back.positions, c.positions) || !same(back.normals, c.normals) || !same(back.surf, c.surf) || !same(back.indices, c.indices) || !same(back.triSurf, c.triSurf)) {
    throw new Error(`chunk ${c.ix},${c.iz} does not survive packing`);
  }
  files.set(info.file, packed);
  hash.update(packed);
  index.chunks.push(info);
}
// The context map: distances to planted ground and to buildings, and tree cover, as one texture (context.ts).
const tc = performance.now();
{
  const { grid, planes } = bakeContext(built.classified, trees, plan.input.bounds);
  const pixels = contextPixels(planes, grid);
  const packed = deflateSync(pixels, { level: 9, mem: 9 });
  if (!same(inflateSync(packed), pixels)) throw new Error('the context map does not survive packing');
  index.context = { file: CONTEXT_FILE, bytes: packed.byteLength, raw: pixels.byteLength, width: grid.width, height: grid.height, x0: grid.x0, z0: grid.z0, step: grid.step, planes: CONTEXT_PLANES };
  files.set(CONTEXT_FILE, packed);
  hash.update(packed);
}
const contextMs = performance.now() - tc;
index.source = hash.update(JSON.stringify({ ...index, source: '' })).digest('hex');
const indexText = `${JSON.stringify(index)}\n`;
const t3 = performance.now();

const total = [...files].reduce((s, [name, f]) => s + (name === CONTEXT_FILE ? 0 : f.byteLength), 0);
console.log(`[ground] ${mesh.triangles} triangles, ${mesh.vertices} vertices in ${chunks.length} chunks; ${built.cells} drape cells at ${built.tolerance} m; unrestored ${mesh.unrestored}`);
console.log(`[ground] read ${(t1 - t0).toFixed(0)} ms, build ${(t2 - t1).toFixed(0)} ms, pack ${(t3 - t2).toFixed(0)} ms; ${(total / 1024).toFixed(0)} kB in chunks + ${(indexText.length / 1024).toFixed(1)} kB index (${index.source.slice(0, 12)})`);
console.log(`[ground] context map ${index.context!.width} x ${index.context!.height} at ${index.context!.step} m: ${contextMs.toFixed(0)} ms, ${(index.context!.bytes / 1024).toFixed(0)} kB (${(index.context!.raw / 1e6).toFixed(1)} MB as a texture)`);

const out = join(pub, GROUND_DIR);
if (check) {
  const problems: string[] = [];
  const indexFile = join(pub, GROUND_INDEX);
  if (!existsSync(indexFile)) problems.push('no ground.json');
  else if (readFileSync(indexFile, 'utf8') !== indexText) problems.push('ground.json differs');
  for (const [name, bytes] of files) {
    const f = join(out, name);
    if (!existsSync(f)) problems.push(`${name} is missing`);
    else if (sha(readFileSync(f)) !== sha(bytes)) problems.push(`${name} differs`);
  }
  if (problems.length) {
    console.error(`[ground] the shipped ground is out of date (${problems.slice(0, 4).join(', ')}${problems.length > 4 ? ', ...' : ''}). Run: npx tsx labs/nature/tools/build-ground.ts`);
    process.exit(1);
  }
  console.log('[ground] the shipped ground is up to date');
} else {
  mkdirSync(out, { recursive: true });
  for (const old of readdirSync(out)) if (old !== 'ground.json' && !files.has(old)) rmSync(join(out, old));
  for (const [name, bytes] of files) writeFileSync(join(out, name), bytes);
  writeFileSync(join(pub, GROUND_INDEX), indexText);
  console.log(`[ground] wrote ${files.size + 1} files to public/${GROUND_DIR}`);
}

if (measure) {
  // What a start costs: the chunks within reach of the player, and the time to make them usable.
  const starts: [string, number, number][] = [
    ['spawn', 0, 60],
    ['statue', 61.8, -36],
    ['east end', 400, 0],
  ];
  for (const [name, x, z] of starts) {
    let bytes = 0;
    let n = 0;
    for (const c of index.chunks) {
      const dx = Math.max(c.min[0] - x, 0, x - c.max[0]);
      const dz = Math.max(c.min[2] - z, 0, z - c.max[2]);
      if (Math.hypot(dx, dz) <= 150) {
        bytes += c.bytes;
        n++;
      }
    }
    console.log(`[ground] start at ${name} (${x}, ${z}): ${n} chunks within 150 m, ${(bytes / 1024).toFixed(0)} kB`);
  }
  let inflate = 0;
  let unpack = 0;
  let worst = 0;
  const back = index.chunks.map((info) => {
    const a = performance.now();
    const raw = inflateSync(files.get(info.file)!);
    const b = performance.now();
    const c = unpackChunk(raw, info, packGrid(index, info.ix, info.iz));
    const d = performance.now();
    inflate += b - a;
    unpack += d - b;
    worst = Math.max(worst, d - b);
    return c;
  });
  const q = new GroundQuery({ ...mesh, chunks: back }, terrain);
  let bins = 0;
  let worstBins = 0;
  for (const c of back) {
    const a = performance.now();
    q.heightAt((c.min[0] + c.max[0]) / 2, (c.min[2] + c.max[2]) / 2);
    const d = performance.now() - a;
    bins += d;
    worstBins = Math.max(worstBins, d);
  }
  console.log(`[ground] all chunks: inflate ${inflate.toFixed(0)} ms, unpack ${unpack.toFixed(0)} ms (worst ${worst.toFixed(1)}), height bins ${bins.toFixed(0)} ms (worst ${worstBins.toFixed(1)}); bins hold ${(q.indexBytes / 1024).toFixed(0)} kB`);
  // how far the packed ground is from the terrain the landmarks patched
  for (const p of structures?.terrain ?? []) {
    if (p.y === undefined) continue;
    let above = 0;
    let n = 0;
    let top = -Infinity;
    const xs = p.ring.map((r) => r[0]);
    const zs = p.ring.map((r) => r[1]);
    for (let x = Math.min(...xs); x <= Math.max(...xs); x += 0.5) {
      for (let z = Math.min(...zs); z <= Math.max(...zs); z += 0.5) {
        if (!inRing(x, z, p.ring) || edgeDistance(x, z, p.ring) < 1.5) continue;
        const y = q.heightAt(x, z);
        n++;
        if (y > p.y + 0.05) above++;
        top = Math.max(top, y);
      }
    }
    if (n && (above || /pool|bed/.test(p.name))) console.log(`[ground] patch "${p.name}" (${p.from}) at ${p.y} m: highest ground ${top.toFixed(2)} m, ${((100 * above) / n).toFixed(1)} % of ${n} samples more than 5 cm above it`);
  }
}

function inRing(x: number, z: number, r: [number, number][]): boolean {
  let c = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [xi, zi] = r[i]!;
    const [xj, zj] = r[j]!;
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
  }
  return c;
}

function edgeDistance(x: number, z: number, r: [number, number][]): number {
  let d = Infinity;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [ax, az] = r[j]!;
    const [bx, bz] = r[i]!;
    const ux = bx - ax;
    const uz = bz - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * ux + (z - az) * uz) / (ux * ux + uz * uz || 1)));
    d = Math.min(d, Math.hypot(x - ax - ux * t, z - az - uz * t));
  }
  return d;
}
