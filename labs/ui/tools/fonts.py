"""Make public/ui/fonts/ from the Barlow web fonts (SIL Open Font License 1.1).

    python -m venv .tmp/ui/venv && .tmp/ui/venv/Scripts/python -m pip install fonttools brotli
    .tmp/ui/venv/Scripts/python labs/ui/tools/fonts.py

Downloads the Latin and Vietnamese subsets that Fontsource publishes, keeps the characters and features the menus use
(kerning, tabular digits, accents) and drops TrueType hinting, which made no visible difference at 12 to 96 px and a
third of the size. Vietnamese is in files of its own: browsers fetch those only when such a letter is on screen.
Barlow has no reserved font name, so the shortened files may keep it. Same input, same bytes.
"""
import urllib.request
from pathlib import Path

from fontTools import subset

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "public/ui/fonts"
CACHE = ROOT / ".tmp/ui/dl-fonts"
CDN = "https://cdn.jsdelivr.net/npm/@fontsource/{family}@5.3.1/files/{family}-{part}-{weight}-normal.woff2"
FACES = [("barlow", 500), ("barlow", 600), ("barlow-semi-condensed", 600)]
LATIN = (
    "U+0020-007E,U+00A0-00FF,U+0131,U+0152-0153,U+02C6,U+02DA,U+02DC,U+2010-2015,U+2018-201E,U+2020-2022,"
    "U+2026,U+2030,U+2032-2033,U+2039-203A,U+20AC,U+2122,U+2212"
)
VIETNAMESE = "U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    for family, weight in FACES:
        for part, chars, suffix in (("latin", LATIN, ""), ("vietnamese", VIETNAMESE, "-vi")):
            source = CACHE / f"{family}-{part}-{weight}.src.woff2"
            if not source.exists():
                request = urllib.request.Request(CDN.format(family=family, part=part, weight=weight), headers={"User-Agent": "font-build"})
                source.write_bytes(urllib.request.urlopen(request, timeout=60).read())
            options = subset.Options()
            options.flavor = "woff2"
            options.hinting = False
            options.layout_features = ["kern", "tnum", "ccmp", "mark", "mkmk", "locl"]
            options.name_IDs = ["*"]  # keep the copyright and license lines inside the file
            options.recalc_timestamp = False
            font = subset.load_font(str(source), options)
            cutter = subset.Subsetter(options)
            cutter.populate(unicodes=subset.parse_unicodes(chars))
            cutter.subset(font)
            target = OUT / f"{family}-{weight}{suffix}.woff2"
            subset.save_font(font, str(target), options)
            print(f"{target.relative_to(ROOT)}  {target.stat().st_size} bytes, {len(font.getBestCmap())} characters")


if __name__ == "__main__":
    main()
