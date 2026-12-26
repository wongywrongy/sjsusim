/** What the ground is built from, read from public/: shared by build-ground.ts (the campus) and build-wear.ts (the corner). */
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { AreaFeature, Manifest, PathFeature, RoadGraph, StructuresFile, TerrainMeta, TreeRecord, XZ } from '../../../shared/types';
import type { StreetOutlines } from '../../../src/nature/ground/classify';
import { GROUND_FILES, groundPlan } from '../../../src/nature/ground/input';
import { decodeTerrainBin, Terrain } from '../../../src/nature/terrain';
import { keepAt } from './simplify-ground';
import { MEASURED, streetSurface } from '../../../src/streets/surface';

export const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
export const pub = join(root, 'public');
export const json = <T>(path: string): T => JSON.parse(readFileSync(join(pub, path), 'utf8')) as T;
export const list = <T>(path: string, key: string): T[] => {
  const d = json<T[] | Record<string, T[]>>(path);
  return Array.isArray(d) ? d : (d[key] ?? []);
};

export function groundInput() {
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
  return { terrain, trees, structures, plan };
}

/** Places where the models' own floors and sills meet the ground: merging triangles must not move it there. */
export function fixedPlaces(): (x: number, z: number) => boolean {
  const places = [
    ...list<{ x: number; z: number; width?: number }>('data/nav/doors.json', 'doors').map((d) => ({ x: d.x, z: d.z, r: 2 + (d.width ?? 1) / 2 })),
    ...list<{ x: number; z: number }>(GROUND_FILES.props, 'props').map((p) => ({ x: p.x, z: p.z, r: 3 })),
  ];
  const lines = json<StructuresFile>(GROUND_FILES.structures).structures.flatMap((s) => (s.floors ?? []).flatMap((f) => f.ring.map((a, i) => ({ a: a as XZ, b: f.ring[(i + 1) % f.ring.length] as XZ, r: 1.2 }))));
  return keepAt(places, lines);
}
