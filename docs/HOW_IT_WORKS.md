# How this game works

For someone who has never made a game. How to start it is in the [README](../README.md).

## The short version

The game is a web page. The browser draws a new picture of the campus many times a second, and each picture is called a **frame**. At 60 frames a second there are 16.7 milliseconds for everything: reading the keys, moving the people, and drawing.

Two parts of the computer share that work:

- **The CPU** decides. Where is the player, who walks where, which buildings are close enough to matter? Then it tells the graphics card what to draw. Each such order is a **draw call**.
- **The GPU**, the graphics card, draws. Every shape is made of **triangles**, and the pictures stuck onto them are **textures**.

They work side by side, so the slower of the two sets the speed. That is why the benchmark says which one it is.

## What happens in one frame

The code is `tick` in `src/app/start.ts` and `runFrame` in `src/app/loop.ts`.

1. **Read the input.** Keys, mouse, touch or gamepad, once.
2. **Move the world in fixed steps.** The world always moves in steps of 1/60 of a second. A slow computer runs several steps in one frame, and a fast screen has frames with none. So walking is equally fast everywhere. Only this part decides things: the player moves, then every system's `step()` runs.
3. **Place the camera** between the last two steps, so movement looks smooth.
4. **Get the picture ready.** Every system's `update()` runs: leaves sway, buildings load or go away, lamps come on.
5. **Draw.** First the shadows, then the scene, then the finish: soft light, colors, smooth edges. Shadows of things that never move are kept from earlier frames.

If frames run long, the game draws the 3D picture with fewer pixels, down to 70 % of the width and height. Text stays sharp.

**A system** is one part of the game, such as trees or sound. All of them are listed in `src/app/systems.ts`. If one breaks, it is switched off and the rest goes on.

## Why the whole campus isn't loaded at once

It would not fit. Close buildings are loaded in full, far ones as simple shapes, and those behind you are dropped again. This is called **streaming**. Trees work the same way: a full tree near you, a lighter one further off, and a flat picture in the distance.

## What each folder does

| Folder | What is in it |
|---|---|
| `src/` | The game itself |
| `public/` | Finished files the game loads: map data, models, textures, sounds |
| `data/` | Map data as downloaded, and our corrections |
| `pipeline/` | Turns `data/` into the map files in `public/data/` (`npm run data`) |
| `blender/` | Scripts that build the models and save them to `public/models/` |
| `labs/` | Test pages, each showing one thing alone |
| `tools/` | Helpers: screenshots, measuring, shrinking files |
| `shared/` | Things everybody agrees on: positions, data formats |
| `docs/` | Notes. [STATUS.md](STATUS.md) says what is good, weak or untested |

`refs/`, `.tmp/` and `making-of/` stay on the owner's PC.

Inside `src/`:

| Folder | What it does |
|---|---|
| `app` | Starts the game and runs every frame |
| `player`, `ride` | Walking, bumping into walls, the camera; the bike |
| `stream` | Loads and drops buildings by distance |
| `facade`, `surfaces` | Builds walls with windows and doors for ordinary buildings; adds grain and dirt to all walls |
| `nature` | Ground, grass, trees, bushes, lamp posts |
| `streets`, `backdrop` | Markings, signals, parked cars; the city and hills far away |
| `light` | Sun, sky, shadows, lamps, colors of the final picture |
| `people` | Your own body and the people on campus |
| `interiors` | Rooms, doors, furniture |
| `audio`, `ui`, `game` | Sound; menus; the mission Dusk Run |
| `corner` | The finer look of the Student Union corner |
| `bench` | The benchmark |

## If you want to change something

- **A position or a height:** `data/overrides/`, then `npm run data`. Files in `public/data/` are generated, and the next run overwrites them.
- **A building's shape:** its folder in `blender/landmarks/`.
- **How something behaves:** its folder in `src/`. Most have a `README.md`.
- **Then check:** `npm run typecheck`, `npm test`, `npm run build`.

## How to read the benchmark

Open the game with `?bench=1`. It walks the same 60 seconds past the five heaviest places, then again with a quarter of the pixels. Leave the window in front until the result appears, then press **Copy as text**. `?bench=10` walks ten laps, which shows whether a laptop slows down as it gets warm.

| Line | What it means | Good on a MacBook Air |
|---|---|---|
| Average fps | Frames a second. More is smoother | 60 |
| Worst 1% | Speed during the slowest hundredth of the frames. A low number here feels like stutter | above 45 |
| Longest frame | The single worst hitch | one short hitch is fine |
| CPU a frame | Time the game's own code needs | well below 16.7 ms |
| GPU a frame | Time the graphics card needs. Some browsers don't tell | well below 16.7 ms |
| Draw calls | Orders to the graphics card. Many of them cost CPU time | 129 to 334 when we last counted |
| Triangles | Shapes drawn, shadows included | 0.5 to 1.1 million when we last counted |
| Texture memory | Pictures held on the graphics card | the benchmark holds the limit at 700 MB |

The sentence at the top names the limit:

- **The GPU is the limit:** fewer pixels made it faster. Simpler materials and fewer leaves on top of each other help.
- **The CPU is the limit:** fewer pixels changed nothing. Fewer draw calls and less work per frame help.
- **The screen is the limit:** the computer was ready in time and waited for the screen. Nothing needs fixing. A 60 Hz screen never shows more than 60.

In the ten-lap run, compare lap 1 with lap 10. If the last laps are clearly slower, the computer got hot.
