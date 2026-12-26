/**
 * GENERATED BUILDINGS: regions and their tiles turned into meshes, and which level of each is on screen.
 *
 * A region brings its buildings at the far level and the list of its tiles. Tiles then come and go on their own, at
 * lod 1 and lod 0, as long as their region is there.
 */
import { Box3, Group, Vector3 } from 'three';
import type { BuildingEntry } from '../../shared/types';
import type { Family } from '../facade/core/palette';
import { FOOT_DEPTH } from '../facade/core/plan';
import type { Bank } from './bank';
import type { Cargo } from './cargo';
import type { Fader, Lane } from './fade';
import type { GpuPart, GpuTile } from './format';
import { type ChunkMeshes, type FarChunk, type FarRange, type Passes, type StreamMesh, chunkMeshes, farChunk } from './mesh';
import { FAMILY_ORDER, GLASS_GROUP } from './pack';
import { type Fine, type Item, type ItemInit, type Level, makeItem } from './planner';
import type { Reconciled, ToMake } from './reconcile';
import { type StreamSettings, midOf } from './settings';
import { casters, glassCasts } from './shadow';
import { type RegionInfo, type RegionLine, type TileInfo, type WorldBox, tileOrigin } from './tile-index';

export const TILE_POOL = 'tiles';
export const REGION_POOL = 'regions';
/** The far level is drawn with this family, whatever the building is made of. */
const FAR_FAMILY: Family = 'paint';

/** Lets the sun through: the glass of a building whose interior is loaded. */
const isClear = (p: GpuPart): boolean => p.group === GLASS_GROUP && !glassCasts(p.building);

/** Meters of detail missing one level down: window reveals and brick from lod 1, whole windows and doors from far. */
const TILE_GAIN: [number, number] = [0.25, 1.5];
/** Without its region a building is not there at all. */
const REGION_GAIN = 10;

export interface TileItem extends Item {
  readonly origin: [number, number, number];
  readonly region: RegionItem;
  /** Files to download, or buildings to make here. */
  readonly source: { files: TileInfo['levels'] } | { made: ToMake[] };
  /** Its share of the region's far mesh. A tile on a chunk border has two. */
  readonly far: { range: FarRange; mesh: StreamMesh }[];
  readonly levels: [ChunkMeshes[] | null, ChunkMeshes[] | null];
}

export interface RegionItem extends Item {
  /** Null: not in the tile files, so everything in it is made in the browser. */
  line: RegionLine | null;
  /** The manifest's buildings in it. */
  readonly entries: readonly BuildingEntry[];
  diff: Reconciled | null;
  tiles: TileItem[];
  far: FarChunk[];
}

/** World bounds of some buildings, eaves and roofs included. */
function boundsOf(entries: readonly BuildingEntry[]): WorldBox {
  const box: WorldBox = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (const e of entries) {
    for (const [x, z] of e.footprint.flatMap((p) => p.outer)) {
      box[0] = Math.min(box[0], x - 1);
      box[2] = Math.min(box[2], z - 1);
      box[3] = Math.max(box[3], x + 1);
      box[5] = Math.max(box[5], z + 1);
    }
    box[1] = Math.min(box[1], e.baseY - FOOT_DEPTH);
    box[4] = Math.max(box[4], e.baseY + e.height + (e.roof?.ridgeHeight ?? 0) + 5);
  }
  return box;
}

export class TileLayer {
  readonly group = new Group();
  readonly regions: RegionItem[] = [];
  /** GPU bytes and triangles of the far level of every region that is there. */
  farBytes = 0;
  farTriangles = 0;
  private readonly bank: Bank;
  private readonly fader: Fader;
  private readonly passes: Passes;
  private readonly s: StreamSettings;

  constructor(bank: Bank, fader: Fader, passes: Passes, settings: StreamSettings) {
    this.bank = bank;
    this.fader = fader;
    this.passes = passes;
    this.s = settings;
  }

  // ---------- regions ----------

  addRegion(id: string, line: RegionLine | null, entries: readonly BuildingEntry[]): RegionItem {
    const { region } = this.s;
    const box = line?.box ?? boundsOf(entries);
    const item: RegionItem = Object.assign(makeItem({ id, pool: REGION_POOL, box, near: -1, mid: region, size: [0, line?.far.gpu ?? entries.length * 9000], gain: [0, REGION_GAIN], state: ['absent', 'idle'] }), {
      line,
      entries,
      diff: null,
      tiles: [] as TileItem[],
      far: [] as FarChunk[],
    });
    this.regions.push(item);
    return item;
  }

