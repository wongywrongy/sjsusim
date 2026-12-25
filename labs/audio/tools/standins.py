"""Filtered noise in the shape of every sound, so the engine and the checks can run before (or without) recordings."""
import numpy as np
from build_sounds import Take
from dsp import SR, fade, highpass, lowpass

SOURCES = {"noise": {"title": "Stand-in noise", "author": "labs/audio/tools/standins.py", "license": "Synthesized", "url": "labs/audio/tools/standins.py"}}
CREDIT_NOTES = ["STAND-INS: these files are noise for testing, not the real sounds. Run build_sounds.py without --stand-ins."]
EDIT = {"*": "generated"}


def rng(k):
    return np.random.default_rng(k)


def hiss(seconds, lo, hi, k, wobble=0.0):
    x = lowpass(highpass(rng(k).standard_normal(int(seconds * SR)), lo), hi)
    if wobble:
        n = int(seconds * 3) + 2
        x *= 1 + wobble * np.interp(np.arange(len(x)), np.linspace(0, len(x), n), rng(k + 1).uniform(-1, 1, n))
    return x


def texture(seconds, lo, hi, level, use, kbps=64, rate=None, wobble=0.2, k=1):
    return {"kind": "texture", "level": level, "kbps": kbps, "rate": rate, "use": use, "edit": EDIT, "make": lambda: (hiss(seconds, lo, hi, k, wobble), ["noise"])}


def hits(n, dur, lo, hi, decay, k, labels=(None,)):
    out = []
    for i in range(n):
        x = hiss(dur, lo, hi, k * 100 + i) * np.exp(-np.arange(int(dur * SR)) / SR / decay)
        out.append(Take(fade(x, 0.002, 0.03), "noise", labels[i % len(labels)]))
    return out


def takes(make, level, use, kbps=80, **more):
    return {"kind": "takes", "level": level, "kbps": kbps, "use": use, "edit": EDIT, "make": make, **more}


def passes(n, dur, k):
    out = []
    for i in range(n):
        t = np.arange(int(dur * SR)) / SR
        x = hiss(dur, 80, 5000, k + i) / (1 + ((t - dur / 2) * 1.6) ** 2)
        out.append(Take(fade(x, 0.4, 0.6), "noise", "truck" if i == n - 1 else "car", dur / 2))
    return out


def chirps(species, each, k):
    out = []
    for s, name in enumerate(species):
        for i in range(each):
            r = rng(k + s * 10 + i)
            t = np.arange(int(r.uniform(0.3, 0.9) * SR)) / SR
            f = 2200 + 500 * s + 400 * np.sin(2 * np.pi * r.uniform(4, 11) * t)
            out.append(Take(fade(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.abs(np.sin(2 * np.pi * r.uniform(2, 5) * t)), 0.01, 0.05), "noise", name))
    return out


SOUNDS = {
    "city": texture(28, 40, 400, -30, "the city, far off", 48, 22050),
    "avenue": texture(26, 60, 2500, -26, "steady traffic on the streets around campus", 64, 32000, k=2),
    "passby": takes(lambda: passes(6, 6, 40), -22, "single vehicles"),
    "plane": takes(lambda: passes(1, 24, 60), -31, "a jet landing at San José airport", 48),
    "wind": texture(24, 700, 7000, -30, "wind in the trees", k=3, wobble=0.4),
    "birds": takes(lambda: chirps(["house finch", "american crow", "mourning dove"], 3, 70), -27, "birds"),
    "crickets": texture(16, 4000, 5500, -35, "crickets", k=4, wobble=0.8),
    "people": texture(20, 200, 2500, -31, "people talking", k=5, wobble=0.5),
    "fountain": texture(16, 300, 9000, -25, "fountains", 80, k=6),
    "pool": texture(14, 300, 5000, -28, "the pools", k=7, wobble=0.6),
    "air": texture(10, 60, 900, -30, "air handlers on roofs", 48, 22050, k=8, wobble=0),
    "plant": texture(10, 40, 600, -28, "the central plant", 48, 22050, k=9, wobble=0),
    "step_concrete": takes(lambda: hits(8, 0.32, 200, 5000, 0.04, 1), -29, "steps on concrete"),
    "step_asphalt": takes(lambda: hits(8, 0.32, 150, 3500, 0.05, 2), -30, "steps on asphalt"),
    "step_paving": takes(lambda: hits(8, 0.32, 250, 6000, 0.035, 3), -29, "steps on brick"),
    "step_grass": takes(lambda: hits(8, 0.4, 500, 7000, 0.09, 4), -32, "steps on grass"),
    "step_dirt": takes(lambda: hits(8, 0.4, 300, 6000, 0.08, 5), -31, "steps on earth and mulch"),
    "tire_hard": texture(10, 200, 6000, -29, "tires on hard ground", k=10),
    "tire_soft": texture(8, 300, 8000, -29, "tires on grass and earth", k=11, wobble=0.4),
    "hub": texture(5, 1500, 8000, -34, "the freewheel", k=12),
    "chain": texture(6, 400, 5000, -34, "the chain", k=13),
    "car_roll": texture(8, 80, 5000, -22, "tires of a passing car", k=14, wobble=0),
    "car_idle": texture(7, 40, 700, -26, "an engine idling", 48, 32000, k=15, wobble=0),
    "bike": takes(lambda: hits(20, 0.4, 100, 6000, 0.07, 6, ["joint", "bump", "land", "crash", "scrape", "skid", "mount", "dismount", "bell", "bump"]), -26, "the bike: joints, bumps, bell", even=0.9),
}
