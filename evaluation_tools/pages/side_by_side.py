"""One table of a design's page that puts Optiland and RayCrafter side by side (#225, WP7).

Each row is one quantity; its cells are each tool's result against our own Zemax run, and the
cause of any that does not match. The two tools' rows have different titles ("Focal length,
f-number, exit pupil" for Optiland, "Focal length and f-number" for RayCrafter), and they do not
score the same set of quantities, so the rows are matched by an explicit list (``QUANTITIES``),
title for title, never by a guess. A row whose title is in no entry becomes a quantity row of its
own, with "—" for the other tool; ``tests/test_unit/test_side_by_side.py`` fails on a title of a
built page that is not listed, so a new row is placed by a person. A quantity one tool does not
score shows "—" with the reason as its tooltip: making the two sets equal is another piece of
work (WP5 of #225), not hidden here.

Each result links to its row in the tool's own table lower on the page (``row_anchor``), where
its note and scale are; those tables are closed by default. Rows where either tool does not match
come first, worst first; the quantities where both match are collapsed below them. The rows are
the verdict rows of the page, so a retired comparison (``progress/retired.json``) is not in them
and cannot appear here. Nothing here changes a verdict.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field

from evaluation_tools.failure_causes import NONE, Cause, cause_record
from evaluation_tools.pages import severity
from evaluation_tools.pages.comparison import STATUS_CLASS
from evaluation_tools.pages.raycrafter_curved import PREFIX as CURVED_PREFIX
from evaluation_tools.pages.row_links import link_label, row_anchor
from evaluation_tools.pages.rows import ANOTHER_VIEW, DEFINITION
from evaluation_tools.pages.why_differ import cause_name_html

DESIGN_PAGE_DEPTH = 4  # designs/<kind>/<name>/HTML_summary/index.html
CURVED_VARIANT = "curved image, as in the file"
FLAT_VARIANT = "image made flat"
NOT_SCORED = "not scored"


@dataclass(frozen=True)
class Quantity:
    """One row of the table: a quantity, and the rows of each tool that score it.

    Attributes
    ----------
    title : str
        What the row is called in this table.
    optiland, raycrafter : dict
        ``{a row's exact title: the few words shown under its result where the cell has more
        than one}``. A title ending in "*" stands for every title that starts with the rest (a
        row that names the file it is about).
    """

    title: str
    optiland: dict[str, str] = field(default_factory=dict)
    raycrafter: dict[str, str] = field(default_factory=dict)


# In the order the table lists them (within the rows that match, and the rows that do not).
QUANTITIES: list[Quantity] = [
    Quantity(
        "Import of the file as authored",
        optiland={
            "Import of the file as authored": "",
            "Import of the vendor's file as authored": "vendor's archive",
            "Import of the vendor's file as authored (*": "vendor's loose download",
        },
        raycrafter={"Import of the file as authored, with its tilted galvo": "tilted galvo"},
    ),
    Quantity("Position of every surface", optiland={"Position of every surface": ""}),
    Quantity(
        "Refractive index of each glass",
        optiland={"Refractive index of each glass": ""},
        raycrafter={"Refractive index of each glass": ""},  # #225, WP5
    ),
    Quantity(
        "Focal length and f-number",
        optiland={"Focal length, f-number, exit pupil": "and exit pupil"},
        raycrafter={
            "Focal length and f-number": "",
            # the same row in its parts, where the f-number is a different definition
            "Focal length": "focal length",
            "f-number": "f-number",
            "f-number, RayCrafter's definition on Zemax's own data": "f-number, same definition",
        },
    ),
    Quantity(
        "Seidel coefficients",
        optiland={"Seidel coefficients, sizes": ""},
        raycrafter={"Seidel coefficients": "", "Seidel sums S1 to S5": ""},
    ),
    Quantity(
        "Rays at the image, position",
        optiland={"Rays at the image, ray by ray": ""},
        raycrafter={
            "Rays at the image, ray by ray: position": "",
            "Rays at the image, ray by ray: position, same rays in both": "same rays in both",
        },
    ),
    Quantity(
        "Rays at the image, direction",
        optiland={"Ray directions at the image": ""},
        raycrafter={
            "Rays at the image, ray by ray: slope": "",
            "Rays at the image, ray by ray: slope, same rays in both": "same rays in both",
        },
    ),
    Quantity(
        "Optical path of each ray",  # a lens with its stop inside (``same_rays_rows``)
        raycrafter={"Optical path of each ray, same rays in both": "same rays in both"},
    ),
    Quantity(
        "Chief ray at the image",
        optiland={"Chief ray at the image, every field": ""},  # #225, WP5
        raycrafter={"Chief ray at the image, every field": ""},
    ),
    Quantity(
        "Beam angle of each field (fields given as image heights)",
        raycrafter={"Beam angle of each field (fields given as image heights)": ""},
    ),
    Quantity(
        "Ray fan",
        optiland={"Ray fan (tangential), every field": ""},  # #225, WP5
        raycrafter={
            "Ray fan (tangential), every field": "",
            "Ray fan (tangential), every field, same rays in both": "same rays in both",
        },
    ),
    # The same question, which rays one program stops and the other does not, asked of every
    # traced ray (Optiland's row) and of the ray fan's pupil points (RayCrafter's).
    Quantity(
        "Rays stopped in one program only",
        optiland={"Rays stopped by apertures, ray by ray": "every traced ray"},
        raycrafter={
            "Ray fan: pupil points with a ray in one program only, every field": "ray fan",
            "Edge of the light: share of the beam between the two programs' edges, same rays in both": (
                "share of the beam between the two edges, same rays in both"
            ),
        },
    ),
    # A collection optic's collection and footprints (evaluation #225, WP3d): Optiland's share
    # is of Zemax's own rays, RayCrafter's from its vignetting analysis.
    Quantity(
        "Share of the light that gets through",
        optiland={"Share of the light that gets through": "Zemax's rays"},
        raycrafter={
            "Share of the light that gets through": "",
            "Extra fields: share of the light that gets through": "extra fields",
        },
    ),
    Quantity(
        "Footprint on the detector",
        optiland={"Footprint on the detector, every field": ""},
        raycrafter={"Footprint on the detector, every field": ""},
    ),
    Quantity(
        "Largest ray radius on every surface",
        optiland={"Largest ray radius on every surface": ""},
        raycrafter={
            "Footprint on the surfaces that matter, fields with no ray stopped": (
                "surfaces that matter, fields with no ray stopped"
            )
        },
    ),
    Quantity(
        "RMS spot of Zemax's rays",
        optiland={"RMS spot of the same rays": ""},
        raycrafter={"RMS spot of the same rays": ""},  # #225, WP5
    ),
    Quantity(
        "RMS spot against field",
        optiland={
            "RMS spot against field, from Optiland's rays": "from its rays",
            "RMS spot against field, RmsSpotSizeVsField as it comes": "RmsSpotSizeVsField",
            "RMS spot of every field, from Optiland's rays": "",
        },
        raycrafter={
            "RMS spot against field": "",
            "RMS spot against field, same rays in both": "same rays in both",
            "RMS spot against field, RayCrafter's own against its beam traced finely": (
                "RayCrafter against itself, traced finely"
            ),
        },
    ),
    Quantity(
        "RMS spot against focus",
        optiland={
            "RMS spot through focus, every field": "every field",
            "RMS spot through focus, every galvo angle": "every galvo angle",
            # #225, WP5: at Zemax's own focus offsets, as RayCrafter's
            "RMS spot against focus, every field": "every field",
            "RMS spot against focus, fields with no ray stopped": "fields with no ray stopped",
        },
        raycrafter={
            "RMS spot against focus, every field": "every field",
            "RMS spot against focus, fields with no ray stopped": "fields with no ray stopped",
            "RMS spot against focus, every field, same rays in both": "same rays in both",
        },
    ),
    Quantity(
        "Best focus",
        optiland={
            "Best focus, every field": "every field",
            "Best focus, every galvo angle": "every galvo angle",
        },
    ),
    # Both compare the wavefront point by point with Zemax's: at every traced ray (Optiland's
    # OPD) or at the nodes of Zemax's Wavefront Map (RayCrafter's).
    Quantity(
        "Wavefront, point by point",
        optiland={"OPD of every ray": "every ray"},
        raycrafter={
            "OPD of every ray": "every ray",  # #225, WP5
            "Wavefront against Zemax's Wavefront Map, node by node, every field": "map nodes",
        },
    ),
    Quantity(
        "Zernike coefficients",
        optiland={"Zernike coefficients (37 standard)": ""},
        raycrafter={  # #225, WP5
            "Zernike terms Z2 to Z21 (Zernike Standard)": "",
            "Zernike terms Z2 to Z21, Zemax's Afocal Image Space ticked": "a plane in both",
            "Zernike terms of fields RayCrafter refuses": "fields it refuses",
        },
    ),
    Quantity(
        "RMS wavefront against field",
        optiland={
            "RMS wavefront against field, from Optiland's OPD": "from its OPD",
            "RMS wavefront against field, RmsWavefrontErrorVsField as it comes": (
                "RmsWavefrontErrorVsField"
            ),
            "RMS wavefront of every field, from Optiland's OPD": "",
        },
        raycrafter={
            "RMS wavefront against field": "",
            "RMS wavefront of the parallel light, Zemax's Afocal Image Space ticked": (
                "parallel light"
            ),
        },
    ),
    Quantity(
        "Strehl ratio",
        optiland={
            "Strehl ratio, FFTPSF, glass absorption divided out": "absorption divided out",
            "Strehl ratio, FFTPSF, glass absorption and apodization divided out": (
                "absorption, apodization divided out"
            ),
            "Strehl ratio, FFTPSF as it comes": "FFTPSF as it comes",
        },
        raycrafter={
            "Strehl ratio, every field": "",
            "Strehl ratio, fields where RayCrafter gives only a bound": "where only a bound",
            "Wavefront, PSF and Strehl": "declined: collimated light",
        },
    ),
    Quantity(
        "MTF, one wavelength",
        optiland={"MTF, tangential and sagittal, every field": ""},
        raycrafter={
            "MTF plot (one wavelength)": "",
            "MTF plot (one wavelength), fields where Zemax's two MTF methods weight the pupil "
            "differently": "fields where Zemax's FFT and Huygens MTFs differ",
        },
    ),
    Quantity("MTF, all wavelengths", raycrafter={"MTF plot (all wavelengths)": ""}),
    Quantity(
        "Geometric MTF",
        raycrafter={
            "Geometric MTF, every field": "",
            "Geometric MTF, fields with no Zemax Geometric MTF to compare with": (
                "no Zemax Geometric MTF"
            ),
        },
    ),
    Quantity(
        "Distortion, f-tan and f-theta",
        optiland={"Distortion, f-tan and f-theta": ""},
        raycrafter={
            "Distortion, f-tan and f-theta": "",
            "Distortion, f-tan and f-theta, same rays in both": "same rays in both",
        },
    ),
    Quantity(
        "Grid distortion, largest",
        optiland={"Grid distortion, largest": ""},
        raycrafter={"Grid distortion, largest": ""},
    ),
    Quantity(
        "Field curvature",
        optiland={
            "Field curvature, from Optiland's rays": "from its rays",
            "Field curvature, FieldCurvature as it comes": "FieldCurvature",
        },
        raycrafter={
            "Field curvature": "",
            "Field curvature, change from the axis": "change from the axis",
        },
    ),
    Quantity(
        "Galvo scan: distance of the chief ray from the axis",
        raycrafter={
            "As authored: galvo scan: distance of the chief ray from the axis": "as authored",
            "Galvo scan: distance of the chief ray from the axis": "equivalent beams",
            "Galvo scan, parts behind the tilted plate placed as in Zemax: distance of the chief "
            "ray from the axis": "parts moved to Zemax's place",
        },
    ),
    Quantity(
        "Galvo scan: where the chief ray lands (x and y)",
        raycrafter={
            "As authored: galvo scan: where the chief ray lands (x and y)": "as authored",
            "Galvo scan, parts behind the tilted plate placed as in Zemax: where the chief ray "
            "lands (x and y)": "parts moved to Zemax's place",
        },
    ),
    Quantity(
        "Galvo scan: RMS spot",
        raycrafter={
            "As authored: galvo scan: RMS spot": "as authored",
            "Galvo scan: RMS spot": "equivalent beams",
        },
    ),
    Quantity(
        "Galvo scan: wavefront",
        optiland={"Wavefront with the galvo tilted": ""},
        raycrafter={
            "As authored: galvo scan: RMS wavefront": "as authored",
            "Galvo scan: RMS wavefront": "equivalent beams",
            "Galvo scan, Zemax's stop moved to the galvo: RMS wavefront": (
                "equivalent beams, Zemax's stop on the galvo"
            ),
            "Galvo scan, parts placed and ideal lens's phase as in Zemax: RMS wavefront": (
                "parts moved to Zemax's place, Zemax's lens phase"
            ),
        },
    ),
    Quantity(
        "Afocal: OPD of every ray",
        optiland={
            "Afocal: OPD of every ray, sign turned": "sign turned",
            "Afocal: OPD of every ray, afocal=True as it comes": "afocal=True as it comes",
        },
    ),
    Quantity(
        "Afocal: Zernike coefficients",
        optiland={
            "Afocal: Zernike coefficients, sign turned": "sign turned",
            "Afocal: Zernike coefficients, afocal=True as it comes": "afocal=True as it comes",
        },
    ),
    Quantity(
        "Afocal: RMS wavefront",
        optiland={"Afocal: RMS wavefront, from Optiland's OPD": ""},
    ),
]

TOOLS = ("optiland", "raycrafter")
TOOL_NAMES = {"optiland": "Optiland", "raycrafter": "RayCrafter"}
# Worst first: the order of the rows that do not match
SEVERITY = {
    "fail": 0,
    "partial": 1,
    "unsure": 2,
    DEFINITION: 3,
    ANOTHER_VIEW: 3,
    None: 4,
    "match": 5,
}


@dataclass
class Entry:
    """One tool's row in a cell: the verdict row, and the words that tell it from the others."""

    row: dict
    variant: str


