# Passing Period

Play: `npm run dev`, then http://localhost:5173/labs/game-passing-period/ (`?day=2026-12-28` for another day).
Mouse and WASD, tap Shift to run, M for the map. **No person has played it yet:** what I say about fun is my judgment.

**The loop.** Class starts in 15 minutes (75 seconds) and you hold a paper schedule: "10:30, SPXC 152". No marker, no arrow.
Walls carry the building's name, the paper its code, and turning one into the other is the game. Five classes a day, each
farther away. The first digit of the room is the floor, and stairs cost time. On time is an A, A+ without the map, a third of
a grade less per minute late. Spare time is map time: your route in red against the shortest in green. Then a report card,
tomorrow's first class, and a retake against your own ghost. A day takes 4 to 6 minutes and is the same for everyone.

**Does knowing campus pay off?** Simulated players, 60 days, real walls and speeds, crowd ignored:

| Player | GPA | On time | Minutes to spare |
|---|---|---|---|
| knows the way | 4.00 | 100% | 32 |
| reads the map, stays on the paths | 3.87 | 79% | 19 |
| runs toward it and searches | 2.86 | 57% | 16 |
| knows the way, never runs | 1.91 | 23% | 7 |

**Fun, I think:** "DMH or DBH?" with the clock running; seeing how much shorter the good way was; not needing the map the next
day; paths emptying as the bell comes closer.
**Not fun:** running is only holding W and steering. Arriving is a stairs card, not a building. Coffee barely matters (3 minutes
a day). The crowd is scenery. GPA hides skill: 3.87 against 4.00. Somebody who knows campus is soon done with it.

**How it teaches itself.** The start screen is the schedule with the first class circled. The day opens facing that building's
sign, and the plate over a door shows code and name together. The map's corner shows the M key and lifts when you seem lost.
A wrong door shows you its name. The only control text is the shell's own line.

**Why only SJSU.** 696 real class meetings from the Fall 2026 schedule, 20 real buildings, real codes, doors and distances.

**Faked or weak.** Wall signs, door plates and two coffee carts are invented. Friday to Sunday borrow a weekday timetable.
Two real doors (Engineering, Uchida Hall) are closed in by the walls and unused. Nobody has listened to the sounds. Trees
arrived last: I have not checked that they leave the first sign visible.

**Needs.** Interiors: lobby, stairs, numbered corridors, first in SH, ENG, DMH and CL. Facades: real sign positions. App shell: a
clean way to hold the player still and change pace (I re-register its `walk`). Nav: rerun `tools/legs.ts` when doors or walls change.

**How it would grow.** Daily play works today. Later a semester that opens more buildings, rain and closed paths. Multiplayer
starts with friends' ghosts (a day is about 10 kB), then a whole class racing to one room. In a bigger world the schedule becomes
the clock of a student's day: classes, work, a train, always a place by name and never a marker.

**Score: 6 out of 10.** Knowledge pays off and every day leaves something to improve. But the running is thin, arriving is a
let-down, and no person has confirmed the fun.

Sources: codes https://www.sjsu.edu/map/buildingaccess.php and the 2025 campus map; classes
https://www.sjsu.edu/classes/schedules/fall-2026.php; honors policy S17-13; doors and walkways `public/data/nav/`.
