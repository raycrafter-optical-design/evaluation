"""Retired comparisons (``progress/retired.json``, ``evaluation_tools/retired.py``): a case taken
out because it means nothing is gone at every date, so its removal makes no step in the charts
(Rob, 2026-12-23; evaluation #225, WP3c)."""

from __future__ import annotations

import json

import pytest

from evaluation_tools import retired
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.pages.comparison import tally_counts
from evaluation_tools.pages.zemax_run_raycrafter import raycrafter_diffraction_rows

OAP = "from_zemax/thorlabs_oap_MPD129-G01"


def write_list(root, *entries):
    (root / "progress").mkdir(exist_ok=True)
    (root / retired.RETIRED).write_text(json.dumps({"retired": list(entries)}), encoding="utf-8")


def entry(design, fields, quantities="all"):
    return {
        "design": design,
        "fields": fields,
        "quantities": quantities,
        "kind": "a",
        "reason": "Not realistic use.",
        "date": "2026-12-23",
    }


def design_dir(root, key):
    folder = root / "designs" / key
    folder.mkdir(parents=True)
    return folder


def field(angle_deg, mtf_difference, strehl=None):
    """One field of a design made in Zemax, as ``compare_raycrafter`` writes it."""
    found = {
        "field_deg": angle_deg,
        "mtf_worst_difference": {"tangential": mtf_difference, "sagittal": mtf_difference},
        "pupil_mapping_residual": 0.0,
        "pupil_density_spread": 0.0,
    }
    if strehl is not None:
        found["strehl"] = {"zemax": strehl, "raycrafter": strehl}
    return found


def test_a_retired_field_goes_with_its_figures_angles_and_psf_section(tmp_path):
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    folder = design_dir(tmp_path, OAP)
    results = {
        "figs": {"mtf_field_1": "a.png", "mtf_field_2": "b.png", "mtf_field_3": "c.png", "x": "x"},
        "own_fields": {
            "fields": [field(0.0, 0.01), field(1.0, 0.5), field(0.012, 0.02)],
            "field_angle_deg": {"zemax": [0.0, 1.0, 0.012], "raycrafter": [0.0, 1.0, 0.012]},
            "psf_sections": [{"field": "0°"}, {"field": "1°"}, {"field": "0.012°"}],
        },
    }

    kept = retired.without_retired(results, folder, tmp_path)

    assert [f["field_deg"] for f in kept["own_fields"]["fields"]] == [0.0, 0.012]
    assert kept["own_fields"]["field_angle_deg"]["zemax"] == [0.0, 0.012]
    assert [s["field"] for s in kept["own_fields"]["psf_sections"]] == ["0°", "0.012°"]
    assert kept["figs"] == {"mtf_field_1": "a.png", "mtf_field_2": "c.png", "x": "x"}
    assert len(results["own_fields"]["fields"]) == 3  # the file read is not changed


def test_another_design_is_untouched(tmp_path):
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    results = {"own_fields": {"fields": [field(1.0, 0.5)]}}
    other = design_dir(tmp_path, "from_zemax/another")
    assert retired.without_retired(results, other, tmp_path) is results


def test_removing_a_case_makes_no_step_in_the_history(tmp_path):
    # Before the change the result files hold 0 and 1 deg, 1 deg failing; after it, 0 deg only.
    # Scored with today's list, both give the same counts: the chart has no step there.
    write_list(tmp_path, entry(OAP, ["1 deg"]))
    folder = design_dir(tmp_path, OAP)
    before = {"own_fields": {"fields": [field(0.0, 0.0001, 1.0), field(1.0, 0.5, 0.0)]}}
    after = {"own_fields": {"fields": [field(0.0, 0.0001, 1.0)]}}

    def counts(results):
        fields = retired.without_retired(results, folder, tmp_path)["own_fields"]["fields"]
        return tally_counts(raycrafter_diffraction_rows(fields, "deg"))

    unretired = tally_counts(raycrafter_diffraction_rows(before["own_fields"]["fields"], "deg"))
    assert unretired["fail"] > 0  # the absurd field failed before it was retired
    assert counts(before) == counts(after)
    assert counts(before)["fail"] == 0


def test_only_the_diffraction_numbers_of_a_kept_field_go(tmp_path):
    key = "from_raycrafter/cylinder"
    write_list(tmp_path, entry(key, ["1 deg"], retired.DIFFRACTION))
    folder = design_dir(tmp_path, key)
    one = {
        "field": 1.0,
        "rms_spot_mm": {"zemax": 1.0, "raycrafter": 1.0},
        "strehl": {"declined": "too aberrated"},
        "mtf": {"tangential": 0.1, "geometric": {"tangential": 0.0}},
        "all_wavelengths_mtf": {"not_run": "Zemax was not asked"},
        "geometric_mtf_worst_difference": {"tangential": 0.01},
    }
    results = {"field_unit": "deg", "fields": [{**one, "field": 0.0}, one]}

    kept = retired.without_retired(results, folder, tmp_path)["fields"]

    assert kept[0] == {**one, "field": 0.0}
    assert set(kept[1]["strehl"]) == {"not_run"}  # a design made in RayCrafter reads them
    assert set(kept[1]["mtf"]) == {"not_run"}
    assert kept[1]["rms_spot_mm"] == one["rms_spot_mm"]
    assert kept[1]["geometric_mtf_worst_difference"] == {"tangential": 0.01}


@pytest.mark.parametrize("name", ["1 deg", "1°", "1.0 deg", "1e0 deg"])
def test_field_names_are_read_as_numbers(name):
    assert retired.same_field(1.0, [name])
    assert not retired.same_field(0.012, [name])


def test_the_committed_list_names_real_designs_and_fields():
    entries = retired.entries()
    assert entries, "progress/retired.json is empty"
    for case in entries:
        folder = REPO_ROOT / "designs" / case["design"]
        assert (folder / "design.json").exists(), case["design"]
        assert case["quantities"] in (retired.ALL, retired.DIFFRACTION)
        assert case["kind"] in ("a", "b")
        assert len(case["reason"]) <= 300, case["design"]  # it is shown on the page
        for name in case["fields"]:
            value = retired.field_number(name)
            unit = name.split()[-1]
            found = [
                path
                # in Zemax's run, or in one moved to superseded/ by a later run
                for path in folder.rglob(f"field_*_{unit}")
                if retired.same_field(value, [path.name.split("_")[1].replace("p", ".")])
            ]
            assert found, f"{case['design']}: no Zemax field {name}"


def test_the_oaps_whole_retired_field_is_named_for_their_header():
    assert retired.whole_fields("from_zemax/thorlabs_oap_MPD129-G01") == ["1 deg"]
    assert retired.whole_fields("from_raycrafter/cylinder_pcx") == []  # diffraction only
