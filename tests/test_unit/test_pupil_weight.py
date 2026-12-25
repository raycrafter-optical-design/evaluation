"""The weight that conserves the light over the pupil (raycrafter #580, #583), against an exact
answer that uses neither a reference sphere nor a weight."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
from numpy.polynomial import legendre

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax.converged_strehl import (
    converged_axial_strehl,
    field_row,
    huygens_wavelength_um,
    rays_through,
)

DESIGNS = REPO_ROOT / "designs/from_raycrafter"


def exact_axial_strehl(details: Path) -> float:
    """The Strehl ratio at the centre of an on-axis image (in air, an even pupil), from where
    Zemax's rays cross the plane of the exit pupil and nothing else.

    There the amplitude is that of the light conserved between neighbouring rays, and the phase
    is the path gained along the plane, the integral of sin(angle) dh. The image is the first
    Rayleigh-Sommerfeld integral over the plane; the perfect wave has the same amplitude. Light is
    a vector wave: of a ray's field, turned with the ray, (1 + cos(angle)) / 2 adds up at the
    focus, averaged round the axis (Richards and Wolf, 1959).
    """
    field, rays = field_row(details), rays_through(details)
    wave_number = 2 * math.pi / (huygens_wavelength_um(details / "huygens_psf.txt") * 1e-3)
    pupil_z = field["exit_pupil_position_mm"]
    px, py, x, y, z, cosine_l, cosine_m, cosine_n = (
        np.array([ray[name] for ray in rays if math.hypot(ray["px"], ray["py"]) > 1e-9])
        for name in ("px", "py", "X", "Y", "Z", "L", "M", "N")
    )
    radius = np.hypot(px, py)
    outward = (px * cosine_l + py * cosine_m) / radius  # sin(angle), signed
    height = (px * x + py * y) / radius + (pupil_z - z) * outward / cosine_n

    def even(values: np.ndarray) -> legendre.Legendre:
        return legendre.Legendre.fit(radius**2, values / radius, 8, domain=[0, 1])

    height_fit, sine_fit = even(height), even(outward)
    nodes, weights = legendre.leggauss(4000)
    rho, weights = (nodes + 1) / 2, weights / 2
    h = rho * height_fit(rho**2)
    dh = height_fit(rho**2) + 2 * rho**2 * height_fit.deriv()(rho**2)
    sine = rho * sine_fit(rho**2)
    slope = legendre.Legendre.fit(rho**2, sine * dh / rho, 20, domain=[0, 1])
    gained = slope.integ(lbnd=0)(rho**2) / 2
    # amplitude² x cos(angle) x h dh = rho drho, the light of a ring
    amplitude = np.sqrt(np.abs(rho / (h * dh)) / np.sqrt(1 - sine**2))
    to_image = np.hypot(h, pupil_z)
    forward = -math.copysign(1, pupil_z)  # the image is before an exit pupil that is behind it
    ring = weights * np.abs(h * dh) * amplitude / to_image**2
    near = 1 - 1 / (1j * wave_number * to_image * forward)

    def light(path: np.ndarray, cosine: np.ndarray) -> float:
        waves = np.exp(1j * wave_number * (path + forward * to_image))
        return abs(np.sum(ring * near * waves * (1 + cosine) / 2)) ** 2

    perfect = light(-forward * to_image, abs(pupil_z) / to_image)
    return light(gained, np.sqrt(1 - sine**2)) / perfect


@pytest.mark.parametrize(
    ("design", "even_weight_is_off_by"),
    [("Galilean_telescope", 0.003), ("asphere_ACL2520U", 0.003), ("keplerian_telescope", 0.004)],
)
def test_the_converged_strehl_ratio_is_the_exact_one(design, even_weight_is_off_by):
    details = DESIGNS / design / "Zemax_reference_output/as_exported/field_+0_deg"
    result, exact = converged_axial_strehl(details), exact_axial_strehl(details)
    assert math.isclose(result["zemax_converged_at_centre"], result["zemax_converged_strehl"])
    assert abs(result["zemax_converged_strehl"] - exact) < 2e-4
    assert abs(result["zemax_converged_even_weight"] - exact) > even_weight_is_off_by
