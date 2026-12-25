# Campus Village (A, B, C and 2): modeling note

Positions are metres from the Tower Hall origin as (east, north). "Campus north" is true bearing 329°, "campus east" 59°.
Each building has a plan box: `u` runs campus east from the box's west edge, `v` campus north from its south edge.
Accuracy: the lidar numbers in this note were read against the box origins in the table, so the formula gives true world positions for them. Converted exactly as `shared/coords.py` does, the outlines' own south-west box corners are A (512.4, -116.0), B (540.1, -102.3), C (459.5, -28.6), 2 (416.3, -67.5): 0.5 to 0.8 m further east-south-east. Treat plan positions here as good to about 1 m and take exact edges from the manifest footprint and the lidar grid.
World east = E0 + 0.857u - 0.515v, world north = N0 + 0.515u + 0.857v.

## What makes it recognizable

1. A 15-storey pink and cream tower (Building B) with a round clock under an arched hood, a red metal hipped roof and a thin white spire. It is the tallest thing on campus and closes the view east.
2. A, B and C share one recipe: two storeys of red brick with cream stone bands, salmon-pink walls above, cream top storeys, red standing-seam hipped roofs, brown downspouts running the full height.
3. Campus Village 2 is the odd one out: two plain white slabs slipped past each other, with a flat salmon stair core, blue-green glass corner bays and yellow roof soffits.

## Massing (heights are lidar, 2020, above ground; storeys from the SJSU floor plans and photos)

| Building | OSM id | Box origin (E0, N0) | Box u x v | Storeys | Shape |
|---|---|---|---|---|---|
| A | `w25774741` | 511.7, -115.6 | 45 x 60 m | 8 | L. West bar u 0-19, v 0-60. South bar u 0-45, v 0-18 |
| B | `w25774742` | 539.4, -102.0 | 53 x 163 m | 15 / 9 / 7 | Tower block in the middle of the west side, with a nine-storey wing running south and another running north along 10th Street |
| C | `w25774740` | 458.9, -28.5 | 62 x 64 m | 7 | L. West bar u 0-20, v 0-63. North bar u 0-62, v 43-63 |
| 2 | `w594034896` | 415.8, -67.4 | 33 x 75 m | 10 | Two slabs 15 m wide. West slab u 2-16, v 0-48. East slab u 16-31, v 28-75. End blocks u 1-33, v 0-15 and u 0-31, v 61-75 |

**Building B parts:**

| Part | u, v | Storeys | Height |
|---|---|---|---|
| South end block | u 33-52, v 0-10 | 7 | flat roof 24.3 m, parapet 25.5 m |
| South wing | u 34-52.5, v 10-71 | 9 | eave 30.4 m, ridge 33.6 m along u 43 |
| North wing | u 34-52.5, v 95-155 | 9 | eave 30.4 m, ridge 33.6 m |
| North end block | u 37-52, v 155-163 | 7 | flat roof 24.1 m, parapet 25 m |
| Gap between the wings, open to the ground | u 34-53, v 71-95 | | 24 m wide, on the 10th Street side |
| Tower block flanks | u 3-33, v 52-70 and v 96-115 | 15 | flat roofs 48.0 m, parapets to 49.4 m |
| Clock tower, centre of the west face | u 1-20, v 72-94 | 15 + roof | parapet 52.7 m, hipped roof from about 50.5 m to 58.2 m, box on top to 59.9 m. Spire about 8-10 m more (guess from photos) |
| Lift and stair cores | u 31-41.5, v 54-70 and v 96-112 | | 56 m |
| Low roof in the court between the flanks | u 21-33, v 70-96 | 2 | 6-10 m |
| Entry pavilion | u -3 to 1, v 72-94 | 2 | 10.5 m |