@dataclass
class MergedRow:
    """One quantity's row: each tool's entries ([] where it scores no such row)."""

    title: str
    entries: dict[str, list[Entry]]
    listed: bool  # False: a title in no entry of QUANTITIES, shown as a row of its own

    def all_entries(self) -> list[Entry]:
        """Every entry of both tools."""
        return [entry for tool in TOOLS for entry in self.entries[tool]]

    def worst(self) -> float:
        """The rank (``SEVERITY``) of its worst entry."""
        return min(rank_of(entry.row) for entry in self.all_entries())

    def matches(self) -> bool:
        """Whether every entry of both tools matches (none through a Zemax shortcut)."""
        return self.worst() == SEVERITY["match"]


def rank_of(row: dict) -> float:
    """A row's place in ``SEVERITY``; a match through a Zemax shortcut is shown with the rows
    that do not match, as the tables always have. A Fail that is a Discrepancy comes after the
    Failures and before the Partials (``pages/severity.py``)."""
    if row["result"] == "match" and row.get("route") == "shortcut":
        return SEVERITY[None]
    if severity.tier_of(row) == severity.DISCREPANCY:
        return SEVERITY["fail"] + 0.5
    return SEVERITY.get(row["result"], SEVERITY[None])


def lookup(label: str, tool: str) -> tuple[str, str] | None:
    """The quantity of a row of a tool and the words shown under it; None if it is not listed.

    A RayCrafter row of the curved image as in the file (``raycrafter_curved.PREFIX``) is the
    quantity of the same row without the prefix.
    """
    curved = tool == "raycrafter" and label.startswith(CURVED_PREFIX)
    plain = label.removeprefix(CURVED_PREFIX) if curved else label
    for quantity in QUANTITIES:
        listed: dict[str, str] = getattr(quantity, tool)
        for title, variant in listed.items():
            hit = plain.startswith(title[:-1]) if title.endswith("*") else plain == title
            if hit:
                if curved:
                    variant = CURVED_VARIANT + (f", {variant}" if variant else "")
                return quantity.title, variant
    return None


