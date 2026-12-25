# Dusk Run

`npm run dev`, then http://localhost:5173/labs/game-dusk-run/ (W push, mouse or A/D steer, S brake, R restart, M mute; touch: left half moves, right half looks). Watch a test rider: `?live=1&bot=good`, `lazy`, `newcomer` or `wander`.

## The loop

Campus is a dark hole in a lit city. You ride in along Paseo de San Antonio with a lantern that is burning out. Each dead lamp you sweep past lights up, feeds the lantern and makes you faster, more so the closer you pass. Speed burns the lantern faster. If it dies you lose your line, and any burning lamp starts a new one in another color. Wake all twelve quarters and Tower Hall calls you home. A wave of light rolls out, your ride is drawn from above, and your best ride returns as a ghost.

## Tuning (`tools/simulate.ts --seeds 24 --max 900`)

| Test rider | Finishes | Time | Lines | Lamps of 144 |
|---|---|---|---|---|
| Good line | 1 of 1 | 3:24 | 1 | 97 |
| Lazy (nearest lamp) | 1 of 1 | 8:33 | 6 | 144 |
| First-timer | 24 of 24 | 3:38 to 8:03, median 5:38 | 4 | 120 |
| Wandering | 0 of 24 | - | - | 17 |

These riders know the paths and steer well. Expect real people to be slower. Measured with the landmark outlines of December 24. Lamps and routes come from the map and the walls, so run this again when either changes.

## Fun, and not

- **Good:** passing lamps at speed while windows come on, the dark gap at 4th Street, and the ending.
- **Weak:** you do one thing for four minutes, with no tricks or surprises.
- **Weak:** the best line never loses the light (lowest 24%), so experts race only the clock.
- **Weak:** the layout never changes. I expect it to wear thin after five to ten rides.
- **Unknown:** no person has played it or heard it.

## How it teaches itself

Key caps show only if you don't move. The first nine lamps stand in a row, so you light one by accident. If you stall, sparks lean toward the next lamp. The lantern gutters and a heartbeat starts before it dies.

I showed screenshots to two AI agents that knew nothing about the game. They worked out the goal and the map. Still unclear to them: the second line color, why the light died, and where to go in the first seconds of Tower Hall's call if the beam is out of view.

## Why only SJSU

The start is a real row of lamps. The route is 7th Street, Paseo de San Carlos, the quad and the gaps between real buildings, and it ends at Tower Hall. **But only 10 of the 144 lamps are mapped.** I laid the other 134 along real footpaths.

## Needs

- **Ride:** the real board and rider.
- **Light:** one shared lamp system. Mine lights every lamp from one 7.6 MB texture.
- **Facade, landmarks:** windows that switch on per building, above all in Tower Hall.
- **Trees:** trunks you can hit. **Geodata:** more real lamps.
- **Budget:** my own layer is about 8 draw calls and 31k triangles. The game's share is 25 and 25k at medium, 10 and 5k on phones, so it needs trimming.

## How it would grow

- **Daily, first:** weather, closed paths and a new set of dead lamps, to fix the repetition.
- **Friends:** ghosts (under 20 KB each), then several riders joining their lines.
- **Bigger world:** it becomes what happens at sunset, and lamps you lit stay lit that evening.
- **From people, cars and interiors:** people drawn to your light, cars to time at 4th Street, buildings to cut through, all on routes from `public/data/nav/`.
- **Without them:** it still works. An empty, dark campus suits it.

## Score: 7 out of 10

The light and the ending are worth keeping whatever happens. It loses points for the single action, the fixed layout and never having been tried by hand. If you ride it twice and don't want a third go, cut the game and keep the finale.
