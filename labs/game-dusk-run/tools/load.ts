/** Read the real game files in Node and build the same world and field the browser gets. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { TerrainMeta } from '../../../shared/types';
import { Heightfield } from '../../../src/app/heightfield';
import { type World, buildWorld, checkManifest } from '../../../src/app/world';
import { type Field, buildField } from '../core/campus';

const data = join(dirname(fileURLToPath(import.meta.url)), '../../../public/data');
const json = (n: string) => JSON.parse(readFileSync(join(data, n), 'utf8'));

export function loadCampus(): { world: World; field: Field } {
  const { manifest } = checkManifest(json('manifest.json'));
  const bin = readFileSync(join(data, 'terrain.bin'));
  const hf = Heightfield.fromFiles(json('terrain.json') as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const world = buildWorld(manifest, hf);
  const field = buildField({ paths: json('paths.json'), points: json('points.json'), areas: json('areas.json'), buildings: manifest.buildings, collision: world.collision });
  return { world, field };
}
