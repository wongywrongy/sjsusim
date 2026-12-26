# App shell

## Plugging in a system (the registry, in ten lines)

1. `src/app/systems.ts` holds one list, `systems`. It is the only place where tracks join the game, and it is what the page at `/` runs.
2. An entry is a `GameSystem` from `shared/types.ts` (`{ id, init, step?, update?, dispose? }`), a lazy `() => import('../audio')` whose module has a default export or an export named `system`, or a slot (below).
3. At start the shell builds the `GameContext`, then runs `await init(ctx)` on each entry, in list order. The player can walk when all have finished.
4. Sixty times a second of game time: the player takes one step, then `step(dt, ctx)` runs on each entry in list order (`dt` is 1/60 s). Whatever moves or decides belongs there.
5. Every frame, after its steps (none, one or several) and in list order: `update(dt, ctx)` with the frame's `dt` in seconds. It only draws. Then the frame is rendered.
6. Add your things to `ctx.scene`. Read `ctx.player`, `ctx.time`, `ctx.groundAt(x, z)`, `ctx.query` (floor and walls for a body of any size), `ctx.manifest`, `ctx.quality`.
7. A system that throws in `init` is skipped; one that throws in `step` or `update` gets neither from then on. Both show as console errors and the game keeps running.
8. A slot (`createSlot`, `slots.ts`) is a track's real system behind a lazy import, with the shell's stand-in taking over when it fails or is left out. Its id is the stand-in's: `light-placeholder`, `terrain-placeholder`, `buildings-placeholder`, `models`; then `trees`, `backdrop`, `audio`.
9. Extras live on `AppContext` (`context.ts`): `track(promise)` for a load that `window.__ready` and the screenshot tools should wait for, `world` (`collision`, `bounds`, `spawn`), `clock`, `setTime(hours)`, `assets`, `settings`, `params`.
10. You can't edit this folder. Run your system from a lab page first (next section); when it works, ask the lead to add the line.

## What runs at `/`: slots and stand-ins

| Slot id (for `replace`) | Name (for `?without=`) | Real system | Left out or failed |
|---|---|---|---|
| `ride` | `ride` | `src/ride`: the bike (R) | nothing |
| `people` | `people` | `src/people`: the player's body, V view, people on campus. Background | nothing |
| `game` | `game` | `src/game`: Dusk Run. Background | nothing |
| `light-placeholder` | `light` | `src/light` | stand-in sun, sky, shadows, haze |
| `photo` | `photo` | `src/nature/photo`: tone from the city's aerial photos in the ground's shader | nothing |
| `terrain-placeholder` | `nature` | `src/nature`: ground, street furniture, grass | stand-in ground with a painted map |
| `buildings-placeholder` | `stream` | `src/stream`: buildings with facades, landmark models, props | plain extrusions |
| `models` | | nothing while streaming runs, because it draws the models | the shell's own model system |
| `streets` | `streets` | `src/streets`: markings, curbs, signals, signs. Background | nothing |
| `trees` | `trees` | `src/nature/trees`. Background | nothing |
| `plants` | `plants` | `src/nature/plants`: hedges, shrubs, beds. Background | nothing |
| `backdrop` | `backdrop` | `src/backdrop`. Background | nothing |
| `audio` | `audio` | `src/audio` (fetches nothing before the first click or key). Background | nothing |
| `interiors` | `interiors` | `src/interiors`: insides of buildings near their doors. Background | nothing |

The table is in list order, which is the order of `step()` and `update()` in every frame.

- The code of a real system is a chunk of its own, fetched while the campus data loads, and only for the slots a page keeps.
- A real system that fails to import or throws in `init` is cleaned up (`dispose`), reported as a console error, and its stand-in runs. `window.__stats.slots` says what each slot ended up running and why: `"light"`, `"stand-in (?without=light)"`, `"stand-in (light failed: ...)"`, `"nothing (stream draws the models)"`.
- `?without=light,trees` leaves real systems out by name. `?flat=1`, or a `public/data` with nothing in it, leaves all of them out: the stand-ins draw the empty plane.
- One exception to "one after the other": streaming starts while the ground is still starting (`early: true` on its slot), because neither needs the other. Everything after them waits for both. A page's own system in either place starts in turn, as before.
- `background: true` on a slot: the player can walk before it has started. Walking waits for `ride`, `light`, `photo`, `nature`, `stream` and `models` only; the rest starts after that and joins the frame at its own place in the list.
- A slot without a stand-in that fails is left out with one console error; everything else goes on.
- To add a track: `createSlot({ id, name, load: async () => (await import('../x')).createX(), standIn?: () => [...] })` and put it in the list.

## Starting the game from a lab page

`startApp` runs the whole game with your systems swapped in or added. Nothing in `src/app/` changes.

```ts
// labs/<track>/main.ts
import { startApp } from '../../src/app/start';
import { lightSystem } from '../../src/light/system';

const game = await startApp({
  replace: { 'light-placeholder': lightSystem }, // takes that system's place in the order; `null` drops a system
  add: [debugPanel, () => import('./extra')],    // run after all the others
  view: 'pos=-22,56&look=20,2&time=18',          // where to start, unless the URL says otherwise
});
```

