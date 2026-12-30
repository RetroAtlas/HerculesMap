"""Draw a level, or any window of one.

    python3 tools/herc_render.py --level 1 --at 1240,740 --size 640x480

The game looks into its levels in perspective. The map looks at one along
parallel lines, from the front and a little above, so that a place is where its
numbers say wherever it stands along the level, and a floor keeps its surface.
"""
import argparse
import os
import sys
from array import array
from collections import namedtuple
from math import ceil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level
from herc_art import bank_row, video_memory, CLUT_COLS
from herc_map import TILE, a1_entries, parse_piece
from herc_mesh import read_cell
from herc_world import LAYER_DEPTH, World
from png import write_png
from vram import VRAM_W, rgba

STRIP = 1024
# How far up the picture a point moves for each unit it lies further back.
Z_SHEAR = 0.25

# There is no depth buffer: the game sorts its quads into slots, this many to a
# layer, and paints them from the furthest slot to the nearest.
SLOTS = 64

DEEP = 0x80                            # a texture page read at eight bits a texel
NUMBERS_PAGE, NUMBERS_ROW = 0x9C, 255  # where video memory holds 0 to 255 in order

Shape = namedtuple("Shape", "x0 y0 x1 y1 points uvs texels colours")


class Painter:
    def __init__(self, world, shear=Z_SHEAR):
        self.world = world
        self.shear = shear
        self.vram = video_memory(world.lv)
        self.pages = {}
        self.palettes = {}
        self.shapes = self._shapes()

    def place(self, x, y, z):
        """Where a point of the level stands on the map."""
        return x, y - z * self.shear

    def _shapes(self):
        """Every quad that faces the map, furthest first."""
        lv = self.world.lv
        entries = a1_entries(lv)
        pieces, out = {}, []
        for layer, col, row, cell in self.world.cells():
            idx, straight = (cell >> 1) & 0x3FF, cell & 1
            if idx not in pieces:
                pieces[idx] = parse_piece(lv, entries[idx - 1])
            if not pieces[idx]:
                continue
            verts, quads = pieces[idx]
            points = [self.place(col * TILE + (x if straight else TILE - x),
                                 row * TILE + y, layer * LAYER_DEPTH + z) for x, y, z in verts]
            for q in quads:
                p = [points[i] for i in q.corners]
                turn = ((p[1][0] - p[0][0]) * (p[2][1] - p[0][1])
                        - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1]))
                if turn > 0 if straight else turn < 0:
                    continue
                # in one slot the quad added last goes down first
                out.append(((-(layer * SLOTS + q.depth), -len(out)), self._shape(p, q)))
        return [shape for _, shape in sorted(out, key=lambda s: s[0])]

    def _shape(self, points, quad):
        if quad.cell is None:
            page, clut, uvs = NUMBERS_PAGE, 0, ((quad.colour, NUMBERS_ROW),) * 4
        else:
            c = read_cell(self.world.lv, quad.cell)
            page, clut, uvs = c["tpage"], c["clut"], c["corners"]
        xs, ys = zip(*points)
        return Shape(min(xs), min(ys), max(xs), max(ys), points, uvs,
                     self.texels(page), self.colours(None if page & DEEP else clut))

    def texels(self, page):
        """The 256 by 256 colour numbers of a texture page, a byte to each."""
        if page not in self.pages:
            left, top = (page & 15) * 64, (page >> 4 & 1) * 256
            size = 256 if page & DEEP else 128
            got = b"".join(self.vram.buf[(y * VRAM_W + left) * 2:][:size]
                           for y in range(top, top + 256))
            if not page & DEEP:
                got = b"".join(bytes((b & 15, b >> 4)) for b in got)
            self.pages[page] = got
        return self.pages[page]

    def colours(self, clut):
        """A column of the bank as pixels, or its whole row for None; 0 is clear."""
        if clut not in self.palettes:
            row = bank_row(self.world.lv)
            if clut is not None:
                row = row[clut * CLUT_COLS:][:CLUT_COLS]
            self.palettes[clut] = [int.from_bytes(bytes(rgba(c)), sys.byteorder) if c else 0
                                   for c in row]
        return self.palettes[clut]

    def window(self, x0, y0, w, h):
        """The w by h pixels of the map from (x0, y0) on, as RGBA."""
        buf = array("I", bytes(4 * w * h))
        for s in self.shapes:
            if s.x1 <= x0 or s.x0 >= x0 + w or s.y1 <= y0 or s.y0 >= y0 + h:
                continue
            p = [(x - x0, y - y0) for x, y in s.points]
            for a, b, c in ((0, 1, 2), (1, 2, 3)):
                triangle(buf, w, h, (p[a], p[b], p[c]), (s.uvs[a], s.uvs[b], s.uvs[c]),
                         s.texels, s.colours)
        return buf.tobytes()


def triangle(buf, w, h, points, uvs, texels, colours):
    """Fill the pixels whose middle is inside, so neighbours neither overlap nor part."""
    (x0, y0), (x1, y1), (x2, y2) = points
    (u0, v0), (u1, v1), (u2, v2) = uvs
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if not det:
        return
    u_right = ((u1 - u0) * (y2 - y0) - (u2 - u0) * (y1 - y0)) / det
    v_right = ((v1 - v0) * (y2 - y0) - (v2 - v0) * (y1 - y0)) / det
    u_down = ((u2 - u0) * (x1 - x0) - (u1 - u0) * (x2 - x0)) / det
    v_down = ((v2 - v0) * (x1 - x0) - (v1 - v0) * (x2 - x0)) / det
    du, dv = int(u_right * 65536), int(v_right * 65536)
    edges = [(a, b) if a[1] < b[1] else (b, a) for a, b in zip(points, points[1:] + points[:1])]
    for y in range(max(0, ceil(min(y0, y1, y2) - 0.5)),
                   min(h, ceil(max(y0, y1, y2) - 0.5))):
        mid = y + 0.5
        xs = [ax + (mid - ay) * (bx - ax) / (by - ay)
              for (ax, ay), (bx, by) in edges if ay <= mid < by]
        left, right = max(0, ceil(min(xs) - 0.5)), min(w, ceil(max(xs) - 0.5))
        across, down = left + 0.5 - x0, mid - y0
        # half a texel more, so artwork at its own size keeps every column
        u = int((u0 + across * u_right + down * u_down + 0.5) * 65536)
        v = int((v0 + across * v_right + down * v_down + 0.5) * 65536)
        for o in range(y * w + left, y * w + right):
            colour = colours[texels[v >> 8 & 0xFF00 | u >> 16]]
            if colour:
                buf[o] = colour
            u += du
            v += dv


def strips(painter):
    """Yield (index, width, height, rgba) for each vertical slice of the level."""
    h = painter.world.h
    for k in range(-(-painter.world.w // STRIP)):
        yield k, STRIP, h, painter.window(k * STRIP, 0, STRIP, h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--at", default="640,640", help="the window's middle, in level pixels")
    ap.add_argument("--size", default="1024x768")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    (x, y), (w, h) = (map(int, v.split(sep)) for v, sep in ((a.at, ","), (a.size, "x")))
    lv = Level(open_disc(), a.level)
    os.makedirs(a.out, exist_ok=True)
    name = f"{a.out}/L{a.level}_{x}_{y}.png"
    write_png(name, w, h, Painter(World(lv)).window(x - w // 2, y - h // 2, w, h),
              keep_alpha=False)
    print(f"L{a.level} {lv.name}: {w}x{h} around {x},{y} -> {name}")


if __name__ == "__main__":
    main()
