# Trees: handover from the nature and ground agent

Written 2026-12-24 when trees moved to their own agent. I have stopped all tree work.

## State in one paragraph

There is **no tree code, no Blender tree script, no tree model and no tree texture** anywhere in the repo. What
exists is: species research (finished, section 6, reproduced here in full because it lived only in my context),
look notes from the reference photos (section 5), a technical plan I had not started (section 4), and a few
pieces of the ground code that trees should use (section 2). Nothing in `blender/nature/trees/`,
`public/models/nature/trees/`, `public/textures/nature/trees/` or `labs/trees/` was created by me.

## 1. Where things are

| Thing | Where | State |
|---|---|---|
| Species research | section 6 of this file | Finished. One helper agent, web only, nothing downloaded into the repo |
| Look notes from reference photos | section 5 | Finished (look-only; `refs/` must never be textured from) |
| Technical plan | section 4 | Ideas only, nothing built or tested |
| Seeded hashing | `src/nature/util/hash.ts` | Done, unit-free helpers, safe to import |
| Height of the drawn ground | `src/nature/ground/query.ts` (`GroundQuery`) | Done and tested |
| Mulch wells at trunks | `src/nature/ground/classify.ts` (`GroundInput.trees`) | Done and tested |
| Terrain sampler | `src/nature/terrain.ts` | Done |
| Tree records | `public/data/trees.json` (Geodata) | 12 OSM trees only today; lidar trees come later |

## 2. Pieces of mine you can lean on

- **Trunk base height.** The ground is not the terrain grid: streets and parking sit 0.14 m lower, water 0.10 m
  lower, steps are real treads. `GroundQuery.heightAt(x, z)` is exact to the drawn triangle;
  `GroundQuery.sample(x, z, hit)` also gives the surface class (`SURF` in `src/nature/ground/surfaces.ts`) and the
  face normal. Trees stand in wells at walk level, so `ctx.groundAt` and `TreeRecord.y` will normally agree with it;
  use the query if you ever see a floating or buried trunk. I will expose the live instance from
  `src/nature/ground/current.ts` (`currentGround()`, null until the ground is built). That file does not exist yet;
  until it does, `ctx.groundAt` is the fallback.
- **Wells.** The ground builder takes the tree list (`x`, `z`, `crownRadius`) and cuts a bark-mulch well at every
  trunk: a square pit where the tree stands in paving (rotated to the street grid, 30.71 degrees), a 12-sided ring
  where it stands in lawn. Half-size is `clamp(0.45 + 0.06 * crownRadius, 0.55, 0.95)` m. A Canary Island date palm
  trunk (0.6 to 0.9 m across) just fits; tell me if you want the well sized from trunk diameter instead.
- **Seeds.** `seedAt(x, z, salt)` in `src/nature/util/hash.ts` is stable to 5 cm, so a tree keeps its variant,
  rotation and tint when trees.json is regenerated with tiny coordinate changes. `rng(seed)` is mulberry32.
- **Wind.** Grass will sway from a shared wind description (direction, strength, gust noise) that I plan to put in
  `src/nature/wind.ts`. It does not exist yet. If you need wind first, define it in your folder and I will adopt
  yours so grass and crowns move together.
- **Conventions my lab follows** (copied from the app shell, worth matching): URL parameters `?pos=x,z|x,y,z`,
  `?look=yaw,pitch` (degrees, yaw 0 = north), `?time=hours`, `?quality=low|medium|high`; `window.__ready` and
  `window.__stats` for `tools/shot.mjs`; quality table in `src/app/context.ts` (`QUALITY`); sun maths in
  `src/app/sun.ts`; `SunLight` with cascades from `three/addons/lights/SunLight.js` works with stock materials and
  with `onBeforeCompile` patches of `MeshStandardMaterial`.
- **I do not import anything from `src/nature/trees/`.** `src/nature/index.ts` exports ground, grass and street
  furniture only. Register your system in the app's list yourself, or tell me the export name and I will re-export it.

## 3. Data facts

- `TreeRecord` (shared/types.ts): `x, y, z, height, crownRadius, species?, source: 'lidar' | 'osm' | 'city'`.
- Today trees.json holds 12 records, all `source: "osm"`, height 9, crown radius 3, one with
  `species: "broadleaf_medium"`. The lidar pass will add thousands. The brief says: never scatter at random.
- The city street-tree layer (section 6 D) has species, height and crown per street tree, but its licence is
  CC BY, not CC0. It is data, so it is Geodata's and the lead's call; I had planned to ask the lead whether Geodata
  can merge species from it into trees.json. That request has not been made.
