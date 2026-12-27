# Interior references

Collected 2026-12-24 from public pages. Run `python tools/fetch_refs.py` to download the photos and floor plans into `refs/`. That folder is for reference and stays out of git and the game.

**How to use these:** look, understand the layout and materials, then model from scratch. Don't use any photo as a texture. Don't download or extract geometry from the 3D tours. Floor plans are for room layout and proportions; most have no scale, so fit them to the building footprint in `data/raw/buildings.json`.

**Link status:** [read] means the page was opened and the facts below come from it. [found] means it turned up in search or on a page that was read, but wasn't opened itself. Check those first.

## Coverage

Last checked 2026-12-25, for version 1.0, against `public/data/interiors/index.json`.

**You can walk into 17 buildings in the main game**, straight from the street and without a loading screen: five modeled ones (tier 1) and
twelve generated ones (tier 3). None is finished: all 17 count as approximate. Tier 2 has not been started.

| Status | Means |
|---|---|
| **done** | Every public room is built, matches its plan or photos, and you can walk in from outside. |
| **approximate** | Something is built and you can walk in, but part of it is missing or guessed. Every tier 3 interior ends here, because its rooms are invented. |
| **not started** | There is nothing to load: no file for it in `public/data/interiors/`. Notes or measurements may exist. |

- **Tier 1:** model the real interior.
- **Tier 2:** model the real lobby and shared spaces, plus one sample room.
- **Tier 3:** build from a kit of classrooms, hallways and stairwells. Label it as approximate in the manifest.

"Plan" and "Photos inside" say what we have saved in `refs/` to work from.

| Building | Tier | Status | Plan | Photos inside | Modeling note | Now |
|---|---|---|---|---|---|---|
| Student Union | 1 | approximate | all three levels | good, but none of the theater, bookstore or food court; the bowling center from a video | `interior-student-union.md` | All three levels: the atrium and its stairs, the corridors, the junction with the information center, the study space, the bookstore front, the dining hall, bowling and billiards, the coffee shop, one ballroom with its foyer and one meeting room. 8 of 19 doors open. The theater, the offices, the Welcome Center and the other ballrooms and meeting rooms are missing; their doors stay shut. The dining hall is laid out without a photo; bowling, snack room and billiards follow a video (room by room below) |
| King Library | 1 | approximate | none: nine floor maps must be saved by hand | atrium, 8th floor, a lift lobby, special collections | `interior-king-library.md` | Floors 1 to 8, with 8 open doors on the campus and the city side. The atrium and the escalators follow photos, the reading room and glass corner on floor 8 a tour video (room by room below); where most other rooms sit is a guess, listed floor by floor in `king_library_sources.json`. The lower level is missing |
| Tower Hall: Morris Dailey Auditorium | 1 | approximate | none | three, all toward the stage | `interior-morris-dailey.md` | The hall, stage, balcony, lobby and upper foyer. The main entrance is open, the other 15 doors are shut. No photo shows the lobby, the foyer, the rear wall or the balcony, so those are guesses. The rest of Tower Hall is closed |
| Event Center | 1 | approximate | published seating and floor plans, looked at online; not in `refs/` | arena and concourse | `interior-event-center.md` | The lobby, the concourse with its foyers and food stands, the seating bowl and the arena floor. All 13 doors are open. The 4,010 fixed seats follow the seating plan. Locker rooms, offices and backstage are missing |
| Spartan Recreation and Aquatic Center | 1 | approximate | none | good; where the rooms are is worked out from sight lines | `interior-rec-center.md` | The entrance lobby, climbing hall, fitness and machine floors, cardio deck and running track, gym, multi-activity court, studios, a multipurpose room and two terraces. 8 of 17 doors open. Where the inside walls and the upper floor's rooms run is a guess, listed in `rec_center_sources.json`. Changing rooms and offices are missing; the pools are outdoors |
| Campus Village B | 2 | not started | whole floors with a scale bar, and units | none | `interior-tier2.md` | |
| Campus Village A | 2 | not started | whole floors with a scale bar, and one unit | one room | `interior-tier2.md` | |
| Campus Village C, Campus Village 2 | 2 | not started | single rooms only | none | `interior-tier2.md` | |
| Joe West Hall, Washburn Hall | 2 | not started | single rooms only | none | `interior-tier2.md` | |
| Interdisciplinary Science Building | 2 | not started | none | drawings only, no photo | `interior-tier2.md` | |
| Hammer Theatre | 2 | not started | seating map, and room sizes as text | small pictures of each room | `interior-tier2.md` | |
| Clark Hall | 3 | approximate | none | two rooms (100H and 412), not used | none | Generated, rooms invented: one real door, then a lobby, a hallway and two classrooms on the ground floor. Everything else is shut |
| Dudley Moorhead, Hugh Gillis, MacQuarrie, Central Classroom, Dwight Bentel, Music, Washington Square, Art, Business Tower, Engineering, Spartan Complex | 3 | approximate | none | none | none | Generated, rooms invented, the same as in Clark Hall in four color schemes. Only the door, its floor height and the outline of the building are real |
| Sweeney Hall | 3 | not started | none | one room | none | No door where the generated rooms fit inside the outline |
| Duncan, Boccardo, Industrial Studies, Uchida, Science | 3 | not started | none | none | none | No door where the generated rooms fit inside the outline |
| Student Wellness Center | 3 | not started | none | none | none | Not tried |

