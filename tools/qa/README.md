# QA tools

Run everything from the repo root.

| I want to | Command |
|---|---|
| check everything and get a report | `node tools/qa/run.mjs`, then open `.tmp/qa/report.md` |
| do the last checks before a release | `node tools/qa/run.mjs --final`, then open `.tmp/qa/final/report.md` |
| take several screenshots | `node tools/qa/shots.mjs list.json --out .tmp/<track> --sheet` |
| look at the 12 fixed viewpoints | `node tools/qa/shots.mjs views --sheet --out .tmp/<track>/views` |
| check my landmark model before it is placed | `node tools/qa/check-models.mjs --only <name> --out .tmp/<track>/qa` |
| look for floating, sunk, flickering or black things | `node tools/qa/check-pictures.mjs --only <view> --times day --out .tmp/<track>/qa` |
| do the same on a lab page that runs the game | `node tools/qa/check-pictures.mjs --page "labs/perf/?hud=0" --out .tmp/<track>/qa` |
| look for loose parts in all generated buildings | `node tools/qa/check-facades.mjs --only "<name>" --out .tmp/<track>/qa` |
| see whether people can walk everywhere | `node tools/qa/player.mjs --out .tmp/<track>/qa` |
| know whether the checks can be trusted | `node tools/qa/selftest.mjs` |

Give `--out` a folder of your own: without it, results go into `.tmp/qa/part`, where the next agent overwrites them.
Everything that opens a browser queues for the GPU by itself, so never wrap these commands in `lock-run.mjs`.

## The full run: `run.mjs`

```
node tools/qa/run.mjs                          everything, about a minute plus waiting for the GPU
node tools/qa/run.mjs --only pictures,views    some parts; the report says what was left out
node tools/qa/run.mjs --final                  before a release, on the build in dist/ (--build makes it first, --site DIR takes
                                               another): player_browser, browsers, sheets, cost, source and models
node tools/qa/run.mjs --site DIR --out DIR     check a finished build; DIR/report.md is its report
```

It builds the game into `.tmp/qa/run/dist` (never into `dist/`) and checks that one copy, so files saved meanwhile change
nothing. Exit code 1 if anything failed or didn't run. The report lists failures and warnings worst first, with links to the pictures, what changed
since the last run, the budgets, and what was not tested. `.tmp/qa/run/summary.json` holds the same for scripts.

| Part | Script | What it looks at | 4090 |
|---|---|---|---|
| `build` | `check-build.mjs` | builds, nothing from `refs/`, the file list is right, total download | |
| `code` | `check-code.mjs` | type errors and failing unit tests, by folder | |
| `views` | `check-views.mjs` | the 12 cameras stand where a person can stand, with a clear view of their subject | |
| `player` | `player.mjs` | a scripted player walks every footpath and pushes into every wall of the campus, in Node, about a million steps | |
| `source` | `compare_source.py` | outlines, heights, ground, paths and trees against OpenStreetMap and the lidar survey | |
| `models` | `check-models.mjs` | each GLB against its footprint, the lidar, the collision outline and `tools/assets/budgets.json`; loose parts that hang in the air | |
| `facades` | `check-facades.mjs` | every generated building, built by the facade kit in Node: loose storeys and rails, walls that end above the ground | |
| `pictures` | `check-pictures.mjs` | 36 pictures; floating, sunk and hanging things, flicker, missing textures, black or blown-out areas, budgets | yes |
| `sheets` | `sheets.mjs` | only with `--final`: the 12 viewpoints at noon, golden hour and night (medium) and golden hour (high), one sheet each | yes |
| `cost` | `cost.mjs` | only with `--final`: `tools/assets/measure-sum.mjs` on the build, against the budgets | yes |
| `player_browser` | `player-browser.mjs` | real keys; runs into walls, trees, cars, masts and furniture; from the street through every door of the five interiors and back; is the drawn ground the ground you stand on? Then `player.mjs` with the walls of the running game | yes |
| `browsers` | `browsers.mjs` | the production build in Chrome, Edge and Firefox at medium and high: errors, a short walk, four views compared, first download. Not Safari | yes |

Each part also works alone, with the same options: `--site DIR` (a finished build, which it serves itself), or `--url BASE`
and `--pub DIR` (default: the shared dev server, which the GPU lock starts by itself, and `public/`), and `--out DIR`. It prints its findings and writes
`<out>/<part>.json`.

**What it can't tell you:** whether it looks real or like San José State, the frame rate (this PC has a 4090), Safari,
phones, and flicker or black areas far from the 12 viewpoints. Open the pictures.

### Can it be trusted? `selftest.mjs`

Copies the finished build to `.tmp/qa/fault/dist`, plants a floating box, a building moved by 5 m, a console error, a
model 5 m off its footprint and a prop without its file, and runs the same command on the copy. Each one has to show up as
a failure that names it, and things that are fine must stay quiet. `check-pictures.mjs --plant` and `player.mjs --plant`
do the same for their own detectors. Run it after changing a check.

### Reading a finding

- "not placed yet": the model is not in the manifest or in `props.json`, so it can only warn. `--only <name>` judges it
  like the finished thing.