```html
<!-- labs/<track>/index.html: this is all the page needs. Open it at http://127.0.0.1:45170/labs/<track>/ -->
<head><meta charset="utf-8" /><script>window.__ready = false;</script></head>
<body><script type="module" src="./main.ts"></script></body>
```

- The canvas, loading screen, start button and credits are added to a page that doesn't have them.
- `replace` and `add` take what the list takes: a system, or a lazy import. An id in `replace` that matches nothing is a console warning, and that system runs last.
- **The default list is the real game** (table above), so a lab page gets every finished track around its own system. The ids to `replace` are the ones lab pages always used, and they land in the same place.
- A system of yours that has the id of a default slot (`trees`, `backdrop`, `audio`, ...) takes that slot's place wherever you put it: one set of trees, not two.
- When `buildings-placeholder` is yours, the `models` slot draws the hand-made models again. Pass `models: null` in `replace` if you draw them yourself.
- `systems: [...]` starts from your own list instead of the default one, for a page that wants only part of the game. `standIns()` from `systems.ts` is the plain campus that starts in a second and needs no other track: `startApp({ systems: standIns(), add: [mine] })`.
- `startApp` resolves to the game handle (the same object as `window.__game`) when every `init` has run. Ids of what is running: `game.systems`.
- The URL parameters below work on a lab page too, and win over `view` field by field.
- `window.__ready` and `window.__stats` are already declared for the whole repo (`Record<string, unknown>` for the stats). Assign to them; don't declare them again with another type.

## Steps and frames

```
one frame:  input, once
            for each 60 Hz step the frame pays for:  player  ->  a.step  ->  b.step  ...
            camera and ctx.player placed between the last two steps
            a.update  ->  b.update  ...  ->  render
```

- `step()` is the simulation: fixed length, same order every time. Don't read the camera, the wall clock or `Math.random()` in it; count with `clock.tick` and seed what must vary. Keep what it changes as plain data with an id, apart from the object that draws it.
- `update()` draws that data. `(ctx as AppContext).clock.alpha` is how far the frame is past the last step, 0 to 1: draw a moving thing at `previous + (current - previous) * alpha`, as the shell does for the camera.
- `ctx.player` is the player's feet. In `step()` it is exactly where the simulation has them; in `update()` it is the smoothed position this frame is drawn from.
- A frame runs at most eight steps. After a long stall the rest is dropped, so the game falls behind the wall clock; it never tries to catch up.
- There is one clock (`src/player/controller.ts` keeps it) however many things step on it. The order is `src/app/loop.ts`, and `loop.test.ts` runs that same code.

## Floors and walls for any body: `ctx.query`

```ts
import type { Mover } from '../../shared/types';

const q = ctx.query!;                                  // always there in the game
const cart: Mover = { x, y, z, radius: 1.2, height: 2.5, stepUp: 0.15 };   // y is the feet
const to = q.move(cart, vx * dt, vz * dt);            // slides along walls; `cart` itself is not changed
cart.x = to.x; cart.z = to.z; cart.y = q.floorAt(cart);
if (to.hit) turnAround();                              // touched a wall, or the edge of the world
q.isFree(cart);                                        // may a body this size stand here?
```

- A body that is free and only moves through `move()` stays free, whatever its radius. `playerMover(at)` in `src/player/query.ts` is a body the player's size, and it gets the numbers the player's own step gets, digit for digit.
- A long move is added up in short pieces, so it ends within a hair of where it was sent (about 1e-13 m), not on the exact number. The answer is always inside `world.bounds`.
- Away from buildings with floors, walls stand from the ground to the sky and the only floor is the ground, so the radius decides. Near terraces, outside stairs and loaded insides (`public/data/structures.json`, `src/interiors`), `y`, `height` and `stepUp` count: walls and blocks have a bottom and a top, and the floor is the highest one the body can step on. Steep ground stops nobody.
- Tree trunks, hedges and big shrubs are in `world.collision` too (`src/player/plants.ts`, from `trees.json` and the optional `plants_solid.json`). One is left out or made thinner where it would close a walkway or a gap to less than 1.2 m; `window.__stats.world.plants` counts them.
- A stair with risers taller than the body's `stepUp` can't be climbed, but a body on it walks along it and down. A body that is not free where it stands (the world changed around it) is put on the nearest spot it can stand on at its next move, so `move()` can then return a point farther away than asked.
- It asks `world.collision`, `world.groundAt` and `world.bounds` on every call, so a wall added later (`world.collision.addWall(a, b)`) counts from the next question on. It needs no model and no renderer.
- Nothing in it knows about the player. The player's own step is `stepPlayer(state, command, world)` in `src/player/sim.ts`: plain data, so a second player or a server runs the same code.

## Size, start and time of day come from one place each