The housing buildings and the Student Union also have 3D or video tours to look at in a browser. The links are below.
Spartan Village on the Paseo is off the map, so it has no tier. We have plans of three of its floors.

What to photograph, where to stand, and which pages to save by hand: `docs/CAPTURE_LIST.md`.

The real rooms of the tier 3 buildings need the Classroom Search Tool, by hand, and a visit. The generated ones come from
`blender/interiors/kit/simple.py` and the list in `blender/interiors/academic/build.py`; the index marks them `"approximate": true`.

**Keep this table up to date.** Change the status when a file lands in `public/data/interiors/` or a building's doors start to open
(`"opens": true` in `public/data/interiors/index.json`).

### Room by room: real, estimated or invented

**Real** means seen in footage or photos and sized from them. **Estimated** means it exists, but its size or place is worked out. **Invented** means nothing shows it.
Rooms are added here as they are checked against the owner's reference videos (looked at only, never in the project).

| Building, floor | Room | State | From | Not known |
|---|---|---|---|---|
| King Library, 8 | Reading room | real | video 2024, photos; column places agree within a few pixels of the video | east end, doors, north windows; beam thickness; the last rows of desks stand under our low ceiling |
| King Library, 8 | Glass corner, west end | real layout, estimated sizes | video 2024 | place of the square column, about 1 m; which side the camera stood, about 2 m |
| King Library, 8 | Shelves beside the reading room | real look, estimated plan | video 2024 | how many rows, how high |
| King Library, 8 | Glass study rooms | real look, invented place | video 2024 | where on the floor they are |
| King Library, 8 | Stairs, lifts, toilets, east half, south side | invented | repeats floor 6 | everything |
| Student Union, lower | Bowling: 14 lanes, waiting seats, shoe desk, walls | real layout, estimated sizes | video 2025, floor plan for the outline and columns | west wall; exact places on the south wall; height of the low ceiling, about 0.2 m |
| Student Union, lower | Snack room | real look, estimated sizes | video 2025 | size of the kitchen; what stands behind the counter; two coolers stand in for a vending machine |
| Student Union, lower | Billiards: 8 tables, shelves, window to the coffee shop | real layout, estimated sizes | video 2025 | distance between tables, about 0.4 m; which way each carpet block turns |
| Student Union, lower | Coffee shop | real look and counter side, invented sizes | video 2025, through the window | everything away from the window |
| Student Union, ground | Bookstore: front, soffit with ring lamps, slanted braces, slat walls, tills, stair down | real layout, estimated sizes | video 2024, floor plan for the outline and glass front | exact place of the stair; furniture places, frosted east windows, help desk and the whole textbook room below are invented |
| Student Union, ground | Market west of the food court: wall coolers, till island with freezers, curved counter, bakery case, tile floor | real layout, estimated sizes | video 2024 | its place in the building; prices, goods and what is behind the counter are invented |
| Student Union, lower | Atrium, west side: benches and tables under three paintings, light line, pipe, blue recess with the bowling doors, red wood on the lift | real order, estimated sizes | video 2024 | the ring is 2.2 m wide, the real one nearer 3.4 m; paintings are our own |
| Rec Center, ground | Climbing hall: smooth concrete wall, boulder, dotted wall with a door, black rubber floor | real look, estimated sizes | video 2024 | which wall the dots are on, a guess; the far end of the climbing wall |
| Rec Center, ground | Gym: pale wood, curtain between the courts, volleyball net, scoreboards, folded seats | real look, estimated places | video 2024 | which courts the curtain and the net stand on that day; the painted emblem is left out on purpose |
| Rec Center, upper | Running track round the gym | real look and place, estimated widths | video 2024 | railing: glass in the video, bars and glass here |
| Rec Center, ground | Entrance floor: long stone boards, low white walls with wood caps | real look, estimated plan | video 2024 | where the machines stand |
| Rec Center, upper | Multi-activity court | real grey floor and striped wall, estimated sizes | video 2024, through the door; photos | scoreboard missing; tables stood on it in the video |

