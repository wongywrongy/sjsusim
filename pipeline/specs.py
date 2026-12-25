"""Hand-written mirror of the FacadeSpec and HeroProp types in shared/types.ts.

Used by build.py to refuse input files that do not match, and by validate.py to check what was
written. Pure standard library.
"""
import math

WINDOW_TYPES = ("punched", "ribbon", "curtain", "slit", "none")
ENTRANCE_KINDS = ("single", "double", "lobby", "arcade", "garage")
CONFIDENCE = ("photo", "text", "guess")

WINDOW_KEYS = {"type": "enum", "bay": "num", "width": "num", "height": "num", "sill": "num",
               "frameColor": "str", "glassTint": "str"}
FACADE_KEYS = {"style": "str", "wallColor": "str", "trimColor": "str", "roofColor": "str", "storeys": "num",
               "storeyHeight": "num", "groundFloorHeight": "num", "windows": "windows", "sides": "sides",
               "entrances": "entrances", "features": "strs", "confidence": "enum", "sources": "strs"}
PROP_KEYS = {"id": "str", "name": "str", "path": "str", "lod1Path": "str", "lod1Distance": "num", "x": "num",
             "z": "num", "y": "num", "rotationYDeg": "num", "collision": "xz"}
PROP_REQUIRED = ("id", "name", "path", "x", "z")
MODEL_KEYS = {"path": "str", "lod1Path": "str", "lod1Distance": "num", "rotationYDeg": "num", "scale": "num",
              "shapeFinal": "bool", "baked": "bool"}


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _basic(kind, v):
    if kind == "num":
        return is_num(v)
    if kind == "str":
        return isinstance(v, str)
    if kind == "bool":
        return isinstance(v, bool)
    if kind == "strs":
        return isinstance(v, list) and all(isinstance(s, str) for s in v)
    if kind == "xz":
        return isinstance(v, list) and all(isinstance(p, list) and len(p) == 2 and is_num(p[0]) and is_num(p[1]) for p in v)
    return True


def windows_problems(w, where):
    if not isinstance(w, dict):
        return ["%s must be an object" % where], []
    errs, extra = [], sorted(set(w) - set(WINDOW_KEYS))
    if w.get("type") not in WINDOW_TYPES:
        errs.append("%s.type must be one of %s, got %r" % (where, "|".join(WINDOW_TYPES), w.get("type")))
    for k, kind in WINDOW_KEYS.items():
        if k != "type" and k in w and not _basic(kind, w[k]):
            errs.append("%s.%s must be a %s" % (where, k, {"num": "number", "str": "string"}[kind]))
    return errs, ["%s.%s" % (where, k) for k in extra]


def facade_problems(spec):
    """-> (type errors, unknown keys). A spec with type errors does not match FacadeSpec."""
    if not isinstance(spec, dict):
        return ["must be a JSON object"], []
    errs = []
    extra = sorted(set(spec) - set(FACADE_KEYS))
    if spec.get("confidence") not in CONFIDENCE:
        errs.append("confidence must be one of %s, got %r" % ("|".join(CONFIDENCE), spec.get("confidence")))
    for k, kind in FACADE_KEYS.items():
        if k not in spec or k == "confidence":
            continue
        v = spec[k]
        if kind in ("num", "str", "strs"):
            if not _basic(kind, v):
                errs.append("%s must be a %s" % (k, {"num": "number", "str": "string", "strs": "list of strings"}[kind]))
        elif kind == "windows":
            e, x = windows_problems(v, "windows")
            errs += e
            extra += x
        elif kind == "sides":
            if not isinstance(v, list):
                errs.append("sides must be a list")
                continue
            for i, s in enumerate(v):
                w = "sides[%d]" % i
                if not isinstance(s, dict):
                    errs.append("%s must be an object" % w)
                    continue
                if not is_num(s.get("bearingDeg")):
                    errs.append("%s.bearingDeg must be a number" % w)
                if "blank" in s and not isinstance(s["blank"], bool):
                    errs.append("%s.blank must be boolean" % w)
                if "note" in s and not isinstance(s["note"], str):
                    errs.append("%s.note must be a string" % w)
                if "windows" in s:
                    e, x = windows_problems(s["windows"], w + ".windows")
                    errs += e
                    extra += x
                extra += ["%s.%s" % (w, k2) for k2 in sorted(set(s) - {"bearingDeg", "windows", "blank", "note"})]
        elif kind == "entrances":
            if not isinstance(v, list):
                errs.append("entrances must be a list")
                continue
            for i, s in enumerate(v):
                w = "entrances[%d]" % i
                if not isinstance(s, dict):
                    errs.append("%s must be an object" % w)
                    continue
                for k2 in ("bearingDeg", "along", "width"):
                    if not is_num(s.get(k2)):
                        errs.append("%s.%s must be a number" % (w, k2))
                if s.get("kind") not in ENTRANCE_KINDS:
                    errs.append("%s.kind must be one of %s, got %r" % (w, "|".join(ENTRANCE_KINDS), s.get("kind")))
                extra += ["%s.%s" % (w, k2) for k2 in sorted(set(s) - {"bearingDeg", "along", "width", "kind"})]
    return errs, extra


def strip_unknown(spec):
    """A copy of a valid spec without the keys FacadeSpec does not have."""
    def win(w):
        return {k: v for k, v in w.items() if k in WINDOW_KEYS}
    out = {}
    for k, v in spec.items():
        if k not in FACADE_KEYS:
            continue
        if k == "windows":
            v = win(v)
        elif k == "sides":
            v = [dict({k2: s[k2] for k2 in ("bearingDeg", "blank", "note") if k2 in s}, **({"windows": win(s["windows"])} if "windows" in s else {})) for s in v]
        elif k == "entrances":
            v = [{k2: s[k2] for k2 in ("bearingDeg", "along", "width", "kind")} for s in v]
        out[k] = v
    return out


def keyed_problems(obj, keys, required, where):
    """-> (type errors, unknown keys) of a flat object."""
    if not isinstance(obj, dict):
        return ["%s must be an object" % where], []
    errs = []
    extra = sorted(set(obj) - set(keys))
    for k in required:
        if k not in obj:
            errs.append("%s.%s is missing" % (where, k))
    for k, kind in keys.items():
        if k in obj and not _basic(kind, obj[k]):
            errs.append("%s.%s has the wrong type" % (where, k))
    return errs, extra


def prop_problems(p):
    """-> (type errors, unknown keys) of one HeroProp."""
    errs, extra = keyed_problems(p, PROP_KEYS, PROP_REQUIRED, "prop")
    if isinstance(p, dict):
        if isinstance(p.get("id"), str) and not p["id"]:
            errs.append("prop.id is empty")
        c = p.get("collision")
        if isinstance(c, list) and _basic("xz", c) and len(c) < 3:
            errs.append("prop.collision needs at least 3 points")
    return errs, extra


def model_problems(m):
    """-> (type errors, unknown keys) of BuildingEntry.model."""
    return keyed_problems(m, MODEL_KEYS, ("path",), "model")
