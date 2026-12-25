# Gaps: what the references do not show

Ranked by how much one visit from the owner would improve the result. Each line says where to stand and what must be in the frame. This list seeds `docs/CAPTURE_LIST.md`.
Phone photos are fine: landscape, level, whole subject in frame with some ground and sky, then one closer. Put them in `refs/<building>/` with `own` in the name. They stay look-only like everything else in `refs/`.
"North side" below means the side toward San Fernando Street, "south" toward San Salvador, "west" toward 4th Street, "east" toward 10th Street.

## A. Ten minutes at a browser (worth more than any single photo)
| # | What | Why | How |
|---|---|---|---|
| A1 | King Library floor maps, 9 of them | The whole interior layout of a tier 1 building. The maps are on a host that forbids scripts | Open https://booking.sjlibrary.org/map/622 then 621, 637, 638, 633, 623, 634, 635, 636. Screenshot each full map into `refs/king-library/` as `floor-LL.png`, `floor-1.png` and so on |
| A2 | King Library tour pictures, 7 | Same | Open https://library.sjsu.edu/tour and save the picture for each floor |
| A3 | Classroom Search Tool | Seats and furniture for every classroom: the base for all tier 3 interiors | Open https://lookerstudio.google.com/reporting/b29ff26e-cc22-4d0f-b3c7-2c5f6f26277d , export or screenshot the table for each building |
| A4 | Everything else the script could not save: 37 links in all, 22 of them King Library (A1 and A2 above, two atrium glass photos, two thesis pages), 7 old-library pictures for Clark Hall, 3 housing pages, one small architect's picture of Campus Village, the historic Morris Dailey stage photo, one Student Union history page, the recreation centre gallery and one ISB video | Mostly single photos; the Morris Dailey stage photo is the useful one | `refs/TO_SAVE_BY_HAND.txt` lists each link and the reason. It is rebuilt on every run of `tools/fetch_refs.py` |

## B. On campus, ranked
| # | Subject | Stand where, frame what | Shots | What it settles |
|---|---|---|---|---|
| 1 | **Evacuation plans** ("you are here" floor plans posted by lifts and stair doors) in King Library, Student Union, Recreation and Aquatic Center, Event Center, Tower Hall, Clark Hall, Campus Village B, the Science Building (ISB), and any other building passed | Square-on, close enough to read room names, one per floor | about 25 | Room positions everywhere. No floor plan was found for the Recreation Center, Event Center, Tower Hall, Clark Hall or ISB |
| 2 | **Victory Salute statue** | (a) From the Clark Hall side, 12 to 15 m back, on the line of the podium's long axis, eye height: both figures front-on, whole podium, and the plaque in the paving. (b) Square-on to the long side from the Tower Hall side, 20 m back, with a person standing against the podium. (c) Standing at one end, looking down along the top of the steps | 3 | Facing (known to 8° only), plaque position (3 m), podium depth, and the height: published 6.7 m, lidar and photos say 6.0 to 6.2 m |
| 3 | **Tower Hall outside** | (a) North side: 30 m north of the tower, tower gable and the wing beside it. (b) Rear: from the east, the whole stage-end wall to the roof. (c) South-west corner by the tall cypress: the low roof sloping up at the corner. (d) One bay of the south side square-on, plinth to eave, between two buttresses. (e) The front from the lawn: is there ivy on the tower now? (f) Where the Tower Bell stands, with the building behind it | 6 | Two faces have no photo at all. Eave depth and window shape on the flanks. Ivy or bare |
| 4 | **Morris Dailey Auditorium inside** | (a) From the middle of the stage front, looking back: balcony and rear wall. (b) From the balcony rail toward the stage. (c) From a rear corner along one side wall: all window bays. (d) The lobby, both ways | 4 | Balcony, rear wall, bay count, lobby: none has a photo |
| 5 | **Recreation and Aquatic Center inside** | (a) From the track at each of its four corners, looking along it. (b) The multi-activity court from its door, and a note of where that door is (which floor, which side of the gym). (c) One studio. (d) The pool deck from the building's doors, both pools in frame. (e) The stair and lift nearest the lobby | 9 | Second-floor layout and the position of the studios and stairs, all worked out from sight lines; the multi-activity court is not placed at all |
| 6 | **Event Center** | (a) North face square-on from across the paseo. (b) East face. (c) A sloped side close up, eave to ground. (d) Inside, from the concourse rail at a corner: floor, seating bowl and roof. (e) From the floor looking up at one side of seats | 5 | Two faces unseen; whether the cross-brace band runs along the sloped sides; how far the floor is below the concourse; row count |
| 7 | **Student Union** | (a) North face of the west wing. (b) North face of the centre block. (c) The raised strip along the east edge of the old block, from the east. (d) Bowling centre. (e) Theatre from its door. (f) Bookstore from its entrance. (g) Food court | 7 | The unseen faces and the rooms with no photo |
| 8 | **King Library** | (a) South face, toward the Science Building. (b) The middle of the Fourth Street face. (c) East face from the campus side. (d) Inside: lower level, one of floors 2 to 4, the children's room, a lift lobby | 7 | Window pattern on three faces is a guess; four floors unseen |
| 9 | **Campus Village** | (a) Building B from across 10th Street: the whole east face and the gap between its wings. (b) A's east and north faces. (c) C's north face from the paseo. (d) The clock tower top and spire from the courtyard, zoomed. (e) Lobbies of B, A, C and 2 from the door | 9 | Four faces unseen; what fills the gap; spire height; no lobby photo for any of them |
| 10 | **Clark Hall** | (a) North face square-on. (b) East end. (c) One sloping panel close up from the side | 3 | Two faces unseen; what the sloping panels are and whether the glass leans |
| 11 | **Grounds** | (a) 9th Street Mall looking north from Paseo de San Carlos, and south from San Fernando. (b) Paseo de San Antonio looking east from 4th Street. (c) Each gate square-on: Boyce, Lucas, Rotary, Ridder, with the street corner readable. (d) The palm rows on the 7th Street paseo looking north from the fountain, and south from San Fernando. (e) One each, with a person for scale: mall lamp, plaza lamp, bench, bin, bike rack, emergency phone, bollard | 16 | Two malls have no photo; two gates are not placed; furniture sizes come from single photos |
| 12 | **Science Building (ISB) and Hammer Theatre** | Ground-floor lobby of each from the door; one ISB upper-floor lounge | 3 | Only renderings exist for ISB; the Hammer has only small pictures of its rooms |
| 13 | **A typical classroom, corridor and stairwell** in Dudley Moorhead, Sweeney, Clark, Engineering, Boccardo and MacQuarrie | From the door, lights on; plus the layout sheet posted inside each lecture room | 12 | Tier 3 interiors are built from a kit with no photo behind it |

