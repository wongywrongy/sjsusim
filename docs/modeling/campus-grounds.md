# Campus grounds: modeling note (malls, paving, furniture, trees, fountains, the arch)

For the nature and ground track. Photos are look-only (`refs/campus-grounds/`, plus the landmark folders).
Marks: **[seen]** in a photo, **[lidar]** measured on `data/derived/dsm_height.npy` or taken from `data/derived/trees.json`, **[OSM]** from `data/raw`, **[text]** from a source that was opened, **[est]** my estimate, **[guess]**.
Positions are world metres from the Tower Hall origin as (east, north), good to about 1 m. The campus grid is turned 31°: "campus east" is true bearing 59°, "campus north" 329°. Where a line is easier to give along the grid I use `e` (campus east) and `n` (campus north): world east = 0.857e - 0.515n, world north = 0.515e + 0.857n.

## The malls
The old streets are closed to cars and paved. Four lines carry most of the walking.

| Mall | Line (world) | Width | What it is |
|---|---|---|---|
| **El Paseo de César E. Chávez** = the old 7th Street | from (88, 159) south-south-east to the fountain at (220, -73); runs along e 157 | 37 m between building lines [OSM polygon], paved full width | the main palm mall: Clark Hall and Engineering at its north end, the Student Union's west end and the arch half way, the Event Center's west front at its south end |
| **Paseo de San Carlos** | from 4th Street (-55, -230) east-north-east past the fountain (220, -73) to 9th Street (414, 42) and on to 10th; runs along n -170 to -195 | corridor about 40 m | west of 7th Street: two parallel paths (a walk at n -170, a marked cycle path at n -195) with lawn and trees between. East of 7th Street: one paved plaza 16 m wide along the Event Center's south wall |
| **9th Street Mall** | from San Fernando Street (236, 334) to San Salvador Street (510, -121); runs along e 375 | about 25 m between Campus Village 2 and Campus Village A/C [OSM] | passes the Student Union's east doors. Surface tagged "concrete plates" [OSM]. **No photo: see GAPS** |
| **Paseo de San Antonio** | from 4th Street (-101, -152) to Paseo de César Chávez (163, -1); runs along n -78 | a 3 to 4 m walk [guess] | crosses the lawns south of Tower Hall |

South of San Carlos the 7th Street line carries on as a plaza between Sweeney Hall and the recreation centre down to about n -257, then becomes a street again.

## Paving
| Where | What | Colour |
|---|---|---|
| Paseo de César Chávez | sandblasted concrete slabs about 1.5 m square, straight joints, a wider grey band every few slabs; square earth pits about 1.5 m at each palm; red painted kerb lines at the edges [seen `1280px-El_paseo_de_chavez_-50017847917`, `-50017589496`] | slabs pinkish buff `#c6bbb9` in sun, use `#bfb2a6`; bands `#a9a9a6`; pit earth `#b08a5a` |
| Arch plaza (south-west corner of the Student Union) | cream slabs about 1.2 m square with small dark square insets; a thin red line marks the plaza edge [seen `1280px-Arch_-50017847777`] | `#e5decb` |
| Paseo de San Carlos, west half | broom-finished concrete walks 3 m wide through lawn [seen `Paseo_San_Carlos-4e549c.jpg`, `...DSC03944`] | walk `#cfc8ba`, older walks greyer `#a8a8a3` |
| Paseo de San Carlos at the Event Center | grey concrete with saw-cut joints about 3 m apart; the Event Center court is pink concrete with brick bands (see `event-center.md`) [seen `1280px-SJSU_Event_Center`] | `#b3b1ab` |
| Gate apron at 4th Street | a panel of brick-red unit pavers about 12 x 8 m set in grey concrete [seen `...Boccardo_Gate...DSC03952`] | `#a8553f` |
| Tree plaza used for student fairs (probably beside the paseo between the Student Union and the Event Center; the photo does not say) | bands of red-brown brick pavers between bands of grey concrete, a grid of trees in square pits, long low seat walls [seen `...1_2017-08-30`] | brick `#8a5a4a`, concrete `#c9c6bf` |
| Ordinary lawn walks | grey concrete 1.5 to 3 m wide, tooled joint every 1.5 m; a few asphalt service paths | concrete `#b5b3ad`, asphalt `#5e5e5c` |
| Library plaza | grey concrete, saw-cut squares (see `king-library.md`) | `#a2a39e` |
| Lawns | mown turf to a crisp concrete edge, thin and bare under big trees | `#5f8a2e` |