- Tools on this machine: Blender 5.3.1 (`node tools/blender.mjs`, CPU runs queue for a slot, `--gpu` takes the GPU
  lock); `@gltf-transform/core|extensions|functions`, `meshoptimizer`, `sharp`, `tsx` in node_modules; no
  `gltf-transform` CLI, no `toktx`/`basisu`/`ktx`, no ImageMagick; Python has PIL, numpy, matplotlib.

## 4. The plan I had (not started, take or leave)

- One procedural generator in Blender Python: a skeleton per species (trunk, scaffold limbs, twigs) with
  species-specific crown envelope, then leaf-cluster cards on the outer twigs. Palms are a separate generator
  (trunk plus a crown of fronds, each frond a few bent cards).
- Leaf and frond atlases rendered by my own script (one small Cycles job per species: albedo, normal, alpha),
  so no third-party leaf textures are needed. Bark from CC0 sources (Poly Haven has several), credited.
- Three levels per variant: near (real limbs, cards), mid (fewer, bigger cards, trunk only), impostor.
  Impostors baked unlit (albedo, normal, alpha) from several yaw angles so the sun stays live; all impostors of
  all species in one atlas and one instanced draw.
- GLB packed with meshopt through `@gltf-transform`; one material per tree model.
- Runtime: instanced buckets per (species, variant, level); dithered cross-fade between levels so nothing pops;
  alpha test plus dither as the baseline (alpha-to-coverage only as a bonus where MSAA is on); wind in the vertex
  shader from data stored per vertex (height along the trunk, distance along the branch, a phase);
  a low-poly shadow proxy per tree so the shadow pass does not draw leaf cards.
- Scale each instance to the record's height and crown radius. Palms must not scale uniformly: stretch the trunk
  and keep the crown its natural size, or a 27 m fan palm gets a crown three times too big.
- Species where `species` is missing: inferred deterministically from height, crown radius and position
  (rules in section 6 C), with the variant picked by `seedAt`.
- Species set I had settled on: Mexican fan palm, Canary Island date palm, coast redwood, London plane, coast live
  oak, plus ginkgo, California pepper and olive as the broadleaf street and campus trees, and Italian cypress as a
  cheap extra because it stands next to Tower Hall. Section 6 gives the reason for each.
- Check I planned first: a Blender probe script that builds one plane tree end to end (mesh, cards, export,
  import in three.js) before writing the other species, because Blender 5.3's API differs from older versions.

## 5. Look notes from the reference photos (look-only)

From `refs/tower-hall/` and the site notes in `docs/modeling/tower-hall.md`:

- A brick-paver promenade runs from the south-west up to the Tower Hall portal, flanked by **two Canary Island
  date palms**.
- **Mediterranean fan palm** clumps (multi-trunk, low) stand either side of the portal.
- **Italian cypress**, about 18 m, close to the building.
- Two or three **very thin Mexican fan palms**, about 30 m, far taller than the tower's eaves; small crown, long
  bare trunk.
- A large **deodar cedar** on the south lawn; other dark conifers behind the lawn.
- The lawn is bright, mown and open; trees stand in bark-mulch beds at its edges.
- Scale reminders from the brief: mature plane tree 15 to 25 m, fan palms up to 25 m or more.

## 6. Species research (helper agent, finished; reproduced in full)

Everything below is the helper's report. Its sources were the City of San José street-tree layer and
iNaturalist (both fetched) plus search summaries; nothing was downloaded into the repo, no paid tools, no Google
Maps or Street View, no images.

### Verdicts on the five expected species

- **London plane: confirmed** as the dominant street tree on all four border streets (117 of 248 identified
  frontage trees, 47%). Inside campus it is only weakly documented.
- **Mexican fan palm: present, species split unresolved.** Fan palms (*Washingtonia*) are confirmed on campus,
  including along the Paseo de César Chávez axis. Observers split between *robusta* and *filifera*, and the city
  labels every campus-side fan palm *filifera*.
- **Canary Island date palm: confirmed on campus**, by citizen-science observations only (10 species-level,
  6 genus-level).
- **Coast redwood: confirmed inside campus** (62 geolocated observations). Refuted as a border-street tree: zero on
  the four streets.
- **Coast live oak: confirmed inside campus** (19 observations), with zero on the border streets.

### What the evidence is and is not

- **City inventory (fetched, primary data).** The City of San José Street Trees layer has 1,680 records in the
  project box, with species, height, canopy diameter and trunk diameter per tree.
