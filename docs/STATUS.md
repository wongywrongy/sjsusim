# Version 1.0: what is done, weak, guessed and untested

As of 2026-12-25. Blunt on purpose. Interiors have their own table in [`INTERIORS.md`](INTERIORS.md).

## Works

- The main campus and the blocks around it, walkable on foot and by bike, day and night.
- 41 buildings modeled by hand from outlines, lidar and public photos. The rest is generated from the map.
- 17 buildings you enter straight from the street: Student Union, King Library, Morris Dailey Auditorium, Event Center, Rec Center,
  and 12 academic buildings with invented rooms.
- 4,679 trees at their surveyed places, shrubs, lamps, signals, markings, parked cars, 640 people on campus.
- Dusk Run: one complete game, from taking the light to "Campus is awake" and your time.
- Checked on the final build: no console errors in Chrome 159, Edge 159 and Firefox 162 at `medium` and `high`; every key; the way in
  and out of all five large interiors and into the 12 generated lobbies (50 of 50 doors); 281 of 298 footpaths clear for a scripted
  walker; 959 unit tests.
- Outlines match the map within 0.01 m. Heights of the hand-made buildings are typically 0.28 m off the lidar, 73% within 1 m, the
  worst 5.9 m. In the city around campus typically 0.07 m, with one shop near (-349, -337) 43 m off.
- Blind test by an AI agent that had never seen the game: it named all seven landmarks with the lettering blurred, but was only 55% sure of
  Clark Hall and 70% of the Event Center. The Student Union was known by the arch in front of it, not by the building.
- Keyboard, mouse, gamepad and touch input; map, menu, credits.

## Since version 1.0 (in progress)

