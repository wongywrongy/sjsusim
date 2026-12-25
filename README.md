# SJSU Campus Walk

A walkable San José State University main campus in the browser. **Unofficial student project. Not affiliated with San José State University.**

Version 1.0: the main campus, the blocks around it, 17 buildings you can enter, day and night, and one game (Dusk Run).
What is good, weak, guessed or untested is in [`docs/STATUS.md`](docs/STATUS.md).

## Run it

You need [Node.js](https://nodejs.org) 22 or newer.

```
npm ci
npm run world
npm run dev
```

Open http://localhost:5173. `npm run world` is only needed the first time and after the map or a model changes.

For a finished build: `npm run build`, then `npm run preview`. The build is about 570 MB.

**The game:** a light burns on Tower Lawn, about 25 steps ahead of where you start. Take it with E, and light the campus lamps before dark.

## Keys

| Key | What it does |
|---|---|
| W A S D and mouse | Walk and look. The arrow keys alone work too |
| Shift, Space | Run, jump |
| E | Take the light, use what the screen offers |
| R | On and off the bike |
| V | See yourself from behind |
| M, Esc | Map, menu (time of day, quality, sound) |

A gamepad and touch work too. The game picks `high` on a strong desktop graphics card, `medium` on a laptop and `low` on a phone.
To force one, add `?quality=medium` to the address.

## Find your way

| | |
|---|---|
| Add a building | [`docs/ADD_A_BUILDING.md`](docs/ADD_A_BUILDING.md) |
| What is inside which building | [`docs/INTERIORS.md`](docs/INTERIORS.md) |
| Photos that would help most | [`docs/CAPTURE_LIST.md`](docs/CAPTURE_LIST.md) |
| To settle before it goes public | [`docs/BEFORE_LAUNCH.md`](docs/BEFORE_LAUNCH.md) |
| Where every map, model, texture and sound comes from | [`CREDITS.md`](CREDITS.md) |
| Why things are the way they are | [`DECISIONS.md`](DECISIONS.md) |

Map data © OpenStreetMap contributors, ODbL.