- Clock tower centre is at about (506, -25). The entry pavilion front is at about (494, -32) and faces campus west, true 239°.
- Storeys: about 3.1 m floor to floor above a ground storey of about 4.5 m (4.5 + 14 x 3.1 = 47.9, the flank roofs). The same fits A and C.
- **A:** eave 26.3-27.7 m, ridge 30.6 m. Lift tower at the inner corner (u 13-20, v 6-17) 32 m. East end of the south bar (u 37-45) is a flat block at 19.5-20.8 m. North end of the west bar (v 54-60) is flat at 22.4 m.
- **C:** eave 23-24.5 m, ridge 28.0-28.4 m. Lift tower at the inner corner (u 10-20, v 44-55) 29 m. The south end of the west bar (v 0-7) is a flat-roofed cream block at 19.3-20.5 m.
- **2:** slab roofs 32-33 m with small boxes to 35 m. The core between the slabs (u 10-23, v 28-45) is 38 m.
- Hipped roofs pitch about 20° (3.2-4 m rise over half the bar depth).
- The tower block of B sits on the axis of the 42 m gap between A's north end and C's south end. That gap is the courtyard.

## Faces of A, B and C (all seen in photos)

- **Base, storeys 1-2:** red brick, running bond, light mortar. Cream stone bands: a sill band, a double band between the two storeys and a moulded band on top. On B and C the lower storey has paired rectangular windows and the upper one round-arched windows in brick arches. On A the arches are on the ground storey.
- **Middle:** salmon-pink panels with a grid of thin joints. Single punched windows about 0.9 m wide and 1.5 m tall, dark frames, roughly 3.3 m apart (C's 20 m end face has four columns plus a glazed strip).
- **Top:** one cream storey on C, two on A and on B's wings, above a cream string course. C's top windows are taller with an arc drawn in the glazing bars.
- **Glazed strips:** full-height bays of dark green framed glass, three panes wide, at stairs and lounges. Two or three per long face.
- **Downspouts:** brown, exposed, with leader heads under the eave, every 10-12 m. Do not leave them out; they read from far away.
- **Roofs:** low hipped standing-seam metal, brick red, deep eaves with a cream cornice and brown soffit, small triangular vents on the slopes. Lift towers and some end blocks are flat-roofed cream boxes.
- **A only:** stacks of French doors with black metal Juliet balconies, and louvred panels beside the windows on the courtyard side.
- **B tower, west face:** centre bay five windows wide, cream panels between pink piers, a dark glass slot on each side, then the flanks. The top two storeys are cream with arched windows and small pink diamond ornaments. The clock is about 4 m across, white face, black hands, under a half-round hood that breaks the eave. Behind it a red hipped roof, a cream box, and a white spire with two short side needles.
- **B entry pavilion:** two-storey cream stone portico, three bays. The centre bay has a wide segmental arch at storey 2 with a loggia and dark railing, the lettering "San Jose State University Resident Activity Center" above it, and a strip of red metal roof. Lantern lights on the piers. Dark green awnings on the brick to its right (the Village Market, from text).

## Faces of Campus Village 2 (seen in two photos and one rendering)

- Slabs of white panels, joints forming a tall grid. Narrow vertical windows, single and paired, slightly staggered from floor to floor.
- The east half of the south end block (u 16-33) is a flat salmon wall whose parapet stands about 2 m above the white slab. Small letters "Campus Village 2" on it at ground-storey height. The taller core between the slabs is salmon too.
- Corner bays of blue-green glass with thin horizontal fins, full height, under a roof slab that sticks out about 1.5 m with a yellow soffit.
- Ground storey set back behind square white columns about 5 m tall. The walls inside are dark red brick (from text: "full-depth brick veneer at the lower levels") with glass.

## Colors (approximate; sampled and by eye)

| Surface | Hex | Finish |
|---|---|---|
| Brick base | `#a3523a` | matte, light mortar |
| Stone bands, cream storeys | `#e8d9bf` | matte |
| Salmon-pink walls | `#cf9d88` | matte, fine joints |
| Roof metal | `#8f3b33` | satin, seams at about 0.45 m |
| Window frames, glazed strips | `#33463c` frames, `#4a6272` glass | |
| Downspouts, soffits | `#6e5142` | satin |
| Spire, clock face | `#f2f0ea` | |
| CV2 white panels | `#e9e3dc` | matte |
| CV2 stair core | `#e2a087` | matte |
| CV2 glass bays | `#5d8296` | reflective |
| CV2 soffit | `#e0a52e` | |

## Surroundings

- **Courtyard** between A, C and B's tower: a chequer of eight raised lawn squares with low concrete curbs, separated by bands of buff and grey concrete pavers with pink accent strips. Rows of fan palms. A path of irregular grey flagstones along C. Black lamp posts with bell shades. Tall blue wayfinding blades at the entrances.
- A concrete-walled ramp down to the garage with a black picket fence sits in the lawn west of the courtyard. Two levels of parking are under the group (from text).
- C and 2 front the south side of Paseo de San Carlos; B's north end reaches it. A's south bar faces San Salvador Street. B's long bar faces 10th Street.
- Joe West Hall, a 12-storey red-brown tower, stands south of 2 and west of A (OSM parts 36-38 m).
- Between 2 and C: a paved court with concrete seat blocks, benches and round concrete bins.

## Unknown or contradictory

- B's east face on 10th Street, A's east and north faces, and C's north face on the paseo were not seen. Repeat the seen faces.
- What is in the gap between B's wings on the 10th Street side is not seen. The first-floor plan draws a long lane there, probably the garage ramp.
- OSM tags B as 15 levels on one outline. Only the tower block is 15; the wings are 9 and the ends 7 (floor plans). OSM has no height for A, C or 2 as wholes. OSM part heights for B agree with lidar within 1 m, except the cores (OSM 51-56 m, lidar 56 m).
- The spire height is a guess.
- Opening year of A, B and C: 2005 is from a search result that was not opened. The designer's page only says it was "the school's first residence hall built since 1968".

## Sources

Seen in pictures (in `refs/`):
- `campus-village/SanJoseStateUniversity_01-bcfca2.jpg` (aerial of the group from the south-west), `_02-4c850d.jpg` (tower from the west), `_03-dc90ad.jpg` (C's base and palms)
- `campus-village-b/Sjsu_campus_village-632779.jpg`, `SJSU-08-f11739.jpg`, and the floor plans `cvb1stfl` to `cvb14th_15thfl`
- `campus-village-a/CVA-010-717fa3.jpg`, `1280px-Campus_Village_Building_A-_SJSU-_SW_corner_2024-02-28-bd3d85.jpg`
- `campus-village-c/1280px-Residence_Hall_-2529554643-d8223a.jpg`, `1280px-Sjsu_freshmen_dorm-f2902c.jpg`
- `campus-village-2/San-Jose-State-University-Campus-Village-Phase-2Featured-Ima-58cb95.webp`, `san-jose1-f52ad7.jpg`, `CV-2-400-ustrqw-37646e.jpg` (rendering)
- Several other files in `campus-village/` and `campus-village-2/` are other projects or trade-site graphics. Ignore them.

From text:
- nilesbolton.com/san-jose-state-university: three mixed-use buildings, 2,279 student beds and 196 faculty and staff beds, 960,662 sq ft, two-level parking deck under the buildings for 689 cars, 3,500 sq ft of retail, "cast stone trims, sloped seamed metal roofing, vertical curtain walls".
- sjsu.edu/housing/housing-options/our-buildings/building-b-apartments.php: "centerpiece of the Campus Village and features a 15 story tower"; Village Market and Resident Activity Center on the first floor.
- sundt.com/projects/san-jose-state-university-campus-village-phase-2: 10 storeys, 850 beds, completed 2016, "at the corner of 9th Street and Paseo de San Carlos".
- Footprints and levels: OpenStreetMap, `data/raw/buildings.json`. Heights and roof shapes: `data/derived/dsm_height.npy` (USGS lidar, 2020), read along cuts through each roof.
