# Building facts, east half

Facts for 30 map ids, as `FacadeSpec` files in `data/building-specs/`. 28 have a spec, 2 must not get one (see "The unnamed ids").
Checked December 2026. Nothing here has been torn down since the map was drawn.

## How to read the specs

- **Which way a wall faces.** The campus grid is turned, so walls face 329 (toward San Fernando Street), 59 (toward 10th Street), 149 (toward San Salvador Street) and 239 (toward 4th Street). Below, "the 329 side" means the wall that faces 329 degrees. Washburn Hall is off the grid: 13, 103, 193, 283.
- **7th Street.** Inside the campus it is a walk, El Paseo de Cesar E. Chavez. It only becomes a road south of the Recreation Center. 9th Street is a walk too (9th Street Mall).
- **`along`** is measured over the whole outline of the building, left to right from outside, as the facade kit reads it. The door table below gives the same doors as world points.
- **Colors.** Wall colors are a little darker than sunlit samples from the photos, because the kit adds its own light. Roof colors come from the 2022 USGS aerial, corrected for haze.
- **Heights** come from the lidar. `storeys` is left out where the tallest part is not typical for the building.
- **Confidence.** `photo`: at least one wall was seen in a photo (for the Health Building only the entrance). `text`: described in a source. `guess`: only outline, height and roof are real.
- **In the game** the specs arrive through `npm run data`, which copies them into the manifest.
- **To change a spec,** edit `.tmp/specs-east/make_specs.py` and run it, then `check.py` in the same folder. If that scratch folder is gone, edit the JSON directly.

## Buildings on the main walks

### Charles W. Davidson College of Engineering, `r22601`
1962, south part 1988. Stays for now: the 2025 master plan replaces it in its last phase.
- **Recognize it by:** the round drum with the glass lobby opposite the Student Union, the big round white supports beside it, and on San Fernando Street the brick stair tower with the building name between long window bands.
- **The generator gets wrong:** it draws one building in one color. Really it is two: the 1962 wings with maroon and taupe panels, and the white 1988 wing with a blue-green glass grid. It misses the drum's square windows, the round supports, the brick tower and the set-back ground floor.
- **Unknown:** the whole 7th Street side (131 m, two doors known only from a map), and the inner yard.

### Boccardo Business Center, `w25774691`
1971. Stays; to be renovated.
- **Recognize it by:** three floors of closely spaced cream concrete fins under a plain cream band, over a set-back teal glass ground floor and a brick-paved court.
- **The generator gets wrong:** the fins become ordinary narrow windows. Both walls that face 239 get the same look, but the one toward the 9th Street plaza is red-brown brick with one tall glass bay. On 10th Street the lawn is 2.5 m higher, so the ground floor there should be mostly buried.
- **Unknown:** most of the 149 side, and the open bridge to the Business Tower up close.

### Business Tower, `w25774833`
1971. Stays.
- **Recognize it by:** the slim cream tower, tallest of the teaching buildings, with dark window strips in pairs between fins that run unbroken from deck to roof.
- **The generator gets wrong:** it spaces the windows evenly instead of in pairs, cuts the strips at every floor, and shows 9 rows instead of 10 (it counts the lift block as the reference). The map outline is the walkway deck 4.3 m up; the shaft is 2 m narrower on every side.
- **Unknown:** the main stair and the 149 side at eye level.

### Sweeney Hall, `r22496`
1963. Stays; to be renovated in the plan's last phase.
- **Recognize it by:** long open galleries with sage-green railings and white louver screens on the 239 side, off-white walls and thin sage-green slab edges.
- **The generator gets wrong:** it can not make galleries, so the best side becomes plain window bands. It also misses the set-back ground floor on posts and the 1 m slab edges.
- **Unknown:** the side toward the South Garage, the inner court and the small building in it.

### Spartan Recreation and Aquatic Center, `w1078136775`
2019, by Gensler. Stays.
- **Recognize it by:** the folded white portal leaning out over the entrance at the 7th Street corner, a pale stone base, and grey metal with dark fins scattered at random.
- **The generator gets wrong:** the portal, the stone base (it makes everything metal), the scattered fins, the bronze corner window and the diagonal cut of the glass on the pool side.
- **Unknown:** little. This is the best-documented building of the set; `refs/rec-center/` has the architect's pictures.

