"""An f-number, or Zernike terms, that differ from Zemax's only by definition are shown and not
counted; a planted fault still fails (``definitions.f_number_definition``, ``gaussian_zernike``).

Zemax's side is its committed output; RayCrafter's numbers are made up here, so no test depends
on a run of RayCrafter."""

import json
import math

import numpy as np
import pytest

from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.from_zemax import zemax_beam
from evaluation_tools.from_zemax.zemax_reference import apodization_intensity, zernike_coefficients
from evaluation_tools.note_length import MAX_VISIBLE_CHARACTERS
from evaluation_tools.pages import definitions
from evaluation_tools.pages.raycrafter_rows import first_order_rows
from evaluation_tools.pages.rows import summary_of
from evaluation_tools.pages.zernike_section import zernike_rows

MADE_IN_RAYCRAFTER = REPO_ROOT / "designs" / "from_raycrafter"
GAUSSIAN = "scan_system_SL50_TL200_Cousa"
FAN = "field_+0_deg/ray_fan_curves.csv"  # of the design with the Gaussian beam
CUT = "aperture_in_front_of_source_tilted_beams"
CUT_NOT_ROUND = "send_light_back_tilted"
FILLED = "partly_filled_stop_lens_back_face"
SHARED = definitions.FOCAL_LENGTH_AND_F_NUMBER
LIKE_FOR_LIKE = definitions.F_NUMBER_LIKE_FOR_LIKE
SAME_CIRCLE = definitions.ZERNIKE_SAME_CIRCLE_LABEL


def output_of(design):
    return MADE_IN_RAYCRAFTER / design / "Zemax_reference_output" / "as_exported"


def judged(design, f_number_factor=1.0, focal_factor=1.0, zemax_factor=1.0):
    """The rows for a RayCrafter that follows its definition exactly, but for the factors."""
    folder = output_of(design)
    beam = zemax_beam.raycrafter_definition_beam(folder)
    first = {
        "effective_focal_length_mm": {
            "raycrafter": beam.focal_length_mm * focal_factor,
            "zemax": beam.focal_length_mm,
        },
        "f_number": {
            "raycrafter": beam.f_number * f_number_factor,
            "zemax": beam.focal_length_mm / beam.pupil_diameter_mm * zemax_factor,
        },
    }
    rows = definitions.f_number_definition(first_order_rows(first), first, folder)
    return {entry["label"]: entry for entry in rows}


def statuses(rows):
    return {label: entry["result"] for label, entry in rows.items()}


@pytest.mark.parametrize("design", [GAUSSIAN, CUT, CUT_NOT_ROUND, FILLED])
def test_an_f_number_of_another_definition_is_shown_not_counted(design):
    rows = judged(design)
    assert statuses(rows) == {
        "Focal length": "match",
        "f-number": "definition",
        LIKE_FOR_LIKE: "match",
    }
    assert all(len(summary_of(e["note"])) <= MAX_VISIBLE_CHARACTERS for e in rows.values())


def test_the_gaussian_beams_note_says_where_the_factor_comes_from():
    note = summary_of(judged(GAUSSIAN)["f-number"]["note"])
    assert "7.35 mm = 0.68084" in note and "4.9 mm = 1.0213" in note
    assert "1.5 times" in note and "The 50 % is only this choice" in note


@pytest.mark.parametrize(
    "design, factor",
    # the last: a cut beam's width too large, which steps along it cannot do
    [(GAUSSIAN, 1.005), (FILLED, 1.0005), (CUT, 1.02), (GAUSSIAN, 0.98), (CUT_NOT_ROUND, 0.998)],
)
def test_an_f_number_the_definition_does_not_explain_stays_counted(design, factor):
    rows = judged(design, f_number_factor=factor)
    assert set(rows) == {SHARED, LIKE_FOR_LIKE}
    assert rows[SHARED]["result"] in ("partial", "fail")
    assert rows[SHARED]["note"].startswith("Only part of the difference")
    assert len(summary_of(rows[SHARED]["note"])) <= MAX_VISIBLE_CHARACTERS


def test_what_a_cut_beam_leaves_is_counted_in_its_own_row():
    rows = judged(CUT_NOT_ROUND, f_number_factor=1.0014)
    assert rows["f-number"]["result"] == "definition"
    assert rows[LIKE_FOR_LIKE]["result"] == "partial"


def test_a_focal_length_one_percent_off_fails():
    # With the f-number right, the focal length fails in a row of its own.
    assert judged(GAUSSIAN, focal_factor=1.011)["Focal length"]["result"] == "fail"
    # With the f-number wrong by it too, nothing is set aside.
    rows = judged(GAUSSIAN, focal_factor=1.011, f_number_factor=1.011)
    assert rows[SHARED]["result"] == "fail"


def test_zemaxs_f_number_must_be_its_own_definitions():
    assert set(judged(GAUSSIAN, zemax_factor=1.01)) == {SHARED}


def copied(design, folder, **changes):
    """A copy of a design's Zemax output with some of ``system.json`` changed."""
    (folder / FAN).parent.mkdir()
    for name in ("fields.csv", "rays_at_image.csv", "surfaces.csv", FAN):
        (folder / name).write_bytes((output_of(design) / name).read_bytes())
    system = json.loads((output_of(design) / "system.json").read_text(encoding="utf-8"))
    (folder / "system.json").write_text(json.dumps(system | changes), encoding="utf-8")
    return folder


