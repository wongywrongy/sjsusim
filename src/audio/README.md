# Sound

City, birds, wind, fountains, footsteps, the bike and the menu sounds, on plain Web Audio. **Nobody has listened to it
yet.** Every sound was picked and set by measurement and by its spectrogram. Before trusting any level, run
`npm run dev`, open http://localhost:5173/labs/audio/ and play the three walks at the top.

## Plug it in

```ts
// src/app/systems.ts, anywhere in the list
() => import('../audio'),
```

That is all. It works with whatever else is there:

| If this runs | Sound uses it for | Without it |
|---|---|---|
| `src/nature` | the ground that is drawn, for footsteps; the gusts that move the trees | the surfaces in `paths.json` and `areas.json`; a gust of its own |
| `src/ride` | tires, freewheel, chain, brakes, bumps, falls, from its `RideState` | no bike sounds |
| `src/ui/settings.ts` | the volume sliders (`volumes`) | everything at full |
| `public/data/nav/roads.json` | lanes, directions and signals for passing traffic; not on phones | streets from `paths.json`, the same within half a decibel |

For the bell: `createRideSystem({ onBell: () => sound.bell() })`.

Nothing is fetched before the first click, tap or key. Then comes the engine (a separate chunk), then the map data (0.4 MB
compressed, 0.2 on phones), then each recording the first time it is needed, two at a time. All recordings together are
3.2 MB. Decoded they need far more: 52 MB were in memory after a walk, a bike ride and a visit to 4th Street. Over a target
of 60 MB (30 on phones) the ones nobody has heard for 40 seconds are dropped, so a busy place can stay above it.

## Use it

```ts
import { sound } from '../audio';

sound.play('confirm');                          // a cue; safe at any time, silent before the first click
sound.play('collect', { x: 12, z: -40 });       // the same, heard from a spot in the world
sound.play('count', { pitch: 1.5, volume: 0.6 });
sound.setVolumes({ master: 0.8, steps: 0.5 });  // 0 to 1: master, ambience, places, steps, ride, ui
sound.mute(true);                               // also stops all audio work
sound.hush(0.6);                                // turns the world down behind a menu, not the menu itself; 0 undoes it
```

Cues: `hover tap back open close on off confirm error notice` for menus, `collect checkpoint count go tick win lose` for
games. `GROUP_LABELS` has names for the sliders. The sound pauses by itself while the tab is hidden.

### Cars, bikes and people of other systems

Anything that moves can be heard. Say where it is; the sound track decides which ones play (the loudest 8, 4 on phones),
adds distance, direction, walls in between and the drop in pitch as it goes by.

```ts
sound.add('car:17', 'car', { x, y, z, speed });          // kinds: car, truck, cart, bike, footsteps
sound.move('car:17', car);                               // every step or frame; numbers are copied
sound.add('p:4', 'footsteps', { x, y, z, speed: 1.4, surface: 'brick' });
sound.remove('car:17');
sound.trafficFrom(80);                                   // see below
```

`speed` is in m/s; 0 is a car with its engine running. `surface` takes the names of the ground, the bike or OSM. An
empty list costs nothing, and all of this may be called before there is any sound.

**The switch for real traffic.** Until there are cars, this track makes up single vehicles on the real streets, and
nobody can see them. `sound.trafficFrom(80)` leaves every street nearer than 80 m to your cars, `trafficFrom(Infinity)`
leaves all of them, `trafficFrom(0)` is how it starts. The distant hum always stays.

## How it works

`system.ts` feeds the engine from the game and holds every link to other tracks. `engine.ts` puts the parts together and
runs on any audio context, so the checks render with the code the game uses. It draws random numbers from a seed only.
It changes nothing in the game's state, so it lives in `update()`, not in `step()`.

