"""The documented rules of thumb: storey heights, default heights, materials and
facade styles, path widths, and the kind names used in areas.json / points.json.

Everything here is a table or a short function on purpose, so that
pipeline/README.md can list it and other tracks can rely on the keys.
Pure standard library.
"""
import re
import zlib

# ----------------------------------------------------------------------------
# Tiers
# ----------------------------------------------------------------------------

LANDMARK_IDS = {
    "w25774628",   # Tower Hall
    "w25774796",   # Dr. Martin Luther King Jr. Library
    "w25774831",   # Diaz Compean Student Union
    "w25774723",   # Event Center
    "w25774741",   # Campus Village A
    "w25774742",   # Campus Village B
    "w25774740",   # Campus Village C
    "w594034896",  # Campus Village 2
    "w411542659",  # Robert D. Clark Hall
}

CAMPUS_OUTLINE_NAME = "San José State University Main Campus"

# ----------------------------------------------------------------------------
# Heights
# ----------------------------------------------------------------------------

#: meters per storey, by OSM building=* value (floor to floor, averaged over the building)
STOREY_HEIGHT = {
    "university": 4.3, "college": 4.3, "school": 4.0, "civic": 4.3, "public": 4.3, "government": 4.3,
    "stadium": 5.0, "commercial": 4.0, "retail": 4.0, "office": 4.0, "church": 4.5,
    "apartments": 3.1, "residential": 3.1, "dormitory": 3.1, "house": 3.0, "detached": 3.0,
    "garage": 3.0, "garages": 3.0, "parking": 3.2, "roof": 3.5, "kiosk": 3.0,
}
STOREY_HEIGHT_DEFAULT = 3.5

#: last-resort height in meters when there is no height, no levels, no parts and no lidar
DEFAULT_HEIGHT = {
    "university": 12.0, "college": 12.0, "school": 8.0, "civic": 12.0, "public": 10.0, "government": 12.0,
    "stadium": 15.0, "commercial": 5.0, "retail": 5.0, "office": 8.0, "church": 9.0,
    "apartments": 9.5, "residential": 6.5, "dormitory": 9.5, "house": 6.0, "detached": 6.0,
    "garage": 3.0, "garages": 3.0, "parking": 10.0, "roof": 4.0, "kiosk": 3.0,
}
DEFAULT_HEIGHT_OTHER = 6.0
DEFAULT_HEIGHT_SMALL = 3.0     # building=yes under SMALL_AREA m2 (sheds, outbuildings)
SMALL_AREA = 60.0


def parse_number(text):
    """'15.64' -> 15.64, '12 m' -> 12.0, junk -> None. Feet/inches are handled by parse_length."""
    if text is None:
        return None
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*(m|meters?|metres?)?\s*$", str(text))
    return float(m.group(1)) if m else None


def parse_length(text):
    """OSM length -> meters. Handles 12, 12.5, '12 m', 4'0\", 5'4\", '10 ft'."""
    if text is None:
        return None
    s = str(text).strip()
    v = parse_number(s)
    if v is not None:
        return v
    m = re.match(r"^(\d+(?:\.\d+)?)\s*'\s*(?:(\d+(?:\.\d+)?)\s*\"?)?$", s)
    if m:
        return float(m.group(1)) * 0.3048 + float(m.group(2) or 0.0) * 0.0254
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(ft|feet|foot)$", s)
    if m:
        return float(m.group(1)) * 0.3048
    return None


def parse_levels(tags):
    v = parse_number(tags.get("building:levels"))
    if v is None or v <= 0:
        return None
    return int(v) if float(v).is_integer() else v


def storey_height(kind):
    return STOREY_HEIGHT.get(kind, STOREY_HEIGHT_DEFAULT)


def default_height(kind, area):
    if kind in DEFAULT_HEIGHT:
        return DEFAULT_HEIGHT[kind]
    return DEFAULT_HEIGHT_SMALL if area < SMALL_AREA else DEFAULT_HEIGHT_OTHER


# ----------------------------------------------------------------------------
# Facade style and materials
# ----------------------------------------------------------------------------

#: every value material.style can take (the facade kit keys its presets on these)
STYLE_KEYS = [
    "academic", "academic_historic", "academic_modern", "dormitory", "civic", "stadium",
    "parking_garage", "highrise", "apartment", "commercial", "church", "industrial",
    "house", "shed", "canopy", "kiosk",
]

#: every value material.wall can take
WALL_KEYS = [
    "brick_red", "concrete", "glass", "stucco_cream", "stucco_white", "stucco_tan",
    "wood_siding", "metal_panel", "stone", "sandstone",
]

