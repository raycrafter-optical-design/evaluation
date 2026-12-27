"""Every row that does not match Zemax has a cause, and every Fail one its design's page records
(#225): ``failure_causes.recorded_causes`` and ``cause_record`` on the committed designs, and on
small synthetic ones."""

import json
from pathlib import Path

import pytest

from evaluation_tools import scoreboard
from evaluation_tools.build_summary import build_entries
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.failure_causes import (
    KINDS,
    NONE,
    RECORDED,
    Cause,
    cause_record,
    recorded_causes,
)

EXCEPTIONS_PATH = Path(__file__).with_name("fail_cause_exceptions.json")
ROWS_OF = {"optiland": "rows", "surrogate": "rows", "raycrafter": "raycrafter_rows"}


@pytest.fixture(scope="module")
def entries() -> list[dict]:
    """Every design's landing-page entry, read without writing a page."""
    return build_entries(REPO_ROOT, write=False)


def key_of(tool: str, entry: dict, label: str) -> str:
    """A row's key, as ``verdict_rows.json`` writes it."""
    return f"{tool}|{entry['kind']}/{entry['dir_name']}|{label}"


def uncaused_rows(entries: list[dict]) -> dict[str, str]:
    """Rows without the cause they need: a Fail with no recorded cause, or a Partial with none
    at all, ``{key: result}``."""
    missing = {}
    for entry in entries:
        recorded = recorded_causes(entry["design"])
        for tool, scored in scoreboard.design_scores(entry)["tools"].items():
            for row in scored["rows"]:
                if row["result"] == "unsure":  # Zemax cannot referee it: not a failure (#160)
                    continue
                cause = cause_record(row, tool, recorded)
                if (row["result"] == "fail" and cause.key != RECORDED) or cause.key == NONE:
                    missing[key_of(tool, entry, row["label"])] = row["result"]
    return missing


def test_every_fail_has_a_recorded_cause_and_every_partial_a_cause(entries):
    exceptions = json.loads(EXCEPTIONS_PATH.read_text(encoding="utf-8"))["exceptions"]
    missing = uncaused_rows(entries)
    unexplained = sorted(set(missing) - set(exceptions))
    assert not unexplained, (
        "These rows have no cause. Name each in its design.json (not_working[].rows) with an "
        "issue, a ref (the open issue that investigates it, e.g. evaluation #263) or a name and "
        "kind; never guess one:\n" + "\n".join(f"{missing[k]}: {k}" for k in unexplained)
    )
    stale = sorted(set(exceptions) - set(missing))
    assert not stale, "Now caused or gone; remove from fail_cause_exceptions.json:\n" + "\n".join(
        stale
    )
    assert all(reason.strip() for reason in exceptions.values())


def test_every_recorded_row_is_a_row_of_its_design(entries):
    unknown = []
    for entry in entries:
        titles = {
            tool: {row["label"] for row in entry.get(rows, [])} for tool, rows in ROWS_OF.items()
        }
        for tool, label in recorded_causes(entry["design"]):
            if label not in titles[tool]:
                unknown.append(f"{entry['dir_name']}: {tool} row {label!r}")
    assert not unknown, "not_working names rows the page does not have:\n" + "\n".join(unknown)


def test_no_page_records_a_cause_for_a_row_that_matches(entries):
    outdated = []
    for entry in entries:
        for tool, label in recorded_causes(entry["design"]):
            results = {row["label"]: row["result"] for row in entry.get(ROWS_OF[tool], [])}
            if results.get(label) == "match":
                outdated.append(f"{entry['dir_name']}: {tool} row {label!r}")
    assert not outdated, (
        "These rows match now. Take them out of not_working, and re-read the page's lede:\n"
        + "\n".join(outdated)
    )


def test_every_cause_of_a_row_has_a_kind(entries):
    for entry in entries:
        recorded = recorded_causes(entry["design"])
        for tool, scored in scoreboard.design_scores(entry)["tools"].items():
            for row in scored["rows"]:
                cause = cause_record(row, tool, recorded)
                if cause.key != NONE:
                    assert cause.kind in KINDS, (entry["dir_name"], row["label"], cause)


def design(*items: dict) -> dict:
    """A synthetic design.json with these not_working entries."""
    return {"name": "synthetic", "not_working": list(items)}


def test_a_record_names_its_rows_for_each_tool():
    recorded = recorded_causes(
        design(
            {"what": "w", "cause": "c", "issue": "3", "rows": {"optiland": ["OPD of every ray"]}},
            {"what": "w", "cause": "c", "ref": "raycrafter #440", "rows": {"raycrafter": ["MTF"]}},
            {
                "what": "w",
                "cause": "c",
                "name": "Zemax's own",
                "kind": "zemax",
                "rows": {"raycrafter": ["Focal length"]},
            },
            {"what": "w", "cause": "no rows: prose only", "issue": "8"},
        )
    )
    assert recorded[("optiland", "OPD of every ray")].issue == "problem 3"
    assert recorded[("optiland", "OPD of every ray")].kind == "optics"
    assert recorded[("raycrafter", "MTF")] == Cause(
        RECORDED, "raycrafter #440", "optics", "no MTF or Strehl where the wavefront is too steep"
    )
    assert recorded[("raycrafter", "Focal length")].issue == ""
    assert len(recorded) == 3


def test_the_record_comes_before_the_note_and_the_surrogate_reads_optiland():
    recorded = recorded_causes(
        design({"what": "w", "cause": "c", "issue": "45", "rows": {"optiland": ["Seidel"]}})
    )
    row = {"label": "Seidel", "note": "Zemax prints six decimals"}  # a note rule: sampling
    assert cause_record(row, "surrogate", recorded).issue == "problem 45"
    assert cause_record(row, "optiland", {}).key == "sampling"
    assert cause_record({"label": "Other", "note": ""}, "optiland", recorded).key == NONE


def test_an_evaluation_issue_that_tracks_a_problem_is_that_problem():
    recorded = recorded_causes(
        design({"what": "w", "cause": "c", "ref": "evaluation #81", "rows": {"optiland": ["R"]}})
    )
    assert recorded[("optiland", "R")].issue == "problem 35"


@pytest.mark.parametrize(
    ("item", "message"),
    [
        ({"rows": {"optiland": ["R"]}}, "no issue, ref"),
        ({"ref": "raycrafter #1", "rows": {"optiland": ["R"]}}, "no name and kind"),
        ({"name": "n", "kind": "bad luck", "rows": {"optiland": ["R"]}}, "is not one of"),
    ],
)
def test_a_record_without_a_known_cause_is_refused(item, message):
    with pytest.raises(ValueError, match=message):
        recorded_causes(design(item))


def test_a_row_named_twice_is_refused():
    item = {"issue": "3", "rows": {"optiland": ["R"]}}
    with pytest.raises(ValueError, match="a second time"):
        recorded_causes(design(item, item))
