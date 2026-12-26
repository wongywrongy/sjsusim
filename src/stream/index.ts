/**
 * STREAMING: generated buildings (tiles), hand-made models (GLBs) and zones (interiors), loaded by distance and really
 * freed behind the player. Takes the place of both 'buildings-placeholder' and 'models' in src/app/systems.ts. See
 * README.md in this folder.
 *
 *   import { createStreamSystem } from '../stream';
 *   createStreamSystem()
 *
 * Every frame: fades move on, what has arrived goes to the GPU piece by piece, the planner says what to fetch and drop,
 * and each item moves to the best level it has. Before the player can walk: every building nearby at its simplest, and
 * full detail around the starting point.
 */
import type { Object3D } from 'three';
import type { BuildingEntry, DoorLink, GameContext, GameSystem, XZ } from '../../shared/types';
import { type AppContext, PLACEHOLDER } from '../app/context';
import { placementsFrom } from '../app/placements';
import { LIMITS, type TextureTier, sum } from '../app/textures';
import { FacadeMaterials } from '../facade/materials';
import { Bank, type FamilyMaterials } from './bank';
import { createDetail } from './detail';
import type { Cargo } from './cargo';
import { Compiler } from './compile';
import { CONVERTED_INDEX, Converted } from './converted';
import type { DecodeRequest } from './decode.worker';
import { Fader } from './fade';
import { FORMAT_VERSION, type GpuTile, decodeTile, openFile } from './format';
import type { GenerateRequest } from './generate';
import { Passes } from './mesh';
import { type Loaded, MODEL_POOL, type ObjectItem, ObjectLayer } from './objects';
import { FAMILY_ORDER } from './pack';
import { type Fine, type Item, Planner, type View } from './planner';
import { reconcile } from './reconcile';
import { SETTINGS, type StreamSettings } from './settings';
import { openSharp, sharpCargo } from './sharp';
import { type FileInfo, type RegionInfo, type TileIndex, checkIndex, checkRegion, regionIdOf, regionOrigin } from './tile-index';
import { watchGlass } from './shadow';
import { siteOf } from './site';
import { REGION_POOL, type RegionItem, TILE_POOL, type TileItem, TileLayer } from './tiles';
import { WorkerClient } from './workers';
import { type ZoneFiles, watchZones } from './zones';

export type { FamilyMaterials } from './bank';
export { SETTINGS, type StreamSettings } from './settings';
export { setGlassCasts } from './shadow';
export { type Zone, type ZoneFiles, addZone } from './zones';

export interface StreamOptions {
  /** Materials for the generated buildings. Default: a FacadeMaterials of our own, kept in step with ctx.time. */
  materials?: FamilyMaterials;
  /** Overrides for this quality level, for labs and tests. */
  settings?: Partial<StreamSettings>;
  /** False: leave hand-made models and props to another system. Zones still work. */
  models?: boolean;
  /** False: ignore the tile files and build every building in the browser, to see a change in the facade kit at once. */
  tiles?: boolean;
}

export interface StreamStats {
  regions: number;
  /** Tiles on screen at lod 0, lod 1 and far (tiles nobody looks at count too). */
  shown: [number, number, number];
  tiles: number;
  models: number;
  zones: number;
  /** Items that should show a better level than they do: still loading. */
  waiting: number;
  downloading: number;
  /** Decoded, going to the GPU. */
  uploading: number;
  fading: number;
  /** GPU memory of the generated buildings, far level included. Limit: geometryMB.buildings in budgets.json. */
  geometryMB: number;
  /** Highest value since start or `resetPeaks()`. */
  geometryPeakMB: number;
  /** Models, props and zones. */
  modelGeometryMB: number;
  modelTextureMB: number;
  /** Of these two, the zones. */
  zoneMB: number;
  facadeTextureMB: number;
  /** As sent over the network: tiles, their index, GLBs and what zones fetch through us. */
  downloadedMB: number;
  files: number;
  dropped: number;
  cancelled: number;
  failed: number;
  /** Buildings made in the browser because the tiles are missing or out of date. */
  made: number;
  /** Main-thread milliseconds this system used: last frame, and the worst frame since start or `resetPeaks()`. */
  workMs: number;
  worstWorkMs: number;
  /** Handed to the GPU: in the last frame, and the most in one frame since start or `resetPeaks()`. */
  uploadMB: number;
  worstUploadMB: number;
}

interface Line {
  id: string;
  distance: number;
  want: number;
  shown: number;
}

export interface StreamHandle {
  stats: StreamStats;
  settings: StreamSettings;
  resetPeaks(): void;
  /** Items within `radius` meters of the camera that don't show the level their distance asks for. */
  missing(radius: number): Line[];
  /** Everything, for debugging. */
  items(): (Line & { pool: string; state: [string, string] })[];
}

declare global {
  interface Window {
    __stream?: StreamHandle;
  }
}

const DOORS = 'data/nav/doors.json';
const TILES = 'data/tiles/';
/** The player waits this long for the surroundings at most; after that they stream in while walking. */
const PATIENCE_MS = 60_000;

