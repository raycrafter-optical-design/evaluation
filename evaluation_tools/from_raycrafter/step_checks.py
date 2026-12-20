"""The checks of a design's extra Zemax steps (raycrafter #420, #421 and #365).

The comparison pages (``compare_zemax.py``) read the standard set. The ``chromatic`` and
``optimise`` steps of the refractor and Schmidt-Cassegrain designs are read here, against the
numbers RayCrafter gives (the same ones ``zemax_analyses.md`` lists: ``refractor_designs.expected``
and ``sct_designs.expected``), and the passes that ``zemax_analyses.md`` lists are applied.

Run from the repository root; it writes ``<design>/zemax_step_checks.json`` and prints a table::

    uv run python -m evaluation_tools.from_raycrafter.step_checks              # every design
    uv run python -m evaluation_tools.from_raycrafter.step_checks sct_8in_f10  # some

Passes (``chromatic``): effective focal length within 0.01 %; Zemax's ``AXCL`` for each pair of
lines against the difference of RayCrafter's paraxial foci (refractors: ``AXCL 2 3`` below
0.001 mm and the secondary spectrum within 1 % or 0.002 mm; telescopes: within 0.002 mm); and, in
the telescopes, Zemax's best focus of the d line (the minimum of the RMS spot against focus) within
0.02 mm of the image (0.5 mm behind a flat plate), the Seidel sums within 2 % and the same rays
stopped. ``optimise`` is not pass or fail: what moved, and how much the d line's on-axis and
off-axis spot and wavefront improved.

Passes (``sections``, the cylinder designs of ``cylinder_designs``): each section's effective and
back focal length at each wavelength, by Zemax's paraxial ray and by its near-axis real ray,
within 0.01 % or ``FOCUS_TOLERANCE_MM`` of RayCrafter's (``cylinder_focus.section_summaries``, from
the saved project); ``EFLX`` and ``EFLY`` against the d line's effective focal lengths.

Passes (``perturbed``, ``cylinder_crossed_pair`` with one lens out of place, raycrafter #402):
those of ``perturbed_designs.compare``: every ray at the image within its ``RAY_TOLERANCE_MM`` of
RayCrafter's build with the same errors, the same rays stopped, each field's RMS wavefront and
the best focus by the wavefront as close as it says.

Passes (``light_sheet``, ``cylinder_pcx`` by Physical Optics Propagation at planes through its
line focus, raycrafter #439): those of ``light_sheet_designs.compare``: at each plane the profile
across the sheet within ``PROFILE_TOLERANCE`` of RayCrafter's, its FWHM and 1/e^2 width within
their bands, and POP's grid fine enough across the sheet. Where POP's two samplings differ by
more than that tolerance, POP has not settled: its rows that differ say "unsure", not FAIL.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from raycrafter.api import Bench

from evaluation_tools.from_raycrafter import (
    cylinder_designs,
    light_sheet_designs,
    perturbed_designs,
    refractor_designs,
    sct_designs,
)

FROM_RAYCRAFTER = sct_designs.FROM_RAYCRAFTER
OUTPUT_NAME = "zemax_step_checks.json"
FOCAL_LENGTH_TOLERANCE = 1e-4  # relative, 0.01 %
FOCUS_TOLERANCE_MM = 0.002
BEST_FOCUS_TOLERANCE_MM = 0.02
FLAT_PLATE_BEST_FOCUS_TOLERANCE_MM = 0.5
SEIDEL_TOLERANCE = 0.02  # relative
SECONDARY_SPECTRUM_TOLERANCE = 0.01  # relative, or FOCUS_TOLERANCE_MM
COLOUR_PAIRS = ((1, 2), (1, 3), (2, 3))  # Zemax's wavelength numbers: 1 d, 2 F, 3 C


def read_rows(path: Path) -> list[dict[str, str]]:
    """The rows of a CSV file Zemax's run wrote."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def check(name: str, zemax: float, raycrafter: float, tolerance: float, relative: bool) -> dict:
    """One compared number: both values, the difference and whether it is within ``tolerance``."""
    difference = zemax - raycrafter
    size = abs(difference) / abs(raycrafter) if relative and raycrafter else abs(difference)
    return {
        "name": name,
        "zemax": zemax,
        "raycrafter": raycrafter,
        "difference": difference,
        "tolerance": tolerance,
        "relative": relative,
        "pass": bool(size <= tolerance),
    }


def zemax_focal_lengths(folder: Path) -> dict[int, float]:
    """Zemax's effective focal length at each wavelength number (``chromatic/by_wavelength.csv``)."""
    rows = read_rows(folder / "Zemax_reference_output/chromatic/by_wavelength.csv")
    return {int(row["wavelength"]): float(row["effective_focal_length_mm"]) for row in rows}


