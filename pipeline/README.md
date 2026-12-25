# Geodata pipeline

Raw map data in, game files out. One command, same bytes every time.

```
npm run data                     # = python pipeline/run.py
```

| Command | What it does |
|---|---|
| `python pipeline/run.py` | Build `public/data/` from `data/raw/` and `data/derived/`, validate, print SHA-256 hashes. Pure standard library: any Python 3.9+, no packages, no network. |
| `python pipeline/run.py --lidar` | First rebuild `data/derived/` from the LAZ tiles in `data/lidar/` (needs `.venv`), then build as above. |
| `python pipeline/run.py --check` | Only validate `public/data/` against `shared/types.ts`. |
| `python pipeline/run.py --hashes` | Print the SHA-256 of every file in `public/data/`. |
| `python pipeline/fetch_relations.py` | One-off: fetch the 26 building relations from Overpass into `data/raw/building_relations.json`. Already done; no-op if the file exists. |
| `python pipeline/fetch_lidar.py` | One-off: download the four USGS tiles (545 MB) into `data/lidar/` (ignored by git). Resumable. |

Setting up the lidar stage (only needed for `--lidar`):

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r pipeline/requirements.txt
python pipeline/fetch_lidar.py
python pipeline/run.py --lidar
```

**STATUS: stage A (OSM only, flat terrain, y = 0).** Stage B (lidar terrain, heights, roofs, trees) replaces
heights, `baseY`, `roof`, `trees.json` and `terrain.*`. Footprints, ids, anchors (x, z), kinds, tiers and
every key listed below stay as they are.

## Files

| Path | Role |
|---|---|
| `run.py` | Entry point. |
| `osm.py` | Reads `data/raw/*.json`, converts with `shared/coords.py`, assembles multipolygons. |
| `geom.py` | Small pure-Python polygon helpers. |
| `rules.py` | Every table and rule of thumb: storey heights, defaults, styles, materials, path widths, kinds. |
| `build.py` | Writes `public/data/`. Merges `data/derived/` (lidar) and `data/overrides/buildings.json`. |
| `validate.py` | Strict check of `public/data/` against `shared/types.ts`. |
| `lidar/` | The lidar stage (numpy, laspy...). Writes `data/derived/`. |

## What is in `public/data/`

All coordinates are meters in the world frame (origin Tower Hall, +X east, +Y up, -Z north), rounded to 1 cm.
`paths.json`, `areas.json`, `points.json` and `trees.json` are **top-level JSON arrays** of the element types in
`shared/types.ts`, one element per line. JSON keys are sorted. Elements are sorted by OSM id.

### `manifest.json`

`{ "version": 1, "y0": <NAVD88 m>, "buildings": BuildingEntry[] }`. 858 entries: 832 ways, 26 relations.

- **id**: `w<way id>` or `r<relation id>`.
- **footprint**: one polygon per outer ring. Outer rings counter-clockwise seen from above, holes clockwise, rings
  not closed. With -Z north, "counter-clockwise seen from above" means the plain shoelace sum over `(x, z)` is
  **negative** for outers. Relations come from `data/raw/building_relations.json` (outer and inner rings).
- **anchor**: `[x, baseY, z]`. `x, z` is the area centroid of the OSM footprint (holes subtracted). It never
  moves between stages; only `y` follows the ground.
- **baseY**: the lowest ground along the outline, so walls never float. `0` while the terrain is flat.
- **height**: meters from `baseY` to the top of the walls (eave or parapet).
  Order in stage A: OSM `height` (`osm:height`), else `building:levels` x storey height (`osm:levels`), else the
  tallest attached `building:part` (`building:part`), else a default by kind (`default`).
- **roof.ridgeHeight**: meters above `baseY`, same reference as `height` (so `ridgeHeight >= height`).
  **roof.ridgeAzimuthDeg**: compass bearing of the ridge line, degrees clockwise from north, in `[0, 180)`.
  In world coordinates the ridge runs along `(sin a, -cos a)` in `(x, z)`.
- **parts**: `building:part` volumes (and, after stage B, lidar roof levels). `minHeight` and `height` are both
  measured from the parent's `baseY` (the OSM convention), so a part spans `baseY + minHeight .. baseY + height`.
  A part is attached to the building that contains the largest share of its area (209 of 209 attached).
- **tier**: `landmark` for the nine ids in `rules.LANDMARK_IDS`; `campus` for the other buildings with at least
  half their footprint inside the OSM campus outline; `backdrop` for the rest. `campus` is the geometric flag.
- **collision**: `{"type":"footprint"}`, or `{"type":"none"}` for `building=roof` canopies.
- **sources**: `osm:<id>`, plus `osm:building:part`, `lidar:CA_SantaClaraCounty_2020_A20`, `override` as they apply.
- **qa**: `osmHeight`, `lidarHeight`, `lidarPoints`, `builtAfterLidar` for the error report.

Overrides: `data/overrides/buildings.json` is an object keyed by building id. Objects merge deeply (overriding
`material.style` keeps `wall` and `roof`), lists and scalars replace. `"override"` is appended to `sources`.
`heightSource` becomes `"override"` when the override sets `height`. Unknown ids are reported and ignored.

### Storey heights and default heights (`rules.py`)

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

These are guesses from tags, not observations. Per-building corrections belong in `data/overrides/buildings.json`.

### `terrain.json` + `terrain.bin`

Float32 little-endian, `index = iz * width + ix`. The grid is **node registered**: sample `(ix, iz)` sits exactly
at `x = minX + ix * cell`, `z = minZ + iz * cell`; interpolate bilinearly between samples. Row 0 is the north
edge (smallest z). Values are local Y (NAVD88 meters minus `y0`). 1 m cells.

The grid covers the frame bbox plus every building footprint plus 10 m: `minX -440, minZ -597`, 1274 x 1070.

### `paths.json`

Every `highway=*` way (1,223), full tag set in `tags`. `kind` is the `highway` value. Polylines; a closed loop
repeats its first point at the end. The ten closed `highway=pedestrian` + `area=yes` ways are plazas and live in
`areas.json` instead. Kinds `corridor` and `elevator` are indoor (look at `tags.indoor`, `tags.level`,
`tags.tunnel`, `tags.layer` before drawing).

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
John Carlos). It is absent from the OSM extract. Position: published coordinates 37.33556, -121.88250.

### `trees.json`

Stage A: the 12 OSM trees with a nominal size (9 m tall, 3 m crown radius). Stage B replaces this with lidar
detections. Species keys that will be emitted: `palm_fan`, `palm_date`, `redwood`, `broadleaf_small`,
`broadleaf_medium`, `broadleaf_large`.

## Repeatability

Sorted keys, `coords.r` rounding, compact separators, `\n` newlines, UTF-8, little-endian float32, no
timestamps, no unseeded randomness (the one "random" choice, house wall material, is a CRC of the id).
`python pipeline/run.py` twice gives identical SHA-256 for every file in `public/data/`.