def merge(rows_by_tool: dict[str, list[dict]]) -> list[MergedRow]:
    """The rows of both tools as one row per quantity, each tool's row exactly once.

    Parameters
    ----------
    rows_by_tool : dict
        ``{"optiland": rows, "raycrafter": rows}``: every row of each tool's tables on the page
        (``label``, ``result``, ``difference``, ...), those not scored included.

    Returns
    -------
    list of MergedRow
        In the order of ``QUANTITIES``, then the rows that are in no entry, each on its own.

    Raises
    ------
    ValueError
        If a tool has two rows of one title (the links to them would be ambiguous).
    """
    order = {quantity.title: index for index, quantity in enumerate(QUANTITIES)}
    merged: dict[str, MergedRow] = {}
    for tool in TOOLS:
        rows = rows_by_tool.get(tool, [])
        titles = [row["label"] for row in rows]
        repeated = sorted({title for title in titles if titles.count(title) > 1})
        if repeated:
            raise ValueError(f"{TOOL_NAMES[tool]} has more than one row titled {repeated}")
        for row in rows:
            found = lookup(row["label"], tool)
            title, variant = found if found else (row["label"], "")
            if title not in merged:
                merged[title] = MergedRow(title, {name: [] for name in TOOLS}, found is not None)
            merged[title].entries[tool].append(Entry(row, variant))
    for merged_row in merged.values():
        mark_flat_image(merged_row)
    return sorted(merged.values(), key=lambda merged_row: order.get(merged_row.title, len(order)))


