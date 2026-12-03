"""The landing page, ``index.html`` in the repository root, listing every design by kind."""

from __future__ import annotations

import html
from datetime import date
from pathlib import Path

from evaluation_tools.designs import FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages.comparison import STATUS_CLASS, STATUS_LABEL, tallies_html
from evaluation_tools.pages.output import write_page

NONE_YET = '    <p class="src">None yet.</p>'

# The groups of the designs made in RayCrafter, in the order the page shows them. Each design
# names its group in its design.json ("group"); this gives the heading for each key.
RAYCRAFTER_GROUPS = {
    "singlets_achromats": "Singlets and achromats at infinity",
    "aspheres": "Aspheres",
    "folds": "Folds",
    "immersion": "Immersion: media and coverslips",
    "apodization": "Apodization: Gaussian and uniform beams",
    "telescopes_afocal": "Telescopes and afocal systems",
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

<section id="designs">
  <h2>Made in Zemax</h2>
  <p>Can Optiland, and RayCrafter, read the Zemax file and give what Zemax gives?</p>
  <div class="cards">
@@ZEMAX_CARDS@@
  </div>
</section>

<section id="raycrafter-designs">
  <h2>Made in RayCrafter</h2>
  <p>Does the Zemax file RayCrafter exports give, in Zemax, what RayCrafter says it should?
  Grouped by what each design tests.</p>
@@RAYCRAFTER_CARDS@@
</section>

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


def lights_html(tool: str, rows: list[dict], counts: dict[str, int]) -> str:
    """One tool's traffic lights: a light for each row of its comparison, in the table's order.

    The counts are written beside the lights as well, so the view does not rest on colour alone.
    """
    lights = "".join(
        f'<span class="light {STATUS_CLASS[row["result"]]}" '
        f'title="{html.escape(row["label"])}: {STATUS_LABEL[row["result"]]}"></span>'
        for row in rows
    )
    summary = f"{counts['match']} match, {counts['partial']} partial, {counts['fail']} fail"
    return (
        f'<div class="glance-row"><span class="tool-label">{tool}</span>'
        f'<span class="lights" role="img" aria-label="{tool}: {summary}">{lights}</span>'
        f'<span class="src">{summary}</span></div>'
    )


def glance_row_html(entry: dict) -> str:
    """One design's row of the traffic-light view: its title, linked to its page, and its lights."""
    title = html.escape(entry["design"]["title"])
    if entry["kind"] == FROM_RAYCRAFTER and "raycrafter_counts" not in entry:
        lights = '<span class="src">Zemax not run yet.</span>'
    else:
        lights = ""
        if entry["kind"] == FROM_ZEMAX:
            lights += lights_html("Optiland", entry.get("rows", []), entry["counts"])
        if "raycrafter_counts" in entry:
            lights += lights_html(
                "RayCrafter", entry.get("raycrafter_rows", []), entry["raycrafter_counts"]
            )
    link = html.escape(page_link(entry))
    return f'    <tr><td><a href="{link}">{title}</a></td><td>{lights}</td></tr>'


def glance_html(entries: list[dict]) -> str:
    """The traffic-light view of every design: two columns, title and lights, the designs made in
    RayCrafter under the same group headings as below."""
    sections = ['    <tr class="group-row"><th colspan="2">Made in Zemax</th></tr>']
    sections += [glance_row_html(entry) for entry in entries if entry["kind"] == FROM_ZEMAX]
    for key, title in [*RAYCRAFTER_GROUPS.items(), (None, "Other")]:
        members = [
            entry
            for entry in entries
            if entry["kind"] == FROM_RAYCRAFTER and group_key(entry) == key
        ]
        if not members:
            continue
        heading = html.escape(f"Made in RayCrafter: {title}")
        sections.append(f'    <tr class="group-row"><th colspan="2">{heading}</th></tr>')
        sections += [glance_row_html(entry) for entry in members]
    return (
        '<section id="at-a-glance">\n  <h2>At a glance</h2>\n'
        "  <p>One light for each row of a design's comparison with Zemax, in the order of its table:\n"
        "  green matches, amber is partial, red fails. The counts are beside the lights. Each title\n"
        "  links to the design's page; the cards below it are the same designs, with their tallies.</p>\n"
        '  <div class="scroll"><table class="glance">\n'
        "  <thead><tr><th>Design</th><th>Lights</th></tr></thead>\n  <tbody>\n"
        + "\n".join(sections)
        + "\n  </tbody></table></div>\n</section>"
    )


def card_html(entry: dict) -> str:
    """One design card for the landing page.

    Parameters
    ----------
    entry : dict
        A built design: ``design`` (its design.json), ``kind`` (``FROM_ZEMAX`` or
        ``FROM_RAYCRAFTER``), ``dir_name``, ``counts`` (Optiland's; designs made in Zemax only)
        and, where RayCrafter was compared, ``raycrafter_counts``. A design made in RayCrafter
        without counts has no page yet, so no link.
    """
    design = entry["design"]
    title = html.escape(design["title"])
    summary = f"      <p>{html.escape(design['summary'])}</p>\n"
    if entry["kind"] == FROM_RAYCRAFTER:
        if "raycrafter_counts" not in entry:
            return f'    <div class="card"><h3>{title}</h3>\n{summary}      <p>Zemax not run yet.</p></div>'
        counts_by_tool = {"RayCrafter": entry["raycrafter_counts"]}
        status = ""
    else:
        counts_by_tool = {"Optiland": entry["counts"]}
        if "raycrafter_counts" in entry:
            counts_by_tool["RayCrafter"] = entry["raycrafter_counts"]
        status = (
            f"      <p>RayCrafter: {html.escape(design.get('raycrafter', 'not yet tried'))}</p>\n"
        )
    link = page_link(entry)
    return (
        f'    <div class="card"><h3><a href="{html.escape(link)}">{title}</a></h3>\n'
        f"{summary}{status}      {tallies_html(counts_by_tool)}</div>"
    )


def group_key(entry: dict) -> str | None:
    """The group a design belongs to, or None if its ``design.json`` names no listed group."""
    group = entry["design"].get("group")
    return group if group in RAYCRAFTER_GROUPS else None


def raycrafter_groups_html(entries: list[dict]) -> str:
    """The designs made in RayCrafter, under a heading for each group (``RAYCRAFTER_GROUPS``).

    A design with no listed group is under "Other", at the end.
    """
    found = [entry for entry in entries if entry["kind"] == FROM_RAYCRAFTER]
    sections = []
    for key, title in [*RAYCRAFTER_GROUPS.items(), (None, "Other")]:
        members = [entry for entry in found if group_key(entry) == key]
        if not members:
            continue
        cards = "\n".join(card_html(entry) for entry in members)
        sections.append(
            f'  <h3 class="group">{html.escape(title)}</h3>\n'
            f'  <div class="cards">\n{cards}\n  </div>'
        )
    return "\n".join(sections) if sections else NONE_YET


def build_landing(entries: list[dict], root: Path) -> None:
    """Write ``index.html`` in the repository root, with the designs of each kind together.

    Parameters
    ----------
    entries : list of dict
        Built designs, as for ``card_html``.
    root : pathlib.Path
        The repository root.
    """

    def cards(kind: str) -> str:
        found = [card_html(entry) for entry in entries if entry["kind"] == kind]
        return "\n".join(found) if found else NONE_YET

    page = (
        LANDING_TEMPLATE.replace("@@ZEMAX_CARDS@@", cards(FROM_ZEMAX))
        .replace("@@GLANCE@@", glance_html(entries))
        .replace("@@RAYCRAFTER_CARDS@@", raycrafter_groups_html(entries))
        .replace("@@DATE@@", date.today().isoformat())
    )
    write_page((root / "index.html"), page)
