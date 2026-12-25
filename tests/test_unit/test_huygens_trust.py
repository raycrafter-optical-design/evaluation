"""When a Zemax Huygens MTF is trusted as a reference (evaluation #86)."""

from __future__ import annotations

import numpy as np

from evaluation_tools.from_zemax import huygens_trust as trust
from evaluation_tools.pages.diffraction_rows import mtf_row_by_field
from evaluation_tools.pages.rows import DETAIL_MARK


def rays_of_radius_um(radius_um: float) -> dict[str, np.ndarray]:
    return {
        "X": np.array([-radius_um, 0.0, radius_um]) / 1000,
        "Y": np.zeros(3),
        "vignetteCode": np.zeros(3),
    }


def sampling(image: str, mtf_max: float = 1000.0) -> dict:
    return {
        "mtf_max_per_mm": mtf_max,
        "huygens_pupil": "S_128x128",
        "huygens_image": image,
        "huygens_image_delta_um": 0.05,
    }


def test_the_old_aspheres_grid_is_too_coarse_and_too_small_at_1_deg():
    # asphere_ACL2520U: pixel 0.311 um, 128 pixels (39.8 um, 25 cycles/mm), spot 55 um across
    reason = trust.huygens_mtf_untrusted_reason(
        sampling("S_128x128", 1610.0), 1, rays_of_radius_um(27.7)
    )
    assert "25.2 cycles/mm" in reason and "39.8 um" in reason


def test_a_fine_large_grid_is_trusted():
    # 512 pixels of 0.311 um: 159 um, 6.3 cycles/mm, round a 55 um spot
    sizes = sampling("S_512x512", 1610.0)
    assert trust.huygens_mtf_untrusted_reason(sizes, 1, rays_of_radius_um(27.7)) is None


def test_a_small_spot_in_a_big_window_still_needs_a_fine_step():
    reason = trust.huygens_mtf_untrusted_reason(
        sampling("S_128x128", 1400.0), 1, rays_of_radius_um(0.4)
    )
    assert "frequency step" in reason and "window" not in reason


def test_an_untrusted_huygens_mtf_leaves_the_row_as_it_was_without_one():
    entry = {
        "field": "1 deg",
        "difference": 0.060,
        "residual": 0.024,
        "huygens_untrusted_difference": 0.178,
        "huygens_untrusted": "its frequency step is 25.2 cycles/mm (over 10)",
        "fft_vs_huygens": 0.210,
    }
    result = mtf_row_by_field("MTF", [entry])
    assert result["result"] == "partial" and float(result["difference"]) == 0.060
    assert "not scored" in result["note"] and "0.178" in result["note"]


# The unexplained Huygens MTF on a curved, tilted image (evaluation #264).
SLOPED = np.array([0.0, -0.2, 1.0]) / np.linalg.norm([0.0, -0.2, 1.0])  # a curved image's normal
CHIEF_OFF_AXIS = np.array([0.0, 0.17, 0.985])


def test_a_curved_image_met_off_its_normal_does_not_use_the_huygens_mtf():
    reason = trust.huygens_mtf_unexplained_reason(True, SLOPED, CHIEF_OFF_AXIS)
    assert reason is not None and "curved image" in reason and "deg off" in reason


def test_the_angle_is_that_of_the_chief_ray_with_the_normal():
    straight = trust.chief_ray_tilt_deg(None, np.array([0.0, 0.0, 1.0]))
    assert straight == 0.0
    assert abs(trust.chief_ray_tilt_deg(SLOPED, CHIEF_OFF_AXIS) - 21.1) < 0.5  # 9.8 + 11.3 deg


def test_the_huygens_mtf_is_kept_on_axis_and_on_a_flat_image():
    on_axis = np.array([0.0, 0.0, 1.0])
    assert trust.huygens_mtf_unexplained_reason(True, None, on_axis) is None  # curved, no tilt
    assert trust.huygens_mtf_unexplained_reason(True, on_axis, on_axis) is None
    assert trust.huygens_mtf_unexplained_reason(False, None, CHIEF_OFF_AXIS) is None  # flat


def test_such_a_field_is_scored_against_the_fft_mtf_and_not_called_unsure():
    entry = {
        "field": "5 deg",
        "difference": 0.0146,  # from Zemax's FFT MTF
        "huygens_unexplained_difference": 0.363,
        "huygens_unexplained": "the chief ray is 7.6 deg off the curved image's normal",
        "fft_vs_huygens": 0.363,  # Zemax's own two methods apart: unsure, were it a reference
    }
    result = mtf_row_by_field("MTF", [entry])
    assert result["result"] == "partial" and float(result["difference"]) == 0.0146
    visible = result["note"].split(DETAIL_MARK)[0]
    assert "#264" in visible and "0.363" in visible and "curved image" in visible
    # the same field with a Huygens MTF that is scored stays unsure, as before
    scored = {k: v for k, v in entry.items() if "unexplained" not in k}
    scored["huygens_difference"] = 0.363
    scored["residual"] = 0.0
    assert mtf_row_by_field("MTF", [scored])["result"] == "unsure"
