/**
 * The photo layer of the ground: what the city's aerial photos say about our own materials, laid over them as soft
 * tone. Stains, worn paths, dry lawn, plaza patterns; no shadows, cars or trees (pipeline/city_photo/tiles.py).
 *
 *   createPhotoGroundSystem()   the game system. Start it before the ground, then nothing is compiled twice.
 *   photoGround.active          true while the layer is on the ground (Streets hides its own stall lines then)
 *
 * OFF unless the address says `?photo=1` (lead's rule, Dec 25: only on if it clearly helps). At eye height the ground's
 * own stains and joints do more, and from above the outline of a building's shadow still shows on the science lawn.
 * To try it: `python -m pipeline.city_photo tiles`, then open the game with `?photo=1`.
 *
 * Even then it leaves itself out, without a message, on low quality, when the files are not there (they are not in
 * git) and on graphics cards that cannot keep them compressed.
 * Tiny on purpose: the code behind it is downloaded only when the layer runs.
 */
import type { GameContext, GameSystem } from '../../../shared/types';

export interface PhotoGroundState {
  active: boolean;
  /** For the budget checks: bytes on the graphics card, bytes downloaded, sharp tiles in place. */
  gpuBytes: number;
  downloadBytes: number;
  tiles: number;
}

export const photoGround: PhotoGroundState = { active: false, gpuBytes: 0, downloadBytes: 0, tiles: 0 };

const asked = (): boolean => typeof location !== 'undefined' && new URLSearchParams(location.search).get('photo') === '1';

export function createPhotoGroundSystem(area = 'campus', on = asked()): GameSystem {
  let impl: GameSystem | null = null;
  let gone = false;
  return {
    id: 'photo',
    async init(ctx: GameContext) {
      if (!on || ctx.quality === 'low') return;
      const sys = (await import('./system')).createPhotoSystem(area, photoGround);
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
