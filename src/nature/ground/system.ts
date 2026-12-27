/**
 * The ground as a game system: draws it with the ground material and publishes the height query
 * (ground/current.ts).
 *
 * The mesh is built ahead of time (labs/nature/tools/build-ground.ts) and only loaded here: the chunks
 * around the player before init() returns, the others behind it, one per task. When the shipped ground is
 * missing or older than the data, the system warns and builds it here as before, which blocks for seconds.
 *
 * It takes the place of the shell's stand-in ground: an object named "placeholder:terrain" in the
 * scene is removed, so the two never z-fight whatever the order in systems.ts.
 */
import type { HemisphereLight, Mesh, Object3D } from 'three';
import { cornerOn } from '../../../shared/corner';
import type { AreaFeature, GameContext, GameSystem, PathFeature, StructuresFile, TerrainMeta, TreeRecord } from '../../../shared/types';
import { downloadBytes, fetchBuffer, fetchJson, fetchList, fileSize, hasFile, track } from '../data';
import type { Terrain } from '../terrain';
import { WEAR_DIR, WEAR_GROUND, WEAR_LANES, wearOn, type WearGround } from '../wear/files';
import { advanceWind, releaseWind, wind } from '../wind';
import type { BuildOptions } from './build';
import type { StreetOutlines } from './classify';
import { setCurrentGround } from './current';
import { groundWear } from './layer';
import { ALL_FEATURES, createGroundMaterial, type GroundMaterial } from './material';
import type { GroundMesh } from './mesh';
import { GROUND_DIR, GROUND_FORMAT, GROUND_INDEX, packFrame, packGrid, snapChunk, unpackChunk, type GroundIndex, type GroundIndexChunk } from './pack';
import { GroundQuery } from './query';
import { createGroundView, type GroundClip, type GroundView } from './view';

export interface GroundSystemOptions {
  /** Draw only the chunks that touch this circle (the lab). The height query still covers the whole map. */
  clip?: GroundClip | null;
  /** Material feature bits (material.ts FEATURE). Default: all the quality level allows. */
  features?: number;
  /** Use this terrain instead of public/data's (tests of draping and steps). The ground is then built here. */
  terrain?: Terrain;
  /** Build options. Giving any means the ground is built here. */
  build?: BuildOptions;
  /**
   * False: never use the ground that was built ahead of time. 'force': use it even when the data files have
   * changed since (for measuring). The page's `?ground=built` and `?ground=force` say the same when this is not set.
   */
  baked?: boolean | 'force';
  /**
   * Also make the shell's walking height follow the drawn ground (lowered streets, curbs, steps) by
   * replacing `world.groundAt`. Off by default: that function belongs to the app shell.
   */
  ownGroundAt?: boolean;
}

export interface GroundStats {
  /** 'baked': loaded from models/nature/ground/. 'built': made here from the data files. */
  source: 'baked' | 'built';
  /** Milliseconds of the main thread this system used before init() returned: unpacking, bins and meshes, or the whole build. */
  initMs: number;
  /** Chunks and bytes init() waited for, and what has arrived by now. All of them: `complete`. */
  startChunks: number;
  startBytes: number;
  loadedChunks: number;
  loadedBytes: number;
  complete: boolean;
  /** Where the player stood when the start chunks were chosen (x, z). */
  startAt: [number, number];
  /** Whole map. */
  triangles: number;
  vertices: number;
  chunks: number;
  /** What is in the scene (after the clip circle). */
  drawnTriangles: number;
  drawnChunks: number;
  geometryBytes: number;
  textureBytes: number;
  downloadBytes: number;
  buildMs: number;
  timing: { classify: number; partition: number; mesh: number };
  flights: number;
  terrain: string;
  features: number;
}

export interface GroundSystem extends GameSystem {
  stats(): GroundStats | null;
  material(): GroundMaterial | null;
  /** The ground as far as it has arrived. Systems that sweep the whole map wait for whenGround() instead. */
  query(): GroundQuery | null;
}

interface ShellWorld {
  hasData?: boolean;
  heightfield?: { meta: TerrainMeta; heights: Float32Array };
  groundAt?: (x: number, z: number) => number;
}

/** Chunks this near the player are waited for; the rest arrive behind the first frame. Meters. */
const START_REACH = 150;
const BAKE = 'npx tsx labs/nature/tools/build-ground.ts';

