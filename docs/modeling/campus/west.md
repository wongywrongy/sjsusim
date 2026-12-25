# Building facts, west half

Facts for 23 map ids, as `FacadeSpec` files in `data/building-specs/`. 22 have a spec; one must not get one (`r5325236`, a duplicate).
Checked December 2026. **Nothing here has been torn down since the map was drawn.** Several buildings are planned to go; that is marked below.

## How to read the specs

- **Which way a wall faces.** The campus grid is turned, so walls face 329 (toward San Fernando Street), 59 (toward 10th Street), 149 (toward San Salvador Street) and 239 (toward 4th Street). "The 329 side" means the wall that faces 329 degrees.
- **`along`** runs 0 to 1 over the whole outline of the building, left to right from outside. This is the rule the facade kit uses (`locateEntrance` in `src/facade/core/plan.ts`). The door table below gives the same doors as world points.
- **"Not seen"** in a side's note means no photo shows it. The spec then gives no windows for that side and the kit uses its default.
- **Colors** are judged from daylight photos and not darkened. The east specs are a little darker on purpose. If the west looks too bright next to them, darken these too.
- **Roof colors** come from the 2022 aerial, heights from the 2020 lidar.
- **Confidence.** `photo`: at least one wall was seen in a photo. `text`: described in a source. `guess`: only outline, height and roof are real.
- **Checks.** `python .tmp/specs-west/check_specs.py` tests every file. `npx tsx .tmp/specs-west/kit.ts` runs the specs through the real kit and compares the doors.

## Buildings on the main walks

### Duncan Hall, `w25774763`
1967. Stays; to be renovated in the plan's phase 3.
- **Recognize it by:** the white concrete grid of deep fins and slabs on two long parallel blocks, standing on an open arcade, with blank ends that carry one stack of dark windows.
- **The generator gets wrong:** the depth. The glass sits 1 m behind the fins and the ground floor is open; the kit draws flat windows and a closed ground floor. Every bay has 4 cells of uneven width (1.4, 2.1, 2.1, 1.4 m).
- **Unknown:** the 59 side, toward the South Garage. The environmental report says ten bays; the photos show eleven full and two half bays.

### MacQuarrie Hall, `w25774678`
1965. Stays; to be renovated.
- **Recognize it by:** eight salmon-tan supports the full height of the long side, with green metal mesh screens hung across every floor and blue-grey glass between them.
- **The generator gets wrong:** the green screens and the two-color wall. The open passage on red-orange posts at ground level becomes a closed wall.
- **Unknown:** the 59 and 149 sides.

### Dwight Bentel Hall, `w25774647`
1911, enlarged 1920. Stays.
- **Recognize it by:** red clay tile roofs over ivy-covered grey-tan stucco, a brick base with colored diamonds, and round brick arches with green tile on both long sides. The formal front is the 329 side.
- **The generator gets wrong:** the arches, the patterned brick, the taller stage block with its curved top edge, and the gap between the two halves on the lawn side.
- **Unknown:** the 59 end, and the wall inside the gap.

### Central Classroom Building, `w25774674`
1924. Stays.
- **Recognize it by:** the square white bell tower with twin arches and a slim chimney beside it, and three tall round-headed windows with red brick and patterned tile.
- **The generator gets wrong:** the tower. The map has one low hipped roof for the whole building, so tower, chimney and the hall's gable are missing, and all windows are square-headed.
- **Unknown:** the 149 end and the low south part.

### Washington Square Hall, `w25774768`
1932, **formerly the Natural Science Building.** Stays; the plan lists work on its facade.
- **Recognize it by:** the entrance bay on 4th Street with nine steps, a round arch in colored tile, a carved balustrade and a gable of teal and gold tile; big blue letters on the blank wall beside it.
- **The generator gets wrong:** the entrance bay becomes a plain door. The roof is a ring of tile around a flat middle; the kit makes one solid hip.
- **Unknown:** the courtyard side (329) and the right half of the 149 side.

### Dudley Moorhead Hall and Instructional Resources Center, `w25774770`
1957, and 1957 or 1962 (sources differ). **Both planned to be torn down in phase 3.**
- **Recognize it by:** three floors of dark window bands under cream hoods and louvers, and ochre stair blocks at the ends with one tall strip of glass.
- **The generator gets wrong:** it is two buildings in one outline. The south-east wing is cream and brown, not ochre, and its slabs stand out 1.5 m.
- **Unknown:** the 57 m wall on San Fernando Street and the 149 side.

