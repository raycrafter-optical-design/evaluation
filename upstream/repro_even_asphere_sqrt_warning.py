"""Evaluation issue 223: EvenAsphere warns "invalid value encountered in sqrt" for rays that miss it

``EvenAsphere.distance`` warns for rays that miss the surface; ``StandardGeometry.distance``, for
the same rays and the same base conic, is quiet. On 0.7.0 a plain ``Optic.trace`` goes through
the compiled trace plan and is quiet; the warning comes from the Python path
(``Geometry.distance``), which a trace takes whenever the plan cannot be used (e.g. any surface
or geometry subclass), and which 0.6.3 always took.

Standalone reproduction. Run it against the pinned Optiland (0.7.0):

    uv run python upstream/repro_even_asphere_sqrt_warning.py
"""

import warnings
from importlib.metadata import version

import numpy as np
from optiland.coordinate_system import CoordinateSystem
from optiland.geometries import EvenAsphere, StandardGeometry
from optiland.rays import RealRays

# Thorlabs ACL2520U-A's aspheric face: R 10.462 mm, k -0.6265, A4 1.5e-5 (clear radius 10 mm)
RADIUS, CONIC = 10.462, -0.6265
geometries = {
    "StandardGeometry": StandardGeometry(CoordinateSystem(), RADIUS, CONIC),
    "EvenAsphere": EvenAsphere(CoordinateSystem(), RADIUS, CONIC, coefficients=[0.0, 1.5e-5]),
}

# Parallel rays at 25 degrees, from 40 mm below to 40 mm above the axis, starting at z = -5
heights = np.linspace(-40.0, 40.0, 81)
slope = np.tan(np.radians(25.0))
n = heights.size
direction = 1.0 / np.sqrt(1.0 + slope**2)

print("optiland", version("optiland"))
for name, geometry in geometries.items():
    rays = RealRays(
        np.zeros(n),
        heights,
        np.full(n, -5.0),
        np.zeros(n),
        np.full(n, slope * direction),
        np.full(n, direction),
        np.ones(n),
        np.full(n, 0.55),
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        distance = np.asarray(geometry.distance(rays))
    messages = sorted({str(w.message) for w in caught if issubclass(w.category, RuntimeWarning)})
    print(
        f"{name:17s} rays missing (NaN): {int(np.isnan(distance).sum()):3d}  warnings: {messages}"
    )
