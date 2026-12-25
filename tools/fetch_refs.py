"""Download reference photos and floor plans into refs/<building>/.

    python tools/fetch_refs.py                 everything
    python tools/fetch_refs.py king-library    one building

Python 3.9+, nothing to install. Safe to re-run: finished links are skipped.
Everything is logged in refs/index.csv. Reference only: refs/ is not committed or shipped.
"""
import csv, hashlib, re, sys, time
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "refs"
AGENT = "sjsu-campus-reference-fetcher/1.0 (student project)"
MIN_BYTES = 25_000      # skips icons and thumbnails
MAX_BYTES = 40_000_000
TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
         "image/gif": ".gif", "application/pdf": ".pdf"}

SU = "https://www.sjsu.edu/studentunion/"
HO = "https://www.sjsu.edu/housing/"
FP = HO + "pics/floorplans/"
FL = FP + "fullfloorplans/"
OB = HO + "housing-options/our-buildings/"
ABA = "http://aba-arch.com/images/properties/MLK_Library/"
WIX = "https://static.wixstatic.com/media/"

# Direct files are saved as they are. Pages are read and their images saved.
SOURCES = {
    "king-library": [
        ABA + "int_atrium-lr-large.jpg", ABA + "int_8thfl_desks-lr-large.jpg",
        ABA + "int_elevators-lr-large.jpg", ABA + "79607_lr-large.jpg",
        ABA + "79608_lr-large.jpg", ABA + "ext_bldg_4thst-lr-large.jpg",
        ABA + "spec_collection_d_mlk_ppt_lr-large.jpg",
        "https://www.wwglass.com/wp-content/uploads/2016/07/San-Jose-Library-Photo-1.jpg",
        "https://www.wwglass.com/martin-luther-king-jr-library-san-jose/",
        "https://forell.com/projects/san-jose-state-university-martin-luther-king-jr-joint-library",
        "https://www.clir.org/pubs/reports/pub129/peterson/",
        "https://library.sjsu.edu/tour",
        *[f"https://booking.sjlibrary.org/map/{n}" for n in (622, 621, 637, 638, 633, 623, 634, 635, 636)],
    ],
    "student-union": [
        SU + "docs/SU_Floorplan_26.10.07.pdf", SU + "pics/SU_Floorplan_26.10.07-01.jpg",
        SU + "pics/SU_Floorplan_UpperLevel.jpg", SU + "pics/floorplanshot-5_800x600.jpg",
        SU + "pics/Ballroom_BanquetLayout_Full.jpg", SU + "pics/SUBallroom_cropped_600h.jpg",
        SU + "student-union/index.php", SU + "student-union/building-directory.php",
        SU + "services-resources/reserve-space/ballroom.php",
        SU + "services-resources/reserve-space/meeting-rooms.php",
        "https://perkinswill.com/project/san-jose-state-university-student-union/",
    ],
    "event-center": [
        SU + "pics/EVENT_CENTER_ARENA_.png", SU + "pics/IMG_4027.JPG", SU + "event-center/index.php",
        "https://sjsuspartans.com/facilities/provident-credit-union-event-center",
        "https://www.stadiumjourney.com/stadiums/provident-credit-union-event-center-san-jose-state-spartans",
    ],
    "rec-center": [
        "https://www.gensler.com/projects/san-jose-state-university-spartan-recreation-and-aquatic",
        "https://www.athleticbusiness.com/project-galleries/architectural-showcase/FFf5CwX21f/san-jose-state-university-spartan-recreation-and-aquatic-center-san-jose-ca",
        "https://cumming-group.com/wp-content/uploads/2025/03/SJSU-Case-Study.pdf",
        "https://spartanrecreation.com/srac", "https://spartanrecreation.com/facilities",
        "https://sjsuspartans.com/facilities/srac-pool", SU + "spartan-recreation/",
    ],
    "tower-hall": [
        "https://events.sjsu.edu/md", "https://events.sjsu.edu/event/economic-summit",
        "https://commons.wikimedia.org/wiki/File:Tower_Hall_-_Morris_Dailey_Auditorium_-_San_Jose_State_University.jpg",
        "https://calisphere.org/item/1b2defc184601d0223d520c23b8b79f1/",
    ],
    "campus-village-a": [
        FP + "CVA_2_BedroomUpdated.jpg", FL + "cva1stfl.jpg", FL + "cva2ndfl.jpg", FL + "cva3rd_6thfl.jpg",
        OB + "building-a-cva-seniors-juniors.php",
    ],
    "campus-village-b": [
        *[FL + f"cvb{n}fl.jpg" for n in ("1st", "2nd", "3rd", "4th_7th", "8th_9th", "10th_13th", "14th_15th")],
        FP + "CVB_Studio_Apartment.jpg", FP + "CVB_3%20Single_Bedroom.jpg", FP + "CVB_3_Bedroom.jpg",
        FP + "CVB_4_Bedroom.jpg", FP + "CVB_5_Bedroom.jpg", OB + "building-b-apartments.php",
    ],
    "campus-village-c": [FP + "CVC_Suites.jpg", HO + "docs/floorplans/suitestriple.pdf", OB + "building-c-suites.php"],
    "campus-village-2": [FP + "CV2_Double.jpg", FP + "CV2_Triple.jpg", OB + "campus-village-building-2/index.php"],
    "joe-west": [
        FP + "Joe_West_Single.jpg", FP + "Joe_West_Double.jpg", FP + "Joe_West_Triple.jpg",
        OB + "joe-west-hall-classics.php",
    ],
    "washburn": [
        HO + "docs/floorplans/Washburn%20double.pdf", HO + "docs/floorplans/Washburn%20triple.pdf",
        OB + "bricks-classics.php",
    ],
    "science-building-isb": [
        "https://www.flad.com/content/images/san-jose-state-university-ISB_4.jpg",
        "https://www.flad.com/content/images/san-jose-state-university-ISB_5.jpg",
        "https://www.flad.com/work/?page=san-jose-state-university-ISB",
        "https://www.mccarthy.com/projects/sjsu-interdisciplinary-science-building",
        "https://www.rfd.com/projects/detail/interdisciplinary_science_building2",
        "https://www.sjsu.edu/isb/index.php",
    ],
    "clark-hall": [
        "https://www.sjsu.edu/provost/pics/CL412_2.jpg", "https://www.sjsu.edu/eop/pics/100h%202.jpg",
        "https://www.sjsu.edu/provost/resources/meeting-rooms/clark-hall-room-412.php",
        "https://www.sjsu.edu/eop/clark100hfishbowl.php",
    ],
    "sweeney-hall": ["https://www.sjsu.edu/education/student-resources/sac-room.php"],
    "hammer-theatre": ["https://hammertheatre.com/"],
    "campus-general": [
        "https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf",
        "https://www.sjsu.edu/printmaps/docs/main-campus-map.pdf",
        "https://www.uniquevenues.com/venue/san-jose-state-university/",
    ],
}

