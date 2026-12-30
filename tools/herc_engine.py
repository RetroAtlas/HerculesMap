"""What ENGINE1 says of a level beyond the level's own file."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_code import load

LEVELS, RECORD = 0x8006A93C, 28
CAMERA = 320                           # how far before the player the camera stands


def shade_at_player(disc, index):
    """The row of the palette bank for what is no nearer or further than the player.

    The engine picks a row by half the distance, and has a last one for each level.
    """
    blob, base = load(disc, "ENGINE1.")
    at = LEVELS - base + RECORD * index
    last, shift = blob[at], blob[at + 1]
    return min(last, max(0, (CAMERA // 2 - 64) >> shift))
