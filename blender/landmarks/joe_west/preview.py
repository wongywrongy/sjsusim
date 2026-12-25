"""Pictures of the built model, see blender/landmarks/business_tower/preview.py for the options.

    node tools/blender.mjs --open blender/landmarks/joe_west/joe_west.blend blender/landmarks/joe_west/preview.py -- se stair
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "business_tower")))
import preview  # noqa: E402

VIEWS = {   # name: (eye (u, v, y), target (u, v, y), lens mm)
    "se": ((38, -52, 1.9), (5, -16, 17), 20),
    "northeast": ((48, 44, 2.6), (4, 6, 17), 20),
    "east": ((52, 2, 2.6), (4, 0, 17), 20),
    "west": ((-75, 18, 1.5), (-6, 0, 16), 24),
    "south": ((-6, -62, 1.5), (-1, -20, 15), 20),
    "stair": ((20, -7, 2.8), (8, 2.0, 4.2), 22),
    "arcade": ((14.5, 6, 0.9), (9, 14, 2.2), 20),
    "terrace_w": ((-20, 7, 0.8), (-7, 1, 4.4), 22),
    "recess": ((-3, -34, 0.8), (-3, -22, 5.5), 22),
    "up": ((22, -26, 0.9), (6, -8, 24), 20),
    "aerial": ((75, -70, 75), (0, 0, 14), 32),
}

if __name__ == "__main__":
    preview.run(HERE, 25774755, -0.93, VIEWS, "jw")
