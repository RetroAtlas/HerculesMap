# Recon spike: Disney's Hercules Action Game (PlayStation, NTSC v1.1)

**Verdict: go** — with the next step being a second, narrow spike rather than a viewer. Everything a map needs is on the disc as data: nothing is compressed, nothing is compiled into per-level code, the artwork already comes off in its true colours, and the level container is now specified field by field against the engine's own parser. What is not yet decoded is the layer that places artwork in the world, and that layer is an indexed textured **mesh** drawn through the geometry coprocessor — not a tilemap and not a camera grid. That is a bigger build than either sibling project, and the one question that decides how much bigger is untested. See [Verdict](#verdict).

Read [CHANGED.md](CHANGED.md) alongside this: it records what each file ported from MetalSlugMap needed, which is the other half of the exercise.

## How to reproduce anything here

```bash
export HERCULES_DISC="/path/to/Disney's Hercules Action Game (v1.1).bin"
python3 tools/herc_disc.py                 # the disc as a tree
python3 tools/herc_level.py                # every level container, region by region
python3 tools/herc_art.py --level 7        # every texture cell of a level, in colour
python3 tools/herc_code.py --file ENGINE1. --at 0x80039720 --count 60
```

Nothing extracted from the disc is committed, and `out/` is ignored.

## What is on the disc

307 files in 16 directories, 307 distinct basenames — so `disc.py`'s basename keying holds, which had to be checked because Metal Slug X's disc was flat and this one is not.

| Directory | Holds |
| --- | --- |
| `/LV` | **`L0.1`…`L11.1` — the twelve levels.** 0.45–0.88 MB each, 8.3 MB total |
| `/OV` | `OV0.`…`OV11.` — twelve code overlays, one per level (`OV4.` is an 8-byte stub) |
| `/EX` | `ENGINE1.`, `ENGINE3.`, `TITLE.` — three PS-EXEs |
| `/SD1` `/SD3` `/SD4` | 106 sprite/animation banks, magic `i1.4` |
| `/TI` `/CR` | 81 full-screen 16-bit images: title cards, level intros, 30 credit screens |
| `/TT` `/STP` `/LD` `/DM` | title art with separate 256-colour palettes, two 64 KB blobs, a loading screen, eight demo recordings |
| `/SND` | 39 music and effect banks; `MU.4`/`SEQ.00` carry `pQES` sequence data |
| `/MV` `/XA` | 27 movies (248 MB) and 6 XA streams (19 MB) |
| root | `SLUS_010.29`, `SYSTEM.CNF`, and `HERCULES.` — 31,752,000 bytes, exactly 180 seconds of 44.1 kHz stereo |

Two-thirds of the disc is video. The game itself is 25 MB.

### The levels have names, and there are two engines

`TITLE.` carries a twelve-entry table at file offset `0x2e25c`, stride 12, of `{name, source directory, engine}`:

| # | Level | Engine | Container |
| --- | --- | --- | --- |
| 0 | PLAYROOM | ENGINE1 | `i2.5` |
| 1 | TRAINING GROUND | ENGINE1 | `i2.5` |
| 2 | TRAINING GAUNTLET | **ENGINE3** | **`i1.a`** |
| 3 | FOREST OF CENTAURS | ENGINE1 | `i2.5` |
| 4 | NESSUS BATTLE | ENGINE1 | `i2.4` |
| 5 | VISIT TO THEBES | ENGINE1 | `i2.5` |
| 6 | HYDRA BATTLE | ENGINE1 | `i2.5` |
| 7 | MEDUSA BATTLE | ENGINE1 | `i2.5` |
| 8 | CYCLOPS CHASE | **ENGINE3** | **`i1.a`** |
| 9 | BATTLE OF TITANS | ENGINE1 | `i2.5` |
| 10 | PASSAGEWAYS TORMENT | **ENGINE3** | **`i1.a`** |
| 11 | VORTEX OF SOULS | ENGINE1 | `i2.5` |

