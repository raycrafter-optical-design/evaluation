"""The MTF as the overlap of a pupil with itself, integrated between the pupil's true edges
(evaluation #265 and #312, the method of its independent review; written here from scratch).

The transfer function at the frequency f is the autocorrelation of the pupil laid out in the
direction cosines (l, m) of the light at the image, shifted by ``wavelength x f``:
``OTF(s) = integral of A(l, m) A*(l, m + s)``, and the MTF is its size over that at s = 0, which is
the light itself. No grid of cells, no Fourier transform and no window: the lines across the shift
are Gauss-Legendre points, a new set between every two places where the number of openings along a
line changes (the top of a round obstruction, the end of a vane), and along each line the integral
runs between the edges found there by bisection.

The wavefront and the amplitude are polynomials in (l, m), so on each line they are polynomials in
one variable, and a whole curve takes about a second.

Nothing here knows of Zemax, RayCrafter or Optiland. ``tests/test_unit/test_pupil_overlap.py``
holds it against closed forms: a circle, an annulus, a defocused square, and a defocused circle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from numpy.polynomial import legendre

SCAN = 901  # points along a line, and lines, to find the edges between: 1/420 of the radius
BISECTIONS = 34  # an edge to 1e-13 of the pupil
CHUNK = 60_000  # points asked of ``gap`` at once, to bound the memory


@dataclass
class Polynomials:
    """Several polynomials of two variables, each of total degree ``degree``, least squares."""

    degree: int
    scale: float  # the variables are divided by it
    coefficients: np.ndarray  # (degree + 1, degree + 1, number of polynomials)
    residual: np.ndarray  # the largest left over, of each polynomial

    @classmethod
    def fit(cls, x: np.ndarray, y: np.ndarray, values: np.ndarray, degree: int) -> Polynomials:
        """Through ``values`` (points, polynomials) at the points."""
        powers = [(a, b) for a in range(degree + 1) for b in range(degree + 1 - a)]
        scale = float(max(np.abs(x).max(), np.abs(y).max()))
        matrix = np.column_stack([(x / scale) ** a * (y / scale) ** b for a, b in powers])
        solved = np.linalg.lstsq(matrix, values, rcond=None)[0]
        coefficients = np.zeros((degree + 1, degree + 1, values.shape[1]))
        for (a, b), each in zip(powers, solved, strict=True):
            coefficients[a, b] = each
        residual = np.abs(matrix @ solved - values).max(axis=0)
        return cls(degree, scale, coefficients, residual)

    def __call__(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """The values (points, polynomials)."""
        in_x = np.vander(x / self.scale, self.degree + 1, increasing=True)
        in_y = np.vander(y / self.scale, self.degree + 1, increasing=True)
        return np.column_stack(
            [
                np.einsum("ij,ij->i", in_x @ self.coefficients[:, :, each], in_y)
                for each in range(self.coefficients.shape[2])
            ]
        )

    def slopes(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The derivatives by x and by y (points, polynomials)."""
        order = np.arange(1, self.degree + 1)
        by_x, by_y = np.zeros_like(self.coefficients), np.zeros_like(self.coefficients)
        by_x[:-1] = self.coefficients[1:] * order[:, None, None] / self.scale
        by_y[:, :-1] = self.coefficients[:, 1:] * order[None, :, None] / self.scale
        return tuple(
            Polynomials(self.degree, self.scale, each, self.residual)(x, y) for each in (by_x, by_y)
        )

    def along_lines(self, across: np.ndarray, along_y: bool) -> np.ndarray:
        """The coefficients (lines, power, polynomials) of the polynomials in ``y / scale``
        (``along_y``) at each x of ``across``, or in ``x / scale`` at each y."""
        powers = np.vander(across / self.scale, self.degree + 1, increasing=True)
        table = self.coefficients if along_y else self.coefficients.transpose(1, 0, 2)
        return np.einsum("la,abk->lbk", powers, table)


def _value(coefficients: np.ndarray, place: np.ndarray) -> np.ndarray:
    """Polynomials (one row of coefficients for each row of ``place``) at the places."""
    total = np.zeros_like(place)
    for power in range(coefficients.shape[1] - 1, -1, -1):
        total = total * place + coefficients[:, power, None]
    return total


@dataclass(frozen=True)
class Fineness:
    """How finely the overlap is integrated: lines across the pupil, points along each part."""

    lines: int = 400
    points: int = 72
    scan: int = SCAN


@dataclass
class Openings:
    """Where light passes, line by line: the lines' places and weights, and the two edges of each
    opening with the number of its line."""

    across: np.ndarray
    weight: np.ndarray
    line: np.ndarray
    start: np.ndarray
    end: np.ndarray