#: every value material.roof can take
ROOF_KEYS = [
    "roof_gravel", "roof_membrane", "roof_tile_red", "roof_shingle", "roof_metal",
    "roof_concrete", "roof_glass",
]

#: style -> (wall, flat-roof material, pitched-roof material)
STYLE_DEFAULTS = {
    "academic":          ("concrete",     "roof_gravel",   "roof_tile_red"),
    "academic_historic": ("stucco_cream", "roof_gravel",   "roof_tile_red"),
    "academic_modern":   ("glass",        "roof_membrane", "roof_metal"),
    "dormitory":         ("brick_red",    "roof_gravel",   "roof_shingle"),
    "civic":             ("concrete",     "roof_membrane", "roof_metal"),
    "stadium":           ("brick_red",    "roof_membrane", "roof_metal"),
    "parking_garage":    ("concrete",     "roof_concrete", "roof_concrete"),
    "highrise":          ("glass",        "roof_membrane", "roof_membrane"),
    "apartment":         ("stucco_tan",   "roof_gravel",   "roof_shingle"),
    "commercial":        ("stucco_cream", "roof_gravel",   "roof_shingle"),
    "church":            ("stucco_white", "roof_gravel",   "roof_shingle"),
    "industrial":        ("metal_panel",  "roof_metal",    "roof_metal"),
    "house":             ("wood_siding",  "roof_shingle",  "roof_shingle"),
    "shed":              ("wood_siding",  "roof_shingle",  "roof_shingle"),
    "canopy":            ("metal_panel",  "roof_metal",    "roof_metal"),
    "kiosk":             ("metal_panel",  "roof_metal",    "roof_metal"),
}

#: campus buildings in the 1910-1930s Spanish Colonial Revival group (cream stucco, red clay tile)
HISTORIC_NAMES = (
    "tower hall", "morris dailey", "washington square hall", "dwight bentel hall",
    "yoshihiro uchida hall", "spartan complex", "central classroom building",
)
#: campus buildings from after about 2000 with mostly glass and metal skins
MODERN_NAMES = (
    "interdisciplinary science", "student wellness center", "spartan recreation and aquatic center",
    "diaz compean student union", "martin luther king", "student services center",
)

WALL_FROM_MATERIAL = {
    "brick": "brick_red", "stone": "stone", "sandstone": "sandstone", "metal": "metal_panel",
    "concrete": "concrete", "glass": "glass", "wood": "wood_siding", "plaster": "stucco_cream",
    "stucco": "stucco_cream",
}
WALL_FROM_COLOUR = {
    "white": "stucco_white", "tan": "stucco_tan", "peru": "stucco_tan",
    "lightgoldenrodyellow": "stucco_cream", "beige": "stucco_cream", "cream": "stucco_cream",
}
ROOF_FROM_MATERIAL = {
    "glass": "roof_glass", "metal": "roof_metal", "roof_tiles": "roof_tile_red", "tile": "roof_tile_red",
    "concrete": "roof_concrete", "gravel": "roof_gravel", "tar_paper": "roof_gravel",
    "asphalt_shingle": "roof_shingle",
}
HOUSE_WALLS = ("wood_siding", "stucco_cream", "stucco_white", "stucco_tan")

HOUSE_KINDS = ("house", "detached", "residential", "semidetached_house", "bungalow", "terrace")
SHED_KINDS = ("garage", "garages", "shed", "carport", "hut")
CIVIC_KINDS = ("civic", "public", "government")
COMMERCIAL_KINDS = ("retail", "commercial", "office", "supermarket", "hotel")
COMMERCIAL_AMENITIES = ("restaurant", "fast_food", "cafe", "bar", "pub", "bank", "theatre", "cinema", "fuel")
ACADEMIC_KINDS = ("university", "college", "school")
HIGHRISE_M = 40.0


def stable_pick(key, options):
    """Deterministic 'random' choice keyed on a string (no global RNG state)."""
    return options[zlib.crc32(key.encode("utf-8")) % len(options)]


