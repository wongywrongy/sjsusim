"""python -m pipeline.city_photo <step> [--area campus] [--box minX minZ maxX maxZ] [--year 2026]

align   where the photos lie against the lidar (writes align_<year>.json beside the photos)
roofs   roof colors (data/derived/roof_colors.json)
tiles   the photo layer of the ground (public/textures/city/<area>/, public/data/city_photo/<area>/)
"""
import argparse

p = argparse.ArgumentParser(prog="pipeline.city_photo", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("step", choices=["align", "roofs", "tiles"])
p.add_argument("--area", default="campus")
p.add_argument("--box", nargs=4, type=float, metavar=("MINX", "MINZ", "MAXX", "MAXZ"))
p.add_argument("--year", type=int, default=2026)
a = p.parse_args()
if a.step == "align":
    from . import align
    align.run(a.area, a.year)
elif a.step == "roofs":
    from . import roofs
    roofs.build(a.area, a.box)
else:
    from . import tiles
    tiles.build(a.area, a.box)
