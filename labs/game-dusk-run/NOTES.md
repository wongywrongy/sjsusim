# Dusk Run

The game of version 1. The code is in `src/game/`; this page is its test bench: `/labs/game-dusk-run/`, or `?bot=good` (`lazy`, `newcomer`, `walker`, `wander`, `&seed=2`) to watch a test rider. `main.ts` lists the options for pictures.

## The loop

A lamp on Tower Lawn holds a warm glow, by day too. Take the light (E) and the sun goes down and the campus lamps go out. The light fades unless you pass it on: every lamp you sweep past burns again and tops you up, and your way becomes a line of light. Nine quarters each need a share of their lamps. When all are awake, Tower Hall calls with a shaft of light. Bring the light home, the rest of campus comes on in a wave, and the camera rises to watch your ride draw itself again.

Nothing holds the player. On foot or by bike, a run starts only by hand, can be put back at the first lamp, can be let go once the light has been out for 10 s, and ends by itself after 90 s in the dark. The hour then goes back to what it was.

## How it is worked out

- **Lamps, quarters, distances and the good line come from the map at every start** (`field.ts`, 0.9 s in a worker). They are the lamps Light draws, tested against everything solid: buildings, structures, props, furniture, the city's masts and meters, trees and hedges. A lamp plays if someone on foot can carry the light to it.
- **Signals, signs and parked cars arrive after the game has started.** The tests make them solid too: no lamp's passing spot is blocked, every lamp can be reached by bike with the light, and every quarter has more than twice the lamps it needs within reach on foot.
- **State is plain data** (`game.ts`, `rules.ts`), changed only in `step()`, for any number of carriers.
- `places.ts` is the only campus-specific file: quarters by building id, start and goal.

## Numbers (simulated, final map of December 25, 00:53, everything solid)

| Test rider | Finishes | Time |
|---|---|---|
| Good line, six tries | 5 of 6 in one line; the other missed a lamp and was still out at 10:00 | 3:18 to 3:33 |
| Lazy, nearest lamp first | yes | 6:56 |
| On foot | yes | 5:45 |
| First-timer, 24 seeds | 24 of 24 | 4:20 to 11:18, median 6:25 |
| Wandering | never | - |

The good line is 1499 m with 260 lamps in play, and its longest dark stretch is 60 m. Test limits follow that length, so they move with the map. The same seed gives the same run bit for bit, alone or beside ten busy processes.

## Good, weak, unknown

- **Good:** lamps coming on at speed, the red dying flame, the ending.
- **Weak:** one action for the whole run, and the same layout every evening. It will wear thin after a handful of rides.
- **Weak:** one simulated first-timer in four needs more than 7:36, over the 4 to 6 minutes planned. Fewer quarters is the thing to try, after a person has ridden it.
- **Unknown:** no person has played it or heard its sounds.

## Needs

- **Light:** a switch per lamp. The game now writes strengths into Light's lamp table and hides the lit heads under dark glass; if that table changes, the campus stays lit during a run. Also a list of its lamps with ids, so the game needn't work out the same list again.
- **Streaming or facades:** a switch per building for the windows. They burn all through a run.
- **Ride:** the headlamp paints a white pool that competes with the flame. Off during a run?
- **Budget:** at most 7 draw calls and about 4,800 triangles, counted, not measured.

## How it would grow

Weather and closed paths by the day, ghosts of friends (a ride is a few kB of points), several carriers joining one campus, and a longer run through the housing blocks in the east, whose lamps already play.
