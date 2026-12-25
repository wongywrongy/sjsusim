"""The species of every tree, decided once, here.

The lidar tells a fan palm, a date palm and a redwood from the rest by shape, and the city's
street-tree inventory names the species of the trees it covers. That leaves about three trees in
five that only say "broadleaf". Until now the Trees track guessed a species for those when it drew
them (src/nature/trees/placement.ts, genericKinds). This is that rule, number for number, so the
guess is made in one place and trees.json names a species for every tree:

  1. Fan palms the shape test missed. A tree of unknown species with two fan palms of its own
     height (within 18 %) inside 22 m is a gap in a palm row. And a tree at least 15 m high with a
     crown radius of 2.5 m or less is a fan palm, unless more than one other crown touches it.
  2. The rest by height and crown width, with the mix the Trees track measured on 1,418 street
     trees (src/nature/trees/HANDOVER.md, part C), different on campus and on the streets.
     Neighbours of a similar size tend to be one species: the choice is seeded per 45 m patch,
     and one tree in four goes its own way.
  3. Trees told apart by eye on photographs: data/fixes/trees.json, part "species". An entry names
     the species of the tree of unknown species nearest to its place, within 2.5 m.

The hashes are those of src/nature/util/hash.ts, so the result is the one the Trees track drew
before. Standard library only.
"""
import math

M = 0xFFFFFFFF

#: species key -> model of the Trees track (KNOWN in placement.ts). A key that is listed here names a species.
KNOWN = {
    "plane": "plane", "sweetgum": "plane", "maple": "plane", "sycamore": "plane",
    "elm": "elm", "ash": "elm", "birch": "elm", "ginkgo": "elm", "eucalyptus": "elm", "pear": "mulberry",
    "mulberry": "mulberry", "oak": "oak", "olive": "oak", "camphor": "oak", "magnolia": "magnolia",
    "crape_myrtle": "crape", "pistache": "pistache", "jacaranda": "pistache",
    "redwood": "redwood", "cypress": "cypress", "conifer": "cedar", "cedar": "cedar", "pine": "cedar",
    "palm_date": "date_palm", "palm_clump": "clump_palm", "palm_windmill": "clump_palm",
}
#: model -> the species key written for a tree the rule decides
KEY_OF = {
    "plane": "plane", "elm": "elm", "mulberry": "mulberry", "oak": "oak", "magnolia": "magnolia", "crape": "crape_myrtle",
    "pistache": "pistache", "redwood": "redwood", "cedar": "cedar", "cypress": "cypress",
    "fan_palm": "palm_fan", "date_palm": "palm_date", "clump_palm": "palm_clump",
}
#: every key the rule can write
RULE_KEYS = sorted(set(KEY_OF.values()))

KNOWN_REACH = 2.5       # m: a "species" entry of data/fixes/trees.json names the nearest undecided tree within this


def mix32(n):
    x = n & M
    x ^= x >> 16
    x = (x * 0x7feb352d) & M
    x ^= x >> 15
    x = (x * 0x846ca68b) & M
    x ^= x >> 16
    return x


def hash2i(a, b, seed=0):
    return mix32(mix32((a & M) ^ ((seed * 0x9e3779b1) & M)) ^ ((b * 0x85ebca6b) & M))


def js_round(v):
    """Math.round of JavaScript: half goes up."""
    return math.floor(v + 0.5)


def seed_at(x, z, salt=0):
    return hash2i(js_round(x * 20), js_round(z * 20), salt)


def unit(h):
    return (h & M) / 4294967296


def pick(weights, u):
    total = 0
    for _, w in weights:
        total += w
    t = u * total
    for k, w in weights:
        t -= w
        if t < 0:
            return k
    return weights[-1][0]


