"""What a row that does not match is a row of, and what the data already says it is due to.

Every partial or fail row gets two labels, for the "Failures by cause" page
(``pages/failures_page.py``):

* its **quantity** (RMS wavefront, Strehl ratio, MTF, ...), normalised from the row's title
  (``quantity_of``);
* its **cause** (``cause_of``), read only from what the row's note already says: an issue it
  links, Zemax disagreeing with itself, a definition or convention it names, and so on. A row
  whose note records no cause is "no cause recorded". No cause is guessed: when unsure, ``NONE``.

The rules are ordered tables of patterns, first match wins, so that each row is in exactly one
group. Nothing here changes a verdict.
"""

from __future__ import annotations

import re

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
NONE = "none"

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
    NONE: ("No cause recorded", "the note names no cause"),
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
CONTEXT_ISSUES = {"raycrafter #243"}  # the plane (piston, tilt) removed from both wavefronts

ISSUE_PATTERN = re.compile(r"\b(raycrafter|evaluation) #(\d+)|(?<!not )\bissue (\d+)")


def issues_in(note: str) -> list[str]:
    """The issues a note cites, in order, as "raycrafter #N", "evaluation #N" or "problem N"
    (a numbered Optiland problem of ``upstream/optiland_issues_found.md``, written there as
    "issue N"), without those that are context only (``CONTEXT_ISSUES``)."""
    found = []
    for match in ISSUE_PATTERN.finditer(note):
        name = f"{match[1]} #{match[2]}" if match[1] else f"problem {match[3]}"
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
        linear pupil mapping, Zemax disagreeing with itself and a black box come before an issue; an issue before the
        wording rules; ``NONE`` where the note names nothing.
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
