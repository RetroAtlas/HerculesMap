# Hercules Map

An interactive map of every playable level in **Disney's Hercules Action Game** (PlayStation, NTSC v1.1), read straight off the disc:
the artwork, the tile grids that lay it out, and every object the game places.

Nine of the twelve levels are here.
The other three run on a second engine whose geometry format is not decoded — they appear in the level list, greyed out.

The reverse engineering that got here is written up in [SPIKE.md](SPIKE.md), and what the tooling borrowed from the sibling [MetalSlugMap](https://github.com/RetroAtlas/MetalSlugMap) is logged in [CHANGED.md](CHANGED.md).

## Using the map

- **Pan** by dragging, **zoom** with the wheel, a pinch, double-click, or `+`/`-`.
  Arrow keys nudge.
- **Objects** are the diamonds.
  Click one for its kind, position, grid cell and layer.
  `Esc` clears.
- **Search** with `/` or the box: an object kind by number or curated name, a level by name, or a bare `x,y` to jump to a coordinate.
  Results include kinds in other levels.
- **Layers** and **object kinds** toggle in the sidebar; shift-click a kind to isolate it.
- The URL is a permalink — `#L5/9600/672/0.300` is level, centre, zoom.
- The minimap (bottom left) jumps the view; the tile grid overlay shows the game's own 64-pixel cells.

## Object names

The game numbers its objects and **names none of them**.
A kind's meaning is decided by the level's own code overlay (`/OV/OV<n>.`), not by any table in the engine, so recovering names means disassembling twelve overlays — not done.

So kinds ship as the game's own numbers, and [`public/annotations.json`](public/annotations.json) is where identified names go, per level or globally.
The viewer falls back to `Kind 12` for anything unnamed and says so in the detail panel.
This mirrors OddworldMap, which curates its place names the same way.

**Naming them is a job you can do by eye.**
What an object sits on is the evidence, so:

- the map's detail panel crops the artwork around whatever you select, live;
- `python3 tools/herc_kinds.py` writes one image per kind to `out/kinds/L<n>/`, a row of crops around the first few of them, with the kind number and instance count in the filename.

Training Ground's kind 54 is 154 wooden posts and names itself in one glance; its kind 12 floats in empty air above the ground and does not.
Both outcomes are normal — name what the artwork settles and leave the rest numbered.

## Rebuilding from the disc

The disc is never committed.
Point `$HERCULES_DISC` at a raw 2352-byte-sector `.bin` image:

```bash
export HERCULES_DISC="/path/to/Disney's Hercules Action Game (v1.1).bin"
python3 tools/herc_build.py
```

That writes `public/tiles/herc/L<n>/*.png` and `public/map_data_herc.json` — both generated **and committed**, so regenerate them rather than hand-editing.
A full rebuild takes about 22 seconds and produces ~11 MB.

To serve the viewer locally:

```bash
python3 tools/serve.py
```

## What is in `tools/`

Dependency-free Python 3, standard library only.

| | |
| --- | --- |
| `disc.py` `tim.py` `png.py` `vram.py` `mips.py` | ported from MetalSlugMap; see [CHANGED.md](CHANGED.md) |
| `herc_disc.py` | the disc as a directory tree |
| `herc_code.py` | disassemble and search the four PS-EXEs |
| `herc_level.py` | the level container, field by field |
| `herc_art.py` | atlas, CLUT bank and texture-cell catalogue |
| `herc_mesh.py` | geometry batches |
| `herc_map.py` | the tile grid, and a level drawn from it |
| `herc_world.py` | a whole level: sections, size, objects |
| `herc_render.py` | the rasteriser the build uses |
| `herc_build.py` | image strips + `map_data_herc.json` |
| `herc_kinds.py` | per-kind contact sheets, for naming objects |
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
