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
It stands 320 units before the player, 79 above and 30 to the right, and never above row 124 (`0x80073bf0` holds the place).
So at the player's depth a pixel of the level is one of the screen, and the camera's own height falls on row 128 of its 240.

**What hides what is a matter of the order things are painted in**, since the console has no depth buffer.
The renderer gives every layer 64 slots of its list, puts a quad in one of them by its depth byte, which is 32 to 95, and the list is painted from its far end (`0x80045c1c`).
Of two quads in one slot the one added last is painted first.

## Light

**A cell is lit through its attribute.**
The low three bits of the attribute's `u16 light` pick one of eight ramps, a bit each for red, green and blue.
A ramp has 64 steps, and step `k` multiplies the channels whose bit is set by `4k` and the others by the level's tint, with 128 for the artwork's own colour (`0x80040e28`).

With bit 3 set the cell is at one step throughout, which bits 6 to 11 hold.
With it clear the upper twelve bits name a record of the corner lights, and the routine at `0x80046b48` spreads the four over the vertices between them.

23,749 of the 25,819 cells in the nine levels are of the first kind, nearly all of them on ramp 0, which is the tint alone:
77 of 128 in five levels, so that their artwork is darker on the screen than in the file.
The other 2,070 are where a light falls, as the blue-green glow does on the walls of Visit to Thebes.

## Distance

What is further off is drawn from a lower row of the [palette bank](level-format.md#the-palette-bank).
The row is half the distance less 64, shifted right by a number of the level's own and held between 0 and its last row (`0x80045ac8`).
Both numbers are in a table at `0x8006a93c`, 28 bytes a level: the last row is 30 and the shift 5, except that Forest of Centaurs shifts by 3 and the two arenas stay on row 0.

In Forest of Centaurs the trees one layer behind the player are already on row 20, and those three behind on the last, where the greens and browns have turned blue-green.
Visit to Thebes grows paler with distance and Battle of Titans darker, and in Training Ground and Vortex of Souls the rows are all alike.

## See-through quads

The renderer hands bit 5 of a quad's flags on as the console's own bit for see-through (`0x80045c08`), and the texture page of every such quad picks the mode that adds the quad's colour to what is behind it.
So they are all light:
the flames and the shaft in Playroom, the spray of the waterfalls in Forest of Centaurs, the moon on the water in Nessus Battle, the rays in Battle of Titans and the curtain before Vortex of Souls.

Only a colour with its top bit set is added, and any other in the same quad is solid.

## The backdrop

Behind the layers is one [picture](level-format.md#the-backdrop), which the game repeats sideways and moves more slowly than the level.
Each level has code of its own for it, at `+4` of the level's record at `0x8006a93c`.
With the camera at x and y the corner of the screen falls on this column and row of the picture, and what lies above or below the picture takes a flat colour:

| Level | Column | Row | Above | Below |
| --- | --- | --- | --- | --- |
| Training Ground | x / 4 | (y - 592) / 3 | (63, 117, 188) | (127, 139, 71) |
| Forest of Centaurs | x / 4 | y / 4 - 48 | (87, 171, 243) | (163, 167, 87) |
| Visit to Thebes | x / 4 | (y - 592) / 5 | (161, 188, 187) | (17, 30, 57) |
| Vortex of Souls | x / 8 | y / 4 - 64 | (0, 32, 0) | (0, 32, 0) |

Hydra Battle's shows only through the two openings in the wall.
Battle of Titans has three strips instead, each 512 pixels wide: the sky goes at a twelfth of the level's pace, a plain at a sixth and a hill at a third, and none moves up or down.
Playroom's and Nessus Battle's pictures are on the disc, and nothing draws them.

**Each Titan brings a sky of its own.**
An object comes to life when the camera is 410 units short of it, and a Titan, one of kinds 20 to 23, then turns the backdrop's palette into another from the overlay, over 64 frames (`0x80041084`).
The green and gold of the start goes to black and red with the first, comes back with the second, and gives way to orange with the third and to a dull green, in the rain, with the last.

## The arenas

Hydra Battle and Medusa Battle are round, and the places of all their columns are bent.
A vertex of such a cell stands `652 - z` from the level's middle, z counting the layer's depth, and x is the way round, 4,096 to a turn (`0x80047048`).
So 64 columns make the ring, 2 to 65, and the 16 others hold only pieces without a mesh.

A piece of type 1 is drawn twice as wide and as high and covers two columns and two rows: its x becomes `2 * (64 - x)` and its y `2 * y + 32`.

The camera stands outside the ring.
The near wall faces away from it and is not drawn, so what shows is the inside of the far one, half a turn from the player.

The floors and the pillars of Medusa Battle are in no cell, and other code draws them.

## The map's own view

`tools/herc_render.py` keeps that order, the rule about sides and the light, but not the camera.
It looks along parallel lines, from the front and a little above, and moves a point up by a quarter of its depth, 32 pixels for a layer.
A place is then where its numbers say all along the level, and a floor still shows its surface.
The picture runs from the first row that artwork or a marker reaches to the last, and in five levels it begins above the grid's own first row.

It unrolls an arena into one turn of wall as it looks from the middle.
There x runs from right to left, and a greater depth is nearer and moves a point down.

An object's marker is moved with its depth as the artwork is, so it stands where the artwork of its layer does.

The backdrop stands still.
What a player can see of it, from the camera's highest place to the ground, is stretched over the same rows of the level, which makes it two to three times larger.
In Battle of Titans it is as high as the level, and in Hydra Battle it is cut off at the foot of the wall.

### Where the map departs from the game

- The map shows a level as one flat picture, which the game's camera never does.
- Every piece has the colours a player sees who stands level with it, so nothing fades with distance.
- The backdrop is a still picture, two to six times the game's size, and the skies of Battle of Titans lie side by side.
- The arenas have no floor, and Medusa Battle no pillars.
- Lit artwork keeps the in-between colours that the console rounds to 32 steps a channel.
- Light with no artwork behind it is as solid as it is bright, since a picture cannot say "add this".
