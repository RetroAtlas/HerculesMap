"""Render a level's artwork: the 4-bit atlas, its CLUT bank, and the cell catalogue.

The atlas carries no per-record metadata the way a TIM chain does, being a raw
slice of video memory, so a cell exists only as an entry in the catalogue, which
names its rectangle, its palette and its texture page.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import (Level, ATLAS, ATLAS2, CLUTS, ATLAS_ROWS, ATLAS_TEXELS, PAGE_TEXELS,
                        PAGE_X0)
from png import write_png
from vram import VRAM_W, Vram, rgba

DEEP = 0x80                            # a texture page read at eight bits a texel
CLUT_COLS = 16                         # the bank is 256 halfwords wide, so 16 palettes per row
# A column is one palette and a row is a shade level: the renderer picks its
# palette as 30768 + (shade << 6), which walks down rows at a fixed column, and
# a catalogue cell names only the column. Row 0 is the unshaded palette.


def bank_row(lv, shade=0):
    """A shade level as one palette of 256, which is how eight-bit art takes it."""
    return struct.unpack_from("<256H", lv.data, lv.clut + 32 * CLUT_COLS * shade)


def cluts(lv, shade=0):
    row = bank_row(lv, shade)
    return [row[16 * i:16 * i + 16] for i in range(CLUT_COLS)]


def texel(atlas, x, y, width=ATLAS_TEXELS):
    b = atlas[y * (width // 2) + (x >> 1)]
    return b & 0xF if not x & 1 else b >> 4


def atlas_bytes(lv):
    return lv.data[lv.atlas:lv.atlas + ATLAS["w"] * ATLAS["h"] * 2]


def video_memory(lv):
    """The console's video memory with the level's three uploads in it."""
    v = Vram()
    for at, r in ((lv.atlas, ATLAS), (lv.atlas2, ATLAS2), (lv.clut, CLUTS)):
        size = r["w"] * r["h"] * 2
        # a file can end before the second slice does
        v.blit(r["vram_x"], r["vram_y"], r["w"], r["h"], lv.data[at:at + size].ljust(size, b"\0"))
    return v


def page_texels(vram, page):
    """The 256 by 256 colour numbers of a texture page, a byte to each."""
    left, top = (page & 15) * 64, (page >> 4 & 1) * 256
    size = 256 if page & DEEP else 128
    got = b"".join(vram.buf[(y * VRAM_W + left) * 2:][:size] for y in range(top, top + 256))
    return got if page & DEEP else b"".join(bytes((b & 15, b >> 4)) for b in got)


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
