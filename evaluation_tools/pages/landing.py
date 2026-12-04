"""The landing page, ``index.html`` in the repository root, listing every design by kind."""

from __future__ import annotations

import html
from datetime import date
from pathlib import Path

from evaluation_tools.designs import FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages.comparison import STATUS_CLASS
from evaluation_tools.pages.output import write_page

# The groups of the designs made in RayCrafter, in the order the page shows them. Each design
# names its group in its design.json ("group"); this gives the heading for each key.
RAYCRAFTER_GROUPS = {
    "singlets_achromats": "Singlets and achromats at infinity",
    "aspheres": "Aspheres",
    "folds": "Folds",
    "immersion": "Immersion: media and coverslips",
    "apodization": "Apodization: Gaussian and uniform beams",
    "telescopes_afocal": "Telescopes and afocal systems",
    "ideal_lens": "Ideal lens: the path across a paraxial surface",
    "finite_objects": "Finite objects and distortion",
    "stops_clipping": "Stops and clipping",
}


LANDING_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Optiland and RayCrafter against Zemax</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@500;600;700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body>
<div class="wrap" style="grid-template-columns:minmax(0,1fr)">
<main>
<header class="top">
  <p class="eyebrow">RayCrafter evaluation</p>
  <h1>Optiland and RayCrafter against Zemax</h1>
  <p class="lede">For each optical design, how closely does the open-source ray tracer
  <a href="https://github.com/optiland/optiland">Optiland</a>, and the lens-level design tool
  <a href="https://github.com/raycrafter-optical-design/raycrafter">RayCrafter</a> built on it,
  reproduce what Zemax OpticStudio gives?</p>
</header>

<section id="about">
  <h2>What this is</h2>
  <p>Designs are of two kinds. A design <b>made in Zemax</b> starts as a file exported from OpticStudio,
  together with the plots and numbers Zemax produces for it (the reference). We load the same file into
  Optiland, run the same analyses, and compare. A design <b>made in RayCrafter</b> starts as a RayCrafter
  project: RayCrafter exports it as a Zemax file, a person opens that in OpticStudio, and the numbers
  Zemax gives for it are compared with RayCrafter's own. Every page puts the verdict first (match,
  partial or fail, computed from stated tolerances), then the evidence: the Zemax output next to ours.
  Problems we find in Optiland are written up in
  <a href="https://github.com/raycrafter-optical-design/evaluation/blob/main/upstream/optiland_issues_found.md">
  upstream/optiland_issues_found.md</a>,