interface Arrival {
  item: Item;
  level: Fine;
  cargo: Cargo;
  /** These are the pictures of a level that stands already. */
  sharp?: Loaded;
}

/** Files of sharp pictures at a time. */
const SHARP_AT_ONCE = 3;

const START_MB = sum(LIMITS.start);
/** The walls' own pictures: 14 MB for the five materials at 1024 px, 8.4 more with stucco at 2048 (the others look the same). */
const sharpWalls = (t: TextureTier | undefined): boolean => !!t && t.totalMB > START_MB && t.limit('facade') >= 22.4;

class Stalled extends Error {}

const keyOf = (item: Item, level: Fine): string => `${item.pool}/${item.id}/${level}`;
const isRegion = (item: Item): item is RegionItem => item.pool === REGION_POOL;
const isTile = (item: Item): item is TileItem => item.pool === TILE_POOL;

class StreamSystem implements GameSystem {
  readonly id = 'stream';
  private readonly options: StreamOptions;
  private app!: AppContext;
  private s!: StreamSettings;
  private source!: FamilyMaterials;
  private bank!: Bank;
  private compiler!: Compiler;
  private converted!: Converted;
  private fader!: Fader;
  private tiles!: TileLayer;
  private objects!: ObjectLayer;
  private planner!: Planner;
  private stopped = false;
  private unlisten: (() => void) | null = null;
  /** False until the first picture is complete. */
  private running = false;
  private readonly outdated = { added: 0, changed: 0, gone: 0 };

  private readonly decoder = new WorkerClient<DecodeRequest, GpuTile>(
    () => new Worker(new URL('./decode.worker.ts', import.meta.url), { type: 'module' }),
    async (r) => {
      const { inflateRaw } = await import('./inflate');
      const drop = new Set(r.drop);
      return decodeTile(await openFile(new Uint8Array(r.file), inflateRaw), (id) => !drop.has(id));
    },
  );
  private readonly maker = new WorkerClient<GenerateRequest, GpuTile>(
    () => new Worker(new URL('./generate.worker.ts', import.meta.url), { type: 'module' }),
    async (r) => (await import('./generate')).generateTile(r),
  );

  private readonly aborts = new Map<string, AbortController>();
  private readonly arrivals: Arrival[] = [];
  /** Called whenever something has landed or failed; only while the player waits. */
  private onChange: (() => void) | null = null;
  private stopZones: (() => void) | null = null;
  private stopGlass: (() => void) | null = null;
  private readonly view: View = { x: 0, y: 0, z: 0, dirX: 0, dirZ: 0, vx: 0, vz: 0 };
  private plannedAt = 0;
  private plannedX = Infinity;
  private plannedZ = Infinity;
  /** Rounds of the planner in a row with nothing to do. One is not enough: a model that steps down makes room for the next round. */
  private quiet = 0;
  /** Models near the player whose pictures are still the small ones. */
  private blurry = 0;
  private hours = Number.NaN;
  private release: (() => void) | null = null;
  private statsAt = 0;
  /** Bytes the GPU may still be handed this frame; below zero after a big piece. */
  private credit = 0;
  readonly stats: StreamStats = {
    regions: 0, shown: [0, 0, 0], tiles: 0, models: 0, zones: 0, waiting: 0, downloading: 0, uploading: 0, fading: 0, geometryMB: 0, geometryPeakMB: 0, modelGeometryMB: 0,
    modelTextureMB: 0, zoneMB: 0, facadeTextureMB: 0, downloadedMB: 0, files: 0, dropped: 0, cancelled: 0, failed: 0, made: 0, workMs: 0, worstWorkMs: 0, uploadMB: 0, worstUploadMB: 0,
  };

  constructor(options: StreamOptions) {
    this.options = options;
  }

  // ---------- start ----------

