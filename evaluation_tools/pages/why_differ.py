"""Why Optiland and RayCrafter differ: counting problems, not rows (#225).

One problem can fail many rows: Optiland's ideal-lens path off axis fails seven rows on each of
three designs. Counting rows makes a tool with one such problem look far worse than it is, so
the landing page, the section pages and each design's "Not working" box lead with the
**problems** (the causes of ``failure_causes.cause_record``) and say how many rows each one
fails ("1 problem → 7 Fails"). The row counts stay, second.

What is computed here, from the records of ``failures_page.collect`` (one for each partial or
fail row, with its cause):

* ``problems_of``: the rows grouped by cause, the most Fails first;
* ``residual``: how many of a tool's Fails would remain if the problems reported were fixed.
  For Optiland a problem is **reported upstream** when its status in
  ``upstream/upstream_status.json`` is filed, accepted or merged (``REPORTED_STATUSES``): an
  issue or pull request exists in Optiland's tracker. For RayCrafter, a problem is reported when
  its cause is a RayCrafter issue of a kind that a fix in RayCrafter could remove
  (``FIXABLE_KINDS``: not a difference of definition, nor Zemax's own shortcut).

Nothing here changes a verdict or a count of rows.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field

from evaluation_tools import problem_names
from evaluation_tools.designs import FROM_ZEMAX

NO_CAUSE = "none"  # failure_causes.NONE (not imported: failure_causes imports pages.rows)
REPORTED_STATUSES = ("filed", "accepted", "merged")
FIXABLE_KINDS = ("optics", "file", "under investigation")
TOOL_NAMES = {"optiland": "Optiland", "raycrafter": "RayCrafter", "surrogate": "Surrogate"}


@dataclass
class Problem:
    """One cause and the rows of one tool (or of several) it accounts for.

    Attributes
    ----------
    name, issue, kind : str
        As ``failure_causes.Cause`` gives them.
    fails, partials : list of dict
        Its rows (records of ``failures_page.collect``).
    """

    name: str
    issue: str
    kind: str
    fails: list[dict] = field(default_factory=list)
    partials: list[dict] = field(default_factory=list)

    @property
    def designs(self) -> list[dict]:
        """The designs it touches, each ``{"design", "kind"}``, in order of first row."""
        seen: dict[str, dict] = {}
        for record in self.fails + self.partials:
            seen.setdefault(record["design"], {"design": record["design"], "kind": record["kind"]})
        return list(seen.values())


def scored(records: list[dict]) -> list[dict]:
    """The partial and fail rows (not those where Zemax is unsure, which are not failures)."""
    return [record for record in records if record["result"] in ("fail", "partial")]


def problems_of(records: list[dict]) -> list[Problem]:
    """The partial and fail rows grouped by cause, the most Fails first (then the most
    Partials, then by name). Rows with no cause recorded are left out (``unexplained``)."""
    groups: dict[tuple[str, str, str], Problem] = {}
    for record in scored(records):
        if record["cause"] == NO_CAUSE:
            continue
        key = (record["cause_name"], record["issue"], record["cause_kind"])
        problem = groups.setdefault(key, Problem(*key))
        (problem.fails if record["result"] == "fail" else problem.partials).append(record)
    return sorted(groups.values(), key=lambda p: (-len(p.fails), -len(p.partials), p.name.lower()))


def unexplained(records: list[dict]) -> list[dict]:
    """The Fails with no cause recorded."""
    return [r for r in scored(records) if r["result"] == "fail" and r["cause"] == NO_CAUSE]


def is_reported(problem: Problem, tool: str) -> bool:
    """Whether a problem is reported where it can be fixed (see the module docstring)."""
    if tool == "raycrafter":
        return problem.issue.startswith("raycrafter #") and problem.kind in FIXABLE_KINDS
    return (
        problem_names.is_problem(problem.issue)
        and problem_names.status_of(problem.issue) in REPORTED_STATUSES
    )


@dataclass
class Residual:
    """What would be left of a tool's Fails.

    Attributes
    ----------
    fails : int
        Its Fails.
    reported : int
        The problems reported (``is_reported``) that fail at least one row.
    remaining : int
        The Fails left if those were fixed.
    unfiled : int
        Optiland only: the numbered Optiland problems not yet filed that fail a row.
    remaining_if_filed : int
        The Fails left if those were fixed too.
    """

    fails: int
    reported: int
    remaining: int
    unfiled: int = 0
    remaining_if_filed: int = 0


def residual(records: list[dict], tool: str) -> Residual:
    """How many of a tool's Fails would remain if its reported problems were fixed.

    Parameters
    ----------
    records : list of dict
        One tool's records (``failures_page.collect``).
    tool : str
        "optiland" or "raycrafter" (``is_reported``).
    """
    failing = [p for p in problems_of(records) if p.fails]
    fails = sum(r["result"] == "fail" for r in scored(records))
    reported = [p for p in failing if is_reported(p, tool)]
    remaining = fails - sum(len(p.fails) for p in reported)
    unfiled = [
        p
        for p in failing
        if tool != "raycrafter" and problem_names.is_problem(p.issue) and p not in reported
    ]
    return Residual(
        fails,
        len(reported),
        remaining,
        len(unfiled),
        remaining - sum(len(p.fails) for p in unfiled),
    )


def plural(count: int, noun: str) -> str:
    """ "1 Fail", "3 Fails"."""
    return f"{count} {noun}{'' if count == 1 else 's'}"


def spawn_phrase(problems: int, fails: int, partials: int = 0) -> str:
    """ "1 problem → 3 Fails", with ", 1 Partial" where it fails no row but is partial in some,
    or as well."""
    rows = []
    if fails:
        rows.append(plural(fails, "Fail"))
    if partials:
        rows.append(plural(partials, "Partial"))
    return f"{plural(problems, 'problem')} → {', '.join(rows) or 'no Fail'}"


def rows_phrase(fails: int, partials: int = 0) -> str:
    """ "21 Fails", "7 Fails, 3 Partials": the rows of one problem, where the problem is given
    (a row of a table of problems)."""
    return spawn_phrase(1, fails, partials).split(" → ", 1)[1]


def residual_sentence(records: list[dict], tool: str) -> str:
    """The computed sentence under a tool's table, as HTML."""
    result = residual(records, tool)
    name = TOOL_NAMES[tool]
    where = (
        ("filed as a RayCrafter issue" if result.reported == 1 else "filed as RayCrafter issues")
        if tool == "raycrafter"
        else "reported upstream"
    )
    problems = "problem" if result.reported == 1 else "problems"
    verb = "was" if result.reported == 1 else "were"
    sentence = (
        f"If the {result.reported} {problems} {where} {verb} fixed, "
        f"<b>{result.remaining} of {name}'s {result.fails} Fails</b> would remain"
    )
    if result.unfiled:
        found = "problem" if result.unfiled == 1 else "problems"
        sentence += (
            f"; {result.remaining_if_filed} if the {result.unfiled} {found} found but not yet "
            "filed were fixed too"
        )
    return sentence + "."


