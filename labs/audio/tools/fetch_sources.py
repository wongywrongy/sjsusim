"""Download the recordings listed in sources.json, each into its own folder under .tmp/audio/raw/.

    python -I labs/audio/tools/fetch_sources.py                      everything in sources.json that is not there yet
    python -I labs/audio/tools/fetch_sources.py fsd:237336 inat:123  just these, listed or not (to try something out)
    python -I labs/audio/tools/fetch_sources.py --list               write sources.json from what recipes.py uses

Three places, all free to download without an account:
  fsd:<id>      FSD50K (Zenodo 4060432), Freesound clips with their license per clip. The archive is 24 GB in split
                volumes, so single files are read out of it with range requests and checked against the archive's CRC.
  inat:<id>     sounds of an iNaturalist observation. The license of the sound itself is asked from the API.
  commons:<t>   a file on Wikimedia Commons, by title. The license comes from its page.
Nothing is saved unless its license is CC0 or public domain. What is needed for the credits is written next to the
file as info.json.
"""
import csv
import hashlib
import io
import json
import pathlib
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RAW = ROOT / ".tmp" / "audio" / "raw"
META = ROOT / ".tmp" / "audio" / "fsd" / "meta"
SOURCES = HERE / "sources.json"
AGENT = "Mozilla/5.0 (compatible; audio-credit-check/1.0)"
ZENODO = "https://zenodo.org/api/records/4060432/files/{}/content"
FREE = {"CC0 1.0", "Public domain"}


def get(url, span=None, tries=4):
    """Bytes of a URL, or of one byte range of it."""
    for k in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": AGENT, **({"Range": f"bytes={span[0]}-{span[1]}"} if span else {})})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                if span and r.status != 206:
                    raise RuntimeError(f"no range support: {url} answered {r.status}")
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1:
                raise
            time.sleep(float(e.headers.get("Retry-After") or 0) or 8 * (k + 1))
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


# ---------- FSD50K ----------

VOLUMES = {
    "dev": [("FSD50K.dev_audio.z%02d" % i, 3221225472) for i in range(1, 6)] + [("FSD50K.dev_audio.zip", 2306663327)],
    "eval": [("FSD50K.eval_audio.z01", 3221225472), ("FSD50K.eval_audio.zip", 3037675767)],
}


