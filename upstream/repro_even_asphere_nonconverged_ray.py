"""Evaluation issue 8: Even asphere: a ray that cannot be placed on the surface counts as transmitted

Standalone reproduction. Run it against the pinned Optiland (0.6.3):

    uv run python upstream/repro_even_asphere_nonconverged_ray.py
"""

import numpy as np
from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture
from optiland.rays import RealRays

optic = Optic()
optic.surfaces.add(index=0, radius=np.inf, thickness=np.inf)
optic.surfaces.add(
    index=1,
    surface_type="even_asphere",
    radius=18.281,
    conic=-1.0,
    coefficients=[0.0, 2e-6],
    thickness=18.5,
    material="N-BK7",
    is_stop=True,
    aperture=RadialAperture(r_max=22.5),
)
optic.surfaces.add(index=2, radius=-130.0, thickness=22.25, aperture=RadialAperture(r_max=22.5))
optic.surfaces.add(index=3)

n = 2000  # a fan at 15 degrees, wider than the lens
heights, zero = np.linspace(-67.5, 67.5, n), np.zeros(n)
slope = np.tan(np.radians(15))
along_z = np.full(n, 1 / np.sqrt(1 + slope**2))
rays = RealRays(
    x=zero,
    y=heights - 5 * slope,
    z=zero - 5,
    L=zero,
    M=slope * along_z,
    N=along_z,
    intensity=zero + 1,
    wavelength=zero + 0.587,
)
optic.surfaces.trace(rays)

s = optic.surfaces
arrived = (s.intensity[-1] > 0) & np.isfinite(s.y[-1])
off = np.zeros(n)
for k in (1, 2):
    geometry = s.surfaces[k].geometry
    vertex_z = float(np.ravel(geometry.cs.z)[0])
    off = np.fmax(off, np.abs(s.z[k] - vertex_z - geometry.sag(s.x[k], s.y[k])))
print(arrived.sum(), (arrived & (off > 1e-5)).sum(), off[arrived].max())
