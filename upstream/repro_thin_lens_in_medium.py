"""Evaluation issue 51: Ideal (paraxial) lens in a medium: wrong optical path even on axis (comment on #1248)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_thin_lens_in_medium.py
"""

import numpy as np
from optiland.materials import Material
from optiland.mtf import FFTMTF
from optiland.optic import Optic
from optiland.wavefront import Wavefront


def build(medium):
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=1e-6, is_stop=True)
    n = 1.0 if medium is None else float(np.ravel(medium.n(0.55))[0])
    optic.surfaces.add(
        index=2, surface_type="paraxial", f=100.0, thickness=100.0 * n, material=medium or "air"
    )
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 20.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


for medium in (None, Material("H2O", reference="Daimon-20.0C")):
    optic = build(medium)
    mtf = FFTMTF(optic, num_rays=128)
    freq, t = np.asarray(mtf.freq_tang[0]), np.asarray(mtf.mtf[0][0])
    data = Wavefront(optic, num_rays=32, distribution="hexapolar").get_data((0, 0), 0.55)
    opd, w = np.asarray(data.opd), np.asarray(data.intensity)
    rms = np.sqrt(np.average((opd - np.average(opd, weights=w)) ** 2, weights=w))
    print(
        "water" if medium else "air",
        "MTF at half cutoff",
        round(float(np.interp(mtf.max_freq / 2, freq, t)), 4),
        "RMS wavefront (waves)",
        round(float(rms), 3),
    )
