"""Tests for the comparisons with Zemax, on cases with known answers."""

import math

import numpy as np
import pytest

from evaluation_tools.from_zemax import zemax_reference
from evaluation_tools.from_zemax.compare_optiland import quadrature_pupil
from evaluation_tools.from_zemax.compare_raycrafter import equivalent_angle_deg


def test_quadrature_is_the_mean_over_a_uniform_disc():
    pupil = quadrature_pupil()
    radius_squared = pupil["px"] ** 2 + pupil["py"] ** 2
    assert pupil["weight"].sum() == pytest.approx(1.0)
    assert pupil["weight"] @ radius_squared == pytest.approx(1 / 2)
    assert pupil["weight"] @ radius_squared**2 == pytest.approx(1 / 3)
    assert pupil["weight"] @ pupil["px"] ** 2 == pytest.approx(1 / 4)


def test_equivalent_angle_is_that_of_the_reflected_ray():
    tilt = math.radians(8.0)
    root = math.sqrt(0.5)
    normal = np.array([root * math.cos(tilt), -math.sin(tilt), root * math.cos(tilt)])
    incoming = np.array([0.0, 0.0, 1.0])
    reflected = incoming - 2 * (incoming @ normal) * normal
    at_rest = np.array([-1.0, 0.0, 0.0])
    angle = math.degrees(math.acos(reflected @ at_rest))
    assert equivalent_angle_deg(8.0) == pytest.approx(angle)


def test_curves_are_named_by_plot_where_several_share_a_file(tmp_path):
    path = tmp_path / "fan_curves.csv"
    path.write_text(
        "plot,description,curve,x_label,x,y\n"
        "0,Tangential fan,0.92,Pupil,-1,2\n"
        "1,Sagittal fan,0.92,Pupil,-1,3\n"
    )
    curves = zemax_reference.curves(path)
    assert set(curves) == {"Tangential: 0.92", "Sagittal: 0.92"}
    assert curves["Sagittal: 0.92"][1].tolist() == [3.0]


def test_area_weighted_rms_of_a_uniform_disc():
    from evaluation_tools.from_zemax.compare_optiland import area_weighted_rms
    from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil

    px, py = (np.array(v) for v in hexapolar_pupil(40))
    rays = {"px": px, "py": py, "X": px, "Y": py}  # the spot is the pupil itself
    assert area_weighted_rms(rays) == pytest.approx(math.sqrt(0.5), rel=2e-3)
