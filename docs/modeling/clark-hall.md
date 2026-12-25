# Robert D. Clark Hall: modeling note

OSM `w411542659`. Positions are metres from the Tower Hall origin as (east, north). "Campus north" is true bearing 329°, "campus east" 59°.
Plan box: origin (37.7, 59.7), `u` 0-87 m campus east, `v` 0-47 m campus north.
Accuracy: the lidar numbers in this note were read against this origin, so the formula gives true world positions for them. Converted exactly as `shared/coords.py` does, the outline's own south-west box corner is at (37.7, 60.0), 0.3 m away. Treat plan positions here as good to about 1 m and take exact edges from the manifest footprint and the lidar grid.
World east = 37.7 + 0.857u - 0.515v, world north = 59.7 + 0.515u + 0.857v.

## What makes it recognizable

1. A long bare concrete block, five storeys, with blank concrete towers at its corners.
2. Every upper storey has a band of dark glass that sticks out, so the faces read as stacked horizontal strips. On the long south face sloping grey panels fill the gaps between the strips.
3. Orange clay tile on a steep roof edge along the top and on a lean-to canopy over the entrance. Nothing else on campus mixes raw concrete with orange tile.

## Massing (lidar heights above ground, 2020; OSM parts agree within 1.5 m)

| Part | u, v | Size | Top |
|---|---|---|---|
| Main block | u 7.5-80, v 2.5-45.5 | 72.5 x 43 m | flat roof 20.9 m. Five storeys of about 4.2 m |
| West wing | u 0-7.5, v 10-40 | 7.5 x 30 m | roof 16.7 m, parapet 17.8 m. Four storeys |
| East wing | u 80-87.5, v 10-40 | 7.5 x 30 m | roof 16.7 m, parapet 17.8 m. Four storeys |
| SW tower | u 7.5-14, v 3-6.5 | 6.5 x 3.5 m | 23.7 m |
| SE tower | u 73-80, v 3-6.5 | 7 x 3.5 m | 23.7 m |
| NW tower | u 7.5-16.5, v 40-47.5 | 9 x 7.5 m | 23.9 m |
| NE tower | u 71-80, v 45.5-48 | 9 x 2.5 m | walls to 24.2 m around a roof at 21.1 m |
| Entrance canopy | u 16-40, v -1 to 2.5 | 24 x 3.5 m | 3.4 m at the outer edge, 4.8 m at the wall |
| Roof boxes, four | centres (u 29, v 16), (u 59, v 16), (u 29, v 36), (u 59, v 36) | about 8 x 6 m | 24.5 m |
| Raised strip on the roof | u 28-62, v 38-40 | 34 x 2 m | 22.9 m |

- Main block corners: SW (42.8, 65.7), SE (105.0, 103.0), NE (82.8, 139.9), NW (20.7, 102.6).
- **Tiled roof edge:** on the south, west and east sides the roof edge is a tiled slope 3 m deep: eave at 19.3 m, top at 22.5 m, about 45°. Behind it the flat roof is 1.6 m lower. On the west and east it rises above the wing roofs. The north edge is a plain parapet to 22.9 m.
- Each wing has two blank end bastions about 8 m wide (v 11-19 and v 33-41) that stand 2 m proud of a recessed window bay 14 m wide.

## South face (entrance side; seen in a drone photo and an older photo)

- **Storey 1:** dark glass set back behind concrete columns. Over the west half a lean-to canopy of orange clay tile, pitched about 22°, ends in a concrete fascia about 0.9 m deep with small dark letters "CLARK HALL". Doors are under it at about (61, 75), facing true 149°.
- **Storeys 2-4:** the upper half of each storey is a continuous band of dark reflective glass that sticks out about 1.5 m (it may lean outward). The lower half is covered by a sloping bank of grey ribbed panels in a metal frame, about 2.5 m on the slope, running the whole 58 m between the towers. One stretch of panels on storey 3 is rust-orange.
- **Storey 5:** dark windows set back behind a solid concrete parapet about 1.5 m high, in eight bays of about 7 m divided by concrete fins.
- **Top:** the tiled slope, between the two towers. Mechanical boxes show above it.
- **Towers:** plain concrete. Leave the tall vertical banners off: they carry athletics and mascot art.