def design_href(record: dict, depth: int) -> str:
    """The link to a record's design page from a page ``depth`` folders down."""
    path = f"designs/{record['kind']}/{record['design']}/HTML_summary/index.html"
    return "../" * depth + path


def cause_name_html(name: str, issue: str, depth: int, link_upstream: bool = True) -> str:
    """A cause's one name as HTML, linked: an Optiland problem or a named issue by
    ``problem_names.label_html``; a cause found by a note's rule that cites an issue as
    "rule (issue)"; a cause with no issue as its name.

    With ``link_upstream=False`` (the landing page, which sends readers to our Upstream issues
    page rather than to Optiland's tracker) an Optiland problem's tag links to its row there;
    every tag is a link either way.
    """
    if issue and problem_names.is_known(issue) and name == problem_names.name_of(issue):
        return problem_names.label_html(issue, depth, tag_to_row=not link_upstream)
    if issue:
        url = problem_names.tag_of(issue)[1] if problem_names.is_known(issue) else ""
        url = url or problem_names.github_url(issue)
        url = url if url.startswith("http") else "../" * depth + url
        return f'{html.escape(name)} (<a href="{html.escape(url)}">{html.escape(issue)}</a>)'
    return html.escape(name)


def upstream_cell(problem: Problem) -> str:
    """Where a problem stands, as a chip: an Optiland problem's upstream status (unfiled, filed,
    accepted, merged); else, neutral, the tracker that holds it ("RayCrafter", "our issue") or
    "no issue"."""
    status = problem_names.status_of(problem.issue) if problem.issue else ""
    if status:
        return f'<span class="chip {status}">{status}</span>'
    if problem.issue.startswith("raycrafter #"):
        holder = "RayCrafter"
    elif problem.issue.startswith("evaluation #"):
        holder = "our issue"
    else:
        holder = "no issue"
    return f'<span class="chip neutral">{holder}</span>'