The table's engine column and the level files' magic words are independent observations that agree perfectly: the three levels the table assigns to ENGINE3 are exactly the three files whose magic is `i1.a` rather than `i2.x`. Three of three against a one-in-220 chance of coincidence. Two more checks say the same thing — `ENGINE1.` contains the string `i2.5` and not `i1.a`, `ENGINE3.` contains `i1.a` and not `i2.5`; and ENGINE1's own per-level table at `0x8006c2b8` holds a resident size for all nine of its levels and **zero** for levels 2, 8 and 10.

## The level container

Both versions are the same format with one extra pointer in `i1.a`. The grammar below is ENGINE1's own, read out of its header parser at `0x80048250` and its video-memory upload at `0x80039720`, not guessed from the bytes.

**A pointer field holds a self-relative offset.** The region it names begins at *the field's own address* plus the value, low two bits cleared:

```
target = field_offset + (value & ~3)
```

This one rule explains everything that looked strange about the raw header. The pointer values fall into chains exactly four apart — `p1 = p0 + 0x5FFFC` in every level, and `0x5FFFC` is `0x60000 - 4` — because consecutive fields naming adjacent regions differ by the field stride, not by anything in the data. Every "minus four" in an early reading of this header was the same artefact.

| Field (`i2.x` / `i1.a`) | Region | Size |
| --- | --- | --- |
| `0x14` / `0x18` | **atlas** — 4-bit texture atlas, a raw slice of video memory | exactly `0x60000` |
| `0x18` / `0x1c` | **atlas2** — second texture slice | `0x1C000` used |
| `0x1c` / `0x20` | **clut** — palette bank | exactly `0x3F00` = 504 sixteen-colour CLUTs |
| `0x20` / `0x24` | **shade** — one 256-entry palette | exactly `0x200` |
| `0x24` / `0x28` | mesh/quad data | varies |
| `0x28` / `0x2c` | **cells** — texture-cell catalogue | varies |
| `0x2c` / `0x34` | level tint, three bytes | 4 |
| `0x30` / — | `n+4` more pointers, `n` = header u16 at `0x08` | |
| after those | five arrays of 4-byte elements | lengths are the header u16s at `0x0c`, `0x0e`, `0x10`, `0x12`, `0x0a` |

The three fixed sizes hold in all twelve levels, and the `i1.a` files **end exactly at `shade + 0x200`** — `L2.1` is 843,560 bytes and the computed end is 843,560. That is as strong a confirmation of a layout as a file can give.

The upload routine names the video-memory destinations outright:

| Region | Destination RECT (halfwords) |
| --- | --- |
| atlas | `x=384, y=0, w=384, h=512` |
| atlas2 | `x=768, y=256, w=256, h=224` |
| clut bank | `x=768, y=480, w=256, h=32` |
| shade | uploaded as one 256-entry palette to CLUT id 30292 |

`declared` (the word at file offset 4) is exactly what the engine loads into memory, matching word 0 of the per-level table at `0x8006c2b8` for all nine ENGINE1 levels. Nine of the twelve files carry 4 KB–229 KB **past** that point, which the resident load never touches; it is streamed later and is not identified.

## The artwork

### It is not TIM, and it is not compressed

`tim.py` and `vram.py` came over from MetalSlugMap and both report the same thing: **0 TIM records, 0.0% coverage, in every level file.** The magic-word scan and the length-validated record walk — the walk being the one that mattered on Metal Slug, where the magic word turned out to be optional — agree.

Nothing in the container is compressed either. Every region's size is exactly its uncompressed size (`0x60000` of atlas is `0x60000` of texels; `0x3F00` of palette is 504 CLUTs to the byte), and the art renders directly from the file with no decode step.

### Finding the atlas

The big fixed region has a row pitch of 768 bytes, and the measurement is not close:

| Level | best pitch | runner-up |
| --- | --- | --- |
| L0 | **768 → 1.82** | 896 → 22.23 |
| L4 | **768 → 5.44** | 128 → 67.42 |
| L7 | **768 → 4.68** | 192 → 39.58 |

(Mean absolute byte difference between adjacent rows; lower is smoother.) 768 bytes is 384 halfwords, which is exactly the width of the upload RECT the code turned out to specify.

