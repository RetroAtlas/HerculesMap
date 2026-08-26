"""Rasterise a level.

Cells repeat far more often than pieces do -- a level holds tens of thousands of
cells over a few hundred distinct pieces -- so each piece is drawn once into its
own bounding box and then blitted, mirrored or not, wherever the grid names it.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_level import ATLAS_ROWS, ATLAS_TEXELS, PAGE_TEXELS, PAGE_X0
from herc_art import atlas_bytes, cluts, texel, CLUT_COLS
from herc_map import TILE, a1_entries, parse_piece
from herc_mesh import read_cell
from vram import rgba

STRIP = 1024


class Painter:
    def __init__(self, lv):
        self.lv = lv
        self.pal = cluts(lv)
        self.atlas = atlas_bytes(lv)
        self.ents = a1_entries(lv)
        self.cache = {}

    def piece(self, idx, flip):
        """(x0, y0, w, h, rgba) for one grid piece, drawn in its own box."""
        key = (idx, flip)
        if key in self.cache:
            return self.cache[key]
        got = None
        parsed = parse_piece(self.lv, self.ents[idx - 1]) if 0 < idx <= len(self.ents) else None
        if parsed:
            verts, quads = parsed
            box = []
            for v, ci in quads:
                qs = [verts[i] for i in v]
                xs = [TILE - q[0] if flip else q[0] for q in qs]
                ys = [q[1] for q in qs]
                box.append((min(xs), min(ys), max(xs), max(ys), ci, qs, xs, ys))
            box = [b for b in box if b[2] > b[0] and b[3] > b[1]]
            if box:
                x0 = min(b[0] for b in box)
                y0 = min(b[1] for b in box)
                w = max(b[2] for b in box) - x0
                h = max(b[3] for b in box) - y0
                buf = bytearray(w * h * 4)
                for bx0, by0, bx1, by1, ci, qs, xs, ys in box:
                    self._quad(buf, w, h, bx0 - x0, by0 - y0, bx1 - bx0, by1 - by0, ci)
                got = (x0, y0, w, h, bytes(buf))
        self.cache[key] = got
        return got

    def _quad(self, buf, W, H, ox, oy, sw, sh, ci):
        cd = read_cell(self.lv, ci)
        if cd["clut"] >= CLUT_COLS or (cd["tpage"] >> 7) & 3:
            return
        px = ((cd["tpage"] & 0xF) - PAGE_X0) * PAGE_TEXELS
        py = ((cd["tpage"] >> 4) & 1) * 256
        if px < 0 or px >= ATLAS_TEXELS:
            return
        cl = self.pal[cd["clut"]]
        atlas = self.atlas
        for sy in range(sh):
            ty = py + cd["v"] + cd["h"] * sy // sh
            if ty >= ATLAS_ROWS:
                break
            row = (oy + sy) * W
            for sx in range(sw):
                tx = px + cd["u"] + cd["w"] * sx // sw
                if tx >= ATLAS_TEXELS:
                    break
                col = cl[texel(atlas, tx, ty)]
                if col:
                    o = (row + ox + sx) * 4
                    buf[o:o + 4] = bytes(rgba(col))


def blit(dst, dw, dh, src, sw, sh, dx, dy, step=1):
    for y in range(0, sh, step):
        ty = (dy + y) // step
        if not 0 <= ty < dh:
            continue
        srow, drow = y * sw * 4, ty * dw * 4
        for x in range(0, sw, step):
            o = srow + x * 4
            if not src[o + 3]:
                continue
            tx = (dx + x) // step
            if 0 <= tx < dw:
                d = drow + tx * 4
                dst[d:d + 4] = src[o:o + 4]


def crop(world, cx, cy, w, h, painter=None):
    """Render a w x h window of the level centred on (cx, cy)."""
    p = painter or Painter(world.lv)
    x0, y0 = cx - w // 2, cy - h // 2
    buf = bytearray(w * h * 4)
    for layer, col, row, cell in world.cells():
        got = p.piece((cell >> 1) & 0x3FF, cell & 1)
        if not got:
            continue
        px, py, pw, ph, src = got
        wx, wy = col * TILE + px, row * TILE + py
        if wx + pw <= x0 or wx >= x0 + w or wy + ph <= y0 or wy >= y0 + h:
            continue
        blit(buf, w, h, src, pw, ph, wx - x0, wy - y0)
    return bytes(buf)


def strips(world, step=1):
    """Yield (index, width, height, rgba) for each vertical slice of the level."""
    lv = world.lv
    p = Painter(lv)
    W, H = world.w // step, world.h // step
    sw = STRIP // step
    n = -(-W // sw)
    placed = [[] for _ in range(n)]
    for layer, col, row, cell in world.cells():
        got = p.piece((cell >> 1) & 0x3FF, cell & 1)
        if not got:
            continue
        x0, y0, w, h, _ = got
        wx, wy = col * TILE + x0, row * TILE + y0
        lo, hi = max(0, wx // STRIP), min(n - 1, (wx + w) // STRIP)
        for k in range(lo, hi + 1):
            placed[k].append((got, wx - k * STRIP, wy))
    for k in range(n):
        buf = bytearray(sw * H * 4)
        for got, dx, dy in placed[k]:
            blit(buf, sw, H, got[4], got[2], got[3], dx, dy, step)
        yield k, sw, H, bytes(buf)
