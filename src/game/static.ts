/**
 * Everything that stands in the way outdoors, worked out from the data files alone. Pure: the browser and Node build
 * exactly the same thing, at any quality and before any model has loaded, so the game's lamps and routes never depend on
 * what happened to arrive first.
 *
 * It is the strict version: building outlines AND the solid parts from structures.json that stop a bike, props, street
 * furniture, the masts and parking meters of the city, and the trunks and hedges that stand in the game. Whoever gets through here gets through in the game.
 */
import type { AreaFeature, BuildingEntry, HeroProp, PathFeature, PointFeature, StructuresFile, TreeRecord, WalkGraph } from '../../shared/types';
import { type PropsFile, mappedPoints, surveyedItems } from '../nature/furniture/fixed';
import type { FurnitureItem } from '../nature/furniture/items';
import { FOOTPRINTS, footprintRing } from '../nature/furniture/layout';
import { placeFurniture } from '../nature/furniture/place';
import { streetItems } from '../nature/furniture/street';
import { isLamp } from '../nature/lamps';
import { CollisionWorld, collisionFromBuildings, pointInRing } from '../player/collision';
import { type Standing, standPlants } from '../player/plants';
import { RIDE } from '../ride/tuning';

/** The data the game is laid out on, as parsed from public/data. */
export interface CampusFiles {
  buildings: BuildingEntry[];
  props: HeroProp[];
  structures: StructuresFile;
  paths: PathFeature[];
  points: PointFeature[];
  areas: AreaFeature[];
  trees: TreeRecord[];
  walk: WalkGraph;
  /** The lamps, bins and phones surveyed on campus (campus_props.json), or null without them. */
  survey: PropsFile | null;
  /** The plants that stop a body, as they stand in the game (`world.plants.standing`): nobody works them out again. */
  standing: Standing;
}

/** What a rider needs: head room, and the highest edge a wheel climbs. */
const HEAD = 2;
const STEP = RIDE.maxStep;

/** The id a piece of street furniture has as a wall. The same as src/nature gives it, so a lamp knows its own post. */
export const furnitureId = (id: string): string => `furniture:${id}`;

/** What stands on campus of small things: from the map, and from the survey, which wins where both have one. The same as src/nature draws. */
export function furniture(files: CampusFiles): { points: PointFeature[]; surveyed: FurnitureItem[] } {
  const surveyed = surveyedItems(files.survey);
  return { points: mappedPoints(files.points, surveyed, files.buildings.flatMap((b) => b.footprint), isLamp).points, surveyed };
}

export function staticCollision(files: CampusFiles, groundAt: (x: number, z: number) => number): CollisionWorld {
  const col = collisionFromBuildings(files.buildings);
  for (const p of files.props) if (p.collision) col.addRing(`prop:${p.id}`, p.collision);
  const stops = (x: number, z: number, lo: number, hi: number) => {
    const y = groundAt(x, z);
    return lo < y + HEAD && hi > y + STEP;
  };
  for (const s of files.structures.structures) {
    s.blocks.forEach((b, i) => {
      if (b.ring.some(([x, z]) => stops(x, z, b.lo, b.hi))) col.addRing(`${s.building}:block${i}`, b.ring);
    });
    for (const [x0, z0, x1, z1, lo, hi] of s.walls) if (stops((x0 + x1) / 2, (z0 + z1) / 2, lo, hi)) col.addWall([x0, z0], [x1, z1]);
  }
  const indoors = (x: number, z: number) =>
    files.buildings.some((b) => b.footprint.some((p) => pointInRing(p.outer, x, z) && !(p.holes ?? []).some((h) => pointInRing(h, x, z))));
  const { points, surveyed } = furniture(files);
  for (const item of [...placeFurniture({ ...files, points }).filter((i) => !indoors(i.x, i.z)), ...surveyed]) col.addRing(furnitureId(item.id), footprintRing(item, FOOTPRINTS[item.kind]));
  // The city's street lights and parking meters: src/nature stands them exactly where the list has them.
  for (const item of streetItems(files.points, files.paths)) col.addRing(furnitureId(item.id), footprintRing(item, FOOTPRINTS[item.kind]));
  // Wheels roll over what is lower than a step.
  standPlants(col, { rounds: files.standing.rounds, clumps: files.standing.clumps.filter((c) => c.height > STEP) });
  return col;
}
