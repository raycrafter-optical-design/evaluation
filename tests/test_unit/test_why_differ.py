"""Problems, not rows (#225): the residual count, the headlines and the grouped "Not working" box,
on small synthetic data."""

from __future__ import annotations

import pytest

from evaluation_tools.pages import not_working_box, why_differ

# Synthetic Optiland problems and where they stand upstream (stand-ins for upstream_status.json)
STATUS = {"problem 1": "accepted", "problem 2": "merged", "problem 3": "unfiled"}


@pytest.fixture
def statuses(monkeypatch):
    names = why_differ.problem_names
    monkeypatch.setattr(names, "is_problem", lambda ref: ref in STATUS)
    monkeypatch.setattr(names, "status_of", lambda ref: STATUS.get(ref, ""))


def record(design, result, issue="", name="", kind="optics", tool="optiland", cause="recorded"):
    """One row as ``failures_page.collect`` gives it."""
    return {
        "tool": tool,
        "design": design,
        "kind": "from_zemax",
        "label": f"{design} row",
        "result": result,
        "cause": cause,
        "issue": issue,
        "cause_kind": kind,
        "cause_name": name or issue,
    }


def optiland_records():
    return (
        [record("a", "fail", "problem 1") for _ in range(7)]  # reported: 7 Fails
        + [record("b", "fail", "problem 2"), record("b", "partial", "problem 2")]  # reported
        + [record("c", "fail", "problem 3") for _ in range(3)]  # found, not filed
        + [record("d", "fail", "evaluation #9", kind="under investigation")]
        + [record("d", "fail", cause="none", name="No cause recorded", kind="")]
        + [record("e", "partial", "evaluation #8", kind="definition")]  # Partial only
        + [record("e", "unsure", "evaluation #8")]  # Zemax unsure: not a failure
    )


def test_the_residual_counts_the_fails_not_due_to_problems_reported_upstream(statuses):
    result = why_differ.residual(optiland_records(), "optiland")

    assert result.fails == 13
    assert result.reported == 2  # filed, accepted or merged; unfiled is not reported
    assert result.remaining == 13 - 7 - 1
    assert (result.unfiled, result.remaining_if_filed) == (1, 5 - 3)


def test_the_residual_sentence_says_both_numbers(statuses):
    sentence = why_differ.residual_sentence(optiland_records(), "optiland")

    assert sentence.startswith("If the 2 problems reported upstream were fixed, ")
    assert "<b>5 of Optiland's 13 Fails</b> would remain" in sentence
    assert "2 if the 1 problem found but not yet filed were fixed too." in sentence


def test_for_raycrafter_only_its_own_issues_that_a_fix_could_remove_are_reported(statuses):
    records = [
        record("a", "fail", "raycrafter #1", tool="raycrafter"),
        record("a", "fail", "raycrafter #2", kind="definition", tool="raycrafter"),
        record("b", "fail", "evaluation #3", kind="under investigation", tool="raycrafter"),
    ]

    result = why_differ.residual(records, "raycrafter")

    assert (result.reported, result.remaining, result.unfiled) == (1, 2, 0)


def test_the_headline_counts_problems_and_says_how_many_fails_each_spawns(statuses):
    records = optiland_records()

    assert why_differ.headline(records) == (
        "4 problems → 12 Fails in 4 designs, and 1 Fail with no cause recorded"
    )
    assert why_differ.spawn_phrase(1, 3) == "1 problem → 3 Fails"
    assert why_differ.spawn_phrase(1, 1, 2) == "1 problem → 1 Fail, 2 Partials"
    problems = why_differ.problems_of(records)
    assert [(len(p.fails), len(p.partials)) for p in problems][:2] == [(7, 0), (3, 0)]
    assert not any(p.name == "No cause recorded" for p in problems)


