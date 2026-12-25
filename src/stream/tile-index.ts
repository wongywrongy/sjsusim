/**
 * WHAT IS IN public/data/tiles/ AND WHERE. Written by tools/assets/build-tiles.ts, read by the game. No other imports,
 * so reading it pulls no generator code into the page.
 *
 *   index.json              one line per REGION, nothing else: it stays small however large the world gets
 *   regions/<region>.json   the region's tiles: bounds, files, which buildings in which shape
 *   far/<region>.bin        every building of the region at level of detail 2
 *   l0/<tile>.bin, l1/<tile>.bin
 *
 * The world has no edges here. Tiles are 96 m cells of an endless grid through the origin, regions are 8 x 8 tiles, and
 * both are named by their cell numbers (x-3z12). A building added two kilometers away makes new files and one more line
 * in index.json; no existing file changes, not by a byte (tileset.test.ts).
 */

/** Meters. A building belongs to the tile its anchor is in, however far it reaches out of it. */
export const TILE_SIZE = 96;
/** Tiles along one side of a region: 768 m. */
export const REGION_TILES = 8;

export type WorldBox = [minX: number, minY: number, minZ: number, maxX: number, maxY: number, maxZ: number];

export interface FileInfo {
  /** Under public/data/tiles/. */
  file: string;
  /** Of the file's bytes. Added to the URL, so a browser never pairs an old cached tile with a new index. */
  hash: string;
  /** To download. */
  bytes: number;
  /** In GPU memory. */
  gpu: number;
  vertices: number;
  triangles: number;
  draws: number;
}

/** id, signature (hash.ts), and the direction it faces if a street told us: [x, z]. */
export type TileBuildingInfo = [id: string, signature: string] | [id: string, signature: string, frontX: number, frontZ: number];

export interface TileInfo {
  id: string;
  /** World meters: what is drawn, not the grid cell. */
  box: WorldBox;
  /** Level of detail 0 and 1. Level 2 is in the region's far file. */
  levels: [FileInfo, FileInfo];
  /** Doors and ground its buildings were made for (site.ts). Only the tile builder looks at it. */
  site: string;
  buildings: TileBuildingInfo[];
}

/** regions/<id>.json */
export interface RegionInfo {
  id: string;
  /** Sorted by id. In the far file, a triangle group's number is the tile's place in this list. */
  tiles: TileInfo[];
}

/** One line of index.json. */
export interface RegionLine {
  id: string;
  box: WorldBox;
  buildings: number;
  info: Pick<FileInfo, 'file' | 'hash' | 'bytes'>;
  far: FileInfo;
}

export interface TileIndex {
  format: number;
  tileSize: number;
  regionTiles: number;
  /** Fingerprint of the generator's source code. */
  kit: string;
  regions: RegionLine[];
}

const cell = (id: string): [number, number] => {
  const m = /^x(-?\d+)z(-?\d+)$/.exec(id);
  if (!m) throw new Error(`bad tile or region id "${id}"`);
  return [Number(m[1]), Number(m[2])];
};
/** Where a point's tile is, in steps of `size`. The `+ 0` turns -0 into 0, which would be another name. */
const idAt = (x: number, z: number, size: number): string => `x${Math.floor(x / size) + 0}z${Math.floor(z / size) + 0}`;

export const tileIdOf = (x: number, z: number): string => idAt(x, z, TILE_SIZE);
export const regionIdOf = (x: number, z: number): string => idAt(x, z, TILE_SIZE * REGION_TILES);
export function regionOfTile(tile: string): string {
  const [x, z] = cell(tile);
  return idAt(x, z, REGION_TILES);
}

/** Vertices are stored relative to this: the middle of the grid cell, in whole meters. */
export function tileOrigin(id: string): [number, number, number] {
  const [x, z] = cell(id);
  return [(x + 0.5) * TILE_SIZE, 0, (z + 0.5) * TILE_SIZE];
}

export function regionOrigin(id: string): [number, number, number] {
  const [x, z] = cell(id);
  const size = TILE_SIZE * REGION_TILES;
  return [(x + 0.5) * size, 0, (z + 0.5) * size];
}

const isFile = (f: Partial<FileInfo> | undefined): boolean => typeof f?.file === 'string' && typeof f.hash === 'string' && typeof f.bytes === 'number';
const isBox = (b: unknown): boolean => Array.isArray(b) && b.length === 6 && b.every((v) => typeof v === 'number');

/** Check a parsed index.json. Throws with a reason, so the caller can fall back to building everything itself. */
export function checkIndex(json: unknown, format: number): TileIndex {
  const x = json as Partial<TileIndex> | null;
  if (!x || typeof x !== 'object' || !Array.isArray(x.regions)) throw new Error('tiles/index.json: not a tile index');
  if (x.format !== format) throw new Error(`tiles/index.json: format ${String(x.format)}, this build reads ${format}`);
  if (x.tileSize !== TILE_SIZE || x.regionTiles !== REGION_TILES) throw new Error(`tiles/index.json: ${String(x.tileSize)} m tiles in regions of ${String(x.regionTiles)}, this build expects ${TILE_SIZE} m and ${REGION_TILES}`);
  for (const r of x.regions) if (typeof r?.id !== 'string' || !isBox(r.box) || !isFile(r.info) || !isFile(r.far)) throw new Error('tiles/index.json: bad region');
  return x as TileIndex;
}

export function checkRegion(json: unknown, id: string): RegionInfo {
  const x = json as Partial<RegionInfo> | null;
  if (x?.id !== id || !Array.isArray(x.tiles)) throw new Error(`tiles/regions/${id}.json: not this region`);
  for (const t of x.tiles) if (typeof t?.id !== 'string' || !isBox(t.box) || t.levels?.length !== 2 || !t.levels.every(isFile) || !Array.isArray(t.buildings)) throw new Error(`tiles/regions/${id}.json: bad tile`);
  return x as RegionInfo;
}
