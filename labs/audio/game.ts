/**
 * The real game with the sound system added, the way src/app/systems.ts would do it. Click and walk; R gets on the bike.
 * `npm run dev`, then http://localhost:5173 and:
 *
 *   /labs/audio/game.html                     drawn ground and bike included
 *   /labs/audio/game.html?with=               only the app shell's stand-ins
 */
import { startApp } from '../../src/app/start';
import { systems as defaults } from '../../src/app/systems';
import type { SystemEntry } from '../../src/app/compose';
import { sound } from '../../src/audio';
import { output } from '../../src/audio/output';
import { ears } from '../../src/audio/system';
import { settings } from '../../src/ui/settings';

const wanted = new Set((new URLSearchParams(location.search).get('with') ?? 'nature,ride').split(',').filter(Boolean));
const systems = [...defaults];
const replace: Record<string, SystemEntry> = {};
if (wanted.has('ride')) {
  const { createRideSystem } = await import('../../src/ride');
  systems.unshift(createRideSystem({ onBell: () => sound.bell() }));
}
if (wanted.has('nature')) {
  const { createNatureSystem } = await import('../../src/nature');
  replace['terrain-placeholder'] = createNatureSystem();
}
const game = await startApp({ systems, replace, add: [() => import('../../src/audio')], view: 'pos=-22,56&look=20,2&time=10' });
Object.assign(window, { __sound: { sound, output, ears, game, settings } });
