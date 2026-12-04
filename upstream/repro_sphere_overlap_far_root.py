"""Evaluation issue 87:  ray-sphere intersection takes the far side of the sphere where lens rims overlap,
Zemax the near backward root (to file)

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_sphere_overlap_far_root.py
"""

import numpy as np
from optiland.coordinate_system import CoordinateSystem
from optiland.geometries import StandardGeometry
from optiland.rays import RealRays

geometry = StandardGeometry(CoordinateSystem(), 78.28, 0.0)
y0, z0 = -16.7589, 1.8727  # the surface's sag at this height is 1.8150: the ray starts beyond it
slope = 92.9 / 58.2  # heading outward, 58 degrees to the axis
norm = np.hypot(1.0, slope)
rays = RealRays([0.0], [y0], [z0], [0.0], [slope / norm], [1.0 / norm], [1.0], [0.55])
t = float(geometry.distance(rays)[0])
print(t, y0 + t * slope / norm, z0 + t / norm)