  async init(ctx: GameContext): Promise<void> {
    const app = (this.app = ctx as AppContext);
    const { renderer, scene, camera, manifest } = ctx;
    if (scene.getObjectByName(PLACEHOLDER.buildings)) throw new Error("another system already draws the buildings: put the stream system in the place of 'buildings-placeholder', not next to it");
    this.s = { ...SETTINGS[ctx.quality], ...this.options.settings };
    this.fader = new Fader(this.s.fade);
    this.source =
      this.options.materials ??
      new FacadeMaterials({ quality: ctx.quality, renderer, textures: app.assets.list('textures/facade/').length > 0, basePath: app.assets.url('textures/facade/'), anisotropy: app.settings.anisotropy });
    this.syncTime(ctx);
    this.compiler = new Compiler(renderer, scene, camera);
    const detail = createDetail(ctx.quality, !app.params?.without.includes('surfaces'));
    this.bank = new Bank(this.source, this.fader, renderer, this.compiler, detail);
    const passes = new Passes(renderer);
    this.tiles = new TileLayer(this.bank, this.fader, passes, this.s);
    this.objects = new ObjectLayer(this.fader, renderer, this.compiler, this.s, passes, detail);
    // The app's stats and the QA scripts look things up under these names.
    this.tiles.group.name = PLACEHOLDER.buildings;
    const modelsElsewhere = scene.getObjectByName('models') !== undefined;
    this.objects.group.name = modelsElsewhere ? 'zones' : 'models';
    scene.add(this.tiles.group, this.objects.group);

    // Textures and programs don't depend on the index, so they start at once.
    const textures = (this.source.load?.() ?? Promise.resolve()).catch((e: unknown) => console.warn('[stream] facade textures:', e));
    const programs = this.bank.prepare(['paint', 'glass', 'void']);

    const [index, converted] = await Promise.all([this.loadIndex(), app.assets.has(CONVERTED_INDEX) ? app.assets.json<unknown>(CONVERTED_INDEX).catch(() => null) : null]);
    this.converted = new Converted(converted, app.assets);
    const entries = new Map<string, BuildingEntry[]>();
    for (const e of manifest.buildings) {
      const id = regionIdOf(e.anchor[0], e.anchor[2]);
      (entries.get(id) ?? entries.set(id, []).get(id)!).push(e);
    }
    const lines = new Map(index?.regions.map((r) => [r.id, r] as const));
    for (const id of new Set([...lines.keys(), ...entries.keys()])) {
      const list = entries.get(id) ?? [];
      const line = lines.get(id) ?? null;
      if (line || list.some((e) => !e.model?.path)) this.tiles.addRegion(id, line, list);
    }
    if (this.options.models !== false) {
      if (modelsElsewhere) console.warn("[stream] the 'models' system is running too, so it keeps the hand-made models. Remove it from systems.ts to stream them.");
      else for (const p of placementsFrom(manifest, app.world.props, app.groundAt)) this.objects.addModel(p, (path) => this.converted.gpuBytes(path));
    }
    this.planner = new Planner([...this.tiles.regions, ...this.objects.items], {
      downloads: this.s.downloads,
      lookAhead: this.s.lookAhead,
      ceilings: { [TILE_POOL]: this.s.tileGeometry, [MODEL_POOL]: this.s.modelGeometry + this.s.modelTextures },
    });
    this.stopZones = watchZones((zone, added) => {
      if (added) this.planner.add([this.objects.addZone(zone)]);
      else for (const it of this.objects.items.filter((i) => i.zone === zone)) this.removeObject(it);
    });
    this.stopGlass = watchGlass((id) => {
      this.objects.shade(id);
      this.tiles.shade();
    });
    this.look(ctx, 0);
    window.__stream = this.handle();

    await Promise.all([this.firstPicture(), textures.then(() => this.bank.uploadTextures(FAMILY_ORDER)), programs]);
    if (this.stopped) return;
    // One frame under the loading screen puts all of it on the GPU, shadow programs included. That frame draws what the
    // systems before this one have made as well, so wait for their programs first: drawing would block on them.
    for (const a of this.arrivals) while (a.cargo.nextBytes() > 0) a.cargo.next();
    await this.compiler.ahead(scene).catch((e: unknown) => console.warn('[stream] could not compile ahead of time:', e));
    if (this.stopped) return;
    renderer.render(scene, camera);
    this.land();
    this.switchLevels(true);
    this.running = true;
    this.describe();
    const { added, changed, gone } = this.outdated;
    if (index && added + changed + gone > 0) {
      console.warn(`[stream] the building tiles are out of date: ${added} buildings are new, ${changed} changed, ${gone} are gone. They are drawn right, but made in the browser. Rebuild with "npx tsx tools/assets/build-tiles.ts".`);
    }
    // The walls' pictures at full quality, and the sharper ones where they show once the texture limit pays for them.
    const { source } = this;
    if (source instanceof FacadeMaterials) {
      void Promise.resolve(app.assets.walking).then(() => {
        if (this.stopped) return;
        const refine = (): void => void app.track(source.refine(sharpWalls(app.textures)));
        if (app.textures) this.unlisten = app.textures.on(refine);
        else refine();
      });
    }
    // Not needed for the first picture: the other families, then the programs for crossfades.
    void this.bank.prepare(FAMILY_ORDER).then(() => this.bank.prepareFades(new Set(['paint', 'glass', 'void', ...FAMILY_ORDER] as const)));
  }

  private async loadIndex(): Promise<TileIndex | null> {
    const { assets } = this.app;
    const path = `${TILES}index.json`;
    if (this.options.tiles === false) return null;
    if (!assets.has(path)) {
      if (this.app.manifest.buildings.length > 0) console.warn('[stream] there are no building tiles (run "npx tsx tools/assets/build-tiles.ts"): building everything in the browser, which is slower.');
      return null;
    }
    try {
      assets.plan([path]);
      const index = checkIndex(await assets.json<unknown>(path), FORMAT_VERSION);
      this.count(assets.size(path));
      return index;
    } catch (e) {
      console.warn(`[stream] ${(e as Error).message}. Building everything in the browser.`);
      return null;
    }
  }

