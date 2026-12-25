"""Evaluation issue 223: aspheres warn "invalid value encountered in sqrt" for rays that miss them.

A beam wider than an aspheric surface loses its outer rays, as it should. For an odd asphere or a
polynomial surface NumPy warns on every such trace; a sphere is quiet. An even asphere is quiet in
a system that Optiland traces with its compiled plan, but warns as soon as another surface of the
system keeps the trace off that plan.

Standalone; needs only Optiland:

    uv run python upstream/repro_even_asphere_sqrt_warning.py
"""

import warnings
from importlib.metadata import version

import numpy as np
from optiland.optic import Optic

EVEN = dict(surface_type="even_asphere", coefficients=[0.0, 1.5e-5])
ODD = dict(surface_type="odd_asphere", coefficients=[0.0, 0.0, 0.0, 1.5e-5])
POLYNOMIAL = dict(surface_type="polynomial", coefficients=[[0.0, 0.0, 1e-5]])


def count_lost_rays_and_warnings(front: dict, back: dict) -> tuple[int, set[str]]:
    """Trace an 80 mm wide beam through a lens whose front surface is far smaller than that."""
    lens = Optic()
    lens.surfaces.add(index=0, thickness=np.inf)
    lens.surfaces.add(index=1, thickness=5.0, is_stop=True)
    lens.surfaces.add(index=2, radius=10.0, conic=-0.6, thickness=5.0, material="N-BK7", **front)
    lens.surfaces.add(index=3, thickness=15.0, **back)
    lens.surfaces.add(index=4)
    lens.set_aperture("EPD", 80.0)
    lens.fields.set_type("angle")
    lens.fields.add(y=0.0)
    lens.wavelengths.add(0.55, is_primary=True)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rays = lens.trace(0.0, 0.0, 0.55, num_rays=81, distribution="line_y")
    return int(np.isnan(rays.y).sum()), {str(warning.message) for warning in caught}


print("optiland", version("optiland"))
for name, front, back in (
    ("sphere", {}, {}),
    ("even asphere", EVEN, {}),
    ("even asphere, odd asphere behind it", EVEN, dict(ODD, radius=-50.0)),
    ("odd asphere", ODD, {}),
    ("polynomial", POLYNOMIAL, {}),
):
    lost, messages = count_lost_rays_and_warnings(front, back)
    print(f"{name:36s} {lost} of 81 rays lost, warnings: {sorted(messages)}")
