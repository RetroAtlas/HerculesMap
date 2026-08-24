"""Disassemble and search Hercules' executables.

Every code file on this disc is a PS-EXE, so the load address is read out of
the header rather than recovered from where the code's own jumps land.
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from mips import decode, listing

HDR = 0x800


def load(disc, name):
    """Return (blob, base) with `base` the address blob[0] loads at."""
    blob = disc.read_file(name)
    if blob[:8] != b"PS-X EXE":
        raise ValueError(f"{name} is not a PS-EXE")
    taddr = struct.unpack_from("<I", blob, 0x18)[0]
    return blob, taddr - HDR


def words(blob, base):
    for p in range(HDR, len(blob) - 3, 4):
        yield base + p, struct.unpack_from("<I", blob, p)[0]


def find_imm(blob, base, op, imm):
    """Addresses of `op rt, imm` (I-type) with the given 16-bit immediate."""
    return [a for a, w in words(blob, base)
            if (w >> 26) == op and (w & 0xFFFF) == (imm & 0xFFFF)]


def find_word(blob, base, value):
    return [a for a, w in words(blob, base) if w == value]


def find_bytes(blob, base, needle):
    out, i = [], blob.find(needle)
    while i != -1:
        out.append(base + i)
        i = blob.find(needle, i + 1)
    return out


def callers(blob, base, target):
    """Addresses of `jal target`."""
    enc = 0x0C000000 | ((target & 0x0FFFFFFF) >> 2)
    return find_word(blob, base, enc)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="ENGINE1.")
    ap.add_argument("--at", type=lambda v: int(v, 0))
    ap.add_argument("--count", type=int, default=40)
    ap.add_argument("--find-bytes")
    ap.add_argument("--find-word", type=lambda v: int(v, 0))
    ap.add_argument("--callers", type=lambda v: int(v, 0))
    a = ap.parse_args()
    blob, base = load(open_disc(), a.file)
    print(f"# {a.file}: base 0x{base:08x}, text 0x{base + HDR:08x}..0x{base + len(blob):08x}")
    if a.find_bytes:
        for x in find_bytes(blob, base, a.find_bytes.encode()):
            print(f"  bytes at 0x{x:08x}")
    if a.find_word is not None:
        for x in find_word(blob, base, a.find_word):
            print(f"  word at 0x{x:08x}")
    if a.callers is not None:
        for x in callers(blob, base, a.callers):
            print(f"  jal from 0x{x:08x}")
    if a.at:
        print(listing(blob, base, a.at, a.count))


def xrefs(blob, base, target):
    """Addresses of instructions that reach `target` via lui + a matching low half."""
    hi, lo = (target >> 16) & 0xFFFF, target & 0xFFFF
    if lo & 0x8000:
        hi = (hi + 1) & 0xFFFF
    ws = list(words(blob, base))
    idx = {a: w for a, w in ws}
    out = []
    for a, w in ws:
        if (w >> 26) != 0x0F or (w & 0xFFFF) != hi:
            continue
        rt = (w >> 16) & 31
        for k in range(1, 8):
            w2 = idx.get(a + 4 * k)
            if w2 is None:
                break
            op = w2 >> 26
            if op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x09, 0x0D):
                if ((w2 >> 21) & 31) == rt and (w2 & 0xFFFF) == lo:
                    out.append((a + 4 * k, op))
                    break
            if (w2 >> 26) == 0x0F and ((w2 >> 16) & 31) == rt:
                break
    return out
