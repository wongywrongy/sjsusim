# Build a realistic, explorable SJSU campus in the browser

You are the lead of a swarm of coding agents. Build a browser game set on a realistic recreation of San José State University's main campus. Anyone should be able to open a link and be walking around in seconds.

Work in this folder. Raw map data is already in `data/raw/`, and interior references are in `docs/INTERIORS.md`. Run until the definition of done is met.

## Your freedom

You own every creative and technical decision not fixed below: engine, libraries, art direction, architecture, controls, characters, the game itself, and how you split the work. Don't ask for approval on those. Pick, write one line in `DECISIONS.md`, and keep going. If something you built is mediocre, throw it out and redo it.

Stop and ask only before spending money, creating accounts, publishing anything publicly, or deleting files outside this folder.

## What is fixed

1. **Browser.** No install and no login.
2. **Realistic, not cartoon.** Real proportions, physically based materials, believable light, dense trees. When choosing between more objects and better light, choose light.
3. **Recognizable.** An SJSU student dropped at a random spot should know where they are.
4. **Our own work.** UW Simulator proved the idea. Don't open, copy or port its code, assets, missions or jokes.
5. **Open data first.** Version 1 uses only what is available now. Kyle will add phone photos and scans later, so any building must be replaceable without touching game code.
6. **Clean sources.** Log every dataset, model, texture and sound in `CREDITS.md` with its license and URL. Show OpenStreetMap attribution in the game.
   - Don't extract anything from Google Maps, Street View or Google 3D Tiles.
   - Photos and floor plans found online can be downloaded into `refs/` and studied. They are reference only: never commit, ship or publish them, and never use them as textures or scan input. The build must fail if anything from `refs/` ends up in it.
   - No SJSU logos, seals or mascot art. Label the game an unofficial student project.

## Data you have

OpenStreetMap, pulled 2026-12-24 (ODbL). Box: 37.3315,-121.8870 to 37.3400,-121.8745. Overpass JSON with geometry in lat/lon.

| File | Contents |
|---|---|
| `buildings.json` | 858 buildings. 773 have `height` in meters, 81 have `building:levels`, 58 have neither |
| `ways.json` | 1,233 roads and paths: 729 footways, 83 cycleways, 24 pedestrian areas, 14 stairs. 801 have `surface` |
| `areas.json` | 517 shapes: 81 lawns, 209 `building:part` pieces (204 with heights), 31 parking lots, 4 fountains, pools, pitches, fences, bollards |
| `points.json` | 459 points: 84 tables, 35 street lamps, 25 bike racks, 14 artworks, benches, cafes, only 12 trees |

The campus outline is in `areas.json`: the `amenity=university` way named "San José State University Main Campus".

**Known gaps**
- Tower Hall, the Event Center, Duncan Hall, Diaz Compean Student Union, Student Wellness Center and North Parking Garage have no height or level count on their footprint. Check `building:part`, then lidar.
- Heights in the file are not all trustworthy. Cross-check campus buildings against lidar.
- Trees are nearly absent from the map. Get them from lidar. Don't scatter them randomly.

**Lidar.** USGS, Santa Clara County 2020, at least 8 points per square meter. The four LAZ tiles covering campus, about 545 MB in total, are listed in `data/lidar_tiles.txt`. Read the coordinate system and units from each file header; don't assume meters. Use it for terrain, building heights, roof shapes, and tree position, height and crown width. It is sparse on walls and misses anything built after 2020. If it won't download, build without it, leave the hook in place, and report it.

Look for more if it helps: USGS or NAIP aerial imagery, City of San José open data, CC0 materials and models. Check each license first.

## Shared rules, set before the swarm starts

**Start fast.** The lead writes these rules to `CLAUDE.md` and one shared types file in its first few minutes, with no long planning, then launches the first wave of subagents in a single message. Fix the rules later if they turn out wrong.

First wave, all at once, each in its own folder:
1. **Geodata:** convert `data/raw/` into terrain, footprints, paths and the manifest.
2. **App shell:** project setup, renderer, camera, a player walking on a flat plane.
3. **Tower Hall:** study references and model it in Blender.
4. **Facade kit:** procedural walls, windows and roofs, tested on five sample footprints.
5. **Nature and ground:** trees, palms, grass, paving, street furniture.
6. **References:** review `refs/`, write short modeling notes per building, list gaps.

The lead merges and hands out the next wave. It doesn't do the building work itself, and there should always be several agents running while independent work remains.

Shared rules:

- **Coordinates:** meters, origin at Tower Hall (37.3352426, -121.8832480), +X east, +Y up, -Z north. One conversion function, used everywhere.
- **Building manifest:** one entry per building with a stable ID (the OSM ID), name, footprint, height, material, collision shape, optional hand-made model path, and data sources used. If a model path exists it replaces the generated building.
- **Folder ownership:** each agent owns its folders. Changes to shared types go through the lead.
- **Repeatable data:** raw data in, game files out, one command, same result every time. Never edit generated files by hand.
- **`CLAUDE.md`:** these rules, the commands, and how to run the checks.

## Suggested tracks

Change the split if you have a better one.

