"""Assemble a level from its tile grid.

A level is a stack of layers, each a column-major grid of 64-unit cells. A cell
names an entry in the header's `a1` array, whose low halfword is a self-relative
offset (scaled by four) to a small mesh; bit 0 of the cell mirrors that mesh.
The grids live past the resident image, in the part of the file the level loader
never reads -- the engine pulls them in as a separate per-level slot.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level, ATLAS_ROWS, ATLAS_TEXELS, PAGE_TEXELS, PAGE_X0
from herc_art import atlas_bytes, cluts, texel, CLUT_COLS
from herc_mesh import is_vertex, vertex, read_cell, CELL
from png import write_png
from vram import rgba

TILE = 64


def layers(lv):
    """(origin, [width per layer], grid base) from the head of the grid store."""
    t = lv.data[lv.resident:]
    n = struct.unpack_from("<H", lv.data, lv.ptrs[0])[0]
    if len(t) < 4 + 2 * n:
        return None
    origin = struct.unpack_from("<H", t, 0)[0]
    widths = list(struct.unpack_from(f"<{n}H", t, 2))
    return origin, widths, (((n + 2) >> 1) * 2) * 2


def grids(lv):
    """Every grid block the store holds.

    The header names how many layers a section has, but the store runs on past
    that: the long levels carry several sections of the same shape, so the block
    count is what fits rather than what the header says.
    """
    g = layers(lv)
    if not g:
        return []
    _, widths, base = g
    w = widths[0]
    h = struct.unpack_from("<H", lv.data, lv.ptrs[0] + 6)[0]
    t = lv.data[lv.resident:]
    out, at = [], base
    while at + w * h * 4 <= len(t):
        out.append((w, h, struct.unpack_from(f"<{w * h}I", t, at)))
        at += w * h * 4
    return out


def a1_entries(lv):
    a1 = [x for x in lv.arrays() if x[0] == "a1"][0]
    _, a, _, n = a1
    out = []
    for k in range(n):
        o = a + 4 * k
        lo = struct.unpack_from("<h", lv.data, o)[0]
        out.append(o + lo * 4)
    return out


# Bit 7 of a quad's flag byte says its second word is not a catalogue offset.
# Across all nine levels not one unflagged quad has an invalid offset, and 242
# flagged ones do -- so the flag is the rule, and rejecting a whole piece over
# them cost Forest of Centaurs 1,495 cells.
UNTEXTURED = 0x80


def parse_piece(lv, at):
    """A grid mesh: 4-byte header, nverts vertex words, a pad word, nquads quads."""
    nv, nq = lv.data[at + 2], lv.data[at + 3]
    if not nv or nv > 64:
        return None
    vs = struct.unpack_from(f"<{nv}I", lv.data, at + 4)
    if not all(is_vertex(w) for w in vs):
        return None
    qat = at + 4 + 4 * nv + 4
    if qat + 8 * nq > len(lv.data):
        return None
    quads = []
    for j in range(nq):
        idx, cell, _extra = struct.unpack_from("<IHH", lv.data, qat + 8 * j)
        v = [(idx >> (6 * m)) & 63 for m in range(4)]
        if max(v) >= nv:
            return None
        if (idx >> 24) & UNTEXTURED:
            continue
        if cell % CELL:
            return None
        quads.append((v, cell // CELL))
    return [vertex(w) for w in vs], quads


def render(lv, blocks, scale=1):
    gs = grids(lv)
    if not gs:
        return None
    w, h = gs[0][0], gs[0][1]
    ents = a1_entries(lv)
    pal = cluts(lv)
    atlas = atlas_bytes(lv)
    W, H = w * TILE * scale, h * TILE * scale
    buf = bytearray(W * H * 4)
    drawn = 0
    for bi in blocks:
        if not 0 <= bi < len(gs):
            continue
        cells = gs[bi][2]
        for c in range(w):
            for r in range(h):
                cell = cells[c * h + r]
                idx = (cell >> 1) & 0x3FF
                if not idx or idx > len(ents):
                    continue
                piece = parse_piece(lv, ents[idx - 1])
                if not piece:
                    continue
                verts, quads = piece
                flip = cell & 1
                for v, ci in quads:
                    cd = read_cell(lv, ci)
                    if cd["clut"] >= CLUT_COLS or (cd["tpage"] >> 7) & 3:
                        continue
                    px = ((cd["tpage"] & 0xF) - PAGE_X0) * PAGE_TEXELS
                    py = ((cd["tpage"] >> 4) & 1) * 256
                    if px < 0 or px >= ATLAS_TEXELS:
                        continue
                    cl = pal[cd["clut"]]
                    qs = [verts[i] for i in v]
                    xs = [TILE - q[0] if flip else q[0] for q in qs]
                    ys = [q[1] for q in qs]
                    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
                    sw, sh = (x1 - x0) * scale, (y1 - y0) * scale
                    if sw <= 0 or sh <= 0:
                        continue
                    ox0, oy0 = (c * TILE + x0) * scale, (r * TILE + y0) * scale
                    for sy in range(sh):
                        ty = py + cd["v"] + cd["h"] * sy // sh
                        oy = oy0 + sy
                        if ty >= ATLAS_ROWS or not 0 <= oy < H:
                            continue
                        row = oy * W
                        for sx in range(sw):
                            tx = px + cd["u"] + cd["w"] * sx // sw
                            if tx >= ATLAS_TEXELS:
                                break
                            col = cl[texel(atlas, tx, ty)]
                            if not col:
                                continue
                            ox = ox0 + sx
                            if 0 <= ox < W:
                                o = (row + ox) * 4
                                buf[o:o + 4] = bytes(rgba(col))
                    drawn += 1
    return W, H, bytes(buf), drawn


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--block", type=int, default=None, help="one grid block")
    ap.add_argument("--section", type=int, default=0, help="composite one section's layers")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    lv = Level(open_disc(), a.level)
    g = layers(lv)
    gs = grids(lv)
    nlay = struct.unpack_from("<H", lv.data, lv.ptrs[0])[0]
    print(f"L{a.level} {lv.name}: {len(gs)} grid blocks of {gs[0][0]}x{gs[0][1]}, "
          f"{nlay} layers per section, {len(gs) // nlay} sections")
    if a.block is not None:
        blocks, tag = [a.block], f"b{a.block}"
    else:
        lo = a.section * nlay
        blocks, tag = list(range(min(lo + nlay - 1, len(gs) - 1), lo - 1, -1)), f"s{a.section}"
    got = render(lv, blocks)
    if not got:
        sys.exit("no grid")
    W, H, buf, drawn = got
    os.makedirs(a.out, exist_ok=True)
    name = f"{a.out}/L{a.level}_map_{tag}.png"
    write_png(name, W, H, buf, keep_alpha=False)
    print(f"  blocks {blocks}: {W}x{H}, {drawn} quads -> {name}")
