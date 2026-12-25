"""Download reference photos and floor plans into refs/<building>/.

    python tools/fetch_refs.py                 everything
    python tools/fetch_refs.py king-library    one building

Python 3.9+, nothing to install. Safe to re-run: finished links are skipped.
Everything is logged in refs/index.csv (one row per link) and the links that
need saving by hand are listed in refs/TO_SAVE_BY_HAND.txt.
Reference only: refs/ is not committed or shipped.

Each site's robots.txt is obeyed, including its crawl delay.
"""
import csv, hashlib, re, sys, time, unicodedata
from html import unescape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent.parent
REFS = ROOT / "refs"
# The name must not contain the name of a robot that sites ban by name: Python matches robots.txt groups by
# substring, and "...-fetcher" was read as Wikimedia's banned site-copier "Fetch". The rules for "*" still apply.
AGENT = "campus-reference-reader/1.1 (student project; look-only reference photos)"
PAUSE = 0.7             # seconds between requests to one site, unless its robots.txt asks for more
MIN_BYTES = 25_000      # skips icons and thumbnails
MAX_BYTES = 40_000_000
PAGE_CAP = 90           # most images taken from one page
TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
         "image/gif": ".gif", "image/avif": ".avif", "application/pdf": ".pdf"}
MAGIC = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"), (b"%PDF", "application/pdf"))
WIKI_PX = 1280          # a standard Wikimedia thumbnail width
WIKI_SMALL = 960        # the next standard width down, for photos between 960 and 1280 px wide
WIKI_PAUSE = 3.0        # Wikimedia limits requests for original files much harder than for standard thumbnails
WIKI_THUMB = re.compile(r"^https?://(?:upload|thumb)\.wikimedia\.org/(wikipedia/[\w-]+)/thumb/(\w/\w\w)/([^/]+)/[^/?]+", re.I)
# Not reference material: site furniture, trackers, template placeholders, share images that do not exist.
# "geo-images" are map and street-view pictures from Google shown on other sites: never taken, never listed.
NOISE = re.compile(r"logo|icon|sprite|avatar|\.svg|Special:|maps\.wikimedia|facebook\.com/tr|ads\.linkedin|doubleclick"
                   r"|google-analytics|googletagmanager|scorecardresearch|%7B%7B|\{\{|social-share\.jpg|gravatar"
                   r"|sjlibrary-banner|primary_mark|give-now|WW-Glass_black|atrk\.gif|/ld\.php|geo-images|/gsv/|/gmap/"
                   r"|pcad-images/thumbs|maps\.google|googleapis\.com/maps|streetview", re.I)
DEAD = re.compile(r"HTTP Error (404|410)")  # the file is gone: nothing to save by hand
EMPTY = "failed: no usable images found (the page builds its gallery with a script, or blocks scripts): open it in a browser"
DONE = ("saved", "duplicate", "page", "too small")

SU = "https://www.sjsu.edu/studentunion/"
HO = "https://www.sjsu.edu/housing/"
FP = HO + "pics/floorplans/"
FL = FP + "fullfloorplans/"
OB = HO + "housing-options/our-buildings/"
ABA = "http://aba-arch.com/images/properties/MLK_Library/"
WIX = "https://static.wixstatic.com/media/"
CAT = "https://commons.wikimedia.org/wiki/Category:"
CFILE = "https://commons.wikimedia.org/wiki/File:"
WIKI = "https://en.wikipedia.org/wiki/"
NEWS = "https://blogs.sjsu.edu/newsroom/?p="
ART = "https://www.sjsu.edu/ha-public-art-tour/"

