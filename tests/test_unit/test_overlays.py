"""Zemax's points on RayCrafter's plots."""

import matplotlib.pyplot as plt
import numpy as np
import pytest

from evaluation_tools.from_raycrafter.overlays import per_mm, widen_to_include


@pytest.mark.parametrize(
    ("label", "factor"), [("RMS spot radius (um)", 1000.0), ("y (µm)", 1000.0), ("z (mm)", 1.0)]
)
def test_unit_is_read_from_the_axis_label(label: str, factor: float) -> None:
    assert per_mm(label) == factor


def test_a_label_without_a_unit_is_refused() -> None:
    with pytest.raises(ValueError):
        per_mm("RMS spot radius")


def test_limits_widen_for_an_overlay_and_stay_inverted() -> None:
    figure, axes = plt.subplots()
    axes.set_xlim(0, 1)
    axes.set_ylim(2, 0)

    widen_to_include(axes, np.array([0.5, np.nan]), np.array([-1.0, 3.0]))

    assert axes.get_xlim() == (0, 1)
    top, bottom = axes.get_ylim()
    assert top > 3.0 and bottom < -1.0
    plt.close(figure)
