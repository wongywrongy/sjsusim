# Diaz Compean Student Union: modeling note (exterior)

OSM `w25774831`. Original building opened fall 1969 [text], by Ernest Kump [text]; west and east wings by Perkins and Will, finished 2016 [text]. Interior: `interior-student-union.md`.
Marks: **[seen]** in a photo, **[text]** from a source that was opened, **[est]** my estimate, **[OSM]** from `data/raw`, **[lidar]** roof height above ground read from `data/derived/dsm_height.npy` (2020).
Plan box for the lidar positions: origin (156.4, 56.0), `u` 0-203 m along the building from its west end, `v` 0-68 m northward. World east = 156.4 + 0.857u - 0.515v, north = 56.0 + 0.515u + 0.857v.
Accuracy: the lidar numbers in this note were read against this origin, so the formula gives true world positions for them. Converted exactly as `shared/coords.py` does, the outline's own south-west box corner is at (156.7, 56.1), 0.3 m away. Treat plan positions here as good to about 1 m and take exact edges from the manifest footprint and the lidar grid.

## Recognizable at a glance
1. A raw concrete block in the middle: huge columns that branch into brackets and carry layers of deep overhanging beams.
2. A long, low, white wing curving away to the west, its upper floor wrapped in white metal screens punched with holes of many sizes.
3. A slim screen-clad tower with an open top standing beside the glass entrance where old and new meet.

## Massing
The building is one bar 203 m long (campus east-west) and 68 m deep [OSM], from Paseo de César Chávez (west) to the 9th Street mall (east). Three parts:

| Part | Size [OSM outline] | Height [lidar] | World east, north |
|---|---|---|---|
| West wing | 103 m long; 41 m deep at the west end, 52 m at the junction; **south wall is one smooth curve** that swings 12 m south as it runs east | Two volumes, see below: tall north part 13.9 to 17.0 m, low curved south part 9.4 to 10.2 m | west end 126,115 to 144,77; curve ends 223,111 |
| Centre block (1969) | 67 x 68 m, outer line of the concrete frame | top frame 13.5 m; enclosed roof inside it 9.4 to 10 m (OSM part: 9.46 m) | centre 256,155 |
| East wing | 32 m long, 14 to 28 m deep; north wall runs diagonally | 9.3 to 10.3 m, rising to about 13.5 m on its north side next to the old block | east end 328,160 to 320,177 |
| Tower | 5.5 x 6.5 m, u 87-92.5, v 4.5-11 [lidar; OSM `w1460567278`] | 18.9 m | 229,109 |

West wing in section, from south to north [lidar]:
- **Canopy:** top surface 3.0 to 4.0 m, 2 to 4 m deep.
- **Low part:** flat roof at 9.4 to 10.2 m. It follows the curve: about 6 m deep at u 45 (v 26-32), 12 m at u 75 (v 20-32), 16 m at u 84 (v 16-32). It also wraps the south half of the west end. Inside it are the dining hall and, upstairs, the ballroom foyer.
- **Tall part** (the ballroom is inside it): u 5-75, v 32-66. One roof plane tilted up to the north: 13.9 m along its south edge, 17.0 m along its north edge (about 5.5°). A 3 m strip along the west edge sits at 14.2 m.
- **Toward the junction:** u 75-88 is flat at 13.3 m. u 88-103, the glass link, is 9.1 m with skylight ridges up to 11.4 m.

Centre block roofscape [lidar]: the top frame is a ring about 6 m wide at 13.5 m along the south and north edges, and a strip at 13.1 m along the west edge (u 104-110). Inside it: low roof at 9.4 to 10 m; a box at 13.5 m over the upper-level rooms (u 104-128, v 26-54); the atrium skylight at 14.5 to 16.3 m (u 132-142, v 20-38, centre about 259,151); a raised strip along the east edge at 14.4 to 17.2 m (u 165-173, v 8-48).

Walls follow the campus grid: long faces look true SSE (149°) and NNW (329°).

## West wing [seen `Project_..._01-1-scaled-a136b3.jpg`, `history1-d1aeb1.jpg`, `22426597...-b325cf.jpg`]
- **Ground floor:** floor-to-ceiling clear glass along the whole curve, doors every few bays, set back about 3 m under a white canopy.
- **Canopy:** thin white metal blade, top at 3 to 4 m [lidar], running the full curve and wrapping the west end, where the fascia carries grey capitals "STUDENT UNION WEST".
- **Upper floor:** a band about 5.5 m high of white aluminium panels, each about 1.5 m square, perforated with round holes from 2 to 12 cm in a cloudy, pixelated pattern. Glass and solid wall sit behind it.
- **Top:** the screen band ends at the low roof, 10 m. Behind it, set back 6 to 16 m, the tall part shows as a dark glazed strip about 3.7 m high with slim white posts every 4.5 m, then a thin white roof edge at 13.9 m. At the south-west corner the low roof sails out about 6 m beyond the glass like a prow.
- **West end:** north half is a plain box of grey panels with one strip window per floor; south half is the glazed entrance under the canopy with the screen above.

