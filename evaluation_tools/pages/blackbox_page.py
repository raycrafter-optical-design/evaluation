"""Build the page of a black-box lens (``designs/blackbox/<lens>/``, evaluation #26).

RayCrafter comes first (CLAUDE.md): at the top, Zemax's 2D layout of the box above RayCrafter's
(``layouts_html``), then RayCrafter's comparison with Zemax (``raycrafter_html``), and only then
the comparison of the lens's surrogate, in Optiland, with our own Zemax run of the vendor's black
box (``optiland_analysis/zemax_comparison.json``, written by ``blackbox/compare_zemax.py``), in
the shared page frame. Until RayCrafter can load a surrogate (raycrafter #266), its places say
so. ``HTML_summary/template.html`` holds
the design's own sections, with ``@@ZEMAX_RUN@@`` where the verdict tables and figures go and
``$GENERATED`` for the date. ``design.json`` gives the title, summary, lede and the hand-written
"What we know about them" list (``not_working``).
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.pages import tolerances, zemax_run_page
from evaluation_tools.pages.concise import MORE_MARK
from evaluation_tools.pages.design_layout import move_section_before
from evaluation_tools.pages.generic_page import FRAME_PATH, navigation_html, not_working_html
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.upstream_links import link_upstream_issues

ZEMAX_SOURCE = (
    "our own Zemax run of the vendor's black box, in <code>Zemax_reference_output/</code>"
)
COMPARISON = Path("optiland_analysis") / "zemax_comparison.json"
ZEMAX_LAYOUT = Path("Zemax_layouts") / "cross_section.png"  # save_zemax_layouts.py
RAYCRAFTER_ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/266"
NOT_IN_RAYCRAFTER = (
    f'RayCrafter cannot load a black box yet (<a href="{RAYCRAFTER_ISSUE}">raycrafter #266</a>)'
)


def layouts_html(design_dir: Path) -> str:
    """Zemax's 2D layout of the box above RayCrafter's: what a reader looks at first."""
    if (design_dir / ZEMAX_LAYOUT).exists():
        settings = design_dir / "zemax_analyses.json"
        inserted = settings.exists() and "inserted_surfaces" in load_json(settings)
        what = "the vendor's black box" + (
            ", with the lenses inserted behind it" if inserted else ""
        )
        zemax = (
            f'<figure><div class="plate"><img src="../{ZEMAX_LAYOUT.as_posix()}" '
            'alt="Zemax\'s 2D layout of the black box, rays coloured by field"></div>'
            f"<figcaption>Zemax: {what} (Cross-Section, rays by field).</figcaption>"
            "</figure>"
        )
    else:
        zemax = (
            "<p>Zemax's 2D layout has not been saved yet. On the Zemax PC, in "
            "<code>evaluation_tools\\from_zemax\\</code>: <code>uv run save_zemax_layouts.py "
            f"{html.escape(design_dir.name)}</code>.</p>"
        )
    return (
        '<section id="layouts">\n  <h2>Layout: Zemax and RayCrafter</h2>\n  '
        + zemax
        + f"\n  <p><b>RayCrafter:</b> no layout. {NOT_IN_RAYCRAFTER}.</p>\n</section>\n\n"
    )


def raycrafter_html() -> str:
    """RayCrafter's comparison with Zemax: its place, until RayCrafter can load the box."""
    return (
        '<section id="raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
        f"  <p>Not compared: {NOT_IN_RAYCRAFTER}. When it can, its rows go here, before "
        "Optiland's, against the same Zemax run.</p>\n</section>\n\n"
    )


def surrogate_intro(comparison: dict) -> str:
    """What the Optiland column is on this page: the surrogate, not the vendor's file."""
    surrogate = comparison["surrogate"]
    low, high = surrogate["wavelengths_um"]
    return (
        "<p>The surrogate of the box in Optiland "
        f"{html.escape(comparison['versions']['optiland'])}, with Zemax's other surfaces, "
        "aperture, fields, wavelengths and apodization; not the vendor's file, which Optiland "
        "cannot read. Each row is the largest difference from our own Zemax run "
        f"(OpticStudio {html.escape(comparison['versions']['opticstudio'])}) over every field "
        f"below.{MORE_MARK}The surrogate: {surrogate['sampled_wavelengths']} wavelengths sampled "
        f"from {low:g} to {high:g} µm, file <code>{html.escape(surrogate['file'])}</code>, "
        f"SHA-256 <code>{surrogate['sha256'][:12]}</code>. Rays, OPD, RMS wavefront and Strehl "
        "ratio are held to the limits evaluation #33 sets for a surrogate (shown in each row), "
        "not to the rounding-level limits of a tool reading the same file; the other rows keep "
        "the shared limits.</p>"
    )