function urlChoice(): boolean | 'force' | undefined {
  if (typeof location === 'undefined') return undefined;
  const v = new URLSearchParams(location.search).get('ground');
  return v === 'built' ? false : v === 'force' ? 'force' : undefined;
}

const nextTask = (): Promise<void> => new Promise((resolve) => setTimeout(resolve, 0));

async function inflate(bytes: Uint8Array, size: number): Promise<Uint8Array> {
  if (typeof DecompressionStream === 'function') {
    const stream = new Blob([bytes as BlobPart]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }
  const { inflateSync } = await import('three/addons/libs/fflate.module.js');
  return inflateSync(bytes, { out: new Uint8Array(size) });
}

/** The index of the shipped ground, or null (with a warning) when it can not be trusted. */
async function readIndex(ctx: GameContext, force: boolean): Promise<GroundIndex | null> {
  try {
    if (!hasFile(ctx, GROUND_INDEX)) throw new Error('it has not been built');
    const index = await fetchJson<GroundIndex>(ctx, GROUND_INDEX);
    if (index.format !== GROUND_FORMAT || !Array.isArray(index.chunks) || !index.chunks.length) throw new Error(`format ${index.format} is not ${GROUND_FORMAT}`);
    for (const [path, bytes] of Object.entries(index.inputs ?? {})) {
      const now = fileSize(ctx, path);
      if (now === null || now === bytes) continue;
      if (!force) throw new Error(`${path} changed after it was built`);
      console.warn(`[nature] prebuilt ground used although ${path} changed after it was built (forced)`);
    }
    for (const c of index.chunks) if (!hasFile(ctx, GROUND_DIR + c.file)) throw new Error(`${c.file} is missing`);
    return index;
  } catch (e) {
    console.warn(`[nature] prebuilt ground not used: ${(e as Error).message}. Building it here, which blocks for seconds. Fix: ${BAKE}`);
    return null;
  }
}

/** The index with the corner's own chunks in place of the campus ones (shared/corner.ts), or as it was when the corner is off or its files don't fit. */
async function withCorner(ctx: GameContext, index: GroundIndex): Promise<GroundIndex> {
  if (!cornerOn) return index;
  try {
    if (!hasFile(ctx, WEAR_GROUND)) throw new Error('it has not been built');
    const wear = await fetchJson<WearGround>(ctx, WEAR_GROUND);
    if (wear.source !== index.source) throw new Error('it belongs to another campus ground');
    for (const c of wear.chunks) if (!hasFile(ctx, WEAR_DIR + c.file)) throw new Error(`${c.file} is missing`);
    const chunks = index.chunks.map((c) => {
      const own = wear.chunks.find((w) => w.ix === c.ix && w.iz === c.iz);
      return own ? { ...own, dir: WEAR_DIR } : c;
    });
    const sum = (key: 'triangles' | 'vertices'): number => chunks.reduce((s, c) => s + c[key], 0);
    return { ...index, chunks, triangles: sum('triangles'), vertices: sum('vertices') };
  } catch (e) {
    console.warn(`[nature] the corner's ground is not used: ${(e as Error).message}. Fix: npx tsx labs/nature/tools/build-wear.ts`);
    return index;
  }
}

function removeStandIn(ctx: GameContext): void {
  const old = ctx.scene.getObjectByName('placeholder:terrain');
  if (!old) return;
  old.removeFromParent();
  old.traverse((o: Object3D) => {
    const m = o as Mesh;
    m.geometry?.dispose();
  });
}

const distanceTo = (c: GroundIndexChunk, x: number, z: number): number => Math.hypot(Math.max(c.min[0] - x, 0, x - c.max[0]), Math.max(c.min[2] - z, 0, z - c.max[2]));

export function createGroundSystem(options: GroundSystemOptions = {}): GroundSystem {
  let view: GroundView | null = null;
  let mat: GroundMaterial | null = null;
  let query: GroundQuery | null = null;
  let stats: GroundStats | null = null;
  let hemi: HemisphereLight | null = null;
  let frame = 0;
  let gone = false;
  let published = false;
  let restore: (() => void) | null = null;

  /** Draw and stand on `q`; what both ways of getting a ground share. */
  const adopt = (ctx: GameContext, q: GroundQuery, base: Omit<GroundStats, 'drawnTriangles' | 'drawnChunks' | 'geometryBytes' | 'textureBytes' | 'downloadBytes' | 'features' | 'chunks'>): GroundStats => {
    query = q;
    const material = (mat = createGroundMaterial(ctx, q.gridAngle, options.features ?? ALL_FEATURES));
    const drawn = (view = createGroundView(q.mesh, material.material, options.clip ?? null));
    removeStandIn(ctx);
    ctx.scene.add(drawn.group);
    if (options.ownGroundAt) {
      const world = (ctx as { world?: ShellWorld }).world;
      if (world) {
        const shell = world.groundAt;
        world.groundAt = (x, z) => q.heightAt(x, z);
        restore = () => {
          world.groundAt = shell;
        };
      }
    }
    const live = {
      ...base,
      chunks: 0,
      drawnTriangles: 0,
      drawnChunks: 0,
      geometryBytes: 0,
      textureBytes: 0,
      downloadBytes: 0,
      features: material.features,
    } as GroundStats;
    stats = live;
    drawn.group.userData = live;
    refresh();
    // Textures stream in behind the first frame; screenshots wait for them.
    void track(ctx, material.loaded.then(refresh));
    return live;
  };

  const refresh = (): void => {
    if (!stats || !view || !mat || !query) return;
    stats.chunks = query.mesh.chunks.length;
    stats.drawnTriangles = view.triangles;
    stats.drawnChunks = view.chunks;
    stats.geometryBytes = view.geometryBytes;
    stats.textureBytes = mat.textureBytes();
    stats.downloadBytes = downloadBytes('textures/nature/ground/') + downloadBytes(GROUND_DIR) + (cornerOn ? downloadBytes(WEAR_DIR) : 0);
    stats.features = mat.features;
  };

  const publish = (): void => {
    if (gone || !query) return;
    published = true;
    if (stats) stats.complete = true;
    refresh();
    setCurrentGround(query);
  };

  /** The shipped ground: the chunks around the player now, the others in the background. */
  async function load(ctx: GameContext, index: GroundIndex): Promise<void> {
    const world = (ctx as { world?: ShellWorld }).world;
    const shell = world?.groundAt ?? ((x: number, z: number) => ctx.groundAt(x, z));
    const px = ctx.player.position.x;
    const pz = ctx.player.position.z;
    let first = index.chunks.filter((c) => distanceTo(c, px, pz) <= START_REACH);
    if (!first.length) first = [index.chunks.reduce((a, b) => (distanceTo(a, px, pz) <= distanceTo(b, px, pz) ? a : b))];
    const pending = index.chunks.filter((c) => !first.includes(c));
    const raw = (c: GroundIndexChunk): Promise<Uint8Array> => fetchBuffer(ctx, (c.dir ?? GROUND_DIR) + c.file).then((b) => inflate(new Uint8Array(b), c.raw));
    const firstRaw = await track(ctx, Promise.all(first.map(raw)));
    if (gone) return;

    const t0 = performance.now();
    const mesh: GroundMesh = {
      chunks: [],
      bounds: index.bounds,
      chunkSize: index.chunkSize,
      triangles: index.triangles,
      vertices: index.vertices,
      trianglesBySurf: Uint32Array.from(index.trianglesBySurf),
      flights: index.flights,
      unrestored: index.unrestored,
    };
    // until a chunk is here, the shell's own height answers for it
    const q = new GroundQuery(mesh, { heightAt: shell }, index.gridAngle);
    first.forEach((c, i) => q.addChunk(unpackChunk(firstRaw[i]!, c, packGrid(index, c.ix, c.iz))));
    const live = adopt(ctx, q, {
      source: 'baked',
      initMs: 0,
      startChunks: first.length,
      startBytes: first.reduce((s, c) => s + c.bytes, 0),
      loadedChunks: first.length,
      loadedBytes: first.reduce((s, c) => s + c.bytes, 0),
      complete: false,
      startAt: [Math.round(px * 10) / 10, Math.round(pz * 10) / 10],
      triangles: index.triangles,
      vertices: index.vertices,
      buildMs: 0,
      timing: { classify: 0, partition: 0, mesh: 0 },
      flights: index.flights.length,
      terrain: `baked ${index.source.slice(0, 12)}`,
    });
    // the bins under the player's feet now, so the first step does not pay for them
    q.heightAt(px, pz);
    live.initMs = Math.round((performance.now() - t0) * 10) / 10;

    // The context map (dirt along the beds, shade at wall feet): behind the start, and not at low quality.
    const cx = index.context;
    if (cx && ctx.quality !== 'low' && hasFile(ctx, GROUND_DIR + cx.file)) {
      const context = async (): Promise<void> => {
        try {
          await (ctx as { assets?: { walking?: Promise<void> } }).assets?.walking; // 5 MB nobody has to wait for
          const pixels = await inflate(new Uint8Array(await fetchBuffer(ctx, GROUND_DIR + cx.file)), cx.raw);
          if (gone || !mat) return;
          if (pixels.length !== cx.width * cx.height * 4) throw new Error(`${pixels.length} bytes for ${cx.width} x ${cx.height} pixels`);
          // the lanes people wear into the ground (wear/), in the channel the map leaves free
          const lanes = groundWear.layer && wearOn && hasFile(ctx, WEAR_LANES) ? await inflate(new Uint8Array(await fetchBuffer(ctx, WEAR_LANES)), pixels.length / 4) : null;
          if (gone || !mat) return;
          const known = lanes?.length === pixels.length / 4 ? lanes : null;
          for (let i = 0; i < pixels.length / 4; i++) pixels[i * 4 + 3] = known ? known[i]! : 0;
          mat.setContext(pixels, cx);
          refresh();
        } catch (e) {
          console.warn(`[nature] ground context map not loaded; no dirt along beds, no shade at wall feet: ${(e as Error).message}`);
        }
      };
      void track(ctx, context());
    }

    const rest = async (): Promise<void> => {
      const loads = new Map(pending.map((c) => [c, raw(c)] as const));
      for (const l of loads.values()) l.catch(() => undefined);
      while (pending.length) {
        // nearest to where the player is by now
        const x = ctx.player.position.x;
        const z = ctx.player.position.z;
        let k = 0;
        for (let i = 1; i < pending.length; i++) if (distanceTo(pending[i]!, x, z) < distanceTo(pending[k]!, x, z)) k = i;
        const c = pending.splice(k, 1)[0]!;
        let bytes: Uint8Array;
        try {
          bytes = await loads.get(c)!;
        } catch {
          try {
            bytes = await raw(c);
          } catch (e) {
            console.error(`[nature] ground chunk ${c.file} did not load (${(e as Error).message}); that part of the map has no ground`);
            continue;
          }
        }
        await nextTask();
        if (gone) return;
        const chunk = unpackChunk(bytes, c, packGrid(index, c.ix, c.iz));
        q.addChunk(chunk);
        view?.add(chunk);
        q.prepare(c.ix, c.iz);
        live.loadedChunks++;
        live.loadedBytes += c.bytes;
      }
      for (const c of first) {
        await nextTask();
        if (gone) return;
        q.prepare(c.ix, c.iz);
      }
      publish();
    };
    void track(ctx, rest());
  }

  /** No usable shipped ground: make it from the data files, as the bake does. */
  async function build(ctx: GameContext): Promise<void> {
    const [{ buildGround }, { groundPlan }, { decodeTerrainBin, Terrain: TerrainClass }] = await Promise.all([import('./build'), import('./input'), import('../terrain')]);
    const loadTerrain = async (): Promise<Terrain> => {
      if (options.terrain) return options.terrain;
      const hf = (ctx as { world?: ShellWorld }).world?.heightfield;
      if (hf?.meta && hf.heights && hf.heights.length >= hf.meta.width * hf.meta.depth) return new TerrainClass(hf.meta, hf.heights);
      if (hasFile(ctx, 'data/terrain.json') && hasFile(ctx, 'data/terrain.bin')) {
        try {
          const [meta, bin] = await Promise.all([fetchJson<TerrainMeta>(ctx, 'data/terrain.json'), fetchBuffer(ctx, 'data/terrain.bin')]);
          return new TerrainClass(meta, decodeTerrainBin(bin, meta));
        } catch (e) {
          console.warn(`[nature] terrain not usable (${(e as Error).message}); the ground is flat`);
        }
      }
      return TerrainClass.flat(-700, -700, 700, 700, 0, 100);
    };
    const structuresFile = async (): Promise<StructuresFile | null> => {
      if (options.terrain || !hasFile(ctx, 'data/structures.json')) return null;
      try {
        return await fetchJson<StructuresFile>(ctx, 'data/structures.json');
      } catch {
        return null;
      }
    };
    const [areas, paths, trees, terrain, structures, props] = await track(
      ctx,
      Promise.all([
        fetchList<AreaFeature>(ctx, 'data/areas.json', 'nature'),
        fetchList<PathFeature>(ctx, 'data/paths.json', 'nature'),
        fetchList<TreeRecord>(ctx, 'data/trees.json', 'nature'),
        loadTerrain(),
        structuresFile(),
        fetchList<{ id: string; x: number; z: number }>(ctx, 'data/props.json', 'nature'),
      ]),
    );
    let streets: StreetOutlines | null = null;
    try {
      const { loadStreetSurface } = await import('../../streets/surface');
      streets = await track(ctx, loadStreetSurface(ctx, paths));
    } catch (e) {
      console.warn(`[nature] street outlines not used (${(e as Error).message}); streets keep the widths in paths.json`);
    }
    if (gone) return;

    const t0 = performance.now();
    const plan = groundPlan(
      {
        areas,
        paths,
        footprints: ctx.manifest.buildings.flatMap((b) => b.footprint),
        trees,
        bounds: { minX: terrain.meta.minX, minZ: terrain.meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
        streets,
        patches: structures?.terrain ?? [],
        props,
      },
      options.build,
    );
    const built = buildGround(plan.input, terrain, plan.options);
    // on the same grid as a shipped ground, so both stand in the same place to the millimeter
    const grid = packFrame(built.mesh);
    for (const c of built.mesh.chunks) snapChunk(c, packGrid(grid, c.ix, c.iz));
    const buildMs = performance.now() - t0;
    const q = new GroundQuery(built.mesh, built.terrain, built.classified.gridAngle);
    const live = adopt(ctx, q, {
      source: 'built',
      initMs: 0,
      startChunks: built.mesh.chunks.length,
      startBytes: 0,
      loadedChunks: built.mesh.chunks.length,
      loadedBytes: 0,
      complete: false,
      startAt: [Math.round(ctx.player.position.x * 10) / 10, Math.round(ctx.player.position.z * 10) / 10],
      triangles: built.mesh.triangles,
      vertices: built.mesh.vertices,
      buildMs: Math.round(buildMs),
      timing: { classify: Math.round(built.timing.classify), partition: Math.round(built.timing.partition), mesh: Math.round(built.timing.mesh) },
      flights: built.mesh.flights.length,
      terrain: terrain.meta.source,
    });
    live.initMs = Math.round(performance.now() - t0);
    publish();
  }

  const self: GroundSystem = {
    id: 'nature-ground',

    async init(ctx) {
      gone = false;
      const baked = options.baked ?? urlChoice();
      const index = baked === false || options.terrain || options.build ? null : await track(ctx, readIndex(ctx, baked === 'force'));
      if (gone) return;
      if (index) {
        try {
          await load(ctx, await track(ctx, withCorner(ctx, index)));
          return;
        } catch (e) {
          // nothing is drawn yet at this point: the start chunks are read before anything is put in the scene
          console.warn(`[nature] prebuilt ground could not be read (${(e as Error).message}). Building it here, which blocks for seconds. Fix: ${BAKE}`);
        }
        if (gone) return;
      }
      await build(ctx);
    },

    update(dt, ctx) {
      if (!mat) return;
      advanceWind(dt, self);
      mat.setTime(wind.time);
      // Water mirrors the sky: take its brightness from the sky light, whoever provides it.
      if (frame++ % 30 === 0) {
        if (!hemi || !hemi.parent) hemi = (ctx.scene.children.find((o) => (o as HemisphereLight).isHemisphereLight) as HemisphereLight | undefined) ?? null;
        refresh();
      }
      if (hemi) {
        const k = hemi.intensity / Math.PI;
        mat.setSky(hemi.color.r * k, hemi.color.g * k, hemi.color.b * k);
      } else {
        const day = 1 - ctx.time.night;
        mat.setSky(0.01 + 0.32 * day, 0.014 + 0.41 * day, 0.03 + 0.57 * day);
      }
    },

    dispose() {
      gone = true;
      releaseWind(self);
      if (published) setCurrentGround(null);
      published = false;
      restore?.();
      restore = null;
      view?.dispose();
      mat?.dispose();
      view = null;
      mat = null;
      query = null;
      stats = null;
      hemi = null;
    },

    stats: () => stats,
    material: () => mat,
    query: () => query,
  };
  return self;
}
