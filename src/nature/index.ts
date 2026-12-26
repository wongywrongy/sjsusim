/**
 * Nature and ground: what other tracks may import. See README.md in this folder.
 *
 *   Game systems     createNatureSystem()  = ground, then street furniture, then grass, as one system
 *                    createGroundSystem() / createFurnitureSystem() / createGrassSystem()  one at a time
 *   Lamp posts       lampLights (plain list, filled in place), loadLampLights(ctx)          for the Light track
 *   Drawn ground     currentGround()?.heightAt(x, z), whenGround()                           exact height, surface class
 *   Ground layer     setGroundLayer({ define, uniforms, pars, main } | null)                 the aerial photos tint the ground
 *   Wind             wind, windUniforms, WIND_GLSL, advanceWind                              shared by everything that sways
 *
 * Importing this file is cheap: the builders (polygon clipping, triangulation, shaders, models) are
 * loaded only when a system starts.
 */
import { cornerOn } from '../../shared/corner';
import type { GameSystem } from '../../shared/types';
import type { FurnitureSystemOptions } from './furniture/system';
import type { GrassSystemOptions } from './grass/system';
import type { GroundSystemOptions } from './ground/system';

export { currentGround, whenGround } from './ground/current';
export { setGroundLayer, type GroundLayer } from './ground/layer';
export type { GroundHit, GroundQuery, GroundTri, HeightSource } from './ground/query';
export { SURF, SURF_NAMES, type SurfId, type SurfName } from './ground/surfaces';
export { LAMP_HEAD_HEIGHT, lampLights, loadLampLights, lowLampLights, type LampLight } from './lamps';
export { advanceWind, releaseWind, wind, windUniforms, WIND_GLSL } from './wind';
export type { FurnitureSystemOptions, GrassSystemOptions, GroundSystemOptions };

/** A system whose code is downloaded when it starts. */
function lazy(id: string, load: () => Promise<GameSystem>): GameSystem {
  let impl: GameSystem | null = null;
  let gone = false;
  return {
    id,
    async init(ctx) {
      const sys = await load();
      if (gone) return;
      await sys.init(ctx);
      impl = sys;
    },
    update(dt, ctx) {
      impl?.update?.(dt, ctx);
    },
    dispose() {
      gone = true;
      impl?.dispose?.();
      impl = null;
    },
  };
}

/** Lawns, walks, brick malls, streets with curbs, parking, planting beds, steps. Replaces the stand-in terrain. */
export const createGroundSystem = (options?: GroundSystemOptions): GameSystem => lazy('nature-ground', async () => (await import('./ground/system')).createGroundSystem(options));

/** Benches, tables, lamp posts, bike racks, bins and bollards at the mapped positions. */
export const createFurnitureSystem = (options?: FurnitureSystemOptions): GameSystem => lazy('nature-furniture', async () => (await import('./furniture/system')).createFurnitureSystem(options));

/** Grass blades around the player on lawns. Does nothing on low quality. */
export const createGrassSystem = (options?: GrassSystemOptions): GameSystem => lazy('nature-grass', async () => (await import('./grass/system')).createGrassSystem(options));

export interface NatureOptions {
  ground?: GroundSystemOptions;
  furniture?: FurnitureSystemOptions | false;
  grass?: GrassSystemOptions | false;
}

/**
 * Everything in this track as one entry for src/app/systems.ts. The parts start in order (furniture and
 * grass stand on the ground) and one part failing does not stop the others.
 */
export function createNatureSystem(options: NatureOptions = {}): GameSystem {
  const parts: GameSystem[] = [createGroundSystem(options.ground)];
  // before the ground, which then builds its program with the corner's wear in it (shared/corner.ts)
  if (cornerOn) parts.unshift(lazy('nature-wear', async () => (await import('./wear/system')).createWearSystem()));
  if (options.furniture !== false) parts.push(createFurnitureSystem(options.furniture));
  if (options.grass !== false) parts.push(createGrassSystem(options.grass));
  const running: GameSystem[] = [];
  return {
    id: 'nature',
    async init(ctx) {
      for (const p of parts) {
        try {
          await p.init(ctx);
          running.push(p);
        } catch (e) {
          console.error(`[nature] "${p.id}" failed to start:`, e);
        }
      }
    },
    update(dt, ctx) {
      for (const p of running) p.update?.(dt, ctx);
    },
    dispose() {
      for (const p of parts) p.dispose?.();
      running.length = 0;
    },
  };
}