### Student Wellness Center, `w411545037`
2015, by Ratcliff. Stays.
- **Recognize it by:** the crimson portal three floors high on the walk, the glass box in a crimson frame at the south-east corner, and cream walls with narrow dark slots at the north end.
- **The generator gets wrong:** the front has five different parts next to each other; it draws one glass wall. The crimson frames, the roof terrace and the two-tone grey towers are missing.
- **Unknown:** the back (239) and the north end (329).

### Joe West Hall, `w25774755`
1967-68, by Allan Walter. Stays for now. The master plan renovates it first; the Campus Village 3 project would replace it later, no date.
- **Recognize it by:** two pale, pinkish towers of twelve floors with stepped corners and boxed window pairs, joined at the top by a thick roof slab with big rectangular openings.
- **The generator gets wrong:** it fills the deep recess between the towers and draws flat windows. The map calls the wall red brick; it is pale concrete.
- **Unknown:** the north end, and the ground floor all around.

### Art Building, `w25774609`
1959, by Stone, Mulloy, Marraccini and Patterson. Stays; to be renovated.
- **Recognize it by:** a terracotta-red U around a court open to the Student Union, grey metal louvers over the court windows, and blank blue-grey metal wing ends.
- **The generator gets wrong:** the wing ends come out terracotta with windows, and the louvers are missing.
- **Unknown:** the outer 239 side, and the side toward the Event Center.

## Other named buildings

### Industrial Studies Building, `w25774737`
1960. **Planned to be torn down in the first phase of the 2025 master plan** (a new engineering building goes here). No date found; still standing.
- **Recognize it by:** the low, wide two-floor beige block behind plane trees on San Fernando Street, with even rows of wide four-pane windows and a red-brown base.
- **The generator gets wrong:** the red-brown base, the cut-back corner with the tall louver strip, and the lower middle wing.
- **Unknown:** the sides toward Engineering and the Student Union at eye level.

### Student Health Center, `w25774724`
1959. **Renamed Health Building.** The clinic moved to the Student Wellness Center in 2015.
- **Recognize it by:** the smooth red-brown wall on the 9th Street plaza with white-framed sliding doors under a flat cream canopy.
- **The generator gets wrong:** probably everything above the ground floor. The spec gives no windows, so the kit invents them.
- **Unknown:** all upper floors and three of the four sides.

### Music Building, `w25774728`
1953, by Stanton Willard. Stays for now: the plan replaces it in its last phase.
- **Recognize it by:** the tall portico with three maroon panels behind white lattice, brick steps with a ramp in the middle, and low cream wings left and right.
- **The generator gets wrong:** the portico. It should be 8.3 m high, 3.4 m higher than the wings; the kit makes a plain arcade. The square lattice vents on the hall are missing too.
- **Unknown:** the long back wing (59 side).

### Dining Commons, `w25774754`
1967. **Planned to be torn down in the second phase of the master plan,** no date.
- **Recognize it by:** a big flat square block with a thick tan roof edge over dark, set-back walls.
- **The generator gets wrong:** the walls end up flush with the roof edge, so the deep shadow is lost.
- **Unknown:** nearly all walls. Only the roof edge and the dining room inside were seen.

### Washburn Hall, `r10631685`
1960. **Planned to be torn down in the first phase of the master plan** (Campus Village 3 goes here). The project page says not yet scheduled.
- **Recognize it by:** orange-red brick wings of three floors with a thin cream roof slab, set at an angle to everything around them.
- **The generator gets wrong:** the thin roof slab that sticks out 0.6 m, and the cream panels between stacked windows at the wing ends.
- **Unknown:** the residents' front door at the middle block. The one door in the spec is a stair door.

### Associated Students House, `w372288906`
The Scheller House of 1904. **Moved here on 12 January 2019,** from its old place in front of Duncan Hall.
- **Recognize it by:** the only wooden house on this side of campus: beige siding, cream porch posts, half-round bay upstairs, hipped roof with dormers.
- **The generator gets wrong:** porch depth, dormers, the half-round bay and the long white ramp. The map calls it a concrete building with a gravel roof.
- **Unknown:** the back since the move. The university's 2024 map draws the house turned by 180 degrees; photos after the move show the front on the 149 side.

### South Parking Garage, `w25774762`
1962 or later. Stays; to be renovated.
- **Recognize it by:** cream parapets with red-brown pipe rails and stair towers that stand out from the long sides.
- **The generator gets wrong:** the two halves sit half a floor apart, which it draws level, and the rails are missing. It gives each block one driveway, so the exit on San Salvador Street is missing and there is one too many on the west side.
- **Unknown:** the side toward Duncan Hall.

