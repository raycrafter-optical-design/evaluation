"""Minimal repro: Optiland's Material("SF3") returns the glass LASF35, not Schott's SF3.

Optiland's glass database has no entry called SF3. `Material(name)` then takes the entry
with the nearest name. With the default `match_policy="warn"` it emits an
OptilandMaterialWarning and carries on; only `match_policy="strict"` raises.

Schott's SF3 has n_d about 1.74; LASF35 has n_d about 2.02, so a lens built from the wrong
glass is a different lens.

Needs only Optiland (tested with 0.6.3).

Run:  python upstream/repro_material_sf3_nearest_name.py
"""

import warnings

import numpy as np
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
