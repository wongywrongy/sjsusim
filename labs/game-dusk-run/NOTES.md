# Dusk Run

The game of version 1. The code is in `src/game/`; this page is its test bench: `/labs/game-dusk-run/`, or `?bot=good` (`lazy`, `newcomer`, `walker`, `wander`, `&seed=2`) to watch a test rider. `main.ts` lists the options for pictures.

## The loop

A flame waits beside a lamp on Tower Lawn. Take it (E) and the sun goes down and the campus lamps go out. The light fades unless you pass it on: every lamp you sweep past burns again and tops you up, and your way becomes a line of light. Nine quarters each need a share of their lamps. When all are awake, Tower Hall calls with a shaft of light. Bring the light home, the rest of campus comes on in a wave, and the camera rises to watch your ride draw itself again.

Nothing holds the player. On foot or by bike, a run starts only by hand, can be put back at the first lamp, can be let go once the light has been out for 10 s, and ends by itself after 90 s in the dark. The hour then goes back to what it was.

## How it is worked out

- **Lamps, quarters, distances and the good line come from the map at every start** (`field.ts`, 0.9 s in a worker). They are the lamps Light draws, tested against everything solid: buildings, structures, props, furniture, trees and hedges. A lamp plays if someone on foot can carry the light to it.
- **State is plain data** (`game.ts`, `rules.ts`), changed only in `step()`, for any number of carriers.
- `places.ts` is the only campus-specific file: quarters by building id, start and goal.

## Numbers (simulated, map of December 25, 00:35)

| Test rider | Finishes | Time |
|---|---|---|
| Good line, six tries | 6 of 6, each in one line | 3:01 to 3:17 |
| Lazy, nearest lamp first | yes | 7:47 |
| On foot | yes | 7:10 |
| First-timer, 24 seeds | 24 of 24 | 4:30 to 21:25, median 10:15 |
| Wandering | never | - |

The good line is 1426 m with 243 lamps in play, and its longest dark stretch is 54 m. Test limits follow that length, so they move with the map.

## Good, weak, unknown

- **Good:** lamps coming on at speed, the red dying flame, the ending.
- **Weak:** one action for the whole run, and the same layout every evening. It will wear thin after a handful of rides.
- **Weak:** a simulated first ride takes about 10 minutes, not the 4 to 6 planned. Asking for fewer lamps (`share` in `places.ts`) hardly helps: 0.12 instead of 0.22 still gives 9:11, and one rider in 24 didn't finish within 25 minutes. Fewer quarters is the next thing to try, after a person has ridden it.
- **Unknown:** no person has played it or heard its sounds.

## Needs

- **Light:** a switch per lamp. The game now writes strengths into Light's lamp table and hides the lit heads under dark glass; if that table changes, the campus stays lit during a run. Also a list of its lamps with ids, so the game needn't work out the same list again.
- **Streaming or facades:** a switch per building for the windows. They burn all through a run.
- **Ride:** the headlamp paints a white pool that competes with the flame. Off during a run?
- **Budget:** at most 7 draw calls and about 4,800 triangles, counted, not measured.

## How it would grow

Weather and closed paths by the day, ghosts of friends (a ride is a few kB of points), several carriers joining one campus, and a longer run through the housing blocks in the east, whose lamps already play.
