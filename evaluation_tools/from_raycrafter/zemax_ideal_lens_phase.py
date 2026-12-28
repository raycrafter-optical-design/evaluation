"""The phase Zemax's ideal lens adds, put in place of RayCrafter's, for a like-for-like wavefront.

Zemax's Paraxial surface and RayCrafter's ideal lens bend every ray alike, but once the light that
arrives is aberrated they do not add the same phase (raycrafter #510). Both add up the change of
the ray's direction along a line from the chief ray to the ray. RayCrafter's line is straight on
the lens, and it counts the whole change. Zemax follows the real rays between the two along a
straight line in the pupil, and counts the change only along the fixed direction from the chief ray
to the ray:

    integral of ((n' L' - n L) . e) d|r - r_chief|

with r where a ray meets the lens and e the unit vector on the lens from the chief ray to the ray.
The rule was read off Zemax's own per-ray OPD on other designs (telescopes and fold mirrors), which
it gives to 0.0002 waves rms (raycrafter #511); nothing in it is fitted to the design compared.

RayCrafter does all the tracing. Where its rays meet the lens and how much they are bent is written
as polynomials of the place in the pupil, so that the rays between two others need no trace.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

import numpy as np
from raycrafter.core import ideal_lens_path, wavefront
from raycrafter.core.field_launch import pupil_points
from raycrafter.core.optic_builder import build_optic
from raycrafter.core.ray_launch import join_rays, launch_fields_reporting, trace_rays

SAMPLING_RINGS = 16  # hexapolar rings of rays across the whole pupil that are fitted (817 rays)
DEGREE = 12  # of the polynomials (91 terms)
QUADRATURE_NODES = 16  # Gauss-Legendre, along the line from the chief ray to each ray
# The step in the share of that line for the derivative of |r - r_chief| (a central difference of
# polynomials of low degree: its error is far below the fit's)
DERIVATIVE_STEP = 1e-3
# The largest misfit allowed, in mm where a ray meets the lens and in direction cosines. Along a line
# a few mm long, 1e-7 in the direction adds at most a few 1e-7 mm: a few 1e-4 waves at 1 um, below
# the match limit of an RMS wavefront (1e-3 waves).
LARGEST_MISFIT = 1e-7


def _terms(u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """The products T_i(u) T_j(v) of Chebyshev polynomials with i + j <= ``DEGREE``, a column each."""
    in_u = np.polynomial.chebyshev.chebvander(u, DEGREE)
    in_v = np.polynomial.chebyshev.chebvander(v, DEGREE)
    return np.stack(
        [in_u[:, i] * in_v[:, j] for i in range(DEGREE + 1) for j in range(DEGREE + 1 - i)],
        axis=-1,
    )


@dataclass(frozen=True)
class RaysAtLens:
    """One field's rays at an ideal lens, as polynomials.

    Attributes
    ----------
    from_pupil : numpy.ndarray
        Coefficients that give, at a place in the pupil, where the ray meets the lens (x, y, mm)
        and the change of its optical direction cosines there.
    to_pupil : numpy.ndarray
        Coefficients that give the place in the pupil from where a ray meets the lens.
    middle_mm, radius_mm : numpy.ndarray, float
        The middle and the radius of the beam on the lens, which ``to_pupil`` is scaled by.
    """

    from_pupil: np.ndarray
    to_pupil: np.ndarray
    middle_mm: np.ndarray
    radius_mm: float

    def at(self, pupil: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Where the rays through these pupil points meet the lens, and their change of direction."""
        values = _terms(pupil[:, 0], pupil[:, 1]) @ self.from_pupil
        return values[:, :2], values[:, 2:]

    def pupil_of(self, on_lens_mm: np.ndarray) -> np.ndarray:
        """The pupil points of rays that meet the lens at these places."""
        scaled = (on_lens_mm - self.middle_mm) / self.radius_mm
        return _terms(scaled[:, 0], scaled[:, 1]) @ self.to_pupil


def _solved(terms: np.ndarray, values: np.ndarray, what: str) -> np.ndarray:
    """Least-squares coefficients; ``ValueError`` where the polynomials do not follow the rays."""
    coefficients, *_ = np.linalg.lstsq(terms, values, rcond=None)
    misfit = float(np.abs(terms @ coefficients - values).max())
    if misfit > LARGEST_MISFIT:
        raise ValueError(f"{what}: polynomials of degree {DEGREE} are {misfit:.1e} off the rays")
    return coefficients


