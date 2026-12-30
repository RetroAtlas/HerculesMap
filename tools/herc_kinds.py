#!/usr/bin/env python3
"""Contact sheets of where each kind of object stands.

The game numbers its objects and names none of them, and a level's artwork holds
none. This writes one image per kind, a row of crops of the level around the first
few of them, which tells where to look in the running game. The filename has the
kind's number, its type and how many there are.

    python3 tools/herc_kinds.py --level 1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_engine import kinds
from herc_level import Level
from herc_world import World
from herc_render import Painter, on_black
from png import write_png

BOX = 128
SAMPLES = 6


def sheet(painter, objs):
    tiles = []
    mid = BOX // 2
    for o in objs[:SAMPLES]:
        x, y = painter.world.place(o["x"], o["y"], o["z"])
        tile = on_black(painter.window(int(x) - mid, int(y) - mid, BOX, BOX))
        for d in range(-5, 6):
            for px, py in ((mid + d, mid), (mid, mid + d)):
                if abs(d) > 1:
                    p = (py * BOX + px) * 4
                    tile[p:p + 4] = b"\xff\xff\xff\xff"
        tiles.append(tile)
    return BOX * len(tiles), BOX, b"".join(
        t[y * BOX * 4:(y + 1) * BOX * 4] for y in range(BOX) for t in tiles)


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
        painter = Painter(w)
        by = {}
        for o in w.objects:
            by.setdefault(o["kind"], []).append(o)
        types = {k: f"_type_{kind.type:04x}" for k, kind in kinds(disc, i, by).items()}
        for kind, objs in sorted(by.items()):
            W, H, buf = sheet(painter, sorted(objs, key=lambda o: (o["x"], o["y"])))
            write_png(os.path.join(d, f"kind_{kind:03d}{types.get(kind, '')}_x{len(objs)}.png"), W, H, buf)
        print(f"  L{i} {lv.name}: {len(by)} kinds -> {d}/")


if __name__ == "__main__":
    main()
