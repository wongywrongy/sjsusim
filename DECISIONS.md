# Decisions

One line each. Newest last.

- Repo root is this folder (the one holding `SWARM_PROMPT.md`); remote is `wongywrongy/sjsusim`. Only the lead runs git.
- Engine: three.js 0.188 on WebGL2, TypeScript, Vite. Widest browser support and the best-known path to 60 fps on a laptop.
- Data pipeline in Python; regular buildings generated in TypeScript; landmarks, hero props and bakes in headless Blender 5.3.
- World frame is a flat tangent plane at Tower Hall (`shared/coords.py`); error under 5 cm inside the project box.
- Building IDs are OSM IDs with a type prefix (`w...`, `r...`) because way and relation numbers can collide.
- Collision is 2.5D: footprint polygons plus ground height. No physics engine.
- The GPU is shared through `tools/lock-run.mjs gpu`; frame rate is never judged on the 4090.
- Baked light holds only occlusion and sky visibility, plus a night-lamp layer; sun and sky stay live.
- Credits are written per track in `credits/` and assembled into `CREDITS.md`.
- The owner asked for speed over sequence: landmarks, light, backdrop, streaming, ride, QA and game prototypes run alongside the Tower Hall corner instead of after it. The critic still holds everything to that corner's bar before it ships.
- Version 1 is the outdoor campus plus one game. Interiors follow; the first one sets the pattern, then the rest run in parallel.
- Memory, not GPU, limits the swarm: Blender runs share a few slots that open only while RAM is free, and one dev server serves everyone.
- A recorder agent archives the whole build (images, depth and height maps, lidar, source history) in `making-of/`. It stays local, out of the public repo, until the owner decides to publish it.
- The owner may turn this into a full game: a grounded open world with interiors, people and traffic. We design for it now ("Built to grow" in `CLAUDE.md`). People (player body, first-person arms, campus crowd) joined version 1 at the owner's request; traffic comes after it.
- Roads, signals, walkways and doors become one shared data set in `public/data/nav/`, read by the map, sound and ground markings now and by cars and people later.
- People and cars get a fixed share of the performance budget from the start, so the empty campus can't use it all up.
- `data/building-specs/*.json` are edited directly from now on; the scripts that first made them are not kept.
- North Parking Garage counts as a campus building although it stands across San Fernando Street.
- Landmark models, collision outlines, skips and the statue are placed through `data/overrides/` from now on; `labs/campus/` only fills gaps.
- Interiors of the King Library and Morris Dailey Auditorium start before the Student Union is final, as facts plus calls into the shared kit.
- No permanent dev server: it starts with each browser job on port 5170 and stops after it (`tools/with-server.mjs`). The old one ran into its two-hour limit.
- Window glass casts shadows, except in a building whose interior is loaded.
- Terraces, outside stairs and raised walks are data (`structure.json` per landmark, merged into `public/data/structures.json`), so people and cars can use them later without loading models.
- Owner's order: fundamentals and assets first. Credits, guides and polish come after. The refs/ and license rules still hold, only the paperwork waits.
- Game: Dusk Run is the main loop of version 1 (free ride at dusk, light the lamps, big finale). It needs no interiors and shows off the whole campus. Overlay becomes the history layer afterwards; the class schedule from Passing Period comes back once classrooms and people exist.
- Statue stands at the place and angle measured from raw lidar, facing Clark Hall. Not climbable, including the empty second step.
- NVIDIA cards only: up to three jobs share the RTX 4090, and Atlas takes Blender jobs. The AMD chip is not used for pictures or for measuring, so frame rate is judged by draw calls, triangles, texture memory and CPU time until somebody tests on a MacBook Air.
- City aerial photos (2026) are used as ground textures and to correct the map. They stay out of git, form one swappable layer, and the game looks right without them.
- Every area of the world is one entry in `data/areas.json` with one command to download and build it. Only campus is built until campus is done; then one test block next to it.
- Looks before loading (owner, Dec 25): trees, textures and depth come first; the 10 second start and the download limits of the brief no longer count. Frame cost on a MacBook Air and memory still do.
- The game starts at `high` on desktop graphics cards, at `medium` on laptops, at `low` on phones.
- Version 1.0 is frozen at 02:15 on Dec 25 (owner: finish the plan, then end the swarm). What is not in the main game by then is off and listed as such.
- The passing-period prototype is deleted; Dusk Run is the game. It stays in the git history.
- `npm run build` needs only Node: shrub placement (Python) runs with `npm run data`, not with the build.
