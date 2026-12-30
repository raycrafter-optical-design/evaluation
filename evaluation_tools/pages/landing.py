"""The rows of the tables of designs: each design's title, summary and counts, as ``pages/section_pages.py``
lists them on the section pages."""

from __future__ import annotations

import html

from evaluation_tools.designs import BLACKBOX, FROM_RAYCRAFTER, FROM_ZEMAX
from evaluation_tools.pages import severity, why_differ
from evaluation_tools.pages.comparison import STATUS_CLASS

# The groups of the designs made in RayCrafter, in the order the page shows them. Each design
# names its group in its design.json ("group"); this gives the heading for each key. (The group
# "black_box_benches" is listed under the black boxes instead: see ``section_kind``.)
RAYCRAFTER_GROUPS = {
    "singlets_achromats": "Singlets and achromats at infinity",
    "aspheres": "Aspheres",
    "folds": "Folds",
    "polarisation": "Polarised light",
    "curved_mirrors": "Curved mirrors",
    "refractor_objectives": "Refractor objectives RayCrafter designs",
    "schmidt_cassegrains": "Schmidt-Cassegrains RayCrafter designs",
    "hubble": "The Hubble Space Telescope",
    "scanners": "Scanning mirrors part way along the path",
    "obstructions": "Obstructions",
    "cylinders": "Cylindrical lenses",
    "immersion": "Immersion: media and coverslips",
    "apodization": "Apodization: Gaussian and uniform beams",
    "telescopes_afocal": "Telescopes and afocal systems",
    "ideal_lens": "Ideal lens: the path across a paraxial surface",
    "finite_objects": "Finite objects and distortion",
    "stops_clipping": "Stops and clipping",
    "light_guide_throughput": "Light guide throughput",
    "plate_tilt": "Tilted plates in converging light",
    "image_surface": "Curved image surfaces",
    "seidel_ideal": "Seidel coefficients with ideal lenses",
    "seidel_vergent_beams": "Seidel coefficients of converging and diverging beams",
    "mtf_far_from_focus": "Diffraction MTF far from focus",
}

# A design of the "black_box_benches" group is made in RayCrafter (its folder, URL and counts are
# those of a design from RayCrafter) but is listed in the black-box section, under this heading.
BENCHES_GROUP = "black_box_benches"
BENCHES_HEADING = "Benches with a vendor's black box"


def section_kind(entry: dict) -> str:
    """The section a design is listed in: its kind (the folder it is in), except that the benches
    with a vendor's black box, made in RayCrafter, are listed under the black boxes. Only the
    listing follows this; the folder, URL, counts and scoreboard row stay those of ``entry["kind"]``."""
    if entry["design"].get("group") == BENCHES_GROUP:
        return BLACKBOX
    return entry["kind"]


def page_link(entry: dict) -> str:
    """The path of a design's page, from the repository root."""
    return f"designs/{entry['kind']}/{entry['dir_name']}/HTML_summary/index.html"


def count_parts(counts: dict[str, int]) -> str:
    """One tool's row counts, each coloured as its chip is: "11 match", "3 partial", "5 fail",
    then, where the counts have the severity of the Fails (``with_tiers``), how they split
    ("3 Failures, 2 Discrepancies"), then in brackets, where there are any, "3 Zemax unsure" and
    "2 defined differently" (counted apart: a row where Zemax's own two methods differ by more
    than S is in neither of the first three).

    A count of zero is muted. The words are written as well as coloured, so the view does not
    rest on colour alone.
    """
    parts = [
        f'<span class="count {STATUS_CLASS[status] if counts[status] else "none"}">'
        f"{counts[status]} {status}</span>"
        for status in ("match", "partial", "fail")
    ]
    tiers = tiers_html(counts)
    if tiers:
        parts.append(tiers)
    extra = []
    if counts.get("unsure"):
        extra.append(f'<span class="count unsure">{counts["unsure"]} Zemax unsure</span>')
    if counts.get("definition"):
        extra.append(f"{counts['definition']} defined differently")
    if counts.get("another view"):
        extra.append(f"{counts['another view']} not counted (another view)")
    if extra:
        parts.append(f'<span class="count-extra">({", ".join(extra)})</span>')
    return "".join(parts)


def with_tiers(counts: dict[str, int], rows: list[dict]) -> dict[str, int]:
    """The counts with the severity of their Fails added (``"failure"``, ``"discrepancy"``,
    ``pages/severity.py``), from the verdict rows they count. Nothing else changes."""
    return counts | severity.tier_counts(rows)


