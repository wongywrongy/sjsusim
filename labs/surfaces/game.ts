/**
 * The whole game with the shared detail layer added:
 *
 *   http://127.0.0.1:45170/labs/surfaces/game.html?pos=178,0&look=60,3&time=15.5&quality=medium
 *
 * Same URL parameters as the game. Extra: surfaces=0 (without the layer, for before and after), strength=0..1.
 * `window.__surfaces` holds the system's numbers and the class table for trying values in the console.
 */
import { startApp } from '../../src/app/start';
import { SPECS, createSurfaces, refreshClasses, surfaceUniforms } from '../../src/surfaces';

const q = new URLSearchParams(location.search);
const strength = Number(q.get('strength') ?? '1');
const surfaces = q.get('surfaces') === '0' ? null : createSurfaces({ strength: Number.isFinite(strength) ? strength : 1 });
(window as unknown as { __surfaces: unknown }).__surfaces = { system: surfaces, specs: SPECS, refresh: refreshClasses, uniforms: surfaceUniforms };

await startApp({ add: surfaces ? [surfaces] : [], view: 'pos=178,0&look=60,3&time=15.5' });
