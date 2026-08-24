"""Path-aware view of the Hercules disc, on top of the game-agnostic reader.

`disc.py` keys files by basename, which stays safe only while no basename
repeats; this walks the tree so the check can be made and the directory a file
lives in can be reported.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from disc import Disc


def disc_path():
    p = os.environ.get("HERCULES_DISC")
    if not p:
        sys.exit("set HERCULES_DISC to the .bin image")
    return p


def walk(d):
    """Yield (path, lba, size) for every file, directories included in the path."""
    pvd = d.sector(16)
    root = pvd[156:156 + 34]
    out = []

    def rec(lba, size, prefix):
        data = d.read(lba, size)
        pos = 0
        while pos < len(data):
            ln = data[pos]
            if ln == 0:
                pos = (pos // 2048 + 1) * 2048
                if pos >= len(data):
                    break
                continue
            e_lba = struct.unpack_from("<I", data, pos + 2)[0]
            e_size = struct.unpack_from("<I", data, pos + 10)[0]
            flags = data[pos + 25]
            nl = data[pos + 32]
            name = data[pos + 33:pos + 33 + nl].decode("ascii", "replace")
            if name not in ("\x00", "\x01"):
                if flags & 2:
                    rec(e_lba, e_size, prefix + "/" + name)
                else:
                    out.append((prefix + "/" + name.split(";")[0], e_lba, e_size))
            pos += ln

    rec(struct.unpack_from("<I", root, 2)[0],
        struct.unpack_from("<I", root, 10)[0], "")
    return out


def open_disc():
    return Disc(disc_path())


if __name__ == "__main__":
    d = open_disc()
    files = walk(d)
    names = [p.rsplit("/", 1)[1].upper() for p, _, _ in files]
    print(f"{len(files)} files, {len(set(names))} unique basenames")
    by_dir = {}
    for p, lba, size in files:
        by_dir.setdefault(p.rsplit("/", 1)[0] or "/", []).append((p.rsplit("/", 1)[1], lba, size))
    for dirname in sorted(by_dir, key=lambda k: min(e[1] for e in by_dir[k])):
        ents = by_dir[dirname]
        total = sum(e[2] for e in ents)
        print(f"\n{dirname}  ({len(ents)} files, {total / 1048576:.1f} MB)")
        for name, lba, size in ents:
            print(f"    {name:14s} lba={lba:7d} {size:10d}")
