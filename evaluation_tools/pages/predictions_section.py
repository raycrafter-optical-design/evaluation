"""The numbers of a design written down before Zemax was run, beside what Zemax then gave
(``from_raycrafter/instrument_check.py``, ``scan_positions_check.py`` and ``scan_lens_pair_check.py``).

No row here is counted. The verdict table scores where the light lands at every scan position, but
the Strehl ratio only with the scanners at rest and in focus: how far it differs elsewhere, and how
much of that has no known cause, is said here. Only this table says how far the focus moves when the
mirror does, which takes two designs.
"""

from __future__ import annotations

import html
from pathlib import Path

from evaluation_tools.designs import load_json
from evaluation_tools.pages import tolerances

CHECKED = "raycrafter_analysis/predictions_check.json"
CAUSES = "raycrafter_analysis/causes_check.json"
POSITIONS = "raycrafter_analysis/scan_positions_check.json"
COUNTS_STOPPED_RAYS = (
    '<a href="https://github.com/raycrafter-optical-design/evaluation/issues/72">evaluation #72</a>'
)
DECIMALS = {"mm": 5, "µm": 2, "": 4, "waves": 4}


def number_text(entry: dict, whose: str) -> str:
    """The number ``predicted`` or ``zemax`` gives, with the decimals its unit and limit deserve:
    a refractive index, with its limit of 1e-6, needs more than a Strehl ratio."""
    unit, limit = entry["unit"], entry["limit"]
    decimals = 7 if not unit and limit and limit <= 1e-6 else DECIMALS[unit]
    return f"{entry[whose]:.{decimals}f}" + (f" {unit}" if unit else "")


def limit_text(entry: dict) -> str:
    """The limit set before the run, and whether the number is inside it."""
    if entry["limit"] is None:
        return entry.get("limit_note", "as the two above")
    inside = abs(entry["zemax"] - entry["predicted"]) <= entry["limit"]
    unit = f" {entry['unit']}" if entry["unit"] else ""
    return f"{entry['limit']:g}{unit}: " + ("inside" if inside else "<b>outside</b>")


def strehl_note(design_dir: Path) -> str:
    """How far the Strehl ratios outside the verdict table differ, and what is left unexplained
    (``from_raycrafter/instrument_causes.py``); "" where that has not been worked out."""
    path = design_dir / CAUSES
    if not path.exists():
        return ""
    causes = load_json(path)
    checked = [causes["strehl"], causes["strehl_through_focus"]]
    differs = max(abs(each["raycrafter"] - each["zemax"]) for each in checked)
    left = max(abs(each["raycrafter_summed_as_zemax"] - each["zemax"]) for each in checked)
    limit = tolerances.STREHL.match
    beyond = f", more than the {limit:g} of a Match there" if differs > limit else ""
    return f"""
  <p>The table above scores the Strehl ratio only with the scanners at rest, in focus. At the other
  scan positions and 1 µm out of focus it differs by up to {differs:.4f}{beyond}. Summed from
  Zemax's exit pupil, every ray counted the same, <b>up to {left:.4f} is left, and its cause is not
  known</b>.</p>"""


def scan_positions_note(design_dir: Path) -> str:
    """How far the Strehl ratio and the RMS wavefront differ at the scan positions, which the verdict
    table scores only at rest, and why (``from_raycrafter/scan_positions_check.py``); "" where that
    has not been worked out."""
    path = design_dir / POSITIONS
    if not path.exists():
        return ""
    record = load_json(path)
    scanned = [each for each in record["positions"] if each["configuration"] != record["at_rest"]]
    strehl = [each["strehl"] for each in scanned]
    off_pixels = max(abs(each["raycrafter"] - each["zemax"]) for each in strehl)
    on_pixels = max(abs(each["raycrafter_on_zemaxs_pixels"] - each["zemax"]) for each in strehl)
    waves = [each["rms_wavefront_waves"] for each in scanned]
    given = [each for each in waves if each["zemax"] is not None]
    differs = max(abs(each["raycrafter"] - each["zemax"]) for each in given)
    left = max(abs(each["traced"]["and_counting_stopped_rays"] - each["zemax"]) for each in given)
    stopped = any(each["traced"]["share_through"] < 1.0 for each in given)
    counts = f", and counts the rays that openings stop ({COUNTS_STOPPED_RAYS})" if stopped else ""
    explained = on_pixels < off_pixels
    between = (
        f": Zemax gives its highest pixel, and the peak lies between two. Read on Zemax's pixels too, it "
        f"differs by up to {on_pixels:.4f}"
        if explained
        else f", or {on_pixels:.4f} read on Zemax's pixels"
    )
    missing = len(waves) - len(given)
    plural = "s" if missing > 1 else ""
    none = (
        f" Zemax gives none at {missing} position{plural}, where rays are stopped."
        if missing
        else ""
    )
    return f"""
  <p>The table above scores the Strehl ratio and the RMS wavefront only with the scanners at rest. At
  the other scan positions the Strehl ratio differs by up to {off_pixels:.4f}{between}. <b>The cause of
  {"what is left" if explained else "that"} is not known.</b></p>
  <p>The RMS wavefront differs there by up to {differs:.4f} waves. Zemax measures it from its exit
  pupil, a fraction of a millimetre from the image{counts}. A plain trace of the file that does the
  same gives Zemax's numbers within {left:.4f} waves.{none}</p>"""


def predictions_html(design_dir: Path) -> str:
    """The section; "" for a design with no such record."""
    path = design_dir / CHECKED
    if not path.exists():
        return ""
    record = load_json(path)
    lines = [
        f"      <tr><td>{html.escape(entry['what'])}</td>"
        f'<td class="num">{number_text(entry, "predicted")}</td>'
        f'<td class="num">{number_text(entry, "zemax")}</td>'
        f"<td>{limit_text(entry)}</td></tr>"
        for entry in record["numbers"]
    ]
    rows = "\n".join(lines)
    focus = (
        " Zemax's focus is where\n  its Strehl ratio is highest, worked out from its image plane and "
        "1 or 2 µm either side."
        if any(entry["what"].startswith("Focus") for entry in record["numbers"])
        else ""
    )
    note = f"\n  <p>{record['note']}</p>" if "note" in record else ""
    return f"""<section id="predictions">
  <h2>Predicted before Zemax was run</h2>
  <p>RayCrafter's numbers, and the limits given, were written down before the run.{focus} These rows are not
  counted.</p>{note}{strehl_note(design_dir)}{scan_positions_note(design_dir)}
  <div class="scroll"><table>
  <thead><tr><th>Quantity</th><th class="num">RayCrafter, predicted</th><th class="num">Zemax</th>
  <th>Limit</th></tr></thead>
  <tbody>
{rows}
  </tbody></table></div>
</section>

"""
