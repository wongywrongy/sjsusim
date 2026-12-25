# Surfaces

One shared detail layer on every wall and roof: landmark models and generated buildings alike. Each building keeps its
own colour, lettering, lightmap and Light's shading; this adds what a flat colour lacks.

- **Close up:** grain and relief of the material (normal, height, roughness), at real scale, laid in world space along
  the street grid. It fades out by 60 m (90 m at high).
- **From across the street:** blotches and mottling, rain streaks hanging from the top edge of each piece of wall,
  joints, painted-over patches, dirt and splash at the foot.

## Run it

    systems.ts:  createSlot({ id: 'surfaces', name: 'surfaces', background: true, load: async () => (await import('../surfaces')).createSurfaces() })
    lab:         /labs/surfaces/game.html?pos=178,0&look=60,3&time=15.5&quality=medium      (surfaces=0: without, strength=0..1)
    textures:    python -I -X utf8 labs/surfaces/tools/build_layers.py  &&  node labs/surfaces/tools/pack.mjs
    test:        npx vitest run src/surfaces

The system finds building materials as they stream in: groups named `model:<id>` and the facade kit's materials
(`facade:<family>`). A loader that wants the layer in a model's first compile calls `enrolModel(root)` itself.
Off at the low level.

## How it works

| File | What |
|---|---|
| `classes.ts` | Class of a material from its name (rules plus a small table; unknown names get `mixed`), and the numbers per class. |
| `chunks.ts` | The shader text, added once to three's chunks behind `#ifdef SF_ON`: in front of `lights_physical_fragment` (colour, roughness, normal) and in front of `aomap_fragment` (foot of the wall). Light's chunks are untouched. |
| `enrol.ts` | Gives a material the define and the uniforms of its class (shared per class, so one number changes every wall of that kind). `wallDrops()` works out, per vertex, how far it lies below the top of its piece of wall: that is where streaks hang from. |
| `index.ts` | The game system: loads the texture, scans the scene. |
| `pack.ts` | Generated: which layer of the texture is what. |

Per wall pixel at medium: two texture reads (the class's grain layer; the wear layer, 16 m across), no extra draw
calls. High adds the colour layer and a second, larger look at the grain. The texture is one KTX2 array:
`detail_1k.ktx2` (9 layers, 12.6 MB on the graphics card) at medium, `detail_2k.ktx2` (13 layers, 72.7 MB) at high.

Protected: pixels that are smooth or metallic (glass and signs inside an atlas) get nothing, and the colour is
multiplied by something that averages 1.

## Weak or guessed

- Streaks hang from the top of every connected piece of wall, also where a roof overhang would keep the wall dry.
  Under window sills they only appear on generated buildings (from the kit's shade byte).
- Joints are a regular grid in world space; they do not know where the model's windows and doors are.
- The foot of the wall needs Light's ground height; without Light there is no dirt band. On raised terraces the band
  is missing.
- Walls that are not on the street grid get the grain stretched, by up to 1.4 at 45 degrees.
- Brick and roof tile get grit only: models bring their own picture of the courses, and relief that shifts with the
  view is not built.
- Stone shares the precast grain. The class of most materials comes from its name, not from looking at the building.
- A material is found after its first compile, so it compiles twice, and the streak data costs about 0.5 s of main
  thread in total as models stream in.