| Step | Before | Now | Still weak |
|---|---|---|---|
| Tree textures | 181 MB on the graphics card | 66 MB | crowns up close |
| First load at `medium` | 55 MB before walking | 17 MB; a second visit downloads nothing if the host sends cache headers | see the next line |
| Freezes while loading | longest 2.8 s; all of campus in after 93 s on a busy PC | longest 1.1 s; all in after 71 to 82 s | parked cars, streets and the far city still block for a moment |
| Shadows of still things kept between frames | heaviest frame 1.79 M triangles, 489 draws | 1.14 M, 335 draws; about 19 MB more on the graphics card | no time saved at San Carlos and 7th Street yet; a jump still costs one frame of up to 1.79 M |
| Unseen things no longer drawn: player body, paint, far cars and people in shadows; street furniture fades out by size | usual frame 759 to 1,056 thousand triangles at the 5 heaviest views | 691 to 1,003 thousand; 5 to 9 % | no time saved that can be measured here |
| Six tile roofs flat with a normal map | 286 thousand triangles together | 183 thousand; usual frame 0 to 7 % less | a little flatter from a few meters above |
| Campus ground: flat areas merged, lidar noise gone | 229 thousand triangles | 166 thousand; usual frame 4 to 6 % less; walking height within 2 cm of what is drawn, except one curb edge (6.6 cm) | paving still very clean |
| Union terrace ground | bushes and mulch on the steps | clear steps, planted planters, exact curbs | rest fixed in the next line |
| Union corner wear, approved and on for everybody since Dec 26 (`?corner=0` shows the old one) | clean slabs; feet up to 11 cm too high on the south steps | worn lanes, cracks, leaves along walls, four puddles that mirror a still of our own game; feet on the drawn steps. Whole corner off to on: 4 to 7 more draws, 82 to 118 thousand more triangles, textures 562 to 639 MB, 13 MB more to download; time too noisy to tell | worn lanes faint from far; puddles show no people; the ground around it no longer shifts (0.8 mm at most) |
| Worn ground across the whole campus and its sidewalks (`?wear=0` shows the old one): walked lanes from routes between doors, dirt along walls, cracks, 110 puddles, leaves | clean slabs outside the Union corner | +1 draw, 22 MB more on the graphics card, 0.7 MB at the start and about 3.7 MB near the player to download | puddles mirror a made-up skyline; the rim of bare lawn patches is a bit soft |
| Adaptive resolution | always the full picture | a slow machine draws down to 70 % of the pixels | only tried on this PC |
| Interiors: furniture pictures compressed | textures 613 MB at the statue, 539 in the library atrium | 546 and 472 MB; the pictures themselves 22 MB instead of 90, 4.9 MB to download instead of 8.9 | a possible hitch near a door is not measured |
| Texture limit | fixed 700 MB at `medium` | rises to 1,200 MB in steps of 125 after 20 s of steady frames, back to 700 for the session if frames run long; "Texture detail" setting; "Max" (2,000 MB) only by hand | only stucco walls use the room so far |
| Wall textures compressed, small ones first | first load 17 MB; walls the same picture at every texture limit | 15.4 MB before walking; same look, a little crisper at 2 m; above the 700 MB limit stucco loads at 2048 px (8.4 MB more) | brick and concrete gain nothing from larger files, so they stay at 1024 |
| Student Union outside | plain walls and steps | baked walls, steps, rails, clear glass at night; +3 to 4 draws, +10 to 40 thousand triangles, 19.6 MB on the graphics card, 7.7 MB of files | fixed in the next line |
| Student Union concrete | the same boards every 4 m; crosswise boards on the tower ribs | no repeat seen from the fixed cameras, day or night; upright boards; no added draws, triangles or textures; GPU time 1 to 2 ms higher in the test, inside its spread of 2 to 5 ms on a shared PC | thin broken light line along some rib edges |
| Food court | grey room, four generic counters | baked lamp and day light, ten parody places to eat (Taco Belle, Pander Express, Starbukcs and so on), 13.7 MB of files, about 56 MB of textures; whole frame 123 to 234 draws, 0.53 to 0.78 M triangles | from outside by day the glass still reads dark; nobody queues yet |
| Food court glass | dark by day | the lit room shows from outside; more mirror at flat angles; frame time within the noise of a shared PC | at 45 to 55 m the room stands empty for a moment: people stop at 40 to 45 m, the room at 55 m; room and people together cost about 20 draws and 285 to 305 thousand triangles |
| Benchmark, `?bench=1` and `?bench=10` | none | fixed 60 second route in five walks, full and half resolution, says what the limit is; ten laps held memory at 551 to 556 MB. Two pairs of runs on this PC: average fps within 0.2 %, CPU within 3.9 % | the 5 % goal is missed in places: worst 1 % once 7.3 % apart, GPU time once 9.7 %, cause unknown; the same four spots hitch for 40 to 80 ms; never run on a Mac or in Safari |
| New London plane, the default since Dec 26 (`?trees=old` shows the first build) | ball-shaped crowns, one flat green, dull bark; a tree changing detail could flash for one frame | five open crowns, patchy bark, no flash in 28 walks past the far change; leaf layers per pixel 13.6 to 11.8 and 16.9 to 15.6 in two streets; tree textures 67 to 70 MB; tree download 23 to 27 MB | the aim was half the leaf layers and 25 MB, both missed; far version softer and harsher in light and dark; new planes brighter than the old trees next to them |
| New palms (fan, date, clump) and a darker plane green (`?trees=old` shows the first build) | first-build palms; new planes brighter than the trees beside them | the same fronds near, middle and far; plane about 9 % darker; leaf layers per pixel in three streets 11.8, 15.5 and 16.0 (old trees 13.6, 16.9, 17.3); tree textures 67 to 75 MB, tree download 3 MB more | fan palm trunk plain far away and a bit blocky up close; clump palm and tall fan palm not checked while walking past |
| New elm, also used for ash, ginkgo, birch and eucalyptus (`?trees=old` shows the first build) | round crowns, large leaves | the plane method, five shapes with open crowns; tree textures 75.3 to 77.9 MB, draws 17/13/29 (were 17/14/29), leaf layers 11.75/15.60/16.12 (were 11.79/15.52/15.95) | far crowns 25 to 31 % denser than the middle ones at 160 m, coarse leaves on low |
| New mulberry, also used for pear (`?trees=old` shows the first build) | round balls | the plane method, three shapes, one leaf sheet; tree textures 77.9 to 78.8 MB, layers 11.75/15.60/15.11 (were 11.75/15.60/16.12), draws 17/13/30 (were 17/13/29) | one draw more on 7th Street north, three more by the elms; coarse leaves up close on low |
| New oak, also used for olive and camphor | round, solid crowns | the plane method, three shapes; tree textures 78.8 to 81.4 MB, leaf layers 0 to 5 % lower, draws 16/14/31 and 29 by the elms (were 17/13/30 and 30) | small oak a bit pointed; middle models 4.7 to 6.1 thousand triangles (were 2.8); far crown slightly paler at the rim |
| New Chinese pistache | round, solid crowns | the plane method, three umbrella shapes with feathery leaves; tree textures 81.4 to 82.3 MB, leaf layers unchanged, draws 16/14/30 (were 16/14/31) | small shape 6 to 11 % too dark far away; thick foot at 3 m on open lawn |
| New crape myrtle, slimmer trunk feet | one shape of the first build, green only | two shapes with several pale stems, the larger one in flower (18 of 60 on campus); draws 16/14/29 in the three tree views, leaf layers unchanged, tree textures 82.3 to 84.0 MB (limit 87) | beyond 74 m the flowering tree turns solid pink and up to 30 % too bright at noon; magnolia is now the weakest tree |
| Cars, last six types | 9 types in the parking spaces | all 15 types; garage cars drive, steer and blink; South Garage 24 draws, 154 thousand triangles for cars alone; car textures 6.3 MB plus 2.1 MB for each type seen up close, 37.8 at most | small dark spikes in the side windows of 12 types beyond 16 m, fix is built and follows; coupe 31.5 thousand triangles up close |
| Cars far away, doors | side windows and trims broke into black spikes beyond 16 m | clean on all 15 types; the driver's door opens within 12 m; South Garage 30 draws, 157 thousand triangles for cars alone | small spike on the hatch's front bumper, nearly black inside an open door; door tried on 6 of 15 types |
| Car hoods, mods, habits | hoods shut, one extra wheel, one wing | 8 types open their hoods, 2 engines, six-spoke wheel, duck tail, 4 sticker sets, 5 owner habits that show on the car; ten cars with six hoods open 11 draws, 69 thousand triangles, 24 MB of textures | a slit in the open door of 2 types; seven types share one engine; not measured in the real meet yet |
| Cars, proof | one old shape in several colors | 15 types, turntable and 1, 5 and 20 m at noon and night next to the old ones | glass is opaque from about 6 m; black paint hard to read at night |
| South Garage traffic, first part | fixed parked cars | cars come in, park and leave by schedule, 12 driving at most; full day in the test: 1,152 parked, 1,652 left, 0 overlaps, 0 people hit | longest wait 201 s in a rush queue, 214 s with somebody standing in the aisle; 132 of 2,108 bays out of reach; no visible drivers yet; street signals ignored; fill curve is an estimate |
| South Garage, life in it | nobody in the cars, nobody getting out, street signals ignored | real campus people drive the nearest two cars, a simple shape the rest; doors open; follow, two for one space, circling, several goes, roof, over the line, lunch, phone, late, lost car, wrong floor; officer with tickets; signals kept; 0 overlaps, no car appears or vanishes in view; queue behind a blocked aisle 44 s at most (was 180) | **known bug: somebody standing for hours in the turn at the east end of the top aisle jams the whole garage, no car can leave; the test tried 14 other spots for five minutes each; fix in work**; elsewhere the longest waits are 313 s (noon queue at one ramp with somebody in the way) and 222 s (only way down blocked); 266 and 281 draws in the two views toward campus, half of it campus buildings |
| Noon rush at the food court | an empty room | zones, schedule and moves are data: 68 people at 10:00, 348 at 11:55, 235 at 12:15, 122 at 14:00; no twins in one line or at one table; at 11:55 +5 to 8 draws, +114 to 126 thousand triangles, 9 MB of textures | people cost 1.24 ms of CPU a step at a quarter of this PC's speed, the aim was 1; far bodies rough; straps poke through shirts; backpacks jump to the chair as people sit |
| South Garage lights (shown to the owner, no corrections yet) | flat grey decks, black at night | baked lamps and daylight, level signs, only the visible floors drawn; +1 to +4 draws, 4.0 MB to download, about 12 MB on the graphics card; one walk from the street over all ramps to the roof and down the stairs, feet on the deck everywhere | floor light a little blotchy; the 7th Street exit crosses a planting bed; the passage under the police building is dark |
| South Garage exits and the seat walls by Central Classroom | the 7th Street gate opened onto a planting bed, asphalt came through the floor at San Salvador, a strip of grass in front of the seat walls | a driveway to 7th Street, a clean floor, paving up to the walls; 72 more ground triangles, 14 fewer plants | ragged asphalt edge and a step of up to 17 cm at both gates |
| Ground beside and inside buildings with rooms | the lawn was cut away over a rough outline: the Spartan Complex courtyard had no ground and strips were missing beside other buildings | cut only under the footprint and the ground floor rooms, courtyards keep their ground; index file 60 to 75 KB, same draw calls | under an unmodelled part of a building there is still nothing, nobody can stand there |
| Brick on generated buildings (Washburn Hall, Central Plant, some shops) | a photo of an old, crumbling wall with 7.9 cm courses, bright orange | our own baked brick with 6.8 cm courses and clean joints, a calmer red; 0.3 MB less to download, same memory | Washburn still lacks its thin roof slab and the cream panels between windows |
| People on the Student Union lower level, in The Bookstork and Paseo Freshish | empty | 1,526 visits a day, staff at every counter; pool room 57 thousand triangles and 3 draws, bookstore till 6 thousand and 2, on top of the shared crowd | no line seen at the tills |
| Union lower level and bookstore leftovers | bowling entrance 229 draws, 768 thousand triangles; plain carpet; one picture on all screens; 13 seats nobody could reach | 16 draws, 182 thousand (22 and 246 with people): the campus behind closed walls is not drawn; maze carpet, five own screen pictures, fuller racks, every seat can be reached | up to 150 draws while buildings load, short peaks when the sun shadow is redrawn; bookstore stair view still 241 draws |
| King Library regulars on floors 1, 7 and 8 | empty | 501 visits a day; 9 to 22 thousand triangles and 2 draws a view on top of the shared crowd | floor 8 looks sparse, bare walls |
| Club tables on the paseo | none | 8 invented clubs, open 9:40 to 15:25; 1 draw plus its shadow, 36 thousand triangles of people along the row | people squeeze past each other at the busiest tables |
| People keep to the right | class changes walked through each other, worst 0.03 m | at most 16 close samples per change in the homework class, worst 0.12 m; the rule holds in all rooms | the club row is the tightest place, worst 0.01 m |
| Parked cars | old simple shapes; South Garage 2 draws, 112 thousand triangles of cars | 9 new types on all 4,034 spaces; cars and people together at noon: South Garage 28 draws and 156 thousand triangles, San Carlos and 7th 11 and 87 thousand (limit 100 and 300); about 35 MB of textures | a fine sawtooth on the side crease in low sun within 2 m; 6 types to come |
| Bike sellers at the map edge, parking tickets, roadworks by North Garage, a "Your record" page | none | all three play; 12 to 36 thousand triangles, 1 to 2 draws each | on the east side only one walkway gets close enough to meet the bike sellers |
| Funny interactions and events | none | 7 things to do with E, sidewalk dance, near misses on the bike, sitting in on a class; 7 events, one every 10 to 15 minutes; people 194 thousand triangles at the free food table | no sound; the player's own body does not clap, phone or sit; carrying a friend and three on a scooter not built; not measured together with cars |
| One student in the new look, only at `/labs/people-next/` (shown to the owner, no corrections yet) | smooth plastic skin, painted hair, tight clothes | pores, hair cards, baked cloth folds, a real backpack; 20,219 / 6,251 / 2,103 / 534 triangles, 2 draws, 7.8 MB to download, about 11 MB on the graphics card | the version beyond 40 m has no backpack and a plain head; hands a bit spread; not in the game yet |
| New look in the game, first step | lab only | 10 % of the people on campus have it, at most 3 at once in full quality; food court at noon, people only: hall 5 to 10 draws, 132 to 196 thousand triangles (most of that is a higher limit for bodies of the old look), with cars 27 draws and 258 thousand; textures 54.0 to 63.8 MB, about 4.4 MB more to download; `?people=old` for the old look | one young man in a hoodie; textures over the 60 MB for people and cars until the old crowd is replaced; fingertips through phone and table; folded nap pose; low and high presets not looked at |
| Baked brick and roof tiles on Tower Hall, Dwight Bentel Hall and Washington Square Hall (`?sheets=0` shows the old ones) | clean bricks with drawn joints, bright orange tiles with a repeat | worn bricks with real mortar, rounded tiles in mixed red-brown, no repeat; no added draws, 2.8 MB on the graphics card per sheet; GPU and CPU time the same within the error at five views | the brick is only a small step; the other halls still have the old walls |
| Rear drive coupe, only at `/labs/cars/` | one plain hatchback shape for most cars | own design with cabin, lamps, brakes, plates, three rims, wing, lips, wraps, dents and dirt; about 33,700 / 12,600 / 4,300 / 1,000 triangles; 9.4 MB to download, 6 MB of it shared by all 15 types, 2 MB on the graphics card per type on top of the shared sheets | headlamps glow but don't light the road; wheels are plain discs in the farthest version; not parked in the game yet |
| Compact crossover and one shared car builder that makes a car from numbers; only at `/labs/cars/` | coupe only, with tires, hubs and discs inside out | two finished types with 4 levels each; crossover about 36 thousand triangles up close; 1.5 MB of model plus 2.1 MB of surface detail each; only the lighter levels load at first | headlamps do not light the road; hairline cracks at some window seals; not parked in the game yet |
| King Library floor 8 rebuilt from a tour video: desks with end panels, one lamp each, honey wood, dark ceiling over the shelves, the glass corner with loose tables | long lamp tables with a divider, white walls where there is glass, red wood; 240 kB | same camera spots line up with the video within a few pixels in the reading room; every seat can be reached; 14,349 triangles, 276 kB | the outside glass has more bars than the real one, so bars show double; study rooms' place, the east half and the south side are guesses; no warm pool of light on the desks |
| Characters with habits: 20 kinds of student (majors, a pledge, a couple who are not a couple, a commuter, the homework reminder) with 17 scenes, props and talk to each other | anonymous walkers and one-line jokes | types meet at benches, doors and the Union terrace; no line repeats within 10 minutes; types never tied to looks; 0.95 to 1.08 ms drawing in the food court, step 0.82 to 0.86 ms at 4x, people textures 31.5 to 44.5 MB | the homework class walks through each other on arrival; parking stalker and scooter menace wait for vehicles; faces and hair are still the simple ones |
| Classes in session: 24 rooms in 12 academic buildings, 18 to 29 people each from their daily plans, somebody teaching with slides, notes, naps and latecomers | empty classrooms | a full class costs 113 thousand triangles in 2 draws plus 1 for the slide; 1.7 MB more textures | neighbours sometimes look alike; you cannot sit down yet; time per step on a slow computer still to be measured |
| Student Union lower level after a vlog: 14 lanes, waiting seats, shoe desk, snack room with the yellow corner, 8 pool tables, a view into the coffee shop | invented rooms without a photo | same camera spots as the video; lanes view 120 to 126 draws, 510k to 534k triangles; pool room 144 to 141 draws; from the entrance 129 to 221 draws, 536k to 747k; download +0.22 MB; every seat can be walked to (`npx tsx labs/interiors/reach.ts`, 5 s) | the entrance view costs more; carpet has stripes, not the real maze; all wall screens show one picture; kitchen and coffee shop sizes are guesses |
| Rec Center after a tour video: smooth climbing wall and boulder, dotted wall, dark rubber floor, navy track, curtain, net and scoreboards in the gym, stone boards at the entrance | faceted grey wall on a wood floor, bright blue track, empty gym | same draws in five views (129 to 172), 9 to 12 thousand triangles more (469 to 569 thousand) | teal bands brighter and wood paler than in the video; no slanted columns by the track; the multi-activity court has no scoreboard |
| Student Union bookstore ("The Bookstork") after the tour video | one shut room of shelves behind glass | walkable, 18 x 43 m with a stair to a textbook room; front view 133 to 136 draws, 558 to 618 thousand triangles; about 0.6 MB more to download | fewer clothes than in the video, textbook room invented |
| Student Union market ("Paseo Freshish") after the tour video, a room of its own | dark coffee nook; 211 draws, 687 thousand triangles from the opening | 210 draws, 698 thousand; about 0.4 MB more to download | place in the building is a guess; narrower than in the video; the food court light was not baked again |
| Student Union lower atrium after the tour video | bare white wall; 217 draws, 729 thousand triangles | benches, our own paintings, blue recess; 213 draws, 741 thousand | walkway narrower than the real one, so the lift hides the recess from the spot in the video |

