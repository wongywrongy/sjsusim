# Campus life: detail, crowds and jokes

2026-12-25. Multiplayer is preparation only for now: build everything here so it works solo, keep its state as plain data with
stable ids, and don't connect anything. Performance rules in `LEAN.md` come first and apply to all of this.

## 1. More detail without slowing down

Detail goes where the player's eyes are, in this order: hands' reach (2 m), the room or street corner (10 m), everything else.

- **One corner first.** Take the Student Union entrance and food court to final quality, inside and out. Measure cost, agree on the
  look, then roll it out. No campus-wide pass before that.
- **Up close:** small bevels on edges that catch light, fine relief and roughness on brick, concrete, wood and metal, seams and
  joints at real size. Sharpest textures load only near the player and unload after.
- **Use and age, as shared decals:** gum on paving, scuffs by doors, water stains under sills, tape marks, faded paint, posters
  and staple holes, stickers on poles. One atlas for the whole campus.
- **Real edges between things:** grass into paving, wall into ground, leaves in corners. These break the "game" look the most.
- **Interiors:** ceiling (tiles, vents, sprinklers, lights), walls (outlets, exit signs, boards, clocks, hand sanitizer), floor
  (mats, scuffs, cables), clutter (bags, cups, laptops, jackets on chairs). Kits of instanced pieces, varied by seed. Leave some
  things slightly out of place.
- **Light indoors** does more than textures: baked soft shadow under every table, warm and cool lamps, daylight that falls off.
- Textures and models: CC0 or our own. Reference photos stay reference.

## 2. Crowd: how games do it, and what we do

What we have: 640 people, 13 bodies, seeded walking between 72 doors, a day curve with rushes at class changes, and drawing in one
batch. Keep it. Add three things.

### Smart zones (Game AI Pro 2, chapter 11)

Don't make people smarter. Make **places** smart. A zone is data: position, roles, how many of each, a short timeline, when it
runs. Someone walking by gets a role, plays it and leaves. New life is then a data file, not code.

Examples: food line (order, wait, pick up, sit) / tabling booth / group photo / skate trick with onlookers / study table /
bus stop / two friends meet and hug / someone hunting for an outlet.

### A schedule everybody has

- A person is a seed, a type and a day plan: classes, meals, study, club, home. Where they are at 11:42 can be **looked up**
  without simulating the hours before. Only people near the player are really walking.
- Class changes just before 9:00, 10:30, 12:00, 1:30, 3:00 and 4:30 as today, but **flowing**: doors open, a wave comes out over 3 to 6
  minutes, paths fill, food lines grow at noon, then it goes quiet with benches and lawns in use. Late people run.
- Nights: library and gym busy, paseo thin. Weekends quiet, one event. Finals week: library full, everyone tired. Move-in day.
- Rain: hoods, umbrellas, people under eaves.

### Four levels of effort

| | Who | What they get |
|---|---|---|
| A | nearest 12 | own animation, blended; eyes and head follow; feet meet stairs; reactions; a face |
| B | next 50 | shared clips with offsets, simple avoiding |
| C | far | baked clips, lowest detail, move along paths |
| D | out of sight | a line in the schedule, no work at all |

Move people between levels only when it can't be seen, and never pop someone in or out within view.

### Better animation, cheaply

- Per person: walk speed, stride, posture, lean, offset. No two in step.
- Layers on top of walking: phone, coffee, backpack strap, talking hands, headphones nod. Few clips, many people.
- Starts, stops and turns get their own short clips. Match step length to speed so feet don't slide.
- Groups of 2 to 4 walk together, slow for each other and squeeze to single file. This sells a crowd more than anything else.
- Glance at the player when close or doing something odd. Stare if they jump on a table.

## 3. Classes in session

Rooms fill from the schedule when the player comes near. A lecturer with a few gestures, slides with invented content, students
typing, one asleep, one shopping, one raising a hand. Walk in late and heads turn. Sit down and you get attendance. Empty rooms
between classes have a couple of people eating lunch.

## 4. Student Union food court

Really there, December 2026: Taco Bell, Panda Express, Halal Shack, bb.q Chicken, Burger 408, Japanese Kitchen, Jamba, Starbucks,
Tea Degree, Wild Blue Poke, 7th Street Subs, Paseo Market and Paseo Fresh Deli. Source: https://dineoncampus.com/sjsu/hours-of-operation

Use the same kinds of food with **our own names, signs, colors and layouts**. No real logos, mascots, slogans or copied store
designs. Ideas:

