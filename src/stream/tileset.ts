/**
 * THE TILE SET: which building is in which tile and region, and the function that builds all files from the manifest.
 * Pure TypeScript. The command is tools/assets/build-tiles.ts.
 *
 * Give it what was built last time and it only builds what changed; the result is the same, byte for byte, as building
 * everything (tileset.test.ts).
 */
import type { BuildingEntry, DoorLink, XZ } from '../../shared/types';
import { buildFacade } from '../facade/core/build';
import { FORMAT_VERSION, type Tile, encodeTile, gpuBytes, sealFile } from './format';
import { fnv1aBytes, hex8, signature } from './hash';
import { type FacadeMix, type PackBuilding, facadeMix, packTile } from './pack';
import { type GroundAt, type Site, facadeOptions, siteHash, siteOf } from './site';
import { type FileInfo, REGION_TILES, type RegionInfo, type RegionLine, TILE_SIZE, type TileBuildingInfo, type TileIndex, type TileInfo, type WorldBox, regionOfTile, regionOrigin, tileIdOf, tileOrigin } from './tile-index';

/** What is on disk from the last build. */
export interface Previous {
  index: TileIndex;
  regions: ReadonlyMap<string, RegionInfo>;
  /** Is this file still there, as it was written? */
  has(file: Pick<FileInfo, 'file' | 'hash' | 'bytes'>): boolean;
}

export interface TilesetOptions {
  /** Raw deflate that gives the same bytes on every machine (fflate, not Node's zlib). */
  deflateRaw(data: Uint8Array): Uint8Array;
  /** Fingerprint of the code that shapes the buildings; a different one means everything is built again. */
  kit: string;
  previous?: Previous | null;
  /** Real doors by building (doorsByBuilding of the facade kit). Without them the kit guesses. */
  doors?: ReadonlyMap<string, readonly DoorLink[]>;
  /** Wall material by building, so that neighbours differ (wallColors of the facade kit, from the whole manifest). */
  walls?: ReadonlyMap<string, string>;
  /** Without it, walls go down as far as they ever have to. */
  groundAt?: GroundAt | null;
  onProgress?(done: number, total: number): void;
}

export interface Tileset {
  index: TileIndex;
  regions: Map<string, RegionInfo>;
  /** Files that were built, by name under public/data/tiles/. index.json and regions/*.json are always in here. */
  files: Map<string, Uint8Array>;
  /** Files of the last build that are still right. */
  kept: Set<string>;
}

const byCodePoint = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);
/** Street directions go into the region file, so the game can rebuild a building exactly: round before use, not after. */
const round3 = (v: number): number => Math.round(v * 1000) / 1000 + 0;
const text = (s: string): Uint8Array => new TextEncoder().encode(s);

