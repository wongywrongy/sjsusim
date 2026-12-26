/**
 * The facade kit's own GameSystem in the game, without the streaming track's tiles:
 *
 *   http://127.0.0.1:45170/labs/facade/game.html?pos=-60,-150&look=120,-4&time=14
 *
 * Same URL parameters as the game. Extra: cell=96, near=150, far=340 (lod distances), tex=0 (no textures),
 * roofs=0 (without the roof colours measured from the city photos).
 * Every building of the manifest is built in the browser by createFacadeSystem(), a few milliseconds per frame,
 * with the game's ground under the walls. `window.__stats.facade` holds its numbers.
 */
import type { GameSystem } from '../../shared/types';
import type { AppContext } from '../../src/app/context';
import { startApp } from '../../src/app/start';
import { createFacadeSystem } from '../../src/facade/system';

const q = new URLSearchParams(location.search);
const num = (key: string, fallback: number): number => {
  const v = Number(q.get(key));
  return q.get(key) !== null && Number.isFinite(v) ? v : fallback;
};
// Roof colours from the city photos: derived data outside public/, so only the dev server has it. roofs=0 leaves them out.
const roofColors: unknown = q.get('roofs') === '0' ? null : await fetch('/data/derived/roof_colors.json').then((r) => (r.ok ? r.json() : null)).catch(() => null);
const facade = createFacadeSystem({ cell: num('cell', 96), lodDistance: [num('near', 150), num('far', 340)], roofColors, ...(q.get('tex') === '0' ? { textures: false } : {}) });

/** The same system; the page waits for its buildings before a screenshot, and publishes its numbers. */
const system: GameSystem = {
  id: facade.id,
  async init(ctx) {
    await facade.init(ctx);
    void (ctx as AppContext).track(facade.ready);
  },
  update(dt, ctx) {
    facade.update?.(dt, ctx);
    if (window.__stats) window.__stats.facade = facade.stats();
  },
  dispose: () => facade.dispose?.(),
};

await startApp({ replace: { 'buildings-placeholder': system }, view: 'pos=-60,-150&look=120,-4&time=14' });