- **Size:** `world.bounds`, taken from `terrain.json`. Without terrain it is the ground under every building and prop in the data plus 100 m. Teleports, landings and `ctx.query` all end inside it.
- **Start:** `world.spawn` (`{ x, z, yawDeg, pitchDeg }`). It is `"spawn"` at the top of `manifest.json` when the data names one, else the Tower Lawn start if that lies in this world, else the middle of the world.
- **Time of day:** `(ctx as AppContext).setTime(hours)`, the same function as `window.__game.setTime`. `ctx.time` (`hours`, `night`, `sunDir`) is right when it returns. Writing `ctx.time.hours` yourself still works, but `night` and `sunDir` only follow at the next step or frame.

## URL parameters (stable)

| Parameter | Meaning |
|---|---|
| `?pos=x,z` | Stand on the ground at (x, z). |
| `?pos=x,y,z` | Camera position. More than 0.5 m above standing eye height means free flight, exactly there. |
| `?look=yaw,pitch` | Degrees. Yaw is a compass bearing: 0 north (-Z), 90 east (+X). Pitch 0 is level, -90 straight down. |
| `?time=13.5` | Local solar time in hours. Default 13.5. Change it later with `setTime(hours)` (above). |
| `?quality=low\|medium\|high` | Default: medium, or low on a touch device. Fixed for the life of the page. |
| `?without=light,trees` | Leave real systems out, by slot name: `ride`, `people`, `game`, `light`, `photo`, `nature`, `stream`, `streets`, `trees`, `plants`, `backdrop`, `audio`, `interiors`. The stand-in runs instead, where there is one. A name that fits nothing is a console warning. |
| `?fly=1` `?flat=1` `?debug=1` `?ui=0\|1` | Free flight; ignore `public/data` (stand-ins on an empty plane); readout plus keys F (fly), P (print the view URL), [ ] (time); hide or force the start overlay. |

Under automation (the screenshot tools) the start overlay is off, so pictures show the world.

## Script handles (stable)

- `window.__ready`: `false`, then `true` once frames have been drawn with every tracked load finished.
- `window.__stats`: last frame's `calls`, `triangles`, `geometries`, `textures`, `programs`, size and quality, plus `systems` (init time in ms, or the failure), `slots` (what each slot runs), `start` (`dataMs`, `walkableMs`: milliseconds from opening the page until the data was in and until the player could press start) and `world` (bounds, spawn, terrain, buildings, props, models). Calls and triangles count the whole frame: every pass of the picture and anything a system draws in `update()`.
- `window.__game`:
  - `ctx` (the `AppContext`), `controller` (`.state` is the player; `.teleport(x, z)`, `.flyTo(x, y, z)`), `systems`
  - `teleport(x, z)`, `look(yawDeg, pitchDeg)`, `setTime(hours)`, `view()` (the query string for the current view)
  - `goto(query)`: jump to a view written like the query string, `'pos=190,820,-60&look=0,-90&time=9'`. The promise resolves once that view has been drawn with nothing still loading. `window.__view` is the same function.
    A view is complete, as on a page load: what the query leaves out goes back to the start value (the `view` option, then the data's spawn at 13:30), not to what the last view had. So `goto('pos=0,300,0&look=0,-90')` after a dusk view is back at 13:30.
  - `busy()`: true while a tracked load is running or its result has not been drawn yet.

## Screenshots

```
node tools/shot.mjs "http://127.0.0.1:45170/?pos=-22,58&look=0,0" lawn.png --stats --view "pos=-262,-78&look=110,3" corner.png --view "pos=190,820,-60&look=0,-90" top.png
```

One page load, one picture per `--view`. A lab page gets `--view` by defining `window.__shot = async (query) => { ... }`. For a whole batch, `tools/qa/shots.mjs` is quicker still (`tools/qa/README.md`). Both take the GPU lock themselves.

## Rules the shell keeps

- Yaw 0 looks north (-Z). The player is a circle of radius 0.35 m, 1.8 m tall with the eye at 1.65 m, stepped at 60 Hz in `src/player/` (plain data in, plain data out, no three.js).
- A manifest entry with `model.path` is drawn from that GLB with its origin at `anchor`. `rotationYDeg` turns it counter-clockwise seen from above. A missing or broken file falls back to the generated building, with a warning. The player collides with the entry's footprint either way.
- `model.lod1Path` is shown instead when the camera is more than `lod1Distance` meters (default 120) from the edge of the footprint. With one, the full model is only downloaded when the camera first comes within 1.25 times that distance.
- `public/data/props.json` (a list of `HeroProp`; no file means no props): each GLB is drawn at (x, z) on the ground, or at `y` if given, turned by `rotationYDeg`, with `lod1Path` beyond `lod1Distance` (default 80). Its `collision` outline is a wall for the player. A prop whose file is missing is left out, outline and all.
- Files under `public/` are found through `/asset-index.json` (made by `vite.config.ts`), so a file that is not there is never requested.
- Draco, meshopt and KTX2 need no setup: `new DRACOLoader()` and `new KTX2Loader()` find three's decoders on their own in dev and in the build. `gltf.ts` has a ready loader.
