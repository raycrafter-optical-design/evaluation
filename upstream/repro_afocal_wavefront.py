"""Optiland's wavefront of a nearly collimated output with its exit pupil at the image
(issues 29 and 30 in ``optiland_issues_found.md``). Needs only Optiland::

    uv run python upstream/repro_afocal_wavefront.py

Two pairs of N-BK7 plano-convex lenses 200 mm apart relay a collimated 15 mm beam to a stop
100 mm behind them, which is also the image. Zemax's numbers are typed in below, from
``designs/from_zemax/relay_custom_spha/Zemax_reference_output/``.
"""

import numpy as np
from optiland.optic import Optic
from optiland.wavefront import OPD

# OpticStudio 24.1.3, on axis, 0.5875618 um: OPD (waves) of the marginal ray, afocal or not.
ZEMAX_MARGINAL_OPD_WAVES = 26.5347
RADIUS_MM = 103.0


def relay() -> Optic:
    """The relay, as the Zemax file has it once its ignored surfaces are left out."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    surfaces = [  # radius (mm), thickness after (mm), material after
        (RADIUS_MM, 2.8, "N-BK7"),
        (np.inf, 0.0, "air"),
        (RADIUS_MM, 2.8, "N-BK7"),
        (np.inf, 200.0 + 0.0, "air"),
        (np.inf, 2.8, "N-BK7"),
        (-RADIUS_MM, 0.0, "air"),
        (np.inf, 2.8, "N-BK7"),
        (-RADIUS_MM, 100.0, "air"),
    ]
    for number, (radius, thickness, material) in enumerate(surfaces, start=1):
        optic.surfaces.add(index=number, radius=radius, thickness=thickness, material=material)
    optic.surfaces.add(index=9, thickness=0.0, is_stop=True)
    optic.surfaces.add(index=10)
    optic.set_aperture("EPD", 15.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.5875618, is_primary=True)
    return optic


def marginal_opd(optic: Optic, afocal: bool) -> float:
    """OPD (waves) of the ray at the top of the pupil."""
    wavefront = OPD(optic, (0, 0), 0.5875618, afocal=afocal)
    data = wavefront.get_data((0, 0), 0.5875618)
    radius = np.hypot(data.pupil_x, data.pupil_y)
    return float(data.opd[np.argmax(radius)])


if __name__ == "__main__":
    system = relay()
    print("EFL (mm), Zemax -1885.498:", float(system.paraxial.f2()))
    print("exit pupil from the image (mm):", float(system.paraxial.XPL()))
    print("Zemax marginal OPD (waves):          ", ZEMAX_MARGINAL_OPD_WAVES)
    print("Optiland, default reference sphere:  ", marginal_opd(system, afocal=False))
    print("Optiland, afocal=True (plane):       ", marginal_opd(system, afocal=True))
