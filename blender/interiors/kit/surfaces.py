"""What things are made of. One table for the builder and the game: it is written into public/data/interiors/kit.json.

Every face in a GLB carries a colour and the number of a surface. A surface says which picture is laid over the colour,
how large that picture is in metres, how glossy the thing is, and whether it glows. So a whole zone, architecture and
furniture alike, draws with one material.
"""

# Pictures, in the order of the texture array. textures.py draws them. RGB is multiplied by the colour, alpha is the relief.
LAYERS = ["plain", "terrazzo", "board", "cast", "plank", "oak", "mahogany", "brushed", "carpet", "acoustic", "tile", "fabric", "pebbles", "signs", "pictures", "dots"]

# name: layer, repeat (m; must divide 12), roughness, metalness, relief, glow, opacity, tone drift, default colour
#   glow > 0: lit by its own lamp; glow < 0: a skylight's white well, as bright as the sky outside.
#   tone drift: slow lighter and darker patches so large areas never look printed.
T = {
    "paint": ("plain", 3, 0.82, 0, 0.15, 0, 1, 0.05, "#e9e7e0"),
    "gypsum": ("plain", 3, 0.95, 0, 0.1, 0, 1, 0.03, "#f1f0ec"),
    "satin": ("plain", 3, 0.42, 0, 0.05, 0, 1, 0.02, "#dcdcda"),
    "laminate": ("plain", 2, 0.38, 0, 0.03, 0, 1, 0.02, "#c9c5ba"),
    "solidstone": ("plain", 2, 0.18, 0, 0.0, 0, 1, 0.01, "#f3f3f0"),
    "plastic": ("plain", 1, 0.48, 0, 0.1, 0, 1, 0.0, "#e8e8e6"),
    "rubber": ("plain", 1, 0.92, 0, 0.1, 0, 1, 0.04, "#232424"),
    "leather": ("plain", 1, 0.55, 0, 0.5, 0, 1, 0.06, "#55514d"),
    "powder": ("plain", 1, 0.5, 0, 0.1, 0, 1, 0.0, "#3a3c3e"),
    "chrome": ("plain", 1, 0.14, 1, 0.0, 0, 1, 0.0, "#d6d8da"),
    "steel": ("brushed", 1, 0.3, 1, 0.05, 0, 1, 0.03, "#c4c6c8"),
    "alu": ("brushed", 1, 0.42, 0.85, 0.05, 0, 1, 0.02, "#b4b8ba"),
    "terrazzo": ("terrazzo", 0.75, 0.16, 0, 0.0, 0, 1, 0.05, "#cfcdc2"),
    "terrazzo_step": ("terrazzo", 0.75, 0.34, 0, 0.0, 0, 1, 0.06, "#d8d3bf"),
    "board": ("board", 3, 0.86, 0, 1.0, 0, 1, 0.14, "#8f8b80"),
    "cast": ("cast", 3, 0.84, 0, 0.6, 0, 1, 0.12, "#98948a"),
    "beam": ("cast", 3, 0.8, 0, 0.45, 0, 1, 0.06, "#e6dfcd"),
    "plank": ("plank", 2, 0.24, 0, 0.25, 0, 1, 0.08, "#ffffff"),
    "oak": ("oak", 1.2, 0.42, 0, 0.15, 0, 1, 0.05, "#ffffff"),
    "mahogany": ("mahogany", 1.2, 0.34, 0, 0.1, 0, 1, 0.06, "#ffffff"),
    "carpet": ("carpet", 2, 0.97, 0, 0.8, 0, 1, 0.05, "#ffffff"),
    "acoustic": ("acoustic", 1.2, 0.96, 0, 0.7, 0, 1, 0.03, "#ecebe6"),
    "tile": ("tile", 1.2, 0.3, 0, 0.6, 0, 1, 0.04, "#9a9c9a"),
    "fabric": ("fabric", 0.5, 0.95, 0, 0.6, 0, 1, 0.05, "#4d4a47"),
    "dots": ("dots", 0.6, 0.9, 0, 0.4, 0, 1, 0.03, "#ffffff"),
    "pebbles": ("pebbles", 1.5, 0.62, 0, 1.0, 0, 1, 0.1, "#ffffff"),
    "sign": ("signs", 8, 0.55, 0, 0.0, 0, 1, 0.0, "#ffffff"),
    "picture": ("pictures", 8, 0.45, 0, 0.0, 0, 1, 0.0, "#ffffff"),
    "screen": ("pictures", 8, 0.12, 0, 0.0, 1.1, 1, 0.0, "#ffffff"),
    "exit": ("signs", 8, 0.4, 0, 0.0, 1.6, 1, 0.0, "#ffffff"),
    "lamp": ("plain", 1, 0.5, 0, 0.0, 5.0, 1, 0.0, "#fff4e2"),
    "lamp_soft": ("plain", 1, 0.5, 0, 0.0, 2.6, 1, 0.0, "#fff3df"),
    "skywell": ("plain", 3, 0.9, 0, 0.1, -0.9, 1, 0.04, "#eef1f2"),
    "stripe": ("plain", 1, 0.4, 0, 0.0, 0, 1, 0.0, "#2c3558"),
    "backglass": ("plain", 3, 0.06, 0, 0.0, 0, 1, 0.02, "#234e43"),
    # see-through
    "glass": ("plain", 3, 0.04, 0, 0.0, 0, 0.1, 0.0, "#b9d3cb"),
    "glass_edge": ("plain", 3, 0.08, 0, 0.0, 0, 0.55, 0.0, "#6fae9b"),
    "glass_teal": ("plain", 3, 0.05, 0, 0.0, 0, 0.66, 0.0, "#2f6b60"),
    "glass_yellow": ("plain", 3, 0.05, 0, 0.0, 0, 0.8, 0.0, "#c9b22c"),
    "glass_frost": ("plain", 3, 0.45, 0, 0.0, 0, 0.72, 0.0, "#cfd8d6"),
    "glass_sky": ("plain", 3, 0.05, 0, 0.0, 0, 0.12, 0.0, "#cfe0e8"),
    "glass_door": ("plain", 3, 0.06, 0, 0.0, 0, 0.42, 0.0, "#46625e"),     # as dark as the glass of the outer walls
}
SEE_THROUGH = {"glass", "glass_edge", "glass_teal", "glass_yellow", "glass_frost", "glass_sky", "glass_door"}
NAMES = list(T)
INDEX = {n: i for i, n in enumerate(NAMES)}
TINT = {n: v[8] for n, v in T.items()}
REPEAT = {n: v[1] for n, v in T.items()}
BUCKET = {n: "glass" if n in SEE_THROUGH else "solid" for n in NAMES}


def table():
    """For kit.json: one row per surface, in the order of the numbers stored in the GLB files."""
    return dict(layers=LAYERS, rows=[[LAYERS.index(v[0]), v[1], v[2], v[3], v[4], v[5], v[6], v[7]] for v in T.values()], names=NAMES)
