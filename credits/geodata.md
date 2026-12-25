# Credits: geodata

Every dataset the data pipeline reads. Nothing here comes from Google Maps, Street View or Google 3D Tiles.

| Dataset | Used for | Author / publisher | License | URL |
|---|---|---|---|---|
| OpenStreetMap extract, box 37.3315,-121.8870 to 37.3400,-121.8745, pulled 2026-12-24 (`data/raw/buildings.json`, `ways.json`, `areas.json`, `points.json`) | Building footprints, names, tagged heights and levels, `building:part` volumes, roads and paths, lawns, parking, plazas, pools, fences, the campus outline, street furniture, 12 trees | © OpenStreetMap contributors | ODbL 1.0 | https://www.openstreetmap.org/copyright |
| OpenStreetMap, 26 building multipolygon relations with member geometry, pulled 2026-12-24 through the Overpass API (`data/raw/building_relations.json`) | Footprints (outer and inner rings) of the 26 buildings mapped as relations, among them Sweeney Hall, the Davidson College of Engineering, Spartan Complex, Washburn Hall, North Parking Garage and San José City Hall | © OpenStreetMap contributors; served by overpass-api.de | ODbL 1.0 | https://www.openstreetmap.org/copyright , https://overpass-api.de/ |

The game must show the attribution "© OpenStreetMap contributors" (ODbL). The generated files in `public/data/`
are a derived database of OpenStreetMap data and stay under ODbL.

Overpass query used for the relations (ids are read from `data/raw/buildings.json`):

```
[out:json][timeout:90];relation(id:22496,22601,4252145,4252146,4790851,5325236,5327489,5333615,5333616,5409020,5409021,5409024,5409025,5409026,7974256,9308286,10631685,10713275,11369677,13076144,13088744,13088745,13308359,13416217,13509190,14222652);out geom;
```
