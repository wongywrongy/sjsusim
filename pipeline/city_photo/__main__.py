import argparse
from . import align

p = argparse.ArgumentParser(prog="pipeline.city_photo")
p.add_argument("step", choices=["align"])
p.add_argument("--area", default="campus")
p.add_argument("--year", type=int, default=2026)
a = p.parse_args()
if a.step == "align":
    align.run(a.area, a.year)
