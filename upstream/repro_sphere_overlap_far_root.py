"""Evaluation issue 87: a ray that must travel back to a sphere goes to its far side if steep.

A stop plane lies 0.4 mm inside the sag of the lens behind it (a negative thickness), so the rays
travel a little way back to the lens. Optiland takes them back, except the steep ones whose line
also meets the front half of the sphere ahead of them, near its equator: those it moves forward to
a point outside the lens, and traces on from there. The image is in the glass, so that they reach
it; at a rear surface they would be lost, which looks like ordinary vignetting.

The same happens where the rims of two lenses touch or overlap, which is where we met it: the last
line is one ray of US08964096-2 at 16 degrees, which in Zemax meets the lens a short way back.

Standalone; needs only Optiland:

    uv run python upstream/repro_sphere_overlap_far_root.py
"""

from importlib.metadata import version

import numpy as np
from optiland.coordinate_system import CoordinateSystem
from optiland.geometries import StandardGeometry
from optiland.optic import Optic
from optiland.rays import RealRays

print("optiland", version("optiland"))
for angle_deg in (0.0, 20.0, 35.0, 40.0, 45.0):
    lens = Optic()
    lens.surfaces.add(index=0, thickness=np.inf)
    lens.surfaces.add(index=1, thickness=-0.4, is_stop=True)  # stop plane inside the lens's sag
    lens.surfaces.add(index=2, radius=3.0, thickness=4.0, material="N-BK7")
    lens.surfaces.add(index=3)  # the image plane, in the glass
    lens.set_aperture("EPD", 3.0)
    lens.fields.set_type("angle")
    lens.fields.add(y=angle_deg)
    lens.wavelengths.add(0.55, is_primary=True)
    lens.trace(0.0, 1.0, 0.55, num_rays=6, distribution="hexapolar")

    x, y, z = (np.asarray(getattr(lens.surfaces, axis)) for axis in "xyz")
    moved_mm = z[2] - z[1]
    height_mm = np.hypot(x[2], y[2])
    wrong = moved_mm > 0.1  # every ray starts on the lens or up to 0.4 mm behind it
    line = f"{angle_deg:3.0f} deg: {wrong.sum():2d} of {wrong.size} rays go to the far side"
    if wrong.any():
        line += (
            f", up to {height_mm[wrong].max():.2f} mm from the axis"
            f" (the others: {height_mm[~wrong].max():.2f} mm),"
            f"\n        and meet the image at y = {y[3][wrong].min():.2f} to {y[3][wrong].max():.2f} mm"
            f" (the others: {y[3][~wrong].min():.2f} to {y[3][~wrong].max():.2f} mm)"
        )
    print(line)

# One ray of US08964096-2, 0.06 mm beyond a sphere of radius 78.28 mm, at 58 degrees to the axis.
start_y, start_z = -16.7589, 1.8727
along_y, along_z = np.array([92.9, 58.2]) / np.hypot(92.9, 58.2)
ray = RealRays([0.0], [start_y], [start_z], [0.0], [along_y], [along_z], [1.0], [0.55])
distance_mm = float(StandardGeometry(CoordinateSystem(), 78.28, 0.0).distance(ray)[0])
linear = 2.0 * (along_y * start_y + along_z * (start_z - 78.28))
constant = start_y**2 + start_z**2 - 2.0 * 78.28 * start_z
near, far = sorted(np.roots([1.0, linear, constant]), key=abs)
print(
    f"US08964096-2, 16 deg: the ray is moved {distance_mm:.3f} mm; "
    f"its line meets the sphere at {near:.3f} and {far:.3f} mm"
)
