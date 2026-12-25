"""One visible name for each problem a page cites, whatever the text calls it (#225).

The same Optiland problem used to appear as "issue 3" or "problem 3" (its entry in
``upstream/optiland_issues_found.md``), "evaluation #12" (the evaluation issue that tracks it)
and "#1248" (upstream). Every page now shows it the same way: its short **name**, then the
**upstream issue** where one is filed, else the evaluation issue that tracks it, else the problem
number, e.g. "ideal lens: wrong optical path off axis (optiland#1248)". The name links to the
problem's row on the upstream page, the tag to GitHub.

Where the names come from:

* an Optiland problem: ``name`` and ``kind`` in ``upstream/upstream_status.json`` (``upstream``
  there, if given, is the upstream issue to show; else the first issue in
  ``upstream/upstream_issues.json``); the evaluation issue that tracks it is the entry's
  "Tracked in" line;
* any other cause (a RayCrafter or evaluation issue): ``failures/causes.json``.

In the text of ``design.json`` and of generated notes, "issue N" stays the machine reference.
``name_references`` rewrites each one on the finished page (``pages/output.write_page``), so a
page never shows the raw form. RayCrafter and evaluation issues that are not Optiland problems
keep their own one name ("raycrafter #409") in running text; where one is a cause (the failures
page, a design's causes) it is shown as ``label_html`` gives it.
"""

from __future__ import annotations

import html
import json
import re
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
OTHER_CAUSES_PATH = ROOT / "failures" / "causes.json"
OPTILAND_REPOSITORY = "https://github.com/optiland/optiland"
GITHUB = "https://github.com/raycrafter-optical-design"

# The kinds of cause (WP3 counts them): what sort of thing makes a row differ from Zemax.
KINDS = ("optics", "file", "definition", "zemax", "under investigation")

ENTRY_PATTERN = re.compile(r"^## (\d+)\. (.+)$", re.M)
TRACKED_PATTERN = re.compile(r"\*\*Tracked in:\*\*\s*\[#(\d+)\]")
UPSTREAM_ISSUE = re.compile(r"^#(\d+)$")


@cache
def problems() -> dict[str, dict]:
    """Every numbered Optiland problem: ``{number: {name, kind, tracked, links, upstream,
    status}}``.

    ``tracked`` is the number of the evaluation issue that tracks it ("" if none), ``links``
    its upstream links, ``upstream`` the upstream issue to name it by ("" if none is filed) and
    ``status`` where it stands upstream (``pages/upstream_page.STATUSES``; unfiled if
    ``upstream_status.json`` does not list it).
    """
    markdown = (UPSTREAM / "optiland_issues_found.md").read_text(encoding="utf-8")
    statuses = json.loads((UPSTREAM / "upstream_status.json").read_text("utf-8"))["statuses"]
    links = json.loads((UPSTREAM / "upstream_issues.json").read_text("utf-8"))["links"]
    matches = list(ENTRY_PATTERN.finditer(markdown))
    found = {}
    for index, match in enumerate(matches):
        number = match.group(1)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        tracked = TRACKED_PATTERN.search(markdown[match.end() : min(end, match.end() + 600)])
        record = statuses.get(number, {})
        own = links.get(number, [])
        first = next((label for label, *_ in own if UPSTREAM_ISSUE.match(label)), "")
        found[number] = {
            "name": record.get("name", match.group(2).split(" — ")[0].replace("`", "")),
            "kind": record.get("kind", ""),
            "tracked": tracked.group(1) if tracked else "",
            "links": own,
            "upstream": record.get("upstream", first),
            "status": record.get("status", "unfiled"),
        }
    return found


@cache
def other_causes() -> dict[str, dict]:
    """The named causes that are not Optiland problems, ``{reference: {name, kind}}``."""
    return json.loads(OTHER_CAUSES_PATH.read_text(encoding="utf-8"))["causes"]


@cache
def tracking() -> dict[str, str]:
    """``{evaluation issue number: problem number}`` for evaluation issues that track exactly
    one problem (some track several, and are left as they are)."""
    by_issue: dict[str, list[str]] = {}
    for number, problem in problems().items():
        if problem["tracked"]:
            by_issue.setdefault(problem["tracked"], []).append(number)
    return {issue: numbers[0] for issue, numbers in by_issue.items() if len(numbers) == 1}


