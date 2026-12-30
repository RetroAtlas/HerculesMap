# The level format

What a level file holds, reading by reading, with what each reading rests on.
Every figure is measured on the NTSC v1.1 disc, and an address is in `ENGINE1.` unless it says otherwise.
Where the map does not follow the format yet is at the end.

## Checking a reading

With `$HERCULES_DISC` set as in the [README](../README.md), the tools print or draw most of what follows; pictures go to `out/`.

```bash
python3 tools/herc_disc.py              # the disc as a tree
python3 tools/herc_level.py             # every level file, region by region
python3 tools/herc_art.py --level 7     # a level's four-bit cells, in colour
python3 tools/herc_mesh.py --level 7    # its geometry batches, drawn flat
python3 tools/herc_world.py             # every level's size, layers and objects
python3 tools/herc_code.py --file ENGINE1. --at 0x80039720 --count 60
```

## The disc

307 files in fifteen directories and the root, no two with the same name, which `disc.py` relies on: it looks a file up by its name alone.

| Directory | Holds |
| --- | --- |
| `/LV` | `L0.1` to `L11.1`, the twelve levels: 0.47 to 0.88 MB each, 8.7 MB in all |
| `/OV` | `OV0.` to `OV11.`, a code overlay for each level; `OV4.` is eight bytes, a bare return |
| `/EX` | `ENGINE1.`, `ENGINE3.` and `TITLE.`, all PS-EXEs |
| `/SD1` `/SD3` `/SD4` | 106 sprite banks, which open with `i1.4` |
| `/TI` `/CR` | 81 full-screen 16-bit images: title cards, level intros and 30 credit screens |
| `/TT` `/STP` `/LD` `/DM` | title art, two blobs of 64 KB, a loading screen and eight demo recordings |
| `/SND` | 39 banks of music and effects; `MU.0` to `MU.12` and `SEQ.00` hold `pQES` sequences |
| `/MV` `/XA` | 27 movies, 260 MB, and 6 XA streams, 20 MB |
| root | `SLUS_010.29`, the fourth PS-EXE, `SYSTEM.CNF`, and `HERCULES.`, whose 31,752,000 bytes are exactly 180 seconds of 16-bit stereo at 44.1 kHz |

Nearly three quarters of the disc is movies; without them, the streams and `HERCULES.`, 43 MB is left.

### Twelve levels, two engines

`TITLE.` lists the levels in a table at file offset `0x2e25c`, twelve bytes an entry: pointers to the level's name, a source directory and the engine's name.

| # | Level | Engine | Opens with |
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

The table and the files agree: the three levels it gives to ENGINE3 are the three that open with `i1.a`.
So does the code.
`ENGINE1.` holds the string `i2.5` and not `i1.a`, `ENGINE3.` the other way round, and ENGINE1's own table at `0x8006c2b0`, 28 bytes a level, holds the resident size of each of its nine levels and zero for levels 2, 8 and 10.

## The level file

Both versions are one format, with one pointer more in `i1.a`.
The grammar is the engines' own: ENGINE1's header parser is at `0x80048250` and its upload to video memory at `0x80039720`, ENGINE3's at `0x800456c0` and `0x80039050` in its own file.

**A pointer field holds an offset from itself.**
The region it names begins at the field's own address plus the value, with the low bits cleared:

```
target = field_offset + (value & ~3)        # ~1 in ENGINE3's pointer run
```

So the raw values of two neighbouring fields differ by four less than the size of the region between them: the second is the first plus `0x5FFFC` in every level, around an atlas of `0x60000` bytes.

| Field in `i2.x` | In `i1.a` | Region | Size in bytes |
| --- | --- | --- | --- |
| `0x14` | `0x18` | **atlas**, a raw slice of video memory | `0x60000` |
| `0x18` | `0x1c` | **atlas2**, a second slice | varies; `0x1C000` is uploaded |
| `0x1c` | `0x20` | **clut**, the palette bank | `0x3F00` |
| `0x20` | `0x24` | **shade**, one palette of 256 | `0x200` |
| `0x24` | `0x28` | geometry batches | varies |
| `0x28` | `0x2c` | **cells**, the texture-cell catalogue | varies |
| `0x2c` | `0x34` | the level's tint, three bytes and no pointer | 4 |

The atlas and the bank have these sizes in all twelve levels, and the three `i1.a` files end exactly at `shade + 0x200`.
`shade` falls short in one level, Medusa Battle, where the atlas begins 40 bytes into it.
Nothing in the tile grids takes its art from the second slice.

