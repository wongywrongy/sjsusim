# Interiors

A building's inside is data: one JSON file says what you walk on, what stops you, where the doors, rooms, places, lamps and furniture are. The GLBs only hold what you see. The JSON loads and answers on its own, in Node too.

| | |
|---|---|
| Format, with every field explained | `types.ts`. **Frozen**: only optional fields may be added, and the agents building interiors are told |
| Check of a file, with readable errors | `data.ts` |
| Floors, walls, doors, rooms, spots for any body | `space.ts`, `indoors.ts`; asked through `ctx.query` and `indoors` |
| Loading near doors, moving leaves | `stream.ts`, `system.ts` (near 40 m, away 70 m) |
| What you see: material, light, furniture | `runtime/`, `light/`: downloaded on the first approach |
| Is it walkable? | `audit.ts`: floods a building from its doors and names every gap, missing railing and place nobody can reach |
| Changes for `src/player` and `src/app/world.ts` | `player/floors.patch` (`patch -p1`). **Status: final (24 Dec).** Works before it is applied too: `player/storeys.ts` installs itself at start |
| In the game | a slot in `src/app/systems.ts`: `createSlot({ id: 'interiors', name: 'interiors', load: async () => (await import('../interiors')).createInteriorSystem() })`, last in the list |

## Add a building

1. Make `blender/interiors/<name>/build.py`. Copy the shape of `student_union/build.py`. No Blender needed: it is plain Python with numpy.
2. `B = Interior(id, name, x, z, yaw, outline, levels, "<name>")`. x, z, yaw: the building's own grid, [u, v], turned `yaw` degrees counter-clockwise from east. The outline is the outer wall as the exterior model publishes it.
3. **Heights are metres of world Y** (NAVD88 - 26.33), not relative to the manifest anchor. Take floors and door sills from the exterior's `dims.json`. Doors must meet the paving outside.
4. `B.zone("hall", sees=["stairs"])`, then draw with `B.m` (`kit/mesh.py`) and `kit/parts.py`: `wall`, `glazing`, `door_shut`, `railing`, `flight`, `plate`, `joists`, `strip_light`, ... A part writes its wall, floor and light into the data as it draws. A wall is seen from the right-hand side of a -> b. A zone may span 64 m.
5. What parts don't cover: `B.walk` (floors, slopes), `B.stop` (thin walls; `clear=True` for glass and rails), `B.block` (solid things), `B.light`, `B.window` (daylight), `B.room(id, use, ring, lo, hi)`. Every bit of air a visitor can be in needs a room, or it stays dark. Neighbouring floors overlap by 5 cm.
6. Furniture: `B.prop("chair_shell", u, v, h, yaw, tint)`. The item brings its solid box, its seats and other places, and its lamp. Items: `kit/furniture.py`. Queues: `B.queue`.
7. Outside doors: `B.door("<building id>:<n>", "slide" | "swing" | "shut", ...)`. The numbers come from `tools/nav/door-ids.json`. A door with nothing behind it is `shut`, and so is every inside door to a space that isn't built.
8. The whole outer wall must be in the data, with gaps only at doors that open: the file takes the place of the building's solid outline.
9. `B.save()` packs the zones, writes `public/data/interiors/<name>.json` and your `index_entry.json`, and puts the shared `index.json` together again. Nobody edits `index.json`.
10. The exterior's stand-ins for what is now real (plain floors behind the glass, shut leaves of doors that open): name them in `Interior(..., hide=[...])`.
11. `node blender/interiors/kit/intrude.mjs <name>` lists every piece of the exterior model that stands inside your rooms: footings below a cellar ceiling, old fronts, columns. Give real ones a `B.block`, box in what pokes through a ceiling, and take the rest out with `B.cuts += [[u0, v0, h0, u1, v1, h1]]` (triangles wholly inside the box).

**Furniture of your own** (auditorium seats, bleachers): `Interior(..., kit=True)` and `furniture.save_own("<name>", items)`. It makes `<name>_kit.json` and `<name>_kit.glb`, loaded and dropped with the building. An id the shared kit already has is an error. Surfaces (`kit/surfaces.py`) are shared by all; ask the Interiors track for a new one.

**An ordinary classroom building** (one real door, invented lobby, hallway and two classrooms on the ground floor, marked `approximate`): add a line to `SPECS` in `blender/interiors/academic/build.py` with the door's number and floor height, and run that script. It prints "does not fit" and writes nothing if the rooms don't fit inside the outline. To switch one off, take the line out, delete `blender/interiors/<name>/index_entry.json` and run it again.

**A doorway in a wall or glass front that is one big surface:** `B.opens` cuts exactly along the box; `B.cuts` only takes whole triangles.

## Look at it

Without a browser: `kit/look.py` (walls that face the wrong way, holes) and `python blender/interiors/kit/preview.py <name> <out> "view:u,v,h,yaw,pitch"` (CPU picture, 20 s).

`/labs/interiors/` runs the real game with plain stand-ins around the building. `?at=<place>` starts at a place from `labs/interiors/views.ts`, `&time=22` sets the hour, `?with=nature,trees,stream,backdrop` adds the real tracks.

## Rules

- Rooms ordinary visitors can use, nothing else. Plain invented lettering, no logos.
- Per building: under 200 draw calls and 800,000 triangles in view, zones under about 1.5 MB each. Seats and other repeats are props, not zone geometry.
- Nothing asks "where is the player" in the data side. Give `ctx.query` a position, radius, height and step height.
- The sun: walls, floors, ceilings and wide frames block it by themselves, in every loaded zone. So a room without a ceiling, or with one that faces up, gets sunlight.
- No light baking: `light/field.ts` works the light out from lamps, windows, walls and floors when the building loads. The second UV set is there for later.
- `npx vitest run src/interiors` before you report. Then look at every room at 13:00 and at 22:00.
