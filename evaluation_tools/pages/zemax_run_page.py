"""The block of a page that compares with our own Zemax run: tables, figures and ``build``.

The verdict rows are made in ``zemax_run.py`` (and ``zemax_run_cases.py``); this module lays them
out as HTML for each tool, adds the figures, and returns the block and the counts for the landing
page.
"""

from __future__ import annotations

import html
from pathlib import Path

from evaluation_tools import retired
from evaluation_tools.designs import load_json
from evaluation_tools.failure_causes import recorded_causes
from evaluation_tools.pages import (
    definitions,
    raycrafter_curved,
    same_rays_rows,
    severity,
    side_by_side,
    tolerances,
    zemax_run_cases,
    zemax_spread,
)
from evaluation_tools.pages.comparison import (
    drilldown_html,
    tally_counts,
    tally_html,
    verdicts,
)
from evaluation_tools.pages.concise import more_html, split_more
from evaluation_tools.pages.diffraction_rows import strehl_explanation_html
from evaluation_tools.pages.psf_caption import (
    has_ideal_lens,
    optiland_caption,
)
from evaluation_tools.pages.psf_caption import raycrafter_caption as raycrafter_psf_caption
from evaluation_tools.pages.row_links import link_label, row_anchor
from evaluation_tools.pages.rows import (
    detail_html,
    failure_phrase,
    linked,
    not_compared_html,
    summary_of,
    tolerance_footnote,
)
from evaluation_tools.pages.side_by_side import TOOL_NAMES
from evaluation_tools.pages.verdict_tags import tags_html
from evaluation_tools.pages.working_conditions import conditions_of
from evaluation_tools.pages.zemax_run import (
    COMPARISON,
    CURVED,
    FIELD_SYSTEMS,
    GALVO_SYSTEMS,
    REPOSITORY,
    SYSTEM_TITLES,
    optiland_rows,
)
from evaluation_tools.pages.zemax_run_raycrafter import (
    PLACED_VIEWS,
    authored_galvo_rows,
    import_refused_rows,
    is_blocked_in_both,
    named_angles,
    raycrafter_rows,
)
from evaluation_tools.raycrafter_label import version_callout


# ------------------------------------------------------------------------- HTML ---
def table_html(rows: list[dict], tool: str = "raycrafter", closed: bool = False) -> str:
    """A tool's verdict table.

    By default its tally, then the rows that do not match, and the rest in a drill-down (see
    ``comparison.drilldown_html``). ``closed``: the whole table in one closed drill-down, the
    rows that do not match first, for a page whose side-by-side table (``side_by_side``) shows
    the results and counts and links to these rows for their notes and scales.
    """
    if not closed:
        tally = f'  <div class="tally">{tally_html(tally_counts(rows) | severity.tier_counts(rows))}</div>\n'
        return tally + drilldown_html(lambda part: verdict_table_of(part, tool), rows)
    ordered = sorted(rows, key=side_by_side.rank_of)
    return (
        f'  <details class="drilldown"><summary>{TOOL_NAMES[tool]}\'s {len(rows)} '
        f"{'row' if len(rows) == 1 else 'rows'}, with notes and scales</summary>\n"
        f"{verdict_table_of(ordered, tool)}\n  </details>"
    )


def verdict_table_of(rows: list[dict], tool: str = "raycrafter") -> str:
    """The verdict table of some rows of a tool's comparison with our own Zemax run. Each label
    links to the plot or table the row comes from (``row_links``)."""
    lines = []
    for entry in rows:
        flag = (
            f'<span class="flag">{html.escape(entry["flag"])}</span> '
            if entry.get("flag") and entry.get("route") != "shortcut"
            else ""
        )
        note = (
            f'{flag}<span class="src">{linked(summary_of(entry["note"]))}</span>'
            f"{detail_html(entry['note'])}"
            if entry["note"]
            else ""
        )
        chip = f"{severity.chip_html(entry)}{tags_html(entry)}"
        row_class = ' class="flagged"' if entry.get("flag") else ""
        anchor = row_anchor(tool, entry["label"])
        lines.append(
            f'    <tr id="{anchor}"{row_class}><td>'
            f'{link_label(html.escape(entry["label"]), entry["label"], tool)}{note}</td><td class="num">'
            f'{html.escape(entry["difference"])}</td><td class="num">'
            f"{scale_cell(entry)}</td><td>{chip}</td></tr>"
        )
    footnote = tolerance_footnote(rows)
    return (
        '  <div class="scroll"><table>\n  <thead><tr><th>Quantity</th>'
        '<th class="num">Largest difference from Zemax</th>'
        '<th class="num">Scale</th><th>Result</th></tr></thead>\n  <tbody>\n'
        + "\n".join(lines)
        + "\n  </tbody></table></div>"
        + (f'\n  <p class="table-note">{html.escape(footnote)}</p>' if footnote else "")
    )


