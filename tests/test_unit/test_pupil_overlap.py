"""The overlap integral of ``pupil_overlap`` against pupils whose MTF is known in closed form."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.integrate import quad

from evaluation_tools.from_zemax.pupil_overlap import Fineness, Polynomials, Pupil

RADIUS = 0.1  # of the pupil, in direction cosines
SHARES = np.linspace(0.0, 0.99, 34)  # of the cutoff
CONVERGED = 5e-5  # a hundredth of the match limit of an MTF, 0.005


def pupil(gap, waves=lambda x, y: 0.0 * x) -> Pupil:
    """An evenly bright pupil of radius ``RADIUS``: ``gap`` and ``waves`` of (x, y) over it."""
    grid = np.linspace(-1, 1, 31)
    x, y = (each.ravel() for each in np.meshgrid(grid, grid))
    values = np.column_stack([waves(x, y), np.ones_like(x)])
    light = Polynomials.fit(x * RADIUS, y * RADIUS, values, 6)
    box = (-1.06 * RADIUS, 1.06 * RADIUS) * 2
    return Pupil(lambda x, y: gap(x / RADIUS, y / RADIUS), light, box)


def disc(x, y):
    return 1 - np.hypot(x, y)


def overlap_of_discs(first: float, second: float, apart: np.ndarray) -> np.ndarray:
    """The area two discs share, their centres ``apart``."""
    area = np.where(apart <= abs(first - second), np.pi * min(first, second) ** 2, 0.0)
    partly = (apart > abs(first - second)) & (apart < first + second)
    d = apart[partly]
    a = np.arccos((d**2 + first**2 - second**2) / (2 * d * first))
    b = np.arccos((d**2 + second**2 - first**2) / (2 * d * second))
    area[partly] = first**2 * (a - np.sin(2 * a) / 2) + second**2 * (b - np.sin(2 * b) / 2)
    return area


@pytest.mark.parametrize("along_m", [True, False])
@pytest.mark.parametrize("inner", [0.0, 0.33, 0.7])
def test_a_perfect_circle_and_an_annulus(along_m: bool, inner: float) -> None:
    """The overlap of two discs, less what their holes take away."""

    def gap(x, y):
        return np.minimum(disc(x, y), np.hypot(x, y) - inner) if inner else disc(x, y)

    found = pupil(gap).mtf(along_m, 2 * RADIUS * SHARES, Fineness())[:, 0]
    apart = 2 * SHARES
    known = overlap_of_discs(1.0, 1.0, apart)
    if inner:
        known += overlap_of_discs(inner, inner, apart) - 2 * overlap_of_discs(1.0, inner, apart)
    assert np.max(np.abs(found - known / (np.pi * (1 - inner**2)))) < CONVERGED


@pytest.mark.parametrize("waves", [0.25, 3.0, 12.0])
def test_a_defocused_square(waves: float) -> None:
    """A square of half-width 0.7: a triangle times a sinc."""
    square = pupil(
        lambda x, y: 0.7 - np.maximum(np.abs(x), np.abs(y)), lambda x, y: waves * (x**2 + y**2)
    )
    shift = 2 * SHARES
    found = square.mtf(True, RADIUS * shift, Fineness())[:, 0]
    left = np.maximum(1.4 - shift, 0)
    known = left / 1.4 * np.abs(np.sinc(2 * waves * shift * left))
    assert np.max(np.abs(found - known)) < 1e-9


@pytest.mark.parametrize("waves", [0.25, 2.0, 8.0])
def test_a_defocused_circle(waves: float) -> None:
    """Hopkins's integral: the phase over the overlap depends on the place along the shift only."""
    found = pupil(disc, lambda x, y: waves * (x**2 + y**2)).mtf(
        False, 2 * RADIUS * SHARES[1::4], Fineness()
    )[:, 0]
    for share, value in zip(SHARES[1::4], found, strict=True):

        def slice_of(place: float, share: float = share) -> float:
            height = 2 * np.sqrt(max(1 - (place + share) ** 2, 0.0))
            return 2 * height * np.cos(2 * np.pi * waves * 4 * share * place)

        known = abs(quad(slice_of, 0, 1 - share, limit=400)[0]) / np.pi
        assert value == pytest.approx(known, abs=CONVERGED)


def test_vanes_along_and_across_the_lines() -> None:
    """Vanes 1/200 of the diameter wide, at 0 and at 45 degrees, are not missed: the MTF of an
    open pupil just past zero falls by the light they take twice over, from that they take once."""
    width = 0.01
    shift = np.array([2.5 * width * RADIUS])
    straight = pupil(lambda x, y: np.minimum(disc(x, y), np.minimum(abs(x), abs(y)) - width / 2))
    found = straight.mtf(True, shift, Fineness())[0, 0]
    # the vane along x blocks light once in each copy; the one along y covers itself
    open_area = np.pi - 4 * width + width**2
    moved = 2.5 * width
    both = overlap_of_discs(1.0, 1.0, np.array([moved]))[0]
    lost = 2 * width * (2 - width) + width * (2 - moved) - 2 * width**2
    assert found == pytest.approx((both - lost) / open_area, abs=2e-4)
