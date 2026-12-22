"""Optiland's Zemax reader picks the glass catalogue by the nd/vd of the GLAS line, which
OpticStudio fills with a placeholder (issue 32 in ``optiland_issues_found.md``). Needs only
Optiland (0.7.0 and master c866836a behave the same; 0.6.3 found K50 and BASF2 by nearest name)::

    uv run python upstream/repro_zemax_glass_catalogue_choice.py

OpticStudio resolves ``GLAS BK7`` in the catalogues of ``GCAT`` in order, so with
``GCAT SCHOTT SUMITA`` it is Schott's BK7 (1.5168). The nd and vd written on a catalogue glass's
GLAS line are not the glass's: files of OpticStudio carry ``1.5 4.0E+1`` there for every glass
that was not computed. Optiland chooses among the catalogues of GCAT by closeness to that nd/vd,
and so takes the Sumita K-BK7 (1.51633), 4.7e-4 lower. On the Zemax designs US08964096-2 and
US02158507-1 this is the main glass difference.
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file

ZMX = """VERS 140730 64 26155
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 10
GCAT SCHOTT SUMITA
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
  CURV 1.0E-2 0 0 0 0 ""
  DISZ 4
  GLAS BK7 0 0 1.5 40 0 0 0 0 0 0
  DIAM 6 1 0 0 1 ""
  STOP
SURF 2
  TYPE STANDARD
  CURV -1.0E-2 0 0 0 0 ""
  DISZ 90
  DIAM 6 1 0 0 1 ""
SURF 3
  TYPE STANDARD
  CURV 0.0 0 0 0 0 ""
  DISZ 0
  DIAM 1 0 0 0 1 ""
"""


def index_of(glass):
    """n(d) of ``GLAS <glass>`` as load_zemax_file reads it, or the error it raises."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "glass.zmx"
        path.write_text(ZMX.replace("GLAS BK7", "GLAS " + glass))
        try:
            optic = load_zemax_file(str(path))
        except Exception as error:  # noqa: BLE001
            return f"load_zemax_file raises {type(error).__name__}: {str(error)[:80]}"
    material = optic.surfaces[1].material_post
    n_d = float(np.ravel(material.n(0.5875618))[0])
    return f"n = {n_d:.7f} from {getattr(material, 'filename', type(material).__name__)}"


# BK7 is in SCHOTT and SUMITA; K50 (SUMITA.AGF K-PBK50) and BASF2 (SCHOTT.AGF N-BASF2) are the
# names of US02158507-1, which Optiland's database holds under other spellings.
for glass in ("BK7", "K50", "BASF2"):
    print(f"GLAS {glass}: {index_of(glass)}")
print("OpticStudio: BK7 is SCHOTT 1.5168000; K50 is K-PBK50 (1.5226); BASF2 is N-BASF2 (1.6644).")
