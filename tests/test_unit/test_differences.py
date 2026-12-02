"""Tests for the largest difference from Zemax, and how missing values are treated."""

import math

import pytest

from evaluation_tools.differences import largest, worst_absolute, worst_relative_percent


def test_largest_does_not_lose_a_nan_that_is_not_first():
    # Python's max([0.1, nan]) is 0.1; a verdict must not be made that way.
    assert max([0.1, math.nan]) == 0.1
    assert math.isnan(largest([0.1, math.nan]))
    assert math.isnan(largest([]))
    assert largest([0.1, 0.3, 0.2]) == 0.3


def test_largest_can_leave_out_nans_when_asked():
    assert largest([0.1, math.nan], skip_missing=True) == 0.1
    assert math.isnan(largest([math.nan], skip_missing=True))


def test_worst_absolute_leaves_out_points_where_zemax_has_no_number():
    assert worst_absolute([1.0, 7.0], [1.5, math.nan]) == 0.5


def test_worst_absolute_is_nan_where_the_tool_has_no_number_and_zemax_has():
    assert math.isnan(worst_absolute([1.0, math.nan], [1.0, 2.0]))
    assert worst_absolute([1.0, math.nan], [1.25, 2.0], skip_missing=True) == 0.25


def test_values_must_be_paired_one_to_one():
    with pytest.raises(ValueError, match="paired"):
        worst_absolute([1.0, 2.0], [1.0])


def test_relative_compares_sizes_in_percent():
    assert worst_relative_percent([-1.01], [1.0]) == pytest.approx(1.0)


def test_relative_treats_two_perfect_spots_as_agreeing():
    assert worst_relative_percent([0.0, 1.0], [0.0, 1.0]) == 0.0


def test_relative_is_infinite_where_only_zemax_is_zero():
    assert math.isinf(worst_relative_percent([0.5], [0.0]))


def test_relative_is_nan_where_the_tool_gives_nothing():
    assert math.isnan(worst_relative_percent([1.1, math.nan], [1.0, 5.0]))
    assert worst_relative_percent([1.1, math.nan], [1.0, 5.0], skip_missing=True) == (
        pytest.approx(10.0)
    )