def problem_row_html(problem: Problem, depth: int) -> str:
    """One row of a tool's table of problems."""
    designs = ", ".join(
        f'<a href="{html.escape(design_href(d, depth))}">{html.escape(d["design"])}</a>'
        for d in problem.designs
    )
    return (
        f"<tr><td>{cause_name_html(problem.name, problem.issue, depth, link_upstream=False)}</td>"
        f'<td><span class="kind">{html.escape(problem.kind)}</span></td>'
        f'<td class="spawn">{rows_phrase(len(problem.fails), len(problem.partials))}</td>'
        f'<td class="designs">{designs}</td><td>{upstream_cell(problem)}</td></tr>'
    )


def headline(records: list[dict]) -> str:
    """ "9 problems → 48 Fails in 11 designs", from the problems that fail a row; Fails with no
    cause are added as ", and 4 Fails with no cause recorded"."""
    failing = [p for p in problems_of(records) if p.fails]
    fails = sum(len(p.fails) for p in failing)
    designs = {r["design"] for r in scored(records) if r["result"] == "fail"}
    text = f"{spawn_phrase(len(failing), fails)} in {plural(len(designs), 'design')}"
    loose = unexplained(records)
    if loose:
        text += f", and {plural(len(loose), 'Fail')} with no cause recorded"
    return text if fails or loose else "no Fail"


def tool_table_html(records: list[dict], tool: str, depth: int, extra: str = "") -> str:
    """One tool's part of the panel: its headline, its problems that fail a row, a line for the
    problems that are only partial, and the residual sentence; then ``extra`` (HTML)."""
    problems = problems_of(records)
    failing = [p for p in problems if p.fails]
    partial_only = [p for p in problems if not p.fails]
    rows = "\n".join(problem_row_html(problem, depth) for problem in failing)
    loose = unexplained(records)
    if loose:
        rows += (
            f'\n<tr class="loose"><td>No cause recorded</td><td></td>'
            f'<td class="spawn">{plural(len(loose), "Fail")}</td><td></td><td></td></tr>'
        )
    partial_line = ""
    if partial_only:
        partial_rows = sum(len(p.partials) for p in partial_only)
        partial_line = (
            f'<p class="src">And {plural(len(partial_only), "problem")} that only '
            f"{'makes' if len(partial_only) == 1 else 'make'} rows Partial "
            f'({plural(partial_rows, "row")}): see <a href="{"../" * depth}failures/index.html">'
            "Failures by cause</a>.</p>"
        )
    return (
        f'<div class="why-tool"><h3>{TOOL_NAMES[tool]}: {headline(records)}</h3>'
        '<div class="scroll"><table class="why">'
        "<thead><tr><th>Problem</th><th>Kind</th><th>Rows</th><th>Designs</th>"
        f"<th>Upstream</th></tr></thead><tbody>\n{rows}\n</tbody></table></div>"
        f'<p class="residual">{residual_sentence(records, tool)}</p>{partial_line}{extra}</div>'
    )


# #225: why the two tools' counts differ, in under 400 characters.
WHY_PROSE = (
    "Both tools read the same Zemax files. RayCrafter is built on Optiland and developed "
    "against Zemax, so it carries fixes Optiland has not taken up yet. Most of Optiland's "
    "Fails come from a few problems, each failing several rows. A problem reading or writing "
    "the Zemax file is of kind <i>file</i>, not an optical error."
)

KINDS_NOTE = (
    "Kinds: <i>optics</i>, a wrong number, or none where Zemax gives one; <i>file</i>, "
    "reading or writing the Zemax file; <i>definition</i>, the quantity is measured "
    "differently; <i>zemax</i>, Zemax's own shortcut; <i>under investigation</i>, not located. "
    "Reported upstream: its status on Upstream issues is filed, accepted or merged; for "
    "RayCrafter, a RayCrafter issue that is not a definition or Zemax's shortcut."
)


