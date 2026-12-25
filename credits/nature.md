# Nature and ground credits

Every third-party source behind `public/textures/nature/ground/` and `public/models/nature/furniture/`.
Trees have their own file: `credits/nature-trees.md`.

## Ground textures (`public/textures/nature/ground/`)

All CC0 1.0 (public domain). Each was downloaded at 1K, resized to 1024 and 512 px and repacked by
`labs/nature/tools/build-textures.mjs`: `<layer>_albedo_<size>.webp` holds the colour, `<layer>_nrm_<size>.webp` holds
the normal (x, y) and the roughness. `ground.json` in the same folder repeats the source, author and license of every
layer, plus its real-world tile size and mean colour.

| Files | Name | Author | License | URL |
|---|---|---|---|---|
| `grass_albedo_*.webp`, `grass_nrm_*.webp` | Grass 001 | Lennart Demes (ambientCG) | CC0 1.0 | https://ambientcg.com/view?id=Grass001 |
| `concrete_albedo_*.webp`, `concrete_nrm_*.webp` | Brushed Concrete 03 | Amal Kumar (Poly Haven) | CC0 1.0 | https://polyhaven.com/a/brushed_concrete_03 |
| `pavers_albedo_*.webp`, `pavers_nrm_*.webp` | Herringbone Brick 03 | Charlotte Baglioni (Poly Haven) | CC0 1.0 | https://polyhaven.com/a/herringbone_brick_03 |
| `asphalt_albedo_*.webp`, `asphalt_nrm_*.webp` | Asphalt 04 | Jenelle van Heerden, Sergej Majboroda (Poly Haven) | CC0 1.0 | https://polyhaven.com/a/asphalt_04 |
| `mulch_albedo_*.webp`, `mulch_nrm_*.webp` | Wood Chips | eye-candy.xyz (Poly Haven) | CC0 1.0 | https://polyhaven.com/a/wood_chips |
| `soil_albedo_*.webp`, `soil_nrm_*.webp` | Dirt | Charlotte Baglioni (Poly Haven) | CC0 1.0 | https://polyhaven.com/a/dirt |

Licenses: https://polyhaven.com/license and https://docs.ambientcg.com/license/.

## Street furniture (`public/models/nature/furniture/`)

Bench, picnic table, lamp post, bike rack, waste bin and bollard are original models, built from nothing by
`blender/nature/furniture/build_furniture.py`. They use no textures and no third-party geometry: colour, wear and
ambient occlusion are vertex colours computed by the script. Nothing to credit.

## Code

| Package | Use | License | URL |
|---|---|---|---|
| clipper2-ts 3.0.1 | polygon clipping and offsetting in the ground builder | BSL-1.0 | https://github.com/countertype/clipper2-ts |
| earcut 3 | polygon triangulation in the ground builder | ISC | https://github.com/mapbox/earcut |

## Everything else

Grass blades, wind, mowing stripes, paving joints, lane paint, water ripples and the tiling noise are shader and
builder code written for this project (`src/nature/`). No SJSU logos, seals or mascot art; nothing from Google Maps,
Street View or 3D Tiles; nothing textured from `refs/`.