## Trees
`data/derived/trees.json` already has a position, height and crown radius for every tree from lidar; its species are guesses. What photos add:
- **Paseo de César Chávez: two straight rows of fan palms** [seen, lidar]. Rows at e 144 and e 161 (17 m apart), one palm about every 7.6 m, from n -157 to n +13. In world terms the west row runs from (204, -60) to (117, 85) and the east row from (219, -52) to (131, 94). Lidar finds 27 of them, 9 to 12 m tall; fill the gaps to keep the rhythm (about 23 a row).
  - Most are **California fan palms**: trunk 0.8 to 1.0 m thick, the upper two thirds wrapped in a criss-cross of old leaf bases, smooth grey-brown below, a ragged skirt of dead fronds under a round crown of grey-green fans 4 m across.
  - Among them a few **Mexican fan palms**: trunk only 0.4 to 0.5 m, 20 to 30 m tall, small crown, often leaning a little. One at e 160, n -12 is 23.7 m [lidar]. Two or three more stand at Tower Hall, taller than its tower (28 to 31 m [lidar]).
- **Other palm groups** [lidar]: about 14 at the west end of Paseo de San Carlos beside the 4th Street gate (e -160 to -100, n -200 to -180); about 12 along the paseo in front of Campus Village (e 360 to 440, n -200); about 14 in the Campus Village courtyard. **Canary Island date palms** (thick trunk with a diamond pattern, arching feather fronds, crown 8 m across) stand singly: one beside the paseo fountain [seen `...Fountain...DSC03933`].
- **Around the arch** [seen]: two big **Peruvian pepper trees** north of it (weeping, fine light green leaves, dark gnarled trunk, about 12 m), **olive** and small citrus-like trees south and east of it.
- **Paseo de San Carlos, west half** [seen]: **London plane** (bare in winter, mottled white and grey bark) in rows along the walks; a few tall conifers by MacQuarrie Hall.
- **Lawns** [seen]: southern magnolia (dark glossy leaves, low wide crown), deodar cedar, coast redwood groups, Italian cypress at Tower Hall, clumps of Mediterranean fan palm (multi-stemmed, 3 to 4 m) against buildings, clipped round shrubs, azaleas, and cloud-pruned junipers by the older stucco buildings.
- **Tree plaza** (see Paving) [seen]: a grid of medium broadleaf trees about 8 m tall with long compound leaves, 6 to 7 m apart.
- Two memorial trees with plaques at the foot [seen `...Tree_Monument...`, `SJSU_Dawn_Redwood`]: a dawn redwood (deciduous conifer, bronze in autumn) and another; OSM has a memorial tree at (106, -32).

## Lamps, benches, bins, racks
OSM maps almost none of these (10 benches, 12 bins, 11 lamps in the whole campus), so place them by rule.

