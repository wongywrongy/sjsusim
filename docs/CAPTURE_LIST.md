# Photos and measurements to take on campus

Some walls and most rooms in the game are guesses, because no picture of them was found. This list says which pictures would help
most, where to stand, which way to face, and what each one fixes. It has three parts: what to do at home, the ranked list, and a
walk that passes everything once.

It was made from the notes in `docs/modeling/` and `data/building-specs/` on 2026-12-24.

## Rules

- **No people.** Wait until they have walked out of the picture, or come back early in the morning or on a weekend. If someone is in
  it, delete it and take another. That goes for lobbies, pools, the gym and the children's room too.
- **No private rooms.** No bedrooms, offices, restrooms, locker rooms, labs or clinic.
- **No staff areas.** Nothing behind a counter, behind a locked or badge door, or behind a door marked for staff. Don't open closed
  doors and don't walk in on a class.
- **No names.** No screens, whiteboards, notices with names on them, or license plates.
- **Ask first** at the desk of the King Library, the Recreation Center, the Event Center and the residence halls. If they say no,
  skip it.

## How to take and save them

- Hold the phone sideways and level. Get the whole wall in the picture, with some ground and sky. Then take one closer.
- Stand as far back as you can. Too long for one picture? Walk along it and overlap the pictures by a third.
- Cloudy days show the wall colors best.
- For size, lay a tape measure pulled out to 1 m, or a sheet of letter paper (28 cm long), against the thing.
- Write measurements in a note, or photograph the tape so that the numbers can be read.
- Save pictures in `refs/<folder>/`. The folder is under each name in the list. Make it if it is not there. Put `kyle` in the file
  name: `kyle-north-side.jpg`.
- They are for looking at only. `refs/` is never uploaded or shipped, and no photo becomes a texture.

**Directions.** The campus is turned, so this page uses the streets. *North* is toward San Fernando Street, *south* toward San Salvador
Street, *west* toward 4th Street, *east* toward 10th Street. The number in brackets is the real compass direction on your phone.

**Spots.** Codes like `-21,-45` are places in the game. To see one before you go, start the game (`npm run dev`) and open
`http://localhost:5173/?pos=-21,-45&look=149`, with the compass number after `look=`. The spots are good to a few meters. If a
tree is in the way, move.

## First, at home: ten minutes in a browser

These pages refuse scripts, so only a person can save them. They are worth more than any single photo.

