"""The numbers of one of RayCrafter's instruments written down before Zemax was run, beside what
Zemax then gave (``from_raycrafter/instrument_check.py``).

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
DECIMALS = {"mm": 5, "µm": 2, "": 4}


def number_text(entry: dict, whose: str) -> str:
    """The number ``predicted`` or ``zemax`` gives, with the decimals its unit and limit deserve:
    a refractive index, with its limit of 1e-6, needs more than a Strehl ratio."""
    unit, limit = entry["unit"], entry["limit"]
    decimals = 7 if not unit and limit and limit <= 1e-6 else DECIMALS[unit]
    return f"{entry[whose]:.{decimals}f}" + (f" {unit}" if unit else "")


def limit_text(entry: dict) -> str:
    """The limit set before the run, and whether the number is inside it."""
    if entry["limit"] is None:
        return "as the two above"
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


def predictions_html(design_dir: Path) -> str:
    """The section; "" for a design with no such record."""
    path = design_dir / CHECKED
    if not path.exists():
        return ""
    lines = [
        f"      <tr><td>{html.escape(entry['what'])}</td>"
        f'<td class="num">{number_text(entry, "predicted")}</td>'
        f'<td class="num">{number_text(entry, "zemax")}</td>'
        f"<td>{limit_text(entry)}</td></tr>"
        for entry in load_json(path)["numbers"]
    ]
    rows = "\n".join(lines)
    return f"""<section id="predictions">
  <h2>Predicted before Zemax was run</h2>
  <p>RayCrafter's numbers and the limits were written down before the run. Zemax's focus is where
  its Strehl ratio is highest, from its image plane and 1 µm either side. These rows are not
  counted.</p>{strehl_note(design_dir)}
  <div class="scroll"><table>
  <thead><tr><th>Quantity</th><th class="num">RayCrafter, predicted</th><th class="num">Zemax</th>
  <th>Limit</th></tr></thead>
  <tbody>
{rows}
  </tbody></table></div>
</section>

"""