### North Parking Garage, `r13509190`
1970. Stays; to be renovated. Street work in front of it in 2026.
- **Recognize it by:** dark brown upright fins, pale mint blocks along the parapets, a blue strip along the top, and the round bay on 9th Street.
- **The generator gets wrong:** fins, blocks, blue strip, and the bay, which holds a spiral car ramp with the Student Services Center at its foot. The exit on Elizabeth Street and the Student Services Center's door are missing; it adds driveways of its own on 9th Street.
- **Unknown:** the bay at eye level and the 10th Street side.

### San Jose Cogeneration, `w25774697`
**On campus it is called the Central Plant.** Hall 1972, power plant 1984. Stays for now: the plan replaces it in its last phase.
- **Recognize it by:** red-brown brick between deep light concrete supports, with cooling towers looking over the wall on the 10th Street side.
- **The generator gets wrong:** 13 to 24 m of the outline on the 10th Street side is an open yard with tanks and cooling towers. It is drawn as a closed 10 m hall.
- **Unknown:** the 9th Street side and the side toward Boccardo.

### Corporation Yard A, `w25790948`, and B, `w25790942`
1980. **Planned to be torn down in the second phase of the master plan.** The yard fence got printed artwork in 2026.
- **Recognize them by:** A is the small dark grey block building on San Fernando Street with blue double doors in a recess. B is the long plain workshop behind the parking lot.
- **The generator gets wrong:** both walls are rough concrete block, not smooth concrete; the map calls B red brick. B needs large workshop doors on the yard side.
- **Unknown:** the yard side of both and B on 10th Street.

### Service Building, `w411543435`
- **Recognize it by:** nothing. A one-floor flat-roofed building under big trees, north of the Business Tower.
- **The generator gets wrong:** not known. Style, walls and windows are the kit's own choice.
- **Unknown:** everything but outline, height (4.3 m) and roof. **No usable reference found.**

## The unnamed ids

| Id | What it is | Recognize it by | The generator gets wrong | Unknown |
|---|---|---|---|---|
| `w359599136` | University Police Department | grey metal, blue-black window strips, leaning glass bay over the door, red-brown metal roof | roof slopes over the full width; really only the street half slopes, the rest is flat at 12.3 m and both ends are flat blocks at 16 m | little |
| `w25790802` | annex behind the Music Building | two plain floors | all walls are invented | everything but outline, height and roof. **No usable reference found** |
| `w372243565` | low front building of the Central Plant on the paseo | closed brick panels under a thick concrete band | it puts a door on the 329 side | the 329 side |
| `w1078136777` | service building at the south end of the lap pool | slanted gold, grey and blue stripes on a white wall | the stripes | the lane side |
| `w1078136776` | service building at the north end of the lap pool | white roof | walls are assumed to match the south one | walls. **No usable reference found** |
| `w1020998411` | covered bridge from the Dining Commons to Joe West Hall | 13 by 7 m, 7.4 m high | it is drawn closed down to the ground | whether one can walk under it |
| `w411544401` | hut in the Corporation Yard, 9 by 6 m | nothing | not known | walls. **No usable reference found** |
| `w791962166` | lean-to along the yard wall at 10th and San Fernando, 23 by 2.7 m, 2.6 m high | nothing | probably open toward the yard | walls. **No usable reference found** |
| `w973338163` | **no spec:** roof outline of the Event Center | | nothing skips it yet, so it would be drawn a second time inside the Event Center model | |
| `w1460567278` | **no spec:** free-standing screen tower of the Student Union | | the map gives it 3 m; the lidar says 18.9 m | |

## Where the map data is wrong

| Id | Map data | Really |
|---|---|---|
| `w25774755` Joe West | red brick | pale, pinkish concrete |
| `w25790942` Corporation Yard B | red brick | grey-tan concrete block |
| `w25774609` Art | concrete | terracotta stucco |
| `w1078136775` Recreation Center, `w411545037` Wellness Center | glass walls | mostly metal, stone and cream panels; glass in parts |
| `w372288906` AS House | teaching building, concrete, gravel roof | wooden house with a shingle roof |
| `w359599136` Police | tile, one sloped roof 12.5 to 16.5 m | metal, street half only, 14.3 to 12.3 m; end blocks 16 m |
| `w25774833` Business Tower | outline is the shaft, 9 levels | outline is the deck at 4.3 m; shaft 2 m narrower per side, 10 levels |
| `w25774754` Dining Commons | 1 level | 2 levels, 8.9 m |
| `w25774697` Central Plant | solid | open yard on the 10th Street side |
| `r13509190` North Garage | not on campus (`campus: false`), because it is across San Fernando Street | a university garage with the Student Services Center in it |
| `w973338163` | separate building (the manifest already notes `inside:w25774723`) | roof outline of the Event Center |
| `w1460567278` | 3 m high | tower, 18.9 m |

