/**
 * The ground as a game system: loads areas, paths, trees and terrain, builds the meshes, draws them
 * with the ground material and publishes the height query (ground/current.ts).
 *
 * It takes the place of the shell's stand-in ground: an object named "placeholder:terrain" in the
 * scene is removed, so the two never z-fight whatever the order in systems.ts.
 */
import type { HemisphereLight, Mesh, Object3D } from 'three';
import type { AreaFeature, GameContext, GameSystem, PathFeature, TerrainMeta, TreeRecord } from '../../../shared/types';
import { downloadBytes, fetchBuffer, fetchJson, fetchList, hasFile, track } from '../data';
import { decodeTerrainBin, Terrain } from '../terrain';
import { advanceWind, releaseWind, wind } from '../wind';
import { buildGround, type BuildOptions } from './build';
import { setCurrentGround } from './current';
import { ALL_FEATURES, createGroundMaterial, type GroundMaterial } from './material';
import { GroundQuery } from './query';
import { createGroundView, type GroundClip, type GroundView } from './view';

export interface GroundSystemOptions {
  /** Draw only the chunks that touch this circle (the lab). The height query still covers the whole map. */
  clip?: GroundClip | null;
  /** Material feature bits (material.ts FEATURE). Default: all the quality level allows. */
  features?: number;
  /** Use this terrain instead of public/data's (tests of draping and steps). */
  terrain?: Terrain;
  build?: BuildOptions;
  /**
   * Also make the shell's walking height follow the drawn ground (lowered streets, curbs, steps) by
   * replacing `world.groundAt`. Off by default: that function belongs to the app shell.
   */
  ownGroundAt?: boolean;
}

export interface GroundStats {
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
  query(): GroundQuery | null;
}

interface ShellWorld {
  hasData?: boolean;
  heightfield?: { meta: TerrainMeta; heights: Float32Array };
  groundAt?: (x: number, z: number) => number;
}

async function loadTerrain(ctx: GameContext, given: Terrain | undefined): Promise<Terrain> {
  if (given) return given;
  const world = (ctx as { world?: ShellWorld }).world;
  const hf = world?.heightfield;
  if (hf?.meta && hf.heights && hf.heights.length >= hf.meta.width * hf.meta.depth) return new Terrain(hf.meta, hf.heights);
  if (hasFile(ctx, 'data/terrain.json') && hasFile(ctx, 'data/terrain.bin')) {
    try {
      const [meta, bin] = await Promise.all([fetchJson<TerrainMeta>(ctx, 'data/terrain.json'), fetchBuffer(ctx, 'data/terrain.bin')]);
      return new Terrain(meta, decodeTerrainBin(bin, meta));
    } catch (e) {
      console.warn(`[nature] terrain not usable (${(e as Error).message}); the ground is flat`);
    }
  }
  return Terrain.flat(-700, -700, 700, 700, 0, 100);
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

export function createGroundSystem(options: GroundSystemOptions = {}): GroundSystem {
  let view: GroundView | null = null;
  let mat: GroundMaterial | null = null;
  let query: GroundQuery | null = null;
  let stats: GroundStats | null = null;
  let hemi: HemisphereLight | null = null;
  let frame = 0;
  const self: GroundSystem = {
    id: 'nature-ground',

    async init(ctx) {
      const [areas, paths, trees, terrain] = await track(
        ctx,
        Promise.all([
          fetchList<AreaFeature>(ctx, 'data/areas.json', 'nature'),
          fetchList<PathFeature>(ctx, 'data/paths.json', 'nature'),
          fetchList<TreeRecord>(ctx, 'data/trees.json', 'nature'),
          loadTerrain(ctx, options.terrain),
        ]),
      );
      const t0 = performance.now();
      const built = buildGround(
        {
          areas,
          paths,
          footprints: ctx.manifest.buildings.flatMap((b) => b.footprint),
          trees: trees.map((t) => ({ x: t.x, z: t.z, crownRadius: t.crownRadius })),
          bounds: { minX: terrain.meta.minX, minZ: terrain.meta.minZ, maxX: terrain.maxX, maxZ: terrain.maxZ },
        },
        terrain,
        options.build,
      );
      const buildMs = performance.now() - t0;

      query = new GroundQuery(built.mesh, built.terrain);
      setCurrentGround(query);
      if (options.ownGroundAt) {
        const world = (ctx as { world?: ShellWorld }).world;
        const q = query;
        if (world) world.groundAt = (x, z) => q.heightAt(x, z);
      }

      mat = createGroundMaterial(ctx, built.classified.gridAngle, options.features ?? ALL_FEATURES);
      view = createGroundView(built.mesh, mat.material, options.clip ?? null);
      removeStandIn(ctx);
      ctx.scene.add(view.group);

      const material = mat;
      const drawn = view;
      const fill = (): GroundStats => ({
        triangles: built.mesh.triangles,
        vertices: built.mesh.vertices,
        chunks: built.mesh.chunks.length,
        drawnTriangles: drawn.triangles,
        drawnChunks: drawn.chunks,
        geometryBytes: drawn.geometryBytes,
        textureBytes: material.textureBytes(),
        downloadBytes: downloadBytes('textures/nature/ground/'),
        buildMs: Math.round(buildMs),
        timing: { classify: Math.round(built.timing.classify), partition: Math.round(built.timing.partition), mesh: Math.round(built.timing.mesh) },
        flights: built.mesh.flights.length,
        terrain: terrain.meta.source,
        features: material.features,
      });
      stats = fill();
      view.group.userData = stats;
      // Textures stream in behind the first frame; screenshots wait for them.
      void track(
        ctx,
        material.loaded.then(() => {
          stats = fill();
          drawn.group.userData = stats;
        }),
      );
    },

    update(dt, ctx) {
      if (!mat) return;
      advanceWind(dt, self);
      mat.setTime(wind.time);
      // Water mirrors the sky: take its brightness from the sky light, whoever provides it.
      if (frame++ % 30 === 0 && (!hemi || !hemi.parent)) hemi = (ctx.scene.children.find((o) => (o as HemisphereLight).isHemisphereLight) as HemisphereLight | undefined) ?? null;
      if (hemi) {
        const k = hemi.intensity / Math.PI;
        mat.setSky(hemi.color.r * k, hemi.color.g * k, hemi.color.b * k);
      } else {
        const day = 1 - ctx.time.night;
        mat.setSky(0.01 + 0.32 * day, 0.014 + 0.41 * day, 0.03 + 0.57 * day);
      }
    },

    dispose() {
      releaseWind(self);
      if (query) setCurrentGround(null);
      view?.dispose();
      mat?.dispose();
      view = null;
      mat = null;
      query = null;
      stats = null;
      hemi = null;
    },

    stats: () => (stats && mat ? { ...stats, features: mat.features } : stats),
    material: () => mat,
    query: () => query,
  };
  return self;
}
