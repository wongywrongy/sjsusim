# Backdrop: San José around the campus

Everything past the edge of the campus terrain: about 2 km of streets, houses and trees, the downtown towers, and the
hills on the horizon. You look at it; you can't walk on it or bump into it.

## Plug it in

The game loads it as the slot `backdrop` in `src/app/systems.ts`. By hand:

```ts
import { createBackdropSystem } from '../backdrop';
createBackdropSystem()                 // or () => import('../backdrop')
```

Put it after the light and the ground. Options:

| Option | Default | Meaning |
|---|---|---|
| `open` | the terrain grid (`ctx.world.heightfield`) | The rectangle that somebody else draws. The backdrop's ground starts exactly at its edge and follows its heights |
| `rimTrees` | `false` | Also draw trees between the map box and the edge of the terrain grid. Those are in `public/data/trees.json` too, so only for as long as no tree system draws them |
| `hide` | none | Leave parts out: `city`, `trees`, `ground`, `hills`, `lamps` |

`system.ready` settles when it is all in the scene, `system.stats()` gives the numbers, `system.meta()` is `backdrop.json`.
If a file is missing it warns in the console and the game runs without surroundings.

**What it needs from other tracks**

- Light: it uses the light track's sky and haze if the shader names `LC_ON`, `lcSky`, `LC_U_HAZE` and `lcRow` exist
  (`hasSkyPanorama()` in `shader.ts`). If not, it uses `scene.fog`. Renaming them there means changing them here.
- Nature: the ground colours at the seam in `ground.ts` match its yard and road. If those change, compare the seam again.
- Time: `ctx.time.night` turns on windows, street lamps and the lights in the valley.

## Rebuild the data

```
.venv\Scripts\python.exe -I -X utf8 tools/backdrop/fetch.py            # raw files, 83 MB, only what is missing
.venv\Scripts\python.exe -I -X utf8 tools/backdrop/build.py            # writes public/data/backdrop/, under a minute
.venv\Scripts\python.exe -I -X utf8 tools/backdrop/build.py --verify   # builds again, compares every byte
```

The raw files are not in git. `fetch.py` says at the top where each one comes from, and compares what it downloaded with
`raw_files.json`. The game itself needs only `public/data/backdrop/` (1.3 MB). Sources and licenses: `credits/backdrop.md`.

| File in `tools/backdrop/` | Job |
|---|---|
| `bd_city.py` | OSM buildings to boxes and outlines, heights, wall colours, streets, freeways, street exits |
| `towers.json` | Heights and looks of the downtown towers, by hand |
| `bd_ground.py` | Height grid and colour map of the ground |
| `bd_trees.py`, `bd_atlas.py` | Trees from the city's inventory and from the aerial picture; the drawn tree shapes |
| `bd_hills.py` | Hills from elevation data, with a check of seven peaks |

A new `inner` box or a new manifest needs a rebuild: buildings that are in the manifest are left out here.

## How it is drawn

- **City** (`city.ts`, `facade.ts`): one mesh. Most buildings are boxes with a flat, gabled or hipped roof; large and tall
  ones keep their real outline. Windows, floors and doors are drawn by the material. Walls that nobody on campus can see
  are left out.
- **Trees** (`trees.ts`): one picture each that turns to the camera.
- **Ground** (`ground.ts`): a picture of the area, plus a distance map from which the shader draws curbs, sidewalks and
  asphalt sharply near the edge.
- **Hills** (`hills.ts`): a real mesh in real places, drawn first and behind everything (`renderOrder`). Its triangles must
  stay in their far-to-near order.
- **Lamps** (`lamps.ts`): points of light, at night only.
- **Far plane** (`shader.ts`): what lies beyond it is squeezed into the last bit of depth instead of being cut off. That is
  why it also works at `low`, where the camera sees only 1.5 km.
- **Slices** (`slices.ts`): each mesh is sorted by direction from the middle of the campus, so one draw call can cover just
  the arc in view. City and trees are also split into rings by distance.

## Budget

`LEVELS` in `index.ts` sets textures, meshes and rings per quality level. `BUILDING_TRIANGLES`, `TREES` and `LAMPS` in
`tools/backdrop/build.py` set how many things each level gets; the most visible come first. After a change:

```
npx vitest run src/backdrop --silent=false
```

It prints the triangles in view and fails above the backdrop's share in `tools/assets/budgets.json`. It looks from 25
places in the map box, on the ground and on a roof, in 24 directions. It also checks the download, overlaps with the
manifest, the join with the campus terrain, and the peaks. From the outermost corners of the terrain, up to 70 m beyond
the map box, a view can hold about 15 % more than the share.

## Look at it

`/labs/backdrop/` is the real game plus the backdrop. Same parameters as the game (`src/app/README.md`), and:

| Parameter | Meaning |
|---|---|
| `light=real`, `ground=nature` | The real sky and ground instead of the stand-ins |
| `backdrop=0` | Without it, to see what it hides |
| `hide=city,trees,ground,hills,lamps` | Leave parts out |
| `rim=0` | No trees between the map box and the terrain's edge |
| `peaks=1` | Red poles on the seven known summits |

## Known limits

- Building heights are known for the towers and wherever OSM has them. The rest are estimated from type and size.
- Windows, wall colours and most roof shapes are invented, not the real ones.
- Seen from above the map, trees are flat pictures. It is made to be seen from the ground and from roofs.
- Nothing moves out there: no cars, no people.
