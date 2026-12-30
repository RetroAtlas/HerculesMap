"""Decode a level's geometry batches and draw one flat.

A batch is a header, an array of vertex words (three signed bytes each), and an
array of eight-byte quads: four six-bit vertex indices packed into one word,
plus a byte offset into the cell catalogue naming the texture the quad wears.
The split between the two arrays is not in the header, so it is measured: the
longest prefix that reads as vertices while everything after it reads as quads.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level, PAGE_TEXELS, PAGE_X0, ATLAS_TEXELS, ATLAS_ROWS
from herc_art import atlas_bytes, cluts, texel, CLUT_COLS
from png import write_png
from vram import rgba

CELL = 12


def cat_len(lv):
    return min([x for x in lv.ptrs if x > lv.cells] or [lv.clut]) - lv.cells


def batch_offsets(lv):
    a2 = [x for x in lv.arrays() if x[0] == "a2"]
    if not a2 or a2[0][3] == 0:
        return []
    _, a, _, n = a2[0]
    out = sorted((a + 4 * k) + (struct.unpack_from("<I", lv.data, a + 4 * k)[0] & ~3)
                 for k in range(n))
    return [t for t in out if 0 < t < len(lv.data) - 16]


def vertex(word):
    x = word & 0xFF
    y = (word >> 8) & 0xFF
    z = (word >> 24) & 0xFF
    s = lambda v: v - 256 if v & 0x80 else v
    return s(x), s(y), s(z)


def is_vertex(word):
    return ((word >> 16) & 0xFF) == (0xFF if (word >> 8) & 0x80 else 0x00)


def parse_batch(lv, start, end):
    n = (end - start - 8) // 4
    if n < 8:
        return None
    ws = struct.unpack_from(f"<{n}I", lv.data, start + 8)
    clen = cat_len(lv)
    best = None
    for k in range(4, min(n, 64) + 1):
        if not is_vertex(ws[k - 1]):
            continue
        quads, ok = [], True
        for j in range(k, n - 1, 2):
            idx, cell = ws[j], ws[j + 1]
            if cell == 0 or cell >= clen or cell % CELL:
                ok = False
                break
            v = [(idx >> (6 * m)) & 63 for m in range(4)]
            if max(v) >= k:
                ok = False
                break
            quads.append((v, cell // CELL))
        if ok and quads and (best is None or len(quads) > len(best[1])):
            best = (k, quads)
    if not best:
        return None
    k, quads = best
    return dict(at=start, verts=[vertex(w) for w in ws[:k]], quads=quads)


def read_cell(lv, i):
    """One catalogue cell. `corners` are its four UV pairs in quad order."""
    o = lv.cells + CELL * i
    d = lv.data
    us = (d[o], d[o + 4], d[o + 8], d[o + 10])
    vs = (d[o + 1], d[o + 5], d[o + 9], d[o + 11])
    return dict(clut=d[o + 2], tpage=d[o + 6], u=min(us), v=min(vs),
                w=max(us) - min(us) + 1, h=max(vs) - min(vs) + 1,
                corners=tuple(zip(us, vs)))


def draw(lv, batches, scale=4, pad=8):
    pal = cluts(lv)
    atlas = atlas_bytes(lv)
    pts = [(v[0], v[1]) for b in batches for v in b["verts"]]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    W = (x1 - x0) * scale + 2 * pad
    H = (y1 - y0) * scale + 2 * pad
    buf = bytearray(W * H * 4)
    for b in batches:
        for v, cell in b["quads"]:
            c = read_cell(lv, cell)
            if c["clut"] >= CLUT_COLS or (c["tpage"] >> 7) & 3:
                continue
            px = ((c["tpage"] & 0xF) - PAGE_X0) * PAGE_TEXELS
            py = ((c["tpage"] >> 4) & 1) * 256
            if px < 0 or px >= ATLAS_TEXELS:
                continue
            cl = pal[c["clut"]]
            qs = [b["verts"][i] for i in v]
            qx0, qx1 = min(q[0] for q in qs), max(q[0] for q in qs)
            qy0, qy1 = min(q[1] for q in qs), max(q[1] for q in qs)
            sw, sh = (qx1 - qx0) * scale, (qy1 - qy0) * scale
            if sw <= 0 or sh <= 0:
                continue
            for sy in range(sh):
                ty = py + c["v"] + c["h"] * sy // sh
                if ty >= ATLAS_ROWS:
                    break
                oy = (qy0 - y0) * scale + sy + pad
                if not 0 <= oy < H:
                    continue
                for sx in range(sw):
                    tx = px + c["u"] + c["w"] * sx // sw
                    if tx >= ATLAS_TEXELS:
                        break
                    idx = texel(atlas, tx, ty)
                    col = cl[idx]
                    if not col:
                        continue
                    ox = (qx0 - x0) * scale + sx + pad
                    if 0 <= ox < W:
                        o = (oy * W + ox) * 4
                        buf[o:o + 4] = bytes(rgba(col))
    return W, H, bytes(buf)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--batch", type=int, default=None, help="draw one batch; omit for all")
    ap.add_argument("--scale", type=int, default=4)
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    lv = Level(open_disc(), a.level)
    offs = batch_offsets(lv)
    ends = offs[1:] + [min([x for x in lv.ptrs + [lv.clut] if x > offs[-1]] or [lv.clut])]
    bs = [b for b in (parse_batch(lv, s, e) for s, e in zip(offs, ends)) if b]
    print(f"L{a.level} {lv.name}: {len(offs)} batch offsets, {len(bs)} parsed")
    for i, b in enumerate(bs):
        zs = [v[2] for v in b["verts"]]
        print(f"   batch {i:2d} @0x{b['at']:06x}  {len(b['verts']):3d} verts  "
              f"{len(b['quads']):3d} quads  z {min(zs):4d}..{max(zs):4d}")
    pick = [bs[a.batch]] if a.batch is not None else bs
    W, H, buf = draw(lv, pick, a.scale)
    os.makedirs(a.out, exist_ok=True)
    name = f"{a.out}/L{a.level}_mesh" + (f"_b{a.batch}" if a.batch is not None else "") + ".png"
    write_png(name, W, H, buf, keep_alpha=False)
    print(f"  wrote {name} ({W}x{H})")
