"""Preview cameras of Uchida Hall: eye, target (grid u, v, height above baseY), lens in mm, sun (compass, elevation)."""
VIEWS = {
    "porch": ((-46.5, -14.5, 1.65), (-33.0, -19.0, 4.0), 24, (250, 45)),             # like the 2014 photo of the street entrance
    "street": ((-62.0, 12.0, 1.7), (-33.0, -6.0, 5.0), 26, (240, 42)),
    "lobby": ((2.0, 51.0, 1.7), (1.0, 26.0, 5.2), 24, (30, 48)),                     # like the 2014 photo of the glass lobby
    "south": ((-31.0, -56.0, 1.7), (-16.0, -30.0, 5.5), 28, (200, 40)),              # like the photo of the south wing
    "corner_nw": ((-60.0, 72.0, 1.7), (-24.0, 28.0, 5.5), 38, (300, 30)),            # like the 2016 street photo
    "annex": ((6.0, -55.0, 1.7), (24.0, -24.0, 4.2), 26, (200, 42)),                 # like the photo of the lawn side
    "sign": ((27.0, -41.0, 1.7), (26.0, -26.0, 4.4), 28, (180, 40)),
    "north_gable": ((-15.5, 62.0, 1.7), (-15.4, 44.0, 5.0), 30, (330, 40)),
    "nw_porch": ((-37.0, 33.0, 1.65), (-29.0, 20.0, 3.2), 26, (330, 40)),
    "east": ((74.0, 14.0, 1.7), (40.0, -8.0, 4.0), 28, (110, 35)),
    "terrace": ((40.0, 52.0, 1.7), (18.0, 24.0, 4.0), 28, (20, 40)),
    "link": ((8.5, -38.0, 1.65), (8.0, -24.0, 2.6), 28, (190, 42)),
    "high_sw": ((-70.0, -70.0, 48.0), (-4.0, -2.0, 4.0), 32, (215, 48)),
    "high_ne": ((60.0, 78.0, 46.0), (2.0, 2.0, 4.0), 32, (40, 48)),
    "far": ((-95.0, -60.0, 2.0), (-20.0, -5.0, 6.0), 42, (240, 42)),
}
REVIEW = ["porch", "street", "lobby", "south", "corner_nw", "annex", "north_gable", "east", "high_sw"]
PATCHES = [(-60, -33.6, -21.8, -17), (-60, -44, -80, 80), (-3.0, 9.0, 26, 60), (7.5, 12.5, -60, -24), (-80, 80, 47, 52)]      # paved strips: u0, u1, v0, v1
EXPOSURE = -3.55            # a white building