def canonical(reference: str) -> str:
    """One spelling of a reference: "problem N" for an Optiland problem (written "issue N",
    "problem N", "N" or as the one evaluation issue that tracks it), else "raycrafter #N" or
    "evaluation #N" as given. Unknown forms come back stripped."""
    reference = reference.strip()
    bare = re.fullmatch(r"(?:issue |problem )?(\d+)", reference)
    if bare:
        return f"problem {bare.group(1)}"
    evaluation = re.fullmatch(r"evaluation #(\d+)", reference)
    if evaluation and evaluation.group(1) in tracking():
        return f"problem {tracking()[evaluation.group(1)]}"
    return reference


def is_problem(reference: str) -> bool:
    """Whether the reference is a numbered Optiland problem we know."""
    reference = canonical(reference)
    return reference.startswith("problem ") and reference.split()[1] in problems()


def is_known(reference: str) -> bool:
    """Whether the reference has a name: an Optiland problem or an entry of causes.json."""
    return is_problem(reference) or canonical(reference) in other_causes()


def name_of(reference: str) -> str:
    """The short visible name of a cause."""
    reference = canonical(reference)
    if is_problem(reference):
        return problems()[reference.split()[1]]["name"]
    return other_causes()[reference]["name"]


def kind_of(reference: str) -> str:
    """The kind of a cause (one of ``KINDS``), "" where none is recorded."""
    reference = canonical(reference)
    if is_problem(reference):
        return problems()[reference.split()[1]]["kind"]
    return other_causes().get(reference, {}).get("kind", "")


def status_of(reference: str) -> str:
    """Where an Optiland problem stands upstream (``upstream/upstream_status.json``): unfiled,
    filed, accepted or merged; "" for a reference that is not an Optiland problem."""
    reference = canonical(reference)
    if not is_problem(reference):
        return ""
    return problems()[reference.split()[1]]["status"]


def github_url(reference: str) -> str:
    """The GitHub page of "raycrafter #N" or "evaluation #N"."""
    repository, number = reference.split(" #")
    return f"{GITHUB}/{repository}/issues/{number}"


def tag_of(reference: str) -> tuple[str, str]:
    """What a cause is named by after its name, and where that links: the upstream issue of a
    problem ("optiland#1248"), else the evaluation issue that tracks it, else nothing (the name
    alone, linked to the problem's row on the upstream page, a link relative to the repository
    root); a RayCrafter or evaluation issue as itself."""
    reference = canonical(reference)
    if not is_problem(reference):
        return reference, github_url(reference)
    number = reference.split()[1]
    problem = problems()[number]
    if problem["upstream"]:
        upstream = problem["upstream"].lstrip("#")
        return f"optiland#{upstream}", f"{OPTILAND_REPOSITORY}/issues/{upstream}"
    if problem["tracked"]:
        return f"evaluation #{problem['tracked']}", github_url(f"evaluation #{problem['tracked']}")
    return "", f"upstream/index.html#problem-{number}"


def label_text(reference: str) -> str:
    """The plain-text label: "name (tag)", or the name alone where there is no tag."""
    tag = tag_of(reference)[0]
    return f"{name_of(reference)} ({tag})" if tag else name_of(reference)


def _relative(url: str, depth: int) -> str:
    """A link relative to the repository root, made relative to a page ``depth`` folders down."""
    return url if url.startswith("http") else "../" * depth + url


def label_html(
    reference: str, depth: int = 0, in_parentheses: bool = False, tag_to_row: bool = False
) -> str:
    """The label as HTML: the name (linked to the problem's row on the upstream page, for an
    Optiland problem) and the tag (linked to GitHub). Inside parentheses it reads "name, tag"
    so that the brackets do not nest; else "name (tag)".

    With ``tag_to_row`` an Optiland problem's tag links to its row on our upstream page too,
    not to GitHub (the landing page links no Optiland issue directly). The tag is a link either
    way, so ``name_references`` never names it a second time.
    """
    reference = canonical(reference)
    tag, url = tag_of(reference)
    name = html.escape(name_of(reference))
    if is_problem(reference):
        row = f"upstream/index.html#problem-{reference.split()[1]}"
        name = f'<a href="{html.escape(_relative(row, depth))}">{name}</a>'
        if tag_to_row:
            url = row
    if not tag:
        return name
    # class "ref": a label already made is not made again (``LINK_REFERENCE`` needs a bare <a>)
    tag_link = f'<a class="ref" href="{html.escape(_relative(url, depth))}">{html.escape(tag)}</a>'
    return f"{name}, {tag_link}" if in_parentheses else f"{name} ({tag_link})"


