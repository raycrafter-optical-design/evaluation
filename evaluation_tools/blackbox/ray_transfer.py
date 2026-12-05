"""The black box surrogate (evaluation #29): a ray-transfer function and a clipping boundary.

A ray is given on the *input plane*, a flat surface in front of the lens, by its point
``r = (x, y)`` and direction cosines ``d = (l, m)``. The lens is taken to be rotationally
symmetric, so that with ``u = r.r``, ``v = d.d`` and ``w = r.d``

    position on the output plane   = A(u, v, w) r + B(u, v, w) d
    direction there                = C(u, v, w) r + D(u, v, w) d
    optical path between them      = E(u, v, w)
    the ray is blocked where         F(u, v, w) > 0, within the floor below

where ``A`` ... ``F`` are polynomials. Nothing here knows about Zemax or Optiland.
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np
from numpy.polynomial import legendre

# Newton iterations of the clipping fit, and its pull on the coefficients towards zero, which
# keeps them finite when the traced and blocked rays separate perfectly
CLIPPING_ITERATIONS = 60
CLIPPING_RIDGE = 1e-9
# A ray is only blocked where u, v and w (each on [-1, 1]) are no more than this below the
# smallest of any blocked ray sampled. Far from every blocked ray F is not held by the data: on
# the LSM04-BB it turned positive near the axis and blocked 6 % of the rays there
FLOOR_MARGIN = 0.05


def exponents(order: int) -> list[tuple[int, int, int]]:
    """Every combination of degrees in ``u``, ``v`` and ``w`` whose total is at most ``order``."""
    return [e for e in product(range(order + 1), repeat=3) if sum(e) <= order]


class Invariants:
    """The scaled invariants of rays, and polynomials in them.

    Parameters
    ----------
    radius_mm : float
        The largest distance from the axis on the input plane that is covered.
    sine : float
        The largest ``sqrt(l² + m²)`` that is covered.
    """

    def __init__(self, radius_mm: float, sine: float) -> None:
        self.radius_mm, self.sine = radius_mm, sine

    def scaled(self, rays: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Position and direction scaled to the domain, and ``(u, v, w)`` each in [-1, 1].

        ``rays`` is (n, 4): ``x_mm, y_mm, l, m``.
        """
        r = rays[:, 0:2] / self.radius_mm
        d = rays[:, 2:4] / self.sine
        u, v, w = (r * r).sum(1), (d * d).sum(1), (r * d).sum(1)
        return r, d, np.column_stack([2 * u - 1, 2 * v - 1, w])

    def inside(self, rays: np.ndarray) -> np.ndarray:
        """Which rays lie in the domain; the polynomials mean nothing outside it."""
        radius = np.hypot(rays[:, 0], rays[:, 1])
        sine = np.hypot(rays[:, 2], rays[:, 3])
        return (radius <= self.radius_mm * (1 + 1e-9)) & (sine <= self.sine * (1 + 1e-9))


def basis(points: np.ndarray, order: int) -> np.ndarray:
    """Products of Legendre polynomials at ``points`` (n, 3), in the order of ``exponents``."""
    each = [legendre.legvander(points[:, i], order) for i in range(3)]
    columns = [
        math.prod(each[i][:, degree] for i, degree in enumerate(e)) for e in exponents(order)
    ]
    return np.column_stack(columns)


