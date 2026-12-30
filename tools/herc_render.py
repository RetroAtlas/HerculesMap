"""Draw a level, or any window of one.

    python3 tools/herc_render.py --level 1 --at 1240,740 --size 640x480

The game looks into its levels in perspective. The map looks at one along
parallel lines, from the front and a little above, so that a place is where its
numbers say wherever it stands along the level, and a floor keeps its surface.
An arena is a round wall, which the map unrolls as it looks from the middle.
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
from herc_engine import shade_at_player
from herc_light import UNCHANGED, Light
from herc_map import TILE, a1_entries, parse_piece
from herc_mesh import read_cell
from herc_world import LAYER_DEPTH, TURN, World
from png import write_png
from vram import VRAM_W, rgba

# How far up the picture a point moves for each unit it lies further back.
Z_SHEAR = 0.25

# There is no depth buffer: the game sorts its quads into slots, this many to a
# layer, and paints them from the furthest slot to the nearest.
SLOTS = 64

DEEP = 0x80                            # a texture page read at eight bits a texel
NUMBERS_PAGE, NUMBERS_ROW = 0x9C, 255  # where video memory holds 0 to 255 in order

Shape = namedtuple("Shape", "x0 y0 x1 y1 points uvs texels colours lit")

# A pixel is alpha, blue, green and red from the top byte down. One of a palette
# with colour and no alpha is light, to be added to the pixel behind it.
OPAQUE = 0xFF000000


class Lit(dict):
    """A palette by how brightly it is lit, each time as pixels; 0 is a clear one."""

    def __init__(self, palette, light, ramp, glow):
        self.palette, self.light, self.ramp, self.glow = palette, light, ramp, glow

    def __missing__(self, brightness):
        by = self.light.colour(self.ramp, brightness)
        self[brightness] = [self.pixel(c, by) if c else 0 for c in self.palette]
        return self[brightness]

    def pixel(self, colour, by):
        r, g, b = (min(255, c * m // UNCHANGED) for c, m in zip(rgba(colour), by))
        # only the colours with the top bit set are see-through
        solid = not (self.glow and colour & 0x8000)
        return OPAQUE * solid | b << 16 | g << 8 | r


def add(behind, light):
    """Light over a pixel; where there is none it is as solid as it is bright."""
    alpha = behind >> 24
    parts = [min(255, (behind >> k & 255) * alpha // 255 + (light >> k & 255)) for k in (0, 8, 16)]
    alpha = max(alpha, *parts)
    r, g, b = (min(255, c * 255 // alpha) for c in parts)
    return alpha << 24 | b << 16 | g << 8 | r


class Painter:
    def __init__(self, world, shear=Z_SHEAR):
        self.world = world
        self.shear = shear
        self.vram = video_memory(world.lv)
        self.row = bank_row(world.lv, shade_at_player(world.lv.disc, world.lv.index))
        self.pages = {}
        self.palettes = {}
        self.light = Light(world.lv)
        self.shapes = self._shapes()

    def place(self, x, y, z):
        """Where a point of the level stands on the map.

        From the middle of an arena its places run right to left, and what has the
        greater depth is nearer.
        """
        if self.world.ring:
            return TURN - x, y + z * self.shear
        return x, y - z * self.shear

    def _shapes(self):
        """Every quad that faces the map, furthest first."""
        lv, ring = self.world.lv, self.world.ring
        entries = a1_entries(lv)
        pieces, out = {}, []
        for layer, col, row, cell in self.world.cells():
            if ring:
                col %= TURN // TILE
            idx, straight = (cell >> 1) & 0x3FF, cell & 1
            if idx not in pieces:
                pieces[idx] = parse_piece(lv, entries[idx - 1])
            piece = pieces[idx]
            if not piece:
                continue
            verts = piece.verts
            if not straight:
                verts = [(TILE - x, y, z) for x, y, z in verts]
            if ring and piece.double:
                verts = [(2 * x, 2 * y + TILE // 2, z) for x, y, z in verts]
            points = [self.place(col * TILE + x, row * TILE + y, layer * LAYER_DEPTH + z)
                      for x, y, z in verts]
            ramp, lit = self.light.on(cell, verts)
            for q in piece.quads:
                p = [points[i] for i in q.corners]
                turn = ((p[1][0] - p[0][0]) * (p[2][1] - p[0][1])
                        - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1]))
                if turn > 0 if straight else turn < 0:
                    continue
                # in one slot the quad added last goes down first
                slot = (layer if ring else -layer) * SLOTS - q.depth
                shape = self._shape(p, q, ramp, [lit[i] for i in q.corners])
                out.append(((slot, -len(out)), shape))
        return [shape for _, shape in sorted(out, key=lambda s: s[0])]

    def _shape(self, points, quad, ramp, lit):
        if quad.cell is None:
            page, clut, uvs = NUMBERS_PAGE, 0, ((quad.colour, NUMBERS_ROW),) * 4
        else:
            c = read_cell(self.world.lv, quad.cell)
            page, clut, uvs = c["tpage"], c["clut"], c["corners"]
        xs, ys = zip(*points)
        return Shape(min(xs), min(ys), max(xs), max(ys), points, uvs,
                     self.texels(page),
                     self.colours(None if page & DEEP else clut, ramp, quad.glow), lit)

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

    def colours(self, clut, ramp, glow):
        """A column of the bank under one ramp, or its whole row for None."""
        key = clut, ramp, glow
        if key not in self.palettes:
            row = self.row if clut is None else self.row[clut * CLUT_COLS:][:CLUT_COLS]
            self.palettes[key] = Lit(row, self.light, ramp, glow)
        return self.palettes[key]

    def window(self, x0, y0, w, h):
        """The w by h pixels of the map from (x0, y0) on, as RGBA."""
        buf = array("I", bytes(4 * w * h))
        for s in self.shapes:
            if s.x1 <= x0 or s.x0 >= x0 + w or s.y1 <= y0 or s.y0 >= y0 + h:
                continue
            p = [(x - x0, y - y0, u, v, lit)
                 for (x, y), (u, v), lit in zip(s.points, s.uvs, s.lit)]
            triangle(buf, w, h, p[:3], s.texels, s.colours)
            triangle(buf, w, h, p[1:], s.texels, s.colours)
        return buf.tobytes()


def triangle(buf, w, h, corners, texels, colours):
    """Fill the pixels whose middle is inside, so neighbours neither overlap nor part."""
    (x0, y0, *start), (x1, y1, *b), (x2, y2, *c) = corners
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if not det:
        return
    # u, v and the light, each a plane over the triangle
    right, down = [], []
    for p0, p1, p2 in zip(start, b, c):
        right.append(((p1 - p0) * (y2 - y0) - (p2 - p0) * (y1 - y0)) / det)
        down.append(((p2 - p0) * (x1 - x0) - (p1 - p0) * (x2 - x0)) / det)
    du, dv, dl = (int(r * 65536) for r in right)
    edges = [(p, q) if p[1] < q[1] else (q, p) for p, q in zip(corners, corners[1:] + corners[:1])]
    for y in range(max(0, ceil(min(y0, y1, y2) - 0.5)),
                   min(h, ceil(max(y0, y1, y2) - 0.5))):
        mid = y + 0.5
        xs = [p[0] + (mid - p[1]) * (q[0] - p[0]) / (q[1] - p[1])
              for p, q in edges if p[1] <= mid < q[1]]
        first, last = max(0, ceil(min(xs) - 0.5)), min(w, ceil(max(xs) - 0.5))
        # half a texel more, so artwork at its own size keeps every column
        u, v, lit = (int((s + (first + 0.5 - x0) * r + (mid - y0) * d + 0.5) * 65536)
                     for s, r, d in zip(start, right, down))
        if dl:
            for o in range(y * w + first, y * w + last):
                colour = colours[lit >> 16][texels[v >> 8 & 0xFF00 | u >> 16]]
                if colour:
                    buf[o] = colour if colour >= OPAQUE else add(buf[o], colour)
                u += du
                v += dv
                lit += dl
        else:
            row = colours[lit >> 16]
            for o in range(y * w + first, y * w + last):
                colour = row[texels[v >> 8 & 0xFF00 | u >> 16]]
                if colour:
                    buf[o] = colour if colour >= OPAQUE else add(buf[o], colour)
                u += du
                v += dv


def on_black(rgba):
    """A picture as it looks with nothing behind it."""
    out = bytearray(rgba)
    for o in range(3, len(out), 4):
        if 0 < out[o] < 255:
            out[o - 3:o] = bytes(c * out[o] // 255 for c in out[o - 3:o])
        out[o] = 255
    return out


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
    write_png(name, w, h, on_black(Painter(World(lv)).window(x - w // 2, y - h // 2, w, h)))
    print(f"L{a.level} {lv.name}: {w}x{h} around {x},{y} -> {name}")


if __name__ == "__main__":
    main()
