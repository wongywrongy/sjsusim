"""Tower Hall and Morris Dailey Auditorium (OSM way 25774628), built from an empty scene.

    node tools/blender.mjs blender/landmarks/tower_hall/build.py                 build, export, checks, dims.json
    node tools/blender.mjs blender/landmarks/tower_hall/build.py -- preview      the same, then Cycles CPU stills
    node tools/blender.mjs --gpu blender/landmarks/tower_hall/build.py -- optix  the same, then stills on the RTX 4090
    python blender/landmarks/tower_hall/build.py                                 geometry only, no Blender: counts

Writes  blender/landmarks/tower_hall/tower_hall.blend      (compressed, images linked, nothing packed)
        blender/landmarks/tower_hall/textures/*.png        (procedural, numpy; no photographs)
        blender/landmarks/tower_hall/dims.json             (floor levels, wall thickness, every door and window)
        blender/landmarks/tower_hall/override.json         (for data/overrides/buildings.json: model, collision)
        blender/landmarks/tower_hall/structure.json        (steps, landing, doorsteps, rails as data; terrain patches)
        public/models/landmarks/tower_hall.glb             full model
        public/models/landmarks/tower_hall_lod1.glb        far model
        .tmp/tower_hall/*.png                              preview stills (only with `preview` / `optix`)

GLB frame: meters, +Y up, -Z north, +X east, origin at the manifest anchor (footprint centroid, at baseY).
The same inputs give the same files. No lighting is baked; UV1 ("Lightmap") is a clean, non-overlapping layout
kept for a later occlusion and sky-visibility bake (never the sun).

Geometry lives in th_tower.py (the tower) and th_body.py (everything else); th_tex.py draws the tile atlas.
"""
import json
import math
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))   # <repo>/blender
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)
from lib import footprint, geo, paths, texgen  # noqa: E402  (no bpy: the geometry also runs in plain Python)
import flat_tiles  # noqa: E402

flat_tiles.install(geo.Mesh)

WAY = 25774628
NAME = "tower_hall"
B = footprint.building(WAY)
FRAME = B["frame"]
with open(os.path.join(paths.SHARED, "frame.json"), encoding="utf-8") as _f:
    Y0 = float(json.load(_f)["y0"]["navd88Meters"])               # NAVD88 of world y = 0 (26.33)
BASE_Y = float((B.get("manifest") or {}).get("baseY") or 0.0)      # world y of the GLB origin (manifest anchor)


# ====================================================================================================== PARAMS
# Every dimension of the model. Tags say where a number comes from:
#   LIDAR  measured in the 2020 county lidar (0.5 m cells): plan about +-0.3 m, heights about +-0.15 m
#   PHOTO  scaled from reference photographs against lidar-known edges: about +-0.15 m (look-only photos)
#   OSM    the OSM footprint or building:part outline
#   GUESS  no source: chosen to look right. These are the estimates listed in the report.
#
# Plan: grid frame of the building, origin at the manifest anchor. +u = "grid east" (compass 59 deg),
# +v = "grid north" (329 deg); the main front faces -u (239 deg, west-south-west). Lidar and photo positions
# were measured in a study grid that sat (0.03, 0.21) m off the published rasters: ul()/vl() add that once.
# Heights: model z = meters above the manifest baseY. Lidar heights were read above NAVD88 26.28 m (zl());
# west-front photo heights are above the lawn at the entrance steps (zw()).
SHIFT_U, SHIFT_V = 0.03, 0.21
STUDY_ZERO = 26.28
DZ = STUDY_ZERO - Y0 - BASE_Y
GRADE_W = 0.21            # TERRAIN: world y of the lawn at the foot of the entrance steps (public/data/terrain.bin)
BOTTOM = -0.60            # walls run this far below the origin: the ground around the building is -0.4 .. +0.3


class Dim(float):
    """A number that remembers where it came from."""
    def __new__(cls, value, tag):
        obj = float.__new__(cls, value)
        obj.tag = tag
        return obj


def ul(x): return Dim(x + SHIFT_U, "LIDAR")           # noqa: E704   plan u, lidar
def vl(x): return Dim(x + SHIFT_V, "LIDAR")           # noqa: E704   plan v, lidar
def zl(x): return Dim(x + DZ, "LIDAR")                # noqa: E704   height, lidar
def dl(x): return Dim(x, "LIDAR")                     # noqa: E704   size or slope, lidar
def up(x): return Dim(x + SHIFT_U, "PHOTO")           # noqa: E704
def vp(x): return Dim(x + SHIFT_V, "PHOTO")           # noqa: E704
def zp(x): return Dim(x + DZ, "PHOTO")                # noqa: E704   height on the tower, photo scaled on lidar
def zw(x): return Dim(x + GRADE_W - BASE_Y, "PHOTO")  # noqa: E704   height above the lawn at the entrance
def dp(x): return Dim(x, "PHOTO")                     # noqa: E704
def osm(x): return Dim(x, "OSM")                      # noqa: E704   already in the published frame
def gs(x): return Dim(x, "GUESS")                     # noqa: E704


