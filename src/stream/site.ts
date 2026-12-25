/**
 * What the facade kit needs to know about a building's place: which way it faces, its real doors (nav/doors.json), a
 * wall no neighbour has (wallColors of the facade kit, from the whole manifest) and the ground around it. The tile builder has the whole terrain; the worker that makes a building in the browser gets the
 * lowest ground along the outline, which carries every wall far enough down.
 */
import type { BuildingEntry, DoorLink, XZ } from '../../shared/types';
import { lowestAlong } from '../app/extrude';
import type { FacadeOptions } from '../facade/core/plan';
import { fnv1a, hex8 } from './hash';

export type GroundAt = (x: number, z: number) => number;

/** Can be posted to a worker. */
export interface Site {
  front: XZ | null;
  doors: readonly DoorLink[];
  /** Wall material, for a building whose wall the manifest leaves open. */
  wall: string | null;
  /** Null: nobody knows, and the kit goes down as far as it ever has to. */
  low: number | null;
}

export function siteOf(entry: BuildingEntry, front: XZ | null, doors: ReadonlyMap<string, readonly DoorLink[]>, walls: ReadonlyMap<string, string>, groundAt: GroundAt | null): Site {
  const low = groundAt ? Math.min(...entry.footprint.flatMap((p) => [p.outer, ...(p.holes ?? [])]).map((ring) => lowestAlong(ring, groundAt))) : NaN;
  return { front, doors: doors.get(entry.id) ?? [], wall: walls.get(entry.id) ?? null, low: Number.isFinite(low) ? low : null };
}

export function facadeOptions(lod: 0 | 1 | 2, { front, doors, wall, low }: Site, groundAt: GroundAt | null = null): FacadeOptions {
  const o: FacadeOptions = { lod };
  if (front) o.frontDir = front;
  if (doors.length > 0) o.doors = doors;
  if (wall) o.wall = wall;
  if (groundAt) o.groundAt = groundAt;
  else if (low !== null) o.groundAt = () => low;
  return o;
}

/** Fingerprint of doors, wall and ground for a list of buildings: a tile is built again when it changes. Ground counts from 0.1 m on. */
export function siteHash(sites: readonly { entry: BuildingEntry; site: Site }[], groundAt: GroundAt | null): string {
  let h = 0x811c9dc5;
  for (const { entry, site } of sites) {
    h = fnv1a(JSON.stringify([entry.id, site.doors, site.wall]), h);
    if (groundAt) for (const p of entry.footprint) for (const [x, z] of p.outer) h = fnv1a(`${Math.round(groundAt(x, z) * 10)},`, h);
    if (site.low !== null) h = fnv1a(`${Math.round(site.low * 10)};`, h);
  }
  return hex8(h);
}
