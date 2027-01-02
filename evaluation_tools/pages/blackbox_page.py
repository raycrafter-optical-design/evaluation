"""Build the page of a black-box lens (``designs/blackbox/<lens>/``, evaluation #26).

RayCrafter comes first (CLAUDE.md): at the top, Zemax's 2D layout of the box above RayCrafter's
(``layouts_html``, at one scale), then RayCrafter's comparison with Zemax
(``raycrafter_analysis/zemax_comparison.json``, written by ``blackbox/raycrafter_comparison.py``:
the design built in RayCrafter from parts), in the shared page frame, held to the surrogate's
limits (``tolerances.SURROGATE``).

Optiland is not compared (evaluation #225, WP3f; ``progress/retired.json``): it cannot read a
vendor's black box, and the surrogate in Optiland tested our ray-transfer plugin, not Optiland.
The page says so in one line (``OPTILAND_NOT_COMPARED``). ``blackbox/compare_zemax.py`` still
writes ``optiland_analysis/zemax_comparison.json``: it holds the surrogate's own checks against
Zemax, the run's facts shown under the title, and Zemax's numbers that RayCrafter's rows use.
``HTML_summary/template.html`` holds the design's own sections, with ``@@ZEMAX_RUN@@`` where the
verdict tables and figures go and ``$GENERATED`` for the date. ``design.json`` gives the title,
summary, lede and the hand-written causes (``not_working``) that the "Not working" box groups
the rows by (``not_working_box.py``).
"""

from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

from evaluation_tools import retired
from evaluation_tools.designs import load_json
from evaluation_tools.pages import crop_layout, same_rays_rows, tolerances, zemax_run_page
from evaluation_tools.pages.concise import MORE_MARK
from evaluation_tools.pages.design_layout import move_section_before
from evaluation_tools.pages.downloads import insert_downloads
from evaluation_tools.pages.generic_page import FRAME_PATH, navigation_html, not_working_html
from evaluation_tools.pages.output import write_page
from evaluation_tools.pages.progress_section import insert_design_progress
from evaluation_tools.pages.upstream_links import link_upstream_issues
from evaluation_tools.raycrafter_label import raycrafter_label

ZEMAX_SOURCE = (
    "our own Zemax run of the vendor's black box, in <code>Zemax_reference_output/</code>"
)
COMPARISON = Path("optiland_analysis") / "zemax_comparison.json"
ZEMAX_LAYOUT = Path("Zemax_layouts") / "cross_section.png"  # save_zemax_layouts.py
PAGE_FOLDER = "HTML_summary"  # where index.html is: the cropped picture goes beside it
RAYCRAFTER_COMPARISON = Path("raycrafter_analysis") / "zemax_comparison.json"
RAYCRAFTER_LAYOUT = Path("raycrafter_analysis") / "figs" / "layout.png"
OPTILAND = "surrogate"  # the name of Optiland's comparison of a black box in retired.json
OPTILAND_NOT_COMPARED = (
    "Optiland cannot read a vendor's Zemax black box (no program other than Zemax can), so it "
    "is not compared."
)


def zemax_picture(design_dir: Path) -> Path | None:
    """The picture of the box to show: the first that ``save_zemax_layouts.py`` could save
    (``views_saved`` is in its order of preference); None if there is none."""
    folder = design_dir / ZEMAX_LAYOUT.parent
    names = [ZEMAX_LAYOUT.stem]
    if (folder / "layouts.json").exists():
        names = load_json(folder / "layouts.json").get("views_saved", names)
    return next((folder / f"{n}.png" for n in names if (folder / f"{n}.png").exists()), None)


def zemax_layout_html(design_dir: Path, picture: Path) -> str:
    """Zemax's picture of the box, cropped, with what it shows: which of Zemax's layouts, and that
    it is of the unfolded file where it is."""
    settings = design_dir / "zemax_analyses.json"
    inserted = settings.exists() and "inserted_surfaces" in load_json(settings)
    what = "the vendor's black box" + (", with the lenses inserted behind it" if inserted else "")
    if picture.stem.startswith(ZEMAX_LAYOUT.stem):
        # Zemax's picture is a whole page: the page shows a copy cropped to the drawing
        cropped = crop_layout.cropped_layout(picture, design_dir / PAGE_FOLDER)
        view, name = "Cross-Section, rays by field, cropped to the drawing", "2D layout"
    else:
        cropped = crop_layout.cropped_view(picture, design_dir / PAGE_FOLDER)
        view = "3D layout from the side, as it saved no Cross-Section; not to RayCrafter's scale"
        name = "3D layout"
    unfolded = ""
    if "_unfolded" in picture.stem:
        unfolded = (
            " <b>This is the unfolded file, not the file as authored:</b> its scan mirrors are "
            "removed and the path made straight."
        )
    return (
        f'<figure><div class="plate"><img src="{cropped.name}" '
        f'alt="Zemax\'s {name} of the black box, rays coloured by field"></div>'
        f"<figcaption>Zemax: {what} ({view}).{unfolded}</figcaption>"
        "</figure>"
    )


