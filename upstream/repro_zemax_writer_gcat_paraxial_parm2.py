"""Evaluation issue 19: Zemax writer names no glass catalogue (GCAT) and omits a paraxial lens's PARM 2

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_writer_gcat_paraxial_parm2.py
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


optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, radius=100.0, thickness=4.0, material="N-BK7", is_stop=True)
optic.surfaces.add(index=2, radius=np.inf, thickness=10.0)
optic.surfaces.add(index=3, surface_type="paraxial", f=50.0, thickness=50.0)
optic.surfaces.add(index=4)
optic.set_aperture("EPD", 5.0)
optic.fields.set_type("angle")
optic.fields.add(y=0.0)
optic.wavelengths.add(0.55, is_primary=True)
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "lens.zmx"
    save_zemax_file(optic, str(path))
    print(
        [line for line in read_zmx(path).splitlines() if line.strip().startswith(("GCAT", "PARM"))]
    )