## Never tested on the real thing

- **MacBook Air, any phone, Safari.** The 60 and 30 fps targets are unproven. Only the cost per frame is known (below).
- **No person has listened to the sound or played Dusk Run.** A script played it to the end.
- The same blind test did not understand Dusk Run. It has said what to do on screen since then, and nobody new has tried it.
- Gamepad and touch were tested with simulated input.

## Cost per frame at `medium`, against our own limits

Measured on Dec 25 with `measure-sum.mjs` at 17 fixed viewpoints, 1920 x 1080, commit `294aa0f`, all passes counted.

| | Version 1.0, usual | Now, usual | Version 1.0, heaviest | Now, heaviest | Limit |
|---|---:|---:|---:|---:|---:|
| Draw calls | 200 to 357 | 129 to 292 | 545 | 334 | 600 |
| Triangles | up to 1.74 M | 0.51 to 0.99 M | 2.10 M | 1.14 M | 1.8 M |
| Textures, MB | 353 to 599 | 345 to 564 | 600 | 564 | 700 at the start, 1,200 later |
| Geometry, MB | not listed | 56 to 120 | not listed | 137 (on the way) | 350 |

Heaviest view: 4th and San Fernando. "Heaviest" is standing still; one frame after a jump across the map still costs up to 1.79 M. These are
counts, not speed. **How fast it runs on a laptop is unknown** until the benchmark (`?bench=1`) has run on a MacBook.