- **iNaturalist (fetched, citizen science).** 375 geolocated observations of 22 tree taxa in the campus bounding
  box. Counts are observations, not trees, and species IDs are user-made.
- **SJSU documents (not opened).** No SJSU-published tree inventory, tree walk or arboretum page was found online.
  The WRT Campus Landscape Master Plan on Issuu serves only a blurb to a plain fetch; the About Place Journal essay
  on campus tree walks is behind a bot challenge (HTTP 403). Anything attributed to those two comes from
  search-result summaries and is unverified, including the line that the central plaza has "Washingtonia palms and
  the olive, oak and California Pepper trees that border it" and the essay's "at least 180 species, more than
  2,000 trees". The same summaries say a print-only list exists: Charles W. Bell, *The Trees of San José State
  University* (1990), in MLK Library Special Collections.
- **Dead ends.** OpenStreetMap has 10 untagged tree nodes on campus. Wikipedia's articles on the two paseos and the
  university mention no trees.
- **General knowledge.** Bark, leaf and seasonal descriptions in part B, and the mapping of grid positions to named
  places such as Tower Lawn, are the helper's general knowledge and are marked as such.

### Reference frame used below

Positions are given as **e / s**: metres east of the S 4th St centerline and metres south of the E San Fernando St
centerline. The frame was derived from the city tree rows; treat it as accurate to about 5 m. It is **not** the
game's world frame (origin Tower Hall): convert through lat/lon in the data pipeline, never in game code.

- The street grid is rotated 30° (east-west streets run toward N60°E).
- The campus block is 658 m (4th to 10th) by 554 m (San Fernando to San Salvador).
- 7th St axis (Paseo de César Chávez) is at e ≈ 335, and 9th St axis at e ≈ 552.
- Paseo de San Carlos is at s ≈ 355, and the San Antonio alignment at s ≈ 172.
- Derived corners (lat, lon): 4th/San Fernando 37.33584, -121.88602; 10th/San Fernando 37.33881, -121.87959;
  4th/San Salvador 37.33153, -121.88290; 10th/San Salvador 37.33449, -121.87647.

By general knowledge (not verified), e 40–200 / s 110–240 is the Tower Lawn and Tower Hall area, and
e 300–400 / s 150–350 is the central part of the Paseo de César Chávez.

### A. Species table

Source keys: **CSJ** = City of San José Street Trees layer. **iNat** = iNaturalist API. **WRT\*** = landscape master
plan on Issuu, search summary only. **APJ\*** = About Place Journal essay, search summary only.

| Common name | Botanical name | Where documented | Evidence | Confidence |
|---|---|---|---|---|
| London plane | *Platanus × acerifolia* (incl. 'Yarwood', 'Columbia') | All four border streets, both sidewalks: 55 of 127 identified campus-side trees, 62 of 121 on far sides. S 4th St west side is 36 of 38. Inside campus: 19 *Platanus* observations, species IDs unreliable | CSJ; iNat | Documented on adjacent streets, including campus-side sidewalks |
| Mexican fan palm | *Washingtonia robusta* | 17 observations inside campus; 4 at e 95–175 / s 145–205. Ten fan-palm observations line the 7th St axis at s 170–310 (3 *robusta*, 3 *filifera*, 4 genus-only). City: 2 on the north side of San Fernando (e 211, 296), none on campus-side rows | iNat; CSJ; WRT\* | Documented on campus (genus certain, species split unresolved) |
| California fan palm | *Washingtonia filifera* | City label for all 20 campus-side fan palms (groups below). 9 observations inside campus | CSJ; iNat | Documented on campus perimeter; label doubtful for the 4th St group |
| Canary Island date palm | *Phoenix canariensis* | Inside campus: 5 observations at the 7th St axis / Paseo de San Carlos crossing (e 310–352 / s 328–400), 6 at e 61–138 / s 137–189, 2 near 4th/San Salvador. City: 4 in the box, none on border streets | iNat; CSJ | Documented on campus (citizen science only) |
| Coast redwood | *Sequoia sempervirens* | 62 observations inside campus (52 flagged cultivated). Of 49 well-located ones, 37 fall at e 50–250 / s 200–350; densest 50 m cell is e 100–150 / s 250–300 (16). City: 1 in the box (S 14th St) | iNat; APJ\*; CSJ | Documented on campus; not a border-street tree |
| Coast live oak | *Quercus agrifolia* | 19 observations inside campus; 13 of 15 well-located at e 200–350 / s 150–300. Valley oak (13) and cork oak (10) share the sector. City: 3 in the box | iNat; APJ\*; WRT\*; CSJ | Documented on campus |
| California pepper | *Schinus molle* | 35 observations inside campus: 15 at e 300–400 / s 150–250 (both sides of the 7th St axis), 6 at the 4th St edge (e 0–50 / s 200–300). City: 11 in the box, none on frontage | iNat; WRT\*; CSJ | Documented on campus |
| Olive | *Olea europaea* | 11 observations, all at e 300–400 / s 200–300 on the 7th St axis. City: 1 in the box | iNat; WRT\* | Documented on campus |
| Ginkgo | *Ginkgo biloba* | S 10th St: 5 on the campus side, 9 on the east side. 30 observations inside campus: 11 at e 450–550 / s 200–250, 7 at e 300–350 / s 350–450 | CSJ; iNat | Documented on campus and adjacent street |
| Windmill palm | *Trachycarpus fortunei* | 19 on the S 4th St campus-side sidewalk, s 169–353 | CSJ | Documented on campus-side sidewalk (single source; recorded heights to 16 m are tall for the species) |
| American elm | *Ulmus americana* | San Salvador campus side e 570–644 (9, saplings in 2010). San Fernando north side e 233–256 (5, about 14 m). 2 on the S 8th St alignment inside the block | CSJ | Documented on adjacent streets, including campus side |
| Crape myrtle | *Lagerstroemia indica* | Second most common in the box (138), but near campus only on San Salvador south side (6) and 3 inside the block near the 8th St alignment. 14 scattered observations inside campus | CSJ; iNat | Documented on campus and adjacent streets (minor on both) |

