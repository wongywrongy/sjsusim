"""Measure the offline renders against thresholds.json. Nobody has to listen for this; it does not replace listening.

    node tools/with-server.mjs -- node labs/audio/tools/render.mjs         the renders (about half a minute)
    node tools/with-server.mjs -- node labs/audio/tools/render.mjs loop- --out .tmp/audio/renders-long
                                                                          sustained layers alone, three minutes each
    python labs/audio/tools/check_renders.py                              all checks, exit code 1 if one fails
    python labs/audio/tools/check_renders.py --pictures                   also spectrograms into .tmp/audio/spectrograms/

Loudness and true peak come from ffmpeg (ebur128, astats). Clicks and repetition are measured here, each next to a
control that is wrong on purpose (a hard cut, a plain loop) and has to be caught, or the check itself is broken.
"""
import argparse
import concurrent.futures
import json
import pathlib
import re
import subprocess
import sys

import numpy as np
from scipy import linalg, signal

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import dsp  # noqa: E402

ROOT = HERE.parents[2]
RENDERS = ROOT / ".tmp" / "audio" / "renders"
LONG = ROOT / ".tmp" / "audio" / "renders-long"
PICTURES = ROOT / ".tmp" / "audio" / "spectrograms"
AUDIO = ROOT / "public" / "audio"
TABLE = ROOT / "src" / "audio" / "sounds.gen.ts"
LIMITS = json.loads((HERE / "thresholds.json").read_text(encoding="utf-8"))
failed = []


def verdict(ok, text):
    print(("  ok    " if ok else "  FAIL  ") + text)
    if not ok:
        failed.append(text)


def wav(path):
    """The renders are 32-bit float stereo with a 44-byte header, see wavFile() in render.ts."""
    raw = path.read_bytes()
    rate = int.from_bytes(raw[24:28], "little")
    return np.frombuffer(raw, "<f4", offset=44).reshape(-1, 2).astype(np.float64), rate


def ffmpeg_numbers(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-af", "astats=measure_perchannel=none,ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True)
    text = r.stderr.decode("utf-8", "replace")
    grab = lambda rx: float(re.findall(rx, text)[-1].replace("-inf", "-120"))
    return {"lufs": grab(r"I:\s+(-?[\d.]+|-inf) LUFS"), "lra": grab(r"LRA:\s+(-?[\d.]+) LU"), "truePeak": grab(r"Peak:\s+(-?[\d.]+|-inf) dBFS"), "dc": abs(grab(r"DC offset: (-?[\d.]+)"))}


# ---------- clicks ----------