def scale_cell(entry: dict) -> str:
    """A row's scale S as shown ("S = 0.02 waves"), with its match limit as hover text."""
    detail = entry.get("tolerance_detail")
    title = f' title="{html.escape(detail)}"' if detail else ""
    # "S = 0.02 waves" stays on one line; a long unit ("percentage points") may wrap after "S = 0.05".
    words = entry["tolerance"].split(" ")
    split_at = 3 if len(" ".join(words[3:])) > 8 else len(words)
    head, unit = " ".join(words[:split_at]), " ".join(words[split_at:])
    return (
        f'<span class="scale"{title}><span class="scale-value">{html.escape(head)}</span>'
        f"{' ' + html.escape(unit) if unit else ''}</span>"
    )


def figure_html(
    folder: str, path: str, caption: str, wide: bool = False, caption_html: str | None = None
) -> str:
    """One figure on a white plate; the caption says what is drawn.

    A ``wide`` figure (the spot comparison) is 50% wider than one of a pair, see ``style.css``.
    ``caption_html``, where given, is the caption's HTML (links in it); ``caption`` is then only
    the plain text of the image's alt attribute.
    """
    stem = Path(path).stem
    wide_class = ' class="wide"' if wide else ""
    visible, more = split_more(caption)
    shown = (
        html.escape(visible) + more_html(html.escape(more))
        if caption_html is None
        else caption_html
    )
    return (
        f'  <figure id="fig-{html.escape(stem)}"{wide_class}><div class="plate">'
        f'<img src="../{folder}/{html.escape(path)}" '
        f'alt="{html.escape(visible)}"></div><figcaption>{shown}</figcaption></figure>'
    )


def optiland_figures_html(
    figures: dict[str, str], ideal_lens: bool = False, raycrafter_psf: dict[str, str] | None = None
) -> str:
    """Optiland's plots: the galvo scan, then each system with fields.

    ``ideal_lens`` says whether the design has a paraxial surface; ``raycrafter_psf`` maps a
    system to the id of RayCrafter's PSF figure of the same system, for the diffraction
    figure's caption to link to.
    """
    folder = "optiland_analysis"
    parts = []
    if "galvo" in figures:
        parts += [
            '<section id="optiland-galvo">\n  <h2>Optiland: galvo scan</h2>\n'
            "  <p>The file exactly as authored. Red open circles are Zemax, amber is Optiland.</p>",
            figure_html(
                folder,
                figures["galvo"],
                "Chief-ray position, its departure from a straight line, RMS spot, and the worst "
                "distance of any ray from Zemax's, against galvo angle.",
            ),
            figure_html(
                folder,
                figures["galvo_spots"],
                "Spot diagrams about their centroids: Zemax (red dots) above, Optiland (amber dots) "
                "below. Same rays, so the RMS here counts every ray alike.",
                wide=True,
            ),
            "</section>",
        ]
    for system in FIELD_SYSTEMS:
        if f"{system}_fields" not in figures:
            continue
        title = SYSTEM_TITLES[system][0]
        parts += [
            f'<section id="optiland-{system.replace("_", "-")}">\n'
            f"  <h2>Optiland: {title[0].lower()}{title[1:]}</h2>",
            figure_html(
                folder,
                figures[f"{system}_fields"],
                "Against field. Red markers: Zemax. Amber lines: Optiland, from its rays and OPD "
                "with Zemax's meaning. Dark brown lines: Optiland's own analysis as it comes, "
                "where it differs. Solid and dashed lines of one colour are tangential and "
                "sagittal (field curvature) or f-tan and f-theta (distortion).",
            ),
        ]
        if f"{system}_diffraction" in figures:
            parts.append(
                figure_html(
                    folder,
                    figures[f"{system}_diffraction"],
                    "Optiland only (not RayCrafter): MTF and a section of the Huygens PSF "
                    "(scaled to its peak) at three fields.",
                    caption_html=optiland_caption(ideal_lens, (raycrafter_psf or {}).get(system)),
                )
            )
        parts.append("</section>")
    if "own_fields_afocal" in figures:
        parts += [
            '<section id="optiland-afocal">\n  <h2>Optiland: afocal image space</h2>',
            figure_html(
                folder,
                figures["own_fields_afocal"],
                "OPD of Zemax's rays against their distance from the pupil's centre: Optiland's "
                "default reference sphere, and its plane reference with the sign turned.",
            ),
            "</section>",
        ]
    return "\n".join(parts)