def layouts_html(design_dir: Path) -> str:
    """Zemax's 2D layout of the box above RayCrafter's, at one scale: what a reader looks at
    first."""
    picture = zemax_picture(design_dir)
    if picture:
        zemax = zemax_layout_html(design_dir, picture)
    else:
        zemax = (
            "<p>Zemax's 2D layout has not been saved yet. On the Zemax PC, in "
            "<code>evaluation_tools\\from_zemax\\</code>: <code>uv run save_zemax_layouts.py "
            f"{html.escape(design_dir.name)}</code>.</p>"
        )
    if (design_dir / RAYCRAFTER_LAYOUT).exists():
        raycrafter = (
            f'<figure><div class="plate"><img src="../{RAYCRAFTER_LAYOUT.as_posix()}" '
            'alt="RayCrafter\'s 2D layout of the same system, built from parts"></div>'
            "<figcaption>RayCrafter: the same system built from parts (its ray diagram, "
            "drawn to Zemax's scale). RayCrafter draws the box as wide as the beam its "
            "surrogate was fitted to, not as Zemax's aperture.</figcaption></figure>"
        )
    else:
        raycrafter = (
            "<p><b>RayCrafter:</b> no layout yet: <code>uv run python -m "
            "evaluation_tools.blackbox.raycrafter_comparison "
            f"designs/blackbox/{html.escape(design_dir.name)}</code>.</p>"
        )
    return (
        '<section id="layouts">\n  <h2>Layout: Zemax and RayCrafter</h2>\n  '
        + zemax
        + "\n  "
        + raycrafter
        + "\n</section>\n\n"
    )


def raycrafter_html(design_dir: Path) -> str:
    """RayCrafter's place on a page of a design it has not been compared on yet."""
    return (
        '<section id="raycrafter">\n  <h2>RayCrafter against Zemax</h2>\n'
        "  <p>Not compared yet. Its rows go here, before Optiland's, against the same Zemax run: "
        "<code>uv run python -m evaluation_tools.blackbox.raycrafter_comparison "
        f"designs/blackbox/{html.escape(design_dir.name)}</code>.</p>\n</section>\n\n"
    )


