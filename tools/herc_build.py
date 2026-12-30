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
from herc_render import STRIP, Z_SHEAR, Painter, strips
from png import optimise, write_png

OVERVIEW_STEP = 8
OUT = "public"


def shrink(rgba, w, h, step):
    """A picture at 1/step, each pixel the mean of those it stands for."""
    out = bytearray()
    for y in range(0, h, step):
        rows = [rgba[(y + j) * w * 4:(y + j + 1) * w * 4] for j in range(step)]
        for x in range(0, w * 4, step * 4):
            r, g, b, a = (b"".join(row[x + c:x + step * 4:4] for row in rows) for c in range(4))
            seen = step * step - a.count(0)
            out += (bytes((sum(r) // seen, sum(g) // seen, sum(b) // seen, sum(a) // (step * step)))
                    if seen else bytes(4))
    return bytes(out)


def beside(pictures, w, h, width):
    """Pictures of w by h pixels in a row, cut off at `width`."""
    return b"".join(b"".join(p[y * w * 4:(y + 1) * w * 4] for p in pictures)[:width * 4]
                    for y in range(h))


def build_level(disc, i, out, shear=Z_SHEAR):
    lv = Level(disc, i)
    if lv.arrays_at is None or not lv.data[lv.resident:]:
        return None
    w = World(lv)
    d = os.path.join(out, "tiles", "herc", f"L{i}")
    os.makedirs(d, exist_ok=True)
    t0 = time.time()

    def write(name, W, H, rgba):
        path = os.path.join(d, name)
        write_png(path, W, H, rgba)
        optimise(path)

    small = []
    for k, W, H, rgba in strips(Painter(w, shear)):
        write(f"{k}.png", W, H, rgba)
        small.append(shrink(rgba, W, H, OVERVIEW_STEP))
    n = len(small)
    # one downscaled image of the whole level, for the zoomed-out view
    oW, oH = w.w // OVERVIEW_STEP, w.h // OVERVIEW_STEP
    write("ov.png", oW, oH, beside(small, STRIP // OVERVIEW_STEP, oH, oW))
    kinds = {}
    for o in w.objects:
        kinds[o["kind"]] = kinds.get(o["kind"], 0) + 1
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
    ap.add_argument("--shear", type=float, default=Z_SHEAR,
                    help="how far z displaces a vertex vertically (default %(default)s)")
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
        shear=a.shear,
        levels=levels,
        unplayable=[dict(id=i, name=NAMES[i], engine=ENGINE.get(i, 1)) for i in skipped],
    )
    os.makedirs(a.out, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"  wrote {path} ({os.path.getsize(path) / 1024:.0f} KB, {len(levels)} levels)")


if __name__ == "__main__":
    main()