# ---- tower: plan
T_W = ul(-22.75)          # west face, the panel between its two piers
T_E = ul(-12.88)          # east face (one flat plane, no piers)
T_S = vl(13.17)           # south face
T_N = vl(19.97)           # north face
T_RIDGE_U = ul(-17.76)    # the ridge runs along v
T_RIDGE_Z = zl(27.48)     # top of the tile at the ridge
T_SLOPE = dl(1.607)       # both roof slopes: 58.1 degrees
T_APEX_Z = zl(28.00)      # top of the gable copings (north and south gables)
T_GABLE_T = dl(0.50)      # gable wall thickness
# ---- tower: piers, horns, pinnacles (two piers on each of the west, north and south faces)
PIER_Z0 = zl(7.60)        # piers stand on the buttress shoulders
HORN_Z0 = zl(15.50)       # console ("horn") under the upper shaft
HORN_Z1 = zl(16.50)
PIN_Z = zl(20.75)         # underside of the pinnacle caps
PIN_TOP = zl(21.20)        # corner caps: 21.2 m in the lidar
WPIER_W = dl(1.25)        # west face piers: width, projection, projection of the upper shaft, horn tip
WPIER_OUT = dl(0.53)
WPIER_UP = dl(0.30)
WHORN_OUT = dl(1.22)
NPIER_WW = dl(1.10)       # north/south face piers: width at the west end, at the east end
NPIER_WE = dl(1.07)
NPIER_OUT = dl(0.60)
NPIER_UP = dl(0.45)
NHORN_OUT = dl(1.18)
# ---- tower: base buttresses
BUTT_Z1 = zl(6.45)        # top of the battered base, then a sloped shoulder up to PIER_Z0
BUTT_OUT_W = dl(1.45)     # projection at BUTT_Z1 on the west face
BUTT_OUT_NS = dl(1.38)    # ... on the north and south faces
BUTT_BATTER = dl(0.30)    # extra projection at the ground
BUTT_CORNER = dl(2.70)    # width of the corner masses at the two west corners
BUTT_E_W = dl(1.32)       # width of the north/south buttresses at the east end
# ---- tower: west face
PLINTH_Z = zp(1.05)       # brick and tile plinth
PLINTH_CAP = zp(1.40)     # its cream cap
BAY_SLIT_W = dp(0.72)     # three slit windows in the brick bay
BAY_PITCH = dp(1.49)
BAY_T1 = (zp(1.50), zp(3.76))      # lower tier of slits
BAY_PANEL = (zp(3.83), zp(5.89))   # patterned tile panels between the tiers
BAY_T2 = (zp(6.10), zp(8.16))      # upper tier: sill, springing of the flat-pointed head
BAY_APEX = zp(8.50)
BELT = (zp(4.47), zp(5.60))        # tile belt across the buttresses
BELT_TRI = zp(3.70)                # tip of the brick triangles hanging from it
ORIEL_OUT = dl(1.28)      # oriel balcony: projection from the wall
ORIEL_TOP = zl(18.40)
ORIEL_Z0 = zp(17.15)      # bottom of its parapet box
ORIEL_FOOT = zp(15.60)    # tip of the corbel under it
ORIEL_W = dp(3.50)        # overall width, width of the front face
ORIEL_FRONT = dp(2.70)
ODIA = (zp(17.10), zp(17.90))      # band of white diamonds either side of the oriel
TWIN_W = dp(0.53)         # twin round-arched windows above the oriel
TWIN_OFF = dp(0.48)
TWIN_SILL = zp(18.60)
TWIN_HEAD = zp(20.40)
TYMP_TOP = zp(21.25)      # brick tympanum with a round medallion
ULAT = (zp(18.70), zp(19.90))      # lattice band beside the twin windows, brick stripes on the shafts
HOOD_V0 = vl(14.20)       # eyebrow dormer hood over the oriel windows
HOOD_V1 = vl(19.00)
HOOD_OUT = dl(0.72)
HOOD_CREST = zp(22.30)    # front edge at the middle, at the ends
HOOD_END = zp(21.15)
HOOD_RISE = dl(0.20)      # slope of the hood back to the main roof (meets it at about 23.0 m: lidar)
# ---- tower: north and south gable faces
BAL_Z1 = zl(20.35)        # balcony parapet top
BAL_LEN = dl(5.00)
BAL_OUT = dl(0.80)
BAL_H = dp(1.00)          # parapet height
GWIN_W = dp(0.55)         # three round-arched windows behind the balcony
GWIN_PITCH = dp(0.86)
GWIN_HEAD = zp(21.45)
GSLIT = (zp(17.70), zp(18.70))     # three slots under the balcony
GSLIT_W = dp(0.16)
RAKE_BAND = (dp(0.45), dp(0.20))   # checker band along the rakes: inset, width
ESLIT = (gs(17.2 + DZ), gs(18.6 + DZ))   # east face: no photo; plain, three slots

