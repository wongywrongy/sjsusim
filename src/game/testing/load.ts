/** The real game files in Node: the same world and field the browser gets. Only for tests and tools. */
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { TerrainMeta, XZ } from '../../../shared/types';
import { Heightfield } from '../../app/heightfield';
import { buildWorld, checkManifest } from '../../app/world';
import type { PlayerWorld } from '../../player/sim';
import { setSurfaces } from '../../ride/physics';
import { buildSurfaceMap } from '../../ride/surface';
import { type Field, RIDER, buildField } from '../field';
import { buildGraph, nearestNode, segmentClear } from '../graph';
import { type CampusFiles, staticCollision } from '../static';
import { addStreets } from './streets';

const data = join(dirname(fileURLToPath(import.meta.url)), '../../../public/data');
const json = (n: string) => JSON.parse(readFileSync(join(data, n), 'utf8'));
const optional = (n: string) => (existsSync(join(data, n)) ? json(n) : null);

/**
 * The game's lamps and quarters, worked out as the game does it before the streets are there, in the world as it stands
 * once they are: with the signal masts, signs and parked cars solid too, and the ways that leaves.
 */
export function loadCampus(): { world: PlayerWorld; field: Field; files: CampusFiles } {
  const { manifest } = checkManifest(json('manifest.json'));
  const bin = readFileSync(join(data, 'terrain.bin'));
  const hf = Heightfield.fromFiles(json('terrain.json') as TerrainMeta, bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const plain = {
    buildings: manifest.buildings, props: json('props.json'), structures: json('structures.json'), paths: json('paths.json'), points: json('points.json'), areas: json('areas.json'),
    trees: json('trees.json'), walk: json('nav/walk.json'), survey: optional('../models/nature/furniture/campus_props.json'),
  };
  // The game's own world says which plants stand; the browser passes them on the same way.
  const game = buildWorld(manifest, hf, plain.props, plain.structures, {
    trees: plain.trees, variants: json('../models/nature/trees/trees.json').variants, areas: plain.areas, ways: plain.walk.edges, solid: optional('plants_solid.json'),
  });
  const files: CampusFiles = { ...plain, standing: game.plants.standing };
  const bounds = { minX: hf.meta.minX + 2, minZ: hf.meta.minZ + 2, maxX: hf.maxX - 2, maxZ: hf.maxZ - 2 };
  const played = buildField(files, { groundAt: hf.heightAt, bounds });
  const collision = staticCollision(files, hf.heightAt);
  addStreets(data, files, collision, hf.heightAt);
  const graph = buildGraph(files.walk, collision, RIDER);
  const node = (at: XZ) => nearestNode(graph, at[0], at[1], (i, far) => far < 40 && segmentClear(collision, at, [graph.x[i]!, graph.z[i]!], RIDER * 0.9));
  const field: Field = { ...played, collision, graph, lamps: played.lamps.map((l) => ({ ...l, node: node(l.pass) })) };
  const world: PlayerWorld = { groundAt: hf.heightAt, collision, bounds };
  setSurfaces(world, buildSurfaceMap(files.paths, files.areas));
  return { world, field, files };
}
