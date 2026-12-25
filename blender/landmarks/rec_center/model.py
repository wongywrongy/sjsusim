"""Every part of the building, in one place."""
import entrance
import north
import pool
import roofs
import site_
import stub
import west


def build(m, reg):
    north.build(m, reg)
    entrance.build(m, reg)
    west.build(m, reg)
    pool.build(m, reg)
    roofs.build(m, reg)
    site_.build(m, reg)
    if not m.lod:
        stub.build(m, reg)
