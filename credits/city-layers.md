# City layers and areas

Attribution lines for the game's credits:

- "Street lights, traffic signals, curbs, sidewalks, bike racks, parking meters, bike share docks, bikeways, heritage trees: City of San José Open Data, CC BY, https://data.sanjoseca.gov. Changed for this game."
- "Some building outlines: © OpenStreetMap contributors, Overture Maps Foundation (ODbL), https://overturemaps.org; Esri Community Maps contributors (CC BY 4.0); Global ML Building Footprints, licensed by Microsoft under the ODbL. Changed for this game."

| Files | Data set | Author | License | URL |
|---|---|---|---|---|
| `data/raw/city_light_poles.json` | Streetlight Pole | City of San José | CC BY | https://data.sanjoseca.gov/dataset/streetlight-pole |
| `data/raw/city_light_fixtures.json` | Streetlight Fixture | City of San José | CC BY | https://data.sanjoseca.gov/dataset/streetlight-fixture |
| `data/raw/city_signals.json` | City Owned Traffic Signals | City of San José | CC BY | https://data.sanjoseca.gov/dataset/city-owned-traffic-signals |
| `data/raw/city_curbs.json` | Curbfaces | City of San José | CC BY | https://data.sanjoseca.gov/dataset/curbfaces |
| `data/raw/city_sidewalks.json` | Sidewalk | City of San José | CC BY | https://data.sanjoseca.gov/dataset/sidewalk |
| `data/raw/city_bike_racks.json` | Bike Racks | City of San José | CC BY | https://data.sanjoseca.gov/dataset/bike-racks |
| `data/raw/city_meters.json` | Parking Meters | City of San José | CC BY | https://data.sanjoseca.gov/dataset/parking-meters |
| `data/raw/city_bike_docks.json` | Bike Share Docks | City of San José | CC BY | https://data.sanjoseca.gov/dataset/bike-share-docks |
| `data/raw/city_bikeways.json` | Bikeways | City of San José | CC BY | https://data.sanjoseca.gov/dataset/bikeways |
| `data/raw/city_heritage_trees.json` | Heritage Tree | City of San José | CC BY | https://data.sanjoseca.gov/dataset/heritage-tree |
| `data/raw/city_developments.json` (only to check) | Major Private Development Footprints | City of San José | CC BY | https://data.sanjoseca.gov/dataset/major-private-development-footprints |
| `data/raw/city_land_cover.json` (only to check) | Land Cover | City of San José | CC BY | https://data.sanjoseca.gov/dataset/land-cover |
| `data/raw/city_placed.json` | The city layers above, placed with lidar and checked on the city's 2026 aerial photos | City of San José, changed for this project | CC BY | https://data.sanjoseca.gov |
| `data/raw/city_overture.json` | 13 building outlines OpenStreetMap lacks, Overture Maps, release 2026-12-16.0 (12 from Esri Community Maps, 2 from Microsoft, one from both) | Overture Maps Foundation, Esri Community Maps contributors, Microsoft | ODbL 1.0 (theme and Microsoft), CC BY 4.0 (Esri) | https://docs.overturemaps.org/attribution/ |

- The city states "CC BY" without a version. Looked up in its catalog on 2026-12-25.
- Changes to the city layers: clipped to the campus box, moved 1.16 m west and 0.55 m north (lamps over the road 1.94 m and 0.68 m) to line up with lidar and photos, put on the curb where that fits better, merged with OpenStreetMap; things inside buildings or on roads left out.
- Changes to the Overture outlines: moved 0.6 m east and 0.25 m south, heights from USGS lidar (public domain, see `credits/geodata.md`).
- The 2026 aerial photos: see `credits/city.md`.