const emptyBox = (): WorldBox => [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
function grow(box: WorldBox, by: readonly number[]): void {
  for (const a of [0, 1, 2] as const) {
    box[a] = Math.min(box[a], by[a]!);
    box[(a + 3) as 3 | 4 | 5] = Math.max(box[(a + 3) as 3 | 4 | 5], by[a + 3]!);
  }
}
/** To 0.1 m, outward. An empty box becomes a point. */
const tidy = (box: WorldBox, at: readonly [number, number, number]): WorldBox =>
  (Number.isFinite(box[0]) ? box.map((v, i) => (i < 3 ? Math.floor(v * 10) : Math.ceil(v * 10)) / 10 + 0) : [...at, ...at]) as WorldBox;

function boundsOf(tile: Tile, into: WorldBox): void {
  for (const c of tile.chunks) {
    for (let i = 0; i < c.positions.length; i++) {
      const a = (i % 3) as 0 | 1 | 2;
      const v = c.positions[i]! / tile.step + tile.origin[a];
      if (v < into[a]) into[a] = v;
      if (v > into[(a + 3) as 3 | 4 | 5]) into[(a + 3) as 3 | 4 | 5] = v;
    }
  }
}

function describe(name: string, tile: Tile, file: Uint8Array): FileInfo {
  let vertices = 0;
  let indices = 0;
  let draws = 0;
  let gpu = 0;
  for (const c of tile.chunks) {
    vertices += c.ao.length;
    indices += c.indices.length;
    gpu += gpuBytes({ vertexCount: c.ao.length, index: c.indices });
    let last = -1;
    for (const p of c.parts) {
      if (p.group !== last) draws++;
      last = p.group;
    }
  }
  return { file: name, hash: hex8(fnv1aBytes(file)), bytes: file.length, gpu, vertices, triangles: indices / 3, draws };
}

interface Member {
  entry: BuildingEntry;
  site: Site;
  info: TileBuildingInfo;
}

const sameBuildings = (a: readonly TileBuildingInfo[], b: readonly TileBuildingInfo[]): boolean => a.length === b.length && a.every((x, i) => x.length === b[i]!.length && x.every((v, k) => v === b[i]![k]));

/** Everything under public/data/tiles/. Buildings with a hand-made model are left out. */
export function buildTileset(entries: readonly BuildingEntry[], fronts: ReadonlyMap<string, XZ>, o: TilesetOptions): Tileset {
  const files = new Map<string, Uint8Array>();
  const kept = new Set<string>();
  const regions = new Map<string, RegionInfo>();
  const ground = o.groundAt ?? null;
  const doors = o.doors ?? new Map<string, DoorLink[]>();
  const walls = o.walls ?? new Map<string, string>();
  const before = o.previous?.index.kit === o.kit && o.previous.index.format === FORMAT_VERSION ? o.previous : null;

  // Region -> tile -> buildings, all in id order.
  const plan = new Map<string, Map<string, Member[]>>();
  for (const entry of [...entries].sort((a, b) => byCodePoint(a.id, b.id))) {
    if (entry.model?.path) continue;
    const tile = tileIdOf(entry.anchor[0], entry.anchor[2]);
    const region = regionOfTile(tile);
    const f = fronts.get(entry.id);
    const front: XZ | null = f ? [round3(f[0]), round3(f[1])] : null;
    const tiles = plan.get(region) ?? plan.set(region, new Map()).get(region)!;
    const members = tiles.get(tile) ?? tiles.set(tile, []).get(tile)!;
    members.push({ entry, site: siteOf(entry, front, doors, walls, ground), info: front ? [entry.id, signature(entry), front[0], front[1]] : [entry.id, signature(entry)] });
  }

  const build = (m: Member, lod: 0 | 1 | 2) => buildFacade(m.entry, facadeOptions(lod, m.site, ground)).parts;
  const total = [...plan.values()].reduce((n, t) => n + t.size, 0);
  let done = 0;
  const lines: RegionLine[] = [];
  for (const id of [...plan.keys()].sort(byCodePoint)) {
    const tiles: TileInfo[] = [];
    const plannedTiles = plan.get(id)!;
    const tileIds = [...plannedTiles.keys()].sort(byCodePoint);
    const old = before?.regions.get(id);
    const oldLine = before?.index.regions.find((r) => r.id === id);
    const box = emptyBox();
    /** Mean facade colours, from lod 1; only there for tiles that were built this time. */
    const mixes = new Map<string, FacadeMix | null>();

    for (const tile of tileIds) {
      const members = plannedTiles.get(tile)!;
      const site = siteHash(members, ground);
      const last = old?.tiles.find((t) => t.id === tile);
      if (last && last.site === site && sameBuildings(last.buildings, members.map((m) => m.info)) && last.levels.every((f) => before!.has(f))) {
        for (const f of last.levels) kept.add(f.file);
        tiles.push(last);
        grow(box, last.box);
      } else {
        const origin = tileOrigin(tile);
        const bounds = emptyBox();
        const levels = ([0, 1] as const).map((lod): FileInfo => {
          const packed = packTile(
            members.map((m): PackBuilding => {
              const parts = build(m, lod);
              if (lod === 1) mixes.set(m.entry.id, facadeMix(parts));
              return { id: m.entry.id, anchor: m.entry.anchor, parts };
            }),
            lod,
            origin,
          );
          const file = sealFile(encodeTile(packed), o.deflateRaw);
          const name = `l${lod}/${tile}.bin`;
          files.set(name, file);
          boundsOf(packed, bounds);
          return describe(name, packed, file);
        });
        const info: TileInfo = { id: tile, box: tidy(bounds, origin), levels: [levels[0]!, levels[1]!], site, buildings: members.map((m) => m.info) };
        tiles.push(info);
        grow(box, info.box);
      }
      done++;
      o.onProgress?.(done, total);
    }

    // The far file holds the whole region, so one changed tile means building it again.
    let far: FileInfo;
    if (oldLine && old && old.tiles.length === tiles.length && tiles.every((t, i) => t === old.tiles[i]) && before!.has(oldLine.far)) {
      far = oldLine.far;
      kept.add(far.file);
    } else {
      const origin = regionOrigin(id);
      const packed = packTile(
        tileIds.flatMap((tile, i) => plannedTiles.get(tile)!.map((m): PackBuilding => ({ id: m.entry.id, anchor: m.entry.anchor, parts: build(m, 2), tile: i, mix: mixes.has(m.entry.id) ? mixes.get(m.entry.id)! : facadeMix(build(m, 1)) }))),
        2,
        origin,
      );
      const file = sealFile(encodeTile(packed), o.deflateRaw);
      const name = `far/${id}.bin`;
      files.set(name, file);
      far = describe(name, packed, file);
    }

    const info: RegionInfo = { id, tiles };
    regions.set(id, info);
    const bytes = text(regionText(info));
    const name = `regions/${id}.json`;
    files.set(name, bytes);
    lines.push({ id, box: tidy(box, regionOrigin(id)), buildings: tiles.reduce((n, t) => n + t.buildings.length, 0), info: { file: name, hash: hex8(fnv1aBytes(bytes)), bytes: bytes.length }, far });
  }
  const index: TileIndex = { format: FORMAT_VERSION, tileSize: TILE_SIZE, regionTiles: REGION_TILES, kit: o.kit, regions: lines };
  files.set('index.json', text(indexText(index)));
  return { index, regions, files, kept };
}

/** One line per tile or region, so a diff shows what changed. */
const lined = (head: object, key: string, list: readonly unknown[]): string => `${JSON.stringify(head).slice(0, -1)},"${key}":[\n${list.map((t) => JSON.stringify(t)).join(',\n')}\n]}\n`;

export function indexText({ regions, ...head }: TileIndex): string {
  return lined(head, 'regions', regions);
}

export function regionText({ tiles, ...head }: RegionInfo): string {
  return lined(head, 'tiles', tiles);
}
