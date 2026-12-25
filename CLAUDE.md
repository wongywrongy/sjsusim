# SJSU campus: rules for every agent

The brief is `SWARM_PROMPT.md`. Read it. This file holds the shared rules, the commands and the checks.
Repo root is this folder. Use absolute paths; the shell may start elsewhere.

## Shared rules (lead-owned; ask the lead to change them)

- **Coordinates.** Meters. Origin at Tower Hall (37.3352426, -121.8832480). +X east, +Y up, -Z north.
  The only lat/lon conversion is `shared/coords.py` (`to_local`). It runs in the data pipeline. Game files ship in meters; game code never converts.
- **Shared types.** `shared/types.ts` is the contract between tracks: manifest, data files, app systems, facade output. Don't fork it. Need a change? Say so in your report.
- **Manifest.** `public/data/manifest.json`, generated. One entry per building, keyed by OSM ID with a type prefix (`w25774628`, `r22496`). Hand edits go in `data/overrides/buildings.json`, never in generated files. If an entry has `model.path`, that GLB replaces the generated building.
- **GLB contract.** Meters, +Y up, -Z north, +X east. The GLB origin sits at the entry's `anchor` (footprint centroid, on the ground). In Blender author with +X east, +Y north, +Z up and export +Y up.
- **Repeatable data.** `npm run data` turns raw data into game files. Same input, same bytes: sorted keys, fixed rounding (`coords.r`), seeded randomness, no timestamps. Never edit generated files by hand. `data/raw/` is read-only; new raw downloads get a new file there plus a credit.
- **Folders.** Write only inside your own folders (table below). Read anything.
- **Git.** Only the lead runs git. Don't commit, stash, checkout or reset.
- **npm.** Add packages only with `node tools/lock-run.mjs npm -- npm install <pkg>`.
- **GPU. One agent at a time.** Every Cycles render or bake and every browser screenshot runs through the lock:
  `node tools/lock-run.mjs gpu -- <command>`. Blender scripts enable only the OptiX device named "NVIDIA GeForce RTX 4090". Screenshots use `tools/shot.mjs`, which fails if WebGL isn't on the 4090. Keep each GPU job short and release the lock.
- **Performance.** Never judge frame rate on the 4090. The target is a MacBook Air at 1080p medium and a recent phone. Report draw calls, triangles, texture memory and download bytes instead.
- **Light baking.** Not until the lead marks a building `shapeFinal`. Bake only what holds at any hour: occlusion and sky visibility, plus a separate lamp layer that fades in at night. Sun and sky stay live.
- **Sources.**
  - Never open, copy or port UW Simulator.
  - Nothing extracted from Google Maps, Street View or Google 3D Tiles.
  - `refs/` is look-only. Never commit, ship, texture from or scan from it. The build fails if a file from `refs/` appears in it.
  - No SJSU logos, seals or mascot art.
  - Textures, models and sounds: CC0 or public domain only, unless the lead agrees. Add each one to `credits/<your-track>.md` with name, author, license and URL.
  - Don't spend money. No paid or credit-metered tools (Firecrawl, Higgsfield, TinyFish). Use WebSearch and plain downloads.
- **Decisions.** Decide, don't ask. List your decisions as one-liners in your final report; the lead keeps `DECISIONS.md`.

## Folder ownership

| Track | Folders |
|---|---|
| Lead | `shared/`, `CLAUDE.md`, `DECISIONS.md`, `CREDITS.md`, `tools/lock-run.mjs`, `tools/blender.mjs`, `data/overrides/` |
| Geodata | `pipeline/`, `data/` (not `raw/` edits, not `overrides/`), `public/data/`, `.venv/`, `credits/geodata.md` |
| App shell | `src/app/`, `src/player/`, `index.html`, `vite.config.ts`, `tsconfig.json`, `tools/shot.mjs`, `tools/check-refs-leak.mjs`, `package.json` scripts, `credits/app.md` |
| Landmarks | `blender/lib/`, `blender/landmarks/`, `public/models/landmarks/`, `credits/landmarks.md` |
| Facade kit | `src/facade/`, `labs/facade/`, `public/textures/facade/`, `credits/facade.md` |
| Nature and ground | `src/nature/`, `labs/nature/`, `blender/nature/`, `public/models/nature/`, `public/textures/nature/`, `credits/nature.md` |
| References | `docs/modeling/`, `refs/`, `tools/fetch_refs.py` |
| Recorder | `making-of/` (local only, ignored by git), `tools/making-of/`, `labs/making-of/` |

Scratch files go in `.tmp/<track>/` (ignored by git).

**The build is being recorded.** Images written to `.tmp/<track>/` are archived automatically for a behind-the-scenes piece, so name them for what they show and don't worry about overwriting them. Put `ref` in the file name of any picture that contains a reference photo, so it stays out of the record.

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | Dev server on http://localhost:5173 (lab pages at `/labs/<track>/`) |
| `npm run build` | Production build into `dist/`, then the `refs/` leak check |
| `npm run data` | Raw data to game files (`python pipeline/run.py`) |
| `npm run typecheck` / `npm test` | TypeScript and unit tests |
| `node tools/lock-run.mjs gpu -- <cmd>` | Run a command while holding the GPU lock |
| `node tools/blender.mjs <script.py> [-- args]` | Blender 5.3 headless. Add `--gpu` to take the GPU lock |
| `node tools/shot.mjs <url> <out.png> [--size 1920x1080] [--wait ms]` | Screenshot on the 4090, under the GPU lock |

## Checks, every round

1. `npm run typecheck`, `npm test` and `npm run build` pass. No console errors in the browser.
2. Screenshot your work and open the PNG. Look for floating objects, buried doors, flicker, visible tiling, wrong scale and dead areas. Passing tests is not proof it looks right.
3. Compare positions and heights against the source data and report the errors.
4. Report budgets (draw calls, triangles, texture MB, download MB), not 4090 frame rates.

## This machine

- Windows 11, Git Bash and PowerShell. Node 22, Python 3.13, Blender 5.3.1 at `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`.
- GPUs: RTX 4090 (use it, through the lock) and a weak AMD integrated adapter.
- Python: open files with `encoding="utf-8"` and run with `PYTHONUTF8=1`. The console is cp1252.
- Blender 5.3 API may differ from what you remember. Check operator properties in Blender itself before relying on them.

## Final report from each agent

Short: what you built, how to run it, what you verified and how, what is weak or faked, your decisions as one-liners, and what you need from the lead or another track.
