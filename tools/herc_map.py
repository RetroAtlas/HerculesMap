"""A level's tile grid: the sections it is stored in, and the pieces it names.

A level is a stack of layers, each a column-major grid of 64-unit cells. The
grids lie past the resident image, cut along the level into sections that
overlap.

A cell names an entry in the header's `a1` array, whose low halfword is a
self-relative offset (scaled by four) to a small mesh. The mesh stands as it is
stored where bit 0 of the cell is set, and is mirrored where it is clear.
"""
import os
import struct
import sys
from collections import namedtuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_mesh import is_vertex, vertex, CELL

TILE = 64
SECTOR = 2048


def layer_header(lv):
    """(layers, sections, width, height, objects, offset back to the objects)"""
    return struct.unpack_from("<5Hh", lv.data, lv.ptrs[0])


def columns(lv):
    """{(layer, column): its cells from the top down} for the whole level.

    Neighbouring sections repeat the columns they share, with the same cells.
    """
    n, sections, _, height, _, _ = layer_header(lv)
    directory = lv.ptrs[0] + 12 + 4 * n
    out = {}
    for s in range(sections):
        sector, _, origin = struct.unpack_from("<3H", lv.data, directory + 12 * s)
        at = sector * SECTOR
        widths = struct.unpack_from(f"<{n}H", lv.data, at + 2)
        at += ((n + 2) >> 1) * 4
        for layer, width in enumerate(widths):
            for c in range(origin, origin + width):
                out[layer, c] = struct.unpack_from(f"<{height}I", lv.data, at)
                at += 4 * height
    return out


def bends(lv):
    """Whether the level's columns stand in a ring, as an arena's do."""
    return any(struct.unpack_from("<I", lv.data, at + 12)[0] >> 30
               for at in range(lv.places, lv.attributes, 16))


def a1_entries(lv):
    a1 = [x for x in lv.arrays() if x[0] == "a1"][0]
    _, a, _, n = a1
    out = []
    for k in range(n):
        o = a + 4 * k
        lo = struct.unpack_from("<h", lv.data, o)[0]
        out.append(o + lo * 4)
    return out


# Two bits of a quad's flag byte: one flat colour, whose second word is an index
# into the palette row rather than a catalogue offset, and light that is added to
# what is behind it.
FLAT = 0x80
GLOW = 0x20

# `corners` are vertex numbers, one of `cell` and `colour` is None, and `depth`
# says where in its layer the quad is painted.
Quad = namedtuple("Quad", "corners cell colour depth glow")

# `double` marks one that covers two columns and two rows of an arena's wall.
Piece = namedtuple("Piece", "double verts quads")


def parse_piece(lv, at):
    """A grid mesh: 4-byte header, nverts vertex words, a pad word, nquads quads."""
    kind, nv, nq = struct.unpack_from("<hBB", lv.data, at)
    if not nv or nv > 64:
        return None
    vs = struct.unpack_from(f"<{nv}I", lv.data, at + 4)
    if not all(is_vertex(w) for w in vs):
        return None
    qat = at + 4 + 4 * nv + 4
    if qat + 8 * nq > len(lv.data):
        return None
    quads = []
    for j in range(nq):
        idx, cell, _, depth = struct.unpack_from("<IHBB", lv.data, qat + 8 * j)
        v = [(idx >> (6 * m)) & 63 for m in range(4)]
        if max(v) >= nv:
            return None
        flags = idx >> 24
        if not flags & FLAT and cell % CELL:
            return None
        wears = (None, cell) if flags & FLAT else (cell // CELL, None)
        quads.append(Quad(v, *wears, depth, bool(flags & GLOW)))
    return Piece(kind == 1, [vertex(w) for w in vs], quads)
