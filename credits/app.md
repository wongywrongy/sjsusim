# App shell credits

## Textures, models and sounds

None. The app shell ships no third-party art. The sky, the clouds, the painted ground map and the plain buildings it
draws until other tracks take over are made by code written for this project (`src/app/light.ts`, `terrain.ts`,
`buildings.ts`), from the OpenStreetMap-derived files credited under geodata.

## Code that ends up in the build

Libraries, not assets, listed because their files are part of what a player downloads.

| Files in `dist/assets/` | Name | Author | License | URL |
|---|---|---|---|---|
| `main-*.js`, `gltf-*.js` (bundled) | three.js 0.188, with its GLTF, Draco and KTX2 loaders | three.js authors | MIT | https://github.com/mrdoob/three.js |
| `draco_decoder*.wasm`, `draco_decoder*.js`, `draco_wasm_wrapper*.js` | Draco mesh decoder (the copy shipped with three.js) | Google | Apache 2.0 | https://github.com/google/draco |
| `basis_transcoder*.wasm`, `basis_transcoder*.js` | Basis Universal texture transcoder (the copy shipped with three.js) | Binomial LLC | Apache 2.0 | https://github.com/BinomialLLC/basis_universal |
| in `gltf-*.js` | meshoptimizer decoder | Arseny Kapoulkine | MIT | https://github.com/zeux/meshoptimizer |
| in `gltf-*.js` | KTX-Parse and zstddec (KTX2 container reading) | Don McCurdy | MIT | https://github.com/donmccurdy/KTX-Parse , https://github.com/donmccurdy/zstddec |
| in `main-*.js` | earcut (polygon triangulation) | Mapbox | ISC | https://github.com/mapbox/earcut |

## Used for testing only, not shipped

Two small sample textures from the three.js repository (`examples/textures/ktx2/2d_etc1s.ktx2` and `2d_uastc.ktx2`)
were downloaded into `.tmp/app/` to check that KTX2 textures inside a GLB load. They are not in `public/` or `dist/`.