def tag_html(reference: str, depth: int) -> str:
    """The tag of a problem alone, linked ("optiland#1248"); its name, linked, where it has no
    tag."""
    reference = canonical(reference)
    tag, url = tag_of(reference)
    if not tag:
        return label_html(reference, depth)
    return f'<a class="ref" href="{html.escape(_relative(url, depth))}">{html.escape(tag)}</a>'


def _follows_its_name(context: str, reference: str) -> bool:
    """Whether the bracket a reference opens or sits in comes straight after the problem's own
    name ("exit pupil at the image (issue 30)"), so that naming it again would double it."""
    opening = context.rfind("(")
    if opening < 0:
        return False
    return context[:opening].rstrip().lower().endswith(name_of(reference).lower())


# A reference to an Optiland problem in running text: "issue 3", "problem 3", "issues 16 and
# 38", "evaluation #12" (where #12 tracks one problem).
TEXT_REFERENCE = re.compile(
    r"\b(?:issues|problems) (\d+) and (\d+)\b|\b(?:issue|problem) (\d+)\b|\bevaluation #(\d+)\b"
)
LINK_REFERENCE = re.compile(r'<a href="[^"]*">((?:issue|problem) \d+|evaluation #\d+)</a>')
SKIPPED_ELEMENTS = ("script", "style", "title", "code", "a")


def _open_parentheses(text: str) -> bool:
    """Whether ``text`` (what precedes a reference in its sentence) leaves a bracket open."""
    return text.count("(") > text.count(")")


def _name_in_text(text: str, before: str, depth: int) -> str:
    """One run of text with its problem references named; ``before`` is the text that precedes
    it in the same element, to tell whether a reference sits inside brackets."""

    def replace(match: re.Match) -> str:
        context = before + text[: match.start()]
        inside = _open_parentheses(context)
        if match.group(1):
            first, second = f"problem {match.group(1)}", f"problem {match.group(2)}"
            if not (is_problem(first) and is_problem(second)):
                return match.group(0)
            return f"{label_html(first, depth, True)}; {label_html(second, depth, True)}"
        reference = canonical(f"problem {match.group(3)}" if match.group(3) else match.group(0))
        if not is_problem(reference):
            return match.group(0)
        if inside and _follows_its_name(context, reference):
            return tag_html(reference, depth)  # the text already gives the name: never twice
        return label_html(reference, depth, inside)

    return TEXT_REFERENCE.sub(replace, text)


def name_references(page: str, depth: int) -> str:
    """``page`` with every reference to an Optiland problem shown by its one name.

    A link whose whole text is such a reference (``<a href=...>evaluation #12</a>``) is replaced
    by the label; references in plain text are named where they stand; text inside links,
    code, scripts, styles and the title is left alone. Two references to the same problem in
    one bracket ("issue 35, evaluation #81") are shown once.
    """

    def replace_link(match: re.Match) -> str:
        reference = canonical(match.group(1))
        return label_html(reference, depth) if is_problem(reference) else match.group(0)

    page = LINK_REFERENCE.sub(replace_link, page)
    parts = re.split(r"(<[^>]+>)", page)
    skipping: list[str] = []
    before = ""
    for index, part in enumerate(parts):
        if part.startswith("<"):
            tag = re.match(r"</?\s*([a-zA-Z0-9]+)", part)
            name = tag.group(1).lower() if tag else ""
            if name in SKIPPED_ELEMENTS and not part.endswith("/>"):
                if part.startswith("</"):
                    if skipping and skipping[-1] == name:
                        skipping.pop()
                else:
                    skipping.append(name)
            if name in ("p", "li", "td", "th", "div", "figcaption", "summary", "br"):
                before = ""
            continue
        if not skipping:
            parts[index] = _name_in_text(part, before, depth)
        before += part
    return _drop_repeats("".join(parts))


def _drop_repeats(page: str) -> str:
    """ "(label, tag; label, tag)" where both are the same problem becomes one label."""
    pattern = re.compile(
        r"(<a href=\"[^\"]*#problem-(\d+)\">[^<]*</a>, <a [^>]*>[^<]*</a>)"
        r"(?:, |; )<a href=\"[^\"]*#problem-\2\">[^<]*</a>, <a [^>]*>[^<]*</a>"
    )
    return pattern.sub(r"\1", page)
