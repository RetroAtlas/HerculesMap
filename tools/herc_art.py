"""Render a level's artwork: the 4-bit atlas, its CLUT bank, and the cell catalogue.

The atlas carries no per-record metadata the way a TIM chain does -- it is a
raw slice of video memory -- so a cell only exists as an entry in the
catalogue, which names its rectangle, its palette and its texture page.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level
from png import write_png
from vram import rgba

CLUT_AT = 28          # the bank starts this far past p2, in every level
CLUT_SLOTS = 503
ATLAS_HALFWORDS = 384         # video-memory columns the atlas occupies
ATLAS_TEXELS = ATLAS_HALFWORDS * 4
ATLAS_ROWS = 512
PAGE_TEXELS = 256             # a 4-bit texture page is this wide
PAGE_X0 = 6                   # video-memory page the atlas starts on


def cluts(lv):
    base = lv.ptrs[2] + CLUT_AT
    return [struct.unpack_from("<16H", lv.data, base + 32 * i) for i in range(CLUT_SLOTS)]


def texel(atlas, x, y):
    b = atlas[y * (ATLAS_TEXELS // 2) + (x >> 1)]
    return b & 0xF if not x & 1 else b >> 4


def catalogue(lv, phase=4):
    """Walk the cell catalogue as 12-byte (u,v,clut)(u,v,tpage)(u,v,u,v) records."""
    data, out = lv.data, []
    a, b = lv.ptrs[5] + phase, lv.sub[0]
    for o in range(a, b - 12, 12):
        if data[o + 3] or data[o + 7]:
            continue
        tpage = data[o + 6]
        if (tpage >> 7) & 3:
            continue
        clut = data[o + 2]
        u0, v0, u1, v1 = data[o], data[o + 1], data[o + 4], data[o + 5]
        u2, v2, u3, v3 = data[o + 8], data[o + 9], data[o + 10], data[o + 11]
        x0, x1 = min(u0, u1, u2, u3), max(u0, u1, u2, u3)
        y0, y1 = min(v0, v1, v2, v3), max(v0, v1, v2, v3)
        if not PAGE_X0 <= (tpage & 0xF) < PAGE_X0 + ATLAS_TEXELS // PAGE_TEXELS:
            continue
        if x1 <= x0 or y1 <= y0 or clut >= CLUT_SLOTS:
            continue
        out.append(dict(off=o, tpage=tpage, clut=clut, u=x0, v=y0,
                        w=x1 - x0 + 1, h=y1 - y0 + 1))
    return out


def sheet(lv, cells, cols=None, pad=2):
    """Lay every catalogue cell out on one sheet, in its own colours."""
    pal = cluts(lv)
    atlas = lv.atlas
    cols = cols or max(1, int(len(cells) ** 0.5))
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
        for y in range(c["h"]):
            sy = py + c["v"] + y
            if sy >= ATLAS_ROWS:
                break
            for x in range(c["w"]):
                sx = px + c["u"] + x
                if sx >= ATLAS_TEXELS:
                    break
                idx = texel(atlas, sx, sy)
                o = ((gy + y) * W + gx + x) * 4
                buf[o:o + 4] = bytes(rgba(cl[idx]))
    return W, H, bytes(buf)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    lv = Level(open_disc(), a.level)
    cells = catalogue(lv)
    print(f"L{a.level} {lv.name}: {len(cells)} catalogue cells")
    pages = {}
    for c in cells:
        pages[c["tpage"]] = pages.get(c["tpage"], 0) + 1
    print("  tpage histogram:", dict(sorted(pages.items(), key=lambda kv: -kv[1])[:10]))
    os.makedirs(a.out, exist_ok=True)
    W, H, buf = sheet(lv, cells)
    write_png(f"{a.out}/L{a.level}_cells.png", W, H, buf, keep_alpha=False)
    print(f"  wrote {a.out}/L{a.level}_cells.png ({W}x{H})")
