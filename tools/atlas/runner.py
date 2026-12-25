"""Runs one Blender job on the second machine. tools/atlas/client.mjs sends this file over SSH and talks to it through
stdin and stdout; nothing is installed for it. It writes only inside its own base folder, which must already exist.

One process per job. It holds the job's slot and the job folder as file locks, so they free themselves when it dies.
It ends, and takes Blender with it, when stdin closes or nothing has arrived for SILENCE seconds.

Frames both ways: 4 bytes length, a JSON object, then `n` bytes of content if the object has "n".
"""
import fcntl
import glob
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time

SILENCE = 60                 # seconds without a sign of life from the PC before the job is killed
GB = 2 ** 30
VRAM_FREE_MB = 4096          # always left for the other services
VRAM_JOB_MB = 3500           # set aside per GPU job; one starts only if this much is free on top
GPU_JOBS = 3
RAM_JOB = 6 * GB             # set aside per job
CPUS_PER_JOB = 3             # sizes the CPU slots; jobs share the allowed cores
MAX_CPU_JOBS = 6
MAX_JOB_BYTES = 2 * GB       # nine jobs, the store and the programs stay under 30 GB together
MAX_STORE = 8 * GB

out_lock = threading.Lock()
inbox = queue.Queue()
last_heard = time.monotonic()
gone = False


def send(obj, body=None):
    if body is not None:
        obj["n"] = len(body)
    head = json.dumps(obj).encode()
    with out_lock:
        try:
            sys.stdout.buffer.write(struct.pack(">I", len(head)) + head + (body or b""))
            sys.stdout.buffer.flush()
        except (OSError, ValueError):
            pass             # the reader notices the closed connection


def listen():
    global last_heard, gone
    f = sys.stdin.buffer
    try:
        while True:
            head = f.read(4)
            if len(head) < 4:
                break
            obj = json.loads(f.read(struct.unpack(">I", head)[0]))
            left, parts = obj.get("n", 0), []
            while left:
                b = f.read1(min(left, 1 << 20))
                if not b:
                    raise EOFError
                last_heard = time.monotonic()
                parts.append(b)
                left -= len(b)
            last_heard = time.monotonic()
            if obj["t"] != "ping":
                obj["body"] = b"".join(parts)
                inbox.put(obj)
    except (OSError, ValueError, EOFError):
        pass
    gone = True


class Gone(Exception):
    pass


def alive():
    if gone or time.monotonic() - last_heard > SILENCE:
        raise Gone()


def receive(timeout=None):
    end = None if timeout is None else time.monotonic() + timeout
    while True:
        try:
            return inbox.get(timeout=0.2 if end is None else max(0.0, min(0.2, end - time.monotonic())))
        except queue.Empty:
            alive()
            if end is not None and time.monotonic() >= end:
                return None


def try_lock(path):
    """An open, locked file, or None when another process holds it."""
    f = open(path, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


# ---------- what is free ----------
def processes():
    """{pid: (process group, cpu ticks, resident bytes)}"""
    out = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                with open("/proc/%s/stat" % p) as f:
                    a = f.read().rsplit(")", 1)[1].split()
                out[int(p)] = (int(a[2]), int(a[11]) + int(a[12]), int(a[21]) * 4096)
            except (OSError, IndexError, ValueError):
                pass
    return out


def busy_ticks():
    with open("/proc/stat") as f:
        a = [int(x) for x in f.readline().split()[1:9]]
    return sum(a) - a[3] - a[4]


def memory():
    m = {}
    with open("/proc/meminfo") as f:
        for line in f:
            k, v = line.split(":")
            m[k] = int(v.split()[0]) * 1024
    return m["MemTotal"], m["MemAvailable"]


def gpu():
    """(name, free MB) of the first NVIDIA GPU."""
    r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20)
    name, free = r.stdout.strip().splitlines()[0].rsplit(",", 1)
    return name.strip(), int(free)


def vram_by_pid():
    r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20)
    rows = [line.split(",") for line in r.stdout.strip().splitlines()]
    return {int(a): int(b) for a, b in rows if a.strip().isdigit() and b.strip().isdigit()}


def cores():
    """All CPU numbers, whole physical cores together."""
    seen, order = set(), []
    for c in sorted(os.sched_getaffinity(0)):
        if c in seen:
            continue
        try:
            with open("/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list" % c) as f:
                sib = []
                for part in f.read().strip().split(","):
                    lo, _, hi = part.partition("-")
                    sib += range(int(lo), int(hi or lo) + 1)
        except OSError:
            sib = [c]
        for s in sib:
            if s not in seen:
                seen.add(s)
                order.append(s)
    return order


