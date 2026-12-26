"""What is known about the inside of the King Library, and what is not. Numbers that belong to the outside (frame, floor
heights, doors, windows, glass fronts, ground around it) are read from the exterior model's dims.json, never copied.

Plan axes: u along the tall slabs towards the campus, v towards San Fernando Street, metres. Heights are world Y.
Marks: [out] exterior model, [photo] read off a public photo by eye, [text] library or booking pages, [guess] nobody knows.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
with open(os.path.join(ROOT, "blender", "landmarks", "king_library", "dims.json"), encoding="utf-8") as f:
    X = json.load(f)
with open(os.path.join(ROOT, "data", "overrides", "buildings.json"), encoding="utf-8") as f:
    COLLISION = json.load(f)["w25774796"]["collision"]["polygons"]

ID, NAME, SLUG = X["id"], X["name"], "king_library"
FRAME = X["frame"]
LEVELS = [(l["id"], l["name"], l["h"]) for l in X["levels"]]
H = {l["id"]: l["h"] for l in X["levels"]}                                  # [out]
SLAB = X["floorThickness"]                                                 # [guess] 0.75, slab and ceiling void together
CEIL = 3.65                                                                # storey 4.4 less the slab
OUTLINE = {k: [tuple(p) for p in v] for k, v in X["outlines"].items()}
WALL = X["walls"]["thickness"]

# The middle strip between the two slabs: the public spine below, the atrium and the light court above. [out]
SW, NE = -5.42, 2.89
# Columns stand 9.8 m apart in rows just behind the edges of that strip. [photo, lidar for the bay under the skylight]
COLS = [-33.7, -23.9, -14.1, -4.3, 5.5, 15.3, 25.1, 34.9]
ROW_SW, ROW_NE = SW - 0.38, NE + 0.38
ROW_SW2, ROW_NE2 = -15.9, 13.3                                             # [guess] the second row, half way through each slab

# The atrium: two bays. The western one ends under floor 5, the eastern one under the sloped skylight. [photo]
VOID_W, VOID_E = -4.3, 15.3
COURT = (X["openings"]["atrium"]["lightCourt"][0][0], X["openings"]["atrium"]["lightCourt"][1][0])     # open air above the lower roofs, up to floor 8 [out]
VOID_M = COURT[0]
SKY = X["openings"]["atrium"]["roof"][0]                                   # the sloped glass roof [out, from lidar]
LOWROOF = X["openings"]["atrium"]["roof"][2]["u"][0]                       # the roof steps down here from 23.7 to 19.2 [out]

# Escalators: three storeys in pairs behind the north-east columns, one above the other, all rising towards the campus. [photo]
ESC_V = (4.98, 6.56)                                                       # middle of the two lanes [guess]
ESC_TOP = 15.7                                                             # where each one ends on the floor above [photo: beside the column at 15.3]
ESC = [("1", "2"), ("2", "3"), ("3", "4")]

# Lifts: the glass wall behind the escalators [photo]; the shaft is where the roof has a lift room [lidar].
LIFT_WALL_V, LIFT_U0, LIFT_U1, LIFT_BACK = 10.0, 3.6, 18.6, 16.0
# The open-well stair [photo]; its place is a guess, beside the lifts.
STAIR = (-12.4, 10.0, -5.6, 16.8)
STAIR_W = 1.8

# Closed blocks behind shut doors: plant, toilets, staff stairs. Under roof boxes and small windows. [guess]
# Those at an outer wall end inside its thickness: a few centimetres more and they show outside, black, in front of the facade.
CORES = {
    "a": (24.9, -25.95, 33.0, -17.2),
    "b": (-24.6, -25.95, -18.6, -20.8),
    "c": (19.6, 17.4, 28.6, 23.65),
    "d": (-31.0, 17.8, -26.4, 23.9),
}

# Ground floor heights: thresholds differ by the door, so the floor falls a few centimetres to each end. [out]
CITY_H, CAMPUS_H, CAFE_H = -0.46, -0.24, -0.55
SLOPES = [(-38.0, CITY_H), (-30.0, H["1"]), (28.0, H["1"]), (38.0, CAMPUS_H)]

# Which facts are guesses, for the file beside the data (king_library_sources.json).
APPROXIMATE = {
    "1": "spine, columns, atrium, escalators, desks from photos; rooms on both sides placed by guess from the library's own list of ground-floor services",
    "2": "atrium edge and campus-end rooms from photos; the rest of the plan is a guess",
    "3": "repeats floor 2's plan",
    "4": "atrium edge from photos; study floor by its description",
    "5": "atrium edge from photos; corridor with display cases from a photo, its place is a guess",
    "6": "stack floor from photos of floors 6 to 8; plan is a guess",
    "7": "repeats floor 6",
    "8": "reading room and glass corner measured from a 2024 tour video, their place from lidar; study rooms look like the filmed one, their place is a guess; the rest repeats floor 6",
}


def ground_h(u):
    """Height of the ground floor at u."""
    p = SLOPES
    if u <= p[0][0]:
        return p[0][1]
    for (a, ha), (b, hb) in zip(p, p[1:]):
        if u <= b:
            return ha + (hb - ha) * (u - a) / (b - a)
    return p[-1][1]
