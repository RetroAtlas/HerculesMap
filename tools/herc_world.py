"""A whole level: its sections laid out side by side, its objects, its size.

The container's layer header gives the level's true width in cells; the grid
store holds one block per layer per section, and a section covers `block width`
cells of that width. Objects are addressed in full-level coordinates, which is
what ties the two together.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level
from herc_map import TILE, grids, a1_entries, parse_piece

KIND_LAYER_SHIFT = 7          # the object record keeps its layer in bits 7 and up


class World:
    def __init__(self, lv):
        self.lv = lv
        p0 = lv.ptrs[0]
        (self.layers, self.unk1, self.width_cells,
         self.height_cells, self.nobjects, back) = struct.unpack_from("<4HHh", lv.data, p0)
        self.blocks = grids(lv)
        self.block_w = self.blocks[0][0] if self.blocks else 0
        self.sections = -(-self.width_cells // self.block_w) if self.block_w else 0
        self.objects = self._objects(p0, back)
        self.w = self.width_cells * TILE
        self.h = self.height_cells * TILE

    def _objects(self, p0, back):
        at = p0 + 10 + back
        out = []
        for k in range(self.nobjects):
            x, y, f, kind = struct.unpack_from("<4H", self.lv.data, at + 8 * k)
            out.append(dict(x=x, y=y, layer=f >> KIND_LAYER_SHIFT, kind=kind))
        return out

    def block(self, section, layer):
        i = section * self.layers + layer
        return self.blocks[i] if 0 <= i < len(self.blocks) else None

    def cells(self):
        """Yield (layer, world cell column, row, cell word) back to front."""
        for layer in range(self.layers - 1, -1, -1):
            for s in range(self.sections):
                b = self.block(s, layer)
                if not b:
                    continue
                w, h, cells = b
                for c in range(w):
                    col = s * self.block_w + c
                    if col >= self.width_cells:
                        break
                    for r in range(h):
                        cell = cells[c * h + r]
                        if (cell >> 1) & 0x3FF:
                            yield layer, col, r, cell


if __name__ == "__main__":
    d = open_disc()
    print(f"{'level':22s} {'cells':>11s} {'world px':>13s} {'lay':>4s} {'sect':>5s} "
          f"{'blocks':>7s} {'objects':>8s} {'kinds':>6s}")
    for i in range(12):
        lv = Level(d, i)
        if lv.arrays_at is None or not lv.data[lv.resident:]:
            print(f"L{i:<2d} {lv.name[:18]:18s}  (no grid store)")
            continue
        w = World(lv)
        kinds = len({o['kind'] for o in w.objects})
        print(f"L{i:<2d} {lv.name[:18]:18s} {w.width_cells:5d}x{w.height_cells:<5d} "
              f"{w.w:6d}x{w.h:<6d} {w.layers:4d} {w.sections:5d} {len(w.blocks):7d} "
              f"{len(w.objects):8d} {kinds:6d}")
