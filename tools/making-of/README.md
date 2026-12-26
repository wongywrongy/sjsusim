# Making-of tools

They record how this project is built. Nothing here is part of the game. All results go to `making-of/`, which git ignores. Run everything from the repo root.

| What | Command |
|---|---|
| Start or restart the watcher in the background | `powershell -NoProfile -ExecutionPolicy Bypass -File tools/making-of/start-watch.ps1 -Minutes 600 -CapGB 5` |
| See what it has captured, or stop it | `node tools/making-of/watch.mjs --status` or `--stop` |
| Photograph the game from the fixed cameras (`views.json`) | `node tools/making-of/checkpoint.mjs "facade"` |
| The same for an earlier moment | add `--at 20:32` |
| One picture from anywhere, now or back then | add `--camera "corner=?pos=304,0,-188&look=212,4&fly=1"` |
| One film per camera from all checkpoints | `node tools/making-of/timelapse.mjs` |
| Build the page from `making-of/journal.md` | `node tools/making-of/build-page.mjs` |
| Look at the layers of the running game | `node tools/shot.mjs "http://127.0.0.1:45170/labs/making-of/?cam=tower-hall-air&pass=depth" out.png`, or `/labs/making-of/` under `npm run dev` |
| Lidar pictures, then height maps | `making-of/.venv/Scripts/python.exe tools/making-of/lidar/cloud.py`, then `pictures.py stills`, `orbit`, `web`, `spots`, and `maps.py` |

The options are explained at the top of each script. A checkpoint named `gray-boxes`, `laser-heights`, `facade`, `landmark` or `final` also fills that column of the "same spot" strips; other names can use `--slot`. If `making-of/.venv` is gone, make a new one and install `laspy lazrs numba numpy pillow pyproj scipy`.

**After a merge:** run a checkpoint (it only asks for the graphics card for 12 seconds at a time, so on a busy evening it can end with no pictures; repeat it later with `--at` and the same time), open its `_sheet.jpg`, run the timelapse, add an entry to `journal.md` (open every picture first), build the page and look at it.

| In `making-of/` | |
|---|---|
| `raw/<track>/` | Every version of every picture the agents wrote to `.tmp/<track>/`, named by the time it was made. `log.jsonl` lists them |
| `raw/history.git` | The source every five minutes, apart from the project's own `.git`. `raw/metrics.csv` has the numbers |
| `checkpoints/`, `moments/`, `timelapse/`, `same-spot/` | Fixed cameras, single pictures of the past, films, strips |
| `lidar/`, `heightmaps/` | Point cloud pictures and the orbit video; ground, surface and height as relief and as 16-bit depth |
| `journal.md`, `index.html`, `web/` | The story, the page, and the small pictures the page uses |

**The watcher stops copying at `-CapGB`** (5 by default) and never deletes anything. With 25 agents at work, `raw/` grew by about 2.5 GB an hour.

**Publish only `index.html` and `web/`.** Nobody has checked `raw/`, and `history.git` contains personal details. No picture may contain a reference photo: put `ref` in its file name and the watcher and the page both leave it out.