| Item | Look | Where and how often |
|---|---|---|
| **Mall lamp** | black post about 6 m with a fluted flared base; a short curved arm holds a bell-shaped black shade to one side; a banner arm on the other side carries a cloth banner about 0.75 x 2 m, gold or blue (leave marks off) [seen `...DSC03944`, `1280px-SJSU_Event_Center`] | both sides of Paseo de San Carlos and Paseo de César Chávez, about every 20 m [est] |
| **Plaza lamp** | black post about 5 m with a dark saucer-shaped head on top [seen `...El_paseo_de_chavez_Arch...`] | arch plaza and Student Union frontage |
| **Globe lamp** | black post about 3.5 m, one white globe held in a black ring [seen same photo, `...Fountain...DSC03933`] | fountains, the arch plaza, the library plaza |
| **Path bollard light** | grey cylinder 1 m tall, 0.25 m thick, flat mushroom cap [seen `...DSC03945`] | along lawn walks, every 8 to 10 m [est] |
| **Park bench** | black metal frame, brown wood slats, with back and arms, 1.8 m long, on its own small concrete pad in the lawn beside a walk [seen `...DSC03944`, `Paseo_San_Carlos`] | every 20 to 30 m along the mall walks, facing the walk |
| **Plain bench** | flat grey plank seat on two short legs, no back [seen `...DSC03945`] | beside building walks |
| **Seat walls** | long brick-faced platforms 0.45 m high and about 2.5 m wide around tree pits [seen `...1_2017-08-30`]; plain concrete seat walls step along the east side of Paseo de César Chávez [seen] | the tree plaza, paseo edges |
| **Seat cubes** | concrete cubes 0.45 m, sand-coloured | ring the paseo fountain; also on the library plaza |
| **Bin** | square precast concrete, sand-coloured, about 0.6 x 0.6 x 0.9 m, a bronze lattice panel on one face, flat cap [seen `...DSC03945`]. A **blue recycling bin** of the same size with a dark lid usually stands next to it [seen `...DSC03939`] | at every bench group and building door |
| **Round planters** | plain concrete drums about 1 m across and 0.8 m high | Event Center court |
| **Bike racks** | galvanised steel hoops in rows on a concrete pad [seen `...DSC03939`] | beside building entrances; OSM has 11 spots, the largest (64 bikes) at (78, 152) |
| **Emergency phone** | sky-blue column about 2.7 m tall and 0.3 m thick [seen `...DSC03944`] | one every 100 m or so on the malls [est] |
| **Bollards** | black steel posts 0.9 m with a red and white band | wherever a mall meets a street |

## Signs (describe, do not reproduce marks)
- Building names in raised metal capitals on the wall or on a concrete beam (Event Center: "ARENA ENTRANCE" in light blue letters about 0.6 m tall).
- A blue slab sign about 2.4 m tall and 1 m wide stands at mall entrances [seen `Paseo_San_Carlos`]. Leave it plain blue with white lettering of the mall or building name; no logo.
- "DISMOUNT ZONE" plates, white with small red symbols, fixed to lamp posts at the ends of Paseo de César Chávez [seen].
- Pole banners in gold and blue. Use flat colour only.
- Yellow newspaper boxes about 1.1 m tall stand at mall junctions [seen]; keep them blank.

## Fountains
| Fountain | Position | Look |
|---|---|---|
| **Paseo fountain**, where the two paseos meet | (219.7, -73.5), 6.9 m across [OSM] | sand-coloured cast concrete: a shallow bowl about 3 m across with its rim 2.3 m above the paving [lidar], on a tapering pedestal of four splayed fins, on a square plinth about 1.8 m. A polished brown stone ball about 0.6 m sits in the bowl, top at 2.8 m [lidar]; water spills through two notches in the rim to the paving. A ring of concrete seat cubes on stamped paving [seen `...Fountain...DSC03933`]. Stone `#d9c08f`, wet paving `#696960` |
| **Silva Family Fountain**, in front of the arch | (164, 61) [OSM, lidar] | a wide pale green fluted bowl about 2 m across on a dark square pedestal, rim 1.0 to 1.1 m high [lidar], standing in the turquoise tile panel |
| **Tower Lawn fountain** | (-13.4, -59.4), 11 m across [OSM] | a flat round concrete pad with low jets at ground level, benches on its rim (see `tower-hall.md`) |

## The Arch of Dignity, Equality and Justice
- By Judy Baca, 2008, the university's monument to César Chávez [text]. It stands at the south-west corner of the Student Union, on the east edge of Paseo de César Chávez: **centre at (173, 65.5)** [lidar].
- **Size [lidar]: 6.7 m tall, flat-topped, about 2.5 m thick.** Width about 7.8 m at the top and 7.2 m at the ground [est from `1280px-Arch_-50017847777`, scaled by the height]: the sides lean outward as they rise. Wikipedia says 25 ft, another source 22 ft; lidar agrees with 22 ft.
- **Its two faces look campus west (true 239°, to the paseo) and campus east.** One opening in the middle, 2.6 m wide at the ground, closing in steps to a point about 4.4 m up (a corbelled arch) [seen].
- Surface: smooth cream plaster with a slight sheen, `#e8dcc0`.
- Across the top of each face: a stepped eagle with spread wings built of green glass tile, about 5.6 m wide and 1.8 m tall, `#3f7a5e` [seen]. It is the farm workers' union emblem and part of the artwork, not a university mark.
- On each leg, each face: a round-headed mosaic panel about 1.1 m wide and 2.6 m tall in ochre and gold. West face: a farm worker in each panel. East face: portraits of Dolores Huerta and Mahatma Gandhi [text for the names, seen for the sides]. Under the arch: Chávez meeting Robert Kennedy [text].
- Ground [seen]: a circle of yellow-ochre paving about 12 m across under and around the arch with a thin red and blue rim; in front of the west face a turquoise tile panel about 10 x 2.5 m with a red tile border, `#89c9c6` and `#c5505a`. The fountain bowl stands in it, 9.6 m from the arch centre on the arch's axis.

