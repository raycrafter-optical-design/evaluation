"""Rows a tool defines differently from Zemax are shown and not counted, but only where the same
quantity is scored like for like (evaluation #225)."""

import json
import math

import numpy as np
import pytest

from evaluation_tools.note_length import MAX_VISIBLE_CHARACTERS
from evaluation_tools.pages import definitions, tolerances
from evaluation_tools.pages.comparison import drilldown_html, tally_counts
from evaluation_tools.pages.rows import failed, row, summary_of
from evaluation_tools.pages.same_quantity_rows import raycrafter_rows
from evaluation_tools.pages.zemax_run_page import verdict_table_of
from evaluation_tools.pages.zemax_run_raycrafter import galvo_rows

OWN = "RMS spot against field, RmsSpotSizeVsField as it comes"
FROM_RAYS = "RMS spot against field, from Optiland's rays"


def spot(label, difference=50.0, note="A different meaning: about the chief ray"):
    return row(label, difference, tolerances.RMS_SPOT, note)


def results(rows):
    return [entry["result"] for entry in definitions.optiland_definitions(rows)]


def test_an_own_analysis_is_set_aside_beside_its_scored_partner():
    assert results([spot(FROM_RAYS, 0.0), spot(OWN)]) == ["match", "definition"]


def test_it_is_set_aside_when_it_matches_too():
    assert results([spot(FROM_RAYS, 0.0), spot(OWN, 0.0)]) == ["match", "definition"]


@pytest.mark.parametrize(
    "rows",
    [
        [spot(OWN)],  # nothing scores the quantity like for like
        [spot(FROM_RAYS, 0.0), spot(OWN, note="")],  # no reason given
        [spot(FROM_RAYS, 0.0), spot(OWN, note="The beam is dropped (issue 46)")],  # a fault
        [spot(FROM_RAYS, 0.0), spot(OWN, math.nan)],  # no number
        [spot(FROM_RAYS, 0.0), failed(OWN, "refused", "an error")],
    ],
)
def test_it_still_fails_without_a_partner_a_reason_or_a_number(rows):
    assert results(rows)[-1] == "fail"


def test_beside_a_failing_partner_it_is_another_view_not_counted():
    # The error is counted once, in the like-for-like row (evaluation #225, WP5).
    rows = definitions.optiland_definitions([spot(FROM_RAYS), spot(OWN)])
    assert rows[1]["result"] == "another view"
    assert rows[1]["note"].startswith("Another view of the row")
    assert NOT_ALL_TEXT not in rows[1]["note"]


NOT_ALL_TEXT = definitions.NOT_ALL.strip()


def test_an_analysis_with_zemaxs_meaning_stays_scored():
    label = "Field curvature, FieldCurvature as it comes"
    assert results([spot("Field curvature, from Optiland's rays", 0.0), spot(label)])[1] == "fail"


def test_it_is_counted_apart_and_stays_in_sight():
    rows = definitions.optiland_definitions([spot(FROM_RAYS, 0.0), spot(OWN)])
    counts = tally_counts(rows)
    assert (counts["match"], counts["fail"], counts["definition"]) == (1, 0, 1)
    assert counts["improvable"] == 0
    visible = drilldown_html(verdict_table_of, rows).split("<details")[0]
    assert "RmsSpotSizeVsField" in visible and "Not scored" in visible


# ------------------------------------------------------------- an off-axis parabola's focal length
def zemax_output(folder, chief_y_mm, field_y_deg=1.0):
    folder.joinpath("fields.csv").write_text(
        f"field,field_y_deg,chief_y_mm\n1,0.0,0.0\n2,{field_y_deg},{chief_y_mm}\n",
        encoding="utf-8",
    )
    text = json.dumps({"afocal_image_space": False})
    folder.joinpath("system.json").write_text(text, encoding="utf-8")
    return folder


def focal_length_result(folder, raycrafter=50.8, zemax=25.4, f_numbers=(2.2222, 1.1111)):
    first = {
        "effective_focal_length_mm": {"raycrafter": raycrafter, "zemax": zemax},
        "f_number": {"raycrafter": f_numbers[0], "zemax": f_numbers[1]},
    }
    rows = [row("Focal length and f-number", 100.0, tolerances.FIRST_ORDER)]
    return definitions.raycrafter_definitions(rows, first, folder)[0]["result"]


def test_the_reflected_focal_length_is_set_aside_where_zemaxs_rays_show_it(tmp_path):
    height_mm = 50.8 * math.tan(math.radians(1))
    assert focal_length_result(zemax_output(tmp_path, height_mm)) == "definition"


def test_a_focal_length_zemaxs_rays_do_not_support_still_fails(tmp_path):
    height_mm = 25.4 * math.tan(math.radians(1))  # Zemax's number is the right one
    assert focal_length_result(zemax_output(tmp_path, height_mm)) == "fail"