  /** Load what the player sees at the start. Resolves when it is all in main memory, or after PATIENCE_MS. */
  private firstPicture(): Promise<void> {
    const { planner, s } = this;
    // Hand-made buildings in view as far as the regions go: until its file is there, one of those is a plain block.
    const within = (it: Item): boolean => it.distance <= s.first[isRegion(it) || (it.pool === MODEL_POOL && it.facing >= 0.75 && (it as ObjectItem).block) ? 1 : 0];
    // Further away, or behind the player, a model starts with its light version if it has one; the full one comes while walking.
    const near = (it: Item): boolean => it.distance <= (it.facing < 0.75 ? s.firstFull / 4 : s.firstFull);
    const light = (it: Item): boolean => it.pool === MODEL_POOL && !near(it) && it.state[1] !== 'absent' && it.failures[1] < 2;
    // And one that starts in full doesn't need its light version yet.
    const spare = (it: Item, level: Fine): boolean => level === 1 && it.pool === MODEL_POOL && it.want === 0 && near(it) && it.state[0] !== 'absent' && it.failures[0] < 2;
    planner.only = (it, level) => within(it) && level >= it.want && !(level === 0 && light(it)) && !spare(it, level);
    return new Promise((resolve) => {
      const done = (): void => {
        clearTimeout(timer);
        this.onChange = null;
        planner.only = null;
        resolve();
      };
      const timer = setTimeout(() => {
        console.warn('[stream] the surroundings are slow to load; starting without them.');
        done();
      }, PATIENCE_MS);
      const step = (): void => {
        if (this.stopped) return done();
        this.plan();
        const landed = (it: Item, l: Fine): boolean => this.arrivals.some((a) => a.item === it && a.level === l);
        const dead = (it: Item, l: Fine): boolean => it.state[l] === 'absent' || it.failures[l] >= 2;
        const open = planner.items.some((it) => {
          if (it.want === 2 || !within(it)) return false;
          if (it.pool === MODEL_POOL && it.want === 0 && near(it) && !dead(it, 0)) return !landed(it, 0);
          if (it.pool === MODEL_POOL) return !landed(it, 1) && !landed(it, 0) && !(dead(it, 1) && dead(it, 0));
          return !landed(it, it.want as Fine) && !dead(it, it.want as Fine);
        });
        if (!open) done();
      };
      this.onChange = step;
      step();
    });
  }

  // ---------- downloads ----------

  private count(bytes: number): void {
    this.stats.downloadedMB += bytes / 1e6;
    this.stats.files++;
  }

  private async download(path: string, signal: AbortSignal, version = '', priority: RequestPriority = 'auto'): Promise<ArrayBuffer> {
    const { assets } = this.app;
    const query = version && `?v=${version}`;
    let bytes: ArrayBuffer;
    if (this.running) {
      // A connection that hangs would keep one of the few download slots for good.
      const late = AbortSignal.timeout(20_000 + assets.size(path) / 50);
      try {
        const res = await fetch(assets.url(path + query), { signal: AbortSignal.any([signal, late]), priority });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        bytes = await res.arrayBuffer();
      } catch (e) {
        if (late.aborted && !signal.aborted) throw new Stalled(path);
        throw e;
      }
    } else {
      // Through the app, so the loading bar moves.
      assets.plan([path]);
      bytes = await assets.buffer(path + query);
    }
    this.count(bytes.byteLength);
    signal.throwIfAborted();
    return bytes;
  }

  /** The hash in the URL keeps a cached old file from meeting a new index. */
  private tileFile(f: Pick<FileInfo, 'file' | 'hash'>, signal: AbortSignal): Promise<ArrayBuffer> {
    return this.download(TILES + f.file, signal, f.hash);
  }

  /** What `load` functions of models and zones download through. */
  private files(signal: AbortSignal): ZoneFiles {
    return {
      signal,
      buffer: (path) => this.download(path, signal),
      json: async <T>(path: string) => JSON.parse(new TextDecoder().decode(await this.download(path, signal))) as T,
      glb: async (path): Promise<Object3D> => {
        const [bytes, { parseGLB }] = await Promise.all([this.download(this.converted.pick(path), signal), import('../app/gltf')]);
        const url = this.app.assets.url(path);
        return parseGLB(bytes, this.app.renderer, url.slice(0, url.lastIndexOf('/') + 1));
      },
    };
  }