**Campus-side fan palm groups.** The city labels all four groups *Washingtonia filifera*; the recorded sizes suggest
the label is not reliable for every group.

| Group | Position | Count | Recorded size | Reading |
|---|---|---|---|---|
| S 10th St west side | s 129–155 | 6 | 19–20 m tall, trunk 81–86 cm | Stout; fits *filifera* |
| S 4th St east side | s 485–504 | 6 | 22–25 m tall, trunk 46 cm | Slender; fits *robusta* better |
| San Fernando south side | e 103–278 | 6 | About 7 m in 2010, trunk recorded at 18 cm | Implausibly thin; juvenile or mis-measured |
| San Salvador north side | e 42 and e 671 | 2 | 18 m and 3 m | Too few to judge |

**Other candidates, and why they are not in the main table:**

- Chinese pistache: 33 in the box, all on S 11th–13th residential blocks; 1 campus observation. Not supported.
- Raywood ash: 40 in the box, on S 2nd, S 12th and E Santa Clara; none near campus. Not supported.
- Sweetgum: 12 in the box (S 13th); 1 campus observation. Not supported.
- Deodar cedar: 1 campus observation, none in the city box. (My own note: one large deodar is visible in the
  Tower Hall reference photos, section 5.)
- Italian stone pine: no record anywhere.
- Southern magnolia: 9 campus observations, mostly along the eastern Paseo de San Carlos; no frontage records. Minor.
- Chinese elm: 13 campus observations; 1 on San Fernando north side. Minor.
- Jacaranda: 19 campus observations (6 near the San Carlos axis); 3 on S 10th east side. Minor.
- Camphor: 6 on campus-side sidewalks (4 on S 4th at s 405–438). Minor.
- Tulip tree: 6 on campus-side sidewalks (5 on S 10th at s 215–276). Minor.

Other species with evidence but few records: northern catalpa (3 on S 4th St at s 388–398); trident maple (8 on San
Salvador south side); valley oak, cork oak and dawn redwood (13, 10 and 9 campus observations); Mediterranean fan
palm (15 campus observations, 8 of them at e 100–170 / s 160–190).

The species lining the Paseo de San Carlos and the 9th St mall are not established by anything the helper could
reach.

### B. Modelling facts

#### Dimensions

Metres unless marked. **Box 2010:** 10th / 50th / 90th percentiles from the city records in the box; these include
saplings, and 139 of 140 campus-side records have no update since the 2010 inventory, so treat them as a 2010
snapshot. **Citywide mature:** mean ± standard deviation for San José street trees with trunk diameter of 30 cm or
more, outliers still in. **Suggested range:** the helper's synthesis of those measurements and general knowledge.

