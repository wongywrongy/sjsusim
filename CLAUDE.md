# SJSU campus: rules for every agent

The brief is `SWARM_PROMPT.md`. Read it. This file holds the shared rules, the commands and the checks.
Repo root is this folder. Use absolute paths; the shell may start elsewhere.

## What we are building now (owner, Dec 25, the last word; replaces every earlier order)

If `docs/LEAN.md`, `docs/LIFE.md` or `docs/STATUS.md` disagree with this, this wins. Finish what is half done, don't redo finished work.
**Subagents (up to five by the owner's word, three since the half load rule below) (owner, Dec 26 afternoon: "probably faster to work this with subagents max 5"; replaces "one job at a time").** Each agent
owns its folders and one job, then takes the next one of its lane. Where a job below says "stop for approval", post the pictures and go on; the owner corrects
afterwards. The Mac result still has to come from the owner.

**Never more than half of this PC (owner, Dec 27: "don't go more than 50% of this pc ... so don't stress test this pc"; it crashed hard twice). This wins over every
older line about slots and speed.** `tools/load.mjs` enforces it: jobs are pinned to half of the processor, one graphics card job at a time, at most two heavy jobs, and a job
waits while the PC is over the limit or has under 9 GB free. Never go around the locks, never raise the limits. Big Blender work and every Cycles job on a graphics card run on
the second machine only. No benchmark loops here (`?bench=10`), no parallel test runs with full workers. At most three subagents at once.

**Names are close parodies (owner, Dec 26), as in the GTA games:** a car brand or shop may sound like the real one with a few letters changed, so the joke is obvious
(Fjord, Merced-Benz). Never the exact real name. Badges, signs, colors and layouts stay our own drawings, no copied or traced logos. SJSU's own logos, seals and mascot stay out.

**Part A, speed and looks**
- **A1 Benchmark.** `?bench=1`: fixed 60 second route past the 5 heaviest views, then average fps, worst 1%, CPU ms, GPU ms if available, draws,
  triangles, texture memory, preset, copy button. `?bench=10` loops for 10 minutes. Also at half resolution, saying if the CPU or GPU is the
  limit. Goal on a MacBook Air at medium: 60 fps average, worst 1% above 45, still true after 10 minutes. Done when two runs on this PC agree
  within 5%. **Then no more optimizing until the owner's Mac result.**
- **A2 Trees. Plane approved Dec 26; other species may follow, same method.** The London plane: baked branch cards in the middle, pictures from many angles with normals and depth far away, no
  visible lines or popping, right at 3, 15, 40 and 100 m, matching colors. The owner approves it before other species.
- **A3 Student Union corner: approved Dec 26, on for everybody** (`?corner=0` for the old one, `shared/corner.ts`). Its quality now goes
  across campus (B6): ground, walls and roofs, trees. It was: worn paths, cracks, leaves, puddles, foot height on the south steps,
  repeating concrete, dark glass by day. The owner approves it before this quality goes anywhere else. Fixed cameras:
  `.tmp/lead/corner/views.json`, pictures from before in `before/` beside it.
- **A4 After the Mac result.** GPU limited: less leaf overlap, simpler materials, then 3 building detail levels by size on screen. CPU limited:
  merge and instance fixed things, less work per frame; InstancedMesh2 only if it cuts CPU time 10% or more. Precomputed visibility: test in
  one dense spot, keep only if frame time drops 10% or more. Goal met: skip it, spend the room on looks.
- **A5 `docs/HOW_IT_WORKS.md`**, one plain page for someone new to game dev.

**Part B, life, in this order**
- **B1** Smart zones and daily schedule, proven with the noon rush at the food court. **B2** Characters (section 7 of LIFE.md). **B3** Classes in
  session, library regulars, club tables. **B4** Bike thieves at the map edge, parking tickets, roadworks by North Garage. **B5** Funny
  interactions and events. **B6** After A3 is approved: that quality across campus, then a few downtown shops.

**Part C, expansion, only after A1 to A3 and B1 are done**
- **C1** test block `paseo_west`, built with the one area command; areas load and unload while walking; positions per area. **C2** building viewer at
  `/labs/viewer/`, local only. **C3** open street photos (Mapillary, token in `.env`, never printed). **C4** report, `docs/ADD_AN_AREA.md`, stop.
  The lead has the full text and hands it out when it is time. Nobody starts it early.

**Part D, cars, people and garages.** Order: car outlines, one coupe, one student, the lights in one garage. **Each of them waits for the owner's approval.**
- **D1 Cars:** 15 types, each known by its black outline alone. **The 15 outlines are approved (Dec 26). Now the rear drive coupe,
  finished, then stop for approval.** Proportions from published dimensions of the class, two or more influences per car, never one real model, no real badges, grilles
  or light signatures, names are parodies. About 30k triangles up close and 3 lighter levels, shared materials and textures, 5 parody makes, mods as swappable parts.
- **D2 People and player:** one student first: skin, eyes, hair cards, hands, simulated cloth baked to folds and weave. Then at least 40 people from separate bodies,
  faces, hair and outfits, dealt at random. Motion data only from sources free to publish (the current CC0 ones, no Mixamo).
- **D3 Garage life** (after B1; lights first) and **D4 Car culture**. The lead has the full text.
- People and cars together at medium: 100 draw calls, 300k triangles, 60 MB of textures. Full quality only for the nearest 12 people.

**Campus videos as reference (owner, Dec 26), between the other jobs**
- The owner may use the tour and vlog videos in `C:\sjsu-video\` for looking, measuring and room layouts. Never move, edit, upload or commit them.
  Their pictures and sound never go into the game. Don't recreate real people, faces, voices or anything private on screens and papers.
- Working files go in `C:\sjsu-video\work\` only: not in this folder, not in `.tmp/`, not in OneDrive, not to Atlas (no `tools/blender.mjs` with them).
- Open contact sheets first, single frames only when needed. Newer footage wins. Write how sure each size is.
- Order: sorted index, coverage list, **stop for the owner's corrections**, one King Library floor with a side by side, then the rest of King Library,
  Student Union, the academic building with the best footage. Layout first, then furniture, light, small things. `docs/INTERIORS.md` says real,
  estimated or invented for each room.

**Rules**
- **No BatchedMesh in new code**, no physics engine, React, other engine or WebGPU move. (Parked cars, street furniture, the crowd and interiors
  already use BatchedMesh. They stay until the Mac result; don't extend them.)
- Undo any change with no measured gain or that looks worse. Triangle count alone is not a gain.
- **Nothing from Google Maps, Earth or Street View. Agents don't open, screenshot, trace or measure from it.**
- **New commits carry no Blender sources (`.blend`, source textures), no downloads and no `.env`.** Scripts and exported game files are committed.
- Medium holds up to 1200 MB of textures and 350 MB of geometry, starts at 700 and rises only after 20 s of steady frames. The "max" preset is only
  ever picked by the player.
- **After each job:** before and after numbers, 2 to 4 screenshots from the same camera, one line on what is weak, a commit, STATUS.

More rules that still hold:
- **Stay inside the medium budgets.** If it doesn't fit, cut detail on far things before variety. A bake that isn't clearly better in
  the game gets dropped.
- **Baked detail.** Make a high detail version in Blender, bake normals, ambient shade, roughness and wear onto the light game model.
  Shared sheets first (brick, stucco, trim, windows, doors, vents, roof tile, concrete). Unique bakes only for Tower Hall, Student
  Union, King Library and the statue. Real geometry stays for whatever changes the outline up close. No sun or sky light in outdoor
  bakes; indoors the fixed lamps are baked in a layer of their own, apart from daylight.
- **Texture sizes are decided before baking.** Shared sheets 1024 px at `medium` (2048 only at `high`), unique bakes at most 45 MB a
  building on the graphics card. All KTX2. Sharp versions load only near the player and are dropped after.
- **High detail sources stay out of git:** name them `*_high.*` or put them in a folder `high/` (both ignored).
- **Section 8 of LIFE.md always applies.** Parody names (see above), our own signs and designs for every business.
- **No multiplayer.** New state is plain data with stable ids.
- After any change: `npm run typecheck`, `npm test`, `npm run build`. After a landmark model changes: `node tools/bake/bake.mjs --all`,
  then `node tools/assets/gpu-models.mjs`. State and weak spots: `docs/STATUS.md`.

**Style rules (owner, Dec 25, "Valve style"):**
- Geometry only where it changes an outline or you walk on it. Everything else is a baked normal map, a decal or a texture.
- What is visible from each area is worked out ahead of time; buildings and interiors hidden behind walls are skipped.
- Small props fade out early. The far city stays a cheap backdrop.
- Shadows use simplified models. Things that never move are not redrawn into shadows every frame.
- If you can't see it at walking distance, cut it or make it cheaper. What is saved goes to trees and the Student Union corner.
- **Ground:** no lidar noise. Real slopes, steps, curbs, ramps and berms stay. Flat areas are few big triangles, small bumps are
  texture. Collision matches what is drawn.
- **Trees:** one species first (London plane), then stop for the owner's approval before the others.

## How we work

- **Looks:** everything seen from eye height holds up next to a real photo in `refs/`. Prefer what is paid once (bakes, better
  textures) over new work in every frame at medium.
- **Know when to stop.** At most two or three rounds of in-game pictures per piece. Don't chase errors under 10 cm, identical bytes, or
  faults in another track: tell its owner once and go on.
- Skip credits files, guides, lab polish and extra test suites. Only note the source URL and license of anything downloaded, one line.
- Hand over the first version that works and looks right, in 15 lines or fewer, with numbers.
- Pictures are the bottleneck: several views per job, one job at a time on the RTX 4090.

## Shared rules (lead-owned; ask the lead to change them)

- **Coordinates.** Meters. Origin at Tower Hall (37.3352426, -121.8832480). +X east, +Y up, -Z north.
  The only lat/lon conversion is `shared/coords.py` (`to_local`). It runs in the data pipeline. Game files ship in meters; game code never converts.
- **Shared types.** `shared/types.ts` is the contract between tracks: manifest, data files, app systems, facade output. Don't fork it. Need a change? Say so in your report.
- **Manifest.** `public/data/manifest.json`, generated. One entry per building, keyed by OSM ID with a type prefix (`w25774628`, `r22496`). Hand edits go in `data/overrides/buildings.json`, never in generated files. If an entry has `model.path`, that GLB replaces the generated building.
- **GLB contract.** Meters, +Y up, -Z north, +X east. The GLB origin sits at the entry's `anchor` (footprint centroid, on the ground). In Blender author with +X east, +Y north, +Z up and export +Y up.
- **Repeatable data.** `npm run data` turns raw data into game files. Same input, same bytes: sorted keys, fixed rounding (`coords.r`), seeded randomness, no timestamps. Never edit generated files by hand. `data/raw/` is read-only; new raw downloads get a new file there plus a credit.
- **Folders.** Write only inside your own folders (table below). Read anything.
- **Git.** Only the lead runs git. Don't commit, stash, checkout or reset.
- **npm.** Add packages only with `node tools/lock-run.mjs npm -- npm install <pkg>`.
- **GPU. NVIDIA cards only, shared.** The integrated AMD chip is off limits (owner's order); `igpu` now means the same line as `gpu`. One job at a time runs on the RTX 4090, and only while the PC is under half load; the lock sorts that out. Every Cycles render or bake and every browser screenshot runs through the lock:
  `node tools/lock-run.mjs gpu -- <command>`. Blender scripts enable only the card named in `SJSU_GPU_NAME`, by default the RTX 4090 (`tools/blender.mjs` sets it on the second machine). Screenshots use `tools/shot.mjs`, which fails if WebGL isn't on the 4090. Keep each GPU job short and release the lock.
- **Performance.** Never judge frame rate on the 4090. The target is a MacBook Air at 1080p medium and a recent phone. Report draw calls, triangles, texture memory and download bytes instead.
- **Light baking.** Bake only what holds at any hour: occlusion and sky visibility, plus a separate lamp layer that fades in at night. Sun and sky stay live.
- **Sources.**
  - Never open, copy or port UW Simulator.
  - Nothing extracted from Google Maps, Street View or Google 3D Tiles.
  - `refs/` is look-only. Never commit, ship, texture from or scan from it. The build fails if a file from `refs/` appears in it.
  - No SJSU logos, seals or mascot art.
  - **City aerial photos (San José, 2026) are allowed as ground textures.** `docs/DATA_ACCESS.md` lists this and the other free data and how to get it; it wins over older notes about data sources. Don't wait on licenses for that data: note each source in one line, and put anything unresolved in `docs/BEFORE_LAUNCH.md`.
  - The raw photos and every texture made from their pixels stay out of git (`data/cache/`, `public/textures/city/`, `public/data/city_photo/` are ignored). Commit the scripts. The game must look right without those files.
  - Textures, models and sounds: CC0 or public domain only, unless the lead agrees. Add each one to `credits/<your-track>.md` with name, author, license and URL.
  - Don't spend money. No paid or credit-metered tools (Firecrawl, Higgsfield, TinyFish). Use WebSearch and plain downloads.
- **Decisions.** Decide, don't ask. List your decisions as one-liners in your final report; the lead keeps `DECISIONS.md`.

## Folder ownership

| Track | Folders |
|---|---|
| Lead | `docs/BEFORE_LAUNCH.md`, `docs/DATA_ACCESS.md`, `shared/`, `CLAUDE.md`, `DECISIONS.md`, `CREDITS.md`, `tools/lock-run.mjs`, `tools/blender.mjs`, `tools/atlas/`, `data/overrides/` |
| Geodata | `pipeline/`, `data/` (not `raw/` edits, not `overrides/`), `public/data/`, `.venv/`, `credits/geodata.md` |
| App shell | `src/app/`, `src/player/`, `index.html`, `vite.config.ts`, `tsconfig.json`, `tools/shot.mjs`, `tools/check-refs-leak.mjs`, `package.json` scripts, `credits/app.md` |
| Tower Hall | `blender/lib/` (shared helpers), `blender/landmarks/tower_hall/`, `labs/landmarks/`, `public/models/landmarks/tower_hall*`, `credits/landmarks.md` |
| Other landmarks, one agent each | `blender/landmarks/<name>/`, `public/models/landmarks/<name>*`, `credits/landmark-<name>.md`. Names: `statue`, `king_library`, `student_union`, `event_center`, `campus_village`, `clark_hall`, `rec_center`, `campus_props`, `dwight_bentel_hall`, `uchida_hall`, `engineering`, `city_hall`, `central_classroom`, `science_building`, `business_tower`, `joe_west`, `wellness_center`, `washington_square_hall`, `hugh_gillis_hall`, `dudley_moorhead_hall`, `duncan_hall`, `sweeney_hall`, `macquarrie_hall`, `music_building`, `dining_commons`, `hammer_theatre`, `spartan_complex`, `spartan_memorial`, `art_building`, `parking_garages`, `industrial_studies`, `administration_building` |
| Streets (markings, curbs, signals, signs, parked cars, closed ends of the world) | `src/streets/`, `blender/streets/`, `public/models/streets/`, `public/textures/streets/`, `labs/streets/` |
| Light baking | `blender/bake/`, `tools/bake/`, `labs/bake/`, `credits/bake.md` |
| Building specs | `data/building-specs/`, `docs/modeling/campus/` |
| Light | `src/light/`, `labs/light/`, `public/textures/light/`, `credits/light.md` |
| Backdrop | `src/backdrop/`, `labs/backdrop/`, `tools/backdrop/`, `public/data/backdrop/`, `data/raw/backdrop_*`, `credits/backdrop.md` |
| Streaming and performance | `src/stream/`, `labs/perf/`, `tools/assets/`, `public/data/tiles/`, `credits/perf.md` |
| People (player body, first-person arms and animation, third-person view, campus people) | `src/people/`, `labs/people/`, `blender/people/`, `public/models/people/`, `public/data/people/`, `tools/people/`, `credits/people.md` |
| Cars, new (part D1) | `blender/cars/`, `public/models/cars/`, `public/textures/cars/`, `src/cars/`, `labs/cars/`, `credits/cars.md` |
| People, new look (part D2) | `blender/people/next/`, `public/models/people/next/`, `public/textures/people/next/`, `src/people/look/`, `labs/people-next/`, `credits/people-next.md` |
| Garages (part D3: lights, signs, later the life in them) | `src/garage/`, `blender/landmarks/parking_garages/`, `public/models/landmarks/garage_*`, `public/textures/garage/`, `public/data/garage/`, `labs/garage/`, `credits/garage.md` |
| Ride | `src/ride/`, `labs/ride/`, `blender/ride/`, `public/models/ride/`, `credits/ride.md` |
| Surfaces (shared detail on every wall: grain, relief, stains, dirt at the foot; run by the facade agent) | `src/surfaces/`, `labs/surfaces/`, `public/textures/surfaces/`, `credits/surfaces.md` |
| Trees | `src/nature/trees/`, `blender/nature/trees/`, `public/models/nature/trees/`, `public/textures/nature/trees/`, `labs/trees/`, `credits/nature-trees.md` |
| Planting (shrubs, hedges, ground cover, climbers) | `src/nature/plants/`, `blender/nature/plants/`, `public/models/nature/plants/`, `public/textures/nature/plants/`, `labs/plants/` |
| Sound | `src/audio/`, `labs/audio/`, `public/audio/`, `credits/audio.md` |
| Menus and HUD | `src/ui/`, `labs/ui/`, `public/ui/`, `credits/ui.md` |
| Interiors | `src/interiors/`, `labs/interiors/`, `blender/interiors/`, `public/models/interiors/`, `public/data/interiors/`, `credits/interiors.md`. One building each for other agents: `blender/interiors/<name>/`, `public/models/interiors/<name>*`, `public/data/interiors/<name>*`, `labs/interiors-<name>/`, `credits/interior-<name>.md`. Names: `king_library`, `morris_dailey`, `event_center`, `rec_center` |
| Shared detail sheets (bakes of brick, stucco, trim, windows, doors, vents, roof tile, concrete) | `blender/detail/`, `public/textures/detail/`, `labs/detail/`, `credits/detail.md` |
| Terrain detail (ground masks, curbs, decals, puddles) | `src/nature/wear/`, `blender/nature/wear/`, `public/textures/nature/wear/`, `public/data/nature/wear/`, `labs/wear/` |
| Guides and credits | `docs/ADD_A_BUILDING.md`, `docs/CAPTURE_LIST.md`, `docs/INTERIORS.md`, `CREDITS.md`, `tools/build-credits.mjs` |
| Nav (roads, walkways, doors as data) | `tools/nav/`, `public/data/nav/`, `data/raw/nav_*`, `labs/nav/`, `credits/nav.md` |
| Game prototypes, one agent each | `labs/game-<name>/` |
| City photos (2026 aerial photos: what is wrong on campus, photo layer on the ground) | `pipeline/city_photo/`, `src/nature/photo/`, `labs/photo/`, `public/textures/city/`, `public/data/city_photo/`, `data/overrides/ground.json` |
| City layers and areas (lamps, signals, curbs, sidewalks, racks, heritage trees, Overture, area config) | `pipeline/city_layers/`, `pipeline/areas/`, `data/areas.json`, `data/raw/city_*` |
| QA | `tools/qa/`, `tests/` |
| Facade kit | `src/facade/`, `labs/facade/`, `public/textures/facade/`, `credits/facade.md` |
| Nature and ground | `src/nature/`, `labs/nature/`, `blender/nature/`, `public/models/nature/`, `public/textures/nature/`, `credits/nature.md` |
| References | `docs/modeling/`, `refs/`, `tools/fetch_refs.py` |
| Recorder | `making-of/` (local only, ignored by git), `tools/making-of/`, `labs/making-of/` |

Scratch files go in `.tmp/<track>/` (ignored by git).

**The build is being recorded.** Images written to `.tmp/<track>/` are archived automatically for a behind-the-scenes piece, so name them for what they show and don't worry about overwriting them. Put `ref` in the file name of any picture that contains a reference photo, so it stays out of the record.

## Built to grow

The owner may turn this into a full game: a grounded, realistic open world with interiors, people, traffic and drivable vehicles. Version 1 stays what the brief says, plus people: the owner asked for player models, campus people and first-person animation now (People track). Don't build traffic yet, but don't build anything that blocks it.

- **State is plain data with a stable id**, kept apart from the object that draws it. It survives JSON.
- **Anything that moves or decides runs in `step()`**, the fixed 60 Hz tick. It is seeded and never reads the camera, the wall clock or `Math.random()`. `update()` only draws.
- **Never assume there is one player, or that the player is the one asking.** Floors, walls and doors answer for any body size through `ctx.query`, indoors and out.
- **The world exists without its models.** Floors, walls, doors, rooms and routes are data that loads and answers without a GLB.
- **Content is data.** A new building, interior, street, person or car is a file, not a code change. Lanes, signals, walkways and doors come from `public/data/nav/`; don't invent your own.
- **Nothing assumes the campus box.** The size of the world comes from the data.
- **Keep headroom.** Stay inside your share in `tools/assets/budgets.json`. Part of the budget is held back for people and cars.
- **Still true for people and cars:** no exact real makes, no real plates, transit branding or recognizable people.

## Working in a big swarm

- **Memory is the bottleneck.** The PC has 31 GB and very little is free. One heavy process per agent at a time. Leave nothing running: no servers, browsers or Blender.
- **Dev server:** http://127.0.0.1:45170 (game at `/`, labs at `/labs/<track>/`) is up only while a job needs it. Everything that runs under the `gpu` lock gets it automatically, `tools/shot.mjs` included. For a browser check without a lock: `node tools/with-server.mjs -- <command>`. Don't leave a server running.
- **Blender runs on the second machine first** (next section), so this PC's memory stays free for browsers. Use the CPU for builds and for shape previews: Cycles CPU, about 960x540, few samples, denoised. Save the GPU lock for final looks.
- **Screenshots:** take several views per page load where you can. Everyone shares one queue.
- **Check scripts** should finish in about a minute. Split slow ones into independent parts and run those together if memory allows. Never skip a check to save time.
- **Type errors:** many agents edit at once, so fix only errors in your own folders. Other tracks' errors are theirs.

## Two machines for Blender

The command stays `node tools/blender.mjs [--gpu] <script.py> [-- args]`. It sends each job to Atlas, a Linux machine with an NVIDIA GPU, reached over SSH. Browser screenshots stay on this PC.
- **Where a job runs:** Atlas first, up to 6 CPU jobs and 3 GPU jobs at once, fewer when its other services are busy. After 3 minutes without a slot a job also lines up here. CPU jobs run here if Atlas is away, if the connection drops, or if they need a file that may not leave this PC. Graphics card jobs (`--gpu`) never run here.
- **Force one machine:** `--here` or `--atlas` before the script. Switch Atlas off for everyone: create the file `.tmp/atlas/off`. For one shell: `SJSU_REMOTE=off`.
- **Inputs** travel by themselves when the script opens them. `refs/` and files in `.tmp/` with `ref` in the name are never sent, so scripts that read them run here.
- **Outputs** come back only from the script's own folders: its folder under `blender/`, `public/{models,textures,data}/<its kind>/` and `.tmp/`. Anything else lands in `.tmp/atlas/held/` with a note. If a script fails, only its `.tmp/` files come back. `SJSU_HOLD=1` is a trial run: all results go to `.tmp/atlas/held/`.
- **Write scripts that run on both:** build paths from `__file__` or `lib/paths.py`, use `/` and exact upper and lower case.
- **Same result:** most files are identical to the byte. Some GLBs differ by one rounding step of their own compression grid.
- **On Atlas everything lives in `~/code/sjsu-blender`** (`blender/`, `jobs/`, `cache/`). Never write outside it, never use sudo, never touch its other services. Deleting that one folder removes everything. The code is in `tools/atlas/`.

## Landmark models

- `build.py` is parametric, starts from an empty scene, gives the same result every run, and writes `<name>.blend`, `<name>.glb` (under about 200k triangles and 6 MB) and `<name>_lod1.glb` (under about 15k triangles).
- Read `docs/modeling/<name>.md`, then study several references yourself before modeling. Footprint and anchor come from the manifest, heights and roof shape from lidar (`data/derived/dsm_height.npy`, see `pipeline/README.md`). Footprint and heights should match within about 0.5 m; list anything estimated.
- For roofs, ramps, stairs and paving look at the 2026 city photos (6 cm per pixel): `data/cache/city_aerial/campus/`, positions in its `index.json`. Tall buildings lean in them, so walls still come from footprint and lidar.
- Use `blender/lib/` (start with `__init__.py`). It is still growing and belongs to the Tower Hall agent: don't edit it, put missing helpers in your own folder.
- Materials are physically based, at real-world scale, with no visible tiling. Leave a clean second UV set for a later lightmap. No baking yet.
- Done means a student knows it at a glance. Compare previews from at least four sides, plus the entrance at eye height, with the references, and keep fixing until that is true.
- Report the manifest or props override for the lead to add, including collision outlines.
- Anything built that people can stand on outdoors (terraces, outside stairs, raised walks) goes in `blender/landmarks/<name>/structure.json`, world meters, in the format of `Structure` in `shared/types.ts`, plus `terrain`: patches `{name, ring, y | slope}` where the 1 m ground contradicts the building. `npm run data` merges them into `public/data/structures.json` and the terrain.

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | Dev server on http://localhost:5173 (lab pages at `/labs/<track>/`) |
| `npm run build` | Production build into `dist/`, then the `refs/` leak check |
| `npm run data` | Raw data to game files (`python pipeline/run.py`) |
| `npm run typecheck` / `npm test` | TypeScript and unit tests |
| `node tools/lock-run.mjs gpu -- <cmd>` | Run a command while holding the GPU lock |
| `node tools/blender.mjs <script.py> [-- args]` | Blender 5.3 headless, on the second machine or here. Add `--gpu` for a GPU slot, `--here` or `--atlas` to force a machine. `--status` shows the second machine |
| `node tools/shot.mjs <url> <out.png> [--size 1920x1080] [--wait ms]` | Screenshot on the 4090, under the GPU lock |

## Checks, every round

1. `npm run typecheck`, `npm test` and `npm run build` pass. No console errors in the browser.
2. Screenshot your work and open the PNG. Look for floating objects, buried doors, flicker, visible tiling, wrong scale and dead areas. Passing tests is not proof it looks right.
3. Compare positions and heights against the source data and report the errors.
4. Report budgets (draw calls, triangles, texture MB, download MB), not 4090 frame rates.

## This machine

- Windows 11, Git Bash and PowerShell. Node 22, Python 3.13, Blender 5.3.1 at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.
- GPUs: RTX 4090 (use it, through the lock). The weak AMD integrated adapter is never used, not even for measuring.
- Python: open files with `encoding="utf-8"` and run with `PYTHONUTF8=1`. The console is cp1252.
- Blender 5.3 API may differ from what you remember. Check operator properties in Blender itself before relying on them.

## Final report from each agent

Short: what you built, how to run it, what you verified and how, what is weak or faked, your decisions as one-liners, and what you need from the lead or another track.
