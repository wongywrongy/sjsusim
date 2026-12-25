/** Read the real game files in Node and build the same world and field the browser gets, street furniture included. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { TerrainMeta } from '../../../shared/types';
import { Heightfield } from '../../../src/app/heightfield';
import { type World, buildWorld, checkManifest } from '../../../src/app/world';
import { FOOTPRINTS, footprintRing } from '../../../src/nature/furniture/layout';
import { placeFurniture } from '../../../src/nature/furniture/place';
import { pointInRing } from '../../../src/player/collision';
import { type Field, buildField } from '../core/campus';

const data = join(dirname(fileURLToPath(import.meta.url)), '../../../public/data');
const json = (n: string) => JSON.parse(readFileSync(join(data, n), 'utf8'));

export function loadCampus(): { world: World; field: Field } {
  const { manifest } = checkManifest(json('manifest.json'));
  const bin = readFileSync(join(data, 'terrain.bin'));
  const hf = Heightfield.fromFiles(json('terrain.json') as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const world = buildWorld(manifest, hf, json('props.json'));
  const map = { paths: json('paths.json'), points: json('points.json'), areas: json('areas.json') };
  const field = buildField({ ...map, buildings: manifest.buildings, collision: world.collision });
  // As in the browser: the field is laid first, then lamp posts, bins, benches and bollards become solid. The nature track
  // also moves a few off curbs and out of basins, which needs the drawn ground; here they stay where they are mapped.
  const indoors = (x: number, z: number) =>
    manifest.buildings.some((b) => b.footprint.some((p) => pointInRing(p.outer, x, z) && !(p.holes ?? []).some((h) => pointInRing(h, x, z))));
  for (const item of placeFurniture(map)) if (!indoors(item.x, item.z)) world.collision.addRing(`furniture:${item.id}`, footprintRing(item, FOOTPRINTS[item.kind]));
  return { world, field };
}