How people use floor 8, for the library regulars (part B3): few people, far apart, one to a table, the west end near the light first; nobody sits at a stranger's table
while others are free; chairs are left pulled out or turned to the window. Seen in 18 seconds of video, so a guess.

How people use the Union's lower level, for the smart zones: groups of four share one table; bowlers wait on the turning seats and lean on the half wall; people queue at the
shoe desk; one plays pool while the others stand round the table with their cues; in the snack room the high tables in the yellow corner fill first. From one evening in one vlog.

## Tier 1

### King Library
- 475,000+ sq ft. Eight floors plus a mezzanine and lower level. Opened August 2003.
- An atrium rises above a ground-floor promenade. (An older text says eight stories. The survey and the photos show five, 24.3 m.) The promenade has the children's room, new-book browsing, a cafe, information desk, circulation desk and self-checkout.
- Escalators run from the ground to floor 4. Floors 1 to 4 are the busy public ones: reference, teen center, periodicals, computers, group study rooms.
- Floor 5: special collections, including the Beethoven Center.
- Floors 6 to 8: university book stacks. The Grand Reading Room on 8 is quiet, richly furnished, with views over campus and the hills.
- Mel Chin's artwork runs through every floor, including a redwood-clad column that passes up the building. The artwork is his. Suggest it with an original stand-in; don't copy it.
- This describes the library around its opening. Use the current floor maps where they differ.

Sources
- [read] Floor map index: https://library.sjsu.edu/floor-plan
- [found] Lower level: https://booking.sjlibrary.org/map/622
- [found] Floors 1 to 8: https://booking.sjlibrary.org/map/621 , /map/637 , /map/638 , /map/633 , /map/623 , /map/634 , /map/635 , /map/636
- [read] Description by a library staff member: https://www.clir.org/pubs/reports/pub129/peterson/
- [found] Self-guided tour, floors LL, 1, 2, 4, 5, 8: https://library.sjsu.edu/tour
- [found] Architect photos of the atrium, 8th floor desks and elevators: http://aba-arch.com/Portfolio/community/MLK-Library
- [found] Structure (irregular plan, atrium, courtyard, truss over the entrance): https://forell.com/projects/san-jose-state-university-martin-luther-king-jr-joint-library
- [found] Atrium glass: https://www.wwglass.com/martin-luther-king-jr-library-san-jose/

### Diaz Compean Student Union
- **Upper:** Ballrooms A, B, C; meeting rooms; administration; event services; Associated Students government; print center.
- **Ground:** Union Square dining, information center, Welcome Center, bookstore, study space, Subway, student resource centers.
- **Lower:** bowling and billiards, Starbucks and lounge, theater.
- A skylit atrium cuts through the middle of the original building.

