"""Kit for interiors: pure Python (numpy only), no Blender needed to build.

mesh.py       triangles with a surface per face, second UV set, GLB files
surfaces.py   what things are made of: texture layer, size of the pattern, gloss, default colour
interior.py   one building: every call writes what you walk on, what stops you and what you see at the same time
parts.py      stairs, railings, storefronts, doors, ceilings, light fittings
furniture.py  chairs, tables, counters, lamps ... with their solids, spots and lights
textures.py   draws the texture layers
simple.py     a whole classroom building from a short spec

Axes: u right, v back, h up, in the building's own grid (furniture: x forward, y left, h up). GLB files hold
X = u, Y = h, Z = -v; the game turns a building into place with the `frame` in its JSON file.
"""