class SplitZip:
    """Reads single files out of a ZIP that is spread over several volumes on a server."""

    def __init__(self, split):
        self.volumes = VOLUMES[split]
        cache = RAW / "fsd" / f"index-{split}.json"
        if cache.exists():
            self.index = json.loads(cache.read_text())
            return
        name, size = self.volumes[-1]
        tail = get(ZENODO.format(name), (size - 70000, size - 1))
        at = tail.rfind(b"PK\x05\x06")
        disk, cd_disk, _, entries, cd_size, cd_at = struct.unpack("<HHHHII", tail[at + 4: at + 20])
        if 0xFFFF in (entries, cd_disk) or 0xFFFFFFFF in (cd_size, cd_at):
            loc = tail.rfind(b"PK\x06\x07")
            z_disk, z_at = struct.unpack("<IQ", tail[loc + 4: loc + 16])
            end = self.read(z_disk, z_at, 56)
            entries, cd_size, cd_at = struct.unpack("<QQQ", end[32:56])
            cd_disk = struct.unpack("<I", end[20:24])[0]
        cd = self.read(cd_disk, cd_at, cd_size)
        self.index = {}
        p = 0
        while cd[p: p + 4] == b"PK\x01\x02":
            method, crc, packed, size = struct.unpack("<H4xIII", cd[p + 10: p + 28])
            n, e, c, disk = struct.unpack("<HHHH", cd[p + 28: p + 36])
            offset = struct.unpack("<I", cd[p + 42: p + 46])[0]
            name = cd[p + 46: p + 46 + n].decode()
            extra = cd[p + 46 + n: p + 46 + n + e]
            q = 0
            while q + 4 <= len(extra):  # ZIP64 sizes, where a field above was full
                tag, length = struct.unpack("<HH", extra[q: q + 4])
                if tag == 1:
                    body, r = extra[q + 4: q + 4 + length], 0
                    if size == 0xFFFFFFFF:
                        size, r = struct.unpack("<Q", body[r: r + 8])[0], r + 8
                    if packed == 0xFFFFFFFF:
                        packed, r = struct.unpack("<Q", body[r: r + 8])[0], r + 8
                    if offset == 0xFFFFFFFF:
                        offset, r = struct.unpack("<Q", body[r: r + 8])[0], r + 8
                    if disk == 0xFFFF:
                        disk = struct.unpack("<I", body[r: r + 4])[0]
                q += 4 + length
            if name.endswith(".wav"):
                self.index[pathlib.PurePosixPath(name).stem] = [disk, offset, method, crc, packed, size, len(name)]
            p += 46 + n + e + c
        if len(self.index) + 1 < entries * 0.99:
            raise RuntimeError(f"read {len(self.index)} of {entries} entries")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(self.index))

    def read(self, disk, at, n):
        """`n` bytes from a place in one volume, going on into the next ones where it ends."""
        out = b""
        while n > 0:
            name, size = self.volumes[disk]
            part = min(n, size - at)
            if part > 0:
                out += get(ZENODO.format(name), (at, at + part - 1))
            n -= max(part, 0)
            disk, at = disk + 1, 0
        return out

    def file(self, name):
        disk, offset, method, crc, packed, size, n = self.index[name]
        raw = self.read(disk, offset, 30 + n + 256 + packed)
        if raw[:4] != b"PK\x03\x04":
            raise RuntimeError(f"{name}: no file header at {disk}:{offset}")
        a, b = struct.unpack("<HH", raw[26:30])
        body = raw[30 + a + b: 30 + a + b + packed]
        if len(body) < packed:
            raise RuntimeError(f"{name}: header longer than expected")
        data = body if method == 0 else zlib.decompress(body, -15)
        if len(data) != size or zlib.crc32(data) != crc:
            raise RuntimeError(f"{name}: does not match the archive's checksum")
        return data


_clips = None


def clips():
    """Title, author, license and labels of every FSD50K clip, from the dataset's own metadata."""
    global _clips
    if _clips is None:
        META.mkdir(parents=True, exist_ok=True)
        for name in ("FSD50K.metadata.zip", "FSD50K.ground_truth.zip"):
            if not (META / name).exists():
                (META / name).write_bytes(get(ZENODO.format(name)))
        info, truth = zipfile.ZipFile(META / "FSD50K.metadata.zip"), zipfile.ZipFile(META / "FSD50K.ground_truth.zip")
        _clips = {}
        for split in ("dev", "eval"):
            labels = {r["fname"]: r["labels"] for r in csv.DictReader(io.TextIOWrapper(truth.open(f"FSD50K.ground_truth/{split}.csv"), encoding="utf-8"))}
            for k, v in json.loads(info.read(f"FSD50K.metadata/{split}_clips_info_FSD50K.json")).items():
                _clips[k] = {**v, "split": split, "labels": labels.get(k, "")}
    return _clips


_zips = {}


def fsd(clip):
    c = clips()[clip]
    license = "CC0 1.0" if "publicdomain/zero" in c["license"] else c["license"]
    info = {"title": c["title"], "author": c["uploader"], "license": license, "url": f"https://freesound.org/s/{clip}/", "via": "FSD50K", "labels": c["labels"], "about": re.sub(r"\s+", " ", re.sub("<[^>]+>", "", c["description"]))[:400]}

    def data():
        if c["split"] not in _zips:
            _zips[c["split"]] = SplitZip(c["split"])
        return _zips[c["split"]].file(clip)

    return info, data, ".wav"


# ---------- iNaturalist ----------

