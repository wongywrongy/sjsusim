# Facade kit

Turns a manifest entry (footprint, height, roof, material and style keys, optional `facade` spec) into a building:
walls that follow the real outline, bays with a window rhythm, floor lines, a distinct ground floor, entrances,
a roof with eaves or a parapet, and rooftop equipment. Every building that has no hand-made model comes from here.

| Part | Where | Needs |
|---|---|---|
| Generator (`buildFacade`, doors as data) | `src/facade/index.ts`, `src/facade/core/` | nothing: plain TypeScript, runs in Node and the browser |
| Street side of each building | `src/facade/street.ts` | nothing |
| Materials | `src/facade/materials.ts`, `src/facade/textures.ts` | three.js |
| Meshes and batches | `src/facade/three/adapter.ts` | three.js |
| GameSystem | `src/facade/system.ts` | three.js |
| Lab | `labs/facade/` | the dev server |

`src/facade/core/` must stay free of three.js, the DOM, `Math.random()` and the clock: the streaming track runs it
in Node to bake tiles, and a test checks it.

## Use

```ts
import { buildFacade } from 'src/facade/index';
import { FacadeMaterials } from 'src/facade/materials';
import { FacadeBatch, facadeToGroup } from 'src/facade/three/adapter';

const result = buildFacade(entry, { lod: 0 });              // FacadeResult of shared/types.ts
const materials = new FacadeMaterials({ quality: 'medium' });
void materials.load();

// one building
const group = facadeToGroup(result, materials.get);
group.position.set(entry.anchor[0], entry.baseY, entry.anchor[2]);

// many buildings, one draw per material family
const batch = new FacadeBatch();
for (const e of entries) batch.add(buildFacade(e, { lod: 1 }), e.anchor[0], e.baseY, e.anchor[2], gain, random);
scene.add(batch.toGroup(materials.get));

// or the whole manifest as a GameSystem
import { createFacadeSystem } from 'src/facade/system';
startApp({ replace: { 'buildings-placeholder': createFacadeSystem() } });
```

## The generator

### `buildFacade(entry, options): FacadeResult`

Same input, same output, whatever was built before. Never throws: a footprint that cannot be used gives an empty
result. `buildFacadeDetailed` returns the same mesh plus `stats`: `style` (the preset it resolved to), `detail`,
`budget`, `dropped` (zero-area triangles removed, 0 on the whole manifest), `flipped` (triangles found wound against
their normal and turned round; a handful on three buildings with spikes in the outline) and `volumes`.

| Option | |
|---|---|
| `lod` | 0 full detail, 1 the same silhouette with windows flattened into the wall plane, 2 massing and roof only |
| `seed` | Default: a hash of the entry id. The same seed gives the same building |
| `frontDir` | Unit vector on the ground from the building toward its street. Without it the front is guessed from the outline. `streetHints(entries, paths)` computes it for a whole manifest from `paths.json` |
| `doors` | This building's records from `public/data/nav/doors.json`. See "Doors" |
| `doorways` | `'leaf'` (default): closed doors merged into the mesh. `'dark'`: no leaves, a dark lobby behind each doorway. `'open'`: no leaves and nothing behind, for a building whose interior is drawn |
| `groundAt` | `(x, z) => height` in world coordinates, the game's `ctx.groundAt`. See "Walls go into the ground" |

Pass the same `seed`, `frontDir` and `doors` to every lod and to the door functions, or they will not agree.
The shared type `BuildFacade` only lists `lod` and `seed`; `FacadeOptions` is a superset.

### What comes out

- Positions are relative to the entry's `anchor`, in meters, +Y up, with y = 0 at `baseY`. Place the mesh at
  `(anchor[0], baseY, anchor[2])`.
- One `MeshPart` per material key. Normals are unit length and face out; triangles are wound to match.
- `uvs` are in meters: u runs along the wall (continuous around a ring), v is the height above the base. Roofs use
  the ground plane, or the slope on a pitched roof. Textures are scaled by their real size in the material library.
- `ao` is baked per vertex, 0..1: darker at the ground line, under eaves and balconies, in inside corners and window
  reveals.
