# Use as little as possible: rendering and multiplayer

Research and rules, 2026-12-25. Rule of thumb for everything here: measure, fix the biggest cost, measure again.

## Part 1. Rendering

### Standard practice we already follow

Instancing and batching, detail levels, KTX2 textures, meshopt models, streaming by distance, cached far shadow cascades,
shaders compiled ahead, worker threads, a fixed 60 Hz step apart from drawing, a pixel cap, budgets per track.
Don't rebuild these.

### What is missing, in order of value

1. **First load.** 262 MB before play, against 15 MB in `tools/assets/budgets.json` for `medium`. The limit was dropped on
   25 December in favor of looks. Multiplayer brings it back: a friend with a link won't wait. Tree textures alone are 181 MB
   of the build. That is every quality level together, so measure what one player really downloads.
   - Load small versions of everything first and let the player walk. Swap in sharp ones nearest first, while they play.
   - Never download a larger size than the quality level or the distance can show.
   - Same final look. Only the order changes.
2. **Resolution that adapts.** The pixel cap is fixed at start. When frames run long, lower the render scale in small steps
   (down to about 70%). Raise it slowly when there is room. Change it at most every second or two so it doesn't pump.
   Draw text and menus at full size. This is the safety net for laptops nobody has tested.
3. **Hidden things are still drawn.** No occlusion culling was found. Campus is walls and streets, so much of what is in the
   view cone sits behind a building. Work out ahead of time which map cells can see which others and skip the rest.
   Measure the gain in one dense spot before building it for the whole map. Indoors, draw outside only through windows and doors.
4. **Shadow frames.** The four places over the triangle limit are all frames that redraw the wide shadow. Spread that redraw
   over several frames and use the lowest detail level in it.
5. **Returning players.** Give built files names with a content hash and let the browser keep them for a year, so a second
   visit downloads almost nothing.
6. **Slow browsers.** Firefox needs 71 to 81 s against 23 to 25 s in Chrome. Find out what it waits for.
7. **Cheap experiment.** `alpha: false` in `src/app/renderer.ts`: Mozilla's guide says to avoid it because it can be expensive
   on some systems. Try it on and off on the MacBook.

### How to find the bottleneck

Halve the resolution. If the frame gets much faster, the graphics card is the limit: fewer pixels, simpler materials, less
overlap of leaves. If not, the processor is: fewer draw calls, less simulation. Don't optimize before knowing which.

## Part 2. Multiplayer

### What costs money

On SpacetimeDB, small messages cost far more in calls than in data. From their published prices, 24 players sending 3 times a
second is about 216 TeV an hour in calls and 41 in data. So: **make fewer calls.** Shrinking messages comes second.

### The rules

1. **Nobody near, almost nothing sent.** The client knows from its own subscription whether anyone is close. Alone: one update
   when it changes chunk, and one every 15 s. This saves the most, because most players are alone most of the time.
2. **Send only when others would guess wrong.** Everyone predicts each player from the last position, speed and heading. The
   sender runs the same prediction for itself and sends only when it is off by more than 0.3 m or 15 degrees, or when mode,
   floor or grounded changes. Walking straight down a paseo costs almost nothing.
   - At most 5 calls a second. A heartbeat every 3 s when others are near. Standing still: only the 15 s one.
   - Always send a stop at once, or people slide past where they stopped.
   - Looser limits when the nearest other player is over 30 m away: 1 m and 30 degrees.
3. **Only nearby players.** Follow SpacetimeDB's guide: an indexed `chunk` column, one simple query per chunk, 3 x 3 chunks.
   Start with 75 m chunks. Subscribe to the new set before dropping the old. Change chunk only after crossing the border by 5 m,
   so nobody flickers between two.
4. **No server tick.** A 20 Hz tick is 72,000 calls an hour with nobody online and stops the server from sleeping. Over a month
   that is about 43,000 TeV, 17 times the free plan. Use timestamps instead of a running clock. Schedule something only when it
   has an end, such as the end of a run.
