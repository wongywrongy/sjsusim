"""Who has to wait at a junction: signals, stop signs, driveways, crosswalks, and the phases of a signal.

The map says where signals and stop signs are; it has no timings, so every phase is a guess built the way a traffic
engineer would start: one phase per street, a turn phase where a two-way street has its own left turn lane, green long
enough to walk across, 3 s yellow at 25 mph and 1 s all red.
"""
import math

import geo
from osm import STREETS
from roads import WALK_SPEED, key_order

MIN_GREEN = {"primary": 28.0, "secondary": 22.0, "tertiary": 18.0}
LEFT_GREEN = 10.0
WALK = 7.0                       # seconds of steady "walk" before the countdown
SIGNAL_REACH, STOP_REACH = 40.0, 30.0


def yellow(speed):
    """ITE: 1 s to react, then braking at 3.05 m/s2. Never under the 3 s California requires at 25 mph."""
    return max(3.0, math.ceil((1.0 + speed / 6.1) * 10) / 10)


def signed_legs(R, j, what):
    """Legs that carry a sign or signal of this kind on their way in."""
    out = []
    for leg in j["legs"]:
        i, side = leg["end"]
        c = R.chains[i]
        L = geo.length(c.pts)
        for s, n in c.marks:
            t = R.m.ntags[n]
            if t.get("highway") != what:
                continue
            d = s if side == 0 else L - s
            way = t.get("direction") or t.get("traffic_signals:direction")
            if d > (SIGNAL_REACH if what == "traffic_signals" else STOP_REACH) or d > L - d + 1e-6 and way not in ("forward", "backward"):
                continue
            if way in ("forward", "backward") and ((way == "forward") == R.same_direction(c, n)) != (side == 1):
                continue
            out.append(leg)
            break
    return out


def inner_marks(R, j, what):
    """Tagged nodes that lie inside the junction: on its own nodes or on the short pieces between them."""
    m = R.m
    got = [n for n in j["nodes"] if not isinstance(n, str) and m.ntags.get(n, {}).get("highway") == what]
    for i, c in enumerate(R.chains):
        if R.internal(i) and R.where.get(c.a) == j["id"]:
            got += [n for _, n in c.marks if m.ntags[n].get("highway") == what]
    return got


def axes(j):
    """Groups the street legs into the streets that cross: [[leg, ...], ...], the bigger street first."""
    legs = sorted((x for x in j["legs"] if x["chain"].street), key=lambda x: (-STREETS[x["chain"].kind], x["bearing"] % 180, x["bearing"]))
    out = []
    for leg in legs:
        for g in out:
            d = abs(geo.angle_diff(2 * g[0]["bearing"], 2 * leg["bearing"])) / 2
            if d <= 35:
                g.append(leg)
                break
        else:
            out.append([leg])
    return out


def assign(R):
    ov = R.m.overrides["control"]
    for jid in sorted(R.junctions):
        j = R.junctions[jid]
        streets = [x for x in j["legs"] if x["chain"].street]
        ways = {x["chain"].main_way() for x in j["legs"]}
        cross_tags = [R.m.ntags.get(n, {}) for n in j["nodes"] if n in R.walk_lines and not isinstance(n, str)]
        sig = signed_legs(R, j, "traffic_signals")
        sig_nodes = inner_marks(R, j, "traffic_signals")
        guessed = []
        if jid in ov:
            j["control"] = ov[jid]["control"]
        elif sig or sig_nodes:
            j["control"] = "signal"
        elif not j["real"] and any(t.get("crossing") == "traffic_signals" or t.get("crossing:signals") == "yes" for t in cross_tags):
            j["control"] = "signal"
        else:
            j["control"] = None
        stops = []
        if j["control"] == "signal":
            # a driveway that opens into a signalised junction without a signal of its own waits for a gap
            signed = {id(x) for x in sig}
            for leg in j["legs"]:
                if not leg["chain"].street and id(leg) not in signed:
                    stops += leg["in"]
        elif j["control"] is None:
            stop_legs = signed_legs(R, j, "stop")
            give_legs = signed_legs(R, j, "give_way")
            at_node = inner_marks(R, j, "stop")
            all_way = any(R.m.ntags[n].get("stop") == "all" for n in at_node)
            for leg in stop_legs:
                for s, n in leg["chain"].marks:
                    all_way = all_way or R.m.ntags[n].get("stop") == "all"
            if all_way:
                stop_legs = [x for x in j["legs"] if x["in"]]
            if stop_legs:
                j["control"] = "stop"
                stops = [k for x in stop_legs for k in x["in"]]
                # whoever else has to give way here still does
                stops += [k for x in j["legs"] if not x["chain"].street and streets and x not in stop_legs for k in x["in"]]
            elif give_legs:
                j["control"] = "yield"
                stops = [k for x in give_legs for k in x["in"]]
            elif not j["real"]:
                if cross_tags or any(n in R.walk_lines for n in j["nodes"]):
                    j["control"] = "yield"
                    stops = [k for x in j["legs"] for k in x["in"]]
                    if not any(t.get("crossing") in ("marked", "uncontrolled", "zebra") or t.get("crossing:markings") not in (None, "no") for t in cross_tags):
                        guessed.append("control")
                else:
                    j["control"] = "none"
            else:
                guessed.append("control")
                minor = minor_legs(j, streets)
                if minor and any(x["chain"].street for x in minor):
                    j["control"] = "stop"
                elif minor:
                    j["control"] = "yield"
                else:
                    j["control"] = "none"
                stops = [k for x in minor for k in x["in"]]
        j["stops"] = sorted(set(stops))
        j["guessed"] = guessed
        if j["control"] == "signal":
            phases(R, j)