@dataclass
class Pupil:
    """A pupil in the direction cosines (l, m) of the light at the image.

    Attributes
    ----------
    gap : callable
        ``gap(l, m)``, positive where light passes; only its sign is used.
    light : Polynomials
        In (l, m): the wavefront (waves), then one or more amplitudes, each its own weighting.
    reach : tuple of float
        A box (lowest l, highest l, lowest m, highest m) with a dark margin all round the light.
    """

    gap: Callable[[np.ndarray, np.ndarray], np.ndarray]
    light: Polynomials
    reach: tuple[float, float, float, float]
    _found: dict[tuple[bool, Fineness], Openings] = field(default_factory=dict, repr=False)

    def _is_lit(self, across: np.ndarray, along: np.ndarray, along_m: bool) -> np.ndarray:
        parts = []
        for start in range(0, across.size, CHUNK):
            part = slice(start, start + CHUNK)
            pair = (across[part], along[part]) if along_m else (along[part], across[part])
            parts.append(self.gap(*pair) > 0)
        return np.concatenate(parts)

    def openings(self, along_m: bool, fineness: Fineness) -> Openings:
        """The openings of the lines along m (``along_m``) or along l, looked for once."""
        if (along_m, fineness) not in self._found:
            self._found[along_m, fineness] = self._find_openings(along_m, fineness)
        return self._found[along_m, fineness]

    def _find_openings(self, along_m: bool, fineness: Fineness) -> Openings:
        first, last = self.reach[:2] if along_m else self.reach[2:]
        low, high = self.reach[2:] if along_m else self.reach[:2]
        along = np.linspace(low, high, fineness.scan)

        def lit_on(lines: np.ndarray) -> np.ndarray:
            points = np.repeat(lines, along.size), np.tile(along, lines.size)
            return self._is_lit(*points, along_m).reshape(lines.size, along.size)

        def count(lines: np.ndarray) -> np.ndarray:
            lit = lit_on(lines)
            return np.sum(lit[:, 1:] & ~lit[:, :-1], axis=1)

        # Where the number of openings along a line changes: the lines are laid between those
        places = np.linspace(first, last, fineness.scan)
        number = count(places)
        change = np.flatnonzero(number[1:] != number[:-1])
        if not change.size:
            raise ValueError("no light in the pupil")
        before, after, was = places[change], places[change + 1], number[change]
        for _ in range(BISECTIONS):
            middle = (before + after) / 2
            same = count(middle) == was
            before, after = np.where(same, middle, before), np.where(same, after, middle)
        cuts = (before + after) / 2

        across, weight = [], []
        for start, end in zip(cuts[:-1], cuts[1:], strict=True):
            share = (end - start) / (cuts[-1] - cuts[0])
            nodes, weights = legendre.leggauss(max(24, round(fineness.lines * share)))
            angle = (nodes + 1) * np.pi / 2  # crowded towards both ends, where edges turn round
            across.append((start + end) / 2 - (end - start) / 2 * np.cos(angle))
            weight.append(weights * np.pi / 2 * (end - start) / 2 * np.sin(angle))
        lines, weights = np.concatenate(across), np.concatenate(weight)

        lit = lit_on(lines)
        if lit[:, 0].any() or lit[:, -1].any():
            raise ValueError("the light reaches the edge of the box it is looked for in")
        line, place = np.nonzero(lit[:, 1:] != lit[:, :-1])
        before, after, was = along[place], along[place + 1], lit[line, place]
        for _ in range(BISECTIONS):
            middle = (before + after) / 2
            same = self._is_lit(lines[line], middle, along_m) == was
            before, after = np.where(same, middle, before), np.where(same, after, middle)
        edge = (before + after) / 2
        return Openings(lines, weights, line[~was], edge[~was], edge[was])

    def mtf(self, along_m: bool, shifts: np.ndarray, fineness: Fineness) -> np.ndarray:
        """The MTF (shifts, amplitudes) for shifts of the direction cosine m (``along_m``: the
        tangential MTF) or l (the sagittal), each ``wavelength x frequency``."""
        found = self.openings(along_m, fineness)
        lines = self.light.along_lines(found.across, along_m)
        amplitudes = lines.shape[2] - 1
        nodes, weights = legendre.leggauss(fineness.points)
        # Every two openings of a line (or one twice) that a shift can lay over each other
        one, other = np.nonzero(found.line[:, None] == found.line[None, :])

        def overlap(shift: float) -> np.ndarray:
            low = np.maximum(found.start[one], found.start[other] - shift)
            high = np.minimum(found.end[one], found.end[other] - shift)
            some = high > low
            half, middle = (high - low)[some] / 2, (high + low)[some] / 2
            line = found.line[one[some]]
            place = middle[:, None] + half[:, None] * nodes
            here, there = place / self.light.scale, (place + shift) / self.light.scale
            terms = lines[line]
            waves = _value(terms[:, :, 0], here) - _value(terms[:, :, 0], there)
            turn = np.exp(2j * np.pi * waves)
            total = [
                np.sum(
                    (_value(terms[:, :, each], here) * _value(terms[:, :, each], there) * turn)
                    @ weights
                    * half
                    * found.weight[line]
                )
                for each in range(1, amplitudes + 1)
            ]
            return np.array(total)

        light = overlap(0.0).real
        return np.array([np.abs(overlap(float(shift))) / light for shift in shifts])
