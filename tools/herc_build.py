#!/usr/bin/env python3
"""Build the viewer's data: level artwork as image strips, plus a JSON index.

    python3 tools/herc_build.py            # every level
    python3 tools/herc_build.py --level 7  # one

Writes public/tiles/herc/L<n>/*.png and public/map_data_herc.json. Both are
generated and committed; regenerate them from the disc rather than editing.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level, NAMES, ENGINE
from herc_world import World
from herc_render import STRIP, Z_SHEAR, strips
from png import optimise, write_png

OVERVIEW_STEP = 8
OUT = "public"


def build_level(disc, i, out, quiet=False, shear=None):
    lv = Level(disc, i)
    if lv.arrays_at is None or not lv.data[lv.resident:]:
        return None
    w = World(lv)
    d = os.path.join(out, "tiles", "herc", f"L{i}")
    os.makedirs(d, exist_ok=True)
    t0 = time.time()
    n = 0
    for k, W, H, buf in strips(w, shear=shear):
        path = os.path.join(d, f"{k}.png")
        write_png(path, W, H, buf)
        optimise(path)
        n += 1
    # one downscaled image of the whole level, for the zoomed-out view
    oW, oH = w.w // OVERVIEW_STEP, w.h // OVERVIEW_STEP
    ov = bytearray(oW * oH * 4)
    sw = STRIP // OVERVIEW_STEP
    for k, W, H, buf in strips(w, step=OVERVIEW_STEP, shear=shear):
        x0 = k * sw
        for y in range(min(H, oH)):
            row, drow = y * W * 4, y * oW * 4
            for x in range(min(W, oW - x0)):
                o = row + x * 4
                if buf[o + 3]:
                    p = drow + (x0 + x) * 4
                    ov[p:p + 4] = buf[o:o + 4]
    path = os.path.join(d, "ov.png")
    write_png(path, oW, oH, bytes(ov))
    optimise(path)
    kinds = {}
    for o in w.objects:
        kinds[o["kind"]] = kinds.get(o["kind"], 0) + 1
    if not quiet:
        print(f"  L{i} {lv.name}: {w.w}x{w.h}, {n} strips, {len(w.objects)} objects, "
              f"{len(kinds)} kinds, {time.time() - t0:.1f}s")
    return dict(
        id=i, short=f"L{i}", name=lv.name, engine=lv.engine,
        w=w.w, h=w.h, cellsW=w.width_cells, cellsH=w.height_cells,
        layers=w.layers, sections=w.sections, strips=n, ov=OVERVIEW_STEP,
        objects=[dict(x=o["x"], y=o["y"], l=o["layer"], k=o["kind"]) for o in w.objects],
        kinds={str(k): v for k, v in sorted(kinds.items())},
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--shear", type=float, default=None,
                    help="how far z displaces a vertex vertically (default %.2f)" % Z_SHEAR)
    a = ap.parse_args()
    disc = open_disc()
    want = [a.level] if a.level is not None else range(12)
    levels, skipped = [], []
    for i in want:
        got = build_level(disc, i, a.out, shear=a.shear)
        (levels.append(got) if got else skipped.append(i))
    if skipped:
        print("  skipped (ENGINE3, geometry not decoded):",
              ", ".join(f"L{i} {NAMES[i]}" for i in skipped))
    path = os.path.join(a.out, "map_data_herc.json")
    if a.level is not None and os.path.exists(path):
        old = json.load(open(path))
        by = {l["id"]: l for l in old["levels"]}
        by.update({l["id"]: l for l in levels})
        levels = [by[k] for k in sorted(by)]
    data = dict(
        id="herc",
        game="Disney's Hercules Action Game",
        platform="PlayStation (NTSC v1.1)",
        strip=STRIP,
        shear=a.shear if a.shear is not None else Z_SHEAR,
        levels=levels,
        unplayable=[dict(id=i, name=NAMES[i], engine=ENGINE.get(i, 1)) for i in skipped],
    )
    os.makedirs(a.out, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"  wrote {path} ({os.path.getsize(path) / 1024:.0f} KB, {len(levels)} levels)")


if __name__ == "__main__":
    main()
