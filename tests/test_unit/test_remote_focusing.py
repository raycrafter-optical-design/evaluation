"""The remote focusing designs (raycrafter #603): the exported files traced without RayCrafter or
Zemax against the numbers predicted, and the reading of a Zemax run."""

from __future__ import annotations

import json

import numpy as np
import pytest

from evaluation_tools.designs import load_json
from evaluation_tools.from_raycrafter import remote_focusing_check as check
from evaluation_tools.from_raycrafter.remote_focusing_designs import (
    MIRROR_GAPS_MM,
    TO_WAVEFRONT_FOCUS_MM,
    zemax_settings,
)
from evaluation_tools.from_raycrafter.zmx_plain_trace import Surface, trace
from evaluation_tools.from_zemax.zemax_huygens_defocus import defocus_name
from evaluation_tools.from_zemax.zemax_settings import huygens_defocus_plan

NAMES = list(MIRROR_GAPS_MM)


@pytest.mark.parametrize("name", NAMES)
def test_a_plain_trace_of_the_file_gives_the_predicted_focus_and_sharpness(name):
    for found, predicted in zip(
        check.plain_trace_focuses(name), check.PREDICTED[name], strict=True
    ):
        assert all(passes for *_, passes in check.differences(found, predicted))
        assert found.gap_mm == pytest.approx(predicted.gap_mm, abs=2e-5)


@pytest.mark.parametrize("name", NAMES)
def test_zemax_is_asked_for_both_predicted_focuses(name):
    settings = load_json(check.FROM_RAYCRAFTER / name / "zemax_analyses.json")
    assert settings == zemax_settings(name)
    at_spot, at_wavefront = check.PREDICTED[name]
    moved_mm = at_wavefront.gap_mm - at_spot.gap_mm
    assert huygens_defocus_plan(settings)["defocus_mm"] == [0, pytest.approx(moved_mm, abs=1e-5)]


def write_run(folder, name, gap_mm, strehls):
    """A run's files as the check reads them, with these numbers."""
    focus = folder / "as_exported_quick_focus"
    focus.mkdir(parents=True)
    (focus / "quick_focus.json").write_text(json.dumps({"thickness_after_mm": gap_mm}))
    for variant in ("auto", "planar"):
        for defocus_mm, strehl in zip((0, TO_WAVEFRONT_FOCUS_MM[name]), strehls, strict=True):
            path = folder / "huygens_defocus" / variant / f"{defocus_name(defocus_mm)}_grid.csv"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"# a grid's header\n0.1,{strehl}\n0.0,0.1\n")


def test_a_run_with_the_predicted_numbers_passes_and_one_without_fails(tmp_path):
    name = NAMES[1]
    predicted = check.PREDICTED[name]
    strehls = [focus.strehl for focus in predicted]
    write_run(tmp_path / "right", name, predicted[0].gap_mm, strehls)
    write_run(tmp_path / "wrong", name, predicted[0].gap_mm + 0.002, [strehls[0], 0.9])

    right = check.zemax_rows(tmp_path / "right", name)
    wrong = check.zemax_rows(tmp_path / "wrong", name)

    assert len(right) == 5 and all(passes for *_, passes in right)
    assert [passes for *_, passes in wrong] == [False, True, False, True, False]


def test_the_plain_trace_brings_parallel_light_to_the_focus_of_a_paraboloid():
    """A mirror with conic -1 has no spherical aberration; as a sphere with the terms of the
    difference in r^4 and r^6 it is the same surface near the axis."""
    x_mm = np.array([0.0, 1.0, 5.0])
    source, image = (Surface("STANDARD", 0.0, 10.0, "", "", [0.0] * 6) for _ in range(2))
    curvature = -1.0 / 100.0
    parabola = Surface("EVENASPH", curvature, -50.0, "MIRROR", "", [0.0] * 8, conic=-1.0)
    terms = [0.0, -(curvature**3) / 8.0, -(curvature**5) / 16.0, *[0.0] * 5]
    corrected_sphere = Surface("EVENASPH", curvature, -50.0, "MIRROR", "", terms)
    for mirror, limit_mm in ((parabola, 1e-12), (corrected_sphere, 1e-7)):
        rays = trace([source, source, mirror, image], x_mm, np.zeros_like(x_mm))
        assert np.abs(rays.points[:, 0]).max() < limit_mm