| Species | Box 2010: height | Box 2010: crown radius | Box 2010: trunk cm (50th / 90th) | Citywide mature: height; radius; trunk cm | Suggested: height; radius; trunk |
|---|---|---|---|---|---|
| London plane (n=577) | 7.5 / 12.2 / 16.5 | 2.3 / 4.6 / 6.4 | 33 / 53 | 14.1±4.0; 5.9±2.8; 47±14 (n=10,437) | 13–18 (old rows 20–25); 5–7; 40–60 cm |
| Mexican fan palm (n=50) | 14.5 / 23.5 / 27.5 | 1.5 / 1.8 / 2.3 | 51 / 76 | 15.2±6.9; 2.0±1.1; 51±11 (n=4,295) | 18–27; 1.5–2.3; 35–50 cm, flared base |
| California fan palm (n=48, labels mixed) | 6.3 / 20.3 / 27.4 | 0.6 / 1.8 / 2.3 | 48 / 81 | 13.7±6.1; 2.1±0.8; 62±16 (n=1,399) | 12–20; 2–2.5; 60–90 cm |
| Canary Island date palm (n=4) | 7.9 / 8.8 / 9.1 | 2.7 / 3.6 / 3.8 | 65 / 108 | 10.2±4.3; 3.3±0.9; 80±21 (n=570) | 10–15; 3.5–5; 60–90 cm |
| Coast redwood (n=1) | 16.5 | 3.4 | 66 | 19.1±5.5, max 38; 3.8±1.1; 65±24 (n=1,747) | 20–30; 3.5–5; 70–130 cm |
| Coast live oak (n=3) | 7.7 / 7.9 / 13.3 | 2.8 / 3.2 / 8.8 | 30 / 87 | 10.3±3.2; 5.3±3.0; 55±24 (n=2,401) | 9–14; 5–9; 50–100 cm |
| California pepper (n=11) | 7.3 / 10.7 / 17.1 | 2.9 / 5.0 / 7.9 | 81 / 145 | 10.4±3.0; 4.8±1.7; 64±31 (n=646) | 9–14; 5–8; 60–120 cm |
| Olive (n=1) | 7.9 | 3.0 | 41 | 7.5±2.3; 3.3±1.3; 49±18 (n=543) | 6–9; 3–4.5; 30–60 cm |
| Ginkgo (n=29) | 2.4 / 10.7 / 13.7 | 0.5 / 2.7 / 4.9 | 36 / 61 | 11.1±3.1; 4.7±2.5; 47±15 (n=2,585) | 10–14; 3–5; 35–60 cm |
| Windmill palm (n=27) | 6.5 / 10.4 / 14.3 | 0.9 / 1.4 / 1.5 | 18 / 20 | All sizes: 6.5±3.0; 1.3±0.5; 25±12 (n=518) | 6–12; 1.2–1.5; 15–25 cm |
| American elm (n=28) | 4.9 / 13.3 / 28.6 | 0.9 / 3.7 / 7.4 | 58 / 113 | 16.7±6.5; 6.3±2.0; 81±26 (n=200) | 16–25; 6–9; 70–110 cm |
| Crape myrtle (n=136) | 3.7 / 6.1 / 8.1 | 1.5 / 2.3 / 3.7 | 15 / 23 | All sizes: 4.8±1.8; 1.8±1.4; 11±8 (n=20,116) | 4–7; 1.5–3; 10–25 cm |

Two cautions on these numbers:

- The inventory's crown radius for Canary Island date palm reads low against general knowledge (fronds 4–5.5 m
  long), so the suggested range is wider.
- Trees that were young in 2010 will be much larger in current lidar. That applies to the plane row on S 10th St at
  s 381–531 (9–11 m then) and the elm saplings on San Salvador (5 m then). Trust lidar for size and the inventory
  for species.

#### Appearance (general knowledge, not from fetched sources)

- **London plane.** Deciduous. Broad rounded to oval crown on a straight trunk that runs well into the crown; a few
  large ascending limbs. Bark flakes in plates, giving a camouflage mottle of olive, cream, tan and grey. Leaves
  maple-like, 3–5 lobes, 12–25 cm wide, mid-green. June: full dense canopy. December: mostly bare, some tan leaves
  clinging, seed balls of about 3 cm hanging on long stalks.
- **Mexican fan palm.** Evergreen, same in December and June. Single very slender trunk, often gently curved,
  flared at the base; small near-spherical crown only at the top, 3–4.5 m across. Glossy bright green fans 1–1.5 m
  across with drooping tips. Trunk grey-brown and ringed, with red-brown cross-hatched leaf bases under the crown.
  A tan skirt of dead fronds if untrimmed; managed palms usually show only a short collar.