# Direct files are saved as they are. Pages are read and their images saved.
# Wikimedia category and file pages give the 1280 px version of each photo.
SOURCES = {
    "tower-hall": [
        "https://events.sjsu.edu/md", "https://events.sjsu.edu/event/economic-summit",
        CFILE + "Tower_Hall_-_Morris_Dailey_Auditorium_-_San_Jose_State_University.jpg",
        "https://calisphere.org/item/1b2defc184601d0223d520c23b8b79f1/",
        # exterior
        CAT + "Tower_Hall,_San_Jos%C3%A9_State_University",
        WIKI + "Tower_Hall_(San_Jose_State_University)",
    ],
    "black-power-statue": [
        ART + "public-art/black-power.php",
        WIKI + "Victory_Salute_(statue)",
        CAT + "Olympic_Black_Power_Statue",
        CFILE + "1968_Olympic_Games_plaque_-_San_José_State_University_-_DSC03916.JPG",
        "https://www.atlasobscura.com/places/olympic-black-power-statue",
        "https://www.theclio.com/entry/41587",
        "https://www.kqed.org/news/11699649/50-years-on-the-olympic-power-salute-of-1968-gets-its-due-respect",
        "https://www.nbcbayarea.com/news/local/south-bay/black-power-salute-statues-restored/3578447/",
        "https://sanjose.org/listings/olympic-black-power-statue",
        "https://www.roadsideamerica.com/story/12702",
        "https://abc7news.com/post/sjsu-honors-former-athletes-behind-1968-olympics-black-power-freedom-salute/15435875/",
    ],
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
        # exterior
        CAT + "Dr._Martin_Luther_King_Jr._Library",
        WIKI + "Dr._Martin_Luther_King_Jr._Library",
        NEWS + "53443", NEWS + "41518",
        "https://www.bdcnetwork.com/home/article/55144160/libraries-that-wow-and-welcome",
        "https://deepblue.lib.umich.edu/handle/2027.42/170088", "https://deepblue.lib.umich.edu/handle/2027.42/170089",
        "https://library.sjsu.edu/floor-plan",
    ],
    "student-union": [
        SU + "docs/SU_Floorplan_26.10.07.pdf", SU + "pics/SU_Floorplan_26.10.07-01.jpg",
        SU + "pics/SU_Floorplan_UpperLevel.jpg", SU + "pics/floorplanshot-5_800x600.jpg",
        SU + "pics/Ballroom_BanquetLayout_Full.jpg", SU + "pics/SUBallroom_cropped_600h.jpg",
        SU + "student-union/index.php", SU + "student-union/building-directory.php",
        SU + "services-resources/reserve-space/ballroom.php",
        SU + "services-resources/reserve-space/meeting-rooms.php",
        "https://perkinswill.com/project/san-jose-state-university-student-union/",
        # exterior
        CAT + "Student_Union_(San_José_State_University)",
        WIKI + "Diaz_Compean_Student_Union",
        SU + "about-us/history.php",
        "https://pcad.lib.washington.edu/building/22891/",
        NEWS + "27766", NEWS + "2746",
    ],
    "event-center": [
        SU + "pics/EVENT_CENTER_ARENA_.png", SU + "pics/IMG_4027.JPG", SU + "event-center/index.php",
        "https://sjsuspartans.com/facilities/provident-credit-union-event-center",
        "https://www.stadiumjourney.com/stadiums/provident-credit-union-event-center-san-jose-state-spartans",
        # exterior
        CFILE + "Event_Center_(San_José_State_University)_-_DSC03932.JPG", CFILE + "SJSU_Event_Center.jpg",
        CFILE + "Sjsu_View_FROM_EC.JPG",
        WIKI + "Provident_Credit_Union_Event_Center",
    ],
    "campus-village": [  # views of the whole group; each building also has its own folder
        "https://nilesbolton.com/san-jose-state-university",
        "https://schooldesigns.com/Projects/san-jose-state-university-campus-village",
        "https://archinect.com/brionozim/project/san-jose-state-university-campus-village-san-jose-ca",
        CAT + "Student_Housing_at_San_Jose_State_University", CAT + "9th_Street_Paseo",
        HO + "how-we-can-help/tours.php",
    ],
    "campus-village-a": [
        FP + "CVA_2_BedroomUpdated.jpg", FL + "cva1stfl.jpg", FL + "cva2ndfl.jpg", FL + "cva3rd_6thfl.jpg",
        OB + "building-a-cva-seniors-juniors.php",
        CAT + "Campus_Village_Building_A",
    ],
    "campus-village-b": [
        *[FL + f"cvb{n}fl.jpg" for n in ("1st", "2nd", "3rd", "4th_7th", "8th_9th", "10th_13th", "14th_15th")],
        FP + "CVB_Studio_Apartment.jpg", FP + "CVB_3%20Single_Bedroom.jpg", FP + "CVB_3_Bedroom.jpg",
        FP + "CVB_4_Bedroom.jpg", FP + "CVB_5_Bedroom.jpg", OB + "building-b-apartments.php",
        CAT + "Campus_Village_Building_B",
    ],
    "campus-village-c": [
        FP + "CVC_Suites.jpg", HO + "docs/floorplans/suitestriple.pdf", OB + "building-c-suites.php",
        CAT + "Campus_Village_Building_C",
    ],
    "campus-village-2": [
        FP + "CV2_Double.jpg", FP + "CV2_Triple.jpg", OB + "campus-village-building-2/index.php",
        "https://www.sundt.com/projects/san-jose-state-university-campus-village-phase-2/",
        "https://www.enr.com/articles/42892-higher-educationresearch-award-of-merit-san-jose-state-university-campus-village",
        NEWS + "27305", NEWS + "27329",
    ],
    "clark-hall": [
        "https://www.sjsu.edu/provost/pics/CL412_2.jpg", "https://www.sjsu.edu/eop/pics/100h%202.jpg",
        "https://www.sjsu.edu/provost/resources/meeting-rooms/clark-hall-room-412.php",
        "https://www.sjsu.edu/eop/clark100hfishbowl.php",
        # exterior
        CAT + "Robert_D._Clark_Hall",
        "https://events.sjsu.edu/cl",
        "https://library.sjsu.edu/library-history/1923-1997",
        "https://www.sjsu.edu/people/annette.nellen/website/SJSULibraryHistory.html",
        "https://calisphere.org/item/6ad3c1dad952a029f2c7cb6babb0e734/",
        "https://calisphere.org/item/3eda4b3d420486b74155b278d5be97b2/",
    ],
    "campus-grounds": [  # paving, lamps, benches, palms, gates, the arch, fountains, plaques
        CAT + "Paseo_de_César_Chávez", CAT + "Paseo_de_San_Carlos", CAT + "Gates_of_San_José_State_University",
        CAT + "Arch_of_Dignity,_Equality,_and_Justice", CAT + "Public_art_at_San_José_State_University",
        CAT + "Campus_of_San_José_State_University", CAT + "Plaques_in_San_José_State_University",
        ART, ART + "public-art/index.php", ART + "public-art/arch-dignity.php",
        WIKI + "Arch_of_Dignity,_Equality,_and_Justice",
    ],
    "rec-center": [
        "https://www.gensler.com/projects/san-jose-state-university-spartan-recreation-and-aquatic",
        "https://www.athleticbusiness.com/project-galleries/architectural-showcase/FFf5CwX21f/san-jose-state-university-spartan-recreation-and-aquatic-center-san-jose-ca",
        "https://cumming-group.com/wp-content/uploads/2025/03/SJSU-Case-Study.pdf",
        "https://spartanrecreation.com/srac", "https://spartanrecreation.com/facilities",
        "https://sjsuspartans.com/facilities/srac-pool", SU + "spartan-recreation/",
    ],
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
    "sweeney-hall": ["https://www.sjsu.edu/education/student-resources/sac-room.php"],
    "hammer-theatre": [
        "https://hammertheatre.com/", CAT + "Hammer_Theatre",
        "https://hammertheatre.com/rentals/",  # every room with seats and sizes, and interior photos
        "https://hammertheatre.com/wp-content/uploads/2023/09/2023-Updated-Final-Sobrato-Auditorium-Seating-Map.pdf",
    ],
    "spartan-village-paseo": [  # off the main campus, to the west along Paseo de San Antonio
        HO + "pics/cv6/SVP_L1_Feb24.png", HO + "pics/cv6/SVP%20L2%20Floor%20Plan_Feb24.png",
        HO + "pics/cv6/SVP_ResFloors_Feb24.png",
        OB + "svp/svp-floorplans.php",
    ],
    "other-buildings": [  # exteriors of the ordinary academic buildings, for the facade kit
        CAT + "Buildings_of_San_José_State_University", CAT + "Central_Classroom_Building",
        CAT + "Engineering_Building_(San_José_State_University)", CAT + "Dwight_Bentel_Hall_(San_José_State_University)",
        CAT + "Yoshihiro_Uchida_Hall_(San_Jose_State_University)", CAT + "Washington_Square_Hall",
        CAT + "Spartan_Complex", CAT + "Associated_Students_House",
    ],
    "campus-general": [
        "https://www.sjsu.edu/campusmasterplan/docs/SJSU_Facility_Development_Plan_2017.pdf",
        "https://www.sjsu.edu/printmaps/docs/main-campus-map.pdf",
        "https://www.uniquevenues.com/venue/san-jose-state-university/",
    ],
}

