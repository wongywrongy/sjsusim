# Provident Credit Union Event Center: modeling note (exterior)

OSM `w25774723` (whole complex) and `w973338163` (the arena box). Opened 8 September 1989 as the Event Center Arena; renamed in 2019 [text]. Interior: `interior-event-center.md`.
Marks: **[seen]** in a photo, **[text]** from a source that was opened, **[est]** my estimate, **[OSM]** from `data/raw`.

## Recognizable at a glance
1. A big sand-coloured arena on a terracotta-red base. Its top is a wedge: the long south and north sides slope back at about 40°, and the two end faces are tall trapezoids filled with a frieze of concrete X-braces and sunk triangles. A louvred box stands at each corner of the roof.
2. Two terracotta stairways on the west front, each passing under a beam that says ARENA ENTRANCE in sky-blue letters, each beside a square pylon with a small pyramid frame on top.
3. Between the stairs, a court with a clay-tile lean-to roof and a diamond-pattern tile medallion on the block above it.

## Massing
Plan box: **u** from the west end eastward (0 to 151 m), **v** from the south wall northward (0 to 70 m). World east = 233.7 + 0.857 u - 0.515 v; world north = -67.5 + 0.515 u + 0.857 v.
Accuracy: the lidar numbers in this note were read against this origin, so the formula gives true world positions for them. Converted exactly as `shared/coords.py` does, the outline's own south-west box corner is at (233.9, -67.7), 0.3 m away. Treat plan positions here as good to about 1 m and take exact edges from the manifest footprint and the lidar grid.
Heights are above ground, read from the 2020 lidar (`data/derived/dsm_height.npy`) along cuts through each part. OSM gives one height, 17.3 m, for the whole arena.

| Part | u, v (m) | Height [lidar] |
|---|---|---|
| Arena, flat top | u 59 to 137, v 12 to 57.5 | 18.5 m, with a rim at 19.3 m along the south and north edges |
| Arena south slope | u 62 to 137, v 0 to 12 | from 9.5 m at the south wall up to 19.3 m, 40° |
| Arena north slope | u 62 to 137, v 57.5 to 69.5 | from 19.4 m down to 9.7 m, 39° |
| Arena end faces (west at u 59, east at u 137) | vertical | trapezoids: 46 m wide at the top, 70 m at the base |
| Louvred roof boxes, four | u 67 to 72.5 and u 131 to 136, v 12 to 18.5 and v 52 to 57 | 23.7 m |
| Roof ribs, four, running north-south | u 76, 85, 112, 120 | 20.1 m |
| West block | u 46 to 58, v 10 to 58 | 11.3 m |
| Terrace level around it, and the south-west wing | u 40 to 58, v 0 to 64; u 2 to 58, v 0 to 16 | 6.3 m; parapet 7.5 m on the south edge |
| East block | u 137.5 to 145, v 13 to 56 | 12.0 m; its corners (v 0 to 12, v 58 to 68) 9.3 m |
| East annex | u 146 to 152.5, v 20 to 40 | 6.1 m |
| South stair | u 2 to 13, v 8.5 to 16.5 | climbs east from the ground to the 6.3 m terrace; side walls 7.6 m |
| North stair and terrace | stair u 2 to 10, v 42 to 50; terrace u 0 to 35, v 42 to 64 | terrace 4.4 m; a second flight at u 35 to 39 reaches 6.3 m |
| Entrance beams | u 0 to 1.5; v 8.5 to 16.5 and v 42 to 50 | top 4.5 m, span 8 m |
| Pylons | u 0 to 2; v 16.5 to 18 and v 40 to 41.5 | 8.3 m, plus the metal frame |
| Court (open, at ground level) | u 2 to 26, v 18.5 to 40 | |
| Sport Club lean-to tile roof | u 26 to 31, v 18.5 to 31.5 | 3.8 m at the eave, 5.9 m at the wall |
| Medallion block | u 26 to 33, v 32 to 37.5 | 9.6 m |
| Block behind the Sport Club | u 32 to 39.5, v 17 to 53 | 8.6 m |

Arena flat-top corners: (278, -27), (345, 13), (322, 52), (255, 12). South pylon (226, -52), north pylon (214, -32).
The south face runs along Paseo de San Carlos, world 233,-67 to 363,10. The west front faces Paseo de César Chávez.

