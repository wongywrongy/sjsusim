# Interior references

Collected 2026-12-24 from public pages. Run `python tools/fetch_refs.py` to download the photos and floor plans into `refs/`. That folder is for reference and stays out of git and the game.

**How to use these:** look, understand the layout and materials, then model from scratch. Don't use any photo as a texture. Don't download or extract geometry from the 3D tours. Floor plans are for room layout and proportions; most have no scale, so fit them to the building footprint in `data/raw/buildings.json`.

**Link status:** [read] means the page was opened and the facts below come from it. [found] means it turned up in search or on a page that was read, but wasn't opened itself. Check those first.

## Coverage

| Building | Floor plans | 3D tour | Photos | Tier |
|---|---|---|---|---|
| King Library | All 9 levels | Self-guided tour page | Good | 1 |
| Student Union | All 3 levels | Video tour | Good | 1 |
| Event Center | Seating charts | None found | Good | 1 |
| Spartan Rec and Aquatic Center | None found | Video | Good | 1 |
| Tower Hall / Morris Dailey Auditorium | None found | None found | Some | 1 |
| Campus Village B | All floors and units | Yes | Tours | 2 |
| Campus Village A | Floors 1 to 6 and unit | Yes | Tours | 2 |
| Campus Village C | Units only | Yes | Tours | 2 |
| Campus Village 2 | Units only | Yes | Tours | 2 |
| Joe West, Washburn | Units only | Yes | Tours | 2 |
| Interdisciplinary Science Building | One lab view | None found | Good | 2 |
| Hammer Theatre | Not found yet | None found | Not found yet | 2 |
| Clark Hall | None found | None found | Two rooms | 3 |
| Sweeney Hall | None found | None found | One room | 3 |
| Engineering, Duncan, MacQuarrie, Boccardo, Business Tower, Dudley Moorhead, Washington Square, Hugh Gillis, Central Classroom, Science, Art, Music, Industrial Studies, Uchida, Spartan Complex, Student Wellness Center | None found | None found | None found | 3 |

- **Tier 1:** model the real interior.
- **Tier 2:** model the real lobby and shared spaces, plus one sample room.
- **Tier 3:** build from a kit of classrooms, hallways and stairwells. Label it as approximate in the manifest until Kyle takes photos.

## Tier 1

### King Library
- 475,000+ sq ft. Eight floors plus a mezzanine and lower level. Opened August 2003.
- An atrium rises eight stories above a ground-floor promenade. The promenade has the children's room, new-book browsing, a cafe, information desk, circulation desk and self-checkout.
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
2. **Lecture room layouts.** Furniture plans, open to SJSU students and staff, so Kyle may need to sign in: http://sites.google.com/sjsu.edu/assm/home/classrooms/ulr-guidelines/layouts
3. **Supported classrooms list:** https://www.sjsu.edu/it/services/classroom-tech/classroom-support/supported-classrooms.php
4. **2017 Facility Development Plan:** https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf
5. **Official campus virtual tour:** https://www.sjsu.edu/soar/explore-visit/index.php
6. **Interactive campus map:** https://map.sjsu.edu/
7. **Spartan Village on the Paseo tours:** https://www.sjsu.edu/housing/housing-options/our-buildings/svp/svp-virtualtours.php
8. **Hammer Theatre:** https://hammertheatre.com/