def test_a_wrong_pupil_ratio_fails(tmp_path):
    # The file says 1.6 where RayCrafter's beam is 1.5 times narrower than the opening.
    folder = copied(GAUSSIAN, tmp_path, apodization_factor=1.6**2)
    first = {
        "effective_focal_length_mm": {"raycrafter": 5.0041911, "zemax": -5.0041911},
        "f_number": {"raycrafter": 1.0212635, "zemax": 0.6808423},
    }
    rows = definitions.f_number_definition(first_order_rows(first), first, folder)
    assert rows[0]["label"] == SHARED and rows[0]["result"] == "fail"


def test_a_gaussian_beam_cut_within_its_width_shows_nothing(tmp_path):
    folder = copied(GAUSSIAN, tmp_path, apodization_factor=1.2**2)  # out to 0.83 of the opening
    with pytest.raises(zemax_beam.NotKnown):
        zemax_beam.raycrafter_definition_beam(folder)


def test_a_cut_between_the_last_ring_of_rays_and_the_gaussian_width_shows_nothing(tmp_path):
    # Zemax's rings are at 0.6 and 0.7 of the opening, the 1/e² width at 0.667: a rim at 0.63
    # stops no ray of the first ring, but the fans show it.
    folder = copied(GAUSSIAN, tmp_path)
    assert zemax_beam.raycrafter_definition_beam(folder).diameter_mm == pytest.approx(4.9)
    header, *lines = (folder / FAN).read_text(encoding="utf-8").splitlines()
    cells = [line.rsplit(",", 2) for line in lines]
    cut = [f"{start},{x}," + (y if abs(float(x)) < 0.63 else "") for start, x, y in cells]
    (folder / FAN).write_text("\n".join([header, *cut]), encoding="utf-8")
    with pytest.raises(zemax_beam.NotKnown):
        zemax_beam.raycrafter_definition_beam(folder)
    (folder / FAN).unlink()
    with pytest.raises(zemax_beam.NotKnown):
        zemax_beam.raycrafter_definition_beam(folder)


def test_the_gaussian_width_is_where_zemaxs_intensity_is_one_over_e_squared():
    system = {"apodization": "Gaussian", "apodization_factor": 2.25}
    radius = zemax_beam.gaussian_radius(system)
    assert radius == pytest.approx(1 / 1.5)
    assert apodization_intensity(system, radius, 0.0) == pytest.approx(math.exp(-2))


def test_the_width_of_a_cut_beam_is_that_of_the_opening():
    assert zemax_beam.raycrafter_definition_beam(output_of(CUT)).diameter_mm == pytest.approx(3.0)
    # a 14 x 12 mm rectangle: the circle of the same area
    beam = zemax_beam.raycrafter_definition_beam(output_of("rectangular_aperture_and_block"))
    assert beam.diameter_mm == pytest.approx(2 * math.sqrt(14 * 12 / math.pi), rel=1e-5)


# ------------------------------------------------------------------------- Zernike terms
SOURCE = "as_exported/field_+0_deg/zernike_standard.txt"


def judged_zernike(changed_waves=0.0, radius=1 / 1.5):
    """The rows for a RayCrafter whose terms are Zemax's over a circle of ``radius``, with one
    term changed."""
    reference = MADE_IN_RAYCRAFTER / GAUSSIAN / "Zemax_reference_output"
    zemax_waves = zernike_coefficients(reference / SOURCE)
    ours = zemax_beam.zernike_on_smaller_circle(zemax_waves, radius)[:21]
    ours[10] += changed_waves
    differences = np.abs(ours - zemax_waves[:21])[1:]
    entries = [
        {
            "field": "0 deg",
            "source": SOURCE,
            "zemax_waves": zemax_waves[:21].tolist(),
            "raycrafter_waves": ours.tolist(),
            "worst_difference_waves": float(differences.max()),
            "worst_term": int(np.argmax(differences)) + 2,
        }
    ]
    rows = definitions.gaussian_zernike(zernike_rows(entries), entries, reference)
    return {entry["label"]: entry for entry in rows}


def test_zernike_terms_over_another_circle_are_shown_not_counted():
    rows = judged_zernike()
    assert statuses(rows) == {definitions.ZERNIKE_LABEL: "definition", SAME_CIRCLE: "match"}
    assert all(len(summary_of(e["note"])) <= MAX_VISIBLE_CHARACTERS for e in rows.values())


@pytest.mark.parametrize("fault", [{"changed_waves": 0.02}, {"radius": 1 / 1.6}])
def test_a_wrong_zernike_term_or_circle_still_fails(fault):
    rows = judged_zernike(**fault)
    assert rows[definitions.ZERNIKE_LABEL]["result"] == "fail"
    assert rows[definitions.ZERNIKE_LABEL]["note"].startswith("Only part of the difference")
    assert rows[SAME_CIRCLE]["result"] == "another view"


def test_a_smaller_circle_keeps_the_wavefront():
    terms = np.random.default_rng(1).normal(size=37)
    smaller = zemax_beam.zernike_on_smaller_circle(terms, 0.6)
    x, y = np.array([0.3, -0.5, 0.1]), np.array([0.2, 0.4, -0.9])
    whole = zemax_beam.zernike_wave(terms)(0.6 * x, 0.6 * y)
    assert zemax_beam.zernike_wave(smaller)(x, y) == pytest.approx(whole, abs=1e-10)
