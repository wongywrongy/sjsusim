/**
 * THE SYSTEM REGISTRY. This list is the one place where tracks plug into the game. It is what the page at / runs, and
 * what `startApp()` runs for a lab page that asks for nothing else.
 *
 * The app shell builds the GameContext, then for each entry, in order: `await system.init(ctx)`; from then on
 * `step(dt, ctx)` at 60 Hz and `update(dt, ctx)` once per frame. See README.md in this folder.
 *
 * Most entries are slots (slots.ts): a track's real system behind a lazy import, with the shell's stand-in taking over
 * when the real one will not start or the URL leaves it out (`?without=light,trees`). A slot keeps the id of its
 * stand-in, because that is the id lab pages replace: `startApp({ replace: { 'light-placeholder': myLight } })`.
 *
 * To add a track's system: add a slot, or a plain lazy `() => import(...)`. A page's own system with the id of a
 * slot takes that slot's place, so a lab that adds its own 'trees' gets one set of trees, not two.
 */
import { createPlaceholderBuildings } from './buildings';
import type { SystemEntry } from './compose';
import { createPlaceholderLight } from './light';
import { createModelSystem } from './models';
import { createSlot, createSpareSlot } from './slots';
import { createPlaceholderTerrain } from './terrain';

export { type SystemEntry, resolveSystem } from './compose';

// The bike (R gets on and off). First, because it places the camera that everything after it looks through.
const ride = createSlot({
  id: 'ride',
  name: 'ride',
  load: async () => (await import('../ride')).createRideSystem({ onBell: () => void import('../audio').then((m) => m.sound.bell()) }),
});

// The light sets up the shadows and the picture that everything after it is drawn into.
const light = createSlot({ id: 'light-placeholder', name: 'light', load: async () => (await import('../light')).createLight(), standIn: () => [createPlaceholderLight()] });

// Ground, street furniture and grass. Stand-in: the terrain mesh with a painted map.
// `ownGroundAt`: walkers and wheels stand on the ground that is drawn (lowered streets, curbs), not 0.14 m above it.
const nature = createSlot({ id: 'terrain-placeholder', name: 'nature', load: async () => (await import('../nature')).createNatureSystem({ ground: { ownGroundAt: true } }), standIn: () => [createPlaceholderTerrain()] });

// Generated buildings with their facades, landmark models and hero props, loaded by distance. Stand-in: plain boxes.
// `early`: it starts alongside the ground instead of after it. Neither needs the other, and it is mostly downloads.
const stream = createSlot({ id: 'buildings-placeholder', name: 'stream', early: true, load: async () => (await import('../stream')).createStreamSystem(), standIn: () => [createPlaceholderBuildings()] });

// Streaming draws the hand-made models too. Whenever it does not run here, the shell's own model system comes back.
const models = createSpareSlot('models', () => (stream.real ? 'stream draws the models' : null), createModelSystem);

// No stand-ins from here on: left out or failed, they are simply not there. `background`: the player can walk before
// these have started. Ground, walls and the buildings close by are enough to begin; the rest joins when it is up.
const trees = createSlot({ id: 'trees', name: 'trees', background: true, load: async () => (await import('../nature/trees')).createTreeSystem() });
// Hedges, shrubs and beds. What of them stops a body is data the world loads itself (src/player/plants.ts).
const plants = createSlot({ id: 'plants', name: 'plants', background: true, load: async () => (await import('../nature/plants')).createPlantSystem() });
const backdrop = createSlot({ id: 'backdrop', name: 'backdrop', background: true, load: async () => (await import('../backdrop')).createBackdropSystem() });

// Sound. Starting it costs nothing: it fetches its engine and its recordings only after the first click, tap or key,
// so the campus comes first (src/audio/README.md). `sound.bell()` from the same module is for the ride's `onBell`.
const audio = createSlot({ id: 'audio', name: 'audio', background: true, load: async () => (await import('../audio')).default });

// Insides of buildings: floors, walls and doors as data near each door, and what you see behind them.
const interiors = createSlot({ id: 'interiors', name: 'interiors', background: true, load: async () => (await import('../interiors')).createInteriorSystem() });

export const systems: SystemEntry[] = [ride, light, nature, stream, models, trees, plants, backdrop, audio, interiors];

/**
 * The shell's stand-ins alone: a plain campus that starts in a second and depends on no other track. For a lab page
 * that wants its own system and nothing else in the way: `startApp({ systems: standIns(), add: [mine] })`.
 * The ids are the same as in `systems`, so `replace` works on either list.
 */
export function standIns(): SystemEntry[] {
  return [createPlaceholderLight(), createPlaceholderTerrain(), createPlaceholderBuildings(), createModelSystem()];
}
