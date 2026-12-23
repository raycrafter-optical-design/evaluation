"""One visible name for each problem (#225): ``problem_names`` on the committed upstream data, and
on the built pages."""

import html
import json
import re

import pytest

from evaluation_tools import problem_names
from evaluation_tools.designs import REPO_ROOT
from evaluation_tools.problem_names import (
    KINDS,
    canonical,
    label_html,
    label_text,
    name_references,
)


@pytest.mark.parametrize(
    ("reference", "expected"),
    [
        ("issue 3", "problem 3"),
        ("problem 3", "problem 3"),
        ("3", "problem 3"),
        ("evaluation #12", "problem 3"),  # tracks problem 3 alone
        ("evaluation #81", "problem 35"),
        ("evaluation #24", "evaluation #24"),  # tracks problems 9 and 10: left as it is
        ("raycrafter #409", "raycrafter #409"),
    ],
)
def test_every_spelling_of_a_problem_is_one_reference(reference, expected):
    assert canonical(reference) == expected


def test_every_problem_and_every_other_cause_has_a_name_and_a_kind():
    statuses = json.loads((REPO_ROOT / "upstream" / "upstream_status.json").read_text("utf-8"))
    for number, problem in problem_names.problems().items():
        if statuses["statuses"].get(number, {}).get("status") == "overview":
            continue
        assert problem["name"] and len(problem["name"]) <= 40, number
        assert problem["kind"] in KINDS, number
    for reference, cause in problem_names.other_causes().items():
        assert cause["name"] and cause["kind"] in KINDS, reference
        assert re.fullmatch(r"(raycrafter|evaluation) #\d+", reference)
        assert not problem_names.is_problem(reference), f"{reference} is a problem: name it there"


def test_a_label_is_the_name_then_the_upstream_issue():
    assert label_text("issue 3") == f"{problem_names.name_of('problem 3')} (optiland#1248)"
    assert label_text("problem 35") == f"{problem_names.name_of('problem 35')} (evaluation #81)"
    linked = label_html("problem 3", depth=2)
    assert 'href="../../upstream/index.html#problem-3"' in linked
    assert 'class="ref" href="https://github.com/optiland/optiland/issues/1248"' in linked
    assert label_html("problem 3", in_parentheses=True).count("(") == 0


def test_references_in_running_text_are_named_and_nothing_else_is():
    page = (
        "<p>Wrong off axis (issue 3). Read since 0.7.0 (issues 16 and 38).</p>"
        "<p>Its field solve (issue 35, evaluation #81) and issue 999.</p>"
        '<code>issue 3</code><a href="https://example.org">evaluation #81</a>'
        '<p>raycrafter #409 and <a href="x">see issue 3</a></p>'
    )
    named = name_references(page, depth=1)
    text = html.unescape(re.sub(r"<[^>]+>", "", named))
    name_3 = problem_names.name_of("problem 3")
    assert f"Wrong off axis ({name_3}, optiland#1248)." in text
    assert text.count(problem_names.name_of("problem 35")) == 2  # the bracket's pair shown once
    assert "issue 999" in text  # not a problem we know
    assert "<code>issue 3</code>" in named and "see issue 3</a>" in named
    assert "raycrafter #409" in text
    assert "(issue" not in text
    assert name_references(named, depth=1) == named  # a page named twice is unchanged


def test_no_built_page_shows_a_problem_by_its_number():
    pages = [REPO_ROOT / "index.html", REPO_ROOT / "failures" / "index.html"]
    pages += sorted(REPO_ROOT.glob("designs/*/*/HTML_summary/index.html"))
    tracked = "|".join(problem_names.tracking())
    raw = re.compile(rf"\b(?:issues?|problems?) \d+\b|\bevaluation #(?:{tracked})\b")
    shown = []
    for page in pages:
        if not page.exists():
            continue
        text = page.read_text(encoding="utf-8")
        text = re.sub(r"<(script|style|code|title)\b.*?</\1>", " ", text, flags=re.S)
        text = re.sub(r'<a class="ref"[^>]*>.*?</a>', " ", text)  # a label's own tag
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        shown += [f"{page.relative_to(REPO_ROOT)}: {m.group(0)}" for m in raw.finditer(text)]
    assert not shown, "\n".join(shown)


def test_a_name_already_written_before_its_reference_is_not_given_again():
    # "exit pupil at the image (issue 30)": the note's own words are the problem's name
    name = problem_names.name_of("problem 30")
    named = name_references(f"<p>Wrong, {name} (issue 30); see above.</p>", depth=0)
    text = html.unescape(re.sub(r"<[^>]+>", "", named))
    assert text.count(name) == 1
    assert problem_names.tag_of("problem 30")[0] in text
    # a label whose tag links to our upstream page is left as it is
    label = label_html("problem 35", depth=0, tag_to_row=True)
    assert 'href="upstream/index.html#problem-35">evaluation #81' in label
    assert name_references(f"<p>{label}</p>", depth=0) == f"<p>{label}</p>"


def test_no_built_page_follows_a_name_with_itself():
    pages = [
        REPO_ROOT / "index.html",
        REPO_ROOT / "failures" / "index.html",
        REPO_ROOT / "upstream" / "index.html",
        *sorted(REPO_ROOT.glob("designs/*/index.html")),
        *sorted(REPO_ROOT.glob("designs/*/*/HTML_summary/index.html")),
    ]
    names = {problem["name"] for problem in problem_names.problems().values()}
    names |= {cause["name"] for cause in problem_names.other_causes().values()}
    doubled = []
    for page in pages:
        if not page.exists():
            continue
        text = html.unescape(re.sub(r"<[^>]+>", "", page.read_text(encoding="utf-8")))
        text = re.sub(r"\s+", " ", text)
        doubled += [
            f"{page.relative_to(REPO_ROOT)}: {name}"
            for name in names
            if f"{name} ({name}," in text or f"{name} ({name})" in text
        ]
    assert not doubled, "\n".join(doubled)