### Hugh Gillis Hall, `w25774784`
1954. **Planned to be torn down in phase 3.**
- **Recognize it by:** one long window band across a white upper floor, with dark red-brown blocks at both ends and a red-brown strip over the door. The windowless stage house, 19 m high, rises behind.
- **The generator gets wrong:** the red-brown blocks come out white, and the auditorium walls get windows.
- **Unknown:** three of four sides. Only San Fernando Street was seen.

### Interdisciplinary Science Building, `w1078071070`
Finished 2023. Stays.
- **Recognize it by:** eight floors with rounded corners and a front that bends like a shallow wave, thin white fins over blue-green glass, and an open stair behind it that glows yellow at night.
- **The generator gets wrong:** the wave (the outline has it, but fins and stair are lost), the irregular stripes that shift on every floor, and the cut-back ground floor. The map height is too low, see below.
- **Unknown:** the 149 end, 9 m from Duncan Hall.

### Science Building, `w467837309`
1955, by Edwin Shomate. **Planned to be torn down in phase 2.**
- **Recognize it by:** the navy block without windows on 4th Street with steel letters, the raised porch on navy posts, and cream walls with a long thin hood over every row of windows.
- **The generator gets wrong:** the navy block and the rose-brown stair block become cream walls with windows. The porch is closed.
- **Unknown:** the courtyard walls and the 149 side.

### Yoshihiro Uchida Hall, `w649334874`
1932, renovated 2014. Stays.
- **Recognize it by:** a high hall with a curved roof between two lower ones, bright red upright ribs in the curved gable walls, sloping buttresses on 4th Street and round corner bays with cone roofs.
- **The generator gets wrong:** nearly everything. The map gives one gabled roof over the whole outline and no parts. The kit can not make curved roofs, buttresses or round bays.
- **Unknown:** the 149 side as it looks since 2014 (the photos are older), and the 59 end. A newer round-walled part with a roof terrace is missing from the map outline.

## Other buildings

### Spartan Complex, `r7974256`
Gym 1963, older east part 1950, glass wing added in the 2015 renovation. Stays.
- **Recognize it by:** the long two-floor glass wing on the paseo with a thick white roof edge, a glass corner and a terracotta wall with steel letters. On the lawn side, a small Spanish porch with two arches under red tile.
- **The generator gets wrong:** it draws one style for two different buildings. The old east part should be low pinkish stucco with tile roofs; it comes out like the gym.
- **Unknown:** the old part from the paseo and from the Wellness Center, and the 239 end.

### Administration Building, `w25774774`
1957. **Planned to be torn down in phase 2.** Its north wing is the Career Center on the 2024 map.
- **Recognize it by:** two floors of long windows in one deep projecting frame, dark teal panels below the glass, pinkish tan walls, and long louvers on the parking side.
- **The generator gets wrong:** the deep frame and the louvers.
- **Unknown:** the court and the end of the north wing.

### Faculty Offices, `w25774806`
1958, by Harold C. Guilkey. **Planned to be torn down in phase 3.**
- **Recognize it by:** a long low white block with window bands broken up by sage-green panels, a terracotta base and a terracotta stair tower at the east end.
- **The generator gets wrong:** the green panels, the terracotta base and the open corner porch.
- **Unknown:** the back (149) and the west end (239).

### University Technology Services, `w25775903`
1955, **formerly the Computer Center;** "Information Technology" on the 2024 map. **Planned to be torn down in phase 3.**
- **Recognize it by:** a plain off-white box without windows, with a deep blue barrel awning over white doors.
- **The generator gets wrong:** the awning, and the painted block on the lower half of the wall.
- **Unknown:** three of four sides. The spec assumes no windows anywhere; only the front is known to have none.

