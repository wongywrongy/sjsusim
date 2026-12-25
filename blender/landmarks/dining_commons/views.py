"""Preview cameras of the Dining Commons: eye, target (grid u, v, z above baseY), lens in mm, sun (compass, elevation)."""
NAME, OSM_ID, ANGLE = "dining_commons", 25774754, None
EXTRA = [("dining_commons_bridge", "w1020998411")]
PM, AM = (230, 40), (130, 45)
VIEWS = {
    "photo_se": ((76.0, -66.0, 2.6), (24.0, -18.0, 5.5), 70, AM),          # the 2024 picture's corner
    "front": ((-52.0, 14.0, 3.0), (-21.0, -1.0, 5.0), 26, PM),
    "stair": ((-36.0, 1.5, 3.0), (-20.0, 0.0, 5.0), 24, PM),
    "doors": ((-22.0, 1.0, 5.65), (-18.0, 0.0, 5.7), 20, PM),
    "balcony": ((-19.6, 14.0, 5.65), (-19.4, -20.0, 5.6), 24, PM),
    "south": ((-30.0, -52.0, 3.0), (-2.0, -26.0, 4.5), 26, (190, 45)),
    "pool": ((-14.0, 44.0, 2.4), (2.0, 27.0, 4.5), 24, (300, 35)),
    "yard": ((29.0, 24.0, 0.9), (20.0, 2.0, 3.0), 22, AM),
    "bridge": ((27.0, -24.0, 1.0), (25.0, 2.0, 4.0), 26, AM),
    "high": ((-62.0, -58.0, 40.0), (0.0, 0.0, 4.0), 34, PM),
}
