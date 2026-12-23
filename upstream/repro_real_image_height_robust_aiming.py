"""Minimal repro: RealImageHeightField ignores robust ray aiming.

The field is defined by the real height of the chief ray at the image (here 0, 3 and 6 mm).
`RealImageHeightField` solves for the field angle with a chief ray aimed at the centre of
the *paraxial* entrance pupil. With `set_aiming("robust")`, Optiland then traces the chief
ray through the centre of the stop instead. With pupil aberration these are different rays,
so the chief ray does not land at the requested height.

Lens: a N-BK7 biconvex singlet with the stop 20 mm behind it (EPD 6 mm, object at infinity).
Needs only Optiland (tested with 0.6.3 and 0.7.1).

Run:  python upstream/repro_real_image_height_robust_aiming.py
"""

import warnings

import optiland.backend as be
from optiland.optic import Optic

warnings.filterwarnings("ignore")

WAVELENGTH_UM = 0.55
REQUESTED_HEIGHTS_MM = (0.0, 3.0, 6.0)

lens = Optic()
lens.surfaces.add(index=0, radius=float("inf"), thickness=float("inf"))
lens.surfaces.add(index=1, radius=50.0, thickness=5.0, material="N-BK7")
lens.surfaces.add(index=2, radius=-50.0, thickness=20.0)
lens.surfaces.add(index=3, thickness=60.0, is_stop=True)  # stop in air behind the lens
lens.surfaces.add(index=4)
lens.set_aperture("EPD", 6.0)
lens.fields.set_type("real_image_height")
for height_mm in REQUESTED_HEIGHTS_MM:
    lens.fields.add(y=height_mm)
lens.wavelengths.add(WAVELENGTH_UM, is_primary=True)

print("aiming     requested_mm  chief_ray_image_y_mm  error_mm   chief_ray_y_at_stop_mm")
for aiming in ("paraxial", "robust"):
    lens.ray_tracer.set_aiming(aiming)
    for height_mm in REQUESTED_HEIGHTS_MM:
        normalised_field = height_mm / lens.fields.max_field
        rays = lens.trace_generic(0.0, normalised_field, 0.0, 0.0, WAVELENGTH_UM)
        image_y_mm = float(be.to_numpy(rays.y)[0])
        # trace_generic leaves the ray's position at each surface in the surface objects
        stop_y_mm = float(be.to_numpy(lens.surfaces[3].y)[0])
        print(
            f"{aiming:<10} {height_mm:<13.4f} {image_y_mm:<21.4f} "
            f"{image_y_mm - height_mm:+.4f}    {stop_y_mm:+.4f}"
        )