def mark_flat_image(merged_row: MergedRow) -> None:
    """Where a RayCrafter cell has rows of the curved image as in the file, call its other rows
    those of the image made flat, so that the two can be told apart."""
    entries = merged_row.entries["raycrafter"]
    if not any(entry.row["label"].startswith(CURVED_PREFIX) for entry in entries):
        return
    for entry in entries:
        if not entry.row["label"].startswith(CURVED_PREFIX):
            entry.variant = FLAT_VARIANT + (f", {entry.variant}" if entry.variant else "")


def unlisted(merged_rows: list[MergedRow]) -> list[str]:
    """The titles of rows that are in no entry of ``QUANTITIES``."""
    return [merged_row.title for merged_row in merged_rows if not merged_row.listed]


def one_tool_only(merged_rows: list[MergedRow]) -> dict[str, list[str]]:
    """The quantities only one tool scores: ``{tool: [quantity, ...]}``."""
    return {
        tool: [
            merged_row.title
            for merged_row in merged_rows
            if merged_row.entries[tool]
            and not any(merged_row.entries[other] for other in TOOLS if other != tool)
        ]
        for tool in TOOLS
    }


# ----------------------------------------------------------------------------------- HTML ---
def chip_html(row: dict) -> str:
    """A row's verdict as a chip ("not scored" where it has none); a Fail shows its severity."""
    result = row["result"]
    if result not in STATUS_CLASS:
        return f'<span class="chip definition">{NOT_SCORED}</span>'
    return severity.chip_html(row)  # a Fail as its tier, Discrepancy or Failure (WP4)