def test_an_f_number_wrong_by_another_factor_still_fails(tmp_path):
    height_mm = 50.8 * math.tan(math.radians(1))
    folder = zemax_output(tmp_path, height_mm)
    assert focal_length_result(folder, f_numbers=(3.3, 1.1111)) == "fail"


def test_a_field_on_the_axis_alone_shows_nothing(tmp_path):
    assert focal_length_result(zemax_output(tmp_path, 0.0, field_y_deg=0.0)) == "fail"


# ----------------------------------------------- the divergence of the light leaving an afocal system
EVERY_FIELD = "Divergence of the leaving light, every field"
EXTRA_FIELDS = "Extra fields: divergence of the leaving light"


def divergence(label, difference):
    return row(
        label, difference, tolerances.RMS_SPOT, "RayCrafter: RMS angle to the mean direction"
    )


def same_rays(label, difference, leftover=4e-4):
    """The like-for-like row, with what is left of the difference once Zemax's number is taken
    over to RayCrafter's definition (keplerian_telescope_no_eye: 4e-4 %; None: an older
    analysis that lacks it)."""
    return divergence(label + definitions.SAME_RAYS_SUFFIX, difference) | {
        "definition_leftover": leftover
    }


def divergence_results(rows):
    return {entry["label"]: entry["result"] for entry in definitions.divergence_definitions(rows)}


def test_a_divergence_off_zemaxs_number_is_set_aside_where_the_same_rays_agree():
    rows = [
        divergence(EVERY_FIELD, 0.72),
        same_rays(EVERY_FIELD, 1e-9),
        divergence(EXTRA_FIELDS, 0.38),
        same_rays(EXTRA_FIELDS, 1e-9),
    ]

    found = divergence_results(rows)

    assert found[EVERY_FIELD] == found[EXTRA_FIELDS] == "definition"
    assert found[EVERY_FIELD + definitions.SAME_RAYS_SUFFIX] == "match"  # still scored


def test_the_note_says_how_the_definitions_differ_and_stays_short():
    rows = [divergence(EVERY_FIELD, 0.72), same_rays(EVERY_FIELD, 1e-9)]

    note = definitions.divergence_definitions(rows)[0]["note"]
    summary = summary_of(note)

    assert "atan(L/N)" in summary and "mean direction" in summary and "1/cos" in summary
    assert "evaluation #270" in summary
    assert "RayCrafter: RMS angle to the mean direction" in note  # the old note, as detail
    assert len(summary) <= MAX_VISIBLE_CHARACTERS


def test_a_divergence_whose_same_rays_row_fails_stays_scored():
    rows = [divergence(EVERY_FIELD, 0.72), same_rays(EVERY_FIELD, 12.0)]

    found = definitions.divergence_definitions(rows)

    assert found[0]["result"] in ("partial", "fail")
    assert found[0]["note"].startswith(definitions.NOT_ALL)
    assert found[1]["result"] == "fail"


def test_a_divergence_the_definitions_do_not_wholly_explain_stays_scored():
    # The rays agree, but taken over to RayCrafter's definition Zemax's number is still 0.3 % off
    # (a sampling or a fault of RayCrafter's own sum): not the whole difference.
    rows = [divergence(EVERY_FIELD, 0.72), same_rays(EVERY_FIELD, 1e-9, leftover=0.3)]

    found = definitions.divergence_definitions(rows)

    assert found[0]["result"] == "partial"
    assert found[0]["note"].startswith("Only part of the difference is a different definition")
    assert "0.3 %" in found[0]["note"]


def test_a_divergence_from_an_analysis_without_zemaxs_definition_stays_scored():
    rows = [divergence(EVERY_FIELD, 0.72), same_rays(EVERY_FIELD, 1e-9, leftover=None)]

    assert divergence_results(rows)[EVERY_FIELD] == "partial"


def test_the_leftover_takes_zemaxs_operand_over_to_raycrafters_definition():
    from evaluation_tools.pages.raycrafter_image_rows import definition_leftover, same_rays_row

    # keplerian_telescope_no_eye at 1.5 deg: Zemax's operand, RayCrafter's own number, and both
    # definitions on Zemax's own rays.
    field = {
        "divergence_urad": {"zemax": 9701.572509354051, "raycrafter": 9631.991468882065},
        "divergence_urad_same_rays": {
            "zemax": 9659.362744947266,
            "raycrafter": 9659.362744947917,
            "zemax_definition": 9729.102104836604,
        },
    }
    assert definition_leftover([field]) < 1e-3
    assert same_rays_row(EVERY_FIELD, [field])[0]["definition_leftover"] < 1e-3
    # RayCrafter's own number 0.5 % off: the definitions no longer explain it
    field["divergence_urad"]["raycrafter"] *= 1.005
    assert definition_leftover([field]) == pytest.approx(0.5, rel=1e-2)
    del field["divergence_urad_same_rays"]["zemax_definition"]
    assert definition_leftover([field]) is None


