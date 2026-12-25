/** The real campus in Node, from public/data, for the scripted runs. No browser, no models. */
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import type { AreaFeature, HeroProp, PathFeature, TerrainMeta, TreeRecord } from '../../shared/types';
import { Heightfield } from '../../src/app/heightfield';
import { checkProps } from '../../src/app/placements';
import { type World, buildWorld, checkManifest } from '../../src/app/world';
import { setSurfaces } from '../../src/ride';
import { buildSurfaceMap } from '../../src/ride/surface';

const file = (name: string) => fileURLToPath(new URL(`../../public/data/${name}`, import.meta.url));
const json = <T>(name: string): T => JSON.parse(readFileSync(file(name), 'utf8')) as T;

export const haveCampus = (): boolean => ['manifest.json', 'terrain.json', 'terrain.bin', 'paths.json', 'areas.json'].every((f) => existsSync(file(f)));

export interface Campus {
  world: World;
  paths: PathFeature[];
  areas: AreaFeature[];
}

/** `drawn`: stand on the ground the nature track draws (curbs, lowered streets, real steps) instead of the survey's. */
export async function loadCampus(drawn: boolean): Promise<Campus> {
  const { manifest } = checkManifest(json<unknown>('manifest.json'));
  const bin = readFileSync(file('terrain.bin'));
  const field = Heightfield.fromFiles(json<TerrainMeta>('terrain.json'), bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer);
  const props: HeroProp[] = existsSync(file('props.json')) ? checkProps(json<unknown>('props.json')).props : [];
  const world = buildWorld(manifest, field, props);
  const paths = json<PathFeature[]>('paths.json');
  const areas = json<AreaFeature[]>('areas.json');
  setSurfaces(world, buildSurfaceMap(paths, areas));
  if (drawn) {
    const [{ buildGround }, { GroundQuery }, { Terrain }, { fromDrawnGround }] = await Promise.all([
      import('../../src/nature/ground/build'),
      import('../../src/nature/ground/query'),
      import('../../src/nature/terrain'),
      import('../../src/ride/surface'),
    ]);
    const trees = existsSync(file('trees.json')) ? json<TreeRecord[]>('trees.json') : [];
    const terrain = new Terrain(field.meta, field.heights);
    const built = buildGround(
      {
        areas,
        paths,
        footprints: manifest.buildings.flatMap((b) => b.footprint),
        trees: trees.map((t) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
        bounds: { minX: terrain.meta.minX, minZ: terrain.meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
      },
      terrain,
    );
    const ground = new GroundQuery(built.mesh, built.terrain);
    world.groundAt = (x, z) => ground.heightAt(x, z);
    setSurfaces(world, fromDrawnGround(ground, buildSurfaceMap(paths, areas)));
  }
  return { world, paths, areas };
}