def tiers_html(counts: dict[str, int]) -> str:
    """ "(3 Failures, 2 Discrepancies)" after a fail count, each coloured as its chip; "" where
    there is no Fail or the counts do not have the split (``with_tiers``)."""
    if not counts.get("fail") or not any(tier in counts for tier in severity.TIERS):
        return ""
    parts = []
    for tier in severity.TIERS:
        if counts.get(tier):
            text = severity.split_text({tier: counts[tier]})
            parts.append(f'<span class="count {severity.TIER_CLASS[tier]}">{text}</span>')
    return f'<span class="count-tiers">({", ".join(parts)})</span>'


def counts_html(tool: str, counts: dict[str, int], cause_line: str = "") -> str:
    """One tool's row counts (``count_parts``) on one line, and under them, where it has one,
    the line naming its main cause (``why_differ.design_cause_html``)."""
    return (
        f'<div class="glance-row"><span class="tool-label">{tool}</span>'
        + count_parts(counts)
        + "</div>"
        + (f'<div class="cause-row">{cause_line}</div>' if cause_line else "")
    )


def summary_html(tool: str, problems: str, counts: dict[str, int]) -> str:
    """One tool's summary on a tile or a section page: its problems first ("4 problems → 10
    Fails in 5 designs", ``why_differ.headline``), then its row counts, smaller."""
    return (
        f'<div class="tool-summary"><span class="tool-label">{tool}</span>'
        f'<div class="headline">{problems}</div>'
        f'<div class="rows-line">Rows: {count_parts(counts)}</div></div>'
    )


def records_of(entry: dict, records: list[dict]) -> dict[str, list[dict]]:
    """A design's records (``failures_page.collect``) by the line they are shown on:
    "RayCrafter", and "Optiland" (none for a black box, where it is not compared)."""
    mine = [r for r in records if r["design"] == entry["dir_name"] and r["kind"] == entry["kind"]]
    return {
        "RayCrafter": [r for r in mine if r["tool"] == "raycrafter"],
        "Optiland": [r for r in mine if r["tool"] == "optiland"],
    }


def is_waiting(entry: dict) -> bool:
    """Whether a design has nothing compared yet: one made in RayCrafter that Zemax has not been
    run on, or a black box RayCrafter has not been compared with Zemax on (these have no page),
    or one made in Zemax that we have not run it on (its page says that it waits)."""
    if entry["kind"] in (FROM_RAYCRAFTER, BLACKBOX):
        return "raycrafter_counts" not in entry
    return entry.get("awaiting_zemax", False)


def glance_row_html(
    entry: dict, records: list[dict] | None = None, depth: int = 2, anchor: str = ""
) -> str:
    """One design's row: its title, linked to its page, with its one-line summary under it, and
    each tool's counts, each with its main cause under it where ``records`` (every record of
    ``failures_page.collect``) are given; ``depth`` is how far down the page is. ``anchor``, where
    given, is the row's ``id``, so that a link can point at it."""
    title = html.escape(entry["design"]["title"])
    summary = html.escape(entry["design"]["summary"])
    if is_waiting(entry):
        if entry.get("new_export"):
            waiting = "Awaiting a Zemax run of the new export."
        elif entry.get("new_system"):
            waiting = "Awaiting a Zemax run of the changed system."
        elif entry.get("zemax_run"):
            waiting = "Not compared with Zemax yet."
        else:
            waiting = "Zemax not run yet."
        counts = f'<span class="src">{waiting}</span>'
        link = f"<b>{title}</b>"
        if entry["kind"] == FROM_ZEMAX:
            link = f'<a href="{html.escape(page_link(entry))}">{title}</a>'
    else:
        counts = ""
        by_line = records_of(entry, records or [])

        def cause_line(tool: str) -> str:
            return why_differ.design_cause_html(by_line[tool], depth)

        if "raycrafter_counts" in entry:
            counts += counts_html(
                "RayCrafter",
                with_tiers(entry["raycrafter_counts"], entry.get("raycrafter_rows", [])),
                cause_line("RayCrafter"),
            )
        if entry["kind"] == FROM_ZEMAX:  # not a black box: Optiland cannot read one
            counts += counts_html(
                "Optiland",
                with_tiers(entry["counts"], entry.get("rows", [])),
                cause_line("Optiland"),
            )
        link = f'<a href="{html.escape(page_link(entry))}">{title}</a>'
    spread = ""
    if entry.get("zemax_spread"):
        spread = (
            '<span class="src">'
            f'<a href="{html.escape(page_link(entry))}#zemax-disagrees">'
            f"{html.escape(entry['zemax_spread'])}</a></span>"
        )
    row_id = f' id="{html.escape(anchor)}"' if anchor else ""
    return (
        f"    <tr{row_id}><td>{link}"
        f'<span class="src">{summary}</span>{spread}</td><td>{counts}</td></tr>'
    )


def group_key(entry: dict) -> str | None:
    """The group a design belongs to, or None if its ``design.json`` names no listed group."""
    group = entry["design"].get("group")
    return group if group in RAYCRAFTER_GROUPS else None