def zemax_axial_colour(folder: Path) -> dict[tuple[int, int], float]:
    """Zemax's ``AXCL`` for each pair of wavelengths, mm (``chromatic/axial_colour.csv``)."""
    rows = read_rows(folder / "Zemax_reference_output/chromatic/axial_colour.csv")
    return {(int(r["wavelength_1"]), int(r["wavelength_2"])): float(r["axcl_mm"]) for r in rows}


def raycrafter_axial_colour(numbers: dict[str, float], sign: float) -> dict[tuple[int, int], float]:
    """RayCrafter's paraxial focus of the second line minus the first's, for each Zemax pair.

    ``sign`` is +1 where Zemax's ``AXCL`` has the sign of the change in RayCrafter's back focus.
    """
    focus = {
        1: numbers["paraxial_back_focus_d_mm"],
        2: numbers["paraxial_back_focus_f_mm"],
        3: numbers["paraxial_back_focus_c_mm"],
    }
    return {(a, b): sign * (focus[b] - focus[a]) for a, b in COLOUR_PAIRS}


def best_focus_offset_mm(folder: Path, field_curve: str = "Field  1") -> float:
    """Where Zemax's RMS spot is smallest along the focus scan of the d line, mm from the image
    (a parabola through the lowest three points of ``field_curve``)."""
    rows = read_rows(folder / "Zemax_reference_output/as_exported/rms_spot_vs_focus_curves.csv")
    points = [(float(r["x"]), float(r["y"])) for r in rows if r["curve"] == field_curve]
    focus, spot = (np.array(column) for column in zip(*points))
    lowest = int(np.argmin(spot))
    window = slice(max(lowest - 1, 0), lowest + 2)
    a, b, _ = np.polyfit(focus[window], spot[window], 2)
    return float(-b / (2 * a)) if a > 0 else float(focus[lowest])


def seidel_sums(folder: Path) -> dict[str, float]:
    """Zemax's spherical aberration (S1) total and its coma (S2) summed over the rows named
    ``Primary`` and ``Secondary`` (the first table of ``seidel.txt``)."""
    text = (folder / "Zemax_reference_output/as_exported/seidel.txt").read_text(encoding="utf-8")
    table = text.split("Seidel Aberration Coefficients:")[1].split("Seidel Aberration")[0]
    total, mirrors = 0.0, 0.0
    for line in table.splitlines():
        cells = line.split()
        if len(cells) >= 3 and cells[0] == "TOT":
            total = float(cells[1])
        if cells and ("Primary" in cells or "Secondary" in cells):
            mirrors += float(cells[2])
    return {"s1_total": total, "s2_mirrors": mirrors}


def rays_stopped(folder: Path) -> list[dict[str, Any]]:
    """Each field's rays stopped in Zemax and in RayCrafter (from the comparison's own record)."""
    comparison = json.loads((folder / "raycrafter_analysis/zemax_comparison.json").read_text())
    return [
        {
            "field_deg": field["field"],
            **{k: field["rays_stopped"][k] for k in ("points", "zemax", "raycrafter", "differ")},
        }
        for field in comparison["fields"]
    ]


def telescope_checks(telescope: sct_designs.Telescope) -> dict[str, Any]:
    """Every pass of ``zemax_analyses.md`` for one Schmidt-Cassegrain design, but the standard set."""
    folder = FROM_RAYCRAFTER / telescope.name
    bench = sct_designs.build(telescope)
    numbers = sct_designs.expected(telescope, bench)
    focal_lengths = zemax_focal_lengths(folder)
    zemax_colour = zemax_axial_colour(folder)
    rc_colour = raycrafter_axial_colour(numbers, sign=1.0)
    flat = telescope.inputs.get("corrector") == sct_designs.FLAT_PLATE
    seidel = seidel_sums(folder)
    checks = [
        check(
            "EFL d",
            focal_lengths[1],
            numbers["effective_focal_length_mm"],
            FOCAL_LENGTH_TOLERANCE,
            True,
        )
    ]
    for pair in COLOUR_PAIRS:
        checks.append(
            check(
                f"AXCL {pair[0]} {pair[1]}",
                zemax_colour[pair],
                rc_colour[pair],
                FOCUS_TOLERANCE_MM,
                False,
            )
        )
    checks.append(
        check(
            "d-line best focus, mm from the image",
            best_focus_offset_mm(folder),
            0.0,
            FLAT_PLATE_BEST_FOCUS_TOLERANCE_MM if flat else BEST_FOCUS_TOLERANCE_MM,
            False,
        )
    )
    checks.append(
        check(
            "Seidel S_I, sum", seidel["s1_total"], numbers["seidel_s1_sum"], SEIDEL_TOLERANCE, True
        )
    )
    checks.append(
        check(
            "Seidel S_II, mirrors",
            seidel["s2_mirrors"],
            numbers["seidel_s2_mirrors"],
            SEIDEL_TOLERANCE,
            True,
        )
    )
    stopped = rays_stopped(folder)
    return {
        "design": telescope.name,
        "checks": checks,
        "rays_stopped": stopped,
        "rays_stopped_same": all(entry["differ"] == 0 for entry in stopped),
        "obstruction_share_raycrafter": numbers["obstruction_ratio"],
        "optimise": optimise_reading(folder) if telescope.optimise else None,
    }


