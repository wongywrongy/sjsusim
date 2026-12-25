"""The furniture kit: what each piece looks like, what it stops, which places and which light it gives."""
import os

from .interior import PUBLIC, TMP, pack, save_kit
from .mesh import Mesh, glb

ITEMS = {}


def save(models=True):
    data = {}
    meshes = []
    for name, make in ITEMS.items():
        info = make()
        for suffix, m in info.pop("mesh").items():
            meshes.append((name + suffix, m, False))
        data[name] = info
    save_kit(data)
    if models and meshes:
        os.makedirs(TMP, exist_ok=True)
        glb(meshes, os.path.join(TMP, "kit.glb"))
        pack(TMP, os.path.join(PUBLIC, "models", "interiors"), ["kit.glb"])
