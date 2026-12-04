"""Optiland's Seidel sums (``optic.aberrations.seidels()``) ignore the polynomial terms of an
even asphere: only the conic constant enters (issue 26 in ``optiland_issues_found.md``).
Needs only Optiland (tested with 0.6.3)::

    uv run python upstream/repro_seidel_ignores_asphere_terms.py

A surface z = c r^2 / (1 + sqrt(1 - (1 + k) c^2 r^2)) + A4 r^4 has, to fourth order in r, the sag
of a conic whose constant k_eff satisfies (1 + k_eff) c^3 / 8 = (1 + k) c^3 / 8 + A4, that is
k_eff = k + 8 A4 / c^3. The third-order (Seidel) aberrations depend on the sag to fourth order
only, so the two surfaces must give the same Seidel sums (and the real rays of the two lenses
agree closely, below). Optiland gives the A4 lens the Seidel sums of the sphere. OpticStudio,
whose Seidel listing includes the A4 term, agrees with the conic (checked on the Zemax design
US08964096-2). The same on main cd0a7569; the diff is in upstream/patches/.
"""

import warnings

import numpy as np
from optiland.optic import Optic

warnings.simplefilter("ignore")

RADIUS_MM = 40.0
A4_PER_MM3 = -2.0e-6  # r^4 coefficient of the first surface, mm^-3


def singlet(front: str) -> Optic:
    """An N-BK7 singlet, EPD 10 mm, stop 20 mm in front, fields 0 and 5 degrees, image at the
    paraxial focus. The front surface is a sphere, an even asphere (A4 on r^4), or the conic with
    the same fourth-order sag."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=20.0, is_stop=True)
    if front == "sphere":
        optic.surfaces.add(index=2, radius=RADIUS_MM, thickness=4.0, material="N-BK7")
    elif front == "asphere":
        optic.surfaces.add(
            index=2,
            surface_type="even_asphere",
            radius=RADIUS_MM,
            thickness=4.0,
            material="N-BK7",
            coefficients=[0.0, A4_PER_MM3],  # C1 (r^2), C2 (r^4)
        )
    else:
        curvature = 1.0 / RADIUS_MM
        conic = 8.0 * A4_PER_MM3 / curvature**3
        optic.surfaces.add(index=2, radius=RADIUS_MM, conic=conic, thickness=4.0, material="N-BK7")
    optic.surfaces.add(index=3, radius=-RADIUS_MM, thickness=60.0)
    optic.surfaces.add(index=4)
    optic.set_aperture("EPD", 10.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.fields.add(y=5.0)
    optic.wavelengths.add(0.5875618, is_primary=True)
    optic.image_solve()
    return optic


def rms_spot_um(optic: Optic) -> float:
    """RMS spot radius (um) on axis, 12 rings, about the centroid."""
    from optiland.analysis import SpotDiagram

    spot = SpotDiagram(optic, num_rings=12)
    return 1000.0 * float(np.ravel(spot.rms_spot_radius())[0])


print("Seidel sums S1..S5 (sphere, even asphere with A4, conic with the same r^4 sag):")
for front in ("sphere", "asphere", "conic"):
    sums = np.ravel(singlet(front).aberrations.seidels())
    print(
        f"  {front:8s}",
        np.array2string(sums, precision=6),
        f"  on-axis RMS spot {rms_spot_um(singlet(front)):.3f} um",
    )
