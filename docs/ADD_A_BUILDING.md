# Replace a building with your own model

Most buildings in the game are generated: a program draws them from their outline, their height and a short description.
You can swap any of them for a model you made by hand.

The short version:

1. Put `my_building.glb` in `public/models/landmarks/`.
2. Add one entry to `data/overrides/buildings.json`.
3. Run `npm run data`.

You need no code. The rest of this page is how to make a model that fits, and how to check it. The example is the
**Faculty Offices**, building `w25774806`.

## Before you start (once)

- [Node.js](https://nodejs.org/) 22 and [Python](https://www.python.org/) 3.12 or newer.
- In the project folder (the one with `package.json`):

  ```
  npm install
  python -m venv .venv
  .venv/Scripts/python -m pip install -r pipeline/requirements.txt
  ```

  On a Mac the last line starts with `.venv/bin/python`. This puts the Python packages in the folder `.venv`. The step that moves
  the bushes around your building needs them.
- [Blender](https://www.blender.org/), or any other program that exports GLB files. The steps below were tested with Blender 5.3.
  In another program: in the finished GLB +X is east, +Y is up, -Z is north, and (0, 0, 0) is the building's `anchor` in
  `public/data/manifest.json`, at ground level.

## 1. Find the building's id

The id is the building's number in OpenStreetMap with a letter in front: `w` for a way, `r` for a relation.

Open [openstreetmap.org](https://www.openstreetmap.org/#map=18/37.3352/-121.8832), right-click the building, choose
"Query features" and click the building in the list. The address then ends in `/way/25774806`, so the id is `w25774806`. For
`/relation/22496` it is `r22496`. A few buildings that OpenStreetMap lacks start with `ovf`; they work the same way.

Or list the campus buildings that have no model of their own yet:

```
node -e "for (const b of JSON.parse(fs.readFileSync('public/data/manifest.json')).buildings) if (b.campus && !b.model) console.log(b.id, b.name ?? '(no name)')"
```

## 2. Make the model

Start from the real outline, so your model lands in the right place. In Blender, open the **Scripting** tab, press **New**, paste
this, change the first two lines and press **Run** (the triangle):

```python
REPO = r"C:\path\to\sjsu-campus"  # the folder with package.json
ID = "w25774806"                  # your building

import bpy, bmesh, json

with open(REPO + "/public/data/manifest.json", encoding="utf-8") as f:
    b = next(b for b in json.load(f)["buildings"] if b["id"] == ID)
ax, _, az = b["anchor"]

def block(name, outline, bottom, top):
    bm = bmesh.new()
    for ring in [outline["outer"], *outline.get("holes", [])]:
        v = [bm.verts.new((x - ax, az - z, bottom)) for x, z in ring]  # Blender: +X east, +Y north, +Z up
        for i in range(len(v)):
            bm.edges.new((v[i - 1], v[i]))
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=bm.edges[:])
    up = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])["geom"]
    bmesh.ops.translate(bm, vec=(0, 0, top - bottom), verts=[g for g in up if isinstance(g, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, mesh))

for o in list(bpy.data.objects):  # the cube, camera and lamp of a new file
    bpy.data.objects.remove(o)
for i, outline in enumerate(b["footprint"]):
    block(f"walls_{i}", outline, -0.5, b["height"])
for i, part in enumerate(b.get("parts", [])):
    block(f"part_{i}", part["footprint"], part["minHeight"], part["height"])
print(b.get("name"), "height", b["height"], "m")
```

You get a plain block with the true outline and height (from the lidar survey), already in the right place. Model over it, then
delete it or keep it as your walls.

Rules for the model:

- **Meters, real size.** One Blender unit is one meter.
- **Don't move it.** The point (0, 0, 0) is the middle of the building's outline, on the ground. North is Blender's +Y (the
  green axis), east is +X (the red axis).
- **Let the walls go 0.5 m below the ground**, as the block does, so no gap shows where the ground slopes.
- **Give it materials.** Textures must be CC0 or public domain. Nothing from Google Maps, Street View or Google 3D Tiles. No SJSU
  logos, seals or mascot art. Photos in `refs/` are for looking at only, never for textures.
- **Keep it light:** at most 200,000 triangles, 6 MB, 12 materials, and textures of 2048 px.
- **Make a second, simple version** for when the player is far away: at most 15,000 triangles, 1 MB, 4 materials, 1024 px.
  A block with the right shape and colors is fine.

Export each version with **File > Export > glTF 2.0**, with these settings:

- Format: **glTF Binary (.glb)**
- Transform: **+Y Up** stays ticked. Without it the building lies on its side.
- Data > Mesh: tick **Apply Modifiers**. It is off by default, and then mirrors, arrays and bevels are missing from the file.
- The file gets everything in the scene, so delete helpers first, or tick Include > Selected Objects.

## 3. Drop in the files

```
public/models/landmarks/faculty_offices.glb
public/models/landmarks/faculty_offices_lod1.glb      the simple version
```

Use small letters, numbers and `_`. The simple version has the same name plus `_lod1`.

## 4. Edit one entry

Open `data/overrides/buildings.json` and add your building. If its id is already in the file, add only the `model` line to that entry.
Paste a new entry right after the first `{`, as it stands here. (At the very end of the file it must not end with a comma.)

```json
  "w25774806": {
    "model": { "path": "models/landmarks/faculty_offices.glb", "lod1Path": "models/landmarks/faculty_offices_lod1.glb" }
  },
```

- The path starts with `models/`, without `public/`.
- Entries are separated by commas. There is no comma after the last one.
- No simple version yet? Leave `lod1Path` out. The game then draws the full model at every distance, which is slow.

What else you can put in the entry:

| Setting | What it does |
|---|---|
| `"rotationYDeg": 90` inside `model` | turns the model, counter-clockwise seen from above. A model made on the block needs none |
| `"scale": 1.02` inside `model` | makes it bigger or smaller |
| `"lod1Distance": 80` inside `model` | meters at which the simple version takes over (120 if you say nothing) |
| `"collision": { "type": "polygons", "polygons": [[[x, z], [x, z], [x, z]]] }` next to `model` | walls the player bumps into, in game meters (x east, z south). Without it, the building's outline is the wall. You need this for a porch or a passage people can walk into |
| `"height": 9.8` next to `model` | corrects the height, if the survey is wrong |

## 5. Run one command

```
npm run data
```

It takes two to five minutes, longest the first time. It builds the map files again, then the plants, the generated buildings and the ground around yours.
Look for these lines:

```
validate: ok, 0 errors, ... warnings
[tiles] ... buildings, ... written, ... removed
[gpu-models] ... files, ... made or removed
```

If it stops with an error, the game is only half updated. Fix the error and run it again.

It checks that your files are there, but not that the model fits. The next step does.

## 6. Check it

**Does it fit?** This compares your model with the outline, the survey and the limits above. It opens no window.

```
node tools/qa/check-models.mjs --only faculty_offices --out .tmp/my-building
```

It should say `PASS`. A warning about the height or the outline is a hint, not a stop: stairs and canopies may reach past the walls.

**Does it look right?** Start the game with `npm run dev` and open this address. `pos` is where you stand (x east, z south) and
`look` is the compass direction (0 north, 90 east) and the tilt:

```
http://localhost:5173/?pos=45,50&look=150,0
```

For your own building use its `anchor` in `public/data/manifest.json`: the first and third number, moved about 20 m away.

Walk around it. Look for gaps at the ground, doors that are buried, and walls you can walk through.

## 7. Add a credit

Everything that ships needs a credit, your own work too. Make a file `credits/landmark-faculty_offices.md`:

```
# Faculty Offices

- `public/models/landmarks/faculty_offices.glb`: our own model, made in Blender.
```

Name the program you used.

That line also covers the `_lod1` file. If you used someone else's texture, add a table row for it with name, author, license and
URL. The top of `tools/build-credits.mjs` shows how. Then run `npm run credits`. It must not list your building's files.

If you commit your work, take everything `git status` lists: your GLB files, the credits file, `buildings.json` and the map files
the command rebuilt.

## If something goes wrong

| What you see | Why | Fix |
|---|---|---|
| `ERROR: manifest[...].model: path 'models/...' is not a file in public/` | The path in the entry is not the path of the file | Compare them letter by letter, capitals too. The path starts with `models/`, not `public/` |
| `[plants] the plants are out of date and .venv is not there` | The Python packages are missing | Do "Before you start", then run `npm run data` again |
| `JSONDecodeError` when you run `npm run data` | A comma or bracket is wrong in `buildings.json` | The message gives the line. Usually a comma is missing between two entries, or there is one too many after the last |
| `note: override for unknown building id ... ignored` | The id is wrong | Check the number, and `w` or `r` in front |
| `ERROR: manifest[...].model: unknown keys [...]` | A setting inside `model` is misspelled | Use the names in step 4 |
| `stands 6.0 m off its footprint` | The model was moved, or its (0, 0, 0) is not the middle of the outline | Put it back on the block from step 2 and export again |
| It stands off its footprint **and** `highest part` is far from the lidar height | "+Y Up" was off, so it lies on its side | Export again with "+Y Up" ticked |
| `has no _lod1.glb next to it` | There is no simple version | Make one, see step 2 |
| Parts are missing that you see in Blender | Modifiers were not applied | Tick Apply Modifiers and export again |
| You walk through a part, or bump into nothing | The wall for the player is still the old outline | Add `collision`, see step 4 |
| `python` is not found | On a Mac it may be called `python3` | Use `python3` to make `.venv`. Then run `source .venv/bin/activate` once in the same window: after that, `python` works there |

To undo everything, delete your entry from `data/overrides/buildings.json` and run `npm run data` again. The generated building
comes back. Then delete your GLB files and your credits file, and run `npm run credits` once more.
