"""Optiland entry 45: paraxial calculations ignore a surface's interaction model

Standalone reproduction, needs only Optiland:

    uv run python upstream/repro_paraxial_ignores_interaction_model.py

A flat surface with a phase profile that focuses at 10 mm. The real rays see its power.
``trace_generic`` (focal length, f-number, exit pupil) does not, so the wavefront's reference
sphere has the wrong radius. ``paraxial.trace`` asks the surface's own
``interact_paraxial_rays``, which bends the ray the wrong way. The expected values are in brackets.
The wavefront was checked by hand too: the path to a sphere of radius 18 mm and 50 mm about the
focus gives the same 8.848 and 9.052 waves.
"""

import warnings
from importlib.metadata import version

import numpy as np
from optiland.optic import Optic
from optiland.phase import RadialPhaseProfile
from optiland.wavefront import OPD

warnings.filterwarnings("ignore", message="divide by zero")  # from f2()
WAVELENGTH_UM, FOCAL_MM = 0.55, 10.0


def lens(**flat_surface):
    """The stop, 8 mm of air, a flat surface that focuses at 10 mm, and the image there."""
    optic = Optic()
    optic.surfaces.add(index=0, thickness=np.inf)
    optic.surfaces.add(index=1, thickness=8.0, is_stop=True)
    optic.surfaces.add(index=2, thickness=FOCAL_MM, **flat_surface)
    optic.surfaces.add(index=3)
    optic.set_aperture("EPD", 5.0)
    optic.fields.set_type("angle")
    optic.fields.add(y=0.0)
    optic.wavelengths.add(WAVELENGTH_UM, is_primary=True)
    return optic


def wavefront_pv(optic):
    """Peak-to-valley wavefront on the axis (waves)."""
    return np.ptp(OPD(optic, (0, 0), WAVELENGTH_UM).get_data((0, 0), WAVELENGTH_UM).opd)


# phase = -k r^2 / (2 f), r in mm
focusing = RadialPhaseProfile([-np.pi / (WAVELENGTH_UM * 1e-3 * FOCAL_MM)])
phase = lens(phase_profile=focusing)
ideal = lens(surface_type="paraxial", f=FOCAL_MM)
paraxial = phase.paraxial

print("optiland", version("optiland"))
print(f"f2 {paraxial.f2():.3f} (10), FNO {paraxial.FNO():.3f} (2), XPL {paraxial.XPL():.3f} (-50)")

print("height at the image of a ray that enters at y = 0.025 mm, parallel to the axis (0):")
print(f"  real rays      {abs(phase.trace_generic(0, 0, 0, 0.01, WAVELENGTH_UM).y[0]):.4f}")
print(f"  trace_generic  {paraxial.trace_generic(0.025, 0.0, 0.0, WAVELENGTH_UM)[0][-1, 0]:.4f}")
paraxial.trace(0, 0.01, WAVELENGTH_UM)
print(f"  paraxial.trace {phase.surfaces.y[-1, 0]:.4f}")

print(f"wavefront, peak to valley: {wavefront_pv(phase):.3f} waves")
paraxial.exit_pupil_point_gcs = ideal.paraxial.exit_pupil_point_gcs
print(f"  with the exit pupil at XPL = -50: {wavefront_pv(phase):.3f} waves")