### It is 4-bit, and an 8-bit reading is a trap

The first render treated the atlas as 8 bits per pixel at 768×512 and produced a completely coherent picture — grass tufts, bark, rock, columns, cleanly bounded cells. It was wrong. Two 4-bit texels packed in a byte vary smoothly, so an 8-bit reading of 4-bit art *looks right*, and no amount of staring settles it.

What settles it is the palette structure: the `clut` region is a bank of **sixteen-entry** CLUTs, each opening with `0x0000` for transparent — `0x3F00 / 32 = 504` of them, in every level, aligned to the byte. The `tpage` words in the cell catalogue independently say colour mode 0, which is 4-bit. Depth had to come from the palette, not from how the render looked.

### Cells

The catalogue is twelve bytes per cell, laid out as the UV half of a PlayStation textured quad:

```
u0 v0 clut(u16)      u1 v1 tpage(u16)      u2 v2 u3 v3
```

`tools/herc_art.py` follows the atlas, the bank and the catalogue and writes every cell of a level as one sheet in its own colours. It works: Medusa Battle comes off as cobblestone paving, carved masonry, circular mosaic floors and a face carving — a Greek temple interior, recognisably that level. Cell counts run 239 (Medusa Battle) to 2047 (Training Gauntlet).

### What is still soft about the colour

The CLUT bank is 16 palettes per video-memory row by 32 rows, and the renderer at `0x80045a80` picks its palette as `30768 + (shade << 6)` — where 30768 is `(480 << 6) | 48`, exactly the CLUT id of the bank's first slot given the upload RECT. So a row of the bank is one **shade level**, chosen at draw time from distance, and the catalogue's own `clut` byte selects within the row. Rendering with the catalogue byte as a direct bank index gives plausible colour, and it is what the sheets above use, but it is not pinned.

An attempt to pin it by brute force **failed, and the failure is worth recording**: scoring every candidate 512-byte window by how similar adjacent texels' colours come out picks the *smoothest* table, and the winner (score 5.9 against a median of 21.1 — a real, strong signal) was the luminance-sorted `shade` LUT, not a CLUT at all. A smoothness metric rewards sortedness; it cannot tell a palette from a ramp. A later test that scored candidate offsets by how many texels land on a transparent entry came out flat across every offset from −8 to +8, so it does not discriminate either.

## Where the level's geometry lives

**In a table, not in code** — the opposite of Metal Slug X's answer, and the single most important finding of the spike.

The renderer at `0x80045a80` is unambiguous. Per quad it reads one 32-bit word from an 8-byte-stride list and unpacks **four 6-bit vertex indices** from bits 0, 6, 12 and 18:

```
andi $v0, $a1, 63                     ; vertex 0
sra $a1,$a1,3 ; andi $a0, $a1, 504    ; vertex 1, pre-scaled by 8
sra $a1,$a1,6 ; andi $v1, $a1, 504    ; vertex 2
sra $a1,$a1,6 ; andi $v0, $a1, 504    ; vertex 3
```

Each index addresses an 8-byte entry in a table held in the console's scratchpad — position word plus UV/CLUT word — which is then fed to the geometry coprocessor and perspective-transformed (`RTPT`). The primitive built is `0x2c` (`POLY_FT4`) or `0x3c` (`POLY_GT4`), the codes appearing as literals `lui $v0, 0x2c00` and `ori $v0, $v0, 60`.

So a level is an **indexed textured mesh**: batches of at most 64 shared vertices, each carrying its own texture coordinate and palette, plus quad lists that name four vertices in a single word. Objects reach their mesh through packed descriptors that index the header's pointer arrays, and those arrays hold self-relative pointers under the same `field + value` rule as the header itself — `array1[i]` is dereferenced as `&array1[i] + array1[i]` at `0x80039a44`.

Confirming the shape by hand: the word `0x082040` unpacks to vertices (0, 1, 2, 2) and `0x041083` to (3, 2, 1, 1) — degenerate quads, which is how this format writes a triangle. Nothing about that reading was available before the code was read; a stride scan over the same region scores only 25–60% on a "top byte is zero" test, because the region is batched rather than a flat array.