The specs fix material, color and levels. Roof shape, yards, outlines and the two extra ids need the manifest overrides.

## Doors

`along` is what the kit reads; x and z are where the door was measured. Doors marked "2017 map" are step-free doors on the campus map of that year: the side is right, the exact spot is good to a few meters, the look is not known. The facade kit makes 31 of these 34; the three it leaves out are at the two garages.

| Building | Kind | Wall faces | `along` | Width m | (x, z) | Known from |
|---|---|---|---|---|---|---|
| `r22601` Charles W. Davidson College of Engineering | lobby | 329 | 0.146 | 5 | (137.3, -270.7) | photo |
| `r22601` Charles W. Davidson College of Engineering | lobby | 147 | 0.744 | 3.4 | (190.4, -164.3) | photo, and the recess in the map outline |
| `r22601` Charles W. Davidson College of Engineering | double | 239 | 0.125 | 2 | (65.0, -213.0) | 2017 map |
| `r22601` Charles W. Davidson College of Engineering | double | 239 | 0.825 | 2 | (107.3, -137.7) | 2017 map |
| `w411545037` Student Wellness Center | lobby | 58 | 0.601 | 5 | (180.8, 38.1) | photo |
| `w411545037` Student Wellness Center | double | 58 | 0.153 | 2 | (192.6, 63.3) | photo |
| `r22496` Sweeney Hall | double | 239 | 0.055 | 2 | (163.9, 137.7) | photo |
| `r22496` Sweeney Hall | double | 59 | 0.834 | 2 | (212.7, 116.3) | 2017 map |
| `w25774728` Music Building | arcade | 239 | 0.497 | 10.5 | (187.3, -24.1) | photo |
| `w25774762` South Parking Garage | garage | 329 | 0.050 | 6 | (243.0, 170.0) | photo |
| `w25774762` South Parking Garage | garage | 149 | 0.691 | 6 | (258.5, 262.0) | garage map |
| `w25774762` South Parking Garage | garage | 239 | 0.767 | 6 | (171.2, 293.7) | garage map |
| `r13509190` North Parking Garage | garage | 149 | 0.130 | 6 | (228.5, -373.8) | photo and garage map |
| `r13509190` North Parking Garage | garage | 329 | 0.715 | 6 | (170.0, -498.5) | garage map |
| `r13509190` North Parking Garage | lobby | 262 | 0.575 | 4 | (183.0, -432.3) | campus map |
| `w25774737` Industrial Studies Building | double | 329 | 0.030 | 2 | (224.3, -308.4) | photo and 2017 map |
| `w25774737` Industrial Studies Building | double | 59 | 0.039 | 2 | (271.0, -227.0) | 2017 map |
| `w1078136775` Spartan Recreation and Aquatic Center | lobby | 242 | 0.112 | 8 | (250.7, 83.6) | photo |
| `w1078136775` Spartan Recreation and Aquatic Center | single | 240 | 0.945 | 1 | (279.5, 152.4) | photo |
| `w25774609` Art Building | double | 329 | 0.265 | 2 | (323.5, -99.3) | photo |
| `w25774609` Art Building | double | 59 | 0.288 | 2 | (345.8, -102.7) | 2017 map |
| `w25774724` Student Health Center | lobby | 59 | 0.428 | 3 | (373.4, -55.5) | photo and 2017 map |
| `w25774833` Business Tower | lobby | 329 | 0.570 | 4 | (380.2, -210.4) | photo and floor plan |
| `w25774691` Boccardo Business Center | lobby | 239 | 0.743 | 4 | (379.6, -131.2) | photo |
| `w25774691` Boccardo Business Center | double | 329 | 0.393 | 2 | (404.5, -159.5) | 2017 map and photo |
| `w25774754` Dining Commons | double | 239 | 0.473 | 2.4 | (400.5, 139.4) | text and 2017 map (lift) |
| `w25774755` Joe West Hall | double | 59 | 0.337 | 2 | (472.5, 109.7) | photo; residents only on the 2017 map |
| `r10631685` Washburn Hall | single | 193 | 0.021 | 1 | (299.3, 169.9) | photo |
| `w372288906` Associated Students House | single | 149 | 0.792 | 1.1 | (374.2, -237.7) | photo |
| `w25790948` Corporation Yard A | double | 329 | 0.711 | 2 | (251.1, -340.4) | photo |
| `w1078136777` Pool building, south | single | 329 | 0.199 | 1 | (398.0, 77.1) | photo |
| `w25790802` Music annex | double | 329 | 0.345 | 2 | (232.0, -89.5) | 2017 map |
| `w359599136` Police | lobby | 59 | 0.623 | 3 | (278.4, 189.5) | photo and 2017 map |
| `w359599136` Police | garage | 59 | 0.460 | 6 | (283.5, 202.0) | photo |

