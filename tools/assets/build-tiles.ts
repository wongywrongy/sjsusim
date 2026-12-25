#!/usr/bin/env -S npx tsx
/**
 * Generated buildings -> public/data/tiles/.
 *
 *   npx tsx tools/assets/build-tiles.ts            build what changed since last time, remove stale files
 *   npx tsx tools/assets/build-tiles.ts --full     build everything again (the result is the same)
 *   npx tsx tools/assets/build-tiles.ts --check    quick (a few seconds): do the tiles match the manifest and the facade kit?
 *   npx tsx tools/assets/build-tiles.ts --twice    build everything two times in memory and compare every hash, write nothing
 *   ... --out <folder>                             write somewhere else (for tests)
 *
 * Run it after `npm run data` and after changes to src/facade/core/. Same input, same bytes: buildings are sorted by
 * id, nothing is timestamped, and deflate comes from fflate, not from Node's zlib (which depends on the CPU).
 * The world may grow in any direction: new buildings make new files, see src/stream/tile-index.ts.
 * Exit codes: 0 fine, 1 stale or not repeatable, 2 usage or missing input.
 */
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateSync } from 'three/addons/libs/fflate.module.js';
import type { BuildingEntry, Manifest, PathFeature, TerrainMeta, XZ } from '../../shared/types';
import { Heightfield } from '../../src/app/heightfield';
import { doorsByBuilding } from '../../src/facade/core/doors';
import { wallColors } from '../../src/facade/core/variety';
import { streetHints } from '../../src/facade/street';
import { FORMAT_VERSION } from '../../src/stream/format';
import { fnv1aBytes, hex8 } from '../../src/stream/hash';
import { reconcile } from '../../src/stream/reconcile';
import { siteHash, siteOf } from '../../src/stream/site';
import { type FileInfo, type RegionInfo, type TileIndex, checkIndex, checkRegion, regionIdOf } from '../../src/stream/tile-index';
import { type Previous, type Tileset, buildTileset } from '../../src/stream/tileset';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = process.argv.slice(2);
const outAt = args.indexOf('--out');
const known = new Set(['--check', '--twice', '--full', '--out']);
const bad = args.find((a, i) => !known.has(a) && !(outAt >= 0 && i === outAt + 1));
if (bad || (outAt >= 0 && !args[outAt + 1])) {
  console.error('usage: npx tsx tools/assets/build-tiles.ts [--check | --twice | --full] [--out <folder>]');
  process.exit(2);
}
const out = outAt >= 0 ? resolve(args[outAt + 1]!) : join(root, 'public/data/tiles');

/** Code that shapes a building or the files. Line endings don't count. */
function kitFingerprint(): string {
  const hash = createHash('sha256');
  const files = [
    ...readdirSync(join(root, 'src/facade/core')).filter((f) => f.endsWith('.ts') && !f.endsWith('.test.ts')).map((f) => `src/facade/core/${f}`),
    'src/facade/street.ts',
    ...['format', 'hash', 'pack', 'site', 'tile-index', 'tileset'].map((f) => `src/stream/${f}.ts`),
  ].sort();
  for (const f of files) hash.update(`${f}\n${readFileSync(join(root, f), 'utf8').replace(/\r\n/g, '\n')}\n`);
  return hash.digest('hex').slice(0, 16);
}

const read = <T>(path: string): T => JSON.parse(readFileSync(join(root, path), 'utf8')) as T;
if (!existsSync(join(root, 'public/data/manifest.json'))) {
  console.error('[tiles] public/data/manifest.json is missing: run "npm run data" first');
  process.exit(2);
}
const manifest = read<Manifest>('public/data/manifest.json');
const paths = existsSync(join(root, 'public/data/paths.json')) ? read<PathFeature[]>('public/data/paths.json') : [];
const kit = kitFingerprint();
const doors = doorsByBuilding(existsSync(join(root, 'public/data/nav/doors.json')) ? read<unknown>('public/data/nav/doors.json') : null);
const walls = wallColors(manifest.buildings);
/** The game's own ground, from the file the game prefers (src/app/start.ts). */
function terrain(): Heightfield | null {
  const bin = ['terrain16.bin', 'terrain.bin'].map((f) => join(root, 'public/data', f)).find((f) => existsSync(f));
  if (!bin || !existsSync(join(root, 'public/data/terrain.json'))) return null;
  const b = readFileSync(bin);
  return Heightfield.fromFiles(read<TerrainMeta>('public/data/terrain.json'), b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer);
}
const groundAt = terrain()?.heightAt ?? null;

