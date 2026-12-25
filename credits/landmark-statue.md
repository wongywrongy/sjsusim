# Olympic Black Power Statue: credits

## The work this model shows

**Victory Salute** (2005), known on campus as the Olympic Black Power Statue, by the artist **Rigo 23**.
San José State University, on the Tower Lawn beside Clark Hall and Tower Hall. Commissioned by the university after a
student-led project; the Associated Students raised the money.

It honors Tommie Smith and John Carlos, SJSU student-athletes, who stood in black socks and raised black-gloved fists
on the medal stand at the 1968 Olympic Games in México City on October 16, 1968. The step for second place is empty on
purpose: Peter Norman of Australia, who stood there in solidarity with them, asked to be left out so that visitors can
stand in his place.

The sculpture and its design belong to the artist and the university. We do not claim them.

## This model

`public/models/landmarks/statue.glb` and `statue_lod1.glb` are **our own model, made as a tribute**. Every shape, tile and
letter is generated from scratch by the scripts in `blender/landmarks/statue/`. No scan, photogrammetry, photograph,
texture or third-party model is in it, and it uses no outside assets.

It is a simplified likeness for a game, not a replica, and it is not endorsed by the artist, by Dr. Smith, Dr. Carlos,
the Norman family or the university.

## What we measured and looked at

| Source | Used for | Author / publisher | License | URL |
|---|---|---|---|---|
| USGS 3DEP lidar, CA_SantaClaraCounty_2020_A20 (through the project's geodata cache) | Position, bearing, step heights and overall height | U.S. Geological Survey | Public domain | https://www.usgs.gov/3d-elevation-program |
| Photographs of the statue from different sides | Looked at, and measured by hand to place joints, edges and lettering. Not copied, not traced into textures, not shipped | Their photographers, on the pages below | All rights reserved | see below |

Pages consulted:

- https://www.sjsu.edu/ha-public-art-tour/public-art/black-power.php
- https://en.wikipedia.org/wiki/Victory_Salute_(statue)
- https://www.kqed.org/news/11699649/50-years-on-the-olympic-power-salute-of-1968-gets-its-due-respect
- https://www.atlasobscura.com/places/olympic-black-power-statue
- https://www.waymarking.com/waymarks/wm15H6P_The_Tommie_Smith_John_Carlos_Statue_San_Jose_CA
- https://www.theclio.com/entry/41587
- https://www.nbcbayarea.com/news/local/south-bay/black-power-salute-statues-restored/3578447/

## The plaque on the lawn

`public/models/landmarks/statue_plaque.glb` is our own model, made for this project by `blender/landmarks/statue/plaque.py`. Its size and layout
were measured by hand from two photographs. The words are the ones on the real plaque. The letters are drawn as strokes by `glyphs.py`, not from a font.
