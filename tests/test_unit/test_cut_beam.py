"""The comparison of stopped-down designs, on made-up rays."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation_tools.from_raycrafter.cut_beam import CutBeamComparison, ray_statistics
from evaluation_tools.from_zemax.zemax_settings import hexapolar_pupil
from evaluation_tools.pages.cut_beam_rows import cut_beam_rows
from evaluation_tools.pages.raycrafter_page import plots_html


def rays_through_a_small_opening() -> dict[str, np.ndarray]:
    """100 rings over the pupil, of which 10 get through: a disc of radius 0.5 mm, brought to a
    focus 50 mm on, seen 10 mm behind that focus."""
    px, py = (np.array(each) for each in hexapolar_pupil(100))
    through = np.hypot(px, py) <= 0.1 + 1e-12
    height_x, height_y = 5.0 * px, 5.0 * py
    slope_x, slope_y = -height_x / 50.0, -height_y / 50.0
    normal = 1.0 / np.sqrt(1.0 + slope_x**2 + slope_y**2)
    return {
        "px": px,
        "py": py,
        "X": height_x + 60.0 * slope_x,
        "Y": height_y + 60.0 * slope_y,
        "Z": np.zeros_like(px),
        "L": slope_x * normal,
        "M": slope_y * normal,
        "N": normal,
        "opd": np.zeros_like(px),
        "vignetteCode": np.where(through, 0.0, 1.0),
    }


IN_AIR = {"surfaces": [{"index": 1.0}, {"index": 1.0, "radius_mm": None}]}


def test_statistics_of_the_rays_that_get_through():
    result = ray_statistics(rays_through_a_small_opening(), IN_AIR)

    assert result["rays_through"] == 331
    assert result["radius_mm"] == pytest.approx(0.1)
    assert result["rms_spot_mm"] == pytest.approx(0.1 / np.sqrt(2), rel=0.005)
    assert result["divergence_urad"] == pytest.approx(0.01 / np.sqrt(2) * 1e6, rel=0.005)
    assert result["best_focus_offset_mm"] == pytest.approx(-10.0)


def test_too_few_rays_are_refused():
    rays = rays_through_a_small_opening()
    rays["vignetteCode"][1:] = 1.0

    with pytest.raises(ValueError, match="only 1"):
        ray_statistics(rays, IN_AIR)


def comparison_with_stub_bench(entrance_pupil_mm: float, **system) -> CutBeamComparison:
    """A comparison without its files: Zemax's rays of one field, and a bench that reports."""
    comparison = object.__new__(CutBeamComparison)
    comparison.system = system
    comparison.numbers = [
        {
            "field": 0.0,
            "entrance_pupil_diameter_mm": entrance_pupil_mm,
            "image_space_f_number": 2.0,
            "working_f_number": 2.1,
        }
    ]
    comparison.rays = {0.0: rays_through_a_small_opening()}
    comparison.folder = Path("/nonexistent/Zemax_reference_output")
    comparison.bench = SimpleNamespace(
        summary=lambda: SimpleNamespace(transmitted_beam_diameter_mm=1.0, f_number=3.0)
    )
    return comparison


def test_entrance_uses_zemaxs_pupil_not_the_aperture_setting():
    # An object-space NA design: aperture_value is not a diameter in mm.
    comparison = comparison_with_stub_bench(20.0, aperture_type="ObjectSpaceNA", aperture_value=0.1)

    entrance = comparison.entrance()

    assert entrance["beam_diameter_mm"] == 20.0
    assert entrance["zemax_diameter_between_mm"][0] == pytest.approx(20.0 * 0.1)


def cut_for(solve: str = "none", afocal: bool = False) -> dict:
    """The ``cut_beam`` results of a design, with made-up numbers."""
    pair = {"zemax": 1.0, "raycrafter": 1.0}
    cut = {
        "solve": solve,
        "zemax_rays_through": 3,
        "zemax_rays_traced": 9,
        "raycrafter_rays_through": 3,
        "radius_mm": pair,
        "divergence_urad": pair,
        "light_share": {
            "zemax_share": {"estimate": 0.3, "low": 0.29, "high": 0.31},
            "raycrafter_vignetting_share": 0.295,
        },
        "entrance": {
            "beam_diameter_mm": 35.0,
            "zemax_diameter_between_mm": [1.0, 2.0],
            "raycrafter_diameter_mm": 1.5,
            "f_numbers": {"raycrafter": 3.0, "zemax_image_space": 2.0, "zemax_working": 2.1},
        },
    }
    if not afocal:
        cut["rms_spot_mm"] = pair
    return cut


def test_afocal_clipped_design_has_rows_without_rms_spot():
    rows = cut_beam_rows(cut_for(afocal=True))

    assert not any(entry["label"] == "RMS spot radius" for entry in rows)
    assert any(entry["label"] == "Divergence behind the lens" for entry in rows)


def test_f_number_note_names_the_beam_of_the_design():
    note = " ".join(entry["note"] for entry in cut_beam_rows(cut_for()))

    assert "whole 35 mm beam" in note
    assert "20 mm" not in note


def test_stopped_rays_figure_is_on_the_page():
    results = {"cut_beam": {}, "figs": {"stopped_rays": "figs/stopped_rays.png"}}

    assert "figs/stopped_rays.png" in plots_html(results, [])
    assert plots_html({"cut_beam": {}, "figs": {}}, []) == ""


def share_row_of(raycrafter_share: float) -> dict:
    cut = cut_for()
    cut["light_share"]["raycrafter_vignetting_share"] = raycrafter_share
    return next(
        entry
        for entry in cut_beam_rows(cut)
        if entry["label"] == "Share of the pupil's rays that get through the apertures"
    )


def test_share_of_light_through_matches_anywhere_in_zemaxs_range_and_fails_outside_it():
    assert share_row_of(0.2905)["result"] == "match"  # 0.29 to 0.31 is what Zemax's rings allow
    assert share_row_of(0.3095)["result"] == "match"
    assert share_row_of(0.315)["result"] == "partial"  # 0.5 points outside
    assert share_row_of(0.40)["result"] == "fail"
