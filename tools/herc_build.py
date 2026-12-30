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
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level, NAMES, ENGINE
from herc_world import World
from herc_render import Z_SHEAR, Painter
from png import optimise, write_png

STRIP = 1024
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


def folder(out, level):
    return os.path.join(out, "tiles", "herc", f"L{level}")


def write_image(path, w, h, rgba):
    write_png(path, w, h, rgba)
    optimise(path)


@lru_cache(maxsize=2)
def painter(level, shear):
    return Painter(World(Level(open_disc(), level)), shear)


def draw_strip(level, k, out, shear):
    """Draw and write one strip of a level, and return it shrunk for the overview."""
    p = painter(level, shear)
    rgba = p.window(k * STRIP, 0, STRIP, p.world.h)
    write_image(os.path.join(folder(out, level), f"{k}.png"), STRIP, p.world.h, rgba)
    return shrink(rgba, STRIP, p.world.h, OVERVIEW_STEP)


def finish_level(w, small, out):
    """Join the shrunk strips for the zoomed-out view, and describe the level."""
    lv = w.lv
    ow, oh = w.w // OVERVIEW_STEP, w.h // OVERVIEW_STEP
    write_image(os.path.join(folder(out, lv.index), "ov.png"), ow, oh,
                beside(small, STRIP // OVERVIEW_STEP, oh, ow))
    kinds = Counter(o["kind"] for o in w.objects)
    print(f"  L{lv.index} {lv.name}: {w.w}x{w.h}, {len(small)} strips, "
          f"{len(w.objects)} objects, {len(kinds)} kinds")
    return dict(
        id=lv.index, short=f"L{lv.index}", name=lv.name, engine=lv.engine,
        w=w.w, h=w.h, cellsW=w.width_cells, cellsH=w.height_cells,
        layers=w.layers, sections=w.sections, strips=len(small), ov=OVERVIEW_STEP,
        objects=[dict(x=o["x"], y=o["y"], l=o["layer"], k=o["kind"]) for o in w.objects],
        kinds={str(k): n for k, n in sorted(kinds.items())},
    )


def merged(old, new):
    """The entries of both by id, a new one in place of an old one."""
    by = {entry["id"]: entry for entry in old + new}
    return [by[k] for k in sorted(by)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--shear", type=float, default=Z_SHEAR,
                    help="how far z displaces a vertex vertically (default %(default)s)")
    a = ap.parse_args()
    disc = open_disc()
    want = [a.level] if a.level is not None else range(12)
    started = time.time()
    jobs, skipped = [], []
    with ProcessPoolExecutor() as pool:
        for i in want:
            lv = Level(disc, i)
            if lv.arrays_at is None or not lv.data[lv.resident:]:
                skipped.append(i)
                continue
            w = World(lv)
            os.makedirs(folder(a.out, i), exist_ok=True)
            jobs.append((w, [pool.submit(draw_strip, i, k, a.out, a.shear)
                             for k in range(-(-w.w // STRIP))]))
        levels = [finish_level(w, [s.result() for s in strips], a.out) for w, strips in jobs]
    if skipped:
        print("  skipped (ENGINE3, geometry not decoded):",
              ", ".join(f"L{i} {NAMES[i]}" for i in skipped))
    path = os.path.join(a.out, "map_data_herc.json")
    unplayable = [dict(id=i, name=NAMES[i], engine=ENGINE.get(i, 1)) for i in skipped]
    if a.level is not None and os.path.exists(path):
        with open(path) as f:
            old = json.load(f)
        levels = merged(old["levels"], levels)
        unplayable = merged(old["unplayable"], unplayable)
    data = dict(
        id="herc",
        game="Disney's Hercules Action Game",
        platform="PlayStation (NTSC v1.1)",
        strip=STRIP,
        shear=a.shear,
        levels=levels,
        unplayable=unplayable,
    )
    os.makedirs(a.out, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    print(f"  wrote {path} ({os.path.getsize(path) / 1024:.0f} KB, {len(levels)} levels) "
          f"in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
