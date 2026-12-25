/**
 * From the data files to what buildGround() takes. One place, used by the bake
 * (labs/nature/tools/build-ground.ts) and by the game when it has to build the ground itself, so the
 * two can not drift apart. Pure: no three.js, no fetch, no Node.
 */
import type { AreaFeature, PathFeature, Polygon, TerrainPatch } from '../../../shared/types';
import type { KeepRegion } from '../terrain';
import type { BuildOptions } from './build';
import type { Bounds, GroundInput, StreetOutlines, TreeSpot } from './classify';

/** The data files the ground is made from, relative to public/. The bake records their sizes. */
export const GROUND_FILES = {
  areas: 'data/areas.json',
  paths: 'data/paths.json',
  trees: 'data/trees.json',
  structures: 'data/structures.json',
  props: 'data/props.json',
  roads: 'data/nav/roads.json',
  terrainMeta: 'data/terrain.json',
  terrain: 'data/terrain.bin',
} as const;

export interface GroundSources {
  areas: AreaFeature[];
  paths: PathFeature[];
  /** Manifest building footprints. */
  footprints: Polygon[];
  trees: TreeSpot[];
  bounds: Bounds;
  /** Carriageway outlines from the streets track (src/streets/surface.ts). Null: streets from paths.json widths. */
  streets?: StreetOutlines | null;
  /** `terrain` of structures.json: ground the landmarks cut or filled. Kept sharp through the blur. */
  patches?: TerrainPatch[];
  /** props.json: where hero props stand. */
  props?: { id: string; x: number; z: number }[];
}

/**
 * Props whose foot must meet the lawn exactly: the ground around them is not blurred and is draped finely.
 * Radius and feather in meters.
 */
export const KEEP_AT_PROPS: Record<string, { radius: number; feather: number }> = {
  victory_salute: { radius: 8, feather: 3 },
};

export function keepRegions(src: Pick<GroundSources, 'patches' | 'props'>): KeepRegion[] {
  const keep: KeepRegion[] = [];
  for (const p of src.patches ?? []) if (p.ring && p.ring.length >= 3) keep.push({ ring: p.ring });
  for (const p of src.props ?? []) {
    const k = KEEP_AT_PROPS[p.id];
    if (k) keep.push({ x: p.x, z: p.z, radius: k.radius, feather: k.feather });
  }
  return keep;
}

export function groundPlan(src: GroundSources, extra: BuildOptions = {}): { input: GroundInput; options: BuildOptions } {
  const input: GroundInput = {
    areas: src.areas,
    paths: src.paths,
    footprints: src.footprints,
    trees: src.trees.map((t) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
    bounds: src.bounds,
  };
  if (src.streets && src.streets.roads.length) input.streets = { roads: src.streets.roads, ways: src.streets.ways };
  return { input, options: { ...extra, keep: [...keepRegions(src), ...(extra.keep ?? [])] } };
}