# Shown under every chessboard figure: Zemax's Image Simulation at its defaults (evaluation #193)
IMAGE_SIMULATION_WINDOW = (
    "Image Simulation cuts off a blur wider than its PSF window (32 pixels by default), and "
    "then looks too sharp (#193)."
)
RAYCRAFTER_CAPTIONS = {
    "galvo_scan": "Galvo scan with beams at the equivalent angles.",
    "rms_vs_field": "RMS spot radius against field angle.",
    "wavefront_vs_field": "Strehl ratio and RMS wavefront against field angle.",
    "distortion": "Distortion, f-tan and f-theta.",
    "image_simulation": (
        "A chessboard imaged by RayCrafter (geometric, one wavelength) and by Zemax: Geometric "
        "Image Analysis (its picture even in field angle, so straighter through a scan lens), "
        "and Image Simulation geometric and with diffraction. Each panel is "
        "scaled to its own brightest. Not scored. " + IMAGE_SIMULATION_WINDOW
    ),
    "grid_distortion": (
        "Grid distortion: the image of a square grid of field points in both programs (offsets "
        "from the ideal grid magnified as stated), and RayCrafter's distortion minus Zemax's at "
        "each of Zemax's points. Not scored."
    ),
    "field_curvature": (
        "Field curvature. Zemax's sign is turned only after an odd number of mirrors, which "
        "reverses its z (the legend says where)."
    ),
    "vignetting": "Light through, and relative illumination, against field angle.",
    "ray_fan": "Ray fan, last field.",
    "mtf_field_1": "MTF (one wavelength), first field.",
    "mtf_field_2": "MTF (one wavelength), second field.",
    "mtf_field_3": "MTF (one wavelength), third field.",
    "colour_mtf_field_3": "MTF (all wavelengths), third field.",
    "colour_mtf_field_5": "MTF (all wavelengths), last field.",
}


def psf_figure_html(figures: dict[str, str], name: str, sections: list[dict]) -> str:
    """RayCrafter's PSF figure ``name`` (wide, with its caption), or "" if there is none."""
    if name not in figures:
        return ""
    return figure_html(
        "raycrafter_analysis",
        figures[name],
        raycrafter_psf_caption(sections),
        wide=True,
    )


def raycrafter_figures_html(figures: dict[str, str], system: str, sections: list[dict]) -> str:
    """RayCrafter's plots with Zemax's points over them; ``sections`` are the numbers of the
    system's PSF figure."""
    folder = "raycrafter_analysis"
    shown = [
        figure_html(folder, figures[name], text)
        for name, text in RAYCRAFTER_CAPTIONS.items()
        if name in figures
    ]
    pairs = [
        '  <div class="pair">\n' + "\n".join(shown[i : i + 2]) + "\n  </div>"
        for i in range(0, len(shown), 2)
    ]
    if "psf_section" in figures:
        pairs.append(
            '  <div class="pair">\n'
            + psf_figure_html(figures, "psf_section", sections)
            + "\n  </div>"
        )
    where = "flat-image systems" if system == "field_sweep_flat_image" else "file's own fields"
    return (
        '<section id="raycrafter-plots">\n  <h2>RayCrafter: its own plots</h2>\n'
        "  <p>What RayCrafter's window and report draw, with Zemax's points over them (open "
        f"markers), on the {where}.</p>\n" + "\n".join(pairs) + "\n</section>"
    )


