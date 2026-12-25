"""How every sound file is made: which part of which recording, and what is done to it.

`"fsd:235541"` and the like name a recording in sources.json. Times are seconds in the recording, read off its
spectrogram. Nothing here was chosen by ear; see the README.
"""
import functools
import json
import pathlib

import numpy as np
from build_sounds import Take
from dsp import SR, decode, denoise, envelope, fade, gain, highpass, integrated, limit, loudest, lowpass, peaking, steady, tame

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE.parents[2] / ".tmp" / "audio" / "raw"
SOURCES = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))

CREDIT_NOTES = [
    "Every recording is CC0 1.0 or public domain. None of them asks for a credit; they get one anyway.",
    "Freesound clips come from the FSD50K dataset (Fonseca et al., https://doi.org/10.5281/zenodo.4060432), which keeps",
    "the license of every clip; only its CC0 clips are used. Bird and cricket recordings come from iNaturalist, where each",
    "sound carries its own license. The interface and game sounds, the bike's bricks, brakes and wind are synthesized in",
    "`src/audio/synth.ts` and `src/audio/ride.ts`; no recording is involved.",
]


# ---------- tools ----------

@functools.lru_cache(maxsize=None)
def whole(ref):
    kind, _, rest = ref.partition(":")
    at = RAW / kind / "".join(c if c.isalnum() or c in "._-" else "_" for c in rest)
    return decode(at / SOURCES[ref]["file"])


def clip(ref, a=0.0, b=None):
    return whole(ref)[int(a * SR): None if b is None else int(b * SR)].copy()


def level(x, lufs=-23.0):
    return gain(x, lufs - integrated(x))


def join(*parts, over=0.6):
    """One after the other, at the same loudness, with equal-power crossfades."""
    n = int(over * SR)
    t = np.linspace(0, np.pi / 2, n)
    out = level(parts[0])
    for p in map(level, parts[1:]):
        out = np.concatenate([out[:-n], out[-n:] * np.cos(t) + p[:n] * np.sin(t), p[n:]])
    return out


def mix(*layers, seconds=None):
    """On top of each other: (samples, dB), all brought to the same loudness first."""
    n = min(len(x) for x, _ in layers) if seconds is None else int(seconds * SR)
    out = np.zeros(n)
    for x, db in layers:
        out += gain(level(x[:n]), db)
    return out


def pitched(x, rate):
    """Played faster or slower."""
    return np.interp(np.arange(0, len(x) - 1, rate), np.arange(len(x)), x)