def test_a_design_line_names_its_main_cause_and_how_many_more():
    records = [record("a", "fail", name="lens path") for _ in range(7)] + [
        record("a", "fail", name="fold"),
        record("a", "fail", name="seidel"),
    ]

    line = why_differ.design_cause_html(records, depth=2)

    assert "1 problem → 7 Fails: lens path" in line
    assert "2 more problems → 2 Fails" in line
    assert why_differ.design_cause_html([record("a", "partial", name="x")], depth=2) == ""


# ------------------------------------------------------------- the "Not working" box ---


def row(label, result="fail", what="differs by 1", note=""):
    return {"label": label, "result": result, "what": what, "note": note}


DESIGN = {
    "name": "lens",
    "not_working": [
        {
            "what": "RayCrafter: diffraction at 1 degree.",
            "cause": "Declined there; Zemax gives a number (raycrafter #440).",
            "ref": "raycrafter #440",
            "zemax_field": "own_fields/field_+1_deg",
            "rows": {"raycrafter": ["Strehl ratio", "MTF plot (one wavelength)", "RMS wavefront"]},
        },
        {"what": "Optiland: a note with no rows.", "cause": "Written by hand."},
    ],
}


def write_zemax_field(design_dir):
    folder = design_dir / "Zemax_reference_output" / "own_fields" / "field_+1_deg"
    folder.mkdir(parents=True)
    (folder / "zernike_standard.txt").write_text(
        "RMS (to chief)               :\t   16.19991308 waves\n"
        "RMS (to centroid)            :\t   16.11145649 waves\n",
        encoding="utf-8",
    )
    (folder / "spot.txt").write_text("RMS Spot Radius   :\t  1.44804066E+02 µm\n", "utf-8")


def test_one_problem_is_one_item_that_says_how_many_rows_it_fails(tmp_path):
    write_zemax_field(tmp_path)
    rows = {
        "RayCrafter": [
            row("Strehl ratio"),
            row("MTF plot (one wavelength)"),
            row("RMS wavefront", result="partial"),
            row("Ray fan", what="differs by 2"),  # no cause recorded: an item of its own
            row("Focal length", result="match"),
        ]
    }

    box = not_working_box.box_html(DESIGN, rows, design_dir=tmp_path)
    items = box.split("<li")[1:]

    assert box.count('class="problem"') == 1
    assert "1 problem → 2 Fails, 1 Partial" in items[0]
    assert "Strehl ratio" in items[0] and "MTF plot (one wavelength)" in items[0]
    assert "RMS wavefront (partial)" in items[0]
    assert "(raycrafter #440)" not in items[0].split('class="why"')[1]  # the name gives it
    # Zemax's own numbers come from its files, not from the prose
    assert "RMS wavefront 16.1 waves" in items[0] and "RMS spot 144.8 µm" in items[0]
    assert "Ray fan</a>, differs by 2" in items[1]
    assert "Focal length" not in box
    assert "<b>1 problem → 2 Fails; 1 Fail with no cause</b>" in box
    assert "Optiland: a note with no rows." in box  # written by hand, shown after the rows


def test_a_problem_that_only_makes_rows_partial_is_not_called_not_working():
    rows = {"RayCrafter": [row("Strehl ratio", result="partial")]}

    box = not_working_box.box_html(DESIGN, rows)

    assert "Not working on this page" not in box and "What does not match" in box
    assert "1 problem → 1 Partial" in box


def test_each_item_stays_under_the_note_length_limit(tmp_path):
    from evaluation_tools.note_length import long_blocks

    write_zemax_field(tmp_path)
    rows = {"RayCrafter": [row(f"Strehl ratio, field {n}") for n in range(3)]}
    design = {"name": "x", "not_working": [dict(DESIGN["not_working"][0], rows={})]}
    design["not_working"][0]["rows"] = {"raycrafter": [r["label"] for r in rows["RayCrafter"]]}

    box = not_working_box.box_html(design, rows, design_dir=tmp_path)

    assert "Strehl ratio (3 rows)" in box  # rows with the same short title are one link
    assert not long_blocks(box)
