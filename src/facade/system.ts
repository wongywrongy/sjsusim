/**
 * The facade kit as a GameSystem: every generated building of the manifest, drawn in merged batches.
 *
 * The game draws its buildings through src/stream, which bakes tiles ahead of time from the same
 * generator. This system is the direct way, without tiles: the world is cut into square cells, each
 * cell is one batch (one draw per material family), and a cell is rebuilt at another lod when the
 * camera crosses a distance. Building happens a few milliseconds per frame, nearest cell first.
 * It is what a lab page or a tool needs to see the kit in the game:
 *
 *   startApp({ replace: { 'buildings-placeholder': createFacadeSystem() } })
 *
 * State is the manifest, which the system only reads. Which lod a cell shows depends on the camera
 * and is decided in update(): it is drawing, not simulation, and nothing here is random.
 */
import { Group } from 'three';
import type { BuildingEntry, DoorLink, GameContext, GameSystem, PathFeature, XZ } from '../../shared/types';
import { buildFacade } from './core/build';
import { doorsByBuilding } from './core/doors';
import { hashString } from './core/rng';
import { roofColorsFrom, wallColors } from './core/variety';
import { FacadeMaterials, type FacadeQuality } from './materials';
import { streetHints } from './street';
import { FacadeBatch, disposeFacadeGroup } from './three/adapter';

export interface FacadeSystemOptions {
  /** System id. Default 'facade'. */
  id?: string;
  /** Cell size in meters. Default 96. */
  cell?: number;
  /** Full detail nearer than the first distance, flattened windows nearer than the second, massing beyond. Default [150, 340] m. */
  lodDistance?: [number, number];
  /** Milliseconds of building per frame. Default 5. */
  budgetMs?: number;
  /** Texture quality. Default: the game's quality. */
  quality?: FacadeQuality;
  /** False: flat tinted surfaces, nothing is downloaded. */
  textures?: boolean;
  /** Folder of the texture files, with a trailing slash. Default `<base>textures/facade/`. */
  texturePath?: string;
  /** Folder of the data files, with a trailing slash. Default `<base>data/`. */
  dataPath?: string;
  /** The contents of paths.json, for the street side of each building. Undefined: fetched. Null: fronts are guessed. */
  paths?: readonly PathFeature[] | null;
  /** The contents of nav/doors.json. Undefined: fetched (a missing file is fine). Null: the kit's own entrances. */
  doors?: unknown;
  /**
   * Roof colours measured from above: the contents of a file like data/derived/roof_colors.json, see
   * `roofColorsFrom()`. Not fetched: there is no such file among the game's data yet. A `roofColor`
   * on the manifest entry itself needs nothing here.
   */
  roofColors?: unknown;
  /** Which buildings to draw. Default: every entry without a hand-made model. */
  filter?: (entry: BuildingEntry) => boolean;
  castShadow?: boolean;
}

export interface FacadeSystemStats {
  buildings: number;
  cells: number;
  /** Cells still waiting for the lod they should show. */
  pending: number;
  /** In the scene now (not: in view). */
  triangles: number;
  draws: number;
  geometryBytes: number;
  textureBytes: number;
  downloadBytes: number;
  /** Cells showing lod 0, 1 and 2. */
  lods: [number, number, number];
}

export interface FacadeSystem extends GameSystem {
  /** Null before init(). */
  readonly materials: FacadeMaterials | null;
  /** Resolves when the textures are in and every cell shows the lod it should. */
  readonly ready: Promise<void>;
  stats(): FacadeSystemStats;
}

interface Job {
  lod: 0 | 1 | 2;
  next: number;
  batch: FacadeBatch;
}

interface Cell {
  entries: BuildingEntry[];
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
  /** What is shown; -1 before the first build. */
  lod: -1 | 0 | 1 | 2;
  want: 0 | 1 | 2;
  dist: number;
  group: Group | null;
  job: Job | null;
  triangles: number;
  draws: number;
  bytes: number;
}