def surprise(x, rate, order=24):
    """What a linear prediction from the last samples cannot explain. Steady sound predicts itself; a cut does not."""
    n = min(len(x), rate * 20)
    part = x[(len(x) - n) // 2:][:n]
    r = signal.fftconvolve(part, part[::-1])[n - 1: n + order]
    r[0] *= 1 + 1e-7
    a = linalg.solve_toeplitz(r[:-1], r[1:]) if r[0] > 0 else np.zeros(order)
    return np.abs(signal.lfilter(np.concatenate([[1], -a]), [1], x))


def windows(e, n):
    m = len(e) // n
    return e[: m * n].reshape(m, n).max(axis=1)


def loudest_near(e, at, rate, reach=0.006):
    a, b = int((at - reach) * rate), int((at + reach) * rate)
    return e[max(a, 0): max(b, 1)].max() if b > 0 and a < len(e) else 0.0


def clicks(stats, x, rate, ends_only):
    """Worst scheduled edge against the layer's own background, in dB, and the same for a hard cut in its place."""
    mono = x.mean(axis=1)
    e = surprise(mono, rate)
    limit = np.percentile(windows(e, int(0.012 * rate)), LIMITS["clicks"]["percentile"])
    seconds = len(mono) / rate
    edges = []
    for v in stats["events"]:
        edges += [v["end"]] if ends_only else [v["start"], v["start"] + v["fade"], v["end"] - v["fade"], v["end"]]
    edges = [t for t in edges if 0.05 < t < seconds - 0.05]
    if not edges or limit <= 0:
        return None
    worst = max(loudest_near(e, t, rate) for t in edges)
    # The control: the layer's sound switched off for 50 ms, at its median level, without a fade.
    cuts = []
    for t in np.linspace(3, seconds - 3, 9):
        broken = mono.copy()
        a = int(t * rate)
        broken[a: a + int(0.05 * rate)] = 0
        cuts.append(loudest_near(surprise(broken[a - rate: a + rate], rate), 1.0, rate))
    db = lambda v: 20 * np.log10(max(v, 1e-12) / limit)
    return len(edges), db(worst), db(float(np.median(cuts)))


# ---------- loops ----------

def envelopes(x, rate, hop=0.02):
    """Levels of eight bands every 20 ms, with slow swells taken out: the fingerprint of a recording."""
    n = int(rate * hop)
    edges = np.geomspace(120, min(9000, rate * 0.45), 9)
    out = []
    for lo, hi in zip(edges, edges[1:]):
        y = signal.sosfilt(signal.butter(3, [lo, hi], "bandpass", fs=rate, output="sos"), x)
        m = len(y) // n
        out.append(10 * np.log10((y[: m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-14))
    e = np.array(out)
    e -= signal.fftconvolve(np.pad(e, ((0, 0), (50, 50)), "edge"), np.ones((1, 101)) / 101, "valid", axes=1)
    e /= e.std(axis=1, keepdims=True) + 1e-9
    return e


def repetition(x, rate, longest=60.0, hop=0.02):
    """How much the sound looks like itself a while earlier: the highest correlation at any lag from 2 s to a minute."""
    e = envelopes(x, rate, hop)
    n = e.shape[1]
    size = 2 ** int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(e, size, axis=1)
    c = np.fft.irfft((f * f.conj()).sum(axis=0), size)[:n] / e.shape[0]
    lags = np.arange(n)
    c = c / np.maximum(n - lags, 1)
    a, b = int(2 / hop), int(min(longest, n * hop * 0.6) / hop)
    k = a + int(np.argmax(c[a:b]))
    return float(c[k]), k * hop


def level_steps(stats, x, rate):
    """Loudness 1.5 s after each crossfade against 1.5 s before it, for sounds with one voice at a time."""
    y = dsp.k_weight(x.mean(axis=1), rate)
    level = lambda a, b: 10 * np.log10(np.mean(y[int(max(a, 0) * rate): int(b * rate)] ** 2) + 1e-14)
    seconds = len(y) / rate
    steps = [abs(level(v["start"] + v["fade"], v["start"] + v["fade"] + 1.5) - level(v["start"] - 1.5, v["start"])) for v in stats["events"] if v["start"] > 2 and v["start"] + v["fade"] + 1.5 < seconds]
    return max(steps, default=0.0)


# ---------- one-shots in the shipped files ----------

def table():
    """File name -> its takes as (start, length), read from the table the game uses."""
    out = {}
    for name, body in re.findall(r"^  (\w+): \{\n(.*?)^  \},$", TABLE.read_text(encoding="utf-8"), re.S | re.M):
        out[name] = [(float(a), float(d)) for a, d in re.findall(r"\{ at: ([\d.]+), dur: ([\d.]+)", body)]
    return out


def edges_of_takes(name, takes):
    """Loudest sample near an edge and between takes, in dB under the peak of the take it belongs to."""
    x = np.abs(dsp.decode(AUDIO / f"{name}.mp3"))
    at = lambda a, b: float(x[max(0, int(a * dsp.SR)): int(b * dsp.SR)].max(initial=0))
    db = lambda v, peak: 20 * np.log10(max(v, 1e-9) / peak)
    edge, gap = -200.0, -200.0
    for i, (a, d) in enumerate(takes):
        peak = at(a, a + d)
        edge = max(edge, db(at(a - 0.003, a + 0.0005), peak), db(at(a + d - 0.0005, a + d + 0.003), peak))
        after = takes[i + 1][0] if i + 1 < len(takes) else a + d + 0.1
        gap = max(gap, db(at(a + d + 0.03, after - 0.03), peak))
    return edge, gap


# ---------- the checks ----------

def short_term(x, rate):
    return dsp.loudness_track(x, window=3.0, hop=1.0, sr=rate)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--pictures", action="store_true")
    a = ap.parse_args()
    files = sorted(RENDERS.glob("*.wav"))
    if not files:
        sys.exit("no renders: run node tools/with-server.mjs -- node labs/audio/tools/render.mjs first")
    newest = max(f.stat().st_mtime for f in [*AUDIO.glob("*.mp3"), *(ROOT / "src" / "audio").glob("*.ts")])
    old = [f.stem for f in files if f.stat().st_mtime < newest]
    if old:
        print(f"NOTE: {len(old)} renders are older than the sounds or the engine: {', '.join(old[:4])}...")
    stats = {f.stem: json.loads(f.with_suffix(".json").read_text()) for f in files}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        numbers = dict(zip([f.stem for f in files], pool.map(ffmpeg_numbers, files)))

    print("\nDownload")
    total = sum(f.stat().st_size for f in AUDIO.glob("*"))
    verdict(total <= LIMITS["budget"]["publicAudioBytes"], f"public/audio is {total / 1e6:.2f} MB of {LIMITS['budget']['publicAudioBytes'] / 1e6:.1f} MB")

    print("\nOne-shots in the files (dB under their own peak)")
    worst = {name: edges_of_takes(name, takes) for name, takes in table().items() if takes}
    k = max(worst, key=lambda q: worst[q][0])
    verdict(worst[k][0] <= LIMITS["takes"]["edgeDb"], f"every one of {sum(len(t) for t in table().values())} starts and ends at {worst[k][0]:.0f} dB or less ({k}), limit {LIMITS['takes']['edgeDb']}")
    k = max(worst, key=lambda q: worst[q][1])
    verdict(worst[k][1] <= LIMITS["takes"]["gapDb"], f"silence between them: {worst[k][1]:.0f} dB at most ({k}), limit {LIMITS['takes']['gapDb']}")

    print("\nPeaks, all renders")
    pre = {k: 20 * np.log10(max(s["preLimiterPeak"], 1e-9)) for k, s in stats.items()}
    k = max(pre, key=pre.get)
    verdict(pre[k] <= LIMITS["peaks"]["preLimiterDb"], f"mix before the safety stage peaks at {pre[k]:.1f} dB at most ({k}), limit {LIMITS['peaks']['preLimiterDb']:.0f}")
    k = max(numbers, key=lambda q: numbers[q]["truePeak"])
    verdict(numbers[k]["truePeak"] <= LIMITS["peaks"]["truePeakDb"], f"true peak of the output {numbers[k]['truePeak']:.1f} dB at most ({k}), limit {LIMITS['peaks']['truePeakDb']:.0f}: nothing clips")
    k = max(numbers, key=lambda q: numbers[q]["dc"])
    verdict(numbers[k]["dc"] <= LIMITS["peaks"]["dcOffset"], f"DC offset {numbers[k]['dc']:.5f} at most ({k})")

    print("\nWalks")
    W = LIMITS["walks"]
    walks = {k: numbers[k]["lufs"] for k in stats if k.startswith("walk-")}
    for k, lufs in walks.items():
        lo, hi = W[k.removeprefix("walk-")]
        verdict(lo <= lufs <= hi, f"{k}: {lufs:.1f} LUFS, wanted {lo} to {hi}. Loudness range {numbers[k]['lra']:.1f} LU")
    if walks:
        spread = max(walks.values()) - min(walks.values())
        verdict(spread <= W["spreadLu"], f"loudest and quietest walk are {spread:.1f} LU apart, limit {W['spreadLu']}")
    for k in [k for k in stats if k.startswith("ambience-")]:
        x, rate = wav(RENDERS / f"{k}.wav")
        s = short_term(x, rate)
        step = float(np.abs(np.diff(s)).max())
        limit = W["ambienceStepOnStreetLuPerSecond" if "corner" in k else "ambienceStepLuPerSecond"]
        verdict(step <= limit, f"{k}: without footsteps the loudness moves {step:.1f} LU in a second at most, limit {limit}")
        verdict(s.max() - s.min() <= W["shortTermRangeLu"], f"{k}: {s.max() - s.min():.1f} LU between its loudest and quietest 3 s, limit {W['shortTermRangeLu']}")

    print("\nPlaces, standing still")
    places = {k: numbers[k]["lufs"] for k in stats if k.startswith("place-")}
    for hour in sorted({k.rsplit("-", 1)[1] for k in places}):
        here = {k.removeprefix("place-").removesuffix(f"-{hour}"): v for k, v in places.items() if k.endswith(hour)}
        lo, hi = min(here, key=here.get), max(here, key=here.get)
        verdict(here[hi] - here[lo] <= LIMITS["places"]["spreadLu"], f"{hour}: {here[hi] - here[lo]:.1f} LU from the quietest ({lo} {here[lo]:.1f}) to the loudest ({hi} {here[hi]:.1f}), limit {LIMITS['places']['spreadLu']}")
        verdict(here[lo] >= LIMITS["places"]["floorLufs"], f"{hour}: nowhere quieter than {LIMITS['places']['floorLufs']} LUFS")
        print("          " + ", ".join(f"{k} {v:.0f}" for k, v in sorted(here.items(), key=lambda q: -q[1])))

    print("\nClicks at scheduled edges (dB against the layer's own 99.9th percentile; a hard cut for comparison)")
    seen = []
    for f in files:
        if not f.stem.startswith("layer-"):
            continue
        x, rate = wav(f)
        r = clicks(stats[f.stem], x, rate, ends_only=any(q in f.stem for q in ("steps", "ride", "birds", "passby", "plane")))
        if r is None:
            continue
        n, worst, cut = r
        seen.append((f.stem, worst, cut))
        verdict(worst <= LIMITS["clicks"]["marginDb"], f"{f.stem.removeprefix('layer-'):15} {n:4} edges, worst {worst:+6.1f} dB, hard cut {cut:+6.1f} dB{'' if cut > LIMITS['clicks']['marginDb'] else '  (this sound hides its own cuts)'}")
    caught = [k for k, _, cut in seen if cut > LIMITS["clicks"]["marginDb"]]
    if seen:
        verdict(len(caught) >= 1, f"the check catches a hard cut in {len(caught)} of {len(seen)} layers: {', '.join(k.removeprefix('layer-') for k in caught)}")

    print("\nRepetition in three minutes of each sustained layer")
    for f in sorted(LONG.glob("loop-*.wav")):
        s = json.loads(f.with_suffix(".json").read_text())
        x, rate = wav(f)
        mono = x.mean(axis=1)
        used = max({e["sound"] for e in s["events"]}, key=[e["sound"] for e in s["events"]].count)
        file = dsp.decode(AUDIO / f"{used}.mp3", rate)
        plain = np.tile(file, int(np.ceil(len(mono) / len(file))))[: len(mono)]
        r, lag = repetition(mono, rate)
        c, _ = repetition(plain, rate)
        L = LIMITS["loops"]
        verdict(r <= L["maxAutocorrelation"] and c >= L["minControlAutocorrelation"], f"{f.stem.removeprefix('loop-'):10} {used:9} likeness {r:.2f} (at {lag:.1f} s), limit {L['maxAutocorrelation']}; the {len(file) / rate:.0f} s file as a plain loop scores {c:.2f}")
        step = level_steps(s, x, rate)
        verdict(step <= L["maxSegmentLevelStepLu"], f"{'':10} level changes {step:.1f} LU across a crossfade at most, limit {L['maxSegmentLevelStepLu']:.0f}")

    print("\nFrame time, walks (this PC, headless Chrome)")
    for k in [k for k in stats if k.startswith("walk-")]:
        u = stats[k]["update"]
        verdict(u["mean"] <= LIMITS["frame"]["meanMs"] and u["p99"] <= LIMITS["frame"]["p99Ms"], f"{k}: update() {u['mean']:.3f} ms on average, 99th percentile {u['p99']:.2f}, longest {u['max']:.1f}")

    if a.pictures:
        PICTURES.mkdir(parents=True, exist_ok=True)

        def picture(f):
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(f), "-lavfi", "aformat=channel_layouts=mono,showspectrumpic=s=1400x360:scale=log:fscale=log:drange=90:limit=0:color=magma:legend=1", str(PICTURES / f"{f.stem}.png")], check=True)

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(picture, files))
        print(f"\n{len(files)} spectrograms in {PICTURES}")

    print(f"\n{'ALL PASS' if not failed else f'{len(failed)} FAILED'}. Nobody has listened to these files.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