1. **King Library floor maps.** They give the whole inside of the library. Open each page and take a screenshot of the full map into
   `refs/king-library/`: [lower level](https://booking.sjlibrary.org/map/622) as `floor-LL.png`, then floors
   [1](https://booking.sjlibrary.org/map/621), [2](https://booking.sjlibrary.org/map/637), [3](https://booking.sjlibrary.org/map/638),
   [4](https://booking.sjlibrary.org/map/633), [5](https://booking.sjlibrary.org/map/623), [6](https://booking.sjlibrary.org/map/634),
   [7](https://booking.sjlibrary.org/map/635) and [8](https://booking.sjlibrary.org/map/636) as `floor-1.png` and so on.
2. **Classroom Search Tool.** Seats and furniture of every classroom. Open
   [the report](https://lookerstudio.google.com/reporting/b29ff26e-cc22-4d0f-b3c7-2c5f6f26277d), pick a building, and export or screenshot
   the table. Start with Engineering, Dudley Moorhead, MacQuarrie and Boccardo.
3. **King Library tour pictures.** Save the picture of each floor from [the tour page](https://library.sjsu.edu/tour).
4. **The Spartan Memorial before 2023.** One photo is in the
   [CSU archive](https://archives.calstate.edu/concern/archives/6q182s83q), which opens for a person but not for a script. Save it
   into `refs/campus/w25780815/` (make the folder if it is missing).
5. **Lecture room layouts.** Furniture plans, behind the SJSU sign-in: start at
   [the classrooms page](https://sites.google.com/sjsu.edu/assm/home/classrooms). They save you photographing the posted sheets.
6. **Everything else** the download script could not get is listed in `refs/TO_SAVE_BY_HAND.txt`. The historic stage photo of Morris
   Dailey is the most useful one.

## The indoor set

Most classroom buildings have no picture inside at all. In each one, take the same set. One floor is enough.

1. The floor plan posted by the lift or the stairs ("you are here"). Square on, close enough to read. One per floor you pass.
2. The corridor, from one end.
3. The stairs, from a landing, looking up.
4. An empty classroom with the lights on: from the door, then from the back toward the front.
5. The layout sheet posted in the lecture room. It is a furniture plan.
6. The floor and the ceiling, close up.

Measure:

- **Height of a storey:** count the steps from one floor to the next and measure the height of one step. This matters most, because
  every ceiling height in the game is an estimate.
- **The classroom:** length and width. Or measure one floor or ceiling tile and count them.
- **The corridor:** width.

The university says its lecture rooms are unlocked from 7:00 to 22:30 on weekdays and 8:00 to 19:00 on Saturdays. Between terms
buildings may be locked. The outside pictures work on any day.

## The list, best value first

55 entries, about 290 photos. The first nine are worth a trip of their own. Classroom buildings rank high
because one set of pictures helps every building of that kind. "Stop" is the number on the walk below.

| # | What | Where to stand and what to frame | Measure | What it fixes | Stop |
|---|---|---|---|---|---|
| 1 | **Victory Salute statue**<br>`black-power-statue` | **A** `65,-41` facing south-west (193), on the lawn toward Clark Hall, 14 m in front of the figures and in line with the podium: both figures, the whole podium, the round plaque in the grass<br>**B** `42,-32` facing south-east (103), on the lawn toward Tower Hall, 20 m back, square to the long side<br>**C** `59,-14` facing north-east (13), behind the figures: their backs above the waist<br>**D** At one end of the podium, looking down along the top of the steps | Podium length, depth and the height of each step; distance from the podium to the plaque | Which way it faces (known to 8 degrees), where the plaque is (known to 3 m), podium depth (a guess), and the height: sources say 6.7 m, the survey says 6.0 to 6.2 m | 1 |
| 2 | **Engineering, inside**<br>`campus/r22601` | The indoor set. Plus the lobby inside the round corner opposite the Student Union | See the indoor set | We have no picture inside any ordinary classroom building. This is the biggest one, so it sets the look for all of them | 5 |
| 3 | **Tower Hall, outside**<br>`tower-hall` | **A** `-21,-45` facing south (149), on the grass north of the tower, 35 m back: the tower side and the wing beside it<br>**B** `40,-26` facing west (241), east of the building: the whole rear wall of the stage, up to the roof<br>**C** `-12,47` facing north-east (13), by the tall cypress at the south-west corner: the low roof that slopes up at the corner<br>**D** `24,30` facing north (329), on the lawn south of the auditorium: one bay between two buttresses, ground to roof edge<br>**E** `-56,28` facing east (63), on the front lawn: the whole front. Is there ivy on the tower?<br>**F** The Tower Bell with the building behind it. We do not know where it stands, so write that down | Middle of one buttress to the middle of the next; how far the roof sticks out past the wall (measure on the ground) | Two sides have no picture at all. The hall is good to 1.5 m only. Photos show the tower both with and without ivy | 1 |
| 4 | **Dudley Moorhead Hall, inside**<br>`campus/w25774770` | The indoor set. | See the indoor set | The look of the three-storey classroom buildings of the 1950s. No picture exists | 3 |
| 5 | **Morris Dailey Auditorium, inside Tower Hall**<br>`tower-hall` | **A** Middle of the stage front, facing the seats: balcony and rear wall<br>**B** Balcony rail, facing the stage<br>**C** A rear corner, along one side wall: every window in one picture<br>**D** The lobby, both ways; the stairs up; the posted floor plan | Width of the hall between the side walls; height of the stage above the floor; steps from lobby to balcony; count the windows on one side | Balcony, rear wall, lobby and window count have no picture. All three photos we have look at the stage | 1 |
| 6 | **MacQuarrie Hall, inside**<br>`campus/w25774678` | The indoor set. | See the indoor set | The look of the concrete buildings with five or more floors. No picture exists | 12 |
| 7 | **King Library, inside**<br>`king-library` | **A** Lower level, from the foot of the stairs<br>**B** Floors 2, 3 and 4: one picture each, from the escalator into the floor<br>**C** A lift lobby, and the posted floor plan next to it<br>**D** Ground floor from the middle of the atrium: where the desks are, both ways | Steps from floor 1 to floor 2 and the height of one step; how far up the escalators go | Four floors have no picture. Rooms, lifts and stairs are placed by guess. The floor maps can be saved at home, see above | 2 |
| 8 | **Recreation and Aquatic Center, inside**<br>`rec-center` | **A** `344,8` facing south (148), on Paseo de San Carlos, on the way in: the small white building at the north end of the lap pool<br>**B** The running track, from each of its four corners, looking along it<br>**C** The multi-activity court from its door. Note the floor and which side of the gym it is on<br>**D** One empty studio from its door<br>**E** The pool deck from the building door, both pools, only while nobody is there<br>**F** The stairs and lift nearest the lobby, and the posted floor plan | Steps from the lobby to the track | There is no floor plan. The second floor is worked out from photos, and the activity court could not be placed at all | 11 |
| 9 | **Boccardo Business Center and Business Tower, inside**<br>`campus/w25774691` | The indoor set. Plus the ground-floor lobby of the tower | See the indoor set | The business school buildings of 1971. No picture exists | 7 |
| 10 | **Engineering, 7th Street side**<br>`campus/r22601` | **A** `72,-185` facing south (128), on the 7th Street walk: the whole west side<br>**B** Each of the two doors on that side, square on |  | A wall of 131 m with no picture. Its two doors are known from a map only | 5 |
| 11 | **King Library, outside**<br>`king-library` | **A** `-217,8` facing east (58), across 4th Street, middle of the block: the whole street side<br>**B** `-128,30` facing north (340), on the walk between the library and the Science Building: the south side<br>**C** `-103,-26` facing north-west (265), on the walk by Hugh Gillis Hall: the east side |  | The windows on three sides are a guess | 2 |
| 12 | **Event Center, outside**<br>`event-center` | **A** `237,-43` facing south (150), in the gap between the Music Building and the small annex: the north side<br>**B** `268,-62` facing south (148), the next gap to the east: the rest of the north side<br>**C** `351,-47` facing west (243), by the Health Building: the east side. There are only about 10 m, so take it in pieces<br>**D** `210,43` facing east (60), on the 7th Street mall: where the sloped side meets the ground, close up |  | Two sides have no picture. We do not know if the band of cross braces runs along the sloped sides | 9 |
| 13 | **Student Union, outside**<br>`student-union` | **A** `201,-174` facing south (149), between the Union and Engineering, where it is widest: the north side of the middle block<br>**B** `190,-159` facing west (233), same place, facing the lane: the north side of the west wing<br>**C** `316,-196` facing west (234), on the 9th Street Mall: the raised strip on the roof behind the east wing | Steps at each door you use | Two north sides have no picture, and nobody knows what the raised strip is | 8 |
| 14 | **Duncan Hall, inside**<br>`campus/w25774763` | The indoor set. Corridors and classrooms only, no labs | See the indoor set | Six floors from 1967. No picture exists | 12 |
| 15 | **Student Union, rooms without a picture**<br>`student-union` | **A** Bowling center: the lanes from behind, the counter, and the billiards tables<br>**B** Theater, bookstore and food court, each from its entrance<br>**C** Starbucks: the counter, and the lounge from the foot of the stairs | Steps between the three levels and the height of one step; ceiling height in a corridor | The plan is known, but not what these rooms look like. We made up the look of the bowling center, the billiards room and the coffee shop. Every ceiling height is an estimate | 8 |
| 16 | **Event Center, inside**<br>`event-center` | **A** The rail of the upper walkway, at a corner: floor, seats and roof in one picture<br>**B** The floor, looking up at one side of seats<br>**C** The walkway itself, along one side, and the posted floor plan | Count the rows from floor to walkway; steps from outside up to the walkway | How deep the floor lies and how many rows there are | 9 |
| 17 | **Campus Village B, 10th Street side**<br>`campus-village-b` | `567,-8` facing west (239), across 10th Street, middle of the block: the whole side in two or three pictures, and the gap between the wings |  | The longest unseen wall on campus (163 m), and what fills the 24 m gap | 10 |
| 18 | **Student Health Center (now "Health Building")**<br>`campus/w25774724` | `395,-60` facing west (260), on the 9th Street Mall: the whole front with the upper floors, then each end |  | Only its entrance has a picture | 7 |
| 19 | **Street furniture with a tape measure**<br>`campus-grounds` | One of each, square on, along Paseo de San Carlos near the round fountain: tall mall lamp, smaller plaza lamp, bench, bin, bike rack, emergency phone, bollard, path light | Height and width of each (for lamps: the width of the foot). Paces between two lamps and between two benches | They stand along every walk, and all sizes come from single photos | 11 |
| 20 | **9th Street Mall**<br>`campus-grounds` | **A** `320,-192` facing north (329), middle of the mall by the Business Tower, toward San Fernando Street<br>**B** `322,-188` facing south (149), same place, the other way | Width between the building fronts, in paces | One of the main walks has no picture at all | 7 |
| 21 | **Clark Hall**<br>`clark-hall` | **A** `44,-134` facing south (148), between Clark Hall and Administration: the north side, square on<br>**B** `109,-130` facing west (235), across the 7th Street mall, back against Engineering: the east end<br>**C** One sloping panel from the side, close up<br>**D** Inside: a corridor and the posted floor plan |  | Two sides have no picture. We do not know what the panels are or whether the glass leans | 4 |
| 22 | **Washington Square Hall and Science Building, inside and court**<br>`campus/w25774768` | **A** `-94,88` facing south (149), in the court between them, back against the Science Building: the courtyard wall of Washington Square Hall<br>**B** `-86,102` facing north (329), across the court, facing back: the courtyard wall of the Science Building<br>**C** The indoor set. | See the indoor set | Both court walls and everything inside | 14 |
| 23 | **Sweeney Hall**<br>`campus/r22496` | **A** `200,185` facing east (54), on the walk between it and the South Garage, only a few meters wide: along the south side, from both ends<br>**B** The inner court, through an open door<br>**C** The indoor set. | See the indoor set | The south side and the court. We have a picture of one room | 11 |
| 24 | **Spartan Memorial**<br>`campus/w25780815` | **A** `21,92` facing west (229), from the east<br>**B** `-33,82` facing south (140), from the north<br>**C** `-35,137` facing east (61), from the west: the front with the entrance walk<br>**D** `4,137` facing north (339), from the south: the south gable<br>**E** The front door and the wall right beside it, straight on<br>**F** One stone pier, close up | Height of the wall at the door; from the wall out to the roof edge | We built it from archive photos taken before the 2023 renovation, so nothing shows how it looks now. The south gable and the wall beside the entrance are guesses | 13 |
| 25 | **Hugh Gillis Hall**<br>`campus/w25774784` | **A** `-93,-30` facing north (347), on the lawn: the south side<br>**B** `-72,-109` facing west (235), between it and Dudley Moorhead Hall: the east side<br>**C** The indoor set. Plus the theater from its door, if it is open and empty | See the indoor set | Three of the four sides have no picture, and nothing inside | 3 |
| 26 | **Campus Village A, C and 2**<br>`campus-village` | **A** `538,61` facing west (238), in the gap between A and B: the east side of A<br>**B** `446,-54` facing south (150), on Paseo de San Carlos: the north side of C<br>**C** `485,41` facing south (146), in the courtyard: the north side of A<br>**D** `477,46` facing east (59), same place: the top of the clock tower and its spire, zoomed in<br>**E** The lobbies of B, A, C and 2 through the front door, from outside, only while nobody is in them |  | Three unseen sides, the height of the spire, and how the lobbies look | 10 |
| 27 | **Dining Commons**<br>`campus/w25774754` | **A** `380,150` facing east (61), on 8th Street: the whole west side with the entrance<br>**B** The covered bridge to Joe West Hall. Can you walk under it? |  | Nearly every wall is unseen | 10 |
| 28 | **Interdisciplinary Science Building**<br>`science-building-isb` | **A** The ground-floor lobby from the door<br>**B** The open lounge on one upper floor, and the posted floor plan<br>**C** `55,279` facing north (333), by Duncan Hall, as far back as you can: the south end, outside | Steps between two floors and the height of one step | We have drawings of the inside only, no photo and no plan | 12 |
| 29 | **MacQuarrie Hall, outside**<br>`campus/w25774678` | **A** `166,168` facing west (237), with your back to Sweeney Hall: the east side, then its doors<br>**B** `147,224` facing north (318), in the gap by the South Garage: the south end<br>**C** `96,200` facing east (61), on the lawn: the west side as it looks now |  | The east side and the south end are copied from the two sides we know, and those photos start in 2006 | 12 |
| 30 | **Spartan Complex, south side and inside**<br>`campus/r7974256` | **A** `156,128` facing north-east (358), on Paseo de San Carlos: the low walls and the two tiled gable ends right of the gym<br>**B** Inside: a corridor, and an empty gym from its door<br>**C** The small inner court, from a door or a window |  | The old part is unseen from the walks, there is no picture inside, and all four walls of the court are guesses | 11 |
| 31 | **Old gyms of the Spartan Complex, west end**<br>`campus/r7974256` | **A** `13,130` facing east (60), on the walk by the Spartan Memorial: the west wall of the big gym<br>**B** `0,143` facing south (137), the same walk, further south: the end of the low west block, then every window and door of it you can see |  | Windows and doors on this end are guesses | 13 |
| 32 | **Old gyms of the Spartan Complex, north and east sides**<br>`campus/r7974256` | **A** `48,90` facing south (149), in the lane behind the Faculty Offices: the north wall of the big gym, then along it both ways<br>**B** `172,96` facing north (328), at the south end of the lane by the Wellness Center: along the whole east side |  | Both walls are guesses, and you walk right past them | 15 |
| 33 | **Uchida Hall**<br>`campus/w649334874` | **A** `-8,214` facing north (330), on Paseo de San Carlos: the south side as it looks now<br>**B** The glass lobby from its door |  | All photos of that side are from before the 2014 rebuild. The round-walled part is missing from the map | 13 |
| 34 | **Student Wellness Center, outside**<br>`campus/w411545037` | **A** `150,10` facing south (167), north of it: the north end<br>**B** `135,30` facing south (144), at the top of the alley behind it: along the back wall | Width of the alley | Both sides are unseen. It is a clinic, so stay outside | 15 |
| 35 | **Art Building and Music Building, inside**<br>`campus/w25774609` | The indoor set. Corridors and lecture rooms, no studios with students' work in them | See the indoor set | No picture exists | 9 |
| 36 | **Central Classroom Building**<br>`campus/w25774674` | **A** `152,24` facing north (329), by the Wellness Center: the south end and the low part in front<br>**B** The indoor set. | See the indoor set | The south end, and everything inside | 15 |
| 37 | **Industrial Studies Building, inside**<br>`campus/w25774737` | The indoor set. Corridors only where there are machines | See the indoor set | No picture exists | 6 |
| 38 | **Industrial Studies Building, outside**<br>`campus/w25774737` | **A** `177,-250` facing east (59), in the lane by Engineering: into the first yard, with its doors<br>**B** `197,-214` facing east (59), the same lane, further south: into the second yard, and the ends of the two wings beside it<br>**C** `232,-193` facing north (328), in the lane by the Student Union: the south side, then every door you pass, straight on |  | The south side, the yards, the wing ends and most doors are guesses | 5 |
| 39 | **Joe West Hall**<br>`joe-west` | `446,61` facing south (159), on the paseo: the north end, straight on, the ground floor, and the small building in front of it |  | The end that shows from far away is unseen. The map shows a small building there without a name | 10 |
| 40 | **Dwight Bentel Hall**<br>`campus/w25774647` | **A** `120,-7` facing west (239), on the walk by Central Classroom: the east end<br>**B** The indoor set. | See the indoor set | The one unseen end, and everything inside | 15 |
| 41 | **Faculty Offices**<br>`campus/w25774806` | `70,90` facing north (329), in the lane behind it: the back, straight on |  | The back is unseen | 15 |
| 42 | **Music annex and Art Building, outside**<br>`campus/w25790802` | **A** `228,-102` facing south-west (180), on the walk by the Student Union: the north end of the annex, then along both long sides<br>**B** `263,-71` facing east (60), west of the Art Building: the side toward 7th Street, straight on, then along it both ways<br>**C** `326,-59` facing north (329), in the service lane behind the Art Building: its south side with every door<br>**D** `357,-76` facing north (320), at the east end of that lane: the low part on the corner |  | The annex is a guess on every side. On the Art Building the side toward 7th Street and the lane side copy the windows of the court; the low corner is a guess | 9 |
| 43 | **Music Building, back wing**<br>`campus/w25774728` | **A** `227,-67` facing west (243), in the gap between the Music Building and its annex: the long back wall, straight on, then along it both ways<br>**B** `227,-7` facing east (42), in the lane by the Event Center: the south end with its door<br>**C** One window and one door of that wing, straight on | Width and height of one window | Window sizes and the look of the doors are guesses | 9 |
| 44 | **Central Plant**<br>`campus/w25774697` | **A** `398,-75` facing east (55), on the 9th Street Mall: the west side<br>**B** `415,-125` facing south (151), in the lane toward Boccardo: the north side |  | We draw a closed hall where there is an open yard with tanks. Shoot from the public walk only | 7 |
| 45 | **Dudley Moorhead Hall, street side**<br>`campus/w25774770` | `-80,-172` facing south (138), across San Fernando Street: the whole street wall, between the trees |  | A wall of 57 m that is unseen | 3 |
| 46 | **Gates**<br>`campus-grounds` | **A** `-114,-153` facing south (148), across San Fernando Street: Ridder Gate<br>**B** `-43,-196` facing south (150), across San Fernando Street: Rotary Gate<br>**C** Boyce Gate and Lucas Gate, wherever you meet them, with the nearest street corner in the picture | Height and width of one post | We do not know where Boyce and Lucas Gates are | 3 |
| 47 | **Administration and University Technology Services**<br>`campus/w25774774` | **A** `3,-160` facing east (61), the court between the two wings of Administration, with its doors<br>**B** `-24,-161` facing east (58), on the walk by Dudley Moorhead Hall: the west end of the north wing. Is there a door?<br>**C** `13,-43` facing north (327), on the lawn by Clark Hall: the south side of Technology Services<br>**D** `-48,-55` facing east (60), on the lawn: its west side, and the small structure in the yard next to it |  | The court and the west end of the north wing are guesses, with their doors. Do the walls of Technology Services have windows? What is the small structure? | 4 |
| 48 | **Business Tower, Boccardo and Service Building, outside**<br>`campus/w25774833` | **A** `367,-185` facing east (58), at the foot of the broad stair: the tower entrance<br>**B** `415,-125` facing north (329), in the lane south of Boccardo: the south side<br>**C** `321,-223` facing south (153), north of the Business Tower: the Service Building, then its other sides | Steps of the broad stair | The stair, one long side, and a small building with no picture at all | 7 |
| 49 | **7th Street mall, north end**<br>`campus-grounds` | `37,-230` facing south (149), at San Fernando Street: down the mall. How far do the palms reach? |  | Our palm rows stop where the photos stop | 5 |
| 50 | **7th Street mall, at the fountain**<br>`campus-grounds` | **A** `210,60` facing north (329), by the round fountain: up the mall, toward Clark Hall<br>**B** `231,95` facing south (149), south of the fountain: the plaza between Sweeney Hall and the Recreation Center |  | The same, for the south end | 11 |
| 51 | **Paseo de San Antonio**<br>`campus-grounds` | `-107,155` facing east (59), at 4th Street: up the walk toward campus | Width of the walk | No picture. Its width is a guess | 14 |
| 52 | **North Garage**<br>`campus/r13509190` | **A** `209,-376` facing east (55), on 9th Street: the round bay at eye level<br>**B** `157,-433` facing east (60), across 9th Street, further north: the front with the stair towers<br>**C** `198,-533` facing south (150), across Elizabeth Street: the north front with the exit<br>**D** `281,-484` facing west (239), across 10th Street: the east side<br>**E** Where the cars drive in, and how they get from the ground to the first deck |  | One photo shows how the walls are made. We repeat that on the 9th, 10th and Elizabeth Street fronts; the bay up close and the way up are guesses | 6 |
| 53 | **Duncan Hall and garages, outside**<br>`campus/w25774763` | **A** `151,267` facing west (238), by the South Garage: the ends of the two bars of Duncan Hall and the block between them<br>**B** `144,275` facing east (58), same walk: the west side of the South Garage with its exit<br>**C** `44,303` facing south-west (174), in the gap by Duncan Hall: the east side of the West Garage |  | Three unseen sides | 12 |
| 54 | **Washburn Hall**<br>`washburn` | `386,149` facing west (238), on 8th Street, at the middle block: the front door |  | We only know a stair door | 10 |
| 55 | **Corporation Yards**<br>`campus/w25790948` | **A** `352,-330` facing north-west (278), on 10th Street: the street side of Yard B<br>**B** `326,-371` facing south-west (184), the corner toward San Fernando Street, with the lean-to along the wall |  | Unseen from 10th Street. It is a work yard, so stay on the sidewalk | 6 |

**Something new or gone?** The survey that gives heights and trees is from 2020. If a building, a fence or a row of trees doesn't match the
game, take a picture of that too.

## The walk

One loop, about 8.9 km without the rooms, starting and ending at Tower Hall. Numbers are from the list above. Short on time? Do only
numbers 1 to 9, and take the posted floor plans in Clark Hall (21), the Event Center (16) and the Interdisciplinary Science Building
(28) on the way. We have no plan of any of them. To split the walk over two days, stop after stop 8 at the Student Union.

1. **Tower Hall and its lawn.** Start on the front lawn, west of the tower.
   - [ ] 3: Tower Hall, outside
   - [ ] 1: Victory Salute statue
   - [ ] 5: Morris Dailey Auditorium, inside Tower Hall
2. **King Library.** Go west to 4th Street. Cross it for the first picture. Go in at the corner of San Fernando Street and leave by the campus doors.
   - [ ] 11: King Library, outside
   - [ ] 7: King Library, inside
3. **San Fernando Street, west half.** Walk past Hugh Gillis Hall to San Fernando Street and turn right.
   - [ ] 25: Hugh Gillis Hall
   - [ ] 46: Gates
   - [ ] 45: Dudley Moorhead Hall, street side
   - [ ] 4: Dudley Moorhead Hall, inside
4. **Administration and Clark Hall.** Turn back into campus between Dudley Moorhead Hall and Administration.
   - [ ] 47: Administration and University Technology Services
   - [ ] 21: Clark Hall
5. **7th Street mall, north end, and Engineering.** Go east to the 7th Street mall. Go through Engineering if it is open, and leave on San Fernando Street.
   - [ ] 10: Engineering, 7th Street side
   - [ ] 49: 7th Street mall, north end
   - [ ] 2: Engineering, inside
   - [ ] 38: Industrial Studies Building, outside
6. **San Fernando Street, east half.** Go east along San Fernando Street to 9th Street, then to 10th Street and back.
   - [ ] 37: Industrial Studies Building, inside
   - [ ] 52: North Garage
   - [ ] 55: Corporation Yards
7. **9th Street Mall, north half.** Go down the 9th Street Mall.
   - [ ] 20: 9th Street Mall
   - [ ] 48: Business Tower, Boccardo and Service Building, outside
   - [ ] 9: Boccardo Business Center and Business Tower, inside
   - [ ] 44: Central Plant
   - [ ] 18: Student Health Center (now "Health Building")
8. **Student Union.** Outside first, then in by the 9th Street doors, down, up, and out by the west doors on the 7th Street mall.
   - [ ] 13: Student Union, outside
   - [ ] 15: Student Union, rooms without a picture
9. **Event Center, Music and Art.** Go down the 7th Street mall. After the arena, go through the gaps on its north side to 9th Street.
   - [ ] 42: Music annex and Art Building, outside
   - [ ] 43: Music Building, back wing
   - [ ] 12: Event Center, outside
   - [ ] 16: Event Center, inside
   - [ ] 35: Art Building and Music Building, inside
10. **Campus Village and the dining hall.** Cross Paseo de San Carlos. Go round by 10th Street, back through the courtyard, then on to 8th Street.
   - [ ] 17: Campus Village B, 10th Street side
   - [ ] 26: Campus Village A, C and 2
   - [ ] 39: Joe West Hall
   - [ ] 27: Dining Commons
   - [ ] 54: Washburn Hall
11. **Recreation Center, fountain and Sweeney Hall.** Go up 8th Street to Paseo de San Carlos and turn left.
   - [ ] 8: Recreation and Aquatic Center, inside
   - [ ] 19: Street furniture with a tape measure
   - [ ] 50: 7th Street mall, at the fountain
   - [ ] 30: Spartan Complex, south side and inside
   - [ ] 23: Sweeney Hall
12. **MacQuarrie Hall, Duncan Hall and the Interdisciplinary Science Building.** Go on west past MacQuarrie Hall, then left between the garage and Duncan Hall.
   - [ ] 29: MacQuarrie Hall, outside
   - [ ] 6: MacQuarrie Hall, inside
   - [ ] 53: Duncan Hall and garages, outside
   - [ ] 14: Duncan Hall, inside
   - [ ] 28: Interdisciplinary Science Building
13. **Uchida Hall and the Spartan Memorial.** Go back up to Paseo de San Carlos and cross it.
   - [ ] 33: Uchida Hall
   - [ ] 24: Spartan Memorial
   - [ ] 31: Old gyms of the Spartan Complex, west end
14. **Washington Square Hall and the Science Building.** Walk to 4th Street, then in again on Paseo de San Antonio.
   - [ ] 51: Paseo de San Antonio
   - [ ] 22: Washington Square Hall and Science Building, inside and court
15. **Back to Tower Hall.** Go east behind the Faculty Offices to the Wellness Center, then left past Central Classroom.
   - [ ] 41: Faculty Offices
   - [ ] 32: Old gyms of the Spartan Complex, north and east sides
   - [ ] 34: Student Wellness Center, outside
   - [ ] 36: Central Classroom Building
   - [ ] 40: Dwight Bentel Hall

## Off the loop

Only if you are there anyway:

- **Hammer Theatre**, on Paseo de San Antonio at 3rd Street: the main lobby from the door. Folder `hammer-theatre`.
- **City Hall Council Wing**, across San Fernando Street: its long south side, from the lane by the garage. Folder `campus/w356876849`.

## What a walk can't settle

- Roofs. They come from the survey.
- Artworks (the arch, the pieces in the library, murals). They belong to the artists. We put a plain stand-in there, so no close-ups are
  needed.