_robots = {}
_last = {}


def clean(url):
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme, p.netloc, quote(unquote(p.path), safe="/:@,~()!$&'*+;="), quote(p.query, safe="=&%/:,+;~"), ""))


def robots(url):
    p = urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = RobotFileParser()
        try:
            with urlopen(Request(host + "/robots.txt", headers={"User-Agent": AGENT}), timeout=15) as r:
                rp.parse(r.read(500_000).decode("utf-8", "replace").splitlines() if r.status == 200 else [])
        except Exception:
            rp.parse([])  # no readable robots.txt
        _robots[host] = rp
    return host, _robots[host]


def get(url):
    url = clean(url)
    host, rp = robots(url)
    if not rp.can_fetch(AGENT, url):
        raise PermissionError("site asks scripts not to fetch this")
    try:
        pause = max(PAUSE, float(rp.crawl_delay(AGENT) or 0))
    except (TypeError, ValueError):
        pause = PAUSE
    if host.endswith("upload.wikimedia.org") and "/thumb/" not in url:
        pause = max(pause, WIKI_PAUSE)
    time.sleep(max(0.0, _last.get(host, 0) + min(pause, 30) - time.monotonic()))
    _last[host] = time.monotonic()
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=45) as r:
        body = r.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("file too large")
        if r.status != 200:
            raise ValueError(f"HTTP {r.status}, probably a bot check: open it in a browser")
        kind = r.headers.get_content_type()
        if kind not in TYPES and kind != "text/html":  # some servers mislabel files
            kind = next((k for magic, k in MAGIC if body.startswith(magic)), "image/avif" if body[4:12] == b"ftypavif" else kind)
        return kind, body, r.geturl()