def refractor_checks(refractor: refractor_designs.Refractor) -> dict[str, Any]:
    """Every pass of ``zemax_analyses.md`` for one refractor design, but the standard set."""
    folder = FROM_RAYCRAFTER / refractor.name
    bench = refractor_designs.build(refractor)
    numbers = refractor_designs.expected(refractor, bench)
    focal_lengths = zemax_focal_lengths(folder)
    zemax_colour = zemax_axial_colour(folder)
    rc_colour = raycrafter_axial_colour(numbers, sign=1.0)
    secondary = numbers["secondary_spectrum_mm"]
    checks = [
        check(
            "EFL d",
            focal_lengths[1],
            numbers["effective_focal_length_mm"],
            FOCAL_LENGTH_TOLERANCE,
            True,
        )
    ]
    # AXCL 2 3 is the pair that should be zero: C and F at one paraxial focus.
    checks.append(
        {**check("AXCL 2 3 (C and F at one focus)", zemax_colour[(2, 3)], 0.0, 0.001, False)}
    )
    for pair in ((1, 2), (1, 3)):
        found = check(
            f"AXCL {pair[0]} {pair[1]}",
            zemax_colour[pair],
            rc_colour[pair],
            FOCUS_TOLERANCE_MM,
            False,
        )
        # Within 1 % of the value, or 0.002 mm.
        found["pass"] = found["pass"] or abs(
            found["difference"]
        ) <= SECONDARY_SPECTRUM_TOLERANCE * abs(rc_colour[pair])
        checks.append(found)
    checks.append(
        check(
            "Secondary spectrum (d from C and F)",
            -zemax_colour[(1, 3)],
            secondary,
            FOCUS_TOLERANCE_MM,
            False,
        )
    )
    return {
        "design": refractor.name,
        "checks": checks,
        "raycrafter_secondary_spectrum_mm": secondary,
        "optimise": optimise_reading(folder) if refractor.optimise else None,
    }


def within_focal_tolerance(zemax: float, raycrafter: float) -> bool:
    """True if two focal lengths (mm) agree within 0.01 % or ``FOCUS_TOLERANCE_MM``; two
    infinite ones (an afocal section) agree."""
    if math.isinf(raycrafter) or math.isinf(zemax):
        return math.isinf(raycrafter) and math.isinf(zemax)
    difference = abs(zemax - raycrafter)
    return difference <= max(FOCUS_TOLERANCE_MM, FOCAL_LENGTH_TOLERANCE * abs(raycrafter))


def cylinder_checks(design: cylinder_designs.CylinderDesign) -> dict[str, Any]:
    """Every pass of the ``sections`` step for one cylinder design (``zemax_analyses.md``)."""
    folder = FROM_RAYCRAFTER / design.name
    bench = Bench(empty=True)
    bench.load_project(folder / f"{design.name}.raycrafter")
    expected = cylinder_designs.sections_by_zemax_wavelength(bench.state())
    checks = []
    for row in read_rows(folder / "Zemax_reference_output/sections/by_wavelength.csv"):
        raycrafter = expected[int(row["wavelength"])][row["section"]]
        for key, label in (("effective_focal_length_mm", "EFL"), ("back_focal_length_mm", "BFL")):
            zemax = float(row[key]) if row.get(key) not in (None, "") else math.nan
            found = check(
                f"{label} {row['section']} {row['ray']} wavelength {row['wavelength']}",
                zemax,
                raycrafter[key],
                FOCUS_TOLERANCE_MM,
                False,
            )
            found["pass"] = within_focal_tolerance(zemax, raycrafter[key])
            checks.append(found)
    operands = json.loads(
        (folder / "Zemax_reference_output/sections/efl_operands.json").read_text(encoding="utf-8")
    )
    for name, section in (("EFLX", "x"), ("EFLY", "y")):
        raycrafter = expected[1][section]["effective_focal_length_mm"]
        zemax = math.nan if operands.get(name) is None else float(operands[name])
        found = check(name, zemax, raycrafter, FOCUS_TOLERANCE_MM, False)
        found["pass"] = within_focal_tolerance(zemax, raycrafter)
        checks.append(found)
    return {"design": design.name, "checks": checks}