def ordered_body(design_dir: Path, body: str) -> str:
    """The page's sections in the order CLAUDE.md asks for: the two layouts, then RayCrafter
    against Zemax, then the rest (the surrogate in Optiland), with how Zemax was run before the
    reproduction.

    Where RayCrafter was compared, its section (``verdict-raycrafter``, from the shared run
    block) is moved up; where not, the shared block's note (which speaks of a file RayCrafter
    refuses) gives way to ``raycrafter_html``.
    """
    generic = re.compile(r'<section id="verdict-raycrafter">.*?</section>\n*', re.S)
    match = generic.search(body)
    compared = match is not None and "Not compared" not in match[0]
    if compared:
        body = layouts_html(design_dir) + body
        body = move_section_before(body, "verdict-raycrafter", "surrogate")
    else:
        body = layouts_html(design_dir) + raycrafter_html() + generic.sub("", body)
    return move_section_before(body, "zemax-run", "reproduce")


def meta_html(design: dict, comparison: dict, run: dict) -> str:
    """The row of small facts under the title."""
    system = comparison["own_fields"]
    surrogate = comparison["surrogate"]
    fields = ", ".join(f"{field['field_deg']:g}" for field in system["fields"])
    parts = [
        f"optiland <b>{html.escape(comparison['versions']['optiland'])}</b>",
        f"λ <b>{system['wavelength_um']:g} µm</b> (primary)",
        f"fields <b>{fields}°</b>",
        f"surrogate <b>{surrogate['wavelengths_um'][0]:g} to {surrogate['wavelengths_um'][1]:g} "
        "µm</b>",
        f"Zemax <b>{html.escape(run['versions']['opticstudio'])}</b> (our run)",
    ]
    if run["when"]:
        parts.append(f"Zemax run <b>{html.escape(run['when'])}</b>")
    if design.get("source"):
        parts.append(f'<a href="{html.escape(design["source"])}">vendor page</a>')
    return "\n".join(f"    <span>{part}</span>" for part in parts)


def build_design(design_dir: Path, write: bool = True) -> dict:
    """Write ``HTML_summary/index.html`` of one black-box lens; return its landing entry.

    With ``write=False`` nothing is written: only the entry is returned (``scoreboard.py``).
    A design whose surrogate has not been compared with Zemax yet (Zemax not run, or not
    compared since) has no counts and no page: it is listed as waiting.
    """
    design = load_json(design_dir / "design.json")
    path = design_dir / COMPARISON
    if not path.exists():
        zemax_run = (design_dir / "Zemax_reference_output" / "run.json").exists()
        return {"design": design, "dir_name": design_dir.name, "zemax_run": zemax_run}
    comparison = load_json(path)
    run = zemax_run_page.build(
        design_dir,
        optiland_intro=surrogate_intro(comparison),
        tolerance_overrides=tolerances.SURROGATE,
    )
    entry = {
        "design": design,
        "counts": run["counts"],
        "rows": run["rows"],
        "dir_name": design_dir.name,
    }
    if not write:
        return entry

    template_path = design_dir / "HTML_summary" / "template.html"
    if not template_path.exists():
        raise SystemExit(f"{template_path} is missing: a page needs its hand-written template")
    template = template_path.read_text(encoding="utf-8")
    body = ordered_body(design_dir, template.replace("@@ZEMAX_RUN@@", run["html"]))
    frame = FRAME_PATH.read_text(encoding="utf-8")
    page = (
        frame.replace("@@TITLE@@", html.escape(design["title"]))
        .replace("@@TOOLS@@", "a surrogate in Optiland")
        .replace("@@ZEMAX_SOURCE@@", ZEMAX_SOURCE)
        .replace("@@LEDE@@", design["lede"])
        .replace("@@META@@", meta_html(design, comparison, run))
        .replace("@@NAV@@", navigation_html(body))
        .replace("@@NOT_WORKING@@", not_working_html(design, run["failing"]))
        .replace("@@BODY@@", body)
    )
    page = re.sub(r"<!--VIEWER-->.*?<!--/VIEWER-->", "", page, flags=re.S)  # no 3D viewer
    page = page.replace(
        "evaluation_tools/pages/generic_page.py", "evaluation_tools/pages/blackbox_page.py"
    )
    page = page.replace("$GENERATED", date.today().isoformat())
    page = link_upstream_issues(page)
    write_page(design_dir / "HTML_summary" / "index.html", page)
    return entry
