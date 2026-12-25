"""RayCrafter's import of one configuration of a Zemax file against Zemax (raycrafter #524).

RayCrafter imports configuration ``k`` of a multi-configuration file
(``Bench.from_zmx(path, configuration=k)``) by writing the editor's values for ``k`` into the
file's text (``raycrafter.core.zmx_configurations.with_configuration``). The two designs of
``configuration_designs.py`` use every operand it writes, and the double-pass relay, a user's
file, has curvatures that are picked up (evaluation #5). ``make_zemax_reference.py``'s system
``own_fields_configurations`` reads each configuration back from Zemax's lens data. Three checks:

1. **Zemax applies each row as RayCrafter reads it** (:func:`rows_as_applied`): in configuration
   ``k``, the value each row sets (a surface's thickness, curvature, conic constant, glass,
   semi-diameter, model index or Abbe number, a break's parameter; the aperture; a field's x or
   y; a wavelength), and the pickups that follow (``PZUP``, ``PPAR``), are those of
   ``configuration_<k>/system.json``.
2. **RayCrafter's import of ``k`` gives Zemax's numbers for ``k``** (:func:`compare_numbers`): the
   fields, the primary wavelength, the entrance pupil, the effective focal length, and the chief
   ray at the image and the RMS spot radius of each field (``configurations.csv``).
3. **RayCrafter's parser reads Zemax's own file** (:func:`saved_copy_check`): the rows that
   RayCrafter reads from ``saved_by_zemax.zmx`` (Zemax's row format, not ours) are the
   editor's values Zemax reports (``system.json``'s ``configurations``), and each configuration
   of the saved copy imports to the same numbers as of the file Zemax was given.

Run on any machine, after the Zemax run::

    uv run python -m evaluation_tools.from_zemax.configuration_import

It prints each check, ``PASS`` or ``FAIL``, and writes ``raycrafter_analysis/
configuration_import.json`` in each design's folder. Nothing is reimplemented: RayCrafter's numbers
are ``Bench.summary``'s and ``Bench.spots``'s, and its reading of the rows is its own parser's.
"""

from __future__ import annotations

import csv
import json
import math
import warnings
from pathlib import Path
from typing import Any

from raycrafter.api import Bench
from raycrafter.core.zmx_configurations import read_configurations
from raycrafter.core.zmx_errors import read_zmx_text

from evaluation_tools.designs import REPO_ROOT, single_file
from evaluation_tools.versions import versions

FROM_ZEMAX = REPO_ROOT / "designs" / "from_zemax"
DOUBLE_PASS = "double_pass_relay_1300nm"
DESIGNS = ("configurations_two_lenses", "configurations_tilted_model_glass_plate", DOUBLE_PASS)
SYSTEM = "own_fields_configurations"
OUTPUT = Path("Zemax_reference_output") / SYSTEM
RESULT = Path("raycrafter_analysis") / "configuration_import.json"
SPOT_RINGS = 10  # as the designs' zemax_analyses.json

# What passes. A value Zemax holds in its lens data is the row's to rounding (1e-9, relative);
# the editor's cells, as Zemax reports them, have 9 significant figures (1e-7). The chief ray is
# within 1 um, the fallback scale of a ray's position (``tolerances.RAY_POSITION``); the RMS spot
# within 1 % or 15 nm (``tolerances.RMS_SPOT``'s floor), and the focal length within 0.01 %,
# both well inside the pages' scales: a value that went to the wrong surface moves them far more.
VALUE_TOLERANCE = 1e-9
# An object at infinity: Zemax's editor holds 1e10 for its distance, and its lens data infinity,
# which a run writes as null.
INFINITE_DISTANCE_MM = 1e10
EDITOR_CELL_TOLERANCE = 1e-7
CHIEF_RAY_TOLERANCE_MM = 1e-3
RMS_SPOT_TOLERANCE = 0.01
RMS_SPOT_FLOOR_MM = 1.5e-5
FOCAL_LENGTH_TOLERANCE = 1e-4
# Zemax's saved copy writes every value to 13 significant figures, so each configuration of it
# imports to the numbers of the file Zemax was given to rounding (mm, degrees, um).
SAVED_COPY_SAME = 1e-9
# Editor operands whose first number the ZOS-API reports from 0 (``saved_copy_check``).
ZERO_BASED_IN_ZOS_API = ("XFIE", "YFIE", "WAVE")
# A tilted plate's paraxial focal length is not a quantity either program defines well: Zemax's
# and RayCrafter's are those of the system with the plate straight. Shown, not scored.
FOCAL_LENGTH_SCORED = {"configurations_two_lenses": True, DOUBLE_PASS: True}
# The double pass: each surface the light meets on its way back, and the one whose curvature it
# picks up, which configuration 1 turns over (raycrafter #585).
RETURN_SURFACES = {27: 22, 28: 21, 29: 20, 30: 19, 31: 18, 32: 17}


