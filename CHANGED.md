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
