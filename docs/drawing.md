# How a level is drawn

What the engine makes of a level file on the screen, and what the map makes of it.
An address is in `ENGINE1.` unless it says otherwise, and what the file holds is in [level-format.md](level-format.md).

## Quads

The vertices go through the geometry coprocessor (`RTPS`), so the game draws in perspective, and the primitive is `0x2c` (`POLY_FT4`) or `0x3c` (`POLY_GT4`).

**A quad is seen from one side.**
The renderer takes the turn of its corners 0, 1 and 2 on the screen (`NCLIP`) and leaves it out where they run clockwise, or, in a mirrored piece, where they run the other way.

## Depth

A level is solid.
Its layers stand 128 units behind one another and the pieces reach from 128 units before their own layer to 126 behind it, so a floor is a surface, which a plain x and y drawing would collapse to a line.

The camera looks straight ahead, with no tilt, through a projection distance of 320, set at `0x800585c0`.
The 1,000 at `0x80068b04` is the library's default and lasts until then.

**What hides what is a matter of the order things are painted in**, since the console has no depth buffer.
The renderer gives every layer 64 slots of its list, puts a quad in one of them by its depth byte, which is 32 to 95, and the list is painted from its far end (`0x80045c1c`).
Of two quads in one slot the one added last is painted first.

## The map's own view

`tools/herc_render.py` keeps that order and the rule about sides but not the camera.
It looks along parallel lines, from the front and a little above, and moves a point up by a quarter of its depth, 32 pixels for a layer.
A place is then where its numbers say all along the level, and a floor still shows its surface.

### Where the map departs from the game

- The map shows a level as one flat picture, which the game's camera never does.
- What rises above a level's first row is cut off: up to 292 pixels of treetops in Forest of Centaurs, and less in three other levels.
