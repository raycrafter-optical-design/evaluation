"""Evaluation issue 218: the Zemax writer silently drops apertures it has no record for

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_zemax_writer_drops_apertures.py
"""

import tempfile
import warnings
from pathlib import Path

import numpy as np
from optiland import physical_apertures
from optiland.fileio import load_zemax_file, save_zemax_file
from optiland.optic import Optic

APERTURES = {
    "radial": physical_apertures.RadialAperture(4),
    "rectangular": physical_apertures.RectangularAperture(-4, 4, -3, 3),
    "elliptical": physical_apertures.EllipticalAperture(4, 3),
    "polygon": physical_apertures.PolygonAperture([-4, 4, 0], [-3, -3, 4]),
    "union": physical_apertures.RadialAperture(4)
    | physical_apertures.RectangularAperture(-6, 6, -1, 1),
}


def singlet(aperture):
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(
        index=1, radius=60, thickness=6, material="N-BK7", is_stop=True, aperture=aperture
    )
    optic.surfaces.add(index=2, radius=-60, thickness=80)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 10)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


with tempfile.TemporaryDirectory() as folder:
    for name, aperture in APERTURES.items():
        path = Path(folder) / f"{name}.zmx"
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                save_zemax_file(singlet(aperture), str(path))
            except NotImplementedError as error:  # from Optiland 0.7.1
                print(f"{name:12} refused: {error}")
                continue
        read_back = load_zemax_file(str(path)).surfaces.surfaces[1].aperture
        messages = [str(warning.message) for warning in caught]
        print(f"{name:12} read back: {type(read_back).__name__:22} warnings: {messages}")
