"""How much each part of the pupil counts in the converged Strehl ratios: sqrt(J) of the exit-pupil
reference sphere (raycrafter #580 and #583; evaluation #266 and #287).

Zemax's rays start evenly over the entrance pupil, each with the light of its own cell. A cell
crosses the reference sphere (radius R) over an area R² J / N of it, where J is
``|d u / d(px, py)|``, u being the direction cosines of the sphere's points from its centre, and N
their cosine along the axis u is measured across. The light is conserved, so the amplitude there
is sqrt(N / J), and the cell's share of a scalar sum at the image is amplitude times area,
sqrt(J / N). Light is a vector wave: each ray's field turns with the ray, and at the focus only
(1 + N) / 2 of it adds up (Richards and Wolf, 1959). That is sqrt(N) to 0.3 % at NA 0.5, so the
weight for light is sqrt(J), which is also RayCrafter's (raycrafter #236). J is the sphere's own,
not that of the rays' directions: the two differ by the transverse aberration over the pupil
distance (raycrafter #580). For light that leaves collimated the PSF is over angle and the
"sphere" is a plane across the beam: u is the place on it.

Zemax's Huygens PSF counts every ray the same (a weight of 1), which conserves light only where
J is even.

Checked on 18 focused on-axis designs against the diffraction integral from the plane of the exit
pupil, each ray's field turned with the ray, built from Zemax's rays alone with no reference
sphere and no weight (2026-12-25): a Strehl ratio with sqrt(J) is within 0.0001 of it on 16,
0.0005 on SMOD4.5 and 0.0006 on cousa_with_achromat_scan_engine (NA 0.64 and 0.49). An even weight
is up to 0.009 off (Galilean_telescope: exact 0.1684, sqrt(J) 0.1684, even 0.1726), and the scalar
sqrt(J / N) up to 0.008. An independent calculation on raycrafter #583 found the same.
``tests/test_unit/test_pupil_weight.py`` repeats three of them. All of it rests on geometrical
light at the exit pupil, so immersion_object_under_coverslip, whose exit pupil is 1.4 mm from the
image (Fresnel number about 3), is not settled by it: with the edge sharp in other planes the
integral gives 0.959 to 0.964.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.polynomial import legendre

from evaluation_tools.from_zemax import zemax_reference as zemax

DIRECTION_DEGREE = 8  # of the polynomial in (px, py) fitted to the wavelets' directions
RADIAL_DEGREE = 8  # of the polynomial in rho² fitted to sin(angle) / rho on the axis


def on_reference_sphere(rays: list[dict], field: dict, system: dict) -> np.ndarray:
    """The direction cosines (x, y, z) of the wavelets of the exit-pupil reference sphere, along
    the light, one for each ray; for collimated light, minus the places across the beam (mm).

    Parameters
    ----------
    rays : list of dict
        The field's rows of ``rays_at_image.csv``.
    field : dict
        Its row of ``fields.csv``: the sphere's centre is the chief ray's image point, and its
        radius comes from the exit pupil position.
    system : dict
        The run's ``system.json``.
    """

    def columns(*names: str) -> np.ndarray:
        return np.array([[ray[name] for name in names] for ray in rays])

    chief_point = np.array([field[f"chief_{axis}_mm"] for axis in "xyz"])
    chief = np.array([field[f"chief_{axis}"] for axis in "lmn"])
    from_chief = columns("X", "Y", "Z") - chief_point
    direction = columns("L", "M", "N")
    if system.get("afocal_image_space"):
        # Slid along the chief ray to the image plane: exp(-2 pi i x.angle / wavelength)
        along = (from_chief @ chief) / (direction @ chief)
        across = from_chief - along[:, None] * direction
        return -(across - across[:, 2:] * (chief / chief[2]))
    exit_pupil_mm = field["exit_pupil_position_mm"]
    radius = abs(exit_pupil_mm / chief[2])
    # The ray's crossing of the sphere on the exit pupil's side: from_chief - t direction
    middle = np.sum(from_chief * direction, axis=1)
    root = np.sqrt(np.maximum(middle**2 - np.sum(from_chief**2, axis=1) + radius**2, 0.0))
    side = -math.copysign(1.0, exit_pupil_mm * chief[2])
    on_sphere = from_chief - (middle + side * root)[:, None] * direction
    # Along the light: from the sphere to its centre where the exit pupil is before the image,
    # else away from it. After an odd number of mirrors the light runs towards -z, and Zemax
    # gives the rays' cosines turned round (N > 0).
    mirrors = sum(surface["material"] == "MIRROR" for surface in zemax.traced_surfaces(system))
    before_image = side * (-1) ** mirrors > 0
    return (-on_sphere if before_image else on_sphere) / radius


@dataclass
class Directions:
    """The wavelets' directions (or places, for collimated light) as polynomials in (px, py)."""

    powers: list[tuple[int, int]]
    coefficients: np.ndarray  # one column for x, one for y

    @classmethod
    def fit(cls, px: np.ndarray, py: np.ndarray, values: np.ndarray) -> Directions:
        """The least-squares polynomials through ``values`` (n, 2) at the pupil points."""
        powers = [
            (a, b) for a in range(DIRECTION_DEGREE + 1) for b in range(DIRECTION_DEGREE + 1 - a)
        ]
        matrix = np.column_stack([px**a * py**b for a, b in powers])
        coefficients = np.linalg.lstsq(matrix, values, rcond=None)[0]
        coefficients[powers.index((0, 0))] = 0.0  # from the pupil's centre, the chief ray
        return cls(powers, coefficients)

    def __call__(self, px: np.ndarray, py: np.ndarray) -> np.ndarray:
        """The directions (n, 2) from that of the pupil's centre, the chief ray's."""
        return np.column_stack([px**a * py**b for a, b in self.powers]) @ self.coefficients

    def jacobian(self, px: np.ndarray, py: np.ndarray) -> np.ndarray:
        """J = ``|d(x, y) / d(px, py)|`` at the points."""
        along_x = np.column_stack([a * px ** max(a - 1, 0) * py**b for a, b in self.powers])
        along_y = np.column_stack([b * px**a * py ** max(b - 1, 0) for a, b in self.powers])
        by_x, by_y = along_x @ self.coefficients, along_y @ self.coefficients
        return np.abs(by_x[:, 0] * by_y[:, 1] - by_x[:, 1] * by_y[:, 0])

    def density_spread(self, px: np.ndarray, py: np.ndarray) -> float:
        """The largest over the smallest J over the points."""
        jacobian = self.jacobian(px, py)
        return float(jacobian.max() / jacobian.min()) if jacobian.min() > 0 else math.inf

    def weight(self, px: np.ndarray, py: np.ndarray) -> np.ndarray:
        """sqrt(J) at the points (module docstring); only its shape over the pupil counts."""
        return np.sqrt(self.jacobian(px, py))


