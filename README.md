# Hercules Map

An interactive map of nine of the twelve levels in **Disney's Hercules Action Game** (PlayStation, NTSC v1.1), read straight off the disc:
the artwork, the tile grids that lay it out, and every object the game places.

The other three run on a second engine whose geometry format is not decoded, so they appear in the level list greyed out.

What the disc holds, and what each reading of it rests on, is in [docs/level-format.md](docs/level-format.md), what a level places in [docs/objects.md](docs/objects.md), and how a level is drawn in [docs/drawing.md](docs/drawing.md).

## Using the map

- **Pan** by dragging, **zoom** with the wheel, a pinch, double-click, or `+`/`-`.
  Arrow keys nudge.
- **Objects** are the diamonds, and a hollow one is something the game never shows, such as a marker that only loads artwork.
  Click one for its kind, position, grid cell and layer.
  `Esc` clears.
- **Search** with `/` or the box: an object kind or a level by the words of its name, a kind by its number, or a bare `x,y` to jump to a coordinate.
  Results include kinds in other levels.
- **Layers**, **object kinds**, the **invisible objects** and the **backdrop** toggle in the sidebar; shift-click a kind to isolate it.
  Kinds with the same name share a row.
  What is hidden stays so on the next visit, kinds level by level.
- The URL is a permalink: `#L5/9600/672/0.300` is level, centre, zoom.
  Back returns to the level opened before.
- The minimap (bottom left) jumps the view; the tile grid overlay shows the game's own 64-pixel cells, as they lie in every other layer from 0 on.

## Object names

The game numbers its objects and **names none of them**.
A table in each level's code overlay (`/OV/OV<n>.`) gives every kind a [type](docs/objects.md#types), and the type leads to the code that runs it.

Kinds keep the game's own numbers, and [`public/annotations.json`](public/annotations.json) names them, for one level or for all of them.
The viewer falls back to `Kind 12` for anything unnamed.
OddworldMap curates its place names the same way.

A name goes in only where the code says what a thing does or the running game shows what it is, and [docs/objects.md](docs/objects.md#names) has what the names rest on.
The artwork behind a marker says neither, since the map draws no objects, but it tells where to look in the game, and two things show it:

- the map's detail panel crops the artwork around whatever you select;
- `python3 tools/herc_kinds.py` writes one image per kind to `out/kinds/L<n>/`, a row of crops around the first few of them, with the kind's number, its type and how many there are in the filename.

## Rebuilding from the disc

The disc is never committed.
Point `$HERCULES_DISC` at a raw 2352-byte-sector `.bin` image:

```bash
export HERCULES_DISC=/path/to/hercules.bin
python3 tools/herc_build.py
```

That writes `public/tiles/herc/L<n>/*.png` and `public/map_data_herc.json`.
Both are generated **and committed**: regenerate them rather than hand-editing.
With `oxipng` on PATH to compress the images, a full rebuild takes about a minute on sixteen cores and writes about 17 MB.

To serve the viewer locally:

```bash
python3 tools/serve.py
```

## What is in `tools/`

Dependency-free Python 3, standard library only.

| | |
| --- | --- |
| `disc.py` `tim.py` `vram.py` `mips.py` | [MetalSlugMap](https://github.com/RetroAtlas/MetalSlugMap)'s, unchanged, so their docstrings speak of that game's disc. Of `vram.py` only the frame buffer and `rgba()` are used, of `mips.py` only the decoder, through `herc_code.py`, and of `tim.py` nothing but to show that no level holds a TIM image |
| `png.py` | MetalSlugMap's PNG writer, and `oxipng` for what the build writes |
| `herc_disc.py` | the disc as a directory tree |
| `herc_code.py` | disassemble and search the four PS-EXEs |
| `herc_level.py` | the level container, field by field |
| `herc_engine.py` | what the engine says of a level beyond the level's own file |
| `herc_art.py` | atlas, CLUT bank and texture-cell catalogue |
| `herc_mesh.py` | geometry batches |
| `herc_map.py` | the tile grid and its pieces |
| `herc_light.py` | the light on a cell |
| `herc_world.py` | a whole level: sections, size, objects |
| `herc_backdrop.py` | the picture behind a level, and where the map puts it |
| `herc_render.py` | the rasteriser the build uses, which also draws any window of a level |
| `herc_build.py` | image strips + `map_data_herc.json` |
| `herc_kinds.py` | contact sheets of where each kind of object stands |
| `serve.py` | local static server, caching off |

## Checks

```bash
npm ci
npm run format:check && npm run lint && npm test
python3 -m compileall -q tools/ && pipx run ruff==0.16.0 check tools/
```

which is what CI runs on every push, before it deploys `public/`.
The site and the tools need none of it to run.

## The viewer

`public/` is the deploy artifact: dependency-free ES modules, no build step.
`js/main.js` boots, `js/state.js` holds shared state and the world-to-screen transforms, and modules talk through the `emit`/`on` pair in `js/dom.js` rather than importing each other both ways.

## Licensing

Copyright (C) 2026 mariobob, under GPL-3.0 or any later version (see [LICENSE](LICENSE)).
The licence covers the code here and nothing else:
the tooling ships no game code, and the artwork and the levels taken from the disc are © the rights holders in Disney's Hercules Action Game, presented for research and preservation.
A rights holder who wants something taken down can write to hello@retroatlas.org.
