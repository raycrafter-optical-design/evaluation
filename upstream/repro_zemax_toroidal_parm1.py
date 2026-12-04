"""Evaluation issue 55:  Zemax TOROIDAL radius of rotation read from and written to PARM 1 wrongly (already
fixed upstream, unreleased)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_toroidal_parm1.py
"""

import tempfile
from pathlib import Path

import numpy as np
from optiland.fileio import load_zemax_file
from optiland.fileio.zemax import save_zemax_file
from optiland.optic import Optic

optic = Optic()
optic.surfaces.add(index=0, thickness=np.inf)
optic.surfaces.add(index=1, radius=50.0, thickness=5, material="N-BK7", is_stop=True)
optic.surfaces.add(index=2, thickness=90)
optic.surfaces.add(index=3, surface_type="toroidal", radius_x=-80.0, radius_y=-200.0)
optic.set_aperture("EPD", 20.0)
optic.fields.set_type("angle")
optic.fields.add(y=0)
optic.wavelengths.add(0.55, is_primary=True)

with tempfile.TemporaryDirectory() as folder:
    path = str(Path(folder) / "toroid.zmx")
    save_zemax_file(optic, path)  # writes PARM 1 -0.0125, not -80
    geometry = load_zemax_file(path).surfaces.surfaces[-1].geometry
print(geometry.R_rot, geometry.R_yz)  # inf -200.0, not -80.0 -200.0
