"""The "Upstream issues found" page, ``upstream/index.html``.

It lists every numbered problem of ``upstream/optiland_issues_found.md`` (its title, and the
evaluation issue that tracks it), with where it stands upstream. The status is from
``upstream/upstream_status.json`` and the upstream links from ``upstream/upstream_issues.json``:
both are committed data, so building the page makes no call to GitHub and posts nothing.

Statuses, in the page's order: planned (we have decided to fix it and are preparing the pull
request), unfiled (a draft is ready for the human coder), filed (an upstream issue or pull request
is open), accepted (a maintainer acknowledged it), merged (an upstream pull request fixing it is
merged, whether from our report or already there) and declined (we have decided not to file it; its
note says why).
"""

from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

from evaluation_tools import problem_names
from evaluation_tools.pages import site_frame
from evaluation_tools.pages.output import write_page

STATUSES = ("planned", "unfiled", "filed", "accepted", "merged", "declined")
STATUS_LABEL = {
    "planned": "Fix planned",
    "unfiled": "Unfiled",
    "filed": "Filed",
    "accepted": "Accepted",
    "merged": "PR merged",
    "declined": "Not filing",
}
STATUS_MEANING = {
    "planned": "we are preparing a pull request that fixes it",
    "unfiled": "a draft is ready; the human coder has not filed it",
    "filed": "an upstream issue or PR is open",
    "accepted": "a maintainer acknowledged the report",
    "merged": "an upstream PR is merged, from our report or already there",
    "declined": "we decided not to report it; the row says why",
}
RATINGS = ("low", "medium", "high")
# (value, label) of the sort menu; "number" is the order the page is written in.
SORT_OPTIONS = (
    ("number", "Problem number"),
    ("found", "Date found (most recent first)"),
    ("complexity", "Complexity (least complex first)"),
    ("importance", "Importance (most important first)"),
)
OVERVIEW = "overview"
DEFAULT_STATUS = "unfiled"
EVALUATION_REPOSITORY = "https://github.com/raycrafter-optical-design/evaluation"

LEDE = (
    "Every problem found in Optiland, and where it stands upstream. "
    "Nothing here is posted for us: a person files each report after searching upstream. "
    f'The full write-ups are in <a href="{EVALUATION_REPOSITORY}/blob/main/upstream/'
    'optiland_issues_found.md">optiland_issues_found.md</a>.'
)

ENTRY_PATTERN = re.compile(r"^## (\d+)\. (.+)$", re.M)
TRACKED_PATTERN = re.compile(r"\*\*Tracked in:\*\*\s*\[#(\d+)\]")


def clean_title(heading: str) -> str:
    """A heading without its trailing verdict (" — CONFIRMED ...") and without code marks."""
    return heading.split(" — ")[0].replace("`", "")


def parse_entries(markdown: str) -> list[dict]:
    """Each numbered entry of optiland_issues_found.md: ``number``, ``title`` and ``issue`` (the
    number of the evaluation issue that tracks it, or "")."""
    matches = list(ENTRY_PATTERN.finditer(markdown))
    entries = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
        tracked = TRACKED_PATTERN.search(markdown[match.end() : min(end, match.end() + 600)])
        entries.append(
            {
                "number": match.group(1),
                "title": clean_title(match.group(2)),
                "issue": tracked.group(1) if tracked else "",
            }
        )
    return sorted(entries, key=lambda entry: int(entry["number"]))


def collect(upstream_folder: Path) -> list[dict]:
    """The problems with their status, note, ratings and upstream links, overview entries left out.

    ``found`` (an ISO date), ``complexity`` and ``importance`` (each one of ``RATINGS``) are ""
    where ``upstream_status.json`` gives none.

    Raises
    ------
    ValueError
        If ``upstream_status.json`` gives a status that is not one of ``STATUSES``, a rating that
        is not one of ``RATINGS`` or a date that is not ISO, or names a problem that is not in the
        markdown file.
    """
    statuses = json.loads((upstream_folder / "upstream_status.json").read_text("utf-8"))["statuses"]
    links = json.loads((upstream_folder / "upstream_issues.json").read_text("utf-8"))["links"]
    entries = parse_entries((upstream_folder / "optiland_issues_found.md").read_text("utf-8"))
    unknown = set(statuses) - {entry["number"] for entry in entries}
    if unknown:
        raise ValueError(
            f"upstream_status.json names problems not in the markdown: {sorted(unknown)}"
        )
    problems = []
    for entry in entries:
        record = statuses.get(entry["number"], {"status": DEFAULT_STATUS, "note": ""})
        status = record["status"]
        if status == OVERVIEW:
            continue
        if status not in STATUSES:
            raise ValueError(f"problem {entry['number']}: unknown status {status!r}")
        for key in ("complexity", "importance"):
            if record.get(key) and record[key] not in RATINGS:
                raise ValueError(f"problem {entry['number']}: unknown {key} {record[key]!r}")
        if record.get("found"):
            date.fromisoformat(record["found"])
        problems.append(
            entry
            | {
                "status": status,
                "note": record.get("note", ""),
                "found": record.get("found", ""),
                "complexity": record.get("complexity", ""),
                "importance": record.get("importance", ""),
                "links": links.get(entry["number"], []),
            }
        )
    return problems


