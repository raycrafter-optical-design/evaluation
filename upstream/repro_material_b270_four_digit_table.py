"""Minimal repro: Optiland's B270 is a four-decimal table, 8e-5 to 1.1e-4 from Zemax's index.

Optiland's `glass/schott/misc/B270.yml` is Schott's 1993 datasheet table (eight wavelengths,
indices to four decimals), interpolated. Zemax's SCHOTT catalogue gives B270 as a
dispersion formula. The Zemax values below come from OpticStudio 2024 R1.03 runs in this
repository:

- 0.5876 um: 1.5230782551, `prescription.txt` of
  designs/from_raycrafter/asphere_ACL2520U/Zemax_reference_output/as_exported/
  (index relative to air, 20 C, 1 atm).
- 0.546074 um: 1.525209, quoted in upstream/optiland_issues_found.md entry 25.

Needs only Optiland (tested with 0.6.3 and 0.7.0).

Run:  python upstream/repro_material_b270_four_digit_table.py
"""

import pathlib

import numpy as np
from optiland.materials import Material

ZEMAX_INDEX = {0.5876: 1.5230782551, 0.546074: 1.525209}

material = Material("B270")
print(f"file: {material.filename}")
text = pathlib.Path(material.filename).read_text(encoding="utf-8")
if "data: |" in text:
    print(text.split("data: |")[1].strip())
else:
    print("no table: a dispersion formula (Optiland 0.7.0)")
print()
print("wavelength_um  zemax         optiland      optiland - zemax")
for wavelength_um, zemax_index in ZEMAX_INDEX.items():
    optiland_index = float(np.ravel(material.n(wavelength_um))[0])
    print(
        f"{wavelength_um:<14} {zemax_index:<13.7f} {optiland_index:<13.7f} "
        f"{optiland_index - zemax_index:+.1e}"
    )