/** What the last build left on disk. Throws if it can't be used. */
function onDisk(): { index: TileIndex; regions: Map<string, RegionInfo> } {
  const index = checkIndex(JSON.parse(readFileSync(join(out, 'index.json'), 'utf8')), FORMAT_VERSION);
  const regions = new Map(index.regions.map((r) => [r.id, checkRegion(JSON.parse(readFileSync(join(out, r.info.file), 'utf8')), r.id)] as const));
  return { index, regions };
}
/** Read and hashed, not just looked at: a half-written or hand-edited file gets built again. */
const intact = (f: Pick<FileInfo, 'file' | 'hash' | 'bytes'>): boolean => {
  const file = join(out, f.file);
  return existsSync(file) && statSync(file).size === f.bytes && hex8(fnv1aBytes(readFileSync(file))) === f.hash;
};

if (args.includes('--check')) {
  const problems: string[] = [];
  try {
    const { index, regions } = onDisk();
    if (index.kit !== kit) problems.push('the facade kit or the tile code has changed since the tiles were built');
    const byRegion = new Map<string, BuildingEntry[]>();
    for (const e of manifest.buildings) {
      const id = regionIdOf(e.anchor[0], e.anchor[2]);
      (byRegion.get(id) ?? byRegion.set(id, []).get(id)!).push(e);
    }
    const sum = { added: 0, changed: 0, gone: 0, modelled: 0 };
    for (const id of new Set([...byRegion.keys(), ...regions.keys()])) {
      const r = reconcile(byRegion.get(id) ?? [], regions.get(id)?.tiles ?? []);
      for (const k of ['added', 'changed', 'gone', 'modelled'] as const) sum[k] += r[k];
    }
    const live = new Map(manifest.buildings.map((e) => [e.id, e] as const));
    const moved = [...regions.values()].flatMap((r) => r.tiles).filter((t) => {
      const list = t.buildings.map((b) => live.get(b[0])).filter((e) => e !== undefined);
      return list.length === t.buildings.length && t.site !== siteHash(list.map((entry) => ({ entry, site: siteOf(entry, null, doors, walls, groundAt) })), groundAt);
    });
    if (moved.length) problems.push(`doors, walls or ground have changed under ${moved.length} tiles`);
    if (sum.added) problems.push(`${sum.added} buildings of the manifest are not in the tiles`);
    if (sum.changed) problems.push(`${sum.changed} buildings have changed in the manifest`);
    if (sum.gone + sum.modelled) problems.push(`${sum.gone + sum.modelled} buildings in the tiles have a model now or left the manifest`);
    for (const f of [...index.regions.flatMap((r) => [r.info, r.far]), ...[...regions.values()].flatMap((r) => r.tiles.flatMap((t) => t.levels))]) if (!intact(f)) problems.push(`${f.file} is missing or damaged`);
  } catch (e) {
    problems.push(existsSync(join(out, 'index.json')) ? (e as Error).message : 'there is no index.json');
  }
  if (problems.length) {
    console.error(`[tiles] STALE: ${problems.slice(0, 6).join('; ')}.\n[tiles] Rebuild with: npx tsx tools/assets/build-tiles.ts`);
    process.exit(1);
  }
  console.log('[tiles] up to date');
  process.exit(0);
}

