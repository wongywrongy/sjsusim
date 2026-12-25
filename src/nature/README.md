# Nature and ground

Ground, grass and street furniture. Trees live in `src/nature/trees/` and belong to the Trees track.

## Try it

The shared dev server serves the lab: http://127.0.0.1:5170/labs/nature/

| Parameter | Meaning |
|---|---|
| `pos=x,z` or `pos=x,y,z` | where the camera stands (a `y` near the ground stands the player on it) |
| `look=yaw,pitch` | degrees; yaw 0 is north, 90 east |
| `time=12` | hour of the day |
| `quality=low\|medium\|high` | needs a page load |
| `radius=250`, `center=x,z` | how much of the map is drawn; `radius=0` draws all of it |
| `context=0` | hide the plain building boxes (do this when reading numbers) |
| `gm=127` | ground material feature bits (1 textures, 2 normals, 4 anti-tiling, 8 joints, 16 lawn, 32 water, 64 colour drift) |
| `grass=0`, `furniture=0`, `marks=0` | switch a part off |
| `showcase=1` | one of each furniture model in a row on the lawn |
| `bumpy=1` | rolling test hills in place of the lidar terrain |
| `trees=1` | also run the Trees track's system, if it has one |

Screenshots: `node tools/qa/shots.mjs <list.json> --out .tmp/nature --sheet` (the page defines `window.__shot`).
Numbers: `window.__stats` and `window.__stats.nature`.

## How it plugs in

```ts
// src/app/systems.ts: replace createPlaceholderTerrain() with
() => import('../nature/system'),
```

`src/nature/system.ts` is `createNatureSystem()`: ground, then furniture, then grass. One part failing does not stop
the others. Each part is also a factory of its own in `src/nature/index.ts` (`createGroundSystem`,
`createFurnitureSystem`, `createGrassSystem`), and each loads its code only when it starts.

What other tracks import from `src/nature/index.ts`:

| Export | For |
|---|---|
| `whenGround()`, `currentGround()` | the height query of the drawn ground: `heightAt(x, z)`, `sample(x, z, hit)` with surface class, lawn edge weight and normal |
| `lampLights`, `loadLampLights(ctx)` | lamp head positions as a plain list (`{ id, x, y, z, groundY }`), for the Light track |
| `wind`, `windUniforms`, `WIND_GLSL` | one wind for grass and trees |
| `SURF`, `SURF_NAMES` | surface class ids |

## The ground

`ground/` turns `public/data/areas.json`, `paths.json`, `trees.json`, the manifest's footprints and the terrain into
meshes. No three.js until `view.ts`, so it runs in Node (tests, report tool) and could run in a worker.

1. `classify.ts`: features to layers in priority order (building slab, steps, water, coping, streets, parking,
   curbs, brick, plates, concrete, asphalt, courts, soil, gardens, lawns, paving halos, sidewalks, mulch, then the
   fills). Fill strips narrower than 1.5 m are paved over.
2. `drape.ts`: the map is cut into 256 m chunks (one draw call each) and those into cells where the terrain is
   planar within 0.15 m.
3. `partition.ts`: successive differences with clipper2-ts, in integer millimeters, so every point has exactly one
   surface. Polygons are clipped to the cells and made conforming.
4. `mesh.ts`: earcut, heights from the terrain, vertical faces where a lowered surface (street, parking, water)
   meets a higher one, tree wells, flights of steps with treads where the terrain rises.
5. `query.ts`: the height query, exact to the triangle.
6. `material.ts`: one material for every surface (see the comment at its top).

**The terrain is blurred before draping** (`Terrain.smoothed`, 3.5 m): see the comment there. The drawn ground
therefore differs from the raw lidar grid, and from `ctx.groundAt`, by 4 cm at the median, 13 cm at the 90th
percentile and 30 cm at the 99th. Anything that stands on the ground should ask `whenGround()`.

Checks: `npx vitest run src/nature`, and `npx tsx labs/nature/tools/ground-report.ts` (areas, triangle counts, open
edges, a plan picture in `.tmp/nature/ground.png`; `--bumpy` for the test hills).

## Rebuilding the assets

| What | Command | Notes |
|---|---|---|
| Ground textures | `node labs/nature/tools/build-textures.mjs` | downloads the six CC0 sources to `.tmp/nature/dl/` and writes `public/textures/nature/ground/` |
| Furniture models | `node tools/blender.mjs blender/nature/furniture/build_furniture.py` | about 2 s on the CPU; writes the 12 GLBs and `furniture.json`; same bytes every run |
| Furniture previews | `node tools/blender.mjs --gpu blender/nature/furniture/render_preview.py` | PNGs in `.tmp/nature/furniture/` |

Credits: `credits/nature.md`.
