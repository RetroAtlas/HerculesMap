"""Parse a Hercules level container.

The grammar is ENGINE1's own, read out of its header parser at 0x80048250 and
its video-memory upload at 0x80039720.

A pointer field holds a **self-relative** offset: the region it names starts at
the field's own address plus the value, low two bits cleared. That is why the
raw values fall into chains four apart: consecutive fields naming adjacent
regions differ by the field stride, not by anything in the data.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc

NAMES = ["PLAYROOM", "TRAINING GROUND", "TRAINING GAUNTLET", "FOREST OF CENTAURS",
         "NESSUS BATTLE", "VISIT TO THEBES", "HYDRA BATTLE", "MEDUSA BATTLE",
         "CYCLOPS CHASE", "BATTLE OF TITANS", "PASSAGEWAYS TORMENT", "VORTEX OF SOULS"]
ENGINE = {2: 3, 8: 3, 10: 3}
# What a level's loading screen calls it, which is a picture on the disc and no text.
TITLES = {1: "Your Basic D.I.D.", 2: "Hero's Gauntlet", 3: "The Centaurs' Forest",
          5: "The Big Olive", 6: "The Hydra Canyon", 7: "Medusa's Lair", 8: "Cyclops Attacks",
          9: "Titan Flight", 10: "Passageways of Eternal Torment", 11: "Vortex of Souls"}

ATLAS = dict(vram_x=384, vram_y=0, w=384, h=512)     # halfwords; from the upload RECT
ATLAS2 = dict(vram_x=768, vram_y=256, w=256, h=224)
CLUTS = dict(vram_x=768, vram_y=480, w=256, h=32)
ATLAS_TEXELS = ATLAS["w"] * 4
ATLAS_ROWS = ATLAS["h"]
PAGE_TEXELS = 256
PAGE_X0 = ATLAS["vram_x"] // 64

FIELDS_1 = dict(atlas=0x14, atlas2=0x18, clut=0x1c, back_clut=0x20, r4=0x24, cells=0x28,
                tint=0x2c)
# ENGINE3's container carries one more pointer than ENGINE1's, so the run is
# both shifted and longer; the uploads at 0x800390a4/0x800390dc/0x80039108 fix
# the first four and the file ending exactly at back_clut+0x200 fixes the rest.
FIELDS_3 = dict(atlas=0x18, atlas2=0x1c, clut=0x20, back_clut=0x24,
                r4=0x28, cells=0x2c, extra=0x30, tint=0x34)


def title(index):
    """What the map calls a level: its title, or its name where it has no loading screen."""
    return TITLES.get(index) or NAMES[index].title()


class Level:
    def __init__(self, disc, index):
        self.disc = disc
        self.index = index
        self.name = NAMES[index]
        self.engine = ENGINE.get(index, 1)
        self.data = disc.read_file(f"L{index}.1")
        self.version = self.data[:4].decode("ascii", "replace")
        self.resident = struct.unpack_from("<I", self.data, 4)[0]
        self.f = FIELDS_3 if self.version == "i1.a" else FIELDS_1
        for name, off in self.f.items():
            if name == "tint":
                continue
            setattr(self, name, self.deref(off))
        self.tint = self.data[self.f["tint"]:self.f["tint"] + 3][::-1]
        base = self.f["tint"] + 4
        if self.version == "i1.a":
            # ENGINE3 (0x800456c0): +0x0a counts the pointer run, whose entries
            # align to a halfword rather than a word, and the remaining header
            # u16s are per-level scalars it stores as bytes, not array lengths.
            self.arrays_at = None
            self.n1 = self.n2 = self.n3 = self.n4 = self.n5 = 0
            self.nptr = struct.unpack_from("<H", self.data, 0x0a)[0]
            self.ptrs = [self.deref(base + 4 * i, ~1) for i in range(self.nptr)]
            self.scalars = struct.unpack_from("<7H", self.data, 8)
            return
        (self.nptr, self.n5, self.n1, self.n2,
         self.n3, self.n4) = struct.unpack_from("<6H", self.data, 8)
        self.scalars = ()
        self.ptrs = [self.deref(base + 4 * i) for i in range(self.nptr + 4)]
        # what the tile grid's cells lead to, and the table of the backdrop's tiles
        self.places, self.attributes, self.corners, self.backdrop = self.ptrs[self.nptr:]
        self.arrays_at = base + 4 * (self.nptr + 4)

    def deref(self, field, align=~3):
        return field + (struct.unpack_from("<I", self.data, field)[0] & align)

    def arrays(self):
        """The five 4-byte-element arrays the header sizes, in file order."""
        if self.arrays_at is None:
            return []
        out, at = [], self.arrays_at
        for label, n in (("a1", self.n1), ("a2", self.n2), ("a3", self.n3),
                         ("a4", self.n4), ("a5", self.n5)):
            out.append((label, at, at + 4 * n, n))
            at += 4 * n
        return out

    def regions(self):
        marks = {self.arrays_at: "arrays"} if self.arrays_at else {}
        for name, off in self.f.items():
            if name == "tint":
                continue
            marks.setdefault(getattr(self, name), name)
        for i, p in enumerate(self.ptrs):
            marks.setdefault(p, f"ptr{i}")
        marks.setdefault(self.resident, "resident-end")
        marks.setdefault(len(self.data), "file-end")
        keys = sorted(marks)
        return [(marks[a], a, b) for a, b in zip(keys, keys[1:])] + [(marks[keys[-1]], keys[-1], keys[-1])]


if __name__ == "__main__":
    d = open_disc()
    for i in range(12):
        lv = Level(d, i)
        tot = lv.n1 + lv.n2 + lv.n3 + lv.n4 + lv.n5
        print(f"L{i:<2d} {lv.version} engine{lv.engine}  {lv.name}")
        if lv.arrays_at:
            print(f"     resident=0x{lv.resident:x}  iso=0x{len(lv.data):x}  tint=#{lv.tint.hex()}  "
                  f"{lv.nptr + 4} pointers  arrays at 0x{lv.arrays_at:x} "
                  f"({lv.n1}+{lv.n2}+{lv.n3}+{lv.n4}+{lv.n5} = {tot} records)")
        else:
            print(f"     resident=0x{lv.resident:x}  iso=0x{len(lv.data):x}  tint=#{lv.tint.hex()}  "
                  f"{lv.nptr} pointers  scalars {list(lv.scalars)}")
        for tag, a, b in lv.regions():
            if a == b:
                continue
            print(f"       {tag:12s} 0x{a:06x}..0x{b:06x}  len=0x{b - a:x}")
