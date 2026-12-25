"""Checks the merge paths of build.py with made-up input: building specs, props, overrides.

    python pipeline/selftest.py          # exit code 1 on any failed check; about 10 s

The real inputs (data/building-specs/, data/overrides/) belong to other tracks and may hold only
good files, so the "skip and report" branches would otherwise never run. Here build.py is pointed
at fixtures in .tmp/geodata/selftest/ and writes there too; nothing in data/ or public/ changes.
Each case is then run through validate.py, including cases that must FAIL validation.
Pure standard library.
"""
import json
from array import array
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "shared"))

import build  # noqa: E402
import validate  # noqa: E402

WORK = ROOT / ".tmp" / "geodata" / "selftest"

GOOD_SPEC = {
    "style": "academic_historic", "wallColor": "#e8dcc0", "trimColor": "#ffffff", "roofColor": "#a0522d",
    "storeys": 3, "storeyHeight": 4.2, "groundFloorHeight": 4.8,
    "windows": {"type": "punched", "bay": 3.6, "width": 1.2, "height": 2.1, "sill": 0.9, "frameColor": "#333333", "glassTint": "#223344"},
    "sides": [{"bearingDeg": 250, "windows": {"type": "none"}, "blank": True, "note": "service side"},
              {"bearingDeg": 70}],
    "entrances": [{"bearingDeg": 70, "along": 0.5, "width": 3.0, "kind": "arcade"}],
    "features": ["tower", "ivy"], "confidence": "photo", "sources": ["docs/modeling/tower-hall.md"],
}


