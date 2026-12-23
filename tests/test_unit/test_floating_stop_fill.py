"""The floating-stop check of raycrafter #557: its predictions, its decision on made-up Zemax
output, and its two designs' files. No Zemax is run; a person runs it."""

import csv
import json
import re
import warnings

import numpy as np
import pytest

from evaluation_tools.from_zemax.floating_stop_fill import (
    DESIGNS,
    FROM_ZEMAX,
    RAY_RINGS,
    decide,
    measured,
    predictions,
    report,
    stopped_as_predicted,
)


def test_the_two_answers_are_far_apart_in_every_number_read():
    for design in DESIGNS:
        diam, clap = predictions(design)["DIAM"], predictions(design)["CLAP"]
        assert abs(diam["stop_radius_mm"] - clap["stop_radius_mm"]) > 7.0
        assert abs(diam["epd_mm"] - clap["epd_mm"]) > 15.0


def test_a_clear_aperture_smaller_than_the_filled_stop_stops_rings_5_to_12():
    # DIAM 12.7 filled, CLAP 5: rings at 4.23 mm and less pass, 5.29 mm and more do not.
    found = predictions("floating_stop_diam12p7_clap5")
    assert found["DIAM"]["stopped"] == 469 - (1 + 6 + 12 + 18 + 24)
    assert found["CLAP"]["stopped"] == 0
    assert predictions("floating_stop_diam5_clap12p7")["DIAM"]["stopped"] == 0


def run_files(tmp_path, design, answer, stopped=None):
    """``fields.csv`` and ``surfaces.csv`` as ``make_zemax_reference.py`` writes them, for a run that
    gives ``answer``'s numbers (two fields; surfaces 1 to 3)."""
    expected = predictions(design)[answer]
    with (tmp_path / "fields.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["field", "entrance_pupil_diameter_mm"])
        writer.writeheader()
        for field in (1, 2):
            writer.writerow({"field": field, "entrance_pupil_diameter_mm": expected["epd_mm"]})
    with (tmp_path / "surfaces.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["field", "surface", "max_radius_mm", "vignetted"]
        )
        writer.writeheader()
        for field in (1, 2):
            for surface in (1, 2, 3):
                radius = expected["stop_radius_mm"] if surface == 1 else 3.0
                count = expected["stopped"] if stopped is None else stopped
                writer.writerow(
                    {
                        "field": field,
                        "surface": surface,
                        "max_radius_mm": radius,
                        "vignetted": count,
                    }
                )
    return tmp_path


@pytest.mark.parametrize("design", list(DESIGNS))
@pytest.mark.parametrize("answer", ["DIAM", "CLAP"])
def test_a_run_that_fills_one_size_is_told_from_the_other(tmp_path, design, answer):
    found = measured(run_files(tmp_path, design, answer))
    assert [field["field"] for field in found] == [1, 2]
    assert decide(design, found) == answer
    assert stopped_as_predicted(design, answer, found)
    assert f"VERDICT: {answer}" in report(design, tmp_path)


def test_a_run_between_the_two_answers_is_neither(tmp_path):
    design = "floating_stop_diam5_clap12p7"
    found = measured(run_files(tmp_path, design, "DIAM"))
    found[1]["stop_radius_mm"] = 8.0
    assert decide(design, found) == "none"


def test_the_outer_ring_stopped_on_the_rim_still_agrees_but_other_counts_do_not(tmp_path):
    design = "floating_stop_diam5_clap12p7"
    on_rim = measured(run_files(tmp_path, design, "CLAP", stopped=6 * RAY_RINGS))
    assert stopped_as_predicted(design, "CLAP", on_rim)
    other = measured(run_files(tmp_path, design, "CLAP", stopped=5))
    assert not stopped_as_predicted(design, "CLAP", other)


def stop_block(design):
    """The lines of surface 1 of a design's file."""
    text = (FROM_ZEMAX / design / f"{design}.zmx").read_text(encoding="utf-8")
    return text, text[text.index("SURF 1\n") : text.index("SURF 2\n")]


@pytest.mark.parametrize("design", list(DESIGNS))
def test_each_file_floats_a_curved_front_stop_with_its_diam_and_clap(design):
    text, block = stop_block(design)
    assert "\nFLOA\n" in text  # Float By Stop Size
    assert re.search(r"^RAIM 0 2 ", text, re.M)  # real ray aiming
    assert re.search(r"^FTYP 1 ", text, re.M)  # object heights
    assert "  DISZ 1.5000000000000000E+02" in text.split("SURF 1\n")[0]  # object 150 mm away
    assert "  STOP\n" in block and "  CURV 9.765625" in block
    stop = DESIGNS[design]
    diam = re.search(r"  DIAM (\S+) 1 ", block)  # solve 1: fixed
    clap = re.search(r"  CLAP 0\.0 (\S+)", block)
    assert float(diam.group(1)) == stop["diam_mm"]
    assert float(clap.group(1)) == stop["clap_mm"]


@pytest.mark.parametrize("design", list(DESIGNS))
def test_the_settings_trace_both_object_points_with_the_rings_counted_here(design):
    settings = json.loads((FROM_ZEMAX / design / "zemax_analyses.json").read_text(encoding="utf-8"))
    assert settings["zmx"] == f"{design}.zmx"
    assert settings["own_fields"]["field_type"] == "ObjectHeight"
    assert settings["own_fields"]["fields_y"] == [0.0, 5.0]
    assert settings["sampling"]["ray_rings"] == RAY_RINGS


@pytest.mark.parametrize("design", list(DESIGNS))
def test_optiland_aims_its_rays_at_the_clear_aperture(design):
    # What #557 says of Optiland 0.7.1, the reason for the check: its real rays fill the CLAP.
    from optiland.fileio import load_zemax_file

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        optic = load_zemax_file(str(FROM_ZEMAX / design / f"{design}.zmx"))
    optic.trace_generic(0.0, 0.0, 0.0, 1.0, 0.55)
    on_stop_mm = float(np.asarray(optic.surfaces.y)[1][0])
    assert on_stop_mm == pytest.approx(DESIGNS[design]["clap_mm"], abs=1e-6)