# ---- west front: one wall plane from the tower to the south-west turret
FAC_U = ul(-19.30)
GF_AXIS = vl(-1.10)       # axis of the gable front and of the portal
GF_HALF = dl(6.93)        # half span of the gable roof at the eaves
GF_RIDGE_Z = zl(12.40)
GF_SLOPE = dl(0.29)
GF_VERGE_U = ul(-20.50)   # front edge of the gable roof (1.2 m in front of the wall)
GF_BACK_U = ul(-17.70)    # the roof is a false front this deep
LINK_EAVE_U = ul(-20.50)  # link bay between tower and gable front: tile roof facing west
LINK_EAVE_Z = zl(8.90)
LINK_SLOPE = dl(0.63)
DECK_Z = zl(11.20)        # flat roof behind the tile skirts
LANDING_Z = zw(0.90)      # entrance landing: five risers
STEPS_N = 5
STEP_RUN = dp(0.32)
LANDING_D = gs(2.20)      # landing depth in front of the wall
STEPS_W = dp(6.40)
PORTAL_W = dp(3.50)
PORTAL_JAMB = dp(1.40)    # springing above the landing
PORTAL_RINGS = (dp(0.22), dp(0.34), dp(0.13), dp(0.42), dp(0.30))   # brick, tile, brick, zigzag, brick
PORTAL_DEPTH = gs(0.45)   # the door screen stands this far behind the wall face (= WALL_T: clear of the lobby)
DOOR_W = dp(2.10)
DOOR_H = dp(2.25)
FIVE_PITCH = dp(1.61)     # five arched windows over the portal
FIVE_W = dp(0.94)
FIVE_SILL = zw(6.76)
FIVE_HEAD = zw(8.82)
FLANK_OFF = dp(5.93)      # brick-ringed arches either side of the portal
FLANK_R = dp(1.28)
FLANK_SPRING = zw(3.38)
FLANK_SILL = zw(2.80)
LWIN_V = (vp(9.96), vp(8.63), vp(7.30))   # link bay: three flat-pointed windows
LWIN_W = dp(0.80)
LWIN_Z = (zw(6.45), zw(7.80))
TBAL_V = (vp(6.45), vp(10.81))            # timber balcony under them
TBAL_FLOOR = zw(5.18)
TBAL_RAIL = zw(6.17)
TBAL_BRACKET = zw(4.75)
TBAL_OUT = gs(1.00)
GRILLE_V = (vp(10.14), vp(11.29))         # grilled pointed window under the balcony
GRILLE_Z = (zw(1.84), zw(3.83))
BODY_PLINTH = gs(0.90 + GRADE_W - BASE_Y)  # brick plinth of the body walls
# ---- south-west turret and the low block south of it
TUR_E = ul(-16.85)
TUR_S = vl(-9.75)
TUR_N = vl(-6.70)
TUR_EAVE_Z = zl(12.40)
TUR_RIDGE_Z = zl(13.95)
TUR_ROOF = (ul(-19.90), ul(-16.25), vl(-10.50), vl(-6.10))   # eave outline u0, u1, v0, v1
SWB_EAVE_U = ul(-20.05)   # lean-to: eave, wall, where its roof meets the wall behind
SWB_WALL_U = gs(-19.60 + SHIFT_U)
SWB_EAVE_Z = zl(4.65)
SWB_TOP_U = ul(-17.00)
SWB_TOP_Z = zl(5.90)
SWB_S = osm(-15.07)
PA_EAVE_U = ul(-16.90)    # the big west-facing tile slope behind the lean-to
PA_EAVE_Z = zl(7.35)
PA_SLOPE = dl(0.64)
PA_S = osm(-16.08)
# ---- south wing, north range (tile skirts around the flat deck)
SW_S_EAVE = vl(-20.85)
SW_S_WALL = vl(-19.65)
SW_EAVE_Z = zl(8.90)
SW_SLOPE = dl(0.60)
SW_W_WALL = ul(-13.35)
SW_W_EAVE = ul(-14.50)
SW_E_WALL = ul(-2.10)
SW_E_EAVE = ul(-1.00)
NR_N_EAVE = vl(20.45)
NR_N_WALL = vl(19.39)
NR_EAVE_Z = zl(9.00)
NR_SLOPE = dl(0.60)
NR_E_WALL = ul(-1.65)
NR_E_EAVE = ul(-0.60)
# ---- auditorium and its aisles
AUD_W = osm(-9.63)
AUD_E = osm(18.82)
AUD_S = osm(-11.07)
AUD_N = osm(9.03)
AUD_Z = zl(12.82)         # flat roof
AUD_PARAPET = zl(13.05)
VENT_U = (ul(-4.5), ul(4.5), ul(13.5))
VENT_V = vl(-2.3)
VENT_Z = zl(14.0)
# The map outline is the EDGE OF THE TILE ROOF here (30.2 m across); the flank walls stand about 2 m inside it
# under a deep eave (docs/modeling/tower-hall.md, "Three lines"). The inset is that note's estimate (+-1.5 m).
NA_EAVE = osm(14.24)
NA_WALL = gs(14.24 - 2.0)
NA_EAVE_Z = zl(9.87)       # the lidar roof plane, read at the outline
NA_SLOPE = dl(0.52)
SA_EAVE = osm(-15.97)
SA_WALL = gs(-15.97 + 2.0)
SA_EAVE_Z = zl(9.87)
SA_SLOPE = dl(0.54)
# flank bays (the note's interior-photo estimate, +-1.5 m): a tall round-arched window over an exit door
FLANK_WIN_U = (gs(15.95), gs(10.95), gs(5.95), gs(0.95))
FLANK_BUTT_U = (gs(18.45), gs(13.45), gs(8.45), gs(3.45), gs(-1.55))
FLANK_WIN_W = gs(2.20)
FLANK_WIN_Z = (gs(2.80), gs(7.00))
FLANK_DOOR = (gs(1.60), gs(2.30))     # width, height
DOOR_SILL = gs(0.09)                  # threshold of the doors at grade, model z (terrain outside them: -0.34..+0.20)
SWING_DOOR_SILL = gs(0.26)            # the south wing's east door stands on higher ground (terrain +0.20..+0.26)
STOOP = (gs(0.95), gs(0.32), gs(0.17))  # doorstep in front of each of them: depth, lower step's tread and riser
# TERRAIN: where the 1 m ground lies on or above a doorstep, the level it should have there (model z)
APRON_GROUND = {"door_saisle_1": 0.05, "door_stage_e": 0.03}
HVAC = ((-14.97, -9.97, 4.21, 6.21, 1.2), (-13.80, -12.20, -4.10, -2.50, 1.0))   # roof plant boxes: u0, u1, v0, v1, height
# ---- stage house, its lean-tos and the south-east turret
ST_E = ul(25.73)
ST_N = vl(5.90)
ST_S = vl(-8.20)
ST_EAVE_N = vl(6.45)
ST_EAVE_S = vl(-8.70)
ST_EAVE_Z = zl(8.70)
ST_RIDGE_Z = zl(12.60)
ST_CAP = (ul(20.6), ul(23.5), vl(-2.2), vl(-0.1), zl(13.2))
LN_EAVE = vl(9.30)
LN_WALL = vl(8.15)
LN_EAVE_Z = zl(3.75)
LN_SLOPE = dl(0.57)
LS_EAVE = vl(-11.50)
LS_WALL = vl(-10.35)
LS_EAVE_Z = zl(3.80)
LS_SLOPE = dl(0.50)
SET_U = (ul(18.40), ul(20.40))
SET_V = (vl(-10.20), vl(-7.35))
SET_EAVE_Z = zl(15.00)
SET_RIDGE_Z = zl(16.00)
SET_ROOF = (ul(17.90), ul(20.90), vl(-10.45), vl(-7.10))
# ---- for the interiors track (dims.json): nothing of the interior is modeled
WALL_T = gs(0.45)         # exterior wall thickness
INSIDE_Z = 9.90           # agreed with the Morris Dailey interior: no shell faces inside the hall below this level
FLOOR_1 = LANDING_Z       # main floor = the entrance landing
FLOOR_2 = Dim(TBAL_FLOOR, "PHOTO")   # upper floor = the floor of the timber balcony
EAVE_DROP = gs(0.10)      # soffit under the tile bed
TILE_PITCH = gs(0.24)     # barrel tile columns

