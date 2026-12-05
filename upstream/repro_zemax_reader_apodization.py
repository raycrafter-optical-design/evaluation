"""Optiland entry 46: the Zemax reader ignores the pupil apodization (GFAC)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_reader_apodization.py

``GFAC 1 1`` is Zemax's Gaussian apodization with factor 1: amplitude exp(-rho**2), so the
intensity is 1/e**2 at the rim of the pupil. Optiland reads the file as evenly lit, with no
warning, so every diffraction result (PSF, MTF, Strehl ratio) is that of another beam.
"""

import tempfile
import warnings
from importlib.metadata import version
from pathlib import Path

import numpy as np
from optiland.apodization import GaussianApodization
from optiland.fileio import load_zemax_file
from optiland.mtf import FFTMTF

ZMX = """VERS 190513 80 123457
MODE SEQ
GCAT SCHOTT
UNIT MM
ENPD 5
GFAC 1 1
FTYP 0 0 1 1 0 0 0
XFLN 0
YFLN 0
WAVM 1 0.5876 1
PWAV 1
SURF 0
  CURV 0.0
  DISZ INFINITY
SURF 1
  STOP
  CURV 0.02
  DISZ 4
  GLAS N-BK7 0 0 1.5168 64.17
SURF 2
  CURV 0.0
  DISZ 95
SURF 3
  CURV 0.0
  DISZ 0
"""


def mtf_at_50_per_mm(optic) -> float:
    """The tangential MTF on the axis at 50 cycles/mm."""
    mtf = FFTMTF(optic, fields=[(0, 0)], wavelength="primary", num_rays=64, grid_size=256)
    frequency = np.asarray(mtf.freq[0])
    index = int(np.abs(frequency - 50.0).argmin())
    return float(np.asarray(mtf.mtf[0][0])[index])


with tempfile.TemporaryDirectory() as folder, warnings.catch_warnings():
    warnings.simplefilter("ignore")
    path = Path(folder) / "gaussian.zmx"
    path.write_text(ZMX)
    optic = load_zemax_file(str(path))
    print("optiland", version("optiland"))
    print("file says: GFAC 1 1 (Gaussian, factor 1)")
    apodization = optic.apodization
    print(
        "optic.apodization:",
        apodization and f"{type(apodization).__name__}, sigma {apodization.sigma}",
    )
    as_read = mtf_at_50_per_mm(optic)
    # Zemax's Gaussian: intensity exp(-2 G rho**2) = Optiland's exp(-rho**2 / (2 sigma**2))
    optic.updater.set_apodization(GaussianApodization(sigma=0.5))
    print(f"MTF at 50 /mm on axis, as read: {as_read:.4f}")
    print(f"MTF at 50 /mm on axis, Gaussian set by hand: {mtf_at_50_per_mm(optic):.4f}")
