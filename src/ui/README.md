# Menus and HUD

Everything on screen that is not the world: the opening screen, the signs while walking, the pause menu with map, settings, controls and credits. Plain TypeScript and CSS, no framework.

It looks like the campus' own kind of sign: a solid deep green slab at the edge, white Barlow lettering, one apricot dot that means "you are here" or "the value you set". Colors are tokens at the top of `shell.html` and `ui.css`; there is a day and a night set, switched by `:root[data-night]`.

| File | What it is |
|---|---|
| `shell.html` | Canvas and opening screen, inlined into `index.html` so it shows before any script has loaded |
| `ui.ts`, `ui.css` | Class `UI`: what the app shell talks to |
| `hud.ts` | What a game talks to: prompts, messages, map markers and route, limits |
| `settings.ts`, `save.ts` | What the player chose, and the one entry in the browser's storage that keeps it |
| `menu.ts`, `map.ts`, `geo.ts`, `help.ts`, `credits.ts` | The pages of the menu |
| `device.ts` | Which device is in use (keys, pad, touch), and the gamepad's buttons in menus |
| `strings.ts`, `clock.ts`, `dom.ts` | Every word; San José time; small DOM helpers |

## For the app shell: the change from `src/app/ui.ts`

`node labs/ui/tools/patch-app.mjs --list` prints the edits below as exact find and replace pairs. It stops and names the edit if the shell has moved on. `/labs/ui/` runs copies of the shell with these edits in them, and the scripted run below tests those.

**1. `src/app/start.ts`**

```ts
import { UI } from '../ui/ui';                                   // was './ui'

const level: QualityLevel = ui.startQuality(params.quality);     // the URL, else the player's choice, else what suits the device
const settings = { ...QUALITY[level] };                          // a copy: it changes when the player changes the quality

progress: (i, of) => ui.progress(0.8 + (0.2 * i) / of, 'Building the campus\u2026', composed.list[i]!.id),   // plus the id

ui.progress(1, '');
ui.connect({                                                     // new, before ui.loaded()
  ctx,
  input,
  setQuality: (q) => {
    Object.assign(settings, QUALITY[q]);
    ctx.quality = q;
    camera.far = Math.max(camera.far, settings.viewDistance);    // the backdrop chose how to draw the hills when it started
    resize();
  },
  setDate: (d) => {                                              // optional: the light then shows today's sun with "follow the clock"
    for (const sys of running.flatMap((s) => (isSlot(s) ? s.running : [s]))) (sys as { setDate?(day: typeof d): void }).setDate?.(d);
  },
});
ui.onPause = () => {                                             // new
  input.enabled = false;
  input.exitLock();
};
ui.loaded();
```

`ui.onStart`, `input.onLockChange`, `ui.drawStick(input.stick)` every frame, `ui.setHud` and `ui.fatal` stay as they are.

**2. `src/app/slots.ts`** (only for `setDate`): in `Slot` add `readonly running: readonly GameSystem[];`, and in the object `createSlot` returns add `get running() { return running; },`.

**3. `src/player/input.ts`**: two fields, `lookSpeed = 1;` and `invertY = false;`, and in `look()`

```ts
this.setView(this.yaw + dYaw * this.lookSpeed, this.pitch - dPitch * this.lookSpeed * (this.invertY ? -1 : 1));
```

**4. `vite.config.ts`**: the `sjsu:app-shell` plugin reads `src/ui/shell.html` instead of `src/app/shell.html`.

**5. `index.html`**: `theme-color` becomes `#0b2a23`, and so does the background of the `noscript` note. Take `user-scalable=no` out of the viewport line; it stops people from zooming in to read.

**6. Afterwards** delete `src/app/ui.ts` and `src/app/shell.html`. Then `labs/ui/app/` can go too, with `labs/ui/main.ts` importing `../../src/app/start` and `../../src/app/systems`. Check with `URL_PATH=/ node labs/ui/tools/run.mjs`.

Optional: don't call the systems' `step()` while `ui.paused`. In version 1 nothing in the world needs it. A game that must stop with the menu can also ask `hud.paused` itself.

**Pages that lean on the old shell.** These ids are gone: `#loading`, `#bar`, `#loading-label`, `#credits`, `#fatal`, `#fatal-text`. `#view`, `#start`, `#start-action`, `#start-help` and `#hud` still exist, but `#start` is now the button on the sign and not a card over the whole view.

- `labs/game-passing-period/game.ts` fills `#start` with its own sheet (`dressStart`) and shows it again in `restart()`. Its keys M and R also belong to the menus now: call `hud.limit({ map: false })` to get M back; R only counts while an `other` prompt is up.
- `labs/game-dusk-run/` has its own copy of the old markup, and `main.ts` uses its `#start` as a title card. A page without `#open` gets the new opening screen added, so both would show: take the copy out and let the game use `hud`. Its M (mute) needs `hud.limit({ map: false })` as well.
- `labs/game-overlay` should be looked at once after the change.

## `UI`, for the app shell