## Photos that would help most

Meters from Tower Hall, x east and z south, as in the game. Wall to wall, in daylight, from as far back as possible.

| Rank | Building | Stand here | Look at |
|---|---|---|---|
| 1 | Health Building | 9th Street plaza (395, -60) | the whole front with the upper floors, then both ends |
| 2 | Sweeney Hall | the walk between it and the South Garage (200, 185) | the 149 side, and the court through an open door |
| 3 | Dining Commons | 8th Street (380, 150) | the whole 239 side with the public entrance |
| 4 | Engineering | 7th Street walk (72, -185) | the whole 239 side, both doors |
| 5 | Student Wellness Center | behind it (135, 45), and north of it (150, 10) | the back and the north end |
| 6 | Music annex | the walk by the Student Union (228, -102) | the north end, then down both long sides |
| 7 | Central Plant | 9th Street plaza (398, -75) | the 239 side, then the lane toward Boccardo |
| 8 | Joe West Hall | the paseo (440, 72) | the north end, straight on, and the ground floor |
| 9 | Art Building | lane behind it, toward the Event Center | the 149 and 239 sides |
| 10 | North Garage | 9th Street, in front of the Student Services Center; then 10th Street | the round bay at eye level, and the 59 side |
| 11 | Washburn Hall | 8th Street side, at the middle block | the residents' front door |
| 12 | Business Tower and Boccardo | foot of the broad stair, then the lane south of Boccardo | the entrance; the 149 side of both |
| 13 | Corporation Yard B | 10th Street (352, -330) | the street side, and the corner toward San Fernando Street |
| 14 | South Garage | next to Duncan Hall | the 239 side with the exit |
| 15 | Service Building | north of the Business Tower | all sides |

## Worth a hand-made model

1. **Engineering.** The largest building here, on two main walks, and the drum is the landmark opposite the Student Union.
2. **Business Tower with Boccardo.** One group with a shared court and a bridge. The tower shows from most of the campus.
3. **Recreation Center.** The leaning portal and scattered fins are what people know, and the kit can not do either.
4. **Joe West Hall.** Its outline against the sky, two towers under one slab, is visible from far away.
5. **Student Wellness Center.** Five different fronts in a row on the main walk.

Next in line: the Music Building's portico and the AS House. Both are small.

## Sources

Photo and page links for each building are in the `sources` list of its spec. The ones used throughout:

- Heights: USGS lidar, project CA_SantaClaraCounty_2020_A20 (public domain).
- Roof colors: [USGS NAIP aerial](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer), 19 May 2022 (public domain).
- Doors and names: campus map of 2017 in the [Facility Development Plan](https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf), page 88; [garage map](https://www.sjsu.edu/parking/maps/garages.php).
- Years and what is planned: [Draft environmental report](https://www.sjsu.edu/campusmasterplan/docs/SJSU%20CMP%20Draft%20EIR.pdf), pages 117 to 121 and 205 to 206; [master plan phases](https://8b620133-1c9c-46f1-a3d7-5013525acf8d.usrfiles.com/ugd/8b6201_a282a82a4c394faaa0b161d5442ed834.pdf); [construction work, November 2026](https://www.sjsu.edu/fdo/our-projects/construction-work.php); [Campus Village 3](https://sjsu.edu/fdo/our-projects/CV3/cv3-overview.php) and its [timeline](https://sjsu.edu/fdo/our-projects/CV3/cv3-timeline.php).
- History: [Preservation Action Council, campus modernism](https://www.preservation.org/e8-2025/sjsu-campus-modernism); [Metro Silicon Valley](https://www.metrosiliconvalley.com/silicon-alleys-san-jose-state-architecture/); [the AS House move](https://blogs.sjsu.edu/wsq/2019/05/06/one-washington-square-moving-the-a-s-house-and-making-history/).

Pictures are look-only, in `refs/campus/<id>/`, each folder with a `SOURCES.txt`.
