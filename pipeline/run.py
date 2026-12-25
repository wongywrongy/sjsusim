"""Raw data -> game files. `npm run data` runs this.

    python pipeline/run.py            build public/data/ from data/raw/ + data/derived/, then validate
    python pipeline/run.py --lidar    first rebuild data/derived/ from the LAZ tiles in data/lidar/
                                      (needs .venv, see pipeline/README.md), then build as above,
                                      then measure the result against the lidar (as --fit)
    python pipeline/run.py --fit      only measure public/data/manifest.json against the lidar roof
                                      surface -> data/derived/reports/volume-fit.md (needs .venv)
    python pipeline/run.py --check    only validate public/data/ against shared/types.ts
    python pipeline/run.py --hashes   print the SHA-256 of every file in public/data/

The default build is pure standard library (any Python 3.9+, no packages, no
network) and byte-reproducible. Only --lidar and --fit need numpy and friends;
they re-run themselves inside .venv.
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "shared"))

VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
SETUP_HINT = (
    "The lidar stage needs the pipeline virtualenv. From the repo root:\n"
    "    python -m venv .venv\n"
    "    %s -m pip install -r pipeline/requirements.txt\n" % (".venv\\Scripts\\python.exe" if os.name == "nt" else ".venv/bin/python")
)


def hashes(directory):
    out = []
    for p in sorted(directory.iterdir()):
        if p.is_file():
            out.append((p.name, hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_size))
    return out


def print_hashes(directory):
    for name, digest, size in hashes(directory):
        print("  %s  %9d  %s" % (digest, size, name))


def run_in_venv(inner_flag, argv):
    """Run one of the numpy stages (--lidar-inner, --fit-inner) with the .venv interpreter."""
    if not VENV_PY.exists():
        sys.stderr.write(SETUP_HINT)
        return 2
    # -I: isolated (the tiles are downloaded data); -X utf8: the console is cp1252 on Windows
    cmd = [str(VENV_PY), "-I", "-X", "utf8", str(Path(__file__).resolve()), inner_flag] + argv
    sys.stdout.flush()      # keep our lines ahead of the child's when the output goes to a file
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    args = set(argv)
    public = ROOT / "public" / "data"

    if "--hashes" in args:
        print_hashes(public)
        return 0
    if "--check" in args:
        import validate
        return validate.main()

    if "--lidar-inner" in args or "--fit-inner" in args:
        try:
            from lidar import fit, stage
        except ImportError as exc:
            sys.stderr.write("lidar stage cannot start: %s\n%s" % (exc, SETUP_HINT))
            return 2
        if "--fit-inner" in args:
            return fit.main()
        return stage.main([a for a in argv if a != "--lidar-inner"])
    if "--fit" in args:
        return run_in_venv("--fit-inner", [])
    if "--lidar" in args:
        code = run_in_venv("--lidar-inner", [a for a in argv if a != "--lidar"])
        if code != 0:
            return code

    import build
    import validate
    print("== build public/data ==")
    build.build()
    print("== validate ==")
    code = validate.main()
    print("== sha256 of public/data ==")
    print_hashes(public)
    if "--lidar" in args and code == 0:
        print("== volume fit against the lidar ==")
        code = run_in_venv("--fit-inner", [])
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
