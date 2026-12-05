"""Build the page of a black-box lens (``designs/blackbox/<lens>/``, evaluation #26).

The page is the comparison of the lens's surrogate, in Optiland, with our own Zemax run of the
vendor's black box (``optiland_analysis/zemax_comparison.json``, written by
``blackbox/compare_zemax.py``), in the shared page frame. ``HTML_summary/template.html`` holds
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

    Raises
    ------
    SystemExit
        If the design has no comparison yet.
    """
    design = load_json(design_dir / "design.json")
    path = design_dir / COMPARISON
    if not path.exists():
        raise SystemExit(f"{path} is missing: run evaluation_tools.blackbox.compare_zemax")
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

    template = (design_dir / "HTML_summary" / "template.html").read_text(encoding="utf-8")
    body = template.replace("@@ZEMAX_RUN@@", run["html"])
    body = move_section_before(body, "zemax-run", "reproduce")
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