- **California fan palm.** Evergreen. Same layout as the Mexican fan palm, but the trunk is a thick grey column with
  little base flare, the crown is larger and more open (4–5 m across), the leaves are grey-green with conspicuous
  white threads, and the skirt is dense and long if untrimmed.
- **Canary Island date palm.** Evergreen, no seasonal change. Massive column trunk with diamond-pattern leaf scars;
  a swollen "pineapple" of trimmed leaf bases just under the crown. Crown a dense full hemisphere of 80–120 arching
  feather fronds 4–5.5 m long, deep green. Orange fruit stalks in summer and autumn.
- **Coast redwood.** Evergreen, the same dark green in both months. Narrow cone with a dead-straight trunk to the
  tip; branches in horizontal to drooping tiers; base flared. Bark thick, fibrous, deeply furrowed, red-brown.
  Foliage in flat sprays of 1.5–2.5 cm needles, dark green above with whitish bands below.
- **Coast live oak.** Evergreen, dark year-round. Dense rounded dome, usually wider than tall; short stout trunk
  dividing low into heavy crooked limbs. Bark smooth pale grey when young, dark grey and broadly ridged when old.
  Leaves 2.5–6 cm, stiff, cupped, spiny-toothed, dark glossy green. Spring: a lighter flush of new leaves and
  yellowish catkins.
- **California pepper.** Evergreen. Broad rounded crown with strongly weeping branchlets; short, gnarled, burled
  trunk. Bark rough, light grey-brown, deeply fissured. Leaves 15–30 cm, feather-like with many narrow leaflets,
  light green and lacy. December: hanging clusters of rose-pink berries on female trees.
- **Olive.** Evergreen. Low rounded irregular crown, often multi-trunked; trunks grey, gnarled and knobby with age.
  Leaves narrow, 4–8 cm, grey-green above and silvery beneath, so the canopy reads silver-grey.
- **Ginkgo.** Deciduous. Narrowly pyramidal when young with sparse, stiff, wide-angled branches; an irregular oval
  later. Bark light grey-brown, ridged. Leaves fan-shaped, 5–8 cm. June: fresh mid-green. Uniform clear yellow in
  late November, dropping within days; bare and angular by late December.
- **Windmill palm.** Evergreen. Small solitary fan palm with a compact head. Trunk slender, wrapped in dark brown
  hairy fibre, so it looks shaggy and often thicker toward the top. Leaves stiff dark green fans about 1 m across.
- **American elm.** Deciduous. Vase shape; the trunk divides at 3–6 m into steeply ascending limbs that arch out to
  drooping tips. Bark dark grey with interlacing ridges. Leaves 7–15 cm, doubly toothed, dark green. June: full
  green. December: bare, fine-twigged, fan-shaped silhouette, after turning yellow in November.
- **Crape myrtle.** Deciduous. Small vase shape, multi-stemmed or trained to one short trunk. Bark smooth and
  peeling, mottled pale grey, tan, cinnamon and pink. Leaves 3–7 cm, oval. June: full green; pink, magenta, lavender
  or white flower clusters follow from July to September. December: bare sculptural stems with brown seed capsules
  at the tips, after orange-red colour in November.

### C. Telling species apart from height and crown radius only

Calibrated on 1,418 measured street trees in the box, mostly 2010 measurements. The campus interior has a different
mix, so apply the location hints. H is height and R is crown radius.

1. **H ≥ 15 m and R ≤ 2.5 m: fan palm (*Washingtonia*).** In the street data, 74 of 78 such trees are *Washingtonia*
   (95%). The rule catches 74 of 99; the misses are short or young palms. Default to the slender Mexican fan palm,
   and use the stout California fan palm for the S 10th St group.
2. **H 6–15 m and R ≤ 1.5 m: small palm.** Windmill palm on S 4th St, or a juvenile fan palm elsewhere.
3. **H ≥ 18 m, R 3–5.5 m, inside campus and not on a sidewalk row: coast redwood.** Redwoods sit near H/R of 5, so a
   ratio-only rule would call them palms; the radius floor of 3 m separates them. Tall narrow broadleaves and
   eucalypts overlap this class: in street data, "H ≥ 12 and H/R ≥ 5" also matched 11 planes, 6 spotted gums, 4 elms
   and 4 ginkgos. Use the redwood sector (e 50–250 / s 200–350) as a prior.
4. **H ≥ 15 m and R ≥ 5 m: large broadleaf, London plane on the border streets.** In street data, 62 of 94 are plane;
   the rest are mostly spotted gum and elms.
