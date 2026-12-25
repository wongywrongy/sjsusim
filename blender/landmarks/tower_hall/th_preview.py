"""Tower Hall preview stills: fixed cameras at the viewpoints of the reference photographs, one contact sheet.

Called by build.py (`-- preview` = Cycles CPU, `-- optix` = the RTX 4090 under the GPU lock). Pictures go to
.tmp/tower_hall/. Pick views with `views=front_lawn,entrance`.
"""
import os

from lib import render

# name: (eye (u, v, height above the lawn), target (u, v, z), lens mm). Grid frame of the building.
VIEWS = {
    "front_lawn": ((-74.0, 3.0, 1.7), (-19.0, 3.0, 10.5), 24.0),        # the whole west front from the lawn
    "nw_classic": ((-58.0, 50.0, 1.7), (-15.0, 6.0, 10.5), 28.0),       # the postcard view
    "tower_west": ((-60.0, 16.8, 1.7), (-22.0, 16.8, 14.5), 35.0),      # tower square-on
    "gable_front": ((-47.0, -0.9, 1.7), (-19.0, -0.9, 6.0), 30.0),      # gable front and portal square-on
    "southwest": ((-52.0, -42.0, 1.7), (-10.0, -2.0, 8.0), 28.0),
    "south_flank": ((6.0, -64.0, 1.7), (3.0, -12.0, 7.0), 24.0),
    "north_side": ((-8.0, 68.0, 1.7), (-6.0, 14.0, 9.0), 24.0),
    "east_rear": ((74.0, -2.0, 1.7), (20.0, -1.0, 7.0), 24.0),
    "tower_top": ((-52.0, 42.0, 12.0), (-18.5, 17.2, 21.5), 70.0),      # close-up of the tower top
    "entrance": ((-29.5, -3.6, 1.7), (-19.5, -0.9, 3.1), 28.0),         # the portal at eye height
    "aerial_sw": ((-62.0, -52.0, 46.0), (0.0, 0.0, 6.0), 30.0),
    "aerial_ne": ((62.0, 56.0, 46.0), (2.0, 0.0, 6.0), 30.0),
}


# render.still() defaults to AgX at -3.0 stops. AgX bleaches sunlit terracotta to salmon and the stucco to white, which
# is not what the game shows (it tone-maps with a filmic curve and keeps the hue). The standard transform, a little
# darker, is the nearer match, so colours can be judged in these stills too.
VIEW = "Standard"
EXPOSURE = -4.15


def stills(objs, p, mode="cpu", out=".", args=(), prefix="th_"):
    fr = p.FRAME
    c, s = fr.c, fr.s

    def G(q, dz=0.0):
        return (q[0] * c - q[1] * s, q[0] * s + q[1] * c, q[2] + dz)

    pick = None
    for a in args:
        if a.startswith("views="):
            pick = [x for x in a[6:].split(",") if x]
    render.sky(sun_elevation=38.0, sun_azimuth=232.0)
    render.ground(z=-0.02)
    cams = {}
    for name, (eye, target, lens) in VIEWS.items():
        if pick and name not in pick:
            continue
        cams[name] = render.camera(name, G(eye, p.GRADE_Z if eye[2] < 3.0 else 0.0), G(target), lens=lens)
    files, names = render.stills(out, cams, mode=mode, prefix=prefix, exposure=EXPOSURE, view=VIEW)
    if len(files) > 1:
        render.sheet(files, os.path.join(out, prefix + "sheet.jpg"), labels=names, cols=3,
                     title="Tower Hall preview (%s)" % mode)
    return files
