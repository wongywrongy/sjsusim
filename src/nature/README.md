# Nature and ground

Ground, grass and street furniture. Trees live in `src/nature/trees/` and belong to the Trees track.

## Try it

The shared dev server serves the lab: http://127.0.0.1:45170/labs/nature/

| Parameter | Meaning |
|---|---|
| `pos=x,z` or `pos=x,y,z` | where the camera stands (a `y` near the ground stands the player on it) |
| `look=yaw,pitch` | degrees; yaw 0 is north, 90 east |
| `time=12` | hour of the day |
| `quality=low\|medium\|high` | needs a page load |
| `radius=250`, `center=x,z` | how much of the map is drawn; `radius=0` draws all of it |
| `context=0` | hide the plain building boxes (do this when reading numbers) |
| `gm=127` | ground material feature bits (1 textures, 2 normals, 4 anti-tiling, 8 joints, 16 lawn, 32 water, 64 colour drift) |
| `grass=0`, `furniture=0` | switch a part off |
| `baked=0` | build the ground in the page instead of loading the one built ahead of time |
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

**The ground is built ahead of time.** `npx tsx labs/nature/tools/build-ground.ts` runs the steps above in Node and
writes `public/models/nature/ground/`: `ground.json` and one deflated file per chunk (`ground/pack.ts`; positions on a
4 mm grid, about 1.3 MB for the whole map). The game loads the chunks within 150 m of the player before it starts
and the others behind the first frame; `whenGround()` resolves when all of them are in. Run the tool again after a
change to the data files, the street outline (`src/streets/surface.ts`) or the builder; `--check` says whether the
shipped ground is current. If `ground.json` is missing or the sizes of the data files it records have changed, the
game warns and builds the ground in the page (seconds on the main thread). `ground/input.ts` is the one place that
turns the data files into builder input, for both ways.

**Terrain patches and props.** Rings in `structures.json` `terrain` (pool beds, sunken courts) keep their heights
through the blur and get 1 m cells along their edges, where the mesh is the terrain grid itself. Around the props in
`KEEP_AT_PROPS` (the statue) the lawn follows the terrain within 4 cm.

**The terrain is blurred before draping** (`Terrain.smoothed`, 3.5 m): see the comment there. The drawn ground
therefore differs from the raw lidar grid, and from `ctx.groundAt`, by 4 cm at the median, 13 cm at the 90th
percentile and 30 cm at the 99th. Anything that stands on the ground should ask `whenGround()`.

Checks: `npx vitest run src/nature`, and `npx tsx labs/nature/tools/ground-report.ts` (areas, triangle counts, open
edges, a plan picture in `.tmp/nature/ground.png`; `--bumpy` for the test hills).

## Worn ground at the Student Union corner (`?corner=1`)

`wear/` adds dirt, cracks, worn lanes, spilled bark, puddles and litter inside x 165..255, z -155..-70. It is off by default and
never on at low quality; then the ground's shader is the plain one. `wear/shader.ts` goes into the ground material as a second layer
(`setGroundWear` in `ground/layer.ts`), `wear/decals.ts` draws all marks as one mesh, `wear/steps.ts` gives the south steps level treads.

Rebuild in this order (Python from the repo root with `.venv/Scripts/python.exe -m`):
`labs/nature/tools/build-ground.ts`, `wear-classes.ts`, `pipeline.wear.surface`, `build-wear.ts`, `wear-heights.ts`,
`pipeline.wear.masks`, `.plants`, `.detail`, `.decals` (needs the leaf photos), `.scatter`, `node labs/nature/tools/wear-mirror.mjs` (what the puddles mirror, taken in the game), then
`node pipeline/city_photo/pack.mjs data/cache/wear public/textures/nature/wear '["mask_a.ktx2", ...]'` with the names of the files to pack.

## Rebuilding the assets

| What | Command | Notes |
|---|---|---|
| Ground mesh | `npx tsx labs/nature/tools/build-ground.ts` | about 6 s; writes `public/models/nature/ground/`; same bytes every run; `--check`, `--measure` |
| Ground textures | `node labs/nature/tools/build-textures.mjs` | downloads the six CC0 sources to `.tmp/nature/dl/` and writes `public/textures/nature/ground/` |
| Furniture models | `node tools/blender.mjs blender/nature/furniture/build_furniture.py` | about 2 s on the CPU; writes the 12 GLBs and `furniture.json`; same bytes every run |
| Furniture previews | `node tools/blender.mjs --gpu blender/nature/furniture/render_preview.py` | PNGs in `.tmp/nature/furniture/` |

Credits: `credits/nature.md`.
