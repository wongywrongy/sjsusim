"""Puts the building together. m: kit.Kit, reg: look.Register, frame: footprint.Frame."""
import arena
import court
import east
import params as P
import west
from terrain import Terrain


def build(m, reg, frame):
    ground = Terrain(P.BLUR)

    def paving(u, v):
        """Height of the court's paving at a grid position: a finger over the game's ground."""
        return ground.at(*frame.grid_to_game(u, v)) + P.LIFT

    arena.build(m, reg)
    west.build(m, reg, paving)
    east.build(m, reg, paving)
    court.build(m, frame, paving)
