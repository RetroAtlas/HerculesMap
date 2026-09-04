"""Render a level's artwork: the 4-bit atlas, its CLUT bank, and the cell catalogue.

The atlas carries no per-record metadata the way a TIM chain does -- it is a
raw slice of video memory -- so a cell exists only as an entry in the
catalogue, which names its rectangle, its palette and its texture page.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import (Level, ATLAS, ATLAS2, ATLAS_ROWS, ATLAS_TEXELS, CLUTS, PAGE_TEXELS, PAGE_X0)
from png import write_png
from vram import rgba

CLUT_BYTES = 0x3F00
CLUT_COLS = 16                         # the bank is 256 halfwords wide, so 16 palettes per row
CLUT_SLOTS = CLUT_BYTES // 32          # 504 of the 512 slots the upload RECT covers
# A column is one palette and a row is a shade level: the renderer picks its
# palette as 30768 + (shade << 6), which walks down rows at a fixed column, and
# a catalogue cell names only the column. Row 0 is the unshaded palette.


def cluts(lv, shade=0):
    base = lv.clut + 32 * CLUT_COLS * shade
    return [struct.unpack_from("<16H", lv.data, base + 32 * i) for i in range(CLUT_COLS)]


def texel(atlas, x, y, width=ATLAS_TEXELS):
    b = atlas[y * (width // 2) + (x >> 1)]
    return b & 0xF if not x & 1 else b >> 4


def atlas_bytes(lv):
    return lv.data[lv.atlas:lv.atlas + ATLAS["w"] * ATLAS["h"] * 2]


def atlas2_bytes(lv):
    return lv.data[lv.atlas2:lv.atlas2 + ATLAS2["w"] * ATLAS2["h"] * 2]


def shade_palette(lv):
    """The 256-entry palette the engine uploads as one CLUT; 8-bit cells use it."""
    return struct.unpack_from("<256H", lv.data, lv.shade)


def texel8(atlas, x, y, width):
    return atlas[y * width + x]


def catalogue(lv):
    """Twelve-byte cells: (u0,v0,clut) (u1,v1,tpage) (u2,v2,u3,v3)."""
    data, out = lv.data, []
    a = lv.cells
    b = min([x for x in lv.ptrs if x > a] or [lv.clut])
    pages = ATLAS_TEXELS // PAGE_TEXELS
    for o in range(a, b - 12, 12):
        if data[o + 3] or data[o + 7]:
            continue
        tpage = data[o + 6]
        if (tpage >> 7) & 3 or not PAGE_X0 <= (tpage & 0xF) < PAGE_X0 + pages:
            continue
        clut = data[o + 2]
        us = (data[o], data[o + 4], data[o + 8], data[o + 10])
        vs = (data[o + 1], data[o + 5], data[o + 9], data[o + 11])
        u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
        if u1 <= u0 or v1 <= v0 or clut >= CLUT_COLS:
            continue
        out.append(dict(off=o, tpage=tpage, clut=clut, u=u0, v=v0,
                        w=u1 - u0 + 1, h=v1 - v0 + 1))
    return out


def sheet(lv, cells, pad=2):
    pal = cluts(lv)
    atlas = atlas_bytes(lv)
    cols = max(1, int(len(cells) ** 0.5))
    rows = (len(cells) + cols - 1) // cols
    cw = max(c["w"] for c in cells) + pad
    ch = max(c["h"] for c in cells) + pad
    W, H = cols * cw, rows * ch
    buf = bytearray(W * H * 4)
    for i, c in enumerate(cells):
        gx, gy = (i % cols) * cw, (i // cols) * ch
        px = ((c["tpage"] & 0xF) - PAGE_X0) * PAGE_TEXELS
        py = ((c["tpage"] >> 4) & 1) * 256
        cl = pal[c["clut"]]
        for y in range(min(c["h"], ATLAS_ROWS - py - c["v"])):
            for x in range(min(c["w"], ATLAS_TEXELS - px - c["u"])):
                o = ((gy + y) * W + gx + x) * 4
                buf[o:o + 4] = bytes(rgba(cl[texel(atlas, px + c["u"] + x, py + c["v"] + y)]))
    return W, H, bytes(buf)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    lv = Level(open_disc(), a.level)
    cells = catalogue(lv)
    print(f"L{a.level} {lv.name}: {len(cells)} catalogue cells, "
          f"atlas at 0x{lv.atlas:x}, cluts at 0x{lv.clut:x}")
    os.makedirs(a.out, exist_ok=True)
    W, H, buf = sheet(lv, cells)
    write_png(f"{a.out}/L{a.level}_cells.png", W, H, buf, keep_alpha=False)
    print(f"  wrote {a.out}/L{a.level}_cells.png ({W}x{H})")
