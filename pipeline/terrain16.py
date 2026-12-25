"""public/data/terrain16.bin: the terrain as 16-bit height steps, stored as differences and deflated.

The Float32 terrain.bin is 4 bytes a node (5.45 MB for the campus box). This file holds the same
heights in about a twelfth of that. Standard library only. The reader for the browser is
pipeline/terrain16.ts (readTerrain); it gives back exactly the Float32 values of terrain.bin.

Layout, little-endian:

    0   4 bytes   "TH16"
    4   uint16    version, 1
    6   uint16    steps per meter (100: heights are whole centimeters)
    8   uint32    width
    12  uint32    depth
    16  int32     base: the first height (north-west node) in steps
    20  ...       raw deflate (no zlib or gzip wrapper) of 2 * width * depth bytes:
                  the low bytes of all residuals, row by row, then all the high bytes

A height in steps is q = round(y * stepsPerMeter), and y = q / stepsPerMeter. The residual of a node is
what is left of q after taking away its left neighbour, the node above and adding back the node above
left (the plane through the three). Nodes outside the grid count as `base`, so the first row holds
differences along the row and the first column differences down the column. A residual r is stored
as the unsigned 16-bit number r * 2 for r >= 0 and -r * 2 - 1 for r < 0 (zigzag).

Reading: keep the row above (all `base` to start with) and a running sum per row:

    acc = 0
    for ix in row: acc += r[ix]; above[ix] += acc; y = above[ix] / stepsPerMeter

The deflate settings are fixed, so one zlib gives the same bytes every time. Another zlib build may
pack differently; what comes out of unpacking is the same everywhere, and the validator checks that.
"""
import struct
import zlib

MAGIC = b"TH16"
VERSION = 1
HEADER = struct.Struct("<4sHHIIi")   # magic, version, steps per meter, width, depth, base
LIMIT = 32767                        # largest residual a 16-bit zigzag number holds


def pack(q, width, depth, per_meter):
    """Heights in steps (a list of width * depth ints, row by row from the north) -> the bytes of the file."""
    n = width * depth
    if len(q) != n or n < 1:
        raise ValueError("terrain16: %d heights for %d x %d nodes" % (len(q), width, depth))
    if not 1 <= per_meter <= 65535:
        raise ValueError("terrain16: %r steps per meter do not fit the header" % (per_meter,))
    base = q[0]
    lo, hi = bytearray(), bytearray()
    above = [base] * width
    for iz in range(depth):
        row = q[iz * width:(iz + 1) * width]
        down = [c - a for c, a in zip(row, above)]
        res = [down[0]] + [b - a for a, b in zip(down, down[1:])]
        if max(res) > LIMIT or min(res) < -LIMIT:
            raise ValueError("terrain16: row %d has a jump of more than %d steps between neighbours; "
                             "use fewer steps per meter" % (iz, LIMIT))
        z = [(r << 1) if r >= 0 else ((-r) << 1) - 1 for r in res]
        lo.extend(v & 255 for v in z)
        hi.extend(v >> 8 for v in z)
        above = row
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_RLE)
    return HEADER.pack(MAGIC, VERSION, per_meter, width, depth, base) + c.compress(bytes(lo) + bytes(hi)) + c.flush()


def unpack(data):
    """The bytes of the file -> (width, depth, steps per meter, heights in steps). ValueError when it is not one."""
    if len(data) < HEADER.size or data[:4] != MAGIC:
        raise ValueError("not a terrain16 file (it does not start with TH16)")
    _, version, per_meter, width, depth, base = HEADER.unpack_from(data)
    if version != VERSION:
        raise ValueError("terrain16 version %d, this reader knows %d" % (version, VERSION))
    n = width * depth
    if per_meter < 1 or n < 1:
        raise ValueError("terrain16 header: %d x %d nodes, %d steps per meter" % (width, depth, per_meter))
    try:
        d = zlib.decompressobj(-15)
        body = d.decompress(data[HEADER.size:], 2 * n + 1) + d.flush()
    except zlib.error as e:
        raise ValueError("terrain16: the packed part is damaged (%s)" % e)
    if len(body) != 2 * n:
        raise ValueError("terrain16: %d bytes unpacked, expected 2 * %d * %d" % (len(body), width, depth))
    lo, hi = body[:n], body[n:]
    q = []
    above = [base] * width
    for iz in range(depth):
        o = iz * width
        acc = 0
        row = []
        for l, h, a in zip(lo[o:o + width], hi[o:o + width], above):
            z = l | (h << 8)
            acc += (z >> 1) if not z & 1 else -((z + 1) >> 1)
            row.append(a + acc)
        q.extend(row)
        above = row
    return width, depth, per_meter, q
