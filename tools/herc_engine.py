"""What ENGINE1 and a level's overlay say of the level beyond its own file."""
import os
import struct
import sys
from collections import namedtuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_code import load

LEVELS, RECORD = 0x8006A93C, 28
CAMERA = 320                           # how far before the player the camera stands

# Each level whose overlay has a table of kinds has a record, in this order, that
# points to the table.
KIND_RECORDS, KIND_RECORD, KIND_TABLE = 0x8006C44C, 72, 0x40
WITH_KINDS = (0, 1, 3, 5, 6, 7, 9, 11)
OVERLAY = 0x80074A84                   # where an overlay is loaded

# What a kind adds to the place of its object, and the type of thing it is.
Kind = namedtuple("Kind", "x y z type")
NOTHING = Kind(0, 0, 0, 0)             # a kind the game makes no object of

CLASS, LOADS = 0x7000, 0x1000          # the class of a type, and the one that only loads sprites
# By level, the types that only steer something else.
STEER = {3: {0x9}, 5: {0x24, 0x202D, 0x3C, 0x3D}, 9: {0x46, 0x48, 0x4B}}


def shade_at_player(disc, index):
    """The row of the palette bank for what is no nearer or further than the player.

    The engine picks a row by half the distance, and has a last one for each level.
    """
    blob, base = load(disc, "ENGINE1.")
    at = LEVELS - base + RECORD * index
    last, shift = blob[at], blob[at + 1]
    return min(last, max(0, (CAMERA // 2 - 64) >> shift))


def overlay(disc, index, address, size):
    """What a level's overlay holds at an address."""
    return disc.read_file(f"OV{index}.")[address - OVERLAY:][:size]


def kinds(disc, index, numbers):
    """{number: Kind} of a level, all of them nothing where its overlay has no table."""
    if index not in WITH_KINDS:
        return dict.fromkeys(numbers, NOTHING)
    blob, base = load(disc, "ENGINE1.")
    at = KIND_RECORDS - base + KIND_RECORD * WITH_KINDS.index(index) + KIND_TABLE
    table = struct.unpack_from("<I", blob, at)[0]
    out = {}
    for n in numbers:
        x, y, z, _, what = struct.unpack("<3h2H", overlay(disc, index, table + 10 * n, 10))
        out[n] = Kind(x, y, z, what) if what else NOTHING
    return out


def unseen(index, kind):
    """Whether the game draws nothing for a kind of a level."""
    return (kind == NOTHING or kind.type & CLASS == LOADS
            or kind.type in STEER.get(index, ()))