def grains(x, seconds, seed, size=0.28):
    """A longer stretch out of a short steady one: windows of it at random places, four deep."""
    rng = np.random.default_rng(seed)
    n = int(size * SR)
    w = np.hanning(n)
    out = np.zeros(int(seconds * SR) + 2 * n)
    for at in range(0, len(out) - n, n // 4):
        a = rng.integers(0, len(x) - n)
        out[at: at + n] += x[a: a + n] * w
    return out[n: n + int(seconds * SR)]


def texture(use, target, make, edit, kbps=64, rate=None):
    """`make` returns the samples and the recordings in them."""
    return {"kind": "texture", "level": target, "kbps": kbps, "rate": rate, "use": use, "edit": {"*": edit}, "make": make}


def takes(use, target, make, edit, kbps=72, **more):
    return {"kind": "takes", "level": target, "kbps": kbps, "use": use, "edit": {"*": edit}, "make": make, **more}


# ---------- the city ----------

def city():
    x = clip("fsd:235541", 0.3, 28.8)
    x = peaking(lowpass(highpass(x, 55), 1100, 1), 90, -4, 0.8)
    return limit(tame(steady(x, 2.5, 0.7), 5), 12), ["fsd:235541"]


def avenue():
    near = join(clip("fsd:344573", 6.6, 22.2), clip("fsd:319184", 18.4, 28.8), over=1.0)
    x = mix((clip("fsd:184609", 0.3, 20.8), -3), (near, 0))
    return steady(lowpass(highpass(x, 60), 9000), 1.6, 0.8), ["fsd:184609", "fsd:344573", "fsd:319184"]


def passing(ref, a, b, label, low=50, fades=(1.1, 1.4)):
    x = fade(highpass(clip(ref, a, b), low), *fades)
    loud = envelope(x, 300)
    return Take(x, ref, label, float(np.argmax(loud) / SR))


def passby():
    return [
        passing("fsd:237336", 7.9, 14.1, "car", 95),
        passing("fsd:237337", 4.6, 11.4, "car"),
        passing("fsd:237339", 4.9, 11.5, "car"),
        passing("fsd:233465", 0.9, 7.2, "car"),
        passing("fsd:233467", 6.2, 12.6, "car"),
        passing("fsd:233471", 3.2, 10.0, "car"),
        passing("fsd:275164", 2.0, 8.6, "car"),
        passing("fsd:233469", 6.6, 13.6, "truck"),
        passing("fsd:353178", 16.0, 24.4, "bus", 60, (1.6, 2.0)),
        passing("fsd:3186", 2.4, 9.0, "motorcycle", 60),
    ]


def plane():
    out = []
    for ref, a, b in (("fsd:251962", 0.6, 21.5), ("fsd:251964", 2.2, 21.5)):
        # Flown over at a few hundred meters, not at the fence: slower to swell and without the hiss.
        x = lowpass(highpass(clip(ref, a, b), 55), 3800, 1)
        x = fade(steady(x, 2.0, 0.42, 12), 3.0, 5.0)
        out.append(Take(x, ref, None, float(np.argmax(envelope(x, 1200)) / SR)))
    return out


# ---------- nature ----------

def wind():
    a, b = clip("fsd:405139", 0.4, 14.6), clip("fsd:405139", 18.2, 26.9)
    x = join(a, b, over=1.2)
    # Leaves, not the microphone: everything a gust does to a capsule is below 300 Hz.
    x = peaking(highpass(x, 380, 3), 3300, -3, 0.7)
    return steady(limit(tame(x, 5), 11), 1.5, 0.6), ["fsd:405139"]


def bird(ref, label, a, b, low, high=11000, clean=-16):
    x = lowpass(highpass(clip(ref, max(0, a - 0.25), b + 0.25), low, 4), high)
    x = denoise(x, clean)
    lead = int(min(a, 0.25) * SR)
    return Take(fade(x[lead: lead + int((b - a) * SR)], 0.025, 0.12), ref, label)


def birds():
    P = "inat:"
    return [
        # Heard on campus itself.
        bird(P + "159294211", "robin", 9.15, 11.5, 1700, 6500, -20),
        bird(P + "159294211", "robin", 13.7, 15.25, 1700, 6500, -20),
        bird(P + "156151149", "robin", 4.35, 6.75, 1700, 7000),
        bird(P + "156151149", "robin", 17.85, 20.2, 1700, 7000),
        bird(P + "74305686", "junco", 1.9, 3.95, 2800, 9000),
        bird(P + "262539099", "junco", 7.95, 9.4, 2800, 9500),
        bird(P + "262539099", "junco", 16.1, 17.6, 2800, 9500),
        bird(P + "96408387", "phoebe", 2.75, 3.4, 2500, 9000),
        bird(P + "96408387", "phoebe", 6.45, 7.05, 2500, 9000),
        bird(P + "3760704", "phoebe", 1.8, 2.45, 2300, 7000),
        bird(P + "98548950", "crow", 0.6, 2.0, 450, 8000),
        bird(P + "98548950", "crow", 3.52, 5.1, 450, 8000),
        bird(P + "114706753", "towhee", 0.15, 2.35, 2800, 9500),
        bird(P + "94729734", "hummingbird", 1.7, 4.2, 3300, 12000),
        bird(P + "3885686", "dove", 0.7, 4.6, 330, 1050, -14),
        bird(P + "168206860", "dove", 1.2, 5.3, 380, 1000, -14),
        bird(P + "156152515", "finch", 0.02, 2.5, 1900, 9000),
        bird(P + "168207290", "finch", 7.3, 10.2, 1800, 8000),
        bird(P + "105272654", "wren", 1.25, 3.4, 1900, 10500),
        bird(P + "105555376", "wren", 6.35, 7.95, 1900, 9500),
        bird(P + "269766526", "goldfinch", 0.85, 1.45, 2200, 9500),
        bird(P + "269766526", "goldfinch", 6.5, 7.25, 2200, 9500),
        bird(P + "97252941", "chickadee", 2.45, 3.4, 3000, 11000),
        bird(P + "114862074", "mockingbird", 3.1, 7.95, 1600, 6000),
    ]


def crickets():
    far = highpass(clip("inat:139066933", 3.0, 21.0), 3200, 4)
    second = highpass(clip("inat:412718954", 0.2, 8.2), 4200, 4)
    second = join(second, pitched(second, 0.97), pitched(second, 1.02), over=0.5)
    third = highpass(clip("inat:354852715", 2.4, 21.4), 3400, 4)
    single = highpass(clip("inat:178798925", 2.0, 20.0), 3800, 4)
    x = mix((far, 0), (second, -3), (third, -4), (pitched(single, 0.955), -9), seconds=18)
    return steady(lowpass(x, 9500), 2.0, 0.6), ["inat:139066933", "inat:412718954", "inat:354852715", "inat:178798925"]


# ---------- people and machines ----------

def people():
    a = clip("fsd:360702", 0.15, 11.25)
    b = clip("fsd:399070", 0.9, 11.1)
    c = clip("fsd:274349", 0.1, 14.6)
    d = clip("fsd:201734", 0.1, 9.8)
    x = mix(
        (join(a, pitched(a, 0.93), over=1.5), 0),
        (join(pitched(b, 0.95), b, over=1.5), -4),
        (join(c, pitched(c, 1.05), over=1.5), -2),
        (join(pitched(d, 1.03), d, pitched(d, 0.94), over=1.5), -8),
        seconds=19,
    )
    # Outdoors and some way off: no boom, no sibilants that could make a word.
    return steady(lowpass(highpass(x, 190), 3600), 1.2, 0.6), ["fsd:360702", "fsd:399070", "fsd:274349", "fsd:201734"]


def fountain():
    splash = clip("fsd:276279", 1.2, 8.9)
    x = mix((clip("fsd:387955", 2.0, 18.4), 0), (highpass(join(splash, pitched(splash, 0.92), over=0.8), 350), -5), (highpass(clip("fsd:156969", 6.0, 22.0), 200), -5), seconds=15.2)
    return limit(tame(highpass(x, 110), 6), 13), ["fsd:387955", "fsd:276279", "fsd:156969"]


def pool():
    w = peaking(clip("fsd:399137", 0.2, 10.4), 331, -24, 14)
    x = join(w, pitched(w[: int(8 * SR)], 0.93), over=1.0)[: int(14 * SR)]
    x = level(limit(tame(steady(x, 1.0, 0.5), 6), 12))
    # Someone in the water now and then.
    for ref, a, b, at, db in (("fsd:391969", 0.3, 1.9, 2.6, -31), ("fsd:391969", 3.45, 4.45, 7.1, -33), ("fsd:391969", 5.6, 6.95, 11.2, -32)):
        s = fade(lowpass(highpass(clip(ref, a, b), 250), 7000), 0.05, 0.5)
        i = int(at * SR)
        x[i: i + len(s)] += gain(s, db - loudest(s) + 8)
    return x, ["fsd:399137", "fsd:391969"]


def air():
    # Fan whine: it stays, but every roof on campus would sing the same note.
    a, b = clip("fsd:132562", 0.8, 13.4), clip("fsd:18619", 6.5, 19.5)
    for hz, db in ((1031, -8), (2062, -14), (3090, -12), (4121, -10)):
        a = peaking(a, hz, db, 20)
    b = peaking(b, 1577, -20, 20)
    return lowpass(highpass(mix((a, 0), (b, -2), seconds=12), 70), 6000, 1), ["fsd:132562", "fsd:18619"]


def plant():
    return lowpass(highpass(peaking(clip("fsd:253628", 1.0, 13.0), 474, -9, 14), 45), 7000), ["fsd:253628"]


# ---------- steps ----------

def step(ref, about, label=None, low=70, high=14000, length=0.3, clean=0.0, tail=0.09):
    """The step nearest to a time: from just before it hits to `length` later."""
    x = whole(ref)
    a = int(max(0, about - 0.11) * SR)
    e = envelope(highpass(x[a: a + int(0.24 * SR)], 200), 3)
    top = int(np.argmax(e))
    start = top
    while start > 0 and e[start] > 0.12 * e[top]:
        start -= 1
    start += a - int(0.006 * SR)
    lead = int(0.2 * SR)
    y = lowpass(highpass(x[max(0, start - lead): start + int((length + 0.2) * SR)], low, 3), high)
    if clean:
        y = denoise(y, clean, quiet=0.25)
    y = y[min(lead, start):][: int(length * SR)]
    return Take(fade(y, 0.004, tail), ref, label)


def steps_concrete():
    # Heel, then the sole rolling off 60 ms later; the running takes end with the scuff of the push-off.
    walk = [step("fsd:52285", t, "walk", 60, 11000, 0.28, -14) for t in (0.69, 1.2, 1.69, 2.18, 2.68, 3.19)]
    walk += [step("fsd:166289", t, "walk", 60, 12000, 0.2, -10, 0.07) for t in (0.5, 1.0, 1.55, 2.08)]
    run = [step("fsd:257700", t, "run", 60, 12000, 0.27, -8, 0.05) for t in (0.97, 1.61, 2.26, 2.61, 3.22, 4.42, 5.06, 5.67)]
    return walk + run


def steps_asphalt():
    walk = [step("fsd:272380", t, "walk", 60, 9000, 0.26, -12) for t in (1.52, 2.08, 2.57, 3.06)]
    walk += [step("fsd:273113", t, "walk", 60, 8000, 0.24, -12) for t in (2.91, 3.6, 3.98, 4.74, 7.07)]
    return walk + [step("fsd:257697", t, "run", 60, 10000, 0.26, -8, 0.05) for t in (0.3, 0.67, 1.05, 1.42, 2.13, 5.28)]


def steps_paving():
    times = (0.63, 1.34, 1.73, 2.18, 2.99, 3.39, 3.78, 5.02, 5.42, 6.28, 7.12, 7.92)
    return [step("fsd:273115", t, None, 75, 13000, 0.25, -12) for t in times]


def steps_grass():
    return [step("fsd:426315", t, None, 130, 10000, 0.3, -12, 0.14) for t in (1.35, 1.65, 2.35, 3.2, 4.1, 4.95, 5.7, 6.55, 7.4, 8.2)]


def steps_dirt():
    a = [step("fsd:353799", t, None, 70, 12000, 0.42, 0, 0.16) for t in (0.33, 1.3, 2.28, 3.2, 4.2, 5.15)]
    return a + [step("fsd:429802", t, None, 150, 11000, 0.36, -12, 0.16) for t in (1.33, 2.03, 4.13, 5.5)]


# ---------- the bike ----------

def tire_hard():
    # The moment a tire on cement passes the microphone is short; a longer stretch is put together from pieces of it.
    # Its pieces come back many times, so no single one may stand out.
    x = limit(highpass(clip("fsd:262603", 2.75, 4.05), 260, 3), 9)
    return limit(steady(grains(x, 11, 5), 0.8, 0.6), 11), ["fsd:262603"]


def tire_soft():
    x = limit(tame(highpass(clip("fsd:218301", 4.0, 14.5), 160, 3), 6), 13)
    return steady(x, 0.8, 0.7), ["fsd:218301"]


def hub():
    # Most of it is above 10 kHz, which would leave the range of hearing as soon as the wheel turns faster.
    return lowpass(highpass(clip("fsd:267906", 1.0, 9.0), 2600, 3), 7500, 4), ["fsd:267906"]


def chain():
    x = limit(tame(highpass(clip("fsd:274480", 8.4, 16.0), 700, 3), 3), 12)
    return steady(x, 0.7, 0.7), ["fsd:274480"]


def part(ref, a, b, label, low=60, high=14000, start=0.004, end=0.08):
    return Take(fade(lowpass(highpass(clip(ref, a, b), low), high), start, end), ref, label)


def bike():
    clang = clip("fsd:78979", 0.36, 0.95)
    fall = np.zeros(int(1.15 * SR))
    for ref, a, b, at, db in (("fsd:267919", 0.04, 0.9, 0.0, 0), ("fsd:78979", 0.38, 0.9, 0.16, -5), ("fsd:267920", 0.02, 0.62, 0.34, -5), ("fsd:78978", 0.8, 1.3, 0.55, -9)):
        s = fade(highpass(clip(ref, a, b), 70), 0.002, 0.15)
        i = int(at * SR)
        s = gain(s, db - loudest(s) - 20)[: len(fall) - i]
        fall[i: i + len(s)] += s
    rub = lowpass(highpass(clip("fsd:267903", 1.35, 2.1), 900, 3), 7000)
    ring = highpass(np.pad(clang, (0, max(0, len(rub) - len(clang))))[: len(rub)], 1200)
    drag = level(rub, -20) + level(ring, -28)
    half = len(drag) // 2
    quiet = lambda t, db: Take(gain(t.x, db), t.source, t.label)
    return [
        *(quiet(part("fsd:267921", t, t + 0.16, "joint", 140, 6000, 0.002, 0.1), -9) for t in (0.17, 2.12, 4.37)),
        *(part("fsd:267918", t, t + 0.4, "bump", 70, 9000, 0.002, 0.2) for t in (0.06, 3.7, 7.77)),
        part("fsd:267919", 0.04, 0.72, "land", 55, 13000, 0.002, 0.2),
        part("fsd:267920", 0.02, 0.72, "land", 55, 13000, 0.002, 0.2),
        Take(fade(fall, 0.002, 0.25), "fsd:267919", "crash"),
        Take(fade(drag[:half], 0.03, 0.12), "fsd:267903", "scrape"),
        Take(fade(drag[half:], 0.03, 0.12), "fsd:267903", "scrape"),
        part("fsd:267904", 0.1, 0.95, "skid", 180, 9000, 0.03, 0.25),
        part("fsd:267904", 6.75, 7.65, "skid", 180, 9000, 0.03, 0.25),
        part("fsd:78979", 2.32, 2.85, "mount", 200, 13000, 0.01, 0.15),
        part("fsd:78979", 0.36, 0.9, "dismount", 200, 13000, 0.004, 0.2),
        part("fsd:78978", 0.72, 1.45, "dismount", 200, 13000, 0.01, 0.2),
        part("fsd:78970", 0.0, 1.05, "bell", 900, 14000, 0.002, 0.4),
        part("fsd:78969", 0.38, 1.5, "bell", 900, 14000, 0.002, 0.4),
    ]


# ---------- cars other systems drive ----------

def car_roll():
    x = clip("fsd:184609", 1.0, 11.5)
    return steady(lowpass(highpass(x, 90), 7000), 1.0, 0.9), ["fsd:184609"]


def car_idle():
    return lowpass(highpass(clip("fsd:386793", 0.2, 8.5), 38), 3500), ["fsd:386793"]


STEP_EDIT = "Single steps cut out, filtered, background noise turned down, levelled"
SOUNDS = {
    "city": texture("the city, far off", -30, city, "Filtered down to a distant roar, levelled", 48, 22050),
    "avenue": texture("steady traffic on the streets around campus", -26, avenue, "Layered, filtered, levelled", 64, 32000),
    "passby": takes("single vehicles", -22, passby, "One pass cut out, faded, rumble removed", 72, even=0.6),
    "plane": takes("a jet landing at San José airport", -31, plane, "One pass, softened to sound a few hundred meters away", 48, rate=32000),
    "wind": texture("wind in the trees", -30, wind, "Rumble and clicks removed, two parts joined, levelled"),
    "birds": takes("birds of the campus", -27, birds, "One call or phrase cut out, filtered, background noise turned down", 64, even=0.85, crest=17),
    "crickets": texture("crickets", -35, crickets, "Filtered, layered with the others", 56),
    "people": texture("people talking", -31, people, "Layered with the others at different offsets and speeds, so that no word can be made out; filtered", 56, 32000),
    "fountain": texture("fountains", -25, fountain, "Layered, filtered, levelled", 80),
    "pool": texture("the pools", -28, pool, "Pump tone removed, filtered, levelled"),
    "air": texture("air handlers on roofs", -30, air, "Fan tones turned down, layered, filtered", 48, 32000),
    "plant": texture("the central plant", -28, plant, "Filtered", 48, 32000),
    "step_concrete": takes("steps on concrete", -31, steps_concrete, STEP_EDIT, crest=19, group="source"),
    "step_asphalt": takes("steps on asphalt", -31.5, steps_asphalt, STEP_EDIT, crest=19, group="source"),
    "step_paving": takes("steps on brick", -31, steps_paving, STEP_EDIT, crest=19),
    "step_grass": takes("steps on grass", -33, steps_grass, STEP_EDIT, crest=18),
    "step_dirt": takes("steps on earth and mulch", -32.5, steps_dirt, STEP_EDIT, crest=18, group="source"),
    "tire_hard": texture("tires on hard ground", -29, tire_hard, "The second the wheel passes, taken apart into short grains and put together to a longer stretch"),
    "tire_soft": texture("tires on grass and earth", -29, tire_soft, "Filtered, clicks tamed, levelled"),
    "hub": texture("the freewheel", -34, hub, "Everything below and above the ticking filtered out"),
    "chain": texture("the chain", -34, chain, "Filtered, knocks tamed, levelled"),
    "car_roll": texture("tires of a car another system drives", -22, car_roll, "Filtered, levelled"),
    "car_idle": texture("its engine", -26, car_idle, "Filtered", 48, 32000),
    "bike": takes("the bike: joints, bumps, landings, falls, brakes, kickstand, bell", -26, bike, "Cut out, filtered, faded; the fall and the scrape are layered from several of these", 80, even=0.8, crest=19, group="label"),
}