## C. Not answerable from photos
- Exact floor-to-floor heights anywhere: every interior ceiling height in the notes is an estimate from lidar roof heights.
- The lidar is from April 2020. Anything built or cut down since is missing; the palm rows and street furniture were read from it and from older photos.
- Artworks (the arch mosaics, the library pieces, the murals) are described only as far as needed to place a stand-in. They are not to be copied.

## D. Where the references contradict the map data
Heights below are lidar, above ground. Each building's note has the detail.
| Subject | Map or published value | What the references and lidar show |
|---|---|---|
| Tower Hall | OSM outline has no height; OSM tower part 25.4 m (manifest tower part 21.8 m); "stage house" flat 13.2 m | tower ridge 27.4 m, eave ledge 20.3 m; the east block is gabled, 13.0 m; the auditorium is a flat roof at 12.7 m behind tile slopes |
| Tower Hall, auditorium footprint | the outline and the manifest footprint are 30.2 m across the auditorium | that line is the roof edge. The walls stand about 2 m inside it on each side (estimate, plus or minus 1.5 m); the hall is about 25 m wide inside |
| Victory Salute statue | not in OSM; published height 6.7 m; the pipeline's published point is 9 m off | podium centre at world (61.7, 27.5), long axis bearing about 12°; heads at 5.0 and 4.4 m, raised fist about 6.0 to 6.2 m |
| King Library | 9 levels; parts of 42 m | 8 levels above ground; slab roofs 38 m; the 42 to 45 m parts are raised roofs |
| Student Union | no heights for the wings; centre 9.46 m | centre frame top 13.5 m; tower 18.9 m |
| Event Center | one box, 17.3 m | flat top 18.5 m, south and north sides sloping at about 40°, four roof boxes to 23.7 m, a terrace at 6.3 m |
| Campus Village B | 15 levels on one outline | only the tower block is 15; wings 9, ends 7; a 24 m open gap between the wings |
| Campus Village A, C, 2 | no heights | A ridge 30.6 m, C ridge 28.2 m, CV2 32 to 33 m with a 38 m core |
| Clark Hall | 5 levels, no height | wings are four storeys; 20.9 m and 16.7 m |
| Recreation and Aquatic Center | 2 levels, no height | 12.5 to 13 m, pool-side block 15 to 16 m |
| Arch of Dignity, Equality and Justice | Wikipedia: 25 ft | 6.7 m (22 ft) |
| Street furniture | almost none mapped (10 benches, 11 lamps on the whole campus) | lamps, benches, bins and racks line every mall: see `campus-grounds.md` |
