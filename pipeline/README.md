# Geodata pipeline

Raw map data and lidar in, game files out. One command, same bytes every time.

```
npm run data                     # = python pipeline/run.py
```

| Command | What it does |
|---|---|
| `python pipeline/run.py` | Build `public/data/` from `data/raw/`, `data/derived/`, `data/building-specs/` and `data/overrides/`, validate, print SHA-256 hashes. Pure standard library: any Python 3.9+, no packages, no network. About 2 s. |
| `python pipeline/run.py --lidar` | First rebuild `data/derived/` from the LAZ tiles in `data/lidar/` (needs `.venv`), then build as above, then measure the result (`--fit`). About 45 s. Add `--pictures` for check pictures in `.tmp/geodata/`, `--reingest` to read the tiles again instead of the cache in `data/cache/lidar/`. |
| `python pipeline/run.py --fit` | Only measure `public/data/manifest.json` against the lidar roof surface and write `data/derived/reports/volume-fit.md` (needs `.venv`). |
| `python pipeline/run.py --check` | Only validate `public/data/` against `shared/types.ts`. |
| `python pipeline/run.py --hashes` | Print the SHA-256 of every file in `public/data/`. |
| `python pipeline/selftest.py` | Checks of the merge paths (specs, props, override rules, validator must-fail cases, the build without the `.npy` rasters) on made-up input in `.tmp/geodata/selftest/`. Touches nothing in `data/` or `public/`. |
| `python pipeline/fetch_relations.py` | One-off: the 26 building relations from Overpass into `data/raw/building_relations.json`. No-op if the file exists. |
| `python pipeline/fetch_lidar.py` | One-off: the four USGS tiles of `data/lidar_tiles.txt` (545 MB) into `data/lidar/` (ignored by git). Resumable. |
| `python pipeline/fetch_street_trees.py` | One-off: the City of San José street-tree inventory inside the world box into `data/raw/sanjose_street_trees.geojson`. `--force` downloads again. |

**`npm run data` needs `.venv`** (setup below): after this build it places the plants, and that step uses numpy.