def wikimedia(url, file_width=0):
    """Wikimedia pages show tiny thumbnails. Ask for a standard size instead: 1280 px, or 960 px for a photo
    that is narrower than that. Only photos under 960 px wide are taken as the original file."""
    m = WIKI_THUMB.match(url)
    if not m:
        return url
    if file_width and file_width < 500:
        return ""  # interface icons, flags, map pins
    if file_width and file_width <= WIKI_SMALL:
        return f"https://upload.wikimedia.org/{m[1]}/{m[2]}/{m[3]}"
    px = WIKI_SMALL if file_width and file_width <= WIKI_PX else WIKI_PX
    return re.sub(r"\d+px-(?=[^/]*$)", f"{px}px-", url.split("?")[0])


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
        src = a.get("data-src") or a.get("src", "")
        if "wikimedia.org" in src:
            width = a.get("data-file-width", "")
            found.append(wikimedia(urljoin(base, src), int(width) if width.isdigit() else 0))
        else:
            found.append(max(options)[1] if options else src)
    urls = [urljoin(base, u.strip()) for u in found if u and not u.startswith("data:")]
    return [u for u in dict.fromkeys(urls) if u.startswith("http") and not NOISE.search(u)][:PAGE_CAP]


def stem_of(url):
    name = unicodedata.normalize("NFKD", unquote(Path(urlsplit(url).path).stem)).encode("ascii", "ignore").decode()
    return re.sub(r"[^\w-]+", "-", name).strip("-")[:60] or "file"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # a cp1252 console must not stop the run
    names = sys.argv[1:] or list(SOURCES)
    unknown = [n for n in names if n not in SOURCES]
    if unknown:
        sys.exit(f"Unknown: {', '.join(unknown)}\nChoose from: {', '.join(SOURCES)}")
    REFS.mkdir(exist_ok=True)
    (REFS / ".gitignore").write_text("*\n")
    index = REFS / "index.csv"
    fields = ["building", "status", "file", "url", "found_on", "sha1"]
    old = list(csv.DictReader(index.open(encoding="utf-8"))) if index.exists() else []
    rows = list({(r["building"], r["url"]): r for r in old}.values())  # one row per link: the latest
    listed = {(b, u) for b, urls in SOURCES.items() for u in urls}
    read_clean = {(r["building"], r["url"]) for r in rows if r["status"] == "page"}  # pages last read with no failure
    rows = [r for r in rows if not (r["status"].startswith("failed") and (
        NOISE.search(r["url"]) or (r["building"], r["found_on"] or r["url"]) not in listed  # noise, or a source since removed
        or (r["building"], r["found_on"]) in read_clean))]  # or an old failure on a page that has since been read in full
    if len(rows) != len(old):
        with index.open("w", newline="", encoding="utf-8") as f:
            out = csv.DictWriter(f, fields)
            out.writeheader()
            out.writerows(rows)
    done = {(r["building"], r["url"]) for r in rows if r["status"] in DONE}
    hashes = {(r["building"], r["sha1"]) for r in rows if r["sha1"]}
    counts = {}
    held = [0]  # images saved now or on an earlier run, for the page being read

    with index.open("a", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fields)
        if not rows:
            out.writeheader()

        def log(b, status, url, file="", page="", sha=""):
            out.writerow(dict(building=b, status=status, file=file, url=url, found_on=page, sha1=sha))
            f.flush()
            rows.append(dict(building=b, status=status, file=file, url=url, found_on=page, sha1=sha))
            if status in DONE:
                done.add((b, url))
            if status != "page":
                counts.setdefault(b, {"saved": 0, "failed": 0})
                if status == "saved":
                    counts[b]["saved"] += 1
                elif status.startswith("failed"):
                    counts[b]["failed"] += 1

        def fetch(b, url, page=""):
            if (b, url) in done:
                held[0] += 1
                return
            try:
                try:
                    kind, body, final = get(url)
                except HTTPError as e:
                    if e.code not in (429, 503):
                        raise
                    time.sleep(60)  # the site is busy: one slow second try
                    kind, body, final = get(url)
            except Exception as e:  # one bad link must not stop the run
                why = str(e) if isinstance(e, (HTTPError, URLError, OSError, ValueError)) else f"{type(e).__name__}: {str(e)[:80]}"
                log(b, f"failed: {why}", url, page=page)
                print(f"  failed  {url}  ({why})")
                return
            if kind in TYPES:
                sha = hashlib.sha1(body).hexdigest()
                if page and len(body) < MIN_BYTES:
                    return log(b, "too small", url, page=page)
                held[0] += 1
                if (b, sha) in hashes:
                    return log(b, "duplicate", url, page=page, sha=sha)
                path = REFS / b / f"{stem_of(final)}-{sha[:6]}{TYPES[kind]}"
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(body)
                hashes.add((b, sha))
                log(b, "saved", url, path.relative_to(ROOT).as_posix(), page, sha)
                print(f"  saved   {path.relative_to(ROOT).as_posix()}")
            elif kind == "text/html" and not page:
                before, held[0] = counts.get(b, {}).get("failed", 0), 0
                for img in page_images(body.decode("utf-8", "replace"), final):
                    fetch(b, img, page=url)
                if not held[0]:
                    log(b, EMPTY, url)
                    print(f"  empty   {url}")
                elif counts.get(b, {}).get("failed", 0) == before:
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
    latest = {(r["building"], r["url"]): r for r in rows}
    if len(latest) != len(rows):  # a link tried again was logged again: keep one row per link, the latest
        with index.open("w", newline="", encoding="utf-8") as f:
            out = csv.DictWriter(f, fields)
            out.writeheader()
            out.writerows(latest.values())
    failed = [r for r in latest.values() if r["status"].startswith("failed")]
    todo = [r for r in failed if not DEAD.search(r["status"])]
    lines = ["Links the script could not save. Open each in a browser and save it into refs/<building>/.",
             "Rebuilt on every run of tools/fetch_refs.py.", ""]
    for r in sorted(todo, key=lambda r: (r["building"], r["found_on"], r["url"])):
        lines.append(f"{r['building']}\t{r['url']}\t{r['status'][8:]}" + (f"\t(on {r['found_on']})" if r["found_on"] else ""))
    (REFS / "TO_SAVE_BY_HAND.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{len(todo)} links need saving by hand: refs/TO_SAVE_BY_HAND.txt. "
          f"{len(failed) - len(todo)} more are dead links (404). Full log: refs/index.csv.")


if __name__ == "__main__":
    main()
