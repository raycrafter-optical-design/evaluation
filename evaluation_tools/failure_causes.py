"""What a row that does not match is a row of, and what it is due to.

Every partial or fail row gets two labels, for the "Failures by cause" page
(``pages/failures_page.py``):

* its **quantity** (RMS wavefront, Strehl ratio, MTF, ...), normalised from the row's title
  (``quantity_of``);
* its **cause** (``cause_record``), from, in this order:

  1. the design's own record: each entry of ``not_working`` in its ``design.json`` may name the
     rows it explains, ``"rows": {"optiland": ["OPD of every ray", ...], "raycrafter": [...]}``
     (exact row titles; on a black-box page "optiland" is the surrogate), and its cause:
     ``"issue": "3"`` (an Optiland problem), or ``"ref": "raycrafter #440"`` (an issue named in
     ``failures/causes.json``), or, for a cause with no issue, ``"name"`` and ``"kind"``;
  2. failing that, what the row's note already says (``cause_of``): an issue it links, Zemax
     disagreeing with itself, a definition or convention it names, and so on.

  A row with neither is "no cause recorded". No cause is guessed: where the evidence names
  none, the row is given the open issue that investigates it, or left unrecorded.

Each cause has a **kind** (``KINDS``), so that problems can be counted by sort:

* ``optics``: the trace or an analysis gives a wrong number, or none where Zemax gives one;
* ``file``: reading or writing a Zemax file (a refusal, an ignored keyword, a wrong glass);
* ``definition``: the two programs, or our comparison, measure the quantity differently;
* ``zemax``: Zemax's own shortcut, sampling or disagreement with itself;
* ``under investigation``: not located; the issue named is the open investigation.

An Optiland problem's name and kind are in ``upstream/upstream_status.json``, any other issue's in
``failures/causes.json`` (both read by ``problem_names.py``). The note rules are ordered tables of
patterns, first match wins, so that each row is in exactly one group. Nothing here changes a
verdict.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from evaluation_tools import problem_names
from evaluation_tools.pages.rows import summary_of

# ---------------------------------------------------------------------------- quantities ---
# (pattern on the row's title, quantity), first match wins; "Other" if none does.
QUANTITY_RULES: list[tuple[str, str]] = [
    (r"Import of the vendor", "File import"),
    (r"Strehl", "Strehl ratio"),
    (r"\bMTF\b", "MTF"),
    (r"OPD|Zernike|Wavefront, PSF", "OPD, Zernike"),
    (r"[Ww]avefront", "RMS wavefront"),
    (r"RMS spot", "RMS spot"),
    (r"[Cc]hief ray", "Chief ray"),
    (r"Ray fan", "Ray fan"),
    (r"Focal length", "Focal length, f-number"),
    (r"[Dd]istortion", "Distortion"),
    (r"[Ff]ield curvature", "Field curvature"),
    (r"Angular magnification|[Dd]ivergence", "Afocal angles"),
    (r"Seidel", "Seidel"),
    (r"Refractive index", "Glass index"),
    (r"Rays at the image|Ray directions|Largest ray radius|stopped|Position of every", "Ray trace"),
]
OTHER_QUANTITY = "Other"
QUANTITIES = [name for name in dict.fromkeys(q for _p, q in QUANTITY_RULES)] + [OTHER_QUANTITY]


def quantity_of(label: str) -> str:
    """The quantity a row is of, from its title (``QUANTITIES``)."""
    for pattern, quantity in QUANTITY_RULES:
        if re.search(pattern, label):
            return quantity
    return OTHER_QUANTITY


# ------------------------------------------------------------------------------ causes ---
DISAGREES = "zemax_disagrees"
ISSUE = "linked_issue"
DEFINITION = "definition"
SAMPLING = "sampling"
CONVENTION = "convention"
BLACKBOX = "blackbox"
LINEAR_MAPPING = "zemax_linear_mapping"
RECORDED = "recorded"
NONE = "none"
KINDS = problem_names.KINDS

# key: (title on the page, one-line meaning). In the order the page shows them.
CAUSES: dict[str, tuple[str, str]] = {
    LINEAR_MAPPING: (
        "Zemax's FFT MTF: linear pupil mapping",
        "Zemax's FFT MTF takes a straight-line shortcut for ray directions across the pupil; "
        "RayCrafter uses the real directions (evaluation #141)",
    ),
    DISAGREES: ("Zemax disagrees with itself", "Zemax's own numbers for it differ"),
    ISSUE: ("Linked issue", "the row's note cites an issue"),
    DEFINITION: ("Definition or data differ", "the two programs define it differently"),
    SAMPLING: ("Sampling or precision", "sampling, weighting or printed precision"),
    CONVENTION: ("Sign or convention", "signs, axes or units differ"),
    BLACKBOX: ("Black box or surrogate", "Zemax's lens cannot be read"),
    RECORDED: ("Recorded on the design's page", "design.json's not_working names the row"),
    NONE: ("No cause recorded", "the note names no cause"),
}

# The groups of the page's figures: each kind of cause, then the rows with none.
GROUPS: dict[str, str] = {
    "optics": "Optics: a wrong number",
    "file": "File: reading or writing",
    "under investigation": "Under investigation",
    "definition": "Defined differently",
    "zemax": "Zemax's own shortcut or spread",
    NONE: "No cause recorded",
}

# The kind of each cause read from a note's wording (one named by an issue takes the issue's).
KIND_OF_RULE = {
    LINEAR_MAPPING: "zemax",
    DISAGREES: "zemax",
    BLACKBOX: "file",
    DEFINITION: "definition",
    SAMPLING: "zemax",
    CONVENTION: "definition",
}

# Text rules on a row's short note (what the page shows; never the collapsed detail), first match
# wins, in this order. Each is a phrase the notes already use for that cause.
TEXT_RULES: list[tuple[str, str]] = [
    (LINEAR_MAPPING, r"linear pupil mapping"),
    (DISAGREES, r"Zemax against itself|differ by (?:more than|up to)|pupil mapping|no trusted"),
    (BLACKBOX, r"black[- ]?box|surrogate|vendor's file"),
    (
        DEFINITION,
        r"different meaning|Working F/#|Image Space F/#|its own way|paraxial pupils|"
        r"which is an angle|counts the rays|data for .* differ|taken over different rays",
    ),
    (SAMPLING, r"sampling|hexapolar|quadrature|decimals"),
    (CONVENTION, r"sign is opposite|signs may|reversed after|taken as degrees|global axes"),
]

# Issues that a note cites as context, not as the cause of the difference.
CONTEXT_ISSUES = {
    "raycrafter #243",  # the plane (piston, tilt) removed from both wavefronts
    "raycrafter #551",  # a field too aberrated to compare (diffraction_rows.is_too_aberrated)
}

ISSUE_PATTERN = re.compile(r"\b(raycrafter|evaluation) #(\d+)|(?<!not )\bissue (\d+)")


def issues_in(note: str) -> list[str]:
    """The issues a note cites, in order, as "raycrafter #N", "evaluation #N" or "problem N"
    (a numbered Optiland problem of ``upstream/optiland_issues_found.md``, written there as
    "issue N", or cited by the one evaluation issue that tracks it), without those that are
    context only (``CONTEXT_ISSUES``)."""
    found = []
    for match in ISSUE_PATTERN.finditer(note):
        name = f"{match[1]} #{match[2]}" if match[1] else f"problem {match[3]}"
        name = problem_names.canonical(name)  # "evaluation #81" is problem 35
        if name not in CONTEXT_ISSUES and name not in found:
            found.append(name)
    return found


def issue_url(issue: str) -> str:
    """Where a cited issue is: the GitHub issue, or the Optiland problem on the upstream page
    (relative to the repository root)."""
    if issue.startswith("problem "):
        return f"upstream/index.html#problem-{issue.split()[1]}"
    repository, number = issue.split(" #")
    return f"https://github.com/raycrafter-optical-design/{repository}/issues/{number}"


def cause_of(row: dict) -> tuple[str, str]:
    """The cause of a row that does not match, and its issue.

    Parameters
    ----------
    row : dict
        A verdict row (``comparison.verdicts``): ``label`` and, where it has one, ``note``.

    Returns
    -------
    tuple of (str, str)
        The key of ``CAUSES``, and the issue the note cites first ("" if it cites none). Zemax's
        linear pupil mapping, Zemax disagreeing with itself and a black box come before an
        issue; an issue before the wording rules; ``NONE`` where the note names nothing.
    """
    note = summary_of(row.get("note", ""))
    text = f"{row['label']}. {note}"
    issues = issues_in(note)
    first_issue = issues[0] if issues else ""
    for cause, pattern in TEXT_RULES[:3]:
        if re.search(pattern, text):
            return cause, first_issue
    if first_issue:
        return ISSUE, first_issue
    for cause, pattern in TEXT_RULES[3:]:
        if re.search(pattern, note):
            return cause, ""
    return NONE, ""


@dataclass(frozen=True)
class Cause:
    """What a row is due to.

    Attributes
    ----------
    key : str
        The key of ``CAUSES``: ``RECORDED`` for a cause the design's page records, else the note
        rule that found it, or ``NONE``.
    issue : str
        Its issue, as ``problem_names.canonical`` spells it ("problem 3", "raycrafter #440"),
        or "".
    kind : str
        One of ``KINDS``, or "" (no cause, or an issue whose kind is not recorded).
    name : str
        The name a page shows: the issue's (``problem_names.name_of``), else the record's own
        name, else the title of the note rule.
    """

    key: str
    issue: str
    kind: str
    name: str


def _issue_cause(key: str, issue: str) -> Cause:
    """A cause named by an issue: its name and kind come from the issue's record, where it has
    one."""
    if problem_names.is_known(issue):
        return Cause(key, issue, problem_names.kind_of(issue), problem_names.name_of(issue))
    return Cause(key, issue, KIND_OF_RULE.get(key, ""), CAUSES[key][0])


def recorded_causes(design: dict) -> dict[tuple[str, str], Cause]:
    """The causes a design's page records for its rows: ``{(tool, row title): Cause}``.

    Parameters
    ----------
    design : dict
        The design's ``design.json``. Each ``not_working`` entry with ``rows`` names the rows it
        explains, by tool ("optiland", "raycrafter"; "optiland" is the surrogate on a black-box
        page), and its cause: ``issue`` (an Optiland problem's number), ``ref`` (an issue in
        ``failures/causes.json``, or an Optiland problem written "issue N") or ``name`` and
        ``kind`` (a cause with no issue).

    Raises
    ------
    ValueError
        If an entry with rows names no cause, an unknown issue or kind, or a row twice.
    """
    found: dict[tuple[str, str], Cause] = {}
    for number, item in enumerate(design.get("not_working", []), start=1):
        if not item.get("rows"):
            continue
        where = f"{design.get('name', '?')}: not_working item {number}"
        reference = item.get("ref") or (f"problem {item['issue']}" if item.get("issue") else "")
        if reference:
            reference = problem_names.canonical(reference)
            if not problem_names.is_known(reference):
                raise ValueError(f"{where} names {reference!r}, which has no name and kind")
            cause = Cause(
                RECORDED,
                reference,
                problem_names.kind_of(reference),
                problem_names.name_of(reference),
            )
        elif item.get("name") and item.get("kind"):
            cause = Cause(RECORDED, "", item["kind"], item["name"])
        else:
            raise ValueError(f"{where} has rows but no issue, ref, or name and kind")
        if cause.kind not in KINDS:
            raise ValueError(f"{where}: kind {cause.kind!r} is not one of {KINDS}")
        for tool, labels in item["rows"].items():
            for label in labels:
                if (tool, label) in found:
                    raise ValueError(f"{where} names {tool} row {label!r} a second time")
                found[(tool, label)] = cause
    return found


def cause_record(
    row: dict, tool: str = "", recorded: dict[tuple[str, str], Cause] | None = None
) -> Cause:
    """The cause of a row that does not match: the design's record first, then its note.

    Parameters
    ----------
    row : dict
        A verdict row: ``label`` and, where it has one, ``note``.
    tool : str
        "optiland", "raycrafter" or "surrogate" (looked up as "optiland").
    recorded : dict, optional
        The design's ``recorded_causes``.
    """
    lookup = "optiland" if tool == "surrogate" else tool
    if recorded and (lookup, row["label"]) in recorded:
        return recorded[(lookup, row["label"])]
    key, issue = cause_of(row)
    if key == NONE:
        return Cause(NONE, "", "", CAUSES[NONE][0])
    if issue and key == ISSUE:
        return _issue_cause(key, issue)
    return Cause(key, issue, KIND_OF_RULE.get(key, ""), CAUSES[key][0])
