/**
 * ZONES: anything else that should come and go with distance, through the same downloads, the same per-frame limits and
 * the same memory ceiling as tiles and models. Made for interiors; a market stall or a parked train works the same way.
 *
 *   import { addZone } from '../stream/zones';
 *
 *   const remove = addZone({
 *     id: 'interior:w25774628:floor1',
 *     box: [-20, 0, -15, 20, 5, 15],       // world meters; standing inside it is distance 0
 *     within: 40,                          // load from this far away, so it is there when the door opens
 *     bytes: 8e6,                          // a guess at its GPU memory; the real number replaces it once loaded
 *     load: (files) => files.glb('models/interiors/tower_hall_f1.glb'),
 *   });
 *
 * Works before and after the stream system starts, in any order. This file imports nothing heavy.
 *
 * WHEN THE PLAYER LEAVES, the zone is really freed: every geometry, material and texture under the object that `load`
 * returned is disposed. Anything shared with something else must say so: `userData.shared = true` on that geometry,
 * material or texture. Shared things are left alone and are not counted as this zone's memory.
 *
 * Only what is seen belongs in a zone. Floors, walls and doors are data that answers without it (see CLAUDE.md, "Built
 * to grow").
 */
import type { Object3D } from 'three';
import type { WorldBox } from './tile-index';

/** Downloads that are cancelled when the player turns away, and counted. Paths are relative to public/. */
export interface ZoneFiles {
  buffer(path: string): Promise<ArrayBuffer>;
  json<T>(path: string): Promise<T>;
  /** Draco, meshopt and KTX2 work too. */
  glb(path: string): Promise<Object3D>;
  /** Aborted when the zone is no longer wanted. Check it between long steps of your own. */
  signal: AbortSignal;
}

export interface Zone {
  /** Stable and unique. */
  id: string;
  /** World bounds in meters: min x, y, z, max x, y, z. */
  box: WorldBox;
  /** Meters from the camera to the zone, where the box is the wrong measure: to the nearest door, say, and 0 anywhere inside. */
  distance?(x: number, y: number, z: number): number;
  /** Load within this many meters... */
  within: number;
  /** ...and free it beyond this many. Default 1.2 x `within` + 15 m, so walking along the edge never flips it. */
  keep?: number;
  /** Expected GPU bytes, geometry and textures. Room is made for this much before the download starts. */
  bytes: number;
  /**
   * How much is missing without it, in meters of shape. Decides what loads first and what goes first when memory is
   * full: a landmark's full detail counts 0.4, the landmark itself up to 6. Default 4.
   */
  gain?: number;
  /** Fetch and build it, in world coordinates, not added to any scene. Called again each time the player comes back. */
  load(files: ZoneFiles): Promise<Object3D>;
  /** It is on screen now. */
  onShow?(root: Object3D): void;
  /** It is about to be freed: let go of every reference to it. */
  onFree?(): void;
}

type Listener = (zone: Zone, added: boolean) => void;

const zones = new Map<string, Zone>();
const listeners = new Set<Listener>();

/** Returns a function that takes the zone away again. */
export function addZone(zone: Zone): () => void {
  if (zones.has(zone.id)) throw new Error(`there is already a zone "${zone.id}"`);
  zones.set(zone.id, zone);
  for (const l of listeners) l(zone, true);
  return () => {
    if (zones.get(zone.id) !== zone) return;
    zones.delete(zone.id);
    for (const l of listeners) l(zone, false);
  };
}

/** For the stream system: hears about every zone, the ones that are already there first. Returns the way out. */
export function watchZones(listener: Listener): () => void {
  for (const z of zones.values()) listener(z, true);
  listeners.add(listener);
  return () => listeners.delete(listener);
}
