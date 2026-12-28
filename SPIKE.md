# Recon spike: Disney's Hercules Action Game (PlayStation, NTSC v1.1)

**Verdict: go — and the map is built.**
This document is the record of the reverse engineering; the map it concluded was worth building now exists, and [README.md](README.md) is how to use it.
Every one of the nine ENGINE1 levels assembles from the disc into a finished picture, with every object the game places on it.

Two things were still open when this was a spike and are now closed:
**the per-batch world transform**, which turned out to be a tile grid ([Assembling a level](#assembling-a-level)), and **the object table** ([Objects](#objects)).

Read [CHANGED.md](CHANGED.md) alongside this: it records what each file ported from MetalSlugMap needed, which is the other half of the exercise.

## How to reproduce anything here

```bash
export HERCULES_DISC="/path/to/Disney's Hercules Action Game (v1.1).bin"
python3 tools/herc_disc.py                 # the disc as a tree
python3 tools/herc_level.py                # every level container, region by region
python3 tools/herc_art.py --level 7        # every texture cell of a level, in colour
python3 tools/herc_mesh.py --level 7       # geometry batches, decoded and drawn textured
python3 tools/herc_map.py --level 5 --section 0    # a whole level, assembled
python3 tools/herc_world.py                # every level: size, layers, objects
python3 tools/herc_build.py                # the viewer's images and JSON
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

Two-thirds of the disc is video.
The game itself is 25 MB.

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

The table's engine column and the level files' magic words are independent observations that agree perfectly:
the three levels the table assigns to ENGINE3 are exactly the three files whose magic is `i1.a` rather than `i2.x`.
Three of three against a one-in-220 chance of coincidence.
Two more checks say the same thing — `ENGINE1.` contains the string `i2.5` and not `i1.a`, `ENGINE3.` contains `i1.a` and not `i2.5`;
and ENGINE1's own per-level table at `0x8006c2b0` holds a resident size for all nine of its levels and **zero** for levels 2, 8 and 10.

## The level container

Both versions are the same format with one extra pointer in `i1.a`.
The grammar below is the engines' own, read out of ENGINE1's header parser at `0x80048250` and video-memory upload at `0x80039720`, and ENGINE3's at `0x800456c0` and `0x80039050`.

**A pointer field holds a self-relative offset.**
The region it names begins at *the field's own address* plus the value, low bits cleared:

```
target = field_offset + (value & ~3)        # ~1 in ENGINE3's pointer run
```

This one rule explains everything that looked strange about the raw header.
The pointer values fall into chains exactly four apart — `p1 = p0 + 0x5FFFC` in every level, and `0x5FFFC` is `0x60000 - 4` — because consecutive fields naming adjacent regions differ by the field stride, not by anything in the data.
Every "minus four" in an early reading of this header was the same artefact.

| Field (`i2.x` / `i1.a`) | Region | Size |
| --- | --- | --- |
| `0x14` / `0x18` | **atlas** — 4-bit texture atlas, a raw slice of video memory | exactly `0x60000` |
| `0x18` / `0x1c` | **atlas2** — second texture slice | `0x1C000` used |
| `0x1c` / `0x20` | **clut** — palette bank | exactly `0x3F00` = 504 sixteen-colour CLUTs |
| `0x20` / `0x24` | **shade** — one 256-entry palette | exactly `0x200` |
| `0x24` / `0x28` | geometry batches and quad lists | varies |
| `0x28` / `0x2c` | **cells** — texture-cell catalogue | varies |
| `0x2c` / `0x34` | level tint, three bytes | 4 |

The three fixed sizes hold in all twelve levels, and the `i1.a` files **end exactly at `shade + 0x200`** — `L2.1` is 843,560 bytes and the computed end is 843,560.
That is as strong a confirmation of a layout as a file can give.

The upload routine names the video-memory destinations outright:

| Region | Destination RECT (halfwords) |
| --- | --- |
| atlas | `x=384, y=0, w=384, h=512` |
| atlas2 | `x=768, y=256, w=256, h=224` |
| clut bank | `x=768, y=480, w=256, h=32` |
| shade | uploaded as one 256-entry palette (CLUT id 30292 in ENGINE1, 39221 in ENGINE3) |

### The two headers differ past the pointers

ENGINE1's header continues with `n+4` more pointers (`n` = the u16 at `+0x08`) and then **five arrays of 4-byte elements** whose lengths are the u16s at `+0x0c`, `+0x0e`, `+0x10`, `+0x12`, `+0x0a`.
Medusa Battle's header says 53, 16, 1, 0, 0 and the file holds exactly 53 + 16 + 1 records before the catalogue begins.

ENGINE3's header is **not** that layout, which an early pass assumed and which produced a nonsense 966-pointer header.
Its parser reads seven u16s at `+0x08`…`+0x15` and stores six of them **as bytes** — they are per-level scalars, not array lengths — and only `+0x0a` is a count, of a pointer run beginning at `+0x38`.
Those pointers are all valid (32, 16 and 6 of them, every one landing inside its file) and each names a fixed ~6 KB chunk opening `(u16 12, u16 N)`.
One of the scalars is clamped: the engine stores `min(value, 6)`.

## The artwork

### It is not TIM, and the level containers are not compressed

`tim.py` and `vram.py` came over from MetalSlugMap and both report the same thing: **0 TIM records, 0.0% coverage, in every level file.**
The magic-word scan and the length-validated record walk — the walk being the one that mattered on Metal Slug, where the magic word turned out to be optional — agree.

Nothing in a level container is compressed.
Every region's size is exactly its uncompressed size, the art renders directly from the file with no decode step, and zlib still finds 63–79% redundancy in an atlas, which nothing already compressed would leave.
**The `/SD*` sprite banks are the exception** — see below.

### Finding the atlas

The big fixed region has a row pitch of 768 bytes, and the measurement is not close:

| Level | best pitch | runner-up |
| --- | --- | --- |
| L0 | **768 → 1.82** | 896 → 22.23 |
| L4 | **768 → 5.44** | 128 → 67.42 |
| L7 | **768 → 4.68** | 192 → 39.58 |

(Mean absolute byte difference between adjacent rows; lower is smoother.)
768 bytes is 384 halfwords, which is exactly the width of the upload RECT the code turned out to specify.

### It is 4-bit, and an 8-bit reading is a trap

The first render treated the atlas as 8 bits per pixel at 768×512 and produced a completely coherent picture — grass tufts, bark, rock, columns, cleanly bounded cells.
It was wrong.
Two 4-bit texels packed in a byte vary smoothly, so an 8-bit reading of 4-bit art *looks right*, and no amount of staring settles it.
What settles it is the palette structure: the bank holds **sixteen-entry** CLUTs, each opening with `0x0000` for transparent, `0x3F00 / 32 = 504` of them in every level, aligned to the byte.
The `tpage` words in the cell catalogue independently say colour mode 0, which is 4-bit.

### The CLUT bank is palettes across, shade levels down

The bank is 256 halfwords wide, so **16 palettes per row**, and 32 rows.
The renderer picks its palette as `30768 + (shade << 6)`, and `30768` is `(480 << 6) | 48` — exactly the CLUT id of the bank's first slot given the upload RECT.
Adding 64 to a CLUT id steps one row down, so **a column is a palette and a row is a shade level**.

Measured rather than assumed:
down a column in Forest of Centaurs the palettes form a brightness ladder at constant hue (luminance 4.2 → 6.5, maximum hue drift 0.149), while across a row the hue drifts 0.31–0.69, so columns really are different palettes.
In the arena levels — Medusa Battle, Hydra Battle — every row is byte-identical, which is what a level with no depth cueing should look like.

And a catalogue cell names **only the column**: the clut field is 0–15 in 99.8–100% of cells in every level.
So extracting at shade row 0 is correct, which is what `herc_art.py` does.
An earlier guess of "63 palettes at 8 shade levels" was wrong; it is 16 by 32.

An attempt to pin the palette by brute force **failed, and the failure is worth recording**:
scoring every candidate 512-byte window by how similar adjacent texels' colours come out picks the *smoothest* table, and the winner (score 5.9 against a median of 21.1 — a real, strong signal) was the luminance-sorted `shade` LUT, not a CLUT at all.
A smoothness metric rewards sortedness; it cannot tell a palette from a ramp.

### Cells

The catalogue is twelve bytes per cell, laid out as the UV half of a PlayStation textured quad:

```
u0 v0 clut(u16)      u1 v1 tpage(u16)      u2 v2 u3 v3
```

`tools/herc_art.py` follows the atlas, the bank and the catalogue and writes every cell of a level as one sheet in its own colours.
Visit to Thebes comes off as cream marble, blue-grey stone, crimson awnings, gold friezes and gilded statue fragments; Medusa Battle as cobblestone paving, carved masonry and circular mosaic floors.
Cell counts run 82 (Playroom) to 2,715 (Training Ground).

## Where the level's geometry lives

**In a table, not in code** — the opposite of Metal Slug X's answer, and the most important finding of the spike.
The whole chain is now decoded:

```
header array a2  ->  geometry batch  ->  quad  ->  cell  ->  atlas texels
```

**`a2` is a self-relative pointer array** (100% of its targets land inside the file, in every level) and each target is a **geometry batch**:
an 8-byte header, an array of vertex words, then an array of 8-byte quads.
Batches are variable length.

**A vertex is one 32-bit word holding three signed bytes** — x at bits 0–7, y at bits 8–15, z at bits 24–31, with bits 16–23 carrying y's sign extension.
That is the vertex loader at `0x8004620c` reading it, and the data obeys it: positive components leave `0x00` there, negative leave `0xFF`.
A second path at `0x80046284` computes `64 - x`, so objects can be mirrored.

**A quad is two words.**
The first packs **four 6-bit vertex indices** at bits 0, 6, 12 and 18, with the top byte as flags:

```
andi $v0, $a1, 63                     ; vertex 0
sra $a1,$a1,3 ; andi $a0, $a1, 504    ; vertex 1, pre-scaled by 8
sra $a1,$a1,6 ; andi $v1, $a1, 504    ; vertex 2
sra $a1,$a1,6 ; andi $v0, $a1, 504    ; vertex 3
```

The second word is **a byte offset into the cell catalogue**, naming the texture the quad wears — and that is the link that closes the chain.
Every one of the 20 quads in Medusa Battle's first batch is an exact multiple of 12, the catalogue's record size, and across the nine ENGINE1 levels 88–96% of quad records satisfy that (the shortfall is the crude scan picking up vertex words, not bad data).
The first batch's quads read as vertices (0,1,2,3), (4,5,6,7), (8,9,0,0) — a quad, a quad, and a triangle written as a degenerate quad.

Vertices are then fed to the geometry coprocessor and perspective-transformed (`RTPT`);
the primitive built is `0x2c` (`POLY_FT4`) or `0x3c` (`POLY_GT4`), the codes appearing as the literals `lui $v0, 0x2c00` and `ori $v0, $v0, 60`.
The console's scratchpad holds the *transformed* vertices, not source data — an earlier reading of it as "position plus UV" was wrong; UVs come from the catalogue via the quad's cell offset.

`tools/herc_mesh.py` implements all of this and draws batches textured.
It parses 3–59 batches per level (the parser needs the vertex/quad split, which the header does not state, so it measures it — the longest prefix that reads as vertices while everything after reads as valid quads) and the output is recognisable textured geometry:
Medusa Battle's first batch is a slab of green-grey temple stone, correctly mapped.

## Assembling a level

The placement layer is a **tile grid**, and it turned out to be the thing that also explains the streamed tail.

A level is a stack of layers.
Each layer is a **column-major grid of 64-unit cells**, and each cell is one 32-bit word:

| bits | meaning |
| --- | --- |
| 0 | mirror the piece horizontally |
| 1–10 | 1-based index into the header's `a1` array; 0 means an empty cell |
| 11–31 | further attributes, not decoded |

That is the walker at `0x800489ec` reading it: `a2 = (a0 & 2046) >> 1` for the index, `a0 & 1` for the mirror, and `column = (x - origin*64) >> 6` for the 64-unit cell size.
The mirror is corroborated twice — the walker computes `63 - x` for a mirrored cell, and the vertex loader has a second path at `0x80046284` computing `64 - x`.

An `a1` entry is a pair of self-relative offsets.
Its **low halfword, scaled by four**, reaches a small mesh piece — 100% of them land in the gap between the header arrays and the cell catalogue, in every level.
The piece is laid out as a 4-byte header (`s16`, `u8` vertex count, `u8` quad count), then the vertex words, a pad word, then the quads.
**Every record's length matches that arithmetic exactly** — 4 verts and 1 quad is 32 bytes, 12 and 3 is 80, 6 and 2 is 48 — which is what confirmed the layout.

**The grids are the streamed tail.**
They sit past `resident` in the level file, which is why ENGINE1's level loader never reads them: the engine pulls them in as a separate per-level file slot.
The store begins `u16 origin, u16 width[layer]…` padded to `((layers + 2) >> 1) * 2` halfwords, then the grid blocks back to back.
The layer count and grid height come from the container's own `ptr0` region, as `(u16 layers, u16 ?, u16 full width, u16 height)`.

The check that settles it:
read the entire tail of every ENGINE1 level as grid blocks of the header's shape and **not one cell in any block carries an out-of-range tile index** — 22 blocks in Training Ground, 43 in Forest of Centaurs, 57 in Visit to Thebes, and exactly the header's count in the five short levels (2, 2, 2, 3, 5).
The short levels' tails hold exactly one section and nothing else; the long levels hold several, with under a sector of slack.

`tools/herc_map.py` puts it together, and the output is the deliverable:
Training Ground comes out as a grove of trees with wooden training rigs, statues and a rock face across 8832×1024;
Visit to Thebes as a marble cityscape with crimson roofs, gold-capped columns, staircases and planters;
Nessus Battle as a wooded riverbank;
Forest of Centaurs' second section as waterfalls over golden rock under a canopy.

## Objects

Every level carries a flat table of the objects it places, and the layer header points at it backwards: the `s16` at `+10` is a negative self-relative offset, and the `u16` at `+8` is the count.

That count **matches the table exactly in all nine levels** — 451 in Training Ground, 283 in Forest of Centaurs, 575 in Visit to Thebes, 93 in Battle of Titans, 6, 2, 2, and none in Playroom or Vortex of Souls.
A record is eight bytes:

```
u16 x        world pixels, spanning the whole level across all its sections
u16 y        world pixels
u16 layer    always a multiple of 128, so the layer index sits in bits 7 and up
u16 kind     the game's own object number
```

Two checks say the coordinates are world-wide rather than per-section:
Training Ground's objects run to x = 31681 against a level 500 cells (32000 px) wide, and Forest of Centaurs' to 19118 against 310 cells (19840 px).
That is also what pinned how sections tile — the container's `full width` field is the level's real width, so a section covers `block width` cells of it and the sections lie side by side.

**The kinds have no names anywhere in the engine.**
The table's own pointer is stored into a global that nothing in ENGINE1 ever reads, which places the interpretation in the per-level code overlays (`/OV/OV<n>.`) — one dispatch per level, which is also why the same kind number means different things in different levels.
Recovering names means disassembling twelve overlays; it was not done, and the map ships the numbers with `annotations.json` as the place curated names go.

### What that rules out

- **An Oddworld fixed-camera screen grid.**
  No cell-addressed camera structure, and the draw path is a perspective transform, not a screen-aligned blit of pre-rendered backdrops.
- **The first pass's claim that there is no tilemap.**
  There is one, and saying otherwise was the biggest wrong call of the spike.
  What misled me is that the grid indexes *meshes* rather than texture cells, and lives in a part of the file the level loader never touches — so neither the container walk nor the draw path pointed at it.
  It took the grid walker's own code to find.
  The Metal Slug comparison still holds in shape, though: a tile list and a tilemap, with a mesh where Metal Slug has a bitmap tile.
- **Metal Slug X's "there is no table" answer for object placement.**
  There plainly is one.
  `ptr0`'s region in Medusa Battle holds 8-byte records reading as `(x, y, flags, kind)` with x spread from 232 to 6016 and y clustered from 676 to 752 — a handful of things standing on a floor, which is what a boss arena should look like.
- **`ptr2` and `ptr3` being a parallel pair.**
  They are equal length in Playroom (`0x378` each) and nowhere else — L1 has `0x56c`/`0x280`, L3 `0xdf4`/`0xa44`.
  A one-level coincidence, not a structure.
- **`a1` being a pointer array.**
  Only 45 of 53 of its "targets" land inside the file, against 16 of 16 for `a2` and 3 of 3 for `a3`.
  `a1` is a table of `(u16, u16)` records; the resemblance was mine, not the format's.

## The streamed tail, resolved

Nine level files carry data past `resident`, the size ENGINE1's level loader reads.
That loader takes `((resident >> 11) + 2) << 11` bytes — the resident image rounded up plus two sectors of slack — and never touches the rest.

**The rest is the tile grid store**, loaded through a separate per-level file slot.
That was worth chasing rather than filing as dead space:
an earlier pass had it characterised (96.6–100% of its words fit the packed 24-bit format, against 0.6% for random bytes, and it is unique to its own level) but not identified, and identifying it is what produced the maps.

## The sprite banks are the only compressed thing on the disc

The 106 `/SD*` banks share the `i1.4` magic with nothing else and are structured as `{magic, u16 frame count, u16 kind, u32 offset table, frames}`, the offsets carrying a byte offset in the top 24 bits and flags in the low byte, relative to the end of the table.
In the small banks every offset is ascending and inside the file.

The frames themselves are compressed, and this is the one place the "nothing is compressed" finding does not hold:

| | entropy | zlib still shrinks it to |
| --- | --- | --- |
| `/SD` bank payloads | 6.55–7.21 | **60–86%** |
| level atlas (raw 4-bit) | 3.28–5.03 | 21–37% |
| level tail (packed words) | 3.30 | 6.3% |
| `/TI` screen (raw 16-bit) | 4.94 | 28.1% |

A nominal 32×32 frame occupies 180 bytes where raw 4-bit would need 512.
The banks are also **not** meshes — 1.3–5.0% of their words fit the vertex format, against 0.4% for random bytes.
The compression scheme is not identified.

## Verdict

**Go, and the first deliverable is already made.**
All nine ENGINE1 levels render.

Everything is measured rather than argued:
nothing in a level container is compressed;
the container is specified field by field against both engines' own parsers, with three sizes exact across all twelve levels and the ENGINE3 files ending precisely where the layout predicts;
every level has a name and a known engine;
the artwork extracts in convincing colour;
the tile grid decodes with zero invalid cells anywhere in any level;
and the whole path from grid cell to texel is implemented.
There is no community decompilation to lean on, and there does not need to be — the four PS-EXEs carry their own load addresses in their headers, so any routine can be disassembled at the right address for free, which is the ground truth Metal Slug had to recover the hard way.

The depth worry from the first pass is gone.
A vertex's three components are signed bytes, so a piece spans at most 256 units and sits inside a 64-unit grid cell;
the levels are flat tile grids after all, and an orthographic projection is not an approximation but what the data describes.
Measured z extents run `-128..112`.

What a viewer needs beyond this is ordinary work rather than reverse engineering: composing a level's sections into one image, rendering at a sensible scale, and cutting tiles for the web.
`herc_map.py` is a straightforward pure-Python rasteriser and is slow — a minute or so for a large level — which is a performance problem, not a knowledge one.

## Loose ends that remain

- **Object kind names**, as above — the largest gap, and the one that would most improve the map.
  They live in twelve per-level overlays.
- **The per-cell attribute bits** (11 and up) — almost certainly collision and draw ordering, since a level's grids hold far more non-empty cells than drawable ones.
  Decoding them would give the map collision outlines, which is what OddworldMap draws as `lines`.
- **The `a1` entry's high halfword**, which the grid walker dereferences separately from the low one.
- **The `/SD*` compression scheme**, and therefore the character and enemy sprites — which would give objects icons instead of coloured diamonds.
  Attempted and abandoned for now, with the ground gained recorded:
  a bank is `{magic, u16 frame count, u16 kind, u32 offset table, frames}`, the offsets sit in the top 24 bits of their entry relative to the table's end, and **only the first frame carries a header** — 8 bytes, then a u32, then `u16 w, u16 h` (32x32 in `S1.6`), then two sixteen-entry CLUTs.
  Every later frame is payload alone, sharing that header.
  The payload is compressed roughly five to one against raw 4-bit, and the codec is not identified:
  the decompressor did not fall out of a scan for shift-dense code, and the frame table is not read with a plain `lw` plus `srl 8` anywhere in the three executables, so the entry is unpacked some other way.
  Cracking it is a self-contained sub-project.
- **ENGINE3's geometry layout.**
  Its container and artwork regions are confirmed and its pointer run decodes into fixed ~6 KB chunks, but those chunks are not parsed, so the three 3D levels have art but no map.
- **The `a2` geometry batches**, decoded by `herc_mesh.py` but not placed.
  They are a separate system from the grid pieces — bigger meshes reached through object descriptors — and are presumably animated and interactive scenery rather than static backdrop.

## How much is shared with the sibling maps

Worth stating plainly, since it was the reason for keeping [CHANGED.md](CHANGED.md).

**Nothing in the data layer is shared, and nothing could have been.**
Oddworld's levels are a grid of pre-rendered camera images with TLV records on top;
Metal Slug X's are a tile list plus a tilemap over bitmap tiles;
Hercules' are a tile grid over *meshes*, with a texture-cell catalogue below that and a 4-bit atlas below that.
Three games, three unrelated shapes.
What ported unchanged was small and low: an ISO9660 raw-sector reader, an RGB555 unpacker, a PNG writer, and a MIPS decoder given its load address.
Every structure-aware module had to be written twice.

**The viewer is where sharing is real, but not as an engine.**
Hercules' data model is levels holding one flat world plus objects; Oddworld's is levels holding paths holding cameras.
A shared model would have to be the union of two things that agree on almost nothing.
What genuinely repeats is the *interaction shell*:
a canvas with a live-pointer map so a pinch works, world-to-screen transforms, hash permalinks, a search box with a results list, a sidebar of toggles persisted to `localStorage`, a minimap.
That is a component library, not a framework — and it is what this viewer reimplements rather than imports, because there is nothing to import from yet.