def rays_at_lens(state: Any, light: Any, surface: int) -> RaysAtLens:
    """Trace one field's whole pupil to the ideal lens at ``surface`` and fit its rays there."""
    optic = build_optic(state)
    pupil_x, pupil_y = pupil_points("hexapolar", SAMPLING_RINGS)
    launched, _ = launch_fields_reporting(state, [light], optic, pupil_x, pupil_y)
    trace_rays(optic, join_rays(launched))
    before, after = ideal_lens_path._indices(  # noqa: SLF001
        optic.surfaces.surfaces[surface], light.wavelength_nm
    )

    def recorded(name: str, number: int) -> np.ndarray:
        return np.asarray(getattr(optic.surfaces, name)[number], dtype=float)

    axis = optic.surfaces.surfaces[surface].geometry.cs
    on_lens = np.column_stack(
        [recorded("x", surface) - float(axis.x), recorded("y", surface) - float(axis.y)]
    )
    change = np.column_stack(
        [after * recorded(name, surface) - before * recorded(name, surface - 1) for name in "LM"]
    )
    # A ray that a rim stops is still traced, so the fit covers the whole pupil.
    usable = np.isfinite(on_lens).all(axis=1) & np.isfinite(change).all(axis=1)
    pupil = np.column_stack([pupil_x, pupil_y])[usable]
    on_lens, change = on_lens[usable], change[usable]

    middle = on_lens.mean(axis=0)
    radius = float(np.hypot(*(on_lens - middle).T).max())
    scaled = (on_lens - middle) / radius
    return RaysAtLens(
        from_pupil=_solved(
            _terms(pupil[:, 0], pupil[:, 1]), np.hstack([on_lens, change]), "rays at the ideal lens"
        ),
        to_pupil=_solved(_terms(scaled[:, 0], scaled[:, 1]), pupil, "pupil points of the rays"),
        middle_mm=middle,
        radius_mm=radius,
    )


def zemax_path_mm(rays: RaysAtLens, on_lens_mm: np.ndarray) -> np.ndarray:
    """The path (mm) Zemax's ideal lens adds to rays that meet it at ``on_lens_mm`` (n x 2), from
    the chief ray (the module docstring gives the rule)."""
    pupil = rays.pupil_of(on_lens_mm)
    chief, _ = rays.at(np.zeros((1, 2)))
    across = rays.at(pupil)[0] - chief
    length = np.hypot(*across.T)[:, None]
    direction = np.divide(across, length, out=np.zeros_like(across), where=length > 0)

    def distance_from_chief(share: float) -> np.ndarray:
        return np.hypot(*(rays.at(share * pupil)[0] - chief).T)

    nodes, weights = np.polynomial.legendre.leggauss(QUADRATURE_NODES)
    path = np.zeros(len(pupil))
    for share, weight in zip((nodes + 1) / 2, weights / 2):
        _, change = rays.at(share * pupil)
        step = distance_from_chief(share + DERIVATIVE_STEP) - distance_from_chief(
            share - DERIVATIVE_STEP
        )
        path += weight * np.sum(change * direction, axis=1) * step / (2 * DERIVATIVE_STEP)
    return path


@contextmanager
def zemax_ideal_lens_phase() -> Iterator[None]:
    """RayCrafter's wavefronts with Zemax's phase at every ideal lens, for the ``with`` block.

    Only the phase changes: the rays, the light that gets through and the reference sphere stay
    RayCrafter's.
    """
    original = wavefront.path_correction
    fitted: dict[tuple[str, str, int], RaysAtLens] = {}

    def correction(state: Any, optic: Any, lights: list, groups: list[slice]) -> np.ndarray:
        added = np.zeros(max((group.stop for group in groups), default=0))
        for surface, focal_length_mm in ideal_lens_path.ideal_lens_surfaces(state):
            axis = optic.surfaces.surfaces[surface].geometry.cs
            on_lens = np.column_stack(
                [
                    np.asarray(optic.surfaces.x[surface], dtype=float) - float(axis.x),
                    np.asarray(optic.surfaces.y[surface], dtype=float) - float(axis.y),
                ]
            )
            # What Optiland has already added to each ray, as in ``ideal_lens_path``
            optilands = focal_length_mm - np.sign(focal_length_mm) * np.sqrt(
                np.sum(on_lens**2, axis=1) + focal_length_mm**2
            )
            for group, light in zip(groups, lights):
                key = (ideal_lens_path._design_key(state), repr(light), surface)  # noqa: SLF001
                if key not in fitted:
                    fitted[key] = rays_at_lens(state, light, surface)
                added[group] += zemax_path_mm(fitted[key], on_lens[group]) - optilands[group]
        return np.where(np.isfinite(added), added, 0.0)

    wavefront.path_correction = correction
    try:
        yield
    finally:
        wavefront.path_correction = original