# ------------------------------------------------------------------------- reading ---
def read_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a CSV file of a Zemax run."""
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def zemax_system(output: Path, configuration: int) -> dict[str, Any]:
    """``configuration_<n>/system.json``: the system as Zemax holds it in that configuration."""
    path = output / f"configuration_{configuration}" / "system.json"
    return json.loads(path.read_text(encoding="utf-8"))


def same(first: float | None, second: float | None, tolerance: float) -> bool:
    """Whether two numbers agree to a relative tolerance (or absolutely, near zero)."""
    if first is None or second is None:
        return first is second
    return math.isclose(first, second, rel_tol=tolerance, abs_tol=tolerance)


def curvature(radius_mm: float | None) -> float:
    """A surface's curvature (1/mm) from Zemax's radius (None for a flat surface)."""
    return 0.0 if radius_mm is None else 1.0 / radius_mm


# --------------------------------------------------- 1. each row as Zemax applies it ---
def applied_value(row: Any, system: dict[str, Any]) -> Any:
    """What Zemax holds, in the configuration ``system`` was read in, for the thing an editor row
    (RayCrafter's ``ConfigurationRow``) sets; None if Zemax's output does not say."""
    surfaces = system["surfaces"]
    number = row.first_number
    if row.operand in ("THIC", "CRVT", "CONN", "GLSS", "SDIA", "MIND", "MABB"):
        surface = surfaces[number]
        thickness = surface["thickness_mm"]
        if number == 0 and thickness is None:
            thickness = INFINITE_DISTANCE_MM
        return {
            "THIC": lambda: thickness,
            "CRVT": lambda: curvature(surface["radius_mm"]),
            "CONN": lambda: surface["conic"],
            "GLSS": lambda: surface["material"],
            "SDIA": lambda: surface["semi_diameter_mm"],
            "MIND": lambda: surface.get("model_nd"),
            "MABB": lambda: surface.get("model_vd"),
        }[row.operand]()
    if row.operand == "PRAM":
        return system["coordinate_break_parameters"][str(number)][row.second_number - 1]
    if row.operand == "APER":
        return system["aperture_value"]
    if row.operand in ("XFIE", "YFIE"):
        return system["fields"][number - 1]["x" if row.operand == "XFIE" else "y"]
    if row.operand == "WAVE":
        return system["wavelengths_um"][number - 1]["wavelength"]
    return None


def rows_as_applied(text: str, output: Path) -> list[dict[str, Any]]:
    """Check 1 (module docstring): one entry per row and configuration."""
    configurations = read_configurations(text)
    found = []
    for configuration in range(1, configurations.count + 1):
        system = zemax_system(output, configuration)
        for row in configurations.values_of(configuration).values():
            zemax_value = applied_value(row, system)
            wanted: Any = row.value_text.strip('"') if row.operand == "GLSS" else row.value
            agrees = (
                zemax_value == wanted
                if row.operand == "GLSS"
                else isinstance(zemax_value, (int, float))
                and same(float(zemax_value), wanted, VALUE_TOLERANCE)
            )
            found.append(
                {
                    "configuration": configuration,
                    "row": f"{row.operand} {row.first_number}"
                    + (f" parameter {row.second_number}" if row.operand == "PRAM" else ""),
                    "raycrafter_reads": wanted,
                    "zemax_holds": zemax_value,
                    "pass": bool(agrees),
                }
            )
    return found


def pickups_followed(design: str, output: Path, count: int) -> list[dict[str, Any]]:
    """The pickups of check 1: what a surface picks up, in every configuration, is what Zemax
    holds there (``configuration_designs.py`` says which)."""
    found = []
    for configuration in range(1, count + 1):
        system = zemax_system(output, configuration)
        for name, expected, follower in pickups_of(design, system):
            found.append(
                {
                    "configuration": configuration,
                    "row": name,
                    "raycrafter_reads": expected,
                    "zemax_holds": follower,
                    "pass": same(follower, expected, VALUE_TOLERANCE),
                }
            )
    return found


def pickups_of(design: str, system: dict[str, Any]) -> list[tuple[str, float, float]]:
    """A design's pickups in one configuration as Zemax holds it: the name of each, the value
    its source gives and the value it has."""
    surfaces = system["surfaces"]
    if design == "configurations_two_lenses":  # surface 4 picks up surface 3's thickness
        name = "PZUP: surface 4's thickness is surface 3's"
        return [(name, surfaces[3]["thickness_mm"], surfaces[4]["thickness_mm"])]
    if design == DOUBLE_PASS:
        return [
            (
                f"CURV: surface {number}'s curvature is surface {source}'s",
                curvature(surfaces[source]["radius_mm"]),
                curvature(surfaces[number]["radius_mm"]),
            )
            for number, source in RETURN_SURFACES.items()
        ]
    # The return break's tilt (break 7, parameter 3) is minus the plate's (break 4)
    parameters = system["coordinate_break_parameters"]
    return [("PPAR: break 7's tilt is minus break 4's", -parameters["4"][2], parameters["7"][2])]


# ------------------------------------------- 2. RayCrafter's import against Zemax's run ---
def raycrafter_numbers(zmx: Path, configuration: int) -> list[dict[str, float]]:
    """RayCrafter's numbers of each field of one configuration, imported from ``zmx``."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bench = Bench.from_zmx(zmx, configuration=configuration)
        summary = bench.summary()
        spots = bench.spots(rings=SPOT_RINGS)
    return [
        {
            "field_x_deg": light.angle_x_deg,
            "field_y_deg": light.angle_deg,
            "wavelength_um": light.wavelength_nm / 1000.0,
            "entrance_pupil_diameter_mm": light.diameter_mm,
            "effective_focal_length_mm": summary.effective_focal_length_mm,
            "chief_x_mm": float(summary.chief_ray_image_mm[index][0]),
            "chief_y_mm": float(summary.chief_ray_image_mm[index][1]),
            "rms_spot_mm": float(spots[index].rms_radius),
        }
        for index, light in enumerate(bench.fields)
    ]


def compare_numbers(design: str, zmx: Path, output: Path) -> list[dict[str, Any]]:
    """Check 2 (module docstring): one entry per configuration and field, in Zemax's order."""
    zemax_rows = read_rows(output / "configurations.csv")
    found = []
    for configuration in sorted({int(row["configuration"]) for row in zemax_rows}):
        theirs = [row for row in zemax_rows if int(row["configuration"]) == configuration]
        try:
            ours = raycrafter_numbers(zmx, configuration)
        except ValueError as error:  # RayCrafter refuses the configuration: one Fail, its message
            found.append({"configuration": configuration, "problem": str(error), "pass": False})
            continue
        if len(ours) != len(theirs):
            found.append(
                {
                    "configuration": configuration,
                    "problem": f"RayCrafter has {len(ours)} fields, Zemax {len(theirs)}",
                    "pass": False,
                }
            )
            continue
        for mine, row in zip(ours, theirs, strict=True):
            found.append(compare_field(design, configuration, mine, row))
    return found


def compare_field(
    design: str, configuration: int, ours: dict[str, float], row: dict[str, str]
) -> dict[str, Any]:
    """One field of one configuration: RayCrafter's numbers, Zemax's and whether they agree."""
    theirs = {
        "field_x_deg": float(row["field_x_deg"]),
        "field_y_deg": float(row["field_y_deg"]),
        "wavelength_um": float(row["wavelength_um"]),
        "entrance_pupil_diameter_mm": float(row["entrance_pupil_diameter_mm"]),
        "effective_focal_length_mm": float(row["effective_focal_length_mm"]),
        "chief_x_mm": float(row["chief_x_mm"]),
        "chief_y_mm": float(row["chief_y_mm"]),
        "rms_spot_mm": float(row["rms_spot_centroid_mm"]),
    }
    chief_mm = math.hypot(
        ours["chief_x_mm"] - theirs["chief_x_mm"], ours["chief_y_mm"] - theirs["chief_y_mm"]
    )
    spot_mm = abs(ours["rms_spot_mm"] - theirs["rms_spot_mm"])
    focal = abs(ours["effective_focal_length_mm"] / theirs["effective_focal_length_mm"] - 1.0)
    passes = {
        "fields": all(
            same(ours[key], theirs[key], VALUE_TOLERANCE) for key in ("field_x_deg", "field_y_deg")
        ),
        "wavelength": same(ours["wavelength_um"], theirs["wavelength_um"], VALUE_TOLERANCE),
        "entrance_pupil": same(
            ours["entrance_pupil_diameter_mm"],
            theirs["entrance_pupil_diameter_mm"],
            EDITOR_CELL_TOLERANCE,
        ),
        "chief_ray": chief_mm <= CHIEF_RAY_TOLERANCE_MM,
        "rms_spot": spot_mm <= max(RMS_SPOT_FLOOR_MM, RMS_SPOT_TOLERANCE * theirs["rms_spot_mm"]),
    }
    if FOCAL_LENGTH_SCORED.get(design):
        passes["focal_length"] = focal <= FOCAL_LENGTH_TOLERANCE
    return {
        "configuration": configuration,
        "field": int(row["field"]),
        "raycrafter": ours,
        "zemax": theirs,
        "chief_ray_difference_mm": chief_mm,
        "rms_spot_difference_mm": spot_mm,
        "focal_length_difference": focal,
        "checks": passes,
        "pass": all(passes.values()),
    }


# -------------------------------------------------------- 3. Zemax's own saved file ---
def saved_copy_check(zmx: Path, output: Path) -> dict[str, Any]:
    """Check 3 (module docstring) of ``saved_by_zemax.zmx``."""
    saved = output / "saved_by_zemax.zmx"
    text = read_zmx_text(saved)
    configurations = read_configurations(text)
    reported = json.loads((output / "system.json").read_text(encoding="utf-8"))["configurations"]
    rows = []
    for operand in reported:
        first, second = (int(value) for value in operand["parameters"])
        # The ZOS-API's editor reports a field's or wavelength's number from 0, where the file's
        # rows count from 1 (Zemax run of 2026-12-24: XFIE 1 and YFIE 2 for the file's rows 2 and
        # 3, which change fields 2 and 3; WAVE 0 for wavelength 1). Surfaces are not shifted.
        if operand["operand"] in ZERO_BASED_IN_ZOS_API:
            first += 1
        for configuration, cell in enumerate(operand["values"], start=1):
            read = [
                row
                for row in configurations.rows
                if row.operand == operand["operand"]
                and row.first_number == first
                and row.configuration == configuration
                and (operand["operand"] != "PRAM" or row.second_number == second)
            ]
            ours = read[0].value_text.strip('"') if read else None
            agrees = bool(read) and (
                ours == str(cell).strip('"')
                if operand["operand"] == "GLSS"
                else same(read[0].value, float(cell), EDITOR_CELL_TOLERANCE)
            )
            rows.append(
                {
                    "operand": operand["operand"],
                    "parameters": [first, second],
                    "configuration": configuration,
                    "zemax_reports": cell,
                    "raycrafter_reads": ours,
                    "pass": agrees,
                }
            )
    imports = []
    for configuration in range(1, configurations.count + 1):
        entry: dict[str, Any] = {"configuration": configuration}
        try:
            given = raycrafter_numbers(zmx, configuration)
            resaved = raycrafter_numbers(saved, configuration)
        except ValueError as error:  # RayCrafter refuses one of them: its message
            imports.append({**entry, "problem": str(error), "pass": False})
            continue
        worst = (
            max(abs(a[key] - b[key]) for a, b in zip(given, resaved, strict=True) for key in a)
            if len(given) == len(resaved)
            else math.inf
        )
        imports.append({**entry, "largest_difference": worst, "pass": worst <= SAVED_COPY_SAME})
    return {
        "count": configurations.count,
        "active": configurations.active,
        "zemax_count": len(reported[0]["values"]) if reported else 1,
        "rows": rows,
        "imports": imports,
        "pass": bool(rows)
        and all(row["pass"] for row in rows)
        and all(each["pass"] for each in imports)
        and configurations.count == (len(reported[0]["values"]) if reported else 1),
    }


# -------------------------------------------------------------------------- report ---
def check_design(design: str) -> dict[str, Any]:
    """All three checks of one design, from its Zemax run."""
    folder = FROM_ZEMAX / design
    zmx = single_file(folder, ".zmx")
    output = folder / OUTPUT
    text = read_zmx_text(zmx)
    count = read_configurations(text).count
    applied = rows_as_applied(text, output) + pickups_followed(design, output, count)
    numbers = compare_numbers(design, zmx, output)
    saved = saved_copy_check(zmx, output)
    return {
        "design": design,
        "versions": versions(),
        "rows_as_applied": applied,
        "numbers": numbers,
        "saved_copy": saved,
        "pass": {
            "rows_as_applied": all(each["pass"] for each in applied),
            "numbers": all(each["pass"] for each in numbers),
            "saved_copy": saved["pass"],
        },
    }


def report(result: dict[str, Any]) -> str:
    """A design's checks as text: what fails first, then the verdicts."""
    lines = [result["design"]]
    for each in result["rows_as_applied"]:
        if not each["pass"]:
            lines.append(
                f"  FAIL configuration {each['configuration']} {each['row']}: RayCrafter reads "
                f"{each['raycrafter_reads']!r}, Zemax holds {each['zemax_holds']!r}"
            )
    for each in result["numbers"]:
        if "problem" in each:
            lines.append(f"  FAIL configuration {each['configuration']}: {each['problem']}")
            continue
        status = (
            "PASS"
            if each["pass"]
            else "FAIL " + ", ".join(name for name, ok in each["checks"].items() if not ok)
        )
        lines.append(
            f"  {status} configuration {each['configuration']} field {each['field']}: chief ray "
            f"{1000 * each['chief_ray_difference_mm']:.4f} um apart, RMS spot "
            f"{1000 * each['raycrafter']['rms_spot_mm']:.4f} / "
            f"{1000 * each['zemax']['rms_spot_mm']:.4f} um, EFL "
            f"{each['raycrafter']['effective_focal_length_mm']:.5f} / "
            f"{each['zemax']['effective_focal_length_mm']:.5f} mm"
        )
    for each in result["saved_copy"]["imports"]:
        if not each["pass"]:
            lines.append(
                f"  FAIL saved copy, configuration {each['configuration']}: "
                + each.get("problem", f"imports {each['largest_difference']:.3g} apart")
            )
    for each in result["saved_copy"]["rows"]:
        if not each["pass"]:
            lines.append(
                f"  FAIL saved copy {each['operand']} {each['parameters']} configuration "
                f"{each['configuration']}: Zemax reports {each['zemax_reports']!r}, RayCrafter "
                f"reads {each['raycrafter_reads']!r}"
            )
    for name, passed in result["pass"].items():
        lines.append(f"  {name}: {'PASS' if passed else 'FAIL'}")
    return "\n".join(lines)


def main() -> None:
    """Check every design that has been run, write their results and print them."""
    for design in DESIGNS:
        folder = FROM_ZEMAX / design
        if not (folder / OUTPUT / "configurations.csv").exists():
            print(f"{design}: Zemax has not been run ({OUTPUT} is missing)")
            continue
        result = check_design(design)
        path = folder / RESULT
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
        print(report(result))


if __name__ == "__main__":
    main()
