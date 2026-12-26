"""Zemax's own sensitivity table beside RayCrafter's (raycrafter #257, stage B).

Zemax's tolerancer and RayCrafter's differ in criterion, fields and compensators, so the question
is kept to one where they cannot: one lens (``250mm_TL_achro_obj_at_infinity``), the beam on its
axis alone, the RMS wavefront, and the image distance as the one compensator. RayCrafter's number
is its ``evaluate_build`` of the same error with that field alone; Zemax's is the nominal
criterion of its table plus the estimated change (``from_zemax/zemax_tolerancer.py``).

One definition differs even so: Zemax's ``TETX`` and ``TETY`` are documented to turn an element
about its front vertex, and RayCrafter turns a lens about the middle of its thickness.
``tilted_about_front`` allows for it, and the predictions hold both.

Run from the repository root (``--write`` for the file, settings and predictions)::

    uv run python -m evaluation_tools.from_raycrafter.tolerancing_sensitivity --write
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from evaluation_tools.from_raycrafter import tolerancing_designs as stage_a
from evaluation_tools.from_raycrafter.build_files import Part, turned_xy, with_build
from evaluation_tools.from_raycrafter.tolerancing_builds import (
    add_settings,
    evaluate,
    own_text,
    refuse_after_a_run,
    write_section,
)

ACHROMAT = "250mm_TL_achro_obj_at_infinity"
FOLDER = "zemax_tolerancer"  # beside the design's file, the settings' key, the output's folder
OUTPUT = f"Zemax_reference_output/{FOLDER}"
PREDICTIONS_FILE = f"{FOLDER}/raycrafter_predictions.json"
MARKDOWN_HEADING = "## Tolerancing, stage B: Zemax's own sensitivity table"
# In the file written, the stop is surface 1, on a plane of its own (Zemax would carry a stop on
# the lens along with it, and the beam), and the lens is surfaces 2 to 4.
LENS, BACK = [2, 4], [4]
OPERANDS = (
    {"type": "TEDX", "surfaces": LENS, "size": 4.0},
    {"type": "TEDY", "surfaces": LENS, "size": 4.0},
    {"type": "TETX", "surfaces": LENS, "size": 1.0},
    {"type": "TETY", "surfaces": LENS, "size": 1.0},
    {"type": "TSTX", "surfaces": BACK, "size": 0.2},
    {"type": "TSTY", "surfaces": BACK, "size": 0.2},
    # The first glass, and the surface that would take up the change: the compensator's own
    {"type": "TTHI", "surfaces": LENS, "size": 1.0},
)
ERROR_OF_OPERAND = {
    "TEDX": "decentre_x_mm",
    "TEDY": "decentre_y_mm",
    "TETX": "tilt_x_deg",
    "TETY": "tilt_y_deg",
    "TSTX": "wedge_x_deg",
    "TSTY": "wedge_y_deg",
    "TTHI": "centre_thickness_mm",
}
TILTS = ("TETX", "TETY")
SETTINGS = {
    "file": f"{FOLDER}/on_axis.zmx",
    "compensator_surface": 4,
    "compensator_reach_mm": 5.0,
    "sampling": 10,
    "operands": list(OPERANDS),
    "saved": [each for each in OPERANDS if each["type"] in ("TETX", "TSTX")],
    "reason": (
        "raycrafter #257 stage B: Zemax's own sensitivity table for one lens and a beam on its "
        "axis, beside RayCrafter's builds; see "
        "evaluation_tools/from_raycrafter/tolerancing_sensitivity.py"
    ),
}


def tilted_about_front(tilt: Mapping[str, float], thickness_mm: float) -> dict[str, float]:
    """RayCrafter's errors for a lens tilted about its front vertex: the tilt, about the middle
    of its thickness, and the middle's own move across the axis as a decentre. (Its move along
    the axis, half the thickness times 1 - cos, 1e-3 mm here, is taken up by the refocus.)"""
    turn = turned_xy(tilt.get("tilt_x_deg", 0.0), tilt.get("tilt_y_deg", 0.0))
    middle = turn @ np.array([0.0, 0.0, 0.5 * thickness_mm])
    return {**tilt, "decentre_x_mm": float(middle[0]), "decentre_y_mm": float(middle[1])}


def on_axis_state():
    """RayCrafter's design with the field on its axis alone."""
    state = stage_a.design_state(stage_a.BY_NAME[ACHROMAT])
    return replace(state, fields=[state.fields[0]], selected_field_index=0)


def raycrafter_table() -> dict[str, Any]:
    """RayCrafter's RMS wavefront on the axis (waves), refocused, of the design and of each
    operand at - and + its size; for a tilt also about the middle of the lens
    (``..._about_middle``), so that Zemax's number shows which it turns about."""
    state = on_axis_state()
    thickness_mm = state.elements[0].thickness

    def rms(errors: Mapping[str, float]) -> float:
        build = evaluate(state, {0: errors})
        if build.vignetted:
            raise ValueError(f"the beam reaches a rim: {errors}")
        return float(build.rms_waves[0])

    rows = []
    for operand in OPERANDS:
        row: dict[str, Any] = {"type": operand["type"], "size": operand["size"]}
        for word, sign in (("min", -1.0), ("max", 1.0)):
            error = {ERROR_OF_OPERAND[operand["type"]]: sign * operand["size"]}
            if operand["type"] in TILTS:
                row[f"rms_at_{word}_about_middle"] = rms(error)
                error = tilted_about_front(error, thickness_mm)
            row[f"rms_at_{word}"] = rms(error)
        rows.append(row)
    return {"nominal": rms({}), "operands": rows}


