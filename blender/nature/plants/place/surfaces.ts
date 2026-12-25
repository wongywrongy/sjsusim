/**
 * What the game's ground looks like, as a picture the placement can read: one byte per quarter meter with the surface
 * drawn there, and where benches, lamps, bins and racks stand. Run by place.py; needs nothing but public/data.
 *
 *   npx tsx blender/nature/plants/place/surfaces.ts <out folder> minX minZ maxX maxZ
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { AreaFeature, Manifest, PathFeature, PointFeature, TerrainMeta, TreeRecord } from '../../../../shared/types';
import { placeFurniture } from '../../../../src/nature/furniture/place';
import { buildGround } from '../../../../src/nature/ground/build';
import { GroundQuery } from '../../../../src/nature/ground/query';
import { decodeTerrainBin, Terrain } from '../../../../src/nature/terrain';

const CELL = 0.25;
const data = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..', 'public', 'data');
const json = <T>(name: string): T => JSON.parse(readFileSync(join(data, name), 'utf8')) as T;
const out = resolve(process.argv[2]!);
const [minX, minZ, maxX, maxZ] = process.argv.slice(3, 7).map(Number) as [number, number, number, number];
mkdirSync(out, { recursive: true });

const meta = json<TerrainMeta>('terrain.json');
const bin = readFileSync(join(data, 'terrain.bin'));
const terrain = new Terrain(meta, decodeTerrainBin(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer, meta));
const areas = json<AreaFeature[]>('areas.json');
const paths = json<PathFeature[]>('paths.json');
const built = buildGround(
  {
    areas,
    paths,
    footprints: json<Manifest>('manifest.json').buildings.flatMap((b) => b.footprint),
    trees: json<TreeRecord[]>('trees.json').map((t) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
    bounds: { minX: meta.minX, minZ: meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
  },
  terrain,
);
const ground = new GroundQuery(built.mesh, built.terrain);
const w = Math.round((maxX - minX) / CELL);
const h = Math.round((maxZ - minZ) / CELL);
const surf = new Uint8Array(w * h).fill(255);
const height = new Float32Array(w * h);
const hit = { y: 0, surf: 0, weight: 0, nx: 0, ny: 1, nz: 0 } as Parameters<GroundQuery['sample']>[2] & object;
for (let j = 0; j < h; j++) {
  for (let i = 0; i < w; i++) {
    if (!ground.sample(minX + (i + 0.5) * CELL, minZ + (j + 0.5) * CELL, hit)) continue;
    surf[j * w + i] = hit.surf;
    height[j * w + i] = hit.y;
  }
}
writeFileSync(join(out, 'surf.bin'), surf);
writeFileSync(join(out, 'height.bin'), new Uint8Array(height.buffer));
const at = (x: number, z: number) => (ground.sample(x, z, hit) ? hit.surf : null);
const items = placeFurniture({ points: json<PointFeature[]>('points.json'), areas, paths, surfaceAt: at });
writeFileSync(join(out, 'surfaces.json'), JSON.stringify({ cell: CELL, minX, minZ, width: w, height: h, furniture: items.map((i) => [i.kind, i.x, i.z]) }));
console.log(`[plants] ground ${w} x ${h} cells, ${items.length} pieces of furniture`);
