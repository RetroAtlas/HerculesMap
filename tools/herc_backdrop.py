"""The picture behind a level, and where the map puts it.

The game repeats it sideways and scrolls it more slowly than the level, by code of
the level's own. On the map it stands still.
"""
import struct
from collections import namedtuple

from herc_art import page_texels, video_memory
from herc_engine import overlay
from herc_world import Z_SHEAR
from vram import rgba

TILE = 16
PAGES = 0x9C, 0x9E                     # the second slice, read at eight bits
SIDE = 256                             # a texture page is this many texels a side

# What the screen shows above and below the camera, and the highest the camera goes.
ABOVE, BELOW = 128, 112
HIGHEST = 124

# The screen begins at the picture's row `first` plus the camera's height over `slower`.
# `ground` is that height where the level's ground is, and `depth` how far back its
# path runs. The colours are the ones above and below the picture.
Scroll = namedtuple("Scroll", "slower first ground depth over under")
SCROLLS = {
    1: Scroll(3, -592 / 3, 747, 128, "#3f75bc", "#7f8b47"),
    3: Scroll(4, -48, 588, 384, "#57abf3", "#a3a757"),
    5: Scroll(5, -592 / 5, 1164, 128, "#a1bcbb", "#111e39"),
    11: Scroll(4, -64, 712, 0, "#002000", "#002000"),
}

# `by` is how many times larger the map draws it, `x` and `y` where its top left corner falls.
Stand = namedtuple("Stand", "by x y sky ground")
# Hydra Battle shows it through the openings of the wall alone, and so only down to the
# wall's foot. In Battle of Titans it does not move up or down, and fills the level.
HYDRA, TITANS = 6, 9
STANDS = {
    HYDRA: Stand(6, 152, -66, "#000", "transparent"),
    TITANS: Stand(5, 0, -24, "#000", "#000"),
}
HYDRA_ROWS = 179

# Battle of Titans has strips in place of tiles, the furthest first: the row it begins
# at, its height, and the page and row that each half is cut from.
STRIPS = ((0, 128, ((0x86, 0), (0x86, 128))),
          (112, 80, ((0x9C, 0), (0x9E, 0))),
          (152, 88, ((0x9C, 128), (0x9E, 128))))

# The palette each Titan brings with it, by its kind, and how far ahead of the camera
# an object comes to life.
SKIES = {20: 0x8007EA48, 21: 0x8007EDC4, 22: 0x8007F21C, 23: 0x8007F580}
AHEAD = 410


def stand(level):
    """Where the map draws the picture, or None for a level without one.

    The rows a player can see of it, from the highest place of the level to its ground,
    lie over the rows of the map from the one to the other.
    """
    if level not in SCROLLS:
        return STANDS.get(level)
    s = SCROLLS[level]
    seen = (s.ground - HIGHEST) / s.slower + ABOVE + BELOW
    by = (s.ground - HIGHEST + ABOVE + BELOW) / seen
    top = HIGHEST - ABOVE - s.depth * Z_SHEAR
    return Stand(round(by, 3), 0, round(top - (s.first + HIGHEST / s.slower) * by), s.over, s.under)


def tiles(lv):
    """(width, height, the parts): x, y, size, page, u, v and how much each axis is halved."""
    cols, rows = struct.unpack_from("<2h", lv.data, lv.backdrop)
    words = struct.unpack_from(f"<{cols * rows}H", lv.data, lv.backdrop + 4)
    return cols * TILE, rows * TILE, [
        (i % cols * TILE, i // cols * TILE, TILE, TILE, PAGES[w >> 8 & 1], w & 0xF8, w >> 8 & 0xF8,
         w & 1, w >> 1 & 1) for i, w in enumerate(words)]


def strips():
    return 2 * SIDE, max(y + h for y, h, _ in STRIPS), [
        (SIDE * i, y, SIDE, h, page, 0, v, 0, 0)
        for y, h, halves in STRIPS for i, (page, v) in enumerate(halves)]


def colours(data):
    return [bytes(rgba(c)[:3]) + b"\xff" for c in struct.unpack("<256H", data)]


def palettes(w):
    """The palettes the level gives its picture, and [x, number] where another takes over."""
    lv = w.lv
    found = [colours(lv.data[lv.back_clut:][:512])]
    turns = []
    if lv.index == TITANS:
        for o in sorted(w.objects, key=lambda o: o["x"]):
            if o["kind"] in SKIES:
                sky = colours(overlay(lv.disc, lv.index, SKIES[o["kind"]], 512))
                if sky not in found:
                    found.append(sky)
                turns.append([o["x"] - AHEAD, found.index(sky)])
    return found, turns


def picture(lv, palette):
    """(width, height, RGBA) of the backdrop."""
    in_strips = lv.index == TITANS
    width, height, parts = strips() if in_strips else tiles(lv)
    vram = video_memory(lv)
    pages = {}
    out = bytearray(width * height * 4)
    for x0, y0, w, h, page, u0, v0, half_u, half_v in parts:
        if page not in pages:
            pages[page] = page_texels(vram, page)
        for y in range(h):
            row = (v0 + (y >> half_v)) * SIDE + u0
            for x in range(w):
                number = pages[page][row + (x >> half_u)]
                # the engine makes the first colour clear for the strips alone
                if number or not in_strips:
                    o = ((y0 + y) * width + x0 + x) * 4
                    out[o:o + 4] = palette[number]
    if lv.index == HYDRA:
        height = HYDRA_ROWS
    return width, height, bytes(out[:width * height * 4])
