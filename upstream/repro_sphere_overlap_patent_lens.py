"""Evaluation issue 87: a patent lens in which steep rays go to the far side of a sphere.

US 8,964,096, example 2, at 16 degrees. The rims of surfaces 4 and 5 overlap slightly, so 9 of the
331 rays leave surface 4 a little (up to 0.08 mm) beyond surface 5. Optiland moves them 110 mm
forward to the far side of surface 5, and they are lost. OpticStudio takes them back and passes all
331, with an RMS spot of 31.15 um. The indices are OpticStudio's, as Optiland lacks LASFN8.

Standalone; needs only Optiland (PyTorch is used too if it is installed):

    uv run python upstream/repro_sphere_overlap_patent_lens.py
"""

import math

import numpy as np
import optiland.backend as be
from optiland.distribution import create_distribution
from optiland.materials import IdealMaterial
from optiland.optic import Optic

# US 8,964,096, example 2: curvature, thickness, index behind at 0.5876 um, r^4 to r^10 terms
SURFACES = [
    (1.7412805377e-2, 5.744, 1.8349979540, None),
    (1.7161283458e-3, 0.100, 1.0, None),
    (4.0821325060e-2, 4.861, 1.9026500246, None),
    (2.3713540432e-2, 1.500, 1.0, (-1.01e-6, -9.23e-10, -4.3e-12, 1.53e-14)),
    (1.2774655084e-2, 1.600, 1.7536700167, None),  # the sphere that is missed
    (5.7700075010e-2, 9.946, 1.0, None),
    (0.0, 7.607, 1.0, None),  # stop
    (-4.5886293764e-2, 1.800, 1.8466630254, None),
    (7.9441368298e-3, 5.803, 1.8349979540, None),
    (-2.8206357713e-2, 0.200, 1.0, None),
    (1.3203359463e-3, 4.500, 1.9108224187, None),
    (-1.1423610318e-2, 0.500, 1.0, (2.53e-6, -9.11e-10, 1.21e-11, -3.07e-14)),
    (-4.8686676891e-3, 5.445, 1.9108224187, None),
    (-3.2971743216e-2, 1.000, 1.7618200300, None),
    (-2.3859515175e-2, 37.18451148, 1.0, None),
]

for backend in be.list_available_backends():
    be.set_backend(backend)
    if backend == "torch":
        be.set_precision("float64")

    lens = Optic()
    lens.surfaces.add(index=0, thickness=math.inf)
    for index, (curvature, thickness, n, terms) in enumerate(SURFACES, start=1):
        kind = {"surface_type": "even_asphere", "coefficients": [0.0, *terms]} if terms else {}
        lens.surfaces.add(
            index=index,
            radius=1 / curvature if curvature else math.inf,
            thickness=thickness,
            material=IdealMaterial(n),
            is_stop=index == 7,
            **kind,
        )
    lens.surfaces.add(index=16)
    lens.set_aperture("EPD", 34.2381)
    lens.fields.set_type("angle")
    lens.fields.add(y=16)
    lens.wavelengths.add(0.5875618, is_primary=True)

    # 331 rays over the vignetted pupil of the file (VCX, VCY and VDY of the 16 degree field)
    pupil = create_distribution("hexapolar")
    pupil.generate_points(10)
    px = 0.75 * pupil.x
    py = -0.136107 + 0.788016 * pupil.y
    lens.trace_generic(be.zeros_like(px), be.ones_like(px), px, py, 0.5875618)

    x, y, z = (be.to_numpy(getattr(lens.surfaces, axis)) for axis in "xyz")
    step = np.sqrt((x[5] - x[4]) ** 2 + (y[5] - y[4]) ** 2 + (z[5] - z[4]) ** 2)
    far = step > 50
    arrived = np.isfinite(y[16])
    spot = np.hypot(x[16] - x[16][arrived].mean(), y[16] - y[16][arrived].mean())[arrived]
    print(
        f"{backend}: {far.sum()} of {far.size} rays move {step[far].min():.1f} to {step[far].max():.1f} mm"
        f" from surface 4 to 5 (the others at most {step[~far].max():.1f} mm)"
    )
    print(
        f"    heights: y = {y[4][far].min():.2f} to {y[4][far].max():.2f} mm on surface 4,"
        f" {y[5][far].min():.2f} to {y[5][far].max():.2f} mm on surface 5"
    )
    print(
        f"    {arrived.sum()} rays reach the image, {(far & arrived).sum()} of them moved;"
        f" RMS spot {1000 * np.sqrt((spot**2).mean()):.2f} um"
    )
