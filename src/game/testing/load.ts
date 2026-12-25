/** The real game files in Node: the same world and field the browser gets. Only for tests and tools. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { TerrainMeta } from '../../../shared/types';
import { Heightfield } from '../../app/heightfield';
import { checkManifest } from '../../app/world';
import type { PlayerWorld } from '../../player/sim';
import { setSurfaces } from '../../ride/physics';
import { buildSurfaceMap } from '../../ride/surface';
import { type Field, buildField } from '../field';
import type { CampusFiles } from '../static';

const data = join(dirname(fileURLToPath(import.meta.url)), '../../../public/data');
const json = (n: string) => JSON.parse(readFileSync(join(data, n), 'utf8'));

export function loadCampus(): { world: PlayerWorld; field: Field; files: CampusFiles } {
  const { manifest } = checkManifest(json('manifest.json'));
  const bin = readFileSync(join(data, 'terrain.bin'));
  const hf = Heightfield.fromFiles(json('terrain.json') as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const files: CampusFiles = {
    buildings: manifest.buildings, props: json('props.json'), structures: json('structures.json'), paths: json('paths.json'), points: json('points.json'), areas: json('areas.json'),
    trees: json('trees.json'), walk: json('nav/walk.json'),
  };
  const bounds = { minX: hf.meta.minX + 2, minZ: hf.meta.minZ + 2, maxX: hf.maxX - 2, maxZ: hf.maxZ - 2 };
  const field = buildField(files, { groundAt: hf.heightAt, bounds });
  const world: PlayerWorld = { groundAt: hf.heightAt, collision: field.collision, bounds };
  setSurfaces(world, buildSurfaceMap(files.paths, files.areas));
  return { world, field, files };
}