def wavelet_directions(rays: list[dict], field: dict, system: dict) -> Directions:
    """The directions across x and y of the wavelets of a field's reference sphere, over the
    pupil (``on_reference_sphere``)."""
    px, py = (np.array([ray[name] for ray in rays]) for name in ("px", "py"))
    return Directions.fit(px, py, on_reference_sphere(rays, field, system)[:, :2])


@dataclass
class RadialWeight:
    """sqrt(J) over a pupil of revolution, as a function of the pupil radius rho: the sine of
    a wavelet's angle from the chief ray is s = rho P(rho²), and J = (s / rho) ds/drho."""

    sine_over_rho: legendre.Legendre
    residual: float  # of the fit, as a share of the largest sine

    @classmethod
    def fit(cls, rays: list[dict], field: dict, system: dict) -> RadialWeight:
        """From the rays of an on-axis field that reach the image."""
        rho = np.array([math.hypot(ray["px"], ray["py"]) for ray in rays])
        chief = np.array([field[f"chief_{axis}"] for axis in "lmn"])
        directions = on_reference_sphere(rays, field, system)
        sine = np.linalg.norm(directions - np.outer(directions @ chief, chief), axis=1)
        off_centre = rho > 1e-9
        rho, sine = rho[off_centre], sine[off_centre]
        degree = min(RADIAL_DEGREE, len(np.unique(rho.round(6))) // 2 - 1)
        polynomial = legendre.Legendre.fit(rho**2, sine / rho, degree, domain=[0.0, 1.0])
        residual = float(np.max(np.abs(polynomial(rho**2) * rho - sine)) / np.max(sine))
        return cls(polynomial, residual)

    def jacobian(self, rho: np.ndarray) -> np.ndarray:
        """J at the pupil radii; negative beyond a fold of the pupil on the sphere."""
        value = self.sine_over_rho(rho**2)
        return value * (value + 2.0 * rho**2 * self.sine_over_rho.deriv()(rho**2))

    def __call__(self, rho: np.ndarray) -> np.ndarray:
        """sqrt(J) at the pupil radii."""
        return np.sqrt(self.jacobian(rho))
