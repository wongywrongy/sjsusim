"""Colours of the building (linear vertex colours) and the register of doors and glazed fronts for dims.json."""
from kit import lin, on

# tints of the neutral textures planks, conc and stone (the stone texture carries its own colour, so its tint is near white)
METAL = on("#a4a8b0")                   # flat horizontal panels
METAL_N = on("#a4a7ae")
METAL_E = on("#83858e")
DARK = on("#6d6c72")                    # vertical boards on the pool side
RIB = lin("#a2a7b0")                    # ribbed siding of the light box, and the shadow under each rib
RIB_D = lin("#5d6169")
FOLD = on("#e6e2dc")                    # white fold of the entrance
SOFFIT = on("#e2dcd2")
STONE = (0.97, 0.97, 0.97)
CREAM = on("#e4dfd2")                   # precast walls of the ground floor on the pool side
WHITEWALL = on("#e9e7e1")
ROOF = on("#cfcfcc")
ROOF_D = on("#b9b9b6")
DECK = on("#bab09f")
PAVER = on("#a39a90")
CURB = on("#d9d5cb")
UNIT = on("#bdbdb8")
SOIL = on("#7a6750")

# fittings: plain colours
BRONZE = lin("#80786e")                 # frames, canopy edge, window surrounds
BRONZE_D = lin("#6e665f")
BRONZE_S = lin("#8b8375")               # soffit of the pool-side canopy
SLATE = lin("#4b4c53")
SLATE_D = lin("#3b3c42")
FROST = lin("#c4deda")                  # printed panes at the top and bottom of every band
FROST_D = lin("#7c9a95")                # printed border of the big ground floor window
LOUVRE = lin("#f4f6f4")
MULLION = lin("#66716f")                # thin uprights
TRANSOM = lin("#94908b")                # the flat bars between the rows
FIN = lin("#9b9ca2")
FIN_D = lin("#2f3035")
DOORGLASS = lin("#31444a")
DOORFRAME = lin("#a7a49c")
DOORFRAME_D = lin("#77736c")
LETTER = lin("#37342f")
STEEL = lin("#c3c6c6")
POLE = lin("#4a4a4e")
WHITE = lin("#eceae5")
BLUE = lin("#1525b0")
TILEBLUE = lin("#3c62a8")
GRATE = lin("#a9a9a6")
EDGE = lin("#c3cccd")                    # stone edge of the 50 m pool
BASIN, BASIN_M, BASIN_D = lin("#c9ecee"), lin("#8fd6e0"), lin("#4fb4cf")      # pool plaster under water, from shallow to deep
LANE = lin("#1d3c58")
WATER_FAR = (0.030, 0.310, 0.430)
SOLAR = lin("#262e3a")
BLACK = lin("#1b1c1f")
LAMP = lin("#fff3d8")
CEDAR = lin("#9a7a55")
GOLD, PALE, SKYB = lin("#d9a53a"), lin("#cfd3d6"), lin("#6f9fd0")


class Register:
    """Doors and glazed fronts in the grid frame."""

    def __init__(self):
        self.doors, self.glass = [], []

    def door(self, m, fr, a0, a1, z0, z1, **kw):
        if m.lod:
            return None
        rec = dict(a=fr.P(a0, z0)[:2], b=fr.P(a1, z0)[:2], out=(fr.n[0], fr.n[1]), sill=z0, head=z1, leaves=[], **kw)
        self.doors.append(rec)
        return rec

    def pane(self, m, a, b, z0, z1, **kw):
        if not m.lod:
            self.glass.append(dict(a=tuple(a[:2]), b=tuple(b[:2]), sill=z0, head=z1, **kw))
