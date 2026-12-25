# Tower Hall (and Morris Dailey Auditorium): modeling note

OSM `w25774628`. Origin of the world frame. Photos are look-only (`refs/tower-hall/`).
Marks: **[seen]** in a photo, **[text]** from a written source, **[est]** my estimate, **[guess]**, **[lidar]** measured on `data/derived/dsm_height.npy` (building-class cells only, height above ground).
**Changed after the lidar arrived:** every height in "Massing", and the roofs: most of the building is flat-roofed behind tile slopes.
**Changed after the interior photos were read:** the auditorium flanks have tall arched windows over exit doors, and deep eaves (see "South flank"). **The footprint along the auditorium is the roof edge, not the wall** (see "Three lines" under the massing table).

## Recognizable at a glance
1. A tall, slightly tapering grey-tan stucco tower with a steep red-tile saddle roof between two pointed gables, a bay balcony high on the lawn side.
2. Next to it a low two-storey hall under red clay tile: a wide low gable with a row of five arched windows over one big round brick-and-tile portal.
3. Dark red brick and patterned tile trim everywhere, palms and white roses at its feet, a lawn in front.

## Orientation (world frame: +X east, -Z north; below "east, north" in meters from the origin)
- Walls run at true bearings 59° and 329°. "Campus west" = facing 239° (WSW), "campus north" = facing 329° (NNW).
- **Tower** = part `w973338175`, the west tip of the footprint: corners about (-28.8, 5.7) (-20.4, 11.9) (-17.2, 6.6) (-25.5, 1.7).
- **Front = the WSW wall**, facing the Tower Lawn. Tower at its north end, portal south of it near (-17, -9) [est: centre of the auditorium part's west end].
- Auditorium (`w973338173`) runs WSW to ENE behind the portal; stage house (`w973338172`) at the ENE end.
- Tower roof: ridge runs NNW to SSE. **Gable ends face NNW and SSE; tile slopes face WSW (lawn) and ENE.**
- Pinned by: `...DSC03877` (fountain circle in front; OSM fountain is at (-13, -59)), `...Tower_Hall-4` (tower square-on, portal at lower right), `...Tower_Hall-1` (SSE gable seen from the south lawn).

## Massing [lidar unless marked]
Plan box: origin world (east -8.6, north -27.9), `u` 0 to 49 toward campus east (true 59°), `v` 0 to 40 toward campus north (true 329°). World east = -8.6 + 0.857u - 0.515v, north = -27.9 + 0.515u + 0.857v. Positions good to about 1 m.

| Volume | Box position | Heights and roof |
|---|---|---|
| Tower | u 0 to 10 (10 m deep), v 34 to 40.5 (lawn face 6.5 m wide), not square; base flares to about 8 m wide [seen] | a ledge all round at **20.3 m**; ridge **27.4 m**, running NNW to SSE over u 5.3; gable copings 27.9 m; pitch about 56°; corner caps 21.2 m. On the lawn side the first 2.5 m (u 0 to 2.5) is a flat-topped block at 22.5 m across the whole face: the dormer over the bay balcony |
| Link bay beside the tower | u 3.5 to 12, v 27 to 33.5 | tile slope facing the lawn from an eave at 9.5 m up to 11.0 m, 3.5 m deep (about 24°); flat roof at 11.0 m behind |
| Gable front | wall at u 3 to 5, v 12 to 27 (about 15 m) | a shaped gable wall, apex 12.2 m at v 19.5, falling at about 14° to about 10.3 m at each end. No roof runs back from it: a flat roof at 11.0 m lies behind (u 5.5 to 12.5) |
| Turret south of the gable | u 4 to 7, v 11 to 14 | pyramid tile roof, peak 13.7 m |
| Auditorium: the flat roof only (the hall under it is wider, see "Three lines" below) | u 13 to 42, v 9.5 to 29.5 (29 x 20 m) | **flat roof at 12.7 m**, parapet 12.9 to 13.1 m, three small vents to 13.9 m on the centre line |
| Tile slopes along the auditorium | south side v 4.5 to 9.5; north side v 29.5 to 34.5 (u 20 to 42) | eave 10.0 to 10.3 m, rising at about 28° to meet the flat roof at 12.7 m. From the ground they read as a full tile roof |
| South-west block | u 10 to 22, v 0 to 5 | low hipped tile roof, eave 9.3 m, ridge 11.3 m |
| South-west corner | u 4 to 12, v 5 to 9.5 | one slope rising eastward from 4.7 m to 11 m; probably the porch roof, not identified in a photo |
| North wing by the tower | u 11 to 23, v 30 to 40.5 | flat at 11.0 m, sloping down to eaves at about 9.5 m on its north and east sides |
| East block (stage end) | u 43 to 49.5, v 12 to 26.5 | gabled, ridge 13.0 m along `u` at v 19.3, eaves 9.0 m, about 30°; gable end faces ENE |
| Chimney-like turret | u 41.5 to 43, v 11 to 12.5 | 15.6 m |
| Low pieces at the east end | u 43 to 49.5, v 9.5 to 11 and v 27 to 29 | 4.0 to 5.0 m |

OSM heights for comparison: tower part 25.4 m (lidar ridge 27.4 m), auditorium part 12.7 m (agrees), "stage house" 13.2 m flat (lidar: gabled, 13.0 m ridge), rest 10.95 m.

**Three lines across the auditorium: do not mix them** (all on `v`; the hall's centre line is v 19.3):
- **Roof edge (eave):** v 4.2 and v 34.4, 30.2 m apart [lidar]. **The manifest footprint and the OSM outline follow this line** from u 22 to u 42.
- **Outer wall face:** about v 6.5 and v 32.5, 26 m apart [est, plus or minus 1.5 m: from the hall's inside width, about 25 m, and the eave shadow in `...DSC03877`].
- **Flat-roof edge:** v 9.5 and v 29.5, 20 m apart [lidar; this rectangle is manifest part 2, OSM `w973338173`].

So along the auditorium the manifest footprint is the roof edge, not the wall. Keep the edge of the tile roof on the footprint and set the flank walls in about 2 m under a deep eave. If the walls are extruded from the footprint instead, the hall comes out 4 to 5 m too wide inside and the eaves vanish. The inset is the least certain number in this note: a square-on photo of one flank bay settles it (`GAPS.md`, B3 d).

Two small square turrets with pyramid tile roofs rise above the roofs: one just south of the gable front (about 3 m square, brick and tile walls, one arched opening per side), one at the ENE end of the south flank (plain stucco, chimney-like). [seen]

## Front (WSW) facade, north to south [seen in `...Tower_Hall-3`, `-4`, `-5`, and the 1910 plate `...Paci-74b8f7`]
- **Tower face (6 m):** battered corner buttresses for the bottom third, then plain stucco. Three slit windows side by side (each about 0.7 m wide) in a brick frame, in two tiers with patterned tile panels between; small-pane sashes, flat-pointed heads. A brick and tile belt with hanging triangles crosses the buttresses at the tier break. Plain shaft above. At the top a three-sided bay balcony on a stepped corbel with diamond tile panels; over it twin round-arched windows, a brick tympanum with a round medallion, and a small tiled hood. Paired round corner shafts end in bell caps just above the eave; two scroll brackets per side lower down.
- **Tower gable faces (9.7 m):** three round-arched windows in brick, a brick drip band over them, a long shallow balcony on five heavy corbels with a brick and tile parapet. Steep gable with a tile-edged coping. Horn loudspeakers at the corners. [seen `...Tower_Hall-2`]
- **Link bay:** upper floor three narrow windows behind a red-brown timber balcony on brackets; below, one small rectangular window.
- **Gable front:** five round-arched windows in a row, linked by one scalloped brick and tile hood. Centre below: the portal, a half-round opening about 4 m wide inside three concentric rings of brick and patterned tile; recessed double wooden doors, glazed in arched panes, fan transom. About six brick steps, three handrails, low tiled cheek walls (green, cream and red diamonds). A half-round window on each side of the portal, brick-framed with a tile disc in the head. Bronze plaque left of the portal.
- A patterned brick and tile plinth about 1 m high runs round the whole building.
- Modern palms hide much of this facade: count bays from the 1910 plate, but the wings to the right of the gable in that plate were demolished in 1964 [text].

## South (SSE) flank [seen `...Tower_Hall-1`, `...DSC03877`]
Long tiled auditorium roof with deep eaves (about 2 to 2.5 m beyond the wall [est from the eave shadow and the hall width inside]; the lidar edges at v 4 and v 34.5 are the eaves, so the walls stand at about v 6.5 and v 32.5), a patterned brick and tile band under the eave, stucco wall with four or five battered buttresses. Between the buttresses: **tall round-arched small-pane windows (glass about 2.2 m wide, sill about 2.8 m, crown about 7 m) with a wooden exit door under each**; mostly hidden by trees outside, clear in the interior photos, and the same on the north flank. **Window centres per flank: about u 39, 34 and 29, and probably a fourth at u 24** [est, plus or minus 1.5 m: inside, the first window recess starts 2 to 2.5 m from the stage-end corner and the bays repeat every 5.1 m; three are seen, the fourth is inferred]. Buttresses stand between and beside them, at about u 41.5, 36.5, 31.5, 26.5 and 21.5, which agrees with the four or five seen outside. West of u 22 the south-west block and the north wing stand against the hall, so there is no outside wall and no window there [outline]. Rectangular windows only on the lower hipped block near the west end. Plinth band; service doors at the east end.

## Materials and colours (sampled from 5 photos; hex is a base colour to light, not a photo value)
| Surface | Finish | Range seen | Use |
|---|---|---|---|
| Walls | rough pebble-dash stucco, coarse, slightly streaked | grey-green `#6a6b64`-`#b2b4b1` at noon, tan `#cebba7` to cream `#fadc9e` in low sun | `#a39f8f` |
| Roof | clay barrel (mission) tile, mixed tones, visible ridges | `#d3957f`-`#dc9879` at noon, `#ef9367`-`#fa8c4a` in low sun | `#c4714f`, vary per tile |
| Brick | dark red-brown, raked joints | `#69382a`-`#a57b73` | `#874a3b` |
| Tile inlay | matte: cream, sage green, dark red, in diamonds and chevrons | not sampled reliably | `#d8cdb0`, `#8f9c7a`, `#7a3327` [est] |
| Timber balcony | painted red-brown | `#2c2226` in shade | `#6b3a30` [est] |
| Doors | varnished mid-brown wood | [seen] | `#8a5a2e` [est] |
| Window frames | white or cream small-pane sashes | [seen] | `#e6e2d6` |

## Surroundings
- West: Tower Lawn, flat, open. South: second lawn with a round concrete plaza about 11 m across with a low ground-level fountain at (-13, -59), benches on its rim.
- At the base: white rose beds, clumps of Mediterranean fan palm either side of the portal, a tall Italian cypress (about 18 m) at the south end of the gable front, two or three very thin Mexican fan palms taller than the tower (about 30 m) near its north-west corner and south of the portal, a large deodar cedar on the south lawn.
- Low tiled wall with the building's name in front of the link bay. Slim dark lamp posts. Grey unit paving at the steps.

## Unknown or contradictory
- **Tower height:** settled by lidar: ridge 27.4 m, eave ledge 20.3 m. (OSM's part says 25.4 m; the Commons category files it under 27 m.) An earlier version of this note guessed an eave of 19 m and a ridge of 25.5 m.
- **Roofs:** the first version described full gabled tile roofs over the auditorium. Lidar shows a flat roof behind tile slopes; photos from the ground cannot show that. The east block does have a real gable.
- **Ivy:** summer photos from 2012 and 2017 show the tower's lower two thirds under ivy; 2009 and the newest photos show bare stucco. Modeled bare is the safe choice. Owner: is there ivy now?
- **North (NNW) and rear (ENE) faces: no photo at all.** Do not invent detail there; plain stucco, plinth and tile roof until photographed.
- Storey count inside the tower, and what the tower-top room is: unknown.
- Wikipedia gives 1910, Spanish Colonial Revival, architects Sellon and Hemmings [text]; the 1910 magazine plates credit the State Engineering Department [text].

## Sources
`refs/tower-hall/` (my downloads start `1280px-`; the files named `commons_*.jpg` are the same photos saved by the Tower Hall modeler):
`1280px-Tower_Hall_-_Morris_Dailey_Auditorium...-cfbef2.jpg` (whole front, low sun), `1280px-USA-San_Jose_State_University-Tower_Hall-1` to `-6` (details, noon), `1280px-Tower_Hall-_San_José_State_University_-_DSC03877/86/89/91`, `1280px-Tower_Hall_-4044867770/69822/71628`, `1280px-San_Jose_Bike_Tour` (ivy, 2012), `1280px-San_José_State_University_1_2017-08-28` (ivy, paving), `1280px-The_Architect_and_engineer...` (five 1910 plates: front, arcades, portal, bird's-eye, construction).
- https://commons.wikimedia.org/wiki/Category:Tower_Hall,_San_Jos%C3%A9_State_University
- https://en.wikipedia.org/wiki/Tower_Hall_(San_Jose_State_University)
- Interior (Morris Dailey): see `docs/modeling/interior-morris-dailey.md`.
