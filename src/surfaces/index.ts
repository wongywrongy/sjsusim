/**
 * SURFACES: one shared detail layer on every wall and roof in the game, landmark models and generated buildings alike.
 * Grain and relief close up, blotches, rain streaks, joints, painted-over patches and dirt at the foot from further
 * away; each building keeps its own colour, lettering, lightmap and Light's shading. See README.md.
 *
 *   systems.ts:  createSlot({ id: 'surfaces', name: 'surfaces', background: true, load: async () => (await import('../surfaces')).createSurfaces() })
 *
 * The system loads the texture, then looks through the scene for building materials as they stream in: groups named
 * "model:<id>" (landmarks) and the facade kit's materials ("facade:<family>"). A loader that wants the layer in the
 * first compile of a model calls `enrolModel(root)` itself.
 */
import { LinearFilter, LinearMipmapLinearFilter, type Material, type Mesh, NoColorSpace, type Object3D, RepeatWrapping, type Texture } from 'three';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { cornerOn } from '../../shared/corner';
import type { GameContext, GameSystem } from '../../shared/types';
import type { Exterior } from '../corner/exterior';
import { installSurfaceChunks } from './chunks';
import { gridAngle } from './classes';
import { counts, enrol, enrolModel, shared } from './enrol';
import { PACK } from './pack';
import { type SheetSource, control, fadeSheets, freeSheets, sheetStats, tendSheets } from './sheets';

export { CLASSES, SPECS, type ClassSpec, type SurfaceClass, classOf, gridAngle } from './classes';
export { enrol, enrolModel, refreshClasses, shared as surfaceUniforms, uniformsOf, wallDrops } from './enrol';
export { installSurfaceChunks } from './chunks';
export { PACK } from './pack';

export interface SurfaceOptions {
  /** 0..1, default 1. */
  strength?: number;
  /** Where the textures are; default "textures/surfaces/" under the page's base. */
  basePath?: string;
}

export interface SurfaceStats {
  on: boolean;
  level: string;
  texture: 'none' | 'loading' | 'loaded' | 'failed';
  textureMB: number;
  materials: number;
  skipped: number;
  meshes: number;
  edgeMs: number;
  /** Baked sheets on the graphics card now. */
  sheets: string[];
  sheetMB: number;
}

export interface SurfaceSystem extends GameSystem {
  stats(): SurfaceStats;
}

type Tracking = GameContext & { track?<T>(load: Promise<T>): Promise<T>; assets?: { url(path: string): string }; settings?: { anisotropy: number } };

export function createSurfaces(options: SurfaceOptions = {}): SurfaceSystem {
  let on = false;
  let state: SurfaceStats['texture'] = 'none';
  let textureMB = 0;
  let texture: Texture | null = null;
  let frame = 0;
  let level = 'low';
  let corner: Exterior | null = null;
  let source: SheetSource | null = null;

  const scan = (scene: Object3D, all: boolean): void => {
    for (const top of scene.children) {
      for (const holder of top.children) {
        if (holder.name.startsWith('model:')) enrolModel(holder);
        else if (all && top.name === 'placeholder:buildings') {
          holder.traverse((o) => {
            const mesh = o as Mesh;
            if (!mesh.isMesh) return;
            for (const m of (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as Material[]) if (m.name.startsWith('facade:')) enrol(m);
          });
        }
      }
    }
  };

  return {
    id: 'surfaces',
    init(ctx) {
      level = ctx.quality;
      // The low level has no share of texture memory for this (tools/assets/budgets.json).
      if (ctx.quality === 'low') return;
      on = true;
      shared.high = ctx.quality === 'high';
      const angle = gridAngle(ctx.manifest.buildings.flatMap((b) => (b.footprint ?? []).map((part) => part.outer)));
      shared.sfG.value.set(Math.cos(angle), Math.sin(angle), options.strength ?? 1, ctx.quality === 'high' ? 90 : 60);
      installSurfaceChunks();
      if (cornerOn) void import('../corner/exterior').then((m) => void (on && (corner = m.startExterior(ctx))));

      const app = ctx as Tracking;
      const file = PACK.files[ctx.quality];
      const url = options.basePath ? options.basePath + file : app.assets ? app.assets.url(`textures/surfaces/${file}`) : `${import.meta.env.BASE_URL}textures/surfaces/${file}`;
      source = {
        renderer: ctx.renderer,
        url: (path) => (app.assets ? app.assets.url(path) : `${import.meta.env.BASE_URL}${path}`),
        track: (job) => (app.track ? app.track(job) : job),
      };
      (window as unknown as { __sheets: unknown }).__sheets = control;
      const loader = new KTX2Loader().detectSupport(ctx.renderer);
      state = 'loading';
      const load = loader
        .loadAsync(url)
        .then((t) => {
          t.wrapS = t.wrapT = RepeatWrapping;
          t.minFilter = LinearMipmapLinearFilter;
          t.magFilter = LinearFilter;
          t.colorSpace = NoColorSpace;
          t.anisotropy = Math.min(app.settings?.anisotropy ?? 4, ctx.renderer.capabilities.getMaxAnisotropy());
          t.needsUpdate = true;
          const before = shared.sfMap.value;
          shared.sfMap.value = texture = t;
          before?.dispose();
          const img = t.image as { width: number; height: number; depth?: number };
          textureMB = (img.width * img.height * (img.depth ?? 1) * 4) / 3 / 1e6;
          state = 'loaded';
        })
        .catch((e: unknown) => {
          state = 'failed';
          console.warn('[surfaces] no detail texture, wear only:', e);
        })
        .finally(() => loader.dispose());
      void (app.track ? app.track(load) : load);
    },
    update(dt, ctx) {
      if (!on) return;
      if (source && frame % 10 === 5) tendSheets(ctx.camera.position, source);
      fadeSheets(dt);
      if (corner && frame % 5 === 0) corner.tick();
      scan(ctx.scene, frame++ % 10 === 0);
      const w = window as unknown as { __stats?: Record<string, unknown> };
      if (w.__stats) w.__stats.surfaces = this.stats();
    },
    stats: () => ({ on, level, texture: state, textureMB: Math.round(textureMB * 10) / 10, materials: counts.materials, skipped: counts.skipped, meshes: counts.meshes, edgeMs: Math.round(counts.edgeMs), ...sheetStats() }),
    dispose() {
      texture?.dispose();
      texture = null;
      on = false;
      freeSheets();
      corner?.dispose();
      corner = null;
    },
  };
}
