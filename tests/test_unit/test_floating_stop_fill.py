"""The floating-stop check of raycrafter #557, #563 and #564: its predictions, its decision on
made-up Zemax output, and its designs' files. No Zemax is run; a person runs it."""

import csv
import json
import re
import warnings

import numpy as np
import pytest

from evaluation_tools.from_zemax.floating_stop_fill import (
    DESIGNS,
    FROM_ZEMAX,
    MATCH_TOLERANCE_MM,
    RAY_RINGS,
    decide,
    measured,
    predictions,
    report,
    stopped_as_predicted,
)

# The two front-stop probes of #557, which Zemax was run on (2026-12-23).
FRONT_PROBES = [design for design, stop in DESIGNS.items() if stop["issue"] == 557]


def zmx_path(design):
    """A design's ``.zmx``."""
    return DESIGNS[design]["kind"] / design / f"{design}.zmx"


def test_the_two_answers_are_far_apart_in_every_number_read():
    for design in DESIGNS:
        diam, clap = predictions(design)["DIAM"], predictions(design)["CLAP"]
        assert abs(diam["stop_radius_mm"] - clap["stop_radius_mm"]) > 100 * MATCH_TOLERANCE_MM
        assert abs(diam["epd_mm"] - clap["epd_mm"]) > 200 * MATCH_TOLERANCE_MM
    for design in FRONT_PROBES:
        diam, clap = predictions(design)["DIAM"], predictions(design)["CLAP"]
        assert abs(diam["stop_radius_mm"] - clap["stop_radius_mm"]) > 7.0
        assert abs(diam["epd_mm"] - clap["epd_mm"]) > 15.0


def test_a_clear_aperture_smaller_than_the_filled_stop_stops_rings_5_to_12():
    # DIAM 12.7 filled, CLAP 5: rings at 4.23 mm and less pass, 5.29 mm and more do not.
    found = predictions("floating_stop_diam12p7_clap5")
    assert found["DIAM"]["stopped"] == 469 - (1 + 6 + 12 + 18 + 24)
    assert found["CLAP"]["stopped"] == 0
    assert predictions("floating_stop_diam5_clap12p7")["DIAM"]["stopped"] == 0


def test_a_stop_behind_glass_or_a_lens_has_its_pupil_magnified():
    # The back face's image through the LB1676-A's front: 10.121 mm for its 5 mm semi-diameter.
    found = predictions("floating_stop_back_face_diam5_clap12p7")
    assert found["DIAM"]["epd_mm"] == pytest.approx(10.1208, abs=1e-4)
    assert found["CLAP"]["epd_mm"] == pytest.approx(25.7069, abs=1e-4)
    assert predictions("partly_filled_stop_aperture_in_front")["DIAM"]["epd_mm"] == 6.0


def run_files(tmp_path, design, answer, stopped=None):
    """``fields.csv`` and ``surfaces.csv`` as ``make_zemax_reference.py`` writes them, for a run that
    gives ``answer``'s numbers (two fields; surfaces 1 to the stop's and one more)."""
    expected = predictions(design)[answer]
    stop_surface = DESIGNS[design]["stop_surface"]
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
            for surface in range(1, max(3, stop_surface + 2)):
                radius = expected["stop_radius_mm"] if surface == stop_surface else 3.0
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
    found = measured(run_files(tmp_path, design, answer), DESIGNS[design]["stop_surface"])
    assert [field["field"] for field in found] == [1, 2]
    assert decide(design, found) == answer
    assert stopped_as_predicted(design, answer, found)
    assert f"VERDICT: {answer}" in report(design, tmp_path)


def test_a_run_between_the_two_answers_is_neither(tmp_path):
    design = "floating_stop_diam5_clap12p7"
    found = measured(run_files(tmp_path, design, "DIAM"))
    found[1]["stop_radius_mm"] = 8.0
    assert decide(design, found) == "none"


def test_the_stop_is_read_on_its_own_surface_not_on_the_first(tmp_path):
    # The back-face probe's stop is surface 2: surface 1's radius (3.0 here) must not be read.
    design = "floating_stop_back_face_diam5_clap12p7"
    folder = run_files(tmp_path, design, "DIAM")
    assert decide(design, measured(folder, 2)) == "DIAM"
    assert decide(design, measured(folder, 1)) == "none"


def test_the_outer_ring_stopped_on_the_rim_still_agrees_but_other_counts_do_not(tmp_path):
    design = "floating_stop_diam5_clap12p7"
    on_rim = measured(run_files(tmp_path, design, "CLAP", stopped=6 * RAY_RINGS))
    assert stopped_as_predicted(design, "CLAP", on_rim)
    other = measured(run_files(tmp_path, design, "CLAP", stopped=5))
    assert not stopped_as_predicted(design, "CLAP", other)


