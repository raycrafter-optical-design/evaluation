"""Evaluation issue 16: SF5, SF10 and SF11 load the data of N-SF5, N-SF10 and N-SF11 (PR open)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_material_sf5_sf10_sf11.py
"""

import numpy as np
from optiland.materials import Material

for name in ("SF5", "SF10", "SF11"):
    material = Material(name)
    print(name, material.filename, np.ravel(material.n(1.064))[0])