def minor_legs(j, streets):
    """No sign on the map: driveways wait for the street, a side street waits for the main one."""
    if streets and len(streets) < len(j["legs"]):
        side = [x for x in j["legs"] if not x["chain"].street]
        if len(streets) <= 2:
            return side
    else:
        side = []
    ax = axes(j)
    if len(ax) < 2:
        return side
    rank = [max(STREETS[x["chain"].kind] for x in a) for a in ax]
    top = max(rank)
    main = [a for a, q in zip(ax, rank) if q == top]
    if len(main) > 1:
        # equal streets: the one that ends here waits, otherwise everybody stops
        through = [a for a in main if len(a) > 1]
        if len(through) != 1:
            return list(j["legs"])
        main = through
    return side + [x for a in ax if a is not main[0] for x in a]


def road_bearing(R, n):
    """Direction of the road at a crossing node, 0..180."""
    for i, side in R.ends[n]:
        d = geo.heading(R.chains[i].out(side), 0.0, 4.0)
        return geo.bearing(*d) % 180
    return 0.0


def road_width(R, n):
    return max(R.chains[i].section.total() for i, _ in R.ends[n])


def phases(R, j):
    ax = axes(j)
    # a leg without a signal of its own gets no phase; a side road that has one joins the street it lines up with
    extra = [x for x in j["legs"] if not x["chain"].street and x["in"] and not set(x["in"]) <= set(j["stops"])]
    for leg in extra:
        for g in ax:
            if abs(geo.angle_diff(2 * g[0]["bearing"], 2 * leg["bearing"])) / 2 <= 40:
                g.append(leg)
                break
        else:
            ax.append([leg])
    plan = []          # (axis index, 'left' | 'through' | 'walk')
    for a, g in enumerate(ax):
        if not any(x["in"] for x in g):
            continue
        two_way = sum(1 for x in g if x["in"]) >= 2
        pocket = any(set(m or ()) == {"left"} for x in g for m in x.get("allowed", []))
        if two_way and pocket:
            plan.append((a, "left"))
        plan.append((a, "through"))
    crossings = [n for n in j["nodes"] if n in R.walk_lines]
    j["walk_phase"] = {}
    through = [(i, a) for i, (a, k) in enumerate(plan) if k == "through"]
    need = [0.0] * len(plan)
    walk_only = None
    # crosswalks that run corner to corner through the middle: everybody walks at once while all cars wait
    scramble = any(R.real(n) and len({R.chains[i].name for i, _ in R.ends[n] if R.chains[i].street}) > 1 for n in crossings)
    for n in sorted(crossings, key=key_order):
        b = road_bearing(R, n)
        # people cross this road while the other street has green
        off = [(i, a) for i, a in through if abs(geo.angle_diff(2 * ax[a][0]["bearing"], 2 * b)) / 2 > 35]
        if off and not scramble:
            i = max(off, key=lambda q: abs(geo.angle_diff(2 * ax[q[1]][0]["bearing"], 2 * b)))[0]
        else:
            if walk_only is None:
                walk_only = len(plan)
                plan.append((None, "walk"))
                need.append(0.0)
            i = walk_only
        j["walk_phase"][n] = i
        need[i] = max(need[i], WALK + road_width(R, n) / WALK_SPEED)
    index = {p: i for i, p in enumerate(plan)}
    out = []
    for i, (a, kind) in enumerate(plan):
        legs = ax[a] if a is not None else []
        top = max([x["chain"].speed for x in legs if x["chain"].street] or [0.0])
        if kind == "left":
            green = LEFT_GREEN
        elif kind == "walk":
            green = need[i]
        else:
            green = max(max(MIN_GREEN.get(x["chain"].kind, 14.0) for x in legs), need[i])
        out.append({"green": float(math.ceil(green)), "yellow": 0.0 if kind == "walk" else yellow(top), "allRed": 1.0})
    j["phases"] = out
    j["guessed"] = j["guessed"] + ["phases"]
    axis_of = {x["end"]: a for a, g in enumerate(ax) for x in g}
    by_end = {x["end"]: x for x in j["legs"]}
    for t in R.turns.values():
        if t["junction"] != j["id"] or t["from"] in j["stops"]:
            continue
        a = axis_of.get(t["leg"])
        if a is None:
            continue
        leg = by_end[t["leg"]]
        only_left = False
        if t["from"] in leg["in"]:
            only_left = set(leg.get("allowed", [()] * 9)[leg["in"].index(t["from"])]) <= {"left", "uturn"}
        if t["kind"] in ("left", "uturn") and only_left and (a, "left") in index:
            t["phase"] = index[(a, "left")]
        elif (a, "through") in index:
            t["phase"] = index[(a, "through")]