async function fetchJson(url: string): Promise<unknown> {
  try {
    const res = await fetch(url);
    if (!res.ok) return null;
    return (await res.json()) as unknown;
  } catch {
    return null;
  }
}

export function createFacadeSystem(options: FacadeSystemOptions = {}): FacadeSystem {
  const cellSize = Math.max(16, options.cell ?? 96);
  const [near, far] = options.lodDistance ?? [150, 340];
  const budgetMs = Math.max(0.5, options.budgetMs ?? 5);
  const root = new Group();
  root.name = 'facade';
  const cells: Cell[] = [];
  let materials: FacadeMaterials | null = null;
  let fronts = new Map<string, XZ>();
  let doors = new Map<string, DoorLink[]>();
  let walls = new Map<string, string>();
  const roofs = roofColorsFrom(options.roofColors);
  let groundAt: ((x: number, z: number) => number) | undefined;
  let texturesIn = false;
  let disposed = false;
  let settle: (() => void) | null = null;
  const ready = new Promise<void>((resolve) => {
    settle = resolve;
  });

  const build = (e: BuildingEntry, lod: 0 | 1 | 2) => {
    const front = fronts.get(e.id);
    const links = doors.get(e.id);
    const wall = walls.get(e.id);
    const roofColor = roofs.get(e.id);
    return buildFacade(e, { lod, ...(front ? { frontDir: front } : {}), ...(links ? { doors: links } : {}), ...(groundAt ? { groundAt } : {}), ...(wall ? { wall } : {}), ...(roofColor ? { roofColor } : {}) });
  };

  /** Spend up to the budget on the cell that needs it most. Returns whether anything is left to do. */
  const work = (): boolean => {
    const t0 = performance.now();
    for (;;) {
      let cell: Cell | null = null;
      for (const c of cells) {
        if (c.lod === c.want) continue;
        // nothing on screen yet comes first, then the nearest
        if (!cell || (c.lod < 0 ? 0 : 1) < (cell.lod < 0 ? 0 : 1) || ((c.lod < 0) === (cell.lod < 0) && c.dist < cell.dist)) cell = c;
      }
      if (!cell || !materials) return false;
      if (!cell.job || cell.job.lod !== cell.want) cell.job = { lod: cell.want, next: 0, batch: new FacadeBatch() };
      const job = cell.job;
      while (job.next < cell.entries.length) {
        const e = cell.entries[job.next++] as BuildingEntry;
        try {
          const h = hashString(e.id);
          job.batch.add(build(e, job.lod), e.anchor[0], e.anchor[1], e.anchor[2], 0.94 + ((h % 1000) / 1000) * 0.12, ((h >>> 10) % 1000) / 1000);
        } catch (err) {
          console.warn(`facade: ${e.id} could not be built`, err);
        }
        if (performance.now() - t0 > budgetMs) return true;
      }
      const group = job.batch.toGroup(materials.get, { name: `facade:${cell.minX},${cell.minZ}:lod${job.lod}`, castShadow: options.castShadow ?? true, receiveShadow: true });
      if (cell.group) disposeFacadeGroup(cell.group);
      root.add(group);
      cell.group = group;
      cell.lod = job.lod;
      cell.triangles = job.batch.stats.triangles;
      cell.draws = job.batch.stats.draws;
      cell.bytes = job.batch.stats.bytes;
      cell.job = null;
      if (performance.now() - t0 > budgetMs) return true;
    }
  };

  const system: FacadeSystem = {
    id: options.id ?? 'facade',
    get materials() {
      return materials;
    },
    ready,

    async init(ctx: GameContext): Promise<void> {
      const base = import.meta.env?.BASE_URL ?? '/';
      const dataPath = options.dataPath ?? `${base}data/`;
      materials = new FacadeMaterials({
        quality: options.quality ?? ctx.quality,
        ...(options.textures === undefined ? {} : { textures: options.textures }),
        ...(options.texturePath === undefined ? {} : { basePath: options.texturePath }),
        renderer: ctx.renderer,
        anisotropy: Math.min(8, ctx.renderer.capabilities.getMaxAnisotropy()),
      });
      void materials.refine().then(() => {
        texturesIn = true;
      });
      groundAt = (x, z) => ctx.groundAt(x, z);

      const keep = options.filter ?? ((e: BuildingEntry) => !e.model?.path);
      const entries = ctx.manifest.buildings.filter(keep);
      const [paths, doorFile] = await Promise.all([
        options.paths === undefined ? fetchJson(`${dataPath}paths.json`) : options.paths,
        options.doors === undefined ? fetchJson(`${dataPath}nav/doors.json`) : options.doors,
      ]);
      if (disposed) return;
      if (Array.isArray(paths)) fronts = streetHints(entries, paths as PathFeature[]);
      if (doorFile) doors = doorsByBuilding(doorFile);
      // over the whole manifest, not only what this system draws: a neighbour counts whoever draws it
      walls = wallColors(ctx.manifest.buildings);

      const byCell = new Map<string, Cell>();
      for (const e of entries) {
        const ix = Math.floor(e.anchor[0] / cellSize);
        const iz = Math.floor(e.anchor[2] / cellSize);
        const key = `${ix},${iz}`;
        let c = byCell.get(key);
        if (!c) {
          c = { entries: [], minX: ix * cellSize, maxX: (ix + 1) * cellSize, minZ: iz * cellSize, maxZ: (iz + 1) * cellSize, lod: -1, want: 2, dist: 0, group: null, job: null, triangles: 0, draws: 0, bytes: 0 };
          byCell.set(key, c);
        }
        c.entries.push(e);
      }
      // same order every run, whatever order the manifest lists them in
      for (const key of [...byCell.keys()].sort()) cells.push(byCell.get(key) as Cell);
      for (const c of cells) c.entries.sort((p, q) => (p.id < q.id ? -1 : p.id > q.id ? 1 : 0));
      ctx.scene.add(root);
    },

    update(_dt: number, ctx: GameContext): void {
      if (!materials || disposed) return;
      materials.setNight(ctx.time.night);
      materials.setSkyFromTime(ctx.time.sunDir, ctx.time.night);
      const x = ctx.camera.position.x;
      const z = ctx.camera.position.z;
      for (const c of cells) {
        const dx = Math.max(c.minX - x, 0, x - c.maxX);
        const dz = Math.max(c.minZ - z, 0, z - c.maxZ);
        const d = Math.hypot(dx, dz);
        c.dist = d;
        // a cell steps down later than it steps up, so standing on a border does not rebuild it every frame
        const slack = (lod: number, limit: number) => (c.lod >= 0 && c.lod <= lod ? limit * 1.12 : limit);
        c.want = d < slack(0, near) ? 0 : d < slack(1, far) ? 1 : 2;
      }
      const more = work();
      if (!more && texturesIn && settle) {
        settle();
        settle = null;
      }
    },

    stats(): FacadeSystemStats {
      const s: FacadeSystemStats = {
        buildings: 0, cells: cells.length, pending: 0, triangles: 0, draws: 0, geometryBytes: 0,
        textureBytes: materials?.textureBytes ?? 0, downloadBytes: materials?.downloadBytes ?? 0, lods: [0, 0, 0],
      };
      for (const c of cells) {
        s.buildings += c.entries.length;
        s.triangles += c.triangles;
        s.draws += c.draws;
        s.geometryBytes += c.bytes;
        if (c.lod !== c.want) s.pending++;
        if (c.lod >= 0) s.lods[c.lod as 0 | 1 | 2]++;
      }
      return s;
    },

    dispose(): void {
      disposed = true;
      for (const c of cells) {
        if (c.group) disposeFacadeGroup(c.group);
        c.group = null;
        c.job = null;
      }
      cells.length = 0;
      root.removeFromParent();
      materials?.dispose();
      materials = null;
    },
  };
  return system;
}

export default createFacadeSystem;
