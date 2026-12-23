"""Optiland entry 52: real ray aiming with "float by stop size" fills the stop's clear aperture

Standalone reproduction, needs only Optiland:

    uv run python upstream/repro_floating_stop_clear_aperture.py

With ``set_aperture("float_by_stop_size", D)`` the paraxial pupil uses the stop diameter ``D``, but
the real ray aimers aim at the stop surface's own physical aperture when it has one
(``FloatByStopStrategy.calculate_stop_radius``). Zemax fills the stop's semi-diameter whatever its
clear aperture (evaluation #244, #259). The lens is made up, close to a Thorlabs LB1676-A. With
the issue fixed the script prints 5.0000 mm in all three rows.
"""

from importlib.metadata import version

import numpy as np
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture


def singlet(stop_clear_radius_mm):
    """LB1676-A-like N-BK7 biconvex lens; its curved front is the stop. Object 150 mm away."""
    lens = Optic()
    lens.surfaces.add(index=0, radius=np.inf, thickness=150.0)
    lens.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
    lens.surfaces.add(index=2, radius=-102.4, thickness=296.42)
    lens.surfaces.add(index=3)
    lens.set_aperture("float_by_stop_size", 10.0)  # stop semi-diameter 5 mm
    lens.fields.set_type("object_height")
    lens.fields.add(y=0.0)
    lens.wavelengths.add(0.55, is_primary=True)
    if stop_clear_radius_mm is not None:
        lens.surfaces[1].aperture = RadialAperture(r_max=stop_clear_radius_mm)
    return lens


print("optiland", version("optiland"))
for clear in (None, 12.7, 2.5):
    lens = singlet(clear)
    lens.ray_tracer.set_aiming("iterative")
    lens.trace_generic(0.0, 0.0, 0.0, 1.0, 0.55)  # on-axis marginal ray, Py = 1
    y_stop = float(np.asarray(lens.surfaces.y)[1][0])
    print(
        f"stop clear aperture {clear}: paraxial EPD {float(np.ravel(lens.paraxial.EPD())[0]):.3f} mm, "
        f"real marginal ray at the stop {y_stop:.4f} mm"
    )
