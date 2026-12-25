/**
 * The tiles were built from some version of the manifest; the game runs on the one it just loaded. This finds the
 * difference for one region, so a stale tile set still shows today's campus. Pure TypeScript.
 */
import type { BuildingEntry, XZ } from '../../shared/types';
import { signature } from './hash';
import { type TileInfo, tileIdOf } from './tile-index';

/** A building to make in the browser, the way it faces, and its tile. */
export interface ToMake {
  entry: BuildingEntry;
  front: XZ | null;
  tile: string;
}

export interface Reconciled {
  /** In the tile files but not to be drawn from them. */
  drop: Set<string>;
  /** Not in the tile files, or in there with an older shape. */
  make: ToMake[];
  /** How many of each, for the console. */
  modelled: number;
  gone: number;
  changed: number;
  added: number;
}

/** `entries`: the manifest's buildings whose anchor is in this region. `tiles`: what the region file says, or nothing. */
export function reconcile(entries: readonly BuildingEntry[], tiles: readonly TileInfo[]): Reconciled {
  const out: Reconciled = { drop: new Set(), make: [], modelled: 0, gone: 0, changed: 0, added: 0 };
  const inTiles = new Map<string, { signature: string; front: XZ | null; tile: string }>();
  for (const t of tiles) {
    for (const [id, sig, x, z] of t.buildings) inTiles.set(id, { signature: sig, front: x !== undefined && z !== undefined ? [x, z] : null, tile: t.id });
  }
  const live = new Set<string>();
  for (const entry of entries) {
    live.add(entry.id);
    const have = inTiles.get(entry.id);
    if (entry.model?.path) {
      if (have) {
        out.drop.add(entry.id);
        out.modelled++;
      }
      continue;
    }
    const tile = tileIdOf(entry.anchor[0], entry.anchor[2]);
    if (have && have.tile === tile && have.signature === signature(entry)) continue;
    if (have) {
      out.drop.add(entry.id);
      out.changed++;
    } else {
      out.added++;
    }
    out.make.push({ entry, front: have?.front ?? null, tile });
  }
  for (const id of inTiles.keys()) {
    if (live.has(id)) continue;
    out.drop.add(id);
    out.gone++;
  }
  return out;
}