5. **Small rows.** Split what changes from what doesn't.
   - `player_pos` (public): short id, chunk, x/y/z in cm as small integers, heading and speed in one byte each, mode, time.
   - `player_info` (public): short id, name, look. Written once.
   - `session` (private): identity to short id, last call time. Identities are 32 bytes; keep them out of `player_pos`.
6. **Emotes** go in an event table: sent, never stored. At most one every 2 s per player.
7. **Shared by clock, not by message.** Time of day, signals and the seeded crowd come from one server time read when joining.
   The crowd steps aside for the players it sees, so people drift apart between screens. Accept that: nothing depends on them.
   Never use a crowd person in anything players do together.
8. **Dusk Run together.** One row per run with a bit for every lamp, written when a lamp is lit. Everyone's countdown comes from
   the start time. The server checks that the player was near the lamp.
9. **Turn off confirmed reads** for the connection (`withConfirmedReads(false)`). Less delay, and a lost position doesn't matter.
10. **Leave when idle.** Tab hidden or no input for 3 minutes: disconnect and rejoin on return.

### Who decides what

- The player's own client decides its movement. The server has no map and doesn't run collision.
- The server checks only what is cheap: distance since the last call against the fastest allowed speed plus a margin, inside the
  world, not too many calls. Too fast: keep the old position. Teleports the game makes itself need their own call.
- This stops simple cheating, not determined cheating. Fine for a campus hangout. Revisit it if scores start to matter.

### Showing the others

- Keep a short buffer and show others about 250 ms in the past. Between two updates, blend position and speed together (a
  Hermite curve), which looks right at low rates.
- No newer update: carry on at the last speed for up to 1 s, slowing down, then stand still. Set feet on the local ground, so
  stairs and slopes look right without being sent.
- Correct small errors over about 200 ms. Beyond 5 m, or on another floor, fade out and in instead of sliding.
- Animation follows the speed on screen, not messages. Never send animation.
- Draw remote players through the crowd's batch, and take their share from the people budget: a player near you replaces a crowd
  person far away.

### Budget and test

Estimates from published prices, 24 players:

| | Calls an hour | TeV an hour | Free plan lasts |
|---|---:|---:|---:|
| Everyone 10 times a second to everyone | 864,000 | 1,117 | 2 h |
| 3 times a second, nearby only | 259,000 | 257 | 10 h |
| These rules, 60% of players moving, about one call a second | 52,000 | 47 | 53 h |

Assumes 100 bytes per update as delivered. The real number has to be measured.

- **Target: under 60,000 calls and 75 TeV an hour with 24 bots** that walk, bike, stop, gather and stand around like people.
- Log calls per player per minute in development and fail the test when it goes over.
- Test with 150 ms delay and 2% stalls. Watch two screens side by side: no sliding feet, no snapping, no walking through walls.
- Solo play makes no connection at all until the player chooses to join.

## Sources

- SpacetimeDB: https://spacetimedb.com/docs/how-to/games/sync-nearby-entities , https://spacetimedb.com/docs/tables/performance ,
  https://spacetimedb.com/docs/clients/subscriptions , https://spacetimedb.com/docs/tables/event-tables ,
  https://spacetimedb.com/docs/how-to/games/fixed-rate-game-tick , https://spacetimedb.com/pricing
- Networking: https://gafferongames.com/post/snapshot_interpolation/ , https://gafferongames.com/post/snapshot_compression/ ,
  https://gafferongames.com/post/state_synchronization/ , https://www.gabrielgambetta.com/entity-interpolation.html ,
  https://snapnet.dev/blog/netcode-architectures-part-3-snapshot-interpolation/
- Rendering: https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_best_practices ,
  https://www.akshaypachouri.com/blog/threejs-performance-optimization/

The numbers in the rules (0.3 m, 15 degrees, 75 m, 250 ms and so on) are starting points to tune, not from these sources.
