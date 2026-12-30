"""Rasterise a level.

    python3 tools/herc_render.py --level 1 --at 1240,740 --size 640x480

Cells repeat far more often than pieces do (a level holds thousands of cells over
a few hundred distinct pieces), so each piece is drawn once into its own bounding
box and then blitted, mirrored or not, wherever the grid names it.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from herc_disc import open_disc
from herc_level import Level, ATLAS, ATLAS2, ATLAS_ROWS, ATLAS_TEXELS, PAGE_TEXELS, PAGE_X0
from herc_art import atlas_bytes, atlas2_bytes, bank_row, cluts, texel, texel8, CLUT_COLS
from herc_map import TILE, a1_entries, parse_piece
from herc_mesh import read_cell
from herc_world import World
from png import write_png
from vram import rgba

STRIP = 1024


# The game draws through the geometry coprocessor with a projection distance of
# 1000, and the player moves in and out of the scene along z, so a floor is a
# surface rather than an edge. A flat x/y projection collapses every one of them
# to a line; mapping z to a vertical shear keeps the level readable as one image
# while giving those surfaces their depth back.
Z_SHEAR = 0.30


class Painter:
    def __init__(self, lv, shear=Z_SHEAR):
        self.lv = lv
        self.shear = shear
        self.pal = cluts(lv)
        self.atlas = atlas_bytes(lv)
        self.atlas2 = atlas2_bytes(lv)
        self.row = bank_row(lv)
        self.ents = a1_entries(lv)
        self.cache = {}

    def project(self, v, flip):
        x, y, z = v
        if flip:
            x = TILE - x
        return x, y - z * self.shear

    def piece(self, idx, flip):
        """(x0, y0, w, h, rgba) for one grid piece, drawn in its own box."""
        key = (idx, flip)
        if key in self.cache:
            return self.cache[key]
        got = None
        parsed = parse_piece(self.lv, self.ents[idx - 1]) if 0 < idx <= len(self.ents) else None
        if parsed:
            verts, quads = parsed
            shapes = []
            for q in quads:
                pts = [self.project(verts[i], flip) for i in q.corners]
                if q.cell is None:
                    # one texel of eight-bit art, stretched over the quad
                    shapes.append((pts, dict(clut=0, corners=((0, 0),) * 4),
                                   (bytes([q.colour]), 1, 1, 0, 0, 1)))
                    continue
                cd = read_cell(self.lv, q.cell)
                src = self.source(cd["tpage"])
                if cd["clut"] < CLUT_COLS and src:
                    shapes.append((pts, cd, src))
            if shapes:
                xs = [p[0] for sh in shapes for p in sh[0]]
                ys = [p[1] for sh in shapes for p in sh[0]]
                x0, y0 = int(min(xs)), int(min(ys))
                w = max(1, int(max(xs)) - x0 + 1)
                h = max(1, int(max(ys)) - y0 + 1)
                buf = bytearray(w * h * 4)
                for pts, cd, src in shapes:
                    self._quad(buf, w, h, [(p[0] - x0, p[1] - y0) for p in pts], cd, src)
                if any(buf[3::4]):
                    got = (x0, y0, w, h, bytes(buf))
        self.cache[key] = got
        return got

    def source(self, tpage):
        """Which video-memory slice a texture page names, and where in it.

        A level ships two: the 384-halfword atlas at x=384 covering pages 6-11,
        and a 256-halfword one at x=768, y=256 covering pages 12-15. A page is
        read at four or eight bits a texel: four fifths of Vortex of Souls'
        cells are eight-bit.
        """
        tx = tpage & 0xF
        ty = ((tpage >> 4) & 1) * 256
        deep = (tpage >> 7) & 3          # 0 = four bits per texel, 1 = eight
        if deep > 1:
            return None
        per_page = 128 if deep else PAGE_TEXELS
        if PAGE_X0 <= tx < PAGE_X0 + ATLAS_TEXELS // PAGE_TEXELS:
            w = ATLAS["w"] * (2 if deep else 4)
            return (self.atlas, w, ATLAS_ROWS, (tx - PAGE_X0) * per_page, ty, deep)
        x2 = ATLAS2["vram_x"] // 64
        if x2 <= tx < x2 + ATLAS2["w"] // 64 and ty == ATLAS2["vram_y"]:
            w = ATLAS2["w"] * (2 if deep else 4)
            return (self.atlas2, w, ATLAS2["h"], (tx - x2) * per_page, 0, deep)
        return None

    def _quad(self, buf, W, H, pts, cd, src):
        # PS1 quad winding: corners 0,1,2,3 are two triangles sharing 1-2
        uv = cd["corners"]
        for a, b, c in ((0, 1, 2), (1, 3, 2)):
            cl = self.row if src[5] else self.pal[cd["clut"]]
            self._tri(buf, W, H, (pts[a], pts[b], pts[c]), (uv[a], uv[b], uv[c]), cl, src)

    def _tri(self, buf, W, H, p, uv, cl, src):
        atlas, aw, ah, px, py, deep = src
        sample = texel8 if deep else texel
        (x0, y0), (x1, y1), (x2, y2) = p
        det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(det) < 1e-9:
            return
        lo_y = max(0, int(min(y0, y1, y2)))
        hi_y = min(H - 1, int(max(y0, y1, y2)) + 1)
        lo_x = max(0, int(min(x0, x1, x2)))
        hi_x = min(W - 1, int(max(x0, x1, x2)) + 1)
        for yy in range(lo_y, hi_y + 1):
            fy = yy + 0.5
            for xx in range(lo_x, hi_x + 1):
                fx = xx + 0.5
                l0 = ((y1 - y2) * (fx - x2) + (x2 - x1) * (fy - y2)) / det
                if l0 < -0.002:
                    continue
                l1 = ((y2 - y0) * (fx - x2) + (x0 - x2) * (fy - y2)) / det
                if l1 < -0.002:
                    continue
                l2 = 1.0 - l0 - l1
                if l2 < -0.002:
                    continue
                tx = px + int(l0 * uv[0][0] + l1 * uv[1][0] + l2 * uv[2][0] + 0.5)
                ty = py + int(l0 * uv[0][1] + l1 * uv[1][1] + l2 * uv[2][1] + 0.5)
                if not (0 <= tx < aw and 0 <= ty < ah):
                    continue
                col = cl[sample(atlas, tx, ty, aw)]
                if col:
                    o = (yy * W + xx) * 4
                    buf[o:o + 4] = bytes(rgba(col))


def blit(dst, dw, dh, src, sw, sh, dx, dy, step=1):
    for y in range(0, sh, step):
        ty = (dy + y) // step
        if not 0 <= ty < dh:
            continue
        srow, drow = y * sw * 4, ty * dw * 4
        for x in range(0, sw, step):
            o = srow + x * 4
            if not src[o + 3]:
                continue
            tx = (dx + x) // step
            if 0 <= tx < dw:
                d = drow + tx * 4
                dst[d:d + 4] = src[o:o + 4]


def crop(world, cx, cy, w, h, painter=None):
    """Render a w x h window of the level centred on (cx, cy)."""
    p = painter or Painter(world.lv)
    x0, y0 = cx - w // 2, cy - h // 2
    buf = bytearray(w * h * 4)
    for layer, col, row, cell in world.cells():
        got = p.piece((cell >> 1) & 0x3FF, not cell & 1)
        if not got:
            continue
        px, py, pw, ph, src = got
        wx, wy = col * TILE + px, row * TILE + py
        if wx + pw <= x0 or wx >= x0 + w or wy + ph <= y0 or wy >= y0 + h:
            continue
        blit(buf, w, h, src, pw, ph, wx - x0, wy - y0)
    return bytes(buf)


def strips(world, step=1, shear=None):
    """Yield (index, width, height, rgba) for each vertical slice of the level."""
    lv = world.lv
    p = Painter(lv, shear if shear is not None else Z_SHEAR)
    W, H = world.w // step, world.h // step
    sw = STRIP // step
    n = -(-W // sw)
    placed = [[] for _ in range(n)]
    for layer, col, row, cell in world.cells():
        got = p.piece((cell >> 1) & 0x3FF, not cell & 1)
        if not got:
            continue
        x0, y0, w, h, _ = got
        wx, wy = col * TILE + x0, row * TILE + y0
        lo, hi = max(0, wx // STRIP), min(n - 1, (wx + w) // STRIP)
        for k in range(lo, hi + 1):
            placed[k].append((got, wx - k * STRIP, wy))
    for k in range(n):
        buf = bytearray(sw * H * 4)
        for got, dx, dy in placed[k]:
            blit(buf, sw, H, got[4], got[2], got[3], dx, dy, step)
        yield k, sw, H, bytes(buf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, default=7)
    ap.add_argument("--at", default="640,640", help="the window's middle, in level pixels")
    ap.add_argument("--size", default="1024x768")
    ap.add_argument("--out", default="out")
    a = ap.parse_args()
    (x, y), (w, h) = (map(int, v.split(sep)) for v, sep in ((a.at, ","), (a.size, "x")))
    lv = Level(open_disc(), a.level)
    os.makedirs(a.out, exist_ok=True)
    name = f"{a.out}/L{a.level}_{x}_{y}.png"
    write_png(name, w, h, crop(World(lv), x, y, w, h), keep_alpha=False)
    print(f"L{a.level} {lv.name}: {w}x{h} around {x},{y} -> {name}")


if __name__ == "__main__":
    main()
