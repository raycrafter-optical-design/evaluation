"""The evidence behind a not-comparable Strehl ratio (evaluation #84) and the OPD probe's helpers
(raycrafter #217)."""

from __future__ import annotations

import numpy as np
import pytest
from raycrafter.core import ideal_lens_path, pupil_wave, wavefront

from evaluation_tools.from_raycrafter import opd_probe, strehl_evidence


def test_the_reversed_sphere_flips_only_the_sign_of_the_pupil_distance_and_is_undone(monkeypatch):
    monkeypatch.setattr(wavefront, "_exit_pupil_to_image_mm", lambda state: 30.0)
    with strehl_evidence.reversed_reference_sphere():
        assert wavefront._exit_pupil_to_image_mm(None) == -30.0
    assert wavefront._exit_pupil_to_image_mm(None) == 30.0


def test_equal_amplitude_rays_set_only_the_psf_weight_to_one_and_are_undone():
    # raycrafter #236 weights each ray by sqrt(J); Zemax's Huygens PSF by 1.
    jacobian, cosine_n = np.array([0.5, 2.0]), np.array([0.9, 0.8])
    before = pupil_wave.psf_weight_factor(jacobian, cosine_n)
    assert before == pytest.approx(np.sqrt(jacobian))
    with strehl_evidence.equal_amplitude_rays():
        assert (pupil_wave.psf_weight_factor(jacobian, cosine_n) == 1.0).all()
        mtf_factor = pupil_wave.cosine_amplitude_factor(jacobian, cosine_n)
        assert mtf_factor == pytest.approx(1 / np.sqrt(jacobian))  # the MTF is untouched
    assert pupil_wave.psf_weight_factor(jacobian, cosine_n) == pytest.approx(before)


def test_a_bigger_zemax_grid_is_compared_over_the_middle_about_the_chief_ray_pixel():
    theirs = np.zeros((256, 256))
    theirs[128, 128] = 0.5  # the chief ray's pixel, index N // 2
    theirs[10, 10] = 9.0  # far outside RayCrafter's 128 x 128
    ours = np.zeros((128, 128))
    ours[64, 64] = 0.5
    assert strehl_evidence.grid_difference(ours, theirs) == 0.0
    assert not strehl_evidence.zemax_peak_inside(theirs, (128, 128))
    theirs[10, 10] = 0.2
    assert strehl_evidence.zemax_peak_inside(theirs, (128, 128))


def write_field(root, design, field_name, wavefront_grid, huygens, exit_pupil):
    system = (
        root / "designs" / "from_raycrafter" / design / "Zemax_reference_output" / "as_exported"
    )
    folder = system / field_name
    folder.mkdir(parents=True, exist_ok=True)
    (root / "designs" / "from_raycrafter" / design / "design.json").write_text("{}")
    lines = ["# dx: 1"] + [",".join(f"{v:.9g}" for v in row) for row in wavefront_grid]
    (folder / "wavefront_map_grid.csv").write_text("\n".join(lines) + "\n")
    (folder / "huygens_psf.txt").write_text(f"Strehl ratio: {huygens}\n")
    (system / "fields.csv").write_text(
        f"field,field_y_deg,exit_pupil_position_mm\n1,2.0,{exit_pupil}\n"
    )
    return folder / "wavefront_map_grid.csv"


def test_designs_with_the_same_wavefront_map_and_another_strehl_ratio_are_listed(tmp_path):
    wave = np.array([[0.0, 0.1], [0.2, np.nan]])
    mine = write_field(tmp_path, "fold_one_up", "field_+2_deg", wave, 0.077, 39.06)
    write_field(tmp_path, "fold_periscope", "field_+2_deg", wave + 1e-9, 0.089, -39.06)
    write_field(tmp_path, "other", "field_+2_deg", wave + 0.01, 0.5, -1.0)  # another wavefront
    strehl_evidence._maps_with_huygens.cache_clear()
    found = strehl_evidence.same_wavefront_map(mine, mine.parent / "huygens_psf.txt")
    assert found == [
        {"design": "fold_periscope", "zemax_huygens": 0.089, "exit_pupil_position_mm": -39.06}
    ]


def test_the_highest_polynomial_degree_of_the_ideal_lens_path_is_set_and_restored():
    degree = ideal_lens_path.POLYNOMIAL_DEGREE
    with opd_probe.highest_polynomial_degree(degree + 6):
        assert ideal_lens_path.POLYNOMIAL_DEGREE == degree + 6
    assert ideal_lens_path.POLYNOMIAL_DEGREE == degree


def test_the_difference_is_over_the_rays_that_get_through_in_both_programs():
    theirs = {
        "px": np.array([0.0, 0.5, -0.5, 0.25]),
        "py": np.array([0.0, 0.0, 0.0, 0.0]),
        "opd": np.array([0.0, -1.0, -2.0, -9.0]),
        "vignetteCode": np.array([0, 0, 0, 1]),  # the last is stopped in Zemax
    }
    ours = {(0.0, 0.0): 0.0, (0.5, 0.0): 1.0, (-0.5, 0.0): 2.3}  # RayCrafter's phase = -opd
    everything = np.ones(4, dtype=bool)
    assert opd_probe._difference(ours, theirs, everything) == pytest.approx(
        np.sqrt((0.0 + 0.0 + 0.3**2) / 3)
    )
    tangential = np.abs(theirs["px"]) < 1e-12
    assert opd_probe._difference(ours, theirs, tangential) == 0.0


def test_zemax_own_strehl_ratios_are_kept_for_whichever_files_the_field_has(tmp_path):
    """They are the evidence for a cut beam at a negative exit pupil position too (raycrafter
    #198, fold_periscope_clipping_mirror), where the Huygens PSF is compared and not explained."""
    wave = np.zeros((8, 8))
    wave[2:6, 2:6] = np.nan  # a map with a hole in it still has light
    wave[0, :] = 0.0
    map_path = write_field(tmp_path, "periscope", "field_+2_deg", wave, 0.24, -39.06)
    folder = map_path.parent
    assert strehl_evidence._zemax_own_strehl_ratios(folder).keys() == {"zemax_wavefront_map_strehl"}
    np.savetxt(folder / "fft_psf_grid.csv", np.array([[0.1, 0.2], [0.21, 0.05]]), delimiter=",")
    ratios = strehl_evidence._zemax_own_strehl_ratios(folder)
    assert ratios["zemax_fft_psf_peak"] == pytest.approx(0.21)
    assert 0.0 < ratios["zemax_wavefront_map_strehl"] <= 1.0
    empty = tmp_path / "no_files"
    empty.mkdir()
    assert strehl_evidence._zemax_own_strehl_ratios(empty) == {}
