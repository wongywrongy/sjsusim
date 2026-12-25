"""Repo paths and the one coordinate conversion (shared/coords.py)."""
import os
import sys

LIB = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(LIB, "..", ".."))
SHARED = os.path.join(REPO, "shared")
DATA_RAW = os.path.join(REPO, "data", "raw")
DATA_DERIVED = os.path.join(REPO, "data", "derived")
PUBLIC = os.path.join(REPO, "public")
MANIFEST = os.path.join(PUBLIC, "data", "manifest.json")
MODELS_LANDMARKS = os.path.join(PUBLIC, "models", "landmarks")
TMP = os.path.join(REPO, ".tmp", "landmarks")

if SHARED not in sys.path:
    sys.path.insert(0, SHARED)
import coords  # noqa: E402  (shared/coords.py: the only lat/lon conversion in the project)


def tmp(*parts):
    """Path inside .tmp/landmarks/, parent folders created."""
    p = os.path.join(TMP, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def scratch(track, *parts):
    """Path inside .tmp/<track>/ (your own scratch folder), parent folders created."""
    p = os.path.join(REPO, ".tmp", track, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def landmark(name, *parts):
    """Path inside blender/landmarks/<name>/."""
    return os.path.join(REPO, "blender", "landmarks", name, *parts)


def rel(path):
    """Repo-relative path with forward slashes, for logs."""
    return os.path.relpath(path, REPO).replace("\\", "/")


def script_args():
    """Arguments after `--` on the Blender command line."""
    argv = sys.argv
    return argv[argv.index("--") + 1:] if "--" in argv else []
