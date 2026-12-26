# SJSU Campus Walk

A walkable San José State University main campus in the browser. **Unofficial student project. Not affiliated with San José State University.**

Version 1.0: the main campus, the blocks around it, 17 buildings you can enter, day and night, and one game (Dusk Run).
What is good, weak, guessed or untested is in [`docs/STATUS.md`](docs/STATUS.md). How it all works, in plain words: [`docs/HOW_IT_WORKS.md`](docs/HOW_IT_WORKS.md).

## Run it

On a Mac, paste this into the Terminal app.

```
curl -L https://github.com/wongywrongy/sjsusim/archive/refs/heads/main.tar.gz | tar xz
cd sjsusim-main
npm ci
npm run build
npm run preview
```

Then open http://127.0.0.1:4173/ in Chrome. For the benchmark, open http://127.0.0.1:4173/?bench=1.

- You need [Node.js](https://nodejs.org) 22.12 or newer. Git is not needed.
- The download is about 610 MB, and the folder grows to about 1.7 GB.
- `npm run build` took 2 to 3 minutes on a fast PC. A laptop takes longer.
- Don't skip `npm run build`: without it `npm run preview` has nothing to show.
- Leave the Terminal window open while you play. Ctrl+C stops the game.

To change the code, use `npm run world` and then `npm run dev`, and open http://localhost:5173.
Run `npm run world` again after the map or a model changes.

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
