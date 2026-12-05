"""Optiland entry 45: paraxial calculations ignore a surface's interaction model

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_paraxial_ignores_interaction_model.py

A flat surface with a phase profile that focuses at 100 mm: real rays see its power, and the
paraxial trace (focal length, exit pupil, Seidel sums) does not. The same holds for any custom
``interaction_model`` (a black-box surrogate, evaluation #32).
"""

from importlib.metadata import version

import numpy as np
from optiland.optic import Optic
from optiland.phase import RadialPhaseProfile

FOCAL_LENGTH_MM, WAVELENGTH_UM = 100.0, 0.55

lens = Optic()
lens.surfaces.add(index=0, thickness=np.inf)
# a flat surface whose phase focuses at FOCAL_LENGTH_MM: phi = -k r**2 / (2 f), r in mm
coefficient = -2 * np.pi / (WAVELENGTH_UM * 1e-3) / (2 * FOCAL_LENGTH_MM)
lens.surfaces.add(
    index=1,
    thickness=FOCAL_LENGTH_MM,
    is_stop=True,
    phase_profile=RadialPhaseProfile([coefficient]),
)
lens.surfaces.add(index=2)
lens.set_aperture("EPD", 2.0)
lens.fields.set_type("angle")
lens.fields.add(y=0.0)
lens.wavelengths.add(WAVELENGTH_UM, is_primary=True)

rays = lens.trace_generic(0.0, 0.0, 0.0, 0.1, WAVELENGTH_UM)
crossing_mm = float(-rays.y[0] * rays.N[0] / rays.M[0]) + FOCAL_LENGTH_MM
print("optiland", version("optiland"))
print("interaction model:", type(lens.surfaces[1].interaction_model).__name__)
print(f"real ray at y = 0.1 mm crosses the axis at z = {crossing_mm:.5f} mm (expected 100)")
print("paraxial f2:", float(np.ravel(lens.paraxial.f2())[0]), "(expected 100)")