- Glass (`glass*` keys): the uv is laid out so the shader can find a room behind each pane. Rooms are `ROOM` (4 m)
  wide cells in u and one cell per storey in v, with the ceiling on a cell line.
- `garage_void`: one uv cell per bay and level; the shader draws the deck edge, the far side and the lamps.

### Detail levels and budgets

Each preset has a triangle budget at lod 0 (table below). The opening detail is stepped down until the building
fits: 3 full frames, sills and returns; 2 no returns or sill boxes; 1 glass and thin bars; 0 flush panes in a cut
wall; -1 also no thin bands, pilasters or corner boards and plain balconies; -2 the wall is left whole and the panes
are laid 3 cm in front of it (the glass material has a polygon offset for that). lod 1 starts at 0 and steps down
while it is above half the budget. lod 2 has no openings: walls, roof, an invented penthouse, the masts.

### How a building is put together

clean the outline -> volumes -> storeys -> wall runs -> bays -> openings (this is the plan, the same for every lod)
-> emit. Things worth knowing:

- **Volumes.** The footprint is the main volume; each of `entry.parts` becomes one of its own. A part standing on
  another starts at that one's roof. Small high parts are roof boxes (plain boxes), very thin ones masts.
- **Heights.** `height` is the eave of a pitched roof. For a flat roof measured by lidar it is the most common roof
  level, so the deck lies at `height` and the parapet (1 m at most) stands above it. For other sources the top of
  the wall is `height`.
- **Shared walls.** Where a taller volume rises beside a lower one, its wall begins on the lower one's roof deck, and
  the lower one has neither wall nor parapet on that line. Two volumes of the same height share no wall at all.
- **Storeys.** From `levels` when it fits the height, else from the preset's storey height. A FacadeSpec `storeys`
  counts on the main body: a lift block or a part that stands higher gets no extra rows of windows above it.
- **Houses.** A house on a base stands on a low plinth and its door is up a step; a low house gets one storey
  however high its roof was measured.
- **Roofs.** Flat with parapet and coping, gabled, hipped, pyramidal, shed, from `entry.roof`. A pitched roof is one
  height field over the outline, with eaves, fascia and soffit. Unknown shapes become flat or hipped by size.
- **Rooftop.** Seeded equipment behind the parapet of a flat roof: air handlers, fans, ducts, vents, a penthouse on
  large blocks, light poles on a garage's top deck unless lidar already found masts.

### Walls go into the ground

`baseY` is the median ground height along the outline, so on a slope the ground lies lower along some walls (3.8 m at
most in this data). Every wall that stands on the ground therefore continues below y = 0, in the base material:

- with `groundAt`: down to `FOOT_MARGIN` (0.5 m) under the lowest ground along that wall, sampled every 2 m;
- without it: `FOOT_DEPTH` (4.5 m) under the base.

Bounding boxes therefore reach below the base. Porches, steps and canopy posts still stand at the base height, and
where the ground is higher than the base a door is partly buried: neither can be fixed from here.

## Doors

The entrances are data as well as geometry, so the walk graph, an interior and the facade mean the same doorway.

| Function | |
|---|---|
| `facadeDoors(entry, opts)` | The building's entrances as `DoorLink` records (`shared/types.ts`): world position on the outline in the middle of the doorway, bearing you face walking out, clear width |
| `facadeDoorsDetailed(entry, opts)` | The same, plus `unplaced`: records of `opts.doors` no wall could take, each with the reason |
| `doorLeaves(entry, opts)` | Every door leaf as its own small mesh with hinge position, swing axis, width and height, for a caller that hides or opens them. Build the facade with `doorways: 'dark'` or `'open'` then |
| `doorsByBuilding(file)` | `doors.json` as parsed -> `Map<building id, DoorLink[]>` |
| `manifestDoors(entries, { fronts, doors })` | The entrances of every generated building |

Where the entrances come from, in this order:

1. `opts.doors` (`public/data/nav/doors.json`). Each record is cut into the nearest wall that faces its bearing,
   within 3 m, exactly where the record has it; the published position is that point on the outline. A record
   at least 2.7 m wide becomes a glazed lobby front, 1.5 m two leaves, less one leaf; a FacadeSpec entrance within
   3 m on the same wall lends its kind. Near the end of a wall a door is narrowed, not moved. When a building has
   records, the kit adds no entrances of its own.