  /** The region's file is here: its tiles can be planned with, before anything of it is drawn. */
  open(region: RegionItem, info: RegionInfo | null, diff: Reconciled): TileItem[] {
    region.diff = diff;
    const add = (init: Pick<ItemInit, 'id' | 'box' | 'size' | 'state'>, extra: Pick<TileItem, 'origin' | 'source'>): TileItem =>
      Object.assign(makeItem({ ...init, pool: TILE_POOL, near: this.s.near, early: this.s.early[0], mid: midOf(this.s.mid, init.box[4] - Math.max(0, init.box[1])), gain: TILE_GAIN }), extra, { region, far: [] as TileItem['far'], levels: [null, null] as TileItem['levels'] });
    region.tiles = (info?.tiles ?? []).map((t) =>
      // A tile whose buildings are all left out has nothing to load, but keeps its place in the far file's numbering.
      add({ id: t.id, box: t.box, size: [t.levels[0].gpu, t.levels[1].gpu], state: t.buildings.some((b) => !diff.drop.has(b[0])) ? ['idle', 'idle'] : ['absent', 'absent'] }, { origin: tileOrigin(t.id), source: { files: t.levels } }),
    );
    const made = new Map<string, ToMake[]>();
    for (const m of diff.make) (made.get(m.tile) ?? made.set(m.tile, []).get(m.tile)!).push(m);
    for (const [id, list] of made) {
      // Sizes are guesses until the tile is made: the mean of this campus.
      region.tiles.push(add({ id: `made:${id}`, box: boundsOf(list.map((m) => m.entry)), size: [212_000 * list.length, 65_000 * list.length] }, { origin: tileOrigin(id), source: { made: list } }));
    }
    return region.tiles;
  }

  /** The far level on its way to the GPU: `parts` are decoded far files, each with the tiles its group numbers stand for. */
  regionCargo(region: RegionItem, parts: { tile: GpuTile; items: readonly TileItem[] }[]): Cargo {
    const left = parts.flatMap(({ tile, items }) => tile.chunks.map((chunk) => ({ chunk, origin: tile.origin, items })));
    const made: FarChunk[] = [];
    region.far = made;
    return {
      nextBytes: () => (left[0] ? left[0].chunk.vertexCount * 32 + left[0].chunk.index.length * 2 : 0),
      next: () => {
        const p = left.shift();
        if (!p) return;
        const boxOf = (group: number): Box3 => {
          const b = p.items[group]?.box ?? region.box;
          return new Box3(new Vector3(b[0], b[1], b[2]), new Vector3(b[3], b[4], b[5]));
        };
        const f = farChunk(p.chunk, p.origin, this.bank.get(FAR_FAMILY), this.passes, boxOf);
        f.mesh.name = `${region.id}:far`;
        this.group.add(f.mesh);
        for (const t of f.tiles) {
          const item = p.items[t.group];
          if (!item) continue;
          t.mesh.name = `${item.id}:far`;
          item.far.push(t);
          this.group.add(t.mesh);
        }
        f.warm(true);
        made.push(f);
        this.farBytes += f.bytes;
        this.farTriangles += f.triangles;
      },
      done: () => {
        if (left.length > 0 || !made.every((f) => f.uploaded())) return false;
        for (const f of made) f.warm(false);
        casters.version++;
        return true;
      },
      discard: () => this.close(region),
    };
  }

  /** Free the region and everything in it. The caller stops the downloads of its tiles and takes them off the planner. */
  close(region: RegionItem): void {
    casters.version++;
    for (const t of region.tiles) for (const l of [0, 1] as const) this.dropLevel(t, l);
    for (const f of region.far) {
      f.dispose();
      this.farBytes -= f.bytes;
      this.farTriangles -= f.triangles;
    }
    region.tiles = [];
    region.far = [];
    region.diff = null;
  }

  // ---------- tiles ----------

  families(tile: GpuTile): Family[] {
    return [...new Set(tile.chunks.flatMap((c) => c.groups.map((g) => FAMILY_ORDER[g.group]!)))];
  }

  /** A decoded level, on its way to the GPU. */
  cargo(item: TileItem, level: Fine, tile: GpuTile): Cargo {
    const left = [...tile.chunks];
    const chunks: ChunkMeshes[] = [];
    item.levels[level] = chunks;
    return {
      nextBytes: () => (left[0] ? left[0].vertexCount * 32 + left[0].index.length * 2 : 0),
      next: () => {
        const c = left.shift();
        if (!c) return;
        const made = chunkMeshes(c, tile.origin, (g) => this.bank.get(FAMILY_ORDER[g]!), this.passes, isClear);
        for (const { group, mesh } of made.meshes) {
          mesh.name = `${item.id}:${level}:${FAMILY_ORDER[group]}`;
          this.group.add(mesh);
        }
        made.warm(true);
        chunks.push(made);
      },
      done: () => {
        for (const c of chunks) if (c.uploaded()) c.warm(false);
        return left.length === 0 && chunks.every((c) => c.uploaded());
      },
      discard: () => this.drop(item, level),
    };
  }