Sources
- [read] Floor plan, all levels (October 2026): https://www.sjsu.edu/studentunion/docs/SU_Floorplan_26.10.07.pdf
- [found] Same plan as a 3600x3000 image: https://www.sjsu.edu/studentunion/pics/SU_Floorplan_26.10.07-01.jpg
- [found] Interactive directory: https://www.sjsu.edu/studentunion/student-union/building-directory.php
- [found] Ballroom layouts: https://www.sjsu.edu/studentunion/services-resources/reserve-space/ballroom.php
- [found] Meeting room layouts: https://www.sjsu.edu/studentunion/services-resources/reserve-space/meeting-rooms.php
- [found] Architect: https://perkinswill.com/project/san-jose-state-university-student-union/
- [found] Video tour: https://www.youtube.com/watch?v=zz9Sy3sVIhk

### Provident Credit Union Event Center
- Seats about 5,000 for sports and over 6,000 for concerts.

Sources
- [found] Official page with arena photo and chart: https://www.sjsu.edu/studentunion/event-center/index.php
- [found] Athletics page: https://sjsuspartans.com/facilities/provident-credit-union-event-center
- [found] Seating chart: https://seatgeek.com/venues/provident-credit-union-event-center/seating-chart
- [found] Photos from the seats, by section: https://aviewfrommyseat.com/venue/Provident+Credit+Union+Event+Center/
- [found] Photo review: https://www.stadiumjourney.com/stadiums/provident-credit-union-event-center-san-jose-state-spartans

### Spartan Recreation and Aquatic Center
- Opened 2019, designed by Gensler. Cardio and weight areas, workout classrooms, climbing wall, and two outdoor pools (recreation and competition).

Sources
- [found] Architect: https://www.gensler.com/projects/san-jose-state-university-spartan-recreation-and-aquatic
- [found] Photo gallery: https://www.athleticbusiness.com/project-galleries/architectural-showcase/FFf5CwX21f/san-jose-state-university-spartan-recreation-and-aquatic-center-san-jose-ca
- [found] Facility list: https://spartanrecreation.com/facilities
- [found] Pools: https://sjsuspartans.com/facilities/srac-pool
- [found] Project case study: https://cumming-group.com/wp-content/uploads/2025/03/SJSU-Case-Study.pdf
- [found] Video: https://www.youtube.com/watch?v=WumQ-FYQ8iE

### Tower Hall and Morris Dailey Auditorium
- The auditorium has 781 seats and is used as a lecture hall and event venue.

Sources
- [found] Event page with photos: https://events.sjsu.edu/md
- [found] Event photo inside: https://events.sjsu.edu/event/economic-summit
- [found] History: https://en.wikipedia.org/wiki/Tower_Hall_(San_Jose_State_University)
- [found] Historic stage photo: https://calisphere.org/item/1b2defc184601d0223d520c23b8b79f1/

## Tier 2

### Campus Village B
Studios and three, four and five bedroom apartments. Carpet and window blinds. The activity center here has air hockey, ping pong, pool and four meeting rooms.
- [found] Page with every unit plan and tour: https://www.sjsu.edu/housing/housing-options/our-buildings/building-b-apartments.php
- [found] Whole-floor plans: https://www.sjsu.edu/housing/pics/floorplans/fullfloorplans/ followed by `cvb1stfl.jpg`, `cvb2ndfl.jpg`, `cvb3rdfl.jpg`, `cvb4th_7thfl.jpg`, `cvb8th_9thfl.jpg`, `cvb10th_13thfl.jpg`, `cvb14th_15thfl.jpg`
- [found] Lobby tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cvb-lobby/fullscreen/
- [found] Spartan Hub tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cvb-hub/fullscreen/

### Campus Village A
- [read] https://www.sjsu.edu/housing/housing-options/our-buildings/building-a-cva-seniors-juniors.php
- [found] Whole-floor plans, same folder as B: `cva1stfl.jpg`, `cva2ndfl.jpg`, `cva3rd_6thfl.jpg`
- [found] Lobby tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cva-lobby/fullscreen/
- [found] Two bedroom tour: https://www.tours.vividmediany.com/3d-model/sjsu-cva-2-bedroom-apartment/fullscreen/

