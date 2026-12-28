"""The highlighted note on the MTF rows that Zemax's linear pupil mapping explains (evaluation #263)."""

from evaluation_tools.failure_causes import LINEAR_MAPPING, cause_of
from evaluation_tools.pages import linear_mapping
from evaluation_tools.pages.rows import is_improvable, summary_of

RESULTS = {
    "field_unit": "deg",
    "fields": [
        {
            "field": 0.0,
            "pupil_mapping_residual": 0.0012,
            "mtf": {"tangential": 0.0016, "sagittal": 0.0010},
        },
        {
            "field": 2.0,
            "pupil_mapping_residual": 0.0097,
            "mtf": {"tangential": 0.0101, "sagittal": 0.0050},
        },
    ],
}


def rim_results(difference):
    mtf = {"tangential": difference, "sagittal": 0.001}
    field = {"field": 2.0, "mtf": mtf, "pupil_mapping_residual": 0.0093}
    return {"field_unit": "deg", "fields": [field]}


def row(label="MTF (one wavelength), every field", result="partial", delta=0.0101):
    return {
        "label": label,
        "result": result,
        "note": "At RayCrafter's own frequencies",
        "difference": f"{delta:.4f}",
        "tolerance": "0.005 / 0.02",
        "delta": delta,
        "route_b": 0.005,
    }


def test_a_difference_the_shortcut_fully_explains_is_a_match_tagged_zemax_shortcut():
    # forced onto the shortcut, fold_one_away falls from 0.0101 to 0.0039, within the 0.005 match
    # limit: route (c) of evaluation #160. The difference itself is untouched.
    [annotated] = linear_mapping.annotate_rows([row()], "fold_one_away", RESULTS)

    assert annotated["result"] == "match" and annotated["route"] == "shortcut"
    assert annotated["difference"] == "0.0101"
    assert annotated["flag"] == linear_mapping.FLAG == "Zemax shortcut"
    assert cause_of(annotated) == (LINEAR_MAPPING, "evaluation #263")
    assert "0.0097 at 2 deg" in summary_of(annotated["note"])
    assert "from 0.0101 to 0.0039" in summary_of(annotated["note"])
    assert not is_improvable(annotated)  # a shortcut is not ours to improve


def test_a_difference_the_shortcut_only_partly_explains_keeps_its_verdict():
    # cut_cone_object_point: a rim cuts the pupil, and forced it only falls to 0.0054, over 0.005
    [annotated] = linear_mapping.annotate_rows(
        [row(delta=0.0067)], "cut_cone_object_point", rim_results(0.0067)
    )

    assert annotated["result"] == "partial" and "route" not in annotated and "flag" not in annotated
    assert "from 0.0067 to 0.0054" in summary_of(annotated["note"])
    assert is_improvable(annotated)


def test_a_row_that_moved_since_it_was_verified_is_not_route_c():
    # #263 forced fold_one_away's 0.0101; a later run that makes it 0.025 is not that row, so the
    # quoted test no longer explains it and it keeps its own verdict
    [annotated] = linear_mapping.annotate_rows([row(delta=0.025)], "fold_one_away", RESULTS)

    assert annotated["result"] == "partial" and "route" not in annotated
    assert "keeps its verdict" in summary_of(annotated["note"])
    assert is_improvable(annotated)


def test_only_the_closed_designs_are_route_c():
    explained = {d for d in linear_mapping.FORCED_MAPPING if linear_mapping.is_explained(d)}
    assert "fold_one_away" in explained and "asphere_AL2550G" in explained
    assert not explained & {"cut_cone_object_point"}
    assert "finite_object_distortion" not in explained  # its worst field is a sampling artefact


def test_other_designs_other_rows_and_matches_are_untouched():
    other = row("Strehl ratio, every field")
    matched = row(result="match")
    cutoff = row("MTF (one wavelength), cutoff frequency, every field")

    assert linear_mapping.annotate_rows([other, matched, cutoff], "fold_one_away", RESULTS) == [
        other,
        matched,
        cutoff,
    ]
    assert linear_mapping.annotate_rows([row()], "some_new_design", RESULTS) == [row()]


def test_the_visible_note_is_short():
    for design in linear_mapping.FORCED_MAPPING:
        note = summary_of(linear_mapping.note_for(design, RESULTS))
        assert len(note) <= 400, design


def test_a_difference_grown_past_the_one_tested_has_no_note():
    # raycrafter #558 moved the fold designs' MTF (evaluation #260): the test of evaluation #141,
    # "from 0.0067 to 0.0054", was of another row, whatever its kind.
    assert "0.0067" in linear_mapping.note_for("cut_cone_object_point", rim_results(0.0067))
    assert linear_mapping.note_for("cut_cone_object_point", rim_results(0.050)) == ""


def test_the_detail_gives_a_design_its_own_controls():
    # Remote focusing at 0.6 mm: the constant weight alone helps there, unlike on the others.
    results = rim_results(0.0096)
    note = linear_mapping.note_for("remote_focusing_mirror_0p60mm", results)

    assert "alone, with the real cosines, brings it to 0.0033" in note
    assert "did not help" not in note
    assert "did not help" in linear_mapping.note_for("fold_one_away", results)
