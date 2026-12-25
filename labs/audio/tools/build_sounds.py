"""Build every sound the game ships, from the source recordings to the MP3s, the table and the credits.

    python -I labs/audio/tools/fetch_sources.py            download the recordings listed in sources.json (once)
    python -I labs/audio/tools/build_sounds.py             public/audio/*.mp3, src/audio/sounds.gen.ts, credits/audio.md
    python -I labs/audio/tools/build_sounds.py --only passby,birds
    python -I labs/audio/tools/build_sounds.py --stand-ins   noise instead of recordings, to test the engine without them

Each sound is one function in recipes.py. A *texture* is a stretch of even sound for the crossfading player; *takes*
are one-shots laid out in one file with silence between them. `level` is the loudness it is mastered to: integrated
LUFS for textures, the loudest 0.4 s of the average take for takes. src/audio/mix.ts works in dB from there.
"""
import argparse
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dsp  # noqa: E402
from dsp import SR  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "public" / "audio"
TABLE = ROOT / "src" / "audio" / "sounds.gen.ts"
CREDITS = ROOT / "credits" / "audio.md"
GAP = 0.16  # silence between takes: more than any decoder's delay


class Take:
    """One one-shot: samples, and where it came from. `peak` is the moment of closest approach in seconds."""

    def __init__(self, x, source, label=None, peak=None):
        self.x, self.source, self.label, self.peak = np.asarray(x, float), source, label, peak


def lay_out(takes, level, even=0.7, crest=None, group=None):
    """Level the takes against each other and put them in a row.

    even   1 = all the same loudness, 0 = as recorded
    group  "source" or "label": takes that share one are levelled together, so that two recordings made at different
           distances, or a joint and a crash, all end up around `level`
    crest  how far the sharpest sample may stand over the loudness, dB. A microphone next to a shoe hears a click that
           no standing ear does.
    """
    loud = np.array([dsp.loudest(t.x) for t in takes])
    key = [getattr(t, group) if group else "" for t in takes]
    means = {k: float(np.mean([l for l, q in zip(loud, key) if q == k])) for k in key}
    row, table, at = [np.zeros(int(GAP * SR))], [], GAP
    for t, l, k in zip(takes, loud, key):
        to = level + (l - means[k]) * (1 - even)
        x = dsp.gain(t.x, to - l)
        for _ in range(5 if crest else 0):
            x = dsp.under(x, 10 ** ((to + crest) / 20))
            x = dsp.gain(x, to - dsp.loudest(x))
        table.append({"at": round(at, 4), "dur": round(len(x) / SR, 4), "peak": None if t.peak is None else round(t.peak, 3), "label": t.label, "source": t.source})
        row += [x, np.zeros(int(GAP * SR))]
        at += len(x) / SR + int(GAP * SR) / SR
    return np.concatenate(row), table


def q(s):
    return json.dumps(s, ensure_ascii=False)


def build(name, spec, sources):
    made = spec["make"]()
    if spec["kind"] == "texture":
        x, used = made
        x = dsp.fade(dsp.gain(x, spec["level"] - dsp.integrated(x)), 0.02, 0.02)
        table = None
    else:
        x, table = lay_out(made, spec["level"], **{k: spec[k] for k in ("even", "crest", "group") if k in spec})
        used = list(dict.fromkeys(t["source"] for t in table))
    over = dsp.peak_db(x) - spec.get("ceiling", -1.5)
    if over > 0:
        print(f"  {name}: peak {over:+.1f} dB over the ceiling, whole file turned down")
        x = dsp.gain(x, -over)
    path = OUT / f"{name}.mp3"
    dsp.encode_mp3(x, path, spec["kbps"], rate_out=spec.get("rate"))
    back = dsp.decode(path)
    # Measured on the decoded file, so the table describes what is played.
    lufs = dsp.integrated(back) if table is None else max(dsp.loudest(back[int(t["at"] * SR): int((t["at"] + t["dur"]) * SR)]) for t in table)
    if table:
        for t in table:
            t["credit"] = used.index(t.pop("source"))
    return {
        "file": f"audio/{path.name}", "bytes": path.stat().st_size, "seconds": round(len(x) / SR, 2), "sampleRate": spec.get("rate") or SR, "kind": spec["kind"],
        "onset": round(dsp.onset(back), 4) if table else 0, "lufs": round(lufs, 1), "peakDb": round(dsp.peak_db(back), 1), "use": spec["use"], "takes": table,
        "credits": [{**sources[s], "edit": spec["edit"].get(s) or spec["edit"]["*"]} for s in used],
    }


