"""Download the USGS lidar tiles listed in data/lidar_tiles.txt into data/lidar/.

    python pipeline/fetch_lidar.py

About 545 MB in total. data/lidar/ is ignored by git. The USGS server limits
each connection to roughly 125 kB/s, so each tile is fetched as several byte
ranges in parallel and stitched together; an interrupted run resumes.
Sizes are checked against the server's Content-Length. Pure standard library.

USGS 3DEP lidar is public domain. See credits/geodata.md.
"""
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TILE_LIST = ROOT / "data" / "lidar_tiles.txt"
OUT = ROOT / "data" / "lidar"
CHUNK = 8 * 1024 * 1024
WORKERS = 12
USER_AGENT = "campus-geodata-pipeline/0.1"   # generic on purpose

_print_lock = threading.Lock()


def log(msg):
    with _print_lock:
        print(msg, flush=True)


def head_size(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return int(resp.headers["Content-Length"])


def fetch_range(url, start, end, dest):
    """Bytes [start, end] inclusive -> dest. Resumes a partial chunk file."""
    want = end - start + 1
    for attempt in range(8):
        have = dest.stat().st_size if dest.exists() else 0
        if have == want:
            return
        if have > want:
            dest.unlink()
            have = 0
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": "bytes=%d-%d" % (start + have, end)})
            with urllib.request.urlopen(req, timeout=120) as resp:
                if resp.status != 206:
                    raise IOError("server ignored the Range header (status %s)" % resp.status)
                with open(dest, "ab") as f:
                    while True:
                        buf = resp.read(1 << 16)
                        if not buf:
                            break
                        f.write(buf)
        except (urllib.error.URLError, IOError, OSError, TimeoutError) as exc:
            log("  retry %d for %s @%d: %s" % (attempt + 1, dest.name, start, exc))
    if dest.stat().st_size != want:
        raise IOError("could not download %s" % dest.name)


def plan(url):
    name = url.rsplit("/", 1)[1]
    final = OUT / name
    size = head_size(url)
    if final.exists() and final.stat().st_size == size:
        return name, size, None, []
    part = OUT / (name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if have > size:
        part.unlink()
        have = 0
    chunks = []
    pos = have
    while pos < size:
        end = min(pos + CHUNK, size) - 1
        chunks.append((pos, end, OUT / ("%s.chunk_%012d" % (name, pos))))
        pos = end + 1
    return name, size, part, chunks


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    urls = [u.strip() for u in TILE_LIST.read_text(encoding="utf-8").splitlines() if u.strip()]
    plans = []
    failed = []
    for url in urls:
        try:
            plans.append((url,) + plan(url))
        except (urllib.error.URLError, OSError, KeyError, ValueError) as exc:
            failed.append((url, str(exc)))
            log("FAILED to reach %s: %s" % (url, exc))
    jobs = [(url, s, e, dest) for (url, name, size, part, chunks) in plans for (s, e, dest) in chunks]
    log("%d tiles, %d byte ranges to fetch (%.0f MB)" % (len(plans), len(jobs), sum(e - s + 1 for _, s, e, _ in jobs) / 1e6))
    done = [0]

    def work(job):
        url, s, e, dest = job
        fetch_range(url, s, e, dest)
        with _print_lock:
            done[0] += 1
            if done[0] % 8 == 0 or done[0] == len(jobs):
                print("  %d/%d ranges" % (done[0], len(jobs)), flush=True)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = [pool.submit(work, j) for j in jobs]
        errors = [r.exception() for r in results if r.exception() is not None]
    for err in errors:
        log("range failed: %s" % err)

    for (url, name, size, part, chunks) in plans:
        final = OUT / name
        if part is None:
            log("ok (already complete) %s %d bytes" % (name, size))
            continue
        if any((not dest.exists()) or dest.stat().st_size != e - s + 1 for (s, e, dest) in chunks):
            failed.append((url, "incomplete"))
            log("INCOMPLETE %s (run again to resume)" % name)
            continue
        with open(part, "ab") as out:
            for (s, e, dest) in chunks:
                out.write(dest.read_bytes())
        if part.stat().st_size != size:
            failed.append((url, "size mismatch after stitching"))
            log("SIZE MISMATCH %s: %d != %d" % (name, part.stat().st_size, size))
            continue
        for (_, _, dest) in chunks:
            dest.unlink()
        part.replace(final)
        log("ok %s %d bytes" % (name, size))
    if failed:
        log("%d tile(s) failed; the pipeline builds without them and reports reduced coverage" % len(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
