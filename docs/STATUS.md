# Version 1.0: what is done, weak, guessed and untested

As of 2026-12-25. Blunt on purpose. Interiors have their own table in [`INTERIORS.md`](INTERIORS.md).

## Works

- The main campus and the blocks around it, walkable on foot and by bike, day and night.
- 41 buildings modeled by hand from outlines, lidar and public photos. The rest is generated from the map.
- 17 buildings you enter straight from the street: Student Union, King Library, Morris Dailey Auditorium, Event Center, Rec Center,
  and 12 academic buildings with invented rooms.
- 4,679 trees at their surveyed places, shrubs, lamps, signals, markings, parked cars, 640 people on campus.
- Dusk Run: one complete game from taking the light to the finale.
- Keyboard, mouse, gamepad and touch input; map, menu, credits.

## Never tested on the real thing

- **MacBook Air, any phone, Safari.** The 60 and 30 fps targets are unproven. Only the cost per frame is known (below).
- **Nobody has listened to the sound or played Dusk Run.** Both were checked by scripts only.
- Gamepad and touch were tested with simulated input.

## Cost per frame at `medium`, against our own limits

| | Usual | Heaviest | Limit |
|---|---:|---:|---:|
| Draw calls | 191 to 354 | 545 | 600 |
| Triangles | up to 1.74 M | 2.10 M | 1.8 M |
| Textures, MB | 353 to 599 | 600 | 700 |

Over the triangle limit in four places, in the frames that redraw the wide shadow: at the statue (2.10 M), 4th and San Fernando
(2.00 M), inside King Library (1.99 M), 7th Street (1.87 M). If a laptop stutters, look there first.

## Looks weak

- **Trees up close:** palm shade is a soft blob, distant plane trunks are paler than near ones, about ten small trees hang into walks.
- **Garages:** the decks are very dark, North Garage most of all at night.
- **Hedges** show dark diagonal bands at night. A strip of lawn of 0.2 to 0.3 m is left between paving and some seat walls.
- **Walls:** the dirt at their foot hardly shows. Rec Center rooms are flat and too bright at 13:00, and its mirrors don't reflect.
- **People:** 12 looks for 640 people, so you meet doubles. No hands when running, one knee pokes through a skirt.
- **Glass:** rooms behind the windows are invented; trees mirrored in ground-floor glass are blobs.
- Interiors take 9 to 17 seconds to appear after you come near King Library, on a fast PC.

## Guessed or invented

- All rooms in the 12 academic buildings. Only the door, its floor height and the outline are real.
- King Library: where most rooms sit; floors 3 and 7 are repeats; the lower level is missing.
- Rec Center: the upper floor and the inside walls. Morris Dailey: lobby, foyer, rear wall and balcony.
- Student Union: dining and bowling are laid out without a photo. Theater, offices and most meeting rooms are missing.
- MacQuarrie's 59 m side, the music building's back wing, the street sides of the police garage, Industrial Studies and the
  Administration court: no photo found.
- Shrub species, hydrants, how full the garages are, and the two lights at the statue.

## Known faults

- Spartan Memorial: the walk may stop short of the front door.
- Clark Hall: the outside stairs to the second floor can't be climbed.
- The exit of South Garage to San Salvador Street runs into a planting bed.
- One walk lamp stands in San Fernando Street at (68, -245). Two signals past the closed ends of the world have no pole.
- 15 surveyed trees are left out because they would stand in a road; 645 were moved behind the curb.
- Event Center: starting the game on a far arm of the concourse may leave the building unloaded.
- Some people walk through the raised floor of the Student Union's seating area.
- Not started: tier 2 interiors, and models for the Student Health Center, Washburn Hall, Associated Students House, Faculty Offices
  and University Technology Services (they are generated).

## Next three

1. Play it on a MacBook Air, in Safari and on a phone, at `medium`. Everything else depends on that result.
2. Take the first ten photos in [`CAPTURE_LIST.md`](CAPTURE_LIST.md); they replace the most guesses.
3. Build the test block on the Paseo de San Antonio (`data/areas.json`, on hold), to prove the city can grow.
