"""Parse the header of a Hercules level container and measure its regions.

Two container versions ship: `i2.4`/`i2.5` for the nine ENGINE1 levels and
`i1.a` for the three ENGINE3 ones. They differ by one extra word before the
pointer run, so the pointers are found by version rather than by a constant.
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

ATLAS_W, ATLAS_H = 768, 512
ATLAS_BYTES = ATLAS_W * ATLAS_H


class Level:
    def __init__(self, disc, index):
        self.index = index
        self.name = NAMES[index]
        self.engine = ENGINE.get(index, 1)
        self.data = disc.read_file(f"L{index}.1")
        self.version = self.data[:4].decode("ascii", "replace")
        self.declared = struct.unpack_from("<I", self.data, 4)[0]
        wide = self.version == "i1.a"
        base = 0x18 if wide else 0x14
        n = 7 if wide else 6
        self.ptrs = list(struct.unpack_from(f"<{n}I", self.data, base))
        self.tint = self.data[base + n * 4: base + n * 4 + 3]
        self.sub = list(struct.unpack_from("<5I", self.data, base + n * 4 + 4))
        self.body = base + n * 4 + 4 + 20

    @property
    def atlas(self):
        return self.data[self.ptrs[0]:self.ptrs[0] + ATLAS_BYTES]

    def regions(self):
        """Named byte ranges, in file order."""
        marks = sorted(set(self.ptrs + self.sub + [self.body, self.declared, len(self.data)]))
        label = {}
        for i, p in enumerate(self.ptrs):
            label.setdefault(p, []).append(f"p{i}")
        for i, p in enumerate(self.sub):
            label.setdefault(p, []).append(f"s{i}")
        label.setdefault(self.body, []).append("body")
        label.setdefault(self.declared, []).append("declared")
        out = []
        for a, b in zip(marks, marks[1:]):
            out.append(("+".join(label.get(a, ["?"])), a, b))
        return out


def stride_score(buf, s):
    """Mean |b[i] - b[i+s]|; a record stride shows as a local minimum."""
    n = min(len(buf) - s, 60000)
    if n <= 0:
        return None
    return sum(abs(buf[i] - buf[i + s]) for i in range(n)) / n


def best_strides(buf, lo=2, hi=64):
    scores = [(stride_score(buf, s), s) for s in range(lo, hi + 1)]
    scores = [(v, s) for v, s in scores if v is not None]
    return sorted(scores)


if __name__ == "__main__":
    d = open_disc()
    for i in range(12):
        lv = Level(d, i)
        print(f"L{i}  {lv.version}  engine{lv.engine}  {lv.name}"
              f"   declared=0x{lv.declared:x} iso=0x{len(lv.data):x} tint={lv.tint.hex()}")
        for tag, a, b in lv.regions():
            seg = lv.data[a:b]
            note = ""
            if tag.startswith("p0"):
                note = "  <- 768x512 8bpp atlas"
            elif len(seg) > 64 and not tag.startswith("p1"):
                top = best_strides(seg[:40000])[:3]
                note = "  strides " + " ".join(f"{s}:{v:.1f}" for v, s in top)
            print(f"     {tag:10s} 0x{a:06x}..0x{b:06x} len=0x{b - a:<7x}{note}")
        print()
