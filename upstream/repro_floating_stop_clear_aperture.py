"""Optiland entry 52: real ray aiming with "float by stop size" fills the stop's clear aperture

Standalone reproduction, needs only Optiland:

    uv run python upstream/repro_floating_stop_clear_aperture.py

With ``set_aperture("float_by_stop_size", D)`` the paraxial pupil uses the stop diameter ``D``, but
the real ray aimers aim at the stop surface's own physical aperture when it has one
(``FloatByStopStrategy.calculate_stop_radius``). Zemax fills the stop's semi-diameter whatever its
clear aperture (evaluation #244, #259). The two systems are the designs
``floating_stop_diam5_clap12p7`` and ``floating_stop_diam12p7_clap5``, where Zemax's rays reach
5.000 and 12.700 mm on the stop. With the issue fixed, both aimers print those numbers.
"""

from importlib.metadata import version

from optiland.optic import Optic
from optiland.physical_apertures import RadialAperture


def lens(stop_radius, clear_radius):
    """N-BK7 biconvex lens, 150 mm from the object. Its front is the stop."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=150.0)
    optic.surfaces.add(index=1, radius=102.4, thickness=3.58, material="N-BK7", is_stop=True)
    optic.surfaces.add(index=2, radius=-102.4, thickness=296.42)
    optic.surfaces.add(index=3)
    optic.surfaces[1].aperture = RadialAperture(r_max=clear_radius)
    optic.set_aperture("float_by_stop_size", 2 * stop_radius)
    optic.fields.set_type("object_height")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(0.55, is_primary=True)
    return optic


print("optiland", version("optiland"))
for stop_radius, clear_radius in ((5.0, 12.7), (12.7, 5.0)):
    optic = lens(stop_radius, clear_radius)
    print(f"stop radius {stop_radius}, clear radius {clear_radius}, EPD {optic.paraxial.EPD():.1f}")
    for aiming in ("paraxial", "iterative", "robust"):
        optic.ray_tracer.set_aiming(aiming)
        optic.trace_generic(0, 0, 0, 1, 0.55)  # the marginal ray on the axis
        print(f"  {aiming:9s} marginal ray at y = {optic.surfaces.y[1, 0]:.3f} on the stop")
