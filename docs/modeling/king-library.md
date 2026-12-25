# Dr. Martin Luther King, Jr. Library: modeling note (exterior)

OSM `w25774796`, centre about east -155, north 26. Opened August 2003, shared by the city and the university [text]. Interior: `interior-king-library.md`.
Marks: **[seen]** in a photo, **[text]** from a source that was opened, **[est]** my estimate, **[OSM]** from `data/raw`, **[lidar]** measured on `data/derived/dsm_height.npy` (height above ground).
Plan box for the tables below: origin world (east -165.3, north -40.1), `u` 0 to 83 toward campus east (true 59°), `v` 0 to 109 toward campus north (true 329°). World east = -165.3 + 0.857u - 0.515v, world north = -40.1 + 0.515u + 0.857v.
Accuracy: the lidar numbers in this note were read against this origin, so the formula gives true world positions for them. Converted exactly as `shared/coords.py` does, the outline's own south-west box corner is at (-165.4, -40.1), 0.1 m away. Treat plan positions here as good to about 1 m and take exact edges from the manifest footprint and the lidar grid.

## Recognizable at a glance
1. Tall cream slabs standing at an angle to each other, with sheets of blue-green glass filling the gaps between them.
2. Every floor is a long horizontal slot window under a brown metal sunshade ledge, except one floor that is a flush ribbon of glass.
3. On the campus side, a brown canopy with the library name runs across a notch between two slabs; a glass pyramid sits on the canopy and a glass wedge rises above it.

## Massing
- Whole outline 83 m (campus east-west) x 109 m (campus north-south) [OSM]. It fills the campus corner at Fourth Street (west) and San Fernando Street (north).
- **Two geometries.** A low base follows the street grid (walls at true 59° and 329°). The tall slabs are turned about 25° counter-clockwise from it: their long walls run at true 124°/304° [OSM part outlines, confirmed in photos].
- **Tall slabs: 8 storeys, roof 37.5 to 38.0 m, parapet 39.1 to 39.4 m** [lidar; 8 storeys from text]. An earlier version of this note said 42 m: that is the height of the raised roofs on top, which is what the OSM parts record.
- **Low base: 4 storeys, roof 19.7 to 20.0 m, parapet 21.0 to 21.3 m** [lidar], at the street corner, along San Fernando Street and along Fourth Street.
- Storey heights that fit both: ground storey about 6.0 m, every upper storey about 4.55 m [est from the two roof levels].
- **Raised roofs on the slabs** [lidar], set back 3 to 6 m from the slab edges, long sides parallel to the slabs. Four are plant rooms [guess from their shape]; the long sloping one is the roof of the eighth-floor reading room, with a band of clear glass on its high (east) side [seen from inside, `int_8thfl_desks-lr-large-0a3f2c.jpg`]:

| Raised roof | Box position | Top |
|---|---|---|
| West slab | u 6 to 17, v 56 to 71 | 42.5 m flat |
| North slab: reading-room roof | a strip 13 m wide from (u 20, v 93) to (u 38, v 60) | one sloping plane, 40.5 m on its west edge to 45.7 m on its east edge |
| North-east slab | u 41 to 54, v 71 to 87 | 42.6 m flat |
| South-west slab | u 21 to 34, v 25 to 42, and u 27 to 41, v 15 to 28 | 42.4 m and 41.9 m flat |
| East slab | u 61 to 71, v 28 to 42 | 42.2 m flat |

- **Atrium roof** between the slabs, u 36 to 55, v 24 to 52 [lidar]: a flat glass roof at 24.3 m, then a slope rising to about 30.6 m where it meets the slab. A thin wall stands to 42 m along the north-west edge of the entrance notch, from about (u 52, v 61) to (u 60, v 47): this is the glass plane that rises above the roofs.
- **Entrance canopy** 4.7 to 5.0 m [lidar], in the notch at u 58 to 72, v 3 to 17.
- Where the outline is low and where it is tall is drawn in `.tmp/refs/plans/king-library-lidar-heights.png` (scratch, not shipped; rebuild with `python .tmp/refs/dsm_plan.py w25774796 king-library 4 4`): low base = north block u 12 to 60, v 83 to 106, and south-west block u 12 to 26, v 19 to 42; everything else inside the outline is slab.
- Lower level below ground [text], not visible outside.

Key points, world east/north [OSM]:
| Point | East, north |
|---|---|
| Street corner (Fourth and San Fernando), main city entrance | -208, 57 |
| San Fernando face, 48 m long, ends at | -167, 81 |
| Fourth Street face: 22 m, then a slab pushes out to -205, 26, then 31 m ending at | -165, -17 |
| Campus entrance doors, in the notch, facing true east-south-east | about -122, 3 |
| Entrance canopy outer edge, 18 m | -113, -11 to -112, 12 |
| Plaza in front (Caret Plaza), concrete | centre -103, 3 |

Tower Hall's tower is 95 m east of the campus entrance, across the plaza and Tower Lawn.

