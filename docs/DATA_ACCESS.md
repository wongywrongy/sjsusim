# Free data: how to get it

No accounts or keys needed for anything here. Campus box used everywhere, west south east north:
`-121.8892 37.3304 -121.8728 37.3413`

Send a plain User-Agent, wait about a second between requests, and cache everything.

## 1. City aerial photos, 2026

About 6 cm per pixel. The photos in use so far (`data/raw/nav_ortho.jpg`) are from 2022 at 60 cm.

```
python pipeline/fetch_city_aerial.py
python pipeline/fetch_city_aerial.py --area <name> --bbox W S E N
```

- 143 tiles for campus, written to `data/cache/city_aerial/<area>/` with an `index.json` that says where each one sits.
- `data/cache/` is ignored by git, so the photos stay out of the public repo.
- Areas share one grid, so neighboring areas line up.
- Convert positions with `to_local` in `shared/coords.py`. Don't write a second conversion.
- Other years: `--year 2025` and back to 2016. Useful when a tree or crane hides something.
- Tall buildings may lean in the photos. Trust lidar and footprints for walls, and the photos for things on the ground.

## 2. City open data layers

Same service that `pipeline/fetch_street_trees.py` already uses. Copy that script's approach:

`https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/<id>/query`

Parameters: `where=1=1`, `geometry=W,S,E,N`, `geometryType=esriGeometryEnvelope`, `inSR=4269`, `outSR=4269`,
`spatialRel=esriSpatialRelIntersects`, `outFields=*`, `f=geojson`.
At most 2,000 records per call, so page with `resultOffset`.
Add `?f=pjson` to a layer URL to see its fields.

| Id | Layer | Use |
|---|---|---|
| 510 | Street trees | Already downloaded |
| 511 | Heritage trees | Large, notable trees |
| 427, 425 | Street light poles, fixtures | Lamp positions |
| 506 | Traffic signals | Intersections |
| 498 | Curb faces | Street edges |
| 185 | Sidewalks | Walkable ground |
| 417, 422, 0 | Bike racks, parking meters, bike share docks | Street furniture |
| 418 | Bikeways | Lanes |
| 360 | Land cover | Check grass, paving and canopy |
| 455 | Major private developments | New buildings since the 2020 lidar |
| 188, 554, 555 | Parks, park amenities, park buildings | Areas beyond campus |

These cover city streets. The inside of campus may be mostly empty, so OSM, lidar and the photos still lead there.

## 3. Overture Maps buildings

```
.venv/Scripts/python -m pip install overturemaps
.venv/Scripts/overturemaps download --bbox=-121.8892,37.3304,-121.8728,37.3413 -f geojson --type=building -o data/cache/overture_buildings.geojson
.venv/Scripts/overturemaps download --bbox=-121.8892,37.3304,-121.8728,37.3413 -f geojson --type=building_part -o data/cache/overture_parts.geojson
```

Adds outlines OSM is missing. OSM wins where they disagree.

## 4. Already here

USGS 2020 lidar in `data/lidar/`, OpenStreetMap in `data/raw/`. For a new area, find more lidar tiles at
`https://tnmaccess.nationalmap.gov/api/v1/products?datasets=Lidar%20Point%20Cloud%20(LPC)&bbox=W,S,E,N`
and use the ones titled `CA_SantaClaraCounty_2020`.

## What has been tested

On 2026-12-24: the aerial photo service returned images, the city layer list was read, and the download script passed a
local test. The other city layers and the Overture commands were not run. Check their first result before building on it.