def systems_html(systems: list[str], raycrafter: dict, optiland_refused: bool = False) -> str:
    """The table of how Zemax was run: which systems, and which tool each tests (RayCrafter alone
    where Optiland refuses the file)."""
    rows = []
    for system in systems:
        title, what = SYSTEM_TITLES[system]
        tools = "Optiland" + (", RayCrafter" if system in raycrafter else "")
        if system == "as_authored_flat_image" and system in raycrafter:
            tools = "Optiland, RayCrafter (equivalent beams)"
        if optiland_refused:
            tools = tools.removeprefix("Optiland, ")
        rows.append(f"    <tr><td>{title}</td><td>{what}</td><td>{tools}</td></tr>")
    return (
        '  <div class="scroll"><table>\n'
        "  <thead><tr><th>System</th><th>What it is</th><th>Tests</th></tr></thead>\n  <tbody>\n"
        + "\n".join(rows)
        + "\n  </tbody></table></div>"
    )


def left_out_note_html(raycrafter: dict) -> str:
    """A paragraph naming the galvo angles left out of the chief-ray rows because both programs
    block the chief ray there; empty if there are none."""
    angles = raycrafter.get("as_authored", {}).get("angles", [])
    left_out = [angle["galvo_angle_deg"] for angle in angles if is_blocked_in_both(angle)]
    if not left_out:
        return ""
    return (
        f'  <p class="src">{html.escape(named_angles(left_out, "deg"))}: both programs block the '
        "chief ray (Zemax vignettes it, RayCrafter gives none), so those angles are left out of "
        "the chief-ray rows above.</p>\n"
    )


def strehl_sections_html(raycrafter: dict) -> str:
    """The explanation of the Strehl fields that are not comparable, for each system that has
    some (``diffraction_rows.strehl_explanation_html``); empty if none."""
    systems = [s for s in ("field_sweep_flat_image", "own_fields", CURVED) if s in raycrafter]
    sections = []
    for number, system in enumerate(systems):
        sweep = raycrafter[system]
        unit = sweep.get("field_unit", "deg")
        fields = [field for field in sweep.get("fields", []) if "strehl" in field]
        section = strehl_explanation_html(
            [
                {**field["strehl"], "pupil_mapping_residual": field.get("pupil_mapping_residual")}
                for field in fields
            ],
            [f"{field[f'field_{unit}']:g} {unit}" for field in fields],
            unit,
            anchor_suffix=f"-{system}" if len(systems) > 1 else "",
        )
        if section:
            sections.append(section)
    return "\n".join(sections)


def refusal_section_html(raycrafter: dict, rows: list[dict], closed: bool = False) -> str:
    """RayCrafter's section where it refuses the file as authored: the Fail row with its message,
    and nothing else, as nothing else can be compared. ``closed`` as ``table_html`` takes it."""
    return f"""<section id="verdict-raycrafter">
  <h2>RayCrafter against Zemax</h2>
  {version_callout(raycrafter["versions"])}
  <p>RayCrafter refuses the file as authored, so nothing of it can be compared with Zemax.</p>
{table_html(rows, closed=closed)}
</section>"""


def refused_before_zemax(design_dir: Path) -> dict | None:
    """RayCrafter's refusal of a design's file where Zemax has not been run on it yet; None if
    there is none.

    A refusal needs no Zemax run (``compare_raycrafter.refusal_of_file_as_authored``), so it is a
    Fail row, shown first and counted on the landing page, before the run as after it.

    Returns
    -------
    dict or None
        ``html`` (RayCrafter's section), ``raycrafter_counts``, ``raycrafter_rows``,
        ``not_matching`` (``{"RayCrafter": ...}``, its partial and fail rows, for the "Not
        working" box) and ``versions``.
    """
    path = design_dir / "raycrafter_analysis" / COMPARISON
    if not path.exists():
        return None
    raycrafter = load_json(path)
    if not raycrafter.get("import_refused"):
        return None
    row_notes = load_json(design_dir / "design.json").get("row_notes", {})
    rows = zemax_run_cases.with_notes(
        import_refused_rows(raycrafter), row_notes.get("raycrafter", {})
    )
    return {
        "html": refusal_section_html(raycrafter, rows),
        "raycrafter_counts": tally_counts(rows),
        "raycrafter_rows": verdicts(rows),
        "not_matching": {"RayCrafter": not_matching_rows(rows)},
        "versions": {k: raycrafter["versions"][k] for k in ("raycrafter", "raycrafter_commit")},
    }