### Campus Village C
Suites with four bedrooms, two bathrooms, a shared living area and a kitchenette.
- [read] https://www.sjsu.edu/housing/housing-options/our-buildings/building-c-suites.php
- [found] Lobby tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cvc-lobby/fullscreen/
- [found] 7th floor kitchen tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cvc-7th-floor-kitchen/fullscreen/
- [found] Suite tour: https://www.tours.vividmediany.com/3d-model/sjsu-cvc-double-occupancy-suites/fullscreen/

### Campus Village 2
- [found] https://www.sjsu.edu/housing/housing-options/our-buildings/campus-village-building-2/index.php
- [found] Lobby tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cv2-lobby/fullscreen/
- [found] Multi-purpose room tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cv2-multipurpose-room/fullscreen/
- [found] 10th floor lounge tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-cv2-10th-floor-study-lounge/fullscreen/

### Joe West Hall
Rooms are about 12 x 15 ft, door at one end and window opposite. Carpet, drapes, two elevators.
- [read] https://www.sjsu.edu/housing/housing-options/our-buildings/joe-west-hall-classics.php
- [found] Lobby, common area and kitchen tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-joe-west-lobby-common-activity-area-kitchen/fullscreen/
- [found] Double room tour: https://www.tours.vividmediany.com/3d-model/sjsu-joe-west-double-occupancy/fullscreen/

### Washburn Hall
Six wings of about 48 students. Rooms about 12 x 15 ft. No elevators.
- [read] https://www.sjsu.edu/housing/housing-options/our-buildings/bricks-classics.php
- [found] Lobby and activity area tour: https://www.vividmediavirtualtours.com/3d-model/sjsu-washburn-activity-area-lobby/fullscreen/

### Interdisciplinary Science Building
Eight floors, about 157,000 sq ft. Chemistry and biology teaching and research labs, with shared "sticky spaces" on each floor.
- [found] Architect: https://www.flad.com/work/?page=san-jose-state-university-ISB
- [found] Builder: https://www.mccarthy.com/projects/sjsu-interdisciplinary-science-building
- [found] Lab planner, includes a level 2 lab view: https://www.rfd.com/projects/detail/interdisciplinary_science_building2
- [found] University overview: https://www.sjsu.edu/isb/ISB%20Project%20Overview.php

## Tier 3

- [found] Clark Hall 412: https://www.sjsu.edu/provost/resources/meeting-rooms/clark-hall-room-412.php
- [found] Clark Hall 100H: https://www.sjsu.edu/eop/clark100hfishbowl.php
- [found] College of Education study room: https://www.sjsu.edu/education/student-resources/sac-room.php
- [found] Older event space photos: https://www.uniquevenues.com/venue/san-jose-state-university/

## Best leads not followed yet

1. **Classroom Search Tool.** Seats, furniture and equipment for classrooms by building. Best source for tier 3: https://lookerstudio.google.com/reporting/b29ff26e-cc22-4d0f-b3c7-2c5f6f26277d
2. **Lecture room layouts.** Furniture plans, open to SJSU students and staff, so the owner may need to sign in: http://sites.google.com/sjsu.edu/assm/home/classrooms/ulr-guidelines/layouts
3. **Supported classrooms list:** https://www.sjsu.edu/it/services/classroom-tech/classroom-support/supported-classrooms.php
4. **2017 Facility Development Plan:** https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf
5. **Official campus virtual tour:** https://www.sjsu.edu/soar/explore-visit/index.php
6. **Interactive campus map:** https://map.sjsu.edu/
7. **Spartan Village on the Paseo tours:** https://www.sjsu.edu/housing/housing-options/our-buildings/svp/svp-virtualtours.php
8. **Hammer Theatre:** https://hammertheatre.com/

## Follow-up findings (references agent, 2026-12-24)

The modeling notes built from these are in `docs/modeling/` (`interior-student-union.md`, `interior-king-library.md`, `interior-morris-dailey.md`, `interior-event-center.md`, `interior-rec-center.md`, `interior-tier2.md`), and what is still missing is ranked in `docs/modeling/GAPS.md`.

