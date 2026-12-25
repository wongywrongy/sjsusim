/**
 * Streets: what is painted on them, stands beside them and closes them off. Everything follows public/data/nav/.
 *
 *   createStreetsSystem()     the game system
 *   loadStreetSurface(ctx)    ./surface: the outline of the asphalt, for the ground system
 *
 * Importing this file is cheap; the parts load when the system starts.
 */
import type { GameSystem } from '../../shared/types';
import { track } from './data';
import type { Flat } from './flat';

export type { CurbRamp, StreetSurface } from './surface';

export function createStreetsSystem(): GameSystem {
  let flat: Flat | null = null;
  let gone = false;
  return {
    id: 'streets',
    init(ctx) {
      // The player does not wait for paint: it appears a moment later. Screenshots do wait.
      void track(
        ctx,
        (async () => {
          const f = await (await import('./flat')).createFlat(ctx);
          if (!f) return;
          if (gone) return f.dispose();
          flat = f;
          f.update(ctx.camera.position);
          f.group.userData = f.stats;
          ctx.scene.add(f.group);
        })().catch((e) => console.error('[streets] markings failed:', e)),
      );
    },
    update(_dt, ctx) {
      flat?.update(ctx.camera.position);
    },
    dispose() {
      gone = true;
      flat?.dispose();
      flat = null;
    },
  };
}
