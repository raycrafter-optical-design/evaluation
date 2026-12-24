"""A design's hand-written text must agree with its numbers (evaluation_tools/prose_check.py).

This is the check behind "hand-written page text goes stale" (next-steps review of 2026-12-04):
every number in a design's prose must be within rounding of a number the design holds, and no
sentence may quote a closed issue as open or "not located". Numbers that rightly come from
elsewhere are listed, with the reason, in prose_number_exceptions.json.
"""

import json
from pathlib import Path

import numpy as np
import pytest

from evaluation_tools.designs import DESIGN_KINDS, REPO_ROOT, design_folders
from evaluation_tools.prose_check import (
    closed_as_open,
    design_numbers,
    numbers_in,
    prose_of,
    unmatched_numbers,
    within_rounding,
)

HERE = Path(__file__).parent
EXCEPTIONS = json.loads((HERE / "prose_number_exceptions.json").read_text(encoding="utf-8"))
CLOSED = json.loads((HERE / "closed_issues.json").read_text(encoding="utf-8"))
CLOSED_ISSUES = {repo: set(CLOSED[repo]) for repo in ("raycrafter", "evaluation")}
DESIGNS = [folder for kind in DESIGN_KINDS for folder in design_folders(kind, REPO_ROOT)]


def skip_until_compared(design_dir: Path) -> None:
    """Skip a design made in RayCrafter whose export is new and not yet run in Zemax: it has no
    comparison and no page, so its text is checked again once Zemax has been run on it."""
    waiting = (design_dir / "superseded").is_dir() and not (
        design_dir / "raycrafter_analysis" / "zemax_comparison.json"
    ).exists()
    if waiting:
        pytest.skip("a new export waits for a Zemax run: no comparison, no page")


def test_a_number_is_within_its_rounding_of_one_in_the_pool():
    pool = np.sort(np.array([0.0023, 41.3, 0.12]))

    assert within_rounding("0.0023", pool)
    assert within_rounding("0.002", pool)  # 0.0023 rounded to one digit is 0.002
    assert within_rounding("41.3", pool)
    assert within_rounding("41", pool)
    assert not within_rounding("0.003", pool)
    assert not within_rounding("29.9", pool)


def test_a_number_may_be_in_another_unit_than_the_data():
    pool = np.array([0.012, 0.0413])  # a fraction, and mm

    assert within_rounding("41.3", pool)  # um
    assert within_rounding("1.2", pool)  # percent


def test_exponent_numbers_are_rounded_by_their_mantissa():
    pool = np.array([1.6e-6])

    assert within_rounding("2e-6", pool)
    assert not within_rounding("3e-6", pool)


def test_dates_issue_numbers_and_list_numbers_are_not_results():
    text = (
        '<p>See <a href="x">raycrafter #228</a>, issues 5 to 7, run 5, on 2026-12-04. '
        "<b>28.</b> Ignored surfaces are traced. RMS spot 12.5 µm.</p>"
    )

    assert numbers_in(text) == ["12.5"]


def test_an_exponent_that_ends_a_sentence_is_kept_whole():
    text = "<p>The slopes differ by 7.09e-4. Optiland refuses the file; 2e−6. Then 3. Next</p>"

    assert numbers_in(text) == ["7.09e-4", "2e-6"]


def test_a_number_nothing_holds_is_reported_with_its_text():
    pool = np.array([22.5, 23.9])
    texts = {"lede": "The spot is 23.9 against 22.5 um, 47.5 % off."}

    assert unmatched_numbers(texts, pool) == [("lede", "47.5")]


def test_a_closed_issue_called_not_located_is_reported():
    closed = {"raycrafter": {228}, "evaluation": set()}
    stale = {"cause": "Not located (raycrafter #228). The fan agrees."}
    fine = {"cause": "Not located (raycrafter #235). The fan agrees."}
    fixed = {"cause": "Fixed by raycrafter #228, which is closed."}

    assert closed_as_open(stale, closed) == [("cause", "Not located (raycrafter #228)")]
    assert closed_as_open(fine, closed) == []
    assert closed_as_open(fixed, closed) == []


@pytest.mark.parametrize("design_dir", DESIGNS, ids=lambda folder: folder.name)
def test_every_number_in_a_designs_text_is_in_its_data(design_dir):
    skip_until_compared(design_dir)
    allowed = EXCEPTIONS.get(design_dir.name, {})
    texts = prose_of(design_dir)
    unmatched = [
        (name, written)
        for name, written in unmatched_numbers(texts, design_numbers(design_dir))
        if written not in allowed
    ]

    assert not unmatched, (
        f"{design_dir.name}: numbers in the text that no analysis file or table cell holds "
        f"(stale, or add them with a reason to prose_number_exceptions.json): {unmatched}"
    )


@pytest.mark.parametrize("design_dir", DESIGNS, ids=lambda folder: folder.name)
def test_every_exception_is_still_used(design_dir):
    skip_until_compared(design_dir)
    texts = prose_of(design_dir)
    used = {written for _, written in unmatched_numbers(texts, design_numbers(design_dir))}
    stale = set(EXCEPTIONS.get(design_dir.name, {})) - used

    assert not stale, f"{design_dir.name}: exceptions no longer needed, remove them: {stale}"


@pytest.mark.parametrize("design_dir", DESIGNS, ids=lambda folder: folder.name)
def test_no_text_quotes_a_closed_issue_as_open(design_dir):
    flagged = closed_as_open(prose_of(design_dir), CLOSED_ISSUES)

    assert not flagged, (
        f"{design_dir.name}: a closed issue is called open or not located: {flagged}"
    )


def test_a_known_causes_issue_number_is_not_a_result(tmp_path):
    design = {"not_working": [{"what": "Spot.", "cause": "A bug (issue 48).", "issue": "48"}]}
    (tmp_path / "design.json").write_text(json.dumps(design), encoding="utf-8")
    assert all(numbers_in(text) == [] for text in prose_of(tmp_path).values())
