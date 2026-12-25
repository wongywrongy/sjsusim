# Streaming

Generated buildings, hand-made models and interiors, loaded by distance and freed behind the player.

## Plug it in

It is a `GameSystem` that takes the place of two others, `buildings-placeholder` and `models`. The game runs it already
(`src/app/systems.ts`). It comes after the light, which sets up the shadows. A page with its own options:

```ts
import { createStreamSystem } from '../../src/stream';
await startApp({ replace: { 'buildings-placeholder': createStreamSystem({ tiles: false }), models: null } });
```

It throws if the placeholder buildings are still in the scene. If the old `models` system is still running, it leaves
the models to it and says so. It keeps the names other code looks up: the groups `placeholder:buildings` and `models`.

| Option | Default | |
|---|---|---|
| `materials` | its own `FacadeMaterials` | pass one to share it; then you call `setNight` and `setSkyFromTime` |
| `settings` | `SETTINGS[quality]` | distances, downloads, milliseconds, memory (`settings.ts`) |
| `models` | `true` | `false`: another system draws GLBs and props |
| `tiles` | `true` | `false`: build every building in the browser, to see a facade change without a rebuild |

## The tiles

`public/data/tiles/` is generated from the manifest and the facade kit. Never edit it by hand.

| Command | |
|---|---|
| `npx tsx tools/assets/build-tiles.ts` | builds what changed and removes stale files. `npm run data` ends with it; run it yourself after a change in `src/facade/core/` |
| `... --check` | exits 1 if the tiles don't match the manifest and the kit; changes nothing |
| `... --twice` | builds everything twice in memory and compares every hash |

Stale tiles never show a wrong campus: the game compares each building with the live manifest, hides what changed and
builds those in a worker. That costs time on the player's machine, so a release should not ship them.

The world has no edges. Tiles are 96 m cells of an endless grid, grouped in regions of 8 x 8. A building far away makes
new files and one more line in `index.json`; no existing file changes. Regions beyond reach are not in memory.

## Interiors and other zones

```ts
import { addZone } from '../stream/zones';

const remove = addZone({
  id: 'interior:w25774628:floor1',
  box: [-20, 0, -15, 20, 5, 15],              // world meters
  distance: (x, y, z) => metersToNearestDoor, // optional; 0 anywhere inside
  within: 40, keep: 70,                       // load inside the first, free beyond the second
  bytes: 8e6,                                 // a guess; the real size replaces it
  load: (files) => files.glb('models/interiors/tower_hall_f1.glb'),
  onShow: (root) => {}, onFree: () => {},
});
```

- Same downloads, per-frame limits and memory ceiling as the landmarks.
- When the player leaves, every geometry, material and texture under the loaded object is disposed. Mark what you share
  with something else: `userData.shared = true` on that geometry, material or texture. Drop your own references in `onFree`.
- No lights inside a zone: adding one makes three.js recompile every material in view.
- Floors, walls and doors are data that must answer without the zone.

**Sun through the windows.** Glass casts a shadow like everything else, because most buildings are hollow: a low sun would
shine in at the front and out at the back. Say so when a building's rooms can be seen, and again when they go:

```ts
import { setGlassCasts } from '../stream/shadow';
setGlassCasts('w25774831', false); // the sun comes in
setGlassCasts('w25774831', true);  // back to normal
```

It works for landmark GLBs and generated buildings, loaded or not. In a GLB, glass is a mesh whose material is
transparent, has transmission, or has "glass" in its name, or whose own name contains "glass". While the sun comes in,
the rest of the building casts from both sides, so none of it comes through the roof.

## How it decides

Every item has a level for its distance: full, light, or what is there anyway (the region's far file; a plain block for
a model; nothing for an interior). A level is worth `detail it adds / distance`, half of that behind the player, with
the distance taken along the way the player is moving. The most valuable missing level loads first. When memory is
full, the least valuable one goes, and never one that is on screen.

A building can't be missing: the far level of the surroundings is loaded before the player can walk, and an item
only stops showing it once something better is on the GPU.

## Look inside

`window.__stream`: `.stats` (memory, downloads, milliseconds), `.missing(60)` (items within 60 m that are behind),
`.items()`. Don't hide the two groups for long: a mesh reaches the GPU by being drawn once, so while its group is
hidden nothing new arrives and `window.__view` keeps waiting. The lab is http://127.0.0.1:5170/labs/perf/, the scripted
run `node labs/perf/run.mjs` (on the AMD chip, not in the GPU queue).

| File | |
|---|---|
| `index.ts` | the system: start, downloads, per-frame work |
| `planner.ts` | what to load, drop and show. Pure, tested on a simulated run |
| `tiles.ts`, `mesh.ts`, `bank.ts`, `fade.ts`, `cargo.ts` | buildings on the GPU: one draw per region for the far level, shared materials, crossfades, paced uploads |
| `objects.ts`, `zones.ts`, `shadow.ts` | GLBs, zones, and whose glass lets the sun in |
| `tileset.ts`, `pack.ts`, `format.ts`, `tile-index.ts`, `reconcile.ts` | the files: building, packing, reading, comparing with the manifest |
| `*.worker.ts`, `generate.ts` | decoding, and buildings made in the browser |