def inat(ref):
    """`<observation>` for its first CC0 sound, or `<observation>/<sound>`."""
    obs, _, want = ref.partition("/")
    o = json.loads(get(f"https://api.inaturalist.org/v1/observations/{obs}"))["results"][0]
    sounds = [s for s in o["sounds"] if (not want or str(s["id"]) == want)]
    s = next((s for s in sounds if s.get("license_code") == "cc0"), sounds[0])
    name = o["taxon"].get("preferred_common_name") or o["taxon"]["name"]
    license = "CC0 1.0" if s.get("license_code") == "cc0" else str(s.get("license_code"))
    info = {"title": f"{name} ({o['taxon']['name']}), sound {s['id']}", "author": o["user"].get("name") or o["user"]["login"], "license": license, "url": f"https://www.inaturalist.org/observations/{obs}", "via": "iNaturalist", "labels": o["taxon"]["name"], "about": f"{o.get('place_guess') or ''} {o.get('observed_on') or ''} quality {o.get('quality_grade')}"}
    ext = pathlib.PurePosixPath(urllib.parse.urlparse(s["file_url"]).path).suffix or ".bin"
    return info, lambda: get(s["file_url"]), ext


# ---------- Wikimedia Commons ----------

def commons(title):
    q = urllib.parse.urlencode({"action": "query", "titles": f"File:{title}", "prop": "imageinfo", "iiprop": "url|extmetadata", "format": "json", "formatversion": 2})
    page = json.loads(get(f"https://commons.wikimedia.org/w/api.php?{q}"))["query"]["pages"][0]
    i = page["imageinfo"][0]
    m = {k: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", str(v["value"]))).strip() for k, v in i["extmetadata"].items()}
    short = m.get("LicenseShortName", "?")
    license = "CC0 1.0" if short.startswith("CC0") else "Public domain" if short.lower().startswith("public domain") else short
    info = {"title": title, "author": m.get("Artist", "?"), "license": license, "url": i["descriptionurl"], "via": "Wikimedia Commons", "labels": "", "about": m.get("ImageDescription", "")[:400]}
    return info, lambda: get(i["url"]), pathlib.PurePosixPath(title).suffix


KINDS = {"fsd": fsd, "inat": inat, "commons": commons}


def folder(ref):
    kind, _, rest = ref.partition(":")
    return RAW / kind / "".join(c if c.isalnum() or c in "._-" else "_" for c in rest)


def fetch(ref):
    """One recording into its own folder. Returns its info; does nothing if it is there already."""
    at = folder(ref)
    if (at / "info.json").exists():
        return json.loads((at / "info.json").read_text(encoding="utf-8"))
    kind, _, rest = ref.partition(":")
    info, data, ext = KINDS[kind](rest)
    if info["license"] not in FREE:
        raise RuntimeError(f"{ref}: license is {info['license']}, not CC0 or public domain")
    body = data()
    at.mkdir(parents=True, exist_ok=True)
    (at / f"audio{ext}").write_bytes(body)
    info.update(ref=ref, file=f"audio{ext}", bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
    (at / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    time.sleep(1.2)  # Zenodo and iNaturalist both ask for about one request a second at most.
    return info


def write_list():
    text = (HERE / "recipes.py").read_text(encoding="utf-8")
    # Bird recipes write the kind once: P + "156151149".
    refs = set(re.findall(r'"((?:fsd|inat|commons):[^"]+)"', text)) | {f"inat:{n}" for n in re.findall(r'P \+ "([^"]+)"', text)}
    keep = ("title", "author", "license", "url", "file", "bytes", "sha256")
    listed = {ref: {k: fetch(ref)[k] for k in keep} for ref in sorted(refs)}
    SOURCES.write_text(json.dumps(listed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(listed)} recordings listed in {SOURCES.name}")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--list" in sys.argv:
        return write_list()
    listed = {} if not SOURCES.exists() else json.loads(SOURCES.read_text(encoding="utf-8"))
    refs = sys.argv[1:] or list(listed)
    bad = 0
    for ref in refs:
        try:
            i = fetch(ref)
            if ref in listed and listed[ref]["sha256"] != i["sha256"]:
                raise RuntimeError("not the file this was built with: the source has changed")
            print(f"ok  {ref:22} {i['bytes'] / 1e6:6.2f} MB  {i['license']:13} {i['author'][:22]:22} {i['title'][:60]}")
        except Exception as e:  # noqa: BLE001 - one bad source must not stop the rest
            bad += 1
            print(f"BAD {ref}: {type(e).__name__}: {e}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