### The eight leads
1. **Classroom Search Tool.** [read: title only, "SJSU AAD Classroom Search"] The report is drawn by a script, so nothing can be read or saved without a browser. Owner: open it, filter by building, and screenshot or export the table.
2. **Lecture room layouts.** [found] Behind SJSU sign-in, with the hub at https://sites.google.com/sjsu.edu/assm/home/classrooms [found]. [read] https://www.sjsu.edu/provost/abso/academic-sched-space-mgmt/classrooms.php : rooms are either University Lecture Rooms or College Managed Lecture Rooms; lecture rooms are unlocked 7:00 to 22:30 on weekdays and 8:00 to 19:00 on Saturday; "All classroom furniture must remain in its assigned room and follow the posted layout." So each lecture room has its layout posted inside: a photo of that sheet is a furniture plan.
3. **Supported classrooms list.** [read] The page no longer lists any room. It points to a lecture room list at https://www.sjsu.edu/academicscheduling/docs/Dept_Copy_University_lecture_room_list_.pdf , which now returns a general page, not a list [read].
4. **2017 Facility Development Plan.** [read: text of the PDF saved in `refs/campus-general/`] Science Building and Washington Square Hall are two storeys. On San Fernando Street four of the five academic buildings are three storeys or less and Engineering is four. Duncan Hall: eight storeys counting the mechanical penthouse, 1967. Business Tower: nine storeys, small footprint, 1971. King Library: eight storeys, 2003. Campus Village 2: ten storeys. Campus Village B: fifteen. Two five-storey concrete garages fill most of the south-west frontage. Heating is by steam through underground tunnels. The section "Density: Increasing Building Heights" (page 42 in its contents list) has a map of building heights by storey band. Paseo de San Antonio runs four blocks, from Market Street to 4th Street.
5. **Official virtual tour.** [read] The page links to https://tours.vntpoint.com/san-jose-state-university/ [read: drawn by a script, stops not readable]. Look at it in a browser; take nothing from it. [read] https://www.sjsu.edu/soar/explore-visit/video-tours.php lists five video tours: university housing, Student Union, King Library, Spartan Recreation and Aquatic Center, Hammer Theatre. The videos are probably on https://www.youtube.com/channel/UC1iapmTfp-JInSrEDhz2YcQ [found].
6. **Interactive campus map.** [read: empty shell] Drawn by a script; no building list, photo or plan can be read from it.
7. **Spartan Village on the Paseo.** [read] https://www.sjsu.edu/housing/housing-options/our-buildings/svp/svp-virtualtours.php lists eleven tours on vividmediavirtualtours.com/3d-model/ followed by `sjsu-svp-main-lobby`, `sjsu-sky-bridge-lounge`, `sjsu-svp-dining-cafe`, `sjsu-svp-gaming-room`, `sjsu-svp-kitchen`, `sjsu-svp-study-room`, `sjsu-svp-gym`, `sjsu-double-room-bathroom`, `sjsu-triple-room-bathroom`, `sjsu-quad-room-half-bathroom`, `sjsu-quad-room-bathroom` (each ending `/fullscreen/`) [found]. [read] https://www.sjsu.edu/housing/housing-options/our-buildings/svp/svp-floorplans.php : plans for the ground-floor lobby, second-floor amenities and a typical residential floor (3 to 14), as images in https://www.sjsu.edu/housing/pics/cv6/ (`SVP_L1_Feb24.png`, `SVP L2 Floor Plan_Feb24.png`, `SVP_ResFloors_Feb24.png`), now in the fetch script. The building is off the main campus, to the west along Paseo de San Antonio; "about four blocks" is my inference from the paseo's length in the Facility Development Plan, not a statement on the housing pages.
8. **Hammer Theatre.** [read] https://hammertheatre.com/rentals/ : main auditorium 516 seats (orchestra 158, parterre 189, balcony 163); proscenium 41 ft wide, stage 34 ft deep, pit adding 12 ft at the centre; studio 52 x 35 ft, up to 120 people; roof terrace up to 120; main lobby up to 80 with a concessions counter, can open to the paseo; balcony lobby over the paseo; café 36 x 20 ft; lounge 36 x 13 ft. Seating map: https://hammertheatre.com/wp-content/uploads/2023/09/2023-Updated-Final-Sobrato-Auditorium-Seating-Map.pdf [found]. Both are in the fetch script.

