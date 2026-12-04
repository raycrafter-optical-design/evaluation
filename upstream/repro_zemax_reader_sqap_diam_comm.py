"""Evaluation issue 11: Zemax reader skips SQAP, COMM and the semi-diameter of non-stop surfaces

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_reader_sqap_diam_comm.py
"""

import tempfile
from pathlib import Path

from optiland.fileio import load_zemax_file

ZMX = """VERS 190513 80 123457
MODE SEQ
UNIT MM
ENPD 5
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
  COMM my lens
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17
  SQAP 6 8 0
SURF 2
  CURV -0.01
  DISZ 40
  DIAM 9 1 0 0 1 ""
SURF 3
  CURV 0.0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "lens.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))
    for surface in optic.surfaces.surfaces[1:3]:
        print(surface.aperture, repr(surface.comment))