  private async load(item: Item, level: Fine, signal: AbortSignal): Promise<Cargo> {
    if (isRegion(item)) return this.loadRegion(item, signal);
    if (isTile(item)) {
      const { source, region } = item;
      let data: GpuTile;
      if ('files' in source) {
        const file = await this.tileFile(source.files[level], signal);
        item.state[level] = 'arriving';
        data = await this.decoder.call({ file, drop: [...(region.diff?.drop ?? [])] });
      } else {
        data = await this.make(source.made.map((m) => ({ ...m, tile: 0 })), level, item.origin);
        signal.throwIfAborted();
        item.state[level] = 'arriving';
      }
      item.size[level] = data.chunks.reduce((n, c) => n + c.vertexCount * 32 + c.index.length * 2, 0);
      await this.bank.prepare(this.tiles.families(data));
      return this.tiles.cargo(item, level, data);
    }
    const object = item as ObjectItem;
    const root = await object.load[level]!(this.files(signal));
    signal.throwIfAborted();
    item.state[level] = 'arriving';
    const made = await this.objects.prepare(object, level, root);
    const path = object.paths[level] && this.converted.sharp(object.paths[level]);
    if (path) {
      made.sharp = { path, bytes: this.app.assets.size(path), state: 'idle', failures: 0 };
      item.size[level] = this.converted.gpuBytes(object.paths[level]!); // the room it needs in the end
    }
    return this.objects.cargo(object, level, made);
  }

  // ---------- sharp pictures ----------

  /** Models that stand with small pictures and are close enough to show better ones, most valuable first. */
  private blurred(): { item: ObjectItem; level: Fine; made: Loaded }[] {
    const out: { item: ObjectItem; level: Fine; made: Loaded }[] = [];
    for (const item of this.objects.items) {
      item.levels.forEach((made, level) => {
        if (!made?.sharp || !made.ready || (level === 1 && (item.distance > this.s.sharpLight || (item.shown === 0 && item.distance < item.near / 2)))) return;
        out.push({ item, level: level as Fine, made });
      });
    }
    const far = ({ item, level }: { item: ObjectItem; level: Fine }): number => (item.distance / item.facing) * (item.shown === level ? 1 : 3);
    return out.sort((a, b) => far(a) - far(b));
  }

  /** Fetch them, a few at a time. */
  private sharpen(): void {
    const list = this.blurred();
    this.blurry = list.length;
    // First of all no building may stand there as a plain block.
    const plain = this.objects.items.some((it) => it.block && it.shown === 2 && it.want < 2 && [0, 1].some((l) => it.state[l] === 'fetching' || (it.state[l] === 'idle' && it.failures[l]! < 2 && it.allowed <= l)));
    if (plain) {
      this.planner.full = 2;
      return;
    }
    let busy = list.reduce((n, { made }) => n + (made.sharp!.state === 'busy' ? 1 : 0), 0);
    for (const b of list) {
      if (busy >= SHARP_AT_ONCE) break;
      if (b.made.sharp!.state === 'busy') continue;
      busy++;
      this.startSharp(b.item, b.level, b.made);
    }
    // What stands in full next to the player gets sharp before models further away get their full version.
    const close = list.filter(({ item, level }) => level === 0 && item.shown === 0).length;
    this.planner.full = close > 0 ? 2 : Infinity;
  }

  private startSharp(item: ObjectItem, level: Fine, made: Loaded): void {
    const job = made.sharp!;
    job.state = 'busy';
    const key = `${keyOf(item, level)}/sharp`;
    const abort = new AbortController();
    this.aborts.set(key, abort);
    const load = async (): Promise<void> => {
      const [file, { parsePicture }] = await Promise.all([this.download(job.path, abort.signal, '', 'low'), import('../app/gltf')]);
      const pictures = await Promise.all(
        [...openSharp(file)].map(async ([image, bytes]) => ({ old: made.textures.filter((t) => t.userData.image === image), fresh: await parsePicture(bytes, this.app.renderer) })),
      );
      if (this.stopped || abort.signal.aborted) return;
      this.arrivals.push({ item, level, cargo: sharpCargo(made, pictures.filter((p) => p.old.length > 0), this.app.renderer), sharp: made });
    };
    load()
      .catch((e: unknown) => {
        if (this.stopped || abort.signal.aborted) return;
        job.state = 'idle';
        if (e instanceof Stalled || ++job.failures < 2) return;
        made.sharp = null;
        console.warn(`[stream] ${item.label}: "${job.path}" would not load (${e instanceof Error ? e.message : String(e)}). Its pictures stay small.`);
      })
      .finally(() => {
        if (this.aborts.get(key) === abort) this.aborts.delete(key);
      });
  }

  private doors: Promise<ReadonlyMap<string, readonly DoorLink[]>> | null = null;
  private walls: Promise<ReadonlyMap<string, string>> | null = null;

  /** Build in the browser what the tile files don't have, with its real doors, its own wall and on its real ground. */
  private async make(list: { entry: BuildingEntry; front: XZ | null; tile: number }[], lod: 0 | 1 | 2, origin: [number, number, number]): Promise<GpuTile> {
    const { assets, groundAt, manifest } = this.app;
    this.doors ??= (async () => {
      if (!assets.has(DOORS)) return new Map();
      const [file, { doorsByBuilding }] = await Promise.all([assets.json<unknown>(DOORS), import('../facade/core/doors')]);
      return doorsByBuilding(file);
    })().catch(() => new Map());
    this.walls ??= import('../facade/core/variety').then(({ wallColors }) => wallColors(manifest.buildings)).catch(() => new Map());
    const [doors, walls] = await Promise.all([this.doors, this.walls]);
    return this.maker.call({ entries: list.map(({ entry, front, tile }) => ({ entry, tile, site: siteOf(entry, front, doors, walls, groundAt) })), lod, origin });
  }

