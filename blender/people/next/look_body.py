"""Clay pictures of the bare base: what the sculpt has to add."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *

sc = empty()
d = load_body()
keep = d["isbody"]
q = d["quads"][keep[d["quads"]].all(1)]
o = mesh("body", d["v"], q)
o.modifiers.new("s", "SUBSURF").render_levels = 2
o.data.materials.append(clay())
e = mesh("eyes", d["eyes_v"], d["eyes_tri"])
e.data.materials.append(clay((0.8, 0.8, 0.8), 0.1))
gpu(sc, 48)
light(sc)
j = {b["name"]: b for b in d["joints"]}
top = d["v"][keep][:, 2].max()
print("top", top, "eye", d["eyes_v"].mean(0), j["hand_l"], j["head"])
shoot(sc, "base_face.png", (0.28, -0.95, top - 0.12), (0, -0.02, top - 0.12), 85, (900, 900))
shoot(sc, "base_side.png", (1.0, -0.1, top - 0.12), (0, -0.02, top - 0.12), 85, (900, 900))
h = np.array(j["middle_01_l"]["head"])
shoot(sc, "base_hand.png", h + (0.35, -0.45, 0.25), h, 85, (900, 900))
shoot(sc, "base_body.png", (0.9, -4, 1.1), (0, 0, 0.9), 70, (900, 1200))
