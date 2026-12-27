# Trees

The trees of the campus and the streets around it: which species, how they are built, and how the game draws them.

## Which trees grow here

Evidence, best first:

- **City**: City of San José street tree inventory (`data/raw/sanjose_street_trees.geojson`, CC BY; 2,901 living, identified
  trees in our box). Exact species and position, but only for the streets and the campus edge.
- **iNat**: iNaturalist observations inside the campus blocks (counted per species, not mapped one by one).
- **Photos**: the look-only photos in `refs/` and the notes in `docs/modeling/`.

| Species | Why it is on the list | Source |
|---|---|---|
| London plane, *Platanus × acerifolia* | The street tree of downtown: 1,128 of 2,901, and 69 on E San Fernando St alone | City |
| Mexican fan palm, *Washingtonia robusta* | The thin 25 to 30 m palms by Tower Hall and along the streets (70 mapped, median 23 m) | City, iNat (24), Photos |
| California fan palm, *Washingtonia filifera* | Stouter, with a shaggy trunk: Paseo de César Chávez, E San Fernando St (85 mapped) | City, Photos |
| Canary Island date palm, *Phoenix canariensis* | The pair that flanks the brick walk on the Tower lawn | iNat (10), City (8), Photos |
| Mediterranean fan palm, *Chamaerops humilis*, and windmill palm, *Trachycarpus fortunei* | Clumps either side of the Tower Hall portal; 16 windmill palms on the campus edge | City, iNat (15), Photos |
| Coast redwood, *Sequoia sempervirens* | The most observed tree on campus (69); also stands in for the dawn redwoods of the Tower quad | iNat, Photos |
| Coast live oak, *Quercus agrifolia* | The native oak, on the lawns and in the central plaza (valley and cork oak are here too) | iNat (23), City (16) |
| Deodar and Atlas cedar, *Cedrus* | The big layered conifers on the Tower Hall south lawn and in front of King Library | Photos, iNat (3) |
| Italian cypress, *Cupressus sempervirens* | The dark column at the south end of the Tower Hall front | Photos, City (8), iNat (8) |
| White mulberry, *Morus alba* | Arches over the walks between Tower Hall and the library. **One source** (an essay seen only as a search excerpt: "nearly 100", planted about 1967, being replaced), plus the photos | Photos, iNat (2) |
| Elm, ash and zelkova types, *Ulmus, Fraxinus, Zelkova* | The ordinary broadleaf street tree: 65 ash, 73 elm, 32 zelkova. Also our "species unknown" tree | City, iNat (14) |
| Crape myrtle, *Lagerstroemia indica* | Second most planted street tree (266); small, many trunks | City, iNat (15) |
| Chinese pistache, *Pistacia chinensis* | Third most planted street tree (133); round, umbrella crown | City |
| Southern magnolia, *Magnolia grandiflora* | Fourth most planted street tree (111); dark, dense, glossy | City, iNat (10), Photos |

Known to be here but not modelled as their own tree: ginkgo, jacaranda, California pepper (41 on iNat, by the Arch of
Dignity), olive, sweetgum, camphor, birch, tulip tree, Hollywood juniper. They borrow the closest shape below.

## Which model a record gets

`trees.json` says where a tree stands, how tall it is and how wide its crown is. Position, height and crown are never
changed, except that a crown is kept inside what the species can have. No tree is ever added.

| `species` in trees.json | Model |
|---|---|
| `plane`, `sycamore`, `sweetgum`, `maple` | plane |
| `elm`, `ash`, `birch`, `ginkgo`, `eucalyptus` | elm |
| `mulberry`, `pear` | mulberry |
| `oak`, `olive`, `camphor` | oak |
| `magnolia`; `crape_myrtle`; `redwood`; `cypress` | the same |
| `pistache`, `jacaranda` | pistache |
| `cedar`, `conifer`, `pine` | cedar |
| `palm_fan` | fan palm; under 4.2 m (or a thin one under 6.5 m) a clump palm |
| `palm_date`; `palm_clump`, `palm_windmill` | date palm; clump palm |
| anything else, such as `broadleaf_medium` | guessed, see below |

Guessing (`genericKinds` in `placement.ts`), best evidence first:

1. `known.ts` names 11 trees around Tower Hall that can be told from photographs.
2. A record between two fan palms of its own height, within 22 m, is a fan palm: the mapped rows have gaps. So is one at
   least 15 m tall with a crown radius of 2.5 m or less that stands free.
3. The rest is drawn from the mix measured on 1,418 street trees, by height and crown width, separately for campus and
   streets. The choice is seeded per 45 m patch, so neighbours tend to match. **These single trees are a likely species,
   not the real one.**

A real species in `trees.json` always wins. The rule belongs in the data pipeline in the long run.