and each one lists where it stands upstream in
<a href="https://github.com/optiland/optiland/issues">optiland/optiland</a> (so far
<a href="https://github.com/optiland/optiland/issues/1210">#1210</a>,
<a href="https://github.com/optiland/optiland/issues/1247">#1247</a>,
<a href="https://github.com/optiland/optiland/issues/1248">#1248</a> and a comment on
<a href="https://github.com/optiland/optiland/issues/865">#865</a>).</p>
  <p>RayCrafter is also run on made-in-Zemax designs it can load, and compared in its own column.
  What is tested is RayCrafter's development branch (<code>dev</code>), not the release on PyPI, so
  it may do things the release does not yet do.
  RayCrafter does its own calculating: this repository calls it, at a recorded version, and repeats
  none of it.</p>
  <p>Each design folder holds the design itself (the Zemax export, or the RayCrafter project), a
  <code>Zemax_reference_output/</code> folder (what we must match: our own Zemax run, where it has
  been done), <code>Authors_reference_output/</code> (Zemax output that came with the design), the
  analyses of each tool with a README listing every file, and the generated page in <code>HTML_summary/</code>.</p>
</section>

@@GLANCE@@

<footer>Generated @@DATE@@ by <code>evaluation_tools/build_summary.py</code>.
<a href="https://github.com/raycrafter-optical-design/evaluation">Source on GitHub</a>.</footer>
</main>
</div>
</body>
</html>
"""


def page_link(entry: dict) -> str:
    """The path of a design's page, from the repository root."""
    return f"designs/{entry['kind']}/{entry['dir_name']}/HTML_summary/index.html"


def counts_html(tool: str, counts: dict[str, int]) -> str:
    """One tool's counts, each coloured as its chip is: "11 match", "3 partial", "5 fail".

    A count of zero is muted. The words are written as well as coloured, so the view does not
    rest on colour alone.
    """
    parts = [
        f'<span class="count {STATUS_CLASS[status] if counts[status] else "none"}">'
        f"{counts[status]} {status}</span>"
        for status in ("match", "partial", "fail")
    ]
    return (
        f'<div class="glance-row"><span class="tool-label">{tool}</span>'
        + "".join(parts)
        + "</div>"
    )


def glance_row_html(entry: dict) -> str:
    """One design's row: its title, linked to its page, with its one-line summary under it, and
    each tool's counts."""
    title = html.escape(entry["design"]["title"])
    summary = html.escape(entry["design"]["summary"])
    if entry["kind"] == FROM_RAYCRAFTER and "raycrafter_counts" not in entry:
        counts = '<span class="src">Zemax not run yet.</span>'
        link = f"<b>{title}</b>"
    else:
        counts = ""
        if entry["kind"] == FROM_ZEMAX:
            counts += counts_html("Optiland", entry["counts"])
        if "raycrafter_counts" in entry:
            counts += counts_html("RayCrafter", entry["raycrafter_counts"])
        link = f'<a href="{html.escape(page_link(entry))}">{title}</a>'
    spread = ""
    if entry.get("zemax_spread"):
        spread = (
            '<span class="src"><strong>'
            f'<a href="{html.escape(page_link(entry))}#zemax-disagrees">'
            f"{html.escape(entry['zemax_spread'])}</a></strong></span>"
        )
    return (
        f'    <tr><td>{link}<span class="src">{summary}</span>{spread}</td><td>{counts}</td></tr>'
    )


def glance_html(entries: list[dict]) -> str:
    """Every design in one table: title and summary, and each tool's counts. The designs made in
    RayCrafter are under group headings (``RAYCRAFTER_GROUPS``), "Other" last."""
    sections = [group_row_html("Made in Zemax")]
    sections += [glance_row_html(entry) for entry in entries if entry["kind"] == FROM_ZEMAX]
    for key, title in [*RAYCRAFTER_GROUPS.items(), (None, "Other")]:
        members = [
            entry
            for entry in entries
            if entry["kind"] == FROM_RAYCRAFTER and group_key(entry) == key
        ]
        if not members:
            continue
        sections.append(group_row_html(f"Made in RayCrafter: {title}"))
        sections += [glance_row_html(entry) for entry in members]
    return (
        '<section id="at-a-glance">\n  <h2>At a glance</h2>\n'
        "  <p>Made in Zemax: can Optiland, and RayCrafter, read the Zemax file and give what Zemax\n"
        "  gives? Made in RayCrafter: does the Zemax file RayCrafter exports give, in Zemax, what\n"
        "  RayCrafter says it should? Those are grouped by what each design tests. The counts are of\n"
        "  the rows of each tool's comparison with Zemax, as in the table on the design's page; each\n"
        "  title links to that page.</p>\n"
        '  <div class="scroll"><table class="glance">\n'
        "  <thead><tr><th>Design</th><th>Against Zemax</th></tr></thead>\n  <tbody>\n"
        + "\n".join(sections)
        + "\n  </tbody></table></div>\n</section>"
    )


def group_row_html(heading: str) -> str:
    """A heading row spanning the table."""
    return f'    <tr class="group-row"><th colspan="2">{html.escape(heading)}</th></tr>'


def group_key(entry: dict) -> str | None:
    """The group a design belongs to, or None if its ``design.json`` names no listed group."""
    group = entry["design"].get("group")
    return group if group in RAYCRAFTER_GROUPS else None


def build_landing(entries: list[dict], root: Path) -> None:
    """Write ``index.html`` in the repository root, with the designs of each kind together.

    Parameters
    ----------
    entries : list of dict
        Built designs: ``design`` (its design.json), ``kind``, ``dir_name``, ``counts`` (Optiland's;
        designs made in Zemax only) and, where RayCrafter was compared, ``raycrafter_counts``.
        A design made in RayCrafter without counts has no page yet, so no link.
    root : pathlib.Path
        The repository root.
    """

    page = LANDING_TEMPLATE.replace("@@GLANCE@@", glance_html(entries)).replace(
        "@@DATE@@", date.today().isoformat()
    )
    write_page((root / "index.html"), page)