_robots = {}


def clean(url):
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme, p.netloc, quote(unquote(p.path), safe="/:@,~()!$&'*+;="), quote(p.query, safe="=&%/:,+;~"), ""))


def allowed(url):
    p = urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = RobotFileParser()
        try:
            with urlopen(Request(host + "/robots.txt", headers={"User-Agent": AGENT}), timeout=15) as r:
                rp.parse(r.read(500_000).decode("utf-8", "replace").splitlines())
        except Exception:
            rp.parse([])  # no readable robots.txt
        _robots[host] = rp
    return _robots[host].can_fetch(AGENT, url)


def get(url):
    url = clean(url)
    if not allowed(url):
        raise PermissionError("site asks scripts not to fetch this")
    time.sleep(0.7)
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=45) as r:
        body = r.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("file too large")
        return r.headers.get_content_type(), body, r.geturl()


def page_images(html, base):
    found = []
    for tag in re.findall(r"<(?:img|source|meta)\b[^>]*>", html, re.I):
        a = {k.lower(): unescape(v) for k, _, v in re.findall(r"([\w:-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S)}
        if tag[1:5].lower() == "meta":
            if a.get("property") == "og:image":
                found.append(a.get("content", ""))
            continue
        options = []
        for part in re.split(r",\s+", a.get("srcset") or a.get("data-srcset") or ""):
            bits = part.split()
            if bits:
                size = re.match(r"[\d.]+", bits[1]) if len(bits) > 1 else None
                options.append((float(size.group()) if size else 0, bits[0]))
        found.append(max(options)[1] if options else a.get("data-src") or a.get("src", ""))
    urls = [urljoin(base, u) for u in found if u and not u.startswith("data:")]
    return [u for u in dict.fromkeys(urls) if u.startswith("http") and not re.search(r"logo|icon|sprite|avatar|\.svg", u, re.I)]


def main():
    names = sys.argv[1:] or list(SOURCES)
    unknown = [n for n in names if n not in SOURCES]
    if unknown:
        sys.exit(f"Unknown: {', '.join(unknown)}\nChoose from: {', '.join(SOURCES)}")
    REFS.mkdir(exist_ok=True)
    (REFS / ".gitignore").write_text("*\n")
    index = REFS / "index.csv"
    rows = list(csv.DictReader(index.open(encoding="utf-8"))) if index.exists() else []
    done = {(r["building"], r["url"]) for r in rows if r["status"] in ("saved", "duplicate", "page", "too small")}
    hashes = {(r["building"], r["sha1"]) for r in rows if r["sha1"]}
    fields = ["building", "status", "file", "url", "found_on", "sha1"]
    counts = {}

    with index.open("a", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fields)
        if not rows:
            out.writeheader()

        def log(b, status, url, file="", page="", sha=""):
            out.writerow(dict(building=b, status=status, file=file, url=url, found_on=page, sha1=sha))
            f.flush()
            done.add((b, url))
            if status != "page":
                counts.setdefault(b, {"saved": 0, "failed": 0})
                if status in ("saved",):
                    counts[b]["saved"] += 1
                elif status.startswith("failed"):
                    counts[b]["failed"] += 1

        def fetch(b, url, page=""):
            if (b, url) in done:
                return
            try:
                kind, body, final = get(url)
            except (HTTPError, URLError, OSError, ValueError) as e:
                log(b, f"failed: {e}", url, page=page)
                print(f"  failed  {url}  ({e})")
                return
            if kind in TYPES:
                sha = hashlib.sha1(body).hexdigest()
                if page and len(body) < MIN_BYTES:
                    return log(b, "too small", url, page=page)
                if (b, sha) in hashes:
                    return log(b, "duplicate", url, page=page, sha=sha)
                stem = re.sub(r"[^\w-]+", "-", unquote(Path(urlsplit(final).path).stem)).strip("-")[:60] or "file"
                path = REFS / b / f"{stem}-{sha[:6]}{TYPES[kind]}"
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(body)
                hashes.add((b, sha))
                log(b, "saved", url, path.relative_to(ROOT).as_posix(), page, sha)
                print(f"  saved   {path.relative_to(ROOT).as_posix()}")
            elif kind == "text/html" and not page:
                before = counts.get(b, {}).get("failed", 0)
                for img in page_images(body.decode("utf-8", "replace"), final):
                    fetch(b, img, page=url)
                if counts.get(b, {}).get("failed", 0) == before:
                    log(b, "page", url)
            else:
                log(b, f"failed: unexpected type {kind}", url, page=page)

        for b in names:
            print(b)
            for url in SOURCES[b]:
                fetch(b, url)

    print("\nBuilding                 new  failed")
    for b in names:
        c = counts.get(b, {"saved": 0, "failed": 0})
        print(f"{b:24} {c['saved']:3}  {c['failed']:6}")
    print("\nDetails: refs/index.csv. Open failed links in a browser and save them into the same folder.")


if __name__ == "__main__":
    main()
