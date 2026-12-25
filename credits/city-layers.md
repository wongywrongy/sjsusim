# City layers and areas

- Street light poles and fixtures, traffic signals, curb faces, sidewalks, bike racks, parking meters, bike share docks, bikeways, heritage trees, major private development footprints and land cover (`data/raw/city_*.json`), City of San José Open Data, CC BY (stated on each dataset's page), https://data.sanjoseca.gov, service https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer. Changes: clipped to the campus box, moved to line up with lidar and photos, merged with OpenStreetMap, things inside buildings or on roads left out.
- 13 building outlines OpenStreetMap lacks (`data/raw/city_overture.json`), Overture Maps Foundation, release 2026-12-16.0, https://overturemaps.org. Their sources: Esri Community Maps, CC BY 4.0 (12 outlines) and Microsoft ML Buildings, ODbL 1.0 (2 outlines; one has both). Changes: moved 0.6 m east and 0.25 m south, heights from lidar.
- Aerial photos 2026, City of San José, used to check positions: see `credits/city.md`.
- OpenStreetMap, © OpenStreetMap contributors, ODbL 1.0, and USGS lidar, public domain, used for matching, heights and other areas: see `credits/geodata.md`.
