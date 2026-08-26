#!/usr/bin/env python3
"""Contact sheets for naming object kinds.

The game numbers its objects and names none of them, so the only evidence for
what a kind is is what it sits on. This writes one image per kind -- a row of
crops of the level around the first few of them -- with the kind number in the
filename, so a folder of these is a naming worksheet.

    python3 tools/herc_kinds.py --level 1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level
from herc_world import World
from herc_render import Painter, crop, blit
from png import write_png

BOX = 128
SAMPLES = 6


def sheet(world, painter, objs):
    n = min(SAMPLES, len(objs))
    W, H = BOX * n, BOX
    out = bytearray(W * H * 4)
    for i, o in enumerate(objs[:n]):
        tile = crop(world, o["x"], o["y"], BOX, BOX, painter)
        blit(out, W, H, tile, BOX, BOX, i * BOX, 0)
        mid = BOX // 2
        for d in range(-5, 6):
            for px, py in ((mid + d, mid), (mid, mid + d)):
                if abs(d) > 1:
                    p = ((py) * W + i * BOX + px) * 4
                    out[p:p + 4] = b"\xff\xff\xff\xff"
    return W, H, bytes(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int)
    ap.add_argument("--out", default="out/kinds")
    a = ap.parse_args()
    disc = open_disc()
    want = [a.level] if a.level is not None else range(12)
    for i in want:
        lv = Level(disc, i)
        if lv.arrays_at is None or not lv.data[lv.resident:]:
            continue
        w = World(lv)
        if not w.objects:
            continue
        d = os.path.join(a.out, f"L{i}")
        os.makedirs(d, exist_ok=True)
        painter = Painter(lv)
        by = {}
        for o in w.objects:
            by.setdefault(o["kind"], []).append(o)
        for kind, objs in sorted(by.items()):
            W, H, buf = sheet(w, painter, sorted(objs, key=lambda o: (o["x"], o["y"])))
            write_png(os.path.join(d, f"kind_{kind:03d}_x{len(objs)}.png"), W, H, buf,
                      keep_alpha=False)
        print(f"  L{i} {lv.name}: {len(by)} kinds -> {d}/")


if __name__ == "__main__":
    main()