5. **H 8–15 m and R ≥ 4 m: London plane.** In street data, 238 of 329 (72%).
6. **R at least half of H, with H 8–14 m, inside campus: broad evergreen dome.** Coast live oak, California pepper,
   camphor or Chinese elm. The median H/R in the box is 2.2–2.4 for pepper, camphor and Chinese elm, against 2.9 for
   plane.
7. **H ≤ 6 m and R ≤ 3 m: small ornamental.** Crape myrtle is the most likely single species (61 of 263), followed by
   young planes, zelkova and trident maple.
8. **Canary Island date palm cannot be separated on H and R alone.** At 8–15 m tall with a 3–5 m radius it looks like
   a medium broadleaf. Use the location priors (7th St axis at the San Carlos crossing, and e 61–138 / s 137–189) or
   the crown shape.

Street-tree mix by height class, as a fallback prior:

| Height | Trees | Most likely species |
|---|---|---|
| Under 5 m | 198 | Crape myrtle 23%, zelkova 10%, London plane 8% |
| 5–8 m | 335 | Crape myrtle 23%, London plane 17%, white ash 7% |
| 8–12 m | 406 | London plane 53% |
| 12–16 m | 290 | London plane 76% |
| 16–20 m | 86 | London plane 67%, fan palms 17% |
| 20–25 m | 50 | Fan palms 58%, London plane 16%, English elm 16% |
| 25 m and over | 49 | Fan palms 61%, spotted gum 18%, American elm 12% |

### D. City inventory

#### Endpoint and terms

- **Layer:** `https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510` ("Street Trees",
  points, 2,000 records per request; JSON, geoJSON and PBF listed as supported).
- **Query that was run:**
  `https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510/query?where=1%3D1&geometry=-121.8870,37.3315,-121.8745,37.3400&geometryType=esriGeometryEnvelope&inSR=4326&outSR=4326&spatialRel=esriSpatialRelIntersects&outFields=OBJECTID,NAMESCIENTIFIC,STREETNAME,ADDRESSNUM,HEIGHT,DIAMETER,TRUNKDIAM,VACANTSITE&orderByFields=OBJECTID&f=json`
  It returns all 1,680 records in one page.
- **Useful fields:** `NAMESCIENTIFIC`, `HEIGHT` (ft), `DIAMETER` (canopy diameter, ft), `TRUNKDIAM` (in), `STREETNAME`,
  `ADDRESSNUM`, `VACANTSITE`. The real street trees could be placed directly from this.
- **License:** the open-data catalogue entry (`https://data.sanjoseca.gov/dataset/street-tree`) returns
  `license_id: cc-by`, with license title and URL empty. The layer's copyright text is "City of San Jose". No
  separate terms-of-use text was retrieved. **CC BY is not CC0: ask the lead before any of it ships.**
- **Scope:** the layer's own description excludes "trees on private property or large lots", which is why the campus
  interior is empty.
- **Percentiles:** the server rejected percentile statistics (HTTP 500), so the citywide figures are means and
  standard deviations.

#### Histogram for the box

Of the 1,680 records, 177 are vacant sites and 62 are unidentified, leaving 1,441 identified trees. Four records have
impossible heights (over 50 m) and are excluded from size statistics. Cultivars are merged to species.

| Rank | Species | Count |
|---|---|---|
| 1 | *Platanus × acerifolia*, London plane | 578 |
| 2 | *Lagerstroemia indica*, crape myrtle | 138 |
| 3 | *Washingtonia filifera*, California fan palm | 53 |
| 4 | *Washingtonia robusta*, Mexican fan palm | 51 |
| 5 | *Fraxinus angustifolia* 'Raywood', Raywood ash | 40 |
| 6 | *Pistacia chinensis*, Chinese pistache | 33 |
| 7 | *Magnolia grandiflora*, southern magnolia | 32 |
| 8 | *Ginkgo biloba*, ginkgo | 29 |
| 9 | *Ulmus americana*, American elm | 28 |
| 10 | *Trachycarpus fortunei*, windmill palm | 27 |
| 11 | *Betula pendula*, European white birch | 27 |
| 12 | *Fraxinus americana*, white ash | 25 |
| 13 | *Zelkova serrata*, Japanese zelkova | 24 |
| 14 | *Jacaranda mimosifolia*, jacaranda | 21 |
| 15 | *Acer buergerianum*, trident maple | 16 |
| 16 | *Ulmus parvifolia*, Chinese elm | 15 |
| 17 | *Liriodendron tulipifera*, tulip tree | 15 |
| 18 | *Corymbia maculata*, spotted gum | 13 |
| 19 | *Liquidambar styraciflua*, sweetgum | 12 |
| 20 | *Cinnamomum camphora*, camphor | 11 |
| 21 | *Schinus molle*, California pepper | 11 |
| 22 | *Ulmus propinqua* 'JFS Bieberich', Emerald Sunshine elm | 11 |
| 23 | *Tilia tomentosa*, silver linden | 11 |
| 24 | *Prunus cerasifera*, purple-leaf plum | 10 |
| 25 | *Pyrus calleryana*, Callery pear | 10 |

