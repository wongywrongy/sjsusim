# Spartan Recreation and Aquatic Center (SRAC): modeling note, outside

OSM `w1078136775`, landmark name `rec_center`. Opened 2019, Gensler [text]. Photos are look-only (`refs/rec-center/`; more in `refs/campus/w1078136775/`, collected by the building-specs track).
Marks: **[seen]** in a photo, **[text]**, **[est]**, **[guess]**, **[lidar]** (`data/derived/dsm_height.npy`, April 2020, height above ground), **[OSM]**, **[specs]** = taken from `data/building-specs/w1078136775.json` and `docs/modeling/campus/east.md`, not checked by me.
This note adds the lidar massing and the architect's photos to that spec. Inside: `interior-rec-center.md`.

## Recognizable at a glance
1. At the north-west corner a thick white band runs along the roof edge, folds down as a leaning white wall and lands on the ground beside the doors.
2. A pale tan stone base, a long band of blue-green glass with white horizontal louvers above it, grey metal above that with small dark fins scattered at random.
3. On the pool side a long curved glass band under a big sloped grey roof face, over a free-form turquoise pool.

## Massing [lidar and OSM]
Plan box: origin world (east 281.8, north -156.5), `u` 0 to 114 toward campus east (true 59°), `v` 0 to 83 toward campus north (true 329°). World east = 281.8 + 0.857u - 0.515v, north = -156.5 + 0.515u + 0.857v. Positions good to about 1 m.

| Part | Box position | Height and roof |
|---|---|---|
| North bar, along Paseo de San Carlos | u 12 to 112, v 49 to 83 | flat, 12.5 to 13.0 m; a raised edge line at u 16 (13.9 m) |
| Entrance plaza (open notch) | u 0 to 11, v 70 to 83 | ground |
| White folded canopy over the doors | u 11 to 15, v 70 to 83 | top 11.2 m, lower than the roof behind it |
| Climbing block, south of the notch | u 2 to 14, v 55 to 65 | 10.4 m; its north strip v 65 to 69 is a terrace at **5.6 m = second floor level** |
| West wing, along 7th Street | u 1 to 26, v 17 to 55 | flat, 13 m |
| South-west block | u 1 to 36, v 0 to 17 | flat, 10 m |
| Pool-side block | u 50 to 98, v 29 to 45 | 15 to 16 m: the sloped grey roof face toward the pool, a box behind it |
| Lower roofs round it | u 26 to 110, v 27 to 47 | 10 m |
| Recreation pool | u 50 to 102, v 7 to 25; lap part u 50 to 72, v 7 to 21, free-form part east of it [OSM `w731960065`] | water at deck level |
| 50 m pool | u 121 to 144, v 14.5 to 65, east of the building; long axis campus north [OSM `w731960064`] | |
| Pool wall and gate | along v 0: wall u 36 to 94, gate u 94 to 110 [OSM] | |

Along the paseo the second floor overhangs the ground floor by about 2 to 3 m [seen, est]: the lidar edge at v 83 is the glass band; the stone base stands at about v 80, with a lit soffit between.

## North face and the entrance corner [seen `...---08`, `...---17`]
- **Three bands.** Stone base to about 5 m; glass band from about 5.5 to 9.5 m; grey metal above to the parapet [est from the lidar heights]. The glass band runs about 60 % of the length from the west end; east of it the wall is closed grey metal with dark fins [specs].
- **Stone base:** large pale tan slabs in a stacked pattern of mixed sizes, a strip of ground-floor windows with a low ledge in front, and a set of glass doors further east. Young trees in bark-mulch beds in front.
- **Glass band:** floor-to-ceiling blue-green glass in slim frames, about 1.5 m panes [specs], with thin white horizontal louvers across it outside. At night the track and treadmills show through.
- **Doors:** in the west end wall of the north bar, facing campus west into the notch, at about u 12 to 15, v 72 to 80 = world (254, -84) [est]. A row of glass doors (eight [specs]) set back in a dark recess in the stone base, the street number over them, the building's name in dark metal letters on the stone above.
- **White fold:** a thick white fascia along the top of the glass band deepens into a canopy over the corner (soffit of cream panels), then folds down as one white wall that leans out at the top and meets the ground on the south side of the notch, about 8 m wide at the foot [est]. The name is on it again in dark letters.
- **South side of the notch:** the climbing block: a stone base with one big square window, a terrace on top with a glass rail and café tables, and behind the terrace a glass box through which the climbing wall shows.
- Paving: pale concrete slabs, a field of small unit pavers in front of the doors. Dark lamp posts with bell-shaped lamps on side arms along the paseo.

