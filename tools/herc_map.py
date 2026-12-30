"""Assemble a level from its tile grid.

A level is a stack of layers, each a column-major grid of 64-unit cells. A cell
names an entry in the header's `a1` array, whose low halfword is a self-relative
offset (scaled by four) to a small mesh; bit 0 of the cell mirrors that mesh.
The grids live past the resident image, in the part of the file the level loader
never reads: the engine pulls them in as a separate per-level slot.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_mesh import is_vertex, vertex, CELL

TILE = 64


def layers(lv):
    """(origin, [width per layer], grid base) from the head of the grid store."""
    t = lv.data[lv.resident:]
    n = struct.unpack_from("<H", lv.data, lv.ptrs[0])[0]
    if len(t) < 4 + 2 * n:
        return None
    origin = struct.unpack_from("<H", t, 0)[0]
    widths = list(struct.unpack_from(f"<{n}H", t, 2))
    return origin, widths, (((n + 2) >> 1) * 2) * 2


def grids(lv):
    """Every grid block the store holds.

    The header names how many layers a section has, but the store runs on past
    that: the long levels carry several sections of the same shape, so the block
    count is what fits rather than what the header says.
    """
    g = layers(lv)
    if not g:
        return []
    _, widths, base = g
    w = widths[0]
    h = struct.unpack_from("<H", lv.data, lv.ptrs[0] + 6)[0]
    t = lv.data[lv.resident:]
    out, at = [], base
    while at + w * h * 4 <= len(t):
        out.append((w, h, struct.unpack_from(f"<{w * h}I", t, at)))
        at += w * h * 4
    return out


def a1_entries(lv):
    a1 = [x for x in lv.arrays() if x[0] == "a1"][0]
    _, a, _, n = a1
    out = []
    for k in range(n):
        o = a + 4 * k
        lo = struct.unpack_from("<h", lv.data, o)[0]
        out.append(o + lo * 4)
    return out


# Bit 7 of a quad's flag byte marks one flat colour: its second word is an index
# into the palette row rather than a catalogue offset.
UNTEXTURED = 0x80


def parse_piece(lv, at):
    """A grid mesh: 4-byte header, nverts vertex words, a pad word, nquads quads."""
    nv, nq = lv.data[at + 2], lv.data[at + 3]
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
        idx, cell, _extra = struct.unpack_from("<IHH", lv.data, qat + 8 * j)
        v = [(idx >> (6 * m)) & 63 for m in range(4)]
        if max(v) >= nv:
            return None
        if (idx >> 24) & UNTEXTURED:
            continue
        if cell % CELL:
            return None
        quads.append((v, cell // CELL))
    return [vertex(w) for w in vs], quads
