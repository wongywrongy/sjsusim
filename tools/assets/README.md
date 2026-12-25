# Budgets and asset tools

`budgets.json` is the source of truth; this table is a copy for reading. MB = 1,000,000 bytes.
Never judge by frame rate on the RTX 4090. Compare these numbers instead.

## Budgets

| Per frame or per session | Low: phone, 720p, 30 fps | Medium: MacBook Air, 1080p, 60 fps | High: desktop GPU, 1440p | How to read it |
|---|---|---|---|---|
| Draw calls, every pass | 250 | **600** | 1,400 | `window.__stats.calls` |
| Triangles, every pass | 0.5 M | **1.8 M** | 6 M | `window.__stats.triangles` |
| Simulation, all of `step()` | 4 ms | **3 ms** | 3 ms | `performance.now()` around `step()` |
| Texture memory, shadow maps included | 120 MB | **700 MB** | 3,000 MB | `node tools/assets/check.mjs` |
| Geometry memory | 70 MB | **240 MB** | 800 MB | sum of buffer sizes |

"Every pass" means shadows count: an object seen by the camera and two shadow cascades costs three times its triangles
and three draw calls. Why each limit is what it is: the `why` lines in `budgets.json`.

Download size and loading time are not limits (owner, 25 December). Expected sizes are under `information` in
`budgets.json`; going over them fails nothing. Use 2K textures where a surface is seen up close.

**People and cars.** The People track may use up to 70% of the "people + cars" share; the rest is held back for cars. The
campus without them has to stay under the limit minus that share.

### Your share at medium, and textures at high

| Track | Draw calls | Triangles | Textures | Geometry | Textures at high |
|---|---|---|---|---|---|
| Generated buildings (tiles) | 150 | 500 k | facade kit: 45 MB | 90 MB | 200 MB |
| Landmarks, hero props and interiors, all together | 90 | 300 k | 230 MB | 55 MB | 1,000 MB |
| Surfaces (shared detail on every wall) | none | none | 60 MB | | 300 MB |
| Nature and furniture | 120 | 430 k | 140 MB | 35 MB | 600 MB |
| Ground | 30 | 120 k | 100 MB | 18 MB | 400 MB |
| Light (sky, post, shadow maps) | 20 | 5 k | 50 MB | | 200 MB |
| Ride and player | 35 | 70 k | 15 MB | 6 MB | 50 MB |
| **People + cars** (people up to 70%) | 100 | 300 k | 45 MB | 18 MB | 200 MB |
| Game | 25 | 25 k | | | |
| Backdrop | 10 | 30 k | 15 MB | 5 MB | 50 MB |
| Reserve (ask the lead) | 20 | 20 k | | 13 MB | |

At high, triangles go to nature (1.95 M), generated buildings (1.3 M), landmarks (1 M) and ground (0.5 M).
Low and high shares are in `budgets.json` under `limits.<name>.share`.

**One interior** (only one is loaded near the player) may use 150 draw calls, 300 k triangles and 100 MB of textures at medium.
Draws and triangles come from what the outdoor world saves while you are inside, textures from the landmarks' share.

Sound is the same at every level: 3.2 MB of files, 0.4 MB of map data, at most 55 MB decoded in main memory (49 to 52 MB
measured) and 0.05 ms of `update()` per frame (0.02 ms measured).

### Where a MacBook Air frame goes (16.7 ms of main thread)

| Draw calls | `step()` | `update()` | Loading | Left for the browser and bad luck |
|---|---|---|---|---|
| 5.5 ms for 600 | 3 ms | 2 ms | 2 ms | about 4 ms |

`step()` splits into 0.6 ms for the ride and the player, 1.5 ms held back for people and cars, 0.5 ms for the game and
0.4 ms in reserve. A phone draws 30 frames a second, so its 4 ms cover two ticks: 2 ms each. These are estimates for a
laptop nobody here has measured yet.

### Limits per file

