"""Evaluation issue 21: Thin lens sends back rays travelling towards -z (patched here)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_thin_lens_backward_rays.py
"""

import numpy as np
from optiland.optic import Optic
from optiland.rays import RealRays

optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(index=1, surface_type="paraxial", f=12.5, thickness=12.5, is_stop=True)
optic.surfaces.add(index=2)
rays = RealRays(
    x=[1.0], y=[0.0], z=[0.0], L=[0.0], M=[0.0], N=[-1.0], intensity=[1.0], wavelength=[0.55]
)
out = optic.surfaces[1].interaction_model.interact_real_rays(rays)
print(out.L, out.N)  # N should stay negative