def raycrafter_html(
    raycrafter: dict | None,
    optiland: dict,
    row_notes: dict[str, str] | None = None,
    intro: str = "",
    pop_folder: Path | None = None,
    closed: bool = False,
    retired_words: tuple[str, ...] = (),
) -> tuple[str, list[dict], dict | None, list[dict]]:
    """RayCrafter's section, its rows, the "Zemax disagrees with itself" parts of the page
    (``zemax_spread.parts_for``; None if the design is not affected) and the rows it does not
    score (listed apart as "Not compared"); a short note where it was not compared. ``intro``
    (HTML) goes under the heading, for a design RayCrafter is not given as a file (a black box,
    built from parts), whose notes say how it was built. ``closed``: its tables closed
    (``table_html``), below a side-by-side table."""
    if raycrafter is None:
        return (
            '<section id="verdict-raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
            "  <p>Not compared: RayCrafter's development branch refuses this file (see the box "
            "at the top of the page).</p>\n</section>",
            [],
            None,
            [],
        )
    if raycrafter.get("import_refused"):
        refused = zemax_run_cases.with_notes(import_refused_rows(raycrafter), row_notes or {})
        return refusal_section_html(raycrafter, refused, closed), refused, None, []
    spread_summary = zemax_spread.summarise(raycrafter)
    # The file as authored comes first, apart from any adjusted system: its galvo scan, and
    # its curved image where it has one. Notes are checked against every row at once.
    galvo_count = len(retired.without_retired_rows(authored_galvo_rows(raycrafter), retired_words))
    noted = zemax_run_cases.with_notes(
        zemax_spread.annotate_rows(
            retired.without_retired_rows(
                authored_galvo_rows(raycrafter) + raycrafter_rows(raycrafter, optiland),
                retired_words,
            ),
            spread_summary,
        ),
        row_notes or {},
    )
    if pop_folder and "own_fields" in raycrafter:
        noted = definitions.raycrafter_definitions(
            noted, raycrafter["own_fields"], pop_folder.parent / "own_fields"
        )
        noted = definitions.f_number_definition(
            noted, raycrafter["own_fields"], pop_folder.parent / "own_fields"
        )
        noted = same_rays_rows.with_same_rays(noted, raycrafter["own_fields"])
    noted = definitions.galvo_wavefront(noted)  # evaluation #269
    noted = definitions.collimated_zernike(noted)  # evaluation #5
    authored_rows, rows = noted[:galvo_count], noted[galvo_count:]
    # Rows with no verdict (not comparable) are listed apart and explained, not counted.
    unscored = [entry for entry in authored_rows + rows if not entry["result"]]
    authored_rows = [entry for entry in authored_rows if entry["result"]]
    # The rows with parts moved to where Zemax has them are not the file as authored: apart, after it
    placed_rows = [entry for entry in authored_rows if entry["label"] in PLACED_VIEWS]
    authored_rows = [entry for entry in authored_rows if entry["label"] not in PLACED_VIEWS]
    rows = [entry for entry in rows if entry["result"]]
    curved_all = (
        zemax_spread.annotate_rows(
            raycrafter_curved.labelled(raycrafter_rows(raycrafter, optiland, CURVED)),
            spread_summary,
        )
        if CURVED in raycrafter
        else []
    )
    unscored += [entry for entry in curved_all if not entry["result"]]
    curved_rows = [entry for entry in curved_all if entry["result"]]
    if curved_rows:
        authored_rows += curved_rows
        authored = raycrafter_curved.section_html(
            raycrafter,
            authored_rows,
            table_html(authored_rows, closed=closed),
            figure_html,
            psf_figure_html(
                raycrafter["figs"], "curved_psf_section", psf_sections_of(raycrafter, CURVED)
            ),
        )
    elif authored_rows:
        authored = f"  <h3>The file as authored</h3>\n{table_html(authored_rows, closed=closed)}\n"
    else:
        authored = ""
    if placed_rows:
        authored += (
            "  <h3>With the parts behind the tilted plate moved (not the file as authored)</h3>\n"
            f"{table_html(placed_rows, closed=closed)}\n"
        )
    authored += left_out_note_html(raycrafter)
    flat_heading = (
        "\n  <h3>With the image made flat (not the file as authored)</h3>" if curved_rows else ""
    )
    galvo = ""
    if "as_authored_flat_image" in raycrafter:
        galvo = (
            " Its import refuses a tilted galvo (raycrafter #168), so for the galvo scan it is "
            "given ordinary beams at the equivalent angles."
            if raycrafter.get("as_authored_import_refused")
            else " Here, as an extra comparison, the galvo scan is given ordinary beams at the "
            "equivalent angles; the scan of the file as authored is above."
        )
    # A black box is built from parts and every image is flat: nothing was made flat for it
    lead = (
        ""
        if "surrogate" in raycrafter
        else (f"  <p>The rows below are on a system with a flat image.{galvo}</p>\n")
    )
    flat_rows = f"{lead}{table_html(rows, closed=closed)}" if rows else ""
    notes = "".join(f"<li>{html.escape(n)}</li>" for n in raycrafter["import_notes"])
    intro_html = f"  {intro}\n" if intro else ""
    notes_title = (
        "How the design was built in RayCrafter"
        if "surrogate" in raycrafter
        else "What RayCrafter said when it imported the file"
    )
    spread = zemax_spread.parts_for(
        raycrafter, [*authored_rows, *placed_rows, *rows, *unscored], pop_folder
    )
    return (
        f"""<section id="verdict-raycrafter">
  <h2>RayCrafter against Zemax</h2>
{intro_html}  {version_callout(raycrafter["versions"])}
{authored}{flat_heading}
{flat_rows}
{not_compared_html(unscored, "raycrafter")}
  <details><summary>{notes_title}</summary><ul>{notes}</ul></details>
</section>
{strehl_sections_html(raycrafter)}""",
        authored_rows + placed_rows + rows,
        spread,
        unscored,
    )