def write_table(built):
    lines = [
        "// Written by labs/audio/tools/build_sounds.py. Do not edit: change recipes.py and build again.",
        "import type { SoundDef } from './types';",
        "",
        "export type SoundId = " + " | ".join(f"'{n}'" for n in built) + ";",
        "",
        "export const SOUNDS: Readonly<Record<SoundId, SoundDef>> = {",
    ]
    for n, d in built.items():
        lines.append(f"  {n}: {{")
        for k in ("file", "bytes", "seconds", "sampleRate", "kind", "onset", "lufs", "peakDb", "use"):
            lines.append(f"    {k}: {q(d[k])},")
        if d["takes"]:
            lines.append("    takes: [")
            for t in d["takes"]:
                lines.append("      { " + ", ".join(f"{k}: {q(t[k])}" for k in ("at", "dur", "peak", "label", "credit") if t.get(k) is not None) + " },")
            lines.append("    ],")
        lines.append("    credits: [")
        for c in d["credits"]:
            lines.append("      { " + ", ".join(f"{k}: {q(c[k])}" for k in ("title", "author", "license", "url", "edit")) + " },")
        lines += ["    ],", "  },"]
    lines += ["};", ""]
    TABLE.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_credits(built, extra):
    n = sum(len(d["credits"]) for d in built.values())
    out = ["# Sound", "", "Written by `labs/audio/tools/build_sounds.py`; do not edit by hand.", "", *extra, ""]
    for name, d in built.items():
        out += [f"## `public/{d['file']}`: {d['use']}", "", "| Recording | Author | License | What was done |", "|---|---|---|---|"]
        cell = lambda s: s.replace("|", "\\|")
        for c in d["credits"]:
            title = f"[{cell(c['title'])}]({c['url']})" if c["url"].startswith("http") else cell(c["title"])
            out.append(f"| {title} | {cell(c['author'])} | {c['license']} | {cell(c['edit'])} |")
        out.append("")
    CREDITS.write_text("\n".join(out), encoding="utf-8", newline="\n")
    return n


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--stand-ins", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.stand_ins:
        import standins as recipes
    else:
        import recipes
    cache = ROOT / ".tmp" / "audio" / ("built-standins.json" if a.stand_ins else "built.json")
    built = json.loads(cache.read_text(encoding="utf-8")) if a.only and cache.exists() else {}
    only = [s for s in a.only.split(",") if s]
    for name, spec in recipes.SOUNDS.items():
        if only and name not in only and name in built:
            continue
        built[name] = build(name, spec, recipes.SOURCES)
        d = built[name]
        print(f"{name:14} {d['bytes'] / 1000:7.1f} kB {d['seconds']:6.1f} s  {d['lufs']:6.1f} LUFS  peak {d['peakDb']:5.1f} dB  {len(d['takes'] or [])} takes")
    built = {n: built[n] for n in recipes.SOUNDS}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(built, ensure_ascii=False), encoding="utf-8")
    for f in OUT.glob("*.mp3"):
        if f.stem not in built:
            f.unlink()
    write_table(built)
    n = write_credits(built, recipes.CREDIT_NOTES)
    total = sum(d["bytes"] for d in built.values())
    limit = json.loads((HERE / "thresholds.json").read_text(encoding="utf-8"))["budget"]["publicAudioBytes"]
    print(f"{len(built)} files, {total / 1e6:.2f} MB of {limit / 1e6:.0f} MB, {sum(d['seconds'] for d in built.values()):.0f} s, {n} credits")
    if total > limit:
        sys.exit("over the download budget")


if __name__ == "__main__":
    main()