def entry_html(tool: str, entry: Entry, show_variant: bool) -> str:
    """One row in a tool's cell: its verdict and difference, linked to the row in the tool's
    table (with its title, and its scale, as the tooltip)."""
    row = entry.row
    tip = row["label"] + (f"; scale {row['tolerance']}" if row.get("tolerance") else "")
    difference = str(row.get("difference", ""))
    shown = (
        ""
        if difference in ("", "none")
        else f' <span class="diff">{html.escape(difference)}</span>'
    )
    variant = (
        f'<span class="variant">{html.escape(entry.variant)}</span>'
        if show_variant and entry.variant
        else ""
    )
    return (
        f'<div class="entry"><a href="#{row_anchor(tool, row["label"])}" '
        f'title="{html.escape(tip)}">{chip_html(row)}{shown}</a>{variant}</div>'
    )


# Why a tool has no row of a quantity the other scores, where it is not the design's own reason
# (a refusal): the quantities still scored for one tool only (evaluation #225, WP5).
UNSCORED: dict[str, dict[str, str]] = {
    "Position of every surface": {
        "raycrafter": "RayCrafter keeps only the surfaces that bend light, not Zemax's dummy and "
        "stop surfaces, so its surfaces are not paired with Zemax's one by one; its rays at the "
        "image, which every surface's place decides, are compared ray by ray"
    },
    "Largest ray radius on every surface": {
        "raycrafter": "RayCrafter's surfaces are not paired with Zemax's one by one (it keeps only "
        "those that bend light); its footprint on chosen surfaces is compared where a design "
        "names them (a collection optic)"
    },
    "Best focus": {
        "raycrafter": "Not scored apart: the RMS spot against focus row compares the whole curve, "
        "its lowest point included"
    },
    "Beam angle of each field (fields given as image heights)": {
        "optiland": "Optiland is given Zemax's image heights as they are; RayCrafter turns each "
        "into a beam angle, which is what this row checks"
    },
    "MTF, all wavelengths": {
        "optiland": "Optiland's MTF is compared at the primary wavelength only"
    },
    "Geometric MTF": {
        "optiland": "Only Optiland's diffraction MTF is compared, with Zemax's FFT MTF; its "
        "geometric MTF is not asked for here"
    },
    "Share of the light that gets through": {
        "optiland": "Optiland's share of the light is compared only on a collection optic"
    },
}


