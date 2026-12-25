"""What a street looks like from curb to curb, read from its tags.

A section lists its strips from left to right, as seen along the direction the map drew the way in: parked cars, bike
lanes, car lanes. Lane, parking and bike lane widths are the ones pipeline/rules.py uses for paths.json, so the strips
add up to the width the ground is painted with. Tags the map lacks get the usual San José default and are named in
`guessed`.
"""
import re

from osm import STREETS

LANE = {"primary": 3.5, "secondary": 3.3, "tertiary": 3.3, "residential": 3.2, "unclassified": 3.2, "living_street": 3.0}
LINK_LANE = 3.6
DEFAULT_LANES = {"primary": 4, "secondary": 3, "tertiary": 2, "residential": 2, "unclassified": 2, "living_street": 2}
PARK = 2.4
BIKE = 1.8
SERVICE = {"parking_aisle": 6.0, "driveway": 3.5, "alley": 4.5}
SERVICE_OTHER = 5.0
PARK_YES = ("lane", "street_side", "parallel", "diagonal", "perpendicular", "yes", "on_kerb", "half_on_kerb")
BIKE_YES = ("lane", "exclusive", "buffered_lane")
MPH = 0.44704
#: speeds where the map gives none, mph: California's prima facie limit in town, 15 in alleys, walking pace in lots
SPEED = {"street": 25, "alley": 15, "driveway": 10, "parking_aisle": 10, "service": 15}


def num(text):
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*$", str(text)) if text is not None else None
    return float(m.group(1)) if m else None


def speed(tags):
    """(meters per second, is it a default)."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(mph)?\s*$", tags.get("maxspeed", ""))
    if m:
        return float(m.group(1)) * (MPH if m.group(2) else 1 / 3.6), False
    if tags.get("highway") == "service":
        return SPEED.get(tags.get("service"), SPEED["service"]) * MPH, True
    return SPEED["street"] * MPH, True


class Strip:
    __slots__ = ("use", "dir", "width")

    def __init__(self, use, direction, width):
        self.use, self.dir, self.width = use, direction, width

    def key(self):
        return (self.use, self.dir, round(self.width, 3))


class Section:
    """strips left to right; shift moves the whole section to the right of the drawn line."""

    def __init__(self, strips, shift=0.0, forward=None, backward=None, guessed=(), park_guessed=False, shared=False):
        self.strips, self.shift = strips, shift
        self.forward = forward or []      # what each lane is marked for, from the driver's left
        self.backward = backward or []
        self.guessed = tuple(guessed)
        self.park_guessed = park_guessed
        self.shared = shared              # both directions use the same strip: too narrow for two cars

    def total(self):
        t = sum(s.width for s in self.strips)
        return t / 2 if self.shared else t

    def key(self):
        return tuple(s.key() for s in self.strips) + (round(self.shift, 3), self.shared, self.guessed, self.park_guessed)

    def reversed(self):
        flipped = [Strip(s.use, -s.dir, s.width) for s in reversed(self.strips)]
        return Section(flipped, -self.shift, self.backward, self.forward, self.guessed, self.park_guessed, self.shared)

    def placed(self):
        """[(strip, distance of its middle to the right of the drawn line)]"""
        if self.shared:
            return [(s, self.shift) for s in self.strips]
        out, x = [], self.shift - self.total() / 2
        for s in self.strips:
            out.append((s, x + s.width / 2))
            x += s.width
        return out

    def lanes(self, direction, use="car"):
        """Offsets of the lanes of one direction, from the driver's left to right: [(strip, offset)]."""
        got = [(s, o) for s, o in self.placed() if s.use == use and s.dir == direction]
        return got if direction > 0 else got[::-1]


def _turns(text, n):
    """turn:lanes value -> a set of movements per lane, or None where the lane is unmarked."""
    if text is None or n == 0:
        return [None] * n
    out = []
    for part in text.split("|"):
        moves = set()
        for t in part.split(";"):
            if t == "through" or t.startswith("merge"):
                moves.add("straight")
            elif t == "reverse":
                moves.add("uturn")
            elif t.endswith("left"):
                moves.add("left")
            elif t.endswith("right"):
                moves.add("right")
        out.append(frozenset(moves) or None)
    return out if len(out) == n else [None] * n