def running():
    """Jobs that hold a slot now: [{kind, pgid, ...}]"""
    jobs = []
    for path in glob.glob("cache/locks/slot-*"):
        f = try_lock(path)
        if f:
            f.close()
            continue
        try:
            with open(path) as g:
                jobs.append(json.loads(g.read()))
        except ValueError:
            jobs.append({"kind": "gpu" if "gpu" in path else "cpu"})
    return jobs


def admit(kind, job):
    """(slot file, cpu list, None) or (None, None, reason). Leaves a quarter of the cores and RAM and 4 GB of VRAM free."""
    before, t0 = processes(), busy_ticks()
    time.sleep(0.4)
    after, t1 = processes(), busy_ticks()
    with open("cache/locks/admit", "a+") as gate:
        fcntl.flock(gate, fcntl.LOCK_EX)
        jobs = running()
        groups = {j.get("pgid") for j in jobs} - {None}
        hz = os.sysconf("SC_CLK_TCK") * 0.4
        ours = sum(v[1] - before[p][1] for p, v in after.items() if v[0] in groups and p in before)
        others = max(0.0, (t1 - t0 - ours) / hz)
        order = cores()
        n = min(len(order) - -(-len(order) // 4), int(len(order) - -(-len(order) // 4) - others))
        if n < CPUS_PER_JOB:
            return None, None, "the other services need the cores"
        total, avail = memory()
        rss = {g: sum(v[2] for v in after.values() if v[0] == g) for g in groups}
        reserve = sum(max(0, RAM_JOB - rss.get(j.get("pgid"), 0)) for j in jobs)
        if avail - reserve - RAM_JOB < total / 4:
            return None, None, "not enough free RAM"
        if kind == "gpu":
            names = ["cache/locks/slot-gpu-%d" % i for i in range(GPU_JOBS)]
            others_jobs = [j for j in jobs if j["kind"] == "gpu"]
            if len(others_jobs) >= GPU_JOBS:
                return None, None, "all GPU slots are taken"
            # a job that has just started has not taken its video memory yet
            used = vram_by_pid() if others_jobs else {}
            later = sum(max(0, VRAM_JOB_MB - sum(mb for p, mb in used.items() if p in after and after[p][0] == j.get("pgid"))) for j in others_jobs)
            if gpu()[1] - later < VRAM_FREE_MB + VRAM_JOB_MB:
                return None, None, "not enough free VRAM"
        else:
            names = ["cache/locks/slot-cpu-%d" % i for i in range(min(MAX_CPU_JOBS, n // CPUS_PER_JOB))]
            if sum(j["kind"] == "cpu" for j in jobs) >= len(names):
                return None, None, "all CPU slots are taken"
        for path in names:
            f = try_lock(path)
            if f:
                f.truncate(0)
                f.write(json.dumps({"kind": kind, "job": job}))
                f.flush()
                return f, order[:n], None
        return None, None, "the slot is taken"


def wait_for_slot(kind, job):
    os.makedirs("cache/queue/" + kind, exist_ok=True)
    ticket = "cache/queue/%s/%020d-%s" % (kind, time.time_ns(), job)
    mine = try_lock(ticket)
    told = None
    try:
        while True:
            first = True
            for t in sorted(glob.glob("cache/queue/%s/*" % kind)):
                if t == ticket:
                    break
                f = try_lock(t) if os.path.exists(t) else None
                if f is None:
                    first = first and not os.path.exists(t)
                else:                      # its owner died
                    f.close()
                    unlink(t)
            why = "others are waiting"
            if first:
                slot, cpus, why = admit(kind, job)
                if slot:
                    return slot, cpus
            if why != told:
                told = why
                send({"t": "busy", "why": why})
            m = receive(0.4)
            if m and m["t"] == "bye":
                raise Gone()
    finally:
        unlink(ticket)
        mine.close()


# ---------- files ----------
def unlink(p):
    try:
        os.unlink(p)
    except OSError:
        pass


def store(sha):
    return "cache/store/%s/%s" % (sha[:2], sha)


def keep(sha, body):
    if hashlib.sha256(body).hexdigest() != sha:
        raise RuntimeError("a file arrived damaged")
    p = store(sha)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    t = "%s.%d" % (p, os.getpid())
    with open(t, "wb") as f:
        f.write(body)
    os.replace(t, p)


def inside(rel):
    p = os.path.normpath(rel)
    if p.startswith(("/", "..")) or p == ".":
        raise RuntimeError("bad path " + rel)
    return p


def kill_marked(job, sig):
    """Signal only processes that carry this job's id in their environment."""
    hit = 0
    mark = ("SJSU_JOB=%s\0" % job).encode()
    for p in processes():
        try:
            with open("/proc/%d/environ" % p, "rb") as f:
                if mark in f.read() + b"\0":
                    os.kill(p, sig)
                    hit += 1
        except OSError:
            pass
    return hit


def sweep():
    """Clear what dead jobs left behind and keep the folder small."""
    now = time.time()
    for d in os.listdir("jobs"):
        path = "jobs/" + d
        try:
            if not os.path.exists(path + "/lock"):
                if now - os.stat(path).st_mtime > 60:
                    shutil.rmtree(path, ignore_errors=True)
                continue
            f = try_lock(path + "/lock")
        except OSError:
            continue
        if f:
            n = kill_marked(d, signal.SIGKILL)
            shutil.rmtree(path, ignore_errors=True)
            shutil.rmtree("cache/tmp/" + d, ignore_errors=True)
            f.close()
            print("cleared the leftovers of job %s (%d processes)" % (d, n), file=sys.stderr)
    for d in os.listdir("cache/tmp"):
        p = "cache/tmp/" + d
        if not os.path.exists("jobs/" + d) and now - os.lstat(p).st_mtime > 60:
            shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else unlink(p)
    stamp = "cache/locks/store-checked"
    if not os.path.exists(stamp) or now - os.stat(stamp).st_mtime > 120:
        open(stamp, "w").close()
        files = []
        for a, _, names in os.walk("cache/store"):
            for n in names:
                try:
                    s = os.stat(os.path.join(a, n))
                    files.append((s.st_mtime, s.st_size, os.path.join(a, n)))
                except OSError:
                    pass
        size = sum(f[1] for f in files)
        for mtime, n, p in sorted(files):
            if size < MAX_STORE or now - mtime < 600:
                break
            unlink(p)
            size -= n


PRELUDE = r'''
import os, sys
def _sjsu():
    import genericpath, json, socket, threading
    ALIAS, ROOT = "/proc/self/cwd", os.getcwd()
    known, lock, busy = set(), threading.Lock(), threading.local()
    link = socket.socket(socket.AF_UNIX)
    link.connect(ROOT[:-len("tree")] + "ask")
    f = link.makefile("rw", encoding="utf-8")
    stat = os.stat
    def there(p):
        try:
            stat(p)
            return True
        except (OSError, ValueError):
            return False
    def ask(p, what):
        """Fetch p from the PC if it is a project path that is missing here."""
        if getattr(busy, "on", False):
            return
        try:
            p = os.fsdecode(p)
        except TypeError:
            return
        p = os.path.normpath(os.path.join(ROOT, p))
        if p.startswith(ALIAS + "/"):
            p = ROOT + p[len(ALIAS):]
        if not p.startswith(ROOT + "/") or (p, what) in known or "/node_modules" in p or "__pycache__" in p:
            return
        if what == "file" and there(p):
            return
        busy.on = True
        try:
            with lock:
                known.add((p, what))
                f.write(json.dumps({"path": p[len(ROOT) + 1:], "what": what}) + "\n")
                f.flush()
                f.readline()
        except OSError:
            pass
        finally:
            busy.on = False
    def hook(event, args):
        if event == "open":
            if not isinstance(args[0], int) and not (args[2] or 0) & (os.O_TRUNC | os.O_EXCL):
                ask(args[0], "file")
        elif event in ("os.listdir", "os.scandir"):
            if args[0] is not None and not isinstance(args[0], int):
                ask(args[0], "list")
        elif event == "subprocess.Popen":
            for a in args[1] if isinstance(args[1], (list, tuple)) else ():
                if isinstance(a, (str, os.PathLike)) and "/" in os.fspath(a):
                    ask(a, "file")
    def wrap(mod, name):
        real = getattr(mod, name)
        def test(p, *a, **k):
            if real(p, *a, **k):
                return True
            if isinstance(p, int):
                return False
            ask(p, "file")
            return real(p, *a, **k)
        test.__name__ = name
        return test
    for name in ("exists", "isfile", "isdir"):
        w = wrap(genericpath, name)
        setattr(genericpath, name, w)
        setattr(os.path, name, w)
    sys.addaudithook(hook)
_sjsu()
'''


class Job:
    def __init__(self, job, kind):
        self.id, self.kind = job, kind
        self.dir = "jobs/" + job
        os.mkdir(self.dir)
        self.lock = try_lock(self.dir + "/lock")
        self.tree = os.path.abspath(self.dir + "/tree")
        self.tmp = os.path.abspath("cache/tmp/" + job)
        os.mkdir(self.tree)
        os.mkdir(self.tmp)
        self.base = {}             # path -> (size, mtime) as placed
        self.pc_root = None        # the project folder of the PC and a path after it, with /, \\ or \\\\ between the names
        self.proc = None
        self.blocked = None
        self.asks = queue.Queue()

    def place(self, rel, sha, mtime):
        rel = inside(rel)
        dst = os.path.join(self.tree, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.utime(store(sha))       # last use, for the clean-up
        shutil.copyfile(store(sha), dst)
        if self.pc_root and rel.endswith((".py", ".mjs", ".json")) and os.path.getsize(dst) < 4e6:
            with open(dst, "rb") as f:                           # scripts and job files that name the project folder of the PC
                text = f.read()
            new = self.pc_root.sub(lambda m: b"/proc/self/cwd" + re.sub(rb"\\+", b"/", m[1]), text)
            if new != text:
                with open(dst, "wb") as f:
                    f.write(new)
        os.utime(dst, (mtime, mtime))
        s = os.stat(dst)
        self.base[rel] = (s.st_size, s.st_mtime_ns)

    def bring(self, files):
        """files: [[path, sha, mtime]]. Asks for the content that is not in the store, then writes them all."""
        want = sorted({f[1] for f in files if not os.path.exists(store(f[1]))})
        send({"t": "want", "sha": want})
        waiting = set(want)
        while waiting:
            m = receive()
            if m["t"] == "blob":
                keep(m["sha"], m["body"])
                waiting.discard(m["old"])
                if m["old"] != m["sha"]:       # it changed between hashing and sending
                    for f in files:
                        if f[1] == m["old"]:
                            f[1] = m["sha"]
            elif m["t"] == "bye":
                raise Gone()
        for f in files:
            self.place(*f)

    def serve(self, server):
        """Answers the prelude: one line in, one line out."""
        while True:
            try:
                c, _ = server.accept()
            except OSError:
                return
            threading.Thread(target=self.serve_one, args=(c,), daemon=True).start()

    def serve_one(self, c):
        f = c.makefile("rw", encoding="utf-8")
        try:
            for line in f:
                done = threading.Event()
                self.asks.put((json.loads(line), done))
                done.wait()
                f.write("ok\n")
                f.flush()
        except (OSError, ValueError):
            pass

    def answer(self, ask):
        """Fetch one missing input from the PC (main thread)."""
        send({"t": "ask", "path": inside(ask["path"]), "what": ask["what"]})
        while True:
            m = receive()
            if m["t"] == "give":
                break
            if m["t"] == "bye":
                raise Gone()
        if m.get("blocked"):
            self.blocked = ask["path"]
            return
        for d in m["dirs"]:
            os.makedirs(os.path.join(self.tree, inside(d)), exist_ok=True)
        files = [f for f in m["files"] if not os.path.exists(os.path.join(self.tree, inside(f[0])))]
        if files:
            self.bring(files)

    def run(self, args, cpus, modules, slot):
        base = os.getcwd()
        with open(self.dir + "/prelude.py", "w") as f:
            f.write(PRELUDE)
        os.mkdir(self.tree + "/.home")
        server = socket.socket(socket.AF_UNIX)
        server.bind(self.dir + "/ask")
        server.listen(4)
        threading.Thread(target=self.serve, args=(server,), daemon=True).start()
        if modules:
            os.symlink(modules, self.tree + "/node_modules")
        env = {k: os.environ[k] for k in ("USER", "LOGNAME", "SHELL") if k in os.environ}
        env.update(
            PATH="%s/cache/node/bin:/usr/local/bin:/usr/bin:/bin" % base, LANG="C.UTF-8", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
            HOME="/proc/self/cwd/.home", TMPDIR=self.tmp,       # Blender saves HOME into .blend files, so it must not name the user
            BLENDER_USER_RESOURCES=base + "/cache/blender-user",
            XDG_CACHE_HOME=base + "/cache/xdg-cache", XDG_CONFIG_HOME=base + "/cache/xdg-config",
            OPTIX_CACHE_PATH=base + "/cache/optix", CUDA_CACHE_PATH=base + "/cache/cuda",
            SJSU_JOB=self.id, SJSU_MACHINE="atlas")
        if self.kind == "gpu":
            env["SJSU_GPU_NAME"] = gpu()[0]
            env["SJSU_GPU_LOCKED"] = "1"                      # what blender/lib/gpu.py looks for
        threads = max(4, min(len(cpus), 2 * len(cpus) // max(1, len(running()))))   # running() counts this job too
        # The kernel kills Blender if this process dies. nice, and only the cores that are ours to use.
        cmd = ["setpriv", "--pdeathsig", "KILL", "nice", "-n", "15", "taskset", "-c", ",".join(map(str, cpus)),
               base + "/blender/5.3.1/blender", "--threads", str(threads)] + [os.path.abspath(self.dir + "/prelude.py") if a == "@prelude" else a for a in args]
        t0 = time.time()
        self.proc = p = subprocess.Popen(cmd, cwd=self.tree, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, start_new_session=True)
        info = {"kind": self.kind, "job": self.id, "pgid": p.pid, "since": t0}
        slot.seek(0)
        slot.truncate(0)
        slot.write(json.dumps(info))
        slot.flush()
        with open(self.dir + "/job.json", "w") as f:
            json.dump(info, f)

        def pump():
            for line in p.stdout:
                line = line.replace(b"/proc/self/cwd/", b"").replace(self.tree.encode() + b"/", b"").replace(base.encode(), b"~atlas")
                send({"t": "out"}, line)
        reader = threading.Thread(target=pump, daemon=True)
        reader.start()
        limit, n = None, 0
        while p.poll() is None:
            try:
                ask, done = self.asks.get(timeout=0.2)
                try:
                    self.answer(ask)
                finally:
                    done.set()
            except queue.Empty:
                pass
            alive()
            if inbox.qsize() and inbox.get()["t"] == "bye":
                raise Gone()
            n += 1
            if n % 15 == 0:                                   # about every 3 seconds
                total, avail = memory()
                rss = sum(v[2] for v in processes().values() if v[0] == p.pid)
                if avail < total / 4 and rss > RAM_JOB:
                    limit = "it needed %.0f GB of RAM" % (rss / GB)
                elif self.kind == "gpu" and gpu()[1] < VRAM_FREE_MB:
                    limit = "less than 4 GB of VRAM was left (%d MB)" % gpu()[1]
            if n % 100 == 0 and tree_bytes(self.dir) + tree_bytes(self.tmp) > MAX_JOB_BYTES:
                limit = "its files passed %d GB" % (MAX_JOB_BYTES // GB)
            if limit or self.blocked:
                self.stop()
        reader.join(10)
        server.close()
        return p.returncode, limit, time.time() - t0

    def changed(self):
        out = []
        for a, dirs, names in os.walk(self.tree):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__", ".home")]
            for n in names:
                p = os.path.join(a, n)
                rel = os.path.relpath(p, self.tree)
                if os.path.islink(p) or n.endswith((".pyc", ".blend1", ".blend@")):
                    continue
                s = os.stat(p)
                if self.base.get(rel) != (s.st_size, s.st_mtime_ns):
                    with open(p, "rb") as f:
                        out.append([rel, hashlib.file_digest(f, "sha256").hexdigest(), s.st_size])
        return sorted(out)

    def stop(self):
        """End our own process group, nothing else."""
        p = self.proc
        if p and p.poll() is None:
            for sig, wait in ((signal.SIGTERM, 3), (signal.SIGKILL, 10)):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(wait)
                    break
                except subprocess.TimeoutExpired:
                    pass
                except ProcessLookupError:
                    break
        kill_marked(self.id, signal.SIGKILL)

    def clean(self):
        self.stop()
        shutil.rmtree(self.dir, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)
        self.lock.close()


def tree_bytes(path):
    n = 0
    for a, dirs, names in os.walk(path):
        for x in names:
            try:
                n += os.lstat(os.path.join(a, x)).st_blocks * 512
            except OSError:
                pass
    return n


def modules_for(lock_sha, files):
    """node_modules for this package-lock.json, installed once into the cache."""
    d = "cache/modules/" + lock_sha[:12]
    if not os.path.exists(d + "/ready"):
        with open("cache/locks/modules", "a+") as gate:
            fcntl.flock(gate, fcntl.LOCK_EX)
            if not os.path.exists(d + "/ready"):
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d)
                for name, body in files.items():
                    with open(d + "/" + name, "w", encoding="utf-8") as f:
                        f.write(body)
                b = os.getcwd()
                env = dict(PATH="%s/cache/node/bin:/usr/bin:/bin" % b, HOME=b + "/cache/home", TMPDIR=b + "/cache/tmp", npm_config_cache=b + "/cache/npm",
                           XDG_CACHE_HOME=b + "/cache/xdg-cache", XDG_CONFIG_HOME=b + "/cache/xdg-config")
                r = subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=d, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if r.returncode:
                    raise RuntimeError("npm ci failed: " + r.stdout[-600:])
                open(d + "/ready", "w").close()
                for old in os.listdir("cache/modules"):      # older sets that no running job can still use
                    o = "cache/modules/" + old
                    if o != d and time.time() - os.stat(o).st_mtime > 86400:
                        shutil.rmtree(o, ignore_errors=True)
    return os.path.abspath(d + "/node_modules")


def main():
    base = os.path.expanduser(sys.argv[1] if len(sys.argv) > 1 else "~/code/sjsu-blender")
    try:
        os.chdir(base)
        if not os.path.isfile("blender/5.3.1/blender") or not os.path.isdir("jobs"):
            raise OSError
    except OSError:
        send({"t": "error", "why": "the Blender folder is not set up on the other machine"})
        return
    os.umask(0o022)
    for d in ("cache/locks", "cache/tmp", "cache/store", "cache/home", "cache/modules"):
        os.makedirs(d, exist_ok=True)
    for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, lambda *a: sys.exit(1))
    threading.Thread(target=listen, daemon=True).start()

    def pulse():
        while True:
            time.sleep(10)
            send({"t": "ping"})
    threading.Thread(target=pulse, daemon=True).start()
    hello = receive()
    sweep()
    if hello["t"] == "status":
        total, avail = memory()
        send({"t": "status", "running": running(), "waiting": {k: len(glob.glob("cache/queue/%s/*" % k)) for k in ("cpu", "gpu")},
              "folderGB": round(tree_bytes(".") / GB, 2), "ramFreeShare": round(avail / total, 2), "vramFreeMB": gpu()[1], "jobs": os.listdir("jobs")})
        return
    job, kind = inside(hello["job"]), hello["kind"]
    if "/" in job or kind not in ("cpu", "gpu"):
        raise RuntimeError("bad job")
    j = slot = None
    try:
        slot, cpus = wait_for_slot(kind, job)
        send({"t": "slot"})
        go = receive()
        if go["t"] != "go":
            return
        j = Job(job, kind)
        sep = rb"(?:/|\\{1,2})"
        j.pc_root = re.compile(sep.join(re.escape(p.encode()) for p in go["root"].split("/")) + rb"((?:" + sep + rb"[\w.\- ]+)*)", re.I)
        modules = modules_for(go["lockSha"], go["package"])
        j.bring(go["files"])
        for d in go["dirs"]:
            os.makedirs(os.path.join(j.tree, inside(d)), exist_ok=True)
        send({"t": "start", "cpus": len(cpus)})
        code, limit, seconds = j.run(go["args"], cpus, modules, slot)
        slot.close()                                          # the next job can start while the files travel
        slot = None
        changed = [] if limit or j.blocked else j.changed()
        send({"t": "done", "code": code, "limit": limit, "blocked": j.blocked, "seconds": round(seconds, 1), "changed": changed})
        ok = {c[0] for c in changed}
        while True:
            m = receive()
            if m["t"] == "fetch" and m["path"] in ok:
                with open(os.path.join(j.tree, m["path"]), "rb") as f:
                    send({"t": "file", "path": m["path"]}, f.read())
            elif m["t"] == "bye":
                break
    except Gone:
        pass
    except Exception as e:
        send({"t": "error", "why": "%s: %s" % (type(e).__name__, e)})
    finally:
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(s, signal.SIG_IGN)
        if j:
            j.clean()
        if slot:
            slot.close()


main()
sys.stdout.flush()
os._exit(0)
