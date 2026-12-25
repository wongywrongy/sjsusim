/** Opens the recreation center without a renderer: real campus data, real floors and walls, no GLB. The flood and the walk are the King Library's. */
import { existsSync, readFileSync } from 'node:fs';
import { Heightfield } from '../../src/app/heightfield';
import { checkProps } from '../../src/app/placements';
import { buildWorld, checkManifest } from '../../src/app/world';
import { checkIndex, checkKit } from '../../src/interiors/data';
import { Indoors } from '../../src/interiors/indoors';
import { createWorldQuery, withStoreys } from '../../src/interiors/player/storeys';
import type { PlantData } from '../../src/player/plants';
import { checkStructures } from '../../src/player/structures';

export { Explorer, type Place, follow, reached } from '../interiors-king_library/walker';

export const ID = 'w1078136775';
export const BOX = { u0: -66, v0: -60, u1: 72, v1: 52 };
const file = (path: string) => new URL(`../../public/${path}`, import.meta.url);
const json = (path: string): unknown => JSON.parse(readFileSync(file(path), 'utf8'));

/** Trunks, hedges and shrubs, from the files the game reads (src/app/start.ts). */
function plants(): PlantData {
  const walk = json('data/nav/walk.json') as { edges?: unknown };
  const table = json('models/nature/trees/trees.json') as { variants?: unknown };
  return { trees: json('data/trees.json'), variants: table.variants, areas: json('data/areas.json'), ways: walk.edges, solid: json('data/plants_solid.json') } as PlantData;
}

export async function openCenter() {
  const { manifest } = checkManifest(json('data/manifest.json'));
  const bin = readFileSync(file('data/terrain.bin'));
  const terrain = Heightfield.fromFiles(json('data/terrain.json') as never, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  // As the game does it: props, plants, and terraces, deck, railings and solid blocks from structures.json, then the interior on top.
  const world = buildWorld(manifest, terrain, checkProps(json('data/props.json')).props, checkStructures(json('data/structures.json')).file, plants());
  const index = checkIndex(json('data/interiors/rec_center_index.json'));
  const kit = existsSync(file(index.kit)) ? checkKit(json(index.kit)) : null;
  const collision = withStoreys(world.collision);
  const indoors = new Indoors(index, kit, collision, world.groundAt, async (path) => json(path));
  world.floors.add(indoors);
  const w = { groundAt: world.groundAt, collision, bounds: world.bounds, floors: world.floors as unknown as Indoors }; // the King Library's walker names the type; only FloorSource is used
  const space = await indoors.enter(ID, 'walker');
  return { world: w, indoors, space, index, query: createWorldQuery(w) };
}
