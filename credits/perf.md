# Streaming and performance credits

## Textures, models and sounds

None.

## Data that ships

- `public/data/tiles/**`: generated buildings, made by `tools/assets/build-tiles.ts` from the project's building data. Outlines © OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright. Heights from USGS lidar (public domain).

- `public/models/gpu/sharp/**`: our own copies, at full quality, of the pictures in the hand-made models, taken out of `public/models/**` by `tools/assets/gpu-models.mjs`. Each has the credit of its model.
- `public/models/gpu/less/**`: our own copies of `public/models/people/**` without the largest size of their pictures, made by the same script. Each has the credit of its model.

## Tools

Used on this PC to make and check files. Nothing of them is in the build.

| Name | Author | License | URL |
|---|---|---|---|
| glTF Transform | Don McCurdy | MIT | https://github.com/donmccurdy/glTF-Transform |
| meshoptimizer | Arseny Kapoulkine | MIT | https://github.com/zeux/meshoptimizer |
| ktx2-encoder | Hu Song | MIT | https://github.com/gz65555/ktx2-encoder |
| Basis Universal (inside ktx2-encoder) | Binomial LLC | Apache 2.0 | https://github.com/BinomialLLC/basis_universal |
| sharp, with libvips | Lovell Fuller and others | Apache 2.0, LGPL 3 | https://github.com/lovell/sharp |
| fflate (the copy shipped with three.js) | Arjun Barrett | MIT | https://github.com/101arrowz/fflate |