## Building the files

```
node tools/blender.mjs blender/nature/trees/build.py                     everything, from an empty scene
node tools/blender.mjs blender/nature/trees/build.py -- --only oak,plane  only these species (reuses the rest)
node tools/blender.mjs blender/nature/trees/build.py -- --blend          also saves .tmp/trees/trees.blend to look at
```

All randomness is seeded; that two runs give the same bytes has not been checked yet. `species.py` and `palm.py` hold the shape of each species as numbers. To add a species: a leaf
sheet in `sprites.py`, a shape in `species.py`, its name in `KINDS`, `SHAPE` and `KNOWN` (`placement.ts`). At most 32
variants fit on the 8 pages of distant pictures; more is another page.

## Drawing them

| Level | What it is | Triangles |
|---|---|---|
| near | twigs of 5 to 20 leaves on modelled limbs | 5,000 to 14,000 |
| middle | whole branches on cards | 1,300 to 2,900 |
| distant | one camera-facing picture per tree, 4 sides mirrored to 8, from 3 heights | 4 |

- `LevelPicker` shrinks all level distances by one factor until everything in view fits the triangle limit of the quality
  level. So the limit holds in any view, also while trees fade from one level to the next.
- Shadows are cast by the distant pictures turned towards the sun: 4 triangles per tree and shadow map. A tree's own
  shade is baked into the model per vertex, by direction, so it is right at any hour.
- Leaves let light through and glow against the sun; nothing is sorted, edges use alpha to coverage.
- Wind comes from `src/nature/wind.ts`, the same as for the grass.

Limits per quality level are in `PLANS` (`index.ts`); `window.__stats.trees` shows what is used.

## Trees of the new kind

`public/models/nature/trees/trees.json` is the list the game reads: trees of the new kind (London plane, elm, mulberry, oak, pistache, crape myrtle and all palms so far) and, for every other species,
the first build. `?trees=old` shows the first build of all of them (`old.json`), to compare.

- `blender/nature/trees/plane/`: every broadleaf tree. `leafy.py` holds the species as numbers, `grow.py` grows every leaf and twig, `high.py` renders it, `cards.py` writes the
  game models, `build.py -- --species elm` runs it all (plane 9 minutes, elm 20, oak 33, pistache 21, crape 12). `one_sheet=True` puts twigs and boughs on one sheet (1.75 MB less at medium; mulberry, oak, pistache and crape). For umbrella crowns `dome` ends all limbs on one round surface, `shoots["bare"]` leaves the twig's stalk empty as on feather leaves, `root` makes the foot of the trunk slimmer. `stems` grows several stems from the ground; `flowers`, `bloom` and `blooms` put petals (the leaf's `yellow`) on the upper outside of the crown. In `pack_new.mjs`, `shapes` sets what differs for one shape: `blooms` keeps the far crown from being lit as bark, `rare` makes the game pick it less often. `look.py -- elm_0` renders the full tree in half a minute: get the shape right there first.
  A new species is an entry in `leafy.py`, leaf pictures in `sources/leaves/` and a line in `pack_new.mjs`.
- `blender/nature/trees/plane/pictures.py`: the part every species shares: sheets, and the distant pictures and shadows from all sides.
- `blender/nature/trees/palms/`: `spec.py` holds the palms as numbers, `fronds.py` models whole leaves, `shape.py` hangs them, `build.py` runs it (2 minutes).
  Near, middle and far wear the same frond sheet. A palm's crown keeps its size while the trunk takes the height, also in the distant pictures (`PalmView`).
- `node blender/nature/trees/pack_new.mjs` then writes the game files. Its table `SPECIES` says which species are of the new kind.
  With `--trial` it writes `trial.json` and `trial/` instead, which only `?trees=trial` shows: use that until a species is right, then pack for real and delete both.
- The patches of light under every crown are the gaps of the plane's two leaf sheets (`flecks` in `trees.json`: two sheets and how often they repeat).
- Near: one card per twig. Middle: whole branches as pictures from three sides. Far: 12 sides at eye level and 4 from above, with facing, depth and light.
  Between two sides the picture changes patch by patch, moved by depth, so it neither blurs nor jumps.
- `tone` and `gain` in `SPECIES` set the color of the leaves and match the three versions in brightness. After a change, measure again:
  `/labs/trees/?scene=garden&wind=0`, then `__walk([142, 113, 60, 36, 20], 'fan_palm_3')` (one short walk per species; numbers under `levels`).

## Looking at them

`/labs/trees/` is the campus, `/labs/trees/?scene=garden&tree=oak_0` one tree beside a 1.8 m marker,
`&street=0..3` a street at real spacing, `&level=near|mid|far` forces a level. All options: top of `labs/trees/main.ts`.
