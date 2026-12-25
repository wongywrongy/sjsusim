# Light credits

Everything behind `src/light/`. The track ships no texture, model, font or package of its own: sky, clouds, shadows,
lamp posts and glows are computed or built by our code, so `public/textures/light/` does not exist.

## Data that ships

| Files | Name | Author | License | URL |
|---|---|---|---|---|
| `src/light/stars.ts` (275 stars: position, brightness, color) | Wikidata, items with an HR number, queried 2026-12-24 by `labs/light/tools/build-stars.mjs` | Wikidata contributors | CC0 1.0 | https://www.wikidata.org/wiki/Wikidata:Licensing |

## Data used by the tests only

| Files | Name | Author | License | URL |
|---|---|---|---|---|
| `src/light/horizons.fixture.json` (sun and moon positions on a few dates) | JPL Horizons On-Line Ephemeris System, retrieved 2026-12-24 | J. D. Giorgini and the JPL Solar System Dynamics Group, NASA/JPL | Published by NASA/JPL without a license text; numbers only, not part of the game | https://ssd.jpl.nasa.gov/horizons/ |

## Methods

Written by us from the published descriptions; no code was copied.

| What | Source |
|---|---|
| Sun position | J. Meeus, *Astronomical Algorithms*, 2nd ed. (1998), chapter 25, the low-precision series that NOAA's solar calculator also uses |
| Moon position | The same book, chapter 47, largest terms only |
| Sky and haze color | S. Hillaire, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique", *Computer Graphics Forum* 39(4), 2020 |
| Light sent back by standing leaves and grass | The Lommel-Seeliger law, standard in planetary photometry |

three.js itself (MIT) is credited by the app shell in `credits/app.md`.