PARAMS = {k: v for k, v in list(globals().items()) if k.isupper() and not k.startswith("_")
          and isinstance(v, (int, float, tuple)) and k not in ("WAY",)}
# ================================================================================================= end of PARAMS

# Base colours, compared with the reference photos in the game's own light (labs/campus, 13:00): sunlit brick reads
# #9f6658 .. #6d392c in the photos, the tile roof #d8a08d .. #df9b80, the stucco #737470 .. #8d8f8b.
# Agreed with the Morris Dailey interior (blender/interiors/morris_dailey/): the shell keeps out of these boxes
# (u0, u1, v0, v1, z0, z1), except the parts named below, which the interior hides by name.
INTERIOR_BOXES = ((AUD_W, AUD_E - 0.42, SA_WALL + WALL_T, NA_WALL - WALL_T, 0.0, INSIDE_Z),      # the hall
                  (FAC_U + WALL_T, AUD_W, -7.90, 6.10, 1.0, 9.6))                                # the lobby
ALLOWED_INSIDE = ("recess_entry_main", "door_main_L", "door_main_R")

# Albedo, judged in the game at 13:00 against the sunlit photographs (ratios roof : stucco : brick, not single pixels):
# the roof is a deeper, redder terracotta than the first guess and the stucco lighter than the brick-red trim suggests.
COLORS = {"stucco": "#a39f8f", "roof": "#a85a3c", "brick": "#84402f"}
# Clay tiles differ from one to the next and are browner than fresh orange: a wide set, and more spread per tile.
ROOF_COLORS = ("#a85a3c", "#9e5237", "#b46644", "#94492f", "#ae6243", "#a25b40", "#8a4630", "#bb7050")
ROOF_TONE, ROOF_WEATHER = 0.085, 0.15
BRICK_COLORS = ("#84402f", "#793829", "#8e4835", "#6d3127", "#874332")
FLAT = {"trim": "trim", "frame": "frame", "wood": "wood", "door": "door", "dark": "dark", "deck": "deck",
        "bronze": "bronze", "glass_s": "glass_s"}            # material name -> atlas swatch