- "the survey says": the lidar of 2020. Buildings built later are marked.
- "hangs 0.75 m above what is under it": the piece touches nothing (nothing within 12 cm). The close-up looks at its lower
  edge. One line per building, because one cause usually shows up many times.
- "in the simplified models shown from afar": posts and small parts are left out there on purpose, so this only warns. With
  streaming, only the buildings near a viewpoint are in full detail; the search repeats from up to five places.
- Something that floats on purpose (a balloon, a sign on a wire): set `userData.floats = true` on the object.
- "surfaces fight for the same place": two surfaces closer together than the depth buffer can tell apart. Move one by a
  few centimeters, delete the hidden one, or use `polygonOffset`.

## Take several screenshots at once: `shots.mjs`

One Chrome start and one page load for the whole batch, under one GPU lock. It has the same safeguards as
`tools/shot.mjs`: it proves the 4090 renderer, reports console errors and fails on them. If the campus page has no room left
for the full model of something nearby after many views, the shot gets a warning; `"fresh": true` loads the page again for it.

| | first picture | each further picture |
|---|---|---|
| `tools/shot.mjs` | 2.6 s | 2.6 s |
| `tools/qa/shots.mjs`, same page | 2.4 s | **0.07 s** |

**So put all your views in one list.** It queues for the GPU by itself; don't wrap it in `lock-run.mjs`.

**Waiting jobs share page loads by themselves.** Whoever gets a GPU slot, with this tool or `tools/shot.mjs`, also takes the
pictures of jobs that wait for the same page, for up to 60 s; those jobs then print their usual lines and leave the line. Jobs
with `eval` or `fresh`, and anything wrapped in `lock-run.mjs`, run alone. `SHOT_NO_BATCH=1` switches it off. How long jobs
waited is in `%TEMP%/sjsu-campus-shots/log.jsonl`. The rules are at the top of `lib/batch.mjs`.

### The game, several views

Write `.tmp/<track>/views.json`:

```json
[
  { "file": "tower_front.png", "view": "?pos=-22,56&look=20,2&time=13" },
  { "file": "tower_dusk.png",  "view": "?pos=-22,56&look=20,2&time=17" },
  { "file": "from_above.png",  "view": "?pos=60,420,40&look=0,-80&time=13", "size": "1280x720" }
]
```

```
node tools/qa/shots.mjs .tmp/<track>/views.json --out .tmp/<track> --sheet
```

`view` is the query string the game prints when you press P in `?debug=1`. `pos=x,z` stands on the ground, `pos=x,y,z`
with y above eye height flies, `look` is compass bearing and pitch, `time` is solar hours. `--sheet` adds `_sheet.jpg`,
one labeled overview picture, which is the quickest way to look at everything.

### A lab page

```json
[
  { "file": "brick.png",       "url": "/labs/facade/", "wait": 300 },
  { "file": "brick_close.png", "url": "/labs/facade/", "eval": "window.setCamera('close')" },
  { "file": "palms.png",       "url": "/labs/nature/?scene=palms" }
]
```

Shots with the same `url` share the page, so evals add up. Add `"fresh": true` to a shot that needs a clean load.
A different `url` is a new load (about 1 s). To avoid that, define `window.__shot = async (query) => { ... }` in your
lab: it gets the new query parameters as an object, and the tool stops reloading for changes to the query.

Set `window.__ready = false` in `<head>` and `true` when everything is drawn, as for `shot.mjs`. After each move the tool
waits until no request is running and the counts in `window.__stats` have been stable for 4 frames.

### Without a file

```
echo '[{"file":"a.png","view":"?pos=-22,56&look=20"}]' | node tools/qa/shots.mjs - --out .tmp/<track>
```

(Works in Git Bash and in PowerShell 7.)

### The fixed viewpoints

```
node tools/qa/shots.mjs views --sheet                                 all 12 at 3 times of day: 36 pictures
node tools/qa/shots.mjs views --only tower,statue --times 13          just these, at one hour
node tools/qa/shots.mjs views --only clark --times day,golden,night   the named times: 13:00, 1 h before sunset, 22:00
```

They live in `views.json`: position, direction, the subject, and where the person stands. The list is strict: if a camera
had to be moved out of a wall, the shot fails. After moving one, run `node tools/qa/check-views.mjs --out .tmp/<track>/qa`,
which draws all cameras on a map and measures how much of the picture the subject fills and how much of it is hidden.

### Options

`--out DIR` `--base URL` `--only a,b` `--times 13,22` `--size 1280x720` `--wait MS` `--quality low|medium|high`
`--sheet [FILE]` `--json FILE` `--allow-errors` `--strict-views` `--timeout MS`. Per shot: `file`, `name`, `url`, `view`,
`time`, `size`, `wait`, `eval`, `fresh`, `quality`, `allowErrors`. The header of `shots.mjs` explains each one.

Exit codes: 0 ok, 1 console or page errors, 2 usage, 3 not on the 4090, 4 never ready, 5 page didn't load, 75 gave up
waiting for the lock, 124 timeout. One bad shot doesn't stop the others.

A warning "the camera was moved 7 m out of a wall" means your `pos` is inside a building. Pick another spot. With
`--strict-views`, and always for the fixed viewpoints, it is a failure.
