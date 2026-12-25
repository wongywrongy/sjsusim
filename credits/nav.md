# Credits: nav (roads, walkways, doors as data)

Nothing here comes from Google Maps, Street View or Google 3D Tiles.

## Files in the game

- `public/data/nav/roads.json`, `public/data/nav/walk.json`, `public/data/nav/doors.json`: made by `tools/nav/build.py` from `data/raw/nav_osm.json`. © OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright. They are a database derived from OpenStreetMap and stay under ODbL.

The game must show "© OpenStreetMap contributors".

## Sources

| Dataset | Used for | Author / publisher | License | URL |
|---|---|---|---|---|
| OpenStreetMap extract, box 37.330959,-121.887677 to 37.340541,-121.873823, map state of 2026-12-25 05:16 UTC (`data/raw/nav_osm.json`) | Streets, lanes, turn lanes, speeds, bike lanes, one-way streets, turn bans, signals, stop signs, crossings, bus stops, barriers, walkways, steps, entrances, parking | © OpenStreetMap contributors; served by overpass-api.de | ODbL 1.0 | https://www.openstreetmap.org/copyright , https://overpass-api.de/ |
| National Agriculture Imagery Program (NAIP), 0.6 m, scene `m_3712141_ne_10_060_20220519`, flown 2022-05-19 (`data/raw/nav_ortho.jpg`, `nav_ortho.json`) | Looked at only, to compare the lanes with the real street. Not in the game | U.S. Department of Agriculture, served by the USGS National Map | Public domain | https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer |
| USGS 3D Elevation Program lidar, project `CA_SantaClaraCounty_2020_A20`, flown 2020-04-15 (the tiles of `credits/geodata.md`) | How strongly the road reflects, which shows the painted lines. 70 street pieces were moved sideways by up to 2.4 m to fit them; only those numbers are kept, in `tools/nav/overrides.json`. No lidar points or pictures in the game | U.S. Geological Survey | Public domain. Credit asked for: "U.S. Geological Survey, 3D Elevation Program" | https://www.usgs.gov/3d-elevation-program |

Changes made to the OpenStreetMap data: converted to meters, streets split into lanes and moved as said above, turns,
signal phases, parking places and missing sidewalks worked out from the tags. Values that are not in the map are listed
in each entry's `guessed`.

Doors also use files of this project: the building models (`blender/landmarks/*/dims.json`), the building specs
(`data/building-specs/*.json`), `public/data/manifest.json`, `paths.json` and `areas.json`. Their credits are with their
own tracks.

Query sent to the Overpass API:

```
[out:json][timeout:180][bbox:37.330959,-121.887677,37.340541,-121.873823];(way["highway"];way["building"];relation["building"]["type"="multipolygon"];way["amenity"~"^(parking|parking_space)$"];relation["amenity"="parking"];way["barrier"];way["area:highway"];way["railway"];way["public_transport"];node["highway"];node["crossing"];node["kerb"];node["entrance"];node["door"];node["barrier"];node["amenity"="parking_entrance"];node["public_transport"];node["traffic_calming"];node["railway"];relation["type"="restriction"];);(._;>;);out body;
```
