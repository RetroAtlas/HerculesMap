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
import shutil
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from math import ceil, floor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_backdrop import palettes, picture, stand
from herc_disc import open_disc
from herc_level import Level, NAMES, ENGINE, title
from herc_world import World
from herc_render import Painter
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
def painter(level):
    return Painter(World(Level(open_disc(), level)))


def rows(level):
    """The first row of a level's picture and its height, in whole steps of the overview."""
    p = painter(level)
    ys = [*p.rows(), *(p.world.place(o["x"], o["y"], o["z"])[1] for o in p.world.objects)]
    top, end = floor(min(ys) / OVERVIEW_STEP), ceil(max(ys) / OVERVIEW_STEP)
    return top * OVERVIEW_STEP, (end - top) * OVERVIEW_STEP


def draw_strip(level, k, top, h, out):
    """Draw and write one strip of a level, and return it shrunk for the overview."""
    rgba = painter(level).window(k * STRIP, top, STRIP, h)
    write_image(os.path.join(folder(out, level), f"{k}.png"), STRIP, h, rgba)
    return shrink(rgba, STRIP, h, OVERVIEW_STEP)


def draw_backdrop(w, out):
    """Write the picture behind a level in each of its palettes, and say where it stands."""
    place = stand(w.lv.index)
    if not place:
        return None
    found, turns = palettes(w)
    for n, palette in enumerate(found):
        width, h, rgba = picture(w.lv, palette)
        write_image(os.path.join(folder(out, w.lv.index), f"back{n}.png"), width, h, rgba)
    return dict(h=h, turns=turns, **place._asdict())


def finish_level(w, top, h, small, out):
    """Join the shrunk strips for the zoomed-out view, and describe the level."""
    lv = w.lv
    ow, oh = w.w // OVERVIEW_STEP, h // OVERVIEW_STEP
    write_image(os.path.join(folder(out, lv.index), "ov.png"), ow, oh,
                beside(small, STRIP // OVERVIEW_STEP, oh, ow))
    objects = []
    for o in w.objects:
        x, y = w.place(o["x"], o["y"], o["z"])
        objects.append(dict(x=x, y=round(y), c=w.cell(o), l=o["layer"], k=o["kind"]))
    kinds = Counter(o["k"] for o in objects)
    print(f"  L{lv.index} {lv.name}: {w.w}x{h} from row {top}, {len(small)} strips, "
          f"{len(objects)} objects, {len(kinds)} kinds")
    return dict(
        id=lv.index, short=f"L{lv.index}", name=title(lv.index), w=w.w, h=h, top=top,
        layers=w.layers, strips=len(small), ov=OVERVIEW_STEP,
        back=draw_backdrop(w, out),
        objects=objects, kinds={str(k): n for k, n in sorted(kinds.items())},
        unseen=sorted({o["kind"] for o in w.objects if o["unseen"]}),
    )


def merged(old, new):
    """The entries of both by id, a new one in place of an old one."""
    by = {entry["id"]: entry for entry in old + new}
    return [by[k] for k in sorted(by)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int)
    ap.add_argument("--out", default=OUT)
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
            top, h = rows(i)
            shutil.rmtree(folder(a.out, i), ignore_errors=True)
            os.makedirs(folder(a.out, i))
            jobs.append((w, top, h, [pool.submit(draw_strip, i, k, top, h, a.out)
                                     for k in range(-(-w.w // STRIP))]))
        levels = [finish_level(w, top, h, [s.result() for s in strips], a.out)
                  for w, top, h, strips in jobs]
    if skipped:
        print("  skipped (ENGINE3, geometry not decoded):",
              ", ".join(f"L{i} {NAMES[i]}" for i in skipped))
    path = os.path.join(a.out, "map_data_herc.json")
    unplayable = [dict(id=i, name=title(i), engine=ENGINE.get(i, 1)) for i in skipped]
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
