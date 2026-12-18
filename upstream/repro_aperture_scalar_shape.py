"""``paraxial.FNO()`` and ``EPD()`` come back as shape-(1,) arrays when the aperture is
``float_by_stop_size`` and as scalars for the other aperture types (the other first-order values
are scalars for both). Needs only Optiland (0.6.3 and master 144468dc behave the same; filed as
optiland#1391, fix in PR #1392)::

    uv run python upstream/repro_aperture_scalar_shape.py

From NumPy 2.4 ``float(array([x]))`` is an error (a deprecation warning before), so code
that does ``float(optic.paraxial.FNO())`` works for an EPD aperture and fails for a floating stop.
This made the f-number row of the US005899585 design an error in the Optiland column of the
evaluation until it was changed to ``float(np.ravel(...)[0])``.
"""

import numpy as np
from optiland.optic import Optic


def system(aperture_type, value):
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, radius=50.0, thickness=4.0, material="N-BK7", is_stop=True)
    optic.surfaces.add(index=2, radius=-50.0, thickness=90.0)
    optic.surfaces.add(index=3)
    optic.set_aperture(aperture_type, value)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


for kind, value in (("EPD", 10.0), ("float_by_stop_size", 10.0)):
    paraxial = system(kind, value).paraxial
    print(
        f"{kind:20s} FNO() shape {np.shape(paraxial.FNO())}  EPD() shape {np.shape(paraxial.EPD())}"
    )
    try:
        print(f"{'':20s} float(FNO()) =", float(paraxial.FNO()))
    except TypeError as error:
        print(f"{'':20s} float(FNO()) fails:", error)
