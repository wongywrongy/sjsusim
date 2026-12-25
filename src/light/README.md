# Light

Sun, sky, shade, shadows, lamps, haze, exposure and film for the whole game. One system lights every built-in three.js
material, whoever made it. Other tracks add no lights, no fog and no tone mapping of their own.

```ts
import { createLight } from '../light';
createLight()          // in src/app/systems.ts: the FIRST system, in the slot 'light-placeholder'
```

It has to be first: it changes three's shader chunks before the first material is built, and it creates the shadow map
before another system draws a warm-up frame.

Look at it in the lab: `/labs/light/` (the game), `/labs/light/?plain=1` (gray boxes), `&probe=1` (test balls),
`&cost=1` (a counter for draw calls). The twelve standard pictures:
`node tools/qa/shots.mjs labs/light/views.json --out .tmp/light/work --sheet`.

## Time and date

`ctx.time.hours` is what a clock in San José shows, daylight saving included. The day is **22 September 2026** unless
something says otherwise: classes are on, the noon sun stands 53 degrees up, and a bright moon is in the south at 22:00.
`src/ui/clock.ts` uses the same day. On that day the sun rises at 6:56 and sets at 19:04, so 16:18 is mid-afternoon with
the sun 31 degrees up. For the real calendar day use `?date=today` or `light.setDate(today())`; on 24 December the sun
sets at 16:55 and 16:18 is golden.

`sunTimes(date)` gives sunrise, noon and sunset in clock hours. Use it instead of fixed hours for "golden hour" or "dusk".

## URL parameters

| Parameter | Meaning |
|---|---|
| `?date=2026-12-24`, `?date=today` | Calendar day in San José |
| `?clouds=0..2` | Thin clouds: 0 clear, 1 as usual |
| `?ev=-4..4` | Extra exposure in stops |
| `?adapt=0` | Exposure no longer follows the view |
| `?hdr=0`, `?hdr=1` | Picture chain off or on, whatever the quality level says |
| `?lamps=mapped` | Only lamps that are in the map data, no guessed ones |
| `?light=-ambient,-far` | Leave parts out: `ambient`, `reflections`, `far`, `near` (shadows), `haze` |

`createLight({ date, clouds, ev, adapt, guessLamps, level, off })` takes the same things from code; the URL wins.

## Handles for other tracks

| What | How |
|---|---|
| Night, 0 to 1 | `ctx.time.night`. Lamps and lit rooms use their own, slightly earlier curve: `light.daylight().lamps` |
| Another day | `light.setDate({ year, month, day })` |
| Interiors | `light.bias = 1.5` adds stops, eased over a second. The meter knows nothing about rooms and holds still inside a building |
| Lamp positions | `light.lamps`: id, place, color, strength, `source: 'map' \| 'guess'`. Mapped ones come from the nature track's `loadLampLights()`, or from `points.json` without it |
| Something big appeared or left | `light.refreshShadows()`. Streaming needs no call: new geometry is noticed |
| Numbers | `light.stats()` |

### For materials

Use any built-in lit material and leave `lights_fragment_begin`, `lights_fragment_maps`, `emissivemap_fragment` and
`tonemapping_fragment` in place when patching with `onBeforeCompile`. Albedo is plain linear reflectance; don't darken it
for "ambient occlusion" by hand, and don't add a sky color.

- **Lawns and leaves:** set `lcLeafy` (0 to 1) in the fragment shader before `lights_fragment_begin`, inside
  `#ifdef LC_LIT`. Standing blades then catch a low sun that flat ground would miss, and shine less.
- **Baked maps:** one picture in the glTF occlusion slot on the second UV set, with
  R = occlusion, G = share of the sky that is seen, B = light from fixed lamps. It is found by itself; `setBaked(material)`
  does it by hand. B is multiplied by a warm lamp color and fades in with the lamps. Nothing has been baked yet.
- **Windows at night in a GLB:** a material with `"extras": { "night": "windows" }` has its emission faded in with the
  lamps. Glass without that (any material with "glass" in its name) gets lit rooms behind it, made in the shader. Turn
  that off for railings with `"extras": { "rooms": false }`. Keep the name in the far version (`_lod1`), or its windows go
  dark at the distance where it takes over.
- **Generated facades** light their own windows from `ctx.time.night`; the stream system passes it on.
- **Your own ShaderMaterial:** `SHARED_GLSL` and `sharedUniforms()` in `chunks.ts` give the sky lookup and the haze.
  The backdrop track relies on the names `lcSky`, `lcRow` and `LC_U_HAZE`: don't rename them.

