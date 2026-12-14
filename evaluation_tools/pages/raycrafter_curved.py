"""RayCrafter on a design whose image surface is curved, as in the file: shown, with whatever
fails named first, above the comparison on a flat image (raycrafter #191)."""

from __future__ import annotations

from collections.abc import Callable

from evaluation_tools.differences import largest

SYSTEM = "field_sweep"
PREFIX = "Curved image, as in the file: "
ISSUE = "https://github.com/raycrafter-optical-design/raycrafter/issues/191"
FIGURES = {
    "curved_rms_vs_field": "Curved image: RMS spot radius against field angle.",
    "curved_wavefront_vs_field": "Curved image: Strehl ratio and RMS wavefront against field angle.",
    "curved_grid_distortion": (
        "Curved image: grid distortion in both programs, and RayCrafter's minus Zemax's at each "
        "of Zemax's points. Not scored."
    ),
}


def labelled(rows: list[dict]) -> list[dict]:
    """The rows of the curved-image system, each saying so in its label."""
    return [entry | {"label": PREFIX + entry["label"]} for entry in rows]


def worst_spot(sweep: dict) -> str:
    """In words, the field where RayCrafter's RMS spot is furthest from Zemax's."""
    scan = sweep.get("rms_spot_mm")
    if not scan:
        return ""
    differences = [abs(ours - theirs) for ours, theirs in zip(scan["raycrafter"], scan["zemax"])]
    at = differences.index(largest(differences, skip_missing=True))
    return (
        f" At {scan['field_deg'][at]:.3g}° the RMS spot is {1000 * scan['raycrafter'][at]:.3g} µm "
        f"in RayCrafter and {1000 * scan['zemax'][at]:.3g} µm in Zemax."
    )


def verdict_html(rows: list[dict]) -> str:
    """The heading and first words of the callout: what fails, by name, if anything does."""
    failing = [row["label"].removeprefix(PREFIX) for row in rows if row["result"] == "fail"]
    if not failing:
        return (
            '<strong class="h">RayCrafter on this file as authored: nothing fails</strong>\n'
            "  <p>The image surface is curved."
        )
    return (
        '<strong class="h">RayCrafter on this file as authored: failures</strong>\n'
        f"  <p>The image surface is curved. Failing: {'; '.join(failing)}."
    )


def section_html(
    raycrafter: dict,
    rows: list[dict],
    table: str,
    figure_html: Callable[[str, str, str], str],
    psf_figure: str = "",
) -> str:
    """The callout, the plots and the verdict table of the curved image; ``psf_figure`` is the
    HTML of its PSF figure, drawn wide after the plots."""
    figures = "\n".join(
        figure_html("raycrafter_analysis", raycrafter["figs"][name], caption)
        for name, caption in FIGURES.items()
        if name in raycrafter["figs"]
    )
    spot_fails = any(row["result"] == "fail" and "RMS spot" in row["label"] for row in rows)
    spot = worst_spot(raycrafter[SYSTEM]) if spot_fails else ""
    return (
        f'  <div class="callout">{verdict_html(rows)} See the table below '
        f'(<a href="{ISSUE}">raycrafter #191</a>).{spot}</p></div>\n'
        '  <h3 id="curved-image">The image curved, as in the file</h3>\n'
        f'  <div class="pair">\n{figures}\n  </div>\n'
        + (f'  <div class="pair">\n{psf_figure}\n  </div>\n' if psf_figure else "")
        + f"{table}\n"
    )
