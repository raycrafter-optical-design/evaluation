"""Evaluation issue 12: Ideal (paraxial) lens: wrong optical path off axis and for finite objects

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_thin_lens_opd.py
"""

import numpy as np
from optiland.analysis import RmsWavefrontErrorVsField
from optiland.optic import Optic

optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, thickness=1e-6, is_stop=True)
optic.surfaces.add(index=2, surface_type="paraxial", f=12.5, thickness=12.5)
optic.surfaces.add(index=3)
optic.set_aperture("EPD", 4.0)
optic.fields.set_type("angle")
optic.fields.add(y=0)
optic.fields.add(y=5)
optic.wavelengths.add(0.85, is_primary=True)
print(RmsWavefrontErrorVsField(optic, num_fields=3, num_rays=32)._wavefront_error)