TEX = os.path.join(HERE, "textures")
OUT_MODELS = paths.MODELS_LANDMARKS
PREVIEW = os.path.dirname(paths.scratch("tower_hall", "x"))


def P():
    """All parameters as one namespace for the geometry modules, plus the derived levels they share."""
    p = types.SimpleNamespace(**PARAMS)
    p.BOTTOM, p.FRAME, p.DZ = BOTTOM, FRAME, DZ
    p.T_EAVE_W = T_RIDGE_Z - T_SLOPE * (T_RIDGE_U - T_W)      # top of tile where the west slope meets the wall plane
    p.T_EAVE_E = T_RIDGE_Z - T_SLOPE * (T_E - T_RIDGE_U)
    p.GRADE_Z = GRADE_W - BASE_Y                              # the lawn at the entrance, in model z
    p.ROOF_TEX = (16 * TILE_PITCH, 12 * 0.33)                 # size of the roof texture: 16 tile columns, 12 courses
    p.BRICK_TEX = (16 * (0.194 + 0.0095), 48 * (0.057 + 0.0095))
    return p


def make_mesh(lod):
    """The whole building as one geo.Mesh (plus door and entrance glass parts at LOD 0)."""
    import th_body
    import th_geo
    import th_tower
    p = P()
    m = geo.Mesh(NAME if lod == 0 else "%s_lod%d" % (NAME, lod), lod)
    th_tower.build(m, p)
    th_body.build(m, p)
    flat = dict(FLAT)
    if lod > 0:
        flat["glass"] = "glass_s"        # far model: glass is a swatch too (4 draw calls)
    th_geo.swatches(m, flat)
    if lod == 0 and "glass" in m._slot:
        # window glass as its own object, so the game can keep it from casting shadows
        g = m._slot["glass"]
        m.parts.append({"name": NAME + "_glass", "origin": (0.0, 0.0, 0.0)})
        k = len(m.parts) - 1
        for fi in range(len(m.faces)):
            if m.fmat[fi] == g and m.fpart[fi] == 0:
                m.fpart[fi] = k
    return m


# ------------------------------------------------------------------------------------------------- textures
def texture_sets():
    """Write the PNGs (only when their bytes change) and return {name: files} for LOD 0 and LOD 1."""
    import th_tex
    sets0, sets1 = {}, {}
    gens = {
        "stucco": lambda: texgen.stucco(1024, meters=5.0, color=COLORS["stucco"], seed=1, dash=0.75, mottle=0.035,
                                        relief=0.0045),
        "brick": lambda: texgen.brick(1024, seed=2, colors=BRICK_COLORS, tone=0.06),
        "roof": lambda: texgen.barrel_tile(1024, cols=16, rows=12, pitch=TILE_PITCH, seed=3, profile=1.0,
                                             colors=ROOF_COLORS, tone=ROOF_TONE, weather=ROOF_WEATHER),
        "trim": lambda: th_tex.band_atlas(1024),
    }
    for name, gen in gens.items():
        ts = gen()
        small = th_tex.half(ts)
        if name == "stucco" or name == "brick":
            sets0[name] = texgen.save_set(ts, TEX, name, normal=True)
        elif name == "roof":
            f = texgen.save_set(ts, TEX, name, normal=False)
            f["normal"] = texgen.write_png(os.path.join(TEX, "roof_normal.png"), small.normal())
            sets0[name] = f
        else:
            f = texgen.save_set(ts, TEX, name, normal=False)
            f["normal"] = texgen.write_png(os.path.join(TEX, "trim_normal.png"), small.normal())
            f["orm"] = texgen.write_png(os.path.join(TEX, "trim_orm.png"), small.orm())
            sets0[name] = f
        if name == "roof":   # the far model's roofs are flat planes: its texture carries the barrel shape
            small = th_tex.half(texgen.barrel_tile(1024, cols=16, rows=12, pitch=TILE_PITCH, seed=3, profile=1.0,
                                                  colors=ROOF_COLORS, tone=ROOF_TONE, weather=ROOF_WEATHER))
        f1 = texgen.save_set(small, TEX, name + "_lod1", normal=(name == "roof"), orm=(name == "trim"))
        sets1[name] = f1
    return sets0, sets1


