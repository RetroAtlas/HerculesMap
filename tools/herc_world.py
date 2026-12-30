"""A whole level: its size, its cells and its objects."""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level
from herc_map import TILE, bends, columns, layer_header

LAYER_DEPTH = 128             # from one layer to the next, in level pixels
TURN = 4096                   # once around an arena, in the same


class World:
    def __init__(self, lv):
        self.lv = lv
        (self.layers, self.sections, self.width_cells,
         self.height_cells, self.nobjects, back) = layer_header(lv)
        self.columns = columns(lv)
        self.objects = self._objects(lv.ptrs[0], back)
        self.ring = bends(lv)
        self.w = TURN if self.ring else self.width_cells * TILE
        self.h = self.height_cells * TILE

    def _objects(self, p0, back):
        at = p0 + 10 + back
        out = []
        for k in range(self.nobjects):
            x, y, z, kind = struct.unpack_from("<4H", self.lv.data, at + 8 * k)
            out.append(dict(x=x, y=y, z=z, layer=z // LAYER_DEPTH, kind=kind))
        return out

    def cells(self):
        """Yield (layer, column, row, cell word) back to front."""
        for layer in range(self.layers - 1, -1, -1):
            for col in range(self.width_cells):
                for row, cell in enumerate(self.columns[layer, col]):
                    if (cell >> 1) & 0x3FF:
                        yield layer, col, row, cell


if __name__ == "__main__":
    d = open_disc()
    print(f"{'level':22s} {'cells':>11s} {'world px':>13s} {'lay':>4s} {'sect':>5s} "
          f"{'objects':>8s} {'kinds':>6s}")
    for i in range(12):
        lv = Level(d, i)
        if lv.arrays_at is None or not lv.data[lv.resident:]:
            print(f"L{i:<2d} {lv.name[:18]:18s}  (no grid store)")
            continue
        w = World(lv)
        kinds = len({o['kind'] for o in w.objects})
        print(f"L{i:<2d} {lv.name[:18]:18s} {w.width_cells:5d}x{w.height_cells:<5d} "
              f"{w.w:6d}x{w.h:<6d} {w.layers:4d} {w.sections:5d} "
              f"{len(w.objects):8d} {kinds:6d}")