  /** The region's buildings at the far level, and its tiles for the planner. */
  private async loadRegion(region: RegionItem, signal: AbortSignal): Promise<Cargo> {
    const { line } = region;
    let info: RegionInfo | null = null;
    let far: Promise<ArrayBuffer> | null = null;
    if (line) {
      far = this.tileFile(line.far, signal);
      far.catch(() => {}); // reported where it is awaited
      info = checkRegion(JSON.parse(new TextDecoder().decode(await this.tileFile(line.info, signal))), region.id);
    }
    const diff = reconcile(region.entries, info?.tiles ?? []);
    const tiles = this.tiles.open(region, info, diff);
    this.planner.add(tiles);
    // While the player waits, the nearest tiles don't wait for the far file.
    this.onChange?.();

    const parts: Promise<{ tile: GpuTile; items: TileItem[] }>[] = [];
    if (far) parts.push(far.then((file) => this.decoder.call({ file, drop: [...diff.drop] })).then((tile) => ({ tile, items: tiles })));
    const made = tiles.filter((t) => 'made' in t.source);
    if (made.length > 0) {
      const entries = made.flatMap((t, tile) => ('made' in t.source ? t.source.made.map((m) => ({ ...m, tile })) : []));
      parts.push(this.make(entries, 2, regionOrigin(region.id)).then((tile) => ({ tile, items: made })));
    }
    const all = await Promise.all(parts);
    signal.throwIfAborted();
    region.state[1] = 'arriving';
    for (const k of ['added', 'changed', 'gone'] as const) this.outdated[k] += diff[k];
    await this.bank.prepare(['paint', 'glass', 'void']);
    return this.tiles.regionCargo(region, all);
  }

  private start(item: Item, level: Fine): void {
    const key = keyOf(item, level);
    const abort = new AbortController();
    this.aborts.set(key, abort);
    this.load(item, level, abort.signal)
      .then(
        (cargo) => {
          if (this.stopped || abort.signal.aborted) cargo.discard();
          else this.arrivals.push({ item, level, cargo });
        },
        (e: unknown) => {
          // Cancelled by the planner, which has already put the level back to idle.
          if (this.stopped || abort.signal.aborted) return;
          item.state[level] = 'idle';
          if (!(e instanceof Stalled)) item.failures[level]++; // a slow line is no reason to give up on a file
          if (isRegion(item)) this.closeRegion(item);
          if (item.failures[level] < 2) return; // tried once more, when its turn comes again
          this.stats.failed++;
          console.warn(`[stream] ${this.gaveUp(item, level, e instanceof Error ? e.message : String(e))}`);
        },
      )
      .finally(() => {
        if (this.aborts.get(key) === abort) this.aborts.delete(key);
        this.onChange?.();
      });
  }

  private gaveUp(item: Item, level: Fine, why: string): string {
    if (isRegion(item)) {
      if (!item.line) return `region ${item.id} could not be built (${why}). Its buildings are missing.`;
      item.line = null;
      item.failures[level] = 0;
      return `the tile files of region ${item.id} would not load (${why}). Building it in the browser.`;
    }
    if (isTile(item)) return `tile ${item.id}, lod ${level} would not load (${why}). Its buildings stay simpler.`;
    const object = item as ObjectItem;
    const path = object.paths[level];
    return `${object.label}${path ? `: "${path}"` : ''} would not load (${why}). ${this.objects.gaveUp(object, level)}`;
  }

  // ---------- letting go ----------

  private abort(item: Item, level: Fine): void {
    const key = keyOf(item, level);
    for (const k of [key, `${key}/sharp`]) {
      this.aborts.get(k)?.abort();
      this.aborts.delete(k);
    }
  }

  /** Stop and forget everything about these items that is still on its way. */
  private forget(items: readonly Item[]): void {
    const gone = new Set(items);
    for (const it of items) for (const l of [0, 1] as const) this.abort(it, l);
    for (let i = this.arrivals.length - 1; i >= 0; i--) if (gone.has(this.arrivals[i]!.item)) this.arrivals.splice(i, 1);
    this.planner.remove(items);
  }

  private closeRegion(region: RegionItem): void {
    this.forget(region.tiles);
    this.tiles.close(region);
  }

  private removeObject(item: ObjectItem): void {
    this.forget([item]);
    this.objects.remove(item);
  }

  private drop(item: Item, level: Fine): void {
    if (isRegion(item)) this.closeRegion(item);
    else if (isTile(item)) this.tiles.drop(item, level);
    else {
      this.abort(item, level); // its sharp pictures may still be on their way
      for (let i = this.arrivals.length - 1; i >= 0; i--) if (this.arrivals[i]!.sharp && this.arrivals[i]!.item === item && this.arrivals[i]!.level === level) this.arrivals.splice(i, 1);
      this.objects.drop(item as ObjectItem, level);
    }
    this.stats.dropped++;
  }