def test_a_divergence_without_a_same_rays_row_stays_scored():
    assert divergence_results([divergence(EVERY_FIELD, 0.72)]) == {EVERY_FIELD: "partial"}


def test_a_divergence_that_matches_is_not_set_aside():
    rows = [divergence(EVERY_FIELD, 0.001), same_rays(EVERY_FIELD, 1e-9)]

    assert divergence_results(rows)[EVERY_FIELD] == "match"


def test_a_partial_same_rays_row_still_explains_the_definition():
    rows = [divergence(EXTRA_FIELDS, 0.72), same_rays(EXTRA_FIELDS, 0.2)]

    assert divergence_results(rows)[EXTRA_FIELDS] == "definition"


def test_the_set_aside_divergence_is_counted_apart():
    rows = definitions.divergence_definitions(
        [divergence(EVERY_FIELD, 0.72), same_rays(EVERY_FIELD, 1e-9)]
    )
    counts = tally_counts(rows)

    assert (counts["match"], counts["fail"], counts["definition"]) == (1, 0, 1)


def test_zemaxs_projected_angles_count_sideways_spread_larger_by_one_over_cos_theta():
    # Rays leaving 15.7 degrees off axis (the 1.5 degree field of the Keplerian telescope), with a
    # spread across the beam: RayCrafter's RMS angle to the mean direction against the RMS of
    # Zemax's projected angles atan(L/N), atan(M/N) (evaluation #270).
    from evaluation_tools.from_raycrafter.spot_convergence import (
        rms_angle_urad,
        rms_projected_angle_urad,
    )

    theta = math.radians(15.7)
    offsets = np.linspace(-1e-3, 1e-3, 41)  # rad of sideways (x) spread
    directions = np.column_stack([np.sin(offsets), np.zeros_like(offsets), np.cos(offsets)])
    tilt = np.array(
        [[1, 0, 0], [0, math.cos(theta), -math.sin(theta)], [0, math.sin(theta), math.cos(theta)]]
    )
    directions = directions @ tilt.T
    weight = np.ones(len(offsets))

    projected = np.arctan(directions[:, 0] / directions[:, 2])
    zemax_urad = 1e6 * np.std(projected)

    ratio = zemax_urad / rms_angle_urad(directions, weight)

    assert ratio == pytest.approx(1 / math.cos(theta), rel=1e-3)
    assert rms_projected_angle_urad(directions, weight) == pytest.approx(zemax_urad, rel=1e-12)


# ---- the galvo scan's RMS wavefront: the reference sphere about another stop (evaluation #269) ---
def galvo_angles(file_stop_waves: float, galvo_stop_waves: float | None) -> list[dict]:
    """Two galvo angles as compare_raycrafter.compare_galvo writes them: RayCrafter's wavefront is
    ``file_stop_waves`` above Zemax's with the file's stop, ``galvo_stop_waves`` above Zemax's
    with the stop moved onto the galvo (None: no such run)."""
    angles = []
    for angle, ours in ((0.0, 0.0730), (8.0, 0.1160)):
        entry = {
            "galvo_angle_deg": angle,
            "chief_distance_from_axis_mm": {"raycrafter": 1.0, "zemax": 1.0},
            "rms_spot_mm": {"raycrafter": 0.02, "zemax": 0.02},
            "rms_wavefront_waves": {"raycrafter": ours, "zemax": ours - file_stop_waves},
        }
        if galvo_stop_waves is not None:
            entry["rms_wavefront_stop_on_galvo_waves"] = {
                "raycrafter": ours,
                "zemax": ours - galvo_stop_waves,
            }
        angles.append(entry)
    return angles


def galvo_results(angles: list[dict]) -> dict[str, str]:
    return {
        entry["label"]: entry["result"] for entry in definitions.galvo_wavefront(galvo_rows(angles))
    }


def test_the_galvo_wavefront_is_a_definition_where_zemax_with_the_stop_on_the_galvo_agrees():
    found = galvo_results(galvo_angles(0.0020, 1.7e-4))

    assert found[definitions.GALVO_WAVEFRONT_LABEL] == "definition"
    assert found[definitions.STOP_ON_GALVO_LABEL] == "match"  # the like-for-like row, scored
    assert found["Galvo scan: RMS spot"] == "match"  # the same rays: not a definition


def test_the_galvo_wavefront_stays_scored_where_the_stop_is_not_the_whole_difference():
    rows = definitions.galvo_wavefront(galvo_rows(galvo_angles(0.0020, 0.0015)))
    wavefront = next(entry for entry in rows if entry["label"] == definitions.GALVO_WAVEFRONT_LABEL)

    assert wavefront["result"] == "partial"
    assert wavefront["note"].startswith("Only part of the difference is the reference sphere")