2. `entry.facade.entrances`, at `along` (0..1 from left to right seen from outside, measured over the whole outline
   on that side).
3. The kit's own rule: the longest street-facing walls, middle bay; a house gets one door and its porch.

Ids: a record keeps its id. The kit's own doors are `<building id>:<n>`, counted by volume, wall and position, and
skipping ids the records use. Sheds without a person door and canopies have no entrance.

**Parking garages.** A record 2.5 m wide or more is a driveway: a bay of its own, open to the ground, as wide as the
record says, with a column on each side. Narrower records are doors for people, in a stair tower wall or in a strip
of solid wall between the bays. Any number per wall. With no driveway among the records, FacadeSpec entrances of
kind `garage` are used the same way; with neither, the middle bay of the street side is the way in. Stair towers
keep clear of driveways.

The data changes often, so measure rather than trust a number here: `facadeDoorsDetailed(entry, opts).unplaced`
lists every record that found no wall, with the reason. When this was written, every record on a generated building
was placed, at a mean of 3 cm from where the file has it; the largest error, 1.85 m, is a garage record that sits
exactly on a wall corner. A record more than 3 m from the outline is reported and not placed.

## Style keys

`entry.material.style` picks the preset. Known keys:

| Key | What you get | Budget |
|---|---|---|
| `academic` | Mid-century concrete classroom block: expressed frame, ribbon windows, glazed lobby, penthouse | 40,000 |
| `academic_brick` | Brick academic: punched windows with sills and lintels, belt course, cornice (also `academic` on a `brick*` wall) | 40,000 |
| `academic_historic` | Spanish revival: stucco, deep punched windows, tile pent roof, arcade-like ground floor | 40,000 |
| `academic_modern` | Curtain wall bands, metal panels, thin frames | 40,000 |
| `dormitory` | Stacked punched windows, plain base, lobby | 40,000 |
| `civic` | Tall storeys, pilasters, cornice | 40,000 |
| `stadium` | Blank high walls, service doors | 40,000 |
| `parking_garage` | Open decks: columns and spandrels around dark openings, a ramp suggested by sloped spandrels, stair towers, driveways | 40,000 |
| `highrise` | Tall residential tower: balconies, ribbon or punched windows, glazed lobby | 40,000 |
| `apartment` | Multi-storey stucco block with balconies | 12,000 to 40,000 by size |
| `commercial` | Single-storey storefront glazing with bulkhead, sign band, awnings; plain upper floors | 12,000 to 40,000 by size |
| `church` | Tall nave windows, gabled roof, porch | 20,000 |
| `industrial` | Metal walls, roll-up doors, few windows | 20,000 |
| `house` | Wood-sided or stucco house: gabled or hipped roof, porch, chimney, corner boards, a seeded paint colour | 5,000 |
| `shed` | Garden shed or garage with a garage door | 1,500 |
| `canopy` | A slab on posts (`building=roof`, carports) | 1,500 |
| `kiosk` | Small booth with a serving window | 1,500 |

Other spellings land on a preset (`classroom`, `dorm`, `parking`, `tower`, `apartments`, `retail`, `office`,
`warehouse`, `detached`, `bungalow`, `garage`, `carport`...; the list is `ALIASES` in `core/styles.ts`). A key nobody
knows, or none, is classified from `kind`, `campus`, footprint area and height (`classify`). A key that contradicts
the size is corrected: a `house` over 600 m2 or 14 m becomes an apartment block, one under 28 m2 a shed, a
`parking_garage` under 300 m2 a shed, a `shed` over 220 m2 commercial, anything 45 m high a highrise.
`resolveStyleKey(entry, dims)` tells which preset an entry gets.

### Adding a style

1. Add the key to `StyleKey` and `STYLE_KEYS` in `core/styles.ts`, and spellings to `ALIASES`.
2. Add a preset to `PRESETS`: start from `base(key, entry)` and set what differs. A preset is numbers and material
   keys only: storey heights, bay width, the window kit (`win`, `groundWin`), `door`, and the optional
   `pilaster`, `belt`, `eyebrow`, `cornice`, `waterTable`, `balcony`, `storefront`, `porch`, `pent`, plus `budget`.