  // ---------- every frame ----------

  private plan(): void {
    // The far level has to be there, so tiles share what it leaves of the memory, far files still on their way included.
    this.planner.ceilings[TILE_POOL] = this.s.tileGeometry - this.planner.used(REGION_POOL);
    const { fetch: jobs, cancel, drop } = this.planner.update(this.view);
    for (const { item, level } of drop) this.drop(item, level);
    for (const { item, level } of cancel) {
      this.abort(item, level);
      if (isRegion(item)) this.closeRegion(item);
      this.stats.cancelled++;
    }
    for (const { item, level } of jobs) this.start(item, level);
    this.quiet = jobs.length + cancel.length + drop.length > 0 ? 0 : this.quiet + 1;
  }

  /** Where the camera is, where it looks and how fast it moves. */
  private look(ctx: GameContext, dt: number): void {
    const v = this.view;
    const { x, y, z } = ctx.camera.position;
    const e = ctx.camera.matrixWorld.elements;
    const flat = Math.hypot(e[8]!, e[10]!);
    v.dirX = flat > 0.2 ? -e[8]! / flat : 0;
    v.dirZ = flat > 0.2 ? -e[10]! / flat : 0;
    const dx = x - v.x;
    const dz = z - v.z;
    if (dt <= 0 || Math.hypot(dx, dz) > Math.max(20, 150 * dt)) {
      v.vx = v.vz = 0; // a jump, not a movement
    } else {
      const k = 1 - Math.exp(-dt / 0.25);
      v.vx += (dx / dt - v.vx) * k;
      v.vz += (dz / dt - v.vz) * k;
      if (Math.hypot(v.vx, v.vz) < 0.05) v.vx = v.vz = 0;
    }
    v.x = x;
    v.y = y;
    v.z = z;
  }

  update(dt: number, ctx: GameContext): void {
    const t0 = performance.now();
    this.syncTime(ctx);
    this.look(ctx, dt);
    this.fader.update(dt);
    this.land();
    const uploaded = this.unload(t0);

    const moved = Math.hypot(this.view.x - this.plannedX, this.view.z - this.plannedZ);
    if (moved > 20) this.quiet = 0;
    if (moved > 2 || t0 - this.plannedAt > 80) {
      this.plannedAt = t0;
      this.plannedX = this.view.x;
      this.plannedZ = this.view.z;
      this.sharpen();
      this.plan();
    }
    const changing = this.switchLevels(false);

    // Screenshots and window.__ready wait while anything is on its way.
    if (changing > 0 || this.blurry > 0 || this.aborts.size > 0 || this.arrivals.length > 0) this.quiet = 0;
    const busy = this.quiet < 2;
    if (busy && !this.release) void this.app.track(new Promise<void>((resolve) => (this.release = resolve)));
    if (!busy && this.release) {
      this.release();
      this.release = null;
    }

    const { stats } = this;
    stats.uploadMB = uploaded / 1e6;
    stats.worstUploadMB = Math.max(stats.worstUploadMB, stats.uploadMB);
    if (t0 - this.statsAt > 200) {
      this.statsAt = t0;
      this.describe();
    }
    stats.workMs = performance.now() - t0;
    stats.worstWorkMs = Math.max(stats.worstWorkMs, stats.workMs);
  }

  /** What the GPU has completely by now is ready to be shown. */
  private land(): void {
    const { arrivals } = this;
    for (let i = arrivals.length - 1; i >= 0; i--) {
      const { item, level, cargo, sharp } = arrivals[i]!;
      if (!cargo.done()) continue;
      arrivals.splice(i, 1);
      if (sharp) {
        sharp.sharp = null;
        continue;
      }
      item.state[level] = 'ready';
      if (isTile(item)) this.tiles.arrived(item);
      if (isRegion(item)) for (const t of item.tiles) this.tiles.arrived(t);
    }
  }

  /**
   * Hand over what has arrived, most valuable first, within the frame's limits. Returns the bytes. One piece may be
   * larger than a frame's share (a 2048 px picture is 22 MB): then the frames after it pay that back before they get
   * anything themselves, so big pictures never come one right after the other.
   */
  private unload(t0: number): number {
    const { arrivals, s } = this;
    this.credit = Math.min(s.uploadBytes, this.credit + s.uploadBytes);
    if (arrivals.length === 0) return 0;
    arrivals.sort((a, b) => this.planner.value(b.item, b.level) - this.planner.value(a.item, a.level));
    let bytes = 0;
    for (const { cargo } of arrivals) {
      for (;;) {
        const n = cargo.nextBytes();
        if (n === 0) break;
        const fits = n <= this.credit || this.credit >= s.uploadBytes;
        if (!fits || performance.now() - t0 > s.mainThreadMs) return bytes;
        cargo.next();
        this.credit -= n;
        bytes += n;
      }
    }
    return bytes;
  }

