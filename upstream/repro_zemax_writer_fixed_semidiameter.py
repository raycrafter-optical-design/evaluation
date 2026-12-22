"""Evaluation issue 18: Zemax writer omits the flag that fixes a semi-diameter (easy PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_writer_fixed_semidiameter.py
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import save_zemax_file
from optiland.optic import Optic


def read_zmx(path):
    """The text of a .zmx: UTF-16 with a byte order mark from Optiland 0.7.0, UTF-8 before."""
    is_utf16 = path.read_bytes().startswith(b"\xff\xfe")
    return path.read_text(encoding="utf-16" if is_utf16 else "utf-8")


def singlet(**kwargs):
    optic = Optic(**kwargs)
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
    optic.surfaces.add(index=2, radius=-102.4, thickness=98.806)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 5.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.6328, is_primary=True)
    return optic


optic = singlet()
optic.surfaces[1].semi_aperture = 12.7
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "singlet.zmx"
    save_zemax_file(optic, str(path))
    print([line for line in read_zmx(path).splitlines() if "DIAM" in line])
