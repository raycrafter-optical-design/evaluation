"""Links from a verdict row's label to the plot or table on the page that the row is computed from.

A renderer writes a row's label with ``link_label``, which leaves a marker for an address
(``#row~<tool>~<label>``). ``resolve_row_links`` runs once on the finished page (see
``pages/output.write_page``): it knows which ids the page has, so it replaces each marker by the
first id of the row's candidate list that exists, then by the table of numbers, then by the
verdict section. A figure's id is ``fig-<file name>`` (``zemax_run_page.figure_html``). Every
verdict row therefore links to something that exists, and the test ``tests/test_unit/test_row_links.py``
checks it on every built page.
"""

from __future__ import annotations

import html
import re
from urllib.parse import quote, unquote

MARKER = "#row~"

# Optiland's plots, for rows of Optiland's table (tool "optiland"); they come second otherwise.
OPTILAND_FIELD_PLOTS = (
    "fig-zemax_own_fields_fields",
    "fig-zemax_field_sweep_fields",
    "fig-zemax_field_sweep_flat_image_fields",
)
OPTILAND_DIFFRACTION_PLOTS = (
    "fig-zemax_own_fields_diffraction",
    "fig-zemax_field_sweep_diffraction",
    "fig-zemax_field_sweep_flat_image_diffraction",
)

# Rules, first match wins: (label pattern, plots for RayCrafter and unspecified, plots for
# Optiland, sections to fall back on). Candidates are id prefixes.
Rule = tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]
RULES: list[Rule] = [
    (r"^Footprint at surface", ("fig-footprint_surface_",), (), ("footprint",)),
    (r"Zemax reads", (), (), ("zemax-run",)),
    (r"^Curved image.*(RMS spot)", ("fig-curved_rms_vs_field",), (), ("curved-image",)),
    (
        r"^Curved image.*(RMS wavefront|Strehl)",
        ("fig-curved_wavefront_vs_field",),
        (),
        ("curved-image",),
    ),
    (r"^Curved image", ("fig-curved_rms_vs_field",), (), ("curved-image",)),
    (
        r"galvo|Wavefront with the galvo",
        ("fig-galvo_scan",),
        ("fig-zemax_galvo_scan",),
        ("optiland-galvo",),
    ),
    (
        r"Afocal|afocal",
        ("fig-zemax_afocal_wavefront",),
        ("fig-zemax_afocal_wavefront",),
        ("optiland-afocal",),
    ),
    (
        r"MTF.*all wavelengths",
        ("fig-colour_mtf_field_",),
        OPTILAND_DIFFRACTION_PLOTS,
        ("cmp-strehl",),
    ),
    (r"^MTF|^Wavefront, PSF", ("fig-mtf_field_",), OPTILAND_DIFFRACTION_PLOTS, ("cmp-strehl",)),
    (
        r"Strehl",
        ("fig-wavefront_vs_field", "fig-strehl"),
        (*OPTILAND_FIELD_PLOTS, "fig-strehl", *OPTILAND_DIFFRACTION_PLOTS),
        ("strehl", "cmp-strehl"),
    ),
    (
        r"wavefront|Wavefront|Zernike|OPD",
        ("fig-wavefront_vs_field", "fig-rms_wfe"),
        (*OPTILAND_FIELD_PLOTS, "fig-rms_wfe", "fig-zemax_afocal_wavefront"),
        ("cmp-wfe",),
    ),
    (
        r"distortion|Distortion",
        ("fig-height_distortion", "fig-distortion"),
        (*OPTILAND_FIELD_PLOTS, "fig-distortion_ftan", "fig-grid_ftan"),
        ("grid",),
    ),
    (
        r"[Ff]ield curvature",
        ("fig-field_curvature",),
        (*OPTILAND_FIELD_PLOTS, "fig-field_curvature"),
        ("curvature",),
    ),
    (
        r"[Rr]elative illumination|RI ",
        ("fig-vignetting", "fig-relative_illumination"),
        (*OPTILAND_FIELD_PLOTS, "fig-relative_illumination"),
        (),
    ),
    (r"Ray fan", ("fig-ray_fan", "fig-ray_differences", "fig-spots"), (), ("rays",)),
    (
        r"RMS spot|Divergence|Radius of the light|Best focus",
        ("fig-rms_vs_field", "fig-spots"),
        (*OPTILAND_FIELD_PLOTS, "fig-rms_spot", "fig-spots"),
        ("rms", "spots"),
    ),
    (
        r"stopped|Share of the|get through|gets through",
        ("fig-stopped_rays", "fig-vignetting", "fig-spots"),
        (*OPTILAND_FIELD_PLOTS,),
        ("rays",),
    ),
    (
        r"Rays at the image|Chief ray|Ray directions|ray by ray|Image plane|Beam angle",
        ("fig-ray_differences", "fig-spots", "fig-chief_ray_position"),
        ("fig-zemax_galvo_scan", "fig-spots"),
        ("rays", "spots"),
    ),
    (
        r"Back aperture|Largest ray radius|footprint",
        ("fig-ba_footprint",),
        ("fig-ba_footprint",),
        ("back-aperture",),
    ),
    (
        r"Position of every surface|Fold mirrors|3D layout|Autofocus|Collimate",
        ("fig-layout_3d", "fig-layout"),
        ("fig-layout_3d", "fig-layout"),
        ("layout",),
    ),
    (r"Semi-diameter", (), (), ("stored-semi-diameters", "semi-diameters", "lens-data")),
    (r"Surfaces:|Refractive index|Seidel", (), (), ("lens-data",)),
]

