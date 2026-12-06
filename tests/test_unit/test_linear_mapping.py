"""The highlighted note on the MTF rows that Zemax's linear pupil mapping explains (evaluation #141)."""

from evaluation_tools.failure_causes import LINEAR_MAPPING, cause_of
from evaluation_tools.pages import linear_mapping
from evaluation_tools.pages.rows import summary_of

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


def row(label="MTF (one wavelength), every field", result="partial"):
    return {
        "label": label,
        "result": result,
        "note": "At RayCrafter's own frequencies",
        "difference": "0.0101",
        "tolerance": "0.005 / 0.02",
    }


def test_the_note_names_the_cause_and_leaves_the_verdict():
    [annotated] = linear_mapping.annotate_rows([row()], "fold_one_away", RESULTS)

    assert annotated["result"] == "partial" and annotated["difference"] == "0.0101"
    assert annotated["flag"] == linear_mapping.FLAG
    assert cause_of(annotated) == (LINEAR_MAPPING, "evaluation #141")
    assert "0.0097 at 2 deg" in summary_of(annotated["note"])
    assert "from 0.0101 to 0.0039" in summary_of(annotated["note"])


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