def not_matching_rows(rows: list[dict]) -> list[dict]:
    """The label, verdict, note and what is wrong (``rows.failure_phrase``) of each partial and
    failing row, for a page's "Not working" box (``not_working_box.box_html``)."""
    return [
        {
            "label": entry["label"],
            "result": entry["result"],
            "note": entry.get("note", ""),
            "what": failure_phrase(str(entry["difference"]), entry.get("note", "")),
        }
        for entry in rows
        if entry["result"] in ("fail", "partial")
    ]


def run_when(design_dir: Path) -> str:
    """When Zemax was run on a design, from its ``run.json``: the date, and the time where the
    record has one (runs made before the time was recorded have the date only); "" if none."""
    path = design_dir / "Zemax_reference_output" / "run.json"
    if not path.exists():
        return ""
    record = load_json(path)
    return f"{record['date']} {record['time']}" if "time" in record else record["date"]


def psf_sections_of(raycrafter: dict, system: str) -> list[dict]:
    """The numbers of RayCrafter's PSF figure of one system (empty if it has none)."""
    return raycrafter.get(system, {}).get("psf_sections", [])


def psf_figure_ids(raycrafter: dict) -> dict[str, str]:
    """The id of RayCrafter's PSF figure of each system that has one, for Optiland's caption to
    link to: the curved image has its own, the other systems share the one of the page."""
    figures = raycrafter.get("figs", {})
    ids = {}
    for system in FIELD_SYSTEMS:
        name = "curved_psf_section" if system == CURVED else "psf_section"
        if name in figures and raycrafter.get(system, {}).get("psf_sections"):
            ids[system] = f"fig-{name}"
    return ids