def libraries():
    """Blender materials for both models. Returns ({name: material}, tex_scale) per LOD."""
    from lib import mats
    sets0, sets1 = texture_sets()
    m0 = {n: mats.from_set(n, sets0[n]) for n in ("stucco", "brick", "roof", "trim")}
    m0["glass"] = mats.glass("glass")
    m1 = {n: mats.from_set(n + "_lod1", sets1[n]) for n in ("stucco", "brick", "roof", "trim")}
    scale = {n: tuple(sets0[n]["meters"]) for n in sets0}
    return (m0, scale), (m1, scale)


# --------------------------------------------------------------------------------------------------- outputs
def write_dims(mesh):
    """dims.json for the interiors track: levels, wall thickness, every opening, the separately named parts."""
    ops = geo.openings_report(mesh, FRAME)
    ids = [o["id"] for o in ops]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise RuntimeError("duplicate opening ids: %s" % dup)
    c, s = FRAME.c, FRAME.s
    parts = []
    for part in mesh.parts[1:]:
        o = part["origin"]
        X, Y = o[0] * c - o[1] * s, o[0] * s + o[1] * c
        gx, gz = FRAME.blender_to_game(X, Y)
        parts.append({"name": part["name"], "local": [round(X, 3), round(o[2], 3), round(-Y, 3)],
                      "world": [round(gx, 3), round(o[2] + BASE_Y, 3), round(gz, 3)]})
    for o in ops:
        o["world"][1] = round(o["world"][1] + BASE_Y, 3)
    out = {
        "building": "w%d" % WAY,
        "about": "Tower Hall / Morris Dailey Auditorium exterior, for interiors. Meters. 'local' = the GLB's own "
                 "frame (origin at the manifest anchor, +x east, +y up, +z south); 'world' = game coordinates. "
                 "bearing_out = compass degrees you face walking out through an opening. Nothing inside is modeled.",
        "anchor": [round(B["anchor"][0], 3), round(BASE_Y, 3), round(B["anchor"][1], 3)],
        "gridAngleDeg": round(math.degrees(B["theta"]), 4),
        "levels": {
            "ground_at_entrance_y": {"local": round(GRADE_W - BASE_Y, 3), "source": "TERRAIN"},
            "main_floor_y": {"local": round(FLOOR_1, 3), "source": "PHOTO (entrance landing, five risers)"},
            "upper_floor_y": {"local": round(FLOOR_2, 3), "source": "PHOTO (floor of the timber balcony): estimate"},
            "lobby_roof_y": {"local": round(DECK_Z, 3), "source": "LIDAR"},
            "auditorium_roof_y": {"local": round(AUD_Z, 3), "source": "LIDAR"},
            "stage_ridge_y": {"local": round(ST_RIDGE_Z, 3), "source": "LIDAR"},
            "tower_ridge_y": {"local": round(T_RIDGE_Z, 3), "source": "LIDAR"},
        },
        "wallThickness": {"exterior": round(WALL_T, 3), "source": "GUESS"},
        "entrance": {"recessDepth": round(PORTAL_DEPTH, 3), "source": "GUESS",
                     "note": "door_* leaves turn about their own origin (the hinge); glass_entry_* and recess_entry_main "
                             "can be hidden. Only the main portal has separate leaves; other doors are part of the shell."},
        "parts": parts,
        "openings": ops,
    }
    path = os.path.join(HERE, "dims.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    return path, len(ops)


def wall_outline():
    """The ground-level outline of the walls for collision, grid frame: the walls and the tower's battered base,
    not the eaves. It steps in at the main doorway as far as the door leaves. The cheek walls of the entrance steps
    and the flank buttresses are separate rings, noted by the code that builds them (collision_rings())."""
    bw, bn = BUTT_OUT_W + BUTT_BATTER, BUTT_OUT_NS + BUTT_BATTER
    uw, ui = T_W - bw, T_W - BUTT_OUT_W + BUTT_CORNER
    vn, vs = T_N + bn, T_S - bn
    vni, vsi = T_N + BUTT_OUT_NS - BUTT_CORNER, T_S - BUTT_OUT_NS + BUTT_CORNER
    pa = PA_EAVE_U + 0.05
    main = [(uw, vs), (uw, vsi), (T_W, vsi), (T_W, vni), (uw, vni), (uw, vn), (ui, vn), (ui, T_N),
            (T_E - BUTT_E_W, T_N), (T_E - BUTT_E_W, vn), (T_E, vn), (T_E, NR_N_WALL), (NR_E_WALL, NR_N_WALL),
            (NR_E_WALL, NA_WALL), (AUD_E, NA_WALL), (AUD_E, LN_WALL), (ST_E, LN_WALL), (ST_E, LS_WALL), (AUD_E, LS_WALL),
            (AUD_E, SA_WALL), (SW_E_WALL, SA_WALL), (SW_E_WALL, SW_S_WALL), (SW_W_WALL, SW_S_WALL), (SW_W_WALL, PA_S),
            (pa, PA_S), (pa, SWB_S), (SWB_WALL_U, SWB_S), (SWB_WALL_U, TUR_S), (FAC_U, TUR_S),
            (FAC_U, GF_AXIS - PORTAL_W / 2.0), (FAC_U + PORTAL_DEPTH - 0.05, GF_AXIS - PORTAL_W / 2.0),
            (FAC_U + PORTAL_DEPTH - 0.05, GF_AXIS + PORTAL_W / 2.0), (FAC_U, GF_AXIS + PORTAL_W / 2.0),
            (FAC_U, T_S), (ui, T_S), (ui, vs)]
    return [main]


def collision_rings(mesh):
    """Every outline a body cannot enter, grid frame: the walls, then the cheek walls and buttresses with their
    heights (model z): [(ring, lo, hi)]. The steps, the landing and the doorsteps stay walkable (structure.json)."""
    st = mesh.__dict__.get("th_structure") or {"blocks": []}
    top = max(v[2] for v in mesh.verts)
    return [(wall_outline()[0], BOTTOM, top)] + [(b["ring"], b["lo"], b["hi"]) for b in st["blocks"]]


def write_override(mesh):
    """override.json in the format of data/overrides/buildings.json, for the lead to merge."""
    polys = [[[round(c, 3) for c in FRAME.grid_to_game(u, v)] for u, v in ring] for ring, _lo, _hi in collision_rings(mesh)]
    out = {"w%d" % WAY: {
        "baseY": round(BASE_Y, 3),
        "model": {"path": "models/landmarks/%s.glb" % NAME, "lod1Path": "models/landmarks/%s_lod1.glb" % NAME},
        "collision": {"type": "polygons", "polygons": polys},
    }}
    path = os.path.join(HERE, "override.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    return path


def write_structure(mesh):
    """structure.json: what a body can stand on or bumps into outdoors, in the format of `Structure` in
    shared/types.ts (world meters), plus `terrain` patches where the 1 m ground lies over a doorstep.
    The blocks repeat the collision outline of override.json with heights; if the game uses blocks, they replace it."""
    st = mesh.__dict__.get("th_structure") or {"floors": [], "walls": [], "blocks": [], "aprons": []}

    def W(q):
        return [round(c, 3) for c in FRAME.grid_to_game(q[0], q[1])]

    def Y(z):
        return round(z + BASE_Y, 3)

    floors = []
    for f in st["floors"]:
        item = {"id": f["id"], "ring": [W(q) for q in f["ring"]]}
        if "slope" in f:
            a, za, b, zb = f["slope"]
            item["slope"] = W(a) + [Y(za)] + W(b) + [Y(zb)]
            item["riser"] = round(f["riser"], 3)
        else:
            item["y"] = Y(f["y"])
        floors.append(item)
    walls = [W(w["a"]) + W(w["b"]) + [Y(w["lo"]), Y(w["hi"])] for w in st["walls"]]
    blocks = [{"ring": [W(q) for q in ring], "lo": Y(lo), "hi": Y(hi)} for ring, lo, hi in collision_rings(mesh)]
    terrain = []
    for a in st["aprons"]:
        if a["id"] in APRON_GROUND:
            terrain.append({"name": "ground in front of " + a["id"], "ring": [W(q) for q in a["ring"]],
                            "y": Y(APRON_GROUND[a["id"]])})
    assert len(terrain) == len(APRON_GROUND), "a door named in APRON_GROUND has no doorstep"
    ids = [f["id"] for f in floors]
    assert len(set(ids)) == len(ids), "two floors share an id"
    out = {"building": "w%d" % WAY, "floors": floors, "walls": walls, "blocks": blocks, "terrain": terrain}
    path = os.path.join(HERE, "structure.json")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    return path, out


def _clip(poly, axis, value, keep_above):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia = (a[axis] >= value) if keep_above else (a[axis] <= value)
        ib = (b[axis] >= value) if keep_above else (b[axis] <= value)
        if ia:
            out.append(a)
        if ia != ib:
            t = (value - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(3)))
    return out


def interior_clash(m, eps=0.02):
    """Faces of the shell that reach into the interior's rooms: [(part, material, area m2, centre)]."""
    bad = []
    for fi, f in enumerate(m.faces):
        part = m.parts[m.fpart[fi]]["name"]
        if part in ALLOWED_INSIDE:
            continue
        pts = [m.verts[i] for i in f]
        for b in INTERIOR_BOXES:
            poly = pts
            for axis in range(3):
                poly = _clip(poly, axis, b[2 * axis] + eps, True)
                poly = _clip(poly, axis, b[2 * axis + 1] - eps, False) if len(poly) >= 3 else poly
                if len(poly) < 3:
                    break
            if len(poly) >= 3:
                nrm = geo.newell(poly)
                area = 0.5 * math.sqrt(sum(c * c for c in nrm))
                if area > 1e-4:
                    ctr = [round(sum(q[k] for q in poly) / len(poly), 2) for k in range(3)]
                    bad.append((part, m.mats[m.fmat[fi]], round(area, 3), ctr))
    return bad


def report_clash(m):
    bad = interior_clash(m)
    print("[check] interior clearance (%s): %d faces inside the hall or the lobby%s"
          % (m.name, len(bad), "" if bad else ": PASS"))
    for row in sorted(bad, key=lambda r: -r[2])[:12]:
        print("        ", row)
    return not bad


def estimates():
    """The GUESS parameters, for the report."""
    out = []
    for k, v in sorted(PARAMS.items()):
        vals = v if isinstance(v, tuple) else (v,)
        if any(getattr(x, "tag", "") == "GUESS" for x in vals):
            out.append(k)
    return out


def dry_run():
    """Plain Python: build both meshes and print what they cost. No files are written."""
    for lod in (0, 1):
        m = make_mesh(lod)
        info = m.finish({})
        zs = [v[2] for v in m.verts]
        us = [v[0] for v in m.verts]
        vs = [v[1] for v in m.verts]
        print("[dry] lod%d: %d triangles, %d faces, %d verts, materials %s, parts %s, skipped %d"
              % (lod, m.tri_count(), len(m.faces), len(m.verts), m.mats, [q["name"] for q in m.parts[1:]], m.skipped))
        print("[dry]       u %.2f..%.2f  v %.2f..%.2f  z %.2f..%.2f  lightmap %s" % (min(us), max(us), min(vs), max(vs), min(zs), max(zs), info))
        report_clash(m)
        if lod == 0:
            ops = geo.openings_report(m, FRAME)
            kinds = {}
            for o in ops:
                kinds[o["type"]] = kinds.get(o["type"], 0) + 1
            print("[dry]       openings:", kinds)
            st = m.__dict__.get("th_structure") or {}
            print("[dry]       structure:", {k: len(v) for k, v in st.items()})
    print("[dry] estimates (GUESS):", ", ".join(estimates()))


def main():
    import bpy  # noqa: F401
    from lib import gltf, render, scene
    args = paths.script_args()
    scene.reset()
    (m0, scale), (m1, _) = libraries()
    coll = scene.collection("model")
    meshes, groups = [], []
    for lod, materials in ((0, m0), (1, m1)):
        mesh = make_mesh(lod)
        mesh.to_object(FRAME, materials, coll, tex_scale=scale)
        print("[build] %s: %d triangles, %d faces, lightmap %s, skipped %d degenerate faces"
              % (mesh.name, mesh.tri_count(), len(mesh.faces), mesh.lightmap, mesh.skipped))
        meshes.append(mesh)
        groups.append(list(mesh.objects))
        ok_inside = report_clash(mesh)
    for o in groups[1]:
        o.hide_render = True
        o.hide_viewport = True
    dims, n_ops = write_dims(meshes[0])
    print("[build] wrote %s (%d openings, %d parts)" % (paths.rel(dims), n_ops, len(meshes[0].parts) - 1))
    print("[build] wrote %s" % paths.rel(write_override(meshes[0])))
    spath, st = write_structure(meshes[0])
    print("[build] wrote %s (%d floors, %d rails, %d blocks, %d terrain patches)"
          % (paths.rel(spath), len(st["floors"]), len(st["walls"]), len(st["blocks"]), len(st["terrain"])))
    blend = os.path.join(HERE, NAME + ".blend")
    print("[build] saved %s (%.2f MB)" % (paths.rel(blend), scene.save_blend(blend) / 1048576))
    budgets = {0: (200000, 6.0, 12, 45.0), 1: (15000, 1.0, 4, 12.0)}
    ok = True
    for lod, group in enumerate(groups):
        for o in group:
            o.hide_viewport = False
        path = os.path.join(OUT_MODELS, NAME + (".glb" if lod == 0 else "_lod1.glb"))
        gltf.export_glb(path, group, image_quality=82 if lod == 0 else 75)
        rep = gltf.inspect(path)
        print(gltf.summary(rep))
        diff = gltf.check_bbox(rep, gltf.expected_game_bbox(group))
        over = gltf.check_uv(rep)
        tri, mb, draws, tex = budgets[lod]
        size = os.path.getsize(path) / 1e6
        line = ("[build] %s: %d triangles (limit %d), %.2f MB (limit %.0f), %d draws (limit %d), textures %.1f MB "
                "(limit %.0f), bbox difference %.4f m, lightmap overlap %.4f%%"
                % (os.path.basename(path), rep["triangles"], tri, size, mb, rep["primitives"], draws,
                   rep["textureMemoryMB"], tex, diff, over * 100))
        print(line)
        if rep["triangles"] > tri or size > mb or rep["primitives"] > draws or rep["textureMemoryMB"] > tex:
            ok = False
            print("[build] OVER BUDGET: " + os.path.basename(path))
    print("[build] estimates (GUESS):", ", ".join(estimates()))
    if "preview" in args or "optix" in args:
        import th_preview
        th_preview.stills(groups[0], P(), mode="gpu" if "optix" in args else "cpu", out=PREVIEW, args=args)
    print("[build] DONE" + ("" if ok else " (over budget, see above)"))


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        _blender = True
    except ImportError:
        _blender = False
    if _blender:
        main()
    else:
        dry_run()