## Campus (south-east) face [seen `1280px-2008-0817...-10e78a.jpg`, `Mlkjl-f354a2.jpg`, `1280px-Sjsulibrary-20c177.jpg`]
- Two slabs meet in a V open to the plaza. The right slab's long face has, from the ground: floor 1 dark glazing set back under the canopy; floors 2 and 3 slot windows with sunshades; **floor 4 one continuous flush glass ribbon** that wraps the corner; floors 5 to 8 slot windows with sunshades; a plain parapet about 2 m.
- Each sunshade floor: a thin brown metal ledge the full length of the slab, small windows above it, larger windows below it that step up and down in an irregular rhythm. The ledge ends in a brown box at the slab corner.
- Between the slabs: clear blue-green curtain wall with thin white mullions, about 1.5 m x 1 m panes. A lower glass box, 4 storeys, stands forward with a roof terrace and rail; taller glass rises behind it to the roof [OSM part `w973338179`, 19.5 m, glass].
- Canopy: brown-bronze metal, about 5 m above the plaza, 1.2 m deep fascia, white capitals "DR. MARTIN LUTHER KING, JR. LIBRARY". A four-sided glass pyramid about 12 m wide sits on it in the notch.
- Doors: a row of six to eight aluminium and glass doors under the pyramid.
- Left of the doors the base is red-brown split-face block, about 4 m high, with low concrete seat walls in front.

## Street corner face [seen `ext_bldg_4thst-lr-large-efd3c9.jpg`, `1280px-Kinglibrary-23901e.jpg`]
- A 4-storey cream block wraps the corner. Floors 1 and 2: tall glazed openings between square piers, with wide steps up from the sidewalk. Floors 3 and 4: rows of square punched windows in pairs, a small one above each larger one.
- Behind it the slabs rise 8 storeys, and a sheer glass plane with a slanted top edge stands higher than the roofs, like a sail.
- Blank cream end walls on the slabs have a vertical glass strip at one edge.

## Materials and colours
| Surface | Finish | Seen | Use |
|---|---|---|---|
| Wall panels | precast concrete, smooth, large panels about 4 m x 1.6 m with fine joints | `#f0ece4` sun, `#cec5bc` shade | `#e3ddd2` |
| Sunshades, canopy, corner boxes | painted metal, brown-bronze, matte | `#87735c`, `#635c54` | `#7a6855` |
| Glass walls | clear, faint blue-green, reflective | `#97bcca`, `#507597` | tint `#7fa6b8`, high reflectance |
| Mullions | white or silver aluminium | [seen] | `#e8eaea` |
| Base wall by campus entrance | split-face block, red-brown | `#5e423e` in shade | `#8a4a3e` |
| Plaza | grey concrete, saw-cut squares | `#a2a39e` | same |
| Roofs | flat; plant rooms on top (see Massing) | not seen | light grey [OSM tag] |

## Surroundings
- Plaza furniture [seen]: low concrete seat blocks with wood tops, black lamp posts with a single clear globe in a ring, blue pole banners, a few benches. Rows of young trees between plaza and lawn; one large deodar cedar on the lawn in front; redwoods beside the south slab.
- North: San Fernando Street sidewalk with street trees. West: Fourth Street. East: Hugh Gillis Hall stands a few metres from the base.

## Unknown or contradictory
- **OSM says 9 levels; it is 8 above ground** [Wikipedia "8-story"; photos show floors 2 to 8 above the canopy; OSM's own elevator tags list LL and 1 to 8]. Use 8. The ninth level in OSM is the raised roofs.
- OSM gives no height on the outline; its 42 m parts are the raised roofs, not the slabs (38 m by lidar). The middle of the Fourth Street face and the east face were not seen in any photo, so their window pattern is a guess: repeat the slot-window floors.
- The south face toward the Science Building and all roofs are unphotographed.
- Design team (Carrier Johnson, Gunnar Birkerts, Anderson Brulé) is from a search result that was not opened.

## Sources (`refs/king-library/`)
Campus entrance: `1280px-2008-0817-SJSU-MLKlib-10e78a.jpg`, `Mlkjl-f354a2.jpg`, `1280px-Sjsulibrary-20c177.jpg`, `image-eb764c.jpg`, `1280px-Dr-_..._Califo-20a576.jpg`, `...-dc7a9a.jpg`. Street corner: `ext_bldg_4thst-lr-large-efd3c9.jpg`, `1280px-Kinglibrary-23901e.jpg`, `1280px-MLK-SJSU_Library-69b014.jpg`, `...Califo-43bf46.jpg`, `Josefina-Valenzuela-1...`. Glass corner: `San-Jose-Library-Photo-1-f2d4ba.jpg`.
- [read] https://en.wikipedia.org/wiki/Dr._Martin_Luther_King_Jr._Library (storeys, area 475,000 sq ft, entrances, plaza name)
- [read] https://commons.wikimedia.org/wiki/Category:Dr._Martin_Luther_King,_Jr._Library,_San_Jose,_California