| Kind | Name | Joke |
|---|---|---|
| Tacos | Taco Carillon | a bell rings at every order, nobody looks up |
| Chinese fast food | Wok This Way | the free sample guy knows you've been five times |
| Halal bowls | The Halal Shed | the line is always 40 people |
| Fried chicken | cc.q Chicken | 25 minute wait, worth it |
| Burgers | Burger 404 | item not found |
| Bento | Bento Box Office | orders called like movie titles |
| Coffee | Midterm Roast | every name on a cup is wrong |
| Boba | Tea GPA | sweetness out of 4.0 |
| Poke | Slow Poke | true |
| Subs | 6½ Street Subs | |

Lines, trays, menu boards, order numbers, spills, someone guarding six chairs. Downtown gets the same treatment later: a few
invented storefronts on San Fernando you can enter (taqueria, pho, boba, laundromat, liquor store with a cat).

## 5. The edge of the map

A few blocks past campus the streets get darker and quieter, and the music thins out. Then someone in a hoodie rolls up: "ey, you
wanna buy a bike?" It is **your** bike. Bonk. Black screen, birds, and you wake up on Tower Lawn with a flyer on your chest.

- Bike thieves, always the same small invented crew. Cartoon knockout: no blood, no weapons, no loot lost, back in control in 4 s.
- Two warnings first (streetlights, a friend's text), so it never feels random. Different line every time. A counter in the menu.
- It turns the map border into the best joke in the game. Keep room for variants: runaway rental scooter, light rail horn, geese.
- Not homeless people and not drug users. See section 8.

## 6. Parking enforcement and roadworks

- Officers in an invented uniform (no real badge or patch) who care about nothing but parking. A giant scuffle behind them: they
  are ticketing a scooter. They ticket bikes on lawns, players who stand still for two minutes, and each other.
- Tickets pile up in your bag with worse and worse reasons. They can't be paid: the site is down. Never a chase, never force.
- Roadworks where they really are: the streets by North Garage are being rebuilt for bike lanes. Cones, barriers, plates, a
  flagger, a detour sign that points at another detour sign, one worker and five watching. Tower Hall has facade repairs in real
  life too: at most a little scaffolding on a back corner, since it is our main landmark.
- Source: https://www.sjsu.edu/fdo/our-projects/construction-work.php
- Keep people, cars and the player's paths working around every site.

## 7. Characters

About 70% are ordinary students. The rest are types you recognize by **what they do and carry**.

Mean about habits, majors and life choices, never about looks. **What they say is data:** `public/data/people/lines.json`,
211 lines and 24 exchanges between types (the startup guy pitches the business major, the psych major diagnoses the
couple). Add a line there, not in code.

- Any type can be dealt to any person, so lines never assume who says them. "Guy" and "ABG" are working names; the game never
  shows them.
- A line that was heard is quiet for 10 minutes, for everybody of that type (`src/people/talk.ts`). Nothing new left: they say nothing.
- Lowercase, short, one thought. If a real student wouldn't text it, cut it.

| Type | What you see | First line |
|---|---|---|
| CS major | Squints and shields their eyes outdoors. Asks for your homework right after insulting you. | it's a skill issue / wait can i see your homework |
| Business major | Holds a phone out like a microphone. Whoever stands close is a guest. | we met for three hours / we have a slide |
| Engineering major | A small timer over the head starts when you meet and stops at the word engineer. It has never passed 0:08. | anyway, as an engineer |
| Art major | Stuck in a 3 foot door with a 6 foot sculpture, for an hour so far. People climb around. | it fit going in. i don't want to talk about it |
| Psych major | Stands behind you in every food line and takes notes. Pop psychology only, never a real illness. | you got the combo. who hurt you |
| Nursing major | Asleep standing up. Hold a door or say something nice and the tears start. | i got four hours. i feel amazing. what day is it |
| ABG | Phone to ear, saying "i'm outside" from somewhere that is clearly not outside. Arrives late and defends you against anyone who bumps you. | i'm outside |
| Performative guy | Tote bag, matcha, wired earphones plugged into nothing, a serious novel upside down. The page has not turned in 20 minutes. | i actually only listen to women artists |
| Startup guy | Vest, laptop open while walking. Will pitch you in the bathroom line. | we're like uber, but for sitting |
| LeetCode grinder | Laptop dings. Reads the rejection out loud. Already applying again before the email closes. | oh it's an email / unfortunately / ok applying again |
| Frat pledge | Carries a garden gnome in a baby carrier. Must sit it down first, order for it, and may not say why. Silly only: nothing dangerous, nobody pushed around. | i can't tell you why i have this |
| Situationship couple | Two people, one bench, one argument. A different bench every day. Said by turns, one line each. | so what are we / we're sitting |
| Commuter | Car keys in hand all day. Gets the cancellation email at the classroom door. | drove 90 minutes. parked for 45. class is cancelled |
| Guy who reminds the professor about the homework | Hand goes up at 11:58. The whole room turns at once. Nobody forgives, and nobody sits next to that chair. | professor? / wasn't there homework |
| Gym guy | Gallon jug, sleeves missing, holds doors with one finger, looks for a mirror in every window. | you gonna finish that chicken |
| Club treasurer | Card reader drawn. Can smell an unpaid member across 7th Street. | hey! it's twenty dollars |
| Seventh-year senior | Knows every shortcut and calls professors by first name. The student ID photo is a different person now. | i remember when this was a different fence |
| Parking stalker | In a car, window down, behind you at 2 mph. | you leaving? |
| Scooter menace | A bell, no brakes, no plan. | ding ding. that was the warning |
| Grad TA | Three coffees, 90 ungraded labs, one eye open. | i have 90 labs to grade and they're all the same lab |
| Group project ghost | Waves, walks behind a pillar, is not on the other side of it. | hey!! yeah i'll do my part tonight |
| Freshman | Lanyard, paper map, ten minutes early to the wrong building. | i'm ten minutes early. it's the wrong building. but i'm early |

Library regulars (it is also the city's public library, so all ages): a student living in a nest of blankets on floor 7, a man at
war with the printer, a chess hustler, a corkboard theorist who suspects the elevators, a job interview held far too loudly, a
retired couple who read every newspaper.

Tabling on 7th Street, where it really happens: clubs, dance team, blood drive, credit card with a free shirt, petition, Bible
study with free pizza, club sports. The joke is the **gauntlet**: fake phone calls, sudden interest in the ground, one tabler with
perfect aim. Every table is friendly and equally persistent.

Culture shows up as people enjoying it: dance teams practicing in window reflections, Lunar New Year and Diwali nights, food sales.

## 8. Lines we keep

- Looks and types are dealt **separately and at random**. No type is tied to a race, accent, religion, gender or body.
- Jokes are about habits, not about who someone is. Nobody is the joke for being poor, sick, addicted or foreign.
- No real people, real clubs or real officers.
- Nobody falls from the King Library atrium or any upper floor as a gag. Railings there are solid, with no knockouts or shoving.
  A real tragedy has been reported there.

## 9. Things to do to each other (solo first, multiplayer later)

Every one is an emote or a short shared state, so it stays cheap later. All work on crowd people today.

- Bonk with a rolled-up syllabus: a 2 second ragdoll. Cooldown, and players can switch it off for themselves.
- Carry a sleeping friend. Stack three on one scooter. Fall over for no reason.
- Hand someone your parking ticket. It is theirs now.
- "Can I get in the picture?": everyone nearby has to pose.
- Slow clap. Dramatic exit. Pretend to be on the phone.
- Sit in on a class and answer with total confidence.
- Walk 1 m behind someone for too long and both do the sidewalk dance.

Campus events, one every 10 to 15 minutes, rarely the same: FREE FOOD (stampede), "Canvas is down" (joy, then fear), fire alarm at
the worst moment, squirrel steals a burrito, class cancelled after everyone sat down, someone proposes at the wrong fountain, one
goose.

Keep a phone screen with your tickets, bonks, steals and near misses. That is what people will post.

## 10. Order

1. Performance list in `LEAN.md`.
2. Student Union entrance and food court at final quality: the bar for everything.
3. Smart zones, schedule, levels of effort. Prove it with the noon rush at the food court.
4. Characters, tabling, library regulars, classes.
5. Map edge, parking enforcement, roadworks.
6. Interactions and events.
7. Detail pass over the rest of campus, then a few downtown shops.

Budget: all of this fits inside the present people, interiors and texture limits at `medium`. If it doesn't fit, cut the crowd's
detail before its variety.

## Sources

Smart zones: http://www.gameaipro.com/GameAIPro2/GameAIPro2_Chapter11_Smart_Zones_to_Create_the_Ambience_of_Life.pdf /
Crowd drawing: https://developer.nvidia.com/gpugems/gpugems3/part-i-geometry/chapter-2-animated-crowd-rendering /
Class start times: https://www.sjsu.edu/classes/final-exam-schedule/archive/fall-2025.php /
Tabling: https://www.sjsu.edu/studentunion/services-resources/reserve-space/tabling-spaces.php
