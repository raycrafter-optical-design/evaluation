"""When a Zemax Huygens MTF is trusted as a reference (evaluation #86)."""

from __future__ import annotations

import numpy as np

from evaluation_tools.from_zemax import huygens_trust as trust
from evaluation_tools.pages.diffraction_rows import mtf_row_by_field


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