def missing_html(tool: str, why_missing: dict[str, str], quantity: str = "") -> str:
    """The "—" of a tool with no row of a quantity, the reason as its tooltip."""
    why = (
        why_missing.get(tool)
        or UNSCORED.get(quantity, {}).get(tool)
        or (
            f"{TOOL_NAMES[tool]}'s table has no row for this quantity on this design (it was not "
            "asked for here, or the tool gives none)"
        )
    )
    return f'<span class="missing" title="{html.escape(why)}">—</span>'


def causes_html(causes: dict[str, list[Cause]], tools_shown: int) -> str:
    """The cause cell: the cause of each entry that does not match, once each; "" where
    everything matches. Each is preceded by its tool's name, unless every tool with a result in
    the row (``tools_shown`` of them) has that one cause."""
    named: dict[str, list[Cause]] = {}
    for tool, found in causes.items():
        for cause in found:
            if cause not in named.setdefault(tool, []):
                named[tool].append(cause)
    every = [(tool, cause) for tool, found in named.items() for cause in found]
    if not every:
        return ""
    same = (
        len({(cause.name, cause.issue) for _tool, cause in every}) == 1
        and len({tool for tool, _cause in every}) == tools_shown
    )
    shown = every[:1] if same else every
    parts = []
    for tool, cause in shown:
        text = (
            '<span class="no-cause">no cause recorded</span>'
            if cause.key == NONE
            else cause_name_html(cause.name, cause.issue, DESIGN_PAGE_DEPTH)
        )
        prefix = "" if same else f'<span class="tool">{TOOL_NAMES[tool]}:</span> '
        parts.append(f'<div class="cause">{prefix}{text}</div>')
    return "".join(parts)


def row_html(
    merged_row: MergedRow,
    columns: tuple[str, ...],
    recorded: dict,
    why_missing: dict[str, str],
) -> str:
    """One quantity's row of the table: each tool's entries in the order of its own table (the
    file as authored before an adjusted system)."""
    cells = []
    causes: dict[str, list[Cause]] = {}
    for tool in columns:
        entries = merged_row.entries[tool]
        label = f' data-label="{TOOL_NAMES[tool]}"'
        if not entries:
            missing = missing_html(tool, why_missing, merged_row.title)
            cells.append(f'<td class="tool-cell"{label}>{missing}</td>')
            continue
        several = len(entries) > 1
        cells.append(
            f'<td class="tool-cell"{label}>'
            + "".join(entry_html(tool, entry, several) for entry in entries)
            + "</td>"
        )
        causes[tool] = [
            cause_record(entry.row, tool, recorded)
            for entry in entries
            if entry.row["result"] in ("fail", "partial", "unsure", DEFINITION, ANOTHER_VIEW)
        ]
    first_tool = next(tool for tool in columns if merged_row.entries[tool])
    first = merged_row.entries[first_tool][0].row["label"]
    title = link_label(html.escape(merged_row.title), first, first_tool)
    shown = sum(bool(merged_row.entries[tool]) for tool in columns)
    cause = causes_html({tool: causes.get(tool, []) for tool in columns}, shown)
    return (
        f'    <tr><th scope="row">{title}</th>{"".join(cells)}'
        f'<td class="cause-cell" data-label="Cause">{cause}</td></tr>'
    )