| Call | Meaning |
|---|---|
| `new UI({ ui, debug })` | `ui`: `on`, `off`, or `auto` (off under automation, so screenshots show the world) |
| `ui.canvas`, `ui.needsStart`, `ui.paused` | The canvas; whether a person has to press start; whether a menu is up |
| `startQuality(fromUrl)` | The level to load |
| `progress(fraction, label, systemId)` | Loading, 0 to 1. The words come from the id. Pressing the button early counts: the walk then starts by itself |
| `connect(app)` | The game runs: settings take effect now and with every change |
| `loaded()` | The world can be walked |
| `onStart(touch)`, `onPause()` | Give the controls to the player; take them away |
| `showStart(true)`, `hideStart()`, `setTouchHints()` | Kept for the old shell. `showStart(true)` opens the pause menu |
| `drawStick(stick)` | Once per frame. Also polls the gamepad for the menus |
| `setHud(text)`, `fatal(message)` | Debug readout; cannot go on |
| `pause(view?)`, `resume()` | Open the menu (`home`, `map`, `settings`, `credits`), close it |

## `hud`, for a game

```ts
import { hud } from '../ui/hud';

const gone = hud.prompt({ id: 'door:w25774831:2', label: 'Open the door' }, () => { wantsDoor = true; });
gone();                                                             // out of reach again
hud.prompt({ id: 'talk:ana', label: 'Talk to Ana', input: 'other' }, onTalk);

hud.message('The library closes in ten minutes.');                  // long enough to read twice, then it goes
const stop = hud.message('Follow the lamps.', { stay: true });

hud.map({
  markers: [{ id: 'goal', x: 108, z: -84, label: 'Study group', sign: '1' }],
  route: [{ points: [[-22, 56], [40, -20], [108, -84]] }],
});
hud.limit({ map: false });     // no map at all; also: you, names, time (the game owns the time of day)
```

- **Prompts** know nothing about doors or bikes. An action is an id, a label and an input: `use` (E, pad X, tap) or `other` (R, pad Y, tap). The sign shows the control of the device in use. If two actions want the same input, the newest has it.
- A callback runs when the key goes down, between two frames. Set a flag and act on it in `step()`.
- Messages wait while a menu is open.
- **Floors.** Markers and route legs may carry `level`, a floor by the id its building uses; `MapSource` in `geo.ts` has the same field. Version 1 draws the outdoors only, so anything with a `level` is left out until there are floor plans to draw it on.

## `settings`, for every track

```ts
import { settings } from '../ui/settings';

settings.on('cameraSway', (on) => ride.setSway(on ? 1 : 0));        // called now and on every change; returns a stop function
settings.volume('steps');                                           // 0 to 1, master included
```

`quality`, `followClock`, `hours`, `fov`, `lookSpeed`, `invertY`, `cameraSway`, `volumes`. Only what the player changed is stored, so a better default reaches everyone else. `cameraSway` starts off when the system asks for reduced motion.

A new **quality** changes the resolution at once. Models, textures and shadows of the other level need the page to load again; the menu says so and offers it, and the player comes back to the same spot.

A `time` in the URL wins over the stored time until the player touches the clock.

## `save`: settings and progress under one key

One entry, `sjsu-campus`: `{ "v": 1, "settings": {}, "progress": { "<game id>": {} } }`.

```ts
import { save } from '../ui/save';

const mine = check(save.progress('first-game'));                    // unknown: check it like any outside data
save.setProgress('first-game', { found: ['w25774831'] });           // plain data, when something was achieved
```

To change a stored shape: raise `VERSION`, append a function to `UPGRADES` that turns the version before into the new one, and keep a file of the old shape in `save.test.ts`. A save of any age then opens. A file from a newer version is read but never written over.

## Words

`setStrings({ start: 'Losgehen', ... }, 'de')` before `new UI(...)`; what is missing stays English. `labs/ui/de.ts` is a complete example. There is no language switch in the menu yet, and building names come from the map data.

The fonts cover Latin and Vietnamese. Other scripts fall back to the system's font.

## Looking and checking

```sh
/labs/ui/                                  the real game with these menus (?plain=1: the shell's quick stand-ins)
/labs/ui/?lab                              one screen over a still picture; then __lab('screen=map&scene=night') in the console

node labs/ui/tools/run.mjs                 plays the game with keys only, touch only and a gamepad, 120 checks
node labs/ui/tools/contrast.mjs            measures every text on every screen on the pixels behind it
node labs/ui/tools/screens.mjs all | node tools/qa/shots.mjs - --out .tmp/ui/shots/all
npx vitest run src/ui
```

The first three take the GPU lock, which starts the dev server by itself.

Generated: the campus plan in `shell.html` (`labs/ui/tools/plan.mjs`), the fonts in `public/ui/fonts/` (`labs/ui/tools/fonts.py`), `labs/ui/app/` (`labs/ui/tools/patch-app.mjs`). The credits screen reads `credits/*.md` at build time; code blocks, file columns and "GENERATED by" lines are left out.
