"""Optiland entry 48: the RMS spot ignores the pupil apodization

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_spot_ignores_apodization.py

A singlet with spherical aberration and a Gaussian beam (1/e**2 intensity at the pupil's rim).
Optiland gives each ray its intensity at launch, but the spot diagram's RMS radius (and so
``RmsSpotSizeVsField``) is a plain mean over the rays: it is the same with and without the
apodization. Zemax's RMS spot (``RSCE``) weights each ray by its intensity.
"""

from importlib.metadata import version

import numpy as np
from optiland import analysis
from optiland.apodization import GaussianApodization
from optiland.optic import Optic

WAVELENGTH_UM = 0.55

lens = Optic()
lens.surfaces.add(index=0, thickness=np.inf)
lens.surfaces.add(index=1, radius=50.0, thickness=6.0, material="N-BK7", is_stop=True)
lens.surfaces.add(index=2, radius=np.inf, thickness=92.0)
lens.surfaces.add(index=3)
lens.set_aperture("EPD", 25.0)
lens.fields.set_type("angle")
lens.fields.add(y=0.0)
lens.wavelengths.add(WAVELENGTH_UM, is_primary=True)


def rms_spot_mm() -> float:
    """The spot diagram's RMS radius on the axis (mm)."""
    spot = analysis.SpotDiagram(lens, fields=[(0, 0)], wavelengths=[WAVELENGTH_UM], num_rings=30)
    return float(np.ravel(spot.rms_spot_radius())[0])


def intensity_weighted_rms_mm() -> float:
    """The same rays' RMS radius, each weighted by the intensity Optiland gave it (mm)."""
    rays = lens.trace(0, 0, WAVELENGTH_UM, num_rays=30, distribution="hexapolar")
    x, y, weight = (np.asarray(value) for value in (rays.x, rays.y, rays.i))
    x0, y0 = np.average(x, weights=weight), np.average(y, weights=weight)
    return float(np.sqrt(np.average((x - x0) ** 2 + (y - y0) ** 2, weights=weight)))


print("optiland", version("optiland"))
evenly_lit = rms_spot_mm()
# sigma 0.5 of the normalised pupil radius: 1/e**2 intensity at the rim (Zemax's GFAC factor 1)
lens.updater.set_apodization(GaussianApodization(sigma=0.5))
rays = lens.trace(0, 0, WAVELENGTH_UM, num_rays=30, distribution="hexapolar")
print(f"ray intensity, centre and rim: {float(np.max(rays.i)):.3f}, {float(np.min(rays.i)):.3f}")
print(f"RMS spot, evenly lit:                  {evenly_lit * 1000:.3f} um")
print(f"RMS spot, Gaussian beam (SpotDiagram): {rms_spot_mm() * 1000:.3f} um")
print(
    f"RMS spot, Gaussian beam, rays weighted by intensity: {intensity_weighted_rms_mm() * 1000:.3f} um"
)