def _sides(tags, kind):
    """(left has parking, right has parking, is that a default) with the same rules as pipeline/rules.py."""
    if not any(k.startswith("parking:") for k in tags):
        d = kind in ("secondary", "tertiary", "residential", "unclassified")
        return d, d, d
    both = tags.get("parking:both") or tags.get("parking:lane:both") or tags.get("parking:lane")
    if both in PARK_YES:
        return True, True, False
    side = lambda s: (tags.get("parking:" + s) or tags.get("parking:lane:" + s)) in PARK_YES  # noqa: E731
    return side("left"), side("right"), False


def _bikes(tags, oneway):
    lane = tags.get("cycleway") in BIKE_YES
    if tags.get("cycleway:both") in BIKE_YES or (lane and not oneway):
        return True, True
    return tags.get("cycleway:left") in BIKE_YES, tags.get("cycleway:right") in BIKE_YES or lane


def read(tags, override=None):
    """Section of a road way. `override` comes from overrides.json, reviewed by eye against the aerial evidence."""
    override = override or {}
    kind = tags["highway"]
    oneway = tags.get("oneway") in ("yes", "true", "1")
    guessed = ["width"]
    if kind == "service":
        w = SERVICE.get(tags.get("service"), SERVICE_OTHER)
        n = num(tags.get("lanes"))
        if n and n >= 2:
            w = max(w, n * 3.0)
        w = override.get("width", w)
        if oneway:
            return Section([Strip("car", 1, min(w, 5.0))], override.get("shift", 0.0), [None], [], guessed)
        if w < 4.4:
            return Section([Strip("car", 1, w), Strip("car", -1, w)], override.get("shift", 0.0), [None], [None], guessed, shared=True)
        return Section([Strip("car", -1, w / 2), Strip("car", 1, w / 2)], override.get("shift", 0.0), [None], [None], guessed)

    link = kind.endswith("_link")
    lane = override.get("lane", LINK_LANE if link else LANE[kind])
    n = num(tags.get("lanes"))
    if n is None or n < 1:
        guessed.append("lanes")
        n = 1 if link or (oneway and kind in ("tertiary", "residential", "unclassified")) else DEFAULT_LANES[kind]
    n = int(n)
    middle = 0
    if oneway:
        nf, nb = n, 0
    else:
        nf, nb = num(tags.get("lanes:forward")), num(tags.get("lanes:backward"))
        if nf is None and nb is None:
            nb = n // 2
            nf = n - nb
        elif nf is None:
            nf = n - nb
        elif nb is None:
            nb = n - nf
        nf, nb = int(nf), int(nb)
        middle = max(0, n - nf - nb)      # a centre lane both sides turn left from

    def marks(direction, count):
        text = tags.get("turn:lanes" + direction)
        cars = tags.get("vehicle:lanes" + direction)
        if cars is None:
            return _turns(text, count), None
        # the tag also lists the bike lane that runs between the car lanes
        ok = [c != "no" for c in cars.split("|")]
        if ok.count(True) != count:
            return _turns(text, count), None
        all_turns = _turns(text, len(ok))
        return [t for t, o in zip(all_turns, ok) if o], ok

    mf, order_f = marks("" if oneway else ":forward", nf)
    mb, order_b = marks(":backward", nb) if nb else ([], None)
    pl, pr, pg = (False, False, False) if link else _sides(tags, kind)
    if "parking" in override:
        pl, pr, pg = "left" in override["parking"], "right" in override["parking"], False
    bl, br = _bikes(tags, oneway)
    park, bike = override.get("park", PARK), override.get("bike", BIKE)

    def side(count, order, has_bike, direction):
        """Lanes of one direction from the driver's left, with a bike lane where the tags put it."""
        if order and has_bike:
            return [Strip("car" if o else "bike", direction, lane if o else bike) for o in order]
        got = [Strip("car", direction, lane) for _ in range(count)]
        return got + ([Strip("bike", direction, bike)] if has_bike else [])

    strips = []
    if pl:
        strips.append(Strip("park", 1 if oneway else -1, park))
    if oneway:
        if bl:
            strips.append(Strip("bike", 1, bike))
    else:
        strips += side(nb, order_b, bl, -1)[::-1]
        strips += [Strip("middle", 0, lane)] * middle
        if override.get("median"):
            strips.append(Strip("middle", 0, override["median"]))
    strips += side(nf, order_f, br, 1)
    if pr:
        strips.append(Strip("park", 1, park))
    return Section(strips, override.get("shift", 0.0), mf, mb, guessed, pg)


def is_street(kind):
    return kind in STREETS
