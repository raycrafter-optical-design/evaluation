"""Evaluation issue 95: what Optiland 0.7.0's Zemax reader does with glasses its catalogues lack

Case A: the glass with no numbers after the name (as vendors' files write it).
Case B: the same with OpticStudio's placeholder n_d 1.5, V_d 40 (as OpticStudio writes a glass
        whose catalogue is not installed: the US02158507-1 patent lens's K50 and BASF2).

Standalone reproduction. Run it against the pinned Optiland (0.7.0):

    uv run python upstream/repro_zemax_glass_lookup.py
"""

import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

TEMPLATE = """VERS 190513 80 123457 L123457
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
GCAT SCHOTT OHARA HIKARI MISC INFRARED
WAVM 1 0.5875618 1
PWAV 1
SURF 0
  TYPE STANDARD
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  TYPE STANDARD
  CURV 0.02
  DISZ 5
  GLAS {glass}
  DIAM 10 0 0 0 1 ""
SURF 2
  TYPE STANDARD
  CURV 0.0
  DISZ 40
  DIAM 10 0 0 0 1 ""
SURF 3
  TYPE STANDARD
  CURV 0.0
  DISZ 0
"""
GLAS_A = "{name} 0 0 0 0 0 0"
GLAS_B = "{name} 0 0 1.5 40 0 0 0 0 0 0"

print("optiland", version("optiland"))
for case, line in (("A, no numbers", GLAS_A), ("B, placeholder 1.5/40", GLAS_B)):
    for name in ("N-BK7", "K50", "BASF2", "SILICA", "GERMANIUM"):
        path = Path(tempfile.mkdtemp()) / "lens.zmx"
        path.write_text(TEMPLATE.format(glass=line.format(name=name)), encoding="utf-8")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                optic = load_zemax_file(str(path))
                material = optic.surfaces.surfaces[1].material_post
                n_d = float(np.ravel(material.n(0.5875618))[0])
                result = f"{type(material).__name__:16s} n_d {n_d:.5f}"
            except Exception as error:
                result = f"refused: {type(error).__name__}: {str(error)[:70]}"
        print(f"{case:22s} {name:10s} {result}")
