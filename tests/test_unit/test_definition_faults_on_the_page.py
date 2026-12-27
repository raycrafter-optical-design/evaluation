"""A fault planted in RayCrafter's committed numbers is a Fail on the page that is built from them,
also where the row is a different definition (``pages/definitions.py``)."""

import json
import re

import pytest

from evaluation_tools.designs import FROM_RAYCRAFTER, FROM_ZEMAX, REPO_ROOT
from evaluation_tools.pages import definitions, raycrafter_page, zemax_run_page

GAUSSIAN = REPO_ROOT / "designs" / FROM_RAYCRAFTER / "scan_system_SL50_TL200_Cousa"
CUT = REPO_ROOT / "designs" / FROM_RAYCRAFTER / "send_light_back_tilted"
WORKING = REPO_ROOT / "designs" / FROM_ZEMAX / "US005899585_Example01P"
SHARED = definitions.FOCAL_LENGTH_AND_F_NUMBER


def wrong_focal_length(results):
    results["first_order"]["effective_focal_length_mm"]["raycrafter"] *= 1.011


def wrong_beam_width(results):
    results["first_order"]["f_number"]["raycrafter"] /= 1.011


def wrong_zernike_term(results):
    results["zernike"][0]["raycrafter_waves"][10] += 0.05


def results_with(plant, design_dir, tmp_path, monkeypatch):
    """The verdict of each row, and the page's box, of a copy of the design with a fault."""
    copy = tmp_path / design_dir.name
    copy.mkdir()
    for path in design_dir.iterdir():
        if path.name not in ("raycrafter_analysis", "HTML_summary"):
            (copy / path.name).symlink_to(path)
    source = design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    results = json.loads(source.read_text(encoding="utf-8"))
    plant(results)
    (copy / "raycrafter_analysis").mkdir()
    (copy / "raycrafter_analysis" / source.name).write_text(json.dumps(results), encoding="utf-8")

    monkeypatch.setattr(raycrafter_page, "insert_design_progress", lambda page, folder: page)
    monkeypatch.setattr(raycrafter_page, "insert_downloads", lambda page, folder: page)
    entry = raycrafter_page.build_design(copy)
    page = (copy / "HTML_summary" / "index.html").read_text(encoding="utf-8")
    box = re.search(r'<section id="not-working".*?</section>', page, flags=re.S)[0]
    return {row["label"]: row["result"] for row in entry["raycrafter_rows"]}, box


@pytest.mark.parametrize(
    ("design_dir", "plant", "label"),
    [
        (GAUSSIAN, wrong_focal_length, definitions.FOCAL_LENGTH),
        (GAUSSIAN, wrong_beam_width, SHARED),
        (GAUSSIAN, wrong_zernike_term, definitions.ZERNIKE_LABEL),
        (CUT, wrong_focal_length, definitions.FOCAL_LENGTH),
        (CUT, wrong_beam_width, SHARED),
    ],
)
def test_a_planted_fault_fails_on_the_page_and_in_its_box(
    design_dir, plant, label, tmp_path, monkeypatch
):
    sound, _ = results_with(lambda results: None, design_dir, tmp_path, monkeypatch)
    assert "fail" not in sound.values()

    (tmp_path / "with_fault").mkdir()
    faulty, box = results_with(plant, design_dir, tmp_path / "with_fault", monkeypatch)
    assert faulty[label] == "fail"
    assert "Not working on this page" in box
    assert label in box


@pytest.mark.parametrize(
    ("factors", "label", "expected"),
    [
        ({}, definitions.F_NUMBER, "definition"),
        ({"f_number": 1.011}, SHARED, "fail"),
        ({"effective_focal_length_mm": 1.011}, definitions.FOCAL_LENGTH, "fail"),
    ],
)
def test_a_planted_fault_fails_on_a_design_made_in_zemax(factors, label, expected):
    results = json.loads(
        (WORKING / "raycrafter_analysis" / "zemax_comparison.json").read_text(encoding="utf-8")
    )
    optiland = json.loads(
        (WORKING / "optiland_analysis" / "zemax_comparison.json").read_text(encoding="utf-8")
    )
    for key, factor in factors.items():
        results["own_fields"][key]["raycrafter"] *= factor
    pop_folder = WORKING / "Zemax_reference_output" / "pop"
    _, rows, _, _ = zemax_run_page.raycrafter_html(results, optiland, pop_folder=pop_folder)
    assert {row["label"]: row["result"] for row in rows}[label] == expected
