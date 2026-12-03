# Optiland: SF5, SF10 and SF11. Filed as issue #1261 and PR #1262

https://github.com/optiland/optiland/issues/1261
https://github.com/optiland/optiland/pull/1262

The text below is the draft these started from.

Optiland asks that PR descriptions be in your own words, that AI help be ticked, and that you
read the whole diff first. Their template also asks that the issue is claimed before the PR.
Search of their issues and PRs (2026-12-01) found no report. Related: #942 (merged).

## Issue

**Title:** SF5, SF10 and SF11 resolve to N-SF5, N-SF10 and N-SF11; on master, Zemax files naming SF5 no longer load

**Describe the bug**
In `catalog-nk.yml` the SCHOTT entry of the books SF5, SF10 and SF11 points at the data of
N-SF5, N-SF10 and N-SF11, which are different glasses. Schott's own SF5, SF10 and SF11 data are
shipped, but only listed under `SCHOTT-SF`.

- 0.6.3: `Material("SF5")` silently gives N-SF5. See the table below for the error.
- master (cd0a756): since #942 the Zemax reader rightly refuses to substitute N-SF5, but it
  cannot find SF5 in SCHOTT either. A file with `GCAT SCHOTT`, `GLAS SF5` and no nd/vd raises.
  Thorlabs' file for AC254-100-A is such a file.

Index given by name minus the shipped data of the glass named (0.6.3):

| um | SF5 | SF10 |
|---|---|---|
| 0.4861 | +0.0000009 | -0.0000504 |
| 0.6328 | +0.0000231 | +0.0000503 |
| 1.064 | -0.0002441 | -0.0001021 |

**To Reproduce** (master)

```python
import tempfile
from pathlib import Path

from optiland.fileio import load_zemax_file

ZMX = """VERS 190513 80 123457
MODE SEQ
UNIT MM
ENPD 5
GCAT SCHOTT
FTYP 0 0 1 1 0 0 0
XFLN 0
YFLN 0
WAVM 1 0.5876 1
PWAV 1
SURF 0
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  CURV 0.02
  DISZ 4
  GLAS SF5
SURF 2
  CURV -0.01
  DISZ 40
SURF 3
  CURV 0.0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "sf5.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))
    print(optic.surfaces[1].material_post.n(0.5875618))
```

`ValueError: Surface 1: glass SF5 is not in the GCAT catalogs ['schott'] and the file gives no
nd/vd to model it from.` Expected: 1.67270.

**Checked against Zemax** (OpticStudio 2024 R1.03): on five files containing SF5, ray heights at
the image computed with the shipped `SF5.yml` agree with OpticStudio's to better than 1e-13 mm
at 0.555 and 0.6328 um. SF10 and SF11 were not checked in OpticStudio.

**Environment:** Optiland 0.6.3 and master cd0a756, Python 3.12, macOS arm64.

## Pull request

**Title:** fix(materials): load Schott SF5, SF10 and SF11, not their N- successors

**Summary**
Points the SCHOTT entries of SF5, SF10 and SF11 at the shipped data of those glasses, in
`catalog-nk.yml` and `catalog_nk.csv`. `Material("SF5")` then gives SF5, and the Zemax reader
finds it again.

**Behaviour change:** anyone who relied on `("SF5", "schott")` meaning N-SF5 now gets SF5, so:
- the `Objective60x` sample now names N-SF5, which keeps its numbers as they were;
- the CODE V writer writes `("SF5", "schott")` as a private glass, as `NOT_IN_CODEV` already
  intends for these stems; its test now names N-SF5 for the catalogue case;
- two Zemax reader tests that expected SF5 to be missing now expect it to be found.

**How I verified this**
- Full suite, NumPy backend, before and after: the same 12 failures and 80 errors both times
  (present on unmodified master here), no new ones; 9563 passed after.
- `tests/regression/`: `wide_fov` fails both before and after.
- `ruff check optiland/` and `ruff format --check` on the changed files pass.
- PyTorch backend: `tests/test_fileio`, `test_materials.py`, `test_optic.py`,
  `test_optimization.py` and `tests/regression` with NumPy and PyTorch: 2378 passed and 2
  failed (`wide_fov`, each backend). Unmodified master: 2372 passed and the same 2 failed.
- The reproduction above: raises on master, prints 1.672697 with the fix.

The patch is `0001-fix-materials-load-Schott-SF5-SF10-and-SF11-not-thei.patch` beside this
file. To apply it in a checkout of your fork:

```
git switch -c old-schott-sf-glasses origin/master
git am "<path to the patch>"
```