def surrogate_line(records: list[dict], depth: int) -> str:
    """One line for the black-box surrogates in Optiland, kept apart from Optiland as released."""
    mine = [r for r in records if r["tool"] == "surrogate"]
    if not scored(mine):
        return ""
    names = "; ".join(
        cause_name_html(p.name, p.issue, depth, link_upstream=False)
        for p in problems_of(mine)
        if p.fails
    )
    return (
        f'<p class="why-note">Black boxes, through a surrogate in Optiland: {headline(mine)} '
        f"({names}). They are counted apart from Optiland as released; see "
        f'<a href="{"../" * depth}designs/blackbox/index.html">Black boxes</a>.</p>'
    )


def not_comparable_line(entries: list[dict], depth: int) -> str:
    """A line under RayCrafter's table: the designs made in Zemax where some of its rows leave a
    field out as too aberrated for a diffraction calculation in either program (the rows'
    ``not_comparable``, ``diffraction_rows.is_too_aberrated``), so that a reader knows these are
    not counted as Fails; "" where there are none."""
    found: dict[str, list[str]] = {}
    for entry in entries:
        if entry["kind"] != FROM_ZEMAX:
            continue
        for row in entry.get("raycrafter_rows", []):
            if row.get("not_comparable"):
                found.setdefault(entry["dir_name"], []).append(row["label"])
    if not found:
        return ""
    designs = ", ".join(
        f'<a href="{html.escape(design_href({"design": name, "kind": FROM_ZEMAX}, depth))}">'
        f"{html.escape(name)}</a>"
        for name in found
    )
    rows = sum(len(labels) for labels in found.values())
    return (
        f'<p class="src">Not counted as Fails: on {designs}, {plural(rows, "row")} of '
        "RayCrafter's are scored without a field too aberrated for a diffraction calculation in "
        "either program, which is not comparable ("
        '<a href="https://github.com/raycrafter-optical-design/raycrafter/issues/551">'
        "raycrafter #551</a>).</p>"
    )


def panel_html(records: list[dict], depth: int = 0, entries: list[dict] | None = None) -> str:
    """The landing page's panel "Why Optiland and RayCrafter differ", for the designs made in
    Zemax (the files both tools read): for each tool its problems, how many rows each fails,
    and what would remain if the reported ones were fixed.

    Parameters
    ----------
    records : list of dict
        Every record of ``failures_page.collect``.
    depth : int
        How many folders down the page is (0: the landing page).
    entries : list of dict, optional
        The built designs (``build_summary.build_entries``), for the RayCrafter rows that leave
        a field out as not comparable (``not_comparable_line``).
    """
    from_zemax = [r for r in records if r["kind"] == FROM_ZEMAX]
    extra = {"raycrafter": not_comparable_line(entries or [], depth)}
    tables = "".join(
        tool_table_html(
            [r for r in from_zemax if r["tool"] == tool], tool, depth, extra.get(tool, "")
        )
        for tool in ("optiland", "raycrafter")
        if scored([r for r in from_zemax if r["tool"] == tool])
    )
    return (
        '<section id="why-differ">\n  <h2>Why Optiland and RayCrafter differ</h2>\n'
        f"  <p>{WHY_PROSE} The tables are of the designs made in Zemax.</p>\n"
        f'{tables}\n  <p class="why-note">{KINDS_NOTE}</p>\n{surrogate_line(records, depth)}'
        "</section>"
    )


def design_cause_html(records: list[dict], depth: int) -> str:
    """The line under one tool's counts on a section page: its main cause, e.g. "1 problem →
    7 Fails: ideal-lens path off axis (optiland#1248)", and how many Fails other problems add.
    "" where the tool fails no row."""
    failing = [p for p in problems_of(records) if p.fails]
    loose = unexplained(records)
    if not failing and not loose:
        return ""
    if failing:
        main = failing[0]
        text = (
            f"{spawn_phrase(1, len(main.fails))}: {cause_name_html(main.name, main.issue, depth)}"
        )
        others = failing[1:]
        if others:
            extra = sum(len(p.fails) for p in others)
            text += f"; {plural(len(others), 'more problem')} → {plural(extra, 'Fail')}"
    else:
        text = ""
    if loose:
        text += ("; " if text else "") + f"{plural(len(loose), 'Fail')} with no cause recorded"
    return f'<span class="cause-line">{text}</span>'
