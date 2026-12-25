/**
 * Backdrop lab: the real game plus the backdrop system, so sky, haze, far plane, terrain and buildings are the real
 * ones. Same URL parameters as the game (src/app/README.md), plus:
 *
 *   ?light=real             the light track's sun, sky and haze in place of the stand-in
 *   ?ground=nature          the nature track's streets and lawns in place of the stand-in terrain
 *   ?rim=0                  no trees between the edge of the map data and the edge of the terrain grid
 *   ?backdrop=0             without the backdrop, to see what it hides
 *   ?hide=city,trees        leave parts out: city, trees, ground, hills, lamps
 *   ?peaks=1                poles on the summits listed in backdrop.json
 */
import { startApp } from '../../src/app/start';
import type { SystemEntry } from '../../src/app/compose';
import { systems } from '../../src/app/systems';
import { type BackdropPart, createBackdropSystem } from '../../src/backdrop';
import { createPeakMarkers } from './peaks';

const q = new URLSearchParams(location.search);
const hide = (q.get('hide') ?? '').split(',').filter(Boolean) as BackdropPart[];
const backdrop = createBackdropSystem({ hide, rimTrees: q.get('rim') !== '0' });

const has = (id: string) => systems.some((s) => typeof s !== 'function' && s.id === id);
const replace: Record<string, SystemEntry | null> = {};
if (q.get('light') === 'real' && has('light-placeholder')) replace['light-placeholder'] = async () => ({ default: (await import('../../src/light')).createLight() });
if (q.get('ground') === 'nature' && has('terrain-placeholder')) replace['terrain-placeholder'] = () => import('../../src/nature/system');
if (has('backdrop')) replace['backdrop'] = null; // this lab brings its own
const add = q.get('backdrop') === '0' ? [] : q.get('peaks') === '1' ? [backdrop, createPeakMarkers(backdrop)] : [backdrop];

startApp({ replace, add })
  .then((game) => {
    const report = () => Object.assign(window.__stats, { backdrop: backdrop.stats() });
    window.__shot = async (query) => {
      await game.goto(new URLSearchParams(query).toString());
      report();
    };
    void backdrop.ready.then(report);
  })
  .catch(() => {});

declare global {
  interface Window {
    /** What tools/qa/shots.mjs calls to change the view without a reload. */
    __shot?: (query: Record<string, string>) => Promise<void>;
  }
}