def table_of(
    merged_rows: list[MergedRow],
    columns: tuple[str, ...],
    recorded: dict,
    why_missing: dict[str, str],
) -> str:
    """The HTML table of some quantity rows."""
    head = "".join(f"<th>{TOOL_NAMES[tool]}</th>" for tool in columns)
    body = "\n".join(row_html(row, columns, recorded, why_missing) for row in merged_rows)
    return (
        '  <div class="scroll"><table class="side-by-side">\n'
        f"  <thead><tr><th>Quantity</th>{head}<th>Cause</th></tr></thead>\n  <tbody>\n"
        f"{body}\n  </tbody></table></div>"
    )


# Opens the closed table a link points into, as a browser may not (fragment navigation into a
# closed <details>), and on later clicks of such links.
OPEN_TARGET_SCRIPT = """  <script>
  (function () {
    function openTarget() {
      var target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
      for (var node = target; node; node = node.parentElement) {
        if (node.tagName === "DETAILS") { node.open = true; }
      }
      if (target) { target.scrollIntoView({block: "center"}); }
    }
    window.addEventListener("hashchange", openTarget);
    if (location.hash.indexOf("#row-") === 0) { openTarget(); }
  })();
  </script>"""


def section_html(
    rows_by_tool: dict[str, list[dict]],
    tallies_html: str,
    recorded: dict,
    raycrafter_first: bool = False,
    why_missing: dict[str, str] | None = None,
    columns: tuple[str, ...] | None = None,
) -> str:
    """The section of the page with the side-by-side table.

    Parameters
    ----------
    rows_by_tool : dict
        As ``merge`` takes it.
    tallies_html : str
        Each tool's counts, shown above the table.
    recorded : dict
        The design's ``failure_causes.recorded_causes``.
    raycrafter_first : bool
        RayCrafter's column first (a black-box page, CLAUDE.md "Kinds of design").
    why_missing : dict, optional
        ``{tool: why}`` where a tool has no row of most quantities for one reason (it refuses
        the file, or was not compared): the tooltip of its "—" in place of the general one.
    columns : tuple of str, optional
        The tools shown; default both. A black box shows RayCrafter's alone, as Optiland is not
        compared there.
    """
    why_missing = why_missing or {}
    if columns is None:
        columns = ("raycrafter", "optiland") if raycrafter_first else TOOLS
    merged_rows = merge(rows_by_tool)
    open_rows = sorted(
        (row for row in merged_rows if not row.matches()), key=lambda row: row.worst()
    )
    matching = [row for row in merged_rows if row.matches()]
    names = " and ".join(TOOL_NAMES[tool] for tool in columns)
    if len(columns) == 1:  # its own table, row by row, has the plain heading
        names += ", quantity by quantity,"
    parts = [
        f'<section id="side-by-side">\n  <h2>{names} against Zemax</h2>',
        f"  <p>One row per quantity, each against our own Zemax run. A result links to its row "
        f"in that tool's table below, with its note and scale. A dash: the tool has no such "
        f"row here (its tooltip says why).</p>\n{tallies_html}",
    ]
    if open_rows:
        parts.append(table_of(open_rows, columns, recorded, why_missing))
    else:
        everyone = "in both tools" if len(columns) > 1 else f"in {TOOL_NAMES[columns[0]]}"
        parts.append(f'  <p class="src">Every quantity matches Zemax {everyone}.</p>')
    if matching:
        count = len(matching)
        everywhere = all(row.entries[tool] for row in matching for tool in columns)
        where = "both tools" if everywhere else "every tool that scores them"
        if len(columns) == 1:
            where = TOOL_NAMES[columns[0]]
        more = "more " if open_rows else ""
        summary = f"{count} {more}{'quantity' if count == 1 else 'quantities'}, matching in {where}"
        parts.append(
            f'  <details class="drilldown"><summary>{summary}</summary>\n'
            f"{table_of(matching, columns, recorded, why_missing)}\n  </details>"
        )
    parts.append(OPEN_TARGET_SCRIPT)
    parts.append("</section>")
    return "\n".join(parts)
