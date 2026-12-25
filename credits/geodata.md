# Credits: geodata

Every dataset the data pipeline reads. Nothing here comes from Google Maps, Street View or Google 3D Tiles.

| Dataset | Used for | Author / publisher | License | URL |
|---|---|---|---|---|
| OpenStreetMap extract, box 37.3315,-121.8870 to 37.3400,-121.8745, pulled 2026-12-24 (`data/raw/buildings.json`, `ways.json`, `areas.json`, `points.json`) | Building footprints, names, tagged heights and levels, `building:part` volumes, roads and paths, lawns, parking, plazas, pools, fences, the campus outline, street furniture, 12 trees | © OpenStreetMap contributors | ODbL 1.0 | https://www.openstreetmap.org/copyright |
| OpenStreetMap, 26 building multipolygon relations with member geometry, pulled 2026-12-24 through the Overpass API (`data/raw/building_relations.json`) | Footprints (outer and inner rings) of the 26 buildings mapped as relations, among them Sweeney Hall, the Davidson College of Engineering, Spartan Complex, Washburn Hall, North Parking Garage and San José City Hall | © OpenStreetMap contributors; served by overpass-api.de | ODbL 1.0 | https://www.openstreetmap.org/copyright , https://overpass-api.de/ |
| USGS 3D Elevation Program lidar point cloud, project `CA_SantaClaraCounty_2020_A20`, four LAZ tiles (15759450, 15759475, 16009450, 16009475), flown 2020-04-15, downloaded 2026-12-24 (`data/lidar/`, not in git; the URLs are in `data/lidar_tiles.txt`) | Terrain heights, the ground level `y0`, building heights, roof shapes, roof levels and rooftop boxes, trees (position, height, crown), the statue's position, the rasters in `data/derived/` | U.S. Geological Survey | Public domain (U.S. Government work). Credit asked for: "U.S. Geological Survey, 3D Elevation Program" | https://www.usgs.gov/3d-elevation-program , tiles under https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/CA_SantaClaraCounty_2020_A20/CA_SantaClaraCounty_2020/LAZ/ |
| City of San José "Street Tree" inventory, 3,360 records inside the world box, pulled 2026-12-24 from the city's ArcGIS service (`data/raw/sanjose_street_trees.geojson`) | Species of street trees (1,017 lidar trees named, 643 trees added where one lidar crown holds several street trees or a tree was planted after the flight) | City of San José | CC BY (Creative Commons Attribution, as stated on the dataset page) | https://data.sanjoseca.gov/dataset/street-tree , layer https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510 |

The game must show the attribution "© OpenStreetMap contributors" (ODbL). The generated files are a derived
database of OpenStreetMap data and stay under ODbL:

- `public/data/*.json`, `public/data/terrain.bin`, `public/data/terrain16.bin`: made by `npm run data` from the data sets above. © OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright. Heights, terrain and trees in them come from the USGS lidar (public domain); tree species from the City of San José street-tree data (CC BY).

The street-tree data is CC BY, so the game's credits must name it: "Street tree data: City of San José Open Data
(Street Tree), CC BY". Changes made to it: clipped to the world box; positions moved by 2.03 m west and 0.17 m north
to line up with the lidar (measured on 45 palms both sources show); species names reduced to the tree keys listed in
`pipeline/README.md`; records without a living tree left out.

The lidar is public domain; the credit line "Elevation data: U.S. Geological Survey, 3D Elevation Program" is a
courtesy the USGS asks for. Changes made to it: converted from California state plane feet to the world frame in
meters, moved by 0.64 m west and 0.15 m north to line up with the OpenStreetMap footprints, then reduced to rasters
and per-building numbers. No lidar points ship with the game.

Overpass query used for the relations (ids are read from `data/raw/buildings.json`):

```
[out:json][timeout:90];relation(id:22496,22601,4252145,4252146,4790851,5325236,5327489,5333615,5333616,5409020,5409021,5409024,5409025,5409026,7974256,9308286,10631685,10713275,11369677,13076144,13088744,13088745,13308359,13416217,13509190,14222652);out geom;
```
