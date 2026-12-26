/**
 * What the game's ground looks like, as a picture the placement can read: one byte per quarter meter with the surface
 * drawn there, and where benches, lamps, bins and racks stand. Run by place.py; needs nothing but public/data.
 *
 *   npx tsx blender/nature/plants/place/surfaces.ts <out folder> minX minZ maxX maxZ
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { AreaFeature, Manifest, PathFeature, PointFeature, StructuresFile, TerrainMeta, TreeRecord } from '../../../../shared/types';
import { buildHeightMap, gridFor } from '../../../../src/light/heightmap';
import { builtUp, placeLamps } from '../../../../src/light/lamps';
import { LEVELS } from '../../../../src/light/options';
import { lightOf, mappedPoints, type PropsFile, surveyedItems } from '../../../../src/nature/furniture/fixed';
import { LAMP_KINDS } from '../../../../src/nature/furniture/items';
import { placeFurniture } from '../../../../src/nature/furniture/place';
import { buildGround } from '../../../../src/nature/ground/build';
import { GroundQuery } from '../../../../src/nature/ground/query';
import { isLamp, isStreetLight } from '../../../../src/nature/lamps';
import { decodeTerrainBin, Terrain } from '../../../../src/nature/terrain';

const CELL = 0.25;
const data = process.env.SJSU_PLANTS_DATA || join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..', 'public', 'data');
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
// The posts the light sets up along walks where no lamp is mapped (src/light/lamps.ts), as the game does it at medium
const bounds = { minX: meta.minX + 2, minZ: meta.minZ + 2, maxX: terrain.maxX - 2, maxZ: terrain.maxZ - 2 };
const grow = Math.max(1, Math.sqrt(((bounds.maxX - bounds.minX) * (bounds.maxZ - bounds.minZ)) / 1.5e6));
const buildings = json<Manifest>('manifest.json').buildings;
const props = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', '..', 'public', 'models', 'nature', 'furniture', 'campus_props.json');
const survey = existsSync(props) ? (JSON.parse(readFileSync(props, 'utf8')) as PropsFile) : null;
const surveyed = surveyedItems(survey);
const all = json<PointFeature[]>('points.json');
const points = mappedPoints(all, surveyed, buildings.flatMap((b) => b.footprint), isLamp).points;
const groundAt = (x: number, z: number) => terrain.heightAt(x, z);
const mapped = points.filter(isLamp).map((p) => ({ id: p.id, x: p.x, y: 0, z: p.z, groundY: 0 }));
for (const i of surveyed) {
  const l = LAMP_KINDS.has(i.kind) ? lightOf(i, survey?.models?.[i.kind]) : null;
  if (l) mapped.push({ id: i.id, x: l.x, y: 0, z: l.z, groundY: 0 });
}
mapped.sort((a, b) => (a.id < b.id ? -1 : 1));
const map = buildHeightMap(gridFor(bounds, LEVELS.medium.cell * grow), groundAt, buildings, json<TreeRecord[]>('trees.json'));
const taken = builtUp(buildings, json<StructuresFile>('structures.json').structures);
const posts = placeLamps({ mapped, streetLights: all.filter(isStreetLight), paths, areas, map, groundAt, guess: true, taken })
  .filter((l) => l.kind === 'path' && l.source === 'guess')
  .map((l) => l.foot);
writeFileSync(join(out, 'surfaces.json'), JSON.stringify({ cell: CELL, minX, minZ, width: w, height: h, furniture: items.map((i) => [i.kind, i.x, i.z]), posts }));
console.log(`[plants] ground ${w} x ${h} cells, ${items.length} pieces of furniture`);
