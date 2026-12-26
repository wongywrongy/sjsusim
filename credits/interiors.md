# Interiors

Nothing downloaded ships. Every room, piece of furniture and fixture comes from the scripts in `blender/interiors/kit/`,
`blender/interiors/student_union/` and `blender/interiors/academic/`. The textures in `public/models/interiors/kit/` are drawn by
`kit/textures.py` and `kit/signs.py`; no photo is used. The lettering is invented.

Fonts drawn into the sign textures, both as shipped with matplotlib. The font files themselves don't ship.

| Font | Author | License | URL |
|---|---|---|---|
| STIX General | STI Pub Companies | STIX Font License (2010), free to use | https://www.stixfonts.org |
| DejaVu Sans | DejaVu fonts team, from Bitstream Vera | Bitstream Vera license, free to use | https://dejavu-fonts.github.io |

Floor plans and photos of the Student Union in `refs/` were only looked at. The rooms of the twelve generated classroom buildings are invented.

## Files

- `public/models/interiors/art_building/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/business_tower/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/central_classroom/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/clark_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/dudley_moorhead_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/dwight_bentel_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/engineering/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/hugh_gillis_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/kit.glb`: our own model, built by the scripts in `blender/interiors/`.
- `public/models/interiors/macquarrie_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/music_building/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/spartan_complex/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/student_union/atrium.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/ballroom.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/bowling.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/coffee.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/corridor.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/east.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/foyer.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/foyer_w.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/link.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/meeting3.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/north.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/square.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/upper.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union/west.glb`: our own model, built by `blender/interiors/student_union/`.
- `public/models/interiors/student_union_kit.glb`: our own model, built by the scripts in `blender/interiors/`.
- `public/models/interiors/washington_square_hall/main.glb`: our own model, built by `blender/interiors/academic/`.
- `public/models/interiors/kit/*.webp`: our own textures, drawn by `blender/interiors/kit/textures.py` and `signs.py`.
- `public/data/interiors/art_building.json`, `public/data/interiors/business_tower.json`, `public/data/interiors/central_classroom.json`, `public/data/interiors/clark_hall.json`, `public/data/interiors/dudley_moorhead_hall.json`, `public/data/interiors/dwight_bentel_hall.json`, `public/data/interiors/engineering.json`, `public/data/interiors/hugh_gillis_hall.json`, `public/data/interiors/index.json`, `public/data/interiors/kit.json`, `public/data/interiors/macquarrie_hall.json`, `public/data/interiors/music_building.json`, `public/data/interiors/spartan_complex.json`, `public/data/interiors/student_union.json`, `public/data/interiors/student_union_kit.json`, `public/data/interiors/washington_square_hall.json`: our own work, written by the same scripts.
- `public/models/interiors/student_union_corner*`, `public/data/interiors/student_union_corner*`: our own work, built, drawn and lit by `blender/interiors/student_union/corner/`. The lettering is drawn with open fonts from TeX Live 2025 (listed in `corner/art.py`; all SIL Open Font License, except Cyklop, GUST Font License, and Punk Nova by Khaled Hosny, own free terms: unlimited copying, https://ctan.org/pkg/punknova); no font file ships.
