/**
 * The game with the light system of this folder's neighbour, src/light. Everything the game's URL understands works here,
 * plus the light's own parameters (src/light/README.md) and:
 *   ?plain=1   gray boxes: the app shell's stand-ins for ground and buildings instead of the other tracks
 *   ?probe=1   test balls and cards in front of the camera: white, gray, chrome, gold, lacquer, stucco, glass
 *   ?cost=1    adds window.__cost(), which counts what the light draws in this view
 * window.__stats.light holds light.stats(), window.__light the system itself.
 */
import type { SystemEntry } from '../../src/app/compose';
import { startApp } from '../../src/app/start';
import { standIns } from '../../src/app/systems';
import { createLight } from '../../src/light';
import { createCost } from './cost';
import { createProbes } from './probes';

const q = new URLSearchParams(location.search);
const light = createLight();
const cost = q.has('cost') ? createCost(light) : null;
const add: SystemEntry[] = [];
if (q.has('probe')) add.push(createProbes());
if (cost) add.push(cost.system);

await startApp({ ...(q.has('plain') ? { systems: standIns() } : {}), replace: { 'light-placeholder': light }, add, view: 'pos=-43.5,40&look=42,9&time=13' });

Object.assign(window, { __light: light, ...(cost ? { __cost: cost.measure } : {}) });
Object.defineProperty(window.__stats, 'light', { get: () => light.stats(), enumerable: true, configurable: true });