3. If the look needs geometry no emitter makes, add an emitter and call it from `emit()` in `core/build.ts`. Keep it
   a reader of the plan: anything that decides where something goes belongs in `core/plan.ts`, so every lod agrees.
4. Teach `classify` when to choose it, and `styleFromText` in `core/spec.ts` which words in a FacadeSpec mean it.
5. `npx vitest run src/facade`: the style test builds every key big, small and tall and checks the budget.

## Material keys

A material key (`entry.material.wall`, `.roof`, and everything the generator emits) maps to a colour, a roughness and
one of eleven families. A family is one three.js material, so a batch draws once per family present:
`brick, concrete, stucco, siding, shingle, tile, gravel, metal, paint, glass, void`.

- The table is `MATERIALS` in `core/palette.ts`; `materialDef(key)` answers for any key.
- `<key>#rrggbb` is that material in another colour (how a FacadeSpec colour arrives). `tintKey` and `mixKey` make
  such keys.
- An unknown key falls back by prefix (`brick*`, `stucco*`, `roof_tile*`, `glass*`...), then to plain concrete.
- `doorway_dark` is what shows through a doorway whose leaf someone else draws.

`FacadeMaterials`:

| | |
|---|---|
| `get(family)` | The material of a family |
| `load()` | Downloads the textures once. At high quality it resolves with the medium set; the 1024 px normal maps follow and `refined()` resolves when they are in |
| `setNight(0..1)` | Lit windows and parking decks fade in |
| `setSky(zenith, horizon, ground, gain)`, `setSkyFromTime(sunDir, night)` | What glass reflects when the scene has no environment map |
| `textureBytes`, `downloadBytes` | Memory on the GPU and bytes fetched, for the budget report |

Textures are five CC0 sets from Poly Haven (`credits/facade.md`), 1024 and 512 px. Siding, ribbed metal, gravel,
glass, the rooms behind the glass and the inside of the parking decks are shader code. Tiling is broken up by
stochastic sampling on brick, stucco and concrete, by tone variation in world space, and by a per-building
brightness (`gain` of `FacadeBatch.add`). To change or add a texture, edit the table in
`labs/facade/tools/fetch_textures.py` and run it; it rewrites `src/facade/textures.ts` and `credits/facade.md`.

| Quality | Loads | GPU | Download |
|---|---|---|---|
| low | 512 px colour | 7 MB | 0.25 MB |
| medium | 1024 px colour, 512 px normal and roughness | 35 MB | 1.45 MB |
| high | the medium set, then 1024 px normal and roughness | 56 MB | 1.45 MB before walking, 3.2 MB in all |

## FacadeSpec (`entry.facade`)

Where a spec says something, it wins over the preset. Nothing in a spec is trusted: numbers are range-checked,
colours parsed, unknown words ignored, and no spec can make the generator throw (a test feeds it rubbish).

| Field | Effect |
|---|---|
| `style` | A style key, or words ("concrete dormitory", "spanish revival"): picks the preset, and names the wall material when it is another kind than the manifest's. A garage or a canopy stays what it is |
| `wallColor`, `trimColor`, `roofColor` | Tint the wall, the trims that are not wall, and the roof |
| `storeys`, `storeyHeight`, `groundFloorHeight` | Storey count on the main body and heights |
| `windows` | `type`: `punched`, `ribbon`, `curtain` (ribbon from floor to ceiling), `slit`, `none`; `bay`, `width`, `height`, `sill`, `frameColor`, `glassTint` |
| `sides[]` | A rule for the walls facing `bearingDeg` (nearest side within 50 degrees): `blank`, or its own `windows` |
| `entrances[]` | `bearingDeg`, `along`, `width`, `kind`: `single`, `double`, `lobby` (glazed front with a canopy), `arcade` (set-back glazed bays), `garage` (roll-up door; on a parking garage a driveway) |
| `features[]` | Free text. Words the kit acts on: balconies / no balconies, sunshades or eyebrows, pilasters / columns / piers / fins, cornice, belt course or spandrel bands, penthouse, rooftop equipment, awnings, chimney, no porch, clay tile or metal or shingle roof |