def pick_style(bid, tags, kind, area, height, campus, tier):
    """One facade style key per building, from tags and kind. First match wins."""
    name = (tags.get("name") or "").lower()
    amenity = tags.get("amenity")
    is_parking = (kind == "parking" or tags.get("parking") in ("multi-storey", "underground", "rooftop")
                  or (amenity == "parking") or ("garage" in name and area > 400.0))
    if kind == "roof":
        return "canopy"
    if kind == "kiosk":
        return "kiosk"
    if is_parking and area > 400.0:
        return "parking_garage"
    if kind == "stadium":
        return "stadium"
    if kind in ("church", "chapel", "cathedral") or amenity == "place_of_worship":
        return "church"
    if campus or kind in ACADEMIC_KINDS:
        if any(n in name for n in HISTORIC_NAMES):
            return "academic_historic"
        if any(n in name for n in MODERN_NAMES):
            return "academic_modern"
        if kind in ("dormitory", "residential", "apartments") or "campus village" in name or "hall" in name and (
                "joe west" in name or "washburn" in name):
            return "dormitory"
        if campus and kind in SHED_KINDS and area < 150.0:
            return "shed"
        if "cogeneration" in name or "central plant" in name or "boiler" in name:
            return "industrial"
        return "academic"
    if kind in CIVIC_KINDS or amenity in ("townhall", "courthouse", "library", "post_office"):
        return "civic"
    if height >= HIGHRISE_M:
        return "highrise"
    if kind in SHED_KINDS:
        return "shed" if area < 150.0 else "commercial"
    if kind in COMMERCIAL_KINDS or amenity in COMMERCIAL_AMENITIES or "shop" in tags:
        return "commercial"
    if kind in ("apartments", "dormitory", "hotel"):
        return "apartment"
    if kind in HOUSE_KINDS:
        return "house" if area < 450.0 and height < 12.5 else "apartment"
    if kind == "industrial":
        return "industrial"
    # building=yes and anything unknown: decide by size
    if area < SMALL_AREA and height < 4.5:
        return "shed"
    if area < 350.0 and height < 11.0:
        return "house"
    if height < 9.0:
        return "commercial"
    return "apartment"


def pick_material(bid, tags, style, roof_shape):
    """-> {"wall", "roof", "style"}. Tags win over the style defaults."""
    wall, roof_flat, roof_pitched = STYLE_DEFAULTS[style]
    if style == "house":
        wall = stable_pick(bid, HOUSE_WALLS)
    pitched = roof_shape in ("gabled", "hipped", "shed", "pyramidal")
    roof = roof_pitched if pitched else roof_flat
    mat = (tags.get("building:material") or "").lower()
    col = (tags.get("building:colour") or "").lower()
    if mat in WALL_FROM_MATERIAL:
        wall = WALL_FROM_MATERIAL[mat]
    elif col in WALL_FROM_COLOUR:
        wall = WALL_FROM_COLOUR[col]
    rmat = (tags.get("roof:material") or "").lower()
    if rmat in ROOF_FROM_MATERIAL:
        roof = ROOF_FROM_MATERIAL[rmat]
    return {"wall": wall, "roof": roof, "style": style}


#: OSM roof:shape -> the shared RoofShape enum
ROOF_SHAPE_FROM_TAG = {
    "flat": "flat", "gabled": "gabled", "hipped": "hipped", "half-hipped": "hipped",
    "skillion": "shed", "pyramidal": "pyramidal", "dome": "complex", "onion": "complex",
    "round": "complex", "gambrel": "gabled", "mansard": "hipped", "saltbox": "gabled",
    "quadruple_saltbox": "complex", "sawtooth": "complex",
}

#: roof pitch assumed for pitched roofs when lidar gives no ridge height (degrees)
DEFAULT_PITCH_DEG = 24.0

# ----------------------------------------------------------------------------
# Path widths (meters)
# ----------------------------------------------------------------------------

LANE_WIDTH = {"primary": 3.5, "secondary": 3.3, "tertiary": 3.3, "residential": 3.2, "secondary_link": 3.6,
              "primary_link": 3.6, "tertiary_link": 3.6, "unclassified": 3.2}
DEFAULT_LANES = {"primary": 4, "secondary": 3, "tertiary": 2, "residential": 2, "secondary_link": 1,
                 "primary_link": 1, "tertiary_link": 1, "unclassified": 2}
PARKING_LANE = 2.4      # per side, parallel kerb parking
BIKE_LANE = 1.8         # per side, painted or buffered lane
#: sides of kerb parking assumed when a street has no parking:* tags at all
DEFAULT_PARKING_SIDES = {"primary": 0, "secondary": 2, "tertiary": 2, "residential": 2, "unclassified": 2}