class RayTransfer:
    """The map from a ray on the input plane to the ray on the output plane, at one wavelength.

    Parameters
    ----------
    invariants : Invariants
        The domain.
    order : int
        Total degree of each of the polynomials ``A`` ... ``E``.
    coefficients : dict, optional
        ``position`` (A then B), ``direction`` (C then D) and ``path`` (E, mm).
    """

    def __init__(
        self,
        invariants: Invariants,
        order: int,
        coefficients: dict[str, np.ndarray] | None = None,
    ) -> None:
        self.invariants, self.order = invariants, order
        self.coefficients = coefficients or {}

    def fit(self, rays: np.ndarray, out: np.ndarray, path_mm: np.ndarray) -> None:
        """Least-squares fit to ``rays`` and ``out`` (n, 4) and the optical paths ``path_mm``."""
        r, d, points = self.invariants.scaled(rays)
        terms = basis(points, self.order)
        # x and y share their polynomials, so each is two rows of one fit
        design = np.vstack(
            [np.hstack([terms * r[:, i, None], terms * d[:, i, None]]) for i in (0, 1)]
        )
        for name, first in (("position", 0), ("direction", 2)):
            target = np.concatenate([out[:, first], out[:, first + 1]])
            self.coefficients[name] = np.linalg.lstsq(design, target, rcond=None)[0]
        self.coefficients["path"] = np.linalg.lstsq(terms, path_mm, rcond=None)[0]

    def __call__(self, rays: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The rays (n, 4) on the output plane, and the optical path to it (n,) in mm."""
        r, d, points = self.invariants.scaled(rays)
        terms = basis(points, self.order)
        parts = []
        for name in ("position", "direction"):
            of_r, of_d = np.split(self.coefficients[name], 2)
            parts.append((terms @ of_r)[:, None] * r + (terms @ of_d)[:, None] * d)
        return np.hstack(parts), terms @ self.coefficients["path"]

    def paraxial_matrix(self) -> np.ndarray:
        """``[[A, B], [C, D]]`` on the axis: ``(r_out, d_out) = matrix (r, d)``, lengths in mm."""
        on_axis = basis(np.array([[-1.0, -1.0, 0.0]]), self.order)[0]  # u = v = w = 0
        rows = []
        for name in ("position", "direction"):
            of_r, of_d = np.split(self.coefficients[name], 2)
            rows.append(
                [on_axis @ of_r / self.invariants.radius_mm, on_axis @ of_d / self.invariants.sine]
            )
        return np.array(rows)


class Clipping:
    """The boundary between rays the lens passes and rays it blocks, at one wavelength.

    Parameters
    ----------
    invariants : Invariants
        The domain.
    order : int
        Total degree of ``F``.
    coefficients : numpy.ndarray, optional
        Those of ``F``.
    floor : numpy.ndarray, optional
        The least ``(2u - 1, 2v - 1, w)`` at which a ray can be blocked.
    """

    def __init__(
        self,
        invariants: Invariants,
        order: int,
        coefficients: np.ndarray | None = None,
        floor: np.ndarray | None = None,
    ) -> None:
        self.invariants, self.order = invariants, order
        self.coefficients = coefficients
        self.floor = np.full(3, -1.0) if floor is None else floor

    def fit(self, rays: np.ndarray, blocked: np.ndarray) -> None:
        """Logistic regression of ``blocked`` (n,) on the polynomial terms, by Newton's method.

        If no ray, or every ray, is blocked, ``F`` is the constant -1 or 1.
        """
        points = self.invariants.scaled(rays)[2]
        terms = basis(points, self.order)
        label = blocked.astype(float)
        if blocked.any():
            self.floor = np.maximum(points[blocked].min(0) - FLOOR_MARGIN, -1.0)
        coefficients = np.zeros(terms.shape[1])
        if label.min() == label.max():
            coefficients[0] = 1.0 if label[0] else -1.0
            self.coefficients = coefficients
            return

        def loss(c: np.ndarray) -> float:
            s = terms @ c
            return float(np.mean(np.logaddexp(0.0, s) - label * s) + CLIPPING_RIDGE * c @ c)

        current = loss(coefficients)
        for _ in range(CLIPPING_ITERATIONS):
            probability = 0.5 * (1.0 + np.tanh(0.5 * (terms @ coefficients)))
            gradient = terms.T @ (probability - label) / len(label)
            gradient += 2 * CLIPPING_RIDGE * coefficients
            weight = probability * (1.0 - probability)
            hessian = (terms * weight[:, None]).T @ terms / len(label)
            hessian += 2 * CLIPPING_RIDGE * np.eye(len(coefficients))
            step = np.linalg.solve(hessian, gradient)
            # Halve the step until the loss falls; stop when no step lowers it
            for halving in range(30):
                trial = coefficients - step * 0.5**halving
                value = loss(trial)
                if value < current:
                    coefficients, current = trial, value
                    break
            else:
                break
        self.coefficients = coefficients

    def blocked(self, rays: np.ndarray) -> np.ndarray:
        """Which of ``rays`` (n, 4) the lens blocks."""
        points = self.invariants.scaled(rays)[2]
        where_seen = (points >= self.floor).all(1)
        return where_seen & (basis(points, self.order) @ self.coefficients > 0)
