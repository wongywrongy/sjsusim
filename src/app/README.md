# App shell

## Plugging in a system (the registry, in ten lines)

1. `src/app/systems.ts` holds one list, `systems`. It is the only place where tracks join the game.
2. An entry is a `GameSystem` from `shared/types.ts` (`{ id, init, update?, dispose? }`), or a lazy `() => import('../light/system')` whose module has a default export or an export named `system`.
3. At start the shell builds the `GameContext`, then runs `await init(ctx)` on each entry, in list order.
4. Every frame, in list order: `update(dt, ctx)` with `dt` in seconds, then the frame is drawn.
5. Add your things to `ctx.scene`. Read `ctx.player`, `ctx.time`, `ctx.groundAt(x, z)`, `ctx.manifest`, `ctx.quality`.
6. A system that throws in `init` is skipped and one that throws in `update` is switched off. Both show as console errors and the game keeps running.
7. To take over from a stand-in, swap its line for yours: `light-placeholder` (sun, sky, shadows, haze), `terrain-placeholder` (ground), `buildings-placeholder` (plain extrusions). Keep `models`.
8. Loading something at start? Wrap it: `(ctx as AppContext).track(promise)`. `window.__ready` waits for it, so screenshots do too.
9. Extras live on `AppContext` (`context.ts`): `world.collision.addWall(a, b)`, `assets.has(path)` / `assets.json(path)` / `assets.buffer(path)`, `settings`, `params`.
10. You can't edit this folder: when your system works, ask the lead to add the line.

## URL parameters (stable)

| Parameter | Meaning |
|---|---|
| `?pos=x,z` | Stand on the ground at (x, z). |
| `?pos=x,y,z` | Camera position. More than 0.5 m above standing eye height means free flight, exactly there. |
| `?look=yaw,pitch` | Degrees. Yaw is a compass bearing: 0 north (-Z), 90 east (+X). Pitch 0 is level, -90 straight down. |
| `?time=13.5` | Local solar time in hours. `ctx.time.hours` is yours to change after that; `night` and `sunDir` follow it every frame. |
| `?quality=low\|medium\|high` | Default: medium, or low on a touch device. |
| `?fly=1` `?flat=1` `?debug=1` `?ui=0\|1` | Free flight; ignore `public/data`; readout plus keys F (fly), P (print the view URL), [ ] (time); hide or force the start overlay. |

Under automation (`tools/shot.mjs`) the start overlay is off, so screenshots show the world.

## Script handles (stable)

- `window.__ready`: `false`, then `true` once frames have been drawn with every tracked load finished.
- `window.__stats`: last frame's `calls`, `triangles`, `geometries`, `textures`, `programs`, size and quality, plus `systems` (init time in ms, or the failure) and `world` (terrain, buildings, models).
- `window.__game`: `ctx`, `controller` (`.state` is the player), `teleport(x, z)`, `look(yawDeg, pitchDeg)`, `setTime(hours)`, `view()` (the query string for the current view).

## Rules the shell keeps

- Yaw 0 looks north (-Z). The player is a circle of radius 0.35 m with the eye at 1.65 m, stepped at 60 Hz in `src/player/` (plain data in, plain data out, no three.js).
- A manifest entry with `model.path` is drawn from that GLB with its origin at `anchor`. `rotationYDeg` turns it counter-clockwise seen from above. A missing or broken file falls back to the generated building, with a warning.
- Files under `public/` are found through `/asset-index.json` (made by `vite.config.ts`), so a file that is not there is never requested.
- Draco, meshopt and KTX2 need no setup: `new DRACOLoader()` and `new KTX2Loader()` find three's decoders on their own in dev and in the build. `gltf.ts` has a ready loader.
