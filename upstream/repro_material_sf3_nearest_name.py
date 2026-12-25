"""Minimal repro: Optiland's Material("SF3") returns the glass LASF35, not Schott's SF3.

Optiland's glass database has no entry called SF3. `Material(name)` then takes the entry
with the nearest name. With the default `match_policy="warn"` it emits an
OptilandMaterialWarning and carries on; only `match_policy="strict"` raises. Since 0.7.0 the Zemax
reader does not use that lookup: it takes the glass from the file's n_d and V_d, or refuses the file.

Schott's SF3 has n_d about 1.74; LASF35 has n_d about 2.02, so a lens built from the wrong
glass is a different lens.

Needs only Optiland (tested with 0.6.3 and 0.7.1).

Run:  python upstream/repro_material_sf3_nearest_name.py
"""

import tempfile
import warnings
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file
from optiland.materials import Material

WAVELENGTH_UM = 0.5875618  # helium d line
SCHOTT_SF3_ND = 1.74  # Schott datasheet, for comparison only

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    material = Material("SF3")  # default match_policy="warn"

print(f"Material('SF3') loaded: {material.filename}")
print(
    f"n_d = {float(np.ravel(material.n(WAVELENGTH_UM))[0]):.4f}   (Schott SF3: about {SCHOTT_SF3_ND})"
)
print(f"warnings emitted: {[str(w.message) for w in caught]}")

try:
    Material("SF3", match_policy="strict")
except ValueError as error:
    print(f"match_policy='strict' raises: {error}")

ZMX = """VERS 191031 0 0
MODE SEQ
UNIT MM X W X CM MR CPMM
ENPD 5
GCAT SCHOTT
FTYP 0 0 1 1 0 0 0
XFLN 0
YFLN 0
WAVM 1 0.5875618 1
PWAV 1
SURF 0
  TYPE STANDARD
  CURV 0
  DISZ INFINITY
SURF 1
  STOP
  TYPE STANDARD
  CURV 0.02
  DISZ 4
  GLAS {glass}
  DIAM 5
SURF 2
  TYPE STANDARD
  CURV 0
  DISZ 50
SURF 3
  TYPE STANDARD
  CURV 0
  DISZ 0
"""

with tempfile.TemporaryDirectory() as folder:
    for glass in ("SF3 0 0 1.74 28.2 0 0", "SF3"):  # with the file's own n_d and V_d, and without
        path = Path(folder) / "lens.zmx"
        path.write_text(ZMX.format(glass=glass))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                read = load_zemax_file(str(path)).surfaces[1].material_post
                index = float(np.ravel(read.n(WAVELENGTH_UM))[0])
                print(f"Zemax file, GLAS {glass}: n_d = {index:.4f}; {caught[0].message}")
            except ValueError as error:
                print(f"Zemax file, GLAS {glass}: refused. {error}")