| File | Triangles | Usual size (no limit) | Draws (primitives) | Largest texture |
|---|---|---|---|---|
| `models/landmarks/<name>.glb` | 200 k | 6 MB | 12 | 4096 px, but 2048 is plenty |
| `models/landmarks/<name>_lod1.glb` | 15 k | 1 MB | 4 | 1024 px |
| Trees and plants: lod0 / `_lod1` / `_lod2` | 40 k / 3 k / 300 | 1.5 / 0.4 / 0.1 MB | 2 / 2 / 1 | 2048 px each |
| Furniture: lod0 / `_lod1` | 5 k / 800 | 0.3 / 0.05 MB | 3 / 2 | 1024 / 512 px |
| Ride: lod0 / `_lod1` | 30 k / 3 k | 1.5 / 0.2 MB | 6 / 2 | 1024 / 512 px |
| People, all detail levels in one file | 30 k | 1.2 MB | 4 | 2048 px, 8 MB on the GPU |
| Interiors, per file | 100 k | 3 MB | 12 | 2048 px |
| Interior kits (`*_kit.glb`) | 100 k | 3 MB | no limit: a room uses a few parts | 2048 px |
| Any other model: lod0 / `_lod1` | 50 k / 5 k | 2 / 0.5 MB | 8 / 4 | 2048 / 1024 px |
| Tiling textures | | 1.6 MB at 2k, 0.7 MB at 1k | | 2048 px |

### What saves the most

- **Draw calls:** one primitive per material. Share materials, put small colour differences in vertex colours, instance
  anything that repeats. A building made of 40 objects with 12 materials should export as 12 primitives.
- **Texture memory:** pixels count, not file size. 2048 px costs 22 MB as WebP, JPG or PNG and 5.6 MB as KTX2.
- **Shadows:** small things (leaves far away, window frames, bolts) should not cast. Set `castShadow = false`.
- **Download:** ship meshopt-compressed GLBs with WebP textures. `gpu-models.mjs` turns the textures into KTX2 for the
  game, at their own size and full quality.

## Commands

| Command | |
|---|---|
| `npx tsx tools/assets/build-tiles.ts` | building tiles into `public/data/tiles/`. `--check` changes nothing and exits 1 if they are out of date, `--twice` compares two builds |
| `node tools/assets/check.mjs [folder or file]` | every GLB and texture in `public/` against the limits per file. `--all` lists every file, `--json` is for scripts. Exits 1 if something is over |
| `node tools/assets/gpu-models.mjs` | the KTX2 versions of all models that the game loads, into `public/models/gpu/` (part of `npm run data` and of the build). A changed building takes seconds |
| `node tools/assets/optimize.mjs in.glb out.glb` | meshopt, smaller pictures, KTX2 or WebP. Without an output file it only says what it would save; `--write` replaces the file |
| `node tools/assets/measure-sum.mjs` | **the whole game against the limits**: `dist/` at the 12 fixed viewpoints, inside the five interiors and once around campus. One table: draws, triangles, texture and geometry MB, and who draws most. `--build` makes a build of its own first, `--quality high`, `--time 22`, `--only clark_hall`, `--no-tour` |
| `node tools/assets/measure-load.mjs` | production build behind a 50 Mbps line with the CPU slowed 4x: bytes and seconds until the player can walk. `--tour` adds up the whole campus |
| `node labs/perf/run.mjs [--full]` | a fast run across campus: draw calls, triangles, memory, main-thread time (`--cpu 4` slows it like a laptop), missing buildings with `--holes` |

The last two open Chrome under the `gpu` lock. They report no frame rate, because it would be the RTX 4090's. Nobody has
measured a real MacBook Air yet.

### The optimizer

`--texture 1024` limits the longest side, `--format webp` downloads faster but needs four times the GPU memory of KTX2.
Node names, empty nodes, custom properties and second UV sets stay. Nodes named `door_...` keep their hinge; name others
that turn with `--pivots "door_|lid_"`. It compares the result with the original (names, triangles, bounds) and writes
nothing if they differ. It does not make `_lod1` files.
