/**
 * What src/streets makes solid in the running game, from the data alone and in the same order: signal masts, signs and
 * hydrants, the fences where the streets end, parked cars. Cars on garage decks are left out: they stop only who is up there.
 */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { PathFeature, PointFeature, RoadGraph, WalkGraph, XZ } from '../../../shared/types';
import type { CollisionWorld } from '../../player/collision';
import busStops from '../../streets/bus-stops.json';
import { type CarInput, carOutline, parkedCars } from '../../streets/cars/layout';
import curbPaint from '../../streets/curb-paint.json';
import { type EndsInput, closedEnds } from '../../streets/ends';
import { type FurnitureInput, type Item, streetFurniture } from '../../streets/furniture';
import garages from '../../streets/garage-spots.json';
import { insideOf } from '../../streets/paint';
import { MEASURED, curbLines, streetSurface } from '../../streets/surface';

/** As in src/streets/index.ts, m. */
const SOLID: Partial<Record<Item['kind'], number>> = { pole: 0.17, pedpole: 0.07, stop: 0.05, signpost: 0.05, hydrant: 0.17, bus: 0.05 };

/** `col`: everything else that is solid; the street's things are added to it. */
export function addStreets(data: string, files: { paths: PathFeature[]; points: PointFeature[]; walk: WalkGraph }, col: CollisionWorld, heightAt: (x: number, z: number) => number): void {
  const json = (n: string) => JSON.parse(readFileSync(join(data, n), 'utf8'));
  const roads = json('nav/roads.json') as RoadGraph;
  const { paths, points, walk } = files;
  const surface = streetSurface(roads, paths, MEASURED);
  const inside = insideOf(surface);
  const items = streetFurniture({ roads, walk, paths, curbs: curbLines(roads, paths, MEASURED), surface, buffers: [], busStops, inside } as unknown as FurnitureInput);
  const add = (id: string, ring: XZ[]) => col.addRing(`streets:${id}`, ring);
  for (const i of items) {
    const r = SOLID[i.kind];
    if (r) add(i.id, Array.from({ length: 6 }, (_, k): XZ => [i.x + r * Math.cos((k * Math.PI) / 3), i.z + r * Math.sin((k * Math.PI) / 3)]));
  }
  const ends = closedEnds({ exits: json('backdrop/backdrop.json').exits as EndsInput['exits'], paths, inside, solid: (x, z) => col.solidAt(x, z) !== null });
  for (const w of ends.walls) add(w.id, w.ring);
  const spots = (kind: Item['kind']): XZ[] => [...items, ...ends.items].filter((i) => i.kind === kind).map((i): XZ => [i.x, i.z]);
  const cars = parkedCars({
    roads, walk, inside, heightAt, free: (x, z, r) => col.isFree(x, z, r), hydrants: spots('hydrant'), busStops: spots('bus'),
    meters: points.filter((p) => p.kind === 'parking_meter').map((p): XZ => [p.x, p.z]), closed: ends.lines, curbPaint: curbPaint as unknown as CarInput['curbPaint'], garages: garages as unknown as CarInput['garages'],
  });
  for (const c of cars) if (!c.garage) add(c.id, carOutline(c));
}
