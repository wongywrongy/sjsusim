# Budgets and asset tools

`budgets.json` is the source of truth; this table is a copy for reading. MB = 1,000,000 bytes.
Never judge by frame rate on the RTX 4090. Compare these numbers instead.

## Budgets

| Per frame or per session | Low: phone, 720p, 30 fps | Medium: MacBook Air, 1080p, 60 fps | High: desktop GPU, 1440p | How to read it |
|---|---|---|---|---|
| Draw calls, every pass | 250 | **600** | 1,400 | `window.__stats.calls` |
| Triangles, every pass | 0.5 M | **1.8 M** | 5 M | `window.__stats.triangles` |
| Simulation, all of `step()` | 4 ms | **3 ms** | 3 ms | `performance.now()` around `step()` |
| Texture memory, shadow maps included | 120 MB | **400 MB** | 900 MB | `node tools/assets/check.mjs` |
| Geometry memory | 70 MB | **180 MB** | 400 MB | sum of buffer sizes |
| Download before the player can walk | 8 MB | **15 MB** | 20 MB | `node tools/assets/measure-load.mjs` |
| Download after seeing the whole campus | 50 MB | **120 MB** | 220 MB | same, with `--tour` |

"Every pass" means shadows count: an object seen by the camera and two shadow cascades costs three times its triangles
and three draw calls. Why each limit is what it is: the `why` lines in `budgets.json`.

**Held back for people and cars.** Nobody may use the "people + cars" share yet. So the campus without them has to stay
under 500 draw calls, 1.5 M triangles, 360 MB of textures and 165 MB of geometry at medium (low: 215, 0.4 M, 107 MB,
65 MB).

### Your share at medium

| Track | Draw calls | Triangles | Textures | Geometry | Before walking | Total download |
|---|---|---|---|---|---|---|
| Generated buildings (tiles) | 150 | 500 k | facade kit: 45 MB | 75 MB | 3.5 MB + 1.5 MB facade textures | 20 MB + 6 MB |
| Landmarks, hero props and interiors, all together | 90 | 300 k | 120 MB | 38 MB | 2.5 MB | 44 MB |
| Nature and furniture | 120 | 430 k | 50 MB | 20 MB | 1.2 MB | 15 MB |
| Ground | 30 | 120 k | 65 MB | 12 MB | 2.5 MB | 6 MB |
| Light (sky, post, shadow maps) | 20 | 5 k | 50 MB | | 0.4 MB | 2 MB |
| Ride and player | 35 | 70 k | 15 MB | 6 MB | 0.4 MB | 5 MB |
| **People + cars (held back)** | 100 | 300 k | 40 MB | 15 MB | none: they arrive after the start | 12 MB |
| Game | 25 | 25 k | | | | |
| Backdrop | 10 | 30 k | 15 MB | 4 MB | | 5 MB |
| Code | | | | | 1 MB | 2 MB |
| Terrain, manifest, other JSON | | | | | 2 MB | 3 MB |
| Reserve (ask the lead) | 20 | 20 k | | 10 MB | | |

Low and high shares are in `budgets.json` under `limits.<name>.share`.

### Where a MacBook Air frame goes (16.7 ms of main thread)

| Draw calls | `step()` | `update()` | Loading | Left for the browser and bad luck |
|---|---|---|---|---|
| 5.5 ms for 600 | 3 ms | 2 ms | 2 ms | about 4 ms |

`step()` splits into 0.6 ms for the ride and the player, 1.5 ms held back for people and cars, 0.5 ms for the game and
0.4 ms in reserve. A phone draws 30 frames a second, so its 4 ms cover two ticks: 2 ms each. These are estimates for a
laptop nobody here has measured yet.

### Limits per file

| File | Triangles | Size | Draws (primitives) | Largest texture |
|---|---|---|---|---|
| `models/landmarks/<name>.glb` | 200 k | 6 MB | 12 | 2048 px |
| `models/landmarks/<name>_lod1.glb` | 15 k | 1 MB | 4 | 1024 px |
| Trees and plants: lod0 / `_lod1` / `_lod2` | 15 k / 3 k / 300 | 1.5 / 0.4 / 0.1 MB | 2 / 2 / 1 | 2048 / 1024 / 1024 px |
| Furniture: lod0 / `_lod1` | 5 k / 800 | 0.3 / 0.05 MB | 3 / 2 | 1024 / 512 px |
| Ride: lod0 / `_lod1` | 30 k / 3 k | 1.5 / 0.2 MB | 6 / 2 | 1024 / 512 px |
| Any other model: lod0 / `_lod1` | 50 k / 5 k | 2 / 0.5 MB | 8 / 3 | 2048 / 1024 px |
| Tiling textures | | 0.7 MB at 1k, 0.2 MB at 512 | | 1024 px (`_2k` files for high only) |

### What saves the most

- **Draw calls:** one primitive per material. Share materials, put small colour differences in vertex colours, instance
  anything that repeats. A building made of 40 objects with 12 materials should export as 12 primitives.
- **Texture memory:** size is what counts, not file size. 2048 px costs 22 MB as WebP, JPG or PNG and 3 to 6 MB as KTX2.
- **Shadows:** small things (leaves far away, window frames, bolts) should not cast. Set `castShadow = false`.
- **Download:** ship meshopt-compressed GLBs and WebP or KTX2 textures. `optimize.mjs` does both.
