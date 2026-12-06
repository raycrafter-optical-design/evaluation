"""The quantity and cause of a row that does not match, and the "Failures by cause" page."""

import pytest

from evaluation_tools import scoreboard
from evaluation_tools.build_summary import build_entries
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.failure_causes import (
    BLACKBOX,
    CONVENTION,
    DEFINITION,
    DISAGREES,
    ISSUE,
    NONE,
    QUANTITIES,
    SAMPLING,
    cause_of,
    issue_url,
    issues_in,
    quantity_of,
)
from evaluation_tools.pages import failures_page


@pytest.mark.parametrize(
    ("label", "quantity"),
    [
        ("RMS wavefront against field", "RMS wavefront"),
        ("Galvo scan: RMS spot", "RMS spot"),
        ("Strehl ratio, every field", "Strehl ratio"),
        ("Curved image, as in the file: MTF plot (one wavelength)", "MTF"),
        ("Per-ray OPD against Zemax's mode 1, all rays", "OPD, Zernike"),
        ("As authored: galvo scan: where the chief ray lands (x and y)", "Chief ray"),
        ("Evaluation plane, Zemax's image moved there: RMS spot against focus", "RMS spot"),
        ("Focal length and f-number", "Focal length, f-number"),
        ("Import of the vendor's file as authored", "File import"),
        ("Something new", "Other"),
    ],
)
def test_quantity_of_normalises_titles(label, quantity):
    assert quantity_of(label) == quantity
    assert quantity in QUANTITIES


@pytest.mark.parametrize(
    ("note", "cause", "issue"),
    [
        ("", NONE, ""),
        ("At RayCrafter's own frequencies", NONE, ""),
        ("Both numbers have the same plane removed (raycrafter #243)", NONE, ""),
        ("Zemax's own FFT and Huygens MTFs differ by up to 0.12", DISAGREES, ""),
        (
            "Zemax's own rays do not follow the pupil mapping (evaluation #86)",
            DISAGREES,
            "evaluation #86",
        ),
        (
            "RayCrafter's PSF conserves energy, Zemax's does not (raycrafter #236)",
            ISSUE,
            "raycrafter #236",
        ),
        ("Optiland gives no number (issue 2)", ISSUE, "problem 2"),
        ("No fold here, so not issue 24. The cause is not located", NONE, ""),
        ("Stopped rays (evaluation #72). Plane removed (raycrafter #243)", ISSUE, "evaluation #72"),
        ("A different meaning: piston and tilt are kept", DEFINITION, ""),
        ("Equal weights on hexapolar rings count the edge too much", SAMPLING, ""),
        ("The sign is opposite to Zemax's", CONVENTION, ""),
        ("ValueError: Unsupported Zemax surface type: blackbox", BLACKBOX, ""),
    ],
)
def test_cause_comes_only_from_the_note(note, cause, issue):
    assert cause_of({"label": "Some row", "note": note}) == (cause, issue)


def test_detail_after_the_mark_is_not_read():
    note = "At RayCrafter's own frequencies\n\nMore detail: see raycrafter #12 and sampling"
    assert cause_of({"label": "MTF", "note": note}) == (NONE, "")


def test_issues_in_lists_each_once_and_links_them():
    assert issues_in("raycrafter #5, evaluation #7, raycrafter #5, issue 24") == [
        "raycrafter #5",
        "evaluation #7",
        "problem 24",
    ]
    assert issue_url("raycrafter #5").endswith("/raycrafter/issues/5")
    assert issue_url("problem 24") == "upstream/index.html#problem-24"


def test_every_non_matching_row_appears_exactly_once():
    entries = build_entries(REPO_ROOT, write=False)
    all_scores = [scoreboard.design_scores(entry) for entry in entries]
    records = failures_page.collect(entries, REPO_ROOT)
    page = (REPO_ROOT / "failures" / "index.html").read_text(encoding="utf-8")
    for tool, _name in scoreboard.TOOLS:
        mine = [record for record in records if record["tool"] == tool]
        assert len(mine) == sum(len(s["tools"].get(tool, {}).get("rows", [])) for s in all_scores)
        for status in ("partial", "fail"):
            counted = sum(
                s["tools"].get(tool, {}).get("counts", {}).get(status, 0) for s in all_scores
            )
            assert sum(record["result"] == status for record in mine) == counted
        if mine:
            pane = page.split(f'id="tool-{tool}"')[1].split("</section>")[0]
            assert pane.count('<li><span class="chip') == len(mine)


def test_the_cause_table_adds_up():
    entries = build_entries(REPO_ROOT, write=False)
    records = failures_page.collect(entries, REPO_ROOT)
    table = failures_page.cause_quantity_counts(records)
    total = sum(cell[s] for row in table.values() for cell in row.values() for s in cell)
    assert total == sum(
        record["result"] != "unsure" for record in records
    )  # unsure is listed apart
