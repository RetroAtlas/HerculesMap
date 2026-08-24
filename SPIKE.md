# Recon spike: Disney's Hercules Action Game (PlayStation, NTSC v1.1)

**Verdict: go.** Everything a map needs is on the disc as data. Nothing in a level container is compressed, nothing is compiled into per-level code, the artwork comes off in its true colours, and the chain from level geometry down to individual texels is decoded and demonstrated end to end. Exactly one link is missing — the transform that places each geometry batch in the world — and that is now a sharply defined question rather than an open-ended one. See [Verdict](#verdict).

Read [CHANGED.md](CHANGED.md) alongside this: it records what each file ported from MetalSlugMap needed, which is the other half of the exercise.

## How to reproduce anything here

```bash
export HERCULES_DISC="/path/to/Disney's Hercules Action Game (v1.1).bin"
python3 tools/herc_disc.py                 # the disc as a tree
python3 tools/herc_level.py                # every level container, region by region
python3 tools/herc_art.py --level 7        # every texture cell of a level, in colour
python3 tools/herc_mesh.py --level 7       # geometry batches, decoded and drawn textured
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

The table's engine column and the level files' magic words are independent observations that agree perfectly: the three levels the table assigns to ENGINE3 are exactly the three files whose magic is `i1.a` rather than `i2.x`. Three of three against a one-in-220 chance of coincidence. Two more checks say the same thing — `ENGINE1.` contains the string `i2.5` and not `i1.a`, `ENGINE3.` contains `i1.a` and not `i2.5`; and ENGINE1's own per-level table at `0x8006c2b0` holds a resident size for all nine of its levels and **zero** for levels 2, 8 and 10.

## The level container

Both versions are the same format with one extra pointer in `i1.a`. The grammar below is the engines' own, read out of ENGINE1's header parser at `0x80048250` and video-memory upload at `0x80039720`, and ENGINE3's at `0x800456c0` and `0x80039050`.

**A pointer field holds a self-relative offset.** The region it names begins at *the field's own address* plus the value, low bits cleared:

```
target = field_offset + (value & ~3)        # ~1 in ENGINE3's pointer run
```

This one rule explains everything that looked strange about the raw header. The pointer values fall into chains exactly four apart — `p1 = p0 + 0x5FFFC` in every level, and `0x5FFFC` is `0x60000 - 4` — because consecutive fields naming adjacent regions differ by the field stride, not by anything in the data. Every "minus four" in an early reading of this header was the same artefact.

| Field (`i2.x` / `i1.a`) | Region | Size |
| --- | --- | --- |
| `0x14` / `0x18` | **atlas** — 4-bit texture atlas, a raw slice of video memory | exactly `0x60000` |
| `0x18` / `0x1c` | **atlas2** — second texture slice | `0x1C000` used |
| `0x1c` / `0x20` | **clut** — palette bank | exactly `0x3F00` = 504 sixteen-colour CLUTs |
| `0x20` / `0x24` | **shade** — one 256-entry palette | exactly `0x200` |
| `0x24` / `0x28` | geometry batches and quad lists | varies |
| `0x28` / `0x2c` | **cells** — texture-cell catalogue | varies |
| `0x2c` / `0x34` | level tint, three bytes | 4 |

The three fixed sizes hold in all twelve levels, and the `i1.a` files **end exactly at `shade + 0x200`** — `L2.1` is 843,560 bytes and the computed end is 843,560. That is as strong a confirmation of a layout as a file can give.

The upload routine names the video-memory destinations outright:

| Region | Destination RECT (halfwords) |
| --- | --- |
| atlas | `x=384, y=0, w=384, h=512` |
| atlas2 | `x=768, y=256, w=256, h=224` |
| clut bank | `x=768, y=480, w=256, h=32` |
| shade | uploaded as one 256-entry palette (CLUT id 30292 in ENGINE1, 39221 in ENGINE3) |

### The two headers differ past the pointers

ENGINE1's header continues with `n+4` more pointers (`n` = the u16 at `+0x08`) and then **five arrays of 4-byte elements** whose lengths are the u16s at `+0x0c`, `+0x0e`, `+0x10`, `+0x12`, `+0x0a`. Medusa Battle's header says 53, 16, 1, 0, 0 and the file holds exactly 53 + 16 + 1 records before the catalogue begins.

ENGINE3's header is **not** that layout, which an early pass assumed and which produced a nonsense 966-pointer header. Its parser reads seven u16s at `+0x08`…`+0x15` and stores six of them **as bytes** — they are per-level scalars, not array lengths — and only `+0x0a` is a count, of a pointer run beginning at `+0x38`. Those pointers are all valid (32, 16 and 6 of them, every one landing inside its file) and each names a fixed ~6 KB chunk opening `(u16 12, u16 N)`. One of the scalars is clamped: the engine stores `min(value, 6)`.

## The artwork

### It is not TIM, and the level containers are not compressed

`tim.py` and `vram.py` came over from MetalSlugMap and both report the same thing: **0 TIM records, 0.0% coverage, in every level file.** The magic-word scan and the length-validated record walk — the walk being the one that mattered on Metal Slug, where the magic word turned out to be optional — agree.

Nothing in a level container is compressed. Every region's size is exactly its uncompressed size, the art renders directly from the file with no decode step, and zlib still finds 63–79% redundancy in an atlas, which nothing already compressed would leave. **The `/SD*` sprite banks are the exception** — see below.

### Finding the atlas

The big fixed region has a row pitch of 768 bytes, and the measurement is not close:

| Level | best pitch | runner-up |
| --- | --- | --- |
| L0 | **768 → 1.82** | 896 → 22.23 |
| L4 | **768 → 5.44** | 128 → 67.42 |
| L7 | **768 → 4.68** | 192 → 39.58 |

(Mean absolute byte difference between adjacent rows; lower is smoother.) 768 bytes is 384 halfwords, which is exactly the width of the upload RECT the code turned out to specify.

### It is 4-bit, and an 8-bit reading is a trap

The first render treated the atlas as 8 bits per pixel at 768×512 and produced a completely coherent picture — grass tufts, bark, rock, columns, cleanly bounded cells. It was wrong. Two 4-bit texels packed in a byte vary smoothly, so an 8-bit reading of 4-bit art *looks right*, and no amount of staring settles it. What settles it is the palette structure: the bank holds **sixteen-entry** CLUTs, each opening with `0x0000` for transparent, `0x3F00 / 32 = 504` of them in every level, aligned to the byte. The `tpage` words in the cell catalogue independently say colour mode 0, which is 4-bit.

### The CLUT bank is palettes across, shade levels down

The bank is 256 halfwords wide, so **16 palettes per row**, and 32 rows. The renderer picks its palette as `30768 + (shade << 6)`, and `30768` is `(480 << 6) | 48` — exactly the CLUT id of the bank's first slot given the upload RECT. Adding 64 to a CLUT id steps one row down, so **a column is a palette and a row is a shade level**.

Measured rather than assumed: down a column in Forest of Centaurs the palettes form a brightness ladder at constant hue (luminance 4.2 → 6.5, maximum hue drift 0.149), while across a row the hue drifts 0.31–0.69, so columns really are different palettes. In the arena levels — Medusa Battle, Hydra Battle — every row is byte-identical, which is what a level with no depth cueing should look like.

And a catalogue cell names **only the column**: the clut field is 0–15 in 99.8–100% of cells in every level. So extracting at shade row 0 is correct, which is what `herc_art.py` does. An earlier guess of "63 palettes at 8 shade levels" was wrong; it is 16 by 32.

An attempt to pin the palette by brute force **failed, and the failure is worth recording**: scoring every candidate 512-byte window by how similar adjacent texels' colours come out picks the *smoothest* table, and the winner (score 5.9 against a median of 21.1 — a real, strong signal) was the luminance-sorted `shade` LUT, not a CLUT at all. A smoothness metric rewards sortedness; it cannot tell a palette from a ramp.

### Cells

The catalogue is twelve bytes per cell, laid out as the UV half of a PlayStation textured quad:

```
u0 v0 clut(u16)      u1 v1 tpage(u16)      u2 v2 u3 v3
```

`tools/herc_art.py` follows the atlas, the bank and the catalogue and writes every cell of a level as one sheet in its own colours. Visit to Thebes comes off as cream marble, blue-grey stone, crimson awnings, gold friezes and gilded statue fragments; Medusa Battle as cobblestone paving, carved masonry and circular mosaic floors. Cell counts run 82 (Playroom) to 2,715 (Training Ground).

## Where the level's geometry lives

**In a table, not in code** — the opposite of Metal Slug X's answer, and the most important finding of the spike. The whole chain is now decoded:

```
header array a2  ->  geometry batch  ->  quad  ->  cell  ->  atlas texels
```

**`a2` is a self-relative pointer array** (100% of its targets land inside the file, in every level) and each target is a **geometry batch**: an 8-byte header, an array of vertex words, then an array of 8-byte quads. Batches are variable length.

**A vertex is one 32-bit word holding three signed bytes** — x at bits 0–7, y at bits 8–15, z at bits 24–31, with bits 16–23 carrying y's sign extension. That is the vertex loader at `0x8004620c` reading it, and the data obeys it: positive components leave `0x00` there, negative leave `0xFF`. A second path at `0x80046284` computes `64 - x`, so objects can be mirrored.

**A quad is two words.** The first packs **four 6-bit vertex indices** at bits 0, 6, 12 and 18, with the top byte as flags:

```
andi $v0, $a1, 63                     ; vertex 0
sra $a1,$a1,3 ; andi $a0, $a1, 504    ; vertex 1, pre-scaled by 8
sra $a1,$a1,6 ; andi $v1, $a1, 504    ; vertex 2
sra $a1,$a1,6 ; andi $v0, $a1, 504    ; vertex 3
```

The second word is **a byte offset into the cell catalogue**, naming the texture the quad wears — and that is the link that closes the chain. Every one of the 20 quads in Medusa Battle's first batch is an exact multiple of 12, the catalogue's record size, and across the nine ENGINE1 levels 88–96% of quad records satisfy that (the shortfall is the crude scan picking up vertex words, not bad data). The first batch's quads read as vertices (0,1,2,3), (4,5,6,7), (8,9,0,0) — a quad, a quad, and a triangle written as a degenerate quad.

Vertices are then fed to the geometry coprocessor and perspective-transformed (`RTPT`); the primitive built is `0x2c` (`POLY_FT4`) or `0x3c` (`POLY_GT4`), the codes appearing as the literals `lui $v0, 0x2c00` and `ori $v0, $v0, 60`. The console's scratchpad holds the *transformed* vertices, not source data — an earlier reading of it as "position plus UV" was wrong; UVs come from the catalogue via the quad's cell offset.

`tools/herc_mesh.py` implements all of this and draws batches textured. It parses 3–59 batches per level (the parser needs the vertex/quad split, which the header does not state, so it measures it — the longest prefix that reads as vertices while everything after reads as valid quads) and the output is recognisable textured geometry: Medusa Battle's first batch is a slab of green-grey temple stone, correctly mapped.

### What is still missing, precisely

**The per-batch world transform.** Vertices are local to their batch and each batch's own extent is small, so drawing every batch of a level puts them all on top of each other at the origin. That is the one remaining link, and `herc_mesh.py`'s whole-level output demonstrates it concretely.

### What that rules out

- **A Metal Slug X tile-list plus tilemap.** The cell catalogue is a genuine tile-list analogue, but nothing indexes it as a grid — quads name vertices, and vertices carry positions. One region does look like a 16-pixel UV grid, but only in some levels: 100% of steps in L0 and L11, 92.9% in L4, and **0.8% in L7, 1.2% in L9**.
- **An Oddworld fixed-camera screen grid.** No cell-addressed camera structure, and the draw path is a perspective transform, not a screen-aligned blit of pre-rendered backdrops.
- **Metal Slug X's "there is no table" answer for object placement.** There plainly is one. `ptr0`'s region in Medusa Battle holds 8-byte records reading as `(x, y, flags, kind)` with x spread from 232 to 6016 and y clustered from 676 to 752 — a handful of things standing on a floor, which is what a boss arena should look like.
- **`ptr2` and `ptr3` being a parallel pair.** They are equal length in Playroom (`0x378` each) and nowhere else — L1 has `0x56c`/`0x280`, L3 `0xdf4`/`0xa44`. A one-level coincidence, not a structure.
- **`a1` being a pointer array.** Only 45 of 53 of its "targets" land inside the file, against 16 of 16 for `a2` and 3 of 3 for `a3`. `a1` is a table of `(u16, u16)` records; the resemblance was mine, not the format's.

## The streamed tail

Nine level files carry data past `resident`, the size ENGINE1 loads. The loader reads `((resident >> 11) + 2) << 11` bytes — the resident image rounded up to sectors plus two of slack — and nothing else in ENGINE1 reads the file again. So five levels have nothing unread at all, three have 4–12 sectors covered by that slack, and **four have 86–110 sectors nothing reads: Training Ground, Forest of Centaurs, Visit to Thebes and Battle of Titans, which are the four longest levels.**

What it *is* is settled even though what reads it is not. The tail is a dense array of the same packed 24-bit words the quad lists use, with bit 31 as a flag:

| | tail | `r4` geometry region | atlas | random control |
| --- | --- | --- | --- | --- |
| words fitting the 24-bit format | **96.6–100%** | 24–52% | 18–59% | 0.6% |

It is unique to its own level (probe samples from Forest of Centaurs' tail appear nowhere else on the disc), and unlike the interleaved geometry region it is *purely* those words. The economical reading is more geometry for the levels long enough to need a second load — but no code path was found that performs one.

## The sprite banks are the only compressed thing on the disc

The 106 `/SD*` banks share the `i1.4` magic with nothing else and are structured as `{magic, u16 frame count, u16 kind, u32 offset table, frames}`, the offsets carrying a byte offset in the top 24 bits and flags in the low byte, relative to the end of the table. In the small banks every offset is ascending and inside the file.

The frames themselves are compressed, and this is the one place the "nothing is compressed" finding does not hold:

| | entropy | zlib still shrinks it to |
| --- | --- | --- |
| `/SD` bank payloads | 6.55–7.21 | **60–86%** |
| level atlas (raw 4-bit) | 3.28–5.03 | 21–37% |
| level tail (packed words) | 3.30 | 6.3% |
| `/TI` screen (raw 16-bit) | 4.94 | 28.1% |

A nominal 32×32 frame occupies 180 bytes where raw 4-bit would need 512. The banks are also **not** meshes — 1.3–5.0% of their words fit the vertex format, against 0.4% for random bytes. The compression scheme is not identified.

## Verdict

**Go.**

In favour, all measured rather than argued: nothing in a level container is compressed; the container is specified field by field against both engines' own parsers, with three sizes exact across all twelve levels and the ENGINE3 files ending precisely where the layout predicts; every level has a name and a known engine; the artwork extracts in convincing colour; and the path from a level's geometry to individual texels is decoded, implemented and demonstrated. There is no community decompilation to lean on, and there does not need to be — the four PS-EXEs carry their own load addresses in their headers, so any routine can be disassembled at the right address for free, which is the ground truth Metal Slug had to recover the hard way.

The scope risk is real but smaller than it looked at the end of the first pass. Assembling a level is still rasterising rather than compositing — Hercules draws textured quads through a perspective transform where Metal Slug pastes tiles and Oddworld pastes screens. But **the depth worry is largely relieved**: a vertex's z is a signed byte, so no batch is more than 256 units deep, in levels that run to tens of thousands of units wide. Measured z extents run `-128..112` across the nine ENGINE1 levels. Per-batch geometry is a shallow slab; whether *batches* sit at varying depth depends on the transform, which is exactly what is still unknown.

So the follow-up is now one question rather than two: **find the per-batch world transform.** `herc_mesh.py` already decodes and draws the geometry; it needs only where to put each batch. The likely carriers are the object records in the `ptr0` region (which hold plausible world x and y), the batch's own 8-byte header (whose first u16 ascends by 62 between consecutive batches in Medusa Battle), or the objects that reach geometry through the packed descriptors at `0x800458f0`. That is a bounded piece of work against a tool that already renders the result, and it is the last thing standing between this and a map.

## Loose ends that remain

- **The per-batch world transform**, as above — the one that matters.
- **What reads the streamed tail.** Its content is characterised; its consumer is not.
- **The `/SD*` compression scheme**, and therefore the character and enemy sprites.
- **ENGINE3's geometry layout.** Its container and artwork regions are confirmed and its pointer run decodes, but the 6 KB chunks those pointers name are not parsed, so the three 3D levels have art but no geometry.
- **The five header arrays' meaning.** `a2` is geometry and `a3` points at small `(count, w, h)` records; `a1`'s `(u16, u16)` records and the `ptr0`–`ptr4` regions beyond `ptr0`'s object list are not identified.
