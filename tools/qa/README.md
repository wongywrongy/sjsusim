# QA tools

Run everything from the repo root. The shared dev server (http://127.0.0.1:5170) must be up; don't start your own.

## Take several screenshots at once: `shots.mjs`

One Chrome start and one page load for the whole batch, under one GPU lock. It has the same safeguards as
`tools/shot.mjs`: it proves the 4090 renderer, reports console errors and fails on them. The pictures are pixel-identical.

| | first picture | each further picture |
|---|---|---|
| `tools/shot.mjs` | 2.6 s | 2.6 s |
| `tools/qa/shots.mjs`, same page | 2.4 s | **0.07 s** |

**So put all your views in one list.** It queues for the GPU by itself; don't wrap it in `lock-run.mjs`.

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
node tools/qa/shots.mjs views --sheet                             all 12 at 3 times of day: 36 pictures
node tools/qa/shots.mjs views --only tower,statue --times 13      just these, at one hour
```

### Options

`--out DIR` `--base URL` `--only a,b` `--times 13,22` `--size 1280x720` `--wait MS` `--quality low|medium|high`
`--sheet [FILE]` `--json FILE` `--allow-errors` `--strict-views` `--timeout MS`. Per shot: `file`, `name`, `url`, `view`,
`time`, `size`, `wait`, `eval`, `fresh`, `quality`, `allowErrors`. The header of `shots.mjs` explains each one.

Exit codes: 0 ok, 1 console or page errors, 2 usage, 3 not on the 4090, 4 never ready, 5 page didn't load, 75 gave up
waiting for the lock, 124 timeout. One bad shot doesn't stop the others.

A warning "the camera was moved 7 m out of a wall" means your `pos` is inside a building. Pick another spot.
