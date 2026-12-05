"""Optiland entry 47: with an apodized pupil, the FFT PSF's Strehl ratio is against an evenly lit one

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_strehl_apodized_reference.py

A perfect lens (Optiland's ideal paraxial surface, on the axis) with a Gaussian beam whose
intensity is 1/e**2 at the rim (Zemax's Gaussian apodization, factor 1). Zemax takes the Strehl
ratio against the perfect lens with the same beam, so a perfect lens has 1 at any apodization.
Optiland's ``FFTPSF._get_normalization`` divides by the peak of an evenly lit pupil, so the
perfect lens gets the square of the mean amplitude, (1 - 1/e)**2 = 0.3996.
"""

import warnings
from importlib.metadata import version

import numpy as np
from optiland.apodization import GaussianApodization
from optiland.optic import Optic
from optiland.psf import FFTPSF

FOCAL_LENGTH_MM = 50.0


def perfect_lens(apodized: bool) -> Optic:
    """An ideal lens, f = 50 mm, EPD 5 mm, at 0.55 um."""
    lens = Optic()
    lens.surfaces.add(index=0, thickness=np.inf)
    lens.surfaces.add(
        index=1, surface_type="paraxial", f=FOCAL_LENGTH_MM, thickness=FOCAL_LENGTH_MM, is_stop=True
    )
    lens.surfaces.add(index=2)
    lens.set_aperture("EPD", 5.0)
    lens.fields.set_type("angle")
    lens.fields.add(y=0.0)
    lens.wavelengths.add(0.55, is_primary=True)
    if apodized:
        # intensity exp(-2 rho**2) = exp(-rho**2 / (2 sigma**2)) with sigma = 0.5
        lens.updater.set_apodization(GaussianApodization(sigma=0.5))
    return lens


print("optiland", version("optiland"))
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    for apodized in (False, True):
        psf = FFTPSF(perfect_lens(apodized), (0, 0), 0.55, num_rays=128, grid_size=512)
        label = "Gaussian beam, 1/e**2 at the rim" if apodized else "evenly lit pupil"
        print(f"perfect lens, {label}: Strehl ratio {psf.strehl_ratio():.4f}")
print(f"(1 - 1/e)**2 = {(1 - np.exp(-1)) ** 2:.4f}; Zemax gives 1 for a perfect lens either way")