## West front [seen `1280px-Event_Center_..._DSC03932-31fa86.jpg`, `1280px-SJSU_Event_Center-474691.jpg`, `ca8cc2_0916516a...-74bfd3.jpg`]
- **Stairs:** 8 m wide between side walls, terracotta-coloured concrete treads, steel handrails dividing them into lanes. They climb east to the terrace and the arena concourse doors.
- **Beam:** plain sand-coloured wall-beam about 1.9 m deep (underside about 2.6 m, top 4.5 m), spanning the 8 m stair from the side wall to the pylon. Letters: serif capitals about 0.9 m high, sky blue.
- **Pylon:** about 1.2 m wide seen from the front and 1.8 m deep, 8.3 m tall, a notch at two-thirds height, an open four-legged metal pyramid with a ball on top.
- **Court:** paving of pink concrete with dark red brick bands in a fan pattern; three drum planters about 2 m across and 1 m high; a lawn panel on the south half.
- **Sport Club wall:** terracotta base with white multi-pane windows (6 x 4 panes), glass doors, a lean-to roof of red clay barrel tiles above, "SPORT CLUB" in the same blue letters.
- **Medallion:** a square panel about 4 m across on the west face of the medallion block: a ring of dark red brick enclosing nested diamonds of cream, dark red and green tile. Small copies appear inside on the arena pylons.
- **Arena end face beyond:** a trapezoid. Its upper 6 m (from about 12.5 m to the roof) is the frieze: bays of about 9 m, each a concrete X with the four triangles between its arms sunk back and darker. Raised metal letters with the building name over the centre. Two of the louvred roof boxes show above it.

## South face, Paseo de San Carlos [seen `ca8cc2_4400ad6b...-6af187.jpg`]
- The south wall is 9.5 m tall. Its upper part projects about 4 m over the walk on four stepped concrete corbels; it is blank, scored into panels about 6 m wide. Raised dark letters with the building name near the east end.
- Above and behind the wall the arena slope rises to the roof: plain sand-coloured panels with scored joints.
- Ground level is recessed: terracotta walls, flush service doors, a black steel fence with bike racks behind it.
- At the south-east corner a curved terracotta and sand wall hides an outside stair to an upper door. Above it the east end face shows the X-brace frieze, and the south-east roof box stands at the top of the slope.

## Materials and colours
| Surface | Finish | Seen | Use |
|---|---|---|---|
| Walls, beams, pylons | cement plaster or painted concrete, fine sand texture, scored joints | `#e7d9af` low sun, `#d5b793` bright overcast, `#85735c` dull | `#d3ba93` |
| Base band, about 3 m high | same texture, painted terracotta red | `#b05b47` | `#b05b47` |
| Frieze recesses | darker, shadowed | `#a49d85` | `#a89a80` |
| Stair treads | integral-colour concrete, terracotta pink | `#e3aa78` low sun | `#c98a68` |
| Tile roofs | clay barrel tile | `#945b2b`, `#864f40` | `#9a5538` |
| Letters | painted metal, sky blue | `#69baf8` | `#5fb0ee` |
| Court paving | pink concrete with brick bands | `#bca092`, band `#af8c84` | same |
| Window frames | white | | `#f2f0ea` |
| Flat roof | light membrane | | white [OSM tag] |
| Sloped sides | same sand-coloured panels as the walls | | `#d3ba93` |

## Surroundings
- West: Paseo de César Chávez with its fan palms; black lamp posts with bell shades; a round fountain 7 m across at world 219,-73 where the two paseos cross [OSM].
- South: Paseo de San Carlos, grey concrete, then the Spartan Recreation and Aquatic Center.
- East: service lane and the Student Health Center [OSM name]. North: a lane, then the Music and Art buildings.

## Unknown or contradictory
- OSM gives the arena one height (17.3 m). Lidar shows a flat top at 18.5 m with sloped south and north sides and four boxes to 23.7 m. An earlier version of this note had the stairs 14 m wide, the beams 22 m long and the pylons 12 m tall; lidar says 8 m, 8 m and 8.3 m.
- Whether the X-brace frieze also runs along the sloped sides is not seen. Only the end faces are confirmed.
- The north and east faces were not seen. The north stair is seen only from the side.
- The sponsor's mark sits beside the name on the building; leave the mark off and keep plain lettering.
- Architect not found.

## Sources (`refs/event-center/`)
Files named above.
- [read] https://en.wikipedia.org/wiki/Provident_Credit_Union_Event_Center (dates, capacity, cost $31 million)
- [read] https://www.sjsu.edu/studentunion/event-center/index.php