1. **Geodata:** terrain, heights, trees, paths, lawns and the manifest.
2. **Buildings:** a procedural facade system with real window rhythm, floor lines, entrances, roofs and rooftop equipment. No plain boxes with a repeating window texture.
3. **Landmarks:** custom models, in this order: Tower Hall, the Olympic Black Power Statue (Tommie Smith and John Carlos, treated with respect: not climbable, not a joke), King Library, Student Union, Event Center, Campus Village, Clark Hall. Study several references before modeling each one.
4. **Nature and ground:** trees that match San José species, palms, grass, paving, curbs, stairs, ramps and street furniture.
5. **Light and rendering:** sky, sun at San José's real position, shadows, ambient occlusion, reflections, color grading, night lighting, quality levels.
6. **Player:** movement, camera, collision, stairs, animation, and at least one faster way to get around. Keyboard, controller and touch.
7. **Game:** see below.
8. **Performance:** streaming, level of detail, instancing, compression, load time.
9. **Critic:** builds nothing. Plays the game, takes screenshots, compares them to real references, and sends work back.

10. **Interiors:** see below.

**Blender and the GPU**
- Use Blender headless through Python scripts for landmarks, hero props, interiors and light baking. Keep the scripts and `.blend` files in the repo and export compressed GLB. Generate regular buildings in code.
- If Blender isn't installed, ask Kyle to install it and work on everything else in the meantime.
- This PC should have an RTX 4090. Confirm it, then use it for Cycles baking and browser screenshots. One agent uses the GPU at a time.
- Don't bake light until a building's shape is final. Baked light must still work with the day and night settings.
- Never judge performance on the 4090. The finished game must run on ordinary laptops.

## Interiors

Read `docs/INTERIORS.md` first. It lists what is known about each building and sorts them into tiers.

- **Tier 1, real interiors:** Student Union, King Library, Morris Dailey Auditorium, Event Center, Spartan Recreation and Aquatic Center. Build them in that order.
- **Tier 2, real lobby and shared spaces plus one sample room:** the residence halls, the Interdisciplinary Science Building, Hammer Theatre.
- **Tier 3, built from a kit:** every other academic building gets a believable lobby, hallways, stairs and a few classrooms. Build one good kit with variations. Mark these `approximate` in the manifest and never present them as accurate.

Rules
- Finish one interior to final quality before starting the next. The Student Union comes first because it has the best floor plan.
- Interiors load when the player gets close to a door and unload after they leave. They must not slow down the outdoor campus.
- Interior walls, floors and windows must line up with the outside of the building. If a floor plan disagrees with the footprint, the footprint wins.
- Every open door leads somewhere real. Doors to unfinished spaces are visibly closed.
- Model only spaces the public or ordinary students can use. Leave out staff-only, mechanical and security areas, and never show real residents' rooms or names.
- Run `python tools/fetch_refs.py` first. It downloads reference photos and floor plans into `refs/<building>/` and logs each source in `refs/index.csv`. Open the images and look at them before modeling. If some links fail, move on and list them for Kyle to save by hand. Add new sources to the script as you find them.
- Take screenshots of the 3D tours and videos for reference if that helps, and keep them in `refs/` too.
- Study the references, then model from scratch. Don't extract geometry or textures from the 3D tours, and don't copy the library's artwork.
- Follow up the leads at the end of `docs/INTERIORS.md` and add what you find.

## The game

Exploration has to feel good on its own first. After that, invent something worth coming back for that could only happen at SJSU. Prototype at least three different ideas cheaply, play them, keep the best one and cut the rest. One great loop beats ten thin ones.

Design movement and state so multiplayer can be added. Build it only after the solo version is good.

## Order of work

1. **Foundation:** the first wave above, merged so the player can walk around real terrain and simple buildings.
2. **One perfect corner:** take Tower Hall and its lawn to final quality. This sets the visual bar and the performance budget. Don't scale out until the critic passes it.
3. **Whole campus:** all tracks in parallel, held to that bar.
4. **Game:** prototypes, then the chosen loop.
5. **Interiors:** tier 1, then 2, then 3. Reference work can start earlier, but no interior ships before the outdoor campus passes the critic.
6. **Polish:** loading, sound, menus, settings, mobile, bugs.

Keep the main branch playable at all times. Commit often with short, direct messages and no co-author trailers.

## Check your work

Passing tests is not proof that it looks right. Every round:

- Run it in a real browser and screenshot 12 fixed viewpoints, including Tower Hall lawn, the statue, 4th and San Fernando, the Student Union, 7th Street paseo and Campus Village, at noon, golden hour and night.
- Open the screenshots and look at them. Fix floating objects, buried doors, flickering surfaces, visible tiling, wrong scale and dead-looking areas.
- Run a scripted player along the main paths and into walls. It must not get stuck, fall through or walk through buildings.
- Compare building positions and heights to the source data and report the errors.

## Definition of done

- Main campus is fully walkable, with the surrounding blocks as believable backdrop.
- All seven landmarks are recognizable without a label.
- 60 fps at 1080p on a MacBook Air (16 GB) at medium settings, and 30 fps on a recent phone. If you can't test on the real device, say so and report what you measured instead.
- Walking within 10 seconds on a 50 Mbps connection. The rest streams in.
- No console errors in current Chrome, Safari or Firefox. Say which ones you tested.
- All five tier 1 interiors are walkable, connect to the outside, and hold the same frame rate targets. Tier 2 and 3 are listed as done, approximate or not started.
- One complete game loop that a new player understands without instructions.
- A new hand-made building can be added by dropping in a GLB and editing one manifest entry, with steps in `docs/ADD_A_BUILDING.md`.
- `docs/CAPTURE_LIST.md` tells Kyle exactly which photos would improve the result most, ranked, with where to stand. Cover interiors too, starting with the academic buildings that have no references.

## Final report

Short: how to run it, what works, what is weak or faked, what you couldn't verify, measured performance, and the next three things to do. Be blunt about anything that doesn't look good.
