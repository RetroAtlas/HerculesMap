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

**No file of the game names a kind, but a table gives each a type.**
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

**Bits 12 to 14 of a type are its class, and each class has a routine of its own** (`0x800562a0`):

| Class | Routine | |
| --- | --- | --- |
| `0x0000` | `0x8004a208` | makes the actors: people and creatures, and what breaks, opens or can be lifted |
| `0x1000` | `0x8004bd54` | makes nothing, and loads sprites or drops them |
| `0x2000` | `0x8004b3ec` | makes the pick-ups and other small things |
| `0x4000` | `0x8004ac18` | makes the start and the checkpoints |

What is made is made just outside the screen.
A type of class `0x1000` acts once it is 120 to 180 pixels from the screen's left edge, which is about the middle.

## What the game never shows

219 of the 1,412 objects draw nothing, and `unseen()` in `tools/herc_engine.py` says which.
The map keeps them, as hollow diamonds.

### Loading markers

The 82 kinds of class `0x1000`, 194 objects in the three long levels on foot, only move [sprite banks](level-format.md#the-sprite-banks).
`0x10nn` asks for bank `nn` (`0x8003da68`) and `0x18nn` drops it (`0x8003df0c`).
`0x14mm` and `0x1cmm` do the same for the letters of HERCULES whose bits `mm` has, the first letter at bit 0, but for those already collected (`0x8006084c`, `0x80060910`).

Who draws from a bank says what the marker is for.
An actor's type names its bank in the last word of its 16 bytes of parameters, a small thing's in the last halfword of its 8, and the letters' banks are listed at `0x8006fc80`.
A move can switch to another, with the command -18 of its script, which is how the other banks are read:

| Bank | |
| --- | --- |
| `0x03` | Hercules lifting something: he draws from it from the moment he picks a thing up, and it is loaded only around the three there are |
| `0x0d` to `0x11` | Phil |
| `0x1a` | type `0x29` of Visit to Thebes, which is kind 11 and stands nowhere in the level |
| `0x1e` | the citizens who run across the square, types `0x39` to `0x3b` |
| `0x44` | Nessus, whose moves use the banks up to `0x4b` |

### What steers something else

| Level | Kind | Type | |
| --- | --- | --- | --- |
| Forest of Centaurs | 73 | `0x9` | takes the camera and starts the fight with Nessus once Hercules passes it (`0x80063adc`) |
| Visit to Thebes | 3 | `0x24` | is what the thugs with a sword and without one are listed under (`0x8006465c`), so that each can count how many are striking and hold back (`0x80064e24`) |
| | 4 | `0x202d` | lowers the camera, which stands 64 above, to 32 as Hercules comes from 200 to 160 away (`0x80078dc4`) |
| | 37 | `0x3c` | sends citizens running across the square from its edges for as long as bank `0x1e` is loaded, up to about 20 at a time (`0x8007c1ac`) |
| | 38 | `0x3d` | sends the Harpies down, three at a time, once Hercules is in the square, at x from 8,961 to 10,751 (`0x8007c2f4`) |
| Battle of Titans | 40, 42, 45 | `0x46`, `0x48`, `0x4b` | move the flight 128 further back, 32 further back and 128 nearer as it passes (`0x8007ad28`, `0x8007ade8`, `0x8007af08`) |

### What is never made

**Type 0 is an empty slot of the table.**
All six objects of Medusa Battle are of such kinds and one of Battle of Titans, and in the running game nothing stands at their places.
The map gives them no displacement, since the record of Medusa Battle's kind 6 would carry it out of the level.
Two of the six lie past the end of a turn of the [arena](drawing.md#the-arenas), and the map stands them that much into the next.

Nessus Battle has no table at all.
The look-up of a level's record (`0x8004bae0`) runs on to the one that ends them, number 999, so the address of the table (`0x80072a78`) stays zero and the routine that makes objects returns at once.

## Names

[`public/annotations.json`](../public/annotations.json) has a name for every kind the nine levels place.
What a kind is was settled by its code or by walking up to it in the running game.
What to call it comes from the first of these that has a word for it:

| From | Names |
| --- | --- |
| the game's credits | Phil, Meg, Nessus, Zeus, the Rock and the Lava Titan, the Black Marketeer |
| what Hercules says in the recordings under `/XA` | Zeus' Lightning Sword, Apollo's Sword of Fire |
| the manual | the dummies, sharks and birds of Phil's training, the Goat, Pegasus, the Centaurs, the Griffins, the Thebian Thugs (its spelling), the Skeleton Warriors, the Minotaur, the Harpies, the Chariots, the Citizens of Thebes, the Ice and the Wind Titan, the pick-ups, the Hermes Level Marker and the swing pole |
| the film's credits | the Burnt Man, the Earthquake Lady, the Heavyset Woman |
| the film's junior novel | the Old Man, the Fat Man |
| the wikis of the film | Snowball, and the five gods in chains |
| none of these | plain words for what a thing is or does |

**The people of Thebes are matched by their looks** to the crowd that meets Hercules there in the film, the Burnt Man apart, whose singed hair and piece of column leave no doubt.
The Old Man has the least to go by.
The five gods are told apart by skin, hair and helmet, and Bacchus goes by Dionysus too.

**One man of Thebes has artwork and no place.**
Bank `0x1a`, lent to another actor in the running game, draws a thin man in rags with black hair, a long neck and a long nose.
The credits name an End of the World Man whom nobody on the map resembles, which may be he, and nothing in the files says so.

### What the names of things to use rest on

- **Ground to slam through** breaks at the third ground slam (`0x80066a3c`, `0x80066bac`), which is Down and Triangle in the air, bit `0x20` of the move word at `0x800748d8`.
- **Columns and rocks to punch through** take one Power Punch at its full charge, which is what the manual says of obstacles.
- **Phil's gates** part Training Ground into areas, which begin at x 0, 2,384, 3,152, 3,920, 6,480, 7,664 and 8,832 (`0x8007e948`).
  Phil waits until every dummy of the area is down (`0x800682f0`) and opens the next, a statue on wheels (`0x800685d8`) or two stone feet on ropes (`0x800686e0`).
- **The stone block to lift** stands by the Minotaur and goes once `0x8007ca1a` is 9, which his own code writes (`0x8007909c`).
- **The Black Marketeer** opens his coat when Hercules is within 48 of him, and eight pick-ups fly out (`0x80075758`).

## Not read yet

- What a kind's `value` says of anything but a letter.