def perturbed_checks() -> dict[str, Any]:
    """Every pass of the ``perturbed`` step (``perturbed_designs.compare``) as checks."""
    checks = []
    for result in perturbed_designs.compare():
        name = result["file"]
        worst = result["ray_worst_difference_mm"]
        rays = check(
            f"{name}: worst ray at the image of {result['rays_compared']} (mm)",
            worst,
            0.0,
            perturbed_designs.RAY_TOLERANCE_MM,
            False,
        )
        rays["pass"] = bool(
            result["rays_compared"] > 0
            and result["rays_stopped_differently"] == 0
            and worst <= perturbed_designs.RAY_TOLERANCE_MM
        )
        checks.append(rays)
        for entry in result["rms_wavefront_waves"]:
            found = check(
                f"{name}: RMS wavefront of field {entry['field']} (waves)",
                entry["zemax"],
                entry["raycrafter"],
                perturbed_designs.WAVEFRONT_SHARE,
                True,
            )
            found["pass"] = entry["passes"]
            checks.append(found)
        shift = result["focus_shift_mm"]
        checks.append(
            check(
                f"{name}: best focus by the wavefront, moved (mm; Zemax's by {shift['zemax_by']})",
                shift["zemax"],
                shift["raycrafter"],
                perturbed_designs.FOCUS_TOLERANCE_MM,
                False,
            )
        )
    return {"design": perturbed_designs.DESIGN, "checks": checks}


def light_sheet_checks() -> dict[str, Any]:
    """Every pass of the ``light_sheet`` step (``light_sheet_designs.compare``) as checks. At a
    plane where POP has not settled (``zemax_unsure``: its two samplings differ by more than the
    profile's tolerance), a check against it that does not pass is marked ``zemax_unsure``."""
    checks = []
    for result in light_sheet_designs.compare():
        plane = f"image moved {result['plane_mm']:+.2f} mm"
        against_pop = []
        profile = check(
            f"{plane}: profile across the sheet, worst difference (of the peak)",
            result["profile_worst_difference"],
            0.0,
            light_sheet_designs.PROFILE_TOLERANCE,
            False,
        )
        profile["pass"] = result["profile_passes"]
        against_pop.append(profile)
        if np.isfinite(result["pop_spread"]):
            against_pop.append(
                check(
                    f"{plane}: POP's profile at its two samplings, worst difference (of the peak)",
                    result["pop_spread"],
                    0.0,
                    light_sheet_designs.PROFILE_TOLERANCE,
                    False,
                )
            )
        for key, words in (("fwhm_um", "FWHM"), ("e2_width_um", "1/e^2 width")):
            entry = result[key]
            width = check(
                f"{plane}: {words} (um)",
                entry["zemax"],
                entry["raycrafter"],
                light_sheet_designs.WIDTH_SHARE,
                True,
            )
            width["band"] = entry["band"]
            width["pass"] = entry["passes"]
            against_pop.append(width)
        for found in against_pop:
            found["zemax_unsure"] = result["zemax_unsure"] and not found["pass"]
        sampling = check(
            f"{plane}: POP's pixels across the FWHM",
            result["pop_pixels_across_fwhm"],
            light_sheet_designs.FEWEST_PIXELS_ACROSS,
            0.0,
            False,
        )
        sampling["pass"] = result["sampling_passes"]
        checks += against_pop + [sampling]
    return {"design": light_sheet_designs.DESIGN, "checks": checks}


def strehl_estimate(rms_wavefront_waves: float) -> float:
    """The Marechal estimate of the Strehl ratio, exp(-(2 pi sigma)^2), for a small wavefront RMS."""
    return math.exp(-((2 * math.pi * rms_wavefront_waves) ** 2))


