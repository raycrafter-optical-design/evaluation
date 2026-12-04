"""``Optic.draw`` (2D layout) of a folded system (issue 9 in ``optiland_issues_found.md``, the 3D
viewer is issue 10 and not reproduced here). Needs only Optiland (0.6.3)::

    uv run python upstream/repro_draw_folded_system.py

A lens, then a 45 degree mirror that sends the beam along +y (global), then the image surface
turned to face it. This is the simplest fold in the plane of the drawing, and it is drawn
correctly: the printed extents are those of the rays. So this is NOT yet a reproduction of the
fault seen on the TWINKLE collection optics (rays drawn rising to 45 mm above the axis at
z = 50 mm); that design folds out of the y-z plane and has tilted, decentred surfaces. The report
cannot be filed until a made-up system that draws wrongly is found; this file is the starting
point (change the mirror to ``ry`` or add a tilt with ``rx`` and ``ry`` together).
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from optiland.optic import Optic

optic = Optic()
optic.surfaces.add(index=0, thickness=np.inf)
optic.surfaces.add(index=1, x=0, y=0, z=0, is_stop=True)
optic.surfaces.add(index=2, z=10, radius=60, material="N-BK7")
optic.surfaces.add(index=3, z=14, radius=-60)
optic.surfaces.add(index=4, z=30, rx=-np.pi / 4, material="mirror")
optic.surfaces.add(index=5, z=30, y=41.5, rx=np.pi / 2)
optic.set_aperture("EPD", 5)
optic.fields.set_type("angle")
optic.fields.add(y=0)
optic.fields.add(y=5)
optic.wavelengths.add(0.587, is_primary=True)

optic.trace(Hx=0, Hy=1, wavelength=0.587, num_rays=3, distribution="line_y")
last = optic.surfaces
print(
    "rays at the image: global z",
    np.round(np.ravel(last.z[-1]), 2),
    " y",
    np.round(np.ravel(last.y[-1]), 2),
)

fig, ax = optic.draw(num_rays=3)
z = np.concatenate([np.ravel(line.get_xdata()) for line in ax.get_lines()])
y = np.concatenate([np.ravel(line.get_ydata()) for line in ax.get_lines()])
print(
    f"drawn lines: z from {np.nanmin(z):.1f} to {np.nanmax(z):.1f}, y from {np.nanmin(y):.1f} to {np.nanmax(y):.1f}"
)
print("the rays run to z = 30 and then up to y = 41.5 (global); the image surface is at y = 41.5")
plt.close(fig)
