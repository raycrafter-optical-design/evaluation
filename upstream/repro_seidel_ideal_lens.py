"""The Seidel coefficients of an ideal (paraxial) lens, which should all be 0 (issue 53 in
``optiland_issues_found.md``). Needs only Optiland::

    uv run python upstream/repro_seidel_ideal_lens.py
"""

import numpy as np
from optiland.materials import IdealMaterial
from optiland.optic import Optic


def ideal_lens(index_behind=1.0, is_reflective=False):
    """An ideal lens, 30 mm behind its stop, that focuses a collimated beam."""
    f = -80 if is_reflective else 80  # a mirror focuses with f < 0
    material = "mirror" if is_reflective else IdealMaterial(index_behind)
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=30, is_stop=True)
    optic.surfaces.add(
        index=2,
        surface_type="paraxial",
        f=f,
        thickness=f * index_behind,
        material=material,
        is_reflective=is_reflective,
    )
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 8)
    optic.fields.set_type("angle")
    optic.fields.add(y=0)
    optic.fields.add(y=8)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


for name, optic in {
    "in air": ideal_lens(),
    "water behind": ideal_lens(index_behind=1.33),
    "reflective": ideal_lens(is_reflective=True),
}.items():
    seidels = np.ravel(optic.aberrations.seidels())
    rays = optic.trace(0, 1, 0.55, num_rays=12, distribution="hexapolar")
    spot = np.hypot(rays.x - rays.x.mean(), rays.y - rays.y.mean()).max()
    height = [optic.trace_generic(0, h, 0, 0, 0.55).y[0] for h in (0.5, 1)]
    tangent = np.tan(np.radians([4, 8]))
    distortion = 100 * (height[1] / height[0] * tangent[0] / tangent[1] - 1)
    print(f"{name:12s} S1-S5 = {np.round(seidels, 6) + 0.0}")
    print(f"{'':12s} real rays: spot radius {spot:.0e} mm, distortion {abs(distortion):.0e} %")