def optimise_reading(folder: Path) -> dict[str, Any]:
    """What Zemax's optimiser changed, and the d line's numbers before and after, per criterion.

    The beams are the ``before.json`` and ``after.json`` ones: field 1 is on the axis, field 2 off
    it; wavelength 1 is d. Each criterion's merit, radii and asphere terms are listed.
    """
    reading: dict[str, Any] = {}
    for criterion_folder in sorted((folder / "Zemax_reference_output/optimise").iterdir()):
        if not criterion_folder.is_dir():
            continue
        before = json.loads((criterion_folder / "before.json").read_text())
        after = json.loads((criterion_folder / "after.json").read_text())
        beams = {}
        for before_beam, after_beam in zip(before["beams"], after["beams"]):
            if before_beam["wavelength"] != 1:
                continue
            key = f"field_{before_beam['field']}"
            beams[key] = {
                "rms_spot_um": [
                    1e3 * before_beam["rms_spot_centroid_mm"],
                    1e3 * after_beam["rms_spot_centroid_mm"],
                ],
                "rms_wavefront_waves": [
                    before_beam["rms_wavefront_centroid_waves"],
                    after_beam["rms_wavefront_centroid_waves"],
                ],
                "strehl_marechal": [
                    strehl_estimate(before_beam["rms_wavefront_centroid_waves"]),
                    strehl_estimate(after_beam["rms_wavefront_centroid_waves"]),
                ],
            }
        # The merit is an RMS over the pupil samples of both fields; the d line's beams read back
        # after the run are RMS over the whole pupil. They should be of one size: where the
        # run moved far, they are not, and the merit says nothing of the design's true quality.
        merit_unit = 1e-3 if criterion_folder.name == "spot" else 1.0  # merit is mm, or waves
        quantity = "rms_spot_um" if criterion_folder.name == "spot" else "rms_wavefront_waves"
        readback_over_merit = [
            max(beam[quantity][index] for beam in beams.values()) * merit_unit / merit
            for index, merit in enumerate((before["merit"], after["merit"]))
        ]
        reading[criterion_folder.name] = {
            "merit": [before["merit"], after["merit"]],
            "worst_d_beam_over_merit": readback_over_merit,
            "effective_focal_length_mm": [
                before["effective_focal_length_mm"],
                after["effective_focal_length_mm"],
            ],
            "radius_mm": {
                str(b["surface"]): [b["radius_mm"], a["radius_mm"]]
                for b, a in zip(before["surfaces"], after["surfaces"])
                if b["radius_mm"] is not None
            },
            "image_distance_mm": [
                before["surfaces"][-2]["thickness_mm"],
                after["surfaces"][-2]["thickness_mm"],
            ],
            "asphere_terms": [
                {
                    "surface": b["surface"],
                    "parameter": b["parameter"],
                    "value": [b["value"], a["value"]],
                }
                for b, a in zip(before.get("asphere_terms", []), after.get("asphere_terms", []))
            ],
            "d_line_beams": beams,
        }
    return reading


def main(argv: list[str] | None = None) -> None:
    """Write ``zemax_step_checks.json`` into each named design's folder (every one by default)."""
    names = set(sys.argv[1:] if argv is None else argv)

    def chosen(name: str, step: str) -> bool:
        """Named, or (with no names) Zemax has run this step on the design's present export:
        a new export moves the earlier run to ``superseded/`` (``export_zmx.py``)."""
        ran = (FROM_RAYCRAFTER / name / "Zemax_reference_output" / step).exists()
        return (not names and ran) or name in names

    for telescope in sct_designs.TELESCOPES:
        if chosen(telescope.name, "chromatic"):
            write(FROM_RAYCRAFTER / telescope.name, telescope_checks(telescope))
    for refractor in refractor_designs.REFRACTORS:
        if chosen(refractor.name, "chromatic"):
            write(FROM_RAYCRAFTER / refractor.name, refractor_checks(refractor))
    for design in cylinder_designs.DESIGNS:
        if chosen(design.name, "sections"):
            write(FROM_RAYCRAFTER / design.name, cylinder_checks(design))
    if chosen(perturbed_designs.DESIGN, "perturbed"):
        write(perturbed_designs.DESIGN_DIR, perturbed_checks())
    if chosen(light_sheet_designs.DESIGN, "light_sheet"):
        write(light_sheet_designs.DESIGN_DIR, light_sheet_checks())


def write(folder: Path, record: dict[str, Any]) -> None:
    """Write one design's record and print its checks."""
    (folder / OUTPUT_NAME).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"== {record['design']}")
    for entry in record["checks"]:
        flag = "pass" if entry["pass"] else ("unsure" if entry.get("zemax_unsure") else "FAIL")
        print(
            f"  {flag}  {entry['name']}: Zemax {entry['zemax']:.6g}, RayCrafter "
            f"{entry['raycrafter']:.6g}, difference {entry['difference']:+.3g}"
        )
    if "rays_stopped_same" in record:
        print(f"  rays stopped the same in both: {record['rays_stopped_same']}")


if __name__ == "__main__":
    main()
