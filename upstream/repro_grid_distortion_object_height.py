"""Evaluation issue 44: grid distortion treats object heights in mm as angles in degrees, so f-tan reports
distortion for a perfect system (bug + PR)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_grid_distortion_object_height.py
"""

import warnings

import numpy as np
from optiland.analysis import GridDistortion
from optiland.optic import Optic

warnings.filterwarnings("ignore")


def ideal_lens(height_mm: float) -> Optic:
    """An ideal lens (f = 50 mm) imaging an object 100 mm away at unit magnification."""
    optic = Optic()
    optic.surfaces.add(index=0, radius=np.inf, thickness=100.0)
    optic.surfaces.add(index=1, surface_type="paraxial", f=50.0, thickness=100.0, is_stop=True)
    optic.surfaces.add(index=2)
    optic.set_aperture("objectNA", 0.02)
    optic.fields.set_type("object_height")
    optic.fields.add(y=0.0)
    optic.fields.add(y=height_mm)
    optic.wavelengths.add(0.555, is_primary=True)
    return optic


for height in (1.0, 5.0, 20.0):
    row = []
    for kind in ("f-tan", "f-theta"):
        analysis = GridDistortion(ideal_lens(height), num_points=11, distortion_type=kind)
        row.append(f"{kind} {float(analysis.data['max_distortion']):8.4f} %")
    print(f"object height {height:5.1f} mm:  " + "   ".join(row))
