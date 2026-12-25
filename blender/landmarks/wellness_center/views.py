"""Preview cameras: eye and target (grid u, v, height above baseY), lens in mm, sun (compass, elevation)."""
NAME, OSM_ID = "wellness_center", 411545037
AM = (110, 45)
VIEWS = {
    "photo_se": ((36.0, -44.0, 1.7), (11.0, -10.0, 7.0), 28, AM),           # like the architect's wide picture
    "corner": ((29.0, -40.0, 1.6), (10.0, -23.0, 7.2), 22, AM),             # like the picture of the glass corner
    "box": ((33.0, -23.0, 1.6), (12.0, -23.5, 5.6), 34, AM),
    "front": ((58.0, 2.0, 7.0), (14.0, 1.0, 6.0), 30, AM),                  # like the events page picture
    "entrance": ((30.0, 2.5, 1.65), (15.0, 6.2, 5.0), 24, AM),
    "door": ((22.0, 5.4, 1.65), (15.0, 6.6, 2.0), 24, AM),
    "cream": ((34.0, 24.0, 1.65), (15.0, 14.0, 6.0), 26, AM),
    "north": ((26.0, 50.0, 1.65), (2.0, 27.0, 6.0), 26, (70, 40)),
    "west": ((-42.0, 26.0, 5.0), (-14.0, -4.0, 6.0), 24, (240, 40)),
    "south": ((-16.0, -56.0, 1.65), (0.0, -28.0, 7.0), 26, (170, 45)),
    "high": ((62.0, -52.0, 44.0), (0.0, 0.0, 5.0), 32, (150, 45)),
    "south_door": ((18.5, -25.5, 1.65), (10.5, -22.0, 1.8), 24, AM),
    "far": ((75.0, -60.0, 1.7), (5.0, 0.0, 6.0), 45, AM),
}
