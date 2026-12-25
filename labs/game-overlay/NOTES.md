# Overlay

Play: `/labs/game-overlay/` (`node tools/with-server.mjs -- <command>` starts the server). `?reset=1` forgets everything, `?plate=street` starts at one plate, `?plate=day` at today's, `?day=2026-12-25` picks a day. Space skips a line of a story.

## The loop
A glass plate with a line drawing rises into view. Somewhere, one spot makes the drawing sit exactly on the real campus. Walk, turn, step aside. The lines catch the buildings one by one, turn gold, and the plate clicks shut. For 10 to 25 seconds the year opens around you, drawn in light, and tells one true thing. The plate goes on a shelf and the next one rises.

Six plates, about seven minutes: 1963 whole view, 1970 round piece, 1942 skyline only, 1994 street without what was built later, 1951 shard, 1968. **Ending:** the second step of the podium is empty, and you can stand on it. Then the glass comes back empty: stand still anywhere and it draws *your* view, dated, as a link that a friend has to find. **Tomorrow:** one plate a day, the same for everybody (46 places, 12 facts).

## Fun, and not
- **Fun:** the last three meters. The drawing leans toward the truth, lines light up singly, a small step does a lot, then the click. Also a view from another year: seeing what is *missing*. Best picture: the real statue standing inside the last plate.
- **Not fun:** the walk before it. Three plates are 70 to 160 m away and you mostly follow a light. With gray boxes those three are not recognized but *led to*. A person who knows the campus, and finished buildings, should change that. Not proven.
- The reward is watched, not played. After six plates the verb has shown everything. No tension, no failure.
- No human has played it. Bots measure time, not joy. I have not listened to the sound (synthesized chimes, tested only as events).

## How it teaches itself
The first plate is almost right already, 13 m away and straight ahead: any step moves the lines. If you look the wrong way for 9 to 14 s, light gathers in the rim on the side to turn to, and goes when you are warm. No text explains anything.

## Can it be brute-forced?
Each plate fits on 5 to 11 m² of 305,800 m² walkable, and nowhere else (scan of the whole campus on a 3 m grid). Bots, 20 runs per plate (12 in the last three columns), median search time:

| Plate | from last | Follows features | same, no rim light | Follows only warmth | Random search, 30 min |
|---|---|---|---|---|---|
| 1963 | 13 m | 0:09 | 0:09 | 0:20 | 0 of 12 |
| 1970 | 19 m | 0:12 | 0:13 | 0:59 | 0 of 12 |
| 1942 | 132 m | 1:19 | over 30:00 (5 of 12 found) | over 30:00 (3 of 12) | 0 of 12 |
| 1994 | 43 m | 0:23 | 0:23 | 0:44 | 0 of 12 |
| 1951 | 73 m | 0:48 | 2:49 | 11:51 (8 of 12) | 0 of 12 |
| 1968 | 160 m | 1:09 | 2:42 (11 of 12) | over 30:00 (3 of 12) | 0 of 12 |

All six: 4:01 of searching for the feature follower, plus about 2:35 of stories. The bots play on box buildings. The feature follower is my model of a person, so read it as an estimate.

## Why only SJSU
The plates are these roofs. The 1968 story ends on a real monument whose second step is empty because Peter Norman asked for it. The 1994 plate only fits in the middle of a street that is no longer there. The 1942 gymnasium still stands.

## Needs from other tracks
- **Buildings:** the drawings come from the live scene, so better models make better plates with no work. After big changes run `tools/scan.ts` and `tools/pick-daily.ts` (6 minutes).
- **Everyone:** name scene objects (`trees`, `people`, `furniture`), the hidden camera skips by name.
- **App shell:** a hook to slow the player's step (I wrap `input.poll`); a layer drawn after film effects.
- **Light:** nights in which a roof line can still be seen. **Statue:** keep the second step free of collision, as now.

## Growing into the bigger world
- **How it grows:** plates become the history layer of the open world: found in rooms, given by people, one per place in the city, each with a year in which you can walk around longer. Players add their own by link. Content is a row of data: place, year, what is missing, two lines.
- **What it needs from people, cars and interiors:** interiors most (Morris Dailey, the 1942 gym floor: lines fit even better indoors). People as givers of plates and as crowds of a year. Cars only as period traffic; `core/routes.ts` is the one function that knows where they drive, in the shapes of `public/data/nav/`. The 1994 lanes are written there by hand because no map of today has that street.
- **Still fun without them?** Yes, it runs without them now. But it is a layer, not a backbone: it gives reasons to look closely, not something to do every minute.

## Score: 7 of 10
The click is a real, rare feeling, and it could be nowhere else. It loses points for the led walks, for watching instead of doing, and because nobody but bots has tried it. As the only game of an open world: 5. As its history layer, on top of a game with better moment-to-moment movement: 8.

## Weak or faked
Pasts are line drawings, not reconstructions; buildings without a sourced year stay, drawn faintly. 1963 and 1951 are staged where the view is good: the sources give no exact spot, and the text claims none. The buried car's make is not named. Text says "more than two thousand" for 1942 because sources differ (2,487 and 2,847); 2,487 lines are drawn. Speed City trained on South Campus, outside this map, so no plate claims it here.

## Cost
Lab code 85 KB before gzip, no textures, models or sound files. One hidden picture per plate: 15 to 43 draw calls, once. Past view: 9 to 21 calls, about 200k triangles.

## Sources, all read
- 1963: pcad.lib.washington.edu/building/5633; en.wikipedia.org/wiki/Tower_Hall_(San_Jose_State_University)
- 1970: blogs.sjsu.edu/newsroom/?p=46990; baynature.org, article on the Survival Faire (day differs between them, so "February")
- 1942: blogs.sjsu.edu/newsroom/?p=36666; blogs.sjsu.edu/wsq/?p=4972; www2.sjsu.edu/ha-public-art-tour/public-art/japanese-memorial.php; jamsj.org blog, 2016/01/22
- 1994, and the daily facts 1857, 1871, 1880, 1906, 1909, 1910, 1914, 1924, 1932, 1943, 1954, 1989; Campus Village 2005: sjsu.edu/people/annette.nellen/website/overview.pdf
- 1951, 1952: exhibits.sjsu.edu/s/b4sv/item/3437 and 3439; zinnedproject.org/materials/ross-fred
- 1968: sjsu.edu/ha-public-art-tour/public-art/black-power.php; en.wikipedia.org/wiki/Victory_Salute_(statue); sizes from docs/modeling/black-power-statue.md
- 1903, 1981, 2003, 2006 (libraries): sjsu.edu/people/annette.nellen/website/SJSULibraryHistory.html
- 1969 (union): sjsu.edu/studentunion/about-us/history.php
- 2015, 2019, 2023, oldest building: en.wikipedia.org/wiki/San_Jose_State_University. Campus Village 2, 2016: docs/modeling/campus-village.md
- Downtown towers: en.wikipedia.org/wiki/San_Jose_City_Hall; en.wikipedia.org/wiki/List_of_tallest_buildings_in_San_Jose