Loading: 15.4 MB before you can walk (55 MB before the evening of Dec 25). On the busy build PC the game was ready after 14 s in Chrome. Firefox
took 71 to 81 s in version 1.0 and hasn't been measured since.

## Looks weak

- **Trees up close:** palm shade is a soft blob, distant plane trunks are paler than near ones, about ten small trees hang into walks.
- **Garages:** the decks are very dark, North Garage most of all at night.
- **Hedges** show dark diagonal bands at night. A strip of lawn of 0.2 to 0.3 m is left between paving and some seat walls.
- **Walls:** the dirt at their foot hardly shows. Rec Center rooms are flat and too bright at 13:00, and its mirrors don't reflect.
- **People:** 12 looks for 640 people, so you meet doubles. No hands when running, one knee pokes through a skirt.
- **Glass:** rooms behind the windows are invented; trees mirrored in ground-floor glass are blobs.
- **Lobbies:** a flat dark shape stands beside the armchair in Engineering, a small one in Washington Square Hall; cause not found. Clark
  Hall's doorway is blown out to white from inside.
- Interiors take 9 to 17 seconds to appear after you come near King Library, on a fast PC.

## Guessed or invented

- All rooms in the 12 academic buildings. Only the door, its floor height and the outline are real.
- King Library: where most rooms sit; floors 3 and 7 are repeats; the lower level is missing.
- Rec Center: the upper floor and the inside walls. Morris Dailey: lobby, foyer, rear wall and balcony.
- Student Union: the dining hall is laid out without a photo. Theater, offices and most meeting rooms are missing.
- MacQuarrie's 59 m side, the music building's back wing, the street sides of the police garage, Industrial Studies and the
  Administration court: no photo found.
