"""Preview cameras of the Hammer Theatre: eye, target (block grid u, v, z above baseY), lens in mm, sun (compass, elevation)."""
import math

NAME, OSM_ID, ANGLE = "hammer_theatre", 26174501, math.radians(18.43)
EXTRA = []
PM, AM, SO = (235, 45), (120, 45), (185, 50)
VIEWS = {
    "photo_plaza": ((-51.0, -22.7, 2.1), (-20.0, -9.5, 13.0), 24, PM),     # solved camera of photo 03
    "photo_lot": ((-52.5, 49.6, 2.4), (-16.0, 6.5, 13.5), 34, PM),         # solved camera of photo 01
    "photo_paseo": ((-31.0, -30.0, 2.1), (-16.0, -26.0, 9.0), 20, PM),
    "entrance": ((-34.0, -17.5, 2.05), (-20.0, -19.5, 6.0), 20, PM),
    "lobby": ((-26.5, -26.0, 2.05), (-19.0, -20.0, 2.6), 20, PM),
    "wall": ((-32.0, -4.0, 2.0), (-23.9, -9.5, 3.0), 20, PM),
    "steps": ((36.0, -30.0, 1.4), (24.0, -15.0, 3.4), 22, SO),
    "street": ((43.0, -38.0, 1.4), (20.0, 2.0, 8.0), 24, AM),
    "street_n": ((37.0, 34.0, 1.4), (18.0, 10.0, 6.0), 24, AM),
    "restaurant": ((-39.0, 27.0, 1.6), (-22.0, 16.0, 6.0), 22, PM),
    "above_wall": ((-37.0, 2.0, 16.0), (-24.0, -1.0, 5.0), 40, PM),
    "high": ((-62.0, -52.0, 52.0), (-2.0, -2.0, 6.0), 34, PM),
    "high_e": ((62.0, -48.0, 48.0), (4.0, -2.0, 6.0), 34, AM),
}