# Where a row with no plot (or whose plot is not drawn) goes: the numbers, then the verdict.
LAST_RESORT = ("numbers", "verdict-optiland", "verdict-raycrafter", "verdict", "summary")
LAST_RESORT_RAYCRAFTER = ("numbers", "verdict-raycrafter", "verdict-optiland", "verdict", "summary")


def link_label(label_html: str, label: str, tool: str = "") -> str:
    """The label of a row as a link, to be resolved by ``resolve_row_links``.

    Parameters
    ----------
    label_html : str
        The label as HTML (escaped).
    label : str
        The label as text, which picks the target.
    tool : str
        "optiland" or "raycrafter" for a row of that tool's table, else "".
    """
    address = f"{MARKER}{tool}~{quote(label, safe='')}"
    return f'<a class="row-link" href="{address}">{label_html}</a>'


def row_anchor(tool: str, label: str) -> str:
    """The id of a tool's row in its own verdict table (or its "Not compared" list), which the
    side-by-side table (``side_by_side``) links to."""
    slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    return f"row-{tool}-{slug}"


def candidates(label: str, tool: str) -> list[str]:
    """The ids (or id prefixes) that a row might link to, best first."""
    last_resort = LAST_RESORT_RAYCRAFTER if tool == "raycrafter" else LAST_RESORT
    for pattern, default_plots, optiland_plots, sections in RULES:
        if re.search(pattern, label):
            plots = (
                (*optiland_plots, *default_plots)
                if tool == "optiland"
                else (*default_plots, *optiland_plots)
            )
            return [*plots, *sections, *last_resort]
    return list(last_resort)


def page_ids(page: str) -> list[str]:
    """Every id on the page, in order."""
    return re.findall(r'\bid="([^"]+)"', page)


def target_of(label: str, tool: str, ids: list[str]) -> str:
    """The first id on the page that matches a candidate (exactly, or as a prefix)."""
    for candidate in candidates(label, tool):
        for found in ids:
            if found == candidate or found.startswith(candidate):
                return found
    return ids[0] if ids else ""


def number_duplicate_ids(page: str) -> str:
    """Make every id unique: a repeat of ``fig-x`` becomes ``fig-x-2``, and so on."""
    seen: dict[str, int] = {}

    def rename(match: re.Match[str]) -> str:
        name = match[1]
        seen[name] = seen.get(name, 0) + 1
        return match[0] if seen[name] == 1 else f'id="{name}-{seen[name]}"'

    return re.sub(r'\bid="([^"]+)"', rename, page)


def resolve_row_links(page: str) -> str:
    """Replace every row-link marker of a finished page by the address of its target."""
    if MARKER not in page:
        return page
    page = number_duplicate_ids(page)
    ids = page_ids(page)

    def address(match: re.Match[str]) -> str:
        tool, label = match[1], unquote(match[2])
        return f'href="#{html.escape(target_of(label, tool, ids))}"'

    return re.sub(rf'href="{MARKER}([^~"]*)~([^"]*)"', address, page)
