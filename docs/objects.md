# The objects of a level

What a level places, what kind of thing each object is, and what those readings rest on.
Every figure is measured on the NTSC v1.1 disc, and an address is in `ENGINE1.` unless it says otherwise.

## The table

Every level carries a flat table of what it places, just before the layer header, which reaches it backwards: `back` is an offset from itself, as the pointers are, and negative.
Visit to Thebes has 575 objects, Training Ground 451, Forest of Centaurs 283, Battle of Titans 93, Medusa Battle 6, Nessus Battle and Hydra Battle 2 each, and Playroom and Vortex of Souls none.

A record is eight bytes:

```
u16 x        pixels, along the whole level
u16 y        pixels
u16 z        depth, 128 to a layer
u16 kind     the game's own number for the object
```

The places are the level's and not a section's: Training Ground's objects run to x = 31,681 in a level 32,000 wide.
The depth is a multiple of 128 in all but five of the 1,412 objects, and the five are in Forest of Centaurs.
An object stands in the cell it is nearest to: the look-up of its light (`0x80048b44`) takes layer `(z + 64) >> 7`, row `(y + 32) >> 6` and column `x >> 6`.

## Types

**No name for a kind has turned up, but a type number has.**
The routine at `0x80055cd0` looks each object's kind up in a table of ten-byte records, `s16 x, s16 y, s16 z, u16 value, u16 type`, and adds the first three to the object's place.
27 kinds move their objects so, by 64 units at the most, but for the two of Hydra Battle, which go three layers further in.
That table is in the level's overlay.
Overlays load at `0x80074a84`, where their own calls land on the starts of their own functions, and eight of ENGINE1's nine levels have a record, 72 bytes each from `0x8006c44c`, that points into theirs at `+0x40`.
Nessus Battle has none, its overlay being the bare return.

So a kind means what its level's overlay says: 54 is type `0x2019` in Training Ground, `0x26` in Forest of Centaurs and `0x101d` in Visit to Thebes.
A type is a number for the code that runs the object, and where that code is the engine's, the type means the same in every level.
What a pick-up does at Hercules' touch is a jump table at `0x80071ed4`, for the types from `0x2002` to `0x201d`, and the running game bears it out:

| Type | |
| --- | --- |
| `0x2002` | the action figure, which makes the health bar 32 longer |
| `0x200a` | the golden bolt that ends a level, by code of its own (`0x80061d04`) |
| `0x200b` | a letter of HERCULES, whose place in the word is the kind's `value` |
| `0x2012` | the vase with a life in it |
| `0x2013` | Herculade, 32 health |
| `0x2014` to `0x2017` | the helmet and the lightning, fireball and sonic swords, 128 of each |
| `0x2018`, `0x2019` | a gold and a silver coin, counted at `0x80034f28` and `0x80034f24` |
| `0x201a` to `0x201d` | the four password vases, a bit each at `0x80034f21` |
| `0x400a` | where the level starts |
| `0x400b` to `0x400f` | Hermes' checkpoints |

**Type 0 is an empty slot of the table.**
All six objects of Medusa Battle are of such kinds and one of Battle of Titans, and in the running game nothing stands at their places.

## Not read yet

- What the other types are: the code of most is in the overlays.