def surface_blocks(design):
    """The text of a design's file and its surfaces' lines, by surface number."""
    text = zmx_path(design).read_text(encoding="utf-8")
    blocks = {}
    for block in text.split("\nSURF ")[1:]:
        number, *lines = block.splitlines()
        blocks[int(number)] = [line.strip() for line in lines]
    return text, blocks


@pytest.mark.parametrize("design", list(DESIGNS))
def test_each_file_floats_its_stop_with_the_diam_and_clap_named_here(design):
    stop = DESIGNS[design]
    text, blocks = surface_blocks(design)
    assert "\nFLOA\n" in text  # Float By Stop Size
    assert re.search(r"^RAIM 0 2 ", text, re.M)  # real ray aiming
    (stop_surface,) = [number for number, lines in blocks.items() if "STOP" in lines]
    assert stop_surface == stop["stop_surface"]
    words = {line.split()[0]: line.split()[1:] for line in blocks[stop_surface] if line}
    assert words["DIAM"][1] == "1"  # solve 1: fixed
    assert float(words["DIAM"][0]) == pytest.approx(stop["diam_mm"], rel=1e-12)
    if "CLAP" in words:
        assert float(words["CLAP"][1]) == pytest.approx(stop["clap_mm"], rel=1e-12)
    else:  # the parabola's disc: its second answer is the whole disc, 1 / 0.6 of the DIAM
        assert stop["clap_mm"] == pytest.approx(stop["diam_mm"] / 0.6, rel=1e-12)


@pytest.mark.parametrize("design", FRONT_PROBES)
def test_each_front_probe_floats_a_curved_front_stop(design):
    text, blocks = surface_blocks(design)
    assert re.search(r"^FTYP 1 ", text, re.M)  # object heights
    assert "  DISZ 1.5000000000000000E+02" in text.split("SURF 1\n")[0]  # object 150 mm away
    assert "STOP" in blocks[1] and any(line.startswith("CURV 9.765625") for line in blocks[1])


def test_the_back_face_probe_is_the_front_probe_with_the_stop_moved():
    _, front = surface_blocks("floating_stop_diam5_clap12p7")
    _, back = surface_blocks("floating_stop_back_face_diam5_clap12p7")
    unchanged = ("TYPE", "CURV", "DISZ", "GLAS")
    for number in (0, 1, 2, 3):
        assert [line for line in front[number] if line.startswith(unchanged)] == [
            line for line in back[number] if line.startswith(unchanged)
        ]
    assert "STOP" in back[2] and "STOP" not in back[1]


@pytest.mark.parametrize("design", list(DESIGNS))
def test_the_settings_trace_the_rings_counted_here(design):
    folder = DESIGNS[design]["kind"] / design
    settings = json.loads((folder / "zemax_analyses.json").read_text(encoding="utf-8"))
    assert settings["zmx"] == f"{design}.zmx"
    assert settings["sampling"]["ray_rings"] == RAY_RINGS
    if DESIGNS[design]["kind"] == FROM_ZEMAX:
        assert settings["own_fields"]["field_type"] == "ObjectHeight"
        assert settings["own_fields"]["fields_y"] == [0.0, 5.0]
    else:
        assert settings["as_exported"]["aperture_type"] == "FloatByStopSize"
        assert settings["as_exported"]["aperture_value"] == pytest.approx(
            DESIGNS[design]["diam_mm"], rel=1e-12
        )


@pytest.mark.parametrize("design", FRONT_PROBES)
def test_optiland_aims_its_rays_at_the_clear_aperture(design):
    # What #557 says of Optiland 0.7.1, the reason for the check: its real rays fill the CLAP.
    from optiland.fileio import load_zemax_file

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        optic = load_zemax_file(str(FROM_ZEMAX / design / f"{design}.zmx"))
    optic.trace_generic(0.0, 0.0, 0.0, 1.0, 0.55)
    on_stop_mm = float(np.asarray(optic.surfaces.y)[1][0])
    assert on_stop_mm == pytest.approx(DESIGNS[design]["clap_mm"], abs=1e-6)


@pytest.mark.parametrize(
    "design", [design for design in DESIGNS if not design.endswith("oap_disc")]
)
def test_the_pupil_magnification_is_optilands_paraxial_pupil_over_the_stop(design):
    # Optiland's paraxial EPD of the file comes from the stop's DIAM, as Zemax's EPDI does. It has
    # no paraxial model of the folded parabola, whose disc is its own entrance pupil.
    from optiland.fileio import load_zemax_file

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        optic = load_zemax_file(str(zmx_path(design)))
    stop = DESIGNS[design]
    found = float(optic.paraxial.EPD()) / (2.0 * stop["diam_mm"])
    assert found == pytest.approx(stop["pupil_magnification"], rel=1e-9)