### What that rules out

- **A Metal Slug X tile-list plus tilemap.** The cell catalogue is a genuine tile-list analogue, but nothing indexes it as a grid. Placement is per-vertex, and vertices carry their own UVs. One region does look like a 16-pixel UV grid — the last pointer region is a 256-entry table stepping by 16 — but only in some levels: 100% of steps in L0 and L11, 92.9% in L4, and **0.8% in L7, 1.2% in L9**. A grid is one thing some levels use, not the general layout.
- **An Oddworld fixed-camera screen grid.** There is no cell-addressed camera structure, and the draw path is a perspective transform with a moving viewpoint, not a screen-aligned blit of pre-rendered backdrops.
- **Metal Slug X's "there is no table" answer for object placement.** There plainly is one here. `ptr0`'s region in Medusa Battle holds 8-byte records reading as `(x, y, flags, kind)` with x spread from 232 to 6016 and y clustered from 676 to 752 — a handful of things standing on a floor, which is what a boss arena should look like.

## Verdict

**Go**, and the reasons matter more than the word.

In favour, all measured rather than argued: nothing is compressed; the artwork is already extractable and renders recognisably; the container is specified field by field with three sizes that hold across all twelve levels and a file that ends exactly where the layout predicts; every level has a name and a known engine; and object and world geometry are data structures rather than compiled code, which is the thing that stopped Metal Slug X. There is no community decompilation to lean on, but there does not need to be — the four PS-EXEs carry their own load addresses in their headers, so any routine can be disassembled at the right address for free, which is the ground truth Metal Slug had to recover the hard way.

Against, and this is a scope risk rather than a feasibility risk: **assembling a level is not compositing.** Metal Slug X's map is tiles pasted into a grid; Oddworld's is pre-rendered screens pasted onto a camera lattice. Hercules is an indexed mesh with per-vertex UVs drawn through a perspective transform, so drawing a level means transforming vertices and rasterising textured quads — a small software renderer, not a blitter. Three of the twelve levels are genuinely 3D.

The single question that decides how much bigger this is, and which this spike did **not** answer: **are the nine ENGINE1 levels planar enough to flatten?** They are side-scrollers, so their meshes are plausibly near-flat with depth used only for parallax and lighting, in which case an orthographic projection yields a clean level map and the renderer stays simple. If they are not, every map view becomes a camera choice.

Recommended next step, before any viewer work: a second narrow spike that decodes the vertex arrays and the per-batch transforms for one ENGINE1 level — Medusa Battle is the smallest, at 239 cells and 738 header records — and answers the planarity question by measuring the spread of transformed z. That is a bounded piece of work with a clear yes/no at the end, and it is the difference between a two-week map and a two-month one.

## Loose ends, honestly listed

- **ENGINE3's header counts.** Its four art regions are confirmed (and its files end exactly where they should), but its count layout is unread — `herc_level.py` reports that rather than guessing, after a first pass that assumed "`i2.x` plus four" and produced a nonsense 966-pointer header.
- **The streamed tail.** Nine levels carry 4 KB–229 KB past what the engine loads resident. A row-pitch scan gives no clean answer (best scores 9–30 with no separation), so it is not a plain image; it is probably art or audio streamed during play.
- **Which CLUT column a cell wants**, as above.
- **The five header arrays** are known to hold self-relative pointers with exact counts (Medusa Battle: 53 + 16 + 1, matching the header's `0x35`, `0x10`, `0x01` to the record) but their targets are not decoded.
- **`ptr2`/`ptr3`** are parallel arrays of equal length in Playroom (`0x378` each, 222 records); `ptr3` reads as four byte-sized vertex indices per record with each record sharing two values with the last, which is the shape of a triangle strip. Not confirmed.
- The `/SD1`, `/SD3`, `/SD4` sprite banks (`i1.4`, 106 files, 11 MB) were not opened at all. They share a magic-word family with the levels and both engines know how to read them.