## How it works

- **Sun, moon, stars** (`solar.ts`): true positions. Against JPL Horizons on four dates the largest error is 0.013 degrees
  for the sun and 0.02 for the moon (limit 0.5). 275 stars, only those a city sky leaves over.
- **Sky** (`atmosphere.ts`, `sky.ts`): one scattering model gives the dome, the light on the ground and the color of the
  haze, so they always agree. It is drawn into a panorama when the sun moves, which also serves reflections and haze.
  Thin clouds drift with the game's clock: the same hour shows the same sky.
- **Shade** (`maps.ts`, `heightmap.ts`): at load the campus is turned into a height map, and the skyline around each point
  is measured in four directions at several heights. Every point then knows how much sky it sees, what the walls opposite
  and the ground below throw back, and how far away the thing is that shades it.
- **Shadows** (`shadows.ts`): four squares around the player, the two near ones drawn every frame and the two far ones
  only when something changed. Beyond them the height map takes over, all the way to the horizon.
- **Lamps** (`lamps.ts`, `lamp-view.ts`): no three.js lights at all. A small texture says which lamps reach each 8 m square
  and how far each one sees in 64 directions, so light stops at walls. 40 lamps cost the same as 4000.
- **Picture** (`daylight.ts`, `film.ts`, `meter.ts`): brightness follows the hour the way an eye adapts, an exposure meter
  opens up by at most 0.7 stops in shade, and one film curve with dithering ends every shader. On high, `picture.ts` draws
  into a high dynamic range target first and adds occlusion in corners, a slight lens glow and calmer edges.

Units: the noon sun gives a surface that faces it an irradiance of 4. Lamps and windows are fixed values on that scale.

## Cost

| | low | medium | high |
|---|---|---|---|
| Light textures, shadow map included | 11.5 MB | 40.3 MB | 110.8 MB |
| Share in `tools/assets/budgets.json` | 12 MB | 50 MB | 120 MB |
| Screen buffers | none | none | 248 MB at 2560x1440 |
| Shadow map | 1024 (3 tiles of 512) | 2048 (4 of 1024) | 4096 (4 of 2048) |
| Tiles drawn every frame; all of them | 1; every 90 frames | 2; every 120 | 2; every 60 |
| Finest shadow texel | 4.2 cm | 1.9 cm | 1.2 cm |
| Passes per frame after the scene | 0 | 0 | 14 |
| Passes when the sun has moved (every 12 s of game time) | 8 | 9 to 11 | 10 |
| Shadow reads and lamps per pixel | 4 and 4 | 4 and 4 | 9 and 8 |
| Own draw calls: sky, stars, posts, glows | 2 to 5 | 2 to 5, posts again per shadow tile | as medium |
| Whole game, draw calls: lawn 13:00, corner 18:07, lawn 22:00 | 67, 121, 71 | 132, 172, 138 | 205, 267, 210 |
| Whole game, triangles | 290k, 649k, 298k | 631k, 1153k, 677k | 1065k, 1652k, 1110k |

Memory and whole-game counts are read from the running game at 1280x720, 1920x1080 and 2560x1440; the other rows follow
from the settings in `options.ts` and the code. `/labs/light/?cost=1` adds `window.__cost()`, which splits off the light's
share of the calls; it has not been run yet. Nothing here says anything about frame rate on a laptop or a phone.

## Decisions

- One light for all materials through shader chunks, instead of three's lights, environment map and fog.
- Open shade by day is made nearly gray and lifted by a third, as a phone camera does. The sky keeps its color, and after
  sunset the blue comes back.
- After sunset the picture is balanced for lamp light, which makes the evening blue and the lamps nearly white.
- Low and medium draw straight to the canvas with its own anti-aliasing: no post-processing, no blur on leaves and window
  frames. Only high uses the picture chain.
- No package was added, and no texture.

## Limits

- All but 35 lamps are guessed along mapped walks and streets. `?lamps=mapped` shows the difference.
- Lamps throw no shadows of people or trees, only buildings stop their light.
- Shade is as fine as the height map: arcades, balconies and overhangs count as solid, so the ground below them reads the
  air in front. Baked maps and the occlusion on high repair that.
- Light bounces once, and the color of a wall does not tint what stands next to it.
- Lit rooms behind landmark glass are a regular grid of boxes, not the real floor plan.
- Clouds are thin and high only: no overcast, no rain, and they throw no shadows.
- The planets are missing. The moon has no face.