def side_by_side_html(
    ours: list[dict],
    theirs: list[dict],
    theirs_unscored: list[dict],
    raycrafter: dict | None,
    optiland_refused: bool,
    design: dict,
    raycrafter_first: bool,
    optiland_shown: bool = True,
) -> str:
    """The side-by-side section (``side_by_side.section_html``): both tools' rows, those
    RayCrafter does not score included, each tool's counts above it, and why a tool has no row
    where one reason covers them all. Without ``optiland_shown`` (a black box), RayCrafter's
    column alone."""
    why_missing = {}
    if optiland_refused:
        why_missing["optiland"] = "Optiland refuses the file, so nothing else of it is compared"
    if raycrafter is None:
        why_missing["raycrafter"] = "RayCrafter was not compared: it refuses this file"
    elif raycrafter.get("import_refused"):
        why_missing["raycrafter"] = "RayCrafter refuses the file, so nothing else of it is compared"
    # Each tool's counts, with how its Fails split by severity (``pages/severity.py``)
    counts = {"optiland": tally_counts(ours) | severity.tier_counts(ours)} if optiland_shown else {}
    if raycrafter is not None:
        counts["raycrafter"] = tally_counts(theirs) | severity.tier_counts(theirs)
    order = ("raycrafter", "optiland") if raycrafter_first else ("optiland", "raycrafter")
    tallies = "\n".join(
        f'  <p class="tally-name">{TOOL_NAMES[tool]}</p>\n'
        f'  <div class="tally">{tally_html(counts[tool])}</div>'
        for tool in order
        if tool in counts
    )
    return side_by_side.section_html(
        {"optiland": ours, "raycrafter": theirs + theirs_unscored},
        f'  <div class="tallies">\n{tallies}\n  </div>',
        recorded_causes(design),
        raycrafter_first=raycrafter_first,
        why_missing=why_missing,
        columns=None if optiland_shown else ("raycrafter",),
    )