  /** Move every item to the best level it has. Returns how many are not there yet. */
  private switchLevels(cut: boolean): number {
    let changing = 0;
    for (const item of this.planner.items) {
      const best = this.planner.best(item);
      if (best === item.shown && !item.fading) continue;
      if (isRegion(item)) {
        item.shown = best;
        continue;
      }
      changing++;
      if (item.fading) continue;
      if (isTile(item)) this.tiles.show(item, best, cut);
      else this.objects.show(item as ObjectItem, best, cut);
    }
    return changing;
  }

  private syncTime(ctx: GameContext): void {
    if (this.options.materials || ctx.time.hours === this.hours) return;
    this.hours = ctx.time.hours;
    this.source.setNight?.(ctx.time.night);
    this.source.setSkyFromTime?.(ctx.time.sunDir, ctx.time.night);
  }

  // ---------- numbers ----------

  private describe(): void {
    const { stats, tiles, objects } = this;
    stats.shown = [0, 0, 0];
    stats.regions = stats.tiles = stats.made = 0;
    let geometry = tiles.farBytes;
    let triangles = tiles.farTriangles;
    let meshes = 0;
    let buildings = 0;
    for (const region of tiles.regions) {
      if (region.state[1] !== 'ready') continue;
      stats.regions++;
      meshes += region.far.length;
      for (const it of region.tiles) {
        stats.tiles++;
        stats.shown[it.shown]++;
        if ('made' in it.source) stats.made += it.source.made.length;
        for (const c of it.levels.flatMap((l) => l ?? [])) {
          geometry += c.bytes;
          triangles += c.triangles;
          meshes += c.meshes.length;
        }
      }
      buildings += region.entries.reduce((n, e) => n + (e.model?.path ? 0 : 1), 0);
    }
    stats.waiting = this.planner.missing().length;
    stats.downloading = this.aborts.size;
    stats.uploading = this.arrivals.length;
    stats.fading = this.fader.active;
    stats.geometryMB = geometry / 1e6;
    stats.geometryPeakMB = Math.max(stats.geometryPeakMB, stats.geometryMB);
    stats.facadeTextureMB = (this.source instanceof FacadeMaterials ? this.source.textureBytes : 0) / 1e6;
    tiles.group.userData = { buildings, triangles: Math.round(triangles), meshes, streamed: true };

    let gpuGeometry = 0;
    let gpuTextures = 0;
    let zoneBytes = 0;
    const m = { wanted: 0, loaded: 0, failed: 0, props: 0, withLod1: 0, fullLoaded: 0, lod1Loaded: 0, meshes: 0, triangles: 0, bytes: 0, zones: 0, streamed: true };
    for (const it of objects.items) {
      for (const [l, made] of it.levels.entries()) {
        if (!made) continue;
        gpuGeometry += made.geometryBytes;
        gpuTextures += made.textureBytes;
        m.meshes += made.parts.length;
        m.triangles += made.triangles;
        if (it.zone) zoneBytes += made.geometryBytes + made.textureBytes;
        else m.bytes += this.app.assets.size(this.converted.pick(it.paths[l]!));
      }
      if (it.zone) {
        m.zones++;
        continue;
      }
      m.wanted++;
      if (it.placement?.entry === null) m.props++;
      if (it.paths[1]) m.withLod1++;
      if (it.state.includes('ready')) m.loaded++;
      else if ([0, 1].every((l) => it.state[l] === 'absent' || it.failures[l]! >= 2)) m.failed++;
      if (it.state[0] === 'ready') m.fullLoaded++;
      if (it.state[1] === 'ready') m.lod1Loaded++;
    }
    stats.models = m.wanted;
    stats.zones = m.zones;
    stats.modelGeometryMB = gpuGeometry / 1e6;
    stats.modelTextureMB = gpuTextures / 1e6;
    stats.zoneMB = zoneBytes / 1e6;
    objects.group.userData = m;
  }

  private handle(): StreamHandle {
    const line = (it: Item): Line => ({ id: it.id, distance: Math.round(it.distance * 10) / 10, want: it.want, shown: it.shown });
    return {
      stats: this.stats,
      settings: this.s,
      resetPeaks: () => {
        this.stats.worstWorkMs = this.stats.worstUploadMB = 0;
        this.stats.geometryPeakMB = this.stats.geometryMB;
      },
      missing: (radius) => this.planner.missing(radius).map(line),
      items: () => this.planner.items.map((it) => ({ ...line(it), pool: it.pool, state: [...it.state] as [string, string] })),
    };
  }

  dispose(): void {
    this.stopped = true;
    this.unlisten?.();
    this.stopZones?.();
    this.stopGlass?.();
    for (const a of this.aborts.values()) a.abort();
    this.aborts.clear();
    this.decoder.dispose();
    this.maker.dispose();
    this.tiles?.dispose();
    this.objects?.dispose();
    this.fader?.dispose();
    this.bank?.dispose();
    this.compiler?.dispose();
    if (!this.options.materials) this.source?.dispose?.();
    this.release?.();
    delete window.__stream;
  }
}

export function createStreamSystem(options: StreamOptions = {}): GameSystem {
  return new StreamSystem(options);
}
