# Credits: backdrop

Everything the surroundings of the campus are made from: the city out to 2 km, the ground, the trees and the hills.
Nothing here comes from Google Maps, Street View or Google 3D Tiles.

## Data in the shipped files (`public/data/backdrop/`)

| Dataset | Used for | Author / publisher | License | URL |
|---|---|---|---|---|
| OpenStreetMap extract, 5.2 x 5.0 km around campus, map state of 2026-12-25 04:40 UTC (`data/raw/backdrop_osm.json`) | Building outlines, heights, levels and uses, streets, freeways, land use (which decides how a building looks), street names of the exits | © OpenStreetMap contributors; served by overpass-api.de | ODbL 1.0 | https://www.openstreetmap.org/copyright , https://opendatacommons.org/licenses/odbl/1-0/ |
| USGS 3D Elevation Program (3DEP), bare-earth elevation, two exports pulled 2026-12-24 (`backdrop_dem_near.tif`, `backdrop_dem_far.tif`) | Height of the ground, shape of the Diablo Range and the Santa Cruz Mountains | U.S. Geological Survey, National Geospatial Program | Public domain | https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer |
| USGS Imagery Only, map tiles at zoom 16 and 11, pulled 2026-12-24 (`backdrop_imagery_near.png`, `backdrop_imagery_far.png`). Mostly aerial photos of the National Agriculture Imagery Program (NAIP) | Colour of the ground (`ground.webp`), of the hills (`hills.webp`) and of roofs; where trees stand | USDA and U.S. Geological Survey, The National Map | Public domain | https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer |
| Street Tree, City of San José Open Data, pulled 2026-12-24 (`backdrop_street_trees.csv`) | Places, kinds and sizes of street trees | City of San José, Enterprise GIS | CC BY, see note | https://data.sanjoseca.gov/dataset/street-tree |
| List of tallest buildings in San Jose, California | Heights of downtown towers that OpenStreetMap leaves out, as facts, typed into `tools/backdrop/towers.json` | Wikipedia contributors | Text is CC BY-SA 4.0; only numbers and names were taken | https://en.wikipedia.org/wiki/List_of_tallest_buildings_in_San_Jose,_California |

Notes:

- **OpenStreetMap.** The game must show "© OpenStreetMap contributors". `backdrop.json` and `backdrop.bin` are a
  database derived from OpenStreetMap and stay under ODbL.
- **USGS.** The National Map's terms call its services and data "free and in the public domain", without restrictions
  (https://www.usgs.gov/faqs/what-are-terms-uselicensing-map-services-and-data-national-map). They ask for this line:
  "Map services and data available from U.S. Geological Survey, National Geospatial Program."
- **Street trees.** The dataset's license field says "cc-by", without a version. The "Terms of use" link at the foot of
  the same site leads to CC0. We follow the stricter of the two, so the game's credits must name the City of San José.
  Changes: vacant sites and stumps left out, trees moved off roofs and carriageways, sizes and colours filled in.

Used as well, from other tracks: `public/data/manifest.json` and the campus terrain (see `credits/geodata.md`).

## Made for this project

Buildings, windows, streets, street lamps, tree pictures (`trees.webp`, painted by `tools/backdrop/bd_atlas.py`) and all
shaders. No third-party textures, models or sounds.

## Looked at only

Photos from Wikimedia Commons, compared by eye with the skyline, the hills and the colours of the towers. Nothing was
copied, scanned or textured from them, and none is in the repository or the game.

| Photo | Author | License |
|---|---|---|
| [San Jose California Skyline](https://commons.wikimedia.org/wiki/File:San_Jose_California_Skyline.jpg) | Michael from San Jose, California, USA | CC BY 2.0 |
| [San Jose Skyline Silicon Valley](https://commons.wikimedia.org/wiki/File:San_Jose_Skyline_Silicon_Valley.jpg) | Michael from San Jose, California, USA | CC BY 2.0 |
| [San Jose California (128805221)](https://commons.wikimedia.org/wiki/File:San_Jose_California_(128805221).jpeg) | Terry Lucas | CC BY 3.0 |
| [San Jose CA skyline at night 2014](https://commons.wikimedia.org/wiki/File:San_Jose_CA_skyline_at_night_2014.jpg) | Ben Loomis | CC BY 2.0 |
| [SAN JOSE CALIFORNIA BAYAREA01](https://commons.wikimedia.org/wiki/File:SAN_JOSE_CALIFORNIA_BAYAREA01.jpg) | Adam Schultz | CC BY 2.0 |
| [USA-San Jose-Downtown-1](https://commons.wikimedia.org/wiki/File:USA-San_Jose-Downtown-1.jpg) | Eugene Zelenko | CC BY-SA 4.0 |
| [Panoramic Downtown San Jose](https://commons.wikimedia.org/wiki/File:Panoramic_Downtown_San_Jose.jpg) | XAtsukex | CC BY 3.0 |
| [Aerial view of the southern half of Spartan Keyes](https://commons.wikimedia.org/wiki/File:Aerial_view_of_the_southern_half_of_Spartan_Keyes.jpg) | Dicklyon | CC BY-SA 4.0 |
