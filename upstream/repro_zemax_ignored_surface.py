"""Optiland's Zemax reader traces surfaces that OpticStudio ignores (issue 48 in
``optiland_issues_found.md``). Needs only Optiland (0.6.3)::

    uv run python upstream/repro_zemax_ignored_surface.py

In OpticStudio's file, "Ignore this surface" is the sixth number of the ``HIDE`` line (inferred
from a real design, where removing the four flagged surfaces reproduces OpticStudio's stored
semi-diameter to 1e-9; OpticStudio 24.1.3's API reports those four as ignored). The file below is
a singlet with a second, flagged, strongly curved glass surface pair in front of it. OpticStudio skips that pair;
Optiland keeps it and the focal length is different.
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

TEMPLATE = """VERS 140730 64 26155
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
GCAT SCHOTT
WAVM 1 0.5875618 1
PWAV 1
FTYP 0 0 1 1 0 0 0
YFLN 0 0
SURF 0
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ INFINITY
SURF 1
  TYPE STANDARD
  CURV 5.0E-2 0 0 0 0 ""
  HIDE 0 0 0 0 0 {flag} 0 0 0 0
  DISZ 3
  GLAS N-BK7 0 0 1.5168 64.17 0 0 0 0 0 0
  DIAM 6 1 0 0 1 ""
  STOP
SURF 2
  TYPE STANDARD
  CURV -5.0E-2 0 0 0 0 ""
  HIDE 0 0 0 0 0 {flag} 0 0 0 0
  DISZ 5
  DIAM 6 1 0 0 1 ""
SURF 3
  TYPE STANDARD
  CURV 1.0E-2 0 0 0 0 ""
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17 0 0 0 0 0 0
  DIAM 6 1 0 0 1 ""
SURF 4
  TYPE STANDARD
  CURV -1.0E-2 0 0 0 0 ""
  DISZ 90
  DIAM 6 1 0 0 1 ""
SURF 5
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
  DIAM 1 0 0 0 1 ""
"""


def f2_of(text):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "ignore.zmx"
        path.write_text(text)
        optic = load_zemax_file(str(path))
    return optic.surfaces.num_surfaces, float(np.ravel(optic.paraxial.f2())[0])


flagged = TEMPLATE.format(flag=1)
head, *blocks = flagged.split("SURF ")
# the file with the two flagged surfaces taken out, renumbered: what OpticStudio traces
kept = [b for k, b in enumerate(blocks) if k not in (1, 2)]
removed = head + "".join(f"SURF {k}" + b[1:] for k, b in enumerate(kept))
print("surfaces 1, 2 flagged ignored (HIDE ... 1):  surfaces, f2 =", *f2_of(flagged))
print(
    "the same file with surfaces 1, 2 removed:    surfaces, f2 =",
    *f2_of(removed),
    " <- what OpticStudio traces",
)