- Shrub species, hydrants, how full the garages are, and the two lights at the statue.

## Known faults

- The first screen doesn't list E (use) and R (bike); the game shows them when you need them.
- If memory is full and every frame takes over 80 ms, streaming can fetch and drop the same model forever. Seen in a simulation only.
- Spartan Memorial: the walk may stop short of the front door.
- Clark Hall: the outside stairs to the second floor can't be climbed.
- The exit of South Garage to San Salvador Street runs into a planting bed.
- One walk lamp stands in San Fernando Street at (68, -245). Two signals past the closed ends of the world have no pole.
- 15 surveyed trees are left out because they would stand in a road; 645 were moved behind the curb.
- Event Center: starting the game on a far arm of the concourse may leave the building unloaded.
- Some people walk through the raised floor of the Student Union's seating area.
- Not started: tier 2 interiors, and models for the Student Health Center, Washburn Hall, Associated Students House, Faculty Offices
  and University Technology Services (they are generated).

## Waiting for the owner

1. The benchmark on a MacBook Air (steps in the README). The new plane tree is in, so it can run now. No more optimizing before that result.
2. Later: approval of the rear drive coupe, of the first student and of the lights in South Garage, each as soon as it is ready.

Approved on Dec 26: the London plane tree, the Student Union corner, the mixed red-brown roof tiles, the 15 car outlines.

Order of all work: "What we are building now" in `CLAUDE.md`. Photos that would replace the most guesses: [`CAPTURE_LIST.md`](CAPTURE_LIST.md).
