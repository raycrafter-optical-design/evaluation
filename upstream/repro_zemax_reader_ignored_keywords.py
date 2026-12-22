"""Evaluation issue 23: Zemax reader silently ignores surface tilts, pickups and configurations

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_reader_ignored_keywords.py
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
  CURV 0.0
  DISZ 4
  SCBD 1 0 0 0 0 45 0 0
SURF 2
  CURV 0.0
  DISZ 40
SURF 3
  CURV 0.0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "tilt.zmx"
    path.write_text(ZMX)
    print(load_zemax_file(str(path)).surfaces[1].geometry.cs.rx)  # 0.785 (45 deg); 0.6.3 gives 0
