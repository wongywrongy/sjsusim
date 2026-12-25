# The bike

R (gamepad Y, touch button) gets on and off anywhere, with the speed you have. W pedals where you look, Shift sprints, S brakes and then backs up, A and D carve, Space hops, B or a click rings the bell. Let go of the keys to coast and look around. Try it at `/labs/ride/`; `labs/ride/main.ts` lists the scripted runs.

## Putting it in the game

`createRideSystem()` from `src/ride` goes **first** in the list in `src/app/systems.ts`, because it places the camera that everything after it looks through. Options: `controller`, `park`, `ui`, `sway`, `riderShadow`, `onBell`.

- The simulation (`physics.ts`) is a pure step of state, command and world. The state is plain data in `PlayerState.ride`, and does not know who rides.
- `vehicle.ts` is the small interface for getting on and off. A cart or a car registers there too.
- Sound: read `player.ride` (`surface`, `pedalling`, `braking`, `crank`, `events` with `n`, `kind`, `strength`).
- The world calls it needs: `groundAt`, `collision.move`, `isFree`, `distanceToWalls`, `solidAt`, `bounds`.

## Tuning (`tuning.ts`, camera in `VIEW` in `camera.ts`)

| To change | Edit |
|---|---|
| Top speed (8.0 cruising, 11.1 m/s sprinting on concrete) | `cruise.steady`, `sprint.steady` |
| Kick from a standstill | `startAccel`, `burst` |
| Sharper or lazier turns | `carve`, `follow`, `answerSlow`, `answerFast` |
| Braking | `brake` |
| Slower on grass or brick | `SURFACES`: `roll`, `grip` |
| Curbs, stairs, hops | `popTime`, `hitLoss`, `stairSpeed`, `stepOffSpeed`, `hopFront`, `hopRear` |
| Camera lean and wider view | `VIEW.roll`, `VIEW.maxRoll`; `setSway(0)` turns all of it off |

## Changes wanted elsewhere

1. `src/app/systems.ts`: `createNatureSystem({ ground: { ownGroundAt: true } })`. Otherwise walkers and the bike float up to 0.14 m above the streets that are drawn.
2. `AppContext`: add `controller`. Until then the ride finds it through `window.__game`.
3. `PlayerCommand`: a `use` bit, handled in `stepPlayer` with `switchVehicle`. Getting on and off now uses the ground floor's walls, also upstairs.
4. `MovementMode`: an `exit`, called by teleport and fly, and a hook for a mode's own eye height in `controller.apply`.
5. Settings: `settings.on('cameraSway', (on) => ride.setSway(on ? 1 : 0))`. Start help and touch help should mention R.
6. `src/audio/system.ts`: read `player.ride.events` in every mode. It now stops at `mode === 'ride'`, so getting off is heard late.