def tally(problems: list[dict]) -> dict[str, int]:
    """The number of problems at each status."""
    return {status: sum(1 for p in problems if p["status"] == status) for status in STATUSES}


def tally_html(problems: list[dict]) -> str:
    """A row of the counts, each with its chip and what the status means."""
    counts = tally(problems)
    items = "".join(
        f'<div><b>{counts[status]}</b><span><span class="chip {status}">'
        f"{STATUS_LABEL[status]}</span> {html.escape(STATUS_MEANING[status])}</span></div>"
        for status in STATUSES
    )
    return f'<div class="tally">{items}</div>'


def links_html(links: list[list[str]]) -> str:
    """The upstream links of a problem, as in the design pages' lists."""
    if not links:
        return "none"
    return ", ".join(f'<a href="{url}">{html.escape(label)}</a>' for label, url, _ in links)


def ratings_html(problem: dict) -> str:
    """The line under an unfiled problem saying what it is sorted by."""
    parts = []
    if problem["found"]:
        parts.append(f"Found {problem['found']}")
    for key in ("complexity", "importance"):
        if problem[key]:
            parts.append(f"{key} {problem[key]}")
    return f'<span class="src">{" · ".join(parts)}</span>' if parts else ""


def sort_keys_html(problem: dict) -> str:
    """The ``data-`` attributes ``sort.js`` orders an unfiled row by; ratings as 1 (low) to 3."""
    ranks = {
        key: RATINGS.index(problem[key]) + 1 if problem[key] else ""
        for key in ("complexity", "importance")
    }
    return (
        f' data-sortable data-number="{problem["number"]}" data-found="{problem["found"]}"'
        f' data-complexity="{ranks["complexity"]}" data-importance="{ranks["importance"]}"'
    )


def sort_menu_html() -> str:
    """The menu that reorders the unfiled rows; hidden until ``sort.js`` runs."""
    options = "".join(f'<option value="{value}">{label}</option>' for value, label in SORT_OPTIONS)
    return (
        '  <p class="sort-menu" hidden><label for="sort-unfiled">Sort unfiled issues by</label> '
        f'<select id="sort-unfiled">{options}</select></p>'
    )


def row_html(problem: dict) -> str:
    """One problem's row: number, its one name (``problem_names``, as every page names it) with
    the full title and its note under it, status chip, upstream links, our issue."""
    issue = problem["issue"]
    ours = f'<a href="{EVALUATION_REPOSITORY}/issues/{issue}">#{issue}</a>' if issue else ""
    anchor = f"{EVALUATION_REPOSITORY}/blob/main/upstream/optiland_issues_found.md"
    note = f'<span class="src">{html.escape(problem["note"])}</span>' if problem["note"] else ""
    status = problem["status"]
    unfiled = status == DEFAULT_STATUS
    if unfiled:
        note += ratings_html(problem)
    keys = sort_keys_html(problem) if unfiled else ""
    name = problem_names.name_of(f"problem {problem['number']}")
    title = f'<span class="src">{html.escape(problem["title"])}</span>'
    return (
        f'    <tr id="problem-{problem["number"]}"{keys}><td class="num">{problem["number"]}</td>'
        f'<td><a href="{anchor}">{html.escape(name)}</a>{title}{note}</td>'
        f'<td><span class="chip {status}">{STATUS_LABEL[status]}</span></td>'
        f"<td>{links_html(problem['links'])}</td><td>{ours}</td></tr>"
    )


def body_html(problems: list[dict]) -> str:
    """The tally and the table, in the order of ``STATUSES``: the fixes under way come first."""
    ordered = sorted(problems, key=lambda p: (STATUSES.index(p["status"]), int(p["number"])))
    rows = "\n".join(row_html(problem) for problem in ordered)
    return (
        '<section id="status">\n'
        f"{tally_html(problems)}\n"
        f"{sort_menu_html()}\n"
        '  <div class="scroll"><table class="status-table">\n'
        '  <thead><tr><th class="num">No.</th><th>Problem</th><th>Status</th>'
        "<th>Upstream</th><th>Our issue</th></tr></thead>\n  <tbody>\n"
        f"{rows}\n  </tbody></table></div>\n"
        '  <script src="sort.js"></script>\n</section>'
    )


def build_upstream_page(root: Path) -> Path:
    """Write ``upstream/index.html``; return its path."""
    problems = collect(root / "upstream")
    page = site_frame.render_page(
        key="upstream",
        depth=1,
        title="Upstream issues found: Optiland against Zemax",
        eyebrow="RayCrafter evaluation",
        heading="Upstream issues found",
        lede=LEDE,
        body=body_html(problems),
        date=date.today().isoformat(),
    )
    path = root / "upstream" / "index.html"
    write_page(path, page)
    return path