def build(
    design_dir: Path,
    optiland_intro: str | None = None,
    raycrafter_intro: str = "",
    tolerance_overrides: dict[str, tolerances.Tolerance] | None = None,
    raycrafter_first: bool = False,
    optiland_not_compared: str = "",
) -> dict | None:
    """The block of a page, and the counts for the landing page; None if there is no Zemax run.

    The block opens with the two tools side by side, quantity by quantity (``side_by_side``),
    then each tool's own table, closed, with the notes and scales its results link to.

    ``optiland_intro`` replaces the paragraph that says what the Optiland column is (for a
    black-box lens: a surrogate in Optiland, not the vendor's file), ``raycrafter_intro`` adds
    one under RayCrafter's heading (a black box built in RayCrafter from parts), and
    ``tolerance_overrides`` replaces some of the shared tolerances in the rows of both tools
    (``tolerances.SURROGATE``). ``raycrafter_first`` puts RayCrafter's column and counts first
    (a black-box page). ``optiland_not_compared`` (a sentence) says why Optiland is not compared
    on this design (a black box, ``retired.tool_retired``): its section is that sentence alone,
    and it has no column, rows, figures or counts. Its comparison file is still read where
    RayCrafter's rows use Zemax's numbers stored there (``zemax_trusted``).

    Returns
    -------
    dict or None
        ``html``, ``counts`` (Optiland; absent with ``optiland_not_compared``),
        ``raycrafter_counts`` (absent if RayCrafter was not compared), ``rows`` and
        ``raycrafter_rows`` (the rows behind the counts, see ``comparison.verdicts``),
        ``not_matching`` (the partial and fail rows of each tool,
        with their differences) and ``versions``.
    """
    optiland_path = design_dir / "optiland_analysis" / COMPARISON
    raycrafter_path = design_dir / "raycrafter_analysis" / COMPARISON
    if not optiland_path.exists():
        return None
    # Without the cases retired as meaningless, at every date (progress/retired.json)
    optiland = retired.load_results(optiland_path, design_dir)
    raycrafter = (
        retired.load_results(raycrafter_path, design_dir) if raycrafter_path.exists() else None
    )
    design = load_json(design_dir / "design.json")
    row_notes = design.get("row_notes", {})
    retired_words = retired.retired_row_words(design_dir)  # rows that mean nothing here
    conditions = conditions_of(design, raycrafter, optiland)
    with (
        tolerances.overridden(tolerance_overrides or {}),
        tolerances.working_conditions(conditions),
    ):
        ours = zemax_run_cases.with_notes(
            retired.without_retired_rows(optiland_rows(optiland), retired_words),
            row_notes.get("optiland", {}),
        )
    with (
        tolerances.overridden(tolerance_overrides or {}),
        tolerances.working_conditions(conditions),
    ):
        theirs_html, theirs, spread, theirs_unscored = raycrafter_html(
            raycrafter,
            optiland,
            row_notes.get("raycrafter", {}),
            raycrafter_intro,
            design_dir / "Zemax_reference_output" / "pop",
            closed=True,
            retired_words=retired_words,
        )
    if spread:
        theirs_html += "\n" + spread["section"]
    if optiland_not_compared:
        ours = []
    shown = (*GALVO_SYSTEMS, *FIELD_SYSTEMS, "own_fields_afocal")
    compared = raycrafter or {}
    # Not compared at all is, for the systems and side-by-side tables, like refusing the file
    optiland_refused = bool(optiland.get("import_refused")) or bool(optiland_not_compared)
    systems = [s for s in shown if s in (compared if optiland_refused else optiland)]
    folder = f"{REPOSITORY}/designs/{design_dir.parent.name}/{design_dir.name}"
    when = run_when(design_dir) or optiland["zemax_run"]
    system = next((s for s in ("field_sweep_flat_image", "own_fields") if s in compared), "")
    raycrafter_plots = (
        raycrafter_figures_html(raycrafter["figs"], system, psf_sections_of(compared, system))
        if raycrafter and raycrafter["figs"]
        else ""
    )
    intro = optiland_intro or (
        f"""<p>Optiland {html.escape(optiland["versions"]["optiland"])}, as released, with the file
  preparation and patches listed under "Optiland issues found". Nothing here uses RayCrafter. Each
  row is the largest difference from our own Zemax run (OpticStudio
  {html.escape(optiland["versions"]["opticstudio"])}) over every galvo angle or field of every
  system below.</p>"""
    )
    if optiland_refused:
        intro = (
            f"<p>Optiland {html.escape(optiland['versions']['optiland'])} refuses the file as "
            "authored, so nothing of it can be compared with Zemax: one Fail.</p>"
        )
    side_html = side_by_side_html(
        ours,
        theirs,
        theirs_unscored,
        raycrafter,
        optiland_refused,
        design,
        raycrafter_first,
        optiland_shown=not optiland_not_compared,
    )
    optiland_section = (
        f'<section id="verdict-optiland">\n  <h2>Optiland</h2>\n  <p>{optiland_not_compared}</p>'
        "\n</section>"
        if optiland_not_compared
        else f"""<section id="verdict-optiland">
  <h2>Optiland against Zemax</h2>
  {intro}
{table_html(ours, "optiland", closed=True)}
</section>"""
    )
    optiland_plots = (
        ""
        if optiland_not_compared
        else optiland_figures_html(
            optiland["figs"], has_ideal_lens(design_dir), psf_figure_ids(compared)
        )
    )
    body = f"""{retired.note_html(design_dir)}
{side_html}

{optiland_section}

{theirs_html}

<section id="zemax-run">
  <h2>How Zemax was run</h2>
  <p>By <code>make_zemax_reference.py</code>, the same way for every design, on
  {when}.
  What is asked for, and which tool each result tests, is in
  <a href="{folder}/zemax_analyses.md">zemax_analyses.md</a>; every file is in
  <a href="{folder}/Zemax_reference_output">Zemax_reference_output</a>.</p>
{systems_html(systems, compared, optiland_refused)}
</section>

{optiland_plots}

{raycrafter_plots}
"""
    result = {
        "html": body,
        "not_matching": {} if optiland_not_compared else {"Optiland": not_matching_rows(ours)},
        "versions": {"opticstudio": optiland["versions"]["opticstudio"]},
        "when": run_when(design_dir),
    }
    if not optiland_not_compared:
        result |= {"counts": tally_counts(ours), "rows": verdicts(ours)}
    if spread:
        result["zemax_spread"] = spread
    if raycrafter:
        result["raycrafter_counts"] = tally_counts(theirs)
        result["raycrafter_rows"] = verdicts(theirs)
        result["not_matching"]["RayCrafter"] = not_matching_rows(theirs)
        result["versions"].update(
            {k: raycrafter["versions"][k] for k in ("raycrafter", "raycrafter_commit")}
        )
    return result