### King Library
- [read] https://library.sjsu.edu/floor-plan now redirects to https://booking.sjlibrary.org/maps/location/king?mode=places . Each floor map (https://booking.sjlibrary.org/map/622 and the eight others listed above) is a drawing loaded from `d68g328n4ug0e.cloudfront.net`, and that host's robots.txt forbids scripts. The tour's floor pictures (`self-guidedtour`, `lowerlevel`, `1stfloor`, `2nd`, `4thfloor`, `5th`, `8th`, all `.png`, on `d2jv02qf7xgjwx.cloudfront.net/customers/830/images/`) are forbidden the same way. Owner: screenshot each in a browser into `refs/king-library/`.
- [read: architect photos now in `refs/king-library/`] The atrium is a tall narrow slot about 9 m wide with stacked escalators on one side and wood-faced balconies on the other; the eighth-floor reading room sits under the long sloping raised roof.

### Morris Dailey Auditorium
- [read] https://events.sjsu.edu/md : 781 seats, "lecture hall and event venue". Three photos from it and from https://events.sjsu.edu/event/economic-summit are in `refs/tower-hall/` (names start `ea042358`, `1aaedad3`, `5d6ef291`). They show the stage end and both side walls: red curtain in a plain white frame, tall arched windows over exit doors, a relief frieze, dark wood panelling, pendant lanterns, black seats on a gentle slope, a balcony at the rear.
- No plan, no balcony view, no lobby photo found. The historic stage photo on calisphere (listed above) answers scripts with a bot check.

### Spartan Recreation and Aquatic Center
- [read: `SJSU-Case-Study` PDF in `refs/rec-center/`] 128,000 sq ft; finished 16 April 2019; Gensler with Hunt Construction; a 50 m competition pool with diving platforms and a recreation pool; three full courts plus a multi-purpose activity court; a 1/8-mile running track on the second floor, hung from the roof; climbing wall and bouldering area; five workout spaces; four studios; team and community locker rooms.
- [read] https://spartanrecreation.com/srac : 20,000 sq ft of cardio and strength equipment, a study lounge, a sundeck and barbecue area by the recreation pool.
- No floor plan exists on the public pages [read: spartanrecreation.com/facilities, /srac]. The old facility-maps page (sjsu.edu/spartanrec/facilities/maps/) is gone (404) [read]. The athleticbusiness.com gallery refuses scripts (403).

### Event Center
- [read] https://en.wikipedia.org/wiki/Provident_Credit_Union_Event_Center : ground broken 1 October 1986, opened 8 September 1989, cost 31 million dollars.

### Housing
- [read: plans in `refs/campus-village-a/` and `-b/`] The whole-floor plans of Campus Village A and B carry scale bars (A: 1 inch = 24 ft; B: 1 inch = 56 ft) and a north arrow, so rooms can be sized from them.

### Public art on the grounds
- [read] https://www.sjsu.edu/ha-public-art-tour/public-art/index.php lists twelve works, each with a page in the same folder: `arch-dignity.php`, `black-power.php`, `alebrijes.php`, `harumo-sato.php`, `muwekma.php`, `sophie.php`, `urban-rooms.php`, `textile-murals.php`, `commemoration-pueblo.php`, `100-block.php`, `japanese-memorial.php`, `man-fire.php`. The works belong to their artists: place a stand-in, do not copy them.
- [read] https://en.wikipedia.org/wiki/Arch_of_Dignity,_Equality,_and_Justice : by Judy Baca, 2008; plaster arch with five tile mosaics and a stacked glass eagle. Wikipedia gives 25 ft; the lidar shows 6.7 m (22 ft). Details in `docs/modeling/campus-grounds.md`.

### Sources that turned out thin
- `refs/science-building-isb/`: only the 23 files with `ISB` in the name show the building. The rest came from the architect's and builder's pages and show other projects.
- `refs/campus-village-2/`: half the files are the builder's unrelated press pictures.