Further down: Canary Island date palm 4, coast live oak 3, coast redwood 1, olive 1.

#### Dominant species on each border street

Trees were assigned to streets by position, not by the `STREETNAME` field. The city files the whole SJSU frontage on
all four sides under "150 E SAN FERNANDO ST" (137 records), so a name-based tally credits 4th Street's palms to San
Fernando.

| Street segment | Campus side | Opposite side |
|---|---|---|
| E San Fernando St, 4th to 10th | 13 trees: California fan palm 6 (city label), London plane 5, camphor 1, ginkgo 1 | 28 trees and 9 vacant sites: London plane 10, American elm 5 plus 5 unidentified elms, Mexican fan palm 2 |
| S 4th St, San Fernando to San Salvador | 53 trees: London plane 19, windmill palm 19, California fan palm 6 (city label), camphor 4, catalpa 3 | 38 trees: London plane 36, eucalyptus 2 |
| E San Salvador St, 4th to 10th | 23 trees and 3 vacant sites: London plane 9, American elm 9, California fan palm 2 | 23 trees and 6 vacant sites: trident maple 8, crape myrtle 6, birch 2 |
| S 10th St, San Fernando to San Salvador | 38 trees: London plane 22, California fan palm 6, tulip tree 5, ginkgo 5 | 32 trees and 10 vacant sites: London plane 14, ginkgo 9, jacaranda 3 |

**Pedestrian malls.** The city has no records on the Paseo de San Carlos, the Paseo de César Chávez or the 9th St
mall. Records named S 7TH ST, S 9TH ST, E SAN CARLOS ST and PASEO DE SAN ANTONIO in the box are city blocks outside
campus. Only 9 records fall inside the block: eight along the S 8th St alignment within about 170 m of San Salvador
(London plane 2, American elm 2, white ash 1, crape myrtle 3) and one African sumac near 4th/San Carlos.

#### Order of trees along the campus-side rows

- **S 4th St, east side** (s, north to south): planes 27–163; windmill palms 169–353; catalpas 388–398; camphors
  405–438; six fan palms 485–504; planes 513–525.
- **S 10th St, west side** (s, north to south): ginkgos 43–102; planes 110–117; six fan palms 129–155; tulip trees
  215–276; planes 302–344; a regular plane row 381–531 at 8–9 m spacing.
- **E San Fernando St, south side** (e, west to east): planes 28–69 at about 10 m spacing; fan palms at 103, 124, 195,
  235, 269 and 278; camphor 557; ginkgo 662 at the 10th St corner.
- **E San Salvador St, north side** (e, west to east): planes from the 4th St corner to 60, with a fan palm at 42;
  tulip tree 94; no records from 100 to 410; camphor 414, birch 423, plane 449; planes 520–533; an elm row 570–644
  at about 9 m spacing.

### E. URLs the helper relied on

- `https://geo.sanjoseca.gov/server/rest/services/OPN/OPN_OpenDataService/MapServer/510` and its `/query` endpoint
- `https://data.sanjoseca.gov/dataset/street-tree` and `https://data.sanjoseca.gov/api/3/action/package_show?id=street-tree`
- `https://api.inaturalist.org/v1/observations/species_counts` (core campus box 37.3335..37.3367, -121.8840..-121.8790:
  479 plant taxa, 1,801 observations)
- `https://api.inaturalist.org/v1/observations` (campus box 37.3313..37.3390, -121.8862..-121.8763: 375 observations
  of 22 tree taxa)
- `https://issuu.com/wrtdesign/docs/wrt_sjsu-landscape-master-plan` (blurb only)
- `https://aboutplacejournal.org/issues/trees/contents/lisa-francesca/` (blocked; search summaries only)
- `https://reports.aashe.org/institutions/san-jose-state-university-ca/report/2016-08-26/OP/grounds/OP-10` (search
  summary only: SJSU not Tree Campus USA-recognized in 2016)
- `https://overpass-api.de/api/interpreter` (OpenStreetMap; no usable tree data)
- `https://en.wikipedia.org/w/api.php` (no tree content)