const fronts: Map<string, XZ> = streetHints(manifest.buildings, paths);
const build = (label: string, previous: Previous | null): Tileset => {
  const t0 = performance.now();
  let shown = 0;
  return buildTileset(manifest.buildings, fronts, {
    kit,
    previous,
    doors,
    walls,
    groundAt,
    deflateRaw: (d) => deflateSync(d, { level: 9, mem: 9 }),
    onProgress: (done, total) => {
      const now = performance.now();
      if (now - shown < 5000 && done < total) return;
      shown = now;
      console.log(`[tiles] ${label}${done}/${total} tiles   ${((now - t0) / 1000).toFixed(1)} s`);
    },
  });
};
/** One hash for the whole folder. */
const total = (h: Map<string, string>): string => {
  const t = createHash('sha256');
  for (const name of [...h.keys()].sort()) t.update(`${name} ${h.get(name)}\n`);
  return t.digest('hex');
};
const sha = (bytes: Uint8Array): string => createHash('sha256').update(bytes).digest('hex');

if (args.includes('--twice')) {
  const [first, second] = ['', 'second build '].map((label) => new Map([...build(label, null).files].map(([name, bytes]) => [name, sha(bytes)] as const)));
  const differ = [...new Set([...first!.keys(), ...second!.keys()])].filter((f) => first!.get(f) !== second!.get(f));
  console.log(`[tiles] ${first!.size} files, build 1 ${total(first!)}\n[tiles] ${second!.size} files, build 2 ${total(second!)}`);
  if (differ.length) {
    console.error(`[tiles] NOT REPEATABLE: ${differ.length} files differ: ${differ.slice(0, 5).join(', ')}`);
    process.exit(1);
  }
  console.log('[tiles] identical');
  process.exit(0);
}

let previous: Previous | null = null;
if (!args.includes('--full')) {
  try {
    previous = { ...onDisk(), has: intact };
  } catch {
    // Nothing there, or an older layout: build everything.
  }
}
const set = build('', previous);

// ---------- write what changed, remove what is no longer made ----------
let written = 0;
let removed = 0;
const put = (name: string, bytes: Uint8Array): void => {
  const file = join(out, name);
  if (existsSync(file) && statSync(file).size === bytes.length && Buffer.compare(readFileSync(file), bytes) === 0) return;
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, bytes);
  written++;
};
// The index goes last: until then a running game still finds the files its index names.
for (const [name, bytes] of set.files) if (name !== 'index.json') put(name, bytes);
put('index.json', set.files.get('index.json')!);
const sweep = (dir: string): void => {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    const name = relative(out, p).replace(/\\/g, '/');
    if (e.isDirectory()) sweep(p);
    else if (/\.(bin|json)$/.test(e.name) && !set.files.has(name) && !set.kept.has(name)) {
      rmSync(p);
      removed++;
    }
  }
};
sweep(out);

const tiles = [...set.regions.values()].flatMap((r) => r.tiles);
const row = (name: string, list: FileInfo[]): string => {
  if (list.length === 0) return `[tiles] ${name}: none`;
  const sum = (k: 'bytes' | 'gpu' | 'vertices' | 'triangles' | 'draws'): number => list.reduce((s, f) => s + f[k], 0);
  const mb = (n: number): string => (n / 1e6).toFixed(2).padStart(7);
  const big = list.reduce((a, b) => (b.bytes > a.bytes ? b : a));
  return `[tiles] ${name.padEnd(6)} ${String(list.length).padStart(4)} files ${mb(sum('bytes'))} MB download ${mb(sum('gpu'))} MB on the GPU ${sum('triangles').toLocaleString('en-US').padStart(10)} triangles ${String(sum('draws')).padStart(5)} parts   largest ${(big.bytes / 1024).toFixed(0)} KB (${big.file})`;
};
console.log(row('lod 0', tiles.map((t) => t.levels[0])));
console.log(row('lod 1', tiles.map((t) => t.levels[1])));
console.log(row('far', set.index.regions.map((r) => r.far)));
const names = [...set.files.keys(), ...set.kept].sort();
console.log(
  `[tiles] ${set.index.regions.reduce((n, r) => n + r.buildings, 0)} buildings, ${tiles.length} tiles, ${set.index.regions.length} regions; built ${set.files.size} files, kept ${set.kept.size}; ` +
    `${written} written, ${removed} removed; hash ${total(new Map(names.map((n) => [n, sha(set.files.get(n) ?? readFileSync(join(out, n)))]))).slice(0, 16)}`,
);