  private dropLevel(item: TileItem, level: Fine): void {
    for (const c of item.levels[level] ?? []) c.dispose();
    item.levels[level] = null;
  }

  drop(item: TileItem, level: Fine): void {
    this.dropLevel(item, level);
    if (!item.fading) this.settle(item);
  }

  private meshes(item: TileItem, level: Level): { mesh: StreamMesh; family: Family }[] {
    if (level === 2) return item.far.map(({ mesh }) => ({ mesh, family: FAR_FAMILY }));
    return (item.levels[level] ?? []).flatMap((c) => c.meshes.map(({ group, mesh }) => ({ mesh, family: FAMILY_ORDER[group]! })));
  }

  /** Change the level on screen, with a crossfade unless `cut`. False: no fade lane is free, ask again next frame. */
  show(item: TileItem, level: Level, cut: boolean): boolean {
    if (item.shown === level || item.fading) return true;
    const old = this.meshes(item, item.shown);
    const next = this.meshes(item, level);
    if (cut || [...old, ...next].some((m) => !this.bank.canFade.has(m.family))) {
      item.shown = level;
      this.settle(item);
      return true;
    }
    return this.fader.start({
      begin: (lane: Lane) => {
        item.shown = level;
        item.fading = true;
        // While it fades, a far tile leaves the region's one big draw and is drawn on its own.
        for (const f of item.far) f.range.seen = false;
        const dress = (list: typeof old, side: 'in' | 'out'): void => {
          for (const { mesh, family } of list) {
            mesh.material = lane.material(this.bank.get(family), side);
            mesh.seen = true;
            mesh.refresh();
          }
        };
        dress(old, 'out');
        dress(next, 'in');
      },
      end: () => {
        item.fading = false;
        this.settle(item);
      },
    });
  }

  /** Put every mesh of a tile in the state that `shown` asks for: who is seen, who throws the shadow. */
  private settle(item: TileItem): void {
    casters.version++;
    const { shown, levels } = item;
    const [wide0, wide1] = this.s.shadowWidth;
    // [from, below) in meters of shadow-view width, per level.
    const cast: [number, number][] = [[0, 0], [0, 0], [0, 0]];
    let shared = false;
    if (shown === 0) {
      // Full close to the camera, light further away and in wider views, and only the outline in the widest.
      shared = item.state[1] === 'ready' && levels[1] !== null;
      const widest = item.far.length > 0 ? Math.max(2 * wide0, 300) : Infinity;
      cast[0] = [0, shared ? wide0 : widest];
      if (shared) cast[1] = [0, widest];
      cast[2] = [widest, Infinity];
    } else if (shown === 1) {
      cast[1] = [0, wide1];
      cast[2] = [wide1, Infinity];
    } else {
      cast[2] = [0, Infinity];
    }
    for (const { range, mesh } of item.far) {
      range.seen = shown === 2;
      [range.castFrom, range.castBelow] = cast[2]!;
      mesh.material = this.bank.get(FAR_FAMILY);
      mesh.seen = false;
      mesh.refresh();
    }
    const b = item.box;
    const box = shared ? new Box3(new Vector3(b[0], b[1], b[2]), new Vector3(b[3], b[4], b[5])) : null;
    for (const level of [0, 1] as const) {
      const share = box ? { full: level === 0, wide: wide0, box } : null;
      const [from, below] = item.state[level] === 'ready' ? cast[level]! : [0, 0];
      for (const c of levels[level] ?? []) {
        c.meshes.forEach(({ group, mesh }, i) => {
          mesh.material = this.bank.get(FAMILY_ORDER[group]!);
          mesh.seen = shown === level;
          // The first mesh of a chunk casts for all of it (see mesh.ts).
          mesh.casts(from, i === 0 ? below : from);
          mesh.share = share;
          mesh.refresh();
        });
      }
    }
  }

  /** Call when a level of a tile has become ready, or the far level of its region: what casts and what is seen may change. */
  arrived(item: TileItem): void {
    if (!item.fading) this.settle(item);
  }

  /** The glass of some building has started or stopped casting. */
  shade(): void {
    casters.version++;
    for (const r of this.regions) for (const t of r.tiles) for (const c of t.levels.flatMap((l) => l ?? [])) c.shade();
  }

  dispose(): void {
    this.group.removeFromParent();
    for (const r of this.regions) this.close(r);
    this.regions.length = 0;
  }
}