class Checks:
    def __init__(self):
        self.failed = 0
        self.passed = 0

    def ok(self, cond, what):
        if cond:
            self.passed += 1
        else:
            self.failed += 1
            print("  FAILED: %s" % what)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def run_case(name, specs=None, raw_files=None, props="missing", overrides=None, landmarks=None, no_file=(), area_fixes=(), tree_fixes=None):
    """Build with the given fixtures -> (stats, manifest by id, points ids, props list, validator report).

    `landmarks`: {"<folder>": structure.json content (object, list or bytes)}. Every model path in the
    result gets an empty stand-in file under <case>/assets, except the ones in `no_file`.
    `area_fixes`: the correction files for areas, applied in order. `tree_fixes`: the content of the trees file.
    """
    case = WORK / name
    if case.exists():
        shutil.rmtree(case)
    spec_dir = case / "building-specs"
    if specs is not None or raw_files is not None:
        spec_dir.mkdir(parents=True)
        for bid, spec in (specs or {}).items():
            write_json(spec_dir / ("%s.json" % bid), spec)
        for fname, data in (raw_files or {}).items():
            (spec_dir / fname).write_bytes(data)
    props_path = case / "props.json"
    if props != "missing":
        if isinstance(props, bytes):
            props_path.parent.mkdir(parents=True, exist_ok=True)
            props_path.write_bytes(props)
        else:
            write_json(props_path, props)
    over_path = case / "buildings.json"
    if overrides is not None:
        write_json(over_path, overrides)
    marks = case / "landmarks"
    for folder, data in (landmarks or {}).items():
        if isinstance(data, bytes):
            (marks / folder).mkdir(parents=True, exist_ok=True)
            (marks / folder / "structure.json").write_bytes(data)
        else:
            write_json(marks / folder / "structure.json", data)
    build.SPECS_DIR, build.PROPS_SRC, build.OVERRIDES, build.LANDMARKS_DIR = spec_dir, props_path, over_path, marks
    fix_files = []
    for i, data in enumerate(area_fixes):
        fix_files.append(case / ("area-fixes-%d.json" % i))
        write_json(fix_files[-1], data)
    build.AREA_FIXES = tuple(fix_files)
    build.TREE_FIXES = case / "tree-fixes.json"
    if tree_fixes is not None:
        write_json(build.TREE_FIXES, tree_fixes)
    validate.OVERRIDES, validate.LANDMARKS_DIR = over_path, marks
    out = case / "public"
    stats = build.build(out_dir=out, quiet=True, reports_dir=case / "reports")
    man = {e["id"]: e for e in json.loads((out / "manifest.json").read_text(encoding="utf-8"))["buildings"]}
    props_out = json.loads((out / "props.json").read_text(encoding="utf-8"))
    for holder in [e.get("model") for e in man.values()] + props_out:
        for k in ("path", "lod1Path"):
            rel = holder.get(k) if isinstance(holder, dict) else None
            if isinstance(rel, str) and rel and rel not in no_file:
                (case / "assets" / rel).parent.mkdir(parents=True, exist_ok=True)
                (case / "assets" / rel).write_bytes(b"")
    validate.PUBLIC, validate.ASSETS = out, case / "assets"
    rep, _ = validate.validate()
    points = {p["id"] for p in json.loads((out / "points.json").read_text(encoding="utf-8"))}
    return stats, man, points, props_out, rep, case


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    saved = (build.SPECS_DIR, build.PROPS_SRC, build.OVERRIDES, validate.PUBLIC, validate.OVERRIDES)
    saved_more = (build.LANDMARKS_DIR, validate.LANDMARKS_DIR, validate.ASSETS, build.AREA_FIXES)
    # the steps of other tracks (city layers, city photos) read their own data folders: every case runs without them
    saved_tracks = (build.CITY_LAYERS, build.PHOTO_FIXES, validate.OTHER_TRACKS)
    build.CITY_LAYERS = build.PHOTO_FIXES = validate.OTHER_TRACKS = False
    saved_roadway, build.roadway.FILE = build.roadway.FILE, None       # the cases bring no streets of their own
    saved_trees = (build.TREE_FIXES, build.TREE_RULE)
    build.TREE_FIXES = WORK / "no-tree-fixes.json"
    c = Checks()
    try:
        # ---- 1. nothing to merge: no spec folder, no props file, no overrides ----
        stats, man, points, props_out, rep, case = run_case("empty")
        c.ok(not rep.errors, "empty case validates (%s)" % rep.errors[:3])
        base, base_stats, base_case = man, stats, case
        c.ok(props_out == [], "no props file -> props.json is []")
        c.ok("victory_salute" in points, "no props -> the statue stays a point")
        c.ok(not any("facade" in e for e in man.values()), "no spec folder -> no facade anywhere")
        c.ok(len(man) == 858, "858 buildings")

        # ---- 2. building specs: good ones merged, the rest skipped and reported ----
        unknown_keys = dict(GOOD_SPEC, notes="free text", id="w25774831")
        unknown_keys["windows"] = dict(GOOD_SPEC["windows"], mullions=3)
        unknown_keys["sides"] = [{"bearingDeg": 10, "colour": "red"}]
        unknown_keys["entrances"] = [{"bearingDeg": 70, "along": 0.5, "width": 3.0, "kind": "double", "steps": 4}]
        specs = {
            "w25774628": GOOD_SPEC,
            "w25774723": {k: v for k, v in GOOD_SPEC.items() if k != "confidence"},      # required field missing
            "w25774763": dict(GOOD_SPEC, windows={"type": "french"}),                    # bad enum
            "w25774831": unknown_keys,                                                   # keys the type lacks
            "w99999999": GOOD_SPEC,                                                      # no such building
            "r22496": dict(GOOD_SPEC, storeys="five"),                                   # wrong type
            "w25774674": dict(GOOD_SPEC, entrances=[{"bearingDeg": 1, "along": 0.5, "kind": "double"}]),  # entrance without width
            "w25774647": [GOOD_SPEC],                                                    # not an object
            "w25774768": {"confidence": "guess"},                                        # the smallest valid spec
        }
        raw = {
            "w25774796.json": b'{"style": "academic", "confidence": ',                   # broken JSON
            "w411542659.json": b"\xef\xbb\xbf" + json.dumps(GOOD_SPEC).encode("utf-8"),  # UTF-8 with a byte order mark
            "w25774784.json": json.dumps(dict(GOOD_SPEC, storeyHeight=float("nan"))).encode("utf-8"),   # NaN
        }
        stats, man, points, props_out, rep, case = run_case("specs", specs=specs, raw_files=raw)
        c.ok(not rep.errors, "specs case validates (%s)" % rep.errors[:3])
        merged = sorted(i for i, e in man.items() if "facade" in e)
        c.ok(merged == ["w25774628", "w25774768", "w25774831", "w411542659"], "merged exactly the valid specs, got %s" % merged)
        c.ok(man["w25774628"]["facade"] == GOOD_SPEC, "a valid spec is merged unchanged")
        f = man["w25774831"]["facade"]
        c.ok("notes" not in f and "id" not in f and "mullions" not in f["windows"] and "colour" not in f["sides"][0]
             and "steps" not in f["entrances"][0], "unknown keys are dropped at every level")
        c.ok(f["style"] == GOOD_SPEC["style"] and f["windows"]["type"] == "punched", "the rest of that spec survives")
        c.ok("building-spec" in man["w25774628"]["sources"], "sources says a spec was merged")
        skipped = {m.split(" skipped")[0].split("/")[-1] for m in stats["messages"] if " skipped: " in m}
        want = {"w25774723.json", "w25774763.json", "w99999999.json", "r22496.json", "w25774674.json", "w25774647.json",
                "w25774796.json", "w25774784.json"}
        c.ok(skipped == want, "skipped and reported exactly the bad files, got %s" % sorted(skipped ^ want))
        c.ok(any("w25774831.json" in m and "notes" in m and "windows.mullions" in m for m in stats["messages"]),
             "dropped keys are reported by name")
        text = (case / "reports" / "building-specs.md").read_text(encoding="utf-8")
        c.ok("w25774796.json" in text and "confidence" in text and "merged as `facade`: 4" in text, "the specs report lists them")

        # ---- 3. props: copied sorted by id, bad entries left out, the statue point moves to its prop ----
        props = [
            {"id": "zeta_fountain", "name": "Fountain", "path": "models/props/fountain.glb", "x": 10.5, "z": -3.25},
            {"id": "victory_salute", "name": "Victory Salute", "path": "models/landmarks/statue.glb", "lod1Path": "models/landmarks/statue_lod1.glb",
             "lod1Distance": 60, "x": 61.7, "z": -27.4, "y": -0.4, "rotationYDeg": 284,
             "collision": [[60, -29], [63, -29], [63, -26], [60, -26]]},
            {"id": "arch", "name": "Arch", "path": "models/props/arch.glb", "x": 0, "z": 40},
            {"id": "arch", "name": "Arch again", "path": "models/props/arch2.glb", "x": 1, "z": 41},          # duplicate id
            {"id": "no_position", "name": "Broken", "path": "models/props/x.glb", "x": "12"},                 # x is text, z missing
            {"id": "future", "name": "Later field", "path": "models/props/y.glb", "x": 5, "z": 5, "castShadow": False},
            "not an object",
        ]
        stats, man, points, props_out, rep, case = run_case("props", props=props)
        c.ok(not rep.errors, "props case validates (%s)" % rep.errors[:3])
        c.ok([p["id"] for p in props_out] == ["arch", "future", "victory_salute", "zeta_fountain"],
             "props sorted by id, bad ones left out, got %s" % [p.get("id") for p in props_out])
        c.ok(props_out[0]["name"] == "Arch", "the first of two props with one id wins")
        c.ok(props_out[2] == props[1], "a prop is copied unchanged")
        c.ok(props_out[1].get("castShadow") is False, "keys the type lacks are copied, not dropped")
        c.ok(any("castShadow" in w for w in rep.warnings), "... and the validator warns about them")
        statue = next(q for q in json.loads((case / "public" / "points.json").read_text(encoding="utf-8")) if q["id"] == "victory_salute")
        c.ok((statue["x"], statue["z"], statue["name"], statue["tags"].get("prop")) == (61.7, -27.4, "Victory Salute", "victory_salute"),
             "a prop with the id victory_salute: the point stays at the prop's place, under its name, and names it")
        c.ok(len([m for m in stats["messages"] if "left out" in m]) == 3, "three props reported as left out")
        c.ok(stats["statue"]["in"] == "props.json and points.json", "stats say the statue is a prop and a point")

        stats, man, points, props_out, rep, case = run_case("props_broken", props=b"[{]")
        c.ok(props_out == [] and "victory_salute" in points and not rep.errors, "unreadable props file -> [] and the point stays")
        stats, man, points, props_out, rep, case = run_case("props_not_a_list", props={"id": "arch"})
        c.ok(props_out == [] and any("must be a list" in m for m in stats["messages"]), "props must be a list")

        # ---- 4. overrides: model with the new fields, a height, an unknown id ----
        overrides = {
            "_comment": "keys that start with _ are ignored",
            "w25774628": {"model": {"path": "models/landmarks/tower_hall.glb", "lod1Path": "models/landmarks/tower_hall_lod1.glb",
                                    "lod1Distance": 150, "rotationYDeg": 0, "scale": 1, "shapeFinal": False, "baked": False},
                          "collision": {"type": "polygons", "polygons": [[[0, 0], [10, 0], [10, 10]]]}},
            "w25774723": {"height": 21.5},
            "w1078071070": {"height": 40.2, "roof": {"shape": "flat"}},
            "w25774831": {"facade": {"confidence": "text", "storeys": 4}, "interior": {"tier": 2, "status": "not started"}},
            "w424242": {"height": 3},
        }
        stats, man, points, props_out, rep, case = run_case("overrides", overrides=overrides, specs={"w25774831": GOOD_SPEC})
        c.ok(not rep.errors, "overrides case validates (%s)" % rep.errors[:3])
        m = man["w25774628"].get("model", {})
        c.ok(m.get("lod1Path") == "models/landmarks/tower_hall_lod1.glb" and m.get("lod1Distance") == 150, "model.lod1Path and lod1Distance pass through")
        c.ok(man["w25774628"]["collision"]["type"] == "polygons", "collision override")
        c.ok(man["w25774628"]["heightSource"] == "lidar", "an override without height leaves heightSource alone")
        c.ok(man["w25774723"]["height"] == 21.5 and man["w25774723"]["heightSource"] == "override", "height override sets heightSource")
        c.ok(man["w1078071070"]["height"] == 40.2 and man["w1078071070"]["qa"].get("builtAfterLidar") is True, "ISB override keeps its qa flag")
        c.ok(all("override" in man[i]["sources"] for i in ("w25774628", "w25774723", "w1078071070", "w25774831")), "sources says override")
        f = man["w25774831"]["facade"]
        c.ok(f["confidence"] == "text" and f["storeys"] == 4 and f["style"] == GOOD_SPEC["style"], "an override merges into the spec, field by field")
        c.ok(any("w424242" in msg for msg in stats["messages"]), "override for an unknown id is reported")
        c.ok(stats["overridesApplied"] == 4, "four overrides applied")
        ec = [q["height"] for q in man["w25774723"].get("parts", []) if q["minHeight"] < 0.5]
        c.ok(21.5 in ec and len(man["w25774723"].get("parts", [])) == len(base["w25774723"]["parts"]),
             "a new height moves the roof level that would hide it and keeps the other parts (%s)" % sorted(ec)[-4:])

        # ---- 4b. override rules: "skip", null, and what follows a new height ----
        nested = sorted(base_stats["inside"].items())            # (entry, the larger building it lies in)
        skip_container = nested[0][1] if nested else None
        skip_nested = nested[1][0] if len(nested) > 1 else None
        taken = {skip_container, skip_nested} | set(validate.LANDMARKS)
        def at_height(e):
            return [q for q in e.get("parts", []) if q["minHeight"] < 0.5 and abs(q["height"] - e["height"]) <= build.HEIGHT_FOLLOW_BAND]
        with_levels = [i for i, e in sorted(base.items()) if i not in taken and any(q["minHeight"] < 0.5 for q in e.get("parts", []))]
        # lv[0]: has a roof level at its `height` and other parts too; lv[1], lv[2]: any two others with levels
        first = [i for i in with_levels if at_height(base[i]) and len(base[i]["parts"]) > len(at_height(base[i]))]
        lv = first[:1] + [i for i in with_levels if i not in first[:1]][:2]
        no_level = [i for i in with_levels if not at_height(base[i]) and i not in lv]
        bx = [i for i, e in sorted(base.items()) if e.get("parts") and all(q["minHeight"] >= 0.5 for q in e["parts"])]
        pt = [i for i, e in sorted(base.items()) if "ridgeHeight" in e["roof"] and not e.get("parts")]
        c.ok(len(lv) >= 3 and bx and pt and skip_container and skip_nested,
             "the real data has what the override-rule checks need (%d with levels, %d with boxes only, %d pitched, %d nested)"
             % (len(lv), len(bx), len(pt), len(nested)))
        if len(lv) >= 3 and bx and pt and skip_container and skip_nested:
            kept = pt[1] if len(pt) > 1 else pt[0]
            rules_over = {
                lv[0]: {"height": base[lv[0]]["height"] + 2},
                **({no_level[0]: {"height": base[no_level[0]]["height"] + 2}} if no_level else {}),
                lv[1]: {"height": base[lv[1]]["height"] + 2, "parts": base[lv[1]]["parts"][:1]},
                lv[2]: {"parts": None},
                bx[0]: {"height": base[bx[0]]["height"] + 1.25},
                pt[0]: {"height": base[pt[0]]["height"] + 1.5},
                skip_container: {"skip": True, "height": 99},
                skip_nested: {"skip": True},
                kept: {"skip": False, "name": "Kept"} if kept != pt[0] else {"skip": False},
            }
            stats, man, points, props_out, rep, case = run_case("override_rules", overrides=rules_over)
            c.ok(not rep.errors, "override-rules case validates (%s)" % rep.errors[:3])
            c.ok(not rep.warnings, "override-rules case has no warnings (%s)" % rep.warnings[:3])
            c.ok(skip_container not in man and skip_nested not in man, "\"skip\": true takes the entry out of the manifest")
            c.ok(sorted(stats["overridesSkipped"]) == sorted([skip_container, skip_nested]) and stats["buildings"] == stats["osmBuildings"] - 2,
                 "skipped entries are counted (%s, %d of %d)" % (stats["overridesSkipped"], stats["buildings"], stats["osmBuildings"]))
            child = nested[0][0]
            c.ok(child in man and not any(x.startswith("inside:") for x in man[child]["sources"]),
                 "an inside: marker does not point at a skipped entry")
            c.ok(kept in man and "skip" not in man[kept], "\"skip\": false keeps the entry and is not written into it")
            old, new = base[lv[0]], man[lv[0]]
            was_main = [abs(q["height"] - old["height"]) <= build.HEIGHT_FOLLOW_BAND and q["minHeight"] < 0.5 for q in old["parts"]]
            on_main = [q["minHeight"] >= 0.5 and any(abs(q["minHeight"] - m["height"]) <= 0.01 for m, w in zip(old["parts"], was_main) if w)
                       for q in old["parts"]]
            c.ok(new["heightSource"] == "override" and len(new.get("parts", [])) == len(old["parts"]),
                 "height alone: the parts are kept when a roof level stood at the old height")
            c.ok(all(q["height"] == new["height"] for q, w in zip(new.get("parts", []), was_main) if w) and any(was_main),
                 "height alone: the roof levels at the old height go to the new one")
            c.ok(all(round(q["minHeight"] - p["minHeight"], 2) == round(q["height"] - p["height"], 2) != 0
                     for q, p, w in zip(new.get("parts", []), old["parts"], on_main) if w),
                 "height alone: roof boxes on a moved level move with it")
            c.ok(all(q == p for q, p, w, o in zip(new.get("parts", []), old["parts"], was_main, on_main) if not w and not o),
                 "height alone: every other part stays as measured")
            if no_level:
                c.ok("parts" not in man[no_level[0]], "height alone, no roof level at the old height: the parts are dropped")
            c.ok(man[lv[1]].get("parts") == base[lv[1]]["parts"][:1], "height with parts: the given parts are kept as they are")
            c.ok("parts" not in man[lv[2]] and man[lv[2]]["height"] == base[lv[2]]["height"] and man[lv[2]]["heightSource"] == base[lv[2]]["heightSource"],
                 "null removes a field and changes nothing else")
            moved = [(round(a["minHeight"] - b["minHeight"], 2), round(a["height"] - b["height"], 2))
                     for a, b in zip(man[bx[0]].get("parts", []), base[bx[0]]["parts"])]
            c.ok(len(moved) == len(base[bx[0]]["parts"]) and all(m == (1.25, 1.25) for m in moved), "height alone: roof boxes move with the roof (%s)" % moved[:3])
            c.ok(round(man[pt[0]]["roof"]["ridgeHeight"] - base[pt[0]]["roof"]["ridgeHeight"], 2) == 1.5, "height alone: a pitched roof keeps its rise")
            text = (case / "reports" / "heights.md").read_text(encoding="utf-8")
            c.ok("Taken out of the manifest" in text and skip_nested in text and "roof boxes moved" in text and "moved with it" in text
                 and ("parts were dropped" in text or not no_level), "heights.md lists what the overrides did")
            # a manifest that still holds a skipped entry must fail
            validate.PUBLIC = base_case / "public"
            rep, _ = validate.validate()
            c.ok(any("still there" in e for e in rep.errors), "validator refuses a manifest that still holds a skipped entry")

        # ---- 5. the validator must refuse what the types do not allow ----
        bad = {
            "w25774628": {"model": {"path": "a.glb", "lod1Distance": "far", "lodPath": "typo.glb"}},
            "w25774723": {"facade": {"confidence": "maybe"}},
            "w25774763": {"facade": {"confidence": "photo", "windows": {"type": "punched", "bay": "wide"}, "colour": "#fff"}},
            "w25774831": {"roof": {"shape": "dome"}},
            "w25774796": {"height": -3},
        }
        stats, man, points, props_out, rep, case = run_case("must_fail", overrides=bad)
        text = "\n".join(rep.errors)
        for needle in ("model.lod1Distance", "lodPath", "confidence must be one of", "windows.bay", "colour", "bad roof shape", "height must be a positive"):
            c.ok(needle in text, "validator reports %r" % needle)
        c.ok(len(rep.errors) >= 7, "the must-fail case fails (%d errors)" % len(rep.errors))

        bad_props = [{"id": "b", "name": "B", "path": "b.glb", "x": 1, "z": 2}, {"id": "a", "name": "A", "path": "a.glb", "x": 1, "z": 2}]
        stats, man, points, props_out, rep, case = run_case("props_for_validator", props=bad_props)
        out = case / "public"
        (out / "props.json").write_text(json.dumps(bad_props + [{"id": "a", "name": 5, "path": "a.glb", "x": 1, "z": 2}]), encoding="utf-8")
        rep, _ = validate.validate()
        text = "\n".join(rep.errors)
        c.ok("sorted by id" in text and "duplicate id" in text and "prop.name has the wrong type" in text,
             "validator catches unsorted, duplicate and mistyped props (%s)" % rep.errors[:4])
        (out / "props.json").write_text(json.dumps([{"id": "victory_salute", "name": "V", "path": "v.glb", "x": 1, "z": 2}]), encoding="utf-8")
        rep, _ = validate.validate()
        c.ok(any("must name it in tags.prop" in e for e in rep.errors), "validator refuses a statue point that does not name its prop")
        c.ok(any("props[victory_salute]" in e and "'v.glb'" in e and "not a file" in e for e in rep.errors),
             "validator names the prop and the path of a model file that is not there (%s)" % [e for e in rep.errors if "glb" in e][:2])

        # ---- model files: a path that is not in public/ fails, and so does one with the wrong case ----
        stats, man, points, props_out, rep, case = run_case("model_file_missing", no_file={"models/landmarks/tower_hal.glb"}, overrides={
            "w25774628": {"model": {"path": "models/landmarks/tower_hal.glb", "lod1Path": "models/landmarks/tower_hall_lod1.glb"}},
            "w25774831": {"model": {"path": "models/landmarks/Student_Union.glb"}}})
        c.ok(any("manifest[w25774628].model" in e and "'models/landmarks/tower_hal.glb'" in e for e in rep.errors) and len(rep.errors) == 1,
             "a model path with a typo is an error that names the entry and the path (%s)" % rep.errors[:3])
        (case / "assets" / "models" / "landmarks" / "Student_Union.glb").rename(case / "assets" / "models" / "landmarks" / "student_union.glb")
        rep, _ = validate.validate()
        c.ok(any("manifest[w25774831].model" in e and "Student_Union.glb" in e for e in rep.errors), "... and so is one that differs in upper and lower case")

        # ---- landmark structures: merged and sorted, a broken file left out and named, patches change the ground ----
        sq = lambda x, z, n: [[x, z], [x, z + n], [x + n, z + n], [x + n, z]]      # noqa: E731
        good = [{"building": "w25774831", "about": "ignored", "terrain": [{"name": "pit", "why": "test", "ring": sq(200, -150, 4), "y": -3.0},
                                                                         {"name": "ramp", "ring": sq(202, -150, 2), "slope": [202, 0, -3.0, 204, 0, -1.0]},
                                                                         {"name": "sliver", "ring": sq(210.2, -150.8, 0.5), "y": 9}],
                 "floors": [{"id": "b", "ring": sq(0, 0, 2), "y": 1.23456}, {"id": "a", "ring": sq(0, 0, 2) + [[0, 0]], "slope": [0, 0, 0, 2, 0, 1], "riser": 0.15}],
                 "walls": [[0, 0, 2, 0, 0, 1.1]], "blocks": [{"ring": list(reversed(sq(5, 5, 1))), "lo": 0, "hi": 3}]},
                {"building": "w25774628", "floors": [], "walls": [], "blocks": []}]
        marks = {"zz_good": good, "aa_broken": b'{"building": "w1", "floors": [', "bb_two_levels": {"building": "w25774723", "floors": [{"id": "f", "ring": sq(0, 0, 2), "y": 1, "slope": [0, 0, 0, 1, 0, 1]}]},
                 "cc_unknown": {"structures": [{"building": "w424242", "floors": [{"id": "f", "ring": sq(0, 0, 2), "y": 1}]}]}}
        stats, man, points, props_out, rep, case = run_case("structures", landmarks=marks)
        sf = json.loads((case / "public" / "structures.json").read_text(encoding="utf-8"))
        st = sf["structures"]
        c.ok([(q["from"], q["name"]) for q in sf["terrain"]] == [("zz_good", "pit"), ("zz_good", "ramp"), ("zz_good", "sliver")]
             and set(sf["terrain"][0]) == {"name", "from", "ring", "y"} and sf["terrain"][1]["slope"] == [202, 0, -3.0, 204, 0, -1.0],
             "structures.json lists the terrain patches in the order they apply, with the folder they come from")
        c.ok([q["building"] for q in st] == ["w25774628", "w25774831", "w424242"] and [f["id"] for f in st[1]["floors"]] == ["a", "b"]
             and set(st[1]) == {"building", "floors", "walls", "blocks"}, "structures are merged, sorted by building, floors by id, other keys dropped")
        c.ok(st[1]["floors"][1]["y"] == 1.235 and len(st[1]["floors"][0]["ring"]) == 4 and st[1]["floors"][0]["riser"] == 0.15
             and build.geom.area_ccw_up(st[1]["blocks"][0]["ring"]) > 0, "values rounded to the millimeter, rings cleaned and counter-clockwise")
        named = sorted(m.split("/")[2] for m in stats["messages"] if "left out" in m)
        c.ok(named == ["aa_broken", "bb_two_levels"], "broken structure files are left out and named (%s)" % named)
        c.ok(sum("left out" in e for e in rep.errors) == 2 and any("w424242" in e and "neither" in e for e in rep.errors) and len(rep.errors) == 3,
             "... and the validator fails on them and on a building that does not exist (%s)" % rep.errors[:4])
        ta, tb = (array("f", (d / "public" / "terrain.bin").read_bytes()) for d in (case, base_case))
        tm = json.loads((case / "public" / "terrain.json").read_text(encoding="utf-8"))
        at = lambda a, x, z: round(a[int(z - tm["minZ"]) * tm["width"] + int(x - tm["minX"])], 3)      # noqa: E731
        moved = {(i % tm["width"] + tm["minX"], i // tm["width"] + tm["minZ"]) for i in range(len(ta)) if ta[i] != tb[i]}
        c.ok(at(ta, 201, -149) == -3.0 and at(ta, 203, -149) == -2.0 and all(200 <= x <= 204 and -150 <= z <= -146 for x, z in moved) and len(moved) >= 8,
             "terrain patches: nodes inside a ring take its height, a later patch wins, nothing else moves (%d nodes)" % len(moved))
        c.ok(any("hold no terrain node" in m and "sliver" in m for m in stats["messages"]), "a patch that holds no terrain node is reported")
        c.ok(man == base, "terrain patches do not move any baseY: the manifest is the same")

        # ---- mapped steps on a landmark's own stairs are marked drawn: false, and only those ----
        box = lambda x0, z0, x1, z1: [[x0, z0], [x0, z1], [x1, z1], [x1, z0]]      # noqa: E731
        base_paths = json.loads((base_case / "public" / "paths.json").read_text(encoding="utf-8"))
        c.ok(not any("drawn" in f for f in base_paths) and not base_stats["stepsNotDrawn"], "without landmark floors no path is marked drawn: false")
        stairs = {"building": "w25774831", "floors": [
            {"id": "whole stair", "ring": box(-167, 37, -156, 43), "y": 0.5},              # all of w467837310
            {"id": "top landing", "ring": box(357.4, -177.3, 359.4, -175.3), "y": 0.5},    # the first meters of w558375380
            {"id": "two fifths", "ring": box(480, -63, 486, -60.3), "y": 0.5}],            # 40 % of w731949687
            "terrain": [{"name": "walk below the landing", "ring": box(359, -176, 364, -166), "y": 0.2},   # most of w558375380
                        {"name": "ground only", "ring": box(363, -134, 376, -126), "y": 0.2}]}             # all of w558375385, no floor near
        stats, man, points, props_out, rep, case = run_case("steps_on_landmark", landmarks={"aa_stairs": stairs})
        pfile = case / "public" / "paths.json"
        got = json.loads(pfile.read_text(encoding="utf-8"))
        flagged = {f["id"]: f["drawn"] for f in got if "drawn" in f}
        c.ok(flagged == {"w467837310": False, "w558375380": False},
             "steps on a landmark's floor, or on its floor and then its terrain patch, get drawn: false; a patch alone or 40 %% of the length do not (%s)" % sorted(flagged))
        shares = {q["id"]: (q["landmark"], q["share"]) for q in stats["stepsNotDrawn"]}
        c.ok(shares.get("w467837310") == ("aa_stairs", 1.0) and shares.get("w558375380", ("", 0))[0] == "aa_stairs" and 0.6 < shares["w558375380"][1] < 0.95,
             "... and the stats name the landmark and the share (%s)" % shares)
        c.ok(not rep.errors and [dict(f, drawn=None) for f in got] == [dict(f, drawn=None) for f in base_paths],
             "... the validator agrees and nothing else in paths.json changes (%s)" % rep.errors[:2])
        grounds = build.structures.load_all(case / "landmarks")[3]
        near_miss = build.structures.on_landmark([[481.54, -61.84], [484.93, -55.55]], grounds)
        c.ok(0.3 < near_miss[0] < 0.5 and build.structures.on_landmark([[375.21, -133.35], [364.03, -126.92]], grounds) == (0.0, None),
             "the measure: %d %% for the path that is two fifths on a floor, nothing for a terrain patch alone" % round(near_miss[0] * 100))
        both = [{"id": "walk", "kind": "footway", "points": [[-166, 42], [-157, 38]]}, {"id": "stair", "kind": "steps", "points": [[-166, 42], [-157, 38]]}]
        c.ok([q["id"] for q in build.mark_modeled_steps(both, grounds)] == ["stair"] and "drawn" not in both[0] and both[1]["drawn"] is False,
             "only paths of kind steps are marked, a footway on the same floor is not")
        for f in got:
            if f["id"] == "w467837310":
                del f["drawn"]
            elif f["id"] == "w558375385":
                f["drawn"] = False
            elif f["id"] == "w731949687":
                f["drawn"] = True
        pfile.write_text(json.dumps(got), encoding="utf-8")
        rep, _ = validate.validate()
        c.ok(sum("drawn: false is expected" in e and "w467837310" in e for e in rep.errors) == 1
             and sum("no landmark models these steps" in e and "w558375385" in e for e in rep.errors) == 1
             and sum("may only be false" in e and "w731949687" in e for e in rep.errors) == 1,
             "validator refuses a missing mark, a mark without modeled stairs and drawn: true (%s)" % rep.errors[:4])

        # ---- the statue's prop has another id (the lead's is "statue"): the point stays and names it ----
        stats, man, points, props_out, rep, case = run_case("props_statue_other_id", props=[
            {"id": "statue", "name": "Olympic Black Power Statue", "path": "models/landmarks/statue.glb", "x": 61.71, "z": -27.45},
            {"id": "far", "name": "Far away", "path": "models/props/far.glb", "x": 100.0, "z": 100.0}])
        out = case / "public"
        pts = json.loads((out / "points.json").read_text(encoding="utf-8"))
        statue = next(p for p in pts if p["id"] == "victory_salute")
        c.ok(not rep.errors and statue["tags"].get("prop") == "statue",
             "a prop with another id on the statue's spot: the point stays and names the prop (%s)" % rep.errors[:2])
        c.ok(stats["statue"]["in"] == "points.json", "... and the stats still say it is a point")
        statue["tags"]["prop"] = "no_such_prop"
        (out / "points.json").write_text(json.dumps(pts), encoding="utf-8")
        rep, _ = validate.validate()
        c.ok(any("not in props.json" in e for e in rep.errors), "validator refuses tags.prop that names no prop")

        # ---- corrections to areas: add, change, remove; the second file wins; bad entries are left out ----
        areas0 = json.loads((base_case / "public" / "areas.json").read_text(encoding="utf-8"))
        grass = [a["id"] for a in areas0 if a["kind"] == "grass" and not a.get("line")][:3]
        first = {"_about": "ignored", "fix_door": {"kind": "pedestrian", "tags": {"surface": "concrete"}, "note": "ignored",
                                                   "polygon": {"outer": [[0, 0], [4, 0], [4, 4], [0, 4], [0, 0]]}},
                 grass[0]: {"kind": "garden", "tags": {"note": "x", "landuse": None}}, grass[1]: {"skip": True},
                 "w999999999": {"kind": "grass"}, "fix_no_polygon": {"kind": "grass"}, "fix_flat": {"kind": "grass", "polygon": {"outer": [[0, 0], [1, 1]]}}}
        second = {"fix_door": {"name": "Door court"}, grass[2]: {"polygon": {"outer": [[10, 10], [14, 10], [14, 14], [10, 14]]}}}
        stats, man, points, props_out, rep, case = run_case("area_fixes", area_fixes=[first, second])
        areas1 = {a["id"]: a for a in json.loads((case / "public" / "areas.json").read_text(encoding="utf-8"))}
        old = {a["id"]: a for a in areas0}
        door = areas1.get("fix_door", {})
        c.ok(not rep.errors and list(areas1)[-1] == "fix_door" and door.get("name") == "Door court" and set(door) == {"id", "kind", "name", "polygon", "tags"}
             and len(door["polygon"]["outer"]) == 4 and build.geom.area_ccw_up(door["polygon"]["outer"]) > 0,
             "a new area is added after the map's own, cleaned and oriented; a later file merges into it (%s)" % rep.errors[:2])
        c.ok(areas1[grass[0]]["kind"] == "garden" and areas1[grass[0]]["tags"].get("note") == "x" and "landuse" not in areas1[grass[0]]["tags"]
             and areas1[grass[0]]["polygon"] == old[grass[0]]["polygon"], "an existing area is merged field by field, null removes a field")
        c.ok(grass[1] not in areas1 and len(areas1) == len(old), "\"skip\": true removes an area")
        c.ok(areas1[grass[2]]["polygon"]["outer"] != old[grass[2]]["polygon"]["outer"] and areas1[grass[2]]["kind"] == "grass", "a polygon can be replaced")
        left = sorted(m.split(": ")[1].split(" ")[0] for m in stats["messages"] if "left out" in m)
        c.ok(left == ["fix_flat", "fix_no_polygon", "w999999999"], "bad corrections are left out and named (%s)" % left)
        c.ok(stats["areaFixes"] == {"added": ["fix_door"], "changed": sorted([grass[0], grass[2]]), "removed": [grass[1]]}, "the stats list what changed (%s)" % stats["areaFixes"])

        # ---- trees: no trunk inside a building outline; a courtyard (hole) is outside ----
        square = [{"id": "b1", "footprint": [{"outer": [[0, 0], [10, 0], [10, 10], [0, 10]],
                                              "holes": [[[4, 4], [6, 4], [6, 6], [4, 6]]]}]}]
        three = [{"x": 1.0, "z": 1.0, "height": 9.0, "crownRadius": 2.0, "species": "oak", "source": "city"},
                 {"x": 5.0, "z": 5.0, "height": 9.0, "crownRadius": 2.0, "species": "oak", "source": "lidar"},
                 {"x": 20.0, "z": 1.0, "height": 9.0, "crownRadius": 2.0, "species": "oak", "source": "lidar"}]
        c.ok(validate.trunks_in_buildings(three, square) == [(0, "b1")], "validator finds the trunk inside an outline, not the one in the courtyard")
        fake = WORK / "trees_in_buildings"
        write_json(fake / "trees.json", three)
        msgs = []
        kept, _, _, _ = build.build_trees([], build.Terrain.flat((0, 0, 30, 30)), fake, msgs, square)
        c.ok([(t["x"], t["z"]) for t in kept] == [(5.0, 5.0), (20.0, 1.0)] and any("1 trees dropped" in m for m in msgs),
             "the build drops a trunk inside an outline and says so (%s)" % msgs)
        stats, man, points, props_out, rep, case = run_case("trees_for_validator")
        out = case / "public"
        trees = json.loads((out / "trees.json").read_text(encoding="utf-8"))
        tower = man["w25774628"]["footprint"][0]["outer"]
        inside_pt = None
        for k in range(len(tower)):                      # a point just inside the outline, next to a corner
            (ax, az), (bx, bz), (cx, cz) = tower[k - 1], tower[k], tower[(k + 1) % len(tower)]
            px, pz = bx + 0.02 * ((ax + cx) / 2 - bx), bz + 0.02 * ((az + cz) / 2 - bz)
            if validate.trunks_in_buildings([{"x": px, "z": pz}], [man["w25774628"]]):
                inside_pt = (px, pz)
                break
        trees.append({"x": inside_pt[0], "y": 0.0, "z": inside_pt[1], "height": 31.8, "crownRadius": 2.3, "species": "palm_fan", "source": "lidar"})
        (out / "trees.json").write_text(json.dumps(trees), encoding="utf-8")
        rep, _ = validate.validate()
        c.ok(any("stands inside the outline of building w25774628" in e for e in rep.errors),
             "validator refuses a tree inside Tower Hall (%s)" % rep.errors[:2])

        # ---- trees added by hand go last; the species rule is the Trees track's own, number for number ----
        tk = build.tree_kinds
        c.ok([tk.mix32(v) for v in (0, 1, 123456789, -5, 4294967295)] == [0, 1753845952, 2834422664, 2615218520, 1734902346]
             and tk.hash2i(-3, 7, 14) == 3076157535 and tk.hash2i(100000, -100000, 13) == 3671660492
             and tk.seed_at(12.3, -45.65, 11) == 494685072 and tk.seed_at(-8.71, 22.78, 12) == 2018434092
             and tk.seed_at(832.88, -44.3, 1) == 627516473 and tk.unit(tk.seed_at(153.02, -57.24, 11)) == 0.3933117596898228,
             "tree hashes equal those of src/nature/util/hash.ts")
        T = lambda x, z, h, r, sp=None: dict({"x": x, "z": z, "height": h, "crownRadius": r}, **({"species": sp} if sp else {}))      # noqa: E731
        recs = [T(10, 10, 12, 2, "palm_fan"), T(18, 10, 12.5, 2.1, "palm_fan"), T(26, 10, 11.8, 3, "broadleaf_medium"),
                T(60, 60, 20, 2.2, "broadleaf_large"), T(150, 20, 6, 2.5, "broadleaf_small"), T(152.5, 31.25, 9, 5),
                T(40, 80, 19, 5, "broadleaf_large"), T(70, 20, 10, 3, "oak"), T(300.4, -200.2, 16, 6, "broadleaf_large"),
                T(305, -190, 9, 3, "broadleaf_medium")]
        ring = [[0, 0], [100, 0], [100, 100], [0, 100]]
        keys, krep = tk.decide(recs, ring)
        c.ok(keys == ["palm_fan", "palm_fan", "palm_fan", "palm_fan", "elm", "plane", "plane", "oak", "plane", "elm"]
             and (krep["palmsInRows"], krep["tallThinPalms"], krep["decided"], krep["named"]) == (1, 1, 7, 3),
             "species rule gives what genericKinds of the Trees track gives for the same ten trees (%s)" % keys)
        keys, krep = tk.decide(recs, ring, [{"at": [150.5, 20.5], "species": "cedar"}, {"at": [70, 20], "species": "cedar"},
                                            {"at": [500, 500], "species": "cedar"}])
        c.ok(keys[4] == "cedar" and keys[7] == "oak" and krep["byEye"] == 1 and len(krep["byEyeNoTree"]) == 2,
             "a species told by eye goes to the nearest tree of unknown species within 2.5 m, never to a named one")
        fake = WORK / "trees_added"
        write_json(fake / "trees.json", three)
        build.TREE_FIXES = fake / "fixes.json"
        write_json(build.TREE_FIXES, {"_about": "test", "add": [
            {"x": 25, "z": 25, "height": 18, "crownRadius": 1.4, "species": "cypress", "note": "kept"},
            {"x": 2, "z": 2, "height": 9, "crownRadius": 2, "species": "oak", "note": "inside b1"},
            {"x": 20.5, "z": 1.2, "height": 9, "crownRadius": 2, "species": "oak", "note": "a tree is already there"},
            {"x": 28, "z": 3, "height": 10, "crownRadius": 2, "species": "banana"},
            {"x": 3, "z": 25, "height": 7, "crownRadius": 2}, {"x": 4, "z": 26, "height": 0, "crownRadius": 2}],
            "species": [{"at": [3.4, 25.2], "species": "magnolia"}, {"at": [3, 25], "species": "banana"}, {"at": [3], "species": "oak"}]})
        msgs = []
        kept, _, _, trep = build.build_trees([], build.Terrain.flat((0, 0, 30, 30)), fake, msgs, square)
        c.ok([(t["x"], t["z"], t.get("species")) for t in kept] == [(5.0, 5.0, "oak"), (20.0, 1.0, "oak"), (25, 25, "cypress"), (3, 25, "magnolia")]
             and trep["added"] == 2 and sum("left out" in m for m in msgs) == 6,
             "trees of the fixes file go after all others in file order; bad ones, doubles and ones in a building are left out and named (%s)" % msgs)
        build.TREE_FIXES = WORK / "no-tree-fixes.json"
        all_named = all(t.get("species") in build.rules.TREE_KEYS and not t["species"].startswith("broadleaf") for t in trees[:-1])
        build.TREE_RULE = False
        stats, _, _, _, rep, case2 = run_case("trees_without_rule")
        build.TREE_RULE = True
        plain = json.loads((case2 / "public" / "trees.json").read_text(encoding="utf-8"))
        place = lambda t: (t["x"], t["y"], t["z"], t["height"], t["crownRadius"], t["source"])      # noqa: E731
        c.ok(all_named and len(plain) == len(trees) - 1 and [place(t) for t in plain] == [place(t) for t in trees[:-1]]
             and any(t.get("species", "").startswith("broadleaf") for t in plain) and not rep.errors,
             "with the rule every tree names a species; without it the same trees stand in the same order and some say broadleaf")

        # ---- override of baseY: the anchor follows and lidar heights keep their absolute elevation ----
        by_base = [i for i in with_levels if i not in taken and at_height(base[i])][:2]
        if len(by_base) == 2:
            a_id, b_id = by_base
            stats, man, points, props_out, rep, case = run_case("override_base", overrides={
                a_id: {"baseY": base[a_id]["baseY"] + 0.5},
                b_id: {"baseY": base[b_id]["baseY"] + 0.5, "height": base[b_id]["height"] + 1.0},
            })
            c.ok(not rep.errors, "override-base case validates (%s)" % rep.errors[:3])

            def tops(e):
                return [round(e["baseY"] + q["height"], 2) for q in e.get("parts", [])]
            o, n = base[a_id], man[a_id]
            c.ok(n["anchor"][1] == n["baseY"] == round(o["baseY"] + 0.5, 2), "baseY alone: the anchor follows")
            c.ok(round(n["height"] - o["height"], 2) == -0.5 and n["heightSource"] == o["heightSource"],
                 "baseY alone: `height` moves the other way and stays a lidar height")
            c.ok(tops(n) == tops(o) and len(n.get("parts", [])) == len(o["parts"]),
                 "baseY alone: every part keeps its absolute top")
            c.ok(round(n["qa"]["lidarHeight"] - o["qa"]["lidarHeight"], 2) == -0.5, "baseY alone: qa.lidarHeight counts from the new base")
            o, n = base[b_id], man[b_id]
            c.ok(n["height"] == round(o["height"] + 1.0, 2) and n["heightSource"] == "override", "baseY with height: the given height is kept")
            moved = [q["height"] for q, p in zip(n.get("parts", []), o["parts"]) if p in at_height(o)]
            c.ok(moved and all(h == n["height"] for h in moved), "baseY with height: the roof levels at the old height go to the given one")
            rest = [(round(n["baseY"] + q["height"], 2), round(o["baseY"] + p["height"], 2)) for q, p in zip(n.get("parts", []), o["parts"])
                    if p["minHeight"] < 0.5 and p not in at_height(o)]
            c.ok(all(x == y for x, y in rest), "baseY with height: the other roof levels keep their absolute top")
        else:
            c.ok(False, "the real data has two buildings with a roof level at their height")

        # ---- a clone has no .npy rasters (they are not in git): the build must give the same bytes ----
        if (build.DERIVED / "ground_1m.f32").exists():
            clone = WORK / "derived_without_npy"
            if clone.exists():
                shutil.rmtree(clone)
            clone.mkdir(parents=True)
            for f in sorted(build.DERIVED.iterdir()):
                if f.is_file() and f.suffix != ".npy" and f.name != ".gitignore":
                    shutil.copyfile(f, clone / f.name)
            missing = WORK / "nothing_here"
            build.SPECS_DIR, build.PROPS_SRC, build.OVERRIDES = missing / "specs", missing / "props.json", missing / "buildings.json"
            build.build(out_dir=WORK / "public_without_npy", derived_dir=clone, quiet=True, reports_dir=WORK / "reports_without_npy")
            names = sorted(f.name for f in (base_case / "public").iterdir() if f.is_file())
            same = [n for n in names if (WORK / "public_without_npy" / n).read_bytes() == (base_case / "public" / n).read_bytes()]
            c.ok(len(names) == 10 and same == names, "without the .npy rasters the build writes the same 10 files (%s differ)" % sorted(set(names) - set(same)))
            (clone / "ground_1m.f32").unlink()
            try:
                build.build(out_dir=WORK / "public_without_ground", derived_dir=clone, quiet=True, reports_dir=WORK / "reports_without_ground")
                refused = False
            except SystemExit as e:
                refused = "no ground raster" in str(e)
            c.ok(refused, "lidar products without a ground raster: the build stops instead of writing a flat terrain")
        else:
            c.ok(False, "data/derived/ground_1m.f32 is missing (run python pipeline/run.py --lidar)")
    finally:
        build.SPECS_DIR, build.PROPS_SRC, build.OVERRIDES, validate.PUBLIC, validate.OVERRIDES = saved
        build.LANDMARKS_DIR, validate.LANDMARKS_DIR, validate.ASSETS, build.AREA_FIXES = saved_more
        build.CITY_LAYERS, build.PHOTO_FIXES, validate.OTHER_TRACKS = saved_tracks
        build.roadway.FILE = saved_roadway
        build.TREE_FIXES, build.TREE_RULE = saved_trees
    print("selftest: %s, %d checks passed, %d failed (fixtures and output in %s)"
          % ("FAILED" if c.failed else "ok", c.passed, c.failed, WORK.relative_to(ROOT).as_posix()))
    return 1 if c.failed else 0


if __name__ == "__main__":
    sys.exit(main())