## West end (seen from the south-west)

- From north to south: NW tower, north bastion, recessed bay, south bastion, SW tower. The SW tower is the tallest, slimmest thing in the view.
- Recessed bay, 14 m wide, four storeys. Storey 1 is dark glass. Each of storeys 2-4 has, at the top, a projecting box of eight large reflective panes with a chamfered underside, and below it a recessed slot behind a cream ladder-like rail (two horizontal bars with posts about 1.7 m apart).
- The tiled slope of the main block shows above the wing, between the towers.
- Towers and bastions are blank. A pair of fine horizontal joints at every floor level, faint form-panel marks, one small square bronze window on the south bastion, and a dark triangular notch under the top slab at one corner of each.
- Bare creeper stems cover the lower 10 m of the towers (green in summer). Optional.
- A white steel landing and stair with a white rail reaches a door about 3 m up beside the SW tower. Bike racks at its foot.

## Colors (approximate)

| Surface | Hex | Finish |
|---|---|---|
| Concrete | `#c2c2b8` | matte, slightly streaked below the joints |
| Clay tile | `#d98f62` | matte barrel tiles, sun-bleached in patches |
| Glass | `#262d2b` | dark bronze, reflective |
| Sloping panels | `#a1a2a7` | satin, ribs about 0.6 m apart |
| Ladder rails | `#d9d2b8` | matte |
| Frames, roof boxes | `#3a3d3f` frames, `#9a9c9a` boxes | |
| Steel stair | `#e6e6e2` | painted |
| Plaza paving | `#cfcfca` | pale concrete in large squares |

## Surroundings

- South: a concrete plaza about 50 x 36 m (OSM `w731963705`) with a raised square planter about 8 m across holding shrubs and a tree, a round concrete bin, then a round paved spot with low brick planters. Beyond it is the lawn with the Victory Salute statue at about (61, 28), 47 m south of the doors. The statue faces this building.
- South-east corner of the plaza: a white stucco building with a red tile gable and three tall arched windows (seen; name not confirmed).
- West: University Technology Services, a low building (8.4 m). South-west: Spartan Rose Garden at (6, 56).
- North: a service drive and car park, then the Administration Building (7.1 m). East: El Paseo de César Chávez, then the Engineering Building.
- Large trees stand close to the south and west faces and hide much of the lower storeys.

## Unknown or contradictory

- North face and east end were not seen. Build the east end as a mirror of the west end. For the north face use the projecting glass bands without the sloping panels and mark it as a guess.
- What the sloping panels are (sunshades or old solar collectors) and what the raised strip on the roof is: not known.
- Whether the projecting glass leans outward or is vertical is not clear from the two angles.
- Opening year: one SJSU page says "completed in 1981"; a search result that was not opened says early 1982.
- OSM tags 5 levels on the whole outline, but the wings are four storeys. OSM gives no height for the outline; its parts say 20.9, 18.1 and 16.5 m where lidar says 20.9, 16.7 and 16.7 m (roof) and 17.8 m (wing parapets).

## Sources

Seen in pictures (in `refs/clark-hall/`):
- `1280px-Robert_D-_Clark_Hall_-San_Jose_State_University-_-_DS-b5fe2a.jpg` (from the south-west)
- `7607ea0cb893b570ff59cd1f330d3d05d06f51c3-80422e.jpg` (drone view of the south face)
- `clark-18c474.jpg` (older photo of the entrance, when it was the library)
- `CL412_1`, `CL412_2`, `CL412_3` (room 412: a plain meeting room with white walls, grey carpet and a U of wood tables)

From data and text:
- Heights and roof shape: `data/derived/dsm_height.npy` (USGS lidar, 2020), read along cuts through each face.
- Footprint and parts: OpenStreetMap, `data/raw/buildings.json`.
- sjsu.edu/people/annette.nellen/website/SJSULibraryHistory.html: "completed in 1981", built as a five-storey library, "located between Tower Hall and the Engineering Building", reopened in 2006 as Clark Hall with offices, classrooms and an Academic Success Center.
