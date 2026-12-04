"""Evaluation issue 15: FFTMTF's cutoff ignores an aperture that blocks the edge of the pupil

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_fftmtf_cutoff_blocked_pupil.py
"""

import numpy as np
from optiland.mtf import FFTMTF
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture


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


for radius in (5.0, 2.5):
    optic = singlet()
    optic.surfaces[1].aperture = RadialAperture(r_max=radius)
    optic.set_aperture("EPD", 10.0)
    print(radius, FFTMTF(optic).max_freq)
