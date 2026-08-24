# Ported from MetalSlugMap

Every file lifted out of [MetalSlugMap](https://github.com/RetroAtlas/MetalSlugMap)'s `tools/`, and what it took to make it work on a second game. The point of the log is the evidence: a file that came over untouched is a candidate for a shared library, and a file that needed three unrelated edits is not, however shared it looked.

| File | Status |
| --- | --- |
| `tools/disc.py` | unmodified |
| `tools/tim.py` | unmodified |
| `tools/png.py` | unmodified |
| `tools/vram.py` | unmodified |
| `tools/mips.py` | unmodified |

## Notes

- `disc.py` — read the Hercules disc on the first try, directory tree and all. Its docstring names Metal Slug X and claims a flat top-level set, which is wrong here (16 directories), but that is prose, not behaviour. Its basename keying survives: 307 files, 307 distinct basenames.
- `tim.py` / `vram.py` — imported and exercised, and both correctly report **nothing**: Hercules stores no TIM records at all (0 records, 0% coverage, in every level file). They stay in the tree because that null result is the measurement, and because the sprite banks under `/SD*` have not been checked yet.
- `mips.py` — used as a library (`decode`, `listing`) and unmodified. Its **CLI is not reusable**: it defaults `--file` to `SLUS_012.12`, reads `$METAL_SLUG_DISC_X`, and hardcodes `EXE_BASE = 0x80010000 - 0x800`. Hercules has four PS-EXEs at two different bases, so `herc_code.py` reads each one's load address out of its own header instead. The decoder underneath needed nothing.
- `png.py` — unmodified.

## Second pass — what the art pipeline needed

- `vram.py` — **not usable as-is, and not modified.** Its `Vram` class models video memory as a destination for TIM uploads, and Hercules never uploads one: a level ships a raw 384x512-halfword *slice* of video memory with no record structure at all, so there is nothing to replay. Only `rgba()`, six lines of RGB555 unpacking, carried over; `herc_art.py` imports that one function and models the atlas as a flat texel grid instead. The `blank`/`written` bookkeeping that Metal Slug needs to pick a memory state has no counterpart here, because nothing streams over anything.
- `tim.py` — dead for this game. Kept only as the record of the null result.