## Junction and tower [seen `Project_..._02-d6322c.jpg`]
- Between the west wing and the concrete block: a clear glass wall two storeys high and about 17 m wide, grey mullions, sliding doors in the middle, reached by seven wide concrete steps (floor is about 1 m above the plaza). The same gap has doors on the north side.
- Tower: steel frame, south and west faces covered in the same perforated panels, the other faces in plain silver panel. The top 3 m is an open frame under a flat projecting roof. No clock, no bells seen.

## Centre block [seen `Project_..._06-1410x921-52db5b.jpg`, `..._02`, `..._09`]
- Board-formed concrete, form lines vertical on columns and horizontal on beams. Columns about 1.2 m square in pairs, each spreading into stepped brackets.
- Three tiers of concrete: upper floor slab (about 5 m [est]), roof slab (9.5 to 10 m [lidar]), and an open top frame of beams with sky visible under it (13.5 m [lidar]). Each tier overhangs the one below by 2 to 4 m.
- Between columns: grey-green glass and white panel infill, set back behind walkways. Wide concrete stairs with steel rails climb the outside to the upper terraces on the east side.

## East wing [seen `Project_..._04-795x421-ff4d88.jpg`, `..._06`]
- Two white "C" frames (roof, wall and floor wrapped in white panel) with glass between, one taller than the other; a flat board-formed concrete wall panel about 12 m wide between them; perforated screen on the upper floor of the taller frame. Doors under the taller frame, four steps up from the 9th Street mall.

## Materials and colours
| Surface | Finish | Use |
|---|---|---|
| Metal panels, canopy, roof edge | white to pale silver aluminium, satin | `#d8dadb` |
| Perforated screens | same white; reads darker from far away because of the holes | `#d8dadb` panel, `#b6b8b6` at distance |
| Grey box panels (west end) | smooth fibre cement or concrete panel | `#8e9088` |
| 1969 concrete | board-formed, weathered, warm grey | `#a39c90`, soffits `#7f7a72` |
| New concrete walls and seat walls | smooth, lighter | `#b8b5ad` |
| Glass | clear with a green-blue cast | tint `#5b8390` |
| Terrace umbrellas | fabric, bright blue | `#2a7fd0` |

## Surroundings
- South of the curve: the Union Square Dining Terrace, about 58 x 34 m [OSM `w762193698`], concrete paving with dark bands, low concrete planter walls, wood-topped benches, square steel tables under blue umbrellas, crape myrtles.
- West: Paseo de César Chávez with its double row of fan palms; the Arch of Dignity stands just south-west (see `campus-grounds.md`).
- North-east: a paved plaza between the concrete block and the east wing, with a low wall sign for the Student Union Theater.
- South: Music and Art buildings 12 to 35 m away. North: Engineering and Industrial Studies.

## Unknown or contradictory
- **Heights.** OSM has none for the wings; its 9.46 m for the centre is the enclosed roof, not the top frame (13.5 m). Heights marked [lidar] are measured; the upper floor level is still an estimate.
- What the raised strip along the east edge of the old block is (14 to 17 m): not seen.
- North face of the west wing and of the centre block: not photographed.
- The tower stands on the OSM square: lidar finds it at 229,109, 18.9 m tall. An earlier version of this note guessed 25 m; that was wrong.
- An undated photo shows "Spartan Bookstore" window graphics on the west end; the October 2026 plan puts the bookstore in the centre block. Leave window graphics off.

## Sources (`refs/student-union/`)
`Project_SJSU-Student-Union_01-1-scaled-a136b3.jpg` (curve), `_02-d6322c.jpg` (tower, entrance), `_04-795x421-ff4d88.jpg` (east end), `_06-1410x921-52db5b.jpg` (north-east plaza), `_09-7654ec.jpg` (tower), `history1-d1aeb1.jpg` (west end), `1280px-Student_Union_on_el_paseo_de_chavez-8f3b1d.jpg`, `22426597_...-b325cf.jpg` (terrace), `SU_Floorplan_*.jpg` (outline check).
- [read] https://perkinswill.com/project/san-jose-state-university-student-union/ (Kump, wings, 242,700 sq ft, atrium)
- [read] https://www.sjsu.edu/studentunion/about-us/history.php (1969 opening, 2016 completion)