### Spartan Memorial, `w25780815`
1952, a chapel. **Now the Native American Indigenous Student Success Center.** Stays.
- **Recognize it by:** a small low hall with one dull red-brown gabled roof under tall trees, close to the lawn.
- **The generator gets wrong:** probably walls and windows; the style is a guess from its history. The map calls the roof red tile; from above it is dull brown.
- **Unknown:** every wall. Two rounds of searching found no usable photo. One exists at the [CSU archive](https://archives.calstate.edu/concern/archives/6q182s83q), which only opens for a person.

### SJSU West Garage, `w25774765`
- **Recognize it by:** 161 m of light concrete bands with wide dark openings on 4th Street, open white zigzag stairs at the corners and the garage name in big letters.
- **The generator gets wrong:** it uses its own bay of 8.4 m (really 6.4 m), adds its own stair towers and a second driveway, and leaves out the narrow slot above each opening.
- **Unknown:** most of the 59 side, in the narrow gap toward the ISB and Duncan Hall.

### Unnamed ids

| Id | What it is | Recognize it by | The generator gets wrong | Unknown |
|---|---|---|---|---|
| `w973338176` | the King Library's entrance roof on the campus plaza | brown-bronze metal edge with white library letters, glass pyramid on top | the folded edge and the pyramid. The King Library agent already has a model (`king_library_canopy.glb`), so use that | little |
| `w791962171` | small structure in the yard behind University Technology Services, 8 by 3 m | nothing | probably open or a fence, not a building | walls and use. **No usable reference found** |

## Neighbors

### Susan and Phil Hammer Theatre Center, `w26174501`
**Formerly the San Jose Repertory Theatre.**
- **Recognize it by:** leaning blocks of bright blue corrugated metal over a low concrete ground floor, with a yellow square, an orange-red arc and a tall green blade; a concrete grid with a pink ring on the parking-lot side.
- **The generator gets wrong:** all walls stand straight, the ground floor is blue instead of concrete, and the colored shapes are missing.
- **Unknown:** the flank toward the Alquist Building.

### City Hall Tower, `w356876850`
- **Recognize it by:** 18 floors of white bands and glass, a huge concave screen of fine louvers on the plaza side, beige concrete ends with one dark slot, and a free-standing white lift tower.
- **The generator gets wrong:** the concave screen, and the concrete ends (it makes everything white metal). This is the part one sees from campus.
- **Unknown:** the main doors.

### Janet Gray Hayes Rotunda, `w356876848`
- **Recognize it by:** a round drum with a dome, 34 m high: pale blue-green glass between white ribs on the north-east half (walls facing 350 to 105 degrees), silver-white panels and louvers on the rest.
- **The generator gets wrong:** the dome. The kit has none, so it becomes a flat-topped drum of 19.5 m.
- **Unknown:** the side toward the tower.

### City Council Wing, `w356876849`
- **Recognize it by:** the long concave wall of rough split stone around the plaza; on 4th Street two glazed floors behind white louvers over a set-back glass ground floor.
- **The generator gets wrong:** it uses stone on all sides. Only the plaza side is stone; 4th Street is glass and white metal.
- **Unknown:** the long 149 side, 5 m from a garage.

### San José City Hall, `r5325236`: no spec
The map has it twice: this relation repeats the tower, rotunda and council wing. See the next section.

## Where the map data is wrong

| Id | Map data | Really | Fix |
|---|---|---|---|
| `r5325236` | a building with 10 parts, up to 76 m | the same three City Hall buildings again | leave it out, or everything is drawn twice in the same place |
| `w973338176`, `w791962171` | separate campus buildings | a roof of the King Library; a yard structure | use the library's model; keep the second low |
| `w649334874` Uchida Hall | eaves 6 m, one gabled roof, no parts | curved hall 15 m, street wall 11 m, two lower curved wings 6 to 10 m, flat annex 9 m, link 4 m | parts, or a model |
| `w25774674` Central Classroom | eaves 6 m, one hipped roof, no parts | two-floor wing with eaves about 8 m and ridge 12.3 m, tower 16 m, chimney 18.5 m, south part 7 to 8 m | parts, or a model |
| `w1078071070` ISB | 34.4 m, from the number of levels | roof 40.2 m, screen on top about 45 m (lidar 2020) | height 40.2 |
| `w25774770` | one building | two: Dudley Moorhead Hall, and the Instructional Resources Center (south-east wing) | two colors, if parts can carry them |
| `w791962171` | 6.29 m (OSM) | about 4 m (lidar) | height 4 |
| `w25774774`, `w25774806`, `w25775903` | concrete | stucco | done in the specs |
| `r7974256` Spartan Complex | one historic building | modern gym with a glass front, and a low Spanish part | a style per part |
| `w25780815` Spartan Memorial | teaching building, bright red tile | chapel, dull red-brown roof | style and roof color are in the spec; the roof material still says red tile and needs an override |
| `w25774647` Bentel | outline | the outline follows the roof edge, so walls stand out by the depth of the eaves | small |

## Doors

`along` is what the kit reads; x and z are the same point on the wall. All were seen in a photo and placed on the outline by eye: most within about 2 m, the five marked * within about 4 m.

| Building | Kind | Wall faces | `along` | Width m | (x, z) |
|---|---|---|---|---|---|
| `w25774763` Duncan Hall | arcade | 329 | 0.58 | 14 | (70.0, 272.8) |
| `w25774678` MacQuarrie Hall | double | 239 | 0.46 | 1.9 | (112.5, 197.0) |
| `w25774647` Dwight Bentel Hall, main front | double | 329 | 0.197 | 2.6 | (72.7, 2.5) |
| `w25774647` Dwight Bentel Hall | single | 329 | 0.415 | 0.9 | (58.3, 11.6) |
| `w25774647` Dwight Bentel Hall, brick portal | single | 329 | 0.58 | 1.6 | (47.2, 18.2) |
| `w25774647` Dwight Bentel Hall, brick arch | double | 149 | 0.47 | 2.4 | (63.7, 38.0) |
| `w25774647` Dwight Bentel Hall | double | 149 | 0.02 | 1.5 | (30.8, 51.7) |
| `w25774647` Dwight Bentel Hall | single | 149 | 0.73 | 1.0 | (82.6, 30.0) |
| `w25774647` Dwight Bentel Hall | single | 149 | 0.875 | 1.0 | (92.4, 24.2) |
| `w25774674` Central Classroom, tower | double | 239 | 0.125 | 2.4 | (95.9, -57.5) |
| `w25774674` Central Classroom | double | 59 | 0.807 | 1.8 | (118.1, -63.8) |
| `w25774674` Central Classroom | single | 329 | 0.19 | 1.2 | (104.1, -75.2) |
| `w25774768` Washington Square Hall | double | 239 | 0.779 | 2.6 | (-98.3, 132.7) |
| `w25774770` Dudley Moorhead Hall | double | 239 | 0.129 | 2.9 | (-82.6, -126.4) |
| `w25774770` Instructional Resources Center | double | 59 | 0.154 | 1.8 | (-8.7, -119.0) |
| `w25774770` Instructional Resources Center | double | 59 | 0.263 | 1.9 | (-15.6, -122.7) |
| `w25774784` Hugh Gillis Hall | double | 329 | 0.46 | 1.8 | (-129.1, -111.0) |
| `w1078071070` ISB | lobby | 59 | 0.841 | 3.0 | (38.4, 220.4) |
| `w467837309` Science Building, porch | arcade | 239 | 0.12 | 8 | (-154.3, 41.0) |
| `w467837309` Science Building | double | 59 | 0.232 | 3.5 | (-72.9, 59.0) |
| `w649334874` Uchida Hall, porch | double | 239 | 0.77 | 2 | (-61.8, 201.5) |
| `w649334874` Uchida Hall, glass lobby | lobby | 329 | 0.541 | 8 | (-52.2, 146.5) |
| `w649334874` Uchida Hall | double | 329 | 0.92 | 1.8 | (-74.7, 167.6) |
| `w649334874` Uchida Hall, link | double | 149 | 0.552 | 2 | (-19.2, 187.1) |
| `r7974256` Spartan Complex, main | lobby | 149 | 0.472 | 3.8 | (92.2, 137.5) |
| `r7974256` Spartan Complex, old porch | arcade | 329 | 0.081 | 5 | (130.1, 51.4) |
| `w25774774` Administration, main | double | 59 | 0.481 | 3.5 | (44.2, -176.6) |
| `w25774774` Administration | double | 239 | 0.866 | 2.5 | (14.3, -135.5) |
| `w25774806` Faculty Offices | double | 329 | 0.085 | 2.4 | (78.8, 49.7) |
| `w25775903` University Technology Services | double | 59 | 0.236 | 3.8 | (8.6, -81.9) |
| `w25774765` West Garage, cars in | garage | 239 | 0.515 | 7 | (5.8, 328.7) |
| `w26174501` Hammer Theatre, main * | lobby | 239 | 0.688 | 5 | (-301.4, 191.4) |
| `w26174501` Hammer Theatre, 3rd Street steps | double | 149 | 0.89 | 2 | (-255.3, 170.8) |
| `w26174501` Hammer Theatre, loading door * | garage | 59 | 0.7 | 6 | (-265.0, 142.5) |
| `w356876848` Rotunda, plaza * | single | 236 | 0.61 | 1 | (-252.7, -258.8) |
| `w356876849` Council Wing, 4th Street * | single | 239 | 0.29 | 1 | (-324.5, -219.9) |
| `w356876849` Council Wing, 4th Street * | double | 239 | 0.53 | 1.8 | (-316.3, -206.1) |

Step-free doors marked only on the 2024 campus map, not seen in a photo and not in the specs (within about 10 m):

| Building | Wall faces | `along` | (x, z) |
|---|---|---|---|
| `w25774763` Duncan Hall | 149 | 0.44 | (110, 336) |
| `w25774678` MacQuarrie Hall | 239 | 0.31 | (108, 190) |
| `w25774678` MacQuarrie Hall | 59 | 0.70 | (134, 174) |
| `w25774674` Central Classroom | 239 | 0.23 | (104, -51) |
| `w25774674` Central Classroom | 149 | 0.69 | (147, 3) |
| `w25774768` Washington Square Hall, courtyard | 59 | 0.70 | (-93, 96) |
| `w25774784` Hugh Gillis Hall | 59 | 0.72 | (-93, -113) |
| `w25774784` Hugh Gillis Hall | 149 | 0.36 | (-111, -54) |
| `w467837309` Science Building | 239 | 0.33 | (-147, 58) |
| `w467837309` Science Building | 59 | 0.15 | (-73, 68) |
| `w25774774` Administration | 239 | 0.96 | (17, -131) |
| `r7974256` Spartan Complex | 149 | 0.13, 0.28, 0.67 | (39, 164), (61, 149), (118, 114) |
| `r7974256` Spartan Complex | 329 | 0.43 | (81, 86) |

## Which sides were seen

| Building | Seen | Not seen |
|---|---|---|
| Duncan Hall | 329, 149, 239 | 59 |
| MacQuarrie Hall | 239, 329 | 59, 149 |
| Dwight Bentel Hall | 329, 149, 239 | 59 |
| Central Classroom | 239, 329, 59 | 149 |
| Washington Square Hall | 239, 149 left half, 59 end | 329, rest of 149 |
| Dudley Moorhead Hall | 239, south-east wing end, court | San Fernando Street wall, 149 |
| Hugh Gillis Hall | 329 | 59, 149, 239 |
| ISB | 329, 59, 239 | 149 |
| Science Building | 239, 329, low part of 59 | courtyard, 149 |
| Uchida Hall | 239, 329, 149 (before 2014) | most of 59 |
| Spartan Complex | 149 left two thirds, old porch on 329 | rest of 329, old part on 149, 59, 239 |
| Administration | 59, 149, south-west end, part of 329 | court |
| Faculty Offices | 329, 59 | 149, 239 |
| University Technology Services | 59 | 329, 149, 239 |
| West Garage | 239, 329, 149, left end of 59 | rest of 59 |
| Spartan Memorial | none | all |
| Hammer Theatre | 239, 329, parts of 59 and 149 | left part of 149 |
| City Hall Tower | all four | doors |
| Rotunda | from east round by north and west to south | side toward the tower |
| Council Wing | 239, 329, corner of 59 and 149 | 149 |

## What the kit can not express

These came up again and again. The specs describe them in words, but the kit draws something else:

- a second wall color or material on one building, floor or side (it hurts Hugh Gillis, Science, Faculty Offices, Spartan Complex, the City Hall group and the Hammer Theatre)
- two different window patterns next to each other on one side
- curved roofs, domes, leaning walls, buttresses, round bays
- open ground floors and arcades along a whole side
- round-headed windows and arches

A wall color per side would help the most buildings for the least work.

## Photos that would help most

Meters from Tower Hall, x east and z south, as in the game. Wall to wall, in daylight, from as far back as possible.

| Rank | Building | Stand here | Look at |
|---|---|---|---|
| 1 | Spartan Memorial | (21, 92), then (-33, 82) and (-35, 137) | all four walls. There is no usable photo at all |
| 2 | Hugh Gillis Hall | the lawn (-93, -30), then between it and Dudley Moorhead (-72, -109) | the lawn side and the 59 side |
| 3 | Spartan Complex, old part | the paseo (156, 128) | the low walls and two tiled gable ends right of the gym |
| 4 | MacQuarrie Hall | (166, 168), then the gap by the South Garage (147, 224) | the 59 side, and the south end |
| 5 | Uchida Hall | the paseo (-8, 214) | the 149 side as it looks now |
| 6 | Faculty Offices | the lane behind it (70, 90) | the back, straight on |
| 7 | Dudley Moorhead Hall | across San Fernando Street (-80, -172) | the whole street wall, between the trees |
| 8 | Duncan Hall | (151, 267) | the two bar ends and the block between them |
| 9 | Dwight Bentel Hall | (120, -7) | the 59 end |
| 10 | Washington Square Hall and Science | the courtyard between them (-94, 88) | both courtyard walls |
| 11 | University Technology Services | the lawn (13, -43), then (-48, -55) | whether the 149 and 239 sides have windows |
| 12 | Administration | (3, -160) | the court between the wings |
| 13 | Central Classroom | by the Wellness Center (152, 24) | the 149 end and the low south part |
| 14 | West Garage and ISB | the gap by Duncan Hall (44, 303), then (55, 279) | the garage's 59 side; the ISB's 149 end |
| 15 | Council Wing | the lane by the garage (-255, -200) | the 149 side |

## Worth a hand-made model

1. **Yoshihiro Uchida Hall.** Curved roofs, red ribs, buttresses and round bays at the 4th Street gate. The kit and the map data both fail here.
2. **Dwight Bentel Hall.** Next to Tower Hall on the main lawn, and all its character is in arches, tile and patterned brick.
3. **Central Classroom Building.** The bell tower is seen from the lawn and the palm walk, and the map does not have it.
4. **Interdisciplinary Science Building.** As tall as the Business Tower, with a front that no window grid can copy.
5. **City Hall Tower with the Rotunda.** The view to the north. A simple far-away model with the dome, the concave screen and concrete ends is enough.

Next in line: the entrance bay of Washington Square Hall, the Hammer Theatre, and Duncan Hall if the kit does not learn deep fins.

## Sources

Photo and page links for each building are in the `sources` list of its spec. The ones used throughout:

- Heights: USGS lidar, project CA_SantaClaraCounty_2020_A20 (public domain).
- Roof colors: [USGS NAIP aerial](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer), 19 May 2022 (public domain).
- Years, architects and what is planned: [Draft environmental report](https://www.sjsu.edu/campusmasterplan/docs/SJSU%20CMP%20Draft%20EIR.pdf); [Campus Master Plan](https://www.sjsu.edu/campusmasterplan/docs/SJSU%20Final%20Campus%20Master%20Plan.pdf), approved May 2025; [Facility Development Plan 2017](https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf); [construction work](https://www.sjsu.edu/fdo/our-projects/construction-work.php).
- ISB: [environmental study](https://www.sjsu.edu/fdo/docs/ISB_MND_Draft.pdf). Uchida Hall and Spartan Complex: [Sundt](https://www.sundt.com/2015/california-university-construction-project-supports-olympic-dreams/).
- Names and step-free doors: [campus map 2024](https://www.sjsu.edu/map/).
- One photo per campus building: [university events calendar](https://events.sjsu.edu/api/2/places), place list with picture links.
- History: [Preservation Action Council, campus modernism](https://www.preservation.org/e8-2025/sjsu-campus-modernism); [chapel papers](https://oac.cdlib.org/findaid/ark:/13030/kt396nf22c/).

Pictures are look-only, in `refs/campus/<id>/`, each folder with a `SOURCES.txt`.