def inside_ring(ring, x, z):
    """Even-odd test, as insideRing in placement.ts."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        ax, az = ring[i]
        bx, bz = ring[j]
        if (az > z) != (bz > z) and x < ((bx - ax) * (z - az)) / (bz - az) + ax:
            inside = not inside
        j = i
    return inside


def is_generic(species):
    """True when the key does not name a species ("broadleaf_medium", nothing at all)."""
    return not (species and (species in KNOWN or species == "palm_fan"))


def decide(records, campus_ring=None, known=()):
    """-> (species key for every record, report).

    records: dicts with x, z, height, crownRadius and maybe species, in the order of trees.json.
    campus_ring: outer ring of the campus area, or None. known: [{"at": [x, z], "species": key}].
    A record that names a species keeps it.
    """
    n = len(records)
    CELL = 24
    cells = {}
    for i, r in enumerate(records):
        cells.setdefault((math.floor(r["x"] / CELL), math.floor(r["z"] / CELL)), []).append(i)

    def near(i, reach):
        r = records[i]
        cx, cz = math.floor(r["x"] / CELL), math.floor(r["z"] / CELL)
        for a in (cx - 1, cx, cx + 1):
            for b in (cz - 1, cz, cz + 1):
                for j in cells.get((a, b), ()):
                    if j != i:
                        o = records[j]
                        d = math.hypot(o["x"] - r["x"], o["z"] - r["z"])
                        if d <= reach:
                            yield j, o, d

    palm = [r.get("species") == "palm_fan" for r in records]
    generic = [is_generic(r.get("species")) for r in records]
    in_row = 0
    for _ in range(3):
        found = []
        for i, r in enumerate(records):
            if palm[i] or not generic[i] or r["crownRadius"] > 3.6 or r["height"] < 7:
                continue
            same = sum(1 for j, o, _d in near(i, 22) if palm[j] and abs(o["height"] / r["height"] - 1) < 0.18)
            if same >= 2:
                found.append(i)
        for i in found:
            palm[i] = True
        in_row += len(found)
        if not found:
            break
    on_campus = (lambda x, z: inside_ring(campus_ring, x, z)) if campus_ring else (lambda x, z: False)
    guess = [None] * n
    tall_thin = 0
    for i, r in enumerate(records):
        if not generic[i]:
            continue
        h, c = r["height"], r["crownRadius"]
        if not palm[i] and h >= 15 and c <= 2.5:
            touching = sum(1 for _j, o, d in near(i, 14) if d < 1.15 * (o["crownRadius"] + c) and o["height"] > 0.5 * h)
            if touching <= 1:
                palm[i] = True
                tall_thin += 1
        if palm[i]:
            guess[i] = "fan_palm"
            continue
        campus = on_campus(r["x"], r["z"])
        own = unit(seed_at(r["x"], r["z"], 11)) < 0.25
        size = 0 if h < 8 else 1 if h < 15 else 2
        u = (unit(seed_at(r["x"], r["z"], 12)) if own
             else unit(hash2i(math.floor(r["x"] / 45 + 0.31 * math.floor(r["z"] / 45)), math.floor(r["z"] / 45), 13 + size)))
        wide = c / h
        if h >= 18 and c <= 5.5 and campus:
            guess[i] = pick([("redwood", 0.7), ("plane", 0.2), ("elm", 0.1)], u)
        elif h >= 15:
            guess[i] = pick([("plane", 0.4), ("elm", 0.3), ("oak", 0.2), ("cedar", 0.1)] if campus
                            else [("plane", 0.66), ("elm", 0.28), ("redwood", 0.06)], u)
        elif h >= 8 and wide >= 0.5:
            guess[i] = pick([("oak", 0.45), ("mulberry", 0.35), ("pistache", 0.2)] if campus
                            else [("plane", 0.35), ("oak", 0.2), ("pistache", 0.25), ("mulberry", 0.2)], u)
        elif h >= 8:
            guess[i] = pick([("elm", 0.3), ("plane", 0.25), ("mulberry", 0.15), ("magnolia", 0.15), ("pistache", 0.15)] if campus
                            else [("plane", 0.55), ("elm", 0.25), ("magnolia", 0.1), ("pistache", 0.1)], u)
        else:
            guess[i] = pick([("crape", 0.25), ("elm", 0.25), ("mulberry", 0.2), ("pistache", 0.15), ("magnolia", 0.15)] if campus
                            else [("crape", 0.4), ("elm", 0.2), ("plane", 0.15), ("pistache", 0.15), ("magnolia", 0.1)], u)
    # trees told apart by eye: the nearest undecided tree within reach takes the species
    by_eye, missed = 0, []
    named = {}
    for k in known:
        kx, kz = k["at"]
        at, least = -1, KNOWN_REACH
        for i, r in enumerate(records):
            if generic[i]:
                d = math.hypot(r["x"] - kx, r["z"] - kz)
                if d < least:
                    least, at = d, i
        if at >= 0:
            named[at] = k["species"]
        else:
            missed.append("(%s, %s) %s" % (kx, kz, k["species"]))
    by_eye = len(named)
    out = []
    for i, r in enumerate(records):
        if not generic[i]:
            out.append(r.get("species"))
        elif i in named:
            out.append(named[i])
        else:
            out.append(KEY_OF[guess[i] or "elm"])
    rep = {"decided": sum(generic), "named": n - sum(generic), "palmsInRows": in_row, "tallThinPalms": tall_thin,
           "byEye": by_eye, "byEyeNoTree": missed}
    return out, rep
