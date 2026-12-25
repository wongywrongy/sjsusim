/** Build a few buildings in the browser: the ones the tile files don't have, or have in an older shape. */
import type { BuildingEntry } from '../../shared/types';
import { buildFacade } from '../facade/core/build';
import { type GpuTile, decodeTile, encodeTile } from './format';
import { type PackBuilding, facadeMix, packTile } from './pack';
import { type Site, facadeOptions } from './site';

export interface GenerateRequest {
  entries: { entry: BuildingEntry; site: Site; tile: number }[];
  lod: 0 | 1 | 2;
  origin: [number, number, number];
}

export function generateTile({ entries, lod, origin }: GenerateRequest): GpuTile {
  const list = entries.map(({ entry, site, tile }): PackBuilding => {
    const at = (l: 0 | 1 | 2) => buildFacade(entry, facadeOptions(l, site)).parts;
    return { id: entry.id, anchor: entry.anchor, parts: at(lod), tile, mix: lod === 2 ? facadeMix(at(1)) : null };
  });
  return decodeTile(encodeTile(packTile(list, lod, origin)));
}
