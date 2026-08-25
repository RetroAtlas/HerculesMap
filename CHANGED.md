# Ported from MetalSlugMap

Every file lifted out of [MetalSlugMap](https://github.com/RetroAtlas/MetalSlugMap)'s `tools/`, and what it took to make it work on a second game. The point of the log is the evidence: a file that came over untouched is a candidate for a shared library, and a file that needed three unrelated edits is not, however shared it looked.

| File | Status |
| --- | --- |
| `tools/disc.py` | unmodified, and worked first try |
| `tools/png.py` | unmodified |
| `tools/mips.py` | unmodified as a library; its CLI is unusable here |
| `tools/tim.py` | unmodified, and correctly finds nothing |
| `tools/vram.py` | unmodified, but only one six-line function was usable |

## Per file

### `disc.py` — unmodified

Read the Hercules disc on the first attempt, directory tree included. Two notes for whoever extracts this later.

Its docstring names Metal Slug X and says the disc is "a flat set of top-level files". That is wrong here — Hercules has 16 directories — but it is prose, not behaviour: the recursive walk already handled them.

Its basename keying is the real portability question, and the Metal Slug notes flag it as safe "only because no basename repeats". That had to be **checked, not assumed**: `herc_disc.py` walks the tree independently and confirms 307 files with 307 distinct basenames. It holds, but the check is now a tool rather than a comment, because the next disc may not be so lucky.

### `png.py` — unmodified

Nothing to say. A dependency-free RGBA writer is a dependency-free RGBA writer.

### `mips.py` — unmodified, and half of it is dead weight

`decode()` and `listing()` came over untouched and needed nothing; MIPS is MIPS.

The **CLI around them is not portable at all**, and in three separate ways rather than one. It defaults `--file` to `SLUS_012.12`; it reads `$METAL_SLUG_DISC_X`; and it hardcodes `EXE_BASE = 0x80010000 - 0x800`, a single load address for a single executable. Hercules has four PS-EXEs at two different bases, and its overlays are a third case again. So `herc_code.py` supplies its own front end and reads each file's load address out of its own PS-EXE header — which is strictly better than a constant, and would have saved MetalSlugMap the work of recovering load addresses from where a file's own jumps land.

The honest read: `decode`/`listing` are shared code; everything below `if __name__` is Metal Slug's, and a shared library should not ship it.

### `tim.py` — unmodified, and the null result is the point

Exercised against every level file and reports **0 records, 0.0% coverage**. Both entry points agree: the magic-word scan (`find_tims`) and the length-validated walk. Hercules stores no TIM anywhere in its level data.

Kept in the tree precisely because that is a measurement, not an absence. It also still has a job to do — the 106 sprite banks under `/SD*` have not been opened, and they are the remaining candidate.

Its docstring is entirely Metal Slug X's, down to naming `X*.BIN` and 256x256 4-bit pages. Left alone rather than genericised: rewriting a docstring is not evidence of anything, and a shared library would need it rewritten regardless.

### `vram.py` — unmodified, and **mostly unusable**, which is the most interesting result in this file

This looked like the most obviously shared module in the port — a video-memory model for a console that has exactly one video-memory layout. It is not.

`vram.py` models memory as a *destination for TIM uploads*: `tim_records()` walks a file as a record chain, `upload()` replays one, `load()` replays a file's worth, and `blank()`/`written` track which rectangles have been touched so a caller can pick which memory state a piece of art was drawn under. Every one of those is built on the assumption that art arrives as self-describing records that stream over each other during play.

Hercules does none of that. A level ships a raw 384x512-halfword **slice** of video memory with no record framing at all, uploaded whole at a destination the *code* names rather than the data. There is nothing to walk, nothing to replay, and nothing streams over anything — so the `blank`/`written` bookkeeping that is the heart of Metal Slug's extraction has no counterpart at all.

What actually carried over is `rgba()`: six lines unpacking RGB555. `herc_art.py` imports that one function and models the atlas as a flat texel grid instead.

The lesson for a future shared library: "PS1 video memory" is not the shared abstraction. RGB555 unpacking is, and CLUT indexing probably is. The upload-replay machinery is Metal Slug's streaming problem wearing a general-sounding name.

## What had to be written fresh

Not ports, but worth listing so the ratio is visible — five files came over, six were written:

- `herc_disc.py` — path-aware tree walk over `disc.py`, and the basename-collision check.
- `herc_code.py` — PS-EXE loader that takes the base from the header, plus immediate/word/byte search and a `lui`-aware cross-referencer.
- `herc_level.py` — the container parser, written against both engines' own header parsers rather than against the bytes.
- `herc_art.py` — atlas, CLUT bank and cell catalogue to PNG.
- `herc_mesh.py` — geometry batches: vertex words, quad index words, and the cell each quad wears.
- `herc_map.py` — the tile grid, and a whole level assembled from it.

Roughly: the disc layer and the pixel-format leaves ported cleanly, the disassembler ported as a library only, and everything that touches how *this game* arranges its data had to be new — which is what you would hope, and is the argument for extracting a small shared core rather than a framework.

## What the second pass added to the ledger

Nothing further ported, but two of the judgements above hardened.

`vram.py`'s uselessness is now the settled result rather than a first impression. Hercules never builds a video-memory image incrementally: three `LoadImage` calls place the atlas, the second texture slice and the CLUT bank at fixed rectangles the *code* names, and that is the whole of it. There is no upload chain, no ordering question, and nothing to be resident-or-not — so `blank`, `written`, `tim_records`, `upload` and `load` have no caller here and never will. `rgba()` alone earns its place.

`png.py` remains the cleanest port of the five: three tools now write PNGs through it — cell sheets, video-memory slices and textured geometry — and it has needed nothing.

The candidate shared core, on this evidence, is small: an ISO9660 raw-sector reader, an RGB555 unpacker, a PNG writer, and a MIPS decoder that takes its load address from the caller. Everything above that line was game-specific in both games, including the parts that carried general-sounding names.

## Third pass: the shape of the two games, side by side

With Hercules' levels now assembling, the comparison is worth stating, because it is the whole argument for what a shared library should and should not contain.

Both games are a tile list plus a tilemap. In Metal Slug X a tile-list record names a rectangle of a texture page and a palette, and a tilemap cell names a tile. In Hercules a catalogue record names a rectangle of a texture page and a palette column, and a grid cell names a **mesh** whose quads each name a catalogue record. The layer above the pixels rhymes; the layer below it does not, and no amount of shared plumbing would have bridged that.

The concrete consequence for the port: `png.py` and the RGB555 unpacker served both games unchanged, `disc.py` served both unchanged, `mips.py`'s decoder served both unchanged — and every single structure-aware module had to be written twice. That is the line to extract along.

## Fourth pass: the viewer

Nothing further ported. The viewer under `public/` is written fresh, and the reason belongs in this log because it is the answer to what the log was for.

OddworldMap's viewer is 7,168 lines across 38 modules, and its shape follows its data: levels hold paths, paths hold cameras on a grid and TLV records with per-type decoded fields, and most of the code exists to make *that* navigable — wells and doors that pair up, level graphs, field panels, per-type glossaries. Hercules has none of those things. A level is one flat world and a list of `(x, y, layer, kind)`.

So what carried over is the *idiom*, not the code: dependency-free ES modules with no build step, a `state.js` holding shared state and the world-to-screen transforms, modules talking through an `emit`/`on` pair rather than importing each other both ways, settings persisted to `localStorage`, the URL as a permalink. Two specific pieces of hard-won behaviour were worth copying deliberately, both from OddworldMap's canvas: keeping a **map of live pointers** rather than one drag, so a second finger turns a pan into a pinch without ending it; and **not capturing a touch pointer** while a page zoom is in effect, since capture stops the browser ever seeing the pinch that ends it.

The candidate shared library, after three games, is therefore two layers with a hole in the middle: below, a small disc-and-pixels core that already ports unchanged; above, a viewer interaction shell that repeats almost verbatim. Between them sits the per-game data model, which has been different every time.