SERVICE_WIDTH = {"parking_aisle": 6.0, "driveway": 3.5, "alley": 4.5, "emergency_access": 4.0, None: 5.0}
FOOTWAY_WIDTH = {"sidewalk": 2.4, "crossing": 3.0, "traffic_island": 2.0, "access_aisle": 1.5, None: 2.5}
OTHER_WIDTH = {
    "pedestrian": 7.0,   # the paseos and malls
    "cycleway": 2.0,     # mostly kerb-side cycle tracks; campus bike paths carry width tags or are named
    "path": 1.5, "steps": 2.5, "corridor": 2.0, "elevator": 2.0, "track": 3.0, "living_street": 5.0,
}
#: named promenades that are much wider than a plain way of their kind
NAMED_WIDTH = {
    "Paseo de San Carlos": 12.0,
    "El Paseo de Cesar E. Chavez": 10.0,
    "9th Street Mall": 10.0,
    "Paseo de San Antonio": 9.0,
}
ROAD_KINDS = tuple(LANE_WIDTH.keys())


def _parking_sides(tags, kind):
    vals_yes = ("lane", "street_side", "parallel", "diagonal", "perpendicular", "yes", "on_kerb", "half_on_kerb")
    keys = [k for k in tags if k.startswith("parking:")]
    if not keys:
        return DEFAULT_PARKING_SIDES.get(kind, 0)
    sides = 0
    both = tags.get("parking:both") or tags.get("parking:lane:both") or tags.get("parking:lane")
    if both in vals_yes:
        return 2
    for side in ("left", "right"):
        v = tags.get("parking:%s" % side) or tags.get("parking:lane:%s" % side)
        if v in vals_yes:
            sides += 1
    return sides


def _bike_lanes(tags):
    lane_vals = ("lane", "exclusive", "buffered_lane")
    n = 0
    if tags.get("cycleway:both") in lane_vals or tags.get("cycleway") in lane_vals:
        return 1 if tags.get("oneway") == "yes" and tags.get("cycleway") in lane_vals else 2
    for side in ("left", "right"):
        if tags.get("cycleway:%s" % side) in lane_vals:
            n += 1
    return n


def path_width(tags):
    """Estimated full width in meters of a highway=* way. See pipeline/README.md for the table."""
    kind = tags.get("highway")
    w = parse_length(tags.get("width"))
    if w is not None and 0.3 <= w <= 60.0:
        return w
    if kind in ROAD_KINDS:
        lanes = parse_number(tags.get("lanes"))
        if lanes is None or lanes < 1:
            lanes = DEFAULT_LANES[kind]
            if tags.get("oneway") == "yes" and kind in ("tertiary", "residential", "unclassified"):
                lanes = 1
        width = lanes * LANE_WIDTH[kind]
        if not kind.endswith("_link"):
            width += _parking_sides(tags, kind) * PARKING_LANE + _bike_lanes(tags) * BIKE_LANE
        return width
    if kind == "service":
        lanes = parse_number(tags.get("lanes"))
        base = SERVICE_WIDTH.get(tags.get("service"), SERVICE_WIDTH[None])
        if lanes and lanes >= 2:
            base = max(base, lanes * 3.0)
        return base
    if kind == "footway":
        return FOOTWAY_WIDTH.get(tags.get("footway"), FOOTWAY_WIDTH[None])
    name = tags.get("name")
    if kind in ("pedestrian", "cycleway") and name in NAMED_WIDTH:
        return NAMED_WIDTH[name]
    return OTHER_WIDTH.get(kind, 2.5)


# ----------------------------------------------------------------------------
# Kinds for areas.json and points.json
# ----------------------------------------------------------------------------

AREA_KIND = {
    ("landuse", "grass"): "grass",
    ("landuse", "allotments"): "garden",
    ("leisure", "garden"): "garden",
    ("leisure", "pitch"): "pitch",
    ("leisure", "swimming_pool"): "pool",
    ("leisure", "playground"): "playground",
    ("leisure", "outdoor_seating"): "outdoor_seating",
    ("leisure", "schoolyard"): "schoolyard",
    ("leisure", "sports_centre"): "sports_centre",
    ("amenity", "parking"): "parking",
    ("amenity", "parking_space"): "parking_space",
    ("amenity", "motorcycle_parking"): "motorcycle_parking",
    ("amenity", "bicycle_parking"): "bicycle_parking",
    ("amenity", "kick-scooter_parking"): "scooter_parking",
    ("amenity", "bicycle_rental"): "bicycle_rental",
    ("amenity", "fountain"): "fountain",
    ("amenity", "university"): "campus",
    ("amenity", "school"): "school_grounds",
    ("amenity", "place_of_worship"): "worship_grounds",
    ("natural", "scree"): "scree",
    ("highway", "pedestrian"): "pedestrian",
}
#: checked in this order; the first key present decides
AREA_KEY_ORDER = ("barrier", "highway", "leisure", "natural", "amenity", "landuse")


