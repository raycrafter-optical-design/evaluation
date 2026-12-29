"""The checks of a scanned instrument and of the pair of scan lenses against Zemax's own rays."""

import json

import numpy as np
import pytest

from evaluation_tools.from_raycrafter import scan_lens_pair_check as pair
from evaluation_tools.from_raycrafter import scan_positions_check as positions
from evaluation_tools.from_raycrafter.spot_convergence import pupil_quadrature
from evaluation_tools.pages import predictions_section


def afocal_rays(dioptres: float, slope: float, exit_pupil_mm: float) -> dict[str, np.ndarray]:
    """Zemax's rays of a 4 mm beam at a slope along y whose chief ray crosses the image plane at 0.05 mm,
    listed on the exit pupil. It comes from a point of a plane 1 / dioptres in front (0: from far away)."""
    steps = np.linspace(-1.0, 1.0, 21)
    px, py = (each.ravel() for each in np.meshgrid(steps, steps))
    inside = np.hypot(px, py) <= 1.0
    px, py = px[inside], py[inside]
    x_mm, y_mm = 2.0 * px, 2.0 * py
    along = 1.0 / np.hypot(1.0, slope)
    curved_mm = np.zeros_like(px)
    if dioptres:
        plane_mm = 1000.0 / dioptres
        path_mm = np.sqrt(plane_mm**2 + x_mm**2 + (y_mm + slope * plane_mm) ** 2)
        curved_mm = path_mm - plane_mm / along - slope * along * y_mm  # but for its tilt
    return {
        "px": px,
        "py": py,
        "X": x_mm,
        "Y": y_mm + 0.05 + slope * exit_pupil_mm,
        "Z": np.full_like(px, exit_pupil_mm),
        "L": np.zeros_like(px),
        "M": np.full_like(px, slope * along),
        "N": np.full_like(px, along),
        "opd": curved_mm / (pair.WAVELENGTH_NM * 1e-6),
    }


@pytest.mark.parametrize("exit_pupil_mm", [0.0, 0.663])
def test_where_zemax_lists_its_rays_does_not_move_the_beam_on_the_mirror(exit_pupil_mm):
    light = pair.leaving_light(afocal_rays(0.1, -0.23, exit_pupil_mm))
    assert light.chief_y_mm == pytest.approx(0.05, abs=1e-12)


def test_a_curved_wavefront_is_flat_in_its_own_focus():
    light = pair.leaving_light(afocal_rays(0.1, -0.23, 0.663))
    assert pair.strehl(light.waves) < 0.9
    alone = pair.best_focus([light])
    assert alone == pytest.approx(-0.1, abs=1e-4)
    assert pair.strehl(pair.refocused(light, alone)) == pytest.approx(1.0, abs=1e-6)


def test_light_from_one_flat_plane_has_one_focus_at_every_angle():
    """An ideal lens images a plane onto a plane, so no angle may be left with a blur."""
    lights = [pair.leaving_light(afocal_rays(0.4, slope, 0.663)) for slope in (0.0, -0.11, -0.4)]
    for light in lights:
        assert pair.strehl(light.waves) < 0.6
        assert pair.strehl(pair.refocused(light, -0.4)) == pytest.approx(1.0, abs=1e-6)


def test_one_focus_for_two_curvatures_is_halfway():
    lights = [pair.leaving_light(afocal_rays(each, 0.0, 0.0)) for each in (0.0, 0.1)]
    assert pair.best_focus(lights) == pytest.approx(-0.05, abs=1e-3)


def test_the_rms_wavefront_leaves_out_tilt_and_stopped_rays():
    x, y, weight = pupil_quadrature()
    radius = np.hypot(x, y)
    waves = 0.1 * np.sqrt(3.0) * (2.0 * radius**2 - 1.0) + 0.7 * x - 0.2
    assert positions.rms_without_tilt(waves, x, y, weight) == pytest.approx(0.1, abs=1e-9)
    waves[radius > 0.9] = np.nan
    assert positions.rms_without_tilt(waves, x, y, weight * (radius <= 0.9)) < 0.1


def test_the_round_zernike_terms_are_those_of_zemax():
    radius = np.linspace(0.0, 1.0, 50)
    square = radius**2
    waves = 0.3 * np.sqrt(3) * (2 * square - 1) - 0.2 * np.sqrt(5) * (
        6 * square**2 - 6 * square + 1
    )
    fitted, left = positions.round_terms_fit(waves, radius)
    np.testing.assert_allclose(fitted, [0.0, 0.3, -0.2, 0.0, 0.0], atol=1e-12)
    assert np.abs(left).max() < 1e-12


def position(number: int, zemax_waves: float | None, share_through: float) -> dict:
    """A scan position whose Strehl ratio differs by 0.02, and by 0.001 on Zemax's pixels."""
    return {
        "configuration": number,
        "strehl": {"zemax": 0.90, "raycrafter": 0.92, "raycrafter_on_zemaxs_pixels": 0.901},
        "rms_wavefront_waves": {
            "zemax": zemax_waves,
            "raycrafter": 0.04,
            "traced": {"and_counting_stopped_rays": 0.0501, "share_through": share_through},
        },
    }


def test_the_page_says_what_differs_away_from_rest_and_what_is_not_known(tmp_path):
    path = tmp_path / predictions_section.POSITIONS
    path.parent.mkdir(parents=True)
    record = {"at_rest": 1, "positions": [position(1, 9.0, 1.0), position(2, 0.05, 1.0)]}
    path.write_text(json.dumps(record))
    text = predictions_section.scan_positions_note(tmp_path)
    assert "by up to 0.0200" in text and "by up to 0.0010" in text and "not known" in text
    assert "by up to 0.0100 waves" in text and "within 0.0001 waves" in text  # not at rest: 9 waves
    assert "issues/72" not in text and "Zemax gives none" not in text

    record["positions"][1]["strehl"]["raycrafter_on_zemaxs_pixels"] = 0.925
    path.write_text(json.dumps(record))
    text = predictions_section.scan_positions_note(tmp_path)
    assert "by up to 0.0200, or 0.0250 read on Zemax's pixels" in text and "highest" not in text

    record["positions"] += [position(3, None, 0.7), position(4, 0.05, 0.8)]
    path.write_text(json.dumps(record))
    text = predictions_section.scan_positions_note(tmp_path)
    assert "issues/72" in text and "Zemax gives none at 1 position" in text


def test_only_a_limit_that_was_set_before_the_run_is_called_one():
    """``zemax_analyses.md`` sets none for the Strehl ratios that Zemax was not asked for."""
    numbers = dict.fromkeys(
        (
            "strehl_in_one_focus",
            "strehl_refocused_by_itself",
            "strehl_as_it_leaves",
            "rms_wavefront_waves",
            "chief_ray_y_mm",
        ),
        0.5,
    )
    found = {"by_angle_deg": {f"{angle:g}": numbers for angle in pair.PREDICTED}}
    for entry in pair.compared(found):
        asked = entry["what"].startswith(("Strehl ratio, as the light leaves", "RMS wavefront"))
        assert (entry["limit"] is not None) == asked
        assert ("limit_note" in entry) != asked
