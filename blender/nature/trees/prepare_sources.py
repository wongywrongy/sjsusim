"""Turn the downloaded CC0 leaf sheets and barks into the small source files the tree build uses.

Only needed when a source changes: the results in sources/ are part of the repo, so build.py never downloads anything.

    python -I blender/nature/trees/prepare_sources.py <download folder> <sources folder>

<download folder>/acg/LeafSetNNN/a.zip   ambientCG "2K-JPG" zips
<download folder>/ph/<asset>/{Diffuse,nor_gl,arm}.jpg   Poly Haven 2k jpgs (stored at half height, see treegen/bark.py)
"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

# quarter turns counter-clockwise that put the stem at the bottom
LEAF_SETS = {"010": 0, "014": 0, "022": 0, "023": 1, "024": 0, "019": 3, "001": 0, "018": 0, "013": 0}
BARKS = ["japanese_sycamore", "metasequoia_bark", "palm_tree_bark", "palm_bark", "jolcham_oak_bark_01",
         "bark_willow_02", "chinese_cedar_bark", "knotted_pine_bark", "chinese_hackberry_bark", "japanese_zelkova_bark"]
LEAF_PX = 256
SKIP = {"022_0", "022_3", "013_2", "013_5", "024_6", "024_7", "024_8"}  # torn, spotted or cut off at the sheet's edge


def leaves(zip_path: Path, turns: int):
    """Every leaf of a sheet as an RGBA crop, color bled outwards under the transparent part."""
    with zipfile.ZipFile(zip_path) as z:
        def pick(suffix):
            name = next(n for n in z.namelist() if n.endswith(suffix))
            return Image.open(io.BytesIO(z.read(name)))
        color = np.asarray(pick("_Color.jpg").convert("RGB"), np.float32)
        alpha = np.asarray(pick("_Opacity.jpg").convert("L"), np.float32) / 255
    solid = ndimage.binary_opening(alpha > 0.5, iterations=2)
    labels, n = ndimage.label(solid)
    boxes = ndimage.find_objects(labels)
    areas = ndimage.sum(solid, labels, range(1, n + 1))
    keep = [i for i in range(n) if areas[i] > 0.2 * areas.max()]
    keep.sort(key=lambda i: (boxes[i][0].start // 300, boxes[i][1].start))
    for i in keep:
        ys, xs = boxes[i]
        pad = 6
        y0, y1 = max(0, ys.start - pad), min(alpha.shape[0], ys.stop + pad)
        x0, x1 = max(0, xs.start - pad), min(alpha.shape[1], xs.stop + pad)
        mine = ndimage.binary_dilation(labels[y0:y1, x0:x1] == i + 1, iterations=4)
        a = alpha[y0:y1, x0:x1] * mine
        rgb = color[y0:y1, x0:x1]
        nearest = ndimage.distance_transform_edt(a < 0.95, return_distances=False, return_indices=True)
        rgb = rgb[nearest[0], nearest[1]]
        out = np.dstack([rgb, a * 255]).round().clip(0, 255).astype(np.uint8)
        yield np.rot90(out, turns)


def main(src: Path, dst: Path):
    (dst / "leaves").mkdir(parents=True, exist_ok=True)
    (dst / "bark").mkdir(parents=True, exist_ok=True)
    for name, turns in LEAF_SETS.items():
        for k, leaf in enumerate(leaves(src / "acg" / f"LeafSet{name}" / "a.zip", turns)):
            if f"{name}_{k}" in SKIP:
                continue
            im = Image.fromarray(leaf, "RGBA")
            s = LEAF_PX / max(im.size)
            if s < 1:
                im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            im.save(dst / "leaves" / f"leafset{name}_{k}.png", optimize=True)
            print(f"leafset{name}_{k}", im.size)
    for b in BARKS:
        for part, short in (("Diffuse", "color"), ("nor_gl", "normal"), ("arm", "arm")):
            im = Image.open(src / "ph" / b / f"{part}.jpg").convert("RGB")
            im = im.resize((im.width, im.height // 2), Image.BOX)
            im.save(dst / "bark" / f"{b}_{short}.jpg", quality=88, optimize=True)
        print(b, im.size)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
