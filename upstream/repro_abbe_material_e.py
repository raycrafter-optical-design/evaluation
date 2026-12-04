"""Evaluation issue 49: AbbeMaterialE keeps n_e but not V_e (already reported and fixed upstream, unreleased)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_abbe_material_e.py
"""

import numpy as np
from optiland.materials import AbbeMaterialE

material = AbbeMaterialE(1.51872, 63.96)


def n(wavelength_um):
    return float(np.ravel(material.n(wavelength_um))[0])


print((n(0.546074) - 1) / (n(0.4799914) - n(0.6438469)))  # 40.4, not 63.96