The word at `0x04` is the **resident** size.
The loader at `0x80038fb0` makes room for `((resident >> 11) + 2) << 11` bytes, and the [tile grids](#the-tile-grid) lie past the resident part.

The upload routine names the destinations in video memory:

| Region | Rectangle, in halfwords |
| --- | --- |
| atlas | `x=384, y=0, w=384, h=512` |
| atlas2 | `x=768, y=256, w=256, h=224` |
| clut | `x=768, y=480, w=256, h=32` |
| shade | a palette of 256 with CLUT id 30292 in ENGINE1, 39221 in ENGINE3 |

### Past the pointers

In ENGINE1's files `n + 4` more pointers follow, `n` being the `u16` at `+0x08`, and then five arrays of four-byte elements, `a1` to `a5`, whose lengths are the `u16`s at `+0x0c`, `+0x0e`, `+0x10`, `+0x12` and `+0x0a`.
Medusa Battle's are 53, 16, 1, 0 and 0.

ENGINE3's files are laid out otherwise.
Its parser reads seven `u16`s from `+0x08` on and keeps six of them as bytes: they are the level's own numbers and not the lengths of arrays.
The one at `+0x0a` counts a run of pointers that begins at `+0x38`, and a second copy of it stops at 6.

The runs hold 32, 16 and 6 pointers, every one inside its file, and each names a chunk that opens `u16 12, u16 N`.
A chunk is `4 + 48 * N` bytes long, `N` being 128 to 256: that holds for all 51 whose end the next pointer gives.

## The artwork

### Raw video memory

Nothing in a level file is compressed.
The atlas is exactly the size its upload reads, the art draws straight from the file, and zlib takes an atlas down to between 6 and 49% of its size, which it could not do to anything packed already.

None of it is a TIM image, the console's usual format.
Walking the twelve files as length-checked TIM records finds none, and a search for the format's magic word has one hit, among Visit to Thebes' mesh pieces, which would be a picture 16 pixels by 2,047.

### The atlas

The atlas has a row pitch of 768 bytes, the 384 halfwords of its rectangle.
The mean difference between bytes one row apart says the same, here for the best and the next best of nineteen pitches from 64 to 1,280:

| Level | Best | Next best |
| --- | --- | --- |
| Playroom | **768: 1.54** | 832: 18.02 |
| Nessus Battle | **768: 5.86** | 64: 63.25 |
| Medusa Battle | **768: 4.58** | 64: 46.12 |

**It holds four-bit and eight-bit art side by side**, and the look of it does not say which is which.
Read as eight-bit throughout it still makes a coherent picture, grass and bark and columns in clean rectangles, because the two four-bit texels in a byte vary as smoothly as one would.

The catalogue does say: a cell's texture page word carries a colour mode.
Of the 13,386 textured quads in the nine levels' grid pieces 13,200 name a four-bit cell and 186 an eight-bit one, and none names anything else.
They are not spread evenly: in Vortex of Souls 320 of the grid's 402 cells hold eight-bit art.

### The palette bank

The bank's rectangle is 256 halfwords wide, so a row holds sixteen palettes of sixteen colours, and there are 31 rows.
**A column is a palette and a row is a shade level.**
The renderer starts from the CLUT id `30768 + (shade << 6)`: 30768 is `(480 << 6) | 48`, the bank's first slot, and 64 more is one row down.

The data bears it out.
In Passageways Torment the rows fade evenly to black, row `k` keeping `1 - k/30` of row 0 with a mean error under 4 of 255, and in Training Ground, Hydra Battle, Medusa Battle and Vortex of Souls all 31 rows are the same.

A cell's own CLUT field is added to that id and names only the column: it is 0 to 15 in every cell the grid pieces use.
A four-bit cell takes the sixteen colours of its column.
**An eight-bit cell takes the whole row as one palette of 256**, since the renderer treats both alike, and all 186 eight-bit quads have 0 in the field, the start of the row.
Drawn so, Vortex of Souls is full of green shapes and Medusa Battle's arches are clean brick; drawn through `shade`, the first is black and the second is noise.

What `shade` colours is not known.

The bank's last 256 bytes are no palette: they are the bytes 0 to 255 in order, in every level.
They land on the last row of the texture page at `x=768, y=256`, where a quad of [one flat colour](#geometry) finds them.

### Cells

The catalogue is twelve bytes a cell, the UV half of a textured quad as the console draws it:

```
u0 v0 clut(u16)      u1 v1 tpage(u16)      u2 v2 u3 v3
```

## Geometry

The renderer at `0x80045a80` shows what a level is made of: an indexed mesh whose quads wear cells of the catalogue.

**A vertex is one word holding three signed bytes**: x in bits 0 to 7, y in bits 8 to 15 with its sign carried on through bit 23, and z in bits 24 to 31.
That is the loader at `0x8004620c` reading it, and its second path, at `0x80046284`, takes `64 - x`, which mirrors a piece.
All 33,420 vertices of the grid pieces keep the rule about the sign.

**A quad is two words.**
The first packs four 6-bit vertex indices at bits 0, 6, 12 and 18 with flags in the top byte.
The second has a byte offset into the catalogue in its low half and a depth in its top byte, and the byte between is not read.
All 13,386 textured quads name an offset that is a multiple of 12 and inside the catalogue's region.

**Bit 7 of the flags marks a quad of one flat colour**, 396 of them in the nine levels.
The renderer's path at `0x80045c4c` takes the second word's low half as a place on the last row of the texture page at `x=768, y=256`, read at eight bits, and the row holds 0 to 255 in order, so the byte is itself a colour's number in the bank's row.
None of the 396 holds more than 255.

The vertices go through the geometry coprocessor (`RTPS`), so the game draws in perspective, and the primitive is `0x2c` (`POLY_FT4`) or `0x3c` (`POLY_GT4`).

**A quad is seen from one side.**
The renderer takes the turn of its corners 0, 1 and 2 on the screen (`NCLIP`) and leaves it out where they run clockwise, or, in a mirrored piece, where they run the other way.

### Grid pieces

The low halfword of an `a1` entry, times four, is an offset from the entry to a small mesh, a piece:
a four-byte header (`s16`, a `u8` count of vertices, a `u8` count of quads), the vertices, one word of padding and the quads.
Every one of the 3,179 pieces is exactly `8 + 4 * vertices + 8 * quads` bytes long, and all of them lie between the header's arrays and the catalogue.

### Batches

`a2` is an array of pointers to larger meshes: an eight-byte header, the vertices, then the quads.
The header does not say where the quads begin, so `tools/herc_mesh.py` measures it, as the longest run that reads as vertices while all the rest reads as quads, and that parses 145 of the 256 batches.
Medusa Battle's first is a slab of grey-green temple stone of 20 vertices and 20 quads, (0,1,2,3), (4,5,6,7), (8,9,1,0) and on.

### Depth

A level is solid.
Its layers stand 128 units behind one another and the pieces reach from 128 units before their own layer to 126 behind it, so a floor is a surface, which a plain x and y drawing would collapse to a line.

The camera looks straight ahead, with no tilt, through a projection distance of 320, set at `0x800585c0`.
The 1,000 at `0x80068b04` is the library's default and lasts until then.

**What hides what is a matter of the order things are painted in**, since the console has no depth buffer.
The renderer gives every layer 64 slots of its list, puts a quad in one of them by its depth byte, which is 32 to 95, and the list is painted from its far end (`0x80045c1c`).
Of two quads in one slot the one added last is painted first.

`tools/herc_render.py` keeps that order and the rule about sides but not the camera.
It looks along parallel lines, from the front and a little above, and moves a point up by a quarter of its depth, 32 pixels for a layer.
A place is then where its numbers say all along the level, and a floor still shows its surface.

## The tile grid

A level is a stack of layers, each a grid of 64-unit cells stored column by column, and a cell is one word:

| Bits | Meaning |
| --- | --- |
| 0 | 1 where the piece stands as it is stored, 0 where it is mirrored left to right |
| 1 to 10 | the piece, counted from 1 in `a1`; 0 is an empty cell |
| 11 to 31 | not read |

The walk that draws a level is at `0x80045178`, and `0x800458c8` draws one cell: `(cell & 0x7fe) >> 1` is the piece, and bit 0 picks between the two paths of the [vertex loader](#geometry).

Another routine reads the cells for a different end, how high the floor is at a place, and it is easy to take for the walk that draws.
It is at `0x800488d8`, and follows the high halfword of the `a1` entry, an offset in bytes from itself, to a list of heights across the piece.
The heights are stored right to left, so it turns a place `x` in the cell into `63 - x` where bit 0 is set, the opposite of what the drawing does.

The layer header is at the first pointer past the fixed fields: `u16 layers, u16 sections, u16 width, u16 height, u16 objects, s16 back`, the width and height in cells.
A `u32` for each layer follows, its depth behind the layer before: 0 for the first and 128 for every other.

**The grids are the part of the file past the resident size**, in sections along the level, and the header ends in a directory of them, twelve bytes each:

```
u16 sector      where the section is in the file, in units of 2,048 bytes
u16 sectors     its size
u16 origin      the column of the level it begins at
u16 width       in columns
u16, u16        half the columns it shares with the section before, and all of them
```

A section opens with its origin again and a `u16` width for each layer, padded to `((layers + 2) >> 1) * 2` halfwords.
Its grids follow, one a layer.
The engine's own set-up of both is at `0x80048494` and `0x800485b0`.

Four things hold that up in all nine levels:

- Each section begins on the first sector after the one before and the last ends the file.
  There are 7 in Training Ground, 6 in Forest of Centaurs, 8 in Visit to Thebes, 4 in Battle of Titans and 1 in the rest.
- The last section's origin and width add up to the level's width.
- Neighbouring sections share 10 to 32 columns, and the 35,418 cells they repeat are the same in both.
- No cell names a piece past the end of `a1`.

## Objects

Every level carries a flat table of what it places, just before the layer header, which reaches it backwards: `back` is an offset from itself, as the pointers are, and negative.
Visit to Thebes has 575 objects, Training Ground 451, Forest of Centaurs 283, Battle of Titans 93, Medusa Battle 6, Nessus Battle and Hydra Battle 2 each, and Playroom and Vortex of Souls none.

A record is eight bytes:

```
u16 x        pixels, along the whole level
u16 y        pixels
u16 layer    depth, 128 to a layer
u16 kind     the game's own number for the object
```

The places are the level's and not a section's: Training Ground's objects run to x = 31,681 in a level 32,000 wide, and Forest of Centaurs' to 19,118 in one of 19,840.
The layer is a multiple of 128 in all but five of the 1,412 objects, and the five are in Forest of Centaurs.

**No name for a kind has turned up, but a type number has.**
The routine at `0x80055cd0` looks each object's kind up in a table of ten-byte records, `s16 x, s16 y, s16 depth, u16, u16 type`, and adds the first three to the object's place.
That table is in the level's overlay.
Overlays load at `0x80074a84`, where their own calls land on the starts of their own functions, and eight of ENGINE1's nine levels have a record, 72 bytes each from `0x8006c44c`, that points into theirs at `+0x40`.
Nessus Battle has none, its overlay being the bare return.

So a kind means what its level's overlay says: 54 is type `0x2019` in Training Ground, `0x26` in Forest of Centaurs and `0x101d` in Visit to Thebes.
Types recur from level to level, and the routine counts two of them wherever they stand:
`0x2018`, which is kind 55 in Training Ground, 1 in Forest of Centaurs and 85 in Visit to Thebes, and `0x2019`, which is 54, 2 and 84.

## The sprite banks

The 106 files under `/SD1`, `/SD3` and `/SD4` are banks of frames, sprites by the look of their headers, and nothing here draws them yet.

A bank is `{magic, u16 frames, u16 kind, u32 table[frames], frames}`, and a table entry is a byte offset from the table's end in its top 24 bits with flags in the low byte.
In 52 of the 106 every offset ascends and lands inside the file.
In `S1.6` the first frame opens with eight bytes, a `u32`, a width and a height (32 by 32) and 32 colours, the first of them 0, and the later frames carry no such header.

**The frames are compressed**, unlike anything in a level.
The 24 frames of `S1.6` take 54 to 180 bytes each, where 32 pixels by 32 at four bits would take 512, and zlib gains little on a bank:

| | Entropy, bits a byte | zlib takes it to |
| --- | --- | --- |
| sprite banks, the median | 6.95 | 84% |
| level atlases | 1.22 to 5.48 | 6 to 49% |
| tile grids of the four long levels | 2.71 to 3.81 | 5 to 7% |
| full-screen images in `/TI` | 0.30 to 6.36 | 2 to 44% |

They are not meshes either: 0.6 to 7.7% of a bank's words read as vertices, where 0.4% of random words would.

## Ruled out

- **A grid of fixed camera screens**, which is what Oddworld's levels are.
  Nothing in the file is addressed by camera, and the draw path is a perspective transform and not a copy of painted backdrops.
- **Objects placed by code**, as in Metal Slug X.
  The table is plain data: Medusa Battle's six run over x from 232 to 6,016 with y between 676 and 752, things standing on one floor.
- **`a1` as an array of pointers.**
  In Medusa Battle only 45 of its 53 values would land inside the file, against all 16 of `a2`'s.
- **The third and fourth pointers past the fixed fields as a pair.**
  What they name is the same size in Playroom, `0x378` each, and nowhere else: `0x56c` and `0x280` in Training Ground, `0xdf4` and `0xa44` in Forest of Centaurs.

## Not read yet

- What a type is: the code behind each is in the overlays and the engines, and no table found so far names one.
- Bits 11 and up of a cell.
- Where a batch of `a2` stands in a level.
- The 48-byte records in ENGINE3's chunks, and with them the three levels the map leaves out.
- How the sprite banks are compressed.

## Where the map departs from this

- The map shows a level as one flat picture, which the game's camera never does: [Depth](#depth) says how a point is placed.
- What rises above a level's first row is cut off: up to 292 pixels of treetops in Forest of Centaurs, and less in three other levels.
