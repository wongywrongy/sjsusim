"""The Python side of lib/part.mjs: same arguments, same result file, so run.mjs can read every part the same way."""
import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_ORDER = {"pass": 0, "warn": 1, "fail": 2}


def args(**extra):
    p = argparse.ArgumentParser()
    p.add_argument("--pub", default=str(ROOT / "public"), help="data and models to check: public/ or a build's output folder")
    p.add_argument("--site", default="", help="a finished build; same as --pub here")
    p.add_argument("--url", default="", help="not used by this part")
    p.add_argument("--out", default=str(ROOT / ".tmp" / "qa" / "part"))
    for k, v in extra.items():
        p.add_argument("--" + k.replace("_", "-"), default=v, type=type(v))
    a = p.parse_args()
    a.pub = Path(a.site or a.pub).resolve()
    a.out = Path(a.out).resolve()
    a.out.mkdir(parents=True, exist_ok=True)
    return a


class Part:
    def __init__(self, id, title, out):
        self.id, self.title, self.out = id, title, Path(out)
        self.t0 = time.time()
        self.items = []
        self.numbers = {}

    def add(self, status, key, text, rank=0.0, pictures=(), **data):
        """status: pass | warn | fail. `key` is stable between runs, `rank` sorts findings, worst (largest) first."""
        self.items.append(dict(status=status, key=key, text=text, rank=round(float(rank), 3), pictures=[self._rel(p) for p in pictures], **data))

    def _rel(self, p):
        return os.path.relpath(str(p), str(self.out)).replace("\\", "/")

    def finish(self, checked, summary="", pictures=()):
        self.items.sort(key=lambda i: (-_ORDER[i["status"]], -i["rank"]))
        fails = [i for i in self.items if i["status"] == "fail"]
        warns = [i for i in self.items if i["status"] == "warn"]
        status = "notrun" if not checked else "fail" if fails else "warn" if warns else "pass"
        result = dict(id=self.id, title=self.title, status=status, checked=int(checked), fails=len(fails), warns=len(warns), summary=summary,
                      seconds=round(time.time() - self.t0, 1), numbers=self.numbers, pictures=[self._rel(p) for p in pictures], items=self.items)
        (self.out / (self.id + ".json")).write_text(json.dumps(result, indent=1), encoding="utf-8")
        print("[%s] %s  %d checked, %d failed, %d warnings, %.1f s. %s" % (self.id, status.upper(), checked, len(fails), len(warns), result["seconds"], summary))
        shown = [i for i in self.items if i["status"] != "pass"]
        for i in shown[:25]:
            print("  %s  %s" % ("FAIL" if i["status"] == "fail" else "warn", i["text"]))
        if len(shown) > 25:
            print("  ... %d more in %s" % (len(shown) - 25, self.out / (self.id + ".json")))
        return 1 if fails or not checked else 0
