"""The light on a level's cells.

A cell names an attribute, which names a ramp of colours and how far along it the
cell is: one step for all of it, or a record with a step for each corner of the
cell, which the engine spreads over the vertices between them.
"""
import struct

HALF = 32                              # a cell reaches this far above and below its row
UNCHANGED = 128                        # the light that leaves a colour as it is


class Light:
    def __init__(self, lv):
        self.lv = lv
        self.tint = lv.tint[::-1]

    def on(self, cell, verts):
        """(ramp, the brightness at each vertex) for the piece in a cell."""
        data = self.lv.data
        at = self.lv.attributes + 4 * (cell >> 11 & 0x1FFF)
        light = struct.unpack_from("<H", data, at + 2)[0]
        if light & 8:
            return light & 7, [(light >> 6 & 63) * 4] * len(verts)
        at = self.lv.corners + 4 * (light >> 4)
        low_right, low_left, high_right, high_left = data[at:at + 4]
        out = []
        for x, y, _ in verts:
            low = low_left + ((low_right - low_left) * x >> 6)
            high = high_left + ((high_right - high_left) * x >> 6)
            out.append(min(255, max(0, low + ((high - low) * (HALF - y) >> 6))) & ~3)
        return light & 7, out

    def colour(self, ramp, brightness):
        """What red, green and blue are multiplied by; the tint where the ramp has no say."""
        return [brightness if ramp >> k & 1 else self.tint[k] for k in range(3)]