Read when present, though the shared type does not have them yet:

| Field | Effect |
|---|---|
| `sides[].wall` | Wall material of that side: a key of the library (`brick_buff`, `metal_panel`) or words (`brick`, `stucco`, `metal panel`, `concrete`) |
| `sides[].wallColor` | Its colour. Reveals, sills, pilasters, bands and balcony fronts made of the wall follow |
| `sides[].span` | `[from, to]`, 0..1 along that side, measured like an entrance's `along`. The rule then holds for the walls whose middle lies in that stretch, and is laid over the rule for the whole side: this is how two walls with the same bearing differ |
| `windows.group`, `windows.groupGap` | `group` windows side by side in each bay (2 = pairs), `groupGap` meters of wall between them (0.3) |
| `windows.through` | One strip of glass per bay through every storey instead of a window per storey |

Not modelled: anything else in `features` and in the `note` of a side (louvers, screens, drums, set-back ground
floors, letters), open galleries, and a wall that changes material part way along one straight run.

## three.js side

- `facadeToGroup(result, materials.get, opts)`: one mesh per family for one building.
- `FacadeBatch`: `add(result, x, y, z, gain, random)` any number of buildings, then `toGroup(material, opts)`;
  `stats` gives buildings, triangles, vertices, bytes and draws. Vertices are packed to 31 bytes. Free a group with
  `disposeFacadeGroup`.
- `createFacadeSystem(options)`: a `GameSystem`. The world is cut into square cells (`cell`, 96 m), one batch per
  cell; a cell is rebuilt at another lod when the camera crosses `lodDistance` ([150, 340] m), a few milliseconds per
  frame (`budgetMs`), nearest first. It reads `paths.json` for the street sides and `nav/doors.json` for the doors,
  passes `ctx.groundAt`, and follows `ctx.time` for night. `stats()` reports triangles, draws, geometry and texture
  bytes; `ready` resolves when everything shows the lod it should. The game itself draws buildings through
  `src/stream`, which bakes tiles from the same generator; this system is the direct way for labs and tools.

## Lab

The shared dev server serves it (see `CLAUDE.md`); `npx vite --config labs/facade/vite.config.ts` runs it alone on
port 5174.

- `/labs/facade/`: buildings side by side under sun and sky, orbit camera. Parameters (all optional):
  `set=five|styles|random|specs|demo`, `ids=w25774770,...`, `seed`, `n`, `lod=0|1|2`, `focus`, `az`, `el`, `dist`,
  `tx`, `ty`, `tz`, `fov`, `views=focus:az:el[:dist[:ty[:side]]],...` (several cameras in one picture; `el=eye`
  stands at eye height), `sun=bearing,elevation`, `night=0..1`, `q=low|medium|high`, `tex=0`, `env=1`, `merge=0`,
  `hints=0`, `doors=0`, `spec=0`, `ground=-3`, `hud=0`, `fig=0`, `wire=1`, `gap`, `row`. The list with explanations
  is at the top of `labs/facade/main.ts`. `window.__stats` holds triangles, draw calls, geometry and texture bytes.
- `/labs/facade/game.html`: the kit's GameSystem in the game, with the game's ground, light and URL parameters
  (`pos`, `look`, `time`), plus `cell`, `near`, `far`, `tex=0`.
- Pictures: `node tools/qa/shots.mjs <list.json> --out .tmp/facade/shots` (it queues for the GPU itself).
- `labs/facade/tools/make_fixture.py` writes `src/facade/fixtures/samples.json`, sixteen real footprints the lab and
  the tests fall back to when there is no manifest. `labs/facade/tools/fetch_textures.py` is described above.

## Checks

- `npx vitest run src/facade`: the contract on made-up outlines (array validity, determinism, outward normals, no
  degenerate triangles, closed roofs, uv in meters, walls into the ground, stacked parts), FacadeSpec handling,
  doors, and one pass over every building of the real manifest at three lods (no throw, valid arrays, budgets,
  position and height against the data, lod-to-lod outline, known materials, doors on the outline and placed where
  `doors.json` has them).
- `node tools/qa/check-facades.mjs --out .tmp/facade/qa`: QA's scan for loose parts and walls that end in the air.