## Other faces
- **7th Street (west)** [specs, from street-level photos]: stone base; the glazed terrace corner; then about 45 m of closed grey metal with dark fins scattered at random; at the south end a big bronze-framed corner window box and one glass door. In `...---08` the start of it is seen: grey horizontal metal, a cluster of dark fins, a tan line stepping down at the base.
- **Pool side (south)** [seen `...---03`, `---19`, `---21`]: a second-floor glass band with white louvers sweeps along the whole side in one long curve, concave toward the pool at the west end, over a white ground floor of plain panels with doors and a shaded walk. Above the east half of the band rises a large flat grey metal face that leans back like a roof, from about 10 m to 15 m [est from lidar], cut off by a diagonal at its east end; a grey box with horizontal siding and vent slots rises behind its top. East of the diagonal a dark grey box of vertical metal stands over the white ground floor. Toward the west end a second-floor terrace with grey pavers and a glass rail looks over the pool [seen; position not measured].
- **East** [specs]: pale precast base behind concrete bleachers, a dark slate strip, slate-grey horizontal metal; only the south end has a two-row glass field, cut by a diagonal. I have no photo of this face.
- **Roof** [specs, from an aerial photo]: white, with solar panels over most of it.

## Materials (hex is a base colour to light, not a photo value)
| Surface | Finish | Hex |
|---|---|---|
| Stone base | honed limestone-look slabs, matte | `#d9c39a` (`#cbb49b` in shade) |
| Metal walls | flat horizontal panels, satin, slightly violet grey | `#b9babd` |
| Sloped pool-side face, dark boxes | standing-seam and vertical metal, darker | `#6d6c72` |
| White fold, fascia, soffits | large smooth panels, matte | `#e9e6e0` |
| Ground floor on the pool side | smooth white panels | `#ecebe6` |
| Glass | blue-green, reflective by day | `#526a74` tint |
| Louvers | thin white blades | `#f1f1ee` |
| Fins | small dark rectangles standing off the metal | `#3a3b40` |
| Pool deck | pale broom-finished concrete | `#d8d2c6` |
| Water | turquoise | `#59c6d6` |

## Surroundings
- North: Paseo de San Carlos, the Event Center across it. North-west: the paseo fountain 35 m from the doors. West: El Paseo de Cesar E. Chavez, which becomes 7th Street as a road south of the building.
- Pool deck: blue umbrellas, white loungers, lifeguard chairs, tall slim light poles with a V-shaped top [seen]; a wall round the deck [OSM].

## Leave off
The very large lettering on the sloped pool-side face, the helmet marks on windows, rails and doors, and the banners on the lamp posts.

## Unknown
- The fold's exact geometry: how far it leans and where its foot ends.
- Whether the fins are solid blocks or bent plates; their count and pattern (place them at random).
- The east face and the south end of the west face: [specs] only.
- Roof equipment, and anything built after April 2020.

## Sources
- `refs/rec-center/SRAC--C-Kevin-Korczyk---NN-*.jpg`: 08 (entrance corner, day), 17 (same at dusk, from above), 03 and 19 (pool side), 21 (pool-side terrace). `project-sjsu-spartan-recreation-and-aquatic-center-2026-*` (architect's set), `DSC00030`, `aquatics` (50 m pool).
- `data/building-specs/w1078136775.json`, `docs/modeling/campus/east.md` (building-specs track).
- https://www.gensler.com/projects/san-jose-state-university-spartan-recreation-and-aquatic [found]; https://spartanrecreation.com/srac [read].