def test_without_a_run_with_the_stop_on_the_galvo_the_wavefront_stays_scored():
    found = galvo_results(galvo_angles(0.0020, None))

    assert found[definitions.GALVO_WAVEFRONT_LABEL] == "partial"
    assert definitions.STOP_ON_GALVO_LABEL not in found


def test_the_galvo_definitions_note_says_how_and_stays_short():
    rows = definitions.galvo_wavefront(galvo_rows(galvo_angles(0.0020, 1.7e-4)))
    note = next(e["note"] for e in rows if e["label"] == definitions.GALVO_WAVEFRONT_LABEL)
    summary = summary_of(note)

    assert "stop" in summary and "evaluation #269" in summary and "0.00017" in summary
    assert len(summary) <= MAX_VISIBLE_CHARACTERS


# ---- the Zernike terms of collimated light: a plane or a sphere (evaluation #5) ------------------
def collimated_zernike_rows(
    sphere_waves: float, plane_waves: float | None, defocus_waves: float = 0.077
) -> list[dict]:
    """The Zernike rows of a design whose light leaves collimated, as ``same_quantities`` stores
    the terms: RayCrafter's Z4 is ``sphere_waves`` from Zemax's own run and ``plane_waves`` from
    its run with "Afocal Image Space" ticked (None: no such run). ``defocus_waves`` is
    RayCrafter's Z4: how far the light is from a plane."""

    def entry(difference: float) -> dict:
        ours = [0.1, 0.0, 0.0, defocus_waves] + [0.0] * 17
        zemax = [0.1, 0.0, 0.0, defocus_waves + difference] + [0.0] * 17
        return {
            "field": "0 deg",
            "source": "zernike_standard.txt",
            "zemax_waves": zemax,
            "collimated": True,
            "raycrafter_waves": ours,
            "worst_difference_waves": abs(difference),
            "worst_term": 4,
        }

    found = {
        "zernike": [entry(sphere_waves)],
        "glasses": {"paired": True, "glasses": []},
        "fields": [],
    }
    if plane_waves is not None:
        found["zernike_afocal"] = [entry(plane_waves)]
    rows = raycrafter_rows({"same_quantities": found})
    return definitions.collimated_zernike(rows)


def test_collimated_zernike_terms_are_a_definition_where_zemax_from_a_plane_agrees():
    own, plane = collimated_zernike_rows(0.356, 2e-9)[:2]

    assert own["label"] == definitions.ZERNIKE_LABEL and own["result"] == "definition"
    assert plane["label"] == definitions.ZERNIKE_AFOCAL_LABEL and plane["result"] == "match"
    summary = summary_of(own["note"])
    assert "plane" in summary and "sphere" in summary and "2e-09 waves" in summary
    assert len(summary) <= MAX_VISIBLE_CHARACTERS


@pytest.mark.parametrize("plane_waves", [0.005, 0.2])
def test_collimated_zernike_terms_stay_a_fail_where_the_plane_is_not_the_whole_difference(
    plane_waves,
):
    own, plane = collimated_zernike_rows(0.356, plane_waves)[:2]

    assert own["result"] == "fail" and plane["result"] != "match"
    assert own["note"].startswith("Only part of the difference is the reference")


def test_collimated_zernike_terms_stay_a_fail_without_zemaxs_afocal_run():
    rows = collimated_zernike_rows(0.356, None)

    assert [entry["result"] for entry in rows if "Zernike" in entry["label"]] == ["fail"]


def test_light_that_comes_to_a_focus_is_not_excused_as_collimated():
    """RayCrafter took a plane for light Zemax's sphere fits: it matches the afocal run, and is
    wrong."""
    rows = collimated_zernike_rows(-39.9, 2e-9, defocus_waves=40.0)

    assert [entry["result"] for entry in rows if "Zernike" in entry["label"]] == ["fail"]


def test_collimated_zernike_terms_that_match_stay_scored():
    assert collimated_zernike_rows(1e-9, 1e-9)[0]["result"] == "match"


def test_an_afocal_run_that_misses_a_field_explains_nothing():
    rows = collimated_zernike_rows(0.356, 2e-9)
    assert rows[0]["result"] == "definition"
    entry = {"field": "0 deg", "declined": "vignetted", "source": "", "zemax_waves": [0.0] * 21}
    found = {
        "zernike": [entry, entry],
        "zernike_afocal": [entry],
        "glasses": {"paired": True, "glasses": []},
        "fields": [],
    }
    labels = [each["label"] for each in raycrafter_rows({"same_quantities": found})]
    assert definitions.ZERNIKE_AFOCAL_LABEL not in labels
    assert len([label for label in labels if "refuses" in label]) == 1
