"""The front-stop probes of raycrafter #572: the predictions, the decision on made-up Zemax output,
and the designs' files and settings. No Zemax is run; a person runs it."""

import csv
import json
import math

import pytest

from evaluation_tools.from_zemax import front_stop_fill as probe
from evaluation_tools.from_zemax.front_stop_fill import DESIGNS, FROM_ZEMAX, predictions
from evaluation_tools.from_zemax.zemax_settings import (
    finite_object_plan,
    finite_object_system_name,
)

CURVED = [name for name, lens in DESIGNS.items() if math.isfinite(lens["front_radius_mm"])]
NA, FLAT, F_NUMBER = DESIGNS


def test_the_predictions_are_optilands_and_raycrafters_rays():
    # Optiland 0.7.1's real aiming (REAL) and RayCrafter dev 172688ac's import with aiming off
    # (UNFILLED), traced through the .zmx files on 2026-12-25.
    assert predictions(NA)["REAL"][2] == pytest.approx((-13.605438, 13.605438), abs=2e-6)
    assert predictions(NA)["UNFILLED"][2] == pytest.approx((-14.021047, 13.239966), abs=2e-6)
    assert predictions(F_NUMBER)["REAL"][1] == pytest.approx((-7.746530, 7.746530), abs=2e-6)
    assert predictions(F_NUMBER)["UNFILLED"][2] == pytest.approx((-7.853351, 7.645416), abs=2e-6)


def test_the_paraxial_lens_is_optilands():
    assert probe.paraxial_lens(F_NUMBER)[0] == pytest.approx(30.674041294713223, rel=1e-9)
    assert probe.paraxial_lens(FLAT)[0] == pytest.approx(57.856711139615605, rel=1e-9)
    assert probe.paraxial_pupil_radius_mm(NA) == pytest.approx(25.15883608132604 / 2, rel=1e-9)


def test_the_answers_are_far_apart_on_a_curved_front_and_one_on_a_flat_front():
    for design in CURVED:
        answers = list(predictions(design).values())
        for number, one in enumerate(answers):
            for other in answers[number + 1 :]:
                apart = max(abs(a - b) for p, q in zip(one, other) for a, b in zip(p, q))
                assert apart > 50 * probe.MATCH_TOLERANCE_MM
    assert all(pairs == [(-5.0, 5.0)] * 3 for pairs in predictions(FLAT).values())


def test_no_answer_reaches_the_clear_aperture():
    for design in DESIGNS:
        for pairs in predictions(design).values():
            assert max(abs(y) for pair in pairs for y in pair) < probe.CLEAR_RADIUS_MM - 1.0


def write_run(folder, pairs):
    """``surfaces.csv`` as ``make_zemax_reference.py`` writes it: every field, two surfaces."""
    folder.mkdir(parents=True)
    with (folder / "surfaces.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["field", "surface", "y_min_mm", "y_max_mm"])
        writer.writeheader()
        for field, (low, high) in enumerate(pairs, start=1):
            writer.writerow({"field": field, "surface": 1, "y_min_mm": low, "y_max_mm": high})
            writer.writerow({"field": field, "surface": 2, "y_min_mm": -1.0, "y_max_mm": 1.0})


@pytest.mark.parametrize("design", CURVED)
def test_each_answer_is_told_from_the_others_with_and_without_aiming(tmp_path, design):
    off = tmp_path / probe.SYSTEMS["off"].format(distance=DESIGNS[design]["object_distance_mm"])
    write_run(off, predictions(design)["UNFILLED"])
    for number, (answer, pairs) in enumerate(predictions(design).items()):
        write_run(tmp_path / str(number) / "own_fields", pairs)
        assert probe.decide(design, probe.measured(tmp_path / str(number) / "own_fields")) == answer
    text = probe.report(design, tmp_path)
    assert "VERDICT, aiming off: UNFILLED" in text and "aiming real: no run" in text


def test_other_rays_or_a_missing_field_are_no_answer():
    assert probe.decide(FLAT, [(-5.0, 5.0)] * 3) == "SAME"
    assert probe.decide(FLAT, [(-5.0, 5.0)] * 2) == "none"
    assert probe.decide(FLAT, []) == "none"
    assert probe.decide(NA, [(-13.0, 13.0)] * 3) == "none"


@pytest.mark.parametrize("design", list(DESIGNS))
def test_the_file_and_its_settings_are_the_lens_named_here(design):
    folder = FROM_ZEMAX / design
    lens = DESIGNS[design]
    text = (folder / f"{design}.zmx").read_text(encoding="utf-8")
    assert text == probe.zmx_text(design)
    assert "\nRAIM 0 2 " in text and text.count("STOP") == 1
    settings = json.loads((folder / "zemax_analyses.json").read_text(encoding="utf-8"))
    assert settings["own_fields"]["fields_y"] == list(lens["object_heights_mm"])
    plan = finite_object_plan(settings)
    assert plan == {"distance_mm": lens["object_distance_mm"], "ray_aiming": ["off"]}
    assert finite_object_system_name(plan, "off") == probe.SYSTEMS["off"].format(
        distance=lens["object_distance_mm"]
    )