def compare_sensitivity(design_dir: Path) -> dict[str, Any] | None:
    """RayCrafter's numbers beside Zemax's table; ``not_run`` until Zemax has been run,
    ``missing`` where its table is not what was asked; None for a design without the step."""
    if design_dir.name != ACHROMAT or not (design_dir / PREDICTIONS_FILE).exists():
        return None
    ours = raycrafter_table()
    output = design_dir / OUTPUT
    if not output.is_dir():
        return {"not_run": f"Zemax has not been run with the {FOLDER} step yet", **ours}
    # Each kind of operand is asked for once, so its row is found by its name, in any order
    table = {row["type"]: row for row in stage_a.csv_rows(output / "sensitivity.csv")}
    given = {
        kind: tuple(_number(row[key]) for key in ("min", "max")) for kind, row in table.items()
    }
    asked = {each["type"]: (-each["size"], each["size"]) for each in OPERANDS}
    as_asked = given.keys() == asked.keys() and all(
        np.allclose(given[kind], asked[kind], rtol=1e-9, atol=0.0) for kind in asked
    )
    if not as_asked or not (output / "nominal.json").exists():
        return {**ours, "missing": f"Zemax's table is {given or 'not there'}, not what was asked"}
    nominal = json.loads((output / "nominal.json").read_text(encoding="utf-8"))["nominal"]
    nominal = math.nan if nominal is None else float(nominal)
    for mine in ours["operands"]:
        row = table[mine["type"]]
        for word in ("min", "max"):
            mine[f"zemax_rms_at_{word}"] = nominal + _number(row[f"change_at_{word}"])
    return {**ours, "zemax_nominal": nominal}


def _number(text: str) -> float:
    return float(text) if text else math.nan


# ------------------------------------------------------------------------------- writing ---
def tolerancer_file() -> str:
    """The design's export with the stop on a plane of its own, and no error."""
    return with_build(own_text(stage_a.BY_NAME[ACHROMAT]), {0: Part(((1, 3),))}, {})


def write_sensitivity() -> None:
    """Write the achromat's file, predictions, settings and section of ``zemax_analyses.md``."""
    design = stage_a.BY_NAME[ACHROMAT]
    refuse_after_a_run(design.folder / OUTPUT)
    (design.folder / FOLDER).mkdir(exist_ok=True)
    (design.folder / SETTINGS["file"]).write_text(tolerancer_file(), encoding="utf-8", newline="\n")
    table = raycrafter_table()
    stage_a.write_json(design.folder / PREDICTIONS_FILE, table)
    add_settings(design.folder, FOLDER, SETTINGS)
    write_section(design.folder, MARKDOWN_HEADING, section(table))


def section(table: Mapping[str, Any]) -> str:
    """The section of ``zemax_analyses.md`` that says what is asked and predicts it."""
    lines = [
        MARKDOWN_HEADING,
        "",
        f"([raycrafter #257]({stage_a.ISSUE}), stage B; `--only {FOLDER}`.) Zemax's Tolerancing "
        "tool in Sensitivity mode on this lens and the beam on its axis alone, where no average "
        "over fields enters: the criterion is the RMS wavefront, the image distance is the one "
        "compensator, and there is no Monte Carlo. `on_axis.zmx` is the export with the stop on a "
        "plane of its own, or Zemax would move the beam with the lens. **The tool has not been "
        "driven by script here before**, so this lens, whose answer is known, is its first use.",
        "",
        f"**Predictions** (RayCrafter, RMS wavefront refocused, waves): the design "
        f"{table['nominal']:.6f}. Zemax's number is its nominal criterion plus its estimated "
        "change. The script first puts the image at the on-axis best with Quick Focus "
        "(predicted: -0.042 mm).",
        "",
        "| Operand | Size | At − | At + | Turned about the middle instead, at + |",
        "|---|---|---|---|---|",
    ]
    for row in table["operands"]:
        middle = row.get("rms_at_max_about_middle")
        lines.append(
            f"| {row['type']} | {row['size']:g} | {row['rms_at_min']:.6f} | "
            f"{row['rms_at_max']:.6f} | {'' if middle is None else f'{middle:.6f}'} |"
        )
    lines += [
        "",
        "`TETX` and `TETY` turn the lens about its front vertex, by Zemax's documentation; "
        "RayCrafter turns it about the middle of its thickness. The predictions allow for it (the "
        "middle's move goes in as a decentre), and the last column is what a turn about the middle "
        "would give. The lens files Zemax saves of its own tilted systems (`saved/`) show which "
        "it does.",
        "",
        "**Pass:** each within `RMS_WAVEFRONT` (1e-3 waves). **Other outcomes:** 0.061 for `TEDX` "
        "and `TEDY`, 0.34 for the tilts and 0.25 for `TSTX` and `TSTY` would mean that Zemax's "
        "criterion is taken from the chief ray, not the centroid. **If the step fails** (a name of "
        "the API, a setting that does not take), `sensitivity_failed.json`, `tolerance_editor.csv`, "
        "`settings.json` and `report.txt` say why and how far it came.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Write (``--write``) or compare."""
    if "--write" in sys.argv:
        write_sensitivity()
        print(f"{ACHROMAT}: {len(OPERANDS)} operands")
        return 0
    print(json.dumps(compare_sensitivity(stage_a.BY_NAME[ACHROMAT].folder), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