## Gates
- **Boccardo Gate**, west end of Paseo de San Carlos at 4th Street: two equal towers 3.7 m square and 10.3 m tall, centres at (-41.7, -234.1) and (-37.9, -240.3), 7.3 m apart across the path [lidar]. Cream precast panels with dark joint lines, a red brick base about 2 m high with a diamond of green and cream tile on each face, two arched dark windows per face at the top, a low dark hipped metal roof. On the outer side of each tower a half arch springs down to a lower pier about 5 m tall. Incised lettering names the university and the gate [seen `...Boccardo_Gate...DSC03952`]. Panels `#beb0a1`, brick `#8a4636`.
- **South gate on 7th Street**: one tower 4 m square and 10.2 m tall at (331.3, -217.3), with a line of low posts 4 to 5 m tall running north-west from it [lidar, OSM "San Jose National Bank Gate"; seen `1280px-Portal_-2529552181`].
- Two smaller gateposts are mapped on San Fernando Street: Rotary Gate (-29, 172) and Ridder Gate (-102, 132) [OSM]. Boyce Gate and Lucas Gate exist [seen] but were not placed: see GAPS.

## Unknown or contradictory
- 9th Street Mall and Paseo de San Antonio: no photo. Use the ordinary walk recipe.
- Lamp, bench and bin spacing is estimated from single photos.
- Where the Tower Bell stands (a bronze bell on a black iron frame on a brick-paved pad [seen]): near Tower Hall, spot unknown.
- Where exactly the tree plaza of `...1_2017-08-30` is, and whether its trees are Chinese pistache or something else.
- The palm rows north of n +13 and south of n -157: lidar shows none; photos do not reach.

## Sources
`refs/campus-grounds/`: `1280px-Arch_-50017847777-e99677.jpg`, `1280px-Cesar-chavez-arch-9784d4.jpg`, `1280px-View_of_arch_symbol_Judy_Baca-78d257.jpg` (arch); `1280px-El_paseo_de_chavez_-50017847917-0c6ed0.jpg`, `-50017589496-9d5160.jpg`, `1280px-El_paseo_de_chavez_Arch_-50017063518-4d31dc.jpg` (paseo, palms, lamps); `1280px-Fountain_-San_Jose_State_University-_-_DSC03933-be1438.jpg`; `1280px-San_Jose_State_University_-_DSC03939/44/45` (lawn walks, lamps, bins, benches); `Paseo_San_Carlos-4e549c.jpg`; `1280px-San_Jose_State_University_1_2017-08-30-a06723.jpg` (plaza); `1280px-Boccardo_Gate_-San_Jose_State_University-_-_DSC03952-81685d.jpg`, `1280px-Boyce_Gate...`, `1280px-Sjsu_gate_way-8a8842.jpg`, `1280px-Portal_-2529552181-a969aa.jpg` (gates); `1280px-SJSU_Event_Center-474691.jpg`.
- [read] https://www.sjsu.edu/ha-public-art-tour/public-art/arch-dignity.php (title, artist, year)
- [read] https://en.wikipedia.org/wiki/Arch_of_Dignity,_Equality,_and_Justice (plaster, tile mosaics, who is shown, 25 ft)
- [found] https://50x50.sjmusart.org/baca/baca4/ ("twenty-two-foot arch", from a search result, not opened)
- Map lines and names: `data/raw/ways.json`, `data/raw/backdrop_osm.json`, `data/raw/points.json`. Trees and heights: `data/derived/trees.json`, `data/derived/dsm_height.npy`, `data/derived/reports/lidar.md`.