def area_kind(tags):
    """-> kind string, or None when the feature should not be in areas.json."""
    if "barrier" in tags:
        return tags["barrier"]            # fence, wall, hedge, kerb, bollard, gate
    for key in AREA_KEY_ORDER:
        if key in tags:
            k = AREA_KIND.get((key, tags[key]))
            if k:
                return k
            if key == "landuse":
                return "landuse_" + tags[key]   # residential, retail, commercial, religious, industrial
            return tags[key]
    return None


POINT_KEY_ORDER = ("natural", "highway", "tourism", "historic", "amenity", "leisure", "barrier",
                   "man_made", "emergency", "shop", "office")
POINT_KIND = {
    ("amenity", "bicycle_parking"): "bike_rack",
    ("tourism", "artwork"): "artwork",
    ("highway", "street_lamp"): "street_lamp",
    ("natural", "stone"): "stone",
}


def point_kind(tags):
    for key in POINT_KEY_ORDER:
        if key in tags:
            return POINT_KIND.get((key, tags[key]), tags[key])
    return "other"


# ----------------------------------------------------------------------------
# Trees
# ----------------------------------------------------------------------------

#: species keys guessed from the lidar shape alone
TREE_SHAPE_KEYS = ["palm_fan", "palm_date", "redwood", "broadleaf_small", "broadleaf_medium", "broadleaf_large"]
#: size classes of the generic broadleaf keys (tree height in meters)
BROADLEAF_MEDIUM_M = 8.0
BROADLEAF_LARGE_M = 15.0

#: genus (first word of the scientific name, lower case) -> species key, for the city street-tree inventory.
#: Genera that are not listed keep the key guessed from the lidar shape.
TREE_GENUS_KEYS = {
    "platanus": "plane",
    "quercus": "oak",
    "washingtonia": "palm_fan", "trachycarpus": "palm_fan", "chamaerops": "palm_fan", "brahea": "palm_fan",
    "livistona": "palm_fan", "sabal": "palm_fan",
    "phoenix": "palm_date", "syagrus": "palm_date", "arecastrum": "palm_date", "archontophoenix": "palm_date",
    "butia": "palm_date",
    "sequoia": "redwood", "sequoiadendron": "redwood", "metasequoia": "redwood",
    "lagerstroemia": "crape_myrtle",
    "pistacia": "pistache",
    "magnolia": "magnolia",
    "ginkgo": "ginkgo",
    "fraxinus": "ash",
    "ulmus": "elm", "zelkova": "elm", "celtis": "elm",
    "betula": "birch",
    "jacaranda": "jacaranda",
    "cinnamomum": "camphor",
    "liquidambar": "sweetgum",
    "acer": "maple",
    "pyrus": "pear", "prunus": "pear", "malus": "pear",
    "pinus": "pine",
    "cedrus": "cedar",
    "cupressus": "cypress", "hesperocyparis": "cypress", "calocedrus": "cypress", "juniperus": "cypress",
    "thuja": "cypress", "chamaecyparis": "cypress",
    "picea": "conifer", "abies": "conifer", "araucaria": "conifer", "podocarpus": "conifer", "afrocarpus": "conifer",
    "eucalyptus": "eucalyptus", "corymbia": "eucalyptus",
    "olea": "olive",
}
#: keys only the species rule (tree_kinds.py) and data/fixes/trees.json write
TREE_RULE_KEYS = ["mulberry", "palm_clump"]
#: every species key trees.json can carry
TREE_KEYS = TREE_SHAPE_KEYS + sorted((set(TREE_GENUS_KEYS.values()) | set(TREE_RULE_KEYS)) - set(TREE_SHAPE_KEYS))
#: inventory records that are not a living, identified tree
TREE_NOT_A_TREE = ("vacant site", "unknown", "stump", "")


def broadleaf_key(height):
    if height >= BROADLEAF_LARGE_M:
        return "broadleaf_large"
    return "broadleaf_medium" if height >= BROADLEAF_MEDIUM_M else "broadleaf_small"


def tree_species_key(scientific_name):
    """Scientific name from the city inventory -> species key, or None when the genus has no key."""
    name = (scientific_name or "").strip().lower()
    if not name:
        return None
    return TREE_GENUS_KEYS.get(name.split()[0])