def raycrafter_intro(comparison: dict) -> str:
    """What the RayCrafter column is on this page: the design built from parts, not the file."""
    check = comparison["surrogate"]
    commit = comparison["versions"]["raycrafter_commit"][:8]
    return (
        "<p>The design built in RayCrafter from parts, as a user would: the box from the "
        f"catalogue (vendor Whitebox, <code>{html.escape(check['part_number'])}</code>), any "
        "lenses behind it, and Zemax's beam, fields, wavelengths and image plane. Not the "
        "vendor's file, which RayCrafter cannot read. Rows are held to the limits of evaluation "
        f"#33 for a surrogate.{MORE_MARK}Each row is the largest difference from our own Zemax "
        "run over every field below. RayCrafter's packaged surrogate is the one validated here: "
        f"SHA-256 of its canonical JSON <code>{check['packaged_sha256'][:12]}</code>, the same "
        f"as <code>{html.escape(check['validated_file'])}</code> (RayCrafter {commit}).</p>"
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
    against Zemax (the side-by-side table, RayCrafter's column first, then its own table), then
    the rest (the surrogate in Optiland), with how Zemax was run before the reproduction.

    Where RayCrafter was compared, its section (``verdict-raycrafter``, from the shared run
    block) is moved up; where not, the shared block's note (which speaks of a file RayCrafter
    refuses) gives way to ``raycrafter_html``.
    """
    generic = re.compile(r'<section id="verdict-raycrafter">.*?</section>\n*', re.S)
    match = generic.search(body)
    # Compared where RayCrafter's comparison exists; the section's text cannot tell, as a row
    # with no verdict is listed under a "Not compared" heading inside it.
    compared = match is not None and (design_dir / RAYCRAFTER_COMPARISON).exists()
    if compared:
        body = layouts_html(design_dir) + body
        body = move_section_before(body, "verdict-raycrafter", "surrogate")
        body = move_section_before(body, "side-by-side", "verdict-raycrafter")
        if 'id="same-rays"' in body:  # why numbers differ, before the numbers
            body = move_section_before(body, "same-rays", "side-by-side")
    else:
        body = layouts_html(design_dir) + raycrafter_html(design_dir) + generic.sub("", body)
    return move_section_before(body, "zemax-run", "reproduce")


def raycrafter_first(failing: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The failing rows of each tool with RayCrafter's first, as the page's order asks."""
    return dict(sorted(failing.items(), key=lambda item: item[0] != "RayCrafter"))


def meta_html(design: dict, comparison: dict, run: dict) -> str:
    """The row of small facts under the title."""
    system = comparison["own_fields"]
    surrogate = comparison["surrogate"]
    unit = system["field_unit"]
    fields = ", ".join(f"{field[f'field_{unit}']:g}" for field in system["fields"])
    parts = [
        *([raycrafter_label(run["versions"])] if "raycrafter_commit" in run["versions"] else []),
        f"λ <b>{system['wavelength_um']:g} µm</b> (primary)",
        f"fields <b>{fields}{'°' if unit == 'deg' else ' mm (image height)'}</b>",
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
    The entry has RayCrafter's counts only: Optiland is not compared on a black box
    (``retired.tool_retired``). A design not compared with Zemax yet (Zemax not run, or not
    compared since), or whose Zemax run is retired (``retired.run_retired``: the lenses behind
    the box were changed since), has no counts and no page: it is listed as waiting.
    """
    design = load_json(design_dir / "design.json")
    if retired.run_retired(design_dir):
        # a run of lenses since replaced (progress/retired.json): not scored at any date, as if
        # Zemax had not been run, until Zemax is run on the new system
        return {"design": design, "dir_name": design_dir.name, "new_system": True}
    path = design_dir / COMPARISON
    raycrafter_path = design_dir / RAYCRAFTER_COMPARISON
    optiland_retired = retired.tool_retired(design_dir, OPTILAND) is not None
    compared = path.exists() and (raycrafter_path.exists() or not optiland_retired)
    if not compared:
        zemax_run = (design_dir / "Zemax_reference_output" / "run.json").exists()
        return {"design": design, "dir_name": design_dir.name, "zemax_run": zemax_run}
    comparison = load_json(path)
    run = zemax_run_page.build(
        design_dir,
        optiland_intro=surrogate_intro(comparison),
        raycrafter_intro=raycrafter_intro(load_json(raycrafter_path))
        if raycrafter_path.exists()
        else "",
        tolerance_overrides=tolerances.SURROGATE,
        raycrafter_first=True,
        optiland_not_compared=OPTILAND_NOT_COMPARED if optiland_retired else "",
    )
    entry = {"design": design, "dir_name": design_dir.name}
    if "counts" in run:  # the surrogate in Optiland, where it is not retired (a past version)
        entry |= {"counts": run["counts"], "rows": run["rows"]}
    if "raycrafter_counts" in run:
        entry |= {
            "raycrafter_counts": run["raycrafter_counts"],
            "raycrafter_rows": run["raycrafter_rows"],
        }
    if not write:
        return entry

    template_path = design_dir / "HTML_summary" / "template.html"
    if not template_path.exists():
        raise SystemExit(f"{template_path} is missing: a page needs its hand-written template")
    template = template_path.read_text(encoding="utf-8")
    # The table of a lens whose stop is inside (the Avocado): no other template has the mark
    template = template.replace(
        "@@SAME_RAYS@@", same_rays_rows.summary_html(run.get("raycrafter_rows", []))
    )
    body = ordered_body(design_dir, template.replace("@@ZEMAX_RUN@@", run["html"]))
    frame = FRAME_PATH.read_text(encoding="utf-8")
    page = (
        frame.replace("@@TITLE@@", html.escape(design["title"]))
        .replace("@@KIND@@", "Black box")
        .replace("@@ZEMAX_SOURCE@@", ZEMAX_SOURCE)
        .replace("@@LEDE@@", design["lede"])
        .replace("@@OPTILAND_VERSION@@", html.escape(design["optiland_version"]))
        .replace("@@META@@", meta_html(design, comparison, run))
        .replace("@@NAV@@", navigation_html(body))
        .replace(
            "@@NOT_WORKING@@",
            not_working_html(design, raycrafter_first(run["not_matching"])),
        )
        .replace("@@BODY@@", body)
    )
    page = re.sub(r"<!--VIEWER-->.*?<!--/VIEWER-->", "", page, flags=re.S)  # no 3D viewer
    page = page.replace(
        "evaluation_tools/pages/generic_page.py", "evaluation_tools/pages/blackbox_page.py"
    )
    page = page.replace("$GENERATED", date.today().isoformat())
    page = link_upstream_issues(page)
    page = insert_downloads(page, design_dir)
    page = insert_design_progress(page, design_dir)
    write_page(design_dir / "HTML_summary" / "index.html", page)
    return entry
