/**
 * The game with the light system of this folder's neighbour, src/light. Everything the game's URL understands works here,
 * plus the light's own parameters (src/light/README.md) and:
 *   ?plain=1   gray boxes: the app shell's stand-ins for ground and buildings instead of the other tracks
 *   ?probe=1   test balls and cards in front of the camera: white, gray, chrome, gold, lacquer, stucco, glass
 *   ?cost=1    count what the light draws, into window.__stats.light.cost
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

const game = await startApp({ ...(q.has('plain') ? { systems: standIns() } : {}), replace: { 'light-placeholder': light }, add, view: 'pos=-43.5,40&look=42,9&time=13' });

Object.assign(window, { __light: light });
const report = async () => {
  window.__stats.light = light.stats();
  if (cost) window.__stats.light = { ...light.stats(), cost: await cost.measure() };
};
await report();
/** For tools/qa/shots.mjs: a new view without a page load. */
Object.assign(window, {
  __shot: async (query: Record<string, string>) => {
    await game.goto(new URLSearchParams(query).toString());
    await report();
  },
});
