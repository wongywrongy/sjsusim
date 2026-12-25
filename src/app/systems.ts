/**
 * THE SYSTEM REGISTRY. This list is the one place where tracks plug into the game.
 *
 * The app shell builds the GameContext, then for each entry, in order: `await system.init(ctx)`, and from then on
 * `system.update(dt, ctx)` once per frame before the frame is drawn. See README.md in this folder.
 *
 * To add a track's system: import it and add it to the list (or add a lazy `() => import(...)` so its code is only
 * downloaded when the game starts). To take over from a stand-in: replace that line with yours.
 * To try a system without editing this file, start the game from a lab page: `startApp({ replace, add })` in start.ts.
 */
import { createPlaceholderBuildings } from './buildings';
import type { SystemEntry } from './compose';
import { createPlaceholderLight } from './light';
import { createModelSystem } from './models';
import { createPlaceholderTerrain } from './terrain';

export { type SystemEntry, resolveSystem } from './compose';

export const systems: SystemEntry[] = [
  createPlaceholderLight(), //      stand-in: sun, sky, shadows, haze         -> the Light track replaces this line
  createPlaceholderTerrain(), //    stand-in: ground mesh with a painted map  -> Nature and ground replaces this line
  createPlaceholderBuildings(), //  stand-in: plain extruded footprints       -> the Facade kit replaces this line
  createModelSystem(), //           core: GLBs for manifest entries with model.path, and hero props. Keep.

  // Examples for the next tracks:
  // () => import('../facade/system'),
  // () => import('../nature/system'),
];
