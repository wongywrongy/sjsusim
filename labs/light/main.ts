/**
 * The real campus with the light system in place of the stand-in. Everything the game's URL understands works here, plus
 * the light's own parameters (src/light/README.md) and:
 *   ?with=nature,backdrop,stream   run these tracks' systems too, as far as they exist
 *   ?probe=1                       test balls and cards in front of the camera: white, gray, chrome, gold, lacquer, stucco, glass
 */
import type { SystemEntry } from '../../src/app/compose';
import { startApp } from '../../src/app/start';
import { createLight } from '../../src/light';
import { createProbes } from './probes';

const q = new URLSearchParams(location.search);
const light = createLight();
const wanted = new Set((q.get('with') ?? '').split(',').filter(Boolean));

// Other tracks change by the hour; one that cannot start is reported and left out.
const replace: Record<string, SystemEntry | null> = { 'light-placeholder': light };
const add: SystemEntry[] = [];
if (wanted.has('nature')) {
  const { createNatureSystem } = await import('../../src/nature');
  replace['terrain-placeholder'] = createNatureSystem();
}
if (wanted.has('backdrop')) {
  const { createBackdropSystem } = await import('../../src/backdrop');
  add.push(createBackdropSystem());
}
if (wanted.has('stream')) {
  const { createStreamSystem } = await import('../../src/stream');
  replace['buildings-placeholder'] = createStreamSystem();
  replace.models = null; // it loads the hand-made models as well
}
if (q.has('probe')) add.push(createProbes());

const game = await startApp({ replace, add, view: 'pos=-43.5,40&look=42,9&time=13' });

Object.assign(window, { __light: light });
const report = () => Object.assign(window.__stats, { light: light.stats() });
report();
/** For tools/qa/shots.mjs: a new view without a page load. */
Object.assign(window, {
  __shot: async (query: Record<string, string>) => {
    await game.goto(new URLSearchParams(query).toString());
    report();
  },
});
