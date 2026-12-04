"""Evaluation issue 10: Paraxial trace ignores an even asphere's r^2 term

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_paraxial_ignores_asphere_r2.py
"""

import numpy as np
from optiland.optic import Optic


def f2(coefficients):
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(
        index=1,
        surface_type="even_asphere",
        radius=25.97,
        conic=-1.0,
        coefficients=coefficients,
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
    return optic.paraxial.f2()


print(f2([0.0]), f2([1e-3]))