`python pipeline/run.py` alone works on a fresh clone without the tiles and without `.venv`: what it needs from the
lidar stage is committed in `data/derived/` (`buildings.json`, `trees.json`, `statue.json`, `lidar_meta.json`, the
sidecars and `ground_1m.f32`). **The three `.npy` rasters are not in git** (49 MB, `data/derived/.gitignore`); the
plain build does not read them. To get them back on a clone, set up the lidar stage and run it. That is also all
`--lidar` and `--fit` need:

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r pipeline/requirements.txt
python pipeline/fetch_lidar.py          # 545 MB, once
python pipeline/run.py --lidar          # about 45 s; writes the same bytes on every run
```

On this machine the same tiles and the same OSM files give the same rasters, byte for byte, run after run
(`pipeline/requirements.txt` pins the library versions). Another machine may differ in the last bits; the committed
products (`buildings.json`, `trees.json`, `ground_1m.f32`) were made from this machine's rasters, and `--lidar`
rewrites them together with the rasters, so they always belong together. `--lidar` leaves a raster alone when its bytes did not change, so it can run while
a model build has the rasters open. If a raster did change and another program has it memory-mapped, Windows refuses
the write and the stage stops with a message: wait for that program and run again.

`npm run data` also starts the streaming track's `postdata` script (`tools/assets/build-tiles.ts`). It is not part of
this pipeline; `python pipeline/run.py` runs the pipeline alone.

**What the pipeline never does.** It writes only the named files directly in `public/data/` (`manifest.json`,
`terrain.json`, `terrain.bin`, `paths.json`, `areas.json`, `points.json`, `trees.json`, `props.json`) and never
deletes or rewrites anything else there: the subfolders `nav/`, `interiors/`, `tiles/` and `backdrop/` belong to
other tracks. Building and path ids are OSM ids (`w...`, `r...`) and stay the same as long as `data/raw/` does.

## Files

| Path | Role |
|---|---|
| `run.py` | Entry point. |
| `osm.py` | Reads `data/raw/*.json`, converts with `shared/coords.py`, assembles multipolygons. |
| `geom.py` | Small pure-Python polygon helpers. |
| `rules.py` | Every table and rule of thumb: storey heights, defaults, styles, materials, path widths, kinds, tree species keys. |
| `build.py` | Writes `public/data/` and the reports `heights.md` and `building-specs.md`. Merges `data/derived/` (lidar), `data/building-specs/` and `data/overrides/`. |
| `specs.py` | Hand-written mirror of `FacadeSpec`, `HeroProp` and the `model` block of `shared/types.ts`. |
| `validate.py` | Strict check of `public/data/` against `shared/types.ts`. Independent of `build.py`. |
| `selftest.py` | Self-test of the merge paths. |
| `lidar/` | The lidar stage (numpy, scipy, laspy, pyproj, shapely). Writes `data/derived/`. |

## Stages

**A. OpenStreetMap** (`osm.py`, `build.py`): footprints, ids, kinds, names, tiers, styles and materials, paths,
areas, points. Also the fallback heights where the lidar has nothing.

**B. Lidar** (`lidar/`, run by `--lidar`), in this order:

1. `ingest.py`: reads every tile, takes the coordinate system and the units from the header (nothing is assumed),
   converts to the world frame with pyproj and keeps the points within 30 m of the world box in `data/cache/lidar/`.
2. `align.py`: measures the horizontal offset between the lidar roofs and the OSM footprints.
3. `rasters.py`: 0.5 m rasters with the offset applied: ground, surface height, class of the highest return.
4. y0: the ground beside Tower Hall. It is written to `data/derived/lidar_meta.json`; `shared/frame.json` holds the value in use.
5. `buildings.py`: per building, wall top, roof shape, ridge, roof levels, rooftop boxes.
6. `trees.py`: tree tops and crowns, species guess, the city inventory.
7. `statue.py`: where the Victory Salute statue stands.
8. `report.py`: `data/derived/lidar_meta.json` and `data/derived/reports/lidar.md`.

Then the normal build runs, and `fit.py` writes `data/derived/reports/volume-fit.md`.

### The lidar, as read from the tile headers

- USGS 3DEP `CA_SantaClaraCounty_2020_A20`, four tiles, LAS 1.4 point format 6, flown 2020-04-15.
- Horizontal: NAD83(2011) / California zone 3 (ftUS), EPSG:6420. Vertical: NAVD88 height (ftUS), EPSG:6360.
  **Both in US survey feet** (0.3048006096 m), not meters. Heights are converted to NAVD88 meters.
- 71,019,713 points in the tiles, 46,770,546 in the world box: 31 points per m2. Classes used: 2 ground,
  3 to 5 vegetation, 6 building, 1 unclassified; 7, 17 and 18 are left out.
- **Offset against OSM: 0.66 m.** Lidar roofs sit 0.64 m east and 0.15 m south of the OSM footprints (measured over
  2.3 million building points; per building the scatter is 0.10 m). The shift `dx -0.64, dz -0.15` m is added to
  every lidar point, so all rasters and everything derived from them line up with OSM. Residual after the shift:
  0.00 m east, 0.06 m south. OSM stays where it is: the game is built on its footprints.
- **y0 = 26.33 m NAVD88**: the median ground height 1 to 8 m outside the Tower Hall outline. Local `y` =
  NAVD88 meters minus y0.
- An independent check: 775 imported OSM buildings carry an `ele` tag (roof top above sea level) that the pipeline
  never uses. OSM `ele` minus lidar roof top: median -0.09 m. So the datum, the foot conversion and y0 hold.

## Rasters for other tracks: `data/derived/`

| File | Content |
|---|---|
| `ground.npy` + `ground.json` | Bare-earth ground, float32, **absolute NAVD88 meters** (local y = value - y0). Ground-class returns, spikes removed, holes and building footprints bridged smoothly. Not in git. |
| `dsm_height.npy` + `dsm_height.json` | Height of the highest return above `ground.npy`, float32 meters. Roofs and trees included. Construction cranes removed. Not in git. |
| `dsm_class.npy` + `dsm_class.json` | What that highest return is, uint8: 0 none, 1 unclassified, 2 ground, 5 vegetation, 6 building. Not in git. |
| `ground_1m.f32` + `ground_1m.json` | Every second node of `ground.npy`, same values: raw float32 without a header, 1 m cells, 1274 x 1070. Committed (5.5 MB). The plain build makes `terrain.bin` from it. |

The `.npy` files are on this machine and are rebuilt with `python pipeline/run.py --lidar` (see the top of this file).
The three `.npy` share one grid; the JSON sidecar repeats it (`minX`, `minZ`, `cell`, `width`, `depth`, `indexOrder`,
`registration`, `shiftApplied`):

- 0.5 m cells, 2547 x 2139, `minX = -440`, `minZ = -597` (world frame, meters).
- `array[iz, ix]`, flat index `iz * width + ix`. Row 0 is the north edge.
- **Node registered**: sample `(ix, iz)` sits at `x = minX + ix * cell`, `z = minZ + iz * cell` and stands for the
  points within half a cell of it. Nearest sample to a point: `ix = round((x - minX) / cell)`.
- Roof height of a spot above a building's `baseY`: `dsm_height + ground - y0 - baseY`.

```python
import json, numpy as np
side = json.load(open("data/derived/dsm_height.json"))
dsm = np.load("data/derived/dsm_height.npy")          # [iz, ix]
ix = round((x - side["minX"]) / side["cell"]); iz = round((z - side["minZ"]) / side["cell"])
height_above_ground = dsm[iz, ix]
```

Other derived files: `buildings.json` (one record per building, absolute elevations), `trees.json`, `statue.json`,
`lidar_meta.json` (every measured number of the stage).

Reports in `data/derived/reports/`: `lidar.md` (source, units, alignment, tree numbers, statue), `heights.md`
(OSM against lidar for every campus building, the value kept and why), `volume-fit.md` (the manifest against the
lidar roof), `building-specs.md` (which spec files were merged, skipped or trimmed).

## What is in `public/data/`

All coordinates are meters in the world frame (origin Tower Hall, +X east, +Y up, -Z north), rounded to 1 cm.
`paths.json`, `areas.json`, `points.json`, `trees.json` and `props.json` are **top-level JSON arrays** of the
element types in `shared/types.ts`, one element per line. JSON keys are sorted. Elements are sorted by id.

### `manifest.json`

`{ "version": 1, "y0": <NAVD88 m>, "buildings": BuildingEntry[] }`. One entry per OSM building (832 ways, 26
relations), minus the entries an override skips (today three: the City Hall relation that repeats its three
buildings, the Event Center's roof outline and the Student Union's screen tower).

- **id**: `w<way id>` or `r<relation id>`.
- **footprint**: one polygon per outer ring. Outer rings counter-clockwise seen from above, holes clockwise, rings
  not closed. With -Z north, "counter-clockwise seen from above" means the plain shoelace sum over `(x, z)` is
  **negative** for outers. Relations come from `data/raw/building_relations.json` (outer and inner rings).
  The outline is OpenStreetMap's, which is usually traced from the roof in aerial pictures. Under deep eaves it is
  the roof edge and not the wall: along Tower Hall's auditorium the outline is 30.2 m wide while the walls stand
  about 26 m apart (`docs/modeling/tower-hall.md`); Dwight Bentel Hall is the same. The contract has no field for
  the overhang.
- **anchor**: `[x, baseY, z]`. `x, z` is the area centroid of the OSM footprint (holes subtracted).
- **baseY**: the **median** ground height along the outline (local y). The ground can lie lower somewhere along the
  walls; `heights.md` lists the buildings where it drops more than 1.5 m (sunken courts, ramps), so walls there must
  continue below `baseY`.
- **height**: meters from `baseY` to the **top of the walls**. With lidar (`heightSource: "lidar"`, nearly all buildings):
  - pitched roof: the eave, read from the roof within 1 m of the outline;
  - flat or complex roof: the **most common roof level** (the peak of a histogram in 0.25 m steps). Parapets,
    usually 0.3 to 1 m more, are not included.

  `height` is not the median of the roof and not its top. On a building with several roof levels the median falls
  between the decks where there may be no roof at all; the other levels are in `parts`. See "`height` against the
  roof levels" in `heights.md` for the buildings where the two differ.
  Without lidar: OSM `height` (`osm:height`), else `building:levels` x storey height (`osm:levels`), else the tallest
  attached `building:part` (`building:part`), else a default by kind (`default`). OSM's `height` tag is the top of
  the roof, so a guessed pitched roof gets `height` = tag minus the assumed rise.
- **roof.shape**: from the lidar roof planes (`flat`, `gabled`, `hipped`, `shed`, `pyramidal`, `complex`), else from
  tags and kind. **roof.ridgeHeight**: meters above `baseY`, same reference as `height`.
  **roof.ridgeAzimuthDeg**: compass bearing of the ridge line, clockwise from north, in `[0, 180)`. In world
  coordinates the ridge runs along `(sin a, -cos a)` in `(x, z)`. Which side of a shed roof is the low one is not in
  the contract.
- **parts**: the volumes of a building that is more than one box. `minHeight` and `height` are meters above the
  parent's `baseY`.
  - Parts with `minHeight` 0 are **roof levels**. Together they cover the footprint (gaps are closed; 99.96% of the
    area on average), so a consumer draws them instead of the box at `height`. This is the rule the app already
    uses: ground parts covering 80% or more replace the footprint.
  - A sloping roof on a flat-roofed building becomes **steps of 2.5 m**, counted from its most common height.
  - Parts with a higher `minHeight` are **rooftop boxes** (penthouses, plant; campus buildings only, the 16 largest
    per building) standing on the level below them, or OSM parts that start above the ground.
  - Where OSM has `building:part` outlines they are used, with their tops from the lidar. An OSM outline, or what the
    outlines leave of the footprint, is cut into its lidar roof levels when it holds several (from 150 m2 on campus,
    700 m2 elsewhere).
  - `roof` on a part: a pitched part stands at its eave and rises to the building's `ridgeHeight`. A reader that
    ignores it sees those parts too low (`volume-fit.md` lists them).
  - An open yard inside a footprint (100 m2 or more without a roof, ground showing) is a ground part as high as what
    stands in it, at least 2.4 m.
  - Parts have no ids and their order can change when the lidar stage changes. Do not address them by index.
- **tier**: `landmark` for the nine ids in `rules.LANDMARK_IDS`; `campus` for the other buildings with at least
  half their footprint inside the OSM campus outline; `backdrop` for the rest. `campus` is the geometric flag.
- **collision**: `{"type":"footprint"}`, or `{"type":"none"}` for `building=roof` canopies and for an entry that
  repeats other entries.
- **sources**: `osm:<id>`, plus `osm:building:part`, `lidar:CA_SantaClaraCounty_2020_A20`, `building-spec`,
  `override` as they apply. Two markers for footprints OSM has twice, because the contract has no field for it:
  `duplicate-of:<id>+<id>` (this entry repeats those; do not draw both) and `inside:<id>` (it lies inside that one).
- **qa**: `lidarHeight` = the roof top (90th percentile of the roof surface, antennas left out). It is the number
  that OSM's `height` tag corresponds to (median difference -0.06 m over 763 buildings). `osmHeight` = the tag.
  `lidarPoints`. `builtAfterLidar` = open ground on the day of the flight under a footprint drawn in OSM later, or a
  building known to be unfinished that day (the Interdisciplinary Science Building): the lidar is not used and the
  height falls back to tags and levels.
- **facade**: the building's `data/building-specs/<id>.json`, see below.

### Building specs, props and overrides

- `data/building-specs/<id>.json` (type `FacadeSpec`) is merged into the entry as `facade`, and `building-spec`
  is added to `sources`. A file that does not match the type is skipped and reported; keys the type does not have
  are dropped and reported (`data/derived/reports/building-specs.md` and the build log).
- `data/overrides/props.json` (array of `HeroProp`) is copied to `public/data/props.json`, sorted by id. Entries
  without an id, name, path or position, and duplicates, are left out and reported. A missing file gives `[]`.
  The statue: a prop with the id `victory_salute` takes the point of that id out of `points.json`. A prop with
  another id within 3 m of that point (today: `statue`) leaves the point, because the map directory
  (`src/ui/geo.ts`) and the QA views find the statue through it; the point then carries `tags.prop` = the prop's
  id, so a reader that draws points can skip it.
- `data/overrides/buildings.json` is an object keyed by building id, applied last. Objects merge deeply
  (overriding `material.style` keeps `wall` and `roof`), lists and plain values replace, **`null` removes a field**.
  `"override"` is appended to `sources`. Unknown ids are reported and ignored. Keys that start with `_` are comments.
  - **`"skip": true`** takes the entry out of the manifest (a model elsewhere contains it). The validator accepts
    the missing id, and `inside:` markers pointing at it are removed.
  - **`baseY`** moves the anchor with it. Every height in an entry counts from `baseY`, and the lidar measured the
    roof in absolute terms, so when the base goes up by d, `height`, `ridgeHeight`, the parts and `qa.lidarHeight`
    go down by d: the roof stays where it was measured. Fields the same override sets are left as given.
  - **`height`** sets `heightSource` to `"override"`, and the rest of the entry follows so the change shows:
    a pitched roof keeps its rise (`ridgeHeight` moves by the same amount); the roof levels that stood at the old
    `height` (within 0.3 m) go to the new one, and the rooftop boxes standing on them move along; every other part
    stays as the lidar measured it. A building with rooftop boxes only: they all move. If no roof level stood at the
    old `height`, the parts are dropped, or the new height would not show. To set the parts yourself, put `parts` in
    the same override. `heights.md` lists what each override did, and `volume-fit.md` measures the result.

### Storey heights and default heights (`rules.py`)

Used only where there is no lidar height.

| building= | m per storey | default height (m) |
|---|---|---|
| university, college, civic, public, government | 4.3 | 12 (public 10) |
| school | 4.0 | 8 |
| stadium | 5.0 | 15 |
| commercial, retail, office | 4.0 | 5 (office 8) |
| church | 4.5 | 9 |
| apartments, dormitory | 3.1 | 9.5 |
| residential | 3.1 | 6.5 |
| house, detached | 3.0 | 6 |
| garage, garages | 3.0 | 3 |
| parking | 3.2 | 10 |
| roof | 3.5 | 4 |
| kiosk | 3.0 | 3 |
| anything else | 3.5 | 6, or 3 under 60 m2 |

### Facade style keys: `material.style`

The facade kit keys its presets on these. First match wins (`rules.pick_style`).

| style | Rule |
|---|---|
| `canopy` | `building=roof` |
| `kiosk` | `building=kiosk` |
| `parking_garage` | over 400 m2 and (`building=parking`, `amenity=parking`, `parking=multi-storey`, or "garage" in the name) |
| `stadium` | `building=stadium` (the Event Center) |
| `church` | `building=church/chapel/cathedral` or `amenity=place_of_worship` |
| `academic_historic` | on campus or academic kind, name in the 1910-1930s Spanish Colonial Revival group: Tower Hall, Morris Dailey, Washington Square Hall, Dwight Bentel Hall, Yoshihiro Uchida Hall, Spartan Complex, Central Classroom Building |
| `academic_modern` | on campus or academic kind, name in the post-2000 glass and metal group: Interdisciplinary Science Building, Student Wellness Center, Spartan Recreation and Aquatic Center, Diaz Compean Student Union, King Library, Student Services Center |
| `dormitory` | on campus or academic kind, and `building=dormitory/residential/apartments`, or Campus Village, Joe West Hall, Washburn Hall |
| `shed` | small garages and outbuildings under 150 m2 (on or off campus); `building=yes` under 60 m2 and under 4.5 m |
| `industrial` | cogeneration or central plant by name; `building=industrial` |
| `academic` | every other building on campus or of kind university/college/school |
| `civic` | `building=civic/public/government`, or `amenity=townhall/courthouse/library/post_office` |
| `highrise` | 40 m or taller |
| `commercial` | `building=retail/commercial/office/hotel`, food or bank amenity, any `shop`; large garages; `building=yes` under 9 m that is not house sized |
| `apartment` | `building=apartments/dormitory/hotel`; house kinds over 450 m2 or 12.5 m; everything left over |
| `house` | `building=house/detached/residential` under 450 m2 and 12.5 m; `building=yes` under 350 m2 and 11 m |

### Material keys

`material.wall` is one of: `brick_red`, `concrete`, `glass`, `stucco_cream`, `stucco_white`, `stucco_tan`,
`wood_siding`, `metal_panel`, `stone`, `sandstone`.

`material.roof` is one of: `roof_gravel`, `roof_membrane`, `roof_tile_red`, `roof_shingle`, `roof_metal`,
`roof_concrete`, `roof_glass`.

Defaults by style (tags win: `building:material`, then `building:colour`, and `roof:material`):

| style | wall | flat roof | pitched roof |
|---|---|---|---|
| `academic` | `concrete` | `roof_gravel` | `roof_tile_red` |
| `academic_historic` | `stucco_cream` | `roof_gravel` | `roof_tile_red` |
| `academic_modern` | `glass` | `roof_membrane` | `roof_metal` |
| `dormitory` | `brick_red` | `roof_gravel` | `roof_shingle` |
| `civic` | `concrete` | `roof_membrane` | `roof_metal` |
| `stadium` | `brick_red` | `roof_membrane` | `roof_metal` |
| `parking_garage` | `concrete` | `roof_concrete` | `roof_concrete` |
| `highrise` | `glass` | `roof_membrane` | `roof_membrane` |
| `apartment` | `stucco_tan` | `roof_gravel` | `roof_shingle` |
| `commercial` | `stucco_cream` | `roof_gravel` | `roof_shingle` |
| `church` | `stucco_white` | `roof_gravel` | `roof_shingle` |
| `industrial` | `metal_panel` | `roof_metal` | `roof_metal` |
| `house` | one of `wood_siding`, `stucco_cream`, `stucco_white`, `stucco_tan`, picked by a hash of the id | `roof_shingle` | `roof_shingle` |
| `shed` | `wood_siding` | `roof_shingle` | `roof_shingle` |
| `canopy`, `kiosk` | `metal_panel` | `roof_metal` | `roof_metal` |

These are guesses from tags, not observations. Per-building looks come from `data/building-specs/`; corrections
belong in `data/overrides/buildings.json`.

### `terrain.json` + `terrain.bin`

Float32 little-endian, `index = iz * width + ix`. The grid is **node registered**: sample `(ix, iz)` sits exactly
at `x = minX + ix * cell`, `z = minZ + iz * cell`; interpolate bilinearly between samples. Row 0 is the north
edge (smallest z). Values are local Y (NAVD88 meters minus `y0`), rounded to 1 mm. 1 m cells: every second node of
`ground.npy`.

The grid covers the frame box plus every building footprint plus 10 m: `minX -440, minZ -597`, 1274 x 1070.
The size of the world comes from the data, not from a constant. The ground is bare earth: it runs smoothly under
buildings and trees, and a retaining wall shows as a steep 1 m ramp, not a step. Anything built above the earth is
not in it: bridges, decks and raised walkways (for example the walkway between the garage ramps of Campus
Village B, whose ramps are in the terrain) have to come from a model.

### `paths.json`

Every `highway=*` way (1,223), full tag set in `tags`. `kind` is the `highway` value. Polylines; a closed loop
repeats its first point at the end. The ten closed `highway=pedestrian` + `area=yes` ways are plazas and live in
`areas.json` instead. Kinds `corridor` and `elevator` are indoor (look at `tags.indoor`, `tags.level`,
`tags.tunnel`, `tags.layer` before drawing). Lanes, signals, walkways and doors as data are the Nav track's
(`public/data/nav/`), not this file's.

`width` in meters, first match wins:

| Case | Width |
|---|---|
| a `width` tag | parsed; feet and inches such as `4'0"` are converted |
| primary, secondary, tertiary, residential | `lanes` x lane width + kerb parking + bike lanes. Lane width 3.5 / 3.3 / 3.3 / 3.2 m. Missing `lanes`: 4 / 3 / 2 / 2 (1 for a one-way tertiary or residential). Parking: 2.4 m per side from `parking:*` tags, else two sides (none on primary). Bike lanes: 1.8 m each from `cycleway*=lane` |
| `secondary_link` | `lanes` x 3.6 |
| service | `parking_aisle` 6.0, `driveway` 3.5, `emergency_access` 4.0, other 5.0 |
| footway | `sidewalk` 2.4, `crossing` 3.0, `traffic_island` 2.0, `access_aisle` 1.5, other 2.5 |
| named promenades | Paseo de San Carlos 12, El Paseo de Cesar E. Chavez 10, 9th Street Mall 10, Paseo de San Antonio 9 |
| pedestrian | 7.0 |
| cycleway | 2.0 |
| steps | 2.5 |
| path | 1.5 |
| corridor, elevator | 2.0 |

### `areas.json`

Not every way in the raw `areas.json` is an area: the 53 that are buildings and the 209 `building:part` pieces
go to the manifest, and 17 indoor rooms are dropped. What is left, plus the ten plazas:

`grass` (81), `parking` (31, surface lots only), `pedestrian` (10), `pitch`, `pool`, `fountain`, `garden`,
`playground`, `outdoor_seating`, `schoolyard`, `sports_centre`, `parking_space`, `motorcycle_parking`,
`bicycle_parking`, `scooter_parking`, `bicycle_rental`, `school_grounds`, `worship_grounds`, `scree`,
`landuse_residential`, `landuse_retail`, `landuse_commercial`, `landuse_religious`, `landuse_industrial`,
`campus` (exactly one: the main campus outline, id `w25775883`).

Barriers are lines (`line: true`, only `polygon.outer`, an open polyline): `fence`, `wall`, `hedge`, `kerb`,
`bollard`, `gate`.

### `points.json`

Every OSM point except trees, with `y` on the ground. `kind` is the value of the first of these keys present:
natural, highway, tourism, historic, amenity, leisure, barrier, man_made, emergency, shop, office; with
`bicycle_parking` renamed `bike_rack`. Common kinds: `table`, `mist_spraying_cooler`, `stone`, `street_lamp`,
`bike_rack`, `waste_basket`, `artwork`, `bench`, `fountain`, `memorial`.

One point is not from OSM: **`victory_salute`**, kind `statue`, the Olympic Black Power Statue (Tommie Smith and
John Carlos). It is absent from the OSM extract. Its position is measured in the lidar (`data/derived/statue.json`):
two figures 2.2 m apart on a plinth 1.1 m high, at `x 61.71, z -27.45`, 9.0 m from the published coordinates
37.33556, -121.88250 and the only such object within 60 m. The published overall height of 6.7 m is kept in the
tags; the lidar tops are 5.0 and 4.4 m. The point leaves this file once `props.json` has a prop of that id; while
the statue's prop has another id (`statue`), the point stays and names it in `tags.prop` (see "Building specs, props
and overrides").

### `trees.json`

4,712 trees, 886 inside the campus outline. `x`, `z`, `y` (ground), `height`, `crownRadius`, `species`, `source`.

How they are found (`lidar/trees.py`): a canopy height model from the vegetation returns; tree tops are its local
maxima, merged when they sit on one crown; the crown is the canopy that drains to the top. Left out: anything lower
than 3 m, crowns under 3 m2 (poles, signs), thin lines (wires, fences), small crowns hugging a building edge, and
everything that is not vegetation class (vehicles, roofs). The 12 OSM trees are kept where no detected tree stands
within reach. No trunk stands inside a building outline: tree tops are not searched on footprints, the build drops
any trunk that still lands in one (inventory and OSM positions), and the validator refuses the file otherwise. A
courtyard, that is a hole of the outline, counts as outside. A crown may reach over a wall: a 31.8 m fan palm
stands beside Tower Hall's tower, 3.9 m from the outline, with a crown of 2.3 m radius.

`species` is one of these keys (`rules.TREE_KEYS`):

- from the shape alone: `palm_fan`, `palm_date`, `redwood`, and for everything else the size class
  `broadleaf_small` (under 8 m), `broadleaf_medium` (8 to 15 m), `broadleaf_large` (15 m and up);
- from the City of San José street-tree inventory where a record lies under the crown, by genus: `plane`, `oak`,
  `crape_myrtle`, `pistache`, `magnolia`, `ginkgo`, `ash`, `elm`, `maple`, `pear`, `jacaranda`, `birch`,
  `eucalyptus`, `camphor`, `sweetgum`, `cypress`, `conifer`, `olive` (and the palm and redwood keys). A genus without
  a key keeps the size class. A tree model that lacks a genus key should fall back to the size class of the height.

`source` is `lidar` for a detected tree (also when the inventory named it), `city` for a tree the inventory adds:
one crown split into the street trees under it, or a tree planted after the flight. The inventory positions are
moved by `-2.03, -0.17` m first (measured on 45 palms that both sources show). The shape guess is weak: of the
inventory's fan palms 40 were guessed as fan palms and 30 as broadleaf; see `lidar.md`.

### `props.json`

A copy of `data/overrides/props.json`, see above. `[]` when that file is missing.

## Checks

- `validate.py` (run by every build): types, unknown keys, ring winding, closed rings, rings that cross themselves,
  NaN, duplicate ids, every raw building present (except those an override skips), terrain size, key lists above,
  no tree trunk inside a building outline, `tags.prop` names a real prop.
- `selftest.py`: the "skip and report" branches and the override rules, which the real inputs may never exercise,
  and the build on a copy of `data/derived/` without the `.npy` rasters (same bytes) and without any ground file
  (it must stop, not write a flat terrain).
- `--fit`: on the campus and landmark buildings with a lidar height the stored volumes are on average about 0.3 m
  off the lidar roof, and 96% of the roof area is within 1.5 m. Sloping roofs drawn as 2.5 m steps are within
  1.25 m by construction, so the mean error is the plainer number. Under one pitched roof everything between eave
  and ridge counts as matched, so a building with several wings under "one roof" looks better there than it is.
  Buildings whose `height` comes from an override are listed apart. Current figures are in `volume-fit.md`.

## Repeatability

Sorted keys, `coords.r` rounding, compact separators, `\n` newlines, UTF-8, little-endian float32, no
timestamps, no unseeded randomness (the one "random" choice, house wall material, is a CRC of the id).
`python pipeline/run.py` twice gives identical SHA-256 for every file in `public/data/`, and `--lidar` twice gives
identical files in `data/derived/`. `manifest.json` changes whenever a file in `data/building-specs/` or
`data/overrides/` changes; `props.json` and `points.json` change with `data/overrides/props.json`; the other files
do not.