| File | What it does |
|---|---|
| `places.ts` | What a spot sounds like, on a 10 m grid filled in around the player: the traffic of every street within 260 m (10 dB less behind a building), trees, lawn, open sky, distance to the Union and the library |
| `mix.ts` | **The balance.** Every ambience level in dB, and the curves over the day. Start here to change how something sounds |
| `texture.ts`, `bed.ts` | Holds a sound for as long as it is needed: random stretches that crossfade, never a loop |
| `traffic.ts`, `streets.ts` | Single vehicles: random, in groups the way signals release them |
| `fixtures.ts` | Fountains, pools, roofs, the plant: the loudest 3 play (2 on phones) |
| `birds.ts`, `planes.ts` | Birds in real trees; jets on the approach to the airport |
| `surface.ts`, `steps.ts` | The ground under a foot; a step for every stride, never the same recording twice in a row |
| `ride.ts` | The bike |
| `mover-list.ts`, `movers.ts` | Moving things of other systems: the list as plain data, and what is heard of it |
| `synth.ts`, `made.ts` | Cues, wind past the ears, brake blocks, bricks: made in code, in a worker right after the first click |
| `mixer.ts`, `output.ts` | Volumes and a safety stage; the first click, hidden tabs, mute |
| `bank.ts`, `sounds.gen.ts` | Loading, and the table of recordings (generated) |

## What is real and what is a guess

Where things are comes from the map: streets and their surfaces, fountains, pools, trees, buildings, the central plant,
lawns, terraces. That they make a sound is another question:

- **Fountains.** The university wrote that they were ["officially turned on after being inactive for 3
  years"](https://web.archive.org/web/20210512022906/https://www.sjsu.edu/sustainability/campus-action/water.php), on
  recycled water (page archived in May 2021). Which ones run today, and at what hours, is not known. Here they always run.
- **The central plant** has a [gas turbine and
  chillers](https://web.archive.org/web/20231128193315/https://www.sjsu.edu/sustainability/campus-action/energy.php)
  (page archived in November 2023). The hum is a recording of other compressors.
- **Tower Hall has no chimes here.** A clock with quarter-hour Westminster chimes is described for
  [1949 and 1950](https://www.sjsu.edu/people/annette.nellen/website/traditions.htm), and the Tower Foundation writes of
  ["a clock and chimes"](https://www.sjsu.edu/towerfoundation/who-we-are.php). Neither says they ring today, and the
  [1881 bell](https://calisphere.org/item/59d658dd43749c28273b29e20c3d6d41) was moved to the ground in the 1960s. If they
  do ring, add a recording in `recipes.py` and play it on the quarter hour, the way `planes.ts` plays a jet.
- **Planes** are real: arrivals normally come in [over downtown](https://www.flysanjose.com/south-flow), and there is a
  [curfew](https://www.flysanjose.com/noise/noise-faq) from 23:30 to 6:30. The line, the height and 8 to 12 an hour are
  estimates.
- **Birds** are the twelve kinds most worth hearing among those reported within about 550 m of campus on
  [iNaturalist](https://www.inaturalist.org), weighted by how often. One robin was
  [recorded at SJSU](https://www.inaturalist.org/observations/159294211).
- **Vehicles per hour** are estimates from the class of street, not counts. So are the curves over the day: a weekday in
  term, in late September.
- **Air handlers** are not mapped. Every large occupied building gets one, in the middle of its roof.
- The pool sounds like swimmers by day whether or not it is open.

## Add or change a sound

Recordings must be CC0 or public domain. Sources, cuts and levels are in `labs/audio/tools/recipes.py`.

```
python -I labs/audio/tools/fetch_sources.py       download the originals to .tmp/audio/raw (not needed to play)
python labs/audio/tools/build_sounds.py [--only wind,birds]     writes public/audio, sounds.gen.ts and credits/audio.md
node tools/with-server.mjs -- node labs/audio/tools/render.mjs [walk- layer-]    render scenes to .tmp/audio/renders
node tools/with-server.mjs -- node labs/audio/tools/render.mjs loop- --out .tmp/audio/renders-long
python labs/audio/tools/check_renders.py [--pictures]           peaks, clicks, repeats, loudness between places
node tools/with-server.mjs -- node labs/audio/tools/check_lab.mjs       clicks through the lab, measures that all of it plays
node tools/lock-run.mjs gpu -- node labs/audio/tools/check_game.mjs     the same in the real game
node tools/with-server.mjs -- node labs/audio/tools/check_game.mjs --cpu    the same without the GPU queue: small picture, no trees
npx vitest run src/audio
```

`with-server.mjs` starts the dev server for the command and stops it afterwards; commands that overlap share one. The GPU
lock does that by itself. The renders come from the engine the game uses. Set `PYTHONUTF8=1`. The limits are in `labs/audio/tools/thresholds.json`; they were written before the sounds were tuned.
`/labs/audio/game.html` is the real game with sound added.
