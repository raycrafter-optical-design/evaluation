"""Evaluation issue 9: Zemax writer drops aspheric coefficients of 1e-16 or smaller (easy PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_writer_small_asphere_coefficients.py
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file, save_zemax_file
from optiland.optic import Optic


def read_zmx(path):
    """The text of a .zmx: UTF-16 with a byte order mark from Optiland 0.7.0, UTF-8 before."""
    is_utf16 = path.read_bytes().startswith(b"\xff\xfe")
    return path.read_text(encoding="utf-16" if is_utf16 else "utf-8")


optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(
    index=1,
    surface_type="even_asphere",
    radius=25.97,
    conic=-1.0,
    coefficients=[0.0, 3e-6, 7e-10, 2e-14, 5e-17],
    thickness=5.8,
    material="N-BK7",
    is_stop=True,
)
optic.surfaces.add(index=2, radius=np.inf, thickness=46.18)
optic.surfaces.add(index=3)
optic.set_aperture("EPD", 10.0)
optic.fields.set_type("angle")
optic.fields.add(y=0.0)
optic.wavelengths.add(0.532, is_primary=True)

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "asphere.zmx"
    save_zemax_file(optic, str(path))
    print([line for line in read_zmx(path).splitlines() if "PARM" in line])  # no PARM 5
    print(load_zemax_file(str(path)).surfaces[1].geometry.coefficients[:5])  # last is 0
